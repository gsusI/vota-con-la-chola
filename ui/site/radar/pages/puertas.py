"""/puertas-giratorias/: the jobs senior officials of the central government got leave for after office, and who checks them.

Data: data/puertas.json, written by etl/integridad_es/puertas_build.py from the permits the Transparency Portal publishes,
the half-yearly notices of the gazette and the contracts of the Ministry of Defence. A permit is an official approval:
the pages describe it and never call it a breach.
"""
from __future__ import annotations

import csv
import re
import statistics
from collections import Counter, defaultdict

import kit
from kit import Page, bars, big_eur, bullets, callout, columns, dataset_ld, esc, fecha, figure, heat, join, link, num, pct, prose, section, sources, stats, table

BASE = "puertas-giratorias/"
PUBLISHED = "2026-12-23"
CRUMBS = [("Puertas giratorias", f"/{BASE}")]
BOE = "https://www.boe.es/buscar/act.php?id="
NOTICE = "https://www.boe.es/diario_boe/txt.php?id="
PORTAL = "https://transparencia.gob.es/publicidad-activa/por-materias/altos-cargos/actividad-privada-cese"
PAID = "https://transparencia.gob.es/publicidad-activa/por-materias/altos-cargos/indemnizaciones-abandono"
LAW = BOE + "BOE-A-2015-3444"
RULE_OF_LAW = "https://commission.europa.eu/document/download/82ce1391-cde5-49e9-9d1b-3f14f4975eb7_es?filename=13_2_coun_chap_spain_es.pdf"
RULING = "https://consejodetransparencia.es/content/dam/ctransparencia/portal-ctbg/actividad/resoluciones/resolucionesage/AGE-2025/03marzo/R%20CTBG%202025-0362%20%28Resoluci%C3%B3n%20expte.%202172-2024%29.pdf"
GRECO = "https://rm.coe.int/grecorc5-2025-17-final-eng-add-to-2nd-compliance-report-spain-public/1680b6ce89"
FRANCE = "https://www.hatvp.fr/wordpress/wp-content/uploads/2026/05/HATVP_Rapport-dactivite-2025-planches.pdf"
IBEX = "https://www.bolsasymercados.es/dam/descargas/indices/composicion-ibex-35-es-en.pdf"
CABINETS = "https://www.lamoncloa.gob.es/gobierno/gobiernosporlegislaturas/Paginas/index.aspx"
CONTRACTS = "https://contrataciondelsectorpublico.gob.es/"
SRC = [("Actividad privada tras el cese de altos cargos, Portal de la Transparencia", PORTAL), ("Ley 3/2015, del alto cargo, BOE", LAW)]
FILES = [("/datos/puertas/autorizaciones.csv", "text/csv"), ("/datos/puertas/vigilancia.csv", "text/csv")]
PRIVATE = ("defensa", "energia", "tecnologia", "finanzas", "obra", "otras")
SOFT = {"universidad", "medios", "fundaciones", "patronales", "partidos", "publico"}
# The 15 types of destination, merged for the matrix
MERGED = {"Defensa y espacio": ("defensa",), "Banca y seguros": ("finanzas",), "Otras empresas": ("energia", "tecnologia", "obra", "otras"), "Abogados y auditoras": ("despachos",),
          "Consultoras de comunicación": ("comunicacion",), "Universidad y medios": ("universidad", "medios"), "Fundaciones, patronales, partidos y organismos": ("fundaciones", "patronales", "partidos", "publico"),
          "Por su cuenta": ("propia",)}
SHORT = {"defensa": "defensa y espacio", "energia": "energía", "tecnologia": "tecnología", "finanzas": "banca, seguros e inversión", "obra": "construcción y transporte", "otras": "otras empresas",
         "comunicacion": "consultoras de comunicación", "despachos": "despachos, auditoras y consultoras", "universidad": "universidades", "medios": "medios", "fundaciones": "fundaciones y centros de estudios",
         "patronales": "patronales y asociaciones", "partidos": "partidos", "publico": "organismos públicos", "propia": "por su cuenta"}
# The 8 kinds of office, short enough for a phone
ROLES = {"ministros": "Ministros", "gabinetes": "Moncloa y gabinetes", "ministerios": "Cargos de ministerios", "defensa": "Defensa", "reguladores": "Reguladores", "embajadas": "Embajadas",
         "empresas": "Empresas públicas", "otros": "Otros cargos"}
BODIES = (("CNMV", ("CNMV", "Mercado de Valores"), "la bolsa"), ("Banco de España", ("Banco de España",), "la banca"), ("CNMC", ("CNMC", "Mercados y la Competencia"), "la competencia"),
          ("Comisión Nacional de la Energía", ("Comisión Nacional de la Energía",), "la energía, hasta 2013"), ("Consejo de Seguridad Nuclear", ("Seguridad Nuclear",), "las centrales nucleares"))
# Consultancies in the public registers of lobbies: code in the Catalan register (as it names them) and in the EU one
REGISTERED = {"Acento": (("3799",), None), "Kreab": (("1",), None), "Atrevia": (("3118",), "633147393586-53"), "LLYC": (("4837", "24"), "039441147902-02"), "Paradigm": ((), "7484302100666-21"),
              "Ideograma (colaborador externo)": (("2982",), None), "Tinkle Communications": (("4133",), None)}
# Companies the contracts table names in another way
SELLER = {"Petronor": "Repsol, dueña de Petronor", "General de Alquiler de Maquinaria": "GAM"}
# Page of each company in the contracts section
COMPANY = {"Airbus": "airbus-defence-and-space-sa", "Indra": "indra-sistemas-sa", "Santa Bárbara Sistemas": "santa-barbara-sistemas-sa", "BESS, Beyond Soluciones y Servicios": "beyond-soluciones-y-servicios-sl",
           "TRC": "trc-informatica-s-l", "Oesía": "oesia-networks-s-l", "Inetum": "inetum-espana-s-a", "Integración Tecnológica Empresarial": "integracion-tecnologica-empresarial-s-l",
           "Escribano": "escribano-mechanical-and-engineering-sl", "Telespazio": "telespazio-iberica-s-l-u"}


class Data:
    def __init__(self, ctx) -> None:
        d = ctx.data("puertas.json")
        self.meta, self.rows, self.halves, self.defence, self.paid, self.years = d["meta"], d["rows"], d["halves"], d["defence"], d["paid"], d["years"]
        self.groups = d["groups"]
        self.types = {t["id"]: t for t in d["types"]}
        self.origins = {o["id"]: o for o in d["origins"]}
        self.by: dict[str, list[dict]] = defaultdict(list)
        for r in self.rows:
            self.by[r["name"]].append(r)
        self.portal = f"[Portal de la Transparencia]({PORTAL}), lista con datos hasta {self.meta['through']}; descarga del {fecha(self.meta['retrieved'])}"
        self.left = sum(self.meta["ministers_left"].values())
        with ctx.public("datos/lobbies/organizaciones-cataluna.csv").open(encoding="utf-8") as f:
            self.catalan = {r["codigo_registro"]: int(r["reuniones"]) for r in csv.DictReader(f)}
        with ctx.public("datos/lobbies/espanolas-en-bruselas.csv").open(encoding="utf-8") as f:
            self.brussels = {r["identificador"]: int(r["reuniones_comision"]) for r in csv.DictReader(f)}

    def who(self, **is_) -> int:
        """People with at least one permit that matches: type="defensa", origin=..., type=(several)."""
        return len({r["name"] for r in self.rows if all(r[k] in (v if isinstance(v, tuple) else (v,)) for k, v in is_.items())})


