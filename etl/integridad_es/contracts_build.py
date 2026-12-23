"""Contract checks from the official procurement archives (PLACSP), as tidy tables in one DuckDB file.

  .venv-integridad/bin/python -m etl.integridad_es.contracts_build [--parquet DIR] [--db FILE]

Input: the compact Parquet written by placsp_extract (one row per tender version, one per awarded lot).
Output tables (see TABLES at the bottom): tenders, lots, minors, buyers, suppliers and the checks built on them.

Three archive families, never overlapping: `main` (tenders hosted on the State platform), `aggregated` (tenders that the
platforms of Catalonia, the Basque Country, Andalusia, Madrid, Galicia... send to it) and `minor` (minor contracts hosted
on the State platform; the regional platforms do not send theirs).
"""
from __future__ import annotations

import argparse
import csv
import re
import unicodedata
from pathlib import Path

import duckdb
import pyarrow as pa

ROOT = Path(__file__).resolve().parents[2]
PARQUET = ROOT / "etl/data/derived/integridad/placsp"
DB = ROOT / "etl/data/derived/integridad/contratos.duckdb"
MUNICIPIOS = ROOT / "ui/site/public/datos/municipios/municipios.csv"
ADDRESSES = ROOT / "etl/integridad_es/contratos_direcciones.csv"      # every page ever published: tipo, nif, direccion

# Codes of the official lists (CODICE 2.07-2.10).
PROCEDURES = {"1": "abierto", "2": "restringido", "3": "negociado sin publicidad", "4": "negociado con publicidad", "5": "diálogo competitivo",
              "6": "menor", "7": "basado en acuerdo marco", "8": "concurso de proyectos", "9": "abierto simplificado", "10": "asociación para la innovación",
              "11": "derivado de asociación para la innovación", "12": "basado en sistema dinámico", "13": "licitación con negociación",
              "100": "normas internas", "999": "otros"}
COMPETITIVE = ("1", "2", "4", "5", "9", "13")  # anyone, or anyone who qualifies, could bid
CENTRAL = "S2801213F"                          # Dirección General de Racionalización y Centralización de la Contratación
KINDS = {"1": "suministros", "2": "servicios", "3": "obras"}
AWARDED = ("8", "9")                            # awarded, signed
# Ley 9/2017 art. 118: minor contracts below 40,000 EUR (works) or 15,000 EUR (the rest), without VAT, since 9 March 2018.
# Real Decreto Legislativo 3/2011 art. 138.3, before that: 50,000 and 18,000.
LIMIT_DATE = "2018-03-09"
NIF = r"^[ABCDEFGHJNPQRSUVW][0-9]{7}[0-9A-J]$"   # legal persons only: people's names and ids are never published
MIN_LOTS = 30                                    # a share over fewer lots says nothing
MIN_MINORS = 50

REGION_GOV = {
    "Andalucía": "Junta de Andalucía", "Aragón": "Gobierno de Aragón", "Comunidad Autónoma de Aragón": "Gobierno de Aragón",
    "Principado de Asturias": "Gobierno del Principado de Asturias", "Asturias": "Gobierno del Principado de Asturias",
    "Comunidad Autónoma Illes Balears": "Gobierno de las Illes Balears", "Baleares": "Gobierno de las Illes Balears",
    "Comunidad Autónoma de Canarias": "Gobierno de Canarias", "Canarias": "Gobierno de Canarias",
    "Comunidad Autónoma de Cantabria": "Gobierno de Cantabria", "Cantabria": "Gobierno de Cantabria",
    "Castilla y León": "Junta de Castilla y León", "Castilla La Mancha": "Junta de Comunidades de Castilla-La Mancha", "Castilla - La Mancha": "Junta de Comunidades de Castilla-La Mancha",
    "Comunidad Valenciana": "Generalitat Valenciana", "Junta de Extremadura": "Junta de Extremadura", "Extremadura": "Junta de Extremadura",
    "Región de Murcia": "Gobierno de la Región de Murcia", "La Rioja": "Gobierno de La Rioja", "Comunidad de Madrid": "Comunidad de Madrid",
    "Ciudad Autónoma de Ceuta": "Ciudad Autónoma de Ceuta", "Ciudad Autónoma de Melilla": "Ciudad Autónoma de Melilla",
}
REGIONS = {"Castilla La Mancha": "Castilla-La Mancha", "Castilla - La Mancha": "Castilla-La Mancha", "Comunidad Valenciana": "Comunitat Valenciana", "Comunidad Autónoma de Canarias": "Canarias",
           "Baleares": "Illes Balears", "Comunidad Autónoma Illes Balears": "Illes Balears", "Asturias": "Principado de Asturias", "Comunidad Autónoma de Aragón": "Aragón",
           "Comunidad Autónoma de Cantabria": "Cantabria", "Junta de Extremadura": "Extremadura", "Ciudad Autónoma de Ceuta": "Ceuta", "Ciudad Autónoma de Melilla": "Melilla"}

REGION_NAMES = {*REGIONS.values(), "Andalucía", "Castilla y León", "Cataluña", "Comunidad de Madrid", "Galicia", "La Rioja", "Navarra", "País Vasco", "Región de Murcia"}


def clean_nif(sql: str) -> str:
    """SQL that normalises a tax id: letters and digits only, upper case, without the ES prefix some buyers add."""
    raw = f"upper(regexp_replace({sql}, '[^A-Za-z0-9]', '', 'g'))"
    return f"nullif(regexp_replace({raw}, '^ES([A-Z0-9]{{9}})$', '\\1'), '')"


def buyer_nif(sql: str) -> str:
    """The same for a buyer, and only if it has the shape of a legal person's: some files carry the mayor's own id instead."""
    return f"case when regexp_matches({clean_nif(sql)}, '{NIF}') then {clean_nif(sql)} end"


def redact(con: duckdb.DuckDBPyConnection, table: str) -> int:
    """Takes people's ids (with a valid control letter) out of contract titles."""
    dni = re.compile(r"\b(\d{8}|[XYZ]\d{7})[- ]?([A-Z])\b")
    swap = lambda m: "[DNI]" if "TRWAGMYFPDXBNJZSQVHLCKE"[int(m[1].translate(str.maketrans("XYZ", "012"))) % 23] == m[2] else m[0]  # noqa: E731
    found = con.execute(f"select distinct title from {table} where regexp_matches(title, '([0-9]{{8}}|[XYZ][0-9]{{7}})[- ]?[A-Z]')").fetchall()
    fixed = [(new, old) for (old,) in found if (new := dni.sub(swap, old)) != old]
    if fixed:
        con.executemany(f"update {table} set title = ? where title = ?", fixed)
    return len(fixed)


