"""Builds the published data of /contratos-publicos/vetadas/: companies banned from public contracts and what they win meanwhile.

Writes ui/site/radar/data/vetos.json, data/vetos-catalogo.json (what each column means, from vetos_columns.py) and the tables of
ui/site/public/datos/vetadas/.

    .venv-integridad/bin/python etl/integridad_es/vetos_build.py [--check]

Input: the lists saved by vetos_fetch.py, the transcription of the Andalusian one (vetos_andalucia.csv: its pages are drawn, without
text; the build stops if the file on the web is not the one that was transcribed) and the contracts database.

Rules of this slice:
  - only legal persons are published. Two in ten rows are people, most of them after a criminal conviction: they are counted;
  - only bans in force on the day the lists were read. The law cancels each entry three months after it ends, and so do we;
  - a list without tax numbers (Catalonia, Andalusia) is matched by the exact name, and only if it leads to one company in the
    contracts, the grants and the LEI registry (see Names). The rest stay without tax number, and the page says how many;
  - a ban has a scope. Contracts won afterwards from bodies outside it are legal (Ley 9/2017 art. 73.1): the tables keep apart the
    ones inside and outside. Joint ventures are left out: they have a tax number of their own.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import html
import json
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from etl.integridad_es import contracts_build as B, contracts_publish as P, vetos_columns  # noqa: E402
from etl.integridad_es.lobby_alias import norm, tight  # noqa: E402
from etl.integridad_es.lobby_nif import LEGAL_NIF  # noqa: E402

RAW = ROOT / "etl/data/raw/integridad/vetos"
LEI = ROOT / "etl/data/raw/integridad/empresas/espanolas.csv.gz"
GRANTS = ROOT / "ui/site/public/datos/subvenciones/beneficiarios.csv"
SCAN = ROOT / "etl/integridad_es/vetos_andalucia.csv"
SCAN_OF = "ef507901fd4df08c9d1bfbe970a6739ca5aee04beca732568cfbf99216174b05"      # sha256 of the PDF that was transcribed
SCAN_PEOPLE = 9
OPEN = ROOT / "ui/site/public/datos/vetadas"
DATA = ROOT / "ui/site/radar/data/vetos.json"
FROM = "2024-01-01"                                                                # first day of the contracts window
LISTS = {
    "Cataluña": "https://relic.contractaciopublica.cat/relic_empresa/consulta-empreses-prohibicio-contractar",
    "Andalucía": "https://www.juntadeandalucia.es/temas/contratacion-publica/como-contratar/empresas-prohibicion.html",
    "Aragón": "https://aplicaciones.aragon.es/rlicfp/prohibicion",
    "Comunitat Valenciana": "https://hisenda.gva.es/es/web/subsecretaria/contratacion-regcontratistas",
    "País Vasco": "https://www.contratacion.euskadi.eus/prohibiciones-para-contratar-registro-licitadores-empresas-clasificadas/webkpe00-kperoc/es/",
}
# Words that only a company, a cooperative, an association or a public body carries in its name. Without one, the row is a person.
FIRM = re.compile(r"\b(S\.?\s?L\.?\s?[ULPN]?|S\.?\s?A\.?\s?[UL]?|S\.?\s?C\.?\s?[AP]?|SCCL|S\.?\s?COOP|SOCIE\w*|LIMITADA|FUNDACI\w*|ASSOC\w*|ASOC\w*|UTE|AIE|LDA|GMBH|KG|C\.D\.|MANCOMUNI\w*|CONSORCI\w*)(?=\W|$)", re.I)
# Article 71 of Ley 9/2017 in plain words. The order is the one of the page.
WHY = {
    "71.1.a": "Condena penal firme",
    "71.1.b": "Sanción firme grave (laboral, de competencia, de extranjería, ambiental…)",
    "71.1.e": "Dio datos falsos o no comunicó un cambio",
    "71.1.f": "Sanción firme en subvenciones o impuestos",
    "71.2.a": "Retiró su oferta o no presentó los papeles del contrato que iba a ganar",
    "71.2.b": "Ganó el contrato y no lo firmó",
    "71.2.c": "Incumplió una cláusula esencial de un contrato",
    "71.2.d": "Le rescindieron un contrato por su culpa",
    "": "La lista no lo precisa",
}
# Decisions of the Catalan competition authority on public tenders that set a ban themselves, all since December 2019. It publishes the
# full text; the build stops if a decision does not carry the length and the tax numbers written here. People are left out.
ACCO = "https://www.acco.cat/ca/actuacions/defensa-de-la-competencia/resolucions-llista/"
CASES = [
    {"id": "94/2018", "fecha": "2019-12-23", "meses": 18, "caso": "Radares y estaciones del Servicio Meteorológico de Cataluña", "empresas": [["Adasa Sistemas", "A58596206"], ["MCV", "A08795544"]],
     "url": ACCO + "2020/Resolucio-de-lexpedient-num-942018---LICITACIONS-SERVEI-METEOROLOGIC-DE-CATALUNYA.html"},
    {"id": "100/2018", "fecha": "2020-07-21", "meses": 18, "caso": "Autobús al aeropuerto de Barcelona: oferta de cobertura", "empresas": [["TUSGSAL", "A58011339"], ["Transports Ciutat Comtal", "A59736686"], ["SGMT", "B65122517"], ["La Alcoyana", "A03008158"]],
     "url": ACCO + "2020/Resolucio-de-lexpedient-num1002018---AEROBUS.html"},
    {"id": "103/2019", "fecha": "2021-05-19", "meses": 12, "caso": "Pruebas médicas para las bajas laborales", "empresas": [["Certificación de Lesiones España", "B61994513"], ["Klynos Consultoris", "B63947733"]],
     "url": ACCO + "2021/Resolucio-de-lexpedient-num-1032019---Serveis-de-visites-mediques.html"},
    {"id": "105/2019", "fecha": "2021-07-14", "meses": 8, "caso": "Servicios de playa de Sant Andreu de Llavaneres", "empresas": [["Safri Restaurants", "B66222662"]],
     "url": ACCO + "2021/Resolucio-de-lexpedient-num-1052019---Platges-de-Sant-Andreu-de-Llavaneres.html"},
    {"id": "102/2019", "fecha": "2021-07-21", "meses": 24, "caso": "Autobús al aeropuerto de Barcelona: pacto para no competir", "empresas": [["TUSGSAL", "A58011339"], ["Transports Ciutat Comtal", "A59736686"]],
     "url": ACCO + "2021/Resolucio-de-lexpedient-num-1022019---Aerobus-2.html"},
    {"id": "108/2020", "fecha": "2022-10-13", "meses": 24, "caso": "Actos y eventos de la Generalitat", "empresas": [["Arcoiris Lighting Systems", "A08983165"], ["Iniciatives Events", "B64709363"]],
     "url": ACCO + "2022/Resolucio-de-lexpedient-num1082020---Contractacio-publica-de-serveis-dorganitzacio-desdeveniments.html"},
    {"id": "101/2018", "fecha": "2024-03-07", "meses": 6, "caso": "Red inalámbrica de la línea 9 del metro de Barcelona", "empresas": [["Comsa Instalaciones y Sistemas Industriales", "A64381072"]],
     "url": ACCO + "2024/Resolucio-de-lexpedient-num-1012018---L9-L10-Metro.html"},
]
WEATHER = ("A58596206", "cat:servei-meteorologic-de-catalunya")                      # Adasa and the body whose tenders were shared out
# What happened between two of those decisions and the day their bans began to count: day, words for the page, document, literal words
# that prove them. The build checks the words. The three rulings of the Supreme Court are scans, read with text recognition: no check.
STORY = {
    "radares": [
        ("2019-12-23", "La autoridad catalana multa a Adasa y a MCV y les prohíbe contratar con el Servicio Meteorológico durante 18 meses.", "acco-94-2018.pdf", "18 meses"),
        ("2022-09-28", "El Tribunal Superior de Justicia de Cataluña rebaja la multa de Adasa y mantiene la prohibición.", "supremo-50-2026.pdf", ""),
        ("2026-01-26", "El Tribunal Supremo rechaza el recurso de Adasa.", "supremo-50-2026.pdf", ""),
    ],
    "autobus": [
        ("2020-07-21", "La autoridad catalana multa a cinco empresas por una oferta de cobertura y prohíbe a cuatro contratar con el Área Metropolitana en transporte de viajeros durante 18 meses.", "acco-100-2018.pdf", "18 meses"),
        ("2020-11-25", "El Tribunal Superior de Justicia de Cataluña suspende la multa y la prohibición de TUSGSAL mientras decide.", "acco-v-100-2018.pdf",
         "el 25 de noviembre de 2020 un auto en el marco del recurso contencioso administrativo n.º 162/2020 interpuesto por TUSGSAL contra la resolución, por el que acuerda la medida cautelar de suspensión de la ejecución de la resolución con respecto a la sanción y a la prohibición contratar"),
        ("2021-07-21", "Segunda decisión, por un pacto para no competir: otros 24 meses para TUSGSAL y Transports Ciutat Comtal.", "acco-102-2019.pdf", "24 meses"),
        ("2021-11-22", "La autoridad rechaza levantar la prohibición de TUSGSAL, que presentaba un programa para no repetirlo.", "acco-v-100-2018.pdf", "denegar la solicitud de revisión de la prohibición"),
        ("2022-12-22", "El Tribunal Superior rebaja la primera prohibición de TUSGSAL de 18 a 6 meses.", "acco-v-100-2018-bis.pdf", "por sentencia de 22 de diciembre de 2022 estimatoria parcial del recurso, que redujo la duración de la prohibición de contratar impuesta a TUSGSAL de 18 a 6 meses"),
        ("2023-07-26", "La autoridad vuelve a rechazar levantar las dos.", "acco-v-100-2018-bis.pdf", "denegar la solicitud de revisión de las prohibiciones"),
        ("2024-04-30", "El Área Metropolitana adjudica los autobuses del norte de Barcelona y su entorno a una unión temporal de TUSGSAL y Direxis: 635,9 millones € por siete años. Se presentaron cuatro ofertas.", "amb-autobuses.json", "contracte_ute_tugsal_direxis"),
        ("2026-02-18", "El Tribunal Supremo repone los 18 meses de La Alcoyana, que el Tribunal Superior había dejado en 6.", "supremo-181-2026.pdf", ""),
    ],
}
BUSES = {"adjudicado": "2024-04-30", "eur": 635934905, "ofertas": 4, "url": "https://contractaciopublica.cat/ca/detall-publicacio/e695f0fc-9b0c-4aac-96aa-8e37722280cd/300160839"}
JOINT = "%/300160839"           # published with the tax number of TUSGSAL, but won by a joint venture: not counted as hers
# Yearly report of the independent supervisor (OIReScon, 2026, module VII) on the bans of the State register and the ones its board dealt
# with: figures and words the pages use. The build stops if the report does not carry them.
REPORT = {
    "inscritas": {2019: 203, 2020: 170, 2021: 242, 2022: 159, 2023: 104, 2024: 130, 2025: 156},
    "junta": {"total": 120, "laboral": 115, "carteles": 5, "salarios": 41, "cesion": 15, "inspeccion": 14, "seguridad": 13},
    "pactos_2024": 3,
    "medidas": {2022: [21, 60], 2023: [19, 36], 2024: [28, 42], 2025: [43, 51]},             # corrective measures accepted, of those presented: the case ends without a ban
    "citas": {
        "pocas": "destaca la baja cifra de inscripciones de prohibiciones para contratar, sobre todo teniendo en cuenta el volumen de la contratación pública y el número de expedientes de contratación",
        "excluida": "la empresa queda fuera de la licitación, pero desde el punto de vista estadístico no aparece una nueva prohibición inscrita",
        "certificado": "es necesario contar con Certificado Electrónico y solo se pueden conocer las prohibiciones para contratar de forma individual",
        "lista": "Sería recomendable disponer de un listado de empresas incursas en prohibición para contratar, con las debidas cautelas para la protección de datos y reputación empresarial",
    },
}
REPORT_SAYS = ["Prohibiciones 203 170 242 159 104 130 156", "Competencia 5 4,17 Sociolaboral 115 95,83 Total 120 100,00", "Impago salarios o retrasos injustificados 41 35,65", "Cesión ilegal de trabajadores 15 13,04",
               "Impedir u obstaculizar la actuación de la ITSS 14 12,17", "Incumplir normas PRL 13 11,30", "se originan por la detección de un cártel", "Prácticas 3 37,50 0 0,00%", "los interesados no han recurrido la resolución del titular del Ministerio de Hacienda",
               "se han presentado medidas de auto corrección o self-cleaning en 51 casos (89,47%) y se han aceptado en 43 de estos", "Sí 21 35,00 19 52,78 28 66,67 43 84,31", "Total 60 100,00 36 100,00 42 100,00 51 100,00", "por lo que se termina el expediente sin declarar la prohibición de contratar"]
# Bans of the State register that can be known because the central tribunal for public contracts copied them in a ruling. The register
# itself is not public. These two are the ones found with a web search: the tribunal's own search page asks for a captcha.
STATE = [
    {"empresa": "Eulen Seguridad", "nif": "A28369395", "desde": "2023-04-19", "hasta": "2023-11-18", "suspendida": "2023-06-08", "resolucion": "1059/2023", "doc": "tacrc-1059-2023.pdf",
     "contrato": "la vigilancia de las oficinas de la Seguridad Social en La Rioja",
     "dice": ["Fecha de Inicio: 2023-04-19 Fecha de Vencimiento: 2023-11-18", "a la empresa EULEN SEGURIDAD S A, durante el plazo de 7 meses. Ámbito: Todo el Sector Público", "de fecha 8 de junio de 2023, de la Sala de lo Contencioso- Administrativo de la Audiencia Nacional"]},
    {"empresa": "Prosegur Soluciones Integrales de Seguridad España", "nif": "B87222014", "desde": "2025-09-10", "hasta": "2026-06-19", "suspendida": "2025-10-03", "resolucion": "1801/2025", "doc": "tacrc-1801-2025.pdf",
     "contrato": "los equipos de seguridad de la sede central del Ministerio de Defensa",
     "dice": ["constaba inscrita en ROLECE con fecha de efectos 10 de septiembre de 2025 y hasta el 19 de junio de 2026", "la medida cautelar judicial fue estimada mediante Auto de fecha 3 de octubre de 2025", "la resolución de la Ministra de Hacienda de 8 de septiembre de 2025 declarando la prohibición de contratar"]},
]
BOARD_REPORT = ["sociedad limitada cuya denominación social coincide con el nombre de la persona física sobre la que recayó la prohibición", "una prohibición de contratar por un período de 3 años con todo el sector público de la Comunidad Autónoma de La Rioja", "resultan indicios razonables que pueden justificar la aplicación del este artículo"]
# Words of the World Bank's Sanctions Board behind the sentences of the page about TPF Getinsa Euroestudios.
BOARD_SAYS = {
    "bm-134.pdf": ["minimum period of ineligibility of six (6) years beginning from the date of this decision", "impeding a Bank audit", "for fraudulent and obstructive practices", "misrepresented the experience of two key experts", "acted at least recklessly", "Da Nang Sustainable City Development Project"],
    "bm-142.pdf": ["conditional non-debarment for a period of three (3) years and nine (9) months", "for corrupt and collusive practices", "corruption and collusion in this case were of an egregious nature", "considerable corporate transformation in the Respondent’s structure and management",
                   "the Manager solicited a payment from one of two potential bidders"],
    "berd-applus.html": ["for 13 months", "arranged for the engagement and payment of an unapproved key expert, despite the Bank’s prior objection to it", "admission of responsibility, cooperation with OCCO, an internal investigation and prompt internal disciplinary action", "its 17 subsidiaries",
                         "Agreement for Mutual Enforcement of Debarment Decisions that was signed on 9 April 2010"],
}
EU = ("Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czech Republic", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany", "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovak Republic", "Slovakia", "Slovenia", "Spain", "Sweden")
PRACTICE = {"Corruption": "corrupción", "Fraud": "fraude", "Obstruction": "obstrucción", "Collusion": "colusión", "Coercion": "coacción"}
PLACE = {"Panama": "Panamá", "Vietnam": "Vietnam", "Serbia": "Serbia", "Ethiopia": "Etiopía"}
BANKS = {"IDB": "Banco Interamericano de Desarrollo", "WBG cross debarment": "Banco Mundial", "EBRD cross debarment": "BERD"}
# Scopes that are not one body: (words of the official text, reach, name on the page).
WHOLE = re.compile(r"^tot el sector p[uú]blic", re.I)
CATALAN = {"Ajuntament": "Ayuntamiento", "AJUNTAMENT": "Ayuntamiento", "i el seu sector públic": "y su sector público", "Diputació de": "Diputación de", "Institut de Cultura": "Instituto de Cultura",
           "Institut Municipal de Parcs i Jardins": "Instituto Municipal de Parques y Jardines", "Agència de Salut Pública": "Agencia de Salud Pública"}


# ------------------------------------------------------------------------------------------------ reading the lists

def fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def is_firm(name: str) -> bool:
    return bool(FIRM.search(name))


def article(text: str) -> str:
    """'ART.71.1 B) LCSP' -> '71.1.b'; '' when the list does not say which letter."""
    m = re.search(r"71\s*\.\s*([12])\s*\.?\s*([a-h])\b", fold(text))
    return f"71.{m[1]}.{m[2]}" if m else ""


def day(text: str) -> str:
    """The first date of a text as ISO: 25/06/24, 25.06.2024, 2024-06-25T00:00."""
    if m := re.search(r"(20\d\d)-(\d\d)-(\d\d)", text):
        return m[0]
    m = re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](20)?(\d\d)\b", text)
    return f"20{m[4]}-{int(m[2]):02d}-{int(m[1]):02d}" if m else ""


def catalonia(text: str) -> tuple[list[dict], int]:
    rows = list(csv.reader(text.lstrip("\ufeff").splitlines(), delimiter=";"))
    if [c.strip() for c in rows[0]] != ["DENOMINACIÓ SOCIAL", "ÀMBIT DESCRIPCIÓ", "DATA RESOLUCIÓ", "DATA INICI EFECTES", "DATA AIXECAMENT", "CAUSA LEGAL"]:
        raise SystemExit("cataluna.csv: the columns changed")
    out = [{"empresa": r[0].strip(), "nif": "", "ambito": r[1].strip(), "organismo": "", "resolucion": day(r[2]), "desde": day(r[3]), "hasta": day(r[4]), "causa": article(r[5])} for r in rows[1:] if any(r)]
    return [r for r in out if is_firm(r["empresa"])], sum(not is_firm(r["empresa"]) for r in out)


def aragon(listed: dict, files: list[dict]) -> tuple[list[dict], int]:
    why = {f["id"]: f for f in files}
    rows = [r for r in listed["prohibiciones"] if LEGAL_NIF.match(r["txtoDoc"] or "")]
    # This register gives the day of the decision and the day it ends; the ban counts from its entry, a few days later.
    out = [{"empresa": r["nombre"].strip(), "nif": r["txtoDoc"], "ambito": r["ambitoOrg"], "organismo": r["orgDeclarante"], "resolucion": day(r["fchaResolucion"]), "desde": day(r["fchaResolucion"]),
            "hasta": day(r["fchaExpiracion"]), "causa": article(why[r["id"]]["causa"])} for r in rows]
    return out, len(listed["prohibiciones"]) - len(rows)


def valencia(text: str) -> tuple[list[dict], int]:
    """The table of `pdftotext -layout`: cells of one row are spread over the lines around the one with the tax number."""
    lines = text.splitlines()
    marks = [i for i, ln in enumerate(lines) if re.search(r"\s([A-HJNP-W]\d{8}|\*{3}\d{4}\*{2})\s", ln)]
    out, people = [], 0
    for k, i in enumerate(marks):
        lo = (marks[k - 1] + i) // 2 + 1 if k else 4
        hi = (marks[k + 1] + i) // 2 + 1 if k + 1 < len(marks) else len(lines)
        block = lines[lo:hi]
        nif = re.search(r"\s([A-HJNP-W]\d{8}|\*{3}\d{4}\*{2})\s", lines[i])
        if nif[1].startswith("*"):
            people += 1
            continue
        a, b = nif.span(1)
        name = " ".join(ln[:a].strip() for ln in block if ln[:a].strip())
        rest = re.split(r"\s{3,}", lines[i][b:].strip())
        # Dates of the ban: the ones after the entry date, in whatever words («36 MESES. Del 25/06/2024 al 25/06/2027»).
        entry = day(lines[i][b:])
        dates = [day(d) for d in re.findall(r"\b\d{1,2}/\d{1,2}/20\d\d\b", " ".join(ln[a:] for ln in block))]
        span = sorted(set(dates))
        if len(span) < 2:
            raise SystemExit(f"valencia.pdf: dates of {nif[1]} not read")
        out.append({"empresa": re.sub(r"\s+", " ", name), "nif": nif[1], "ambito": rest[0], "organismo": rest[0], "resolucion": "", "desde": entry if entry in span[:-1] else span[0], "hasta": span[-1], "causa": article(" ".join(block))})
    return out, people


def andalusia(pdf: bytes, rows: list[dict]) -> tuple[list[dict], int]:
    if hashlib.sha256(pdf).hexdigest() != SCAN_OF:
        raise SystemExit("andalucia.pdf changed: transcribe it again into vetos_andalucia.csv and update SCAN_OF and SCAN_PEOPLE")
    return [{"empresa": r["empresa"], "nif": "", "ambito": r["ambito"].rstrip("."), "organismo": r["organo"].rstrip("."), "resolucion": r["resolucion"], "desde": r["desde"], "hasta": r["hasta"], "causa": article(r["causa"])} for r in rows], SCAN_PEOPLE


def basque(page: str, decree: str) -> tuple[list[dict], int]:
    """A page of notices, not a list: only the decree of 2025 can still be in force. Its three years run from an entry whose date is not published."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    if not re.search(r"ALUMBRADOS VIARIOS S\.A\.\s+con N\.I\.F\. A-08523094", re.sub(r"\s+", " ", text)):
        raise SystemExit("euskadi.html: the notice of 2025 is no longer there")
    if not re.search(r"por un plazo de 3 años", re.sub(r"\s+", " ", decree)):
        raise SystemExit("euskadi-1.pdf: the decree does not say three years")
    return [{"empresa": "Alumbrados Viarios, S.A.", "nif": "A08523094", "ambito": "Ayuntamiento de Barakaldo", "organismo": "Ayuntamiento de Barakaldo", "resolucion": "2025-05-20", "desde": "2025-05-20", "hasta": "", "causa": "71.2.d"}], 0


