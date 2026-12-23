#!/usr/bin/env python3
"""Readers of the official documents behind /financiacion-partidos/. Each one returns plain rows and checks its own sums.

    State notices     notice()        paragraphs or tables of the BOE: who received how much in a quarter
    election results  seats()         votes and seats of the lists that won a seat in Congress
    election costs    election_costs() expenses justified in July 2023 and cuts proposed by the Court
    Court's tables    court_table()   annexes with one line per party; columns are assigned by the right edge of the TOTAL line
    opinions          opinions()      what the Court says of the accounts of each party and year
    balance sheets    balances()      bank debt, net worth and assets of every audited party, from the balance the report reproduces
    sanction lists    sanctions()     rows of the Court's lists, by the ruling lines of the PDF
    filing status     filed()         who filed accounts, by year, in the Court's platform

PDF text comes from pdftotext (poppler); the ruled lists from pdfplumber. Nothing in the documents is executed.
"""
from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

from partidos_mapa import plain

MONEY = re.compile(r"-?\d{1,3}(?:\.\d{3})*,\d{1,2}|-?\d+,\d{1,2}")


def number(s: str) -> float:
    return float(s.strip().rstrip("%").replace(".", "").replace(",", "."))


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("​", " ")).strip()


# ── BOE: quarterly payments of the Ministry of the Interior ────────────────────────────────────────────────────────────────
BOE_NAMES = {
    "PARTIDO POPULAR": "pp", "PARTIDO SOCIALISTA OBRERO ESPANOL": "psoe", "PARTIT DELS SOCIALISTES DE CATALUNYA": "psc", "VOX": "vox", "MOVIMIENTO SUMAR": "sumar", "PODEMOS": "podemos",
    "IZQUIERDA UNIDA": "iu", "ESQUERRA REPUBLICANA DE CATALUNYA": "erc", "JUNTS": "junts", "EUSKAL HERRIA BILDU": "bildu", "EUSKAL HERRI BILDU": "bildu", "PARTIDO NACIONALISTA VASCO": "pnv",
    "BLOQUE NACIONALISTA GALEGO": "bng", "COALICION CANARIA": "cc", "NUEVA CANARIAS": "nc", "UNION DEL PUEBLO NAVARRO": "upn", "UNION DEL PUEBLO NAVARRO (NAVARRA SUMA)": "upn",
    "CIUDADANOS-PARTIDO DE LA CIUDADANIA": "cs", "MAS MADRID": "masmadrid", "MAS PAIS": "maspais", "MAS PAIS (MAS PAIS-EQUO)": "maspais", "CATALUNYA EN COMU": "comuns", "SOBIRANISTES": "sobiranistes",
    "COMPROMIS": "compromis", "COMPROMIS: BLOC-INICIATIVA-VERDS": "compromis", "CANDIDATURA D'UNITAT POPULAR": "cup", "PARTIT DEMOCRATA EUROPEU CATALA (JUNTS)": "pdecat",
    "PARTIDO REGIONALISTA DE CANTABRIA": "prc", "FORO ASTURIAS": "foro", "FORO DE CIUDADANOS": "foro", "AGRUPACION DE ELECTORES TERUEL EXISTE": "teruelexiste", "VERDES EQUO": "equo",
    "ALIANZA VERDE": "alianzaverde", "DRAGO CANARIAS": "drago", "MES PER MALLORCA": "mesmallorca"}


