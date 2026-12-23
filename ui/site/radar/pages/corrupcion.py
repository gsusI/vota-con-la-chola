"""/corrupcion/: what official sources say about corruption in Spain, and what nobody counts.

Hub, comparison of regions, one page per region, pardons, list of final rulings and what Europe asks for. Everything comes
from data/corrupcion*.json and datos/corrupcion/*.csv, written by etl/integridad_es/justicia_build.py. Numbers in the copy
are computed here, never typed; tests/test_integridad_corrupcion.py checks the ones a reader is most likely to quote.
"""
from __future__ import annotations

import re

import kit
from kit import Page, bars, bullets, callout, cap, columns, dumbbell, esc, fecha, figure, join, link, num, pct, prose, scatter, section, stacked, stats, table

BASE = "corrupcion/"
HUB, REGIONS, PARDONS, RULINGS, EUROPE = "/corrupcion/", "/corrupcion/comunidades/", "/corrupcion/indultos/", "/corrupcion/sentencias-firmes/", "/corrupcion/europa/"
CSV = "/datos/corrupcion/"
PUBLISHED = "2026-12-23"
HOT, BLUE, GREEN, YELLOW, PURPLE, INK, GREY = "#d84a32", kit.SERIES[0], kit.SERIES[2], kit.SERIES[3], kit.SERIES[5], "#17191f", kit.MUTED
YEARS = [str(y) for y in range(2016, 2026)]     # full years of the court series
CGPJ = "https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/"
FGE = "https://www.fiscal.es/memorias/memoria2026/FISCALIA_SITE/capitulo_"
COM = "https://commission.europa.eu/document/download/"
CHAPTER = {   # rule of law report, chapter on Spain, in Spanish
    "2022": COM + "abdcd1f9-681e-43be-980b-f4205c3e0556_es?filename=24_1_194017_coun_chap_spain_es.pdf",
    "2023": COM + "62fdb34b-78d4-4d53-b9ea-67286facc01e_es?filename=24_1_52576_coun_chap_spain_es.pdf",
    "2024": COM + "2bd09a6f-ef56-494a-8303-e0de808ee981_es?filename=24_1_58063_coun_chap_spain_es_0.pdf",
    "2025": COM + "3457bf3b-e321-49af-80fd-de0617ef5b28_es?filename=13_2_63946_coun_chap_spain_es.pdf",
    "2026": COM + "82ce1391-cde5-49e9-9d1b-3f14f4975eb7_es?filename=13_2_coun_chap_spain_es.pdf",
}
SRC = {   # key: (name, address, folder of the raw files, which dates the visit)
    "cgpj": ("Consejo General del Poder Judicial, datos sobre procesos por corrupción", CGPJ, "cgpj"),
    "registro": ("CGPJ, condenas por sentencia firme según el registro de penados", CGPJ + "Poblacion-reclusa-y-condenas-por-procesos-corrupcion/", "cgpj"),
    "presos": ("CGPJ, población reclusa por delitos relacionados con la corrupción", CGPJ + "Poblacion-reclusa-y-condenas-por-procesos-corrupcion/", "cgpj"),
    "ine": ("INE, delitos con condena firme de personas adultas, tabla 25997", "https://www.ine.es/jaxiT3/Tabla.htm?t=25997", "ine"),
    "ine_ccaa": ("INE, delitos con condena firme por comunidad, tabla 26017", "https://www.ine.es/jaxiT3/Tabla.htm?t=26017", "ine"),
    "ine_dur": ("INE, personas condenadas según la duración del procedimiento, tabla 80103", "https://www.ine.es/jaxiT3/Tabla.htm?t=80103", "ine"),
    "boe": ("BOE, reales decretos de indulto", "https://www.boe.es/datosabiertos/", "boe"),
    "fiscalia": ("Fiscalía Anticorrupción, memoria de 2025", FGE + "II/cap_II_6_1.html", "otros"),
    "esperas": ("Fiscalía Anticorrupción, memoria de 2025, apartado 6.6", FGE + "II/cap_II_6_6.html", "otros"),
    "todas": ("Fiscalía General del Estado, memoria de 2025, sentencias de todos los delitos", FGE + "IV/cap_IV_1_1.html", "otros"),
    "sin_datos": ("Fiscalía General del Estado, memoria de 2025, apartado 13.7", FGE + "III/cap_III_13_7.html", "otros"),
    "orga": ("Ministerio de Justicia, Oficina de Recuperación y Gestión de Activos, datos de 2025", "https://www.mjusticia.gob.es/documents/d/asset-library-280467/Datos_estadisticos_2025-Gestion_de_activos", "otros"),
    "indice": ("Transparencia Internacional, Índice de Percepción de la Corrupción 2025", "https://www.transparency.org/en/cpi/2025", "europa"),
    "encuesta": ("Comisión Europea, Eurobarómetro sobre corrupción de 2026", "https://europa.eu/eurobarometer/api/deliverable/download/file?deliverableId=105741", "europa"),
    "greco": ("GRECO, adenda al segundo informe de cumplimiento de España, quinta ronda (en inglés)", "https://rm.coe.int/grecorc5-2025-17-final-eng-add-to-2nd-compliance-report-spain-public/1680b6ce89", "europa"),
    "greco_paises": ("GRECO, informe general de actividad (en inglés)", "https://rm.coe.int/greco-general-activity-report-2026-eng/48802e253b", "europa"),
    "comision": ("Comisión Europea, Informe sobre el Estado de Derecho en 2026, capítulo de España", CHAPTER["2026"], "europa"),
}
CODE = "https://www.boe.es/buscar/act.php?id=BOE-A-1995-25444"
PARDON_LAW = "https://www.boe.es/buscar/act.php?id=BOE-A-1870-4759"
OFFENCES = [   # what each offence of the list means, checked against the Penal Code in force
    ("Prevaricación", "Decidir a sabiendas algo injusto y arbitrario. Hay una versión para licencias y planes urbanísticos y otra para edificios protegidos.", "404, 405, 408, 320 y 322"),
    ("Malversación", "Quedarse con dinero o bienes públicos, dejar que otro lo haga o darles un uso para el que no estaban.", "432 a 435"),
    ("Cohecho", "Pedir, aceptar u ofrecer un soborno.", "419 a 422"),
    ("Tráfico de influencias", "Usar el cargo o una relación personal para que otro cargo decida a favor de alguien.", "428 a 430"),
    ("Fraudes y exacciones ilegales", "Pactar con quien contrata para engañar a la Administración, o cobrar lo que no se debe.", "436 a 438 bis"),
    ("Negociaciones prohibidas", "Sacar partido de un asunto en el que se interviene por el cargo, o asesorar por detrás a quien depende de él.", "439 a 445"),
    ("Custodia de documentos y secretos", "Destruir u ocultar documentos oficiales, o revelar información reservada.", "413 a 418"),
    ("Soborno en negocios internacionales", "Corromper a un cargo público, también extranjero, para conseguir un contrato.", "286 ter"),
]
ASKS = {   # topics of the Commission as they read inside a sentence
    "Fiscal general del Estado": "el estatuto del fiscal general del Estado", "Consejo General del Poder Judicial": "la elección del Consejo General del Poder Judicial", "Grupos de presión": "los grupos de presión",
    "Duración de los grandes casos de corrupción": "la duración de los grandes casos de corrupción", "Conflictos de intereses y declaraciones de patrimonio": "los conflictos de intereses y las declaraciones de patrimonio",
    "Acceso a la información": "el acceso a la información",
}
PLAIN = {   # the ten latest pardons in plain words; checked against the decrees in the tests. A new decree shows its own text
    "BOE-A-2026-26885": "La inhabilitación dura lo mismo, doce años, pero ya no es para cualquier empleo público: es para ser alcalde o tener otro cargo con poder de decisión.",
    "BOE-A-2026-16525": "La prisión baja de cuatro años, seis meses y un día a dos años.",
    "BOE-A-2026-16524": "La prisión baja de tres años a dos.",
    "BOE-A-2026-16521": "Perdona la prisión que quedaba por cumplir, de dos penas de cinco y tres años. El resto de la condena sigue en pie.",
    "BOE-A-2024-22386": "La inhabilitación pasa a ser para cargos de elección o de libre designación, y dura lo mismo. No cambia la prisión.",
    "BOE-A-2021-10471": "Perdona la prisión que quedaba por cumplir.", "BOE-A-2021-10468": "Perdona la prisión que quedaba por cumplir.",
    "BOE-A-2021-10467": "Perdona la prisión que quedaba por cumplir.", "BOE-A-2021-10463": "Perdona la prisión que quedaba por cumplir.",
    "BOE-A-2020-11088": "La prisión baja de dos años, seis meses y un día a un año y tres meses. Siguen la inhabilitación y la multa.",
}
BRIEF = {"Cambia la pena por otra más leve": "Pena más leve", "Perdona una parte de la pena": "Perdona una parte", "Perdona lo que quedaba por cumplir": "Perdona el resto"}     # as in the long table
CARE = "Una persona procesada o investigada es inocente mientras no haya una condena firme."
STYLE = """.case{margin:0 auto 2.4rem;max-width:var(--m)}.case h3{margin-bottom:.15rem}.case .meta{margin:0 0 .5rem;font-size:.86rem;color:var(--mute)}.case p{margin:.5rem 0}.case ul{margin:.5rem 0;padding-left:1.15rem;font-size:.95rem}.case li{margin:.25rem 0}
.case blockquote{margin:.7rem 0;padding:0 0 0 .9rem;border-left:3px solid var(--line);color:var(--ink2);font-size:.95rem}.docs{font-size:.88rem}
td .tag{display:inline-block}.nw{white-space:nowrap}.whole .ts{max-height:none}@media(min-width:760px){.tall .ts{max-height:none}}"""


# --- data and small texts ---------------------------------------------------------------------------------------------

class Data:
    def __init__(self, ctx):
        self.hub, self.pardons, self.europe = (ctx.data(f"corrupcion{x}.json") for x in ("", "_indultos", "_europa"))
        self.regions = ctx.data("corrupcion_comunidades.json")["comunidades"]
        led = ctx.data("corrupcion_sentencias.json")
        self.cases, self.out, self.parties = led["casos"], led["fuera"], led["partidos"]
        self.ctx, self.day = ctx, self.hub["consulta"]
        self.years, self.ine = self.hub["anos"], self.hub["ine"]
        self.core = self.ine["nucleo"]
        self.by = {r["slug"]: r for r in self.regions}
        self.rank = sorted(self.regions, key=lambda r: -self.rate(r))
        self.pop = sum(self.hub["poblacion"][y] for y in YEARS)
        self.rate_all = 1e5 * sum(r["total"]["personas"] for r in self.regions) / self.pop
        self.final_all = 1e5 * sum(r["firmes_total"] for r in self.regions) / self.pop

    def total(self, field: str) -> int:
        return sum(self.years[y][field] for y in YEARS)

    def rate(self, r: dict) -> float:
        """People sent to trial per year and 100,000 inhabitants, 2016-2025."""
        return 1e5 * r["total"]["personas"] / sum(r["poblacion"][y] for y in YEARS)

    def final(self, r: dict) -> float:
        return 1e5 * r["firmes_total"] / sum(r["poblacion"][y] for y in YEARS)

    def src(self, *keys: str) -> str:
        """Linked sources with the day they were read."""
        days = {self.hub["consultas"][SRC[k][2]] for k in keys}
        return "; ".join(f"[{SRC[k][0]}]({SRC[k][1]})" for k in keys) + f". Consulta: {join([fecha(x) for x in sorted(days)])}."