def people(n: int) -> str:
    return "1 persona" if n == 1 else f"{num(n)} personas"


def when(days: int) -> tuple[str, int]:
    return ("antes" if days < 0 else "el mismo día" if days == 0 else num(days)), days


def day(iso: str) -> tuple[str, str]:
    """A date cell: 21/11/2023, sorted by its ISO form."""
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}", iso


def lower(post: str) -> str:
    """"Director General de la Guardia Civil" -> "director general de la Guardia Civil", inside a sentence."""
    head = re.match(r"\S+(?: (?:General|Adjunt[oa]))*", post)[0]
    return head.lower() + post[len(head):]


def bare(to: str) -> str:
    """The destination without the role the permit adds: "TRC (asesor)" -> "TRC"."""
    return to.partition(" (")[0]


def cards(items: list[tuple[str, str, str]]) -> str:
    return '<ul class="cards">' + "".join(f"<li>{link(f'/{BASE}{u}/', t)}<p>{esc(x)}</p></li>" for u, t, x in items) + "</ul>"


def limits(d: Data, *extra: str) -> str:
    return section("Qué dice esta lista y qué no", bullets([
        "**Un permiso no es una falta.** Significa que la Oficina de Conflictos de Intereses revisó el caso y no vio incompatibilidad.",
        "**Tampoco prueba que la persona empezara a trabajar allí.** El portal publica el permiso, no el contrato, el sueldo ni las tareas.",
        "**Solo están los altos cargos del Estado.** Faltan asesores, diputados, senadores, comunidades autónomas y ayuntamientos.",
        "**No se ve la puerta de entrada.** La lista no dice en qué empresa trabajaba cada persona antes de llegar al cargo.",
        "**A los dos años deja de verse.** Pasado ese plazo ya no hace falta permiso y los fichajes no constan.",
        "**El tipo de destino es una clasificación nuestra**, hecha con el texto de cada permiso. Los nombres se copian del portal, que casi siempre los escribe sin tildes.",
        *extra]), id="limites")


def downloads(d: Data) -> str:
    return section("Descargar los datos", prose(f"[Los {num(d.meta['permits'])} permisos](/datos/puertas/autorizaciones.csv) y [los informes de la Oficina, semestre a semestre](/datos/puertas/vigilancia.csv) (CSV). Qué significa cada columna, en [Datos](/datos/#puertas)."), id="descargas")


def permit_rows(rows: list[dict], *, origin: bool = True) -> list[list]:
    """One row per permit: who and what they were, where they went, dates. Columns RAW hold HTML."""
    return [[f'{esc(r["name"])}<small>{esc(r["post"])}{", " + esc(r["ministry"]) if origin and r["ministry"] not in r["post"] else ""}</small>', f'{esc(r["to"])}<small>{esc(kit.cap(SHORT[r["type"]]))}</small>',
             (f'{day(r["granted"])[0]}<small>cese: {day(r["left"])[0]}</small>', r["granted"]), when(r["days"])] for r in rows]


PERMIT_COLS = ["Quién", "A dónde", ("Permiso", "n"), ("Días", "n")]
RAW = (0, 1, 2)


# --- hub --------------------------------------------------------------------------------------------------------------

def where(d: Data) -> str:
    grey = kit.MUTED
    firms = d.who(type=("despachos", "comunicacion"))
    n, private = d.meta["people"], d.meta["companies_people"]
    ts = sorted(d.types.values(), key=lambda t: -t["people"])
    paint = lambda t: None if t in PRIVATE or t in ("despachos", "comunicacion") else grey  # noqa: E731
    return section("A dónde piden ir", figure("destinos", f"El {pct(100 * private / n, 0)} pidió permiso para una empresa y el {pct(100 * firms / n, 0)}, para un despacho o una consultora",
                   kit.legend([("Empresas, despachos y consultoras", kit.SERIES[0]), ("Universidades, medios, entidades y trabajo por su cuenta", grey)])
                   + bars([(t["name"], t["people"], None, paint(t["id"])) for t in ts]),
                   dek=f"Personas con al menos un permiso para cada tipo de destino, de {num(n)}. Quien pide varios puede salir en más de una barra.", source=d.portal,
                   table_html=table(["Tipo de destino", ("Personas", "n"), ("Permisos", "n")], [[t["name"], num(t["people"]), num(t["permits"])] for t in ts])), id="a-donde")


def matrix(d: Data) -> str:
    rows, cells, tab = [], {}, []
    for o in d.origins.values():
        label = f"{ROLES[o['id']]} ({num(o['people'])})"
        rows.append(label)
        line = []
        for col, ts in MERGED.items():
            k = d.who(origin=o["id"], type=ts)
            cells[(label, col)] = (100 * k / o["people"], f"{num(k)} de {num(o['people'])} personas")
            line.append((f"{num(k)}", k))
        tab.append([o["name"], num(o["people"]), *line])
    o = d.origins
    a, b = 100 * d.who(origin="defensa", type="defensa") / o["defensa"]["people"], 100 * d.who(origin="reguladores", type="despachos") / o["reguladores"]["people"]
    only_soft = sum({r["type"] for r in rs} <= SOFT for rs in d.by.values())
    return section("De qué cargo a qué sector", figure("cruce", f"El {pct(a, 0)} de los ex altos cargos de Defensa pidió ir a su sector; el {pct(b, 0)} de los reguladores, a despachos y consultoras",
                   heat(rows, list(MERGED), cells, corner="Cargo que dejaron"), dek="De cada 100 personas con permiso, cuántas lo tuvieron para cada destino. Entre paréntesis, cuántas personas son. Las filas suman más de 100 porque hay quien pide varios permisos.",
                   source=d.portal, table_html=table(["Cargo que dejaron", ("Personas", "n"), *[(c, "n") for c in MERGED]], tab)),
                   prose(f"El cuadro desmonta dos relatos a la vez. **«Todos acaban en una gran empresa»**: {num(only_soft)} de las {num(d.meta['people'])} personas solo pidieron permiso para universidades, medios, fundaciones, asociaciones, partidos u organismos, y {num(d.meta['ibex_people'])} lo pidieron para una empresa del Ibex 35. "
                         f"**«Solo vuelven a su trabajo de antes»**: eso dicen {num(d.meta['back'])} de los {num(d.meta['permits'])} permisos.",
                         f"Lo que sí se ve es que el destino se parece al cargo. De Defensa se pide ir a la industria de defensa; de los reguladores, a los despachos; de La Moncloa y los gabinetes, a las consultoras de comunicación ({num(d.who(origin='gabinetes', type='comunicacion'))} de {num(o['gabinetes']['people'])}) y los partidos ({num(d.who(origin='gabinetes', type='partidos'))})."), id="cargo-y-sector")


