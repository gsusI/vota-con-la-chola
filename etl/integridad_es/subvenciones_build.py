#!/usr/bin/env python3
"""Builds the published data of /subvenciones/ from the tables of subvenciones_load.py and the texts on disk.

    .venv-integridad/bin/python etl/integridad_es/subvenciones_build.py [--check]

Order of a full run: subvenciones_fetch.py, subvenciones_load.py, this.

Money is the gross grant equivalent of each aid (what a loan or a guarantee is worth to whoever receives it), as the
database itself gives it. The yearly payment to renewable plants, set by law, is registered as aid but is unlike any other
grant: it is kept apart and named. Before writing anything it checks that every quote used in the copy is in its document.
Writes ui/site/radar/data/subvenciones/*.json and the CSV files of ui/site/public/datos/subvenciones/.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402
from pyarrow import table as pa_table  # noqa: E402

from etl.integridad_es import contracts_publish as C, municipal_build as M, subvenciones_fetch as F, subvenciones_grupos as groups, subvenciones_load as L  # noqa: E402
from etl.integridad_es.tildes import accents, office, tidy  # noqa: E402

DATA = ROOT / "ui/site/radar/data/subvenciones"
OPEN = ROOT / "ui/site/public/datos/subvenciones"
REGIONS_FILE = ROOT / "ui/site/radar/data/corrupcion_comunidades.json"
FIRMS = ROOT / "ui/site/public/datos/contratos/empresas.csv"
TOWNS = ROOT / "ui/site/public/datos/municipios/municipios.csv"
YEAR, YEARS, FIRST = F.YEAR, F.YEARS, F.FIRST
PUBLIC = ("locales", "administraciones", "publicas")
PRIVATE = ("empresas", "sociedad", "otras")
ABROAD = "extranjeras"                                    # foreign and international bodies (CERN, UN agencies): neither private nor Spanish public
TOOLS = {"SUBVENCIÓN y ENTREGA DINERARIA SIN CONTRAPRESTACIÓN": "Subvención", "PRÉSTAMO": "Préstamo", "GARANTÍA": "Garantía", "VENTAJA FISCAL": "Ventaja fiscal", "OTROS INSTRUMENTOS DE AYUDA": "Otro"}
WAYS = ("comparada", "abierta", "varios", "uno", "")     # compared; open call, not compared; no call, several recipients; no call, only one; not looked up
NAMED = set("ABCDFGNPQRSUVW")                             # tax ids that never belong to a person nor to a community of a few people
ADDRESSES = ROOT / "etl/integridad_es/subvenciones_direcciones.csv"      # every page ever published: nif, direccion
CALL = "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/"
DNI = re.compile(r"\b(\d{8}|[XYZ]\d{7})[- ]?([A-Z])\b")
# 'Dª Nombre Apellido Apellido' inside the title of a call: three or more names after a form of address
SOMEBODY = re.compile(r"\b(D\.ª|D[ªñÑ]a?\.?|DÑA\.?|D\.|[Dd]on|DON|[Dd]oña|DOÑA)\s+(?!(?i:benito|quijote|bosco|godina|fadrique|rodrigo|sancho|menc))(?:(?!(?:POR|PARA|EL|LA|EN|CON|QUE|AL|DEL|DE|Y)\b)[A-ZÁÉÍÓÚÜÑ][\wáéíóúüñ'-]+\s+){2,3}(?!(?:POR|PARA|EL|LA|EN|CON|QUE|AL|DEL|DE|Y)\b)[A-ZÁÉÍÓÚÜÑ][\wáéíóúüñ'-]+")
REGIONS = {"ANDALUCÍA": "andalucia", "ARAGÓN": "aragon", "PRINCIPADO DE ASTURIAS": "asturias", "CANARIAS": "canarias", "CANTABRIA": "cantabria", "CASTILLA-LA MANCHA": "castilla-la-mancha",
           "CASTILLA Y LEÓN": "castilla-y-leon", "CATALUÑA": "cataluna", "COMUNITAT VALENCIANA": "comunitat-valenciana", "EXTREMADURA": "extremadura", "GALICIA": "galicia", "ILLES BALEARS": "illes-balears",
           "LA RIOJA": "la-rioja", "COMUNIDAD DE MADRID": "madrid", "REGIÓN DE MURCIA": "murcia", "COMUNIDAD FORAL DE NAVARRA": "navarra", "PAÍS VASCO": "pais-vasco"}
SMALL_REGIONS = {"CIUDAD AUTÓNOMA DE CEUTA": "Ceuta", "CIUDAD AUTÓNOMA DE MELILLA": "Melilla"}
MINISTRIES = {
    "MINISTERIO PARA LA TRANSICIÓN ECOLÓGICA Y EL RETO DEMOGRÁFICO": ("transicion-ecologica", "Transición Ecológica"), "MINISTERIO DE CIENCIA, INNOVACIÓN Y UNIVERSIDADES": ("ciencia", "Ciencia, Innovación y Universidades"),
    "MINISTERIO DE INDUSTRIA Y TURISMO": ("industria-y-turismo", "Industria y Turismo"), "MINISTERIO PARA LA TRANSFORMACIÓN DIGITAL Y DE LA FUNCIÓN PÚBLICA": ("transformacion-digital", "Transformación Digital y Función Pública"),
    "MINISTERIO DE HACIENDA": ("hacienda", "Hacienda"), "MINISTERIO DE ASUNTOS EXTERIORES, UNIÓN EUROPEA Y COOPERACIÓN": ("exteriores", "Asuntos Exteriores"), "MINISTERIO DE TRABAJO Y ECONOMÍA SOCIAL": ("trabajo", "Trabajo"),
    "MINISTERIO DE POLÍTICA TERRITORIAL Y MEMORIA DEMOCRÁTICA": ("politica-territorial", "Política Territorial"), "MINISTERIO DE AGRICULTURA, PESCA Y ALIMENTACIÓN": ("agricultura", "Agricultura, Pesca y Alimentación"),
    "MINISTERIO DE JUVENTUD E INFANCIA": ("juventud-e-infancia", "Juventud e Infancia"), "MINISTERIO DE EDUCACIÓN, FORMACIÓN PROFESIONAL Y DEPORTES": ("educacion", "Educación, Formación Profesional y Deportes"),
    "MINISTERIO DE CULTURA": ("cultura", "Cultura"), "MINISTERIO DE DERECHOS SOCIALES, CONSUMO Y AGENDA 2030": ("derechos-sociales", "Derechos Sociales, Consumo y Agenda 2030"),
    "MINISTERIO DE TRANSPORTES Y MOVILIDAD SOSTENIBLE": ("transportes", "Transportes"), "MINISTERIO DEL INTERIOR": ("interior", "Interior"), "MINISTERIO DE IGUALDAD": ("igualdad", "Igualdad"),
    "MINISTERIO DE INCLUSIÓN, SEGURIDAD SOCIAL Y MIGRACIONES": ("inclusion", "Inclusión, Seguridad Social y Migraciones"), "MINISTERIO DE SANIDAD": ("sanidad", "Sanidad"),
    "MINISTERIO DE ECONOMÍA, COMERCIO Y EMPRESA": ("economia", "Economía, Comercio y Empresa"), "MINISTERIO DE VIVIENDA Y AGENDA URBANA": ("vivienda", "Vivienda y Agenda Urbana"),
    "MINISTERIO DE LA PRESIDENCIA, JUSTICIA Y RELACIONES CON LAS CORTES": ("presidencia-y-justicia", "Presidencia y Justicia"), "MINISTERIO DE DEFENSA": ("defensa", "Defensa")}
# The State auditor's yearly reports: checks finished, checks that end asking for money back, share of the checked aid to be returned.
CONTROL = {
    2013: (122, 68, 24.43, "De los 122 controles emitidos, 68 concluyen proponiendo la exigencia de reintegro", "supone el 24,43% del importe total de subvención controlada"),
    2014: (117, 88, 26.36, "De los 117 controles terminados, 88 concluyen proponiendo la exigencia de reintegro", "supone el 26,36% del importe total de subvención controlada"),
    2015: (113, 60, 36, "De los 113 controles terminados, 60 concluyen proponiendo la exigencia de reintegro", "supone el 36 % del importe total de subvención controlada"),
    2016: (108, 71, 17, "De los 108 controles terminados, 71 concluyeron proponiendo al respectivo órgano concedente que exigiera el reintegro", "supone el 17% del importe total de subvención controlada"),
    2017: (85, 44, 7, "De los 85 controles terminados, 44 concluyeron proponiendo la exigencia de reintegro", "supone el 7% del importe total de subvención controlada"),
    2018: (112, 52, 7, "De los 112 controles terminados, 52 concluyeron proponiendo la exigencia de reintegro", "supone el 7% del importe total de subvención controlada"),
    2019: (111, 51, 11, "De los 111 controles terminados, 51 concluyeron proponiendo la exigencia de reintegro", "supone el 11% del importe total de subvención controlada"),
    2020: (159, 90, 10.4, "De los 159 controles terminados, 90 concluyeron proponiendo la exigencia de reintegro", "supone el 10,4 % del importe total de"),
    2021: (141, 90, 5, "De los 141 controles terminados, 90 concluyeron proponiendo la exigencia de", "supone el 5% del importe total de subvención"),
    2022: (129, 81, 9, "De los 129 controles terminados, 81 concluyeron proponiendo la exigencia de", "supone el 9% del importe total de ayuda controlada"),
    2023: (136, 82, 18, "De los 136 controles terminados, 82 concluyeron proponiendo la exigencia de reintegro", "supone el 18%"),
    2024: (138, 80, 32, "De los 138 controles terminados, 80 concluyeron proponiendo la exigencia de reintegro", "supone el 32"),
    2025: (119, 69, 21, "De los 119 controles terminados, 69 concluyeron proponiendo la exigencia de reintegro", "supone el 21%"),
}
QUOTES = {
    "memoria-igae-2023.pdf": ["2.498 Ayuntamientos (88% población nacional)", "La Comunidad Autónoma del País Vasco, que está pendiente de un Acuerdo para el suministro de la información"],
    "manual-convocatorias.pdf": ["Las subvenciones en las que no es posible realizar una convocatoria pública por razones de interés público, social, económico o humanitario",
                                 "Instrumental. Aquellas subvenciones o ayudas públicas en las que no hay acto administrativo de convocatoria", "que invita a los potenciales beneficiarios a que presenten sus solicitudes",
                                 "La concesión de las subvenciones se realiza mediante la comparación de las solicitudes presentadas"],
    "preguntas-2023.pdf": ["Con la salvedad de que hay que examinar la normativa particular de sus bases o convocatoria, se puede decir con carácter general que Sí son subvenciones",
                           "Sí que hay que registrar las asignaciones a los grupos políticos municipales en la BDNS", "La falta de suministro de información por parte de las administraciones"],
    "rd-130-2019.xml": ["en cualquier caso, debe aportarse antes de que finalice el mes siguiente al de su producción", "Las entidades que integran la administración local"],
    "ley-38-2003.xml": ["El procedimiento ordinario de concesión de subvenciones se tramitará en régimen de concurrencia competitiva", "Con carácter excepcional, aquellas otras subvenciones en que se acrediten razones de interés público",
                        "no cumplan con la obligación de suministro de información, se impondrá una multa, previo apercibimiento, de 3000 euros, que podrá reiterarse mensualmente"],
}


# ---------------------------------------------------------------------- texts

def text(name: str) -> str:
    path = F.RAW / "textos" / name
    if name.endswith(".pdf"):
        t = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    else:                                   # the consolidated law keeps every version of each article: only the one in force counts
        blocks = ET.fromstring(path.read_bytes()).iter("bloque")
        t = " ".join(" ".join(max(b.iter("version"), key=lambda v: (v.get("fecha_vigencia") or "", v.get("fecha_publicacion") or "")).itertext()) for b in blocks if b.find("version") is not None)
    return re.sub(r"\s+", " ", t.replace("ﬁ", "fi").replace("ﬂ", "fl"))


def check_texts() -> None:
    wanted = {**{k: list(v) for k, v in QUOTES.items()}}
    for y, (*_, a, b) in CONTROL.items():
        wanted.setdefault(f"memoria-igae-{y}.pdf", []).extend([a, b])
    bad = [(f, q) for f, qs in wanted.items() for t in [re.sub(r"[•\s]+", " ", text(f))] for q in qs if re.sub(r"\s+", " ", q) not in t]
    if bad:
        raise SystemExit("not found word for word:\n" + "\n".join(map(str, bad)))


# ---------------------------------------------------------------------- helpers

def r0(v) -> int:
    return round(v or 0)


def pc(a, b, nd: int = 1):
    return round(100 * (a or 0) / b, nd) if b else None


def rows(con, sql: str, *args) -> list[dict]:
    cur = con.execute(sql, args)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def write_json(name: str, data) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str) + "\n", encoding="utf-8")


def write_csv(name: str, header: list[str], body: list) -> int:
    OPEN.mkdir(parents=True, exist_ok=True)
    with (OPEN / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(body)
    return len(body)


class Names:
    """One readable name per organisation: ours if it is in the table of names, the one in the contracts section, or the database's, tidied."""

    def __init__(self, con) -> None:
        self.raw = dict(con.execute("select nif, name from who").fetchall())
        self.firms = {r["nif"]: r["empresa"] for r in csv.DictReader(FIRMS.open(encoding="utf-8"))} if FIRMS.exists() else {}

    def __call__(self, nif: str) -> str:
        if nif in groups.NAMES:
            return groups.NAMES[nif]
        name = re.sub(r" *\([^()]*\bD\. [^()]*\)?", "", self.raw.get(nif, "").lstrip("* "))            # '(Coronel D. Nombre Apellido)': who signs, not the name
        return accents(tidy(C.company(name) or self.firms.get(nif, ""))) or nif