def world_bank(page: str) -> tuple[list[dict], int, dict[str, int]]:
    """Rows of the public table with an address in Spain: firms in full, people counted. And how many rows each country has."""
    months = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}

    def iso(t: str) -> str:
        m = re.fullmatch(r"(\d\d)-(\w{3})-(\d{4})", t)
        return f"{m[3]}-{months[m[2]]:02d}-{m[1]}" if m else ""
    out, people, countries = [], 0, Counter()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", td))).strip() for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(c) != 7:
            continue
        countries[c[3]] += 1
        if c[3] != "Spain":
            continue
        name = re.sub(r"\s*\*\s*\d+$", "", c[0]).strip()
        if is_firm(name):
            out.append({"empresa": name, "nif": "", "desde": iso(c[4]), "hasta": iso(c[5])})
        else:
            people += 1
    return out, people, dict(countries)


def explained(abroad: list[dict], records: list[dict]) -> None:
    """Why, where and by whom each firm of the World Bank's list was excluded, from the open data of the Inter-American Development Bank,
    which joins the sanctions of the five banks that apply each other's. One row may name two companies («Gesaworld S.A. / Gesaworld Group
    S.A.»). The ban starts the first day any of the two lists gives: each bank writes the day it began to apply it."""
    said = {tight(re.sub(r"\s*\([^)]*\)$", "", name)): r for r in records if r["Entity"] == "Firm" for name in r["Title"].split(" / ")}
    for b in abroad:
        r = said.get(tight(b["empresa"]))
        if not r or (r["To"][:10] if r["To"] != "Ongoing" else "") != b["hasta"]:
            raise SystemExit(f"{b['empresa']}: the two lists of the banks do not agree")
        b.update(en_datos_bid=r["Title"], motivos=[PRACTICE[x.strip()] for x in r["Prohibited Practice"].split(",")], pais=PLACE[r["Country"].strip()], decide=BANKS[r["Source"]], desde=min(b["desde"], r["From"][:10]))