def ibex(d: Data) -> str:
    by: dict[str, list[dict]] = defaultdict(list)
    for r in d.rows:
        if r["ibex"]:
            by[r["group"] or bare(r["to"])].append(r)
    rows = []
    for company, rs in sorted(by.items(), key=lambda kv: (-len({r["name"] for r in kv[1]}), kv[0])):
        seen = {r["name"]: r for r in sorted(rs, key=lambda r: r["granted"], reverse=True)}
        rows.append([{"Petronor": "Repsol, con su filial Petronor", "Mapfre Global Risks y Mapfre Asistencia": "Mapfre"}.get(company, company), num(len(seen)),
                     "".join(f"<div>{esc(n)}, {esc(lower(r['post']))} ({r['granted'][:4]})</div>" for n, r in sorted(seen.items(), key=lambda kv: kv[1]["granted"]))])
    m = d.meta
    return section(f"{num(m['ibex_people'])} personas, con permiso para una empresa del Ibex 35",
                   prose(f"Suman {num(m['ibex_permits'])} de los {num(m['permits'])} permisos. Contamos las empresas que estaban en el índice el día del permiso, con sus filiales, según el [historial de la Bolsa]({IBEX}). Las fundaciones de esas empresas no entran."),
                   table(["Empresa", ("Personas", "n"), "Quién, qué cargo dejó y año del permiso"], rows, raw=(2,)), id="ibex-35")


def organisations(d: Data) -> str:
    top = [g for g in d.groups if g["people"] >= 3 and g["type"] != "propia"]
    a, b = top[0], next(g for g in top if g["name"] == "PSOE")
    pp = next(g for g in top if g["name"] == "PP")
    return section("Las organizaciones que más aparecen",
                   prose(f"La que más se repite no es una empresa: es la escuela de negocios {a['name']}, con {num(a['people'])} personas. Trabajar para el partido también necesita permiso: {num(pp['people'])} personas lo tienen para el PP y {num(b['people'])} para el PSOE."),
                   table(["Organización", "Tipo", ("Personas", "n"), ("Permisos", "n")], [[g["name"], kit.cap(SHORT[g["type"]]), num(g["people"]), num(g["permits"])] for g in top],
                         limit_note="Organizaciones con tres personas o más. Las empresas de un mismo grupo van juntas."), id="organizaciones")


def regulators(d: Data) -> str:
    mine = [r for r in d.rows if r["origin"] == "reguladores"]
    def body(r: dict) -> str:
        return next((name for name, keys, _ in BODIES if any(k in r["post"] for k in keys)), "Sin precisar en la lista")
    what = {name: w for name, _, w in BODIES}
    by: dict[str, list[dict]] = defaultdict(list)
    for r in mine:
        by[body(r)].append(r)
    rows = []
    for name, rs in sorted(by.items(), key=lambda kv: (-len({r["name"] for r in kv[1]}), kv[0])):
        c = Counter({t: len({r["name"] for r in rs if r["type"] == t}) for t in {r["type"] for r in rs}})
        rows.append([esc(name) + (f"<small>vigila {esc(what[name])}</small>" if name in what else ""), num(len({r["name"] for r in rs})),
                     "".join(f"<div>{esc(kit.cap(SHORT[t]))}: {num(n)}</div>" for t, n in sorted(c.items(), key=lambda x: (-x[1], SHORT[x[0]])))])
    n = d.origins["reguladores"]["people"]
    return section("Quienes vigilaban la bolsa, la banca y la competencia",
                   prose(f"{num(n)} personas pidieron permiso al salir de un regulador: {num(d.who(origin='reguladores', type='despachos'))}, para despachos, auditoras o consultoras, y {num(d.who(origin='reguladores', type='finanzas'))}, para la banca, los seguros o la inversión.",
                         "La ley es más dura con ellas: no pueden trabajar dos años en una entidad que su organismo supervisara. El permiso indica que la Oficina no vio ese caso."),
                   table(["Regulador", ("Personas", "n"), "Para qué pidieron permiso, y cuántas personas"], rows, raw=(0, 2), sort=False), id="reguladores")


def pace(d: Data) -> str:
    m = d.meta
    top = max(d.years, key=lambda y: y[1])
    last = d.years[-1]
    pts = [(f"{y}*" if y == last[0] else str(y), n) for y, n in d.years]
    return section("Cuándo llega el permiso", prose(f"La mitad de los permisos llega antes de que pasen {num(m['median_days'] + 0.5)} días del cese. {num(m['first_before'])} personas tenían el primero el día en que dejaron el cargo o antes, y {num(m['first_90'])} de las {num(m['people'])} lo tenían en tres meses."),
                   figure("por-ano", f"El año con más permisos fue {top[0]}, el siguiente al cambio de Gobierno: {num(top[1])}", columns(pts, every=2), dek=f"Permisos concedidos cada año. *{last[0]} llega hasta {d.meta['through'].split()[0]}.", source=d.portal,
                          table_html=table(["Año", ("Permisos", "n")], [[str(y), num(n)] for y, n in d.years])), id="cuando")


def law() -> str:
    return section("Qué prohíbe la ley y qué permite", bullets([
        "**Dos años de veto, pero solo para algunas empresas:** las que se vieron afectadas por una decisión en la que participó el alto cargo, y las de su mismo grupo (artículo 15.1).",
        "**Participar es firmar, proponer o votar** (15.3). Una reunión o una conversación no entran en esa definición.",
        "**Quien viene de un regulador** no puede trabajar en una entidad que ese organismo supervisara (15.2).",
        "**Volver a la empresa de antes** se permite si el puesto no tiene relación directa con el cargo (15.4).",
        "**Vender a su antigua Administración servicios relacionados con lo que hacía** está vetado dos años, también a través de una sociedad en la que tenga más del 10 % (15.5).",
        "**Hay que avisar antes de empezar**, y la Oficina contesta en un mes (15.6 y 15.7).",
        "**No hay multa.** Quien incumple sale en el BOE, pierde la compensación por el cese y no puede ocupar otro alto cargo en un plazo de 5 a 10 años (26).",
    ]), prose(f"Todo está en la [Ley 3/2015, del alto cargo]({LAW})."), id="ley")


