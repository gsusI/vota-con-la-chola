#!/usr/bin/env python3
"""Builds the data behind /deberes-incumplidos/ from the raw files that deberes_fetch.py downloads.

    .venv-integridad/bin/python etl/integridad_es/deberes_build.py

Writes ui/site/radar/data/deberes.json (what the pages read), ui/site/public/datos/deberes/*.csv (open data) and
ui/site/radar/data/deberes-catalogo.json (what each column means, from deberes_catalog.py). Every parser checks its own totals against the ones printed in the official file and stops the build when they differ.
"""
from __future__ import annotations

import calendar
import collections
import csv
import datetime as dt
import functools
import html
import json
import re
import statistics
import subprocess
import unicodedata
from pathlib import Path

import deberes_catalog as catalog

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/deberes"
OUT = ROOT / "ui/site/radar/data/deberes.json"
CSV = ROOT / "ui/site/public/datos/deberes"
DEMOCRACY = ROOT / "ui/site/public/visualizaciones/data/democracia.json"

REGIONS = {"01": "Andalucía", "02": "Aragón", "03": "Asturias", "04": "Illes Balears", "05": "Canarias", "06": "Cantabria", "07": "Castilla y León",
           "08": "Castilla-La Mancha", "09": "Cataluña", "10": "Comunitat Valenciana", "11": "Extremadura", "12": "Galicia", "13": "Madrid", "14": "Murcia",
           "15": "Navarra", "16": "País Vasco", "17": "La Rioja", "18": "Ceuta", "19": "Melilla"}
KEYS = (("andaluc", "01"), ("aragon", "02"), ("asturias", "03"), ("balear", "04"), ("canarias", "05"), ("cantabria", "06"), ("leon", "07"), ("mancha", "08"),
        ("catal", "09"), ("valencia", "10"), ("extremadura", "11"), ("galicia", "12"), ("madrid", "13"), ("murcia", "14"), ("navarra", "15"), ("vasco", "16"),
        ("euskadi", "16"), ("rioja", "17"), ("ceuta", "18"), ("melilla", "19"))
ELI_CODE = {"an": "01", "ar": "02", "as": "03", "ib": "04", "cn": "05", "cb": "06", "cl": "07", "cm": "08", "ct": "09", "vc": "10", "ex": "11", "ga": "12", "md": "13",
            "mc": "14", "nc": "15", "pv": "16", "ri": "17"}
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def plain(v) -> str:
    s = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def region(v) -> str | None:
    """INE code of a region written in any of the official spellings; "CM" for the files that merge Ceuta and Melilla."""
    t = plain(v)
    return "CM" if "ceuta" in t and "melilla" in t else next((c for k, c in KEYS if k in t), None)


def number(v) -> float | None:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return None if v != v else float(v)
    return None


def spanish(s: str) -> float | None:
    """'1.234,5' -> 1234.5; '-' -> None."""
    s = s.strip()
    return None if s in ("-", "") else float(s.replace(".", "").replace(",", "."))


def check(ok: bool, what: str) -> None:
    if not ok:
        raise SystemExit(f"check failed: {what}")


def near(a: float, b: float, tol: float = 0.5) -> bool:
    return abs(a - b) <= tol


@functools.cache
def sheets(path: Path) -> dict[str, list[list]]:
    """Every sheet as rows of cells, for .xls and .xlsx. Each book is read once."""
    if path.suffix == ".xls":
        import xlrd
        book = xlrd.open_workbook(path)
        return {s.name: [[(c.value if c.value != "" else None) for c in s.row(i)] for i in range(s.nrows)] for s in book.sheets()}
    import openpyxl
    book = openpyxl.load_workbook(path, data_only=True, read_only=True)
    return {w.title: [list(r) for r in w.iter_rows(values_only=True)] for w in book.worksheets}