# ------------------------------------------------------------------------------------------------ scope

def reach(ambito: str) -> str:
    """How far a ban goes: todo (all the public sector), actividad (all of it, for one activity), comunidad, varios or uno."""
    f = fold(ambito)
    if WHOLE.match(ambito):
        return "todo" if len(f) < 25 else "actividad"
    if f == "comunidad autonoma de aragon" or f.startswith("sector publico junta"):
        return "comunidad"
    return "varios" if "tots els organs" in f or "sistema estatal" in f else "uno"


def in_spanish(ambito: str) -> str:
    f = fold(ambito)
    if WHOLE.match(ambito):
        return "Todo el sector público" + (", solo en el sector de los aviones" if "avions" in f else ", solo para construir (salvo derribos)" if "construccio" in f else "")
    fixed = {"tots els organs": "Todos los ayuntamientos y entes locales de Cataluña", "sistema estatal": "La contratación centralizada del Estado", "area metropolitana de barcelona": "Área Metropolitana de Barcelona, solo transporte de viajeros",
             "servei meteorologic": "Servicio Meteorológico de Cataluña, solo radares y estaciones", "comunidad autonoma de aragon": "Toda la Administración de Aragón", "sector publico junta": "Toda la Junta de Andalucía",
             "ayuntamiento de tocina. comp": "Ayuntamiento de Tocina", "agencia publica empresarial de la radio": "Radio y Televisión de Andalucía", "conselleria d'educacio": "Conselleria de Educación (Generalitat Valenciana)",
             "mancomunitat d'iniciatives": "Mancomunidad MIDIT (Tarragona)"}
    for k, v in fixed.items():
        if k in f:
            return v
    out = ambito.replace("’", "'").rstrip(".")
    for a, b in CATALAN.items():
        out = out.replace(a, b)
    out = re.sub(r"\s*\((Sevilla|Málaga|Zaragoza)\)$", "", out)
    letters = [c for c in out if c.isalpha()]
    if sum(c.isupper() for c in letters) > 0.6 * len(letters) or re.search(r"\b[A-ZÀ-Ü]{4,}\b", out):
        small = {"de", "del", "la", "el", "los", "las", "y", "d", "l"}
        out = " ".join(w.lower() if fold(w) in small and i else w[:1].upper() + w[1:].lower() for i, w in enumerate(out.split()))
    out = re.sub(r"^Ayuntamiento d'(?=[A-Z])", "Ayuntamiento de ", re.sub(r"\bAyuntamento\b", "Ayuntamiento", out))
    for a, b in {"LLoret": "Lloret", "Diputación Provincial Alicante": "Diputación Provincial de Alicante", "Vila-Seca": "Vila-seca", "D'uixó": "d'Uixó", "Ayuntamiento Alfafar": "Ayuntamiento de Alfafar", "Ayuntamiento Betera": "Ayuntamiento de Bétera"}.items():
        out = out.replace(a, b)
    return out


