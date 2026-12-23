"""Turns the raw files of justicia_fetch.py into the data of /corrupcion/.

    .venv-integridad/bin/python etl/integridad_es/justicia_build.py [--check]

Writes ui/site/radar/data/corrupcion*.json (what the pages read), ui/site/public/datos/corrupcion/*.csv (what people
download) and etl/data/derived/integridad/justicia/controles.json (every check with its result). `--check` runs the
checks and writes nothing. Standard library only, plus `pdftotext` (poppler) for the PDF files.

Nothing here publishes the name of a convicted or pardoned person: `anonymous()` removes it from the pardon texts and
`leaks()` stops the build if any name in a decree title survives in its own row.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/justicia"
DERIVED = ROOT / "etl/data/derived/integridad/justicia"
SITE_DATA = ROOT / "ui/site/radar/data"
OPEN = ROOT / "ui/site/public/datos/corrupcion"

CHECKS: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append({"control": name, "ok": bool(ok), "detalle": detail})
    if not ok:
        print(f"CHECK FAILED: {name}: {detail}", file=sys.stderr)


def plain(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def squeeze(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


@cache
def pdf_text(path: Path) -> str:
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def warm() -> None:
    """Reads every PDF file at the start, several at a time: they are most of the running time."""
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(pdf_text, [f for d in ("cgpj", "ine", "otros", "europa") for f in sorted((RAW / d).rglob("*.pdf")) if f.name not in ("cuadro_justicia_2026.pdf", "eurobarometro_2024.pdf", "eurobarometro_2025.pdf")]))


# --- CGPJ: tables of the repository of corruption proceedings -----------------------------------------------------------

class _Tables(HTMLParser):
    """Every <table> as (class, rows of cell texts). The CGPJ pages nest no tables."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[tuple[str, list[list[str]]]] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append((dict(attrs).get("class") or "", []))
        elif tag == "tr" and self.tables:
            self.tables[-1][1].append([])
        elif tag in ("td", "th") and self.tables and self.tables[-1][1]:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self.tables[-1][1][-1].append(squeeze("".join(self._cell)))
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def tables(page: str) -> list[tuple[str, list[list[str]]]]:
    p = _Tables()
    p.feed(page)
    return p.tables


def integer(v: str) -> int | None:
    v = v.replace(".", "").strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else None


PEOPLE = ("hombres_es", "hombres_ue", "hombres_no_ue", "mujeres_es", "mujeres_ue", "mujeres_no_ue", "juridicas", "abiertos")
OUTCOMES = ("condena_conformidad", "condena_sin_conformidad", "condena_parcial", "absolucion", "otras")
FLOWS = {"ing": "ingresados", "rea": "reabiertos", "res": "resueltos", "pen": "pendientes", "dev": "devueltos"}
SCOPES = {"Tribunal Supremo": "Tribunal Supremo", "Audiencia Nacional": "Audiencia Nacional", "CC.AA.": "Comunidades", "Total": "Total"}


def cgpj_national(page: str) -> dict[str, dict[str, int]]:
    """Summary page (tipo=RN): people and cases sent to trial, and how the cases ended, by court level."""
    out: dict[str, dict[str, int]] = {s: {} for s in SCOPES.values()}
    for cls, rows in tables(page):
        head = rows[0][0] if rows and rows[0] else ""
        if "tablaI1" in cls:
            for r in rows[2:]:
                out[SCOPES[r[0]]] |= dict(zip(PEOPLE, map(integer, r[1:]), strict=True))
        elif "tablaP1" in cls:
            for r in rows[1:]:
                out[SCOPES[r[0]]]["remitidos"] = sum(integer(v) or 0 for v in r[1:])
        elif head in SCOPES:
            total = next(r for r in rows[1:] if r[0] == "Total")
            out[SCOPES[head]] |= dict(zip(OUTCOMES, map(integer, total[1:]), strict=True))
    return out


def cgpj_regions(page: str) -> dict[str, dict[str, int]]:
    """Page by region (tipo=CCAA). Flows of the criminal courts («penal») and provincial courts («audiencia»), and outcomes.

    Traps: columns change between quarterly and annual pages, so they are read by header; the small table of jury trials
    loses outcomes, so only the tables called TOTALES are used."""
    out: dict[str, dict[str, int]] = defaultdict(dict)
    for cls, rows in tables(page):
        key = next((c for c in cls.split() if re.fullmatch(r"tabla(I1|P1|P2|AP1_4|AP2_4|SCP3_4|SCP4_4)", c)), None)
        if not key:
            continue
        court = "penal" if key.startswith("tablaP") else "audiencia" if key.startswith("tablaAP") else "tsj"
        for r in rows:
            v = [integer(x) for x in r[1:]]
            if not v or None in v:
                continue
            region = "España" if r[0] == "España" else r[0]
            if key == "tablaI1":
                out[region] |= dict(zip(PEOPLE, v, strict=True))
            elif key in ("tablaP1", "tablaAP1_4", "tablaSCP3_4"):
                out[region] |= {f"{court}_{FLOWS[plain(h)[:3]]}": x for h, x in zip(rows[0][1:], v, strict=True)}
            else:
                out[region] |= {f"{court}_{o}": x for o, x in zip(OUTCOMES, v)}
    return dict(out)


def add_people(d: dict) -> dict:
    d["personas_fisicas"] = sum(d.get(k) or 0 for k in PEOPLE[:6])
    d["mujeres"] = sum(d.get(k) or 0 for k in PEOPLE[3:6])
    d["condenatorias"] = sum(d.get(k) or 0 for k in OUTCOMES[:3])
    d["sentencias"] = d["condenatorias"] + (d.get("absolucion") or 0)
    d["resoluciones"] = d["sentencias"] + (d.get("otras") or 0)
    return d


