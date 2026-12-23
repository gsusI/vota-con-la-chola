"""Joins the official municipal files on the INE code: one row per municipality.

    python etl/integridad_es/municipal_build.py [--report]

Output (etl/data/derived/integridad/municipal/):
  municipios.json   one object per municipality (identity, mayor, council, pay, debt, payment period, accounts)
  matching.json     how many rows of each official file were matched to an INE code, and the ones that were not

Traps handled here, found by reading the files:
- The payment-period workbooks from 2025 on carry a "Código" column that is NOT aligned with the entity on the same
  row, so the join is by province + name; codes are only used to confirm names in the workbooks where they agree.
- Pay data come by name, with INE's bilingual names; "Sin Datos" means the town hall reported nothing that quarter.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
import xlrd

RAW = Path("etl/data/raw/integridad/municipios")
OUT = Path("etl/data/derived/integridad/municipal")
DB = Path("etl/data/staging/politicos-es.db")

CCAA = {
    "01": "Andalucía", "02": "Aragón", "03": "Asturias", "04": "Illes Balears", "05": "Canarias", "06": "Cantabria",
    "07": "Castilla y León", "08": "Castilla-La Mancha", "09": "Cataluña", "10": "Comunitat Valenciana",
    "11": "Extremadura", "12": "Galicia", "13": "Comunidad de Madrid", "14": "Región de Murcia", "15": "Navarra",
    "16": "País Vasco", "17": "La Rioja", "18": "Ceuta", "19": "Melilla",
}
PROVINCE_ALIASES = {
    "alava": "01", "araba alava": "01", "araba": "01", "albacete": "02", "alicante": "03", "alacant alicante": "03",
    "alicante alacant": "03", "alacant": "03", "almeria": "04", "avila": "05", "badajoz": "06", "balears illes": "07",
    "illes balears": "07", "baleares": "07", "islas baleares": "07", "i balears": "07", "barcelona": "08", "burgos": "09", "caceres": "10",
    "cadiz": "11", "castellon": "12", "castello castellon": "12", "castellon castello": "12", "castello": "12",
    "castellon de la plana": "12", "ciudad real": "13", "cordoba": "14", "coruna a": "15", "a coruna": "15", "la coruna": "15",
    "coruna": "15", "cuenca": "16", "girona": "17", "gerona": "17", "granada": "18", "guadalajara": "19",
    "gipuzkoa": "20", "guipuzcoa": "20", "huelva": "21", "huesca": "22", "jaen": "23", "leon": "24", "lleida": "25",
    "lerida": "25", "rioja la": "26", "la rioja": "26", "rioja": "26", "lugo": "27", "madrid": "28", "malaga": "29",
    "murcia": "30", "navarra": "31", "ourense": "32", "orense": "32", "asturias": "33", "palencia": "34",
    "palmas las": "35", "las palmas": "35", "palmas": "35", "pontevedra": "36", "salamanca": "37",
    "santa cruz de tenerife": "38", "s c tenerife": "38", "sta cruz de tenerife": "38", "tenerife": "38",
    "cantabria": "39", "segovia": "40", "sevilla": "41", "soria": "42", "tarragona": "43", "teruel": "44",
    "toledo": "45", "valencia": "46", "valencia valencia": "46", "valladolid": "47", "bizkaia": "48", "vizcaya": "48",
    "zamora": "49", "zaragoza": "50", "ceuta": "51", "melilla": "52",
}
ARTICLES = ("el", "la", "los", "las", "l", "els", "les", "es", "sa", "ses", "a", "o", "os", "as", "lo")


def plain(s: str) -> str:
    s = unicodedata.normalize("NFC", str(s))
    s = unicodedata.normalize("NFKD", s.replace("ñ", "n\u0001").replace("Ñ", "N\u0001"))
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("\u0001", "~").lower()
    s = re.sub(r"[’'`´]", " ", s)
    s = re.sub(r"[^a-z0-9~/,()]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def variants(name: str) -> set[str]:
    """Spellings under which the same municipality appears across official files."""
    base = plain(name)
    out: set[str] = set()
    stack = [base]
    m = re.match(r"^(.*?)\s*\((.*?)\)\s*(.*)$", base)
    if m:
        a, b, c = m.groups()
        if b in ARTICLES:
            stack += [f"{b} {a}", a]
        else:
            stack += [f"{a} {c}".strip(), f"{a} {b} {c}".strip()]
    for v in stack:
        out.add(v)
        if "/" in v:
            for part in v.split("/"):
                out.add(part.strip())
            out.add(v.replace("/", " "))
    more: set[str] = set()
    for v in out:
        m = re.match(r"^(.*),\s*([a-z]+)$", v)
        if m and m.group(2) in ARTICLES:
            more |= {f"{m.group(2)} {m.group(1)}", m.group(1)}
        m = re.match(r"^(.*?),\s*([a-z]+)\s*(/.*)?$", v)
        if m and m.group(2) in ARTICLES:
            more.add(f"{m.group(2)} {m.group(1)}")
        if " " in v and v.split(" ", 1)[0] in ARTICLES:
            more.add(v.split(" ", 1)[1])
        for sep in (" y ", " i ", " e "):
            if sep in v:
                more |= {v.replace(sep, s2) for s2 in (" y ", " i ", " e ")}
    out |= more
    clean = {re.sub(r"\s+", " ", re.sub(r"[,()/]", " ", v)).strip() for v in out}
    return {c for c in clean if c}


def province_code(name: str) -> str | None:
    key = re.sub(r"\s+", " ", re.sub(r"[,()/]", " ", plain(name).replace("~", ""))).strip()
    return PROVINCE_ALIASES.get(key)


class Matcher:
    """Name -> INE code inside a province; a name shared by two towns of the province never matches."""

    def __init__(self, base: dict[str, dict], extra: dict[tuple[str, str], str]):
        self.by: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.exact: dict[tuple[str, str], str] = {}
        for code, r in base.items():
            self.exact[(code[:2], re.sub(r"[,()/ ]+", " ", plain(r["name"])).strip())] = code
            for v in variants(r["name"]):
                self.by[(code[:2], v)].add(code)
        for (prov, name), code in extra.items():
            self.exact[(prov, re.sub(r"[,()/ ]+", " ", plain(name)).strip())] = code
        self.stats: dict[str, Counter] = defaultdict(Counter)
        self.missing: dict[str, list] = defaultdict(list)

    def find(self, prov: str | None, name: str, src: str, note=None) -> str | None:
        if prov:
            hit = self.exact.get((prov, re.sub(r"[,()/ ]+", " ", plain(name)).strip()))
            if not hit:
                hits: set[str] = set()
                for v in variants(name):
                    hits |= self.by.get((prov, v), set())
                    if len(self.by.get((prov, v), ())) == 1 and v == re.sub(r"[,()/ ]+", " ", plain(name)).strip():
                        hits = set(self.by[(prov, v)])
                        break
                hit = next(iter(hits)) if len(hits) == 1 else None
            if hit:
                self.stats[src]["matched"] += 1
                return hit
        self.stats[src]["unmatched"] += 1
        if len(self.missing[src]) < 400:
            self.missing[src].append([prov, name, note])
        return None


def sheet_rows(path: Path, sheet: str | int):
    if path.suffix == ".xls":
        wb = xlrd.open_workbook(path)
        s = wb.sheet_by_index(sheet) if isinstance(sheet, int) else wb.sheet_by_name(sheet)
        for i in range(s.nrows):
            yield [c if c != "" else None for c in s.row_values(i)]
        return
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[sheet] if isinstance(sheet, int) else wb[sheet]
    yield from (list(r) for r in ws.iter_rows(values_only=True))


def num(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    if v is None:
        return None
    s = str(v).strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def load_ine() -> dict[str, dict]:
    base: dict[str, dict] = {}
    for r in sheet_rows(RAW / "ine_diccionario26.xlsx", 0):
        if r and r[0] and re.fullmatch(r"\d{2}", str(r[0]).strip()):
            code = f"{int(r[1]):02d}{int(r[2]):03d}"
            base[code] = {"ine": code, "dc": str(r[3]).strip(), "name": str(r[4]).strip(), "ccaa": str(r[0]).strip(),
                          "prov": code[:2], "pop": {}}
    folder = RAW / "ine_pobmun" / "pobmun"
    for year in range(2013, 2027):
        path = next(folder.glob(f"pobmun{year % 100:02d}.xls*"))
        for r in sheet_rows(path, 0):
            if r and r[0] is not None and re.fullmatch(r"\d{1,2}(\.0)?", str(r[0]).strip()) and r[2] is not None:
                try:
                    code = f"{int(float(r[0])):02d}{int(float(r[2])):03d}"
                except ValueError:
                    continue
                p = num(r[4])
                if p is None:
                    continue
                if code in base:
                    base[code]["pop"][year] = int(p)
                    if year == 2026:
                        base[code]["prov_name"] = str(r[1]).strip()
    return base


def load_debt(base: dict[str, dict], m: Matcher) -> None:
    for path in sorted(RAW.glob("deuda_ayuntamientos_*.xls*")):
        year = int(re.search(r"(\d{4})", path.stem).group(1))
        for r in sheet_rows(path, 0):
            if not r or r[0] is None or not re.fullmatch(r"20\d\d(\.0)?", str(r[0]).strip()):
                continue
            code = f"{int(float(r[3])):02d}{int(float(r[5])):03d}"
            v = num(r[7])
            if code in base and v is not None:
                base[code].setdefault("debt", {})[year] = round(v * 1000)
                m.stats[f"deuda_{year}"]["matched"] += 1
            else:
                m.stats[f"deuda_{year}"]["unmatched"] += 1
                m.missing[f"deuda_{year}"].append([code, str(r[6]).strip(), v])


# Last workbook whose "Código" column still sits beside the entity it names (checked: 8,125 of 8,130 town halls agree;
# from 2025-12 on almost none do). It fixes which bodies are town halls; later workbooks join to it by name and order.
PMP_KEY_QUARTER = "2025-09"


def pmp_rows(path: Path):
    """(province code, name, raw code, values) for every local body of a payment-period workbook."""
    for r in sheet_rows(path, "Tabla 5.1"):
        if len(r) >= 9 and r[3] and r[2] and province_code(str(r[2])):
            yield province_code(str(r[2])), str(r[3]).strip(), str(r[0] or ""), [num(x) for x in r[4:9]]


def load_pmp(base: dict[str, dict], m: Matcher) -> None:
    def town(raw: str) -> str | None:
        mm = re.match(r"^\d\d-(\d\d)-(\d{3})-(A-A|Z-Z)-000$", raw)
        return mm.group(1) + mm.group(2) if mm and mm.group(1) + mm.group(2) in base else None

    same: dict[tuple[str, str], list[str | None]] = defaultdict(list)
    for prov, name, raw, _ in pmp_rows(RAW / f"pmp-{PMP_KEY_QUARTER}.xlsx"):
        same[(prov, plain(name))].append(town(raw))
    for path in sorted(RAW.glob("pmp-20??-??.xlsx")):
        q = path.stem[4:]
        if q[-2:] not in ("03", "06", "09", "12"):
            continue
        rows = list(pmp_rows(path))
        total = Counter((prov, plain(name)) for prov, name, _, _ in rows)
        agree = sum(1 for _, name, raw, _ in rows if town(raw) and variants(base[town(raw)]["name"]) & variants(name))
        use_codes = agree > 8000  # 2023-09 and everything from 2025-12 on have the code column shifted
        seen: Counter = Counter()
        for prov, name, raw, vals in rows:
            key = (prov, plain(name))
            k = seen[key]
            seen[key] += 1
            code = town(raw) if use_codes else None
            if code and variants(base[code]["name"]) & variants(name):
                m.stats[f"pmp_{q}"]["code_and_name_agree"] += 1
            elif key in same:
                known = same[key]
                towns = [c for c in known if c]
                if len(known) == total[key]:
                    code = known[k]
                elif len(towns) == 1 and total[key] == 1:
                    code = towns[0]
                else:
                    code = None
                    m.stats[f"pmp_{q}"]["ambiguous"] += 1
            elif re.match(r"(?i)^(mc\.|mancom|diputaci|comarca|consorcio|consell|consejo|cabildo|[aá]rea metro|cm\.)", name):
                code = None
            else:
                code = m.find(prov, name, f"pmp_{q}_new_names")
            if not code:
                m.stats[f"pmp_{q}"]["other_entity"] += 1
                continue
            m.stats[f"pmp_{q}"]["matched"] += 1
            slot = base[code].setdefault("pmp", {})
            if q in slot:
                m.stats[f"pmp_{q}"]["duplicate"] += 1
                continue
            slot[q] = {"days": vals[4], "paid_eur": vals[1], "pending_eur": vals[3], "pending_days": vals[2]}


def load_pay(base: dict[str, dict], m: Matcher) -> None:
    for r in sheet_rows(RAW / "ispa2024_retribuciones_alcaldes.xlsx", 0):
        if len(r) > 5 and r[1] and r[2] and num(r[5]) is not None:
            code = m.find(province_code(str(r[2])), str(r[1]), "ispa_alcaldes")
            if code:
                base[code].setdefault("mayor_pay", []).append({"regime": str(r[4] or "").strip(), "eur": round(num(r[5]), 2)})
    for r in sheet_rows(RAW / "ispa2024_retribuciones_concejales.xlsx", 0):
        if len(r) > 5 and r[1] and r[2] and num(r[5]) is not None:
            code = m.find(province_code(str(r[2])), str(r[1]), "ispa_concejales")
            if code:
                base[code].setdefault("council_pay", []).append([str(r[4] or "").strip(), round(num(r[5]), 2)])
    for r in sheet_rows(RAW / "ispa2024_ayuntamientos_sin_remitir.xlsx", 0):
        if len(r) > 4 and r[1] and r[2] and num(r[4]) is not None:
            code = m.find(province_code(str(r[2])), strip_note(str(r[1])), "ispa_sin_remitir")
            if code:
                base[code]["pay_not_reported"] = True


def strip_note(name: str) -> str:
    return re.sub(r"\s*\(\*\)\s*$", "", name).strip()


def load_accounts(base: dict[str, dict], m: Matcher) -> dict:
    """The Court of Auditors' list: local bodies that have not sent at least one of the 2022-2024 general accounts."""
    text = subprocess.run(["pdftotext", "-layout", str(RAW / "cuentas_no_rendidas.pdf"), "-"], check=True,
                          capture_output=True, text=True).stdout
    prov = None
    others: Counter = Counter()
    updated = re.search(r"ACTUALIZACIÓN A (\d\d)/(\d\d)/(\d{4})", text)
    carry = ""
    for line in text.splitlines():
        mm = re.search(r"PROVINCIA:\s*(.+?)\s*$", line)
        if mm:
            prov = province_code(re.sub(r"\s{2,}.*$", "", mm.group(1)))
            if prov is None:
                m.missing["cuentas_provincia"].append([None, mm.group(1), None])
            continue
        mm = re.match(r"^\s*(\S.*?)\s{2,}(\S.*?)\s{2,}([\d.]+)?\s*(SI|NO|--?|N/A)\s+(SI|NO|--?|N/A)\s+(SI|NO|--?|N/A)\s*$", line)
        if not mm:
            if re.match(r"^\s*AYUNTAMIENTO\b", line) and re.search(r"\b(SI|NO)\b", line):
                m.missing["cuentas_linea"].append([prov, line.strip(), None])
            continue
        kind, name, _pop, a, b, c = mm.groups()
        if kind.strip().upper() != "AYUNTAMIENTO":
            others[kind.strip().upper()] += 1
            continue
        code = m.find(prov, name, "cuentas_no_rendidas")
        if code:
            base[code]["accounts"] = {"2022": a, "2023": b, "2024": c}
    return {"updated": "-".join(reversed(updated.groups())) if updated else None, "other_entities": dict(others)}