COMMON = set("ajuntament ayuntamiento ayuntamento de del la el els les los las i y seu sector public publico sus entidades entes dependientes d l provincial su".split())


def inside(ban: dict, buyer: str, level: str, region: str) -> bool:
    """True if a buyer is within the scope of a ban, as far as names and levels tell."""
    r, f = reach(ban["ambito"]), fold(ban["ambito"])
    if r in ("todo", "actividad"):
        return True
    if r == "comunidad":
        return level == "Autonómica" and region == ("Aragón" if "aragon" in f else "Andalucía")
    if "tots els organs" in f:
        return level == "Local" and region == "Cataluña"
    if "sistema estatal" in f:
        return "centralizacion de la contratacion" in fold(buyer)
    if "area metropolitana de barcelona" in f:
        return "area metropolitana de barcelona" in fold(buyer) or "transports metropolitans" in fold(buyer)
    if "servei meteorologic" in f:
        return "servei meteorologic" in fold(buyer)
    keys = [w for w in re.findall(r"[a-z]+", re.sub(r"\(.*?\)|competencias.*", "", f)) if w not in COMMON]
    have = set(re.findall(r"[a-z]+", fold(buyer or "")))
    return bool(keys) and all(k in have for k in keys)


# ------------------------------------------------------------------------------------------------ tax numbers