REGIONS = [
    # slug, name in the pages, "in the region", CGPJ row, INE prefix (convictions), INE name (population), extra population
    ("andalucia", "Andalucía", "en Andalucía", "Andalucía", "01", "Andalucía", ("Ceuta", "Melilla")),
    ("aragon", "Aragón", "en Aragón", "Aragón", "02", "Aragón", ()),
    ("asturias", "Asturias", "en Asturias", "Asturias", "03", "Asturias, Principado de", ()),
    ("illes-balears", "Illes Balears", "en Baleares", "Illes Balears", "04", "Balears, Illes", ()),
    ("canarias", "Canarias", "en Canarias", "Canarias", "05", "Canarias", ()),
    ("cantabria", "Cantabria", "en Cantabria", "Cantabria", "06", "Cantabria", ()),
    ("castilla-y-leon", "Castilla y León", "en Castilla y León", "Castilla y León", "07", "Castilla y León", ()),
    ("castilla-la-mancha", "Castilla-La Mancha", "en Castilla-La Mancha", "Castilla-La Mancha", "08", "Castilla - La Mancha", ()),
    ("cataluna", "Cataluña", "en Cataluña", "Cataluña", "09", "Cataluña", ()),
    ("comunitat-valenciana", "Comunitat Valenciana", "en la Comunitat Valenciana", "C.Valenciana", "10", "Comunitat Valenciana", ()),
    ("extremadura", "Extremadura", "en Extremadura", "Extremadura", "11", "Extremadura", ()),
    ("galicia", "Galicia", "en Galicia", "Galicia", "12", "Galicia", ()),
    ("madrid", "Comunidad de Madrid", "en Madrid", "Madrid", "13", "Madrid, Comunidad de", ()),
    ("murcia", "Región de Murcia", "en Murcia", "Murcia", "14", "Murcia, Región de", ()),
    ("navarra", "Navarra", "en Navarra", "Navarra", "15", "Navarra, Comunidad Foral de", ()),
    ("pais-vasco", "País Vasco", "en el País Vasco", "País Vasco", "16", "País Vasco", ()),
    ("la-rioja", "La Rioja", "en La Rioja", "La Rioja", "17", "Rioja, La", ()),
]


def build_cgpj() -> dict:
    nat, reg = {}, {}
    for f in sorted((RAW / "cgpj").glob("rn_*.html")):
        label = f.stem[3:]
        nat[label] = {k: add_people(v) for k, v in cgpj_national(f.read_text(encoding="utf-8", errors="replace")).items()}
        reg[label] = {k: v for k, v in cgpj_regions((RAW / f"cgpj/ccaa_{label}.html").read_text(encoding="utf-8", errors="replace")).items()}
    years = sorted(int(k[:4]) for k in nat if k.endswith("A"))
    quarters = sorted(k for k in nat if "T" in k)

    # A region's cases end in its criminal courts, provincial court or high court.
    for r in reg.values():
        for d in r.values():
            for o in OUTCOMES:
                d[o] = sum(d.get(f"{c}_{o}", 0) for c in ("penal", "audiencia", "tsj"))
            add_people(d)

    keys = [*PEOPLE, "remitidos", *OUTCOMES]
    bad = [(y, k) for y in years for k in keys if sum(nat[f"{y}T{q}"]["Total"].get(k) or 0 for q in (1, 2, 3, 4)) != nat[f"{y}A"]["Total"].get(k)]
    check("CGPJ: los cuatro trimestres suman el año (total nacional)", not bad, str(bad[:5]))
    rkeys = [*PEOPLE, "penal_ingresados", "penal_resueltos", "audiencia_ingresados", "audiencia_resueltos", *OUTCOMES]
    bad = [(y, r, k) for y in years for r in reg[f"{y}A"] for k in rkeys if sum(reg[f"{y}T{q}"][r].get(k, 0) for q in (1, 2, 3, 4)) != reg[f"{y}A"][r].get(k, 0)]
    check("CGPJ: los cuatro trimestres suman el año (comunidades)", not bad, str(bad[:5]))
    bad = [(p, k) for p, r in reg.items() for k in r["España"] if sum(v.get(k, 0) for n, v in r.items() if n != "España") != r["España"][k]]
    check("CGPJ: las 17 filas suman la fila España", not bad, str(bad[:5]))
    bad = [(p, o) for p in nat for o in OUTCOMES if nat[p]["Comunidades"][o] != reg[p]["España"][o]]
    check("CGPJ: el resumen nacional y la página por comunidades dan las mismas sentencias", not bad, str(bad[:5]))
    bad = [(p, o) for p in nat for o in OUTCOMES if sum(nat[p][s][o] for s in ("Tribunal Supremo", "Audiencia Nacional", "Comunidades")) != nat[p]["Total"][o]]
    check("CGPJ: Supremo, Audiencia Nacional y comunidades suman el total", not bad, str(bad[:5]))
    bad = [(y, c) for y in years for c in ("penal_pendientes", "audiencia_pendientes") if reg[f"{y}A"]["España"][c] != reg[f"{y}T4"]["España"][c]]
    check("CGPJ: los pendientes del año son los del cuarto trimestre (no se suman)", not bad, str(bad[:5]))
    check("CGPJ: 45 trimestres seguidos, de 2015T3 a 2026T3", len(quarters) == 45 and quarters[0] == "2015T3" and quarters[-1] == "2026T3", f"{len(quarters)} {quarters[0]} {quarters[-1]}")
    return {"nacional": nat, "comunidades": reg, "anos": years, "trimestres": quarters}


# --- CGPJ: final convictions (criminal records register) ----------------------------------------------------------------

def firmes(text: str) -> tuple[int, int]:
    """Cases and distinct convicted people of one quarterly PDF: the row «Suma Total», which is not the sum of the rows above."""
    m = re.findall(r"Suma Total\s+([\d.]+)\s+([\d.]+)", text)
    if len(m) != 1:
        raise ValueError(f"{len(m)} total rows")
    return integer(m[0][0]), integer(m[0][1])


def build_firmes() -> list[dict]:
    out = []
    for f in sorted((RAW / "cgpj/condenas_firmes").glob("*.pdf")):
        cases, people = firmes(pdf_text(f))
        out.append({"trimestre": f.stem, "causas": cases, "condenados": people})
    check("Registro de penados: 38 trimestres, de 2015T3 a 2024T4", len(out) == 38 and out[0]["trimestre"] == "2015T3" and out[-1]["trimestre"] == "2024T4", str(len(out)))
    before = [r["condenados"] / r["causas"] for r in out if r["trimestre"] < "2022T3"]
    after = [r["condenados"] / r["causas"] for r in out if r["trimestre"] >= "2022T3"]
    check("Registro de penados: personas por causa salta en 2022T3 (cambio de recuento)", max(before) <= 1 and sum(after) / len(after) > 1.5, f"antes hasta {max(before):.2f}, después {sum(after) / len(after):.2f} de media")
    return out


# --- INE: offences in final convictions of adults -----------------------------------------------------------------------

INE_CORE = {"19.1": "Prevaricación", "19.4": "Infidelidad en la custodia de documentos y secretos", "19.5": "Cohecho", "19.6": "Tráfico de influencias",
            "19.7": "Malversación", "19.8": "Fraudes y exacciones ilegales", "19.9": "Negociaciones y actividades prohibidas"}
INE_OTHER = {"19.2": "Abandono de destino y omisión del deber de perseguir delitos", "19.3": "Desobediencia y denegación de auxilio"}


