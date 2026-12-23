#!/usr/bin/env python3
"""Builds the data of /sueldos-politicos/ from the files sueldos_fetch.py downloaded.

    .venv-integridad/bin/python etl/integridad_es/sueldos_build.py

Writes ui/site/radar/data/sueldos.json (what the pages read) and ui/site/public/datos/sueldos/*.csv (open data).

- Pay by post: the lists of the Transparency Portal, without names. "8T" are three-year seniority periods, and "(**)" or
  dates mean that the line covers part of the year. Outside embassies, a line under 60,000 euros without dates is also
  a change half way through the year, or a post without pay of its own. Medians and comparisons use whole years only.
- Pay fixed by law since 1986 and the bonus of the posts below the ministers: see sueldos_ley.py.
- Everything in sueldos_fuentes.csv is checked against the downloaded document on every run: a figure that is no longer
  there stops the build.
- Declared assets: see sueldos_bienes.py. Names only for members of the Government; for everyone else, totals.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import json
import re
import statistics
import subprocess
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import puertas_cargos as cargos  # noqa: E402
import sueldos_bienes as bienes  # noqa: E402
import sueldos_ley as ley  # noqa: E402
from puertas_build import iso, person, sheet, write_csv  # noqa: E402

RAW = ROOT / "etl/data/raw/integridad/sueldos"
SOURCES = Path(__file__).with_name("sueldos_fuentes.csv")
SITE = ROOT / "ui/site/radar/data/sueldos.json"
OPEN = ROOT / "ui/site/public/datos/sueldos"
YEARS = range(2013, 2026)
PORTAL = "https://transparencia.gob.es/servicios-buscador/buscar.htm?categoria=retribuciones&categoriasPadre=altcar&lang=es&anyo={}"
KINDS = {"presidente": "Presidencia del Gobierno", "ministros": "Ministerios y vicepresidencias", "secretarios": "Secretarías de Estado", "subsecretarias": "Subsecretarías y secretarías generales",
         "direcciones": "Direcciones generales", "gabinetes": "Gabinetes", "delegaciones": "Delegaciones del Gobierno", "embajadas": "Embajadas y consulados",
         "mutuas": "Mutuas de la Seguridad Social", "organismos": "Empresas públicas, reguladores y organismos", "otros": "Otros cargos de los ministerios"}
BROKEN = {"ESPA�A": "ESPAÑA", "ESPA�OL": "ESPAÑOL", "ESPA�OLES": "ESPAÑOLES", "UNI�N": "UNIÓN", "T�CNICA": "TÉCNICA", "T�ECNICA": "TÉCNICA", "POL�TICAS": "POLÍTICAS", "T�CNICO/A": "TÉCNICO/A",
          "Le�n": "León", "T�CNICO": "TÉCNICO", "Espa�ola": "Española", "Meteorolog�a": "Meteorología", "Diversificaci�n": "Diversificación", "Energ�tica": "Energética", "Transici�n": "Transición"}
MONTH = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
PARTIAL = re.compile(rf"(?i)\b\d{{1,2}}[./-]\d{{1,2}}(?:[./-]\d{{2,4}})?\b|\b(?:{MONTH})\b|\bdesde\b|\bhasta\b|\bcese\b|\bcesad[oa]\b|\bd[ií]as\b|\bmeses\b")
WHOLE = re.compile(r"(?i)\b(?:0?1[./-]0?1|1 de enero|01 de enero)\b.*\b(?:31[./-]12|31 (?:de )?diciembre)")
# Members of the Government without a line in the list of a year in which they held office, checked against the cabinets of La Moncloa
MISSING = {2013: ["Interior"], 2018: ["Transición Ecológica"], 2019: ["Presidencia del Gobierno", "Asuntos Exteriores", "Justicia", "Cultura y Deporte"],
           2020: ["Presidencia del Gobierno", "Justicia", "Transportes", "Cultura y Deporte", "Consumo"], 2023: ["Universidades"]}
FULL_NAMES = {"Transición Ecológica": "TRANSICION ECOLOGICA", "Transportes": "TRANSPORTES MOVILIDAD", "Cultura y Deporte": "CULTURA DEPORTE"}
REAL_YEAR = 2025
LOWEST = 60_000
REGISTER = "2025-03-17"      # "Actualizado a 17/03/2025", on the page of the compensation register


def money(text: str) -> float | None:
    t = text.replace("€", "").strip()
    if re.fullmatch(r"[\d.]+,\d+", t):
        t = t.replace(".", "").replace(",", ".")
    return float(t) if re.fullmatch(r"\d+(?:\.\d+)?", t) else None


def capitals(text: str) -> str:
    return " ".join(re.sub(r"[^A-Z0-9 /().*]", " ", bienes.unicodedata.normalize("NFKD", text.upper()).encode("ascii", "ignore").decode()).split())


def repair(text: str) -> str:
    """Letters broken by old encodings ("Uni\u00a2n", "ENERG\u00cd\x8dA"). A new kind of them stops the build."""
    t = re.sub(r"[\w\ufffd]*\ufffd[\w\ufffd]*(?:/A)?", lambda m: BROKEN[m[0]], text)
    t = re.sub(r"(?<=\w)\u00ab(?=\w)", "ó", t.replace("Ã±", "ñ").replace("POL\u034dTICA", "POLÍTICA"))
    t = re.sub("[\x80-\x81\x83-\x9f]", "", t.translate(str.maketrans({"\u00a2": "ó", "\u00a1": "í", "\u00a4": "ñ", "\u00a3": "ú", "\x82": "é"})))
    if re.search(r"[^\w\s.,;:()/*\-–'\"ºª&+´`’“”«»°%€_|]", t):
        raise SystemExit(f"unknown character in {t!r}")
    return t


def label(text: str) -> str:
    """The post without seniority or dates, in normal case and with accents: "D.G. DE COMERCIO (8T)(*)" -> "Dirección General de Comercio"."""
    t = re.sub(r"\s+", " ", text).strip(' "')
    t = re.sub(r"(?i)\(?\s*\b\d{1,2} ?T\b(?: ?A[12]\b|,? \d ?T A2 y \d ?T E\b|\s*\*)*\)?\*?|\(?\bT ?\d{1,2}\*?\)?|\ba1\b", " ", t)
    t = re.sub(rf"(?i)\((?=[^)]*(?:\d|{MONTH}))[^)]*(?:\)|$)|[,.]? ?\b(?:desde|hasta|de) (?:el )?\d{{1,2}}(?:[./-]\d|º? de (?:{MONTH})| (?:{MONTH})).*$", " ", t)
    t = re.sub(r"\(\s*\**\s*\)|\*+|\(\s*\)|\bA-1(?: Y A-2)?\b|, E\.P\. ?E\b", " ", t, flags=re.I)
    t = re.sub(r"(?i)(embajadora?) en ([^-]+?) embajada.*", r"\1 en \2", re.sub(r"\s+", " ", t)).strip(" .,-(")
    letters = [c for c in t if c.isalpha()]
    if sum(c.isupper() for c in letters) > .6 * len(letters):
        return cargos.post(t)
    fixed = re.sub(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", lambda m: accent(m[0]), t)
    return fixed[:1].upper() + fixed[1:]


def accent(word: str) -> str:
    if word.isupper() and len(word) > 1:
        return word if word in cargos.KEEP or len(word) < 5 and word not in cargos.SMALL else cargos.word(word)
    word = re.sub(r"([cst])ion$", r"\1ión", word)
    right = cargos.ACCENTS.get(word.upper())
    return word if not right else right.lower() if word.islower() else right[:1] + right[1:].lower()


def kind(post: str, body: str) -> str:
    p, o = re.sub(r"^[^A-Z]+", "", capitals(post)), capitals(body)
    if re.match(r"PRESIDENTE DEL GOBIERNO\b", p):
        return "presidente"
    if o == "MUTUAS" or re.search(r"\bMUTUA\b|FREMAP|ASEPEYO|IBERMUTUA|UMIVALE|FRATERNIDAD|\bMAZ\b|MC MUTUAL|SOLIMAT|EGARSAT|MUTUALIA|MUTUAS", f"{p} {o}") and "MUTUALIDAD GENERAL" not in p + o:
        return "mutuas"
    if re.match(r"VICEPRESIDENT\S* .*(GOBIERNO|MINISTR)|VICEPRESIDENTE A\b|MINISTR[OA](/A)?\b", p) and not re.search(r"GABINETE|MINISTRO PLENI", p):
        return "ministros"
    if re.match(r"SECRETARI[OA](/A)? DE ESTADO\b", p):
        return "secretarios"
    if re.search(r"EMBAJADOR|REPRESENTANTE PERMANENTE|MISION DIPLOMATICA|CONSUL", p):
        return "embajadas"
    if re.search(r"DELEGAD[OA](/A)? DEL? (EL )?GOBIERNO|DELEGACION DEL GOBIERNO", p):
        return "delegaciones"
    if "GABINETE" in p:
        return "gabinetes"
    if re.match(r"SUBSECRETARI", p):
        return "subsecretarias"
    if re.match(r"SECRETARI[OA](/A)? GENERAL TECNIC|S(ECRETARI[OA])?\.? ?G(ENERAL)?\.? ?T", p):
        return "direcciones"
    if o.startswith(("MINISTERIO", "PRESIDENCIA DEL GOB")):
        return "subsecretarias" if re.match(r"SECRETARI|S\. ?GRAL", p) else "direcciones" if re.match(r"DIRECTOR|D\. ?G", p) else "otros"
    return "organismos"


def pay(year: int) -> list[dict]:
    """Lines of the list of a year. After a change of departments some posts come twice, under the old one and the new one: one is kept."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(RAW / f"retribuciones-{year}.xlsx").active
    cells = [[repair(str(c).strip()) if c is not None else "" for c in r] for r in ws.iter_rows(values_only=True)]
    if cells[0] != ["Alto Cargo", "Organismo", "Ministerio", "Retribución (€)", "Año"]:
        raise SystemExit(f"{year}: new columns {cells[0]}")
    rows, homes = [], defaultdict(Counter)
    for post, body, ministry, eur, y in cells[1:]:
        if eur == "nu" or not post and not eur:      # two headings of 2020 without an amount
            continue
        value = money(eur)
        if value is None or y != str(year):
            raise SystemExit(f"{year}: unreadable line {post!r} {eur!r} {y!r}")
        homes[post, value][ministry] += 1
        t = re.search(r"(?i)\b(\d{1,2}) ?T\b|\bT ?(\d{1,2})\b", post)
        group = kind(post, body)
        part = group != "embajadas" and value < LOWEST or not WHOLE.search(post) and (bool(PARTIAL.search(post)) or "**" in post and not ministry.startswith("Ministerio de Econom"))
        rows.append({"year": year, "text": post, "post": label(post), "body": "" if body == ministry else body, "ministry": ministry, "eur": value, "seniority": int(t[1] or t[2]) if t else None, "part": part,
                     "kind": group})
    pairs = Counter(frozenset(h) for h in homes.values() if len(h) == 2)
    out, seen = [], set()
    for r in rows:
        same = homes[r["text"], r["eur"]]
        main = max(same, key=lambda m: (same[m], m))
        # two ministers of different departments also share "Ministra" and pay: only departments that repeat several posts, or a word of their name
        renamed = r["ministry"] != main and (pairs[frozenset(same)] > 4 or bool(bienes.words(r["ministry"]) & bienes.words(main) - {"MINISTERIO"}))
        line = (r["text"], r["eur"], r["ministry"])
        # several members of a board share post and pay; for any other post an equal line is a repetition
        if renamed or line in seen and not re.match(r"(?i)consejer|vocal", r["text"]):
            continue
        seen.add(line)
        out.append(r)
    return out