class Names:
    """Which company is called that. `own`: the usual name of each tax number in the contracts, and its legal name in the LEI registry or
    the grants. `any`: every name written next to it. A name leads to a tax number when it is its own and nobody else's, or when it is
    nobody's own and the contracts pair it with one company in at least 8 of 10 rows. «Wakeful, SL» is two companies: it stays blank."""

    def __init__(self, con):
        written: dict[str, Counter] = defaultdict(Counter)
        for nif, name, n in con.execute("select wnif, winner, count(*) from c.lots where wnif is not null group by all union all select wnif, winner, count(*) from c.minors where wnif is not null group by all").fetchall():
            if LEGAL_NIF.match(nif) and name:
                written[nif][tight(name)] += n
        self.rows = {nif: sum(c.values()) for nif, c in written.items()}
        self.any: dict[str, Counter] = defaultdict(Counter)
        self.own: dict[str, set[str]] = defaultdict(set)
        for nif, c in written.items():
            self.own[c.most_common(1)[0][0]].add(nif)
            for t, n in c.items():
                self.any[t][nif] += n
        for r in csv.DictReader(GRANTS.open(encoding="utf-8")):
            self.own[tight(r["beneficiario"])].add(r["nif"])
        for r in csv.DictReader(gzip.open(LEI, "rt", encoding="utf-8")):
            if r["nif"]:
                self.own[tight(r["nombre"])].add(r["nif"])

    @staticmethod
    def most(c: Counter) -> str:
        nif, n = c.most_common(1)[0]
        return nif if n >= 0.8 * sum(c.values()) else ""

    def find(self, name: str) -> str:
        t = tight(name)
        own, seen = self.own.get(t, set()), self.any.get(t, Counter())
        if len(t) < 5:
            return ""
        if not own:
            return self.most(seen) if seen else ""
        if len(own) > 1:                                   # a tax number typed wrong once carries the same name as the good one
            own = {self.most(Counter({n: self.rows.get(n, 0) + 1 for n in own}))}
        nif = next(iter(own))
        return nif if nif and (not seen or seen.most_common(1)[0][0] == nif) else ""