def ine_rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig")), delimiter=";"))


def build_ine() -> dict:
    offences: dict[str, dict[int, int | None]] = defaultdict(dict)
    for r in ine_rows(RAW / "ine/25997.csv"):
        offences[r["Tipo de Delito"].split(" ")[0]][int(r["Periodo"])] = integer(r["Total"])
    years = sorted(offences["19"])
    # A blank is an offence with no conviction that year (the whole then equals the sum of the parts).
    bad = [y for y in years if sum((offences[k].get(y) or 0) for k in (*INE_CORE, *INE_OTHER)) != offences["19"][y]]
    check("INE: los apartados 19.1 a 19.9 suman el título 19", not bad, str(bad))
    regions: dict[str, dict[int, dict[str, int]]] = {}
    for r in ine_rows(RAW / "ine/26017.csv"):
        place, l2, l3, y = r["Comunidades y Ciudades Autónomas"], r["Tipo de Delito: Nivel 2"], r["Tipo de Delito: Nivel 3"], int(r["Periodo"])
        d = regions.setdefault(place[:2] or "00", {}).setdefault(y, {})
        n = integer(r["Total"]) or 0
        if not l2:
            d["todos"] = n
        elif l2.startswith("19 ") and not l3:
            d["administracion"] = n
        elif l3.startswith("19.3 "):
            d["desobediencia"] = n
    bad = [(y, k) for y in years for k in ("todos", "administracion", "desobediencia") if sum(regions[p][y].get(k, 0) for p in regions if p != "00") != regions["00"][y][k]]
    check("INE: las comunidades suman el total nacional", not bad, str(bad[:6]))
    length = {r["Duración del procedimiento"]: integer(r["Total"]) for r in ine_rows(RAW / "ine/80103.csv")}
    return {"anos": years, "delitos": {k: {y: offences[k].get(y) or 0 for y in years} for k in ("A", "19", *INE_CORE, *INE_OTHER)}, "comunidades": regions, "duracion": length}


def build_population() -> dict[str, dict[int, int]]:
    """Residents on 1 January by region (INE, Estadística Continua de Población)."""
    out: dict[str, dict[int, int]] = {}
    for s in json.loads((RAW / "ine/poblacion_ccaa.json").read_text(encoding="utf-8")):
        name = s["Nombre"].removeprefix("Total. Todas las edades. ").removesuffix(". Población. Número. ").replace("Total Nacional. Todas las edades. Total", "España")
        out[name] = {d["Anyo"]: int(d["Valor"]) for d in s["Data"] if d["T3_Periodo"] == "1 de enero de"}
    check("INE: 19 territorios suman la población de España", all(sum(v[y] for k, v in out.items() if k != "España") == out["España"][y] for y in range(2015, 2027)), "")
    return out


# --- BOE: pardons -------------------------------------------------------------------------------------------------------

MONTHS = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())} | {"setiembre": 9}
# Typing slips in real titles are accepted: «D41/1998», «1148 /2005», «2209/12004», «de 5 julio», «por la que se indulta».
TITLE = re.compile(r"^real decreto\s+D?[\d.]+\s*/\s*1?(\d{4})\s*,?\s*de\s+(\d{1,2})\S*(?:\s+de)?\s+([a-zé]+).*?por (?:el|la) que\s+(?:se\s+)?(?:concede (?:el )?)?indult", re.I)
OPERATIVE = re.compile(r"\b(?:Vengo|He venido|Dispongo)\b(?: en| a)?", re.I)
# The offences of the CGPJ corruption list as decrees name them. Judicial prevarication and secrets revealed by private
# people are other offences; «desobediencia» and military offences are out too.
OFFENCES = [
    ("Malversación", r"malversaci[oó]n"),
    ("Prevaricación", r"prevaricaci[oó]n(?!\s+(?:judicial|medioamb))"),
    ("Cohecho", r"cohecho|soborno"),
    ("Tráfico de influencias", r"tr[aá]fico de influencias?"),
    ("Fraudes y exacciones ilegales", r"exacci[oó]n ilegal|exacciones ilegales"),
    ("Negociaciones prohibidas a funcionarios", r"negociaciones (?:y actividades )?prohibidas"),
    ("Infidelidad en la custodia de documentos", r"la custodia de documento"),
    ("Revelación de secretos por funcionario", r"secretos?[^.;]{0,60}por funcionari"),
    ("Contra la Administración pública, sin más detalle", r"delitos? (?:de )?(?:continuado )?contra la administraci[oó]n p[uú]blica(?!, consistente en)"),
]
GOVERNMENTS = [("1996-05-05", "Felipe González"), ("2004-04-17", "José María Aznar"), ("2011-12-21", "José Luis Rodríguez Zapatero"), ("2018-06-02", "Mariano Rajoy"), ("9999", "Pedro Sánchez")]
_WORD = r"(?:[A-ZÁÉÍÓÚÑÜÀÈÒÇ][\wáéíóúñüàèòçÁÉÍÓÚÑ'’·.\-]*)"
_NAME = re.compile(rf"(?:don|doña|Don|Doña|D\.|D\.ª|Dña\.)\s+{_WORD}(?:\s+(?:{_WORD}|de|del|la|las|los|y|i|e|da|do|dos|van|von|ben|el|al)(?=[\s,.;]))*")


# Where the court that first convicted sits: decrees name a province, a city or a community.
COURTS = {w.replace("_", " "): slug for slug, words in {
    "andalucia": "Almería Cádiz Córdoba Granada Huelva Jaén Málaga Sevilla Andalucía Ceuta Melilla Algeciras", "aragon": "Huesca Teruel Zaragoza Aragón", "asturias": "Asturias Oviedo Gijón",
    "illes-balears": "Palma Baleares Balears", "canarias": "Las_Palmas Tenerife Canarias", "cantabria": "Santander Cantabria",
    "castilla-y-leon": "Ávila Burgos León Palencia Salamanca Segovia Soria Valladolid Zamora", "castilla-la-mancha": "Albacete Ciudad_Real Cuenca Guadalajara Toledo",
    "cataluna": "Barcelona Girona Gerona Lleida Lérida Tarragona Cataluña", "comunitat-valenciana": "Alicante Castellón Valencia Elche", "extremadura": "Badajoz Cáceres Extremadura",
    "galicia": "A_Coruña Coruña Lugo Ourense Orense Pontevedra Galicia Vigo", "madrid": "Madrid", "murcia": "Murcia Cartagena", "navarra": "Pamplona Navarra",
    "pais-vasco": "Álava Vitoria Bilbao Vizcaya Bizkaia Guipúzcoa San_Sebastián", "la-rioja": "Logroño Rioja"}.items() for w in words.split()}