def check_missing(lines: dict[int, list[dict]]) -> None:
    """The departments in MISSING have nobody at the top in the list, and no other department of the cabinets lacks its minister."""
    drop = {"MINISTRO", "MINISTRA", "GOBIERNO", "PORTAVOZ", "VICEPRESIDENTA", "VICEPRESIDENTE", "PRIMERA", "SEGUNDO", "SEGUNDA", "TERCERA", "CUARTA"}
    listed = bienes.cabinets()
    for year, rows in lines.items():
        has = [bienes.words(f"{r['text']} {r['ministry']}") for r in rows if r["kind"] == "ministros"]
        found = {"Presidencia del Gobierno"} if not any(r["kind"] == "presidente" for r in rows) else set()
        for i, (day, members) in enumerate(listed):
            end = listed[i + 1][0] if i + 1 < len(listed) else "9999"
            if day[:4] <= str(year) and end[:7] > f"{year}-01":
                for _, post in members:
                    need = bienes.words(post) - drop
                    if need != {"PRESIDENTE"} and max((len(need & w) / len(need) for w in has), default=0) == 0:
                        found |= {next((m for m in MISSING.get(year, []) if bienes.words(FULL_NAMES.get(m, m)) <= need), post)}
        extra = {"Transportes"} & set(MISSING.get(year, []))      # its name shares "Agenda" with another department of 2020
        if found | extra != set(MISSING.get(year, [])):
            raise SystemExit(f"{year}: without a minister in the list: {sorted(found)}; expected {MISSING.get(year)}")