# ---------------------------------------------------------------------- town halls

PROVINCES = {"ILLES BALEARS / ISLAS BALEARES": "07", "NAFARROA / NAVARRA": "31"}         # the two that municipal_build does not know under this spelling
# Names in the database that are not the official one, inside their province
SPELLED = {("03", "FACHECA"): "03067", ("08", "BIGUES I RIELLS"): "08023", ("12", "BENLLOCH"): "12029", ("12", "HERBÉS"): "12068", ("17", "BRUNYOLA"): "17028", ("17", "CALONGE"): "17034",
           ("17", "CASTELL-PLATJA D'ARO"): "17048", ("17", "MASARAC"): "17100", ("31", "GOÑI"): "31118", ("31", "NOÁIN (VALLE DE ELORZ)/NOAIN (ELORTZIBAR)"): "31088", ("46", "ALGIMIA DE ALFARA"): "46030"}
NOT_TOWN = re.compile(r"(DIPUTACI|CABILDO|(CONSELL|CONSEJO) (INSULAR|COMARCAL)|.*MAN[CK]OMUN|LA XARA|CONSORCI|COMARCA|[AÁ]REA |.*ENTIDAD LOCAL|ELA |ENTIDAT MUNICIPAL|ENTIDAD METROP|CONCEJO DE|COMUNIDAD DE VILLA|JUNTA GENERAL)")
SPENT = 50_000                       # EUR a year on aid from which a town hall without calls is listed