COURT = re.compile(r"(?:Audiencia|Tribunal Superior de Justicia|Juzgados? de lo Penal|Juzgado de Instrucci[oó]n)\b(?! Nacional)[^.;]{0,90}?\bde (?:la |el |las )?(" + "|".join(sorted(map(re.escape, COURTS), key=len, reverse=True)) + r")\b")


def government(day: str) -> str:
    return next(g for end, g in GOVERNMENTS if day < end)


def anonymous(text: str, title: str) -> str:
    """Takes the pardoned person's name out of a sentence of the decree."""
    m = re.search(r"\b(?:don|doña|D\.|D\.ª|Dña\.)\s+(.+?)\.?$", title.strip(), re.I)
    if m:
        text = re.sub(rf"(?:don|doña|D\.|D\.ª|Dña\.)\s+{re.escape(m[1])}", "la persona condenada", text, flags=re.I)
    text = _NAME.sub(lambda k: "la persona condenada" + (k[0][-1] if k[0][-1] in ".," else ""), text)
    return re.sub(r"\ba la persona condenada\b,?", "a la persona condenada", text)


def leaks(text: str, title: str) -> list[str]:
    """Surnames of the title that are still in the text."""
    m = re.search(r"\b(?:don|doña|D\.|D\.ª|Dña\.)\s+(.+?)\.?$", title.strip(), re.I)
    words = [w for w in re.findall(r"[^\W\d_]{4,}", m[1] if m else "") if w[0].isupper()]
    return [w for w in words[1:] if re.search(rf"\b{re.escape(w)}\b", text)]


def scope(operative: str) -> str:
    o = plain(operative)
    if "conmut" in o or re.search(r"\b(por|a|en) otras? de\b", o):    # a few say «indultar la pena de prisión a otra de dos años»
        return "Cambia la pena por otra más leve"
    if re.search(r"\b(mitad|tercios?|tercera|cuart[ao]s?|quint[ao]s?|sext[ao]s?|decim[ao]s?|por ciento|parcialmente)\b|\b(ano|anos|mes|meses|dias)\b[^.,]{0,20} de las? penas?", o):
        return "Perdona una parte de la pena"
    return "Perdona lo que quedaba por cumplir"


def pardon(rec: dict) -> dict | None:
    """One decree. None when the document is not a pardon (corrections of errors, court rulings, procedure)."""
    m = TITLE.search(rec["titulo"])
    if not m:
        return None
    day = f"{m[1]}-{MONTHS[m[3].lower()]:02d}-{int(m[2]):02d}"
    if day[:4] < "1995":                      # «Real Decreto 1343/1977» is a 1997 decree with a typing slip
        day = rec["publicado"][:4] + day[4:]
    text = squeeze(rec["texto"])
    text = re.sub(r"(?<=[a-záéíóú])- (?=[a-záéíóú])", "", text)       # words cut at the end of a printed line
    o = OPERATIVE.search(text)
    before, after = (text[:o.start()], text[o.start():]) if o else (text, "")
    offences = [name for name, pat in OFFENCES if re.search(pat, before, re.I)]
    if re.search(r"Carrera Judicial|Procurador de los Tribunales", text) and "Prevaricación" in offences:
        offences.remove("Prevaricación")      # a judge or a court representative: other articles of the Penal Code, not in the list
    row = {"boe": rec["id"], "fecha": day, "publicado": rec["publicado"], "gobierno": government(day),
           "ministerio": "Defensa" if "Defensa" in rec["departamento"] else "Justicia", "delitos": offences}
    if not offences:
        return row
    c = re.search(r"(?:como|en concepto de|en calidad de)\s+(?:co)?(?:autor|c[oó]mplice|cooperador|responsable|encubridor|inductor|part[ií]cipe)", before)
    sentence = before[c.start():] if c else before
    sentence = re.split(r",? por hechos?,? (?:cometid|ocurrid|acaecid)|;? a propuesta de|,? en el que se han (?:considerado|tenido)|,? considerados los informes|, previa deliberaci|, visto", sentence)[0]
    pardoned = re.split(r",? a condici[oó]n de|,? quedando condicionad|\.\s+Dado en|\. Dado el", after)[0]
    f = re.search(r"hechos?,? cometid\w+ ([^;.]{0,90})", before)
    s = re.search(r"sentencia(?: firme)?(?: de fecha)?(?: del?)?(?: d[ií]a)? (\d{1,2})\S* de ([a-z]+) de (\d{4})", before)
    row |= {"condena": anonymous(sentence, rec["titulo"]).strip(" ,;"), "indulto": anonymous(pardoned, rec["titulo"]).strip(" ,;."), "alcance": scope(pardoned),
            "hechos": sorted({int(y) for y in re.findall(r"\b(19[5-9]\d|20[0-2]\d)\b", f[1].split("propuesta")[0])}) if f else [],
            "sentencia": f"{s[3]}-{MONTHS[s[2].lower()]:02d}-{int(s[1]):02d}" if s and s[2].lower() in MONTHS else "",
            "comunidad": COURTS[k[1]] if (k := COURT.search(before)) else ""}
    row["hechos"] = [y for y in row["hechos"] if not row["sentencia"] or y <= int(row["sentencia"][:4])]     # BOE-A-2000-24439 dates the facts three years after the ruling
    return row


def build_pardons() -> tuple[list[dict], list[dict]]:
    allrows, core, seen, lost = [], [], set(), []
    for line in (RAW / "boe/textos.jsonl").open(encoding="utf-8"):
        rec = json.loads(line)
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        row = pardon(rec)
        if row is None:
            if re.search(r"^real decreto", rec["titulo"], re.I):
                lost.append(rec["id"])
            continue
        allrows.append({k: row[k] for k in ("boe", "fecha", "publicado", "gobierno", "ministerio")} | {"lista": bool(row["delitos"])})
        if row["delitos"]:
            left = leaks(row["condena"] + " " + row["indulto"], rec["titulo"])
            if left:
                raise SystemExit(f"{rec['id']}: a surname is still in the text")
            core.append(row)
    check("BOE: todos los reales decretos de indulto se leen", not lost, str(lost[:5]))
    allrows.sort(key=lambda r: (r["fecha"], r["boe"]))
    core.sort(key=lambda r: (r["fecha"], r["boe"]))
    return allrows, core


# --- Prison -------------------------------------------------------------------------------------------------------------