def watchers(d: Data) -> str:
    hs = d.halves
    run = 0
    for h in reversed(hs):
        if h["opened_office"]:
            break
        run += 1
    last, first_zero = hs[-1], hs[-run]
    opened, solved = sum(h["opened_office"] or 0 for h in hs), sum(h["solved_office"] or 0 for h in hs)
    other = sum(h["opened_transparency"] or 0 for h in hs)
    notices = {h["id"]: h["says_who_failed"] for h in hs}
    seen = sum(h["left_assets"] for h in hs if h["year"] <= 2024)
    silent = sum(not v for v in notices.values())
    words = {10: "Diez", 11: "Once", 12: "Doce", 13: "Trece", 14: "Catorce"}
    fig = figure("expedientes", f"{words.get(run, num(run))} semestres seguidos sin abrir un expediente por la ley de altos cargos",
                 columns([(f"{h['half']}.º {h['year']}", h["opened_office"] or 0) for h in hs], every=6), dek=f"Expedientes sancionadores abiertos cada semestre por la Ley 3/2015 («1.º 2015» es la primera mitad de ese año). Entre 2015 y {last['year']} suman {num(opened)}; se han resuelto {num(solved)}.",
                 source=f"[resúmenes semestrales de la Oficina de Conflictos de Intereses en el BOE]({NOTICE}{last['id']}); descarga del {fecha(d.meta['retrieved'])}",
                 notes=f"Aparte, la Oficina abrió {num(other)} expedientes por la Ley de Transparencia, el último grupo a finales de 2025.",
                 table_html=table(["Semestre", ("Altos cargos en activo", "n"), ("Abiertos", "n"), ("Resueltos", "n"), ("Abiertos por la Ley de Transparencia", "n"), "Dice cuántos incumplieron", "BOE"],
                                  [[(f"{h['half']}.º de {h['year']}", f"{h['year']}{h['half']}"), num(h["in_office"]), num(h["opened_office"] or 0), num(h["solved_office"] or 0), "sin dato" if h["opened_transparency"] is None else num(h["opened_transparency"]), "sí" if h["says_who_failed"] else "no", link(NOTICE + h["id"], h["id"])] for h in reversed(hs)], raw=(6,)))
    return section("Quién lo vigila", prose(f"La Oficina de Conflictos de Intereses, que depende del Ministerio para la Transformación Digital y de la Función Pública. En mayo de {last['year']} había {num(last['in_office'])} altos cargos en activo; en {hs[0]['year']} eran {num(hs[0]['in_office'])}. "
                    f"Desde el {first_zero['half']}.º semestre de {first_zero['year']} no ha abierto ningún expediente por la ley que regula sus cargos."), fig,
                   bullets([
                       f"**Falta un dato que la ley obliga a publicar.** El resumen semestral del BOE tiene que decir cuántos altos cargos incumplieron ([artículo 22.2]({LAW}#a22)). De {num(len(notices))} resúmenes, {num(silent)} no lo dicen. El otro cuenta que todos presentaron sus declaraciones a tiempo.",
                       f"**Los nombres llegaron por los tribunales.** En 2022 el Supremo confirmó que la Oficina tenía que entregar el informe con los nombres de los altos cargos que no habían cumplido. El caso venía de 2018 ([Consejo de Transparencia]({RULING}), página 8).",
                       f"**Ningún patrimonio llamó su atención.** En diciembre de 2024 la Oficina respondió que desde 2015 no había detectado «ningún indicio de enriquecimiento injustificado» ([misma resolución]({RULING}), página 2). Hasta entonces había recibido {num(seen)} declaraciones de bienes al cese. Pidió ayuda a la Agencia Tributaria una vez, en 2020.",
                       f"**Sanciones hay.** Una acabó en cinco años sin poder ocupar un alto cargo, y [el BOE la publicó en 2021]({NOTICE}BOE-A-2021-10495), después de que la confirmara el Supremo.",
                       "**Expedientar a un ministro es cosa del propio Gobierno.** También a los secretarios de Estado: lo decide el Consejo de Ministros (artículo 27).",
                       f"**Europa pide cambios.** El [Consejo de Europa]({GRECO}) dijo en 2025 que la Oficina sigue sin independencia real y sin presupuesto propio (párrafo 129, en inglés). Para la [Comisión Europea]({RULE_OF_LAW}), su capacidad de detectar, disuadir o sancionar «podría ser limitada».",
                   ]), id="vigilancia")


def refusals(d: Data) -> str:
    until = sum(r["granted"] <= "2025-04-30" for r in d.rows)
    return section("Cuántas solicitudes se rechazan",
                   prose(f"El 3,3 %, según la [Comisión Europea]({RULE_OF_LAW}) (nota 110 de su informe de 2026, con datos de la fundación Hay Derecho entre 2014 y abril de 2025). El portal publica los permisos, no los rechazos: ni a quién, ni para qué empresa."),
                   table(["", "España", "Francia"], [
                       ["Solicitudes rechazadas", "3,3 % (2014 a abril de 2025)", "4,9 % (2025); entre exministros, 10 %"],
                       ["Permitidas con condiciones", "La lista no recoge ninguna", "78,6 %; entre exministros, 80 %"],
                       ["¿Publica cada año cuántas rechaza?", "No", "Sí"],
                       ["Quién decide", "Una oficina del ministerio de Función Pública", "Una autoridad independiente (HATVP)"]], sort=False,
                       limit_note=f"Francia: 369 dictámenes sobre pasos al sector privado, 30 de ellos de exministros ([informe de 2025 de la HATVP]({FRANCE}), páginas 70 y 71). Allí el control alcanza también a funcionarios en ciertos puestos, así que la comparación es orientativa. "
                                  f"Nuestra lista da {num(until)} permisos hasta abril de 2025, los mismos que cita la Comisión."), id="rechazos")


def lobby(d: Data) -> str:
    return section("Hacer lobby ante el antiguo ministerio no está prohibido",
                   prose("Lo estuvo tres semanas. El decreto que creó el registro estatal de lobbies impedía a los ex altos cargos representar durante dos años a grupos de interés en las materias de su departamento. Entró en vigor el 27 de agosto de 2026 y el Congreso lo rechazó el 16 de septiembre, por 179 votos contra 155. "
                         "El voto fue sobre el decreto entero, no solo sobre esa medida: [qué votó cada partido](/lobbies/registro-estatal/).",
                         f"{num(d.who(type='comunicacion'))} ex altos cargos tienen permiso para trabajar en consultoras de comunicación y asuntos públicos: [quiénes son y qué reuniones tienen registradas esas consultoras](/{BASE}consultoras/)."), id="lobby")


def fair(d: Data) -> str:
    m, p = d.meta, d.paid
    only_soft = sum({r["type"] for r in rs} <= SOFT for rs in d.by.values())
    return section("Lo que no encaja con la sospecha", bullets([
        f"**La mayoría no aparece.** Desde 2015 hay {num(m['departures'])} declaraciones de bienes por dejar un cargo y {num(m['since_2015'])} personas con permiso: una de cada {num(m['departures'] / m['since_2015'])}. El primer número incluye a quien pasó de un cargo a otro, así que entre quienes dejan del todo la Administración son más.",
        f"**{num(only_soft)} personas no pidieron permiso para ninguna empresa**, solo para dar clase, escribir o colaborar con entidades, partidos u organismos.",
        f"**{num(m['back'])} pidieron volver al empleo que tenían**, según el propio permiso.",
        f"**La paga por el cese se corta.** {num(p['inside'])} permisos se dieron mientras la persona la cobraba. En {num(p['within_60'])} de ellos el cobro terminó en menos de 60 días ([lista oficial de pagos]({PAID}))."]), id="matices")