def identify(rows: list[dict], names: Names, known: dict[str, str]) -> None:
    for r in rows:
        r["nif_por"] = "lista" if r["nif"] else ""
        if not r["nif"] and not re.search(r"(?i)\b(gmbh|lda)\b", r["empresa"]):
            r["nif"] = known.get(tight(r["empresa"])) or names.find(r["empresa"])
            r["nif_por"] = "nombre" if r["nif"] else ""


# ------------------------------------------------------------------------------------------------ contracts

def awards(con, nif: str, since: str, until: str) -> list[dict]:
    """What a company won between two days: awards with a tender behind (without framework ceilings) and minor contracts."""
    cur = con.execute("""
        select awarded, coalesce(bname, buyer) buyer, bnif, level, region, title, money eur, 'licitación' tipo, link, entry_id || '-' || result_n id from (select s.*, t.buyer from spend s join tenders t using (entry_id)) where wnif = ? and awarded between ? and ? and link not like ?
        union all
        select awarded, coalesce(bname, buyer), bnif, level, region, title, amt, 'contrato menor', link, entry_id from mn where wnif = ? and amt <= lim and awarded between ? and ?
        order by awarded, id""", [nif, since, until, JOINT, nif, since, until])
    cols = [d[0] for d in cur.description]
    return [{c: (str(v) if c == "awarded" else float(v) if c == "eur" and v is not None else v) for c, v in zip(cols, r)} for r in cur.fetchall()]


def connect():
    con = duckdb.connect()
    con.execute(f"attach '{B.DB}' as c (read_only)")
    for t in ("tenders", "lots", "minors", "buyers", "suppliers"):
        con.execute(f"create temp view {t} as select * from c.{t}")
    con.execute("create temp view scored as select * from c.scored")
    P.views(con)
    return con


def days(con, nif: str) -> list[int]:
    """Days with an award since the first one of the window, for the strip of each company."""
    return [r[0] for r in con.execute("select distinct date_diff('day', ?::date, awarded) d from spend where wnif = ? and awarded between ? and current_date and link not like ? order by d", [FROM, nif, FROM, JOINT]).fetchall()]


def total(rows: list[dict]) -> dict:
    big, small = [r for r in rows if r["tipo"] == "licitación"], [r for r in rows if r["tipo"] != "licitación"]
    return {"n": len(big), "eur": round(sum(r["eur"] or 0 for r in big), 2), "menores": len(small), "menores_eur": round(sum(r["eur"] or 0 for r in small), 2), "organismos": len({r["bnif"] or r["buyer"] for r in rows})}


def write(name: str, cols: list[str], rows: list[dict]) -> None:
    OPEN.mkdir(parents=True, exist_ok=True)
    with (OPEN / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows({k: "" if r.get(k) is None else f"{r[k]:.2f}" if isinstance(r[k], float) else r[k] for k in cols} for r in rows)
    print(f"vetos_build: {name}: {len(rows)} rows")


def pdf_text(path: Path) -> str:
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True, text=True).stdout


def read_all() -> tuple[dict[str, tuple[list[dict], int]], tuple[list[dict], int], str]:
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    for name, m in manifest.items():
        if hashlib.sha256((RAW / name).read_bytes()).hexdigest() != m["sha256"]:
            raise SystemExit(f"{name} is not the file that was downloaded")
    text = lambda n: (RAW / n).read_text(encoding="utf-8", errors="replace")  # noqa: E731
    lists = {
        "Cataluña": catalonia(text("cataluna.csv")),
        "Andalucía": andalusia((RAW / "andalucia.pdf").read_bytes(), list(csv.DictReader(SCAN.open(encoding="utf-8")))),
        "Aragón": aragon(json.loads(text("aragon.json")), json.loads(text("aragon-causas.json"))),
        "Comunitat Valenciana": valencia(pdf_text(RAW / "valencia.pdf")),
        "País Vasco": basque(text("euskadi.html"), pdf_text(RAW / "euskadi-1.pdf")),
    }
    abroad = world_bank(text("banco-mundial.html"))
    explained(abroad[0], json.loads(text("bid-sancionadas.json"))["result"]["records"])
    return lists, abroad, min(m["retrieved"] for m in manifest.values())[:10]


def plain(name: str) -> str:
    """The text of a document in one line."""
    path = RAW / name
    text = pdf_text(path) if path.suffix == ".pdf" else path.read_text(encoding="utf-8")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)) if path.suffix == ".html" else text)


def checked() -> None:
    """Every figure and quote typed above is in its document. If not, the build stops."""
    bad = [f"oirescon: {q!r}" for q in [*REPORT_SAYS, *REPORT["citas"].values()] if q not in plain("oirescon-modulo7.pdf")]
    bad += [f"{name}: {q!r}" for name, words in BOARD_SAYS.items() for q in words if q not in plain(name)]
    bad += [f"{name}: {words!r}" for story in STORY.values() for _, _, name, words in story if words and words not in plain(name)]
    bad += [f"{x['doc']}: {q!r}" for x in STATE for q in x["dice"] if q not in plain(x["doc"])]
    bad += [f"junta-54-2024.pdf: {q!r}" for q in BOARD_REPORT if q not in plain("junta-54-2024.pdf")]
    notice = json.loads((RAW / "amb-autobuses.json").read_text(encoding="utf-8"))
    if str(BUSES["eur"]) not in json.dumps(notice) or f'"ofertesRebudesElectronica": {BUSES["ofertas"]}' not in json.dumps(notice):
        bad.append("amb-autobuses.json: amount or number of offers")
    if bad:
        raise SystemExit("not in the documents:\n" + "\n".join(bad))