def build_prison() -> dict:
    """People in prison on 1 January 2025 whose main offence is on the corruption list. One date is all that is published."""
    folder = RAW / "cgpj/poblacion_reclusa"
    counts: Counter = Counter()
    parts = {}
    for who, f in {"Estado": "20250101_poblacin_reclusa_nacional_ministerio_interior.pdf", "Cataluña": "20250101_poblacin_reclusa_generalitat_de_catalua.pdf",
                   "País Vasco": "20250101_poblacin_reclusa_pas_vasco.pdf"}.items():
        text = pdf_text(folder / f)
        if who == "Cataluña":                 # first table: any offence of the list; second: only as the main one, like the others
            text = text[text.index("con el delito principal"):]
        rows = re.findall(r"^ *([A-ZÁÉÍÓÚÑ ]*?) {2,}((?:\d+ +)+\d+) *$", text, re.M)
        last = ""
        for name, numbers in rows:
            n = integer(numbers.split()[-1])
            if name == "TOTAL":
                parts[who] = n
            else:
                counts[name or "ABUSO SEXUAL DEL FUNCIONARIO"] += n      # the only label printed on two lines
            last = name
        assert last == "TOTAL", f
    total = integer(re.search(r"TOTAL +[\d.]+ +[\d.]+ +[\d.]+ +([\d.]+)", pdf_text(RAW / "ine/presos_2024.pdf"))[1])
    check("Prisiones: los delitos suman el total de cada administración", sum(counts.values()) == sum(parts.values()), f"{sum(counts.values())} {parts}")
    names = {"PREVARICACIÓN": "Prevaricación", "PREVARICACION DE AUTORIDADES O FUNCIONARIOS": "Prevaricación de autoridades o funcionarios", "COHECHO": "Cohecho", "MALVERSACION": "Malversación", "FRAUDE": "Fraude",
             "SOBRE LA ORDENACION DEL TERRITORIO": "Ordenación del territorio", "ABUSO SEXUAL DEL FUNCIONARIO": "Abuso sexual del funcionario en su cargo"}
    return {"fecha": "2025-01-01", "total": sum(parts.values()), "administraciones": parts, "delitos": {names[k]: v for k, v in counts.most_common() if v}, "presos": total, "presos_fecha": "2024-12-31"}


# --- Anti-Corruption Prosecutor: open cases and the wait for a trial -----------------------------------------------------

BANDS = ("Menos de 1 año", "De 1 a 2 años", "De 2 a 3 años", "De 3 a 4 años", "De 4 a 5 años", "De 5 a 6 años", "De 6 a 7 años", "7 años o más")


def waits(page: str) -> list[dict]:
    """The two tables of the yearly report: from the prosecutor's accusation to the first day of the trial.

    A case with no date yet carries the day the table was made (7 April 2026), so its wait is a minimum. Five of them lack
    the word «Pendiente» that marks the rest."""
    tables_ = [t for _, t in tables(page) if t and t[0][0] == "Procedimiento"]
    made = date(2026, 4, 7)
    out = []
    for court, rows in zip(("Audiencia Nacional", "Caso ERE, en Sevilla"), tables_, strict=True):
        for r in rows[1:]:
            days = [date(int(d[6:]), int(d[3:5]), int(d[:2])) for c in r for d in re.findall(r"\d\d/\d\d/\d{4}", c)]
            said = re.search(r"(\d+) años? (\d+) mes\w* (\d+) días?", " ".join(r))
            years = (days[-1] - days[0]).days / 365.25
            if abs(years - (int(said[1]) + int(said[2]) / 12 + int(said[3]) / 365)) > 0.12:
                raise ValueError(f"dates and length do not fit: {r}")
            state = "sin fecha" if "Pendiente" in r or days[-1] == made else "con fecha" if days[-1] > made else "empezado"
            out.append({"tribunal": court, "anos": years, "estado": state})
    return out


def build_prosecutor(workbook) -> dict:
    rows = waits((RAW / "otros/fiscalia_esperas.html").read_text(encoding="utf-8"))
    check("Fiscalía: 78 causas de la Audiencia Nacional y 63 del caso ERE, y sus fechas cuadran con la espera que publica", Counter(r["tribunal"] for r in rows) == {"Audiencia Nacional": 78, "Caso ERE, en Sevilla": 63}, str(len(rows)))
    courts = {}
    for court in ("Audiencia Nacional", "Caso ERE, en Sevilla"):
        w = [r for r in rows if r["tribunal"] == court]
        bands = Counter(min(int(r["anos"]), 7) for r in w)
        courts[court] = {"causas": len(w), "tramos": [bands[i] for i in range(8)], "mediana": round(median(r["anos"] for r in w), 1), "maximo": round(max(r["anos"] for r in w), 1), "estados": dict(Counter(r["estado"] for r in w))}
    book = workbook(RAW / "otros/fiscalia_actividad.xlsx")
    open_cases = {int(r["C"]): int(r["D"]) for r in book["Series anuales"] if isinstance(r.get("C"), float) and 2000 < r["C"] < 2100}
    table = book["Actividad"]
    head = next(r for r in table if r.get("D") == 2025.0)
    series = {}
    for key, label in {"nuevos": "Procedimientos nuevos", "acusaciones": "Acusaciones formuladas", "en_tramite": "Procedimientos judiciales en trámite", "denuncias": "Denuncias recibidas"}.items():
        r = next(r for r in table if str(r.get("B", "")).startswith(label))
        series[key] = {int(head[c]): int(r[c]) for c in sorted("DEFGHIJKLM", reverse=True)}
    check("Fiscalía: sus dos tablas dan los mismos procedimientos en trámite de 2016 a 2025", all(open_cases[y] == n for y, n in series["en_tramite"].items()), str(series["en_tramite"]))
    grows = [y for y in range(2017, 2026) if series["en_tramite"][y] - series["en_tramite"][y - 1] == series["nuevos"][y]]
    check("Fiscalía: lo que llama «en trámite» sube en 7 de 9 años justo lo que entra, así que no descuenta lo terminado (no es un recuento de causas abiertas)", len(grows) == 7, str(grows))
    text = squeeze(re.sub(r"<[^>]+>", " ", html.unescape((RAW / "otros/fiscalia_resumen.html").read_text(encoding="utf-8"))))
    m = re.search(r"han dictado (\d+) sentencias en instancia.*?De ellas, (\d+) han sido condenatorias con juicio celebrado y (\d+) de conformidad, (\d+) absolutorias", text)
    rulings = [int(x) for x in m.groups()]
    check("Fiscalía: las sentencias de 2025 suman", rulings[0] == sum(rulings[1:]), str(rulings))
    return {"esperas": {"fecha": "2026-04-07", "tramos": BANDS, "tribunales": courts, "total": len(rows), "tres_o_mas": sum(r["anos"] >= 3 for r in rows), "cinco_o_mas": sum(r["anos"] >= 5 for r in rows), "mediana": round(median(r["anos"] for r in rows), 1)},
            "en_tramite": open_cases, "series": series, "sentencias_2025": rulings}