FORM = r"(?:S ?A ?U|S ?L ?U|S ?A|S ?L|S COOP|SOCIEDAD ANONIMA|SOCIEDAD LIMITADA)"
FOREIGN = r"(?:LDA|LTDA|LTD|GMBH|SARL|S ?R ?L|S ?P ?A|INC)"      # partners from abroad in the name of a joint venture
JOINT = re.compile(r"\bU ?T ?E\b|UNION TEMPORAL|UNIO TEMPORAL|AGRUPACION TEMPORAL")


def norm(s: str | None) -> str:
    """Capitals, no accents, no punctuation: the shape in which names of winners are compared."""
    s = "".join(c for c in unicodedata.normalize("NFD", (s or "").upper()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9&+]+", " ", s).strip()


def joint(name: str | None) -> bool:
    """True when a winner is several companies: a UTE, or two names with their legal form in one field."""
    if JOINT.search(norm(name)):
        return True
    n = norm(re.sub(r"\(.*?\)", " ", name or ""))
    n = re.sub(r"SOCIEDAD (ANONIMA|LIMITADA)( UNIPERSONAL)?|UNIPERSONAL|SOCIEDAD LABORAL", " SA ", n)
    return len(re.findall(rf"\w{{3,}} (?:{FORM}|{FOREIGN})(?= |$)", n)) > 1


def slug(text: str, size: int = 70) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:size].strip("-")


REGION_WORDS = (("asturias", "Principado de Asturias"), ("extremadura", "Extremadura"), ("extremeñ", "Extremadura"), ("balears", "Illes Balears"), ("baleares", "Illes Balears"), ("murcia", "Región de Murcia"), ("andaluc", "Andalucía"), ("andaluz", "Andalucía"),
                ("valencian", "Comunitat Valenciana"), ("castilla y león", "Castilla y León"), ("castilla-la mancha", "Castilla-La Mancha"), ("canarias", "Canarias"), ("cantabria", "Cantabria"), ("aragón", "Aragón"), ("comunidad de madrid", "Comunidad de Madrid"),
                ("asamblea de madrid", "Comunidad de Madrid"), ("galicia", "Galicia"), ("navarra", "Navarra"), ("la rioja", "La Rioja"), ("catalu", "Cataluña"), ("euskadi", "País Vasco"), ("vasc", "País Vasco"))
STATE_WORDS = re.compile(r"militar|ej[eé]rcito|defensa|ministerio|polic[ií]a nacional|guardia civil|penitenciari|fuerzas ligeras|subdelegaci[oó]n del gobierno|delegaci[oó]n del gobierno|asuntos econ[oó]micos|\bJAE\b|geol[oó]gico y minero|investigaciones sociol[oó]gicas|biom[eé]dica en red", re.I)
LOCAL_WORDS = re.compile(r"ayuntamiento|ajuntament|concello|diputaci[oó]n p|municipal|mancomunidad|desarrollo provincial|patronat provincial", re.I)


def level_of(path: list[str], name: str) -> tuple[str, str | None]:
    """(administration, region if only the name tells) of a buyer, from the root of the platform's own tree."""
    root = (path[2] if len(path) > 2 and path[1].startswith("OTRAS") else path[1] if len(path) > 1 else "").upper()
    if root == "UNIVERSIDADES":
        return "Universidades", None
    if "ENTIDADES LOCALES" in root:
        return "Local", None
    if "COMUNIDADES" in root:
        return "Autonómica", None
    region = next((r for word, r in REGION_WORDS if word in name.lower()), None)
    if root.startswith("INSTITUCIONES"):   # regional parliaments, audit offices and ombudsmen hang here next to the national ones
        region = next((REGIONS.get(node, node) for node in path[3:4] if REGIONS.get(node, node) in REGION_NAMES), region)
        return ("Autonómica", region) if region else ("Estado", None)
    if root:
        return "Estado", None
    # Files without a tree: the name is all there is.
    return ("Universidades" if name.lower().startswith("universi") else "Estado" if STATE_WORDS.search(name) else "Local" if LOCAL_WORDS.search(name) else "Autonómica"), region


BOARD = re.compile(r"^(secretar[ií]a|director|direcci[oó]n|gerencia|presidencia|consejer[ií]a|conseller[ií]a|vicepresidencia|delegaci[oó]n|servicio$|subdirecci[oó]n|departamento)", re.I)
ANY_BOARD = re.compile(r"^(secretar[ií]a general(?: t[eé]cnica)?|direcci[oó]n(?: general| gerencia)?|gerencia|presidencia|vicepresidencia|servicio|departamento|direcci[oó]n de la agencia|subsecretar[ií]a)$", re.I)


def addresses(kind: str) -> dict[str, str]:
    """nif -> address of the pages already published. An address never changes, even when the name of the company or body does."""
    if not ADDRESSES.exists():
        return {}
    return {r["nif"]: r["direccion"] for r in csv.DictReader(ADDRESSES.read_text(encoding="utf-8").splitlines()) if r["tipo"] == kind}


def canon(node: str) -> str:
    """The same node written in two ways: 'Castilla La Mancha' and 'Castilla - La Mancha', 'Guaguas Municipales' and 'Guaguas Municipales S.A.'."""
    return re.sub(r"-(s-?a-?u?|s-?l-?u?|s-?m-?e|y-del-espacio)$", "", slug(REGIONS.get(node, node)))


def entity(paths: list[tuple[list[str], int, str]]) -> list[str]:
    """The deepest node of the platform's tree that holds at least 80 % of the files signed with one tax id.

    A ministry or a regional government signs with one id through dozens of boards: their common ancestor names it. Nodes
    are matched by name, because ministries change theirs and everything below moves with them; a board with a name any
    department could have ('Secretaría General') only counts under the same parents. The path returned is the latest one.
    """
    total = sum(n for _, n, _ in paths)
    counts: dict[tuple[str, ...], list] = {}
    for path, n, last in paths:
        keys = [canon(node) for node in path]
        # A node counts once per path, at its deepest place: 'Valencia > Ayuntamientos > Valencia'.
        for key, k in {(tuple(keys[:k]) if k <= 3 or ANY_BOARD.match(node) else (keys[k - 1],)): k for k, node in enumerate(path, 1)}.items():
            c = counts.setdefault(key, [0, 0, "", []])
            c[0] += n
            c[1] += n * k
            if last >= c[2]:
                c[2:] = [last, path[:k]]
    fit = [c for c in counts.values() if c[0] >= 0.8 * total]
    return max(fit, key=lambda c: c[1] / c[0])[3] if fit else []


ORGAN = re.compile(r"^(?:alcald[ií]a(?:[- ]presidencia)?|pleno|presidenc[ií]a|vicepresidencia|gerencia|direcci[oó]n(?: general| gerencia| gerente)?|director gerente|director general|consejo de administraci[oó]n|consejo rector|"
                   r"rectorado|rectora?|[oó]rgano de contrataci[oó]n|junta de gobierno(?: local)?|junta general|asamblea general|consejer[ií]a delegada|administrador [uú]nico|administraci[oó]n [uú]nica|patronato|comit[eé] [a-záéíóú ]*contrataci[oó]n|"
                   r"mesa de contrataci[oó]n|comit[eé] de direcci[oó]n|consejero delegado|comisi[oó]n (?:ejecutiva|delegada|permanente)|jefatura|concejal[ií]a?|secretar[ií]a general|departamentos)\b[^,]*?\s(?:de la|del|de los|de las|de l'|de)\s+(?=[A-ZÁÉÍÓÚÑ])", re.I)