def fall(a: float, b: float) -> str:
    """Relative change with sign: 411 -> 114 is −72 %."""
    v = round(100 * (b - a) / a)
    return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v)} %"


def quarter(q: str, short: bool = False) -> str:
    ordinal = ("primer", "segundo", "tercer", "cuarto")[int(q[-1]) - 1]
    return f"{q[-1]}T {q[2:4]}" if short else f"{ordinal} trimestre de {q[:4]}"


def change(v: float) -> str:
    """Points gained or lost, with sign: −10, +11, 0."""
    v = round(v)
    return "0" if not v else f"{'+' if v > 0 else '−'}{abs(v)}"


def word(n: int) -> str:
    """Small numbers in words, for running text."""
    return ("cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez")[n] if 0 <= n <= 10 else num(n)


def day(iso: str) -> str:
    """2026-12-21 -> 21-12-2026, for tables."""
    return "-".join(reversed(iso.split("-")))


def said(r: dict) -> str:
    """Name of a region inside a sentence: Baleares, el País Vasco, la Comunitat Valenciana."""
    return r["en"].removeprefix("en ")


def short(r: dict) -> str:
    return {"Illes Balears": "Baleares", "Comunitat Valenciana": "C. Valenciana", "Comunidad de Madrid": "C. de Madrid", "Región de Murcia": "Murcia"}.get(r["nombre"], r["nombre"])


def whole(html: str, always: bool = True) -> str:
    """A table shown at full height. With always=False a phone keeps the scrolling box."""
    return f'<div class="{'whole' if always else 'tall'}">{html}</div>'


def signed_by(name: str) -> str:
    """Felipe González -> González; José Luis Rodríguez Zapatero -> Rodríguez Zapatero."""
    return {"José Luis Rodríguez Zapatero": "Rodríguez Zapatero"}.get(name, name.split()[-1])


def boe(ref: str) -> str:
    return f'<span class="nw">{link(f"https://www.boe.es/diario_boe/txt.php?id={ref}", ref)}</span>'


def downloads(files: list[tuple[str, str]]) -> str:
    return section("Descargar los datos", bullets([f"[{t}]({CSV}{f})" for f, t in files]), id="descargas")


def source_list(d: Data, *keys: str) -> str:
    return section("Fuentes", bullets([f"[{SRC[k][0]}]({SRC[k][1]}), consultado el {fecha(d.hub['consultas'][SRC[k][2]])}." for k in keys]), id="fuentes")


def page(d: Data, path: str, *, title: str, h1: str, description: str, dek: str, crumb: str, body: list[str], faq: list[tuple[str, str]] = (), files: list[tuple[str, str]] = (), sources: tuple[str, ...] = (),
         eyebrow: str = "Corrupción · datos oficiales", links: list[tuple[str, str]] = (), parents: list[tuple[str, str]] = (), dataset: str = "", temporal: str = "2015/2026", cls: str = "") -> Page:
    q, ld = kit.faq(list(faq)) if faq else ("", None)
    p = Page(path=path, title=title, h1=h1, description=description, dek=dek, crumb=crumb, eyebrow=eyebrow, links=list(links), crumbs=list(parents), kind="article", published=PUBLISHED, modified=d.day, cls=cls,
             brand=len(title) <= 60, style=STYLE, body="".join(body) + q + (downloads(files) if files else "") + (source_list(d, *sources) if sources else ""))
    p.ld = [kit.article_ld(p)] + ([ld] if ld else [])
    if dataset:
        p.ld.append(kit.dataset_ld(path, dataset, description, [(CSV + f, "text/csv") for f, _ in files], [SRC[k][:2] for k in sources], temporal=temporal, modified=d.day,
                                   keywords=["corrupción", "España", "condenas por corrupción", "indultos", "procesos judiciales"]))
    return p


UP = [("Corrupción", HUB)]


# --- hub ----------------------------------------------------------------------------------------------------------------

def series(d: Data) -> list[tuple[str, str, dict[str, float], str]]:
    """The five series that are usually quoted one by one: (name, color, {year: value}, unit)."""
    return [
        ("Personas procesadas", HOT, {y: d.years[y]["personas"] for y in YEARS}, "personas"),
        ("Causas nuevas de Anticorrupción", YELLOW, d.hub["fiscalia"]["series"]["nuevos"], "causas"),
        ("Delitos con condena firme", GREEN, {y: d.core[y] for y in YEARS}, "delitos"),
        ("Nota en el índice de percepción", BLUE, {y: v for y, v in d.europe["indice"]["nota"]["ES"].items() if y >= "2016"}, "puntos sobre 100"),
        ("La ven extendida en España", PURPLE, {y: v for y, v in d.europe["encuesta"]["extendida"]["ES"].items() if y >= "2016"}, "% de encuestados"),
    ]


def consolidated(d: Data) -> str:
    rows, base, span = series(d), "2017", [str(y) for y in range(2016, 2027)]
    chart = kit.lines([{"name": n, "color": c, "points": [(int(y), 100 * v[y] / v[base] if y in v else None) for y in span]} for n, c, v, _ in rows], fmt=num, ref=("", 100), ymax=165)
    people, _, final, _, survey = (r[2] for r in rows)
    values = table(["Dato", *((y, "n") for y in span)], [[f"{n} ({u})", *(num(v[y]) if y in v else "sin dato" for y in span)] for n, _, v, u in rows], sort=False, caption="Valores reales de cada serie")
    starts = ("2016", "2017", "2018", "2019", "2021", "2024")
    moves = table(["Dato", *((f"desde {y}", "n") for y in starts)], [[n, *(fall(v[y], v["2025"]) if y in v else "sin dato" for y in starts)] for n, _, v, _ in rows], sort=False, caption="Cambio hasta 2025 según el año de partida")
    new = d.hub["fiscalia"]["series"]["nuevos"]
    return figure("foto-completa", f"Hay un {fall(people['2017'], people['2025'])[1:]} menos de personas procesadas que en 2017, y la percepción es casi la misma", chart,
                  dek="Cinco datos que suelen citarse por separado, juntos. Cada línea dice cuánto ha cambiado ese dato desde 2017, el primer año en que existen los cinco: 100 es su nivel de ese año. No compara cantidades entre sí.",
                  source=d.src("cgpj", "fiscalia", "ine", "indice", "encuesta"), table_html=values + moves,
                  notes=f"El año de partida cambia la cifra, no el sentido: las personas procesadas bajan un {fall(people['2016'], people['2025'])[1:]} desde 2016, el año completo más alto, y un {fall(people['2019'], people['2025'])[1:]} desde 2019. "
                        "Las condenas firmes no van en una sola dirección: en 2025 hay menos que en 2016 y más que en 2024. La encuesta no se hizo todos los años; los puntos sueltos son de 2017 y 2019.") + prose(
        f"**No prueba que haya menos corrupción.** Llegan menos personas a los tribunales y la Fiscalía Anticorrupción abre menos causas ({new['2017']} en 2017, {new['2025']} en 2025), pero eso también ocurre cuando se investiga menos o más despacio.",
        f"**Tampoco prueba que todo quede impune.** En 2025 hubo {num(final['2025'])} delitos de corrupción con condena firme. En 2024 fueron {num(final['2024'])} y en 2016, {num(final['2016'])}.",
        f"**Lo que sí muestra:** la opinión y los tribunales no se mueven a la vez. Nueve de cada diez españoles ven la corrupción extendida, igual con 411 personas procesadas al año que con 114." if survey["2026"] >= 85 and (people["2017"], people["2025"]) == (411, 114) else "")


def hub_courts(d: Data) -> str:
    Y, last = d.years, d.hub["ultimo_trimestre"]
    q = d.hub["trimestres"]
    first = q["2015T3"]["personas"] + q["2015T4"]["personas"]
    mid, late = [Y[y]["personas"] for y in ("2018", "2019", "2020", "2021")], [Y[y]["personas"] for y in ("2024", "2025")]
    now, per = Y["2025"], lambda n, y: 1e5 * n / d.hub["poblacion"][y]
    detail = table(["Año", ("Personas procesadas", "n"), ("De ellas, mujeres", "n"), ("Empresas y otras entidades", "n"), ("Procesos", "n"), ("Sentencias", "n"), ("Con condena", "n"), ("Absoluciones", "n")],
                   [[y, *(num(Y[y][k]) for k in ("personas", "mujeres", "juridicas", "procedimientos", "sentencias", "condenatorias", "absolutorias"))] for y in YEARS])
    fig1 = figure("por-ano", f"De {num(Y['2016']['personas'])} personas procesadas en 2016 a {num(now['personas'])} en 2025", columns([(y, Y[y]["personas"]) for y in YEARS]),
                  dek=f"Toda España. En la segunda mitad de 2015, cuando empieza la serie, fueron {num(first)}. Entre 2018 y 2021 se movió entre {min(mid)} y {max(mid)}; en 2024 fueron {late[0]}.", source=d.src("cgpj"), table_html=detail)
    fig2 = figure("por-trimestre", f"El último trimestre publicado, el tercero de 2026, suma {num(q[last]['personas'])} personas en {q[last]['procedimientos']} procesos", columns([(quarter(k, True), v["personas"]) for k, v in q.items()], every=12),
                  dek="Personas procesadas en cada trimestre desde 2015. Una sola causa con muchos acusados levanta una columna entera.", source=d.src("cgpj"),
                  table_html=table(["Trimestre", ("Personas procesadas", "n"), ("Procesos", "n"), ("Sentencias", "n"), ("Con condena", "n")], [[quarter(k, True), *(num(v[f]) for f in ("personas", "procedimientos", "sentencias", "condenatorias"))] for k, v in reversed(q.items())]))
    total, yes, no = d.total("sentencias"), d.total("condenatorias"), d.total("absolutorias")
    every = d.hub["contexto"]["todos_los_delitos"]
    deals, deals_all = 100 * d.total("conformidad") / yes, 100 * every["conformidad"] / every["condenatorias"]
    names, colors = ["Condena pactada", "Condena tras el juicio", "Absolución"], ["#203c73", BLUE, "#6f747b"]
    three = lambda v: [v["conformidad"], v["condenatorias"] - v["conformidad"], v["absolutorias"]]  # noqa: E731
    groups = [("Corrupción, 2016-2025", three({k: d.total(k) for k in now})), ("Corrupción, 2025", three(now)), ("Todos los delitos, 2025", three(every))]
    fig3 = figure("resultado", f"Se absuelve en {num(100 * no / total)} de cada 100 sentencias por corrupción; en el conjunto de los delitos, en {num(100 * every['absolutorias'] / every['sentencias'])}", stacked(groups, names, colors, lambda v: pct(v, 0)),
                  dek=f"De {num(total)} sentencias dictadas entre 2016 y 2025, {num(yes)} condenaron a alguien y {num(no)} absolvieron a todos.", source=d.src("cgpj", "todas"),
                  notes="Son sentencias del tribunal que juzga el caso; muchas se recurren después. El dato de todos los delitos es de 2025, suma juzgados de lo penal y audiencias provinciales y lo cuenta la Fiscalía, con un método que puede no ser idéntico.",
                  table_html=table(["Corrupción", ("Condena pactada", "n"), ("Condena de todos tras el juicio", "n"), ("Condena de unos y absolución de otros", "n"), ("Absolución", "n"), ("Sentencias", "n"), ("% que absuelve", "n")],
                                   [[y, *(Y[y][k] for k in ("conformidad", "sin_conformidad", "parcial", "absolutorias", "sentencias")), pct(100 * Y[y]["absolutorias"] / Y[y]["sentencias"], 0)] for y in YEARS]))
    return (section("Qué es un caso en estos datos", prose("El Consejo General del Poder Judicial (CGPJ), el órgano de gobierno de los jueces, publica cada trimestre los procesos por corrupción desde 2015. Cuenta una parte del camino:"), bullets([
        "**Persona procesada:** un juez ha decidido abrirle juicio o la ha procesado, un paso previo en las causas más graves. No es una condena. Se cuenta una vez, en el trimestre de esa decisión, y por eso los trimestres se pueden sumar. Quien está en dos causas cuenta dos veces. Las empresas acusadas van aparte.",
        "**Lo que queda fuera:** las investigaciones que no han llegado a ese punto y las que se archivan.",
        "**Sentencia:** la del tribunal que juzga el caso. No cuenta lo que pase en los recursos.",
        "**Delitos:** los de la tabla. Casi todos los comete quien tiene un cargo o empleo público. No están la corrupción entre empresas, la financiación ilegal de partidos ni los delitos fiscales.",
    ]), whole(table(["Delito", "Qué es", "Artículos del Código Penal"], [list(x) for x in OFFENCES], sort=False, limit_note=f"Resumen nuestro. El texto completo está en el [Código Penal]({CODE}).")), id="que-se-cuenta")
        + section("Cuántas personas llegan a juicio por corrupción", fig1, fig2, prose(f"En proporción a la población, son {num(per(now['personas'], '2025'), 2)} personas por cada 100.000 habitantes en 2025 y {num(per(Y['2016']['personas'], '2016'), 2)} en 2016. {CARE}"), id="casos")
        + section("Cómo acaban los juicios", fig3, prose(f"También hay menos acuerdos. El {pct(deals, 0)} de las condenas por corrupción son pactadas: la persona acusada acepta la pena que pide la Fiscalía y se evita el juicio. En el conjunto de los delitos lo son el {pct(deals_all, 0)}."), id="sentencias"))