def prosecutor_rows(f: dict) -> list[dict]:
    """The prosecutor's two tables in long form. Only counts: the source names companies in some separate pieces."""
    names = {"nuevos": "Procedimientos nuevos", "acusaciones": "Acusaciones formuladas", "en_tramite": "Procedimientos en los que ha intervenido (la memoria los llama «en trámite» y no descuenta los terminados)", "denuncias": "Denuncias recibidas"}
    rows = [{"dato": names[k], "organo": "Fiscalía Anticorrupción", "ano": y, "tramo": "", "valor": n} for k, v in f["series"].items() for y, n in v.items()]
    e = f["esperas"]
    return rows + [{"dato": f"Causas según lo que llevan esperando juicio desde la acusación, a {e['fecha']}", "organo": court, "ano": "", "tramo": band, "valor": n}
                   for court, w in e["tribunales"].items() for band, n in zip(e["tramos"], w["tramos"], strict=True)]


def build_context() -> dict:
    """Two yardsticks: how long all criminal cases take, and what the asset recovery office took in."""
    text = pdf_text(RAW / "otros/justicia_dato_a_dato_2025.pdf")
    criminal = text[text.index("Órganos de la Jurisdicción Penal\n", text.index("DURACIÓN ESTIMADA DE LOS ASUNTOS\n")):]
    number = lambda pattern, t: float(re.search(pattern + r"\s+([\d,]+)", t)[1].replace(",", "."))  # noqa: E731
    office = pdf_text(RAW / "otros/orga_2025.pdf")
    offences = office[office.index("DELITOS EN EXPEDIENTES INICIADOS\n"):]
    out = {"meses_penal": number(r"Juzgados de lo Penal", criminal), "meses_sumarios": number(r"ESPAÑA", criminal[criminal.index("Audiencias Provinciales. Sumarios"):]),
           "orga": {"expedientes": int(number(r"Expedientes iniciados", office)), "ingresos": round(float(re.search(r"Ingresos \(sólo €\)\s+([\d.,]+)", office)[1].replace(".", "").replace(",", ".")), 2),
                    "cohecho": int(number(r"Delitos de cohecho", offences)), "prevaricacion": int(number(r"Delitos de prevaricación", offences)), "negocios": int(number(r"Delitos de corrupción en los negocios", offences)), "malversacion": len(re.findall("malversación", offences, re.I))}}
    said = {k: squeeze(re.sub(r"<[^>]+>", " ", html.unescape((RAW / f"otros/fiscalia_{k}.html").read_text(encoding="utf-8")))) for k in ("sentencias", "administracion")}
    whole = lambda s: int(s.replace(".", ""))  # noqa: E731
    everything = {}
    for key, court, deals in (("penal", r"Juzgados de lo penal en procedimientos abreviados y juicios rápidos", r"habrían dictado ([\d.]+) condenas precedidas de la conformidad"),
                              ("audiencias", r"Audiencias provinciales en procedimientos abreviados, sumarios y jurados", r"sentencias condenatorias, ([\d.]+) sentencias vinieron precedidas por la prestación de conformidad")):
        n = [whole(x) for x in re.search(court + r" ([\d.]+) ([\d.]+) ([\d.]+)", said["sentencias"]).groups()]
        everything[key] = {"sentencias": n[0], "condenatorias": n[1], "absolutorias": n[2], "conformidad": whole(re.search(deals, said["sentencias"])[1])}
    check("Contexto: las sentencias de todos los delitos de 2025 suman", all(v["sentencias"] == v["condenatorias"] + v["absolutorias"] for v in everything.values()), str(everything))
    out["todos_los_delitos"] = {k: sum(v[k] for v in everything.values()) for k in ("sentencias", "condenatorias", "absolutorias", "conformidad")}
    out["sin_datos"] = "confirma que a fecha de hoy no se cuenta con datos estadísticos fiables"
    check("Contexto: la Fiscalía dice que no tiene datos fiables de las causas abiertas", out["sin_datos"] in said["administracion"])
    check("Contexto: duración media de los asuntos penales y oficina de bienes decomisados, leídos", out["meses_penal"] == 11.3 and out["meses_sumarios"] == 16.9 and out["orga"]["expedientes"] == 618, str(out))
    return out


# --- Putting it together ------------------------------------------------------------------------------------------------

YEARS = range(2016, 2026)          # full years of the CGPJ series
FIELDS = {"personas": "personas_fisicas", "mujeres": "mujeres", "juridicas": "juridicas", "procedimientos": "abiertos", "sentencias": "sentencias", "condenatorias": "condenatorias",
          "conformidad": "condena_conformidad", "sin_conformidad": "condena_sin_conformidad", "parcial": "condena_parcial", "absolutorias": "absolucion", "otras": "otras"}


def short(d: dict) -> dict:
    return {k: d.get(v) or 0 for k, v in FIELDS.items()}


def flows(d: dict) -> dict:
    """Cases received, ended and pending in the courts that try them (criminal and provincial courts)."""
    return {k: sum(d.get(f"{c}_{k}") or 0 for c in ("penal", "audiencia")) for k in ("ingresados", "resueltos", "pendientes")}


def build_regions(c: dict, ine: dict, people: dict, pardons: list[dict], ledger: dict) -> list[dict]:
    extra_ine = {"Ceuta": "18", "Melilla": "19"}
    out = []
    for slug, name, where, row, code, pname, extra in REGIONS:
        pop = {y: n + sum(people[e][y] for e in extra) for y, n in sorted(people[pname].items())}
        codes = [code, *(extra_ine[e] for e in extra)]
        firm = {y: sum(ine["comunidades"][k][y].get("administracion", 0) - ine["comunidades"][k][y].get("desobediencia", 0) for k in codes) for y in ine["anos"]}
        years = {y: short(c["comunidades"][f"{y}A"][row]) | flows(c["comunidades"][f"{y}A"][row]) for y in YEARS}
        quarters = {q: c["comunidades"][q][row]["personas_fisicas"] for q in c["trimestres"]}
        total = {k: sum(v[k] for v in years.values()) for k in ("personas", "juridicas", "procedimientos", "sentencias", "condenatorias", "absolutorias", "otras")}
        years_people = sum(pop[y] for y in YEARS)
        top = max((q for q in quarters if "2016" <= q[:4] <= "2025"), key=quarters.get)
        out.append({"slug": slug, "nombre": name, "en": where, "incluye": list(extra), "poblacion": pop, "anos": years, "trimestres": quarters, "firmes": firm, "total": total,
                    "pendientes": flows(c["comunidades"][c["trimestres"][-1]][row])["pendientes"],
                    "tasa": round(1e5 * total["personas"] / years_people, 2), "firmes_total": sum(firm[y] for y in YEARS), "tasa_firmes": round(1e5 * sum(firm[y] for y in YEARS) / years_people, 2),
                    "mayor_trimestre": [top, quarters[top]], "indultos": sum(p["comunidad"] == slug for p in pardons), "casos": [x["id"] for x in ledger["casos"] if x["comunidad"] == slug]})
    # In two quarters of 2016 the national page counts 14 people (2 cases) that the page by region does not place anywhere.
    left = {y: d for y in YEARS if (d := c["nacional"][f"{y}A"]["Comunidades"]["personas_fisicas"] - sum(r["anos"][y]["personas"] for r in out))}
    check("Comunidades: las 17 suman las personas enviadas a juicio, salvo 14 de 2016 sin comunidad", left == {2016: 14}, str(left))
    check("Comunidades: las 17 suman los delitos con condena firme de España", sum(r["firmes_total"] for r in out) == sum(ine["delitos"]["19"][y] - ine["delitos"]["19.3"][y] for y in YEARS))
    return out