def town_calls(base: dict[str, dict]) -> tuple[dict[str, dict], list, dict[str, str]]:
    """Calls registered by each town hall and its bodies: {ine: {year: calls, 'last': day}}, bodies without a town, and call -> ine."""
    m = M.Matcher(base, {})
    names, lost = defaultdict(set), []
    twins: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for prov in F.read("organos-LOCAL.json.gz"):
        pc = PROVINCES.get(prov["descripcion"]) or M.province_code(prov["descripcion"])
        assert pc, prov["descripcion"]
        for t in prov.get("children") or []:
            n = t["descripcion"]
            code = None if NOT_TOWN.match(n) else SPELLED.get((pc, n)) or m.find(pc, n, "bdns")
            if code:
                names[n].add(code)
                twins[n] += [(code, b["id"]) for b in t.get("children") or []]
            elif not NOT_TOWN.match(n):
                lost.append((prov["descripcion"], n))
    out: dict[str, dict] = {c: {"calls": Counter(), "last": ""} for cs in names.values() for c in cs}
    of: dict[str, str] = {}

    def add(code: str, r: dict) -> None:
        o = out[code]
        o["calls"][int(r["fechaRecepcion"][:4])] += 1
        o["last"] = max(o["last"], r["fechaRecepcion"][:10])
        of[r["numeroConvocatoria"]] = code
    for f in sorted((F.RAW / "locales").glob("20*.json.gz")):
        for r in F.read(f"locales/{f.name}")["content"]:
            if len(names.get(r["nivel2"], ())) == 1:
                add(next(iter(names[r["nivel2"]])), r)
    for n, codes in names.items():
        if len(codes) > 1:
            for code, body in twins[n]:
                for r in F.read(f"locales/organo-{body}.json.gz")["content"]:
                    add(code, r)
    return out, lost, of


def accounts() -> dict[str, dict]:
    """What each town hall spent in YEAR on aid to families and non-profit bodies (articles 48 and 78 of the budget) and to firms (47 and 77)."""
    out = {}
    for r in F.read(f"cuentas/liquidaciones-{YEAR}.json.gz"):
        if r["code"].endswith("AA000"):
            g = r["g"]
            out[r["code"][:5]] = {"people": r["people"], "aid": g.get("48", 0) + g.get("78", 0), "firms": g.get("47", 0) + g.get("77", 0), "all": sum(v for k, v in g.items() if len(k) == 1)}
    return out


# ---------------------------------------------------------------------- the grants of the year

def prepare(con) -> None:
    """w: the grants of YEAR to organisations, each with the way it was given. Tax breaks (their own deadline and rules) and the
    yearly payment to renewable plants are left out and reported apart."""
    con.execute(f"""create temp table w as select g.*, coalesce(c.form, '') form, c.eu from g left join c using (call)
        where y = {YEAR} and tool <> 'VENTAJA FISCAL' and call <> '{L.RENEWABLES}'""")
    several = [c for c, n in F.read("solos.json").items() if n > 1]            # one beneficiary in YEAR, others in other years
    con.register("s", pa_table({"call": several or [""]}))
    con.execute("create temp table alone as select call from w where form = 'directa' and call not in (select call from s) group by call having count(distinct nif) = 1")
    con.execute("update w set form = case when call in (select call from alone) then 'uno' else 'varios' end where form = 'directa'")
    con.execute("update w set l2 = replace(l2, chr(160), ' '), l3 = replace(l3, chr(160), ' ')")