def hub_final(d: Data) -> str:
    ine, i25 = d.ine, d.ine["anos"].index(2025)
    kinds = sorted(((ine["nombres"][k], v[i25]) for k, v in ine["delitos"].items() if k in ("19.1", "19.4", "19.5", "19.6", "19.7", "19.8", "19.9")), key=lambda t: -t[1])
    three = 100 * sum(v for _, v in kinds[:3]) / d.core["2025"]
    reg = [r for r in d.hub["registro"] if r["trimestre"][:4] == "2024"]
    people, cases = sum(r["condenados"] for r in reg), sum(r["causas"] for r in reg)
    jail = d.hub["prision"]
    whole, disobey = ine["delitos"]["19"][i25], ine["delitos"]["19.3"][i25]
    fig1 = figure("firmes", f"{num(d.core['2025'])} delitos de corrupción con condena firme en 2025; en 2016 fueron {num(d.core['2016'])}", columns([(y, v) for y, v in d.core.items()], every=2),
                  dek="Una condena es firme cuando ya no se puede recurrir. Aquí se cuentan delitos, no personas: a una misma persona pueden condenarla por varios.", source=d.src("ine"),
                  notes=f"El INE agrupa en «delitos contra la Administración pública» {num(whole)} en 2025. De ellos, {num(disobey)} son de desobediencia, que no es corrupción, y por eso aquí no se suman.",
                  table_html=table(["Delito", *((str(y), "n") for y in ine["anos"])], [[ine["nombres"][k], *(num(x) for x in v)] for k, v in sorted(ine["delitos"].items()) if k in ine["nombres"]], sort=False))
    fig2 = figure("firmes-por-delito", f"Prevaricación, malversación y cohecho suman {num(three)} de cada 100 delitos con condena firme", bars(kinds), dek="Delitos de corrupción con condena firme en 2025, por tipo.", source=d.src("ine"),
                  notes=f"En 2025 hubo {num(ine['delitos']['A'][i25])} delitos de todo tipo con condena firme. Los de esta lista son {num(1e4 * d.core['2025'] / ine['delitos']['A'][i25])} de cada 10.000.")
    jailed = join([f"{num(n)} por {k[:1].lower() + k[1:]}" for k, n in sorted(jail["delitos"].items(), key=lambda t: -t[1])[:3]])
    return section("Condenas firmes por corrupción", fig1, fig2, prose(
        f"**¿Y cuántas personas?** El registro de penados da {num(people)} personas con condena firme en {num(cases)} causas en 2024. No hay nada publicado de 2025. Hasta mediados de 2022 ese registro contaba de otra forma, así que no se puede comparar con los años anteriores ([datos del CGPJ]({SRC['registro'][1]})).",
        f"**En prisión** había {num(jail['total'])} personas con uno de estos delitos como delito principal el {fecha(jail['fecha'])}: {jailed}, entre otros. Son el {pct(100 * jail['total'] / jail['presos'], 2)} de los {num(jail['presos'])} presos de España. Es la única fecha que se ha publicado ([datos del CGPJ]({SRC['presos'][1]}))."), id="condenas-firmes")


def hub_time(d: Data) -> str:
    w = d.hub["fiscalia"]["esperas"]
    group = lambda t: [t[0], t[1] + t[2], t[3] + t[4], sum(t[5:])]  # noqa: E731
    names, colors = ["Menos de 1 año", "De 1 a 3 años", "De 3 a 5 años", "5 años o más"], ["#5d7f9d", "#3d6489", "#c2553d", "#8c2b1b"]
    courts = w["tribunales"]
    everyone = [sum(x) for x in zip(*(c["tramos"] for c in courts.values()))]
    waiting = sum(c["estados"]["sin fecha"] for c in courts.values())
    own, dur = d.hub["espera_sentencias"], d.hub["duracion"]
    fig = figure("espera", f"{num(w['tres_o_mas'])} de {num(w['total'])} causas de Anticorrupción tardan tres años o más en ir de la acusación al juicio",
                 stacked([(f"Todas ({w['total']} causas)", group(everyone)), *((f"{n} ({c['causas']})", group(c["tramos"])) for n, c in courts.items())], names, colors, lambda v: pct(v, 0)),
                 dek=f"Situación a {fecha(w['fecha'])}. El reloj empieza cuando la Fiscalía presenta su acusación y se detiene el primer día de juicio. La mitad espera más de {num(w['mediana'], 1)} años; la que más, {num(max(c['maximo'] for c in courts.values()), 1)}.",
                 source=d.src("esperas"), notes=f"La investigación, que va antes, no está contada. {num(waiting)} causas no tenían fecha de juicio: su espera es, como mínimo, la que se ve. Una causa grande se parte en piezas y cada una cuenta. Hay también delitos económicos y de crimen organizado.",
                 table_html=table(["Espera", *((n, "n") for n in courts)], [[band, *(c["tramos"][i] for c in courts.values())] for i, band in enumerate(w["tramos"])], sort=False))
    return section("Cuánto tarda un caso de corrupción", fig, prose("**La duración completa no se publica.** Ningún organismo dice cuánto pasa entre los hechos y la condena firme en los casos de corrupción. Hay tres pistas:"), bullets([
        f"En [nuestra lista de sentencias firmes]({RULINGS}) pasan {num(own['mediana'])} años entre el último año de los hechos y la decisión final. Es la mediana de {own['casos']} casos con fechas, que van de {own['minimo']} a {own['maximo']} años. Son casos conocidos, no una muestra.",
        f"Para todos los delitos juntos, el {pct(100 * dur['Menos de 1 año'] / dur['Total'], 0)} de las personas condenadas en 2025 tuvo un procedimiento de menos de un año ([INE]({SRC['ine_dur'][1]})).",
        f"La Comisión Europea pide a España desde 2022 que acorte las investigaciones y los juicios por corrupción de alto nivel. [Sigue pendiente]({EUROPE}#comision)."]), id="tiempo")


def region_bars(d: Data, hot: str = "") -> str:
    rows = [(r["nombre"], d.rate(r), f"{REGIONS}{r['slug']}/", HOT if r["slug"] == hot else GREY if hot else None, f"{num(r['total']['personas'])} personas") for r in d.rank]
    rows.append(("Todas juntas", d.rate_all, None, INK, f"{num(sum(r['total']['personas'] for r in d.regions))} personas"))
    return bars(sorted(rows, key=lambda t: -t[1]), lambda v: num(v, 2))