TAIL = re.compile(r"\s*-\s*(junta de compras|gerencia|presidencia|consejo de administraci[oó]n|comit[eé] de direcci[oó]n|direcci[oó]n(?: general| gerencia)?)$", re.I)
ARTICLE = re.compile(r"^(.*), (El|La|Los|Las|L'|Els|Les|A|O|As|Os|Sa|Ses|Es)$")


INSTITUTION = re.compile(r"^(ayuntamiento|ajuntament|concello|universi|fundaci|funda[cç]|empresa|sociedad|societat|institu|consorci|autoridad|agencia|agència|entidad|ente |centro|museo|mancomunidad|diputaci|cabildo|consell|"
                         r"mutua|ministerio|confederaci|patrimonio|servicio|hospital|comunidad|corporaci|organismo|gesti|gestora|paradores|adif|aena|asociaci|patronato|parque|metro|transportes|emt|aguas|puerto|teatro|"
                         r"orquesta|biblioteca|tribunal|congreso|senado|radio|canal|turis|promoci|sociedad|seromal|junta|gerencia|comarca|canal|instituci|red |renfe|correos|casa|zona franca|real |consejo|fondo|mancomunitat|patronat|"
                         r"academia|c[aá]mara|sindicatura|defensor|cortes|parlament|palacio|residencia|barcelona supercomputing)|\b(S\. ?A|S\. ?L|SA|SL|SAU|SLU|SAM|S\.A\.U|S\.L\.U|E\.P\.E|EPE|EPEL)\b\.?", re.I)
SHELVES = {"Huelva", "Córdoba", "Málaga", "Las Palmas de Gran Canaria", "Castilla La Mancha", "Castilla - La Mancha", "Presidencia"}
# Names the platform's tree gets wrong or leaves as an internal board. Each one checked against the files signed with that id.
KNOWN = {
    "G50005321": "MAZ, mutua colaboradora con la Seguridad Social", "G81939217": "Ibermutua, mutua colaboradora con la Seguridad Social", "Q3000281J": "Instituto Murciano de Acción Social (IMAS)", "S3000012I": "Instituto Murciano de Investigación y Desarrollo Agrario (IMIDA)",
    "A86212420": "Aena", "A28476208": "Tragsa (Empresa de Transformación Agraria)", "A79365821": "Tragsatec (Tecnologías y Servicios Agrarios)", "A78085719": "Isdefe (Ingeniería de Sistemas para la Defensa de España)",
    "Q2820002J": "Centro de Investigaciones Energéticas, Medioambientales y Tecnológicas (CIEMAT)", "A84818558": "Corporación de Radio y Televisión Española (RTVE)", "S2830149G": "Cuartel General del Ejército del Aire (SEA 15)", "A84076397": "Navantia",
    "A80303365": "SIEP (Sociedad de Infraestructuras y Equipamientos Penitenciarios)", "A28220168": "Ineco (Ingeniería y Economía del Transporte)", "A28185684": "Hunosa (Hulleras del Norte)", "S2815004C": "Armada (Jefatura de Apoyo Logístico)",
    "G96236443": "Umivale Activa, mutua colaboradora con la Seguridad Social", "Q9750009D": "Gerencia de Servicios Sociales de Castilla y León", "S5022001A": "Base Aérea de Zaragoza (Ejército del Aire)", "S2816015H": "Policía Nacional (División Económica y Técnica)",
    "S2816003D": "Guardia Civil", "Q2816003D": "Dirección General de Tráfico (DGT)", "S2801213F": "Dirección General de Racionalización y Centralización de la Contratación", "Q2822001J": "ENAIRE",
    "Q4500146H": "Servicio de Salud de Castilla-La Mancha (SESCAM)", "Q2802152E": "ADIF Alta Velocidad", "Q2801668A": "Agencia Estatal de Meteorología (AEMET)", "Q2812001B": "Agencia Española de Cooperación Internacional para el Desarrollo (AECID)",
    "S5100013A": "Atención Sanitaria de Ceuta (INGESA)", "S2830078H": "Dirección de Asuntos Económicos del Ejército de Tierra", "S2800239B": "Dirección General de Patrimonio Cultural y Bellas Artes (Ministerio de Cultura)"}
RENAME = {"Diputación Provincial de Orense": "Diputación Provincial de Ourense", "Consejo de Administración del Patrimonio Nacional": "Patrimonio Nacional", "Autoridad Portuaria de Cartegena": "Autoridad Portuaria de Cartagena",
          "Parque y Centro de Mto. Sis. Aa Costa y Misiles (Ejército de Tierra)": "Parque y Centro de Mantenimiento de Sistemas Antiaéreos, Costa y Misiles (Ejército de Tierra)",
          "Jefatura de los Sistemas de Información, Telecom. y A.t (Ejército de Tierra)": "Jefatura de los Sistemas de Información, Telecomunicaciones y Asistencia Técnica (Ejército de Tierra)"}
# Spelling slips of the tree: accents missing in Spanish words, a repeated 'de'.
SPELLING = [(r"([cs])ion\b", r"\1ión"), (r"\bLogistico\b", "Logístico"), (r"\bGeografico\b", "Geográfico"), (r"\bPublic([ao])\b", r"Públic\1"), (r"\bBahia\b", "Bahía"), (r"\bHidrografica\b", "Hidrográfica"), (r"\bMalaga\b", "Málaga"), (r"\bEconomic([ao]s?)\b", r"Económic\1"),
            (r"\bTecnologic([ao]s?)\b", r"Tecnológic\1"), (r"\bAutonom([ao])\b", r"Autónom\1"), (r"Base Aérea de Moron\b", "Base Aérea de Morón"), (r"Base Aérea de Matacan\b", "Base Aérea de Matacán"), (r"Base Aérea de Torrejon\b", "Base Aérea de Torrejón"), (r"\bVIentos\b", "Vientos"),
            (r"\bPrepupuestario\b", "Presupuestario"), (r"\bSevicios\b", "Servicios"), (r"\bde De\b", "de"), (r"\bDel\.Gob\. en\b", "Delegación del Gobierno en"), (r"\bBerriozar\b", "de Berriozar"), (r"\bde de\b", "de"),
            (r"^TGSS\s*-\s*Direcci[oó]n [Pp]rovincial de", "Tesorería General de la Seguridad Social en"), (r"^INSS\s*-\s*Direcci[oó]n [Pp]rovincial de", "Instituto Nacional de la Seguridad Social en"),
            (r"^Direcci[oó]n Provincial del INSS de (.*?)(?: \(.*\))?$", r"Instituto Nacional de la Seguridad Social en \1"), (r"^Direcci[oó]n Provincial de la TGSS de (.*?)(?: \(.*\))?$", r"Tesorería General de la Seguridad Social en \1"),
            (r"^Instituto Social de la Marina\s*-\s*Direcci[oó]n Provincial de", "Instituto Social de la Marina en")]