def hub(d: Data) -> Page:
    m = d.meta
    dfn, dn = d.who(origin="defensa", type="defensa"), d.origins["defensa"]["people"]
    tiles = stats([
        ("Permisos publicados", num(m["permits"]), f"a {num(m['people'])} personas, de {fecha(m['first'][:7])} a {fecha(m['last'][:7])}"),
        ("Solicitudes rechazadas", "3,3 %", "según la Comisión Europea; [el portal no dice cuáles](#rechazos)"),
        ("De Defensa a su sector", f"{num(dfn)} de {num(dn)}", f"ex altos cargos con permiso; el ministerio [compra a esas empresas](/{BASE}defensa/)"),
        ("Expedientes desde julio de 2021", "0", f"por la ley de altos cargos, con {num(d.halves[-1]['in_office'])} personas en activo"),
    ])
    r, s = m["ministers_left"]["Rajoy"], m["ministers_left"]["Sánchez"]
    pr, ps = (len({x["name"] for x in d.rows if x["gov"] == g}) for g in ("Rajoy", "Sánchez"))
    more = section("Por partes", cards([
        ("lista", "La lista entera, con buscador", f"Los {num(m['permits'])} permisos por nombre, cargo o empresa."),
        ("ministros", "Exministros", f"{num(pr)} de los {num(r)} que salieron con Rajoy y {num(ps)} de los {num(s)} de Sánchez."),
        ("defensa", "Defensa", "Mandos militares, empresas y lo que les compra el ministerio."),
        ("consultoras", "Consultoras de comunicación", "LLYC, Acento, Kreab y otras: de qué cargo venía cada persona.")]), id="paginas")
    faq_html, faq_ld = kit.faq([
        ("¿Qué son las puertas giratorias?", "El paso de un cargo público a una empresa privada, o al revés. El riesgo es que alguien decida pensando en su próximo empleo, o que lleve a la empresa los contactos y la información que consiguió en el cargo."),
        ("¿Son legales en España?", f"Sí, con límites. La [Ley 3/2015]({LAW}) prohíbe durante dos años trabajar en una empresa a la que afectaron decisiones propias. Para cualquier otra actividad privada hay que avisar y esperar el visto bueno."),
        ("¿Cuánto tiene que esperar un ministro para fichar por una empresa?", f"Nada, si la empresa no se vio afectada por sus decisiones y la Oficina de Conflictos de Intereses lo aprueba. Si se vio afectada, dos años. [Qué permisos tienen los exministros](/{BASE}ministros/)."),
        ("¿Qué partido tiene más puertas giratorias?", f"La lista no dice el partido de cada persona. Entre los ministros sí se puede comparar: tienen permiso {num(pr)} de los {num(r)} que salieron del Gobierno de Rajoy desde 2014 y {num(ps)} de los {num(s)} que han salido del de Sánchez. A los más recientes aún les puede llegar."),
        ("¿Por qué no aparece Felipe González?", "Porque la lista empieza en 2014. Entró en el consejo de Gas Natural [en diciembre de 2010](https://www.publico.es/actualidad/felipe-gonzalez-ficha-gas-natural.html), catorce años después de dejar el Gobierno, cuando ya no necesitaba permiso."),
        ("¿Dónde está la lista oficial?", f"En el [Portal de la Transparencia]({PORTAL}). Aquí la hemos ordenado por persona, cargo y tipo de destino, y se puede [descargar entera](/datos/#puertas)."),
    ])
    desc = f"Los {num(m['permits'])} permisos publicados desde 2014 para que {num(m['people'])} ex altos cargos del Estado trabajen en empresas, despachos, medios o universidades. Quién, a dónde y cuándo."
    body = (tiles + where(d) + matrix(d) + more + ibex(d) + organisations(d) + regulators(d) + pace(d) + law() + watchers(d) + refusals(d) + lobby(d) + fair(d) + limits(d) + faq_html + downloads(d)
            + section("Fuentes", sources([
                ("Actividad privada tras el cese, Portal de la Transparencia", PORTAL, f"la lista de permisos, actualizada el {fecha(m['updated'])}; descarga del {fecha(m['retrieved'])}"),
                ("Ley 3/2015, del alto cargo, BOE", LAW, "artículos 15, 22, 25, 26 y 27, texto vigente"),
                ("Resúmenes semestrales de la Oficina de Conflictos de Intereses, BOE", NOTICE + d.halves[-1]["id"], f"los {num(len({h['id'] for h in d.halves}))} publicados desde 2015; cada uno está enlazado en la tabla"),
                ("Informe sobre el Estado de Derecho en España, Comisión Europea", RULE_OF_LAW, "edición de 2026, nota 110: solicitudes rechazadas"),
                ("Resolución R CTBG 2025-0362, Consejo de Transparencia", RULING, "respuesta de la Oficina sobre el patrimonio de los altos cargos"),
                ("Quinta ronda de evaluación, GRECO, Consejo de Europa", GRECO, "segundo informe de cumplimiento de España, publicado el 1 de agosto de 2025"),
                ("Informe de actividad de 2025, HATVP (Francia)", FRANCE, "páginas 70 y 71"),
                ("Composición histórica del Ibex 35, Bolsas y Mercados Españoles", IBEX, "qué empresas estaban en el índice en cada fecha"),
                ("Indemnizaciones por abandono del cargo, Portal de la Transparencia", PAID, "quién cobró la compensación y hasta cuándo"),
                ("Gobiernos por legislaturas, La Moncloa", CABINETS, "ministros de cada Gobierno")]), id="fuentes"))
    return Page(path=BASE, title="Puertas giratorias en España: ex altos cargos y empresas", h1=f"Puertas giratorias: {num(m['permits'])} permisos a {num(m['people'])} ex altos cargos del Estado", description=desc, crumb="Puertas giratorias",
                eyebrow="Del cargo público a la empresa", dek="Quien deja un alto cargo del Estado necesita permiso durante dos años para trabajar en lo privado. Estos son todos los que se han publicado desde 2014: quién lo pidió, qué cargo tenía, para qué empresa y cuántos días habían pasado.",
                links=[("Buscar en la lista", f"/{BASE}lista/"), ("Exministros", f"/{BASE}ministros/"), ("Defensa", f"/{BASE}defensa/"), ("Consultoras", f"/{BASE}consultoras/"), ("Quién vigila", "#vigilancia")], body=body, kind="article", published=PUBLISHED,
                ld=[faq_ld, dataset_ld(BASE, "Permisos a ex altos cargos del Estado para trabajar en el sector privado", desc, FILES, SRC, temporal=f"{m['first']}/{m['last']}", modified=PUBLISHED,
                                       keywords=["puertas giratorias", "altos cargos", "conflicto de intereses", "Oficina de Conflictos de Intereses", "Ibex 35"])])


# --- list -------------------------------------------------------------------------------------------------------------