def hub(d: Data) -> Page:
    Y, now, p, e = d.years, d.years["2025"], d.pardons, d.europe
    f, g = d.hub["fiscalia"]["esperas"], e["greco"]["recuento"]
    total, n = sum(v[0] for v in p["anos"].values()), sum(v[1] for v in p["anos"].values())
    cpi, ask = e["indice"], e["encuesta"]
    top, second = d.rank[0], d.rank[1]
    pending = [r for r in e["comision"]["recomendaciones"] if r["pendiente"]]
    since96 = [(y, v[1]) for y, v in p["anos"].items() if y >= "1996"]
    og = d.hub["contexto"]["orga"]
    row_dates = d.hub["supremo"]
    body = [
        stats([("Personas procesadas en 2025", num(now["personas"]), f"en {num(now['procedimientos'])} procesos; en 2016 fueron {num(Y['2016']['personas'])}"),
               ("Sentencias que condenan", pct(100 * d.total("condenatorias") / d.total("sentencias"), 0), f"{num(d.total('condenatorias'))} de {num(d.total('sentencias'))} entre 2016 y 2025; no todas son firmes"),
               ("Espera hasta el juicio", f"{num(f['mediana'], 1)} años", f"mediana de {num(f['total'])} causas de Anticorrupción, desde la acusación"),
               ("Indultos desde 1996", num(n), f"por delitos de corrupción, de {num(total)} concedidos")]),
        consolidated(d), hub_courts(d), hub_final(d), hub_time(d),
        section("Casos de corrupción por comunidades", figure("comunidades", f"{cap(said(top))} y {said(second)} tienen más personas procesadas por habitante que el resto", region_bars(d),
                dek="Personas procesadas al año por cada 100.000 habitantes, media de 2016 a 2025. Pulsa en una comunidad para ver su página.", source=d.src("cgpj"),
                notes="Cuenta la comunidad del tribunal. No incluye la Audiencia Nacional ni el Tribunal Supremo. Más procesos no significa más corrupción: también depende de cuánto se investiga."),
                prose(f"[Todas las comunidades comparadas, con las condenas firmes y lo que hay detrás]({REGIONS})."), id="por-comunidades"),
        section("Indultos por corrupción", figure("indultos", f"{num(n)} indultos por delitos de corrupción desde 1996; {p['anos']['2026'][1]} en 2026", columns(since96, every=5),
                dek=f"Reales decretos que nombran malversación, prevaricación, cohecho u otro delito de corrupción. En 2000 el Gobierno firmó {num(p['mayor_dia'][1])} indultos de todo tipo en un solo día.", source=d.src("boe")),
                prose(f"[La lista completa, por Gobierno, delito y qué se perdonó]({PARDONS})."), id="indultos-por-corrupcion"),
        section("Lo que se percibe y lo que se juzga", prose(
            f"En 2026, el {pct(ask['extendida']['ES']['2026'], 0)} de los españoles cree que la corrupción está extendida en su país; en la Unión Europea, el {pct(ask['extendida']['UE']['2026'], 0)}. A la vez, el {pct(ask['preguntas']['vivido']['ES'], 0)} dice haber vivido o visto un caso en el último año, casi lo mismo que en la UE ({pct(ask['preguntas']['vivido']['UE'], 0)}).",
            "No es una contradicción. Son tres cosas distintas:"), bullets([
                f"**El índice de percepción** resume lo que piensan expertos y empresas. España tiene {cpi['nota']['ES']['2025']} puntos de 100 y el puesto {cpi['puesto']['2025']} de {cpi['paises']}. No cuenta casos.",
                "**La encuesta** recoge lo que cree la gente, haya vivido un caso o no.",
                "**Los tribunales** cuentan lo que se descubre, se investiga y se lleva a juicio, a menudo muchos años después."]),
            prose(f"[España frente a Portugal, Italia, Francia y Alemania, y las tareas que Europa le pide]({EUROPE})."), id="percepcion"),
        section("Lo que Europa pide y sigue pendiente", prose(
            f"El grupo contra la corrupción del Consejo de Europa (GRECO) hizo a España {sum(g)} recomendaciones sobre el Gobierno, la Policía y la Guardia Civil. En su último informe, de junio de 2025, {'**no da ninguna por aplicada del todo**' if not g[0] else f'da {g[0]} por aplicadas del todo'}: {g[1]} lo están en parte y {g[2]} siguen sin aplicar.",
            f"La Comisión Europea mantiene abiertos {word(len(pending))} asuntos en su informe de 2026: {join([ASKS[r['tema']] for r in pending])}. [Cada recomendación, con su estado y su documento]({EUROPE}#greco)."), id="europa"),
        section("Corrupción por partidos", prose(
            "Ningún organismo oficial cuenta la corrupción por partidos: las estadísticas de los jueces, del INE y de la Fiscalía no dicen el partido de nadie.",
            f"Hemos hecho lo que sí se puede comprobar: una lista de {len(d.cases)} casos con sentencia firme en los que un documento oficial dice qué partido gobernaba o tuvo que pagar. **No está completa y no lleva totales por partido**, porque sumar filas no dice qué partido es más corrupto: los partidos no han gobernado lo mismo ni durante los mismos años.",
            f"[Ver la lista, caso a caso]({RULINGS})."), id="partidos"),
        section("Lo que estos datos no dicen", bullets([
            f"**Cuántas investigaciones hay abiertas.** La propia Fiscalía revisó las de todas las provincias en abril de 2026 y concluye que «a fecha de hoy no se cuenta con datos estadísticos fiables» ([memoria de 2025]({SRC['sin_datos'][1]})).",
            "**Cuánta corrupción hay.** Se ve la que se descubre y se juzga. La que nadie denuncia no está en ninguna parte.",
            f"**Qué hace el Tribunal Supremo.** En {len(d.hub['trimestres'])} trimestres, su fila en los datos del CGPJ tiene cifras en {len(row_dates)}. No recoge, por ejemplo, la [condena de junio de 2026]({RULINGS}#mascarillas) a un exministro por la compra de mascarillas. No sabemos por qué.",
            f"**Cuánto dinero se perdió y cuánto se ha recuperado.** Nadie publica la suma. La oficina que gestiona los bienes decomisados ingresó {num(og['ingresos'] / 1e6, 1)} millones de euros en 2025 por todos los delitos juntos; de sus {num(og['expedientes'])} expedientes nuevos, {og['cohecho']} eran por cohecho ([datos oficiales]({SRC['orga'][1]})).",
            "**Si el atasco crece.** El CGPJ publica las causas pendientes, pero no cuadran con las que entran y salen. Por eso no las usamos para medir retrasos."]), id="limites"),
    ]
    reg = [r for r in d.hub["registro"] if r["trimestre"][:4] == "2024"]
    faq = [
        ("¿Cuántos casos de corrupción hay en España?", f"Depende de qué se cuente. En 2025 los jueces abrieron juicio o procesaron a {num(now['personas'])} personas en {num(now['procedimientos'])} procesos. Cuántas investigaciones hay en marcha no se sabe: la Fiscalía dice que no tiene datos fiables."),
        ("¿Cuántos condenados por corrupción hay?", f"En 2024, el último año publicado, {num(sum(r['condenados'] for r in reg))} personas con condena firme en {num(sum(r['causas'] for r in reg))} causas. En prisión había {num(d.hub['prision']['total'])} personas por estos delitos el {fecha(d.hub['prision']['fecha'])}."),
        ("¿Qué comunidad tiene más casos de corrupción?", f"Por habitante, {said(top)}: {num(d.rate(top), 1)} personas procesadas al año por cada 100.000 habitantes, frente a {num(d.rate_all, 1)} en el conjunto. En número total, Andalucía, con {num(d.by['andalucia']['total']['personas'])} en diez años. Eso mide lo que llega a los tribunales, no cuánta corrupción hay."),
        ("¿Qué partido tiene más casos de corrupción?", f"No hay ningún recuento oficial. Publicamos una [lista de {len(d.cases)} casos con sentencia firme]({RULINGS}) con el documento que prueba cada uno, sin totales por partido."),
        ("¿Se puede indultar a un condenado por corrupción?", f"Sí. Desde 1996 el Gobierno ha firmado {num(n)} indultos por estos delitos, {p['anos']['2026'][1]} de ellos en 2026. La Constitución lo prohíbe para la responsabilidad penal del presidente y de los miembros del Gobierno ([artículo 102.3](https://www.boe.es/buscar/act.php?id=BOE-A-1978-31229#a102))."),
        ("¿En qué puesto está España en el índice de percepción de la corrupción?", f"En el {cpi['puesto']['2025']} de {cpi['paises']} países, con {cpi['nota']['ES']['2025']} puntos sobre 100, en la edición de 2025. Entre los 27 de la Unión Europea ocupa el {cpi['puesto_ue']}."),
    ]
    files = [("procesos_cgpj.csv", "Procesos, personas y sentencias por trimestre, tribunal y comunidad (CSV)"), ("condenas_firmes_ine.csv", "Delitos con condena firme, por tipo y año (CSV)"),
             ("condenas_firmes_registro.csv", "Personas y causas con condena firme, por trimestre (CSV)"), ("fiscalia_anticorrupcion.csv", "Fiscalía Anticorrupción: causas nuevas, acusaciones y espera hasta el juicio (CSV)")]
    return page(d, BASE, title="Corrupción en España: datos de casos, juicios y condenas", crumb="Corrupción",
                h1=f"Corrupción en España: {num(now['personas'])} personas procesadas y {num(now['condenatorias'])} sentencias de condena en 2025",
                description="Cuántos casos de corrupción llegan a juicio en España, cuántos acaban en condena, cuánto se tarda, dónde y a quién se indulta. Datos oficiales desde 2015.",
                dek="Cuántos casos llegan a los tribunales, cómo acaban, cuánto tardan, a quién se indulta y qué pide Europa, con la fuente enlazada en cada dato. Al final, lo que estas fuentes no cuentan.",
                links=[("Por comunidades", REGIONS), ("Indultos", PARDONS), ("Sentencias firmes y partidos", RULINGS), ("Percepción y Europa", EUROPE)], body=body, faq=faq, files=files,
                sources=("cgpj", "ine", "fiscalia", "esperas", "todas", "sin_datos", "orga"), dataset="Procesos y condenas por corrupción en España")


# --- regions ------------------------------------------------------------------------------------------------------------

def peak(r: dict) -> tuple[str, int, float]:
    """Quarter with most people and its share of the ten years."""
    q, n = r["mayor_trimestre"]
    return q, n, 100 * n / (r["total"]["personas"] or 1)