MILITARY = re.compile(r"^(?:SAECO|SAE|SEA \d+|JAE|Jefe de la JAE|Secci[oó]n de Asuntos Econ[oó]micos|Jefatura de (?:la Secci[oó]n de )?Asuntos Econ[oó]micos|Jefatura de la Secci[oó]n Econ[oó]mico[- ]Administrativa\s*\d*)\s*(?:-\s*)?(?:de la |de los |del |de )?", re.I)


def tidy(name: str) -> str:
    """'Hormazas, Las' -> 'Las Hormazas'; collapsed spaces; straight apostrophes; no trailing dot unless it closes an S.A. or S.L.U."""
    name = re.sub(r"\s+", " ", name.replace("''", "'").replace("´", "'").replace("`", "'").replace("’", "'")).strip(" -")
    name = re.sub(r"\b([dl])' (?=[A-ZÀ-Ü])", r"\1'", name)
    name = name if re.search(r"\b[A-Z]\.$", name) else name.strip(" .-")
    m = ARTICLE.match(name)
    name = f"{m.group(2)} {m.group(1)}".replace("L' ", "L'") if m else name
    return re.sub(r"^(?:S\.G\.|Sudirecci[oó]n General) ", "Subdirección General ", re.sub(r"^D\.G\. ", "Dirección General ", name))


def body_name(buyer: str) -> str:
    """The institution inside a contracting body's name: 'Rectorado de la Universidad de Murcia' -> 'Universidad de Murcia'."""
    prev, name = None, re.sub(r"^(Aena|ADIF)\b.*$", r"\1", tidy(buyer), flags=re.I)
    while name != prev:
        prev, inner = name, ORGAN.sub("", TAIL.sub("", name), count=1)
        name = inner if INSTITUTION.search(inner) else TAIL.sub("", name)
    return name[:1].upper() + name[1:]


def generic(node: str, path: list[str]) -> bool:
    """A shelf of the tree, not an institution: 'SOCIEDADES, FUNDACIONES...', a region, a province, 'Presidencia'."""
    if len(path) < 3 or node in SHELVES or node in ("Ayuntamientos", "UNIVERSIDADES", "Sector Público") or (node.isupper() and "," in node):
        return True
    if path[1].startswith("OTRAS") and (len(path) == 3 or node in REGION_GOV or node in REGION_NAMES or node.startswith(("Ministerio", "Consejer", "Conseller"))):
        return True
    return bool(re.match(r"(presidencia|gerencia|direcci[oó]n general|secretar[ií]a general|direcci[oó]n|direcci[oó]n de la agencia)$", node, re.I))


def display(path: list[str], buyer: str, towns: dict[str, str], ine: str | None) -> tuple[str, str | None, str | None]:
    """(name, region, province) of a buyer from its node in the tree."""
    region = province = None
    if "ENTIDADES LOCALES" in path and path.index("ENTIDADES LOCALES") == 1 and len(path) > 2:
        region = REGIONS.get(path[2], path[2])
        province = path[3] if len(path) > 4 and path[3] != "Ayuntamientos" else None
        if "Ayuntamientos" in path[:-1]:
            name = tidy(towns.get(ine or "") or path[path.index("Ayuntamientos") + 1])
            bare = re.match(r"(ayuntamiento|entidad local|e\.?l\.?m|concello|concejo)", name, re.I)
            return (name if bare else f"Ayuntamiento de {name}"), region, province
    if "COMUNIDADES Y CIUDADES AUTÓNOMAS" in path and len(path) > 2:
        region = REGIONS.get(path[2], path[2])
        if len(path) == 3:
            return REGION_GOV.get(path[2], path[2]), region, None
    if len(path) > 3 and path[1].startswith("OTRAS") and REGIONS.get(path[3], path[3]) in REGION_NAMES:
        region = REGIONS.get(path[3], path[3])
    node = path[-1] if path else ""
    while path and generic(path[-1], path) and re.match(r"(presidencia|gerencia|direcci[oó]n)", path[-1], re.I):
        path = path[:-1]
        node = path[-1] if path else ""
    own = body_name(buyer)
    # 'Acuamed' says less than 'Aguas de las Cuencas Mediterráneas, S.M.E., S.A. (ACUAMED)'.
    brief = " " not in node and INSTITUTION.search(own) and not re.match(r"(director|gerencia)", own, re.I)
    return (own if not path or generic(node, path) or brief else tidy(node)), region, province


def in_context(name: str, buyer: str, path: list[str], nif: str, region: str | None) -> str:
    """A name that means something on its own: internal boards say whose they are, military offices drop their acronyms."""
    if nif[0] in "ABFGJVQ" and (BOARD.match(name) or name.startswith("Ministerio")) and not BOARD.match(body_name(buyer)):
        name = body_name(buyer)   # a body with its own legal personality is not the department it hangs from
    name = shout(TAIL.sub("", name))
    ministry = next((node for node in path if node.startswith("Ministerio")), None)
    if ministry == "Ministerio de Defensa" or MILITARY.match(name):
        name = MILITARY.sub("", name)
        name = re.sub(r"(Mando de Personal|Estado Mayor|Inspecci[oó]n General) del Ej[eé]rcito$", r"\1 del Ejército de Tierra", name[:1].upper() + name[1:])
        if not re.search(r"ej[eé]rcito|armada|defensa|\brey\b", name, re.I):
            branch = next((node for node in path if re.match(r"(Ejército|Armada)", node)), ministry or "Ministerio de Defensa")
            name += f" ({re.sub(r' y del Espacio$', '', branch)})"
    elif ministry and name != ministry and re.match(r"(subsecretar|subdirecci|direcci[oó]n|secretar[ií]a|servicio de gesti|delegaci[oó]n|divisi[oó]n|centro penitenc)", name, re.I) and not re.search(r"instituto|agencia|ministerio", name, re.I):
        name += f" ({re.split(r',| y | e ', ministry)[0]})"
    elif region and re.match(r"(consejer[ií]a|conseller[ií]a|direcci[oó]n general|secretar[ií]a)", name, re.I) and region.lower() not in name.lower():
        name += f" ({region})"
    elif re.match(r"\S+ (?:municipal|aut[oó]nom|provincial|comarcal)", name, re.I):   # 'Instituto Municipal de Deportes': every town has one
        at = path.index("Ayuntamientos") + 1 if "Ayuntamientos" in path else 4 if len(path) > 5 and "LOCALES" in path[2] else len(path)
        place = tidy(re.sub(r"^(?:diputaci[oó]n(?: provincial| foral)?|cabildo insular|consell insular|ayuntamiento|ajuntament)(?: de | d')", "", path[at], flags=re.I)) if at < len(path) - 1 else ""
        if place and not all(word in slug(name, 400) for word in slug(place).split("-")):
            name += f" ({place})"
    for wrong, right in SPELLING:
        name = re.sub(wrong, right, name)
    return name[:1].upper() + name[1:]