def subject(text: str) -> str:
    """The title of a call, without names or tax ids of people, in sentence case if it came in capitals, cut at a word."""
    swap = lambda m: "[DNI]" if "TRWAGMYFPDXBNJZSQVHLCKE"[int(m[1].translate(str.maketrans("XYZ", "012"))) % 23] == m[2] else m[0]  # noqa: E731
    t = SOMEBODY.sub(r"\1 [nombre]", DNI.sub(swap, re.sub(r"\s+", " ", text or ""))).strip(" .")
    letters = [c for c in t if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.75:
        t = accents(sentence(t))
    return t if len(t) <= 170 else t[:165].rsplit(" ", 1)[0].rstrip(" ,.;:-(") + "…"


def sentence(t: str) -> str:
    """'CONVENIO CON LA C.A. DE MURCIA' -> 'Convenio con la C.A. de Murcia': proper names of places and bodies come back in capitals."""
    keep = lambda w: w != "Y" and (re.search(r"\d|\.\w", w) or (w.isalpha() and len(w) <= 5 and not re.search("[AEIOUÁÉÍÓÚ]", w)) or w.strip("()\"'“”,;:.") in KEEP_UP)  # noqa: E731
    out = [w if keep(w) else "-".join(p if keep(p) else p.lower() for p in w.split("-")) for w in t.split(" ")]
    t = " ".join(out)
    t = PLACES.sub(lambda m: PROPER[m[0].lower()], t)
    t = re.sub(r"[^\W\d_]{2,}", lambda m: capital(m[0]) if m[0].islower() else m[0], t)
    return t[:1].upper() + t[1:]


def capital(w: str) -> str:
    """The usual capitals of a word. Its own accents stay, if it came with any: 'consellería' is Galician and 'conselleria' Catalan."""
    known = CASE.get(L.plain(w))
    return w if not known else known if w.isascii() else w.upper() if known.isupper() else w[0].upper() + w[1:]


CASE: dict[str, str] = {}                   # set by main(): CARITAS -> Cáritas, FEAFES -> FEAFES


def casing(con, names: list[str]) -> dict[str, str]:
    """How people write each word in the middle of a sentence, learnt from the titles of the same database that are not in capitals:
    it takes a capital if it has one there at least eight times out of ten. Words hardly seen there take it from our names of organisations."""
    seen: dict[str, Counter] = defaultdict(Counter)
    for t, in con.execute("select title from title order by call").fetchall():
        letters = [c for c in t if c.isalpha()]
        if len(letters) >= 20 and sum(c.isupper() for c in letters) / len(letters) <= 0.3:
            for m in re.finditer(r"(?<=[^\W\d_A-Z] )[^\W\d_]{2,}|(?<=[,;)] )[^\W\d_]{2,}", t):
                seen[L.plain(m[0])][m[0]] += 1
    out = {}
    for n in names:
        for w in re.findall(r"[^\W\d_]{4,}", n):
            if not w.islower() and seen[L.plain(w)].total() < 3:
                out.setdefault(L.plain(w), w)
    for k, c in seen.items():
        big = Counter({w: n for w, n in c.items() if w.isupper() or w.istitle()})
        if c.total() >= (3 if len(k) > 3 else 20) and big.total() >= (0.8 if len(k) > 3 else 0.95) * c.total():
            out[k] = min(big, key=lambda w: (-big[w], w))
    return out


KEEP_UP = {"UE", "MRR", "PRTR", "NGEU", "UTE", "SA", "SL", "SAU", "SLU", "ONG", "ONCE", "ESO", "FP", "UGT", "CCOO", "CEOE", "CEPYME", "DANA", "IDAE", "CDTI", "I+D", "I+D+I", "I+D+i", "FEDER", "FSE", "UNRWA", "ACNUR", "UNICEF", "ODS", "PYME", "PYMES", "IVACE", "UPTA", "ATA", "ASAJA",
           "COAG", "UPA", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "ACB", "VP", "CERN", "AIE", "OEI", "AECID", "UOC", "RTVCYL", "TDT", "IBI", "IRPF", "TIC", "TICS", "AMPA", "CD", "CF", "CB", "UD", "SAD", "EPE", "IAE", "IVA", "UNED", "IB3", "IRSST", "PRL", "IMSERSO", "INAEM", "SEPE", "AECID", "UE", "ESS", "EPA", "CEE", "FEMP", "FAFFE", "OTAN", "ONU", "PSTD", "ICEX", "EMVS", "ACNUR", "OPE", "AJE", "RSC", "EEUU", "UPV", "EHU"}
PLACE_NAMES = ("Andalucía|Aragón|Asturias|Principado|Balears|Baleares|Canarias|Cantabria|Castilla|León|La Mancha|Cataluña|Catalunya|Extremadura|Galicia|La Rioja|Madrid|Murcia|Navarra|País Vasco|Euskadi|Valencia|Valenciana|Alicante|Castellón|Ceuta|Melilla|Sevilla|Málaga|"
               "Cádiz|Córdoba|Granada|Huelva|Jaén|Almería|Zaragoza|Huesca|Teruel|Tenerife|Gran Canaria|Las Palmas|Lanzarote|Fuerteventura|La Palma|La Gomera|El Hierro|Mallorca|Menorca|Ibiza|Eivissa|Formentera|Barcelona|Tarragona|Girona|Lleida|Bizkaia|Gipuzkoa|Álava|Burgos|"
               "Valladolid|Salamanca|Segovia|Soria|Ávila|Zamora|Palencia|Toledo|Cuenca|Guadalajara|Albacete|Ciudad Real|Badajoz|Cáceres|Coruña|Lugo|Ourense|Pontevedra|Vigo|Santiago|Pamplona|Vitoria|Bilbao|Gijón|Oviedo|Santander|Cartagena|España|Unión Europea|Ucrania|Palestina|Rusia|Marruecos")
PROPER = {n.lower(): n for n in PLACE_NAMES.split("|")}
# Towns whose name is also a common word: their capital does not come back
COMMON = set("alba aspe bailén barrios cabra camas canals el campello la unión las torres los barrios marín mos museros nules oliva olivar onda parla picanya pinto poblete pola puebla rota sada silla soto torrent tías valls vera vilar villar zas foz "
             "utiel son ames el viso la victoria la algaba el puerto els poblets santa fe santa cruz san fernando pobla la pobla cambre cée cee outes teo val do dubra benavente medio cudeyro reina marina la roda la carolina el arahal la garriga la puebla el rosario la nucia".split())


def places(base: dict[str, dict]) -> re.Pattern:
    """Every place whose capital is put back: provinces, regions and towns of 5,000 people or more ('Hospitalet de Llobregat, L'' as people write it)."""
    for t in base.values():
        for n in t["name"].split("/"):
            n = re.sub(r"^(.+), (\S+)$", lambda m: f"{m[2]}{'' if m[2].endswith(chr(39)) else ' '}{m[1]}", n.strip())
            if (t["pop"].get(YEAR) or 0) >= 5_000 and len(n) > 3 and n.lower() not in COMMON and n.split(" ")[0].lower() not in {"son", "val"}:
                PROPER.setdefault(n.lower(), n)
    return re.compile(r"\b(" + "|".join(sorted(map(re.escape, PROPER), key=len, reverse=True)) + r")\b", re.I)


PLACES = re.compile("(?!)")                 # set by main()


@lru_cache(None)
def body(name: str) -> str:
    """A public body as people write it."""
    return office(C.spelling(name))


def giver(level: str, l2: str, l3: str | None) -> str:
    """Who gives, in few words: a ministry, a region, a provincial council, a town hall..."""
    if level == "ESTADO":
        return f"Ministerio de {MINISTRIES[l2][1]}" if l2 in MINISTRIES else body(l2)
    if level == "AUTONOMICA":
        return REGION_NAME.get(l2) or body(l2)
    if level == "LOCAL" and (not l3 or l3 == l2) and not NOT_TOWN.match(l2):
        return "Ayuntamiento de " + body(l2)
    return body(l3 or l2)


REGION_NAME: dict[str, str] = {}


def ways(con, where: str, by: str = "") -> dict:
    """EUR by the way each grant was given, in the order of WAYS, for everybody or for each value of a column."""
    out: dict = defaultdict(lambda: [0.0] * len(WAYS))
    for *k, form, aid in con.execute(f"select {by + ',' if by else ''} form, sum(aid) from w where {where} group by all").fetchall():
        out[k[0] if by else ""][WAYS.index(form)] += aid
    return {k: [round(v) for v in vs] for k, vs in out.items()} if by else [round(v) for v in out[""]]


def delay(con, where: str) -> list:
    """[grants, registered late, EUR, EUR late, median days until registered, more than a year]"""
    n, late, eur, eur_late, mid, year = con.execute(f"select count(*), coalesce(sum(late::int), 0), sum(aid), coalesce(sum(aid) filter (late), 0), median(wait), coalesce(sum((wait > 365)::int), 0) from w where {where}").fetchone()
    return [n, late, r0(eur), r0(eur_late), r0(mid), year]


def biggest(con, where: str, size: int) -> list[dict]:
    """Grants to private organisations given without a call and only to them: one row per organisation and call."""
    named = "', '".join(sorted(NAMED))
    return rows(con, f"""select nif, call, any_value(title.title) title, round(sum(aid)) eur, max(d)::varchar d, any_value(l1) l1, any_value(l2) l2, any_value(l3) l3 from w join title using (call)
        where {where} and form = 'uno' and kind in {PRIVATE} and nif[1] in ('{named}') group by nif, call order by eur desc, call limit {size}""")


def portrait(con, where: str, size: int = 15) -> dict:
    """What the page of a region or a ministry says about its grants of YEAR."""
    n, aid, orgs = con.execute(f"select count(*), sum(aid), count(distinct nif) from w where {where}").fetchone()
    named = "', '".join(sorted(NAMED))
    return {
        "n": n, "eur": r0(aid), "orgs": orgs, "kinds": ways(con, where, "kind"), "late": delay(con, where),
        "top": [[r["nif"], r0(r["eur"]), r["n"]] for r in rows(con, f"select nif, sum(aid) eur, count(*) n from w where {where} and nif[1] in ('{named}') and kind in {PRIVATE} group by nif order by eur desc, nif limit {size}")],
        "alone": biggest(con, where, size),
        "calls": rows(con, f"select call, any_value(title.title) title, any_value(form) form, round(sum(aid)) eur, count(distinct nif) orgs from w join title using (call) where {where} group by call order by eur desc, call limit 8"),
        "bodies": [[body(r["l3"]), r0(r["eur"]), r["n"], r["late"], r0(r["mid"])] for r in rows(con, f"select l3, sum(aid) eur, count(*) n, sum(late::int) late, median(wait) mid from w where {where} and l3 is not null group by l3 order by eur desc, l3 limit 12")],
    }


# ---------------------------------------------------------------------- organisations

def address(name: str, size: int = 64) -> str:
    """'Fundación Oxfam Intermón' -> 'fundacion-oxfam-intermon'; a long one is cut at a word and does not end in 'de' or 'y'. The
    acronym that closes a long name stays: it is what people look for."""
    short = re.search(r"\(([^()]{2,16})\)$", name)
    body, tail = C.B.slug(re.sub(r"\([^()]*\)$", "", name), 200) if short else C.B.slug(name, 200), "-" + C.B.slug(short[1]) if short else ""
    if len(body + tail) > size:
        body = body[:size - len(tail) + 1].rsplit("-", 1)[0]
        body = re.sub(r"(-(de|del|la|las|los|el|y|e|i|en|para|con|por|a|per|d|l|s))+$", "", body)
    return body + tail


def addresses(pages: list[dict]) -> None:
    """Gives every page its address: the one it already had, or a new one made from its name, and writes them down."""
    known = {r["nif"]: r["direccion"] for r in csv.DictReader(ADDRESSES.read_text(encoding="utf-8").splitlines())} if ADDRESSES.exists() else {}
    used = set(known.values())
    for p in sorted(pages, key=lambda p: (-p["total"], p["nif"])):
        base = address(p["name"]) or p["nif"].lower()
        p["slug"] = known.get(p["nif"]) or (base if base not in used else f"{base}-{p['nif'].lower()}")
        used.add(p["slug"])
        known[p["nif"]] = p["slug"]
    with ADDRESSES.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["nif", "direccion"])
        w.writerows(sorted(known.items()))