def whole_list(d: Data) -> Page:
    m = d.meta
    body = (section("Busca por nombre, cargo o empresa", table(PERMIT_COLS, permit_rows(d.rows), raw=RAW, filter_label="Nombre, cargo, ministerio o empresa",
                    limit_note="«Días» son los que pasaron desde el cese hasta el permiso. «Antes» quiere decir que el permiso llegó con la persona aún en el cargo."), id="buscador")
            + limits(d) + downloads(d) + section("Fuente", sources([("Actividad privada tras el cese, Portal de la Transparencia", PORTAL, f"actualizada el {fecha(m['updated'])}, con datos hasta {m['through']}; descarga del {fecha(m['retrieved'])}")]), id="fuentes"))
    return Page(path=f"{BASE}lista/", title=f"Lista de puertas giratorias: {num(m['permits'])} permisos desde 2014", h1=f"La lista entera: {num(m['permits'])} permisos a ex altos cargos desde 2014", crumb="Lista", crumbs=CRUMBS, eyebrow="Puertas giratorias",
                description=f"Buscador con los {num(m['permits'])} permisos del Estado para que ex altos cargos trabajen en lo privado: nombre, cargo, empresa o entidad, fecha del cese y del permiso.",
                dek=f"{num(m['people'])} personas, desde ministros hasta presidentes de puertos. Cada fila es un permiso de la Oficina de Conflictos de Intereses. La lista llega hasta {m['through']}.",
                links=[("Resumen con gráficos", f"/{BASE}"), ("Descargar", "#descargas")], body=body, published=PUBLISHED, ld=[])


# --- ministers --------------------------------------------------------------------------------------------------------

def ministers(d: Data) -> Page:
    mine = [r for r in d.rows if r["origin"] == "ministros"]
    by: dict[str, list[dict]] = defaultdict(list)
    for r in sorted(mine, key=lambda r: (r["granted"], r["to"])):
        by[r["name"]].append(r)
    left = d.meta["ministers_left"]
    n = {g: sum(rs[0]["gov"] == g for rs in by.values()) for g in left}
    most = max(by.values(), key=len)
    first = statistics.median(min(r["days"] for r in rs) for rs in by.values())
    tiles = stats([
        ("Del Gobierno de Rajoy", f"{num(n['Rajoy'])} de {num(left['Rajoy'])}", "con permiso, entre los que salieron desde 2014"),
        ("Del Gobierno de Sánchez", f"{num(n['Sánchez'])} de {num(left['Sánchez'])}", "con permiso, entre los que salieron hasta abril de 2026"),
        ("Permisos", num(len(mine)), f"en total; una sola persona suma {num(len(most))}"),
        ("Primer permiso", f"{num(first)} días", "después de dejar el cargo, en el caso central (mediana)"),
    ])
    count = lambda g, ts: sum(rs[0]["gov"] == g and any(r["type"] in ts for r in rs) for rs in by.values())  # noqa: E731
    cols = {k: v for k, v in MERGED.items()}
    split = {"Universidad y medios": None, "Universidades y escuelas": ("universidad",), "Medios y productoras": ("medios",)}
    kinds = [(k, v) for k, v in cols.items() if k not in split] + [(k, v) for k, v in split.items() if v]
    rows = sorted(([k, count("Rajoy", v), count("Sánchez", v)] for k, v in kinds), key=lambda r: -(r[1] + r[2]))
    law_r, media_s, law_s, media_r = count("Rajoy", ("despachos", "comunicacion")), count("Sánchez", ("medios",)), count("Sánchez", ("despachos", "comunicacion")), count("Rajoy", ("medios",))
    compare = section("Qué pidieron los de cada Gobierno", prose(f"Entre los de Rajoy, {num(law_r)} de {num(n['Rajoy'])} pidieron permiso para un despacho, una auditora o una consultora; entre los de Sánchez, {num(law_s)} de {num(n['Sánchez'])}. Con los medios ocurre al revés: {num(media_r)} y {num(media_s)}."),
                      table(["Destino", (f"De Rajoy ({num(n['Rajoy'])})", "n"), (f"De Sánchez ({num(n['Sánchez'])})", "n")], [[k, num(a), num(b)] for k, a, b in rows],
                            limit_note="Exministros con al menos un permiso para cada destino. Una persona puede contar en varias filas. Son grupos pequeños: una persona cambia mucho el porcentaje, por eso damos el número."), id="por-gobierno")
    listed = [[f"{esc(name)}<small>{esc(rs[0]['post'])}</small>", rs[0]["gov"], day(rs[0]["left"]), "".join(f"<div>{esc(r['to'])}, {day(r['granted'])[0]}</div>" for r in rs)]
              for name, rs in sorted(by.items(), key=lambda kv: (max(r["left"] for r in kv[1]), kv[0]), reverse=True)]
    each = section("Exministro a exministro", table(["Quién", "Gobierno", ("Salió", "n"), "Permisos y su fecha"], listed, raw=(0, 3), limit_note="El destino se escribe como en el permiso, abreviado. Que haya permiso no prueba que empezara a trabajar allí."), id="quien")
    others = d.left - len(by)
    rest = section(f"Los otros {num(others)}", prose(f"{num(others)} de los {num(d.left)} ministros que han dejado el Gobierno desde 2014 no tienen permiso como exministros. La lista no dice por qué, y no significa que lo incumplieran: no hace falta para seguir en política, ocupar otro cargo público o volver a una plaza de funcionario.",
                                                     "Pedro Morenés y José Ignacio Wert lo pidieron más tarde, al dejar la embajada a la que fueron después del Gobierno. En la [lista entera](/puertas-giratorias/lista/) salen como embajadores."), id="los-demas")
    faq_html, faq_ld = kit.faq([
        ("¿Puede un ministro fichar por una empresa al dejar el cargo?", f"Sí, salvo que la empresa se viera afectada por decisiones en las que participó: con esas tiene que esperar dos años ([artículo 15 de la Ley 3/2015]({LAW}#a15)). Para las demás necesita el visto bueno de la Oficina de Conflictos de Intereses."),
        ("¿Cobran los ministros después de dejar el cargo?", f"La ley les da una compensación mensual durante dos años como máximo, que no se puede sumar a otro sueldo público o privado. El portal publica [quién la ha cobrado y hasta cuándo]({PAID})."),
        ("¿Y los expresidentes?", "En la lista no hay ningún expresidente del Gobierno. Tienen un estatuto propio (Real Decreto 405/1992)."),
    ])
    a, b = f"{num(len(by))} de los {num(d.left)}", f"{num(len(mine))} permisos"
    return Page(path=f"{BASE}ministros/", title="Exministros y puertas giratorias: permisos y empresas", h1=f"{a} ministros que salieron desde 2014 tienen permiso para trabajar en lo privado", crumb="Exministros", crumbs=CRUMBS, eyebrow="Puertas giratorias",
                description=f"Para qué empresas y entidades pidieron permiso los ministros de Rajoy y de Sánchez al dejar el Gobierno: {b} de {num(len(by))} exministros, con la fecha de cada uno.",
                dek="Despachos, consultoras, medios, universidades y algún consejo de administración. Estos son los permisos de los exministros de los dos últimos presidentes, uno a uno.",
                links=[("Quién", "#quien"), ("Por Gobierno", "#por-gobierno"), ("Los demás", "#los-demas")], card=(a, "ministros que dejaron el Gobierno desde 2014 tienen permiso para trabajar en lo privado"), kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + each + compare + rest + limits(d, "**Una fecha del portal no cuadra.** Da por cesada a Carmen Montón el 6 de junio de 2018; fue ministra del 7 de junio al 11 de septiembre de ese año. Aquí mantenemos la fecha oficial de la lista.")
                + faq_html + downloads(d) + section("Fuentes", sources([("Actividad privada tras el cese, Portal de la Transparencia", PORTAL, f"descarga del {fecha(d.meta['retrieved'])}"), ("Gobiernos por legislaturas, La Moncloa", CABINETS, "de diciembre de 2011 a abril de 2026: cuántos ministros han salido"), ("Ley 3/2015, del alto cargo, BOE", LAW, "artículos 6, 7 y 15")]), id="fuentes"))