def build_governments(allrows: list[dict], core: list[dict], today: str) -> list[dict]:
    out, start = [], "1996-01-01"
    for end, name in GOVERNMENTS:
        last = min(end, today)
        years = (date.fromisoformat(last) - date.fromisoformat(start)).days / 365.25
        n, k = sum(r["gobierno"] == name for r in allrows), sum(r["gobierno"] == name for r in core)
        out.append({"nombre": name, "desde": start, "hasta": last, "anos": round(years, 2), "decretos": n, "lista": k, "decretos_ano": round(n / years, 1), "lista_ano": round(k / years, 1)})
        start = end
    return out


def gap(rows: list[dict]) -> dict:
    """How long after the facts came the ruling, and how long after it the pardon (medians, in years)."""
    wait = [(date.fromisoformat(r["fecha"]) - date.fromisoformat(r["sentencia"])).days / 365.25 for r in rows if r["sentencia"]]
    trial = [int(r["sentencia"][:4]) - max(r["hechos"]) for r in rows if r["sentencia"] and r["hechos"]]
    return {"hechos_sentencia": median(trial), "con_hechos": len(trial), "sentencia_indulto": round(median(wait), 1), "con_sentencia": len(wait)}


def build_all() -> tuple[dict[str, dict], dict[str, list[dict]]]:
    """Every site file and every CSV, not written yet."""
    import justicia_europa
    import justicia_sentencias

    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    seen: dict[str, str] = {}
    for name, m in manifest.items():
        seen[name.split("/")[0]] = max(seen.get(name.split("/")[0], ""), m["retrieved"])
    today = max(seen.values())
    warm()
    c, register, ine, people = build_cgpj(), build_firmes(), build_ine(), build_population()
    cross_check(c, justicia_europa.workbook)
    allrows, core = build_pardons()
    europe = justicia_europa.build(RAW, pdf_text, check)
    wanted = {d for x in justicia_sentencias.CASES for d in (*x["docs"], x["cita_doc"]) if d.startswith("BOE-")}
    decrees = {r["id"]: r["texto"] for r in map(json.loads, (RAW / "boe/textos.jsonl").open(encoding="utf-8")) if r["id"] in wanted}
    wrong = justicia_sentencias.problems(decrees)
    check("Sentencias firmes: cada cita, referencia y documento existe", not wrong, "; ".join(wrong))
    ledger = justicia_sentencias.export()
    regions = build_regions(c, ine, people, core, ledger)

    nat = c["nacional"]
    spain = {y: c["comunidades"][f"{y}A"]["España"] for y in YEARS}
    core_ine = {y: sum(ine["delitos"][k][y] for k in INE_CORE) for y in ine["anos"]}
    waits = sorted(x["anos_hasta_firme"] for x in ledger["casos"] if x["anos_hasta_firme"] is not None)
    hub = {
        "consulta": today, "consultas": seen, "ultimo_trimestre": c["trimestres"][-1],
        "anos": {y: short(nat[f"{y}A"]["Total"]) for y in YEARS},
        "trimestres": {q: short(nat[q]["Total"]) for q in c["trimestres"]},
        "organos": {y: {s: short(nat[f"{y}A"][s]) for s in ("Tribunal Supremo", "Audiencia Nacional", "Comunidades")} for y in YEARS},
        "supremo": {q: short(nat[q]["Tribunal Supremo"]) for q in c["trimestres"] if any(nat[q]["Tribunal Supremo"].get(k) for k in ("personas_fisicas", "abiertos", *OUTCOMES))},
        "tribunales": {y: {k: spain[y].get(k, 0) for k in ("penal_ingresados", "penal_resueltos", "penal_pendientes", "audiencia_ingresados", "audiencia_resueltos", "audiencia_pendientes")} for y in YEARS},
        "ine": {"anos": ine["anos"], "nombres": INE_CORE | INE_OTHER, "delitos": {k: list(v.values()) for k, v in ine["delitos"].items()}, "nucleo": core_ine},
        "duracion": ine["duracion"], "registro": register, "prision": build_prison(), "poblacion": people["España"],
        "fiscalia": build_prosecutor(justicia_europa.workbook), "contexto": build_context(),
        "espera_sentencias": {"casos": len(waits), "mediana": median(waits), "minimo": waits[0], "maximo": waits[-1]},
        "regiones": [{k: r[k] for k in ("slug", "nombre", "tasa", "tasa_firmes", "total")} for r in regions],
    }
    years = sorted({int(r["fecha"][:4]) for r in allrows})
    pardons = {
        "consulta": today, "anos": {y: [sum(r["fecha"][:4] == str(y) for r in allrows), sum(r["fecha"][:4] == str(y) for r in core)] for y in years},
        "gobiernos": build_governments(allrows, core, today), "delitos": dict(Counter(d for r in core for d in r["delitos"]).most_common()),
        "alcance": dict(Counter(r["alcance"] for r in core).most_common()), "mayor_dia": list(Counter(r["fecha"] for r in allrows).most_common(1)[0]), "tiempos": gap(core), "lista": core,
    }
    places = {r[0]: r[1] for r in REGIONS}
    areas = [("España", "Total"), ("Tribunal Supremo", "Tribunal Supremo"), ("Audiencia Nacional", "Audiencia Nacional")]
    cases_csv = [{"trimestre": q, "ambito": label, **short(nat[q][key]), "ingresados": "", "resueltos": "", "pendientes": ""} for q in c["trimestres"] for label, key in areas]
    cases_csv += [{"trimestre": q, "ambito": r[1], **short(c["comunidades"][q][r[3]]), **flows(c["comunidades"][q][r[3]])} for q in c["trimestres"] for r in REGIONS]
    wide = europe["encuesta"]["extendida"]
    files = {
        "procesos_cgpj.csv": sorted(cases_csv, key=lambda r: r["trimestre"]),
        "condenas_firmes_ine.csv": [{"ano": y, "codigo": k, "delito": (INE_CORE | INE_OTHER | {"19": "Contra la Administración pública", "A": "Todos los delitos"})[k], "delitos_con_condena_firme": n}
                                    for k, v in ine["delitos"].items() for y, n in v.items()],
        "condenas_firmes_ine_comunidades.csv": [{"ano": y, "comunidad": r["nombre"] + (", Ceuta y Melilla" if r["incluye"] else ""), "delitos_contra_la_administracion_sin_desobediencia": n, "poblacion": r["poblacion"].get(y, "")} for r in regions for y, n in r["firmes"].items()],
        "condenas_firmes_registro.csv": register,
        "indultos.csv": [{"boe": r["boe"], "fecha": r["fecha"], "publicado": r["publicado"], "gobierno": r["gobierno"], "delitos_de_la_lista": r["delitos"], "condena": r["condena"], "indulto": r["indulto"],
                          "alcance": r["alcance"], "anos_de_los_hechos": r["hechos"], "fecha_sentencia": r["sentencia"], "comunidad_del_tribunal": places.get(r["comunidad"], "")} for r in core],
        "indultos_todos.csv": [{"boe": r["boe"], "fecha": r["fecha"], "publicado": r["publicado"], "gobierno": r["gobierno"], "ministerio": r["ministerio"], "delito_de_la_lista": "sí" if r["lista"] else "no"} for r in allrows],
        "percepcion.csv": [{"pais": justicia_europa.COUNTRIES[k], "indicador": what, "ano": y, "valor": n} for what, table in
                           (("Índice de Percepción de la Corrupción (0 a 100; más es mejor)", europe["indice"]["nota"]), ("Cree que la corrupción está extendida en su país (%)", wide)) for k in justicia_europa.COUNTRIES for y, n in table[k].items()],
        "recomendaciones_europa.csv": [{"organismo": "GRECO (Consejo de Europa)", "recomendacion": r["numero"], "tema": r["sobre"], "pide": r["pide"], "ano": 2025, "estado": r["estado"], "cita": ""} for r in europe["greco"]["recomendaciones"]]
                                      + [{"organismo": "Comisión Europea", "recomendacion": "", "tema": r["tema"], "pide": r["pide"], "ano": y, "estado": a["nivel"], "cita": a["cita"]} for r in europe["comision"]["recomendaciones"] for y, a in r["avances"].items()],
        "fiscalia_anticorrupcion.csv": prosecutor_rows(hub["fiscalia"]),
        "sentencias_firmes.csv": [{k: x[k] for k in ("nombre", "tribunal", "fecha", "resolucion", "ecli", "hechos", "nivel", "administracion", "cargos", "partido", "delitos", "resumen", "importes", "responsabilidad", "despues", "cita")}
                                  | {"cita_url": x["cita_fuente"]["url"], "documentos": [d["url"] for d in x["documentos"]]} for x in ledger["casos"]],
    }
    site = {"corrupcion.json": hub, "corrupcion_comunidades.json": {"consulta": today, "anos": list(YEARS), "comunidades": regions}, "corrupcion_indultos.json": pardons,
            "corrupcion_sentencias.json": {"consulta": today, **ledger}, "corrupcion_europa.json": {"consulta": today, **europe}}
    return site, files