def notice(xml: str) -> tuple[list[tuple[str, float]], float | None]:
    """[(party id, euros)] and the total the notice prints, if it prints one. A party can appear several times (one per coalition)."""
    body = xml[xml.find("<texto"):]
    pairs: list[tuple[str, str]] = []
    for tr in re.findall(r"<tr.*?</tr>", body, re.S):
        c = [clean(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        pairs += [(c[0], x) for x in c[1:] if MONEY.fullmatch(x)]
    if not pairs:                                                       # three notices of 2022 have paragraphs instead of a table
        for p in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S):
            m = re.fullmatch(r"(.+?): (" + MONEY.pattern + r")\.?", clean(p))
            if m:
                pairs.append((m.group(1), m.group(2)))
    rows, total = [], None
    for name, amount in pairs:
        key = plain(name).strip(" .:").replace("-DE ENERO A JUNIO", "")    # one line of 2022 pays two quarters together
        if key == "TOTAL":
            total = number(amount)
        else:
            rows.append((BOE_NAMES[key], number(amount)))
    return rows, total


# ── BOE: results of a general election ─────────────────────────────────────────────────────────────────────────────────────
# Lists with seats, by the start of their name in the notice. A list can be a coalition: its votes are not split among its members.
LISTS = (("PARTIDO POPULAR-FORO", "ppforo", "PP-Foro"), ("PARTIDO POPULAR", "pp", "PP"), ("PARTIDO SOCIALISTA OBRERO", "psoe", "PSOE"), ("VOX", "vox", "Vox"), ("SUMAR", "sumar", "Sumar"),
         ("PARTIT DELS SOCIALISTES", "psc", "PSC"), ("ESQUERRA REPUBLICANA", "erc", "ERC"), ("JUNTS", "junts", "Junts"), ("EUSKAL HERRIA BILDU", "bildu", "EH Bildu"), ("EUZKO ALDERDI", "pnv", "PNV"),
         ("BLOQUE NACIONALISTA", "bng", "BNG"), ("COALICION CANARIA", "cc", "Coalición Canaria"), ("UNION DEL PUEBLO NAVARRO", "upn", "UPN"), ("UNIDAS PODEMOS", "up", "Unidas Podemos"),
         ("EN COMU PODEM", "ecp", "En Comú Podem"), ("EN COMUN-UNIDA", "encomun", "En Común-Unidas Podemos (Galicia)"), ("CIUDADANOS", "cs", "Ciudadanos"), ("MAS PAIS-EQUO", "maspais", "Más País-Equo"),
         ("CANDIDATURA D'UNITAT", "cup", "CUP"), ("NAVARRA SUMA", "navarrasuma", "Navarra Suma"), ("MES COMPROMIS", "compromis", "Més Compromís"), ("PARTIDO REGIONALISTA", "prc", "PRC"),
         ("AGRUPACION DE", "teruelexiste", "Teruel Existe"))


def result_tables(path: Path) -> list[tuple[list[str], list[str]]]:
    """[(header, national total)] of each table of an official notice of election results."""
    from lxml import etree
    out = []
    for t in etree.parse(str(path)).getroot().iter("table"):
        rows = [[re.sub(r"\s+", " ", "".join(c.itertext())).strip() for c in tr if c.tag in ("td", "th")] for tr in t.iter("tr")]
        last = [r for r in rows if r and r[0].startswith("Total")]
        if last and len(rows[0]) > 1:
            out.append((rows[0][1:], last[-1][1:]))
    return out


def seats(path: Path) -> list[tuple[str, str, int, int]]:
    """[(list id, name, votes, seats)] of the lists that won a seat, from the tables that have a column of seats and their national total."""
    out = []
    for head, total in result_tables(path):
        if head[0] != "Total escaños":
            continue
        cells = [int(x.replace(".", "")) if x else 0 for x in total[1:]]
        for i, name in enumerate(head[1:]):
            key, label = next((k, lab) for start, k, lab in LISTS if plain(name).startswith(start))
            out.append((key, label, cells[2 * i], cells[2 * i + 1]))
    return out


def no_seats(path: Path) -> list[tuple[str, int]]:
    """[(name, votes)] of the lists without a seat, from the tables that have only votes."""
    return [(name.rstrip("."), int(v.replace(".", ""))) for head, total in result_tables(path) if head[0] != "Total escaños" for name, v in zip(head, total)]


# ── Court of Auditors: accounts of the general election of July 2023 ───────────────────────────────────────────────────────
def election_costs(pdf: Path) -> tuple[list[dict], dict]:
    """Annex I of report 1.616: expenses the Court takes as justified and the cut it proposes in the subsidy, by party."""
    page = subprocess.run(["pdftotext", "-layout", "-f", "77", "-l", "77", str(pdf), "-"], capture_output=True, check=True).stdout.decode()
    names = {"Bloque Nacionalista Galego": "bng", "Coalición Canaria": "cc", "Esquerra Republicana de Catalunya": "erc", "Euskal Herria Bildu": "bildu", "Junts": "junts", "Partido Popular": "pp",
             "Partido Socialista Obrero Español": "psoe", "Partit dels Socialistes de Catalunya": "psc", "Sumar": "sumar", "Unión del Pueblo Navarro": "upn", "Vox": "vox"}
    rows, total = [], {}
    for ln in page.split("\n"):
        m = re.match(r"\s*(\d{1,2})\s+([^\d\s].*?)?\s{2,}(\d[\d.]*,\d\d.*)$", ln)
        t = re.match(r"\s*TOTALES\s+(\d.*)$", ln)
        if not (m or t):
            continue
        cells = re.findall(r"\d[\d.]*(?:,\d\d)?", m.group(3) if m else t.group(1))        # euros, euros, number of mailings, euros
        k = next((i for i, c in enumerate(cells) if "," not in c), None)
        rec = {"ordinarios": number(cells[0]), "envios": number(cells[1]) if k == 2 else 0.0, "reduccion": number(cells[k + 1]) if k and len(cells) > k + 1 else 0.0}
        if t:
            total = rec
        else:
            label = m.group(2) or "Partido Nacionalista Vasco (EAJ-PNV)"        # the only name printed on two lines
            rows.append({"partido": names.get(label, "pnv" if not m.group(2) else ""), "nombre": label, **rec})
    return rows, total


# ── Court of Auditors: annexes with one line per party ─────────────────────────────────────────────────────────────────────
# (report, PDF page, kind, year or years). The printed page is the PDF page minus the offset of each report's annexes.
TABLES = (
    (1262, 967, "publica", 2014), (1262, 968, "publica", 2015), (1262, 969, "electoral", (2014, 2015)), (1262, 970, "privada", 2014), (1262, 971, "privada", 2015),
    (1378, 659, "deuda", 2016), (1378, 660, "publica", 2016), (1378, 661, "electoral", (2016,)), (1378, 662, "privada", 2016),
    (1468, 546, "deuda", 2017), (1468, 547, "publica", 2017), (1468, 548, "electoral", (2017,)), (1468, 549, "privada", 2017),
    (1532, 550, "deuda", 2019), (1532, 551, "publica", 2018), (1532, 552, "publica", 2019), (1532, 553, "electoral", (2018, 2019)), (1532, 554, "privada", 2018), (1532, 555, "privada", 2019),
    (1573, 421, "deuda", 2020), (1573, 422, "publica", 2020), (1573, 423, "privada", 2020), (1573, 424, "electoral", (2020,)),
    (1711, 483, "deuda", 2022), (1711, 484, "publica", 2021), (1711, 485, "publica", 2022), (1711, 486, "electoral", (2021, 2022)), (1711, 487, "privada", 2021), (1711, 488, "privada", 2022))
COLUMNS = {
    "publica": ("estado", "autonomicos", "cortes", "asambleas", "locales", "otras", "total"),
    "privada": ("cuotas", "cargos", "donaciones", "otros", "total"),
    ("privada", 1262): ("cuotas", "cargos", "donaciones", "electorales_privados", "otros", "total"),
    ("privada", 1378): ("donaciones", "cuotas", "cargos", "otros", "total"), ("privada", 1468): ("donaciones", "cuotas", "cargos", "otros", "total"),
    "deuda": ("electoral", "hipotecaria", "no_hipotecaria", "terceros_electoral", "terceros_ordinaria", "total", "pct"),
    ("deuda", 1378): ("electoral", "hipotecaria", "no_hipotecaria", "terceros_electoral", "total", "pct")}
CELL = re.compile(r"-?\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?%?|-?\d+,\d{1,2}%?")

# Names as the reports print them, on the plain upper-case text. The extinct or merged parties keep their own id: series are not spliced.
COURT = [(k, re.compile(rx)) for k, rx in (
    ("bloc", r"BLOC NACIONALISTA VALENCIA"), ("equopv", r"^VERDS EQUO"), ("compromisq", r"COMPROMIS Q"), ("ipv", r"INI?CIATIVA DEL POBLE"),       # members of Compromís that filed on their own in 2014
    ("teruelexiste", r"TERUEL"), ("alternatiba", r"ALTERNATIBA"), ("amaiur", r"AMAIUR"), ("anova", r"^ANOVA"), ("aralar", r"ARALAR"), ("bcomu", r"BARCELONA EN COMU"), ("bng", r"BLOQUE NACIONALISTA GALEGO"),
    ("cdc", r"^CDC$|CONVERG.*DEMOCR"), ("cup", r"UNITAT POPULAR"), ("comuns", r"CATALUNYA EN COMU"), ("cha", r"CHUNTA"), ("cs", r"PARTIDO DE LA CIUDADANIA|^CIUDADANOS"), ("compromis", r"COMPROMIS"),
    ("cc", r"COALICION CANARIA"), ("bilduc", r"^COALICION (?:EH.?BILDU|EUSKAL HERRIA BILDU)|^EUSKAL HERRIA BILDU"), ("bildu", r"FEDERACION (?:EH.?BILDU|EUSKAL HERRIA BILDU)"), ("ciu", r"CONVERGENCIA I UNIO"), ("enmarea", r"^EN MAREA"),
    ("equo", r"\bEQUO"), ("erc", r"ESQUERRA REPUBLICANA|^ERC$"), ("euia", r"ESQUERRA UNIDA I ALTERNATIVA|^EUIA"), ("ea", r"EUSKO ALKARTASUNA"), ("foro", r"^FORO"), ("geroabai", r"GEROA"), ("icv", r"INICIATIVA PER CATALUNYA"),
    ("iu", r"IZQUIERDA UNIDA"), ("masmadrid", r"MAS MADRID"), ("maspais", r"MAS PAIS"), ("mesmallorca", r"MES PER"), ("nc", r"NUEVA CANARIAS"), ("par", r"PARTIDO ARAGONES"), ("pnv", r"NACIONALISTA VASCO"), ("pp", r"PARTIDO POPULAR"),
    ("prc", r"REGIONALISTA DE CANTABRIA"), ("psoe", r"SOCIALISTA OBRERO"), ("pdecat", r"PDECAT|DEMOCRATA EUROPEU"), ("psc", r"PARTIT DELS SOCIALISTES"), ("podemosaltoaragon", r"ALTO ARAGON"), ("podemos", r"^PODEMOS"),
    ("sobiranistes", r"SOBIRANISTES"), ("sortu", r"SORTU"), ("unio", r"UNIO DEMOCRATICA"), ("upyd", r"PROGRESO Y DEMOCRACIA|UPYD"), ("upn", r"UNION DEL PUEBLO NAVARRO"), ("vox", r"^VOX"))]
COURT_LABEL = {"bloc": "Bloc Nacionalista Valencià", "equopv": "Verds Equo", "compromisq": "Compromís Q", "ipv": "Iniciativa del Poble Valencià", "alternatiba": "Alternatiba", "amaiur": "Amaiur", "anova": "Anova", "aralar": "Aralar", "bcomu": "Barcelona en Comú", "bilduc": "EH Bildu (coalición)", "cdc": "Convergència Democràtica (CDC)",
               "ciu": "Convergència i Unió (CiU)", "ea": "Eusko Alkartasuna", "enmarea": "En Marea", "euia": "Esquerra Unida i Alternativa", "icv": "Iniciativa per Catalunya Verds", "maspais": "Más País",
               "podemosaltoaragon": "Podemos-Ahora Alto Aragón en Común", "sobiranistes": "Sobiranistes", "sortu": "Sortu", "unio": "Unió Democràtica", "upyd": "UPyD", "teruelexiste": "Teruel Existe"}


def court_id(name: str) -> str:
    n = plain(name)
    hit = [k for k, rx in COURT if rx.search(n)]
    if not hit:
        raise KeyError(f"name not mapped in the Court's tables: {name}")
    return hit[0]


def words(pdf: Path, page: int) -> list[tuple]:
    x = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    return [(*map(float, m.groups()[:4]), html.unescape(m.group(5))) for m in re.finditer(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>', x)]


def lines(ws: list[tuple], tol: float = 2.6) -> list[tuple[float, list]]:
    out: list = []
    for w in sorted(ws, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        y = (w[1] + w[3]) / 2
        if out and abs(out[-1][0] - y) <= tol:
            out[-1][1].append(w)
        else:
            out.append([y, [w]])
    return [(y, sorted(v)) for y, v in out]


def court_table(pdf: Path, rep: int, page: int, kind: str, years) -> tuple[list[tuple[str, dict]], dict]:
    """Rows [(party id, {column: euros})] and the printed totals. Blank cells are absent: the Court leaves them empty when there is nothing."""
    cols = COLUMNS.get((kind, rep)) or COLUMNS.get(kind) or tuple(str(y) for y in years)
    page_lines = lines(words(pdf, page))
    cut = next(i for i, (_, v) in enumerate(page_lines) if any(w[4] == "TOTAL" for w in v))
    edge = [(w[2], w[4]) for w in page_lines[cut][1] if re.search(r"\d", w[4])]
    if len(edge) != len(cols):
        raise ValueError(f"I{rep} p. {page}: {len(edge)} totals for {len(cols)} columns")
    left = min(w[0] for w in page_lines[cut][1] if re.search(r"\d", w[4]))
    rows = []
    for y, v in page_lines[:cut]:
        cells, text, tail = {}, [], []
        for w in v:
            j = min(range(len(cols)), key=lambda c: abs(edge[c][0] - w[2]))
            if CELL.fullmatch(w[4]) and w[2] > left and abs(edge[j][0] - w[2]) <= 14 and (len(w[4]) > 1 or w[4] == "0"):
                cells[cols[j]] = w[4]
            elif w[2] <= left + 6 and not re.fullmatch(r"\(\d\)|\(\*+\)|[-–]|%", w[4]):
                text.append(w[4])
            elif re.fullmatch(r"\d", w[4]):                               # last digit of an amount cut by the width of its cell
                tail.append((w[2], w[4]))
        rows.append({"y": y, "name": " ".join(text), "cells": cells, "tail": tail})
    for i, r in enumerate(rows):
        for x, d in r["tail"]:
            for q in rows[max(0, i - 3):i]:
                for c, t in list(q["cells"].items()):
                    if re.search(r",\d$", t) and abs(edge[cols.index(c)][0] - x) < 60:
                        q["cells"][c] = t + d
    amounts = [r for r in rows if any("," in t for t in r["cells"].values())]
    for r in rows:                                                        # pieces of a long name, or a party with an empty line
        if r in amounts or not r["name"] or r["y"] < amounts[0]["y"] - 12:
            continue
        near = min(amounts, key=lambda q: abs(q["y"] - r["y"]))
        if abs(near["y"] - r["y"]) < 9:
            near.setdefault("parts", []).append(r)
    out: list[tuple[str, dict]] = []
    for r in amounts:
        name = " ".join(p["name"] for p in sorted(r.get("parts", []) + ([r] if r["name"] else []), key=lambda q: q["y"]))
        cells = {c: number(t) for c, t in r["cells"].items()}
        if name:
            out.append((court_id(name), cells))
        else:                                                             # an amount printed on a line of its own belongs to the row that does not add up without it
            (c, v), = cells.items()
            for _, q in out + [(court_id(a["name"]), {k: number(t) for k, t in a["cells"].items()}) for a in amounts if a["name"]]:
                if c not in q and abs(sum(x for k, x in q.items() if k not in ("total", "pct")) + v - q.get("total", 0)) < 0.02:
                    r["owner"] = q["total"]
    for r in amounts:                                                     # second pass, now that every named row exists
        if "owner" in r:
            q = next(q for _, q in out if q.get("total") == r["owner"])
            q.update({c: number(t) for c, t in r["cells"].items()})
    total = {c: number(e[1]) for c, e in zip(cols, edge)}
    return out, total


def table_faults(rows: list, total: dict) -> list[str]:
    """What does not add up, by column and by row. The known cases are listed in the method note."""
    bad = []
    for c, t in total.items():
        s = round(sum(r.get(c, 0) for _, r in rows), 2)
        if c != "pct" and abs(s - t) > 0.015:
            bad.append(f"columna {c}: filas {s:.2f}, total impreso {t:.2f}")
    if "total" in total:
        for k, r in rows:
            s = round(sum(v for c, v in r.items() if c not in ("total", "pct")), 2)
            if abs(s - r.get("total", 0)) > 0.015:
                bad.append(f"fila {k}: columnas {s:.2f}, total impreso {r.get('total', 0):.2f}")
    return bad


# ── Court of Auditors: balance sheets reproduced in each report ────────────────────────────────────────────────────────────
def pages(pdf: Path, cache: Path) -> list[str]:
    """Text of every page, with layout. Cached next to the derived data: the reports have up to a thousand pages."""
    if not cache.is_file() or cache.stat().st_mtime < pdf.stat().st_mtime:
        cache.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdftotext", "-layout", str(pdf), str(cache)], check=True, stderr=subprocess.DEVNULL)
    return cache.read_text(encoding="utf-8", errors="replace").split("\f")


HEADER = re.compile(r"(?m)^\s*(?:ACTIVO|DENOMINACI[ÓO]N)?((?:\s+20\d\d)+)\s*$")


def balances(text: list[str]) -> list[dict]:
    """One row per party and year: bank debt (long plus short term), net worth and total assets. The page is the one of the PDF.

    A few reports reproduce a balance as an image: those party-years are missing here and stay blank unless an annex gives them."""
    out = []
    for i, p in enumerate(text, 1):
        if not re.search(r"(?i)BALANCE DE SITUACI[ÓO]N", p) or not HEADER.search(p) or not re.search(r"A\) ACTIVO NO CORRIENTE", p) or re.search(r"(?i)SITUACI[ÓO]N INDIVIDUAL", p):
            continue
        years = [int(y) for y in HEADER.search(p).group(1).split()]
        head = [re.sub(r"\s+", " ", ln).strip() for ln in p.split("\n") if ln.strip()]
        k = next(j for j, ln in enumerate(head) if re.search(r"(?i)BALANCE DE SITUACI", ln))
        if any(re.match(r"A ?N ?E ?X ?O +(?!I\b)[IVX]+", ln) for ln in head[:k]):   # annexes of the members of a federation
            continue
        name = " ".join(ln for ln in head[:k] if not re.search(r"(?i)^ANEXO|Tribunal de Cuentas|Estados contables|^Ejercicio 20|\(en euros\)|^\d+$", ln))

        def row(rx: str) -> list[list[float]]:
            got = []
            for ln in p.split("\n"):
                if re.search(rx, ln, re.I):
                    n = [number(x) for x in MONEY.findall(ln)]
                    if n:
                        got.append(n)
            return got
        debt = row(r"deu\w*das? .*con entidades de cr[eé]dito|deudas a \w+ plazo (?:con )?entidades de cr")
        worth, assets = row(r"^\s*A\) PATRIMONIO NETO"), row(r"TOTAL ACTIVO")
        for j, y in enumerate(years):
            pick = lambda m: round(sum(r[j] for r in m if len(r) > j), 2)
            out.append({"partido": court_id(name), "ejercicio": y, "bancos": pick(debt), "patrimonio": pick(worth[:1]) if worth else None, "activo": pick(assets[:1]) if assets else None, "pagina": i})
    return out


# ── Court of Auditors: opinion on the accounts of each party ───────────────────────────────────────────────────────────────
SECTION = re.compile(r"\s*II\.\s?(\d+)\.?\s*[-–.]?\s+([A-ZÁÉÍÓÚÜÑÇ][^.]{2,120})$")
# The 2016 report prints the name of the party as an image: it is taken from the first sentence of the section.
FIRST_SENTENCE = re.compile(r"A\. RENDICI[ÓO]N DE (?:LAS )?CUENTAS Y ALCANCE DE LA CONTABILIDAD (?:La|El) (?:formaci[óo]n(?: pol[íi]tica)?|federaci[óo]n de partidos|coalici[óo]n(?= [“\"]))? ?(.{3,90}?)(?: \(| ha remitido|, federaci| es una)")
NEXT = r"(?:(?!En opini[óo]n del Tribunal|En relaci[óo]n con las cuentas|se deduce,? |B\.2\.? ).){0,1800}"
OPINION = re.compile(r"En opini[óo]n del Tribunal,? las cuentas anuales(?P<a>.{0,110}?) (?P<n1>no )?(?:re)?presentan fielmente(?P<b>" + NEXT + ")"
                     r"|se deduce,? (?:que,? )?(?:con las? limitaci[^,]{0,60}, )?(?:que )?las mismas (?P<n2>no )?reflejan(?P<c>" + NEXT + ")"
                     r"|(?:ejercicio (?P<y>20\d\d), )?(?P<x>no puede emitir una opini[óo]n|no ha sido posible emitir una opini[óo]n|no ha podido obtener evidencia suficiente y adecuada para expresar una opini[óo]n)(?P<d>.{0,260})")
ONLY = {(1532, "teruelexiste"): (2019,), (1532, "maspais"): (2019,)}              # created in 2019: the report has one year of accounts
REPORT_YEARS = {1262: (2014, 2015), 1378: (2016,), 1468: (2017,), 1532: (2018, 2019), 1573: (2020,), 1711: (2021, 2022)}
STAMP = re.compile(r"INFORME DE FISCALIZACI[ÓO]N APROBADO POR EL PLENO DEL TRIBUNAL DE CUENTAS EL [\d/]+S?(?: \d+)?|\d* ?Tribunal de Cuentas(?= [\dA-Z])")


def sections(text: list[str], rep: int) -> list[tuple[int, int, str]]:
    """[(first page, last page, heading)] of the part of the report about each party."""
    start = []
    for i, p in enumerate(text, 1):
        if rep == 1378:
            m = FIRST_SENTENCE.search(re.sub(r"\s+", " ", p))
            if m:
                start.append((i, m.group(1).strip()))
            continue
        for ln in p.split("\n"):
            m = SECTION.match(ln)
            if m and not re.search(r"\.{4}|\d$", ln) and not re.match(r"(?i)alegac|rendici", m.group(2)):
                start.append((i, m.group(2).strip()))
    return [(a, b - 1, name) for (a, name), (b, _) in zip(start, start[1:] + [(start[-1][0] + 14, "")])]


def opinions(text: list[str], rep: int) -> list[dict]:
    """One row per party and year: favorable, con salvedades, desfavorable or sin opinión, with the PDF page where the sentence starts."""
    out, seen = [], {}
    for a, b, name in sections(text, rep):
        pid = "compromis" if "COMPROM" in plain(name) else court_id(name)
        seen[pid] = seen.get(pid, 0) + 1
        if rep == 1262 and pid == "compromis" and seen[pid] == 1:           # 2014: one opinion per member; the conclusions sum them up as Coalició Compromís
            page = next(i for i, p in enumerate(text, 1) if "formaciones políticas: Aralar, Coalició Compromís, Coalición EH Bildu" in re.sub(r"\s+", " ", p))
            out.append({"partido": pid, "ejercicio": 2014, "opinion": "desfavorable", "informe": rep, "pagina": page})
            continue
        chunk, at = "", []
        for i in range(a, min(b, a + 6) + 1):
            at.append((len(chunk), i))
            chunk += STAMP.sub(" ", re.sub(r"\s+", " ", text[i - 1])) + " "
        for m in OPINION.finditer(chunk):
            tail = " ".join((m.group("b") or m.group("c") or m.group("d") or "").split()) + " "
            named = [int(y) for y in re.findall(r"20[12]\d", (m.group("a") or "") + (m.group("y") or tail if m.group("x") else ""))]
            years = [y for y in REPORT_YEARS[rep] if y in named]
            if not years:
                years = [2013 + seen[pid]] if rep == 1262 else list(ONLY.get((rep, pid), REPORT_YEARS[rep]))
            whole = re.match(r".{0,320}?(?:al cierre de[^.]{0,40}|operaciones)\. (?=[A-Z]|$)", tail)      # the sentence ends there: nothing is excepted
            kind = ("sin opinión" if m.group("x") else "desfavorable" if m.group("n1") or m.group("n2") else
                    "favorable" if whole and not re.search(r"excepto|salvedad", whole.group(0)) else "con salvedades")
            for y in years:
                out.append({"partido": pid, "ejercicio": y, "opinion": kind, "informe": rep, "pagina": max(i for o, i in at if o <= m.start())})
    return out


SENTENCE = re.compile(r"(?<![A-Z])(?<!\bart)(?<!\barts)(?<!\bapdo)\.\s+(?=[A-ZÁÉÍÓÚÑ“]|[a-z]\) |\d{1,2}\.\s|[−-] )|(?<=:)\s+(?=[a-z]\) )")
BREACH = re.compile(r"contravi|contrari[oa]|incumpl|vulnera|excedid|sobrepasa|en contra de|no (?:se )?ajust|no resulta conforme|no cumpl|prohibid|en ningún caso, están contempladas|no está contemplado", re.I)
RULE = re.compile(r"LOFPP|Ley 7/2012|límite (?:máximo )?(?:de 1\.000 euros|establecido)|legislación vigente|financiación pública que se enumeran")


def reproaches(text: list[str], rep: int = 1711) -> list[tuple[str, int, str, str]]:
    """What the last report states about each party: (party, PDF page, «opinion» or «ley», text). Every reason for its opinion on the accounts
    (numbered points and limits of the audit), and every sentence that ties a fact to a breach of the financing law or of the limit for cash payments."""
    out = []
    for a, b, name in sections(text, rep):
        pid = "compromis" if "COMPROM" in plain(name) else court_id(name)
        chunk, at = "", []
        for i in range(a, b + 1):
            at.append((len(chunk), i))
            chunk += STAMP.sub(" ", re.sub(r"\s+", " ", text[i - 1])).strip() + " "
        page = lambda o: max(i for s, i in at if s <= o)  # noqa: E731, B023
        verdicts = [m.start() for m in re.finditer(r"En opini[óo]n del Tribunal,? las cuentas anuales", chunk)]
        for j, s in enumerate(verdicts):
            stop = re.compile(r"\bB\.2\.? Balance|En opini[óo]n del Tribunal,? las cuentas anuales").search(chunk, s + 40)
            para = chunk[s:stop.start() if stop else s + 4000]
            cut = [m.start() for m in re.finditer(r"(?<=[:.])\s+\d{1,2}\.\s(?=[A-ZÁÉÍÓÚ])", para)]
            out += [(pid, page(s + x), "opinion", para[x:y].strip()) for x, y in zip(cut, cut[1:] + [len(para)])]
        limits = re.search(r"las siguientes limitaciones al alcance.{0,60}?:(.+?)Dada la importancia de las limitaciones", chunk)
        if limits:
            out += [(pid, page(limits.start(1) + m.start()), "opinion", m.group(0).strip()) for m in re.finditer(r"(?<=[\d:.]) \d\. (?:Las deficiencias|Las vulnerabilidades|No ha sido|A la vista|En relación).+?(?=\s\d\. (?:Las deficiencias|Las vulnerabilidades|No ha sido|A la vista|En relación)|$)", limits.group(1))]
        s = 0
        for m in [*SENTENCE.finditer(chunk), None]:
            said = chunk[s:m.start() if m else len(chunk)].strip()
            if BREACH.search(said) and RULE.search(said):
                out.append((pid, page(s), "ley", said))
            elif re.search(r"ha tenido como limitaci[óo]n al alcance|existe (?:una|otra) limitaci[óo]n", said):
                out.append((pid, page(s), "opinion", said))
            s = m.end() if m else s
    return out


# ── Court of Auditors: lists of sanctioning procedures ─────────────────────────────────────────────────────────────────────
# ── European Parliament: share of public money by member state ─────────────────────────────────────────────────────────────
COUNTRIES = {"Austria": "Austria", "Belgium": "Bélgica", "Bulgaria": "Bulgaria", "Croatia": "Croacia", "Cyprus": "Chipre", "Czech Republic": "Chequia", "Denmark": "Dinamarca", "Estonia": "Estonia", "Finland": "Finlandia", "France": "Francia",
             "Germany": "Alemania", "Greece": "Grecia", "Hungary": "Hungría", "Ireland": "Irlanda", "Italy": "Italia", "Latvia": "Letonia", "Lithuania": "Lituania", "Luxembourg": "Luxemburgo", "Malta": "Malta", "The Netherlands": "Países Bajos",
             "Poland": "Polonia", "Portugal": "Portugal", "Romania": "Rumanía", "Slovakia": "Eslovaquia", "Slovenia": "Eslovenia", "Spain": "España", "Sweden": "Suecia"}
PEER_PAGES = (17, 18)                                                             # table 1, printed pages 15 and 16


def peer_row(words: list[dict]) -> dict | None:
    """One line of table 1. words: {x0, text, size}; the marks of the footnotes are printed smaller and are left out."""
    body = [w for w in words if w["size"] > 8]
    name = " ".join(w["text"] for w in body if w["x0"] < 165)
    if name not in COUNTRIES:
        return None
    row: dict = {"pais": COUNTRIES[name], "ordinario": None, "electoral": None, "ambos": None, "por_habitante": None}
    for w in body:
        m = re.match(r"\d+(?:\.\d+)?", w["text"])
        if w["x0"] < 165 or not m:
            continue
        key = "ordinario" if w["x0"] < 250 else "electoral" if w["x0"] < 340 else "ambos" if w["x0"] < 430 else "por_habitante"
        if row[key] is None and (key == "por_habitante" or "%" in w["text"]):
            row[key] = float(m[0]) if key == "por_habitante" else int(m[0])
    return row


def peer_lines(words: list[dict], gap: float = 5) -> list[list[dict]]:
    """Words of one printed line, left to right. The figures of a row can sit a couple of points below its name."""
    lines: list = []
    for w in sorted(words, key=lambda w: w["bottom"]):
        if lines and w["bottom"] - lines[-1][0]["bottom"] <= gap:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(ws, key=lambda w: w["x0"]) for ws in lines]


def peers(pdf: Path) -> list[dict]:
    import pdfplumber
    with pdfplumber.open(pdf) as doc:
        return [{**r, "pagina": n} for n in PEER_PAGES for ws in peer_lines(doc.pages[n - 1].extract_words(extra_attrs=["size"])) if (r := peer_row(ws))]


MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def approved(text: list[str]) -> str:
    """Day the full Court approved the report, from its first pages: «en su sesión de 27 de junio de 2024» -> 2024-06-27."""
    m = re.search(r"(?:en su sesión de|sesión celebrada el|el día)\s*(\d{1,2}) de (\w+) de (\d{4})", re.sub(r"\s+", " ", " ".join(text[:12])))
    return f"{m[3]}-{MONTHS.index(m[2].lower()) + 1:02d}-{int(m[1]):02d}"


def ruled(pdf: Path) -> list[tuple[int, list[list[str]], str]]:
    """[(page, rows, text under the table)]. Rows and columns are the ones drawn with lines."""
    import pdfplumber
    out = []
    with pdfplumber.open(pdf) as doc:
        for n, pg in enumerate(doc.pages, 1):
            hs, vs = {}, {}
            for e in pg.edges:
                if e["x0"] < 50 or e["x1"] > 800:                           # stamp on the margin
                    continue
                if e["orientation"] == "h":
                    hs.setdefault(round(e["top"]), []).append((e["x0"], e["x1"]))
                else:
                    vs[round(e["x0"])] = vs.get(round(e["x0"]), 0) + e["bottom"] - e["top"]
            ws = pg.extract_words()
            if not hs:
                out.append((n, [], " ".join(w["text"] for w in ws)))
                continue
            left, right = min(a for v in hs.values() for a, _ in v), max(b for v in hs.values() for _, b in v)
            ys: list = []
            for y, v in sorted(hs.items()):
                if min(a for a, _ in v) < left + 3 and max(b for _, b in v) > right - 3 and (not ys or y - ys[-1] > 3):
                    ys.append(y)
            xs: list = []
            for x, length in sorted(vs.items()):
                if length > 0.3 * max(vs.values()) and (not xs or x - xs[-1] > 3):
                    xs.append(x)
            rows = []
            for a, b in zip(ys, ys[1:]):
                cells = []
                for c, d in zip(xs, xs[1:]):
                    w = [q for q in ws if a - 1 <= (q["top"] + q["bottom"]) / 2 <= b + 1 and c - 1 <= (q["x0"] + q["x1"]) / 2 <= d + 1]
                    cells.append(" ".join(q["text"] for q in sorted(w, key=lambda q: (round(q["top"] / 5), q["x0"]))))
                if any(cells):
                    rows.append(cells)
            out.append((n, rows, " ".join(q["text"] for q in ws if ys and q["top"] > ys[-1] and q["x0"] > 50)))
    return out


def sanctions(pdf: Path) -> list[dict]:
    """One row per procedure of a list, with the amount as printed. Fines are not added up here: some rows print the first amount and the revised one."""
    out = []
    for page, rows, _ in ruled(pdf):
        for r in rows:
            if r[0].startswith("ORIGEN"):
                continue
            if len(r) == 10:                                               # the list of the 2019 local elections has the applicable law in a column
                r = r[:4] + r[5:]
            if len(r) != 9:
                raise ValueError(f"{pdf.name} p. {page}: {len(r)} columns")
            fines = [number(x) for x in MONEY.findall(r[6].replace(", ", ","))]
            result = "multa" if fines else "no iniciado" if re.match(r"No iniciar", r[5], re.I) else "sin sanción"   # one row drops a charge and fines another
            out.append({"origen": r[0], "partido": re.sub(r"\s*\(\*+\)", "", r[1]).strip(), "nif": r[2].replace(" ", ""), "fecha": iso(r[3]), "infraccion": r[4], "resultado": result, "norma": r[5] if result == "multa" else "",
                        "importes": fines, "importe_impreso": r[6], "recurso": r[7], "resolucion": r[8], "pagina": page})
    return out


def iso(s: str) -> str:
    m = re.search(r"(\d\d?)/(\d\d?)/(\d{4})", s)
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else ""


# ── Platform of the Court: who filed ───────────────────────────────────────────────────────────────────────────────────────
STATUS = {"En plazo": "en plazo", "Fuera de plazo": "fuera de plazo", "No rendido": "no presentadas", "No aplica": "no aplica"}