# --- defence ----------------------------------------------------------------------------------------------------------

def defence(d: Data) -> Page:
    mine = [r for r in d.rows if r["origin"] == "defensa"]
    n, own = d.origins["defensa"]["people"], d.who(origin="defensa", type="defensa")
    c = d.defence
    by = c["by"]
    who: dict[str, set[str]] = defaultdict(set)
    for r in mine:
        if r["type"] not in ("fundaciones", "propia"):
            name = bare(r["group"] or r["to"])
            who[SELLER.get(name, name)].add(r["name"])
    known = [(k, len(who[k]), by[k]) for k in who if k in by and by[k]["awards"]]
    silent = sorted(k for k in who if k not in {x[0] for x in known} and any(r["type"] == "defensa" and bare(r["group"] or r["to"]) == k for r in mine))
    eur, direct = sum(v["eur"] for *_, v in known), sum(v["direct_eur"] for *_, v in known)
    since, until = c["from"][:4], fecha(c["to"][:7])
    tiles = stats([
        ("Al sector de defensa", f"{num(own)} de {num(n)}", "ex altos cargos de Defensa con permiso"),
        ("Contratos de esas empresas", big_eur(eur), f"adjudicados por el ministerio desde {since}: el {pct(100 * eur / c['eur'], 0)} de su total"),
        ("De ese dinero, sin concurso", pct(100 * direct / eur, 0), "negociado con una empresa sin anuncio previo"),
        ("Permisos", num(len(mine)), f"a {num(n)} personas desde 2014"),
    ])
    rows = [[link(f"/contratos-publicos/empresa/{COMPANY[k]}/", k) if k in COMPANY else esc(k), num(p), num(v["awards"]), (big_eur(v["eur"]), v["eur"]), (pct(100 * v["direct_eur"] / v["eur"], 0), v["direct_eur"] / v["eur"])]
            for k, p, v in sorted(known, key=lambda x: (-x[1], -x[2]["eur"]))]
    money = section("Las empresas que los recibieron y lo que les compra Defensa",
                    prose(f"Airbus e Indra reúnen casi todo el dinero. Entre las dos suman {big_eur(by['Airbus']['eur'] + by['Indra']['eur'])} desde {since}. El {pct(100 * direct / eur, 0)} de lo adjudicado a las empresas de esta tabla se negoció sin anunciarlo antes; en el conjunto del ministerio es el {pct(100 * c['direct_eur'] / c['eur'], 0)}.",
                          "Es legal. La ley lo permite, por ejemplo, cuando una sola empresa puede fabricar lo que se necesita o cuando lo pide la seguridad del Estado ([artículo 168 de la Ley de Contratos](https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902#a1-80)). También quiere decir que no hay ofertas rivales con las que comparar el precio."),
                    table(["Empresa", ("Personas de Defensa", "n"), ("Contratos", "n"), ("Importe", "n"), ("Sin concurso", "n")], rows, raw=(0,),
                          limit_note=f"Adjudicaciones del Ministerio de Defensa y sus organismos entre enero de {since} y {until}, sin IVA. Quedan fuera {num(c['ute_awards'])} contratos ganados por uniones de empresas ({big_eur(c['ute_eur'])}), porque no se sabe cuánto toca a cada una. No constan contratos desde {since} con {join([esc(x) for x in silent])}."),
                    callout("El cuadro no dice que un fichaje tenga que ver con un contrato. Dice que el ministerio compra a las mismas empresas que contratan a sus antiguos mandos, y que por eso importa quién revisa los permisos."), id="empresas")
    ts = sorted(((t, d.who(origin="defensa", type=t["id"])) for t in d.types.values()), key=lambda x: -x[1])
    chart = figure("destinos", f"{num(own)} de {num(n)} pidieron ir a empresas de defensa, aviación o espacio", bars([(t["name"], k) for t, k in ts if k], ref=None), dek="Personas de Defensa con al menos un permiso para cada tipo de destino. Quien pide varios sale en varias barras.", source=d.portal)
    each = section("Permiso a permiso", table(PERMIT_COLS, permit_rows(sorted(mine, key=lambda r: (r["granted"], r["name"]), reverse=True), origin=False), raw=RAW, filter_label="Nombre, cargo o empresa"), id="lista")
    rules = section("Qué les pide la ley", prose(f"Lo mismo que a cualquier alto cargo: dos años sin trabajar en una empresa a la que afectaran decisiones que firmaron, propusieron o votaron ([artículo 15 de la Ley 3/2015]({LAW}#a15)). Haber mandado una unidad que usa los aviones o los blindados de una empresa no es, por sí solo, una de esas decisiones.",
                                                f"La lista recoge a jefes y segundos jefes de Estado Mayor, mandos de apoyo logístico, representantes ante la OTAN y secretarios de Estado. Quedan fuera los demás generales y oficiales, que no son altos cargos según esta ley."), id="ley")
    faq_html, faq_ld = kit.faq([
        ("¿Puede un general trabajar en una empresa de defensa al retirarse?", "Si ocupó un alto cargo, necesita permiso durante los dos años siguientes. No se le concede para empresas afectadas por decisiones que firmó, propuso o votó."),
        ("¿Para qué empresas piden permiso más ex altos cargos de Defensa?", f"{join([f'{k} ({num(p)})' for k, p, _ in sorted(known, key=lambda x: (-x[1], -x[2]['eur']))[:4]])}, contando personas."),
        ("¿Por qué se compra tanto armamento sin concurso?", "La ley permite negociar con una sola empresa cuando nadie más puede fabricarlo o cuando lo pide la seguridad del Estado. [Todos los contratos negociados sin anuncio previo](/contratos-publicos/sin-publicidad/)."),
    ])
    return Page(path=f"{BASE}defensa/", title=f"Puertas giratorias en Defensa: {num(own)} de {num(n)} altos cargos", h1=f"De Defensa a la industria de defensa: {num(own)} de {num(n)} ex altos cargos con permiso", crumb="Defensa", crumbs=CRUMBS, eyebrow="Puertas giratorias",
                description=f"Mandos militares y altos cargos de Defensa con permiso para ir a Airbus, Indra, Oesía y otras, y los {big_eur(eur)} que el ministerio les adjudica desde {since}.",
                dek=f"Jefes de Estado Mayor, mandos de logística y secretarios de Estado que pidieron permiso para trabajar en lo privado. A las empresas para las que lo pidieron, el ministerio les ha adjudicado {big_eur(eur)} desde {since}.",
                links=[("Empresas y contratos", "#empresas"), ("Permiso a permiso", "#lista"), ("La ley", "#ley")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + money + section("A dónde pidieron ir", chart, id="a-donde") + each + rules + limits(d) + faq_html + downloads(d)
                + section("Fuentes", sources([("Actividad privada tras el cese, Portal de la Transparencia", PORTAL, f"descarga del {fecha(d.meta['retrieved'])}"), ("Plataforma de Contratación del Sector Público", CONTRACTS, f"adjudicaciones del Ministerio de Defensa de enero de {since} a {until}"), ("Ley 3/2015, del alto cargo, BOE", LAW, "artículos 1 y 15")]), id="fuentes"))


# --- consultancies ----------------------------------------------------------------------------------------------------

def consultancies(d: Data) -> Page:
    mine = [r for r in d.rows if r["type"] == "comunicacion"]
    n = d.who(type="comunicacion")
    firms: dict[str, set[str]] = defaultdict(set)
    for r in mine:
        firms[r["group"] or r["to"]].add(r["name"])
    rows, met, seen = [], 0, 0
    for name, who in sorted(firms.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        codes, eu = REGISTERED.get(name, ((), None))
        cat = sum(d.catalan[c] for c in codes) if codes else None
        met, seen = met + (cat or 0), seen + bool(codes or eu)
        rows.append([name.partition(" (")[0], num(len(who)), ("no consta", -1) if cat is None else (num(cat), cat), ("no consta", -1) if eu is None else (num(d.brussels[eu]), d.brussels[eu])])
    gab, gn = d.who(origin="gabinetes", type="comunicacion"), d.origins["gabinetes"]["people"]
    top = [k for k, _ in sorted(firms.items(), key=lambda kv: -len(kv[1]))[:2]]
    tiles = stats([
        ("Ex altos cargos", num(n), f"con {num(len(mine))} permisos para {num(len(firms))} consultoras"),
        ("La que más", f"{top[0]}, {num(len(firms[top[0]]))}", f"y después {top[1]}, con {num(len(firms[top[1]]))}"),
        ("De La Moncloa y los gabinetes", f"{num(gab)} de {num(gn)}", "con permiso lo pidieron para una consultora de comunicación"),
        ("Reuniones con el Gobierno central", "Sin datos", "[no publica con qué grupos se reúne](/lobbies/registro-estatal/#hoy)"),
    ])
    where_ = section("Las consultoras y sus reuniones registradas", prose("Una consultora de asuntos públicos ayuda a empresas y entidades a influir en las decisiones públicas; muchas hacen también publicidad, prensa o gestión de crisis. El permiso no dice a qué se iba a dedicar cada persona.",
                     "Sus reuniones con cargos públicos las hemos buscado en las cuatro administraciones que publican con quién se reúnen: la Generalitat de Cataluña, la Comisión Europea, la Generalitat Valenciana y el Ayuntamiento de Madrid. En las dos últimas no sale ninguna."),
                     table(["Consultora", ("Ex altos cargos", "n"), ("Reuniones en Cataluña", "n"), ("Reuniones con la Comisión Europea", "n")], rows,
                           limit_note="Cataluña: reuniones con altos cargos y directivos de la Generalitat desde 2016. Comisión Europea: desde la fecha de alta en el registro. «No consta» quiere decir que no la hemos encontrado con ese nombre en el registro. Más, en [Lobbies](/lobbies/)."), id="consultoras")
    each = section("Quién pidió permiso para cada una", table(PERMIT_COLS, permit_rows(sorted(mine, key=lambda r: (r["granted"], r["name"]), reverse=True)), raw=RAW, filter_label="Nombre, cargo o consultora"), id="quien")
    rule = section("Qué pueden hacer y qué no", prose("La ley les impide trabajar dos años para una empresa afectada por sus decisiones. No les impide llamar a su antiguo ministerio en nombre de un cliente.",
                   "Eso sí estuvo prohibido entre el 27 de agosto y el 18 de septiembre de 2026, dentro del decreto que creó el registro estatal de lobbies. El Congreso lo rechazó: [qué exigía y qué votó cada partido](/lobbies/registro-estatal/)."), id="ley")
    faq_html, faq_ld = kit.faq([
        ("¿Puede un ex alto cargo hacer lobby?", "No hemos encontrado ninguna ley estatal en vigor que lo prohíba de forma expresa. Lo que tiene vetado durante dos años es trabajar en empresas afectadas por sus decisiones y vender a la Administración en la que estuvo servicios relacionados con su cargo."),
        ("¿Se sabe con quién se reúnen estas consultoras en el Gobierno?", "No. El registro estatal de lobbies duró tres semanas en 2026 y no hay ninguna lista oficial de reuniones de los ministros con grupos de interés. En Cataluña, [las agendas son públicas](/lobbies/cataluna/)."),
    ])
    return Page(path=f"{BASE}consultoras/", title="Ex altos cargos en consultoras de comunicación y lobby", h1=f"{num(n)} ex altos cargos con permiso para trabajar en consultoras de comunicación", crumb="Consultoras", crumbs=CRUMBS, eyebrow="Puertas giratorias",
                description=f"LLYC, Acento, Kreab, Atrevia y otras consultoras: {num(len(mine))} permisos a {num(n)} ex altos cargos, qué puesto dejaron y cuántas reuniones públicas tiene cada una.",
                dek="Quien ha trabajado en La Moncloa o en un gabinete ministerial sabe cómo se toman las decisiones. Aquí está de dónde venía cada persona y qué reuniones con cargos públicos tienen registradas esas consultoras.",
                links=[("Consultoras", "#consultoras"), ("Quién", "#quien"), ("La ley", "#ley")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + where_ + each + rule + limits(d) + faq_html + downloads(d)
                + section("Fuentes", sources([("Actividad privada tras el cese, Portal de la Transparencia", PORTAL, f"descarga del {fecha(d.meta['retrieved'])}"), ("Agendas de la Generalitat de Catalunya y registro de grupos de interés", "https://analisi.transparenciacatalunya.cat/", "reuniones por grupo, [descargables aquí](/datos/#lobbies)"),
                                              ("Registro de Transparencia de la Unión Europea", "https://transparency-register.europa.eu/", "reuniones con la Comisión"), ("Ley 3/2015, del alto cargo, BOE", LAW, "artículo 15")]), id="fuentes"))


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    yield whole_list(d)
    yield ministers(d)
    yield defence(d)
    yield consultancies(d)


def highlight(ctx) -> list[dict]:
    m = Data(ctx).meta
    return [{"big": num(m["people"]), "text": f"ex altos cargos tienen permiso para trabajar en lo privado desde 2014. Los {num(m['permits'])} permisos, con nombre, cargo y destino.", "href": f"/{BASE}"}]