def who(rows: list[dict], year: int) -> list[dict]:
    """Ministers of a year: pay of each line and who held the post, from the cabinets of La Moncloa."""
    listed = bienes.cabinets()
    posts: dict[str, list[str]] = defaultdict(list)
    for i, (day, members) in enumerate(listed):
        end = listed[i + 1][0] if i + 1 < len(listed) else "9999"
        if day[:4] <= str(year) and end[:7] > f"{year}-01":
            for name, post in members:
                post = re.sub(r"[;,]? y portavoz del Gobierno", "", post)       # the spokesperson changes without a new minister
                if name not in posts[post]:
                    posts[post].append(name)
    out = []
    for r in rows:
        if r["kind"] != "ministros":
            continue
        have = bienes.words(f"{r['text']} {r['ministry']}")
        score = lambda post: len(bienes.words(post) & have) / len(bienes.words(post))  # noqa: E731
        post = max(posts, key=score)
        if score(post) < .5:
            raise SystemExit(f"{year}: nobody for {r['text']} ({r['ministry']})")
        first = re.search(r"(?i)\b0?1 (?:de )?enero|\b0?1[./-]0?1\b", r["text"])
        out.append({"post": post, "names": posts[post] if len(posts[post]) == 1 else posts[post][:1] if first else posts[post][-1:], "eur": r["eur"], "seniority": r["seniority"], "part": r["part"]})
    if len({r["post"] for r in out}) != len(posts) - 1:
        raise SystemExit(f"{year}: ministers without a line: {set(posts) - {r['post'] for r in out}}")
    return sorted(out, key=lambda r: (-r["eur"], r["post"]))