def histories(con, names: Names) -> list[dict]:
    """Everything each large or followed organisation has been granted since FIRST, one record per organisation."""
    # apart: the yearly payment to renewable plants and tax breaks, which the database registers as aid
    con.execute("""create temp table h as select *, green or tax apart from (select f.*, title.title, coalesce(c.form, '') form, c.budget, coalesce(regexp_matches(strip_accents(lower(title.title)), 'retribucion especifica|recore'), false) green, tool = 'VENTAJA FISCAL' tax
        from f left join c using (call) left join title using (call))""")
    con.execute("update h set l2 = replace(l2, chr(160), ' '), l3 = replace(l3, chr(160), ' ')")
    # without a call and for them alone: the only recipient that year, or the whole budget of the entry went to them
    con.execute("""create temp table mine as select nif, call from h where form = 'directa' and not apart group by nif, call having (any_value(budget) > 0 and sum(eur) >= 0.9 * any_value(budget)) or call in (select call from alone)""")
    con.execute("update h set form = case when (nif, call) in (select nif, call from mine) then 'uno' else 'varios' end where form = 'directa' and not apart")
    out = []
    kinds = dict(con.execute("select nif, kind from who").fetchall())
    group = lambda sql: {k: [r[1:] for r in rs] for k, rs in split_by(con.execute(sql).fetchall()).items()}  # noqa: E731
    years = group("select nif, y, round(sum(aid)), count(*) from h where not apart group by nif, y order by nif, y")
    green = group("select nif, y, round(sum(aid)) from h where green group by nif, y order by nif, y")
    tax = dict(con.execute("select nif, round(sum(aid)) from h where tax group by nif").fetchall())
    forms = group("select nif, form, round(sum(aid)) from h where not apart group by nif, form")
    who = group("select nif, l1, l2, l3, round(sum(aid)), count(*) from h where not apart group by nif, l1, l2, l3 order by nif, 5 desc")
    big = group(largest("nif", "true"))
    calls = dict(con.execute("select nif, count(distinct call) from h where not apart group by nif").fetchall())
    late = group("select nif, count(*), sum(late::int) from h where not apart group by nif")
    for nif in sorted(set(years) | set(green)):
        y = {a: r0(b) for a, b, _ in years.get(nif, [])}
        givers: dict[str, list] = defaultdict(lambda: [0, 0])
        for l1, l2, l3, eur, n in who.get(nif, []):
            g = givers[giver(l1, l2, l3)]
            g[0] += r0(eur)
            g[1] += n
        f = dict(forms.get(nif, []))
        out.append({"nif": nif, "name": names(nif), "kind": kinds.get(nif, "sociedad"), "family": groups.FOLLOWED.get(nif), "years": y, "n": sum(r[2] for r in years.get(nif, [])), "total": sum(y.values()), "calls": calls.get(nif, 0),
                    "green": {a: r0(b) for a, b in green.get(nif, [])}, "tax": r0(tax.get(nif)), "ways": [r0(f.get(k)) for k in WAYS],
                    "givers": sorted(([k, *v] for k, v in givers.items()), key=lambda r: (-r[1], r[0]))[:12], "ngivers": len(givers),
                    "big": [large_call(r) for r in big.get(nif, [])],
                    "late": list(late.get(nif, [(0, 0)])[0])})
    return out


def largest(by: str, where: str) -> str:
    """The calls that gave each organisation the most, all its grants from the same call added up."""
    return f"""select {by}, min(d)::varchar, max(d)::varchar, any_value(title), any_value(l1), any_value(l2), any_value(l3), round(sum(eur)), round(sum(aid)),
        case when count(distinct form) = 1 then any_value(form) else 'varios' end, call, arg_max(tool, aid), count(*) from h where not apart and {where}
        group by {by}, call qualify row_number() over (partition by {by} order by sum(aid) desc, call) <= {F.TOP} order by {by}, sum(aid) desc, call"""