# A framework agreement by its own title ("Acuerdo Marco para...", "202452A1 Acuerdo marco para...") when the field says "none".
FRAMEWORK = r"^\W*([a-z0-9][a-z0-9/().:-]*[0-9][a-z0-9/().:-]*\s+)?\W*(acuerdo marco|acord marc)([^a-z]|$)"


def build(parquet: Path, db: Path) -> duckdb.DuckDBPyConnection:
    db.parent.mkdir(parents=True, exist_ok=True)
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    con.execute("set preserve_insertion_order=false")
    for fam in ("main", "minor", "aggregated"):
        if not list(parquet.glob(f"{fam}_*_folders.parquet")):
            raise SystemExit(f"contracts_build: no {fam} files in {parquet}")

    # One row per tender: its latest version. A tender re-published under a new id keeps only the newest copy.
    con.execute(f"""
      create table tenders as
      with v as (
        select *, row_number() over (partition by entry_id order by updated::timestamptz desc) rn
        from read_parquet(['{parquet}/main_*_folders.parquet', '{parquet}/aggregated_*_folders.parquet'], union_by_name=true)),
      latest as (select * from v where rn = 1 and status <> 'ANUL')
      select entry_id, updated, family fam, status, folder_id, title, link, buyer, {buyer_nif('buyer_nif')} bnif, buyer_platform_id bpid, buyer_dir3 dir3,
        string_split(buyer_parents, ' > ') parents, contract_type kind, split_part(cpv, ',', 1) cpv, nuts, estimated_eur est, budget_eur budget, procedure proc,
        case when coalesce(system, '0') = '0' and regexp_matches(lower(strip_accents(title)), '{FRAMEWORK}') then '1' else coalesce(system, '0') end sys, urgency, try_cast(cn_date as date) called, try_cast(deadline as date) deadline, try_cast(can_date as date) noticed, n_mods, mods,
        row_number() over (partition by fam, coalesce(buyer_nif, buyer), folder_id, left(title, 200) order by updated::timestamptz desc, entry_id desc) copy
      from latest""")
    con.execute("delete from tenders where copy > 1")
    con.execute("alter table tenders drop column copy")
    con.execute("update tenders set bnif = i.nif from (select bpid, mode(bnif order by bnif) nif from tenders where bnif is not null and bpid is not null group by 1) i where tenders.fam = 'main' and tenders.bnif is null and tenders.bpid = i.bpid")
    con.execute(f"""
      create table lots as
      select a.entry_id, a.result_n, t.fam, t.bnif, t.kind, t.cpv, t.proc, t.sys, t.link, a.lot_id, cast(a.offers as int) offers,
        case when a.n_winners = 1 then trim(a.winner) end winner, case when a.n_winners = 1 then {clean_nif('a.winner_nif')} end wnif, a.n_winners,
        a.amount_eur amt, a.lot_budget_eur budget, coalesce(try_cast(a.award_date as date), t.noticed) awarded, year(coalesce(try_cast(a.award_date as date), t.noticed)) y
      from read_parquet(['{parquet}/main_*_awards.parquet', '{parquet}/aggregated_*_awards.parquet'], union_by_name=true) a
      join tenders t on t.entry_id = a.entry_id and t.updated = a.updated
      where a.result_code in {AWARDED}
      qualify row_number() over (partition by a.entry_id, a.result_n order by a.updated desc) = 1""")
    # The regional platforms do not send the award date: the date of the award notice stands in for it (the State platform
    # publishes the notice the same day or a few days later).
    # An award above its own ceiling by more than half, or above 5,000 million, is a typing error: counted, never added up.
    con.execute("""alter table lots add column money double""")
    con.execute("""update lots set money = amt where amt > 0 and amt < 5e9 and (budget is null or budget <= 0 or amt <= 1.5 * budget)""")
    print(f"contracts_build: awards counted once: {once(con)}")
    print(f"contracts_build: awards the central purchasing office publishes again: {republished(con)}")

    con.execute(f"""
      create table minors as
      with f as (
        select *, row_number() over (partition by entry_id order by updated::timestamptz desc) rn
        from read_parquet('{parquet}/minor_*_folders.parquet', union_by_name=true)),
      a as (
        select *, row_number() over (partition by entry_id, result_n order by updated::timestamptz desc) rn
        from read_parquet('{parquet}/minor_*_awards.parquet', union_by_name=true)),
      j as (
        select f.entry_id, f.title, f.link, f.buyer, {buyer_nif('f.buyer_nif')} bnif, f.buyer_platform_id bpid, f.buyer_dir3 dir3, string_split(f.buyer_parents, ' > ') parents,
          f.contract_type kind, split_part(f.cpv, ',', 1) cpv, trim(a.winner) winner, {clean_nif('a.winner_nif')} wnif, a.amount_eur amt,
          try_cast(a.award_date as date) awarded, try_cast(f.can_date as date) published
        from f join a on a.entry_id = f.entry_id and a.updated = f.updated and a.rn = 1 where f.rn = 1)
      select * from j
      qualify row_number() over (partition by coalesce(bnif, buyer), title, wnif, amt, awarded order by entry_id) = 1""")
    # Old files lack the buyer's tax id: take it from another file of the same profile, or of the same name.
    con.execute("""
      create temp table ids as
      select bpid, mode(bnif order by bnif) nif from (select bpid, bnif from minors where bnif is not null union all select bpid, bnif from tenders where bnif is not null) where bpid is not null group by 1""")
    con.execute("update minors set bnif = ids.nif from ids where minors.bnif is null and minors.bpid = ids.bpid")
    con.execute("""
      create temp table names as
      select buyer, mode(bnif order by bnif) nif from (select buyer, bnif from minors where bnif is not null union all select buyer, bnif from tenders where bnif is not null) group by 1 having count(distinct bnif) = 1""")
    con.execute("update minors set bnif = names.nif from names where minors.bnif is null and minors.buyer = names.buyer")
    con.execute(f"""alter table minors add column lim double""")
    con.execute(f"""update minors set lim = case when kind = '3' then (case when awarded < '{LIMIT_DATE}' then 50000 else 40000 end) else (case when awarded < '{LIMIT_DATE}' then 18000 else 15000 end) end""")
    con.execute("alter table minors add column y int")
    con.execute("update minors set y = year(awarded)")

    print(f"contracts_build: titles with a person's id taken out: {redact(con, 'tenders') + redact(con, 'minors')}")
    buyers(con)
    # A body cannot win its own contract: when the winner carries the tax number of the buyer, the number is a typing error.
    own = [con.execute(f"update {t} set wnif = null where wnif = bnif").fetchone()[0] for t in ("lots", "minors")]
    print(f"contracts_build: winners with the buyer's own tax number, left without it: {own[0]} awards, {own[1]} minor contracts")
    suppliers(con)
    checks(con)
    return con