def document(name: str) -> str:
    p = RAW / name
    if p.suffix == ".pdf":
        t = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    elif p.suffix == ".xlsx":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            t = "\n".join(" | ".join("" if c is None else str(c) for c in r) for ws in openpyxl.load_workbook(p, data_only=True) for r in ws.iter_rows(values_only=True))
    elif p.suffix == ".csv":
        t = p.read_text(encoding="latin-1")
    else:
        t = html.unescape(re.sub(r"<[^>]+>", " ", p.read_text(encoding="utf-8", errors="replace")))
    return re.sub(r"\s+", " ", re.sub("[\u200b\ufeff]", "", t))


def offices() -> list[dict]:
    """sueldos_fuentes.csv, once every figure has been found in its document."""
    texts: dict[str, str] = {}
    out = []
    with SOURCES.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            t = texts.setdefault(r["archivo"], document(r["archivo"]))
            gone = [p for p in r["prueba"].split("|") if p not in t]
            if gone:
                raise SystemExit(f"{r['archivo']}: {r['cargo']}: not in the document any more: {gone}")
            year = float(r["anual"]) if r["anual"] else float(r["mensual"]) * int(r["pagas"] or 14)
            out.append({"scope": r["ambito"], "office": r["cargo"], "year": int(r["anio"]), "month": float(r["mensual"]) if r["mensual"] else None, "payments": int(r["pagas"]) if r["pagas"] else None,
                        "eur": round(year, 2), "holder": r["titular"], "decree": r["nombramiento"], "doc": r["documento"], "url": r["fuente"], "note": r["nota"]})
    return out