def regions_index(d: Data) -> Page:
    over = [r for r in d.rank if d.rate(r) > d.rate_all]
    top, second, third = d.rank[:3]
    lead = [r["slug"] for r in sorted(d.regions, key=lambda r: -d.final(r))]
    label = {r["slug"]: 1.9 if r in d.rank[:4] or lead.index(r["slug"]) < 4 else 1.5 for r in d.regions}      # under 2: no label may touch another dot
    pts = [{"x": d.rate(r), "y": d.final(r), "name": short(r), "size": 3.5 + (r["poblacion"]["2025"] / 1e6) ** 0.5 * 3, "label": label[r["slug"]]} for r in d.regions]
    fig1 = figure("dos-fuentes", f"{cap(said(top))} destaca en las dos fuentes: {num(d.rate(top), 1)} personas procesadas y {num(d.final(top), 1)} delitos con condena firme al año por cada 100.000 habitantes",
                  scatter(pts, xlabel="Personas procesadas al año por cada 100.000 habitantes", ylabel="Delitos con condena firme al año por cada 100.000 habitantes", xfmt=lambda v: num(v, 1), yfmt=lambda v: num(v, 1), xref=("Todas juntas", d.rate_all), yref=("Todas juntas", d.final_all)),
                  dek="Media de 2016 a 2025. A la derecha, las comunidades con más personas procesadas; arriba, las que tienen más delitos con condena firme. El tamaño del círculo es su población. Con las dos a la vez se ve que el orden cambia según lo que se mida.",
                  source=d.src("cgpj", "ine_ccaa"), notes="El INE asigna cada condena a la comunidad del tribunal que la dicta. La Audiencia Nacional y el Tribunal Supremo están en Madrid, así que con esa regla sus condenas suben la cifra de Madrid. En los datos del CGPJ van aparte.")
    fig2 = figure("personas", f"{cap(word(len(over)))} comunidades superan la media: {join([said(r) for r in over])}", region_bars(d),
                  dek="Personas procesadas al año por cada 100.000 habitantes, media de 2016 a 2025. Pulsa en una comunidad para ver su página.", source=d.src("cgpj"))
    lumps = sorted((r for r in d.regions if r["total"]["personas"] >= 30), key=lambda r: -peak(r)[2])
    few = [said(r) for r in d.regions if r["total"]["procedimientos"] < 10]
    rows = []
    for r in d.rank:
        t = r["total"]
        rows.append([link(f"{REGIONS}{r['slug']}/", r["nombre"]), (num(t["personas"]), t["personas"]), (num(d.rate(r), 2), round(d.rate(r), 3)), (num(t["procedimientos"]), t["procedimientos"]), (num(t["sentencias"]), t["sentencias"]),
                     (pct(100 * t["condenatorias"] / t["sentencias"], 0) if t["sentencias"] >= 20 else f"{t['condenatorias']} de {t['sentencias']}" if t["sentencias"] else "—", round(100 * t["condenatorias"] / t["sentencias"]) if t["sentencias"] else -1),
                     (num(r["firmes_total"]), r["firmes_total"]), (num(d.final(r), 2), round(d.final(r), 3)), (num(r["indultos"]), r["indultos"])])
    full = table(["Comunidad", ("Procesadas", "n"), ("Por 100.000 y año", "n"), ("Procesos", "n"), ("Sentencias", "n"), ("Condenan", "n"), ("Delitos firmes", "n"), ("Por 100.000 y año", "n"), ("Indultos", "n")], rows, raw=(0,),
                 limit_note="Personas procesadas, procesos y sentencias, según el CGPJ; delitos con condena firme, según el INE. Son totales de 2016 a 2025 y, al lado, la media al año por cada 100.000 habitantes. Indultos por corrupción, desde 1996. Con menos de 20 sentencias no damos porcentaje. Andalucía incluye Ceuta y Melilla, que dependen de su Tribunal Superior de Justicia: el CGPJ las cuenta ahí, y hemos sumado también su población y sus condenas, que el INE da aparte.")
    pend = sum(r["pendientes"] for r in d.regions)
    heavy = lumps[:3]
    body = [
        stats([("Más personas procesadas por habitante", cap(said(top)), f"{num(d.rate(top), 2)} al año por cada 100.000; todas juntas, {num(d.rate_all, 2)}"),
               ("Más en número total", "Andalucía", f"{num(d.by['andalucia']['total']['personas'])} personas en diez años"),
               ("Menos", "Navarra", f"ninguna en los datos del CGPJ, pero {num(d.by['navarra']['firmes_total'])} delitos con condena firme en los del INE")]),
        fig1, fig2,
        section("Por qué más casos no significa más corrupción", bullets([
            f"**Un solo trimestre cambia el orden.** {cap(heavy[0]['en'])}, {peak(heavy[0])[1]} de las {num(heavy[0]['total']['personas'])} personas entraron en los mismos tres meses; {heavy[1]['en']}, {peak(heavy[1])[1]} de {num(heavy[1]['total']['personas'])}, y {heavy[2]['en']}, {peak(heavy[2])[1]} de {num(heavy[2]['total']['personas'])}.",
            "**Hay que descubrirla.** Un caso aparece aquí si alguien lo denuncia, se investiga y un juez ve motivos para juzgarlo. Una comunidad con pocos casos puede tener poca corrupción o poca investigación.",
            f"**Es la comunidad del tribunal.** Lo que juzga la Audiencia Nacional, en Madrid, no aparece en ninguna comunidad: son {num(sum(d.hub['organos'][y]['Audiencia Nacional']['personas'] for y in YEARS))} personas procesadas en diez años.",
            f"**Con pocos casos no hay tendencia.** {cap(join(few))} tienen menos de diez procesos en diez años."]), id="por-que"),
        section("Las 17 comunidades en una tabla", whole(full), prose(f"Al acabar septiembre de 2026 quedaban {num(pend)} causas pendientes de sentencia en las comunidades, {num(d.by['andalucia']['pendientes'])} de ellas en Andalucía. Es el recuento del CGPJ, que no cuadra del todo con las que entran y salen."), id="tabla"),
    ]
    faq = [("¿Cuál es la comunidad más corrupta de España?", f"No hay un dato que lo mida. Lo que se sabe es cuántas personas llegan a juicio: por habitante, {join([said(r) for r in (top, second, third)])} son las que más tienen entre 2016 y 2025."),
           ("¿Por qué Navarra no tiene ningún caso?", f"En los datos del CGPJ no aparece ningún proceso en Navarra desde 2015. El INE sí cuenta {num(d.by['navarra']['firmes_total'])} delitos con condena firme de 2016 a 2025. Las dos fuentes no miden lo mismo y no sabemos por qué se separan tanto aquí.")]
    return page(d, f"{BASE}comunidades/", title="Casos de corrupción en España por comunidades autónomas", crumb="Por comunidades",
                h1=f"Casos de corrupción por comunidades: {said(top)} y {said(second)}, a la cabeza por habitante",
                description=f"Personas procesadas y condenas firmes por corrupción en las 17 comunidades, por habitante, de 2016 a 2025. Quién encabeza la tabla y qué no se puede concluir.",
                dek="Personas procesadas, sentencias, condenas firmes e indultos en cada comunidad, en proporción a su población. Y por qué la tabla no dice dónde hay más corrupción.",
                parents=UP, body=body, faq=faq, files=[("procesos_cgpj.csv", "Procesos por trimestre y comunidad (CSV)"), ("condenas_firmes_ine_comunidades.csv", "Delitos con condena firme por comunidad y año (CSV)")],
                sources=("cgpj", "ine_ccaa"), dataset="Procesos por corrupción por comunidades autónomas")


def region_page(d: Data, r: dict) -> Page:
    t, name, where = r["total"], r["nombre"], r["en"]
    k, rate = d.rank.index(r) + 1, d.rate(r)
    place = 1 + sum(d.final(x) > d.final(r) for x in d.regions)
    people = {y: r["anos"][y]["personas"] for y in YEARS}
    final = {y: v for y, v in r["firmes"].items() if y >= "2016"}
    best = max(people, key=people.get)
    q, n, share = peak(r)
    empty = not t["personas"]
    detail = table(["Año", ("Personas procesadas", "n"), ("Procesos", "n"), ("Sentencias", "n"), ("Con condena", "n"), ("Absoluciones", "n"), ("Delitos con condena firme", "n")],
                   [[y, *(num(r["anos"][y][f]) for f in ("personas", "procedimientos", "sentencias", "condenatorias", "absolutorias")), num(final[y])] for y in YEARS])
    against = "por encima de" if rate > d.rate_all else "por debajo de"
    verdict = (f"{num(t['condenatorias'])} de {num(t['sentencias'])}", f"el {pct(100 * t['condenatorias'] / t['sentencias'], 0)}; no todas son firmes") if t["sentencias"] >= 20 else (f"{t['condenatorias']} de {t['sentencias']}", "muy pocas para dar un porcentaje") if t["sentencias"] else ("Ninguna", "no consta ninguna sentencia de 2016 a 2025")
    tiles = stats([("Personas procesadas", num(t["personas"]), "ningún proceso de 2016 a 2025" if empty else f"en {num(t['procedimientos'])} procesos, de 2016 a 2025"),
                   ("Por cada 100.000 habitantes y año", num(rate, 2), f"puesto {k} de 17; todas juntas, {num(d.rate_all, 2)}"),
                   ("Sentencias que condenan", *verdict), ("Delitos con condena firme", num(r["firmes_total"]), f"de 2016 a 2025, según el INE; puesto {place} de 17 por habitante")])
    body = [tiles]
    if empty:
        body.append(callout(f"El CGPJ no recoge ningún proceso por corrupción {where} desde que empezó a publicar, en 2015. El INE cuenta {num(r['firmes_total'])} delitos contra la Administración con condena firme en los mismos años, sin contar la desobediencia. Las dos fuentes no miden lo mismo y no sabemos por qué se separan tanto."))
    else:
        if t["procedimientos"] < 10:
            body.append(callout(f"Son muy pocos casos: {t['procedimientos']} procesos en diez años. Uno más o uno menos cambia la cifra, así que no sirven para hablar de tendencia."))
        lump = f" En el {quarter(q)} entraron {n}: el {pct(share, 0)} de las de los diez años." if share >= 20 else ""
        body.append(figure("procesados", f"El año con más personas procesadas {where} fue {best}, con {num(people[best])}", columns(list(people.items())),
                           dek=f"Personas a las que un juez abrió juicio o procesó por corrupción en los tribunales de esta comunidad.{lump}", source=d.src("cgpj"), table_html=detail))
    body.append(figure("condenas-firmes", f"{num(final['2025'])} {'delito' if final['2025'] == 1 else 'delitos'} con condena firme en 2025; en 2016, {num(final['2016'])}", columns(list(final.items())),
                       dek="Delitos contra la Administración pública con condena que ya no se puede recurrir, sin contar la desobediencia." + (" El INE asigna cada condena a la comunidad del tribunal; la Audiencia Nacional y el Tribunal Supremo están en Madrid, así que con esa regla las suyas cuentan aquí." if r["slug"] == "madrid" else ""),
                       source=d.src("ine_ccaa"), table_html=detail if empty else ""))
    body.append(figure("comparacion", f"{cap(said(r))}, puesto {k} de 17 en personas procesadas por habitante", region_bars(d, r["slug"]), dek="Al año, por cada 100.000 habitantes, de 2016 a 2025.", source=d.src("cgpj"),
                       notes="Más procesos no significa más corrupción: también depende de cuánto se investiga y de si una causa tiene muchos acusados."))
    mine = [c for c in d.cases if c["id"] in r["casos"]]
    listed = bullets([f"[{c['nombre']}]({RULINGS}#{c['id']}): {c['tribunal']}, {c['fecha'][:4]}. {setting(c)}. {'Partido' if len(c['partido']) == 1 else 'Partidos'}: {party(c)}." for c in mine]) if mine else prose(f"Nuestra [lista de sentencias firmes]({RULINGS}) no tiene ninguna {where}. No quiere decir que no las haya: recoge las que hemos podido documentar.")
    body.append(section(f"Casos con sentencia firme {where}", listed, id="sentencias"))
    gone = [x for x in d.pardons["lista"] if x["comunidad"] == r["slug"]]
    if gone:
        body.append(section("Indultos", prose(f"{'Un indulto' if len(gone) == 1 else f'{num(len(gone))} indultos'} por delitos de corrupción desde 1996 a personas condenadas por tribunales de esta comunidad."), table(["Fecha", "Delito", "Qué hizo el indulto", "Decreto"],
                            [[(f'<span class="nw">{day(x["fecha"])}</span>', x["fecha"]), join([y.lower() for y in x["delitos"]]), x["alcance"], boe(x["boe"])] for x in reversed(gone)], raw=(0, 3)), id="indultos"))
    body.append(section("Lo que estos datos no dicen", bullets([
        *([f"Incluyen {join(r['incluye'])}, que dependen del Tribunal Superior de Justicia {where.replace('en ', 'de ', 1)}: sus personas procesadas, sus condenas y su población están sumadas."] if r["incluye"] else []),
        "Cuentan la comunidad del tribunal. Las causas que juzgan la Audiencia Nacional y el Tribunal Supremo no aparecen aquí, aunque los hechos pasaran en esta comunidad.",
        "No incluyen las investigaciones abiertas que aún no han llegado a juicio. Nadie publica cuántas son.", CARE]), id="limites"))
    rank_text = f"puesto {k} de 17"
    h1 = (f"Corrupción {where}: {num(t['personas'])} personas procesadas y {num(t['condenatorias'])} sentencias de condena en diez años" if t["condenatorias"] else f"Corrupción {where}: {num(t['personas'])} personas procesadas y ninguna sentencia en diez años") if not empty else f"Corrupción {where}: ningún proceso en los datos del CGPJ y {num(r['firmes_total'])} delitos con condena firme"
    description = (f"{num(t['personas'])} personas procesadas por corrupción {where} de 2016 a 2025, {num(rate, 2)} al año por cada 100.000 habitantes: {rank_text}. Con condenas firmes e indultos." if not empty
                   else f"El CGPJ no recoge ningún proceso por corrupción {where} desde 2015; el INE cuenta {num(r['firmes_total'])} delitos con condena firme. Datos por año, indultos y comparación.")
    dek = (f"{cap(where)} hay {num(rate, 2)} personas procesadas al año por cada 100.000 habitantes, {against} las {num(d.rate_all, 2)} del conjunto de las comunidades. Es el {rank_text}." if not empty else "Es la única comunidad sin ningún caso en la estadística de los jueces. Las condenas firmes que cuenta el INE dicen otra cosa.")
    p = page(d, f"{BASE}comunidades/{r['slug']}/", title=f"Corrupción {where}: casos, procesados y condenas", h1=h1, description=description, dek=dek, crumb=name, eyebrow="Corrupción · por comunidades", parents=UP + [("Por comunidades", REGIONS)],
             body=body, sources=("cgpj", "ine_ccaa", "boe"), cls="perfil")
    if not empty:
        p.card = (num(t["personas"]), f"personas procesadas por corrupción {where} de 2016 a 2025, y {num(t['condenatorias']) + ' sentencias de condena' if t['condenatorias'] else 'ninguna sentencia'}.")
    return p