REAL_ID = "regexp_matches(coalesce(wnif, ''), '^([A-HJNP-SUVW][0-9]{7}[0-9A-J]|[0-9XYZKLM][0-9]{7}[A-Z])$')"


def once(con: duckdb.DuckDBPyConnection) -> dict:
    """One row per lot when the platform repeats its award.

    When a joint venture wins, many bodies publish the award twice: at the award with a provisional registry number, and at the
    signature with the tax id of the venture. Other lots carry the full ceiling once per winner. In both cases adding the rows up
    would exceed the budget of the lot, so the lot stays as one award: with its winner when there is only one behind the rows, and
    shared, credited to nobody, when there are several. Framework set-ups are left alone: their amounts are never added up."""
    con.execute(f"""
      create temp table again as
      select entry_id, coalesce(lot_id, '') lot, count(*) n, count(distinct amt) amounts, sum(money) total, max(money) top, max(budget) ceiling, max(offers) offers,
        count(distinct wnif) filter(where {REAL_ID}) ids, count(distinct wnif) filter(where {REAL_ID} and wnif like 'U%') ventures, count(*) filter(where not {REAL_ID}) loose
      from lots where sys not in ('1', '2') group by 1, 2
      having count(*) > 1 and sum(money) > 0
         and (sum(money) > 1.01 * max(budget) or (count(distinct amt) = 1 and (coalesce(max(budget), 0) <= 0 or (count(*) = 2 and ids = 1 and loose = 1))))""")
    con.execute(f"""
      create temp table kept as
      select l.* replace (coalesce(a.offers, l.offers) as offers,
          case when a.ids > 1 and not (a.ventures = 1 and a.amounts = 1) then null else l.winner end as winner,
          case when a.ids > 1 and not (a.ventures = 1 and a.amounts = 1) then null else l.wnif end as wnif,
          case when a.ids > 1 and not (a.ventures = 1 and a.amounts = 1) then a.n else 1 end as n_winners,
          case when a.ids > 1 and not (a.ventures = 1 and a.amounts = 1) then a.top else coalesce(l.money, a.top) end as money)
      from lots l join again a on a.entry_id = l.entry_id and a.lot = coalesce(l.lot_id, '') where l.sys not in ('1', '2')
      qualify row_number() over (partition by l.entry_id, a.lot order by coalesce(l.wnif, '') like 'U%' and {REAL_ID.replace('wnif', 'l.wnif')} desc, {REAL_ID.replace('wnif', 'l.wnif')} desc, l.awarded desc nulls last, l.result_n desc) = 1""")
    # What came off, by year of award, and the year as the platform publishes it (repeats and typing errors in, by date of the
    # award notice), which is how the official supervisor counts.
    con.execute("""
      create table once as
      select k.y, count(*) lots, sum(a.n)::bigint rows_before, sum(a.total::decimal(18, 2))::double eur_before, sum(k.money::decimal(18, 2))::double eur_after
      from kept k join again a on a.entry_id = k.entry_id and a.lot = coalesce(k.lot_id, '') group by 1 order by 1""")
    con.execute("""
      create table as_published as
      select year(coalesce(t.noticed, l.awarded)) y, count(*) lots, sum(l.amt::decimal(18, 2)) filter(where l.amt < 5e9)::double eur
      from lots l join tenders t using (entry_id) where l.sys not in ('1', '2') group by 1 order by 1""")
    con.execute("delete from lots using again a where lots.entry_id = a.entry_id and coalesce(lots.lot_id, '') = a.lot and lots.sys not in ('1', '2')")
    con.execute("insert into lots select * from kept")
    r = con.execute("select sum(lots), sum(rows_before), sum(eur_before), sum(eur_after) from once").fetchone()
    return {"lots": int(r[0] or 0), "rows": int(r[1] or 0), "eur_before": round(r[2] or 0), "eur_after": round(r[3] or 0)}


def republished(con: duckdb.DuckDBPyConnection) -> dict:
    """Leave out what the State's central purchasing office publishes again.

    Under its own name it puts on the platform the contracts other bodies sign under its framework agreements, and many of those
    bodies publish them too: same company, same day, same amount to the cent. The body that signs keeps the contract; what only
    the central office publishes stays under its name."""
    paid = "sys not in ('1', '2') and wnif is not null and money > 0"
    again = f"bnif = '{CENTRAL}' and {paid} and (wnif, awarded, money) in (select (wnif, awarded, money) from lots where bnif <> '{CENTRAL}' and {paid})"
    con.execute(f"create table republished as select y, count(*) lots, sum(money::decimal(18, 2))::double eur from lots where {again} group by 1 order by 1")
    con.execute(f"delete from lots where {again}")
    n, eur = con.execute("select coalesce(sum(lots), 0), coalesce(sum(eur), 0) from republished").fetchone()
    return {"lots": int(n), "eur": round(eur)}


HOSTS = {"contractaciopublica.cat": ("cat", "Cataluña"), "www.contratacion.euskadi.eus": ("eus", "País Vasco"), "www.juntadeandalucia.es": ("and", "Andalucía"),
         "contratos-publicos.comunidad.madrid": ("mad", "Comunidad de Madrid"), "www.contratosdegalicia.gal": ("gal", "Galicia"), "hacienda.navarra.es": ("nav", "Navarra"), "www.larioja.org": ("rio", "La Rioja")}
LOCAL = re.compile(r"ayuntamiento|ajuntament|concello|concejo|diputaci|mancomunidad|mancomunitat|consell comarcal|consorci|consorcio|udal|foral|bilbao|lantik|izfe|gipuzkoa|comarca|municipal|donostia|barakaldo|gasteiz|pamplona|montejurra|bizkaia|kiroldegia|cuadrilla|junta general", re.I)


def shout(name: str) -> str:
    """'AYUNTAMIENTO DE ESTELLA-LIZARRA' -> 'Ayuntamiento de Estella-Lizarra'."""
    if not name.isupper() or len(name.split()) == 1 or (len(name.split()) < 4 and " DE " not in name and not INSTITUTION.search(name)):   # an acronym
        return name
    out = re.sub(r"[^\W\d_]+", lambda m: m.group(0).lower() if m.start() and m.group(0) in ("DE", "DEL", "LA", "LAS", "LOS", "EL", "Y") else m.group(0).capitalize(), name)
    return re.sub(r"\bS\.a\.", "S.A.", re.sub(r"\b(Sa|Sl|Sau|Slu|Epel)\b", lambda m: m.group(0).upper(), out))