def decided(bans: list[dict]) -> list[dict]:
    """The Catalan decisions with the bans of today's list that come from them: same company and same day of the decision."""
    out = []
    for c in CASES:
        text = re.sub(r"\s+", " ", pdf_text(RAW / f"acco-{c['id'].replace('/', '-')}.pdf"))
        ruling = text[text.rfind("RESUELVE"):]
        length = {6: r"seis meses"}.get(c["meses"], rf"{c['meses']} meses")
        if not re.search(length, ruling) or not all(n in re.sub(r"[-\s]", "", ruling) for _, n in c["empresas"]):
            raise SystemExit(f"decision {c['id']}: the length of the ban or a tax number is not in its text")
        now = {b["nif"]: [b["desde"], b["hasta"]] for b in bans if b["resolucion"] == c["fecha"] and b["lista"] == "Cataluña"}
        out.append({**c, "empresas": [[name, nif, *now.get(nif, ["", ""])] for name, nif in c["empresas"]]})
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--check", action="store_true", help="read the lists and stop")
    a = p.parse_args()
    lists, (abroad, abroad_people, countries), read = read_all()
    checked()
    bans, people, ended = [], {}, 0
    for where, (rows, n) in lists.items():
        people[where] = n
        for r in rows:
            if r["hasta"] and r["hasta"] < read:
                ended += 1
                continue
            bans.append({"lista": where, **r})
    print("vetos_build: lists", {k: len(v[0]) for k, v in lists.items()}, "people", people, "ended", ended, "world bank", len(abroad), abroad_people)
    if a.check:
        return
    con = connect()
    until = str(con.execute("select max(awarded) from spend where awarded <= current_date").fetchone()[0])
    names = Names(con)
    known = {tight(r["empresa"]): r["nif"] for r in bans if r["nif"]}
    identify(bans, names, known)
    identify(abroad, names, {})
    for r in abroad:                                       # outside the contracts a name alone is not enough to say who a foreign list means
        if r["nif"] not in names.rows:
            r["nif"], r["nif_por"] = "", ""
    # The name of the contracts pages when it is the one of the list. If not, the list's, and the other one next to it.
    pages = dict(con.execute("select nif, name from named").fetchall())
    for r in bans + abroad:
        r["en_la_lista"], here = r["empresa"], pages.get(r["nif"]) or ""
        r["empresa"] = here if here and tight(here) == tight(r["empresa"]) else re.sub(r"\bAie\b", "AIE", P.company(r["empresa"]))
        r["en_contratos"] = here if here and SequenceMatcher(None, tight(here), tight(r["empresa"])).ratio() < 0.8 else ""
    # What each company won after its first ban, and whether the buyer was inside the scope of one of them on that day.
    firms: dict[str, dict] = {}
    detail = []
    for nif in sorted({r["nif"] for r in bans if r["nif"]}):
        mine = sorted((r for r in bans if r["nif"] == nif), key=lambda r: r["desde"])
        won = awards(con, nif, max(FROM, mine[0]["desde"]), until)
        every = awards(con, nif, FROM, until)
        best = max((w for w in every if w["tipo"] == "licitación"), key=lambda w: (w["eur"] or 0, w["awarded"]), default=None)
        for w in won:
            w["dentro"] = any(b["desde"] <= w["awarded"] and (not b["hasta"] or w["awarded"] <= b["hasta"]) and inside(b, w["buyer"] or "", w["level"] or "", w["region"] or "") for b in mine)
            w["dentro"] = "no" if not w["dentro"] else "dudoso" if all(reach(b["ambito"]) == "actividad" for b in mine) else "si"
        firms[nif] = {"empresa": mine[0]["empresa"], "desde": mine[0]["desde"], "vetos": len(mine), "dias": days(con, nif), "ventana": total(every), **({"mayor": [best["awarded"], best["buyer"], best["eur"], best["link"]]} if best and total(every)["eur"] >= 10e6 else {}), "despues": total([w for w in won if w["dentro"] == "no"]), "dentro": total([w for w in won if w["dentro"] == "si"]), "dudoso": total([w for w in won if w["dentro"] == "dudoso"])}
        detail += [{"registro": "listas autonómicas", "nif": nif, "empresa": mine[0]["empresa"], "veto_desde": mine[0]["desde"], "fecha": w["awarded"], "organismo": w["buyer"], "nif_organismo": P.real(w["bnif"]) or "", "nivel": w["level"] or "", "comunidad": w["region"] or "",
                    "objeto": P.cut(re.sub(r"\s+", " ", w["title"] or ""), 220), "importe_eur": w["eur"], "tipo": w["tipo"], "dentro_del_ambito": w["dentro"], "enlace": w["link"]} for w in won]
    for r in abroad:
        won = awards(con, r["nif"], max(FROM, r["desde"]), until) if r["nif"] else []
        r["despues"] = total(won)
        r["dias"] = days(con, r["nif"]) if won else []
        by = Counter()
        for w in won:
            by[w["buyer"]] += w["eur"] or 0
        r["organismos"] = [[k, round(v, 2)] for k, v in sorted(by.items(), key=lambda x: (-x[1], x[0] or ""))[:8]]
        r["mayores"] = [[w["awarded"], w["buyer"], P.cut(re.sub(r"\s+", " ", w["title"] or ""), 160), w["eur"], w["link"]] for w in sorted((w for w in won if w["tipo"] == "licitación"), key=lambda w: (-(w["eur"] or 0), w["awarded"], w["id"]))[:6]]
        detail += [{"registro": "Banco Mundial", "nif": r["nif"], "empresa": r["empresa"], "veto_desde": r["desde"], "fecha": w["awarded"], "organismo": w["buyer"], "nif_organismo": P.real(w["bnif"]) or "", "nivel": w["level"] or "", "comunidad": w["region"] or "",
                    "objeto": P.cut(re.sub(r"\s+", " ", w["title"] or ""), 220), "importe_eur": w["eur"], "tipo": w["tipo"], "dentro_del_ambito": "no", "enlace": w["link"]} for w in won]
    for r in bans:
        r["alcance"], r["donde"], r["motivo"] = reach(r["ambito"]), in_spanish(r["ambito"]), WHY[r["causa"]]
        f = firms.get(r["nif"])
        if f:
            r.update(adjudicaciones_despues=f["despues"]["n"], importe_despues_eur=f["despues"]["eur"], menores_despues=f["despues"]["menores"], importe_menores_despues_eur=f["despues"]["menores_eur"])
        r["fuente"] = LISTS[r["lista"]]
    bans.sort(key=lambda r: (fold(r["empresa"]), r["desde"], r["donde"]))
    write("vetadas.csv", "empresa nif nif_por en_la_lista en_contratos lista organismo ambito donde alcance causa motivo resolucion desde hasta adjudicaciones_despues importe_despues_eur menores_despues importe_menores_despues_eur fuente".split(), bans)
    write("contratos-despues.csv", "registro nif empresa veto_desde fecha organismo nif_organismo nivel comunidad objeto importe_eur tipo dentro_del_ambito enlace".split(), sorted(detail, key=lambda r: (r["registro"], fold(r["empresa"]), r["fecha"], r["enlace"] or "", r["importe_eur"] or 0)))
    write("banco-mundial.csv", "empresa nif en_datos_bid motivos pais decide desde hasta adjudicaciones importe_eur menores importe_menores_eur".split(),
          [{**r, "motivos": " y ".join(r["motivos"]), "adjudicaciones": r["despues"]["n"], "importe_eur": r["despues"]["eur"], "menores": r["despues"]["menores"], "importe_menores_eur": r["despues"]["menores_eur"]} for r in abroad])
    nif, body = WEATHER
    same = con.execute("select l.awarded, l.amt, l.offers, t.title, l.link from lots l join tenders t using (entry_id) where l.wnif = ? and t.bnif = ? and l.awarded >= ? order by l.awarded, l.amt", [nif, body, FROM]).fetchall()
    # After the ban began, the same work for the same body: who won it.
    began = next(b["desde"] for b in bans if b["nif"] == nif and b["lista"] == "Cataluña")
    others = con.execute("select l.awarded, l.winner, l.amt, l.offers, l.link from lots l join tenders t using (entry_id) where t.bnif = ? and l.awarded >= ? and l.wnif != ? and t.title like 'Servei de manteniment de%estacions meteorològiques automàtiques%' and l.wnif similar to '[A-HJ-NP-SUVW][0-9]{7}[0-9A-J]' order by l.awarded, l.amt", [body, began, nif]).fetchall()
    weather = {"n": len(same), "eur": round(float(sum(r[1] for r in same)), 2), "una_oferta": sum(r[2] == 1 for r in same), "primera": str(same[0][0]), "ultima": str(same[-1][0]), "despues": [[str(r[0]), P.company(r[1]), float(r[2]), r[3], r[4]] for r in others], "contratos": [[str(r[0]), float(r[1]), r[2], P.cut(re.sub(r"\s+", " ", r[3]), 160), r[4]] for r in same]}
    everyone = len({(w["nif_organismo"] or w["organismo"]) for w in detail if w["registro"] == "Banco Mundial"})
    papers = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    story = {k: [[day_, text, "" if name.startswith("supremo") else papers[name]["url"]] if name != "amb-autobuses.json" else [day_, text, BUSES["url"]] for day_, text, name, _ in v] for k, v in STORY.items()}
    for v in story.values():
        for row in v:
            row[2] = row[2] or papers["supremo-50-2026.pdf" if "Adasa" in row[1] else "supremo-181-2026.pdf"]["url"]
    state = [{k: x[k] for k in ("empresa", "nif", "desde", "hasta", "suspendida", "resolucion", "contrato")} | {"url": papers[x["doc"]]["url"], "ventana": total(awards(con, x["nif"], FROM, until))} for x in STATE]
    suppliers = con.execute("select count(distinct wnif) from spend where year(awarded) = 2025").fetchone()[0]
    data = {"leido": read, "hasta": until, "informe": {**REPORT, "url": papers["oirescon-modulo7.pdf"]["url"]}, "proveedores_2025": suppliers, "estado": state, "junta_54": papers["junta-54-2024.pdf"]["url"], "historia": story, "autobuses": BUSES,
            "banco_filas": sum(countries.values()), "banco_paises": {k: v for k, v in sorted(countries.items(), key=lambda kv: (-kv[1], kv[0])) if k in EU}, "listas": {k: {"empresas": len({tight(r["empresa"]) for r in bans if r["lista"] == k}), "vetos": sum(r["lista"] == k for r in bans), "personas": people[k], "url": LISTS[k]} for k in LISTS},
            "vetos": [{k: r.get(k) for k in "empresa nif lista donde alcance causa resolucion desde hasta en_contratos".split() if r.get(k) or k in ("nif", "hasta", "causa", "resolucion")} for r in bans], "empresas": firms, "banco": abroad, "banco_personas": abroad_people, "banco_organismos": everyone, "decisiones": decided(bans), "radares": weather}
    DATA.write_text(json.dumps(P.tidy(data), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    entry = vetos_columns.entry(read, until, LISTS, papers["banco-mundial.html"]["url"], [("Conjunto de datos de empresas y personas sancionadas, Banco Interamericano de Desarrollo", "https://doi.org/10.60966/7pfpgt0f"), ("Plataforma de Contratación del Sector Público, datos abiertos", "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"),
                                 ("Ley 9/2017 de Contratos del Sector Público, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902"), ("Identificadores LEI de empresas, GLEIF", "https://www.gleif.org/es/lei-data/gleif-golden-copy/download-the-golden-copy")])
    DATA.with_name("vetos-catalogo.json").write_text(json.dumps(entry, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"vetos_build: {DATA.name}: {DATA.stat().st_size / 1e3:.0f} KB; {len(bans)} bans, {len({tight(r['empresa']) for r in bans})} companies, {len(firms)} with tax number")


if __name__ == "__main__":
    main()
