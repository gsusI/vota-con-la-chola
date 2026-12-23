"""Publishes the municipal join as open data: what the site build reads and what people download.

    python etl/integridad_es/municipal_publish.py

Reads etl/data/derived/integridad/municipal/{municipios,matching}.json (municipal_build.py) and writes
  ui/site/public/datos/municipios/municipios.csv            one row per town hall
  ui/site/public/datos/municipios/pago-a-proveedores.csv    one row per town hall and quarter
  ui/site/public/datos/municipios/composicion-plenos.csv    seats per party in each council
  ui/site/radar/data/municipios.json                        metadata: sources, dates, counts and rules
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

DERIVED = Path("etl/data/derived/integridad/municipal")
RAW = Path("etl/data/raw/integridad/municipios")
PUBLIC = Path("ui/site/public/datos/municipios")
DATA = Path("ui/site/radar/data")

CCAA = {
    "01": "Andalucía", "02": "Aragón", "03": "Asturias", "04": "Illes Balears", "05": "Canarias", "06": "Cantabria",
    "07": "Castilla y León", "08": "Castilla-La Mancha", "09": "Cataluña", "10": "Comunitat Valenciana", "11": "Extremadura",
    "12": "Galicia", "13": "Comunidad de Madrid", "14": "Región de Murcia", "15": "Navarra", "16": "País Vasco",
    "17": "La Rioja", "18": "Ceuta", "19": "Melilla",
}
PROVINCES = {
    "01": "Álava", "02": "Albacete", "03": "Alicante", "04": "Almería", "05": "Ávila", "06": "Badajoz", "07": "Illes Balears",
    "08": "Barcelona", "09": "Burgos", "10": "Cáceres", "11": "Cádiz", "12": "Castellón", "13": "Ciudad Real", "14": "Córdoba",
    "15": "A Coruña", "16": "Cuenca", "17": "Girona", "18": "Granada", "19": "Guadalajara", "20": "Gipuzkoa", "21": "Huelva",
    "22": "Huesca", "23": "Jaén", "24": "León", "25": "Lleida", "26": "La Rioja", "27": "Lugo", "28": "Madrid", "29": "Málaga",
    "30": "Murcia", "31": "Navarra", "32": "Ourense", "33": "Asturias", "34": "Palencia", "35": "Las Palmas", "36": "Pontevedra",
    "37": "Salamanca", "38": "Santa Cruz de Tenerife", "39": "Cantabria", "40": "Segovia", "41": "Sevilla", "42": "Soria",
    "43": "Tarragona", "44": "Teruel", "45": "Toledo", "46": "Valencia", "47": "Valladolid", "48": "Bizkaia", "49": "Zamora",
    "50": "Zaragoza", "51": "Ceuta", "52": "Melilla",
}
ARTICLES = {"el", "la", "los", "las", "l'", "els", "les", "es", "sa", "ses", "s'", "a", "o", "os", "as", "lo", "na"}

# Pay caps for members of local bodies: additional provision 27 of Law 31/2022 (2023 amounts), raised by 2 % (+0,5 %
# later) for 2024 by art. 6.7 of Royal Decree-law 4/2024. The Basque provinces set their own caps (additional provision 2
# of Law 7/1985), so they are left out. Years of service (trienios) do not count for the cap and the official file does
# not separate them: an amount above the cap calls for an explanation, it does not prove a breach.
CAPS_2023 = ((500_001, 116160.05), (300_001, 104544.03), (150_001, 92928.03), (75_001, 87120.59), (50_001, 75504.62),
             (20_001, 63888.61), (10_001, 58080.05), (5_001, 52272.61), (1_000, 46464.02), (0, 34848.05))
CAP_2024 = 1.025


def display(name: str) -> str:
    """INE order to reading order: "Nucia, la" -> "La Nucia"; both names of a bilingual town are kept."""
    parts = []
    for part in name.split("/"):
        m = re.match(r"^(.*), ?([A-Za-z]+'?)$", part.strip())
        if m and m.group(2).lower() in ARTICLES:
            art = m.group(2)[0].upper() + m.group(2)[1:]
            part = art + ("" if art.endswith("'") else " ") + m.group(1)
        parts.append(part.strip())
    return " / ".join(parts)


def family(label: str, prov: str) -> str:
    """Party family of a list label, by explicit rules; local and unlisted parties stay as "Otros e independientes"."""
    s = re.sub(r"\s+", " ", label.upper().replace("Í", "I").replace("É", "E").replace("Ó", "O").replace("Á", "A").replace("Ú", "U")).strip()
    cat = prov in ("08", "17", "25", "43")
    if s in ("PP", "P.P.", "PARTIDO POPULAR", "PP-AV"):
        return "PP"
    if s.startswith("PSOE") or "PSOE" in s or "PSDEG" in s or "PSN" in s or (cat and re.search(r"\bPSC\b|(^|[ -])CP\)?$", s)):
        return "PSOE"
    if s.startswith("VOX"):
        return "Vox"
    if "PNV" in s:
        return "PNV"
    if "BILDU" in s:
        return "EH Bildu"
    if cat and re.search(r"\bCM\)?$|COMPROMIS MUNICIPAL|^JUNTS|^JXC", s) and "ERC" not in s:
        return "Junts"
    if cat and re.search(r"\bERC|ESQUERRA|\bAM\)?$|ACORD MUNICIPAL", s):
        return "ERC y Acord Municipal"
    if "ACORD PER GUANYAR" in s:
        return "Compromís"
    if re.search(r"(^|[^A-Z])I\.?U\.?([^A-Z]|$)|PODEMOS|EUPV|CON ANDALUCIA|^UNIDAS", s):
        return "IU, Podemos y confluencias"
    if s.startswith("CS") or s.startswith("CIUDADANOS"):
        return "Ciudadanos"
    if s in ("B.N.G.", "BNG"):
        return "BNG"
    return "Otros e independientes"


def cap_2024(pop: int) -> float:
    return round(next(c for m, c in CAPS_2023 if pop >= m) * CAP_2024, 2)


def slug(name: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def coordinates(codes: dict[str, str]) -> dict[str, tuple[float, float]]:
    """Latitude and longitude per INE code; fails if a town is missing or falls far from the rest of its province."""
    with (RAW / "coordenadas_wikidata.csv").open(encoding="utf-8") as f:
        points = {r["ine"]: (round(float(r["la"]), 4), round(float(r["lo"]), 4)) for r in csv.DictReader(f)}
    out = {c: points[c] for c in codes}
    for prov in set(codes.values()):
        pts = [out[c] for c, p in codes.items() if p == prov]
        lat, lon = (sorted(v)[len(pts) // 2] for v in zip(*pts))
        far = [c for c, p in codes.items() if p == prov and (abs(out[c][0] - lat) > 1.6 or abs(out[c][1] - lon) > 2.6)]
        if far:
            raise SystemExit(f"coordinates far from province {prov}: {far[:5]}")
    return out


FIELDS = (["ine", "municipio", "provincia", "comunidad", "ruta", "latitud", "longitud", "habitantes_2026", "alcaldia", "partido", "familia_partido", "cargo",
           "en_el_cargo_desde", "concejales", "sueldo_alcaldia_2024", "dedicacion_alcaldia", "tope_legal_2024", "supera_tope_2024",
           "retribucion_concejales_2024", "concejales_con_dedicacion", "informo_sueldos_2024",
           "dias_pago", "trimestres_con_dato", "trimestres_mas_30_dias", "cuenta_2022", "cuenta_2023", "cuenta_2024"]
          + [f"deuda_{y}" for y in range(2013, 2026)])


def main() -> int:
    base: dict[str, dict] = json.loads((DERIVED / "municipios.json").read_text())
    meta = json.loads((DERIVED / "matching.json").read_text())
    manifest = json.loads((RAW / "manifest.json").read_text())
    quarters = sorted({q for r in base.values() for q in r.get("pmp", {})})
    last = quarters[-1]
    PUBLIC.mkdir(parents=True, exist_ok=True)
    where = coordinates({c: r["prov"] for c, r in base.items()})
    seen: set[str] = set()
    rows, pays, seats = [], [], []
    for code in sorted(base):
        r = base[code]
        name, prov = display(r["name"]), PROVINCES[r["prov"]]
        path = f"{slug(prov)}/{slug(name)}"
        if path in seen:
            path += f"-{code}"
        seen.add(path)
        mayor = r["council"]["mayor"]
        pay = (r.get("mayor_pay") or [{}])[0]
        council = r.get("council_pay") or []
        pop24 = max(r["pop"].get(str(y), 0) for y in (2022, 2023, 2024))
        foral = r["ccaa"] == "16"
        cap = None if foral or not pay else cap_2024(pop24)
        days = {q: v.get("days") for q, v in r["pmp"].items()}
        known = [d for d in days.values() if d is not None]
        no_platform = r["ccaa"] in ("15", "16")  # Navarre and the Basque Country file accounts with their own auditors
        acc = r.get("accounts") or {}
        state = lambda y: "" if no_platform else ("no" if acc.get(y) == "NO" else "si")  # noqa: E731
        rows.append({
            "ine": code, "municipio": name, "provincia": prov, "comunidad": CCAA[r["ccaa"]], "ruta": path,
            "latitud": where[code][0], "longitud": where[code][1],
            "habitantes_2026": r["pop"].get("2026"), "alcaldia": mayor["name"].title() if mayor["name"].isupper() else mayor["name"],
            "partido": mayor["party"], "familia_partido": family(mayor["party"], r["prov"]), "cargo": mayor["role"],
            "en_el_cargo_desde": mayor["since"], "concejales": r["council"]["n"],
            "sueldo_alcaldia_2024": pay.get("eur"), "dedicacion_alcaldia": pay.get("regime"), "tope_legal_2024": cap,
            "supera_tope_2024": "" if cap is None else ("si" if pay["eur"] > cap + 1 else "no"),
            "retribucion_concejales_2024": round(sum(x[1] for x in council), 2) if council else (0 if pay else None),
            "concejales_con_dedicacion": sum(x[0] in ("Exclusiva", "Parcial") for x in council) if pay else None,
            "informo_sueldos_2024": "no" if r.get("pay_not_reported") else ("si" if pay else ""),
            "dias_pago": days.get(last), "trimestres_con_dato": len(known), "trimestres_mas_30_dias": sum(d > 30 for d in known),
            "cuenta_2022": state("2022"), "cuenta_2023": state("2023"), "cuenta_2024": state("2024"),
            **{f"deuda_{y}": r["debt"].get(str(y)) for y in range(2013, 2026)},
        })
        for q in quarters:
            v = r["pmp"].get(q, {})
            pays.append([code, name, prov, q, v.get("days"), v.get("paid_eur"), v.get("pending_eur")])
        for party, n in sorted(r["council"]["parties"].items(), key=lambda kv: -kv[1]):
            seats.append([code, name, prov, party, family(party, r["prov"]), n])
    clean = lambda v: "" if v is None else (int(v) if isinstance(v, float) and v.is_integer() else v)  # noqa: E731
    with (PUBLIC / "municipios.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        w.writerows([[clean(x[k]) for k in FIELDS] for x in rows])
    with (PUBLIC / "pago-a-proveedores.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ine", "municipio", "provincia", "trimestre", "dias_pago", "pagado_eur", "pendiente_eur"])
        w.writerows([[clean(v) for v in p] for p in pays])
    with (PUBLIC / "composicion-plenos.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ine", "municipio", "provincia", "partido", "familia_partido", "concejales"])
        w.writerows(seats)
    info = {
        "quarters": quarters, "last_quarter": last, "council_snapshot": meta["council_snapshot"],
        "accounts_updated": meta["accounts"]["updated"], "accounts_other_entities": meta["accounts"]["other_entities"],
        "retrieved": max(m["retrieved"] for m in manifest.values()),
        "caps_2023": CAPS_2023, "cap_factor_2024": CAP_2024,
        "files": {k: {"url": v["url"], "sha256": v["sha256"], "retrieved": v["retrieved"]} for k, v in manifest.items()},
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "municipios.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n")
    fam = Counter(x["familia_partido"] for x in rows)
    print(len(rows), "rows;", dict(fam.most_common()))
    print("above cap:", sum(x["supera_tope_2024"] == "si" for x in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
