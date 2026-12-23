"""Tax number of the organisations of the Catalan agendas, to look up what they received from the Generalitat.

The register of interest groups does not publish tax numbers, so a name has to be turned into one. Two steps:

1. automatic: the name in the register is exactly the name (without case, accents, punctuation, articles or legal
   form) that official subsidy, contract and register files pair with ONE tax number of a legal person. If they pair it
   with several, the most used one counts when it holds 80 % of the rows;
2. REVIEWED: names that official files abbreviate («FED.ENT.ATENC.EDUC.INF.ADOLES.» is Fedaia), matched one by one.

Anything else stays without tax number and the page says so. Money is then added up by tax number only, never by name.

A company's subsidiaries have their own tax numbers: the parent goes to the meeting and a subsidiary signs the contract
(Endesa, S.A. gets nothing, Endesa Energía 158.6 million). BRANDS lists, for the organisations with 25 meetings or more,
the brand under which the rest of the group shows up in the official files. Their money is kept apart from the
organisation's own and added to it only where the page says so. Joint ventures (UTE) are not added, because the files do
not say how much goes to each partner, except the ones formed by companies of one group alone (INNER).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from etl.integridad_es.lobby_alias import norm, tight

LEGAL_NIF = re.compile(r"^[A-HJNP-W]\d{7}[0-9A-J]$")

REVIEWED: dict[str, tuple[str, ...]] = {
    "101": ("G61420329",), "153": ("G66436064",), "pimec": ("G61512257", "G64609035"), "ccoo": ("G08496606",), "17": ("G63371421",), "30": ("G61336244",), "197": ("G08513590",),
    "1740": ("G43722453",), "160": ("P0800004D",), "1725": ("G08709594",), "294": ("G60417631",), "285": ("G61987624",), "1769": ("G08632333",), "60": ("G58825811",), "63": ("G08944944",),
    "110": ("G61228839",), "312": ("G25340589",), "212": ("G08803801",), "1841": ("G63228720",), "3": ("G61973533",), "2589": ("V58442898",), "177": ("G43031012",), "3189": ("G66992280",),
    "cecot": ("G58195686",), "514": ("G43978964",), "2655": ("Q0871003J",), "3754": ("G63231971",), "61": ("Q0801185J",), "67": ("G62828488",), "1912": ("Q4300144E",), "2321": ("G25071515",),
    "1890": ("Q4371002I",), "149": ("G08991952",), "2448": ("Q9350002C",), "550": ("G63729776",), "468": ("Q1773001A",), "742": ("S0800099D",), "1561": ("G64928245",),
    "PRE_2025_EXP_REGI_GINTER006697": ("G58899998",), "1705": ("G63262570",), "2527": ("V61000915",), "776": ("G60227105",), "2569": ("V43261247",), "1295": ("G61514162",),
    "2798": ("G08860116",), "1213": ("A48265169",), "1203": ("G25784117",), "51": ("G25380536",), "964": ("B63272603",), "546": ("G84451087",), "124": ("G58134081",), "4028": ("G08489635",),
    "1155": ("B78361482",), "3153": ("G62110325",), "1972": ("G60819000",), "2666": ("A86602158",), "619": ("G58366675",), "2373": ("G63566467",), "PRE_2026_EXP_REGI_GINTER000262": ("G17660986",),
    "1360": ("A25007550",), "928": ("G58245259",), "620": ("G65179608",), "1170": ("G64922255",), "1422": ("G64693914",), "1807": ("G08484735",), "572": ("G66079575",), "252": ("G62188214",),
    "1235": ("G58539446",), "1894": ("G60122751",), "PRE_2025_EXP_REGI_GINTER006844": ("G85661577",), "603": ("G43059013",), "805": ("A64270879",), "134": ("G64147184",), "2319": ("G59460543",),
    "759": ("G58010315",), "130": ("G58964396",), "611": ("Q0871005E",), "493": ("G61074258",), "3010": ("A65851446",), "1991": ("G66028978",), "2095": ("G08843237",), "1831": ("G65568933",),
    "812": ("G64816515",), "2238": ("A08685471",), "4569": ("B84495449",), "42": ("G08890725",), "1409": ("G25717570",), "2233": ("G17229634",), "1970": ("G59066993",), "2899": ("A82009812",),
    "1284": ("G43036573",), "1146": ("G58624586",), "1799": ("V08834830",), "1457": ("A87471264",), "657": ("V08637225",), "agbar": ("A08000234",), "683": ("G64138910",), "280": ("G66746801",),
    "583": ("G43866474",), "2562": ("G60627445",), "791": ("Q4373002G",), "2987": ("G08775546",), "2077": ("G08508186",), "1847": ("G60369931",), "2716": ("V43547827",), "2621": ("G66892209",),
    "1601": ("F08388043",), "3503": ("G58677493",), "208": ("G60889979",), "1386": ("G28663011",), "12": ("G61074605",), "238": ("G63748925",), "1111": ("G62411376",), "1113": ("G63595599",),
    "599": ("G58493677",), "438": ("G66200288",), "6500": ("Q4373003E",), "376": ("G58459280",), "715": ("Q0869008C",), "129": ("G60292224",), "1932": ("G58149790",), "1122": ("A08511149",),
    "foment": ("G08486607",), "822": ("Q0873001B",), "264": ("Q4373001I",), "3589": ("Q5856176B",), "1455": ("Q5856229I",), "6502": ("V43130426",), "repsol": ("A78374725",), "345": ("G08496622",),
    "1950": ("Q5856328I", "G21687132"), "2762": ("Q0876006H",), "993": ("Q5855014F", "G75957324"), "705": ("A28023430",), "274": ("G08546665",), "844": ("Q0875009C",),
}


# code of the organisation -> brand in the official names, as norm() leaves them. Every hit was read on 23-12-2026. Brands
# that other companies share («orange», «criteria», «sàpiens», «codorniu») are left out. When two organisations of the
# list belong to one group, the one with more meetings has the entry and TWINS points to it from the other.
BRANDS: dict[str, str] = {
    "705": "endesa", "451": "kpmg", "695": "indra|minsait", "297": "ntt", "992": "telefonica", "711": "t systems", "540": "ibm|viewnext", "728": "accenture|tecnilogica", "3472": "deloitte", "3070": "pricewaterhousecoopers|pwc",
    "1524": "amazon (business )?eu|amazon web services", "2681": "abacus (layers|sccl|professional|stat)", "1297": "vodafone", "1042": "inetum", "607": "ametller origen", "1696": "(construcciones|const) rubau|rubau (arema|mepal|acisa|concesion)",
    "623": "nae comunicacions", "3196": "mediapro", "694": "seidor", "3650": "naturgy|gas natural (comercializadora|redes|s u r)", "535": "sorigue|acsa", "1717": "fujitsu", "714": "comsa", "1958": "basf",
    "5982": "caixabank", "1103": "sener", "2238": "compania espanola de laminacion", "1038": "copisa", "2104": "fund enciclopedia catalana", "890": "alstom", "repsol": "repsol", "1774": "sopra steria", "2414": "dragados",
    "1251": "evolutio", "1578": "sdg consulting", "1122": "cirsa", "548": "companyia general d aigues de catalunya", "cecot": "cecot", "212": "fundacio privada ecom", "90": "fundacion esplai", "189": "fund priv salut mental catalunya",
    "501": "ampans", "459": "llindar fem feina", "4689": "la fageda", "2314": "escola pia",
}
# Joint ventures whose partners are all of the same group (IBM with Viewnext, T-Systems with Deutsche Telekom, Accenture with Tecnilógica...).
INNER = frozenset("""U72840531 U56418874 U75417345 U25961350 U56987241 B85746089 U19386952 U19386945 U75693291 U88138722 U05463880 U22836282 U44909547 U09897711 U02889723
    U13754361 U02890127 U22810873 U22784946 U22830640 U13740428 U19833318 U06872642""".split())
# How the pages write the largest companies of each group; the open file keeps the official name.
NICE: dict[str, str] = {
    "A81948077": "Endesa Energía", "B44609501": "Endesa Mobility", "B78503778": "KPMG Abogados", "U72840531": "una unión temporal de sus tres firmas", "B88018098": "Indra Soluciones Tecnologías de la Información", "B60096435": "Indra BPO Servicios",
    "U25961350": "una unión temporal de NTT Data Spain y NTT Data Infrastructures", "B91251082": "NTT Data Spain BPO", "U56987241": "una unión temporal de NTT Data Spain y NTT Data Spain BPO", "A82018474": "Telefónica de España", "A28980910": "Telefónica Ingeniería de Seguridad",
    "U05463880": "una unión temporal con Deutsche Telekom GBSI", "U22836282": "otra con la misma empresa", "U44909547": "una unión temporal de IBM Global Services y Viewnext", "U09897711": "otra de las mismas", "A80949175": "Accenture Outsourcing Services",
    "U13740428": "una unión temporal de tres empresas del grupo", "B16436099": "Deloitte Technology & Transformation", "B80731839": "Deloitte Legal", "G64650930": "Fundació Privada ECOM", "G62090535": "Fundación Esplai Ciudadanía Comprometida",
    "B80909278": "PwC Tax & Legal", "G64746613": "Fundació Salut Mental Catalunya", "N0186600C": "Amazon Business EU", "W0264006H": "su sucursal en España", "G61097952": "Fundació Cecot Formació", "G65367831": "Fundació Cecot Persona i Treball",
    "B61118089": "Abacus Professional", "A82673542": "Inetum Cataluña", "B16443293": "Inetum Software Iberia", "B64649452": "Ametller Origen Obradors", "B66446287": "Ametller Origen", "A55042527": "Rubau Concesión Proyecto Girona",
    "B67887919": "Llindar Fem Feina", "B67298182": "Mediapro Cine", "A64200744": "Grup Mediapro", "B62076740": "Seidor Consulting", "B61172219": "Seidor Solutions", "A61797536": "Gas Natural Comercializadora", "A08431090": "Naturgy Iberia",
    "A08112716": "ACSA Obras e Infraestructuras", "A50128602": "Agro-Sorigué", "A60470127": "Comsa Service Facility Management", "A08031098": "Comsa, S.A.U.", "B13789797": "BASF Battery Materials and Recycling Spain",
    "A43594951": "BASF Sonatrach Propanchem", "B64932213": "Ampans Empresa d'Inserció", "B64307283": "Ampans Obres i Serveis", "A58662081": "Caixabank Equipment Finance", "A95291597": "Sener Aeroespacial", "A10770345": "Sener Mobility",
    "R0800576A": "Escola Pia Sant Antoni", "R5800362E": "Escola Pia Luz Casanova", "B55341051": "El Faig de la Fageda", "F17063629": "La Fageda, SCCL", "A28047223": "Repsol Petróleo", "A80298839": "Repsol Comercial",
}
TWINS = {"952": "451", "1458": "3472", "778": "3070", "787": "297"}
JOINT = re.compile(r"\b(ute|u t e|unio temporal|union temporal)\b")


def joint(nif: str, name: str) -> bool:
    """A temporary joint venture (UTE): several companies win one contract under a tax number of its own. `name` as norm() leaves it."""
    return nif[:1] == "U" or bool(JOINT.search(name))


def group(key: str, names: dict[str, str], taken: set[str]) -> list[str]:
    """Tax numbers of `names` (tax number -> name as norm() leaves it) with the brand of the organisation that belong to no other one of the list."""
    brand = re.compile(rf"\b(?:{BRANDS[key]})\b") if key in BRANDS else None
    return [n for n, name in names.items() if n not in taken and brand.search(name)] if brand else []


def bridge(names: list[tuple[str, str, int]]) -> dict[str, str]:
    """(tax number, name, rows) of the official files -> {tight name: tax number} for the names that have one."""
    seen: dict[str, Counter] = defaultdict(Counter)
    for nif, name, n in names:
        if LEGAL_NIF.match(nif):
            seen[tight(name)][nif] += n
    out = {}
    for t, c in seen.items():
        nif, n = c.most_common(1)[0]
        if len(t) >= 4 and n >= .8 * sum(c.values()):
            out[t] = nif
    return out


def clean_nif(v: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (v or "").upper())