def regional(host: str, buyer: str, parents: list[str]) -> tuple[str, str]:
    """(institution, level) of a buyer on a regional platform, which gives names and a tree but no tax id.

    The departments of a regional government are one buyer, as they are in the State platform, where they share a tax id;
    the hospitals of a health service are the health service."""
    tree, name = [p for p in parents or [] if p], tidy(re.sub(r"\s*\(en transición\)", "", buyer, flags=re.I))
    root, level = tree[0] if tree else "", "Autonómica"
    if host == "cat":
        level = "Local" if root.startswith("Entitats") else "Universidades" if root.startswith("Universitats") else "Autonómica"
        if name.startswith("ICS - ") or "ICS - Gerència de compres" in tree:
            name = "Institut Català de la Salut (ICS)"
        elif re.match(r"Departament d", name) and level == "Autonómica":
            name = "Generalitat de Catalunya"
    elif host == "eus":
        name = tidy(root or name)
        name = {"OSAKIDETZA - Servicio Vasco de Salud": "Osakidetza - Servicio Vasco de Salud", "UPV/EHU - Universidad del País Vasco": "Universidad del País Vasco (UPV/EHU)", "LANBIDE, Servicio Vasco de Empleo": "Lanbide - Servicio Vasco de Empleo"}.get(name, name)
        level = "Universidades" if re.search(r"universidad|UPV", name) else "Local" if LOCAL.search(name) else "Autonómica"
    elif host == "and":
        if re.match(r"(consejer[ií]a|delegaci[oó]n|secretar[ií]a|direcci[oó]n (general|provincial)|viceconsejer)", name, re.I):
            name = "Junta de Andalucía"
    elif host == "mad":
        if "Servicio Madrileño de Salud" in [name, *tree]:
            name = "Servicio Madrileño de Salud (SERMAS)"
        elif name.startswith("Consejería"):
            name = "Comunidad de Madrid"
        name = re.sub(r"^organismo aut[oó]nomo (?:mercantil )?", "", name, flags=re.I)
    elif host == "gal":
        level = "Local" if re.match(r"concello|deputaci|mancomunidade|consorcio (?!galego)", name, re.I) else "Universidades" if name.startswith("Universidade") else "Autonómica"
        if "SERGAS" in name:
            name = "Servizo Galego de Saúde (SERGAS)"
        elif re.match(r"(conseller[ií]a|secretar[ií]a xeral|vicepresidencia|presidencia)", name, re.I):
            name = "Xunta de Galicia"
    elif host == "nav":
        name = tidy(root or name)
        level = "Universidades" if name.lower().startswith("universidad") else "Local" if LOCAL.search(name) else "Autonómica"
        if re.match(r"departamento|desarrollo rural|gobierno de navarra|presidencia", name, re.I):
            name, level = "Gobierno de Navarra", "Autonómica"
    elif host == "rio":
        level = "Universidades" if name.startswith("Universidad") else "Autonómica"
        if re.search(r"consejer[ií]a|direcci[oó]n general|gobierno de la rioja", name, re.I):
            name = "Gobierno de La Rioja"
    name = shout(name)
    return name[:1].upper() + name[1:], level


def town_code(name: str, region: str, towns: dict[tuple[str, str], str]) -> str | None:
    """INE code of a town hall written in any of the ways the regional platforms write it."""
    m = re.match(r"(?:ayuntamiento|ajuntament|concello|concejo)\s+(.+?)(?:\s+-\s+junta.*|/\S+ udala)?$", name, re.I)
    if not m:
        return None
    rest, forms = m.group(1), []
    for prefix, article in ((r"de l['’]\s*", ("l'", "")), (r"dels ", ("els ", "")), (r"del ", ("el ", "")), (r"de la ", ("la ", "")), (r"de les ", ("les ", "")), (r"de ", ("",)), (r"d['’]\s*", ("",)), ("", ("",))):
        if re.match(prefix, rest, re.I):
            forms += [a + re.sub(f"^{prefix}", "", rest, flags=re.I) for a in article]
    for form in [*forms, *(re.sub(r"^(?:valle|anteiglesia|cendea|villa) de(?: la)? ", "", f, flags=re.I) for f in forms)]:
        for part in (form, *re.split(r"\s*/\s*", form)):
            if (region, slug(part)) in towns:
                return towns[region, slug(part)]
    return None


def town_index() -> dict[tuple[str, str], str]:
    """(region, slug of any official form of the name) -> INE code."""
    out: dict[tuple[str, str], str] = {}
    for r in csv.DictReader(MUNICIPIOS.read_text(encoding="utf-8").splitlines()):
        forms = {r["municipio"], tidy(r["municipio"]), *map(tidy, re.split(r"\s*/\s*|\s+-\s+", r["municipio"]))}
        for form in forms:
            out.setdefault((r["comunidad"], slug(form)), r["ine"])
    return out


def regional_buyers(con: duckdb.DuckDBPyConnection, rows: list[tuple], slugs: set[str], kept: dict[str, str]) -> None:
    """Gives the buyers of the regional platforms an identity: the tax id of the same institution if the State platform has
    it, or a key of our own ('cat:ajuntament-de-reus'), never shown as a tax id."""
    by_ine, by_name = {r[6]: r[0] for r in rows if r[6] and r[8]}, {slug(r[1]): r[0] for r in rows}
    towns, seen, pairs = town_index(), {}, []
    found = con.execute("select distinct split_part(link, '/', 3), buyer, array_to_string(parents, ' > ') from tenders where fam = 'aggregated' and bnif is null and buyer is not null order by all").fetchall()
    for host, buyer, parents in found:
        if host not in HOSTS:
            continue
        code, region = HOSTS[host]
        name, level = regional(code, buyer, (parents or "").split(" > "))
        ine = town_code(name, region, towns)
        key = by_ine.get(ine) or by_name.get(slug(name)) or f"{code}:{slug(name)}"
        pairs.append((host, buyer, parents or "", key))
        if key.startswith(f"{code}:") and key not in seen:
            base = slug(name)
            seen[key] = (key, name, buyer, level, region, None, ine, kept.get(key) or (base if base not in slugs else f"{base}-{code}"), bool(ine))
            slugs.add(seen[key][7])
    con.register("found_df", pa.table({"host": [p[0] for p in pairs], "buyer": [p[1] for p in pairs], "parents": [p[2] for p in pairs], "bkey": [p[3] for p in pairs]}))
    con.execute("""create temp table found as select * from found_df""")
    con.execute("""update tenders set bnif = f.bkey from found f where tenders.fam = 'aggregated' and tenders.bnif is null and f.host = split_part(tenders.link, '/', 3) and f.buyer = tenders.buyer and f.parents = coalesce(array_to_string(tenders.parents, ' > '), '')""")
    con.execute("update lots set bnif = t.bnif from tenders t where lots.entry_id = t.entry_id and lots.bnif is null")
    rows.extend(seen.values())