def large_call(r: tuple) -> list:
    """[first day, last day, title, giver, EUR, aid, form, call, instrument, grants]"""
    a, b, title, l1, l2, l3, eur, aid, form, call, tool, n = r
    return [a, b, subject(title), giver(l1, l2, l3), r0(eur), r0(aid), form, call, tool.split(" ")[0].lower(), n]


def repeated(con) -> list[list]:
    """The same giver, the same organisation, and a grant without a call and only for it in four or more different years. A floor:
    the form is known only for the largest grants of each organisation. [nif, giver, first years..., grants, EUR]"""
    out: dict = {}
    for nif, l1, l2, l3, years, calls, eur in con.execute(f"select nif, l1, l2, any_value(l3), list(distinct y order by y), count(distinct call), sum(aid) from h where form = 'uno' and not apart and kind in {PRIVATE} group by nif, l1, l2 having count(distinct y) >= 4").fetchall():
        out[nif, l1, l2] = [nif, giver(l1, l2, l2 if l1 == "LOCAL" else l3), years, calls, r0(eur)]
    return sorted(out.values(), key=lambda r: (-r[4], r[0]))


def finder(con, names: Names, slug_of: dict[str, str], total: dict[str, int]) -> list[list]:
    """[name, tax id, address or '', EUR since FIRST] of the private organisations with a million or more, for the search box. Those
    without a page carry the yearly totals of the database, which add renewables and tax breaks."""
    named = "', '".join(sorted(NAMED - set("PQS")))
    page = lambda n: f"organizacion/{slug_of[n]}" if n in slug_of else f"sindicatos-y-patronales/{groups.FOLLOWED[n]}" if n in groups.FOLLOWED else ""  # noqa: E731
    return [[names(n), n, page(n), total.get(n, r0(e))] for n, e in con.execute(f"select nif, sum(aid) from big join who using (nif) where who.kind in {PRIVATE} and nif[1] in ('{named}') group by nif having sum(aid) >= 1e6 order by 2 desc, 1").fetchall()]


def split_by(rs: list[tuple]) -> dict:
    out: dict = defaultdict(list)
    for r in rs:
        out[r[0]].append(r)
    return out


def families(con, orgs: list[dict]) -> list[dict]:
    """Unions, employers and farm organisations: every body of each one, added up."""
    out = []
    con.register("fam", pa_table({"nif": list(groups.FOLLOWED), "family": list(groups.FOLLOWED.values())}))
    con.execute("alter table h add column family varchar")
    con.execute("update h set family = fam.family from fam where fam.nif = h.nif")
    top = {k: [large_call(r[1:]) for r in rs] for k, rs in split_by(con.execute(largest("family", "family is not null")).fetchall()).items()}
    for key, (group, short, full) in groups.FAMILIES.items():
        mine = sorted((o for o in orgs if o["family"] == key), key=lambda o: (-o["total"], o["nif"]))
        years: Counter = Counter()
        givers: dict[str, list] = defaultdict(lambda: [0, 0])
        way = [0] * len(WAYS)
        for o in mine:
            years.update(o["years"])
            way = [a + b for a, b in zip(way, o["ways"])]
            for k, eur, n in o["givers"]:
                givers[k][0] += eur
                givers[k][1] += n
        out.append({"slug": key, "group": group, "short": short, "full": full, "years": dict(sorted(years.items())), "total": sum(years.values()), "n": sum(o["n"] for o in mine), "ways": way,
                    "givers": sorted(([k, *v] for k, v in givers.items()), key=lambda r: (-r[1], r[0]))[:12], "big": top.get(key, []),
                    "bodies": [[o["nif"], o["name"], o["total"], o["years"], groups.OWN.get(o["nif"]) and "lista" or "nombre"] for o in mine]})
    return out


# ---------------------------------------------------------------------- everything

def europe() -> dict:
    """Subsidies paid by all administrations, % of GDP: {country: {year: value}}."""
    d = F.read("eurostat-d3.json")
    geo, time = d["dimension"]["geo"]["category"]["index"], d["dimension"]["time"]["category"]["index"]
    value = lambda g, t: d["value"].get(str(geo[g] * len(time) + time[t]))  # noqa: E731
    return {"updated": d["updated"][:10], "values": {g: {t: value(g, t) for t in time if value(g, t) is not None} for g in ("EU27_2020", "ES", "FR", "DE", "IT", "PT")}}