def pdf_text(path: Path) -> str:
    for exe in ("/opt/homebrew/bin/pdftotext", "pdftotext"):
        try:
            return subprocess.run([exe, "-layout", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        except FileNotFoundError:
            continue
    raise SystemExit("pdftotext (poppler) is needed")


# --- dependency -------------------------------------------------------------------------------------------------------

def region_rows(rows: list[list]) -> tuple[dict[str, list], list | None]:
    """Rows of the territories (17 regions, and Ceuta and Melilla apart or in one row) and the total row."""
    got, total = {}, None
    for r in rows:
        label = next((c for c in r if isinstance(c, str) and c.strip()), None)
        if label is None or not any(number(c) is not None for c in r):
            continue
        code = region(label)
        if code and code not in got:
            got[code] = r
        elif plain(label).startswith("total") and total is None and got:
            total = r
            break
    return got, total


def find_table(book: dict[str, list[list]], title: str) -> tuple[str, list[list]]:
    rx = re.compile(title)
    for name, rows in book.items():
        text = " ".join(plain(c) for r in rows[:9] for c in r if isinstance(c, str))
        if rx.search(text) and len(region_rows(rows)[0]) >= 18:
            return name, rows
    raise SystemExit(f"no table like {title}")


def column(rows: list[list], pattern: str, nth: int = 0) -> int:
    rx, hits = re.compile(pattern), []
    for r in rows[:16]:
        hits += [i for i, c in enumerate(r) if isinstance(c, str) and rx.search(plain(c)) and len(plain(c)) < 90]
        if len(hits) > nth:
            return hits[nth]
    raise SystemExit(f"no column like {pattern}")


def value_at(r: list, col: int) -> float:
    """The first number at or after a header column (headers and numbers are not always in the same cell)."""
    for c in r[col:col + 3]:
        v = number(c)
        if v is not None:
            return v
    raise SystemExit(f"no number at column {col}: {r}")


def saad_book(path: Path) -> dict[str, dict[str, float]]:
    """{region or 'ES': applications, resolutions, with right, with benefit} of one monthly workbook."""
    book = sheets(path)
    _, a = find_table(book, r"([12]\.4\.? (dictamenes|resoluciones)|[23]\.1\. resoluciones de grado) situacion")
    _, b = find_table(book, r"([12]\.7\.? personas beneficiarias y prestaciones|3\.1\. personas con resolucion de pia y prestaciones|4\.1\. personas con resolucion de pia y prestaciones\. todos)")
    ca = {"applications": column(a, r"^solicitudes"), "graded": column(a, r"^(dicta-?\s*menes|resolu-?\s*ciones)( de grado)?$"), "right": column(a, r"con derecho")}
    cb = column(b, r"^personas (beneficia-?\s*rias con|con resol)")
    out = {}
    ra, ta = region_rows(a)
    rb, tb = region_rows(b)
    check(set(REGIONS) - {"18", "19"} <= set(ra) & set(rb) and ta is not None and tb is not None, f"{path.name}: 17 regions and a total")
    for code, r in [*ra.items(), ("ES", ta)]:
        out[code] = {k: value_at(r, c) for k, c in ca.items()}
    for code, r in [*rb.items(), ("ES", tb)]:
        if code not in out:   # one table merges the two cities and the other does not
            check(code == "CM", f"{path.name}: unexpected territory {code}")
            out["CM"] = {k: out["18"][k] + out["19"][k] for k in ca}
            del out["18"], out["19"]
        out[code]["benefit"] = value_at(r, cb)
    for k in ("applications", "graded", "right", "benefit"):
        check(near(sum(v[k] for c, v in out.items() if c != "ES"), out["ES"][k], 2), f"{path.name}: the regions add up to the total of {k}")
    for v in out.values():
        v["wait_grade"], v["wait_benefit"] = v["applications"] - v["graded"], v["right"] - v["benefit"]
    return out


NUMS = lambda r: [v for v in map(number, r) if v is not None]  # noqa: E731


def saad_days(book: dict[str, list[list]]) -> dict[str, list[float]]:
    """{region: [mean days to the grade, from the grade to the benefit, from the application to the benefit, benefits decided]} in 12 months."""
    rows, total = region_rows(book["9TiempoEspera"])
    out = {}
    for code, r in [*rows.items(), ("ES", total)]:
        n = NUMS(r)
        out[code] = [round(n[1], 1), round(n[3], 1), round(n[5], 1), int(n[4]), int(n[0])]
    return out


def dependency() -> dict:
    files = sorted((RAW / "imserso").glob("saad-*.xls*"))
    series, days, merged = [], {}, ""
    for path in files:
        cut = path.stem[5:]
        got = saad_book(path)
        if "18" in got:   # older files merge the two cities: the series always does
            got["CM"] = {k: got["18"][k] + got["19"][k] for k in got["18"]}
        else:
            merged = cut
        series.append([cut, {c: [int(v["wait_grade"]), int(v["wait_benefit"]), int(v["applications"])] for c, v in got.items() if c not in ("18", "19")}])
        if cut >= "2023-06":
            days[cut] = saad_days(sheets(path))
    last, book = got, sheets(files[-1])
    parts = {n: region_rows(book[n]) for n in ("10pendResol", "10pendPrest", "10pend", "12BenefEfect", "20pobl", "25solaltabaja")}
    pick = lambda n, c: NUMS(parts[n][0][c] if c != "ES" else parts[n][1])  # noqa: E731
    now = {}
    check(sum(pick("25solaltabaja", c)[1] for c in REGIONS) == pick("25solaltabaja", "ES")[1] > 1000, "new applications of the month add up")
    for c in [*REGIONS, "ES"]:
        g, p, b, e, pop, new = (pick(n, c) for n in parts)
        v = last[c]
        check(near(g[0], v["wait_grade"], 1) and near(p[0], v["wait_benefit"], 1), f"pending of {c} in two sheets")
        check(near(g[5] + p[5], b[5], 1), f"six months or more of {c}")
        d = days[cut][c]
        now[c] = {"applications": int(v["applications"]), "right": int(v["right"]), "benefit": int(v["benefit"]), "wait_grade": int(v["wait_grade"]), "wait_benefit": int(v["wait_benefit"]),
                  "over6_grade": int(g[5]), "over6_benefit": int(p[5]), "under6_grade": int(g[3]), "excluded": int(g[1] + p[1]), "unpaid": int(e[3]), "pop": int(pop[0]), "new_month": int(new[1]), "days_grade": d[0], "days_benefit": d[1], "days": d[2], "decided": d[3], "graded_year": d[4]}
    heads = [r for r in book["20pobl"][:14]]
    c65, c80 = column(heads, r"^poblacion de 65 a 79"), column(heads, r"^poblacion de 80")
    for c in now:
        r = parts["20pobl"][0][c] if c != "ES" else parts["20pobl"][1]
        now[c]["pop65"] = int(value_at(r, c65) + value_at(r, c80))
    deaths = {}
    for path in sorted((RAW / "imserso").glob("fallecidas-*.xlsx")):
        year, month = path.stem.split("-")[1:]
        table = next(rows for n, rows in sheets(path).items() if "ccaa" in plain(n))
        head = " ".join(plain(x) for r in table[:8] for x in r if isinstance(x, str))
        check(f"enero a {MONTHS[int(month) - 1]} {year}" in head, f"{path.name}: period of the table")
        rows, total = region_rows(table)
        for c, r in [*rows.items(), ("ES", total)]:
            n = NUMS(r)[-12:]   # 0 deaths, 1 not assessed, 2 with a grade, 3 with the right, 5 with a benefit, 7 waiting for it
            check(near(n[0], n[1] + n[2], 1) and near(n[3], n[5] + n[7], 1), f"{path.name}: {c} adds up")
            deaths.setdefault(c, {})[year] = [int(n[1]), int(n[7]), int(month)]
    return {"cut": cut, "now": now, "series": series, "days": days, "deaths": deaths, "merged_to": merged}


# --- European Union ---------------------------------------------------------------------------------------------------

STATES = {"AT": "Austria", "BE": "Bélgica", "BG": "Bulgaria", "CY": "Chipre", "CZ": "Chequia", "DE": "Alemania", "DK": "Dinamarca", "EE": "Estonia", "EL": "Grecia", "ES": "España",
          "FI": "Finlandia", "FR": "Francia", "HR": "Croacia", "HU": "Hungría", "IE": "Irlanda", "IT": "Italia", "LT": "Lituania", "LU": "Luxemburgo", "LV": "Letonia", "MT": "Malta",
          "NL": "Países Bajos", "PL": "Polonia", "PT": "Portugal", "RO": "Rumanía", "SE": "Suecia", "SI": "Eslovenia", "SK": "Eslovaquia"}
POLICY = {"Environment": "Medio ambiente", "Financial Stability, Financial Services and Capital Markets Union": "Banca y mercados financieros", "Justice and Consumers": "Justicia y consumo",
          "Taxation and Customs Union": "Impuestos y aduanas", "Employment, Social Affairs and Inclusion": "Empleo y derechos sociales", "Energy": "Energía", "Mobility and Transport": "Transporte",
          "Migration and Home Affairs": "Interior y migración", "Internal Market, Industry, Entrepreneurship and SMEs": "Mercado interior e industria", "Climate Action": "Clima",
          "Communications Networks, Content and Technology": "Telecomunicaciones y digital", "Maritime Affairs and Fisheries": "Pesca", "Health and Food Safety": "Salud y alimentos",
          "Agriculture and Rural Development": "Agricultura", "Competition": "Competencia", "Education, Youth, Sport and Culture": "Educación y cultura", "Defence Industry and Space": "Defensa y espacio",
          "Eurostat": "Estadística", "Budget": "Presupuesto", "Secretariat-General": "Secretaría General", "Regional and Urban Policy": "Política regional", "Trade": "Comercio",
          "Economic and Financial Affairs": "Economía"}


KIND = {"Non-communication of transposition measures for directives": "directiva sin transponer a tiempo", "Non-conformity of transposition for directives": "directiva mal transpuesta",
        "Bad application of directives": "directiva mal aplicada", "Bad application of regulations, Treaties and decisions": "tratados, reglamentos o decisiones"}


def eu_day(s: str) -> str:
    d, m, y = s.split("/")
    return f"{y}-{int(m):02d}-{int(d):02d}"


def stage(kinds: list[str]) -> str:
    """How far a case has gone, from the decisions of the Commission (the highest step ever taken)."""
    t = " | ".join(kinds).lower()
    if re.search(r"art\.? ?260 tfeu|art\.? ?228 ec", re.sub(r"260\(3\)", "", t)):
        return "sentencia sin cumplir"
    if "referral to court" in t:
        return "ante el Tribunal"
    if "reasoned opinion" in t:
        return "dictamen motivado"
    return "carta de emplazamiento"


def infringements(today: str) -> dict:
    states, spain, yearly = [], [], {}
    for ms, name in STATES.items():
        doc = json.loads((RAW / f"infr/{ms}.json").read_text(encoding="utf-8"))
        recs = doc["records"]
        check(len(recs) == doc["totalRows"], f"{ms}: every case downloaded")
        active = [r for r in recs if r["activeInfringementCase"] == "Yes"]
        spans = []
        for r in recs:
            days = sorted(eu_day(d["decisionDate"]) for d in r["decisions"])
            closed = [eu_day(d["decisionDate"]) for d in r["decisions"] if d["decisionType"].startswith("Closing")]
            if days:
                spans.append((days[0], None if r["activeInfringementCase"] == "Yes" else (max(closed) if closed else days[-1])))
        for y in range(2005, int(today[:4]) + 1):
            end = min(f"{y}-12-31", today)
            yearly.setdefault(y, {})[ms] = [sum(1 for a, b in spans if a <= end and (b is None or b > end)), sum(1 for a, _ in spans if a[:4] == str(y))]
        ages = [(dt.date.fromisoformat(today) - dt.date.fromisoformat(min(eu_day(d["decisionDate"]) for d in r["decisions"]))).days / 365.25 for r in active]
        late = sum(1 for r in active if "non-communication" in r["caseType"].lower())
        fined = json.loads((RAW / f"infr/multas-{ms}.json").read_text(encoding="utf-8"))["records"]
        states.append({"ms": ms, "fined": len(fined), "fined_active": sum(1 for r in fined if r["activeInfringementCase"] == "Yes"), "name": name, "active": len(active), "total": len(recs), "late": late, "age": round(statistics.mean(ages), 2), "age_median": round(statistics.median(ages), 2),
                       "old": sum(1 for a in ages if a >= 5), "art260": sum(1 for r in active if stage([d["decisionType"] for d in r["decisions"]]) == "sentencia sin cumplir"),
                       "court": sum(1 for r in active if stage([d["decisionType"] for d in r["decisions"]]) in ("sentencia sin cumplir", "ante el Tribunal"))})
        check(yearly[int(today[:4])][ms][0] == len(active), f"{ms}: active today by dates and by flag")
        if ms == "ES":
            for r in active:
                ds = sorted(r["decisions"], key=lambda d: eu_day(d["decisionDate"]))
                spain.append({"id": r["infringementNumber"], "title": re.sub(r"\s+", " ", r["title"]).strip(), "policy": POLICY[r["leadDg"]],
                              "kind": KIND[r["caseType"]],
                              "opened": eu_day(ds[0]["decisionDate"]), "last": eu_day(ds[-1]["decisionDate"]), "last_step": ds[-1]["decisionType"],
                              "stage": stage([d["decisionType"] for d in ds])})
    spain.sort(key=lambda r: r["opened"])
    return {"states": states, "spain": spain, "yearly": {y: v for y, v in yearly.items()}}


FINES = [
    {"case": "C-205/17", "what": "Aguas residuales sin depurar en pueblos y ciudades", "judgment": "2018-07-25", "lump": 12_000_000, "penalty": "10.950.000 € por semestre, 3.130.872,85 € desde 2022",
     "paid": 71_725_687.35, "paid_note": "hasta septiembre de 2022: 12 millones y seis pagos semestrales", "active": True,
     "url": "https://curia.europa.eu/jcms/upload/docs/application/pdf/2018-07/cp180120es.pdf",
     "paid_url": "https://www.miteco.gob.es/content/dam/miteco/es/prensa/220926ndplamejoraenladepuracionenlosnucleosurbanosrebajaaunterciolamultaqueespanadebepagaralace_tcm30-545755.pdf"},
    {"case": "C-184/11", "what": "Ayudas fiscales ilegales en el País Vasco sin recuperar", "judgment": "2014-05-13", "lump": 30_000_000, "penalty": "", "paid": None, "active": False,
     "url": "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:62011CJ0184"},
    {"case": "C-658/19", "what": "Directiva de protección de datos policiales sin transponer", "judgment": "2021-02-25", "lump": 15_000_000, "penalty": "89.000 € por día hasta transponerla", "paid": 23_099_000,
     "paid_note": "15 millones y 8.099.000 € de multa por días, según el real decreto-ley que puso fin al retraso", "active": False,
     "url": "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:62019CJ0658", "paid_url": "https://www.boe.es/buscar/doc.php?id=BOE-A-2021-17910"},
    {"case": "C-610/10", "what": "Ayudas ilegales al grupo Magefesa sin recuperar", "judgment": "2012-12-11", "lump": 20_000_000, "penalty": "50.000 € por día hasta cumplir la primera sentencia", "paid": None, "active": False,
     "url": "https://curia.europa.eu/jcms/upload/docs/application/pdf/2012-12/cp120162es.pdf"},
    {"case": "C-70/24", "what": "Directiva de conciliación de la vida familiar y laboral sin transponer del todo", "judgment": "2025-08-01", "lump": 6_832_000, "penalty": "19.700 € por día si el retraso seguía", "paid": None, "active": True,
     "url": "https://eur-lex.europa.eu/eli/C/2025/5184/oj/spa"},
    {"case": "C-388/16", "what": "Estiba en los puertos sin liberalizar", "judgment": "2017-07-13", "lump": 3_000_000, "penalty": "", "paid": None, "active": False,
     "url": "https://curia.europa.eu/jcms/upload/docs/application/pdf/2017-07/cp170077es.pdf"},
]


def fines() -> dict:
    """The amounts are typed above from the documents; this checks each of them against the downloaded text."""
    text = {n: re.sub(r"\s+", " ", pdf_text(RAW / n)) for n in ("curia-c-205-17.pdf", "curia-c-610-10.pdf", "curia-c-388-16.pdf", "miteco-2022-09-26.pdf")}
    xml = {n: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", (RAW / n).read_text(encoding="utf-8", errors="replace")))) for n in ("BOE-A-2020-3938.xml", "BOE-A-2021-17910.xml")}
    need = [("curia-c-205-17.pdf", ("12 millones", "10 950 000 euros")), ("curia-c-610-10.pdf", ("20 millones de euros", "50.000 euros")), ("curia-c-388-16.pdf", ("tres millones de euros",)),
            ("miteco-2022-09-26.pdf", ("59.725.687,35", "71.725.687,35", "3.130.872,85"))]
    for name, words in need:
        for w in words:
            check(w in text[name], f"{name}: {w}")
    check("10.355.519,67 euros" in xml["BOE-A-2020-3938.xml"] and "15 millones de euros en concepto de suma a tanto alzado más 8.099.000 euros" in xml["BOE-A-2021-17910.xml"], "fines in the gazette")
    for name, words in (("c-184-11.html", ("13 de mayo de 2014", "suma a tanto alzado de 30 millones de euros")), ("c-658-19.html", ("25 de febrero de 2021", "15000000 de euros", "multa coercitiva diaria de 89000 euros"))):
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", (RAW / name).read_text(encoding="utf-8", errors="replace"))))
        for w in words:
            check(w in t, f"{name}: {w}")
    return {"rows": FINES, "lump": sum(f["lump"] for f in FINES), "proven": round(sum(f["paid"] or f["lump"] for f in FINES), 2)}


# --- recovery money held back or cut ----------------------------------------------------------------------------------

FUNDS = [   # commitments of the recovery plan the Commission found unmet: held back on, amount, decision; settled on, amount cut for good, decision
    {"what": "Reducir los contratos temporales del sector público y castigar su abuso", "mark": "hito 144", "payment": 1, "held_on": "2025-07-07", "held": 626_615_891, "held_doc": "c-2025-4643", "end_on": "2026-11-30", "cut": 626_615_891, "end_doc": "c-2026-8813"},
    {"what": "Reforma fiscal con subida del impuesto del gasóleo", "mark": "hito 388", "payment": 5, "held_on": "2025-07-31", "held": 475_322_517, "held_doc": "c-2025-5442", "end_on": "2026-08-03", "cut": 197_971_828, "end_doc": "c-2026-5646"},
    {"what": "Proyectos digitales de comunidades y ayuntamientos", "mark": "hito 167", "payment": 5, "held_on": "2025-07-31", "held": 25_025_731, "held_doc": "c-2025-5442", "end_on": "2026-08-03", "cut": 0, "end_doc": "c-2026-5643"},
    {"what": "Programa Agentes del Cambio, de ayuda digital a empresas", "mark": "objetivo 201", "payment": 4, "held_on": "2024-07-19", "held": 158_127_095, "held_doc": "c-2024-5185", "end_on": "2025-07-31", "cut": 0, "end_doc": "c-2025-5438"},
    {"what": "Formación profesional bilingüe, teleasistencia y proyectos para colectivos vulnerables", "mark": "objetivos 301, 322 y 346", "payment": 6, "held_on": "2026-08-03", "held": 537_135_759, "held_doc": "c-2026-5647", "end_on": None, "cut": None, "end_doc": None},
    {"what": "Seis compromisos del último pago", "mark": "sin detallar", "payment": 7, "held_on": "2026-12-11", "held": 1_518_634_979, "held_doc": "c-2026-9555", "end_on": None, "cut": None, "end_doc": None},
]
GRANTS = 79_854_183_024   # non-repayable support assigned to Spain


def funds() -> dict:
    """The amounts are typed above from the decisions; this checks each of them against the downloaded text."""
    text = {p.stem: re.sub(r" EN \d+ EN ", " ", re.sub(r"\s+", " ", pdf_text(p))) for p in sorted((RAW / "fondos").glob("*.pdf"))}
    euros = lambda n: "EUR " + f"{n:,}".replace(",", " ")  # noqa: E731
    spoken = lambda iso: f"{int(iso[8:])}.{int(iso[5:7])}.{iso[:4]}"  # noqa: E731
    for f in FUNDS:
        t = text[f["held_doc"]]
        if f["payment"] == 7:   # the last payment has no suspension of its own: the Commission stopped the clock with a letter of 11 December
            check("through its communication of 11 December 2026, the Commission communicated its decision to suspend the time limit for the payment of an amount of " + euros(f["held"]) in t and "6 out of the 130 milestones and targets" in t, "last payment")
            continue
        check(spoken(f["held_on"]) in t[:200] and euros(f["held"]) in t, f"{f['held_doc']}: {f['held']}")
        for n in re.findall(r"\d+", f["mark"]):
            check(re.search(rf"(?:milestone|target) {n}\b", t) is not None, f"{f['held_doc']}: {n}")
        if f["end_doc"]:
            check(spoken(f["end_on"]) in text[f["end_doc"]][:200] and (not f["cut"] or f"shall be reduced by {euros(f['cut'])}" in text[f["end_doc"]]), f"{f['end_doc']}: {f['cut']}")
    row = {f["mark"]: f for f in FUNDS}
    check(f"The payment of {euros(row['hito 388']['held'] + row['hito 167']['held'])} from the fifth instalment" in text["c-2025-5442"], "both commitments of the fifth payment")
    check(f"for an additional amount of {euros(row['hito 388']['held'] - row['hito 388']['cut'] + row['hito 167']['held'])}, should be authorised" in text["c-2026-5643"], "what was released of the fifth payment")
    check(f"for an additional amount of {euros(row['objetivo 201']['held'])}, should be authorised" in text["c-2025-5438"], "what was released of the fourth payment")
    check(euros(GRANTS) in text["c-2026-5647"], "grants assigned to Spain")
    check("the rate reported by Spain, 32.78 % in January 2026" in text["c-2026-8813"] and "do not, in themselves, demonstrate the entry into force of effective provisions penalising the abusive use of fixed-term contracts" in text["c-2026-8813"], "reasons of the cut")
    note = re.sub(r"\s+", " ", pdf_text(RAW / "nota-temporalidad-2026-06-30.pdf"))
    for w in ("Madrid, 30 de junio de 2026", "que concentran el problema de la alta temporalidad, con una tasa del 40% frente al 4,7% en la Administración General del Estado", "en los sectores de Educación y Sanidad, competencia de las CCAA, asciende al 40% y 43%, respectivamente"):
        check(w in note, f"note of the ministry: {w}")
    return {"rows": [{**f, "held_url": f"fondos/{f['held_doc']}.pdf", "end_url": f"fondos/{f['end_doc']}.pdf" if f["end_doc"] else None} for f in FUNDS], "cut": sum(f["cut"] or 0 for f in FUNDS), "grants": GRANTS,
            "temporary": {"sent": 32.78, "month": "2026-01", "regions": 40, "state": 4.7, "schools": 40, "health": 43, "date": "2026-06-30"}}


# --- supplier payment -------------------------------------------------------------------------------------------------

def payment() -> dict:
    book = sheets(RAW / "pmp-series.xlsx")
    is_month = lambda c: isinstance(c, str) and re.fullmatch(r"\d{4} ?- ?\d\d", c.strip())  # noqa: E731

    def table(name: str) -> tuple[list[str], list[tuple[str, str, list]]]:
        """Months and rows (code, name, values); the month labels change format in 2019-07."""
        rows = book[name]
        head = next(r for r in rows if sum(1 for c in r if is_month(c)) > 20)
        cols = [(i, c.replace(" ", "")) for i, c in enumerate(head) if is_month(c)]
        out = []
        for r in rows:
            vals = [None if number(r[i]) is None else round(number(r[i]), 2) for i, _ in cols]
            if any(v is not None for v in vals):
                out.append((str(r[0] or ""), plain(r[1]), vals))
        return [m for _, m in cols], out

    months, level = table("Tabla 1")
    m2, central = table("Tabla 2.5")
    m4, by_region = table("Tabla 4.5")
    check(months == m2 == m4 and months[0] == "2018-04" and len(months) == len(set(months)), "months of the payment tables")
    y, m = map(int, months[-1].split("-"))
    check(len(months) == (y - 2018) * 12 + m - 3, "no month missing in the payment series")
    first = lambda rows, name: next(v for _, n, v in rows if n == name)  # noqa: E731
    regions = {region(n): v for c, n, v in by_region if c.startswith("S.1312-")}
    check(len(regions) == 17, "17 regions in the payment table")
    money = {}
    for key, tab in (("paid", "Tabla 4.2 "), ("pending", "Tabla 4.4")):   # titled "miles €" but the figures are euros
        ms, rows = table(tab)
        check(ms == months, f"months of {tab}")
        money[key] = {"ES" if c == "S.1312" else region(n): v for c, n, v in rows if c.startswith("S.1312")}
        t = money[key]
        check(near(sum(v[-1] or 0 for c, v in t.items() if c != "ES"), t["ES"][-1], 2000), f"{key} adds up to the regional total")
    return {"months": months, "central": first(level, "administracion central"), "state": first(central, "estado"), "all_regions": first(level, "administracion regional"),
            "social": first(level, "fondos de la seguridad social"), "regions": regions, "pending": {c: v[-1] for c, v in money["pending"].items()},
            "paid12": {c: round(sum(x or 0 for x in v[-12:]), 2) for c, v in money["paid"].items()}}


# --- budgets ----------------------------------------------------------------------------------------------------------

NOT_BUDGET = re.compile(r"correcci|modific|cr[eé]dito|medidas|suplement|cierre|reforma|pr[oó]rroga|acompa[nñ]amiento|retribuci|liquidaci", re.I)
LATE_CATALONIA = {"region": "ct", "date": "2017-03-28", "title": "Ley 4/2017, de 28 de marzo, de presupuestos de la Generalidad de Cataluña para 2017",
                  "url": "https://www.boe.es/ccaa/dogc/2017/7340/f00001-00134.pdf"}   # the index skips this law; its number is the gap between 3/2017 and 5/2017


def budget_laws(laws: list) -> dict[tuple[str, int], dict]:
    """{(region, budget year): law} from the State gazette's index of regional laws."""
    out: dict = {}
    for reg, date, title, url in laws + [[LATE_CATALONIA["region"], LATE_CATALONIA["date"], LATE_CATALONIA["title"], LATE_CATALONIA["url"]]]:
        body = re.sub(r"^Ley[^,]*, de [^,]*,?", "", title)
        years = re.findall(r"(?:para|ejercicio|a[nñ]o)[^0-9]{0,40}(20\d\d)", body)
        if not years or NOT_BUDGET.search(body) or not re.search(r"presupuestos?", body, re.I) or title.startswith("Correcci"):
            continue
        key, new = (reg, int(years[-1])), {"date": date, "title": title, "url": url}
        if key not in out or date < out[key]["date"]:
            out[key] = new
    return out


def law_gaps(laws: list, reg: str, year: int) -> list[int]:
    """Law numbers of a region and year missing from the index (a budget law could hide there)."""
    nums = {int(m[1]) for r, _, t, _ in laws if r == reg for m in [re.match(r"Ley(?: Foral| del Principado de Asturias)? (\d+)/(\d{4})", t)] if m and int(m[2]) == year}
    return [k for k in range(1, max(nums, default=0) + 1) if k not in nums]


def budgets(today: str) -> dict:
    demo = json.loads(DEMOCRACY.read_text(encoding="utf-8"))
    laws = json.loads((RAW / "eli-leyes-autonomicas.json").read_text(encoding="utf-8"))["laws"]
    found, this = budget_laws(laws), int(today[:4])
    regional, unproven = {}, []
    for reg, code in ELI_CODE.items():
        for y in range(2008, this + 1):
            v = found.get((reg, y))
            jan1, end = dt.date(y, 1, 1), dt.date(y, 12, 31) if y < this else dt.date.fromisoformat(today)
            if v is None:
                gaps = law_gaps(laws, reg, y - 1) + law_gaps(laws, reg, y)
                if gaps and not (reg == "ct" and y in (2018, 2019)):   # checked one by one: see deberes.md
                    unproven.append((reg, y, gaps))
                regional.setdefault(code, {})[y] = {"days": (end - jan1).days + 1, "never": True}
            else:
                days = max(0, (dt.date.fromisoformat(v["date"]) - jan1).days)
                regional.setdefault(code, {})[y] = {"days": days, "date": v["date"], "title": v["title"], "url": v["url"]}
    check(not unproven, f"no hidden budget law in {unproven}")
    state = [{"year": y["year"], "status": y["status"], "days": min(y["days_prorrogued"], (dt.date.fromisoformat(today) - dt.date(y["year"], 1, 1)).days + 1), "law": y.get("law", {}).get("law"), "published": y.get("law", {}).get("published"), "url": y.get("law", {}).get("url")}
             for y in demo["budgets"]["years"]]
    present = next(s for s in demo["safeguards"] if s["id"] == "presupuesto_presentacion")["budget_presentation"]
    rows = [{"year": p["budget_year"], "deadline": p["deadline"], "presented": p["presented"], "outcome": p["outcome"], "url": p["sources"][0]["url"] if p["sources"] else None,
             "late": None if not p["presented"] else max(0, (dt.date.fromisoformat(p["presented"]) - dt.date.fromisoformat(p["deadline"])).days),
             "pause": [[what, act] for what, a, b, act in PAUSES if a <= p["deadline"] < b]} for p in present]
    return {"state": state, "presentation": rows, "regional": regional, "governments": demo["governments"], "democracy_snapshot": demo["snapshot_date"]}


# --- state investment -------------------------------------------------------------------------------------------------

INVEST = {**{f"{n:02d}": c for n, c in enumerate(("16", "09", "12", "01", "03", "06", "17", "14", "10", "02", "08", "05", "15", "11", "04", "13", "07", "18", "19"), 1)}}   # the budget's own region codes


def investment() -> dict:
    """Initial credit and executed investment of the whole state public sector (four tables per workbook) by region."""
    years, meta, pages, rail = {}, {}, {}, {}
    text = re.sub(r"\s+", " ", pdf_text(RAW / "igae" / "catalogo-2026.pdf"))
    check(re.search(r"Distribución territorial de la inversión del Estado y sus Organismos Información remitida semestralmente a las Comisiones de Presupuestos .{,220}Año de referencia: junio 2022 "
                    r"A partir de 2023 esta publicación ha dejado de elaborarse\.", text) is not None, "the catalogue still says that the investment report stopped after June 2022")
    for path in sorted((RAW / "igae").glob("inversion-*.xlsx")):
        year, half = path.stem.split("-")[1:]
        import openpyxl
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
        tabs = [w for w in book.worksheets if w.title.startswith("00")]
        check(len(tabs) == 4, f"{path.name}: four summary tables")
        got: dict[str, list] = {}
        budget = total_i = total_x = 0.0
        no_target = False
        for w in tabs:
            rows = [[c for c in r if c is not None] for r in w.iter_rows(values_only=True)]
            head = " ".join(plain(c) for r in rows[:8] for c in r)
            check(f"ejercicio {year}" in head and (re.search(r"31 de dici\w*bre", head) or half == "s1"), f"{path.name} {w.title}: period")
            si = sx = 0.0
            for r in rows:
                label = str(r[0]).replace("\xa0", " ").strip() if r else ""
                n = [v for v in map(number, r[1:]) if v is not None]
                m = re.match(r"(\d\d)\s+\D", label)
                if m and n:
                    ini, exe = (n[0], n[1]) if len(n) >= 2 else (0.0, n[0])
                    a = got.setdefault(m[1], [0.0, 0.0])
                    a[0], a[1], si, sx = a[0] + ini, a[1] + exe, si + ini, sx + exe
                elif plain(label).startswith("total") and len(n) >= 2:
                    check(near(sx, n[1], 5), f"{path.name} {w.title}: executed adds up")
                    if si:
                        check(near(si, n[0], 5), f"{path.name} {w.title}: initial adds up")
                    else:
                        no_target = True   # extended budget: the total is not split by region
                    budget, total_x = budget + n[0], total_x + n[1]
            total_i += si
        key = year if half == "s2" else f"{year}-{half}"
        years[key] = {INVEST[c]: [None if no_target else round(v[0]), round(v[1])] for c, v in got.items() if c in INVEST}
        rest = [[v[0], v[1]] for c, v in got.items() if c not in INVEST]
        fast = rail[key] = {}   # the high-speed rail body, from the detail sheet of each region: [planned, done]
        for w in book.worksheets:
            m = re.match(r"(\d\d)\s", w.title)
            if not m or m[1] not in INVEST:
                continue
            for r in w.iter_rows(values_only=True):
                r = [c for c in r if c not in (None, "")]
                if r and "alta velocidad" in plain(r[0]):
                    n = [v for v in map(number, r[1:]) if v is not None]
                    c = INVEST[m[1]]
                    check(c not in fast and n, f"{path.name} {w.title}: one high-speed row")
                    ini, exe = (n[0], n[1]) if len(n) >= 2 else (0.0, n[0])
                    fast[c] = [None if no_target else round(ini), round(exe)]
                    check(no_target or 0 <= ini <= years[key][c][0], f"{path.name} {w.title}: high-speed plan within the total")
        check(len(fast) >= 12, f"{path.name}: high-speed rail in {len(fast)} regions")
        meta[key] = {"initial": round(budget), "executed": round(total_x), "unsplit": [None if no_target else round(sum(v[0] for v in rest)), round(sum(v[1] for v in rest))]}
    for path in sorted((RAW / "igae").glob("pagina-*.html")):
        s = path.read_text(encoding="utf-8", errors="replace")
        pages[path.stem[-4:]] = {"files": len(set(u for u in re.findall(r'href="([^"]+\.(?:xlsx?|pdf))"', s) if "TERRITORIAL" in u)), "updated": (re.search(r"Última actualización de esta página:\s*(?:<[^>]+>)*\s*([\d/]+)", html.unescape(s)) or [None, None])[1]}
    pop = {}
    for s in json.loads((RAW / "poblacion-ccaa.json").read_text(encoding="utf-8")):
        name = s["Nombre"].split(". ")
        if len(name) >= 3 and name[1] == "Total" and name[2] == "Total habitantes":
            code = "ES" if "Nacional" in name[0] else region(name[0])
            for d in s["Data"]:
                pop.setdefault(code, {})[str(d["Anyo"])] = int(d["Valor"])
    check(set(REGIONS) <= set(pop), "population of the 19 territories")
    return {"years": years, "rail": rail, "totals": meta, "pages": pages, "pop": {c: {y: v for y, v in t.items() if "2015" <= y <= "2021"} for c, t in pop.items() if c}}


# --- transparency -----------------------------------------------------------------------------------------------------

MINISTRY = (("presidencia del gobierno", "Presidencia del Gobierno"), ("interior", "Interior"), ("hacienda", "Hacienda"), ("transportes", "Transportes"), ("fomento", "Transportes"),
            ("sanidad", "Sanidad"), ("defensa", "Defensa"), ("exteriores", "Asuntos Exteriores"), ("justicia", "Presidencia, Justicia y Cortes"), ("relaciones con las cortes", "Presidencia, Justicia y Cortes"),
            ("presidencia", "Presidencia, Justicia y Cortes"), ("inclusion", "Inclusión y Seguridad Social"), ("trabajo", "Trabajo"), ("transicion ecologica", "Transición Ecológica"),
            ("transformacion digital", "Transformación Digital"), ("funcion publica", "Transformación Digital"), ("politica territorial", "Política Territorial"), ("agricultura", "Agricultura"),
            ("industria", "Industria y Turismo"), ("cultura", "Cultura"), ("educacion", "Educación"), ("universidades", "Ciencia y Universidades"), ("ciencia", "Ciencia y Universidades"),
            ("igualdad", "Igualdad"), ("economia", "Economía"), ("derechos sociales", "Derechos Sociales"), ("vivienda", "Vivienda"), ("juventud", "Juventud e Infancia"), ("consumo", "Derechos Sociales"))


def ministry(v) -> str:
    """One name per portfolio since 2023; independent bodies and the acronyms of older years go to "Otros organismos"."""
    t = plain(v)
    known = "ministerio" in t or "presidencia del gobierno" in t or t in ("interior", "fomento", "justicia", "defensa")
    return next((name for key, name in MINISTRY if key in t), "Otros organismos") if known else "Otros organismos"


def situation(v) -> str | None:
    t = plain(v)
    return "yes" if t.startswith("cumplida") else "court" if "contencioso" in t else "no" if "no consta" in t or t.startswith("incumpl") or "no cumplida" in t else None


def ctbg_book(name: str) -> dict[int, list[dict]]:
    out = {}
    for title, rows in sheets(RAW / name).items():
        if not re.fullmatch(r"20\d\d", title.strip()):
            continue
        k = next(i for i, r in enumerate(rows[:6]) if sum(1 for c in r if c not in (None, "")) >= 4)
        head = [plain(c) if c is not None else "" for c in rows[k]]
        out[int(title)] = [{h: c for h, c in zip(head, r) if h} for r in rows[k + 1:] if sum(1 for c in r if c not in (None, "")) >= 3]
    return out


def field(r: dict, *names: str):
    return next((r[h] for n in names for h in r if h.startswith(n) and r[h] not in (None, "")), None)


def transparency() -> dict:
    out: dict = {"follow": {}, "ministries": {}, "regions": {}, "silence": {}, "outcome": {}, "region_rulings": {}, "last": {}}
    for key, name in (("state", "cumplimiento-age.xlsx"), ("local", "cumplimiento-ccaa.xlsx")):
        for year, rows in ctbg_book(name).items():
            c = collections.Counter(situation(field(r, "situacion")) for r in rows)
            out["follow"].setdefault(key, {})[year] = [c["yes"], c["no"], c["court"]]
            out["follow"].setdefault("unread", {}).setdefault(key, {})[year] = c[None]
            for r in rows:
                s = situation(field(r, "situacion"))
                day = field(r, "fecha de la resolucion")
                if isinstance(day, dt.datetime) and day.year == year:
                    out["last"]["follow"] = max(out["last"].get("follow") or "", f"{day:%Y-%m-%d}")
                if s is None:
                    continue
                who = ministry(field(r, "ministerio")) if key == "state" else region(field(r, "comunidad autonoma") or "")
                if who:
                    box = out["ministries" if key == "state" else "regions"].setdefault(who, {}).setdefault(year, [0, 0, 0])
                    box[("yes", "no", "court").index(s)] += 1
    for key, name in (("state", "resoluciones-age.xlsx"), ("local", "resoluciones-ccaa.xlsx")):
        book = ctbg_book(name)
        ctbg_years = set(book)
        for year, rows in book.items():
            n = len(rows)
            seen = {plain(field(r, "mes de resolucion", "mes resolucion") or "") for r in rows}
            out["last"][key] = f"{year}-{max(MONTHS.index(m) for m in seen if m in MONTHS) + 1:02d}" if year == max(ctbg_years) else out["last"].get(key)
            why = [plain(field(r, "motivo", "primer motivo") or "") for r in rows]
            res = [plain(field(r, "sentido") or "") for r in rows]
            won = sum(1 for t in res if t.startswith(("estim", "parcialmente estim", "estimacion")))
            out["silence"].setdefault(key, {})[year] = [sum("silencio" in t for t in why), sum(1 for t in why if t), n]
            out["outcome"].setdefault(key, {})[year] = [won, sum(1 for t in res if t), n]
            if key == "local":
                for r, w, t in zip(rows, why, res):
                    code = region(field(r, "comunidad autonoma") or "")
                    if code:
                        box = out["region_rulings"].setdefault(code, {}).setdefault(year, [0, 0, 0])
                        box[0] += 1
                        box[1] += "silencio" in w
                        box[2] += t.startswith(("estim", "parcialmente estim"))
    return out


# --- surgery over 180 days --------------------------------------------------------------------------------------------

SURGERY = {"cataratas": 0, "prótesis de cadera": 2, "prótesis de rodilla": 12, "válvulas del corazón": 13, "bypass coronario": 14}   # the five with a legal maximum (annex of RD 1039/2011)


def surgery() -> dict:
    """Patients waiting and share over six months for the five procedures with a 180 day maximum, by region."""
    out = {}
    for path in sorted(RAW.glob("sisle-ccaa-*.pdf")):
        lines, got = pdf_text(path).split("\n"), {}
        for key, title in (("n", "Número de pacientes de procesos seleccionados"), ("p", "Porcentaje de pacientes con más de seis meses de procesos seleccionados")):
            k = next(i for i, line in enumerate(lines) if title in line)
            for line in lines[k + 1:k + 60]:
                m = re.match(r"\s*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ\.\- ]+?)\s{2,}([\d\.,\-].*)$", line)
                code = region(m[1]) if m else None
                cells = re.split(r"\s+", m[2].strip()) if m else []
                if code and len(cells) == 16 and key not in got.get(code, {}):
                    got.setdefault(code, {})[key] = [spanish(c) for c in cells]
                if "Tasas de pacientes" in line or len(got) == 19 and all(key in v for v in got.values()):
                    break
        check(len(got) == 19 and all(len(v) == 2 for v in got.values()), f"{path.name}: 19 territories, got {len(got)}")
        for code, v in got.items():
            check(near(sum(x or 0 for x in v["n"][:11]), v["n"][11] or 0, 1), f"{path.name}: {code} adds up")
        out[path.stem[11:]] = {c: {name: [int(v["n"][i] or 0), v["p"][i]] for name, i in SURGERY.items()} for c, v in got.items()}
    return out


# --- temporary public staff -------------------------------------------------------------------------------------------

def temporary() -> dict:
    """Share of public employees with a temporary contract, by region and quarter (Labour Force Survey)."""
    out, quarters = {}, set()
    for s in json.loads((RAW / "epa-65330.json").read_text(encoding="utf-8")):
        name = [p.strip(" .") for p in s["Nombre"].split(". ") if p.strip(" .")]
        if "Temporal: Total" in name and "Porcentaje" in name and "Hombres" not in name and "Mujeres" not in name:
            code = "ES" if "Total Nacional" in name else next(region(p) for p in name if region(p))
            check(code not in out, f"one series for {code}")
            out[code] = {f"{d['Anyo']}T{d['FK_Periodo'] - 18}": round(d["Valor"], 1) for d in s["Data"] if d.get("Valor") is not None}
            quarters |= set(out[code])
    qs = sorted(quarters)
    check(len(out) == 20 and len(qs) == (int(qs[-1][:4]) - 2002) * 4 + int(qs[-1][-1]), "20 series without gaps")
    return {"quarters": qs, "series": {c: [v.get(q) for q in qs] for c, v in out.items()}}


# --- spending rule ----------------------------------------------------------------------------------------------------

def spending_rule() -> dict:
    t = pdf_text(RAW / "estabilidad-2025.pdf")
    flat = re.sub(r"\s+", " ", t)
    check("sólo la Comunidad Autónoma de La Rioja ha cumplido la regla de gasto" in flat and "se fijó en el 3,2%" in flat, "wording of the report")
    a = t.index("Regla de Gasto: Comunidades Autónomas. Ejercicio 2025", t.index("sólo la Comunidad Autónoma de La Rioja"))
    growth = {}
    for line in t[a:a + 6000].split("\n"):
        m = re.match(r"\s*(Comunidad Autónoma|Comunidad Foral|Comunitat)\b(.*?)\s{2,}([\d\.]+)\s+([\d\.]+)\s+(-?[\d,]+)\s*$", line)
        if m:
            growth[region(m[1] + m[2])] = [spanish(m[3]), spanish(m[4]), spanish(m[5])]
    check(len(growth) == 17 and [c for c, v in growth.items() if v[2] <= 3.2] == ["17"], "17 regions and only La Rioja under the limit")
    for c, (x, y, g) in growth.items():
        check(near(100 * (y / x - 1), g, 0.06), f"growth of {c}")
    for name, value in (("Administración Central", "7,8"), ("Comunidades Autónomas", "6,3"), ("Corporaciones Locales", "6,3")):
        check(re.search(rf"{name}\s+[\d\.]+\s+[\d\.]+\s+{value}", t) is not None, f"growth of {name}")
    return {"year": 2025, "limit": 3.2, "growth": growth, "levels": {"central": 7.8, "regions": 6.3, "local": 6.3}}


# --- the legal texts the copy leans on ---------------------------------------------------------------------------------

WORDING = [   # (law, block, words that must still be in the version in force)
    ("BOE-A-2006-21990", "Disposición final primera", "la de resolución de reconocimiento de la prestación de dependencia será de tres meses"),
    ("BOE-A-2006-21990", "Disposición final primera", "cuando haya transcurrido el plazo de tres meses desde la presentación de la solicitud sin haberse dictado y notificado resolución expresa"),
    ("BOE-A-2006-21990", "Artículo 28", "estableciéndose un plazo máximo de 3 meses para su resolución"),
    ("BOE-A-1978-31229", "Artículo 134", "al menos tres meses antes de la expiración de los del año anterior"),
    ("BOE-A-1978-31229", "Artículo 134", "se considerarán automáticamente prorrogados los Presupuestos del ejercicio anterior"),
    ("BOE-A-1978-31229", "Artículo 159", "por un período de nueve años y se renovarán por terceras partes cada tres"),
    ("BOE-A-1978-31229", "Artículo 122", "por un período de cinco años"),
    ("BOE-A-1981-10325", "Artículo segundo", "para un periodo de cinco años"),
    ("BOE-A-1982-11584", "Artículo treinta", "por un período de nueve años"),
    ("BOE-A-2006-9958", "Artículo 12", "será de seis años"),
    ("BOE-A-1979-23709", "Artículo diecisiete", "continuarán en el ejercicio de sus funciones hasta que hayan tomado posesión quienes hubieren de sucederles"),
    ("BOE-A-1980-21166", "Artículo vigésimo primero", "prorrogada la vigenc"),
    ("BOE-A-2003-21614", "Artículo 135", "con periodicidad semestral, pondrá a disposición de las Cortes Generales"),
    ("BOE-A-2012-5730", "Artículo 4", "cuando el periodo medio de pago a los proveedores no supere el plazo máximo previsto en la normativa sobre morosidad"),
    ("BOE-A-2014-8132", "Artículo 5", "La fecha de aprobación de los documentos que acrediten la conformidad"),
    ("BOE-A-2017-12902", "Artículo 198", "deberá abonar al contratista, a partir del cumplimiento de dicho plazo de treinta días los intereses de demora"),
    ("BOE-A-2017-12902", "Artículo 198", "dentro de los treinta días siguientes a la entrega efectiva de los bienes o prestación del servicio"),
    ("BOE-A-2011-14190", "Artículo 4", "tiempos máximos de acceso, garantizados a todos los usuarios"),
    ("BOE-A-2013-12887", "Artículo 20", "en el plazo máximo de un mes"),
    ("BOE-A-2021-21651", "Artículo 2", "por debajo del ocho por ciento de las plazas estructurales"),
    ("BOE-A-1981-10325", "Artículo quinto", "en plazo no superior a un mes"),
    ("BOE-A-1997-25336", "Artículo 21", "Aprobar el Proyecto de Ley de Presupuestos Generales del Estado"),
]
ACTS = {   # acts in the gazette: (what, day, words that must be in the text)
    "BOE-A-2026-20742": ("dissolved", "2026-10-05", ("Quedan disueltos el Congreso de los Diputados y el Senado", "se celebrarán el domingo 29 de noviembre de 2026", "en sesiones constitutivas, el día 23 de diciembre")),
    "BOE-A-2026-25185": ("acting", "2026-11-30", ("continuará en funciones hasta la toma de posesión del nuevo Presidente del Gobierno",)),
    "BOE-A-2026-24124": ("ombudsman_vacant", "2026-11-17", ("declarar la vacante del cargo de Defensor del Pueblo, por expiración del plazo de nombramiento", "interinamente, en su propio orden, los Adjuntos al Defensor del Pueblo")),
    "BOE-A-2026-4670": ("budget_conflict", "2026-02-24", ("incumplimiento del deber constitucional del Gobierno de presentar el Proyecto de Ley de Presupuestos Generales del Estado para los años 2024, 2025 y 2026",)),
    "BOE-A-2011-15160": ("dissolved_2011", "2011-09-26", ("Quedan disueltos el Congreso de los Diputados y el Senado", "en sesiones constitutivas, el día 13 de diciembre de 2011")),
    "BOE-A-2019-13558": ("dissolved_2019", "2019-09-24", ("Quedan disueltos el Congreso de los Diputados y el Senado", "en sesiones constitutivas, el día 3 de diciembre de 2019")),
    "BOE-A-2015-13978": ("ceased_2015", "2015-12-21", ("continuará en funciones hasta la toma de posesión del nuevo Presidente del Gobierno",)),
    "BOE-A-2016-9962": ("named_2016", "2016-10-30", ("Vengo en nombrar Presidente del Gobierno",)),
    "BOE-A-2019-6355": ("ceased_2019", "2019-04-29", ("continuará en funciones hasta la toma de posesión del nuevo Presidente del Gobierno",)),
    "BOE-A-2020-231": ("named_2020", "2020-01-07", ("Vengo en nombrar Presidente del Gobierno",)),
    "BOE-A-2023-17073": ("ceased_2023", "2023-07-24", ("continuará en funciones hasta la toma de posesión del nuevo Presidente del Gobierno",)),
    "BOE-A-2023-23302": ("named_2023", "2023-11-16", ("Vengo en nombrar Presidente del Gobierno",)),
    "BOE-A-2026-20528": ("dependency_law", "2026-10-01", ("estableciéndose un plazo máximo de 3 meses para su resolución", "cuando haya transcurrido el plazo de seis meses desde la presentación de la solicitud", "entrará en vigor a los veinte días de su publicación")),
    "BOE-A-2026-23605": ("dependency_decree", "2026-11-10", ("acortar el plazo máximo de reconocimiento de la prestación a tres meses, solventando una incoherencia", "entrará en vigor el día siguiente al de su publicación")),
    "BOE-A-2018-1053": ("basque_rail", "2017-12-27", ("la encomienda a la Comunidad Autónoma de Euskadi para la redacción de los proyectos y la ejecución de las obras de plataforma del tramo guipuzcoano entre Bergara y Lezo",)),
}
PAUSES = [("Cortes disueltas", "2011-09-26", "2011-12-13", "BOE-A-2011-15160"), ("Gobierno en funciones", "2015-12-21", "2016-10-30", "BOE-A-2015-13978"),   # times without a Cortes or a full Government that
          ("Gobierno en funciones", "2019-04-29", "2020-01-07", "BOE-A-2019-6355"), ("Cortes disueltas", "2019-09-24", "2019-12-03", "BOE-A-2019-13558"),   # hold a 30 September, the deadline of the draft budget
          ("Gobierno en funciones", "2023-07-24", "2023-11-16", "BOE-A-2023-17073")]


def acts() -> dict[str, str]:
    """{what: day} of the acts the copy mentions, checked against their text."""
    for i, (_, day, words) in ACTS.items():
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", (RAW / f"{i}.xml").read_text(encoding="utf-8"))))
        for w in (f"{int(day[8:])} de {MONTHS[int(day[5:7]) - 1]} de {day[:4]}", *words):
            check(w in text, f"{i}: {w}")
    return {what: day for what, day, _ in ACTS.values()}


def laws() -> dict:
    """Checks the wording quoted in the pages against the consolidated text in force (the last version of each block)."""
    from xml.etree import ElementTree
    trees, out = {}, {}
    for law, block, words in WORDING:
        if law not in trees:
            trees[law] = ElementTree.parse(RAW / f"{law}.xml")
        found = [b for b in trees[law].iter("bloque") if plain(b.get("titulo") or "").rstrip(".") == plain(block)]
        text = " ".join(re.sub(r"\s+", " ", " ".join("".join(p.itertext()) for p in b.findall("version")[-1])) for b in found if b.findall("version"))
        check(plain(words) in plain(text), f"{law} {block}: {words}")
        last = max(v.get("fecha_vigencia") or "" for b in found for v in b.findall("version")[-1:])
        out[law] = max(out.get(law, ""), f"{last[:4]}-{last[4:6]}-{last[6:]}")
    return out


# --- bodies past their term -------------------------------------------------------------------------------------------

TURN = {"CGPJ": "Consejo General del Poder Judicial", "Defensor del Pueblo (Defensor del Pueblo)": "Defensor del Pueblo", "Consejo de RTVE (Consejo de Administración de la Corporación RTVE)": "Consejo de RTVE",
        "Tribunal Constitucional (Congreso)": "Tribunal Constitucional: elegidos por el Congreso", "Tribunal Constitucional (Senado)": "Tribunal Constitucional: elegidos por el Senado",
        "Tribunal Constitucional (Gobierno)": "Tribunal Constitucional: elegidos por el Gobierno", "Tribunal Constitucional (CGPJ)": "Tribunal Constitucional: elegidos por el Poder Judicial",
        "Tribunal de Cuentas (Congreso (6 consejeros))": "Tribunal de Cuentas: elegidos por el Congreso", "Tribunal de Cuentas (Senado (6 consejeros))": "Tribunal de Cuentas: elegidos por el Senado"}
INTERIM = ("Adjuntos en funciones", "Administradora provisional")   # acting heads are the gap itself, not a term


def appointments(since: str) -> tuple[list[tuple[str, str]], str]:
    """Titles in the gazette's daily summaries that name a new Defensor del Pueblo, a judge of the Constitutional Court or a prime minister, and the last day read."""
    def walk(o):
        if isinstance(o, dict):
            if "titulo" in o and "identificador" in o:
                yield o["identificador"], re.sub(r"\s+", " ", str(o["titulo"]))
            for v in o.values():
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)

    days = sorted((RAW / "boe").glob("*.json"))
    have = {p.stem for p in days}
    first, last = dt.date.fromisoformat(since), dt.date.fromisoformat(f"{days[-1].stem[:4]}-{days[-1].stem[4:6]}-{days[-1].stem[6:]}")
    missing = [d for k in range((last - first).days + 1) for d in [first + dt.timedelta(k)] if d.weekday() != 6 and f"{d:%Y%m%d}" not in have]
    check(not missing, f"a gazette for every working day since {since}, missing {missing[:3]}")
    who, act = re.compile(r"magistrad\w+ del tribunal constitucional|defensor\w* del pueblo\b|president\w del gobierno (a|de) don"), re.compile(r"\bnombra|\bdesigna|\beleccion|\belegid")
    hits = [(i, t) for p in days for i, t in walk(json.loads(p.read_text(encoding="utf-8"))) if who.search(plain(t)) and act.search(plain(t))]
    return hits, last.isoformat()


def bodies(today: str) -> dict:
    demo = json.loads(DEMOCRACY.read_text(encoding="utf-8"))
    rows = []
    for m in demo["mandates"]:
        if any(w in m["body"] for w in INTERIM):
            continue
        on, body, url = not m["successor_took_office"], TURN[m["body"]], m["sources"][0]["url"]
        end = dt.date.fromisoformat(m["mandate_end"])
        if body == "Consejo de RTVE" and m["term"].startswith("Primer Consejo"):   # its last members were not replaced in the partial renewal of June 2012
            body = "Consejo de RTVE: elegidos en 2006"
        if body == "Defensor del Pueblo" and on:   # the day Congress declared the post vacant, not five years after the oath
            end, url = dt.date.fromisoformat(next(day for what, day, _ in ACTS.values() if what == "ombudsman_vacant")), "https://www.boe.es/buscar/doc.php?id=BOE-A-2026-24124"
        stop = dt.date.fromisoformat(today) if on else dt.date.fromisoformat(m["successor_took_office"])
        days = max(0, (stop - end).days)
        if not on:
            check(days == m["days_expired"], f"days of {m['body']} {m['term']}")
        rows.append({"body": body, "start": m["mandate_start"], "end": end.isoformat(), "renewed": m["successor_took_office"], "days": days,
                     "ongoing": on and end <= dt.date.fromisoformat(today), "running": on and end > dt.date.fromisoformat(today), "url": url})
    hits, last = appointments(demo["snapshot_date"])
    check(not hits, f"a renewal or a new government to add by hand: {hits[:3]}")
    return {"rows": rows, "checked_to": last}


# --- output -----------------------------------------------------------------------------------------------------------

def write_csv(name: str, rows: list[list]) -> None:
    head = list(catalog.FILES[name][1])
    check(bool(rows) and all(len(r) == len(head) for r in rows), f"{name}: every row has the {len(head)} columns of the catalogue")
    CSV.mkdir(parents=True, exist_ok=True)
    clean = lambda v: "" if v is None else ("si" if v is True else "no" if v is False else int(v) if isinstance(v, float) and v.is_integer() else v)  # noqa: E731
    with (CSV / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([[clean(v) for v in r] for r in rows])
    check((CSV / name).stat().st_size < 8_000_000, f"{name} is under 8 MB")


def by_region(d: dict, today: str) -> list[list]:
    """The scoreboard of regions: one row per region and duty, each with its own unit, limit and date. No overall score."""
    rows, this = [], int(today[:4])
    dep, pay, bud, tem, rule, sur = d["dependency"], d["payment"], d["budgets"], d["temporary"], d["rule"], d["surgery"]
    cut = max(sur)
    for c in REGIONS:
        rows.append([c, "dependencia", dep["now"][c]["days"], "días de media desde la solicitud hasta la prestación", 180, dep["cut"]])
        five = sur[cut][c].values()
        total = sum(n for n, _ in five)
        rows.append([c, "operaciones", round(sum(n * (p or 0) for n, p in five) / total, 1) if total else None, "% de pacientes con más de seis meses de espera en las cinco operaciones con tope de 180 días", 0, cut])
        if c in pay["regions"]:
            v = pay["regions"][c][-12:]
            rows.append([c, "facturas", round(statistics.mean(v), 1), "días de media para pagar a proveedores en los últimos doce meses", 30, pay["months"][-1]])
            rows.append([c, "presupuesto", bud["regional"][c][this]["days"], f"días de {this} sin ley de presupuestos del año", 0, today])
            rows.append([c, "gasto", rule["growth"][c][2], "% de aumento del gasto computable en 2025", rule["limit"], "2025"])
        rows.append([c, "temporalidad", tem["series"][c][-1], "% de asalariados públicos con contrato temporal", 8, tem["quarters"][-1]])
    return rows


def main() -> int:
    from concurrent.futures import ProcessPoolExecutor
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    today = max(m["retrieved"] for m in manifest.values())[:10]
    jobs = {"dependency": (dependency,), "infringements": (infringements, today), "fines": (fines,), "funds": (funds,), "payment": (payment,), "budgets": (budgets, today), "investment": (investment,),
            "transparency": (transparency,), "surgery": (surgery,), "temporary": (temporary,), "rule": (spending_rule,), "bodies": (bodies, today), "laws": (laws,), "acts": (acts,)}
    with ProcessPoolExecutor(6) as ex:
        futures = {k: ex.submit(*v) for k, v in jobs.items()}
        d = {k: f.result() for k, f in futures.items()}
    d = json.loads(json.dumps({"today": today, "names": REGIONS, **d}, ensure_ascii=False))   # same key types as the file
    for k in ("regional",):
        d["budgets"][k] = {c: {int(y): v for y, v in t.items()} for c, t in d["budgets"][k].items()}
    d["matrix"] = by_region(d, today)
    dep, inf, pay, bud, inv, tra, sur, tem = (d[k] for k in ("dependency", "infringements", "payment", "budgets", "investment", "transparency", "surgery", "temporary"))
    name = lambda c: {"ES": "España", "CM": "Ceuta y Melilla"}.get(c) or REGIONS[c]  # noqa: E731

    write_csv("comunidades-por-deber.csv", [[name(r[0]), *r[1:]] for r in d["matrix"]])
    keys = ("applications", "right", "benefit", "wait_grade", "over6_grade", "wait_benefit", "over6_benefit", "unpaid", "days_grade", "days_benefit", "days", "pop", "pop65", "new_month")
    write_csv("dependencia-comunidades.csv", [[name(c), dep["cut"], *(v[k] for k in keys)] for c, v in dep["now"].items()])
    write_csv("dependencia-pendientes.csv", [[cut, name(c), *v] for cut, t in dep["series"] for c, v in t.items()])
    write_csv("dependencia-dias.csv", [[cut, name(c), *v[:4]] for cut, t in dep["days"].items() for c, v in t.items()])
    write_csv("dependencia-fallecidos.csv", [[name(c), y, v[2], v[0], v[1]] for c, t in dep["deaths"].items() for y, v in t.items()])
    write_csv("infracciones-espana.csv", [[r[k] for k in ("id", "title", "policy", "kind", "stage", "opened", "last", "last_step")] for r in inf["spain"]])
    write_csv("infracciones-paises.csv", [[s[k] for k in ("name", "active", "late", "old", "court", "art260", "age", "fined")] for s in inf["states"]])
    write_csv("infracciones-por-anio.csv", [[y, STATES[ms], *v] for y, t in inf["yearly"].items() for ms, v in t.items()])
    write_csv("multas-ue.csv", [[f["case"], f["what"], f["judgment"], f["lump"], f["penalty"], f["paid"], f.get("paid_note"), f["url"], f.get("paid_url")] for f in d["fines"]["rows"]])
    address = lambda n: manifest[n]["url"] if n else None  # noqa: E731
    state = lambda f: "pendiente" if f["cut"] is None else "liberado" if not f["cut"] else "recortado" if f["cut"] == f["held"] else "recortado en parte"  # noqa: E731
    write_csv("fondos-europeos.csv", [[f["what"], f["mark"], f["payment"], f["held_on"], f["held"], f["end_on"], f["cut"], None if f["cut"] is None else f["held"] - f["cut"], state(f), address(f["held_url"]), address(f["end_url"])] for f in d["funds"]["rows"]])
    entities = [("Administración central", pay["central"]), ("Estado (ministerios)", pay["state"]), ("Seguridad Social", pay["social"]), ("Conjunto de comunidades", pay["all_regions"]), *((name(c), v) for c, v in sorted(pay["regions"].items()))]
    write_csv("pago-a-proveedores.csv", [[m, n, v[i]] for n, v in entities for i, m in enumerate(pay["months"])])
    write_csv("presupuestos-comunidades.csv", [[name(c), y, v["days"], v.get("date"), v.get("title", "sin ley de presupuestos en el año"), v.get("url")] for c, t in sorted(bud["regional"].items()) for y, v in t.items()])
    write_csv("presupuestos-estado.csv", [[y["year"], y["status"], y["days"], y["law"], y["published"], y["url"]] for y in bud["state"]])
    write_csv("presupuestos-proyectos.csv", [[p["year"], p["deadline"], p["presented"], p["late"], " y ".join(w for w, _ in p["pause"]), p["outcome"], p["url"]] for p in bud["presentation"]])
    write_csv("inversion-estatal.csv", [[y, name(c), *v, *inv["rail"][y].get(c, [None if v[0] is None else 0, 0]), inv["pop"][c].get(y)] for y, t in inv["years"].items() for c, v in sorted(t.items())])
    write_csv("transparencia-cumplimiento.csv", [["estatal", "total", y, *v] for y, v in sorted(tra["follow"]["state"].items())] + [["autonómico y local", "total", y, *v] for y, v in sorted(tra["follow"]["local"].items())]
              + [["estatal", m, y, *v] for m, t in sorted(tra["ministries"].items()) for y, v in sorted(t.items()) if y >= "2023"] + [["autonómico y local", name(c), y, *v] for c, t in sorted(tra["regions"].items()) for y, v in sorted(t.items())])
    write_csv("transparencia-silencio.csv", [["estatal" if k == "state" else "autonómico y local", y, *v, tra["outcome"][k][y][0]] for k, t in tra["silence"].items() for y, v in sorted(t.items())])
    write_csv("operaciones-180-dias.csv", [[cut, name(c), op, *v] for cut, t in sur.items() for c, ops in sorted(t.items()) for op, v in ops.items()])
    write_csv("temporalidad-empleo-publico.csv", [[q, name(c), v[i]] for c, v in sorted(tem["series"].items()) for i, q in enumerate(tem["quarters"])])
    write_csv("organos-renovacion.csv", [[r[k] for k in ("body", "start", "end", "renewed", "days", "ongoing", "url")] for r in d["bodies"]["rows"]])
    write_csv("regla-de-gasto-2025.csv", [[name(c), *v, d["rule"]["limit"]] for c, v in sorted(d["rule"]["growth"].items())])
    write_csv("fuentes.csv", [[n, m["url"], m["sha256"], m["bytes"], m["retrieved"]] for n, m in sorted(manifest.items())])

    dates = collections.defaultdict(list)
    for n, m in manifest.items():
        dates[n.split("/")[0] if "/" in n else n].append(m["retrieved"][:10])
    d["retrieved"] = {k: max(v) for k, v in dates.items()}
    d["infringements"]["yearly"] = {y: {"ES": t["ES"], "mean": [round(statistics.mean(v[k] for v in t.values()), 1) for k in (0, 1)], "IT": t["IT"], "FR": t["FR"], "DE": t["DE"], "PL": t["PL"], "PT": t["PT"]} for y, t in inf["yearly"].items()}
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    check(OUT.stat().st_size < 2_000_000, "deberes.json is under 2 MB")
    entry = {**catalog.ENTRY, "temporal": f"1980/{today}", "updated": today, "files": {f"datos/deberes/{n}": v for n, v in catalog.FILES.items()}}
    OUT.with_name("deberes-catalogo.json").write_text(json.dumps(entry, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    sizes = {p.name: p.stat().st_size for p in CSV.glob("*.csv")}
    check(set(sizes) == set(catalog.FILES), f"every file is in the catalogue: {set(sizes) ^ set(catalog.FILES)}")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1e3:.0f} KB; {len(sizes)} CSV files, {sum(sizes.values()) / 1e3:.0f} KB; data up to {today}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