def check_congress() -> None:
    """What the pages say about the resolution of the Bureau of Congress of 14 April 2026."""
    t = document("congreso-2025-111.pdf")
    for claim in ("la Cámara nunca ha facilitado información económica relativa a diputados de forma individualizada", "independientemente de otras consideraciones", "Desestimar, sobre la base de las consideraciones realizadas, el recurso"):
        if claim not in t:
            raise SystemExit(f"congreso-2025-111.pdf: not there: {claim}")


def series(name: str, wanted: str) -> dict[int, float]:
    data = json.loads((RAW / name).read_text(encoding="utf-8"))
    return {p["Anyo"]: p["Valor"] for s in data if s["Nombre"].strip() == wanted for p in s["Data"]}


def wages() -> dict:
    data = json.loads((RAW / "salario-ine-28191.json").read_text(encoding="utf-8"))
    regions = {m[1]: next(p["Valor"] for p in s["Data"] if p["Anyo"] == 2024) for s in data if (m := re.fullmatch(r"Ambos sexos\. (.+)\. Dato base\. Media\.", s["Nombre"].strip()))}
    get = lambda what: series("salario-ine-28191.json", f"Ambos sexos. Total Nacional. Dato base. {what}.")  # noqa: E731
    e = json.loads((RAW / "salario-eurostat.json").read_text(encoding="utf-8"))
    geo, time = e["dimension"]["geo"]["category"]["index"], e["dimension"]["time"]["category"]["index"]
    europe = {g: {t: e["value"].get(str(geo[g] * len(time) + time[t])) for t in time} for g in ("ES", "PT", "FR", "IE", "DE", "AT")}       # Eurostat has no figure for the Netherlands
    return {"fulltime": ley.full_time(), "mean": get("Media"), "median": get("Mediana"), "p90": get("Percentil 90"), "regions": regions, "europe": europe}


def leaving() -> list[dict]:
    """A total of 0 euros means one of two things, says the portal: waived if the last day has passed, being paid now if it has not. Read on the day of the last update."""
    if "Actualizado a 17/03/2025" not in document("portal-indemnizaciones.html"):
        raise SystemExit("the compensation register has been updated: REGISTER")
    out = []
    for r in sheet(RAW / "indemnizaciones.xlsx"):
        name, ministry, post, left, start, end, month, total = list(r.values())
        text = re.sub(r"\s+", " ", re.sub(r"(?i)^ex[ -]+", "", post)).strip(" .")
        out.append({"name": person(re.sub(r"\s+", " ", name)), "ministry": ministry, "post": text[:1].upper() + text[1:], "left": iso(left), "from": iso(start), "to": iso(end) if end else "",
                    "month": float(month), "total": float(total), "state": "" if float(total) or not end else "renunció" if iso(end) < REGISTER else "la cobraba"})
    return out


def quantiles(values: list[float]) -> dict:
    q = statistics.quantiles(values, n=4, method="inclusive")
    return {"n": len(values), "p25": round(q[0]), "median": round(q[1]), "p75": round(q[2]), "min": round(min(values)), "max": round(max(values))}