def main() -> int:
    global PLACES, CASE
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="only check the quotes")
    a = ap.parse_args()
    check_texts()
    if a.check:
        print("quotes ok")
        return 0
    con = duckdb.connect(str(L.DB), read_only=True)
    base = M.load_ine()
    PLACES = places(base)
    prepare(con)
    names = Names(con)
    CASE = casing(con, [names(n) for n in sorted({*groups.NAMES, *groups.FOLLOWED, *F.with_page()})])
    regions = {r["slug"]: r for r in json.loads(REGIONS_FILE.read_text(encoding="utf-8"))["comunidades"]}
    REGION_NAME.update({k: regions[v]["nombre"] for k, v in REGIONS.items()} | SMALL_REGIONS)
    read = max(r["retrieved"] for r in F.Store(False).items.values())[:10]

    orgs = histories(con, names)
    pages = [o for o in orgs if o["total"] >= F.PAGE_FROM and not o["family"] and o["kind"] in PRIVATE]
    addresses(pages)
    slug_of = {p["nif"]: p["slug"] for p in pages}
    folk = families(con, orgs)

    used: set[str] = set()

    def note(p: dict) -> dict:
        used.update([r[0] for r in p["top"]] + [r["nif"] for r in p["alone"]])
        for r in p["alone"] + p["calls"]:
            r["title"], r["eur"] = subject(r["title"]), r0(r["eur"])
        p["alone"] = [[r["nif"], r["call"], r["title"], r["eur"], r["d"], body(r["l3"] or r["l2"]) if r["l1"] != "ESTADO" else giver(r["l1"], r["l2"], r["l3"])] for r in p["alone"]]
        p["calls"] = [[r["call"], r["title"], r["form"], r["eur"], r["orgs"]] for r in p["calls"]]
        return p

    level = {k: portrait(con, f"l1 = '{k}'", 1) for k in ("ESTADO", "AUTONOMICA", "LOCAL", "OTROS")}
    national = {
        "read": read, "year": YEAR, "years": list(range(FIRST, int(read[:4]) + 1)), "counts": F.read("recuentos.json"), "all": note(portrait(con, "true", 60)),
        "levels": {k: {x: v[x] for x in ("n", "eur", "orgs", "kinds", "late")} for k, v in level.items()},
        "apart": {"renovables": [*con.execute(f"select count(*), sum(aid) from g where y = {YEAR} and call = '{L.RENEWABLES}'").fetchone()], "fiscales": [*con.execute(f"select count(*), sum(aid) from g where y = {YEAR} and tool = 'VENTAJA FISCAL'").fetchone()]},
        "tools": rows(con, "select split_part(tool, ' ', 1) tool, count(*) n, round(sum(eur)) nominal, round(sum(aid)) aid from w group by 1 order by 4 desc"),
        "people": [[k, v] for k, v in con.execute("select kind, count(distinct nif) from w group by 1 order by 2 desc").fetchall()],
        "sample": [[lv, n, d] for lv, n, d in con.execute("select l1, count(*), sum((c.form = 'directa')::int) from c join (select distinct call, l1 from w) using (call) where why = 'muestra' group by 1 order by 1").fetchall()],
        "looked": [*con.execute("select count(distinct call) filter (form <> ''), count(distinct call), sum(aid) filter (form <> ''), sum(aid) from w").fetchone()],
        "wait": [list(r) for r in con.execute("select case when not late then 0 when wait <= 90 then 1 when wait <= 180 then 2 when wait <= 365 then 3 when wait <= 730 then 4 else 5 end k, count(*), round(sum(aid)) from w group by 1 order by 1").fetchall()],
        "uploads": [[str(d), body(l3 or l2), l2, n, mid] for d, l2, l3, n, mid in con.execute("select alta, l2, l3, count(*) n, median(wait) from w where late group by alta, l2, l3 order by n desc limit 12").fetchall()],
        "europe": europe(), "control": [[y, *v[:3]] for y, v in CONTROL.items()],
        "penalties": penalties(), "big": large(con), "repeated": repeated(con), "years_late": history_of_delay(con),
    }
    used.update(r[0] for r in national["repeated"])
    region = {s: note(portrait(con, f"l1 = 'AUTONOMICA' and l2 = '{k}'")) | {"people": regions[s]["poblacion"][str(YEAR)]} for k, s in REGIONS.items()}
    small = {C.B.slug(v): note(portrait(con, f"l1 = 'AUTONOMICA' and l2 = '{k}'")) | {"name": v} for k, v in SMALL_REGIONS.items()}
    ministry = {s: note(portrait(con, f"l1 = 'ESTADO' and l2 = '{k}'")) | {"name": n} for k, (s, n) in MINISTRIES.items()}
    towns, summary = town_table(con, base)
    national["towns"] = summary

    listed = {n: [names(n), slug_of.get(n), groups.FOLLOWED.get(n)] for n in sorted(used)}
    write_json("nacional.json", national)
    write_json("comunidades.json", region | small)
    write_json("ministerios.json", ministry)
    write_json("nombres.json", listed)
    write_json("organizaciones.json", sorted(pages, key=lambda p: (-p["total"], p["nif"])))
    write_json("familias.json", folk)
    write_json("ayuntamientos.json", towns)
    write_json("indice.json", finder(con, names, slug_of, {o["nif"]: o["total"] for o in orgs if o["nif"] in slug_of or o["family"]}))
    counts = tables(con, names, orgs, folk, slug_of, base, towns)
    write_json("filas.json", counts)
    print(f"{len(pages)} organisations with a page, {len(folk)} families, {len(towns)} town halls;", counts)
    return 0


def history_of_delay(con) -> dict:
    """The same measure of late registration for every year on disk, with the same exclusions."""
    out = {}
    for y, in con.execute("select distinct y from g order by y").fetchall():
        n, late, eur, eur_late, mid, year = con.execute(f"""select count(*), sum(late::int), sum(aid), sum(aid) filter (late), median(wait), sum((wait > 365)::int) from g left join title using (call)
            where y = {y} and tool <> 'VENTAJA FISCAL' and not regexp_matches(strip_accents(lower(coalesce(title, ''))), 'retribucion especifica|recore')""").fetchone()
        out[y] = [n, late, r0(eur), r0(eur_late), r0(mid), year]
    return out


def penalties() -> dict:
    """The register of final penalties for very serious infringements, added up: the page links to it instead of repeating names."""
    p = F.read("sanciones.json")["content"]
    return {"n": len(p), "firms": len({x["sancionado"].split(" ")[0] for x in p}), "bodies": sorted({x["nivel2"] for x in p}), "eur": r0(sum(x["importeMulta"] for x in p)), "from": min(x["fechaSancion"] for x in p), "to": max(x["fechaSancion"] for x in p)}


def large(con) -> dict:
    """What the database publishes as large beneficiaries: 100,000 EUR or more in one year."""
    return {"n": con.execute("select count(distinct nif) from big").fetchone()[0], "years": [[y, n, r0(e)] for y, n, e in con.execute("select y, count(*), sum(aid) from big group by y order by y").fetchall()]}


def town_table(con, base: dict[str, dict]) -> tuple[dict, dict]:
    """Per town hall: what it says it spends on aid, the calls it has registered, and what it gave and received in YEAR."""
    calls, lost, of = town_calls(base)
    assert not lost, lost[:5]
    spent = accounts()
    con.register("m", pa_table({"call": list(of), "ine": list(of.values())}))
    given = {i: v for i, *v in con.execute("select ine, count(*), round(sum(aid)), sum(late::int), round(median(wait)) from w join m using (call) group by ine").fetchall()}
    got = {i: v for i, *v in con.execute("select nif[2:6], count(*), round(sum(aid)) from w where kind = 'locales' and regexp_matches(nif, '^P[0-9]{5}00') group by 1").fetchall()}
    years = range(FIRST, int(max(c["last"] for c in calls.values())[:4]) + 1)
    out = {}
    for ine in sorted((set(calls) | set(spent) | set(got)) & set(base)):
        c, s, g, r = calls.get(ine), spent.get(ine), given.get(ine), got.get(ine)
        recent = sum(c["calls"][y] for y in years) if c else 0
        out[ine] = [recent, sum(c["calls"].values()) if c else 0, c["last"] if c else "", r0(s["aid"]) if s else None, r0(s["firms"]) if s else None, r0(s["all"]) if s else None, s["people"] if s else None, *(map(r0, g) if g else (0, 0, 0, 0)), *(map(r0, r) if r else (0, 0))]
    steps = []
    for low in (10_000, 25_000, 50_000, 100_000, 250_000, 500_000, 1_000_000):
        group = [i for i, s in spent.items() if s["aid"] >= low]
        silent = [i for i in group if not out[i][0]]
        steps.append([low, len(group), len(silent), r0(sum(spent[i]["aid"] for i in silent)), sum(1 for i in silent if not out[i][1])])
    active = {y: sum(1 for c in calls.values() if c["calls"][y]) for y in range(2016, years[-1] + 1)}
    return out, {"with_accounts": len(spent), "steps": steps, "active": active, "in_tree": len(calls), "since": FIRST}