# --- pardons ------------------------------------------------------------------------------------------------------------

def latest(rows: list[dict]) -> str:
    """The most recent decrees as a list; those of the same day, offence and content share one line."""
    groups: list[list[dict]] = []
    for r in rows:
        r = {**r, "llano": PLAIN.get(r["boe"]) or r["indulto"].replace("Vengo en ", "").strip() + "."}
        if groups and all(groups[-1][0][k] == r[k] for k in ("fecha", "delitos", "llano")):
            groups[-1].append(r)
        else:
            groups.append([r])
    return "<ul>" + "".join(f"<li><b>{fecha(g[0]['fecha'])}{f', {word(len(g))} decretos' if len(g) > 1 else ''}.</b> {esc(cap(join([x.lower() for x in g[0]['delitos']])))}. {esc(cap(g[0]['llano']))} {', '.join(boe(r['boe']) for r in g)}</li>" for g in groups) + "</ul>"


def pardons(d: Data) -> Page:
    p = d.pardons
    rows, years = p["lista"], {y: v for y, v in p["anos"].items() if y >= "1996"}
    total, n = sum(v[0] for v in p["anos"].values()), len(rows)
    full = [g for g in p["gobiernos"] if g["anos"] > 1]
    share = lambda g: 100 * g["lista"] / g["decretos"]  # noqa: E731
    first, last = full[0], full[-1]
    big_day = sum(r["fecha"] == p["mayor_dia"][0] for r in rows)
    came = {g["nombre"]: g["desde"] for g in full}
    inherited = sum(r["sentencia"] < came.get(r["gobierno"], "") for r in rows)     # sentenced before the signing government took office
    start = next(g for g in p["gobiernos"] if g["anos"] < 1)
    gov = table(["Gobierno", "Periodo", ("Indultos", "n"), ("Por corrupción", "n"), ("Por corrupción al año", "n"), ("% del total", "n")],
                [[signed_by(g["nombre"]), f"{g['desde'][:4]}-{g['hasta'][:4]}" if g["anos"] > 1 else "hasta mayo de 1996", (num(g["decretos"]), g["decretos"]), (num(g["lista"]), g["lista"]), (num(g["lista_ano"], 1), g["lista_ano"]) if g["anos"] > 1 else "sin media", (pct(share(g), 1), round(share(g), 2))] for g in p["gobiernos"]],
                limit_note=f"De González solo están los decretos publicados en el BOE desde el 1 de enero de 1996, unos cuatro meses: no damos su media anual. Los de Sánchez llegan al {fecha(p['consulta'])}.")
    fig1 = figure("por-gobierno", f"Los indultos por corrupción bajan de {num(first['lista_ano'], 1)} al año con {signed_by(first['nombre'])} a {num(last['lista_ano'], 1)} con {signed_by(last['nombre'])}",
                  bars([(f"{signed_by(g['nombre'])} ({g['desde'][:4]}-{g['hasta'][:4]})", g["lista_ano"], None, None, f"{num(g['lista'])} en total; el {pct(share(g), 1)} de sus {num(g['decretos'])} indultos") for g in full], lambda v: num(v, 1)),
                  dek=f"Media de decretos al año por delitos de corrupción. Debajo de cada nombre, los otros dos datos que hacen falta: cuántos fueron y qué parte suponen de todos los indultos. Con {signed_by(last['nombre'])} se indulta mucho menos, pero la parte por corrupción es la más alta ({pct(share(last), 1)}).",
                  source=d.src("boe"), table_html=gov, notes=f"Es el Gobierno que firmó el decreto. En {num(inherited)} de los {num(n)}, la sentencia se dictó cuando gobernaba otro. {big_day} de los {num(first['lista'])} de {signed_by(first['nombre'])} son de un solo día, el {fecha(p['mayor_dia'][0])}; sin contarlos, su media sería de {num((first['lista'] - big_day) / first['anos'], 1)} al año.")
    at_top = years["2000"][1]
    fig2 = figure("por-ano", f"El año 2000 concentra {at_top} de los {num(n)}: {big_day} se firmaron el mismo día", columns([(y, v[1]) for y, v in years.items()], every=5),
                  dek=f"Indultos por delitos de corrupción según el año del decreto. El {fecha(p['mayor_dia'][0])} el Consejo de Ministros aprobó {num(p['mayor_dia'][1])} indultos de todo tipo.", source=d.src("boe"),
                  notes=f"{cap(word(p['anos']['1995'][1]))} decretos más son de diciembre de 1995 y se publicaron en 1996.", table_html=table(["Año", ("Todos los indultos", "n"), ("Por corrupción", "n")], [[y, num(v[0]), num(v[1])] for y, v in reversed(years.items())]))
    kinds = list(p["delitos"].items())
    fig3 = figure("por-delito", f"{num(100 * kinds[0][1] / n)} de cada 100 son por malversación", bars(kinds), dek="Un mismo decreto puede nombrar varios delitos. No hay ninguno por tráfico de influencias.", source=d.src("boe"))
    scope = p["alcance"]
    names = list(BRIEF)
    gap = p["tiempos"]
    prison = sum(r["alcance"] == names[2] and "de libertad" in r["indulto"] for r in rows)
    recent = [r for r in reversed(rows) if r["fecha"] >= "2018-06-02"]
    text = lambda r: f"<details><summary>Leer</summary><ul><li><b>Condena:</b> {esc(r['condena'])}.</li><li><b>Indulto:</b> {esc(r['indulto'])}.</li></ul></details>"  # noqa: E731
    everything = table(["Fecha", "Gobierno", "Delitos", "Qué hizo el indulto", "Tribunal", "Condena e indulto", "Decreto"],
                       [[(f'<span class="nw">{day(r["fecha"])}</span>', r["fecha"]), signed_by(r["gobierno"]), offences(r["delitos"]), BRIEF[r["alcance"]], d.by[r["comunidad"]]["nombre"] if r["comunidad"] else "Nacional", text(r), boe(r["boe"])] for r in reversed(rows)], raw=(0, 5, 6), filter_label="Filtrar por año, Gobierno, delito o comunidad")
    body = [
        stats([("Indultos por corrupción", num(n), f"el {pct(100 * n / total, 1)} de los {num(total)} publicados desde 1996"), ("Desde junio de 2018", f"{last['lista']} de {last['decretos']}", f"los firmados por el Gobierno de {signed_by(last['nombre'])}"),
               ("Perdonan lo que quedaba por cumplir", num(scope[names[2]]), f"en {num(scope[names[0]])} se cambió la pena por otra más leve"), ("De la condena al indulto", f"{num(gap['sentencia_indulto'], 1)} años", "de mediana; de los hechos a la condena pasaron otros " + num(gap["hechos_sentencia"]))]),
        fig1, fig2, fig3,
        figure("que-se-perdona", f"En {num(scope[names[0]])} de los {num(n)} se cambió la pena por otra más leve; en {num(scope[names[2]])} se perdonó lo que quedaba por cumplir", bars([(k, scope[k]) for k in names]),
               dek=f"Según el texto de cada decreto. Lo que quedaba por cumplir era prisión en {num(prison)} casos y, en los demás, inhabilitación o suspensión del cargo. La indemnización a la Administración no se perdona nunca: la ley del indulto lo prohíbe.", source=d.src("boe") + f" [Ley del indulto, artículo 6]({PARDON_LAW}#art6)."),
        section(f"Los {word(len(recent))} más recientes", prose(f"Son los firmados desde junio de 2018. Los cuatro de 2021 son de la sentencia del Supremo sobre el proceso independentista catalán, que condenó por sedición y malversación."), latest(recent), id="recientes"),
        section("Qué dice la ley", bullets([
            f"Decide el Gobierno y lo publica en el BOE. Hasta 1988 la ley pedía un «decreto motivado»; la reforma de ese año quitó esa exigencia ([artículo 30]({PARDON_LAW}#art30)).",
            f"El tribunal que condenó da su opinión. Si no ve razones de justicia, equidad o utilidad pública, el indulto no puede ser total ([artículos 11 y 12]({PARDON_LAW}#art11)).",
            "La Constitución lo prohíbe para la responsabilidad penal del presidente y de los miembros del Gobierno ([artículo 102.3](https://www.boe.es/buscar/act.php?id=BOE-A-1978-31229#a102)).",
            f"Cada seis meses, el Gobierno debe informar al Congreso de los indultos que concede y de los que niega ([disposición adicional]({PARDON_LAW}#da))."]), id="ley"),
        section("Qué entra en la lista y qué no", bullets([
            "Entra todo decreto que nombra malversación, prevaricación, cohecho, custodia de documentos, revelación de secretos por funcionarios, tráfico de influencias o fraudes y exacciones ilegales.",
            "El decreto dice el delito, no el cargo. Hay carteros, y particulares que guardaban bienes embargados: la ley también llama malversación a eso.",
            "Cinco decretos de diciembre de 1998 son por secuestro y malversación a la vez.",
            "No están los indultos por financiación ilegal de partidos, que se condenó como falsedad o delito fiscal. Los tres del [caso Filesa](/corrupcion/sentencias-firmes/#filesa), del año 2000, quedan fuera.",
            "El BOE no publica los indultos que se niegan, así que aquí no se ve qué parte de las peticiones sale adelante."]), id="limites"),
        section(f"Los {num(n)} indultos, uno a uno", prose("Sin nombres: el decreto oficial los da, pero aquí no hacen falta. «Perdona el resto» quiere decir lo que quedaba por cumplir de la prisión o de la inhabilitación. La tabla se desliza hacia abajo; también se puede filtrar y ordenar."), everything, id="lista"),
    ]
    faq = [("¿Qué Gobierno ha dado más indultos por corrupción?", f"El de {first['nombre']}: {num(first['lista'])} en ocho años, {num(first['lista_ano'], 1)} al año. Más de la mitad del total. {big_day} se firmaron en un solo día, el {fecha(p['mayor_dia'][0])}." if first["lista"] > n / 2 else ""),
           ("¿Cuántos indultos por corrupción ha dado el Gobierno de Pedro Sánchez?", f"{cap(word(last['lista']))} hasta el {fecha(p['consulta'])}, de {num(last['decretos'])} indultos de todo tipo. {cap(word(p['anos']['2026'][1]))} son de 2026."),
           ("¿Un indulto borra la condena?", "No. Perdona toda o parte de la pena que queda por cumplir. La condena sigue existiendo y la indemnización hay que pagarla igual.")]
    return page(d, f"{BASE}indultos/", title="Indultos por corrupción en España desde 1996, uno a uno", crumb="Indultos", h1=f"{num(n)} indultos por delitos de corrupción desde 1996",
                description=f"Los {num(n)} indultos por malversación, prevaricación o cohecho publicados en el BOE desde 1996: qué Gobierno los firmó, por qué delito y qué se perdonó.",
                dek=f"Hemos revisado los {num(total)} reales decretos de indulto publicados en el BOE desde 1996. En {num(n)}, el {pct(100 * n / total, 1)}, el texto nombra un delito de corrupción. Esta es la lista.",
                parents=UP, body=body, faq=faq, files=[("indultos.csv", "Los indultos por corrupción, con la condena y lo perdonado (CSV)"), ("indultos_todos.csv", "Todos los indultos desde 1996, con fecha y Gobierno (CSV)")], sources=("boe",),
                dataset="Indultos por delitos de corrupción en España", temporal="1996/2026")