def cross_check(c: dict, workbook) -> None:
    """The CGPJ also publishes each quarter as a spreadsheet: people and outcomes by region must be the ones of its pages."""
    order = {"primer": 1, "segundo": 2, "tercer": 3, "cuarto": 4}
    clean = lambda s: re.sub(r"[ \-]", "", plain(s)).replace("comunitat", "c.")  # noqa: E731
    rows, wrong = 0, []
    for f in sorted((RAW / "cgpj/ficheros").glob("*Resumen-nacional.xlsx")):
        m = re.search(r"del-(\w+)-trimestre-(\d{4})", f.name)
        quarter = c["comunidades"][f"{m[2]}T{order[m[1]]}"]
        names = {clean(k): k for k in quarter}
        book = {k.strip(): v for k, v in workbook(f).items()}
        for sheet, columns, keys in (("JI ACUSADOS", "BCDEFGH", PEOPLE[:7]), ("J Penal terminacion", "BCDEF", [f"penal_{o}" for o in OUTCOMES]), ("AP terminacion", "QRSTU", [f"audiencia_{o}" for o in OUTCOMES])):
            for r in book[sheet]:
                name = names.get(clean(str(r.get("A", ""))))
                if name:
                    rows += 1
                    if [int(r.get(k) or 0) for k in columns] != [quarter[name].get(k) or 0 for k in keys]:
                        wrong.append((f.name, sheet, name))
    check("CGPJ: personas y sentencias de sus hojas de cálculo son las de sus páginas", rows >= 900 and not wrong, f"{rows} filas, {len(wrong)} distintas {wrong[:3]}")


def csv_text(rows: list[dict]) -> str:
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows({k: "; ".join(map(str, v)) if isinstance(v, list) else v for k, v in r.items()} for r in rows)
    return f.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="run every check and write nothing")
    a = ap.parse_args()
    site, files = build_all()
    out = {SITE_DATA / k: json.dumps(v, ensure_ascii=False, separators=(",", ":")) for k, v in site.items()} | {OPEN / k: csv_text(v) for k, v in files.items()}
    heavy = [p.name for p, t in out.items() if len(t.encode()) > (2 << 20 if p.suffix == ".json" else 8 << 20)]
    check("Tamaños: cada JSON pesa como mucho 2 MB y cada CSV 8 MB", not heavy, str(heavy))
    bad = [x for x in CHECKS if not x["ok"]]
    if not a.check and not bad:
        for folder in (SITE_DATA, OPEN, DERIVED):
            folder.mkdir(parents=True, exist_ok=True)
        for p, t in out.items():
            p.write_text(t, encoding="utf-8")
            print(f"{len(t.encode()) / 1024:8.0f} KB  {p.relative_to(ROOT)}")
        (DERIVED / "controles.json").write_text(json.dumps(CHECKS, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(CHECKS) - len(bad)} of {len(CHECKS)} checks passed" + ("; nothing written" if a.check or bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