def buyers(con: duckdb.DuckDBPyConnection) -> None:
    tree: dict[str, list[tuple[list[str], int, str]]] = {}
    label: dict[str, str] = {}
    dir3: dict[str, str] = {}
    for nif, parents, n, last in con.execute("""select bnif, parents, count(*), max(day) from (select bnif, parents, left(updated, 10) as day from tenders union all select bnif, parents, cast(published as varchar) from minors)
                                          where bnif is not null and parents is not null group by all""").fetchall():
        tree.setdefault(nif, []).append((list(reversed(parents)), n, last or ""))
    for paths in tree.values():
        paths.sort()
    for nif, buyer, code in con.execute("select bnif, mode(buyer order by length(buyer) desc, buyer), mode(dir3 order by dir3) from (select bnif, buyer, dir3 from tenders union all select bnif, buyer, dir3 from minors) where bnif is not null group by 1").fetchall():
        label[nif], dir3[nif] = buyer, code or ""
    towns = {r["ine"]: r["municipio"] for r in csv.DictReader(MUNICIPIOS.read_text(encoding="utf-8").splitlines())}
    size = dict(con.execute("select bnif, count(*) from (select bnif from tenders union all select bnif from minors) where bnif is not null group by 1").fetchall())
    kept = addresses("organismo")
    rows, names, slugs = [], set(), set(kept.values())
    for nif in sorted(label, key=lambda k: (not re.fullmatch(r"P\d{5}00[A-J]", k), -size[k], k)):
        buyer, path = label[nif], entity(tree.get(nif, []))
        # The State directory code carries the INE code; the tax id nearly always does, so it counts only if the name agrees.
        m = re.fullmatch(r"L01(\d{5})\d", dir3[nif])
        ine = m.group(1) if m and m.group(1) in towns else None
        m = re.fullmatch(r"P(\d{5})00[A-J]", nif)
        if not ine and m and m.group(1) in towns and slug(tidy(towns[m.group(1)])) in slug(buyer):
            ine = m.group(1)
        if ine and "Ayuntamientos" not in path:
            path = path[:3] + [path[3] if len(path) > 3 else "", "Ayuntamientos", towns[ine]] if len(path) > 2 else path
        name, region, province = display(path, buyer, towns, ine)
        level, named = level_of(path, name)
        region = region or named
        # A town hall's sports board or municipal company hangs from the same node but is not the town hall.
        if ine and not re.fullmatch(r"P\d{5}00[A-J]", nif):
            name = body_name(buyer) if slug(body_name(buyer)) != slug(towns[ine]) else tidy(buyer)
        # Two institutions cannot share a name: the one with more files keeps it, the rest go by their own board.
        options = [name, body_name(buyer), tidy(buyer)] if ine else [*(in_context(n, buyer, path, nif, region) for n in (name, body_name(buyer))), tidy(buyer)]
        options = [KNOWN.get(nif, RENAME.get(n, n)) for n in map(shout, options)]
        name = next((n for n in options if n not in names), f"{options[0]} ({nif})")
        names.add(name)
        base = slug(name) or nif.lower()
        key = kept.get(nif) or (base if base not in slugs else f"{base}-{nif.lower()}")
        slugs.add(key)
        rows.append((nif, name, buyer, level, region, province, ine, key, bool(ine and re.fullmatch(r"P\d{5}00[A-J]", nif))))
    regional_buyers(con, rows, slugs, kept)
    con.execute("create table buyers (nif varchar, name varchar, body varchar, level varchar, region varchar, province varchar, ine varchar, slug varchar, town boolean)")
    con.executemany("insert into buyers values (?,?,?,?,?,?,?,?,?)", rows)


def valid_nif(nif: str) -> bool:
    """Checks the control character: buyers type A00000000 and the like for foreign companies."""
    if not re.fullmatch(NIF, nif) or nif[1:8] == "0000000":
        return False
    digits = [int(c) for c in nif[1:8]]
    total = sum(digits[1::2]) + sum(sum(divmod(2 * d, 10)) for d in digits[::2])
    control = (10 - total % 10) % 10
    return nif[8] in (str(control), "JABCDEFGHI"[control])


def suppliers(con: duckdb.DuckDBPyConnection) -> None:
    """Legal persons only, with a valid tax id. The name is the spelling used most often with it, the fullest one if
    several are used the same, never an email address."""
    found = con.execute("""select wnif, coalesce(mode(winner order by regexp_matches(winner, '(?i)^\\s*u\\.?t\\.?e\\b') = (wnif like 'U%') desc, length(winner) <= 60 desc, length(winner) desc, winner) filter (where not regexp_matches(winner, '@[A-Za-z0-9-]+[.]')), 'Empresa ' || wnif), count(*) from (select wnif, winner from lots union all select wnif, winner from minors)
                           where wnif is not null and winner is not null group by 1""").fetchall()
    rows = [r for r in found if valid_nif(r[0])]
    con.execute("create table suppliers (nif varchar, name varchar, n bigint)")
    con.register("rows_df", pa.table({"nif": [r[0] for r in rows], "name": [r[1] for r in rows], "n": [r[2] for r in rows]}))
    con.execute("insert into suppliers select * from rows_df")


def checks(con: duckdb.DuckDBPyConnection) -> None:
    comp = f"proc in {COMPETITIVE} and sys = '0' and offers >= 1"
    con.execute(f"""create view open_lots as select *, (offers = 1)::int single,
        case when money < 15000 then 'a' when money < 60000 then 'b' when money < 140000 then 'c' when money < 1000000 then 'd' when money is null then 'x' else 'e' end size
      from lots where {comp}""")
    # What share of lots with one bidder would be expected of a buyer, or a supplier, that buys the same things in the same
    # sizes: the national share of each cell (kind x CPV division x size), or of the kind when the cell has under 30 lots.
    con.execute("""
      create table cells as
      with a as (select kind, left(cpv, 2) div, size, count(*) n, avg(single) p from open_lots where y between 2024 and 2026 group by all),
           b as (select kind, avg(single) p from open_lots where y between 2024 and 2026 group by 1)
      select a.kind, a.div, a.size, a.n, case when a.n >= 30 then a.p else b.p end p from a join b using (kind)""")
    con.execute("""create view scored as select o.*, c.p expected from open_lots o join cells c on c.kind = o.kind and c.div = left(o.cpv, 2) and c.size = o.size where o.y between 2024 and 2026""")


TABLES = ("tenders", "lots", "minors", "buyers", "suppliers", "cells", "once", "republished", "as_published")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parquet", type=Path, default=PARQUET)
    ap.add_argument("--db", type=Path, default=DB)
    a = ap.parse_args()
    con = build(a.parquet, a.db)
    for t in TABLES:
        print(f"contracts_build: {t}: {con.execute(f'select count(*) from {t}').fetchone()[0]:,}")


if __name__ == "__main__":
    main()