# --- final rulings ------------------------------------------------------------------------------------------------------

def offences(names: list[str]) -> str:
    return ", ".join([names[0], *(x[:1].lower() + x[1:] for x in names[1:])])


def party(c: dict) -> str:
    """Party of a case; when the document only shows who governed, it says so."""
    return join(c["partido"]) + (" (gobernaba)" if "La nota no " in c["prueba"] else "")


def setting(c: dict) -> str:
    """Administration of the case, or what it was about when there is none."""
    return cap(c["administracion"].removeprefix("Ninguna: "))


def case_block(d: Data, c: dict) -> str:
    meta = [c["tribunal"], fecha(c["fecha"]) + (" (fecha de la nota)" if c["fecha_de"] == "nota" else ""), c["resolucion"], c["ecli"]]
    facts = [("Dónde", setting(c)), ("Hechos", c["hechos"]), ("Quién", c["cargos"]), ("Delitos", offences(c["delitos"])), ("Partido", f"{join(c['partido'])}. {c['prueba']}"),
             ("Qué paga el partido", c["responsabilidad"]), ("Dinero", c["importes"]), ("Qué pasó después", c["despues"])]
    quote = c["cita_fuente"]
    docs = " · ".join(link(x["url"], x["texto"]) for x in c["documentos"])
    return (f'<section class="case" id="{esc(c["id"])}"><h3>{esc(c["nombre"])}</h3><p class="meta">{esc(" · ".join(x for x in meta if x))}</p><p>{esc(c["resumen"])}</p><ul>'
            + "".join(f"<li><b>{k}:</b> {esc(v.rstrip('.'))}.</li>" for k, v in facts if v)
            + f'</ul><blockquote>«{esc(c["cita"])}» ({link(quote["url"], quote["texto"])})</blockquote><p class="docs">Leído: {esc(c["leido"])}. Documentos: {docs}</p></section>')


def rulings(d: Data) -> Page:
    cases = d.cases
    paid = [c for c in cases if c["responsabilidad"] and any(w in c["responsabilidad"] for w in ("lucrativo", "subsidiari", "decomiso"))]
    lucrative = [c for c in paid if "lucrativo" in c["responsabilidad"]]
    recent = [c for c in cases if c["fecha"] >= "2013"]
    texts = [c for c in cases if re.match(r"(sentencia|auto)\b(?! del Tribunal Constitucional)", c["leido"])]      # not the ones read through the Constitutional Court
    gurtel = [c for c in cases if "Gürtel" in c["nombre"]]
    president = [c for c in cases if c["id"] in ("palma-arena", "noos", "opera-de-palma", "son-espases")]
    parties = sorted({p for c in cases for p in c["partido"]}, key=str.lower)
    index = table(["Caso", ("Año", "n"), "Partido", "Dónde", "Delitos", "Tribunal"],
                  [[link(f"#{c['id']}", c["nombre"]), c["fecha"][:4], party(c), setting(c), offences(c["delitos"][:3]) + (" y otros" if len(c["delitos"]) > 3 else ""), c["tribunal"].replace("Audiencia Provincial", "Audiencia")] for c in cases],
                  raw=(0,), filter_label="Filtrar por partido, lugar o delito")
    left = table(["Caso", "Partido", "Por qué no cuenta", "Documentos"], [[f["nombre"], f["partidos"], f["motivo"], " · ".join(link(x["url"], x["texto"]) for x in f["documentos"])] for f in d.out], raw=(3,), sort=False)
    body = [
        callout(f"**Esta lista no está completa y no sirve para saber qué partido es más corrupto.** Son {len(cases)} casos que hemos podido comprobar con documentos oficiales. Faltan muchos, y contar filas por partido llevaría a error."),
        section("La lista", whole(index, always=False), prose("Partidos: " + "; ".join(f"**{p}**, {d.parties[p]}" for p in parties) + "."), id="lista"),
        section("Por qué no hay un total por partido", bullets([
            f"**Una fila no es un escándalo.** El caso Gürtel da {len(gurtel)} filas, y un mismo expresidente de Baleares aparece en {len(president)}. Otras causas enormes caben en una.",
            "**Falta con qué comparar.** Un partido que gobierna más sitios, más años y con más dinero tiene más ocasiones. Nadie publica ese dato por partido.",
            "**Se condena lo que se investiga.** Y no hay ningún dato que diga si se investiga igual en todas partes.",
            f"**Dependemos de los documentos que hemos encontrado.** {num(len(recent))} de los {num(len(cases))} casos son de 2013 o después. Los anteriores están peor cubiertos."]), id="por-que-no-hay-total"),
        section("La regla para entrar, la misma para todos", bullets([
            "La condena es firme y sigue en pie para al menos una persona.",
            "Condena a quien tenía un cargo público por un delito de corrupción. O bien la sentencia hace pagar al partido, o declara que se financió de forma ilegal.",
            "Un documento oficial dice el partido. Si solo consta quién gobernaba, lo decimos.",
            f"Cada ficha lleva una frase literal del documento. En {word(len(texts))} casos hemos leído la propia sentencia o el auto; en los demás, la nota oficial del tribunal u otro documento oficial que la recoge, porque el buscador público de sentencias rechaza las consultas automáticas."]), id="regla"),
        section("Qué significa «a título lucrativo»", prose(f"En {word(len(paid))} casos la sentencia hace responder al partido con dinero, y en {word(len(lucrative))} de ellos es «a título lucrativo». Es la figura para quien se benefició de un delito sin haber participado en él ni conocerlo. No es una condena penal, pero obliga a devolver lo recibido."), id="titulo-lucrativo"),
        section("Los casos, uno a uno", prose("Del más reciente al más antiguo. Sin nombres de personas."), id="casos"), "".join(case_block(d, c) for c in cases),
        section("Casos que no cuentan, y por qué", prose("Los hemos mirado y no cumplen la regla, o no hemos podido probarlo todavía."), whole(left), id="pendientes"),
    ]
    faq = [("¿Cuál es el partido más corrupto de España?", "No hay ningún dato oficial que lo diga, y esta lista tampoco. Para compararlos haría falta saber cuántos cargos, años y dinero ha gestionado cada uno, y que todo se investigara igual."),
           ("¿Qué partidos han sido condenados?", f"En esta lista, {join(sorted({p for c in paid for p in c['partido']}))} tienen que responder con dinero por decisión de un tribunal; en ninguno de estos casos es una condena penal del partido. En otros dos, la sentencia declara la financiación ilegal: la del PSOE en el caso Filesa y la del PP valenciano en una parte del caso Gürtel.")]
    return page(d, f"{BASE}sentencias-firmes/", title="Corrupción por partidos: casos con sentencia firme", crumb="Sentencias firmes", h1=f"Corrupción y partidos: {len(cases)} casos con sentencia firme, documento a documento",
                description=f"{len(cases)} casos de corrupción con condena firme: qué se juzgó, qué partido gobernaba, si tuvo que devolver dinero y qué pasó después. Con enlaces oficiales.",
                dek="Ningún organismo cuenta la corrupción por partidos. Esta lista reúne casos ya juzgados del todo y dice, con un documento oficial, qué partido gobernaba o tuvo que pagar.",
                parents=UP, body=body, faq=faq, files=[("sentencias_firmes.csv", "Los casos con todos sus campos y enlaces (CSV)")], dataset="Casos de corrupción con sentencia firme y partido", temporal="1997/2026",
                eyebrow="Corrupción · por partidos")


# --- Europe -------------------------------------------------------------------------------------------------------------

PEERS = {"ES": "España", "UE": "Media de la UE", "PT": "Portugal", "IT": "Italia", "FR": "Francia", "DE": "Alemania"}
COLORS = {"ES": HOT, "UE": INK, "PT": GREEN, "IT": YELLOW, "FR": BLUE, "DE": PURPLE}
STATUS = {"Sin aplicar": "no", "Aplicada en parte": "nd", "Aplicada del todo": "si", "Sin avances": "no", "Algún avance": "nd", "Avances importantes": "si"}


def tag(status: str) -> str:
    return f'<span class="tag {STATUS[status]}">{esc(status)}</span>'