def officials() -> dict:
    """Everyone who took office in 2018-2025, from the notices printed as text: the last declaration of each person on arriving."""
    last: dict[str, dict] = {}
    for r in bienes.everyone():
        if r["notice"] >= "BOE-A-2019" and not r["left"] and not r.get("unreadable"):
            last[" ".join(sorted(bienes.words(r["name"])))] = r["v"]
    whole = list(last.values())
    assets, debts = [bienes.total(v) for v in whole], [v.get("pasivo") or 0 for v in whole]
    net = [a - d for a, d in zip(assets, debts)]
    return {"people": len(whole), "assets": quantiles(assets), "net": quantiles(net), "homes": quantiles([v.get("inmuebles") or 0 for v in whole]), "with_home": sum(bool(v.get("inmuebles")) for v in whole),
            "with_debt": sum(d > 0 for d in debts), "million": sum(a >= 1e6 for a in assets), "negative": sum(n < 0 for n in net)}


def published(notice: str) -> str:
    d = re.search(r"<fecha_publicacion>(\d{8})<", (RAW / f"{notice}.xml").read_text(encoding="utf-8"))[1]
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def months(a: str, b: str) -> int:
    """Whole months from one date (or month) to another."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def wealth() -> tuple[list[dict], list[dict]]:
    people = bienes.careers()
    rows = bienes.government(people)
    missing = bienes.gaps(people, rows)
    if missing != [("Antonio Camacho Vizcaíno", "2011-07", "in")]:
        raise SystemExit(f"arrivals or departures without a declaration: {missing}")
    seen: dict[str, list[int]] = defaultdict(list)
    for r in rows:
        seen[r["notice"]].append(months(r["date"], published(r["notice"])))
    notices = [{"id": n, "date": published(n), "members": len(seen[n]), "wait": round(statistics.median(seen[n])) if seen[n] else None, "longest": max(seen[n], default=None),
                "declarations": 1487 if n == bienes.SCANNED else len(bienes.old_layout(n) if n in bienes.OLD else bienes.new_layout(n)), "pictures": n == bienes.SCANNED}
               for n in (*bienes.OLD, bienes.SCANNED, *bienes.NEW)]
    pictures = re.findall(r'<img[^>]+src="([^"]+)"', (RAW / f"{bienes.SCANNED}.xml").read_text(encoding="utf-8"))
    out = []
    for k, p in enumerate(people):
        mine = sorted((r for r in rows if r["who"] == k), key=lambda r: (r["date"], r["left"]))
        out.append({"name": p["name"], "led": p["led"], "post": p["post"], "in_office": p["in_office"], "since": p["first"],
                    "rows": [{"notice": r["notice"], "date": r["date"], "left": r["left"], "post": r["post"] if r["post"] != r["post"].upper() else cargos.post(capitals(r["post"])), "assets": r["assets"], "debts": r["debts"],
                              **{a: r["v"].get(a) for a in (*bienes.ASSETS, "resto")}, "img": "https://www.boe.es" + pictures[r["page"] - 1] if r.get("page") else "", "inherited": bool(r.get("inherited"))} for r in mine]})
    return out, notices


def main() -> int:
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    lines = {y: pay(y) for y in YEARS}
    check_missing(lines)
    cpi = ley.prices(series("ipc-ine-50934.json", "Nacional. Índice general. Media anual."))
    real = lambda eur, year: round(eur * cpi[REAL_YEAR] / cpi[year], 2)  # noqa: E731
    boss = {y: round(sum(r["eur"] for r in rows if r["kind"] == "presidente"), 2) or None for y, rows in lines.items()}
    years = []
    for y, rows in lines.items():
        full = [r for r in rows if not r["part"]]
        ministers = [r["eur"] for r in full if r["kind"] == "ministros"]
        years.append({"year": y, "lines": len(rows), "full": len(full), "president": boss[y], "president_real": real(boss[y], y) if boss[y] else None,
                      "above": sum(r["eur"] > boss[y] for r in full) if boss[y] else None, "abroad": sum(r["kind"] == "embajadas" for r in full),
                      "above_abroad": sum(r["eur"] > boss[y] for r in full if r["kind"] == "embajadas") if boss[y] else None, "minister": statistics.mode(ministers) if len(ministers) > len(set(ministers)) else min(ministers, default=None),
                      "missing": MISSING.get(y, []),
                      "kinds": {k: quantiles(v) for k in KINDS if len(v := [r["eur"] for r in full if r["kind"] == k]) > 1}})
    latest = sorted(lines[REAL_YEAR], key=lambda r: (-r["eur"], r["post"]))
    rows = offices()
    check_congress()
    gone = leaving()
    people, notices = wealth()
    law = ley.scale()
    law += [{"year": y["year"], "president": y["president"], "vice": None, "minister": y["minister"], "secretary": None, "subsecretary": None, "law": "", "note": "Sin ley de presupuestos propia: lo que dice la lista del portal"} for y in years if y["year"] > law[-1]["year"]]
    posts, amounts = ley.split(lines, capitals)
    bonus = ley.summary(posts, amounts)
    last = max(ley.COMPARED)
    inside = defaultdict(list)
    for q in posts:
        if q["year"] == last and q["rank"] == "direcciones":
            inside[q["ministry"]].append(q["bonus"])
    equal = {}
    for y in ley.COMPARED:
        g = defaultdict(list)
        for q in posts:
            if q["year"] == y and q["rank"] == "direcciones":
                g[q["ministry"]].append(q["bonus"])
        g = [v for v in g.values() if len(v) > 2]
        equal[str(y)] = [len(g), sum((max(v) - min(v)) / statistics.median(v) < .05 for v in g)]
    data = {"retrieved": manifest["retribuciones-2025.xlsx"]["retrieved"][:10], "portal": PORTAL, "kinds": KINDS, "cpi": cpi, "real_year": REAL_YEAR, "years": years,
            "posts": [[r["post"], r["body"], r["ministry"], r["eur"], r["seniority"], int(r["part"]), r["kind"]] for r in latest], "ministers": who(lines[REAL_YEAR], REAL_YEAR), "offices": rows, "wages": wages(), "leaving": gone,
            "law": [[r[k] for k in ("year", "president", "vice", "minister", "secretary", "law", "note")] for r in law],
            "bonus": {"years": bonus, "last": last, "law": ley.LAWS[last], "equal": equal, "ministries": sorted(([m, len(v), round(statistics.median(v), 2), min(v), max(v)] for m, v in inside.items() if len(v) > 2), key=lambda r: -r[2])},
            "people": people, "notices": notices, "officials": officials()}
    SITE.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    yes = {True: "sí", False: "no"}
    write_csv(OPEN / "altos_cargos.csv", ["anio", "cargo", "organismo", "ministerio", "grupo", "retribucion_eur", "retribucion_eur_2025", "trienios", "parte_del_anio", "cobra_mas_que_el_presidente", "fuente"],
              [[r["year"], r["post"], r["body"], r["ministry"], KINDS[r["kind"]], f"{r['eur']:.2f}", f"{real(r['eur'], r['year']):.2f}", r["seniority"] if r["seniority"] is not None else "", yes[r["part"]],
                "" if boss[r["year"]] is None or r["part"] or r["kind"] == "presidente" else yes[r["eur"] > boss[r["year"]]], PORTAL.format(r["year"])] for y in reversed(YEARS) for r in lines[y]])
    scopes = {"senado": "Senado", "congreso": "Congreso", "casa-real": "Casa Real", "autonomias": "Presidencias autonómicas"}
    write_csv(OPEN / "cargos_electos.csv", ["ambito", "cargo", "titular", "anio", "cuantia_mensual_eur", "pagas_al_anio", "cuantia_anual_eur", "nota", "documento", "fuente", "nombramiento"],
              [[scopes[r["scope"]], r["office"], r["holder"], r["year"], f"{r['month']:.2f}" if r["month"] else "", r["payments"] or "", f"{r['eur']:.2f}" if r["payments"] or not r["month"] else "", r["note"], r["doc"], r["url"],
                f"https://www.boe.es/buscar/doc.php?id={r['decree']}" if r["decree"] else ""] for r in rows if r["scope"] in scopes])
    write_csv(OPEN / "jefes_de_gobierno.csv", ["pais", "anio", "cuantia_mensual_eur", "cuantia_anual_eur", "nota", "documento", "fuente"],
              [["España", REAL_YEAR, "", f"{boss[REAL_YEAR]:.2f}", "", "Retribuciones de altos cargos (Portal de la Transparencia)", PORTAL.format(REAL_YEAR)]]
              + [[r["office"], r["year"], f"{r['month']:.2f}" if r["month"] else "", f"{r['eur']:.2f}", r["note"], r["doc"], r["url"]] for r in rows if r["scope"] == "europa"])
    write_csv(OPEN / "indemnizaciones.csv", ["nombre", "cargo", "ministerio", "cese", "inicio", "fin", "cuantia_mensual_eur", "total_percibido_eur", "situacion"],
              [[r["name"], r["post"], r["ministry"], r["left"], r["from"], r["to"], f"{r['month']:.2f}" if r["month"] else "", f"{r['total']:.2f}" if r["total"] else "", r["state"]] for r in gone])
    cell = lambda v: "" if v is None else f"{v:.2f}"  # noqa: E731
    names = {"president": "Presidente del Gobierno", "vice": "Vicepresidente del Gobierno", "minister": "Ministro", "secretary": "Secretario de Estado", "subsecretary": "Subsecretario"}
    write_csv(OPEN / "sueldos_por_ley.csv", ["anio", "cargo", "retribucion_eur", "retribucion_eur_2025", "ley", "nota", "fuente"],
              [[r["year"], name, f"{r[k]:.2f}", f"{real(r[k], r['year']):.2f}", r["law"], r["note"], f"https://www.boe.es/buscar/doc.php?id={r['law']}" if r["law"] else PORTAL.format(r["year"])] for r in reversed(law) for k, name in names.items() if r[k]])
    ranks = {"secretarios": "Secretaría de Estado", "subsecretarias": "Subsecretaría", "direcciones": "Dirección general"}
    write_csv(OPEN / "plus_altos_cargos.csv", ["anio", "cargo", "ministerio", "rango", "retribucion_eur", "fijado_por_ley_eur", "trienios_eur", "productividad_calculada_eur", "ley"],
              [[q["year"], q["post"], q["ministry"], ranks[q["rank"]], *(f"{q[k]:.2f}" for k in ("eur", "fixed", "seniority", "bonus")), ley.LAWS[q["year"]]] for q in sorted(posts, key=lambda q: (-q["year"], list(ranks).index(q["rank"]), -q["eur"]))])
    write_csv(OPEN / "patrimonio_gobierno.csv", ["nombre", "gobierno", "cargo", "motivo", "fecha", "inmuebles_eur", "cuentas_eur", "valores_negociados_eur", "valores_no_negociados_eur", "seguros_eur", "otros_eur",
                                                 "resto_sin_desglose_eur", "total_activo_eur", "deudas_eur", "patrimonio_neto_eur", "publicado", "fuente"],
              [[p["name"], p["led"], r["post"], "cese" if r["left"] else "nombramiento", r["date"], *(cell(r[a]) for a in (*bienes.ASSETS, "resto")), f"{r['assets']:.2f}", f"{r['debts']:.2f}",
                f"{r['assets'] - r['debts']:.2f}", next(n["date"] for n in notices if n["id"] == r["notice"]), r["img"] or f"https://www.boe.es/diario_boe/txt.php?id={r['notice']}"] for p in people for r in p["rows"]])
    y = years[-1]
    print(f"{sum(map(len, lines.values()))} pay lines, {y['above']} of {y['full'] - 1} above the president in {y['year']}, {len(rows)} offices, {len(gone)} compensations, "
          f"{sum(len(p['rows']) for p in people)} declarations of {sum(bool(p['rows']) for p in people)} members of the Government")
    print(f"{SITE.relative_to(ROOT)}: {SITE.stat().st_size:,} bytes; " + ", ".join(f"{p.name} {p.stat().st_size:,}" for p in sorted(OPEN.glob("*.csv"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