def load_council(base: dict[str, dict], m: Matcher) -> str | None:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    snap = None
    for payload, start, day in con.execute("select raw_payload,start_date,source_snapshot_date from mandates "
                                           "where source_id='municipal_concejales' and is_active=1"):
        p = json.loads(payload)
        snap = max(snap or day, day)
        code = str(p.get("Código INE") or "").strip()[:5]
        if code not in base:
            m.stats["cargos"]["unmatched"] += 1
            m.missing["cargos"].append([code, p.get("Municipio"), p.get("Cargo")])
            continue
        m.stats["cargos"]["matched"] += 1
        full = " ".join(x for x in (p.get("Nombre"), p.get("1er Apellido"), p.get("2º Apellido")) if x).strip()
        party = (p.get("Partido") or "").strip()
        role = (p.get("Cargo") or "").strip()
        row = base[code].setdefault("council", {"mayor": None, "parties": Counter(), "n": 0})
        if role in ("Alcalde", "Alcalde en Funciones", "Alcalde en funciones", "Presidente Gestor", "Presidente gestor"):
            if row["mayor"] is None or role == "Alcalde":
                row["mayor"] = {"name": full, "party": party, "since": start, "role": role}
        row["parties"][party] += 1
        row["n"] += 1
    return snap


# Names no rule above resolves (old or different spelling in one official file), read one by one -> INE name.
OTHER_SPELLINGS = {
    ("08", "Bigues i Riells"): "Bigues i Riells del Fai", ("09", "Santa María Rivarredonda"): "Santa María Ribarredonda",
    ("10", "Aldehuela de Jerte"): "Aldehuela del Jerte", ("10", "Higuera"): "Higuera de Albalat",
    ("17", "Calonge"): "Calonge i Sant Antoni", ("17", "Brunyola"): "Brunyola i Sant Martí Sapresa",
    ("07", "Maó-Mahón"): "Maó", ("46", "Alfarp"): "Alfarb", ("18", "Domingo Pérez"): "Domingo Pérez de Granada",
    ("23", "Hornos de Segura"): "Hornos", ("31", "Goñi"): "Val de Goñi/Goñerri",
    ("31", "Noáin (Valle de Elorz)/Noain (Elortzibar)"): "Noáin (Valle de Elorz)/Noain (Elortzibar)",
    ("32", "O Castro de Caldelas"): "Castro Caldelas", ("36", "A Caniza"): "Cañiza, A",
    ("36", "Cangas de Morrazo"): "Cangas", ("27", "A Ribeira de Poquín"): "Ribeira de Piquín",
    ("27", "Alfoz do Castrodouro"): "Alfoz", ("17", "Palamós i Sant Joan"): "Palamós",
    ("43", "Bisbal de Falset (La)"): "Bisbal de Falset, La",
}


def build() -> tuple[dict[str, dict], dict]:
    base = load_ine()
    by_name = {(c[:2], r["name"]): c for c, r in base.items()}
    m = Matcher(base, {k: by_name[(k[0], v)] for k, v in OTHER_SPELLINGS.items() if (k[0], v) in by_name})
    load_debt(base, m)
    load_pmp(base, m)
    load_pay(base, m)
    accounts = load_accounts(base, m)
    snap = load_council(base, m)
    meta = {"accounts": accounts, "council_snapshot": snap,
            "matching": {k: dict(v) for k, v in m.stats.items()}, "missing": dict(m.missing)}
    return base, meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    base, meta = build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "municipios.json").write_text(json.dumps(base, ensure_ascii=False, separators=(",", ":")))
    (OUT / "matching.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(len(base), "municipalities")
    for k, v in meta["matching"].items():
        print(k, v)
    if a.report:
        for k, v in meta["missing"].items():
            print("--", k, len(v), v[:60])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