def europe(d: Data) -> Page:
    e = d.europe
    cpi, ask, greco, com = e["indice"], e["encuesta"], e["greco"], e["comision"]
    note, wide, now = cpi["nota"], ask["extendida"], ask["preguntas"]
    span = [str(y) for y in range(2013, 2027)]
    pair = lambda what, k: num(what[k], 0)  # noqa: E731
    labels = {"afecta_vida": "La corrupción le afecta en su vida diaria", "vivido": "Ha vivido o visto un caso en el último año", "conoce": "Conoce a alguien que acepta o ha aceptado sobornos",
              "condenas_disuaden": "Cree que hay suficientes condenas en su país", "partidos": "Ve transparente y vigilada la financiación de los partidos"}
    applied = lambda name: greco["paises"].get(name)  # noqa: E731
    keys = list(PEERS)
    summary = table(["", *((PEERS[k], "n") for k in keys)], [
        ["Nota en el índice de percepción, 2025 (0 a 100; más es mejor)", *(pair(note[k], "2025") for k in keys)],
        ["Cambio de la nota desde 2012", *(change(note[k]["2025"] - note[k]["2012"]) for k in keys)],
        ["Cree que la corrupción está extendida, 2026", *(pct(wide[k]["2026"], 0) for k in keys)],
        *([labels[q] + ", 2026", *(pct(now[q][k], 0) for k in keys)] for q in labels),
        ["Recomendaciones de GRECO aplicadas del todo", *(pct(applied(PEERS[k])[0], 0) if applied(PEERS[k]) else pct(greco["media"][0], 0) if k == "UE" else "sin dato" for k in keys)],
    ], sort=False, limit_note="La media de la UE del índice la calculamos nosotros: suma de los 27 países entre 27. En la fila de GRECO, esa columna es la media de los 32 Estados evaluados, dentro y fuera de la UE. Italia no estaba en esa tabla.")
    fig0 = figure("espana-y-vecinos", f"Los españoles ven más corrupción que la media de la UE ({pct(wide['ES']['2026'], 0)} frente a {pct(wide['UE']['2026'], 0)}), pero no dicen haber vivido más casos ({pct(now['vivido']['ES'], 0)} frente a {pct(now['vivido']['UE'], 0)})", summary,
                  dek="Una sola tabla con todo lo que se suele citar por separado: la nota, lo que cree la gente, lo que ha vivido y lo que el país ha cumplido.", source=d.src("indice", "encuesta", "greco_paises"))
    fig1 = figure("indice", f"La nota de España baja de {note['ES']['2019']} a {note['ES']['2025']} puntos desde 2019; la media europea, de {num(note['UE']['2019'])} a {num(note['UE']['2025'])}",
                  kit.lines([{"name": PEERS[k], "color": COLORS[k], "points": [(int(y), v) for y, v in note[k].items()], "muted": k not in ("ES", "UE")} for k in keys], ymax=100),
                  dek=f"Índice de Percepción de la Corrupción, de 0 (muy corrupto) a 100 (muy limpio). España ocupa el puesto {cpi['puesto']['2025']} de {cpi['paises']} países y el {cpi['puesto_ue']} de los 27 de la UE.", source=d.src("indice"),
                  notes=f"Lo hace una organización privada, Transparencia Internacional, con {cpi['fuentes']} estudios de expertos y empresas. La nota de España tiene margen de error: de {num(cpi['margen'][0])} a {num(cpi['margen'][1])}. Un punto arriba o abajo no significa nada; la caída desde 2012 ({note['ES']['2012']} puntos) sí es estadísticamente significativa. El puesto depende también de cuántos países entran cada año.",
                  table_html=table(["País", *((y, "n") for y in note["ES"])], [[PEERS[k], *(num(v, 1 if k == "UE" else 0) for v in note[k].values())] for k in keys], sort=False))
    fig2 = figure("encuesta", f"El {pct(wide['ES']['2026'], 0)} de los españoles ve la corrupción extendida; en la UE, el {pct(wide['UE']['2026'], 0)}",
                  kit.lines([{"name": PEERS[k], "color": COLORS[k], "points": [(int(y), wide[k].get(y)) for y in span], "muted": k not in ("ES", "UE")} for k in keys], fmt=lambda v: pct(v, 0), ymax=100),
                  dek="Personas que creen que la corrupción está muy o bastante extendida en su país. Los puntos sueltos son años sin encuesta al lado.", source=d.src("encuesta"),
                  notes="La media europea de 2013 es de 27 países con el Reino Unido, la de 2017 de 28 y desde 2019 de los 27 actuales.",
                  table_html=table(["País", *((y, "n") for y in wide["ES"])], [[PEERS[k], *(pct(v, 0) for v in wide[k].values())] for k in keys], sort=False))
    fig3 = figure("vivencias", f"El {pct(now['afecta_vida']['ES'], 0)} dice que la corrupción le afecta a diario; el {pct(now['vivido']['ES'], 0)} ha vivido o visto un caso en un año",
                  dumbbell([(labels[k], now[k]["UE"], now[k]["ES"]) for k in labels], "Media de la UE", "España", lambda v: pct(v, 0), cb=HOT, top=100), dek="Encuesta de 2026. En lo que han vivido, los españoles se parecen a los demás europeos. En lo que creen, no.", source=d.src("encuesta"))
    rec, count = greco["recomendaciones"], greco["recuento"]
    zero = [k for k, v in greco["paises"].items() if v[0] == 0]
    order = ["España", *sorted((k for k in ("Portugal", "Grecia", "Francia", "Alemania", "Reino Unido", "Suecia") if k in greco["paises"]), key=lambda k: greco["paises"][k][0])]
    fig4 = figure("greco-paises", f"{join(zero)} son los únicos de {len(greco['paises'])} países sin ninguna recomendación aplicada del todo",
                  stacked([(k, greco["paises"][k]) for k in order] + [(f"Media de {len(greco['paises'])}", greco["media"])], ["Aplicadas", "Aplicadas en parte", "Sin aplicar"], ["#0f766e", "#5d7f9d", "#a8402b"], lambda v: pct(v, 0)),
                  dek="Recomendaciones de la quinta ronda, sobre Gobiernos y policías, a finales de 2025.", source=d.src("greco_paises"),
                  notes="GRECO avisa de que no es una clasificación: cada país recibió un número distinto de recomendaciones y empezó en un año distinto. En la ronda anterior, sobre parlamentarios, jueces y fiscales, España acabó con " + f"{greco['cuarta_ronda'][0]} de {sum(greco['cuarta_ronda'])} aplicadas del todo.",
                  table_html=table(["País", ("Aplicadas", "n"), ("En parte", "n"), ("Sin aplicar", "n")], [[k, *((pct(x, 1), x) for x in v)] for k, v in sorted(greco["paises"].items(), key=lambda t: t[1][0])]))
    asks = table(["N.º", "Sobre", "Qué pide", "Estado"], [[r["numero"], r["sobre"], r["pide"], tag(r["estado"])] for r in rec], raw=(3,), sort=False,
                 limit_note="Resumen nuestro en español. GRECO aprobó el informe el 6 de junio de 2025 y se publicó el 1 de agosto de 2025. España debía dar novedades antes del 30 de junio de 2026; no hemos encontrado un informe posterior.")
    steps = ("2023", "2024", "2025", "2026")
    topics = table(["Qué pide la Comisión", "Desde", *(f"Avance en {y}" for y in steps)],
                   [[f"<b>{esc(r['tema'])}</b><small>{esc(r['pide'])}</small>", str(r["desde"]), *(tag(r["avances"][y]["nivel"]) if y in r["avances"] else "" for y in steps)] for r in com["recomendaciones"]], raw=(0, 2, 3, 4, 5), sort=False,
                   limit_note="Cada columna es el informe de ese año, que valora lo hecho desde el anterior. Las palabras de la Comisión, abajo.")
    pending = [r for r in com["recomendaciones"] if r["pendiente"]]
    quotes = bullets([f"**{r['tema']}:** «{r['avances']['2026']['cita']}»." for r in pending])
    body = [
        stats([("Índice de percepción, 2025", f"{note['ES']['2025']} de 100", f"puesto {cpi['puesto']['2025']} de {cpi['paises']}; era el {cpi['puesto']['2019']} en 2019"), ("La ven extendida", pct(wide["ES"]["2026"], 0), f"de los españoles; en la UE, el {pct(wide['UE']['2026'], 0)}"),
               ("Recomendaciones de GRECO", f"{count[0]} de {sum(count)}", "aplicadas del todo, a junio de 2025"), ("Peticiones de la Comisión", str(len(pending)), "siguen abiertas en 2026")]),
        fig0,
        section("La percepción: el índice y la encuesta", fig1, fig2, fig3, prose("**Percepción no es corrupción medida.** El índice recoge la opinión de expertos y empresas. La encuesta, la de la población. Ninguno de los dos cuenta casos. "
                f"Lo que llega a los tribunales está en la [página principal]({HUB}#casos)."), id="percepcion"),
        section("GRECO: 19 recomendaciones y ninguna aplicada del todo" if (count[0], sum(count)) == (0, 19) else "GRECO: las recomendaciones a España", prose(f"GRECO es el grupo de Estados contra la corrupción del Consejo de Europa, que no es la Unión Europea. En 2019 examinó al Gobierno, la Policía y la Guardia Civil. Seis años después, {count[1]} recomendaciones están aplicadas en parte y {count[2]}, sin aplicar. Hay avance: en diciembre de 2023 eran {greco['antes'][1]} en parte y {greco['antes'][2]} sin aplicar."), whole(asks), fig4, id="greco"),
        section("La Comisión Europea: lo que sigue pendiente", prose(f"Cada año la Comisión publica un informe sobre el Estado de Derecho en cada país. De las siete peticiones hechas a España, una se dio por cumplida en 2023 y {word(len(pending))} siguen abiertas."), whole(topics),
                prose("Lo que dice el informe de 2026 de cada una:"), quotes, prose(
                    f"Dos detalles del mismo informe. En la ley de grupos de presión, el plazo para presentar enmiendas en el Congreso «se ha prorrogado veintiuna veces». Y la oficina que vigila las puertas giratorias dio 597 permisos a 323 antiguos altos cargos y denegó un 3,3 % de las solicitudes. Informes: {join([f'[{y}]({u})' for y, u in CHAPTER.items()])}."), id="comision"),
        section("Lo que estos datos no dicen", bullets([
            "«Aplicada en parte» es una categoría muy ancha: va de una ley casi aprobada a un estudio encargado.",
            "Aplicar una recomendación no prueba que baje la corrupción. Dice que existe la regla.",
            "El Consejo de Europa bloquea las descargas automáticas de su web. Hemos leído los dos informes de GRECO en copias públicas: una del Archivo de Internet y otra de una web ajena al Consejo. Las cifras de España coinciden en las dos. Los enlaces llevan al original."]), id="limites"),
    ]
    faq = [("¿Qué nota tiene España en el índice de percepción de la corrupción?", f"{note['ES']['2025']} puntos sobre 100 en la edición de 2025, puesto {cpi['puesto']['2025']} de {cpi['paises']}. En 2019 tenía {note['ES']['2019']} y estaba en el {cpi['puesto']['2019']}."),
           ("¿España es más corrupta que Portugal o Italia?", f"El índice no lo dice. Mide percepción, y las notas de los tres son parecidas: España {note['ES']['2025']}, Portugal {note['PT']['2025']} e Italia {note['IT']['2025']}. Italia sube desde 2012 (tenía {note['IT']['2012']}) y las otras dos bajan."),
           ("¿Qué pasa si España no cumple las recomendaciones de GRECO?", "No hay multas. GRECO sigue el caso, publica informes y puede declarar que el cumplimiento no es suficiente, como hizo con España.")]
    return page(d, f"{BASE}europa/", title=f"Índice de percepción de la corrupción: España, {note['ES']['2025']} puntos", crumb="Percepción y Europa", h1=f"España, puesto {cpi['puesto']['2025']} en el índice de percepción de la corrupción y sin cerrar los deberes de Europa",
                description=f"España tiene {note['ES']['2025']} puntos y ocupa el puesto {cpi['puesto']['2025']} de {cpi['paises']}. Compárala con la UE, Portugal, Italia, Francia y Alemania, y mira qué ha cumplido de lo que Europa le pide.",
                dek=f"Cómo se ve la corrupción en España desde fuera y desde dentro, y qué ha hecho con las {sum(count)} recomendaciones del Consejo de Europa y las siete de la Comisión Europea.",
                parents=UP, body=body, faq=faq, files=[("percepcion.csv", "Índice y encuesta, España y cinco referencias (CSV)"), ("recomendaciones_europa.csv", "Recomendaciones de GRECO y de la Comisión, con su estado (CSV)")],
                sources=("indice", "encuesta", "greco", "greco_paises", "comision"), dataset="Percepción de la corrupción y recomendaciones europeas a España", temporal="2012/2026", eyebrow="Corrupción · percepción y Europa")


# --- module -------------------------------------------------------------------------------------------------------------

def highlight(ctx) -> list[dict]:
    """Findings for the home page, strongest first."""
    d = Data(ctx)
    w, g, p = d.hub["fiscalia"]["esperas"], d.europe["greco"]["recuento"], d.pardons
    return [
        {"big": f"{num(w['mediana'], 1)} años", "text": "esperan de mediana las causas de Anticorrupción entre la acusación y el juicio.", "href": f"{HUB}#tiempo"},
        {"big": f"{g[0]} de {sum(g)}", "text": "recomendaciones del Consejo de Europa contra la corrupción están aplicadas del todo en España.", "href": f"{EUROPE}#greco"},
        {"big": num(len(p["lista"])), "text": f"indultos por delitos de corrupción desde 1996, {p['anos']['2026'][1]} de ellos en 2026.", "href": PARDONS},
        {"big": num(d.years["2025"]["personas"]), "text": f"personas procesadas por corrupción en 2025. En 2016 fueron {num(d.years['2016']['personas'])}.", "href": HUB},
    ]


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    yield regions_index(d)
    for r in d.regions:
        yield region_page(d, r)
    yield pardons(d)
    yield rulings(d)
    yield europe(d)