def tables(con, names: Names, orgs: list[dict], folk: list[dict], slug_of: dict[str, str], base: dict[str, dict], towns: dict[str, list]) -> dict[str, int]:
    """The open tables of the section."""
    named = "', '".join(sorted(NAMED))
    kind = lambda k: L.KINDS.get(k, k)  # noqa: E731
    level = {"ESTADO": "Estado", "AUTONOMICA": "Autonómica", "LOCAL": "Local", "OTROS": "Otros"}
    page = lambda n: f"/subvenciones/organizacion/{slug_of[n]}/" if n in slug_of else f"/subvenciones/sindicatos-y-patronales/{groups.FOLLOWED[n]}/" if n in groups.FOLLOWED else ""  # noqa: E731
    way = {"comparada": "Con comparación de solicitudes", "abierta": "Abierta, sin comparar", "varios": "Sin convocatoria, a varios", "uno": "Sin convocatoria, a uno solo", "directa": "Sin convocatoria", "": "Sin consultar", None: "Sin consultar"}
    ys = [y for y, in con.execute("select distinct y from big order by y").fetchall()]
    wide = ", ".join(f"round(sum(aid) filter (y = {y}))::bigint a{y}" for y in ys)
    out = {}
    out["beneficiarios.csv"] = write_csv("beneficiarios.csv", ["nif", "beneficiario", "tipo", *map(str, ys), "total", "ficha"], [
        [n, names(n), kind(k), *v, t, page(n)]
        for n, k, *v, t in con.execute(f"select nif, any_value(who.kind), {wide}, round(sum(aid))::bigint t from big join who using (nif) where nif[1] in ('{named}') group by nif order by t desc, nif").fetchall()])
    out["concesiones-mayores-beneficiarios.csv"] = write_csv("concesiones-mayores-beneficiarios.csv", ["nif", "beneficiario", "fecha", "quien_la_da", "organo", "convocatoria", "titulo", "importe", "ayuda_equivalente", "instrumento", "forma", "registrada", "enlace"], [
        [n, names(n), d, giver(l1, l2, l3), body(l3 or l2), c, subject(t), round(e, 2), round(x, 2), TOOLS[tool], way[f], al, CALL + c]
        for n, d, l1, l2, l3, c, t, e, x, tool, f, al in con.execute("select nif, d, l1, l2, l3, call, title, eur, aid, tool, form, alta from h where aid >= 100000 and not green order by nif, d, id").fetchall()])
    out["convocatorias-2024.csv"] = write_csv("convocatorias-2024.csv", ["convocatoria", "nivel", "administracion", "organo", "titulo", "registrada", "forma", "presupuesto", "concedido_2024", "concesiones_2024", "entidades_2024", "fondos_mrr", "finalidad", "motivo_consulta", "enlace"], [
        [c, level[lv], giver(lv, l2, l3), body(l3 or l2), subject(t), rec, way[f], r0(b), r0(x), n, o, "si" if eu else "no", aim, "mayor importe" if why == "grande" else "muestra al azar", CALL + c]
        for c, lv, l2, l3, t, rec, f, b, x, n, o, eu, aim, why in con.execute(f"""select call, any_value(l1), any_value(l2), any_value(l3), any_value(title.title), any_value(c.received), any_value(w.form), any_value(c.budget), sum(aid), count(*), count(distinct nif), any_value(c.eu), any_value(c.aim), any_value(c.why)
            from w join c using (call) join title using (call) group by call order by sum(aid) desc, call""").fetchall()])
    out["registro-por-organismo.csv"] = write_csv("registro-por-organismo.csv", ["nivel", "administracion", "organo", "concesiones", "tarde", "porcentaje_tarde", "ayuda", "ayuda_tarde", "dias_mediana", "mas_de_un_ano"], [
        [level[lv], giver(lv, l2, l3) if lv != "LOCAL" else body(l2), body(l3 or l2), n, k, pc(k, n), r0(x), r0(xk), r0(m), y]
        for lv, l2, l3, n, k, x, xk, m, y in con.execute("select l1, l2, l3, count(*) n, sum(late::int), sum(aid), coalesce(sum(aid) filter (late), 0), median(wait), sum((wait > 365)::int) from w group by l1, l2, l3 order by l1, l2, l3").fetchall()])
    out["formas-2024.csv"] = write_csv("formas-2024.csv", ["nivel", "tipo_beneficiario", "forma", "ayuda", "importe", "concesiones", "entidades"], [
        [level[lv], kind(k), way[f], r0(x), r0(e), n, o] for lv, k, f, x, e, n, o in con.execute("select l1, kind, form, sum(aid), sum(eur), count(*), count(distinct nif) from w group by all order by l1, kind, form").fetchall()])
    out["un-solo-beneficiario-2024.csv"] = write_csv("un-solo-beneficiario-2024.csv", ["nif", "beneficiario", "tipo", "fecha", "nivel", "administracion", "organo", "convocatoria", "titulo", "importe", "ayuda_equivalente", "registrada", "enlace"], [
        [n, names(n), kind(k), d, level[lv], giver(lv, l2, l3), body(l3 or l2), c, subject(t), round(e, 2), round(x, 2), al, CALL + c]
        for n, k, d, lv, l2, l3, c, t, e, x, al in con.execute(f"select nif, kind, d, l1, l2, l3, call, title, eur, aid, alta from w join title using (call) where form = 'uno' and kind in {(*PRIVATE, ABROAD)} and nif[1] in ('{named}') order by aid desc, id").fetchall()])
    out["sindicatos-y-patronales.csv"] = write_csv("sindicatos-y-patronales.csv", ["organizacion", "nif", "entidad", "ano", "ayuda", "por_que_se_suma"], [
        [f["full"], n, nm, y, e, "Su nombre lo dice" if w == "nombre" else "Está en la lista de miembros que publica la organización"] for f in folk for n, nm, _, ys, w in f["bodies"] for y, e in sorted(ys.items())])
    out["control-igae.csv"] = write_csv("control-igae.csv", ["ano", "controles_terminados", "piden_reintegro", "porcentaje_de_la_ayuda_controlada"], [[y, *v[:3]] for y, v in CONTROL.items()])
    place = {r["ine"]: (r["municipio"], r["provincia"]) for r in csv.DictReader(TOWNS.open(encoding="utf-8"))}
    out["ayuntamientos.csv"] = write_csv("ayuntamientos.csv", ["ine", "municipio", "provincia", "habitantes_2024", "gasto_ayudas_2024", "gasto_ayudas_empresas_2024", "gasto_total_2024", "convocatorias_desde_2022", "convocatorias_en_total", "ultima_convocatoria",
                                                               "concesiones_localizadas_2024", "ayuda_concedida_2024", "concesiones_tarde_2024", "dias_mediana_registro", "ayudas_recibidas_2024", "importe_recibido_2024"], [
        [i, *place[i], base[i]["pop"].get(YEAR), *(("" if v is None else v) for v in (t[3], t[4], t[5], t[0], t[1], t[2], *t[7:10], t[10] if t[7] else None, *t[11:]))] for i, t in towns.items()])
    return out


if __name__ == "__main__":
    raise SystemExit(main())
