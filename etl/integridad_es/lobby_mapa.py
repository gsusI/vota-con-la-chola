"""Where lobbying can be seen in Spain: one row per administration, plus the numbers of the ones that publish something.

`ADMIN` was filled in by hand on CHECKED, reading each law in the BOE (consolidated text) and opening each portal. A
value «no» means that a search of the consolidated text of the law found nothing, not that nothing exists: the page
says so. How the laws were found: the BOE search of consolidated legislation for «registro de grupos de interés»
returns 13 rules, and Madrid calls its own «Registro de Transparencia». The BOE also publishes a «Código de Lobbies»
with every state and regional law on the subject: `official_index` stops the build if its list of regions is not ours.

The numbers come from the raw files of lobby_fetch.py. They do not count the same thing (see UNITS), so the page never
adds them up.
"""
from __future__ import annotations

import csv
import html
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from etl.integridad_es.lobby_alias import tight
from etl.integridad_es.lobby_europa import tidy

RAW = Path("etl/data/raw/integridad/lobby")
CHECKED = "2026-12-23"
BOE = "https://www.boe.es/buscar/act.php?id="
ORDINANCE = "https://www.bocm.es/boletin/CM_Orden_BOCM/2016/08/17/BOCM-20160817-30.PDF"

# id, name, population key; register: si | ley (in the law, not running) | no; law of the register; portal of the
# register; agenda required by law; law; agenda: datos | web | parcial | vieja | no; agenda link; groups named as open
# data: si | no; note.
ADMIN: list[dict] = [
    {"id": "estado", "n": "Estado (Gobierno central)", "reg": "no", "reg_t": "Rechazado por el Congreso el 16-9-2026", "reg_ley": ("Resolución de 16-9-2026", "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-19419"), "reg_web": "",
     "ag_ley": None, "ag": "web", "ag_web": "https://www.lamoncloa.gob.es/gobierno/agenda/Paginas/agenda.aspx", "grupos": "no",
     "nota": "La Moncloa publica cada día los actos de los ministros, sin un campo que diga con qué grupo se reúnen. La Comisión Nacional de los Mercados y la Competencia tiene un registro propio y voluntario."},
    {"id": "cataluna", "n": "Cataluña", "geo": "ES51", "reg": "si", "reg_t": "En marcha desde noviembre de 2015", "reg_ley": ("Ley 19/2014, arts. 45 a 53", BOE + "BOE-A-2015-470"), "reg_web": "https://analisi.transparenciacatalunya.cat/d/gwpn-de62",
     "ag_ley": ("Ley 19/2014, art. 55.1.c", BOE + "BOE-A-2015-470"), "ag": "datos", "ag_web": "https://analisi.transparenciacatalunya.cat/d/hd8k-y28e", "grupos": "si", "nota": "Publica cada reunión con el cargo, el grupo, el asunto y si estaba inscrito."},
    {"id": "valenciana", "n": "Comunitat Valenciana", "geo": "ES52", "reg": "si", "reg_t": "En marcha desde febrero de 2022", "reg_ley": ("Ley 25/2018, arts. 5 y 6", BOE + "BOE-A-2019-967"), "reg_web": "https://gvaoberta.gva.es/es/grups-interes",
     "ag_ley": ("Ley 1/2022, art. 15.6", BOE + "BOE-A-2022-8187"), "ag": "datos", "ag_web": "https://gvaoberta.gva.es/es/activitats-d-influencia", "grupos": "si", "nota": "Publica las actividades de influencia con el grupo, su NIF y los altos cargos que asistieron, sin el asunto."},
    {"id": "madrid", "n": "Comunidad de Madrid", "geo": "ES30", "reg": "si", "reg_t": "En marcha desde septiembre de 2020", "reg_ley": ("Ley 10/2019, arts. 65 a 70", BOE + "BOE-A-2019-10102"), "reg_web": "https://www.comunidad.madrid/transparencia/inscritos-registro-transparencia",
     "ag_ley": ("Ley 10/2019, art. 10", BOE + "BOE-A-2019-10102"), "ag": "web", "ag_web": "https://www.comunidad.madrid/transparencia/eventos-calendario", "grupos": "no", "nota": "El registro se puede descargar; la agenda no tiene un campo que identifique al grupo."},
    {"id": "clm", "n": "Castilla-La Mancha", "geo": "ES42", "reg": "si", "reg_t": "En marcha (Decreto 8/2018)", "reg_ley": ("Ley 4/2016, arts. 43 a 46", BOE + "BOE-A-2017-1373"), "reg_web": "https://transparencia.castillalamancha.es/grupos-de-interes/consulta",
     "ag_ley": ("Ley 4/2016, art. 9.3", BOE + "BOE-A-2017-1373"), "ag": "web", "ag_web": "https://transparencia.castillalamancha.es/agenda/all", "grupos": "no", "nota": "Un informe anual en PDF cuenta las reuniones con grupos por cargo, sin decir con cuáles."},
    {"id": "navarra", "n": "Navarra", "geo": "ES22", "reg": "ley", "reg_t": "Falta el decreto desde 2018", "reg_ley": ("Ley Foral 5/2018, art. 47", BOE + "BOE-A-2018-7642"), "reg_web": "",
     "ag_ley": ("Ley Foral 5/2018, art. 20", BOE + "BOE-A-2018-7642"), "ag": "web", "ag_web": "https://www.navarra.es/es/agenda-informativa", "grupos": "no", "nota": "El Gobierno navarro consultó sobre el decreto a finales de 2021; no hemos encontrado que se aprobara."},
    {"id": "asturias", "n": "Asturias", "geo": "ES12", "reg": "ley", "reg_t": "Sin registro consultable", "reg_ley": ("Ley 8/2018, arts. 51 a 57", BOE + "BOE-A-2018-14293"), "reg_web": "",
     "ag_ley": ("Ley 8/2018, art. 6", BOE + "BOE-A-2018-14293"), "ag": "web", "ag_web": "https://transparencia.asturias.es/gobierno/altos-cargos/agendas", "grupos": "no", "nota": "La ley lo crea, pero el mapa del portal de transparencia no enlaza ningún registro."},
    {"id": "aragon", "n": "Aragón", "geo": "ES24", "reg": "ley", "reg_t": "Falta el reglamento desde 2017", "reg_ley": ("Ley 5/2017, arts. 35 a 39", BOE + "BOE-A-2017-10292"), "reg_web": "",
     "ag_ley": ("Ley 8/2015, art. 13.5", BOE + "BOE-A-2015-5332"), "ag": "web", "ag_web": "https://www.aragon.es/transparencia/gobierno/personal-directivo/agenda-institucional", "grupos": "no", "nota": "La propia ley deja el registro sin vigor hasta que se apruebe el reglamento, que no hemos encontrado."},
    {"id": "euskadi", "n": "País Vasco", "geo": "ES21", "reg": "ley", "reg_t": "Ley de mayo de 2026, falta el decreto", "reg_ley": ("Ley 3/2026, arts. 64 a 73", BOE + "BOE-A-2026-11851"), "reg_web": "",
     "ag_ley": ("Ley 3/2026, art. 20.2", BOE + "BOE-A-2026-11851"), "ag": "datos", "ag_web": "https://www.irekia.euskadi.eus/es/events", "grupos": "no", "nota": "La ley daba seis meses para el decreto del registro; no lo hemos encontrado. La Diputación de Gipuzkoa creó el suyo en 2022."},
    {"id": "andalucia", "n": "Andalucía", "geo": "ES61", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": ("Ley 1/2014, art. 10.1.m", BOE + "BOE-A-2014-7534"), "ag": "datos", "ag_web": "https://www.juntadeandalucia.es/organismos/sobre-junta/altos-cargos/agenda.html", "grupos": "no", "nota": "La agenda se puede descargar, pero solo la más reciente y sin un campo para el grupo."},
    {"id": "galicia", "n": "Galicia", "geo": "ES11", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": ("Ley 1/2016, art. 7", BOE + "BOE-A-2016-3190"), "ag": "web", "ag_web": "https://transparencia.xunta.gal/es/tema/transparencia-institucional/goberno-e-altos-cargos/axenda-altos-cargos", "grupos": "no", "nota": "Un PDF por día."},
    {"id": "murcia", "n": "Región de Murcia", "geo": "ES62", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": ("Ley 12/2014, art. 14.1", BOE + "BOE-A-2015-184"), "ag": "web", "ag_web": "https://transparencia.carm.es/web/transparencia/agenda-de-trabajo-consejo-gobierno", "grupos": "no", "nota": "Se consulta con un buscador, sin descarga."},
    {"id": "cantabria", "n": "Cantabria", "geo": "ES13", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": ("Ley 1/2018, art. 25.3.c", BOE + "BOE-A-2018-5393"), "ag": "vieja", "ag_web": "https://transparencia.cantabria.es/agenda-altos-cargos", "grupos": "no", "nota": "La fecha más reciente de la página es de septiembre de 2021."},
    {"id": "cyl", "n": "Castilla y León", "geo": "ES41", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "web", "ag_web": "https://comunicacion.jcyl.es/web/es/agenda-gobierno/agenda.html", "grupos": "no", "nota": "Agenda de prensa."},
    {"id": "canarias", "n": "Canarias", "geo": "ES70", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "web", "ag_web": "https://www.gobiernodecanarias.org/organigrama/agenda/?ou=42091", "grupos": "no", "nota": "La publica sin que su ley de transparencia lo pida."},
    {"id": "baleares", "n": "Illes Balears", "geo": "ES53", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "web", "ag_web": "https://www.caib.es/sites/transparencia/es/agendas/", "grupos": "no", "nota": "Una página por consejería."},
    {"id": "rioja", "n": "La Rioja", "geo": "ES23", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "web", "ag_web": "https://actualidad.larioja.org/agenda", "grupos": "no", "nota": "Agenda de prensa."},
    {"id": "extremadura", "n": "Extremadura", "geo": "ES43", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "web", "ag_web": "https://www.juntaex.es/actualidad/agenda", "grupos": "no", "nota": "Agenda de prensa."},
    {"id": "ceuta", "n": "Ceuta", "geo": "ES63", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "parcial", "ag_web": "https://www.ceuta.es/ceuta/institucional/agenda-presidente", "grupos": "no", "nota": "Hay una página para la agenda de la presidencia; no hemos encontrado la de los consejeros."},
    {"id": "melilla", "n": "Melilla", "geo": "ES64", "reg": "no", "reg_t": "No encontrado", "reg_ley": None, "reg_web": "",
     "ag_ley": None, "ag": "no", "ag_web": "https://sede.melilla.es/melillaPortal/transparencia/se_distribuidor1.jsp?seccion=se_seccion_menus.jsp&codMenu=44", "grupos": "no", "nota": "El portal de transparencia no enlaza ninguna agenda."},
]
OTHERS: list[dict] = [
    {"id": "cortes", "n": "Congreso y Senado", "reg": "no", "reg_t": "La reforma para crearlo caducó al disolverse las Cortes", "reg_ley": ("Real Decreto 806/2026, de disolución", "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-20742"), "reg_web": "",
     "ag_ley": ("Código de conducta de 2020, art. 6", "https://www.senado.es/web/composicionorganizacion/senadores/codigodeConducta/index.html"), "ag": "web", "ag_web": "https://www.senado.es/web/composicionorganizacion/senadores/composicionsenado/consultaordenalfabetico/index.html", "grupos": "no",
     "nota": "Su código de conducta les pide publicar las reuniones con grupos de interés. Según el BOE, que cita el informe de 2025 de las propias Cortes, lo hace una minoría."},
    {"id": "madrid-ciudad", "n": "Ayuntamiento de Madrid", "reg": "si", "reg_t": "En marcha desde enero de 2018", "reg_ley": ("Ordenanza de Transparencia de 2016, cap. VI", ORDINANCE), "reg_web": "https://tomadedecisiones.madrid.es/registration_lobbies/index",
     "ag_ley": ("Ordenanza de Transparencia de 2016, art. 9", ORDINANCE), "ag": "datos", "ag_web": "https://datos.madrid.es/dataset/300112-0-agendas-institucionales", "grupos": "si",
     "nota": "La agenda marca los actos con actividad de lobby y nombra al grupo."},
    {"id": "barcelona-ciudad", "n": "Ayuntamiento de Barcelona", "reg": "si", "reg_t": "Vale el registro de Cataluña", "reg_ley": ("Ley 19/2014, arts. 45 a 53", BOE + "BOE-A-2015-470"), "reg_web": "https://analisi.transparenciacatalunya.cat/d/gwpn-de62",
     "ag_ley": ("Ley 19/2014, art. 55.1.c", BOE + "BOE-A-2015-470"), "ag": "datos", "ag_web": "https://opendata-ajuntament.barcelona.cat/data/es/dataset/agendes-publiques-regidors", "grupos": "no", "nota": "Publica las agendas de los concejales sin una columna para el grupo."},
]
WORDS = {"reg": {"si": "Sí", "ley": "En la ley, sin funcionar", "no": "No"}, "ag": {"datos": "Sí, descargable", "web": "Solo en la web", "parcial": "Solo la presidencia", "vieja": "Sin actualizar", "no": "No encontrada"}}

UNITS = {
    "cataluna": "reuniones distintas con al menos un grupo, en las agendas de altos cargos y directivos",
    "valenciana": "actividades de influencia (casi todas reuniones) de altos cargos",
    "clm": "reuniones de altos cargos con asociaciones y grupos, según el informe anual en PDF; sin nombres",
    "madrid-ciudad": "actos de la agenda marcados como «actividad de lobby»"}


def column(name: str) -> str:
    """'Coalición Canaria' -> 'coalicion_canaria'."""
    return re.sub(r"\W+", "_", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())


# Names that the Valencian and Madrid files give all in capitals and `tidy` cannot restore on its own.
READABLE = {"FUNDACIÓ CULTURAL CdM": "Fundació Cultural CdM", "ASTRAZENECA FARMACEUTICA SPAIN": "AstraZeneca Farmacéutica Spain", "NTTDATA SPAIN S.L.U.": "NTT Data Spain", "CONFEDERACION EMPRESARIAL DE LA COMUNITAT VALENCIANA": "Confederación Empresarial de la Comunitat Valenciana",
            "ASOCIACIÓN EMPRESARIAL DE HOSTELERÍA DE LA COMUNIDAD DE MADRID LA VIÑA": "Asociación Empresarial de Hostelería de la Comunidad de Madrid La Viña"}


def rows(name: str) -> list[dict]:
    with (RAW / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def regions() -> dict[str, int]:
    d = json.loads((RAW / "eurostat_regiones.json").read_text(encoding="utf-8"))
    ix = d["dimension"]["geo"]["category"]["index"]
    return {g: d["value"][str(i)] for g, i in ix.items() if g.startswith("ES") and str(i) in d["value"]}


def clm_meetings() -> dict[str, int]:
    """Castilla-La Mancha gives its yearly total in a sentence of a PDF: «...grupos de interés fue de 794, ...»."""
    import pypdf
    out = {}
    for f in sorted(RAW.glob("clm_informe_*.pdf")):
        text = re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in pypdf.PdfReader(f).pages))
        m = re.search(r"grupos? de inter[eé]s fue de ([\d.]+)", text)
        if not m:
            raise SystemExit(f"{f.name}: the sentence with the total changed")
        out[f.stem[-4:]] = int(m[1].replace(".", ""))
    return out


def text_of(name: str) -> str:
    t = (RAW / name).read_text(encoding="utf-8", errors="replace")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", t))))


def official_index() -> str:
    """Regions with a law on lobbies according to the BOE's own collection, against ADMIN. Returns its edition date."""
    import pypdf
    pages = [p.extract_text() or "" for p in pypdf.PdfReader(RAW / "boe_codigo_lobbies.pdf").pages[:30]]
    text = "\n".join(pages)
    listed = set(re.findall(r"^([A-ZÁÉÍÓÚÑ ]{5,30})\s*$", text[text.index("B) NORMATIVA DE LAS COMUNIDADES"):text.index("ÍNDICE SISTEMÁTICO")], re.M)) - {"CÓDIGO DE LOBBIES", "SUMARIO"}
    names = {"CATALUÑA": "cataluna", "COMUNIDAD VALENCIANA": "valenciana", "COMUNIDAD DE MADRID": "madrid", "CASTILLA LA MANCHA": "clm", "NAVARRA": "navarra", "ASTURIAS": "asturias", "ARAGÓN": "aragon", "PAÍS VASCO": "euskadi"}
    if {names.get(n.strip(), n) for n in listed} != {a["id"] for a in ADMIN if a["reg"] != "no"}:
        raise SystemExit(f"the BOE collection lists other regions: {sorted(listed)}")
    flat = re.sub(r"\s+", " ", text)
    if "son minoría los parlamentarios que publicaban otras reuniones" not in flat or "en 2024 había 15 estados miembros de la UE que contaban con un registro público de lobistas" not in flat:
        raise SystemExit("the BOE note no longer says what the page quotes")
    if "incluyendo en todo caso las reuniones mantenidas con los representantes de cualquier entidad que tenga la condición de grupo de interés" not in text_of("senado_codigo_conducta.html"):
        raise SystemExit("the code of conduct of the Cortes changed")
    if "Quedan disueltos el Congreso de los Diputados y el Senado" not in text_of("boe_disolucion_cortes.xml"):
        raise SystemExit("boe_disolucion_cortes.xml: unexpected text")
    return re.search(r"Edición actualizada a (\d+ de \w+ de \d{4})", flat)[1]


def valencia(cat: dict[str, dict]) -> tuple[dict, dict[str, dict], list[list]]:
    """cat: tax number -> {name, reuniones, slug} of the Catalan agenda, to see who is in both."""
    acts = {r["id_reunion"]: r["fecha"][:4] for r in rows("gva_actividades.csv")}
    ok = {i for i, y in acts.items() if "2021" <= y <= "2026"}
    posts = defaultdict(set)
    for r in rows("gva_actividades_cargos.csv"):
        posts[r["id_reunion"]].add(r["cargo"].strip())
    org: dict[str, dict] = {}
    names: dict[str, Counter] = defaultdict(Counter)
    people = 0
    for r in rows("gva_actividades_grupos.csv"):
        nif = re.sub(r"[^A-Z0-9]", "", r["num_doc_identidad"].upper())
        if r["nombre_gi"] == "Persona física" or not re.match(r"^[A-HJNP-W]\d{7}[0-9A-J]$", nif):
            people += 1
            continue
        o = org.setdefault(nif, {"ids": set(), "posts": set()})
        o["ids"].add(r["id_reunion"])
        o["posts"] |= posts[r["id_reunion"]]
        names[nif][re.sub(r"\s+", " ", r["nombre_gi"]).strip()] += 1
    listed = sorted(({"nif": n, "n": names[n].most_common(1)[0][0], "reu": len(o["ids"]), "car": len(o["posts"])} for n, o in org.items()), key=lambda x: (-x["reu"], x["n"]))
    both = [x for x in listed if x["nif"] in cat]
    years = Counter(acts[i] for i in ok)
    data = {"anos": [[y, years[y]] for y in sorted(years)], "actividades": len(acts), "fecha_mala": len(acts) - len(ok), "organizaciones": len(listed), "sin_nif_juridico": people, "cargos": len({c for s in posts.values() for c in s}),
            "registro": len(rows("gva_registro.csv")), "top": [[READABLE.get(x["n"]) or tidy(x["n"]), x["reu"], x["car"]] for x in listed[:12]], "en_ambas": len(both),
            "ambas": [[cat[x["nif"]]["n"], x["reu"], cat[x["nif"]]["reu"], cat[x["nif"]]["slug"]] for x in sorted(both, key=lambda x: -min(x["reu"], cat[x["nif"]]["reu"]))[:12]]}
    table = [[x["n"], x["nif"], x["reu"], x["car"], cat[x["nif"]]["reu"] if x["nif"] in cat else 0] for x in listed]
    return data, {x["nif"]: x for x in listed}, table


def madrid_city() -> tuple[dict, dict[str, dict], list[list]]:
    """Only groups found by name among the registered legal persons: the agenda also names people."""
    agenda, reg = rows("madrid_ciudad_agenda.csv"), rows("madrid_ciudad_registro.csv")
    known = {tight(r["NOMBRE_O_RAZON_SOCIAL"]): r for r in reg if "sica" not in r["CATEGORIA"]}
    flagged = [r for r in agenda if r["REUNION_CON_ACTIVIDAD_DE_LOBBY"] == "Sí"]
    n: Counter = Counter()
    for r in flagged:
        n[tight(r["NOMBRE_DEL_LOBBY"])] += 1
    found = {k: v for k, v in n.items() if k in known}
    status = Counter(r["ESTADO"] for r in reg)
    years, allyears = Counter(r["FECHA_DEL_EVENTO"][:4] for r in flagged), Counter(r["FECHA_DEL_EVENTO"][:4] for r in agenda)
    clean = lambda k: re.sub(r"\s+", " ", known[k]["NOMBRE_O_RAZON_SOCIAL"]).strip()  # noqa: E731
    listed = sorted(((clean(k), known[k]["IDENTIFICADOR"].strip().upper(), v) for k, v in found.items()), key=lambda x: (-x[2], x[0]))
    data = {"actos": len(agenda), "lobby": len(flagged), "anos": [[y, years[y], allyears[y]] for y in sorted(years) if y >= "2022"], "registro": len(reg), "activos": status.get("Activo", 0), "estados": dict(status),
            "identificados": len(listed), "sin_identificar": len(n) - len(found), "actos_sin_identificar": sum(n.values()) - sum(found.values()), "top": [[READABLE.get(a) or tidy(a), c] for a, _, c in listed[:10]]}
    return data, {nif: {"n": a, "reu": c} for a, nif, c in listed if re.match(r"^[A-HJNP-W]\d{7}[0-9A-J]$", nif)}, [[a, nif if re.match(r"^[A-HJNP-W]\d{7}[0-9A-J]$", nif) else "", c] for a, nif, c in listed]


# --- the state register that lasted three weeks -----------------------------------------------------------------------

ATLAS = Path("ui/site/public/citizen/data/vote_atlas_v1.json")
PEOPLE = Path("ui/site/public/citizen/data/vote_atlas_people_v1.json")
VOTES = {   # id of the vote in the published atlas -> what was voted
    "v-800e3952c2": "Devolver al Gobierno su proyecto de ley de grupos de interés (enmienda de Vox)",
    "v-a8a990082f": "Empezar a tramitar un registro propio del Congreso (reforma del Reglamento, del PSOE)",
    "v-9be529424a": "Cambiar esa reforma del Reglamento por el texto de Vox",
    "v-e5b9fd74c2": "Convalidar el decreto ley que creaba el registro estatal"}
CONGRESS = "https://www.congreso.es/webpublica/opendata/votaciones/"
# What the page says about the decree and the words of the BOE that support it: the build stops if one is missing.
DECREE = {
    "registro": r"Registro de [Gg]rupos de [Ii]nter[eé]s", "consejo": r"Consejo de Transparencia y Buen Gobierno", "tres_dias": r"tres d[ií]as h[aá]biles", "cinco_anos": r"cinco a[ñn]os",
    "un_mes": r"un mes", "huella": r"huella normativa|huella legislativa|informe de huella", "multa_muy_grave": r"40\.000", "multa_grave": r"2\.000"}


def state() -> tuple[dict, list[list]]:
    atlas, people = json.loads(ATLAS.read_text(encoding="utf-8")), json.loads(PEOPLE.read_text(encoding="utf-8"))
    parties = [p["label"] for p in atlas["parties"]]
    by_id = {v["id"]: v for v in atlas["votes"]}
    votes = [{"id": k, "fecha": by_id[k]["date"], "que": what, "si": by_id[k]["totals"][0], "no": by_id[k]["totals"][1], "abs": by_id[k]["totals"][2], "aprobada": by_id[k]["approved"],
              "grupos": dict(zip(parties, by_id[k]["parties"])), "url": CONGRESS + by_id[k]["path"]} for k, what in VOTES.items()]
    i = next(i for i, v in enumerate(people["votes"]) if v[0] == "v-e5b9fd74c2")
    label = {p["party_id"]: p["label"] for p in people["parties"]}
    split: dict[str, Counter] = defaultdict(Counter)
    for p in people["people"]:
        j = i - p["first"]
        if 0 <= j < len(p["votes"]) and p["votes"][j] in "SNA":
            split[label.get(p["party_id"], "Sin partido asignado")][p["votes"][j]] += 1
    last = votes[-1]
    tot = [sum(c[x] for c in split.values()) for x in "SNA"]
    if tot != [last["si"], last["no"], last["abs"]]:
        raise SystemExit(f"votes per deputy {tot} do not add up to the official totals")
    text = text_of("boe_rdl_21_2026.xml")
    missing = [k for k, p in DECREE.items() if not re.search(p, text)]
    if missing:
        raise SystemExit(f"the decree no longer says: {missing}")
    rules = text_of("boe_reglamento_congreso.xml")
    data = {"votos": votes, "partidos": parties, "diputados": sorted(([k, c["S"], c["N"], c["A"]] for k, c in split.items()), key=lambda x: -sum(x[1:])), "reglamento_menciona_grupos": len(re.findall(r"grupos? de inter[eé]s", rules, re.I))}
    table = [[v["fecha"], v["que"], v["si"], v["no"], v["abs"], "aprobada" if v["aprobada"] else "rechazada", *[{"S": "a favor", "N": "en contra", "A": "abstención"}[v["grupos"][p]] for p in parties], v["url"]] for v in votes]
    return data, table


def build(cat_by_nif: dict[str, dict], cat_years: list[dict], city_pop: int) -> tuple[dict, dict, dict]:
    """(data, tables, lookup of meetings elsewhere by tax number)."""
    pop = regions()
    gva, gva_by, gva_rows = valencia(cat_by_nif)
    mad, mad_by, mad_rows = madrid_city()
    clm = clm_meetings()
    st, st_rows = state()
    y = "2025"
    per = [("cataluna", "Cataluña", next(v["citas"] for v in cat_years if v["y"] == y), pop["ES51"]), ("clm", "Castilla-La Mancha", clm[y], pop["ES42"]),
           ("valenciana", "Comunitat Valenciana", dict(gva["anos"])[y], pop["ES52"]), ("madrid-ciudad", "Ayuntamiento de Madrid", {a: b for a, b, _ in mad["anos"]}[y], city_pop)]
    cam = Counter(r["estado_inscripcion"] for r in rows("madrid_comunidad_registro.csv"))
    clm_reg = int(re.search(r"hay (\d+) inscritos", text_of("clm_registro.html"))[1])
    cnmc = int(re.search(r"total de inscritos \* ([\d.]+)", text_of("cnmc_registro.html"))[1].replace(".", ""))
    admin = [{**a, "pob": pop.get(a.get("geo", ""))} for a in ADMIN]
    data = {
        "revisado": CHECKED, "codigo_boe": official_index(), "administraciones": admin, "otras": OTHERS, "palabras": WORDS,
        "resumen": {"registro": dict(Counter(a["reg"] for a in ADMIN)), "agenda_ley": sum(bool(a["ag_ley"]) for a in ADMIN), "agenda": dict(Counter(a["ag"] for a in ADMIN)), "grupos": [a["n"] for a in ADMIN if a["grupos"] == "si"],
                    "pob_grupos": sum(pop[a["geo"]] for a in ADMIN if a["grupos"] == "si"), "pob": pop["ES"] if "ES" in pop else sum(pop[a["geo"]] for a in ADMIN if "geo" in a)},
        "por_100000": [{"id": i, "n": n, "reuniones": v, "poblacion": p, "tasa": round(v / p * 1e5, 1), "unidad": UNITS[i]} for i, n, v, p in per],
        "valenciana": gva, "madrid_ciudad": mad, "clm": {"registro": clm_reg, "reuniones": sorted(clm.items())}, "madrid": {"registro": sum(cam.values()), "activos": cam.get("Activo", 0), "caducados": cam.get("Caducado", 0)}, "cnmc": cnmc,
        "estado": st}
    tables = {
        "mapa-opacidad.csv": (
            ["administracion", "registro_obligatorio", "detalle_registro", "norma_registro", "enlace_norma", "enlace_registro", "ley_obliga_agenda", "norma_agenda", "agenda_publicada", "enlace_agenda", "nombra_grupos_en_datos_abiertos", "nota", "revisado"],
            [[a["n"], WORDS["reg"][a["reg"]], a["reg_t"], (a["reg_ley"] or ("", ""))[0], (a["reg_ley"] or ("", ""))[1], a["reg_web"], "si" if a["ag_ley"] else "no encontrada", (a["ag_ley"] or ("", ""))[0], WORDS["ag"][a["ag"]], a["ag_web"],
              "si" if a["grupos"] == "si" else "no", a["nota"], CHECKED] for a in ADMIN + OTHERS]),
        "comunidad-valenciana-organizaciones.csv": (["organizacion", "nif", "actividades_de_influencia", "cargos_distintos", "reuniones_con_la_generalitat_de_cataluna"], gva_rows),
        "madrid-ciudad-organizaciones.csv": (["organizacion", "nif", "actos_con_actividad_de_lobby"], mad_rows),
        "votacion-registro-estatal.csv": (["fecha", "que_se_voto", "a_favor", "en_contra", "abstenciones", "resultado", *[column(p) for p in st["partidos"]], "fuente"], st_rows),
        "reuniones-por-administracion.csv": (["administracion", "ano", "reuniones", "poblacion_2025", "que_se_cuenta"],
                                             [["Cataluña", v["y"], v["citas"], pop["ES51"], UNITS["cataluna"]] for v in cat_years]
                                             + [["Comunitat Valenciana", a, b, pop["ES52"], UNITS["valenciana"]] for a, b in gva["anos"]]
                                             + [["Castilla-La Mancha", a, b, pop["ES42"], UNITS["clm"]] for a, b in sorted(clm.items())]
                                             + [["Ayuntamiento de Madrid", a, b, city_pop, UNITS["madrid-ciudad"]] for a, b, _ in mad["anos"]])}
    return data, tables, {"gva": gva_by, "madrid": mad_by}
