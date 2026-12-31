"""/municipios/madrid/galapagar/: one town in depth, with a page for each subject (council votes, budget, pay, taxes, contracts, planning, works, housing, elections, areas, crime and people).

Every figure comes from data/galapagar.json, written by etl/integridad_es/galapagar_build.py from official sources; the same tables are open in /datos/galapagar/.
The other 8,131 towns keep the standard page of municipios.py, which leaves this one out."""
from __future__ import annotations

import re
import statistics as st
from collections import Counter, defaultdict

import catalog
import kit
from kit import MUTED, SERIES, Page, bars, big_eur, bullets, cap, columns, dataset_ld, dumbbell, esc, eur, fecha, figure, heat, join, legend, lines, link, md, num, num1, pct, prose, section, sources, stacked, stats, table

from . import contratos, municipios, subvenciones

INE = "28061"
BASE = "municipios/madrid/galapagar/"
OPEN = "/datos/galapagar/"
DAY, UPDATE = "2026-12-30", "2026-12-31"      # first version, and the corrections and the page on irregularities
HOT, REST = "#d84a32", "#a9b8c6"
PARTY = {"PP": "#2a78d6", "PSOE": "#c22f22", "Vox": "#62b03a", "Izquierda": "#7a3b8f", "Por Galapagar": "#7a3b8f", "GET": "#c98a12", "No adscrita": "#8a8f98", "Resto": MUTED}
GROUPS = {"pp": "PP", "vox": "Vox", "no_adscrita": "No adscrita", "psoe": "PSOE", "por_galapagar": "Por Galapagar", "get": "GET"}
SEATS = {"PP": 10, "Vox": 3, "No adscrita": 1, "PSOE": 4, "Por Galapagar": 2, "GET": 1}
BOCM = "https://www.bocm.es/boletin/CM_Orden_BOCM/"
WEB = "https://galapagar.es/"
CM = "https://datos.comunidad.madrid/catalogo/dataset/"
SRC = {
    "presupuesto": BOCM + "2026/12/29/BOCM-20261229-62.PDF", "presupuesto26": BOCM + "2025/12/11/BOCM-20251211-82.PDF", "ibi": BOCM + "2023/12/26/BOCM-20231226-51.PDF", "basuras": BOCM + "2025/12/23/BOCM-20251223-60.PDF",
    "altos": BOCM + "2026/07/24/BOCM-20260724-62.PDF", "festivos": BOCM + "2026/12/14/BOCM-20261214-29.PDF", "bomberos": BOCM + "2026/10/09/BOCM-20261009-89.PDF", "ser": BOCM + "2026/08/21/BOCM-20260821-27.PDF",
    "corporacion": "https://transparencia.galapagar.es/corporacion", "portal": "https://transparencia.galapagar.es", "videos": "https://videoactas.galapagar.es",
    "conprel": "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL",
    "adrh": "https://www.ine.es/dynt3/inebase/index.htm?padre=12385&capsel=11210", "crimen": CM + "hechos_conocidos_penales_por_tipologia_municipios_mayores_20000_por_municipio",
    "placsp": "https://contrataciondelestado.es", "madridactual": "https://www.madridactual.es/municipios/galapagar/resultados-elecciones-generales-29n-galapagar-20261130-8131364.html",
}
# (path, name in menus and trails); the order is that of the cards
TOPICS = [("altos-de-la-navata", "Los Altos de La Navata"), ("impuestos", "IBI y basuras"), ("presupuesto", "Presupuesto"), ("sueldos", "Sueldos"), ("plenos", "Plenos"), ("obras", "Obras"), ("contratos", "Contratos"), ("irregularidades", "Irregularidades"),
          ("vivienda", "Vivienda"), ("barrios", "Barrios y renta"), ("colegios-y-salud", "Colegios y salud"), ("seguridad", "Seguridad"), ("elecciones", "Elecciones"), ("poblacion", "Población y empleo")]
NAME = dict(TOPICS)
STYLE = {
    "tira": ".grp{font-weight:700;margin:22px 0 2px}.strip{gap:0}.strip li{padding:7px 0;margin:0!important}.strip .dt{height:26px;border:0;background:linear-gradient(var(--grid),var(--grid)) 0 50%/100% 1px no-repeat}.strip .dt::before{content:\"\";position:absolute;left:33.33%;top:-7px;bottom:-7px;border-left:1.5px dashed var(--ink2)}"
            ".strip .dt i{top:8px;width:10px;height:10px;opacity:.85}.strip .dt .me{top:5px;width:16px;height:16px;margin-left:-8px;opacity:1;z-index:1}.strip .dt .fin{border-radius:2px}.strip .bl{font-weight:600}.strip .bl small{font-weight:400}"
            ".eje{display:grid;grid-template-columns:minmax(110px,min(30%,230px)) 1fr 74px;gap:10px;font-size:.76rem;color:var(--mute)}.eje div{position:relative;height:1.2rem}.eje span{position:absolute;transform:translateX(-50%);white-space:nowrap}.eje span:first-child{transform:none}.eje span:last-child{transform:translateX(-100%)}"
            "@media(max-width:560px){.strip li,.eje{grid-template-columns:1fr 76px}.strip .bl{grid-column:1/-1}.strip b{white-space:nowrap}.eje i{display:none}}",
    "votos": ".v{display:inline-block;min-width:3.1em;text-align:center;border-radius:5px;padding:1px 6px;font:600 .8rem/1.5 var(--sans);white-space:nowrap}.v.s{background:#dbe9fb;color:#174a86}.v.n{background:#fbe3de;color:#8c2b1b}.v.a{background:#e9ebea;color:#4c5257}",
    "mapa": ".duo{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:20px 44px;align-items:center;margin:14px 0}.plano{max-width:430px;margin:0 auto;width:100%}.plano svg{display:block;width:100%;height:auto}.plano path{stroke:#fff;stroke-width:4;stroke-linejoin:round}.plano text{font:700 34px var(--sans);text-anchor:middle;paint-order:stroke;stroke-width:7px;stroke-linejoin:round}"
            "@media(max-width:860px){.duo{grid-template-columns:1fr}.plano{max-width:330px}}",
    "linea": ".pasos{list-style:none;margin:16px auto;padding:0!important;max-width:var(--m)}.pasos li{position:relative;padding:0 0 16px 22px;margin:0!important;border-left:2px solid var(--line)}.pasos li:last-child{border-color:transparent;padding-bottom:0}.pasos li::before{content:\"\";position:absolute;left:-7px;top:6px;width:12px;height:12px;border-radius:50%;background:var(--s1);box-shadow:0 0 0 2px #fff}"
             ".pasos b{display:block;font-size:.92rem}.pasos p{margin:2px 0 0}.pasos small{color:var(--mute)}.pasos .fut::before{background:#fff;box-shadow:inset 0 0 0 2px var(--mute)}"
             ".dos{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));margin:14px 0}.dos>div{background:var(--tile);border-radius:10px;padding:14px 18px}.dos h3{margin:0 0 .3rem}.dos ul{margin:0;padding-left:1.1rem}.dos li,.dos p{margin:.4rem 0;font-size:.94rem}.dos h4{margin:0 0 .3rem;font-size:.98rem}",
    "casos": ".cols .nd{background:none}.caso{margin:38px 0;scroll-margin-top:12px}.caso>h3,.caso>p{max-width:none!important}.caso>h3{font-size:1.2rem;margin-bottom:.2rem}.caso>p{margin:.2rem 0}",
}


class Data:
    def __init__(self, ctx):
        self.ctx, self.d = ctx, ctx.data("galapagar.json")
        d = self.d
        self.towns = {t["ine"]: t for t in d["towns"]}
        self.cmp = {c["id"]: c for c in d["compare"]}
        self.areas = {a["id"]: a for a in d["areas"]}
        self.series = {k: dict(v) for k, v in d["series"].items() if v and len(v[0]) == 2}
        self.town = {k: dict(v) for k, v in d["town"].items() if k != "year"}
        self.video = {}
        for s in d["sessions"]:
            if s["fecha"] not in self.video or s["tipo"] == "ordinaria":
                self.video[s["fecha"]] = s["enlace"]
        votes = d["votes"]
        self.acts, self.props = [v for v in votes if v["tipo"] == "acuerdo"], [v for v in votes if v["tipo"] == "mocion"]
        self.against = [v for v in self.props if v["presenta"] not in ("PP", "Vox")]               # proposals of the opposition
        self.lost = [v for v in votes if v["pp"] != "abstencion" and (v["resultado"] == "aprobado") != (v["pp"] == "si")]  # votes the PP lost
        self.passed = [v for v in self.against if v["resultado"] == "aprobado"]
        self.apart = [v for v in votes if v["pp"] in ("si", "no", "abstencion") and v["pp"] != v["vox"]]    # PP and Vox voted differently
        self.unanimous = [v for v in self.acts if v["en_contra"] == "0" and v["abstenciones"] == "0"]
        self.sittings = len({v["fecha"] for v in votes})
        mine = [m for m in d["motions"] if not set(m["presenta"].split("+")) <= {"PP", "Vox"}]
        self.motions = defaultdict(Counter)
        for m in mine:
            r = m["resultado"]
            self.motions[m["fecha"][:4]]["si" if r.startswith("aprobada") else "no" if r == "rechazada" else "?" if r == "sin publicar" else "x"] += 1
        self.won = [c for c in d["contracts"] if c["fecha"] >= "2024-01-01"]
        self.pay = {c["nombre"]: float(c["bruto_anual"]) for c in d["council"] if c["bruto_anual"]}
        self.budget = {(int(r["anio"]), r["lado"], r["capitulo"]): float(r["euros"]) for r in d["budget"]}
        self.total27 = sum(v for (y, side, _), v in self.budget.items() if y == 2027 and side == "gastos")
        self.works = Counter(w["estado"] for w in d["works"])

    def at(self, day: str, minute: str = "") -> str:
        """[pleno del 25 de junio de 2026, minuto 0:44:57](video)"""
        return f"[pleno del {fecha(day)}{f', {minute}' if minute else ''}]({self.video[day]})"

    def general(self, year: int) -> dict:
        return next(e for e in self.d["elections"]["generales"] if e["year"] == year)


def cm(dataset: str, text: str = "Comunidad de Madrid, datos abiertos") -> str:
    return f"[{text}]({CM}{dataset})"


def got(day: str = DAY) -> str:
    return f"consultado el {fecha(day)}"


def fixed(text: str) -> str:
    """A dated note on what this page got wrong."""
    return f'<p class="callout">{md(f"**Corrección del {fecha(UPDATE)}.** {text}")}</p>'


def data_link(*names: str) -> str:
    return '<p class="note">Datos para descargar: ' + ", ".join(link(f"{OPEN}{n}.csv", f"{n}.csv") for n in names) + ". Licencia CC BY 4.0.</p>"


def checks(items: list[tuple[str, str, str, str]]) -> str:
    """[(si, no or nd; tag; title; text with inline markup)]"""
    return '<ul class="checks">' + "".join(f'<li><span class="tag {state}">{esc(tag)}</span><b>{esc(title)}</b><p>{md(text)}</p></li>' for state, tag, title, text in items) + "</ul>"


def steps(items: list[tuple[str, str, str]], future: tuple[str, ...] = ()) -> str:
    """Timeline: [(date shown, what happened with inline markup, where it is written with inline markup)], then the steps still to come."""
    return '<ol class="pasos">' + "".join(f"<li><b>{esc(a)}</b><p>{md(b)} <small>{md(c[:1] + cap(c[1:]))}</small></p></li>" for a, b, c in items) + "".join(f'<li class="fut"><b>Pendiente</b><p>{md(t)}</p></li>' for t in future) + "</ol>"


def short(iso: str) -> str:
    """17-12-2026, for the narrow columns of long tables."""
    y, m, d = iso.split("-")
    return f"{int(d)}-{int(m)}-{y}"


def money(v: float) -> str:
    """Euros with cents only when there are any."""
    return eur(v, 2 if abs(v - round(v)) > 0.004 else 0)


def when(text: str) -> str:
    return cap(fecha(text)) if text.count("-") == 1 else fecha(text) if text.count("-") == 2 else text


def two_sides(left: str, a: list[str], right: str, b: list[str]) -> str:
    side = lambda name, items: f"<div><h3>{esc(name)}</h3><ul>{''.join(f'<li>{md(i)}</li>' for i in items)}</ul></div>"  # noqa: E731
    return f'<div class="dos">{side(left, a)}{side(right, b)}</div>'


# --- one finding of each page, for its card in the others and in the hub -------------------------------------------------

def findings(g: Data) -> dict[str, tuple[str, str]]:
    d = g.d
    price = d["series"]["precio_m2"]
    fcc = sum(c["euros"] for c in g.won if c["empresa"].startswith("FCC"))
    rich, poor = max(d["areas"], key=lambda a: a["renta_hogar"]), min(d["areas"], key=lambda a: a["renta_hogar"])
    home = d["crime"]["puesto"]["casas"]
    g26 = g.general(2026)
    return {
        "altos-de-la-navata": ("652 viviendas", "en 36 hectáreas entre La Navata y el casco. Qué se ha votado, qué falta y qué dudas hay."),
        "impuestos": ("0,50 %", "será el IBI desde enero, y la basura cuesta de 120 a 552 €. Descuentos, plazos y ejemplos."),
        "presupuesto": (big_eur(g.total27), "para 2027. Cuánto va a cada cosa y cuánto gastan otros municipios."),
        "sueldos": ("59.000 €", "cobra la alcaldía según el portal; el presupuesto de 2027 recoge 66.404 €. Lo que gana cada concejal."),
        "plenos": (f"{len(g.passed)} de {len(g.against)}", f"propuestas de la oposición han salido desde noviembre de 2025. El PP no ha perdido ninguna de las {len(d['votes'])} votaciones."),
        "obras": (num(g.works["en obras"]), "obras en marcha, del puente de La Navata a El Toril: precio, quién paga y cuándo acaban."),
        "contratos": (big_eur(fcc), f"de los {num1(sum(c['euros'] for c in g.won) / 1e6)} millones adjudicados desde 2024 son para FCC."),
        "irregularidades": (f"{len(d['cases'])} casos", "cada uno con su documento o su vídeo, y la respuesta del Ayuntamiento al lado."),
        "vivienda": (f"{num(price[-1][1])} €/m²", f"es el valor medio de tasación, un {pct(100 * (price[-1][1] / price[-5][1] - 1), 0)} más que hace un año. Alquiler, ventas y esfuerzo por zona."),
        "barrios": (f"{num1(rich['renta_hogar'] / poor['renta_hogar'])} veces", f"separan los ingresos de un hogar de {rich['nombre']} y uno del centro. Mapa de las 13 zonas."),
        "colegios-y-salud": (f"{num(g.cmp['clase']['valor'])} alumnos", f"por clase, menos que en los otros 12 municipios de su tamaño. Centro de salud, urgencias, becas y biblioteca."),
        "seguridad": (f"{home['puesto']}.º de {home['de']}", "municipios madrileños en robos en casas por habitante. En hurtos es de los últimos."),
        "elecciones": ("23 de mayo", f"de 2027: municipales. En las generales de noviembre ganó el PP con el {pct(100 * g26['votos']['PP'] / g26['validos'])}."),
        "poblacion": (num(d["series"]["poblacion"][-1][1]), "habitantes, más del doble que en 1996, y un empleo por cada seis."),
    }


def cards(g: Data, skip: str = "") -> str:
    f = findings(g)
    return '<ul class="cards">' + "".join(f"<li>{link(f'/{BASE}{s}/', n)}<p><strong>{esc(f[s][0])}</strong> {esc(f[s][1])}</p></li>" for s, n in TOPICS if s != skip) + "</ul>"


def topic(g: Data, slug: str, *, title: str, description: str, h1: str, dek: str, card: tuple[str, str], body: list[str], questions: list[tuple[str, str]], refs: list[tuple[str, str, str]], data: tuple[str, ...], links: list[tuple[str, str]] = (), style: str = "", published: str = DAY, modified: str | None = None) -> Page:
    """A subject page: its body, common questions, sources and the way to the other subjects."""
    html, ld = kit.faq(questions)
    body = [*body, html, section("De dónde sale", sources(refs), data_link(*data), id="fuentes"), f'<section id="mas"><h2>Más sobre Galapagar</h2>{cards(g, slug)}</section>']
    p = Page(path=f"{BASE}{slug}/", title=title, description=description, h1=h1, crumb=NAME[slug], eyebrow="Galapagar, al detalle", dek=dek, card=card, kind="article", published=published, modified=modified, links=list(links), style=style + ".d{white-space:nowrap}", brand=len(title) < 44,
             crumbs=[("Ayuntamientos", "/municipios/"), ("Madrid", "/municipios/madrid/"), ("Galapagar", f"/{BASE}")], body="".join(body))
    p.ld = [{**kit.article_ld(p), "about": PLACE}, ld]
    return p


PLACE = {"@type": "City", "@id": f"{kit.SITE}/{BASE}#municipio", "name": "Galapagar", "sameAs": "https://www.wikidata.org/wiki/Q1615953", "containedInPlace": {"@type": "AdministrativeArea", "name": "Comunidad de Madrid"}}


# --- the hub --------------------------------------------------------------------------------------------------------------

BANDS = [("Los vecinos", ("renta", "paro", "empleos", "alquiler", "delitos", "casas")), ("Lo que pagan", ("ibi", "tributos")),
         ("En qué gasta el Ayuntamiento", ("social", "cultura", "deporte", "policia", "limpieza", "aparato", "inversion")), ("Colegios y biblioteca", ("clase", "visitas", "prestamos")), ("Sus cuentas", ("dias", "deuda"))]


def strip(g: Data) -> str:
    """One line per measure and one dot per town, all as a percentage of the median of the 13; one zero-based scale."""
    top = 300
    axis = '<div class="eje" aria-hidden="true"><i></i><div><span style="left:0">0</span><span style="left:33.33%">la mediana</span><span style="left:66.67%">el doble</span><span style="left:100%">el triple</span></div><i></i></div>'
    out = []
    for title, keys in BANDS:
        rows = []
        for k in keys:
            c = g.cmp[k]
            dec = 0 if c["valor"] >= 100 else 1
            dots = []
            for ine, v in sorted(c["valores"].items(), key=lambda x: x[0] == INE):
                share = 100 * v / c["mediana"]
                dots.append(f'<i class="{"me" if ine == INE else "o"}{" fin" if share > top else ""}" style="left:{min(share, top) / top * 100:.1f}%;background:{HOT if ine == INE else REST}" data-tip="{esc(g.towns[ine]["municipio"])}: {esc(num(v, dec).removesuffix(",0"))} {esc(c["unidad"])}, {esc(num(share))} % de la mediana"></i>')
            rows.append(f'<li><span class="bl">{esc(c["nombre"])}<small>{esc(num(c["valor"], dec).removesuffix(",0"))} {esc(c["unidad"])}, {esc(c["cuando"])}</small></span><span class="dt">{"".join(dots)}</span><b>{c["puesto"]}.º de {c["de"]}</b></li>')
        out.append(f'<p class="grp">{esc(title)}</p><ul class="dumb strip">{"".join(rows)}</ul>')
    return legend([("Galapagar", HOT), ("Los otros 12 municipios", REST)]) + axis + "".join(out)


def compare_table(g: Data) -> str:
    towns = sorted(g.d["towns"], key=lambda t: t["ine"] != INE)
    rows = []
    for c in g.d["compare"]:
        cell = lambda v: ("·", -1) if v is None else (num(v, 0 if v >= 100 else 1).removesuffix(",0"), v)  # noqa: E731
        rows.append([f"{c['nombre']}, {c['unidad']} ({c['cuando']})", cell(c["mediana"]), *(cell(c["valores"].get(t["ine"])) for t in towns)])
    return table([("Medida", "w"), ("Mediana", "n"), *((t["municipio"], "n") for t in towns)], rows)


def hub(g: Data, m: municipios.Data) -> Page:
    d, r = g.d, next(r for r in m.rows if r["ine"] == INE)
    c = g.cmp
    pop = d["series"]["poblacion"]
    price = d["series"]["precio_m2"]
    pays = m.pmp[INE]
    spent = c["cultura"]["valor"] + c["deporte"]["valor"]
    others = sorted(c["cultura"]["valores"][i] + c["deporte"]["valores"][i] for i in c["cultura"]["valores"])
    dek = (f"**{num(pop[-1][1])} habitantes** y un gobierno de PP y Vox: el PP no ha perdido ninguna de las {len(d['votes'])} votaciones del pleno desde noviembre de 2025. Hay **{num1(g.total27 / 1e6)} millones** de presupuesto para 2027, **652 viviendas** en trámite, "
           f"{g.works['en obras']} obras en marcha y elecciones municipales el **23 de mayo de 2027**.")
    tiles = [
        ("Habitantes", num(pop[-1][1]), f"a 1 de enero de 2026; en {pop[0][0]} eran {num(pop[0][1])}"),
        ("Concejales del gobierno", "13 de 21", f"PP, 10, y Vox, 3. [Quién es quién](#gobierno)"),
        ("Presupuesto de 2027", big_eur(g.total27), f"[en qué se gasta](/{BASE}presupuesto/)"),
        ("Deuda con bancos", eur(r["debt"]), "a 31-12-2025. En julio de 2026 ya había usado 1,6 millones"),
        ("Tarda en pagar", f"{num(r['days'])} días", f"la ley permite 30. Un año antes tardaba {num(pays['2025-09'])}"),
        ("Sueldo de la alcaldía", "59.000 €", f"en el portal; [66.404 € en el presupuesto de 2027](/{BASE}sueldos/)"),
        ("Renta neta por persona", eur(c["renta"]["valor"]), "al año, 2024: la mediana de los municipios de Madrid de su tamaño"),
        ("Precio de la vivienda", f"{num(price[-1][1])} €/m²", f"tasación de casas de más de cinco años; [un {pct(100 * (price[-1][1] / price[-5][1] - 1), 0)} más en un año](/{BASE}vivienda/)"),
    ]
    now = checks([
        ("nd", "En trámite", "Los Altos de La Navata, hasta 652 viviendas", f"El pleno dio el primer sí el 25 de junio de 2026, por 13 votos a 6. Faltan informes, otra votación y el visto bueno de la Comunidad de Madrid. [Plazos, votos y dudas](/{BASE}altos-de-la-navata/)."),
        ("nd", "En trámite", "La Navata U-1, hasta 86 viviendas", f"Primer sí el 3 de noviembre de 2026, también por 13 a 6. Serían protegidas 33. [Qué más se quiere construir](/{BASE}altos-de-la-navata/#otros)."),
        ("no", "Parado", "Centro de servicios sociales", f"La obra se paró en noviembre de 2025 con un 4 % hecho. El Ayuntamiento acordó con la empresa no seguir. [Qué pasó, paso a paso](/{BASE}contratos/#servicios-sociales)."),
        ("si", "Aprobado", f"Presupuesto de 2027: {num1(g.total27 / 1e6)} millones", f"Definitivo desde el 17 de diciembre de 2026, con 14 votos a favor y 7 en contra. [Partida a partida](/{BASE}presupuesto/)."),
        ("si", "Desde enero", "El IBI baja en 2027 del 0,51 % al 0,50 %", f"La tasa de basuras mantiene la rebaja del 20 % de 2026. [Cuánto se paga](/{BASE}impuestos/)."),
        ("si", "En marcha", "Basuras y limpieza: 54 millones para FCC", f"Es el mayor contrato del Ayuntamiento, de 12 años, y hubo una sola oferta. Los camiones nuevos aún no habían llegado en noviembre de 2026. [Todos los contratos](/{BASE}contratos/)."),
        ("si", "Adjudicado", "Luz y calefacción de calles y edificios, 15 años con Veolia", f"Más de 5 millones de inversión en colegios, placas solares y farolas, [según el Ayuntamiento]({WEB}inversion-mejoras-colegios-galapagar/), que espera ahorrar 726.000 € al año."),
        ("nd", "Pendiente", "El autobús 634 hasta Parquelagos", f"Llegará con el nuevo mapa regional de autobuses. El gobierno municipal calcula que adjudicarlo llevará buena parte de 2027 ({g.at('2026-09-24', '2:52:44')})."),
        ("nd", "Pendiente", "El plan general", "Galapagar no tiene: sigue con normas urbanísticas de 1976 y de 1988-1989, que cambia por partes. El avance de un plan nuevo es de 2023."),
    ])
    fig = figure("municipios-de-su-tamano", f"Galapagar tiene la renta del municipio del medio, un {pct(100 - 100 * c['empleos']['valor'] / c['empleos']['mediana'], 0)} menos de empleo y la mitad de gasto en cultura y en deporte", strip(g),
                 dek="Cada punto es un municipio de entre 20.001 y 50.000 habitantes. La línea discontinua es el del medio, así que un punto a la mitad de camino hasta ella tiene la mitad. A la derecha, el puesto de Galapagar de más a menos.",
                 notes=(f"Los cuadrados del borde pasan del triple: Navalcarnero debe {eur(c['deuda']['valores']['28096'])} por habitante. San Martín de la Vega y Humanes no enviaron la liquidación de 2025, y de Humanes falta un año de criminalidad. "
                        "Cada ayuntamiento decide en qué partida apunta un gasto y algunos prestan servicios junto a otros, así que las diferencias pequeñas de gasto dicen poco."),
                 source=f"[INE]({SRC['adrh']}), renta; {cm('ibi', 'Comunidad de Madrid')}, empleo, paro, alquiler, IBI, criminalidad, alumnos y bibliotecas; [Ministerio de Hacienda]({SRC['conprel']}), gasto, deuda y días de pago; {got()}.", table_html=compare_table(g))
    reading = bullets([
        f"**«Es un pueblo rico».** No en conjunto: la renta es la del municipio del medio. Dentro, [un hogar de Parquelagos ingresa {num1(g.areas['08']['renta_hogar'] / g.areas['11']['renta_hogar'])} veces lo que uno del centro](/{BASE}barrios/).",
        f"**«Pagamos más que nadie».** El IBI por habitante es el del medio y los impuestos y tasas municipales, un {pct(100 - 100 * c['tributos']['valor'] / c['tributos']['mediana'], 0)} menores que la mediana.",
        f"**«Está arruinado».** No: debe {eur(c['deuda']['valor'])} por habitante y paga antes que diez de los otros doce. Pero eso convive con poco gasto en servicios: es el último en cultura y en deporte, {eur(spent)} por habitante entre los dos, cuando el del medio gasta {eur(st.median(others))}.",
        f"**«Se gasta poco en cultura, así que nadie la usa».** Tampoco: su biblioteca tiene {num1(c['visitas']['valor'])} visitas y {num1(c['prestamos']['valor'])} préstamos por habitante, como el municipio del medio. [Colegios, salud y biblioteca](/{BASE}colegios-y-salud/).",
        f"**«Es inseguro».** Depende de qué se mire: en robos en casas es el segundo, y en hurtos [está entre los que menos tienen](/{BASE}seguridad/).",
        f"**Lo que más lo separa es el empleo:** {num(c['empleos']['valor'])} puestos de trabajo por cada 1.000 habitantes, el que menos de los 13. [Quién trabaja dónde](/{BASE}poblacion/#empleo).",
    ])
    sides = {"PP": "gobierno", "Vox": "gobierno", "No adscrita": "elegida en la lista de Vox", "PSOE": "oposición", "Por Galapagar": "oposición", "GET": "oposición"}
    who = section("¿Quién gobierna en Galapagar?", prose(
        "**Carla Isabel Greciano Barrado (PP) es la alcaldesa desde el 17 de junio de 2023.** Gobierna con Vox. El PP tiene 10 de los 21 puestos y Vox conserva 3 de los 4 que ganó: su cuarta concejala dejó el grupo y vota por su cuenta.",
        f"En la oposición están el PSOE, Por Galapagar (Más Madrid, IU y Galapagar Importa) y Galapagar Entre Todos (GET). [Qué votó cada grupo en {len(d['votes'])} votaciones](/{BASE}plenos/)."),
        bars([(n, k, None, PARTY[n], sides[n]) for n, k in SEATS.items()]),
        table(["Nombre", "Grupo", ("Cargo y áreas", "w")], [[x["nombre"], x["partido"], x["cargo"] + (f": {x['areas'][:1].lower() + x['areas'][1:]}" if x["areas"] else "")] for x in d["council"]], caption=f"Los 21 miembros del pleno. Fuente: [portal de transparencia]({SRC['corporacion']}), 13 de julio de 2026.", sort=False), id="gobierno")
    dates = section("Fechas de 2027 en Galapagar", table(["Cuándo", ("Qué", "w"), "Dónde consta"], [
        ["1 de enero", "Se cierra el censo que vale para mayo: quien se empadrone después vota donde estaba antes.", link("/calendario-electoral/", "Calendario electoral")],
        ["1 de enero", "El IBI pasa del 0,51 % al 0,50 %.", link(SRC["ibi"], "Ordenanza del IBI")],
        ["Antes del 29 de enero", "Familias numerosas: pedir el descuento del IBI y de la basura. La web municipal dice 1 de febrero; la ordenanza, antes del último día hábil de enero.", link(SRC["basuras"], "Ordenanza de basuras")],
        ["Enero", "Fin previsto de las obras de El Toril y de la estación de La Navata.", link(f"/{BASE}obras/", "Obras")],
        ["Marzo", "Fin previsto de las aceras de la carretera de La Navata.", link(f"/{BASE}obras/", "Obras")],
        ["Primavera", "Fin previsto del puente de La Navata, que ahora tiene un solo carril.", link(f"/{BASE}obras/", "Obras")],
        ["23 de mayo", "Elecciones municipales y a la Asamblea de Madrid.", link("/calendario-electoral/", "Calendario electoral")],
        ["13 y 14 de septiembre", "Fiesta local: lunes y martes no laborables en el municipio.", link(SRC["festivos"], "BOCM, 14-12-2026")],
        ["Octubre", "Fin previsto de las pistas de Parquelagos.", link(f"/{BASE}obras/", "Obras")],
        ["Otoño", "Pago de la tasa de basuras. En 2026 fue del 15 de septiembre al 30 de noviembre; las fechas de 2027 no están publicadas.", link(f"/{BASE}impuestos/", "IBI y basuras")],
    ], raw=(2,), sort=False), id="fechas")
    extra = [
        ("no", "Faltan tres años", "Mandar el control del gasto a la Cámara de Cuentas", f"El 30 de abril de 2026 no tenía los datos de 2023, 2024 ni 2025. En septiembre, el concejal de Hacienda habló de «una remisión pendiente». [Qué consta y qué responde](/{BASE}irregularidades/#control-interno)."),
        ("no", "No consta", "Publicar los contratos menores", f"Hizo 389 en 2024, y la Plataforma de Contratación no recoge ninguno desde septiembre de 2022. [Más sobre sus contratos](/{BASE}contratos/#menores)."),
    ]
    duties = section("¿Cumple el Ayuntamiento de Galapagar con sus obligaciones?", f'<ul class="checks">{"".join(municipios.duties(m, r))}</ul>', checks(extra), prose(f"[Todos los casos que constan, con la respuesta del Ayuntamiento](/{BASE}irregularidades/)."), id="obligaciones")
    unknown = section("Lo que no hemos podido saber", bullets([
        "**Los informes de Los Altos de La Navata.** En el pleno se citó uno ambiental «favorable con condiciones»; no lo hemos encontrado publicado.",
        "**Las condiciones de la vivienda joven**: quién podrá pedirla, a qué precio y si será de compra o de alquiler. El Ayuntamiento dice que es pronto.",
        f"**Qué se ha hecho con lo que aprueba el pleno.** El Ayuntamiento no publica qué acuerdos se han cumplido. En febrero de 2026, el pleno rechazó por 12 votos a 8 una moción que lo pedía ({g.at('2026-02-26', '0:54:36')}).",
        "**Cuánto cobró la alcaldía en 2024** según el registro del Ministerio: el Ayuntamiento no lo comunicó.",
    ]), prose(f"¿Tienes un documento oficial que lo aclare, o has visto un error? [Avísanos]({kit.REPO}/issues)."), id="faltan")
    questions, faq_ld = kit.faq([
        ("¿Quién es la alcaldesa de Galapagar?", "Carla Isabel Greciano Barrado, del PP, desde el 17 de junio de 2023. Gobierna con Vox."),
        ("¿Cuándo son las próximas elecciones municipales en Galapagar?", f"El 23 de mayo de 2027, a la vez que las de la Asamblea de Madrid. [Cómo ha votado Galapagar desde 1987](/{BASE}elecciones/)."),
        ("¿Cuántos habitantes tiene Galapagar?", f"{num(pop[-1][1])} a 1 de enero de 2026, según el INE. Son {num(pop[-1][1] - pop[-2][1])} más que un año antes."),
        ("¿Qué días son fiesta local en Galapagar en 2027?", f"El lunes 13 y el martes 14 de septiembre, según el [calendario laboral de la Comunidad de Madrid]({SRC['festivos']})."),
        ("¿Dónde se ven los plenos de Galapagar?", f"En la [página de vídeos del Ayuntamiento]({SRC['videos']}). Suelen ser el último jueves de mes, a las 10:00 o a las 17:00."),
        ("¿Cuánto debe el Ayuntamiento de Galapagar?", f"{eur(r['debt'])} a bancos al cerrar 2025. En 2013 debía {num1(float(r['deuda_2013']) / 1e6)} millones. En julio de 2026 el concejal de Hacienda dijo que había usado 1,6 millones de sus préstamos."),
        ("¿Hay plan general en Galapagar?", "No. Siguen en vigor las normas subsidiarias de 1976 y 1988-1989, con cambios puntuales. El avance de un plan general se presentó en 2023."),
    ])
    entry = next(e for e in catalog.extra() if e["id"] == "galapagar")
    near = [x for x in sorted(m.prov["Madrid"], key=lambda x: abs(x["pop"] - r["pop"])) if x is not r][:8]
    body = "".join([
        stats(tiles), section("Elige un tema", cards(g), id="temas"), section("Qué se está decidiendo", now, id="ahora"),
        section("¿Cómo está Galapagar al lado de sus iguales?", prose("Trece municipios de Madrid tienen entre 20.001 y 50.000 habitantes. Aquí están juntos, con lo que todos publican de la misma forma."), fig, prose("**Qué resuelve este gráfico, y qué no:**"), reading, id="comparacion"),
        who, dates, duties, contratos.town_block(g.ctx, r), subvenciones.town_block(g.ctx, r), unknown, questions,
        section("Otros ayuntamientos de Madrid de tamaño parecido", '<ul class="links">' + "".join(f"<li>{link(x['url'], x['municipio'])}</li>" for x in near) + "</ul>", prose("[Todos los de Madrid](/municipios/madrid/) · [Buscar otro](/municipios/)"), id="cerca"),
        section("De dónde sale", prose(f"De los vídeos de los plenos, el portal de transparencia y la web del Ayuntamiento; el Boletín Oficial de la Comunidad de Madrid; la Plataforma de Contratación, y los datos abiertos del INE, el Ministerio de Hacienda, el del Interior y la Comunidad de Madrid. Todo {got()}.",
                                       "Los votos y las respuestas salen del vídeo, con su minuto. Lo que dice un grupo se atribuye a ese grupo. No nombramos a vecinos ni a particulares."),
                sources([("Vídeos de los plenos", SRC["videos"], "Ayuntamiento de Galapagar"), ("Portal de transparencia", SRC["portal"], "Ayuntamiento de Galapagar"), ("Boletín Oficial de la Comunidad de Madrid", "https://www.bocm.es", "anuncios desde 2016"), ("Datos abiertos de la Comunidad de Madrid", "https://datos.comunidad.madrid", "42 conjuntos de datos"),
                         ("Atlas de distribución de renta", SRC["adrh"], "INE, 2015 a 2024"), ("Liquidación de presupuestos", SRC["conprel"], "Ministerio de Hacienda, 2024 y 2025"), ("Plataforma de Contratación", SRC["placsp"], f"hasta el {fecha(d['contracts_until'])}")]),
                prose(f"[Descarga las {len(entry['files'])} tablas](/datos/#galapagar), con licencia CC BY 4.0."), id="fuentes"),
    ])
    p = Page(path=BASE, title="Ayuntamiento de Galapagar: gobierno, sueldos, obras y cuentas", brand=False, h1="Galapagar, al detalle: quién gobierna, qué se decide y adónde va el dinero", crumb="Galapagar", eyebrow="Ayuntamientos · Madrid", dek=dek, kind="article", published=DAY, modified=UPDATE,
             description=f"Quién gobierna Galapagar, qué vota el pleno, {num1(g.total27 / 1e6)} millones de presupuesto, 652 viviendas en trámite, obras, sueldos, IBI y basuras, con su fuente oficial.", card=("652 viviendas", f"en trámite, {len(d['votes'])} votaciones, {g.works['en obras']} obras y {num1(g.total27 / 1e6)} millones de presupuesto: Galapagar, al detalle, con cada dato enlazado a su fuente."),
             crumbs=[("Ayuntamientos", "/municipios/"), ("Madrid", "/municipios/madrid/")], body=body, style=STYLE["tira"] + "@media(min-width:900px){.stats,#temas .cards{grid-template-columns:repeat(4,1fr)}#temas .cards li:first-child{grid-column:span 3}}", links=[("Qué se está decidiendo", "#ahora"), ("Quién gobierna", "#gobierno"), ("Fechas de 2027", "#fechas"), ("Preguntas frecuentes", "#preguntas")])
    p.ld = [{**kit.article_ld(p), "about": [{"@type": "GovernmentOrganization", "name": "Ayuntamiento de Galapagar", "url": WEB, "areaServed": {"@id": PLACE["@id"]}}, PLACE]}, faq_ld,
            dataset_ld(BASE, entry["title"], entry["summary"], [("/" + f, "text/csv") for f in entry["files"]], [tuple(x) for x in entry["sources"]], temporal=entry["temporal"], modified=entry["updated"], keywords=entry["keywords"])]
    return p


# --- taxes ----------------------------------------------------------------------------------------------------------------

def taxes(g: Data) -> Page:
    rows = g.d["taxes"]
    rate = {int(r["anio"]): float(r["valor"]) for r in rows if r["tributo"] == "IBI"}
    waste = defaultdict(dict)
    for r in rows:
        if r["tributo"].startswith("Tasa"):
            waste[(r["tributo"].split(": ")[1], r["concepto"])][r["anio"]] = float(r["valor"])
    homes = [(k[1], v["2025"], v["2026"]) for k, v in waste.items() if k[0] == "viviendas"]
    shops = [(k[1], v["2025"], v["2026"]) for k, v in waste.items() if k[0] == "locales"]
    c = g.cmp["ibi"]
    pop25, acc24, acc25 = g.d["accounts"]["2025"]["pop"], g.d["accounts"]["2024"], g.d["accounts"]["2025"]
    fee = {24: acc24["ingresos_detalle"]["30"], 25: acc25["ingresos_detalle"]["30"]}
    cost = {24: acc24["politicas"]["basuras"]["hab"] * acc24["pop"], 25: acc25["politicas"]["basuras"]["hab"] * pop25}
    value = [75_000, 100_000, 150_000, 200_000, 300_000]
    cases = [("Un piso con 100.000 € de valor catastral", 100_000, "Piso"), ("Una casa de 200.000 € con parcela de 1.000 m²", 200_000, "Casa con parcela de 601 a 1.200 m²"), ("Una casa de 300.000 € con parcela de 3.000 m²", 300_000, "Casa con parcela de 2.501 a 5.000 m²")]
    bill = lambda v, kind, y: v * rate[y] / 100 + waste[("viviendas", kind)]["2025" if y == 2025 else "2026"]  # noqa: E731
    ranked = sorted(g.d["ibi_rates"].values(), reverse=True)
    body = [
        stats([("IBI desde enero de 2027", pct(rate[2027], 2), f"era el {pct(rate[2026], 2)} en 2026 y el {pct(rate[2022], 2)} en 2022"), ("IBI de una casa de 100.000 €", eur(1000 * rate[2027]), "de valor catastral, que no es el de mercado"),
               ("Basura de un piso", "120 €", "al año; en 2025 eran 150 €"), ("Basura de una casa", "de 144 a 552 €", "según lo que mida la parcela")]),
        section("¿Cuánto se paga de IBI en Galapagar?", prose(f"**El {pct(rate[2027], 2)} del valor catastral en 2027.** Es una bajada escalonada que el pleno aprobó en 2023: 0,53 % en 2024, 0,52 % en 2025, 0,51 % en 2026 y 0,50 % en 2027. Para saber lo tuyo, multiplica por 0,005 el valor catastral que sale en tu último recibo."),
                figure("tipo-del-ibi", f"El tipo del IBI ha bajado del {pct(rate[2007], 2)} de 2007 al {pct(rate[2027], 2)} de 2027", columns([(str(y), rate[y]) for y in sorted(rate)], lambda v: pct(v, 2), every=5),
                       dek="Tipo de los inmuebles urbanos.", source=f"[Ordenanza del IBI]({SRC['ibi']}) desde 2024, [la de 2023]({BOCM}2022/11/29/BOCM-20221129-81.PDF) y {cm('ibi', 'Comunidad de Madrid')} hasta 2022; {got()}.",
                       notes="La estadística de la Comunidad de Madrid repite en 2026 el 0,52 % de 2025. La ordenanza publicada dice 0,51 %, y es la que vale.",
                       table_html=table(["Año", ("Tipo", "n")], [[str(y), (pct(rate[y], 2), rate[y])] for y in sorted(rate)])),
                table(["Valor catastral", ("Recibo de 2022", "n"), ("Recibo de 2026", "n"), ("Recibo de 2027", "n"), ("Ahorro de 2026 a 2027", "n")], [[(eur(v), v), *((money(v * rate[y] / 100), v * rate[y]) for y in (2022, 2026, 2027)), money(v * (rate[2026] - rate[2027]) / 100)] for v in value],
                      caption="Lo que saldría antes de descuentos, sin cambiar el valor catastral.", sort=False),
                prose("El recibo baja 10 € por cada 100.000 € de valor catastral. **El valor catastral no es el precio de tu casa**: suele ser bastante menor y cambia pocas veces."), id="ibi"),
        section("¿Cuánto cuesta la tasa de basuras?", prose("Depende del tipo de vivienda y, en las casas, de la parcela. El pleno rebajó un 20 % la de las viviendas para 2026, y sigue igual en 2027."),
                figure("tasa-de-basuras", "Un piso paga 120 € al año y una casa con más de 5.000 m² de parcela, 552 €", dumbbell(homes, "2025", "2026 y 2027", eur), source=f"[Ordenanza de basuras de 2026]({SRC['basuras']}) y [la de 2025]({BOCM}2024/12/23/BOCM-20241223-63.PDF); {got()}.",
                       table_html=table([("Vivienda o local", "w"), ("2025", "n"), ("2026 y 2027", "n")], [[n, (money(a), a), (money(b), b)] for n, a, b in homes + shops], sort=False)),
                prose(f"**¿Por qué hay que pagarla?** Una [ley estatal de 2022](https://www.boe.es/buscar/act.php?id=BOE-A-2022-5809#a1-3) obliga a los ayuntamientos a cobrar una tasa que cubra lo que cuesta la basura. Galapagar ya tenía una, pero no llegaba: en 2024 liquidó {num1(fee[24] / 1e6)} millones por servicios básicos y gastó {num1(cost[24] / 1e6)} en recoger y tratar residuos. "
                      f"En 2025 liquidó **{num1(fee[25] / 1e6)} millones y gastó {num1(cost[25] / 1e6)}**. Es decir, la parte que cubre la tasa pasó del {pct(100 * fee[24] / cost[24], 0)} al {pct(100 * fee[25] / cost[25], 0)}."), id="basuras"),
        section("IBI y basuras juntos: tres recibos de ejemplo", table([("Ejemplo", "w"), ("2025", "n"), ("2026", "n"), ("2027", "n")], [[n, *((money(bill(v, k, y)), bill(v, k, y)) for y in (2025, 2026, 2027))] for n, v, k in cases], caption="Suma de los dos recibos, sin descuentos. Son ejemplos, no medias del municipio.", sort=False), id="ejemplos"),
        section("Descuentos que puedes pedir", prose("**Familias numerosas, en el IBI de su casa.** Depende del valor catastral, garaje y trastero incluidos:"),
                table(["Valor catastral", ("Categoría general", "n"), ("Categoría especial", "n")], [["Hasta 125.000 €", "90 %", "90 %"], ["De 125.000 a 190.000 €", "50 %", "75 %"], ["De 190.000 a 250.000 €", "30 %", "60 %"], ["250.000 € o más", "25 %", "50 %"]], sort=False),
                bullets([
                    "**Familias numerosas, en la basura:** un 15 % si son de categoría general y un 25 % si son de especial, según la [ordenanza](" + SRC["basuras"] + "). La [web municipal](" + WEB + "familias-numerosas-bonificaciones/) dice 20 % para las de especial; manda la ordenanza.",
                    "**Cuándo pedirlos:** la ordenanza dice «antes del último día hábil» de enero y la web, hasta el 1 de febrero. Para no arriesgar, antes del 29 de enero. Si se pide después, cuenta para el año siguiente. En años sucesivos no hay que repetirlo hasta que caduque el título.",
                    "**Placas solares:** un 50 % del IBI durante cinco años, salvo que fueran obligatorias.", "**Cargador de coche eléctrico:** un 10 % del IBI, cinco años como máximo.", "**Vivienda protegida:** un 50 % del IBI durante los tres años siguientes a su calificación.",
                    "**Punto limpio:** la basura baja un 5 % con 6 a 8 visitas al año, un 6 % con 9 a 11 y un 7 % con 12 o más.", "**Compostar en casa:** un 5 % de la basura durante cuatro años.", "**Personas en riesgo de exclusión:** un 90 % de la basura. Se pide antes de acabar el año.",
                    f"**Pagar a plazos:** un 2 % en dos veces, un 3 % en seis y un 5 % en diez, de febrero a noviembre, según la [ordenanza general]({BOCM}2025/01/15/BOCM-20250115-41.PDF). Se pide antes del 30 de diciembre para el año siguiente. Domiciliar el IBI sin fraccionar da un 1 %, aunque la web municipal habla de un 5 %."]), id="descuentos"),
        section("¿Cuándo se paga?", table(["Recibo", "Plazo de 2026"], [["IBI", "Del 15 de septiembre al 30 de noviembre"], ["Basuras", "Del 15 de septiembre al 30 de noviembre"], ["Vehículos", "Del 2 de marzo al 16 de mayo"], ["Vados", "Del 1 de septiembre al 20 de noviembre"]], sort=False),
                prose(f"Es el [calendario de la concejalía de Hacienda]({WEB}areas-municipales/hacienda/). El de 2027 no está publicado todavía. Se paga en [tributos.galapagar.es](https://tributos.galapagar.es), en bancos colaboradores o en el Ayuntamiento."), id="plazos"),
        section("¿Es mucho o poco?", prose(f"**En el medio.** Galapagar liquida {eur(c['valor'])} de IBI por habitante, justo la mediana de los 13 municipios madrileños de su tamaño. Su tipo es el {['', 'primero', 'segundo', 'tercero', 'cuarto'][ranked.index(g.d['ibi_rates'][INE]) + 1]} más alto, pero el tipo engaña: se aplica a valores catastrales que en cada municipio son de un año distinto."),
                figure("ibi-por-habitante", f"Galapagar recauda {eur(c['valor'])} de IBI por habitante: el puesto {c['puesto']} de {c['de']}", bars([(g.towns[i]["municipio"], v, None, HOT if i == INE else REST) for i, v in sorted(c["valores"].items(), key=lambda x: -x[1])], eur, ref=("la mediana", c["mediana"])),
                       dek="Cuota líquida del IBI urbano entre la población. Municipios de Madrid de 20.001 a 50.000 habitantes, 2025.", source=f"{cm('ibi')}; {got()}.",
                       table_html=table(["Municipio", ("IBI por habitante", "n"), ("Tipo, 2026", "n")], [[g.towns[i]["municipio"], (eur(v), v), (pct(g.d["ibi_rates"][i], 2), g.d["ibi_rates"][i])] for i, v in sorted(c["valores"].items(), key=lambda x: -x[1])])),
                prose(f"Si se suman todos los impuestos y tasas municipales, son {eur(g.cmp['tributos']['valor'])} por habitante, frente a una mediana de {eur(g.cmp['tributos']['mediana'])}: el puesto {g.cmp['tributos']['puesto']} de {g.cmp['tributos']['de']}."), id="comparacion"),
        section("Qué dicen unos y otros", two_sides("Gobierno (PP y Vox)", [
                    f"El IBI baja cada año y en 2027 se recaudarán 400.000 € menos, un 4 % ({g.at('2026-11-03', '0:09:23')}).", f"La tasa de basuras viene de una ley estatal, y Galapagar da más descuentos que ningún otro municipio, según Vox ({g.at('2026-12-17', '0:37:14')}). No hemos comparado los descuentos de los demás."],
                "Oposición", [f"GET: la gente paga dos veces el reciclaje de los envases, en el precio del producto y en la tasa. La recaudación pasa de 1,13 millones en 2024 a 3,4 previstos en 2027 ({g.at('2026-12-17', '0:16:13')}).", f"GET: otros municipios han bajado el IBI al 0,40 o al 0,45 % para compensar la basura ({g.at('2026-12-17', '0:28:43')}).", f"PSOE: la rebaja de impuestos no compensa la subida de la basura ({g.at('2026-12-17', '0:33:57')})."]), id="debate"),
        section("Otras tasas que han cambiado", bullets([
            f"**Bomberos:** se suprime. El pleno lo aprobó por unanimidad en septiembre de 2026 y se [expuso al público en octubre]({SRC['bomberos']}). Hacienda dijo que la pagaban las aseguradoras y que no subirá nada a cambio. Se parecía a la de Aranjuez, que el Supremo anuló en parte: [el caso](/{BASE}irregularidades/#bomberos).",
            f"**Aparcamiento regulado:** desde agosto de 2026 hay un permiso para quien trabaja en la zona, a 40 € por 30 días, y una multa se puede anular por 8 € en la hora siguiente. Está en la [nueva ordenanza]({SRC['ser']}).",
            f"**Vados:** el nuevo censo cuenta 6.667. En junio quedaban unas 2.500 reclamaciones y se habían entregado unas 1.000 placas ({g.at('2026-06-25', '3:26:36')}).", "**Herencias:** la plusvalía de lo que se hereda tiene un descuento del 95 %."]), id="otras"),
    ]
    return topic(g, "impuestos", title="IBI y tasa de basuras de Galapagar: cuánto se paga en 2027", h1="El IBI de Galapagar baja al 0,50 % en 2027 y la basura cuesta de 120 a 552 € al año", card=("0,50 %", "será el IBI de Galapagar en 2027. La basura cuesta 120 € por piso y de 144 a 552 € por casa."),
                 description="IBI del 0,50 % en 2027 y basura de 120 € por piso y de 144 a 552 € por casa: ejemplos de recibo, descuentos, plazos y comparación con otros municipios.",
                 dek="Una casa con 200.000 € de valor catastral pagará **1.000 € de IBI**, 20 menos que en 2026. La tasa de basuras se queda como estaba: 120 € por piso y más en las casas, según la parcela. Las familias numerosas tienen hasta **finales de enero** para pedir su descuento.", body=body,
                 questions=[("¿Cuánto es el IBI en Galapagar en 2027?", "El 0,50 % del valor catastral en los inmuebles urbanos y el 0,65 % en los rústicos. Con 150.000 € de valor catastral salen 750 €."),
                            ("¿Cuándo se paga el IBI en Galapagar?", "En 2026, del 15 de septiembre al 30 de noviembre, igual que la basura. El calendario de 2027 no está publicado."),
                            ("¿Cuánto se paga de basura por un piso?", "120 € al año en 2026 y 2027. En 2025 eran 150 €."),
                            ("¿Qué descuento tiene una familia numerosa?", "En el IBI, del 25 al 90 % según la categoría y el valor catastral. En la basura, el 15 % si es de categoría general y el 25 % si es especial. Se piden en enero."),
                            ("¿Se puede pagar a plazos?", "Sí: en 2, 6 o 10 veces, con un descuento del 2, el 3 o el 5 %. Hay que pedirlo antes del 30 de diciembre del año anterior y domiciliar el recibo.")],
                 refs=[("Ordenanza del IBI", SRC["ibi"], "BOCM, 26-12-2023: tipos de 2024 a 2027 y descuentos"), ("Ordenanza de basuras", SRC["basuras"], "BOCM, 23-12-2025: tarifas vigentes"), ("Ordenanza general de tributos", BOCM + "2025/01/15/BOCM-20250115-41.PDF", "BOCM, 15-1-2025: pago a plazos"), ("IBI por municipios", CM + "ibi", "Comunidad de Madrid, a partir del Catastro"), ("Liquidación de presupuestos", SRC["conprel"], "Ministerio de Hacienda, 2024 y 2025")],
                 data=("impuestos", "comparacion"), links=[("Calcula tu IBI", "#ibi"), ("Tarifa de basuras", "#basuras"), ("Descuentos", "#descuentos"), ("Plazos", "#plazos")], style=STYLE["linea"], modified=UPDATE)


# --- pay ------------------------------------------------------------------------------------------------------------------

def pay(g: Data) -> Page:
    council = g.d["council"]
    gov = [c for c in council if c["lado"] == "gobierno"]
    total = sum(float(c["bruto_anual"]) for c in gov)
    peers = sorted(((t["municipio"], t["sueldo24"], t["pop"], t["partido"]) for t in g.d["towns"] if t["sueldo24"] is not None), key=lambda t: -t[1])
    silent = [t["municipio"] for t in g.d["towns"] if t["sueldo24"] is None and t["ine"] != INE]
    paid = [p[1] for p in peers if p[1]]
    staff = [("Jefatura de gabinete", 41_000), ("Prensa", 40_000), ("Asesoría", 36_000), ("Asesoría", 19_000), ("Asesoría", 18_000)]
    gob = g.d["accounts"]["2025"]["politicas"]["gobierno"]
    body = [
        stats([("Alcaldía, en el portal", "59.000 €", "brutos al año, dato de julio de 2026"), ("Alcaldía, en el presupuesto de 2027", "66.404 €", "según Por Galapagar, que cita el anexo de personal"), ("Gobierno, en total", eur(total), f"los {len(gov)} concejales, según el portal"), ("Concejal sin sueldo", "400 €", "por pleno, con un máximo de 20 al año")]),
        section("¿Cuánto cobra la alcaldesa de Galapagar?", prose("**Circulan tres cifras.** La diferencia son las subidas anuales, que siguen a las de los empleados públicos:"),
                steps([("Julio de 2023", "El pleno fija **59.000 €** brutos al año para la alcaldía. El acuerdo dice que subirán cada año lo mismo que los sueldos del sector público.", "[Régimen de dedicaciones](https://transparencia.galapagar.es/doc/5a4c23784bebd7e1eedd9d3b0ca69bc0.pdf)"),
                       ("Julio de 2026", "El portal de transparencia sigue publicando **59.000 €**.", f"[Corporación municipal]({SRC['corporacion']})"),
                       ("6 de noviembre de 2026", "El Ayuntamiento explica que la diferencia, cercana al 12 %, es la suma de las subidas de cada año desde 2023. Se estaban pagando, pero no constaban en el anexo de personal de los presupuestos.", f"[Nota del Ayuntamiento]({WEB}actualizacion-sueldos-municipales-galapagar/)"),
                       ("17 de diciembre de 2026", "Por Galapagar dice que la alcaldesa ya cobraba **63.544 €** y pregunta si la intervención lo sabía. La alcaldesa responde que han «reconocido el error» y que la oposición tampoco lo detectó en tres años.", g.at("2026-12-17", "0:18:12 y 0:32:41")),
                       ("2027", "El presupuesto recoge **66.404 €** para la alcaldía y 61.902 € para las tenencias, según Por Galapagar. Es un 4,5 % más, a la espera de que el Estado apruebe esa subida para los funcionarios.", g.at("2026-11-03", "0:21:54"))]), id="alcaldesa"),
        section("Lo que gana cada concejal", table(["Nombre", "Grupo", ("Bruto al año", "n"), ("Cargo y áreas", "w")], [[c["nombre"], c["partido"], (eur(float(c["bruto_anual"])), float(c["bruto_anual"])) if c["bruto_anual"] else ("400 € por pleno", 0), c["cargo"] + (f": {c['areas'][:1].lower() + c['areas'][1:]}" if c["areas"] else "")] for c in council],
                                                 caption=f"Importes del portal de transparencia a 13 de julio de 2026: son los de 2023, sin las subidas posteriores. Fuente: [Corporación municipal]({SRC['corporacion']})."),
                prose("Los 13 concejales del gobierno cobran un sueldo. En la oposición solo hay una dedicación parcial, del PSOE, con 26.600 €: el acuerdo de 2023 la reserva a los grupos de tres o más concejales. El resto cobra 400 € por pleno, hasta 8.000 € al año."), id="concejales"),
        section("¿Es mucho? Lo que cobraban otras alcaldías en 2024", prose(f"**Está en la parte alta, sin ser el más alto.** De los otros 12 municipios madrileños de su tamaño, {len(peers)} dijeron al Ministerio cuánto cobró su alcaldía en 2024. Los 59.000 € que publica Galapagar serían el tercer sueldo más alto; si aquel año ya se pagaba la subida, pudo ser el segundo, porque Algete pagó 60.000."),
                figure("alcaldias", f"En 2024, las alcaldías de municipios parecidos cobraron de {eur(min(paid))} a {eur(max(paid))}", bars(sorted([(n, v, None, REST, f"{num(p)} habitantes, {pp}") for n, v, p, pp in peers] + [("Galapagar", 59000, None, HOT, "importe del portal; no lo comunicó al Ministerio")], key=lambda x: -x[1]), eur),
                       source=f"[Ministerio para la Transformación Digital y de la Función Pública (ISPA)]({municipios.SRC['ispa']}), retribuciones de 2024; [portal de transparencia]({SRC['corporacion']}), Galapagar; {got()}.",
                       notes=f"En Villanueva de la Cañada consta cero. No informaron, además de Galapagar: {join(silent)}.",
                       table_html=table(["Municipio", ("Bruto en 2024", "n"), ("Habitantes", "n"), "Partido"], [[n, (eur(v), v), (num(p), p), pp] for n, v, p, pp in peers] + [["Galapagar (portal)", (eur(59000), 59000), (num(g.towns[INE]["pop"]), g.towns[INE]["pop"]), "PP"]])),
                prose(f"El sueldo es una parte. Todos los órganos de gobierno costaron {num1(gob['hab'])} € por habitante en 2025, y la mediana de los municipios españoles de 20.001 a 50.000 habitantes es de {num1(gob['mediana'])} €. Más comparaciones, en [el presupuesto](/{BASE}presupuesto/)."), id="comparacion"),
        section("Personal de confianza", prose(f"El portal recoge cinco puestos elegidos por el gobierno, que suman {eur(sum(v for _, v in staff))} al año. El presupuesto de 2027 prevé seis."),
                bars([(n, v) for n, v in staff], eur), '<p class="note">Bruto anual según el portal de transparencia, julio de 2026. No damos nombres: no son cargos electos.</p>', id="confianza"),
        section("Qué dicen unos y otros", two_sides("Gobierno (PP y Vox)", [f"Es la misma subida que la de los 247 empleados municipales, y también la cobra la concejala del PSOE con dedicación ({g.at('2026-12-17', '0:21:20')}).", f"Una alcaldesa del PSOE cobraba en 2007 lo que cobra la actual en 2026 ({g.at('2026-12-17', '0:36:08')}). No lo hemos podido comprobar."],
                "Oposición", [f"PSOE: los órganos de gobierno costarán 1.364.411 € en 2027, 81.000 más que en 2026 ({g.at('2026-12-17', '0:22:12')}).", f"PSOE: el anterior alcalde se bajó el sueldo a 48.000 € ({g.at('2026-12-17', '0:33:57')}).", f"Por Galapagar: durante tres años se llevó al pleno un anexo de personal que no era real ({g.at('2026-12-17', '0:30:38')})."]), id="debate"),
    ]
    return topic(g, "sueldos", title="Sueldo de la alcaldesa de Galapagar y de los concejales", h1="La alcaldesa de Galapagar cobra 59.000 € según el portal y 66.404 € en el presupuesto de 2027", card=("59.000 o 66.404 €", "lo que cobra la alcaldesa de Galapagar, según se mire el portal de transparencia o el presupuesto de 2027."),
                 description="Cuánto cobra la alcaldesa de Galapagar, por qué hay dos cifras (59.000 y 66.404 €), lo que gana cada concejal y cuánto cobran en otros municipios de Madrid.",
                 dek="La diferencia son las subidas anuales desde 2023, que se pagaban sin constar en el anexo de personal. La alcaldesa **reconoció el error** en el pleno del 17 de diciembre de 2026. Los 13 concejales del gobierno tienen sueldo; en la oposición, uno de ocho.", body=body,
                 questions=[("¿Cuánto cobra la alcaldesa de Galapagar?", "59.000 € brutos al año según el portal de transparencia. El presupuesto de 2027 recoge 66.404 €, con las subidas de cada año desde 2023, según Por Galapagar."),
                            ("¿Cuánto cobra un concejal en Galapagar?", "Con dedicación, de 27.500 a 55.000 € brutos al año, a precios de 2023. Sin dedicación, 400 € por pleno, con un máximo de 20 al año."),
                            ("¿Cuántos concejales tienen sueldo?", "14 de 21: los 13 del gobierno y una del PSOE con dedicación parcial."),
                            ("¿Por qué no aparece Galapagar en la estadística de sueldos del Ministerio?", "Porque el Ayuntamiento no comunicó los datos de 2024. Otros cuatro municipios madrileños de su tamaño tampoco.")],
                 refs=[("Corporación municipal", SRC["corporacion"], "Portal de transparencia de Galapagar, 13-7-2026"), ("Nota sobre los sueldos", WEB + "actualizacion-sueldos-municipales-galapagar/", "Ayuntamiento de Galapagar, 6-11-2026"), ("Plenos del 3 de noviembre y del 17 de diciembre", g.video["2026-12-17"], "vídeo, con el minuto en cada cita"), ("Retribuciones de cargos electos (ISPA)", municipios.SRC["ispa"], "Función Pública, 2024")],
                 data=("concejales", "comparacion"), links=[("La alcaldía", "#alcaldesa"), ("Cada concejal", "#concejales"), ("Otras alcaldías", "#comparacion")], style=STYLE["linea"])


# --- budget ---------------------------------------------------------------------------------------------------------------

SPEND = {"1": "Personal", "2": "Compras, contratas y servicios", "6": "Inversiones", "4": "Ayudas y subvenciones", "9": "Devolver préstamos", "3": "Intereses", "5": "Fondo para imprevistos", "8": "Préstamos al personal"}
INCOME = {"4": "Dinero del Estado y de la Comunidad", "1": "Impuestos directos: IBI, vehículos, plusvalía", "3": "Tasas, multas y precios", "7": "Subvenciones para obras", "9": "Préstamos nuevos", "6": "Venta de suelo", "2": "Impuesto de construcciones", "5": "Alquileres e intereses", "8": "Devolución de préstamos al personal"}
POLICY = {"administracion": "Administración general", "basuras": "Recogida y tratamiento de basuras", "policia": "Policía Local y seguridad", "limpieza": "Limpieza de calles", "vias": "Calles y aceras", "educacion": "Educación", "cultura": "Cultura", "social": "Servicios sociales", "gobierno": "Alcaldía y concejales", "parques": "Parques y jardines",
          "deporte": "Deporte", "fiestas": "Fiestas", "alumbrado": "Alumbrado", "deuda": "Deuda"}
YES, NO = SERIES[0], SERIES[1]


def budget(g: Data, m: municipios.Data) -> Page:
    r = next(r for r in m.rows if r["ine"] == INE)
    b, t27, t26 = g.budget, g.total27, sum(v for (y, s, _), v in g.budget.items() if y == 2026 and s == "gastos")
    pop = g.d["series"]["poblacion"][-1][1]
    mill = lambda v: eur(v) if v < 1e5 else f"{num1(v / 1e6)}\u00a0M€"  # noqa: E731
    acc = g.d["accounts"]["2025"]
    pol, towns = acc["politicas"], acc["municipios"]
    near = lambda k: st.median(pol[k]["cerca"].values())  # noqa: E731
    known = {y: v * 1000 for y, v in g.d["history"]["gastos"]["Inversiones reales"] if v is not None} | {2025: acc["gastos"]["6"][1]}
    real = [(str(y), known.get(y)) for y in range(min(known), 2026)]
    gaps = [y for y, v in real if v is None]
    done = {y: g.d["accounts"][y]["gastos"]["6"][:2] for y in ("2024", "2025")}
    spent = [(POLICY[k], pol[k]["mediana"], pol[k]["hab"]) for k in POLICY]
    spent.sort(key=lambda x: -max(x[1], x[2]))
    pays, debt = m.pmp[INE], [(y, float(r[f"deuda_{y}"]) if r[f"deuda_{y}"] else None) for y in municipios.YEARS]
    late = sum(v > 30 for v in pays.values() if v is not None)
    charged = sum(acc["ingresos"][k][1] for k in "123")  # taxes, fees and fines put up for collection in 2025
    body = [
        stats([("Presupuesto de 2027", big_eur(t27), f"un {pct(100 * (1 - t27 / t26))} menos que en 2026"), ("Por habitante", eur(t27 / pop), "si se gastara todo"), ("Inversiones previstas", big_eur(b[(2027, "gastos", "6")]), f"en 2025 se hizo el {pct(100 * done['2025'][1] / done['2025'][0], 0)} de lo previsto"), ("Deuda con bancos", eur(r["debt"]), "a 31-12-2025; en 2013 eran " + f"{num1(debt[0][1] / 1e6)} millones")]),
        section("¿En qué se gasta el dinero?", prose(f"**Casi ocho de cada diez euros van a sueldos y a pagar a empresas** por basuras, limpieza, luz, mantenimiento o actividades. Las inversiones bajan de {num1(b[(2026, 'gastos', '6')] / 1e6)} a {num1(b[(2027, 'gastos', '6')] / 1e6)} millones y el personal sube de {num1(b[(2026, 'gastos', '1')] / 1e6)} a {num1(b[(2027, 'gastos', '1')] / 1e6)}."),
                figure("en-que-se-gasta", f"El presupuesto de 2027 reparte {num1(t27 / 1e6)} millones: {num1(b[(2027, 'gastos', '2')] / 1e6)} en contratas y compras y {num1(b[(2027, 'gastos', '1')] / 1e6)} en personal", dumbbell([(n, b[(2026, "gastos", c)], b[(2027, "gastos", c)]) for c, n in SPEND.items() if b[(2026, "gastos", c)] + b[(2027, "gastos", c)] > 50_000], "2026", "2027", mill),
                       source=f"[Presupuesto de 2027]({SRC['presupuesto']}) y [de 2026]({SRC['presupuesto26']}), BOCM; {got()}.", table_html=table([("Gasto", "w"), ("2026", "n"), ("2027", "n")], [[n, *((eur(b[(y, "gastos", c)]), b[(y, "gastos", c)]) for y in (2026, 2027))] for c, n in SPEND.items()], sort=False)), id="gasto"),
        section("¿De dónde sale?", prose(f"Un tercio llega del Estado y de la Comunidad, y otro tercio son impuestos municipales. Para cuadrar, se cuenta con vender suelo por {num1(b[(2027, 'ingresos', '6')] / 1e6)} millones y pedir {num1(b[(2027, 'ingresos', '9')] / 1e6)} a los bancos."),
                bars([(n, b[(2027, "ingresos", c)]) for c, n in INCOME.items() if b[(2027, "ingresos", c)] > 50_000], mill), id="ingresos"),
        section("¿Gasta lo mismo que otros ayuntamientos de su tamaño?", prose(
                    f"**No: gasta mucho menos en servicios sociales, cultura y deporte, y mucho más en administración.** Lo comparamos con los {num(towns)} municipios españoles de 20.001 a 50.000 habitantes que enviaron sus cuentas de 2025, por habitante."),
                figure("gasto-comparado", f"Galapagar gasta {eur(pol['social']['hab'])} por habitante en servicios sociales; la mitad de los municipios de su tamaño pasa de {eur(pol['social']['mediana'])}", dumbbell(spent, "Mediana de España", "Galapagar", lambda v: f"{num(v)} €", cb=HOT),
                       dek="Gasto liquidado de 2025 por habitante. La mediana es el municipio que queda justo en medio.", source=f"[Ministerio de Hacienda, liquidación de presupuestos]({SRC['conprel']}); {got()}. Cuentas de la casa a partir de sus tablas.",
                       notes="Cada ayuntamiento decide en qué apartado apunta un gasto. Lo que no se reparte se queda en «administración general», así que parte de la distancia puede ser contable. El reparto de tareas entre ayuntamientos y comunidades cambia de una región a otra: por eso la tabla lleva también la mediana madrileña.",
                       table_html=table([("Gasto por habitante, 2025", "w"), ("Galapagar", "n"), ("Mediana de España", "n"), ("Mediana de Madrid", "n"), (f"Puesto entre {num(towns)}, de menos a más", "n")], [[POLICY[k], (eur(v["hab"], 1), v["hab"]), (eur(v["mediana"], 1), v["mediana"]), (eur(near(k), 1), near(k)), (f"{v['puesto']}.º", v["puesto"])] for k, v in sorted(pol.items(), key=lambda x: -x[1]["hab"]) if k in POLICY])),
                prose(f"**Con los madrileños la distancia es menor, y en algo cambia.** La mediana de los 11 municipios comparables de Madrid es de {eur(near('social'))} en servicios sociales, así que ahí Galapagar está cerca de sus vecinos. En cultura ({eur(pol['cultura']['hab'])} frente a {eur(near('cultura'))}) y en deporte ({eur(pol['deporte']['hab'])} frente a {eur(near('deporte'))}) es el último de los 11.",
                      f"En febrero de 2025, Por Galapagar propuso subir el gasto social hasta la mediana y el pleno lo rechazó. [Todas las mociones](/{BASE}plenos/#mociones)."), id="comparacion"),
        section("Lo presupuestado y lo que de verdad se hace", prose(f"**El presupuesto dice lo que se quiere gastar, no lo que se gasta.** En inversiones la distancia es grande: en 2024 se previeron {num1(done['2024'][0] / 1e6)} millones y se hicieron {num1(done['2024'][1] / 1e6)} (el {pct(100 * done['2024'][1] / done['2024'][0], 0)}); en 2025, {num1(done['2025'][0] / 1e6)} y {num1(done['2025'][1] / 1e6)} (el {pct(100 * done['2025'][1] / done['2025'][0], 0)})."),
                figure("inversion-hecha", f"En 2025 se invirtieron {num1(real[-1][1] / 1e6)} millones; para 2027 se anuncian {num1(b[(2027, 'gastos', '6')] / 1e6)}", columns(real, mill, every=4), dek=f"Inversión reconocida cada año, en euros de entonces. No constan {join(gaps)}.",
                       source=f"{cm('presu_liq_gastos', 'Comunidad de Madrid')}, 2001 a 2024, y [Ministerio de Hacienda]({SRC['conprel']}), 2025; {got()}.", table_html=table(["Año", ("Inversión", "n")], [[y, (eur(v), v) if v is not None else ("no consta", -1)] for y, v in real])), id="ejecucion"),
        section("¿Cuánto debe el Ayuntamiento?", prose(f"**{eur(r['debt'])} a los bancos al cerrar 2025**, {eur(r['dph'])} por habitante. En 2013 eran {num1(debt[0][1] / 1e6)} millones. En julio de 2026, según el concejal de Hacienda, había usado 1.617.290 € de sus préstamos ({g.at('2026-07-30', '3:04:47')})."),
                figure("deuda", f"La deuda bajó de {num1(debt[0][1] / 1e6)} millones en 2013 a cero en 2022 y vuelve a crecer, desde muy abajo", columns(debt, big_eur, every=3), source=f"[Ministerio de Hacienda, deuda viva]({municipios.SRC['deuda']}); {got()}.", notes="Solo cuenta lo que se debe a bancos a 31 de diciembre. No incluye facturas pendientes.",
                       table_html=table(["Año", ("Deuda a 31 de diciembre", "n")], [[y, (eur(v), v) if v is not None else ("no consta", -1)] for y, v in debt])), id="deuda"),
        section("¿Cuánto dinero ha dejado de cobrar?", prose(f"**2.731.993,24 € que ya no se pueden reclamar.** El 28 de mayo de 2026 el pleno dio de baja 18.868 deudas con el Ayuntamiento, de 1997 a 2021, porque habían prescrito: pasaron cuatro años sin que se reclamaran ({g.at('2026-05-28', '1:27:55')}). Equivalen al {pct(100 * 2731993.24 / charged, 0)} de los impuestos, tasas y multas de un solo año, 2025 ({num1(charged / 1e6)} millones). En 2024 fueron otros 5,5 millones, según Por Galapagar.",
                    f"Por Galapagar habló de «dejación de funciones» de los distintos gobiernos ({g.at('2026-05-28', '1:22:57')}), y el PSOE pidió un acuerdo de todos para cobrar mejor. El gobierno respondió que no se perdona nada, que ahí hay deudas de empresas cerradas y de personas fallecidas, y que la nueva oficina de recaudación cobra cada vez más ({g.at('2026-05-28', '1:26:27')}). Se aprobó por 13 votos a favor y 7 abstenciones."), id="deudas-prescritas"),
        section("¿Paga a tiempo a las empresas?", prose(f"**Ahora sí.** En el tercer trimestre de 2026 tardó {num(r['days'])} días de media, y la ley permite 30. Un año antes tardaba {num(pays['2025-09'])}. En {late} de los últimos {len(pays)} trimestres se pasó del límite."),
                columns([(q[5:] + "/" + q[2:4], pays.get(q)) for q in m.quarters], lambda v: f"{num(v)} días", ref=("30 días", 30), hot=lambda v: v > 30, every=3), f'<p class="note">Periodo medio de pago por trimestre. Fuente: {link(municipios.SRC["pmp"], "Ministerio de Hacienda")}, {got()}.</p>', id="pagos"),
        section("Qué dicen unos y otros del presupuesto de 2027", two_sides("Gobierno (PP y Vox)", [
                    f"No hay déficit, se bajan impuestos y hay cerca de 2 millones en bonificaciones y 237.000 € en ayudas directas ({g.at('2026-11-03', '0:09:23')}).", "El nuevo contrato de energía ahorrará 726.000 € al año (el mismo pleno).", f"Es el quinto presupuesto en cuatro años, y la deuda baja del 22 al 16 % de los ingresos ({g.at('2026-12-17', '0:37:14')})."],
                "Oposición", [
                    f"PSOE: de los 7,4 millones de inversión, solo 627.000 € son ahorro propio; el resto son préstamos, venta de suelo y dinero de la Comunidad ({g.at('2026-11-03', '0:26:03')}).", f"PSOE: no hay un euro para el centro de servicios sociales y la publicidad sube de 70.500 a 120.000 € ({g.at('2026-12-17', '0:22:12')}).",
                    f"Por Galapagar: la ayuda de emergencia lleva dos años en 83.612 € y los toros reciben 127.400 € ({g.at('2026-11-03', '0:21:54')}).", f"GET: son cuentas que cuadran, pero sin mirar al futuro ({g.at('2026-12-17', '0:28:43')})."]),
                prose(f"Se aprobó el 17 de diciembre con 14 votos a favor (PP, Vox y la concejala no adscrita) y 7 en contra. Por Galapagar había reclamado que se incluyera dinero para retirar el amianto de los edificios municipales, y el pleno lo rechazó. [Todos los votos](/{BASE}plenos/)."), id="debate"),
    ]
    return topic(g, "presupuesto", title="Presupuesto de Galapagar 2027: en qué se gasta el dinero", h1=f"Galapagar tendrá {num1(t27 / 1e6)} millones en 2027: en qué se gastan y qué hacen otros municipios", card=(big_eur(t27), f"de presupuesto para 2027. En cultura y deporte, Galapagar gasta {eur(pol['cultura']['hab'] + pol['deporte']['hab'])} por habitante, el que menos de su grupo en Madrid."),
                 description=f"El presupuesto de Galapagar para 2027, {num1(t27 / 1e6)} millones: en qué se gasta, de dónde sale, cuánto se cumple y cuánto gastan otros municipios como él.",
                 dek=f"Son **{eur(t27 / pop)} por habitante**. Gasta en servicios sociales, cultura y deporte bastante menos que la mayoría de municipios españoles de su tamaño, y en administración un {pct(100 * (pol['administracion']['hab'] / pol['administracion']['mediana'] - 1), 0)} más que el del medio. Tiene poca deuda, y en 2025 hizo menos de la mitad de las inversiones previstas.", body=body,
                 questions=[("¿Cuál es el presupuesto de Galapagar para 2027?", f"{eur(t27, 2)}. En 2026 fue de {eur(t26, 2)}."), ("¿En qué gasta más el Ayuntamiento?", f"En compras y contratas ({num1(b[(2027, 'gastos', '2')] / 1e6)} millones) y en personal ({num1(b[(2027, 'gastos', '1')] / 1e6)})."),
                            ("¿Cuánta deuda tiene Galapagar?", f"{eur(r['debt'])} a 31 de diciembre de 2025, {eur(r['dph'])} por habitante. La mediana de los municipios madrileños de su tamaño es de {eur(g.cmp['deuda']['mediana'])}."), ("¿Cuánto tarda en pagar a sus proveedores?", f"{num(r['days'])} días de media en el tercer trimestre de 2026, dentro del límite legal de 30."), ("¿Cuánto gasta en servicios sociales?", f"{eur(pol['social']['hab'])} por habitante en 2025. La mediana es de {eur(near('social'))} en los municipios madrileños parecidos y de {eur(pol['social']['mediana'])} en los de toda España.")],
                 refs=[("Presupuesto de 2027", SRC["presupuesto"], "BOCM, 29-12-2026"), ("Presupuesto de 2026", SRC["presupuesto26"], "BOCM, 11-12-2025"), ("Liquidación de presupuestos", SRC["conprel"], "Ministerio de Hacienda, 2024 y 2025"), ("Deuda viva", municipios.SRC["deuda"], "Ministerio de Hacienda"), ("Periodo medio de pago", municipios.SRC["pmp"], "Ministerio de Hacienda"), ("Plenos de mayo, julio, noviembre y diciembre de 2026", SRC["videos"], "vídeo, con el minuto en cada cita")],
                 data=("presupuesto", "gasto-por-habitante", "comparacion"), links=[("En qué se gasta", "#gasto"), ("Comparado con otros", "#comparacion"), ("Deuda", "#deuda"), ("Qué dicen unos y otros", "#debate")], style=STYLE["linea"])


# --- council ----------------------------------------------------------------------------------------------------------------

VOTE = {"si": ("s", "sí"), "no": ("n", "no"), "abstencion": ("a", "abst."), "ausente": ("a", "no estaba"), "dividido": ("a", "dividido")}


def mark(v: str) -> str:
    c, text = VOTE[v]
    return f'<span class="v {c}">{text}</span>'


def ballot(g: Data, v: dict) -> list:
    """A row of the tables of votes: sitting, subject, who put it forward, each group and the result."""
    result = f"{'Aprobada' if v['resultado'] == 'aprobado' else 'Rechazada'}<br><small>{v['a_favor']}-{v['en_contra']}" + (f"-{v['abstenciones']}" if v["abstenciones"] != "0" else "") + "</small>"
    return [f'{link(g.video[v["fecha"]], short(v["fecha"]))}<br><small>minuto {esc(v["minuto"])}</small>', v["asunto"], "Gobierno" if v["presenta"] == "gobierno" else join(v["presenta"].split("+")), *(mark(v[k]) for k in GROUPS), result]


BALLOT = [("Pleno", "d"), ("Asunto", "w"), "Presenta", *GROUPS.values(), ("Resultado", "d")]
WORDS = {1: "una", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve", 10: "diez"}
# The three that passed and the closest one that did not; tests/test_integridad_galapagar.py says when these words stop matching the votes.
PASSED = ("Dos son de GET: un sitio fijo para una almoneda al aire libre y usos múltiples para el local municipal de la calle Llama. La tercera, de Por Galapagar, pide la nacionalidad española para los saharauis nacidos "
          "bajo administración española. El PP votó a favor de dos y se abstuvo en la de la almoneda.")
TIGHT = {"Segunda fase de Galapagar Río": "segunda fase de Galapagar Río, de GET"}


def apart(g: Data) -> str:
    return (f"Vox votó no al Pacto de las Alcaldías por el clima y la energía. El PP votó no a la moción de Vox contra las balizas V16 y se abstuvo en la que llevó contra la «inmigración masiva»: cayeron las dos. "
            f"Y el 26 de marzo el PP y toda la oposición votaron retirar del orden del día la moción de Vox contra los menús halal, por 18 votos a 3 ({g.at('2026-03-26', '1:49:55')}).")


def council(g: Data) -> Page:
    d, votes, acts = g.d, g.d["votes"], g.acts
    split = [(n, [sum(v[k] == x for v in acts) for x in ("si", "abstencion", "no")]) for k, n in GROUPS.items()]
    by = {n: p for n, p in split}
    talk, whole = d["talk"], sum(SEATS.values())
    dates = sorted({v["fecha"] for v in votes})
    mins = [s["minutos"] for s in d["sessions"] if s["minutos"]]
    seen = [s["vistas"] for s in d["sessions"] if s["vistas"] is not None]
    mo = g.motions
    known = {y: mo[y]["si"] + mo[y]["no"] for y in sorted(mo)}
    tight = min((v for v in g.against if v["resultado"] == "rechazado"), key=lambda v: int(v["en_contra"]) - int(v["a_favor"]))
    vox_no = [v for v in acts if v["vox"] == "no"]
    ours = [v for v in g.props if v["presenta"] in ("Vox", "PP")]
    raw = tuple([0, *range(3, 4 + len(GROUPS))])
    body = [
        stats([("Votaciones desde noviembre de 2025", num(len(votes)), f"en {len(dates)} plenos, contadas una a una"), ("Perdidas por el PP", num(len(g.lost)), "tiene 10 de 21 puestos y gobierna con Vox, que tiene 3"), ("Propuestas de la oposición", f"{len(g.passed)} de {len(g.against)}", "aprobadas en ese tiempo"), ("Aprobado por unanimidad", f"{len(g.unanimous)} de {len(acts)}", "propuestas del gobierno")]),
        section("¿Qué vota cada grupo?", prose(f"**El PP votó que sí a las {len(acts)} propuestas del gobierno, y Vox a {by['Vox'][0]}.** Después, quien más las apoyó fue la concejala no adscrita, elegida en la lista de Vox: {by['No adscrita'][0]}. La oposición no vota siempre en contra: GET apoyó {by['GET'][0]}, Por Galapagar {by['Por Galapagar'][0]} y el PSOE {by['PSOE'][0]}."),
                figure("voto-por-grupo", f"De {len(acts)} propuestas del gobierno, el PSOE votó en contra de {by['PSOE'][2]}, Por Galapagar de {by['Por Galapagar'][2]} y GET de {by['GET'][2]}", stacked([(n, p, f"{SEATS[n]} {'puesto' if SEATS[n] == 1 else 'puestos'}") for n, p in split], ["Sí", "Abstención", "No"], [YES, MUTED, NO], num, total=True),
                       dek=f"Voto de cada grupo a las {len(acts)} propuestas del gobierno, del {fecha(dates[0])} al {fecha(dates[-1])}.", source=f"[Vídeos de los plenos]({SRC['videos']}); {got()}.", table_html=table(["Grupo", ("Sí", "n"), ("Abstención", "n"), ("No", "n")], [[n, *p] for n, p in split])),
                prose(f"Las {len(g.unanimous)} que salieron por unanimidad son, entre otras, los planes contra incendios e inundaciones, la patrulla nocturna Búho, la supresión de la tasa de bomberos y el nuevo límite con Torrelodones."), id="votos"),
        section("¿Qué ha conseguido sacar la oposición?", prose(f"**{cap(WORDS[len(g.passed)])} propuestas de {len(g.against)}.** {PASSED}"),
                table(BALLOT, [ballot(g, v) for v in reversed(g.passed)], sort=False, raw=raw),
                prose(f"La que se quedó más cerca fue la {TIGHT[tight['asunto']]}: cayó por {tight['en_contra']} votos a {tight['a_favor']}, con la abstención de Vox ({g.at(tight['fecha'], tight['minuto'])}). GET la volvió a llevar un mes después y cayó otra vez, por 10 a 8."), id="oposicion"),
        section("¿Cuándo votan distinto el PP y Vox?", prose(f"**En {len(g.apart)} de {len(votes)} votaciones.** En {WORDS[sum(v['vox'] == 'abstencion' for v in g.apart)]} de ellas Vox se abstuvo, y en ninguna perdió el PP. {apart(g)}"),
                table(BALLOT, [ballot(g, v) for v in reversed(g.apart)], sort=False, raw=raw), id="pp-y-vox"),
        section("Las mociones de la oposición, año a año", prose(f"**En 2024 salieron {mo['2024']['si']} de {known['2024']}; en 2025, {mo['2025']['si']} de {known['2025']}; en 2026, {mo['2026']['si']} de {known['2026']}.** Muchas de las aprobadas son declaraciones o encargos sin fecha: que se aprueben no quiere decir que se cumplan. El Ayuntamiento no publica qué se ha hecho con ellas, y en febrero de 2026 el pleno rechazó, por 12 votos a 8, una moción que lo pedía."),
                figure("mociones", f"El pleno aprobó {mo['2024']['si']} mociones de la oposición en 2024, {mo['2025']['si']} en 2025 y {mo['2026']['si']} en 2026", stacked([(y, [mo[y]["si"], mo[y]["no"]], f"{mo[y]['?']} sin resultado publicado" if mo[y]["?"] else "") for y in sorted(mo)], ["Aprobadas", "Rechazadas"], [YES, NO], num, total=True),
                       dek="Mociones votadas de PSOE, Por Galapagar, GET y la concejala no adscrita, solos o juntos, desde julio de 2023.", source=f"[Listas municipales de mociones]({SRC['portal']}) hasta enero de 2026 y [vídeos de los plenos]({SRC['videos']}) después; {got()}.",
                       notes="2023 solo cuenta desde julio. No están las retiradas ni las aplazadas.",
                       table_html=table(["Año", ("Aprobadas", "n"), ("Rechazadas", "n"), ("Retiradas o aplazadas", "n")], [[y, mo[y]["si"], mo[y]["no"], mo[y]["x"]] for y in sorted(mo)])), id="por-ano"),
        section("Todas las votaciones desde noviembre de 2025", table(BALLOT, [ballot(g, v) for v in reversed(votes)], caption="A favor, en contra y, si las hubo, abstenciones. Lo hemos contado nosotros en el vídeo de cada pleno: el Ayuntamiento publica los acuerdos, pero no qué votó cada grupo. No están las actas ni las votaciones sobre el orden del día.", sort=False, filter_label="Buscar un asunto o un grupo", raw=raw), id="todas"),
        section("¿Quién habla en el pleno?", figure("tiempo-de-palabra", f"El PP tiene el {pct(100 * SEATS['PP'] / whole, 0)} de los puestos y habla el {pct(talk['PP'], 0)} del tiempo; GET, con uno, el {pct(talk['GET'], 0)}", dumbbell([(n, 100 * SEATS[n] / whole, talk[n]) for n in SEATS], "Parte de los puestos", "Parte del tiempo", lambda v: pct(v, 0)),
                       dek=f"Tiempo de palabra en {len(mins)} plenos, de noviembre de 2025 a diciembre de 2026.", source=f"[Vídeos de los plenos]({SRC['videos']}), con los tiempos que da su propio índice; {got()}.", notes="La alcaldía preside y da los turnos: su tiempo cuenta como del PP.",
                       table_html=table(["Grupo", ("Puestos", "n"), ("Parte del tiempo", "n")], [[n, SEATS[n], (pct(talk[n]), talk[n])] for n in SEATS])), id="palabra"),
        section("Lo que preguntó la oposición y lo que le contestaron", table([("Pleno", "d"), ("Pregunta", "w"), ("Respuesta del gobierno", "w")], [[f'{link(g.video[q["fecha"]], short(q["fecha"]))}<br><small>minuto {esc(q["minuto"])}</small>', f"{q['pregunta']} ({q['presenta']})", q["respuesta"]] for q in reversed(d["questions"])],
                caption=f"{len(d['questions'])} preguntas de los plenos de junio a diciembre de 2026, resumidas.", sort=False, filter_label="Buscar en las preguntas", raw=(0,)), id="preguntas-al-gobierno"),
        section(f"Las {len(d['motions'])} mociones del mandato", table([("Pleno", "d"), "Presenta", ("Moción", "w"), "Resultado"], [[(short(m_["fecha"]), m_["fecha"]), join(m_["presenta"].split("+")), m_["asunto"], m_["resultado"][:1].upper() + m_["resultado"][1:]] for m_ in reversed(d["motions"])], caption="Desde julio de 2023, de todos los grupos. El texto oficial de cada una está en la tabla descargable.", filter_label="Buscar una moción"), id="mociones"),
        section("¿Cuándo son los plenos y dónde se ven?", prose(f"**Suelen ser el último jueves de cada mes**, unas veces a las 10:00 y otras a las 17:00. Duran de {num(min(mins))} a {num(max(mins))} minutos. Se pueden ver en la [página de vídeos del Ayuntamiento]({SRC['videos']}), que permite saltar a cada asunto y a cada intervención.",
                f"Los ve muy poca gente: el día que los descargamos, los {len(seen)} últimos tenían entre {min(seen)} y {max(seen)} visitas cada uno."), id="ver"),
    ]
    return topic(g, "plenos", title="Plenos de Galapagar: qué vota cada grupo y qué se aprueba", h1=f"El pleno de Galapagar ha aprobado {len(g.passed)} de las {len(g.against)} propuestas de la oposición desde noviembre de 2025", card=(f"{len(g.passed)} de {len(g.against)}", f"propuestas de la oposición ha aprobado el pleno de Galapagar desde noviembre de 2025. El PP no ha perdido ninguna de las {len(votes)} votaciones."),
                 description=f"Qué vota cada grupo en el pleno de Galapagar: {len(votes)} votaciones contadas una a una, {len(d['motions'])} mociones del mandato y {len(d['questions'])} preguntas con su respuesta.",
                 dek=f"El PP, que gobierna con Vox, **no ha perdido ninguna de las {len(votes)} votaciones** de esos {len(dates)} plenos. Pero {len(g.unanimous)} de sus {len(acts)} propuestas salieron por unanimidad. Aquí está cada voto, con el minuto del vídeo.", body=body,
                 questions=[("¿Quién tiene mayoría en Galapagar?", "PP y Vox juntos: 13 de 21 puestos, 10 y 3. La mayoría está en 11."), ("¿Cuántas mociones de la oposición se aprueban?", f"En 2026, {mo['2026']['si']} de {known['2026']}. En 2025 fueron {mo['2025']['si']} de {known['2025']} y en 2024, {mo['2024']['si']} de {known['2024']}."),
                            ("¿Votan siempre lo mismo el PP y Vox?", f"No. Desde noviembre de 2025 votaron distinto en {len(g.apart)} de {len(votes)} ocasiones."),
                            ("¿Cuándo es el próximo pleno?", "El Ayuntamiento lo anuncia unos días antes. Los ordinarios suelen ser el último jueves de mes."), ("¿Dónde están los vídeos de los plenos?", f"En [videoactas.galapagar.es]({SRC['videos']}), con un índice para saltar a cada asunto.")],
                 refs=[("Vídeos de los plenos", SRC["videos"], f"Ayuntamiento de Galapagar: {len(dates)} sesiones con votaciones, de noviembre de 2025 a diciembre de 2026"), ("Portal de transparencia", SRC["portal"], "listas de acuerdos y de mociones de 2023 a enero de 2026")], data=("votaciones", "mociones", "preguntas", "plenos"),
                 links=[("Qué vota cada grupo", "#votos"), ("PP y Vox", "#pp-y-vox"), ("Cada votación", "#todas"), ("Preguntas y respuestas", "#preguntas-al-gobierno")], style=STYLE["votos"], modified=UPDATE)


# --- contracts --------------------------------------------------------------------------------------------------------------

ACCENTS = {"Formacion las": "Formación Las", "Ingenieria": "Ingeniería", "Gestion": "Gestión", "Electricas": "Eléctricas", "Prevencion": "Prevención", "Educacion": "Educación", "Ceramica": "Cerámica", "Atm Grupo": "ATM Grupo", "U.T.E.": "UTE", "H.ZAZO": "H. Zazo"}


def firm_name(n: str) -> str:
    """The contracting platform drops the accents and the capitals of some names."""
    for a, b in ACCENTS.items():
        n = n.replace(a, b)
    return n


def water_sides(g: Data) -> str:
    at = lambda m: g.at("2026-05-28", m)  # noqa: E731
    return two_sides("Gobierno (PP y Vox)", [
        f"El contrato de 2014 no incluía redes y bombeos que el Ayuntamiento ha asumido después ({at('1:29:50')}).",
        f"La empresa hará más obra en lugar de pagar parte del canon: el dinero del contrato es el mismo ({at('1:47:42')}).",
        "Las urbanizaciones con redes privadas podrán pagar las obras en hasta 20 años.",
        "Lo que se invierte cada año está en los informes del expediente."], "Oposición", [
        f"**GET:** el cambio es tan grande que la ley exige un concurso nuevo. Preguntó si se han auditado los 6.002.500 € de inversión que fijaba el contrato de 2014 ({at('1:32:43')}).",
        "**Por Galapagar:** no hay otra salida, porque romper el contrato costaría una indemnización inasumible. La subida, del 19,94 %, queda justo por debajo del 20 % que obligaría a sacarlo otra vez a concurso. Pidió una auditoría independiente.",
        f"**PSOE:** darlo por 35 años fue «una barbaridad», pero estas obras hay que hacerlas ({at('1:39:00')})."])


def deals(g: Data, m: municipios.Data) -> Page:
    d, won = g.d, g.won
    total = sum(c["euros"] for c in won)
    firm, count, page = Counter(), Counter(), {}
    for c in won:
        firm[c["empresa"]] += c["euros"]
        count[c["empresa"]] += 1
        page[c["empresa"]] = c["ficha"]
    theme = Counter()
    for c in won:
        theme[c["tema"]] += c["euros"]
    fcc = sum(v for n, v in firm.items() if n.startswith("FCC"))
    waste = next(c for c in won if c["expediente"] == "80/2025")
    open_ = [c for c in won if c["compite"]]
    alone = [c for c in open_ if c["ofertas"] == 1]
    direct = [c for c in won if not c["compite"]]
    nat = g.ctx.data("contratos/nacional.json")["town_single"]
    pop = d["series"]["poblacion"][-1][1]
    href = lambda n: f"/contratos-publicos/empresa/{page[n]}/" if page.get(n) else None  # noqa: E731
    name = firm_name
    bill = d["bills"]
    paid, minor = sum(float(b["euros"]) for b in bill), d["minor"]
    social = [x for x in d["milestones"] if x["asunto"] == "social"]
    body = [
        stats([("Adjudicado desde 2024", big_eur(total), f"en {num(len(won))} contratos, sin IVA"), ("Para FCC", big_eur(fcc), f"el {pct(100 * fcc / total, 0)}, casi todo por 12 años de basuras y limpieza"), ("Con una sola oferta", f"{len(alone)} de {len(open_)}", f"el {pct(100 * len(alone) / len(open_), 0)}; en todos los ayuntamientos, el {pct(100 * nat, 0)}"), ("Contratos menores publicados", "0", "en la plataforma estatal desde septiembre de 2022")]),
        section("¿Qué empresas cobran más?", prose(f"**FCC, por un contrato que lo cambia todo.** El de basuras y limpieza son {num1(waste['euros'] / 1e6)} millones en 12 años: {num1(waste['euros'] / 12e6)} millones al año, unos {eur(waste['euros'] / 12 / pop)} por habitante. Sin él, el primero sería la obra del centro de servicios sociales, que se canceló."),
                figure("empresas", f"FCC suma {num1(fcc / 1e6)} de los {num1(total / 1e6)} millones adjudicados desde 2024", bars([(name(n), v, href(n), None, f"{count[n]} {'contrato' if count[n] == 1 else 'contratos'}") for n, v in firm.most_common(14)], big_eur), dek="Importe adjudicado sin IVA, por toda la duración del contrato. No es lo que se paga cada año. En las concesiones, como el aparcamiento o las cámaras, es el valor del contrato, que sale en todo o en parte de los usuarios o de las multas.",
                       source=f"[Plataforma de Contratación del Sector Público]({SRC['placsp']}), hasta el {fecha(d['contracts_until'])}; {got()}.", table_html=table([("Empresa", "w"), ("Contratos", "n"), ("Importe", "n")], [[name(n), count[n], (eur(v), v)] for n, v in firm.most_common()])),
                prose("[Todos los contratos de este Ayuntamiento en el buscador nacional](/contratos-publicos/organismo/ayuntamiento-de-galapagar/)."), id="empresas"),
        section("¿En qué se va el dinero?", bars([(n, v) for n, v in theme.most_common()], big_eur), '<p class="note">Contratos adjudicados desde enero de 2024, sin IVA, agrupados por nosotros según su objeto.</p>', id="temas"),
        section("¿Hay competencia?", prose(f"**En uno de cada tres concursos solo se presentó una empresa**: {len(alone)} de {len(open_)}. No es raro: en el conjunto de los ayuntamientos españoles pasa en el {pct(100 * nat, 0)}. Un solo candidato no prueba nada irregular; quiere decir que no hubo con quién comparar.",
                f"Otros {len(direct)} contratos, por {big_eur(sum(c['euros'] for c in direct))}, se negociaron sin publicarlos antes. La ley lo permite en casos concretos, como un artista o un programa informático que solo vende una empresa."),
                table([("Contratos de más de 500.000 € con una sola oferta", "w"), "Empresa", ("Importe", "n"), ("Fecha", "d")], [[c["nombre"], name(c["empresa"]), (eur(c["euros"]), c["euros"]), (short(c["fecha"]), c["fecha"])] for c in sorted(alone, key=lambda c: -c["euros"]) if c["euros"] > 500_000]), id="competencia"),
        section("El centro de servicios sociales: qué pasó con la obra", prose("**Iba a costar 4,2 millones, casi todo pagado por la Comunidad de Madrid, y se quedó en el 4 %.** Esto es lo que consta:"), steps([(when(x["fecha"]), x["hecho"], f"[{x['fuente']}]({x['enlace']})") for x in social], ("El gobierno dice que el edificio se hará, en otro mandato. No hay proyecto nuevo ni fecha.",)),
                two_sides("Gobierno (PP y Vox)", [f"El proyecto que dejó el PSOE tenía fallos y la empresa pedía 1,5 millones más, [según el Ayuntamiento]({WEB}paralizacion-del-proyecto-pir/).", f"El acuerdo evita tres o cuatro años de pleitos ({g.at('2026-07-30')})."], "Oposición", [f"PSOE y Por Galapagar: se devuelve a la empresa una garantía de unos 300.000 € y se renuncia a reclamar daños, contra lo que decían los técnicos ({g.at('2026-07-30', '1:31:53')}).", f"PSOE: el proyecto era bueno y la Comunidad no lo ha criticado ({g.at('2026-12-17', '0:33:57')})."]), id="servicios-sociales"),
        section("El contrato del agua: 35 años, hasta 2049", prose(f"**El pleno lo amplió el 28 de mayo de 2026, por 13 votos a favor y 7 abstenciones.** Es de 2014. La empresa tendrá que invertir 4,6 millones más hasta 2049, cerca de 2 en los dos primeros años, y se ocupará de las redes de urbanizaciones como El Guijo, Parquelagos, Dehesa Nueva o Vistanevada, [según el Ayuntamiento]({WEB}mantenimiento-inversiones-averias/). Desde este curso limpia también las [tuberías de los colegios y edificios municipales]({WEB}saneamiento-colegios-edificios-galapagar/)."),
                water_sides(g), id="agua"),
        section("Facturas pagadas sin contrato en vigor", prose(f"**{num1(paid / 1e6)} millones en cinco votaciones, de diciembre de 2025 a diciembre de 2026.** Son trabajos que se hicieron con el contrato caducado, sin licitar a tiempo o fuera de plazo. La empresa cobra, pero el pleno tiene que aprobarlo."),
                table([("Pleno", "d"), ("Importe", "n"), ("Qué pagaban", "w")], [[f'{link(g.video[b["fecha"]], short(b["fecha"]))}<br><small>minuto {b["minuto"]}</small>', (eur(float(b["euros"]), 2), float(b["euros"])), b["que_pagaban"]] for b in bill], raw=(0,), sort=False),
                prose(f"La alcaldesa dijo que no es «lo más deseable» y que los contratos nuevos de basura, energía, ascensores y teleasistencia acaban con el problema ({g.at('2026-11-03', '1:08:20')}). El PSOE respondió que la intervención lo advierte cada mes ({g.at('2026-11-03', '0:57:38')}).",
                      f"[Qué pasó otros años y qué dice la Cámara de Cuentas](/{BASE}irregularidades/#gasto)."), id="facturas"),
        section("¿Dónde están los contratos menores?", prose("**No los encontramos, y en 2024 hizo 389, por 1.568.208 €.** Es lo que el propio Ayuntamiento comunicó a la [Cámara de Cuentas](https://www.camaradecuentasmadrid.org/admin/uploads/if-ccespm2024-sellado-aprobadocjo22122026.pdf) (pág. 83). Un contrato menor se da sin concurso: hasta 15.000 € en servicios y 40.000 € en obras. La ley obliga a publicarlos cada trimestre.",
                f"En la plataforma estatal solo constan {minor['town']} de Galapagar, y el último es de septiembre de 2022. El portal municipal remite a esa plataforma. De los {len(minor['towns'])} municipios madrileños de su tamaño, {sum(bool(x[3]) for x in minor['towns'])} han publicado los suyos en 2026:"),
                table([("Contratos menores en la plataforma estatal", "w"), *((str(y), "n") for y in minor["years"])], [[n, *((num(v), v) for v in years)] for n, *years in sorted(minor["towns"], key=lambda x: -x[3])], caption=f"Municipios de 20.001 a 50.000 habitantes, por fecha de adjudicación. Fuente: [Plataforma de Contratación]({SRC['placsp']}), hasta el {fecha(d['contracts_until'])}. Un cero quiere decir que no los publica ahí, no que no los haga."),
                prose(f"[Qué responde el Ayuntamiento](/{BASE}irregularidades/#menores) · [Quién publica y quién no en toda España](/contratos-publicos/)"), id="menores"),
        section(f"{num(len(d['pending']))} concursos sin ganador publicado", table(["Expediente", ("Qué se contrata", "w"), ("Presupuesto", "n"), ("Convocado", "d")], [[link(p["enlace"], p["expediente"]), p["nombre"], (eur(p["euros"]), p["euros"]), (short(p["convocada"]), p["convocada"])] for p in d["pending"]], raw=(0,), caption=f"A {fecha(d['contracts_until'])}. Algunos ya se han adjudicado, según el Ayuntamiento, pero la plataforma aún no lo recogía: la energía (Veolia), el césped de El Chopo o las aceras de La Navata."), id="pendientes"),
        section(f"Los {num(len(d['contracts']))} contratos desde 2019", fixed("Siete importes de esta tabla estaban mal, porque la plataforma los publica mal o no los da. El combustible (62/2025) salía por 9 €, que es la rebaja ofrecida: son 53.902,50. Las cámaras (22/2025) salían por 100.359,58 € y el contrato vale 722.202,16. A la ropa de la Policía Local (32/2024) le faltaba el importe: 115.702,48 €. El taller municipal (13/2021, tres lotes) y la recogida de papel (47/2021) llevaban sumado el IVA. "
                "La [ficha nacional](/contratos-publicos/organismo/ayuntamiento-de-galapagar/) conserva los importes de la plataforma, y por eso su total es otro."), table([("Fecha", "d"), ("Qué se contrató", "w"), "Empresa", ("Importe", "n"), ("Ofertas", "n")], [[short(c["fecha"]), link(c["enlace"], c["nombre"]) + (f"<small>{esc(c['nota'])}</small>" if c["nota"] else "<small>Concesión</small>" if c["tipo"].startswith("concesión") else ""), link(f"/contratos-publicos/empresa/{c['ficha']}/", name(c["empresa"])) if c["ficha"] else esc(name(c["empresa"])), eur(c["euros"]), str(c["ofertas"]) if c["ofertas"] else "–"] for c in sorted(d["contracts"], key=lambda c: c["fecha"], reverse=True)],
                raw=(1, 2), sort=False, caption="Importe sin IVA y por toda la duración. En las concesiones es el valor del contrato, no lo que paga el Ayuntamiento. Las personas físicas no se nombran.", filter_label="Buscar un contrato o una empresa"), id="todos"),
    ]
    return topic(g, "contratos", title="Contratos del Ayuntamiento de Galapagar: quién cobra y cuánto", h1=f"{num(fcc / 1e6)} de los {num(total / 1e6)} millones que Galapagar ha adjudicado desde 2024 son para FCC", card=(big_eur(fcc), f"de los {num(total / 1e6)} millones que Galapagar ha adjudicado desde 2024 son para una empresa, FCC: basuras y limpieza, 12 años."),
                 description=f"Los {num(len(d['contracts']))} contratos del Ayuntamiento de Galapagar desde 2019: empresas, importes, concursos con una sola oferta, facturas sin contrato y la obra social parada.",
                 dek=f"Casi todo es un contrato de **12 años de basuras y limpieza**, al que solo se presentó una empresa. En {len(alone)} de {len(open_)} concursos hubo un único candidato, y en un año el pleno aprobó pagar **{num1(paid / 1e6)} millones** en facturas sin contrato en vigor.", body=body,
                 questions=[("¿Quién recoge la basura en Galapagar?", f"FCC Medio Ambiente. Ganó en abril de 2026 un contrato de 12 años por {num1(waste['euros'] / 1e6)} millones sin IVA, que empezó en junio."), ("¿Qué empresa lleva el alumbrado?", "Veolia ha ganado el contrato de energía de calles y edificios, de 15 años, según el Ayuntamiento."),
                            ("¿Por qué se paró el centro de servicios sociales?", "La empresa y el Ayuntamiento acordaron no seguir en mayo de 2026. El gobierno culpa al proyecto y a un sobrecoste de 1,5 millones; la oposición dice que se renunció a reclamar."), ("¿Dónde se buscan los contratos del Ayuntamiento?", f"En la [Plataforma de Contratación del Sector Público]({SRC['placsp']}) y en la [tabla de esta página](#todos).")],
                 refs=[("Plataforma de Contratación del Sector Público", SRC["placsp"], f"contratos hasta el {fecha(d['contracts_until'])}"), ("Nota sobre el centro de servicios sociales", WEB + "paralizacion-del-proyecto-pir/", "Ayuntamiento de Galapagar, 19-5-2026"), ("Vídeos de los plenos", SRC["videos"], "Ayuntamiento de Galapagar")],
                 data=("contratos", "licitaciones-sin-ganador", "facturas-sin-contrato", "contratos-menores", "cronologias"), links=[("Empresas", "#empresas"), ("Centro de servicios sociales", "#servicios-sociales"), ("Facturas sin contrato", "#facturas"), ("Buscar un contrato", "#todos")], style=STYLE["linea"], modified=UPDATE)


# --- irregularities on record -------------------------------------------------------------------------------------------------

def told(g: Data, text: str) -> list[str]:
    """Paragraphs of a case: "|" splits them and {2026-11-03 0:57:38} becomes the link to that sitting."""
    return [re.sub(r"\{(\S+) (\S+)\}", lambda m: g.at(m[1], m[2]), p) for p in text.split("|")]


def case(g: Data, c: dict) -> str:
    """What the documents say and what the town hall answers, side by side."""
    amount = f"{money(float(c['euros']))}, {c['que_importe']}" if c["euros"] else ""
    who = c["gobierno"] if c["gobierno"].startswith("P") else c["gobierno"][:1].lower() + c["gobierno"][1:]
    meta = " · ".join(x for x in (cap(fecha(c["fecha"])), c["quien"], f"Gobierno: {who}", amount, f"[{c['documento']}]({c['enlace']})") if x)
    side = lambda name, text: f"<div><h4>{name}</h4>{prose(*told(g, text))}</div>"  # noqa: E731
    return f'<section class="caso" id="{c["id"]}"><h3>{esc(c["titulo"])}</h3><p class="note">{md(meta)}</p><div class="dos">{side("Lo que consta", c["hechos"])}{side("La respuesta", c["respuesta"])}</div></section>'


def record(g: Data) -> Page:
    d = g.d
    cases = d["cases"]
    official, own = [c for c in cases if c["parte"] == "organismo"], [c for c in cases if c["parte"] == "ayuntamiento"]
    now = sum(c["gobierno"] == "PP y Vox" for c in cases)
    word = lambda n: {8: "ocho", 9: "nueve", 12: "doce"}.get(n, num(n))  # noqa: E731
    years = {int(r["anio"]): r for r in d["control"] if not r["que_mide"].startswith("Gasto sin apuntar")}
    euros = {y: float(r["euros"]) if r["euros"] else None for y, r in years.items()}
    bills = [y for y, r in years.items() if r["que_mide"].startswith("Facturas")]
    budget26 = sum(v for (y, side, _), v in g.budget.items() if y == 2026 and side == "gastos")
    spent18 = 1000 * dict(map(tuple, d["history"]["gastos"]["Total"]))[2018]
    glance = lambda c: [(short(c["fecha"]), c["fecha"]), link(f"#{c['id']}", c["titulo"]), c["quien"], (eur(float(c["euros"])), float(c["euros"])) if c["euros"] else ("–", -1), c["gobierno"]]  # noqa: E731
    body = [
        stats([("Licitaciones anuladas en 2026", "2", "por el tribunal regional de contratos: [la energía](#energia) y [el periódico municipal](#periodico)"), ("Facturas sin contrato en vigor", big_eur(euros[2026]), f"las que votó el pleno en 2026: el {pct(100 * euros[2026] / budget26, 0)} del presupuesto"),
               ("Control del gasto sin enviar", "3 años", "2023, 2024 y 2025, según la [Cámara de Cuentas](#control-interno)"), ("Condenas por corrupción", "0", "que hayamos encontrado, con ningún gobierno")]),
        section(f"Los {len(cases)} casos, de un vistazo", table([("Fecha", "d"), ("Caso", "w"), ("Quién lo dice", "w"), ("Importe", "n"), "Gobierno"], [glance(c) for c in cases], raw=(1,), caption="**El importe es el del contrato o el gasto del que se habla, no dinero perdido.** Un guion quiere decir que no lo hay."),
                prose(f"**{cap(word(now))} de los {len(cases)} son del gobierno actual, y eso no sirve para comparar.** Los plenos que hemos visto enteros son de noviembre de 2025 a diciembre de 2026, así que de los gobiernos anteriores hemos podido mirar menos. Aun así, hay casos del PP, que gobernó hasta junio de 2019; del PSOE y Cs, hasta junio de 2023, y del PP y Vox, desde entonces.",
                      f"No es una lista completa. ¿Falta un caso o una respuesta, o hay un error? [Avísanos]({kit.REPO}/issues)."), id="casos"),
        section(f"{cap(word(len(official)))} casos que señaló un organismo oficial", *(case(g, c) for c in official), id="organismos"),
        section(f"{cap(word(len(own)))} casos que admite el Ayuntamiento o salen de sus papeles", *(case(g, c) for c in own), id="ayuntamiento"),
        section("¿Cuánto se gasta sin contrato o sin control previo?", prose(f"**{num1(euros[2026] / 1e6)} millones en facturas sin contrato en vigor en 2026**, el {pct(100 * euros[2026] / budget26, 0)} del presupuesto. En 2018, el otro año con ese dato, fueron {num1(euros[2018] / 1e6)}, el {pct(100 * euros[2018] / spent18, 0)} de lo gastado."),
                figure("control-del-gasto", f"Galapagar votó {num1(euros[2026] / 1e6)} millones en facturas sin contrato en 2026; de 2023 a 2025 no hay dato oficial",
                       legend([("Facturas sin contrato en vigor", HOT), ("Gasto sin control previo de la intervención", SERIES[0]), ("Sin dato", "repeating-linear-gradient(45deg,#cfd4cd 0 3px,#fff 3px 6px)")]) + columns([(str(y), euros[y]) for y in sorted(euros)], lambda v: num1(v / 1e6), hot=lambda v: v in {euros[y] for y in bills}, each=True),
                       dek="Millones de euros de cada año. Los dos colores miden cosas distintas, así que no se pueden restar.", notes="Sin control previo es el gasto que se hizo sin que la intervención lo revisara antes. En 2020 el Ayuntamiento comunicó que no hubo ninguno. De 2024 y 2025 se sabe que el pleno votó facturas sin contrato, pero la lista oficial de acuerdos no dice por cuánto.",
                       source=f"[Cámara de Cuentas de Madrid]({official[2]['enlace']}), un informe por año, y [vídeos de los plenos]({SRC['videos']}) de 2026; {got(UPDATE)}.",
                       table_html=table(["Año", ("Importe", "n"), ("Qué mide", "w"), "Gobierno", ("Fuente", "w")], [[str(y), (eur(euros[y], 2) if euros[y] is not None else "sin dato", euros[y] if euros[y] is not None else -1), r["que_mide"] + (f". {r['nota']}" if r["nota"] else ""), r["gobierno"], link(r["enlace"], r["fuente"])] for y, r in sorted(years.items())], raw=(4,), sort=False)), id="gasto"),
        section("Lo que está cerrado o salió a favor", bullets([
            "**Contratos del gobierno del PP hasta 2019.** Los denunció Podemos y la policía judicial recogió documentos en el Ayuntamiento. El juzgado lo archivó en 2023, a petición de la fiscalía: no vio indicios de delito, y otros hechos habían prescrito ([prensa local](https://aquienlasierra.es/galapagar/archivadas-denuncias-exalcalde-daniel-perez)).",
            "**El convenio de Parquelagos.** Lo firmó el PP en 2018 y el gobierno del PSOE y Cs quiso anularlo. La comisión jurídica regional [dijo en 2021 que no procedía](https://web.archive.org/web/2023id_/https://www.comunidad.madrid/sites/default/files/dictamenes/2021/dictamen_543-21_des.pdf).",
            "**Los nuevos sueldos de la plantilla.** Se aprobaron en diciembre de 2024 con el informe de la intervención en contra, y el PSOE los denunció. El fiscal del Tribunal de Cuentas pidió en junio de 2025 archivar la denuncia. El PSOE responde que eso no es una sentencia ([prensa local](https://aquienlasierra.es/galapagar/tribunal-cuentas-desestima-denuncia-psoe-relacion-puestos-trabajo)). No sabemos si ya la hay.",
            "**El parque de El Toril.** Dos concejales de Por Galapagar recurrieron la licitación. El [tribunal de contratos](https://www.comunidad.madrid/tacp/resolucion/1222026) no entró a ver quién tenía razón, porque solo admite obras de más de 3 millones y esta es de 1,2."]), id="cerrados"),
        section("Lo que no sabemos", bullets([
            "**En qué acabaron los 39.000 € de impuestos de 2022**, ni quién tendría que responder.",
            "**Cuánto se gastó sin control previo de 2023 a 2025.**",
            "**Cuánto pagaron las aseguradoras por la tasa de bomberos** en 2025 y 2026.",
            "**Si los documentos de los contratos de 2024 se enviaron** después del informe de la Cámara de Cuentas.",
            "**Qué dice exactamente la Junta Electoral.** Solo conocemos su acuerdo por la prensa y por el pleno.",
            "**Qué pleitos tiene abiertos o ha perdido el Ayuntamiento.** No hay una lista pública. Los que solo conocemos por la prensa no están aquí, sean de este gobierno o del anterior."]), id="dudas"),
        section("¿Cómo los hemos buscado?", prose("Buscamos «Galapagar» en 58 informes de la Cámara de Cuentas, que van de las cuentas de 2000 a las de 2025; en las resoluciones del tribunal de contratos y de la comisión jurídica que hemos localizado, y en 14 plenos. Solo están los casos que se pueden comprobar con un documento, con el vídeo o, en uno, con la prensa.",
                "Las citas de los plenos salen de la transcripción automática que publica el Ayuntamiento. El enlace lleva al vídeo y el minuto permite comprobarlas. No nombramos a particulares."), id="metodo"),
    ]
    links_ = {c["id"]: c["enlace"] for c in cases}
    return topic(g, "irregularidades", title="Irregularidades en el Ayuntamiento de Galapagar: qué consta", h1=f"Galapagar: dos licitaciones anuladas, {num1(euros[2026] / 1e6)} millones en facturas sin contrato y la respuesta del Ayuntamiento", card=(f"{len(cases)} casos", "en el Ayuntamiento de Galapagar, cada uno con su documento y la respuesta al lado. No hemos encontrado condenas por corrupción."),
                 description=f"{len(cases)} casos con su documento: dos licitaciones anuladas, datos que la Cámara de Cuentas no tiene y facturas sin contrato, con la respuesta del Ayuntamiento.",
                 dek=f"**No hemos encontrado ninguna condena por corrupción.** Sí {word(len(official))} casos que señaló un organismo oficial y {word(len(own))} que admite el Ayuntamiento o salen de sus papeles, con gobiernos del PP, del PSOE y Cs, y del PP y Vox. Una irregularidad no es un delito.", body=body,
                 questions=[("¿Hay corrupción en el Ayuntamiento de Galapagar?", "No hemos encontrado ninguna condena. Lo que consta son irregularidades administrativas, como licitaciones anuladas, facturas pagadas sin contrato en vigor o datos sin enviar a la Cámara de Cuentas. Las denuncias de 2019 sobre contratos del gobierno del PP se archivaron en 2023."),
                            ("¿Por qué se anuló el concurso de la luz de Galapagar?", "Porque pedía un certificado sin justificar por qué y sus documentos se contradecían, según el tribunal regional de contratos. Fue el 23 de abril de 2026. En julio salió otro concurso, que ganó Veolia."),
                            ("¿Qué es una factura sin contrato?", "La de un trabajo que la empresa hizo con el contrato caducado o sin tramitar. Para pagarla, el pleno tiene que aprobar un «reconocimiento extrajudicial de créditos». Es legal, pero debería ser excepcional."),
                            ("¿Qué es un reparo de la intervención?", "El aviso por escrito de que un gasto no cumple la ley. Lo hace la intervención, que son funcionarios. La alcaldía o el pleno pueden seguir adelante, y entonces hay que comunicarlo cada año a la Cámara de Cuentas.")],
                 refs=[("Control interno de las entidades locales en 2025", links_["control-interno"], "Cámara de Cuentas, 29-7-2026"), ("Contratación de 2024", links_["contratos-pedidos"], "Cámara de Cuentas, 22-12-2026"), ("Planes antifraude", links_["antifraude"], "Cámara de Cuentas, 23-12-2025"), ("Resolución 190/2026", links_["energia"], "Tribunal Administrativo de Contratación Pública"), ("Resolución 086/2026", links_["periodico"], "Tribunal Administrativo de Contratación Pública"),
                       ("Informe sobre la liquidación de 2025", links_["sin-apuntar"], "Intervención del Ayuntamiento de Galapagar"), ("Vídeos de los plenos", SRC["videos"], "Ayuntamiento de Galapagar"), ("Ley de contratos", "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902", "BOE")],
                 data=("irregularidades", "control-del-gasto", "facturas-sin-contrato", "contratos-menores"), links=[("Todos los casos", "#casos"), ("Cuánto se gasta sin control", "#gasto"), ("Lo que está cerrado", "#cerrados"), ("Lo que no sabemos", "#dudas")], style=STYLE["linea"] + STYLE["casos"], published=UPDATE)


# --- Los Altos de La Navata and the rest of the planning -----------------------------------------------------------------------

def altos(g: Data) -> Page:
    d = g.d
    past = [x for x in d["milestones"] if x["asunto"] == "altos"]
    homes = [("Chalés", 200), ("Pisos de precio libre", 154), ("Viviendas protegidas", 298)]
    total = sum(v for _, v in homes)
    stock = dict(map(tuple, d["stock"]))["Total"]
    first = next(v for v in d["votes"] if "aprobación inicial de hasta 652" in v["asunto"])
    body = [
        stats([("Viviendas, como máximo", num(total), f"un {pct(100 * total / stock, 0)} de las que hay hoy en el municipio"), ("Protegidas", "298", f"el {pct(100 * 298 / total, 0)}; aún no se sabe el precio ni quién podrá pedirlas"), ("Terreno", "36 hectáreas", "hoy no urbanizables, entre La Navata y el casco"), ("Primer sí del pleno", "13 a 6", "25 de junio de 2026, con una abstención")]),
        section("¿En qué punto está?", prose("**Aprobado solo de forma inicial: todavía no se puede construir.** Lo que ha pasado y lo que falta:"), steps([(when(x["fecha"]), x["hecho"], f"[{x['fuente']}]({x['enlace']})") for x in past], (
                "Los informes de una docena de organismos, entre ellos la Confederación Hidrográfica del Tajo, el Canal de Isabel II, Carreteras y Patrimonio, y el informe ambiental de la Comunidad de Madrid.",
                "Una segunda votación del pleno, la aprobación provisional.", "La aprobación definitiva, que es de la Comunidad de Madrid.", "Después, el plan parcial, el reparto de los terrenos y la urbanización. El concejal de Urbanismo dejó para esa fase el alcantarillado y el tipo de vivienda protegida.")),
                prose("No hay fecha para ninguno de esos pasos. El Ayuntamiento lo llama «fase inicial»."), id="plazos"),
        section("¿Qué se quiere construir?", bars([(n, v) for n, v in homes]), f'<p class="note">Viviendas, como máximo. Fuente: {link(SRC["altos"], "documento sometido a información pública")}, BOCM, 24-7-2026.</p>',
                prose(f"Según [el Ayuntamiento]({WEB}altos-navata-pleno/), de los 363.000 m² pasarían a ser públicos 127.000: 44.000 de zonas verdes, 40.000 de un parque forestal y 30.000 para equipamientos. Habría además más de 50.000 m² de calles y una vía de 28 metros de ancho. También se prevé un centro comercial abierto de 10.000 m² ({g.at('2026-11-03', '3:50:14')}).",
                      "La cifra de viviendas ha ido cambiando: en 2009 se hablaba de más de 900, según GET; el avance del plan general de 2023 recogía 743, según Urbanismo, y ahora son 652."), id="que"),
        section("¿Qué votó cada grupo?", table(["Votación", *GROUPS.values(), "Resultado"], [["Aprobación inicial, 25-6-2026", *(mark(first[k]) for k in GROUPS), "13-6-1, aprobada"]], raw=tuple(range(1, 7)), sort=False),
                fixed("Aquí había una segunda votación, la del 24 de septiembre, y no era de Los Altos: el recurso que se rechazó ese día era contra entrar en una red de municipios gastronómicos."),
                prose(f"[Todas las votaciones del pleno](/{BASE}plenos/#todas)."), id="votos"),
        section("Argumentos a favor y en contra", two_sides("A favor", [
                    f"Hacen falta viviendas para que los jóvenes se queden, y casi la mitad son protegidas. Urbanismo ({g.at('2026-06-25', '0:41:41')}).", "Son unas 100 menos que en la propuesta del gobierno anterior, y en más terreno. Urbanismo (el mismo pleno, 0:58:09).",
                    f"Se deja una franja de 100 metros junto al Parque Regional y se cede más suelo del que pide la ley: el 45 % en vez del 40. Vox ({g.at('2026-06-25', '0:55:15')}).", f"El centro de salud está dimensionado para 50.000 personas. Urbanismo (0:58:09). Hoy tiene [{num(d['health']['asignada'][-1][1])} asignadas](/{BASE}colegios-y-salud/#carga-de-trabajo), contando Colmenarejo."],
                "Dudas y críticas", [
                    f"El estudio de tráfico no analiza la carretera de La Navata, y no se sabe si la depuradora tiene capacidad. Por Galapagar ({g.at('2026-06-25', '0:48:19')}).", f"Habrá entre 1.050 y 1.238 coches más y no hay salida directa a la A-6: Carreteras la rechazó. GET ({g.at('2026-06-25', '0:45:06 y 1:04:11')}), que aun así lo ve legal y más razonable que otras versiones.",
                    f"Nada asegura que las protegidas se hagan al mismo ritmo que las libres, ni su precio. Por Galapagar y PSOE ({g.at('2026-06-25', '1:07:16 y 1:09:01')}).", "Se ha elegido una vía rápida. Hubo 307 alegaciones en la tramitación anterior. PSOE (0:51:47), que dice no oponerse a crecer.", "Son «demasiadas viviendas» ahí, dijo también Vox, que votó a favor (0:55:15)."]),
                prose("Las cifras de coches, cesiones y alegaciones son las que dio cada grupo en el pleno. No las hemos podido comprobar en los documentos."), id="argumentos"),
        section("¿Hay vivienda joven en Galapagar? ¿Cómo se pide?", prose(f"**Hoy no hay nada que solicitar.** El Ayuntamiento habla de 294 viviendas de un «Plan de Vivienda Joven» en Los Altos y dice que tendrán prioridad los empadronados, pero también que es pronto para fijar condiciones ([reunión con vecinos del 21 de octubre]({WEB}los-altos-de-la-navata-vivienda-joven/)). El concejal de Urbanismo cree que «casi seguro» habrá alguna de alquiler, aunque ninguna en 2027 ({g.at('2026-06-25', '3:18:15')}).",
                "Si alguien te pide dinero o datos para apuntarte a una lista, desconfía y pregunta al Ayuntamiento."), id="vivienda-joven"),
        section("¿Qué más se quiere construir en Galapagar?", prose("Galapagar no tiene plan general. Sigue con normas de 1976 y de 1988-1989 y las cambia por partes. Estos son los expedientes que constan desde 2024:"),
                table(["Zona", ("Qué se quiere hacer", "w"), ("En qué punto está", "w"), ("Fecha", "n")], [[link(p["enlace"], p["ambito"]) + (f"<br><small>{esc(p['zona'])}</small>" if p["zona"] != p["ambito"] else ""), p["que_es"] + (f". Hasta {p['viviendas']} viviendas, {p['protegidas']} protegidas" if p["viviendas"] else "") + (f". {p['nota']}" if p["nota"] and p["viviendas"] != "652" else ""), p["estado"], short(p["fecha"])] for p in d["planning"]], raw=(0,), sort=False,
                      caption="Cada zona enlaza con el anuncio en el BOCM o con el vídeo del pleno."), id="otros"),
    ]
    return topic(g, "altos-de-la-navata", title="Los Altos de La Navata: 652 viviendas, plazos y votos", h1="Los Altos de La Navata: qué falta para que se construyan 652 viviendas en Galapagar", card=("652 viviendas", "en Los Altos de La Navata, Galapagar. Aprobadas solo de forma inicial: qué falta, quién votó qué y qué dudas hay."),
                 description="Los Altos de La Navata, en Galapagar: 652 viviendas, 298 protegidas, en 36 hectáreas. En qué punto está, qué votó cada grupo, qué falta y cómo será la vivienda joven.",
                 dek="El pleno dio el primer sí el 25 de junio de 2026, por 13 votos a 6. **Todavía no se puede construir ni pedir una vivienda**: faltan informes, otra votación y la aprobación definitiva de la Comunidad de Madrid.", body=body,
                 questions=[("¿Está aprobado el proyecto de Los Altos de La Navata?", "Solo de forma inicial, desde el 25 de junio de 2026. Faltan los informes, la aprobación provisional del pleno y la definitiva de la Comunidad de Madrid."), ("¿Cuándo empiezan las obras?", "No hay fecha. Antes hay que terminar el cambio de planeamiento, aprobar el plan parcial y repartir los terrenos."),
                            ("¿Cuántas viviendas serán protegidas?", "298 de 652, según el documento publicado. El Ayuntamiento habla de 294 para jóvenes."), ("¿Cómo me apunto a la vivienda joven de Galapagar?", "Aún no se puede. No hay lista, plazo ni requisitos publicados."), ("¿Dónde están Los Altos de La Navata?", "Entre La Navata y el casco urbano de Galapagar, en unas 36 hectáreas que hoy no son urbanizables.")],
                 refs=[("Anuncio de información pública", SRC["altos"], "BOCM, 24-7-2026"), ("Nota del Ayuntamiento", WEB + "altos-navata-pleno/", "25-6-2026"), ("Reunión con vecinos", WEB + "los-altos-de-la-navata-vivienda-joven/", "Ayuntamiento, octubre de 2026"), ("Pleno del 25 de junio de 2026", g.video["2026-06-25"], "vídeo; el debate va del minuto 0:41 al 1:18"), ("Pleno del 24 de septiembre de 2026", g.video["2026-09-24"], "vídeo; las alegaciones, desde el minuto 3:02:13")],
                 data=("urbanismo", "cronologias", "votaciones"), links=[("Plazos", "#plazos"), ("Qué votó cada grupo", "#votos"), ("Vivienda joven", "#vivienda-joven"), ("Otros proyectos", "#otros")], style=STYLE["linea"] + STYLE["votos"], modified=UPDATE)


# --- works --------------------------------------------------------------------------------------------------------------------

MONTHS = "ene feb mar abr may jun jul ago sep oct nov dic".split()
SEASON = {"primavera": 6, "verano": 9, "otoño": 12, "invierno": 3}


def month(text: str) -> int | None:
    """'marzo de 2027', 'primavera de 2027' (its last month) or '2026-10-07' as months since year 0."""
    if re.match(r"\d{4}-\d\d", text):
        return int(text[:4]) * 12 + int(text[5:7]) - 1
    names = {n: i for i, n in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
    m = re.match(r"(\w+) de (\d{4})", text)
    return int(m[2]) * 12 + (names[m[1]] if m[1] in names else SEASON[m[1]] - 1) if m else None


def gantt(rows: list[dict], a: int, z: int, today: float) -> str:
    """One bar per work, from its start to the month it should end; an open end when no date is published."""
    px = lambda x: 100 * (x - a) / (z - a)  # noqa: E731
    axis = "".join(f'<span style="left:{px(k):.1f}%">{MONTHS[k % 12]}{f" {k // 12}" if k == a or k // 12 != (k - 3) // 12 else ""}</span>' for k in range(a, z, 3))
    out = []
    for w in rows:
        s, e = month(w["inicio"]), month(w["fin_previsto"])
        start = max(a, s) if s is not None else a
        left, right = px(start), px(e + 1) if e is not None else 100
        tip = f"{w['obra']}: " + (f"desde {fecha(w['inicio'][:7])}" if s is not None else "sin fecha de inicio publicada") + (f", hasta {w['fin_previsto']}" if e is not None else ", sin fecha de fin publicada")
        out.append(f'<li><span class="bl">{esc(w["obra"])}</span><span class="dt" data-tip="{esc(tip)}"><i class="{"ab" if e is None else ""}" style="left:{left:.1f}%;width:{max(1.5, right - left):.1f}%"></i></span><b>{esc(w["fin_previsto"] or "sin fecha")}</b></li>')
    return legend([("Obra con fecha de fin", SERIES[0]), ("Sin fecha de fin publicada", "#b9d3f1")]) + f'<div class="gantt" style="--hoy:{px(today):.2f}%"><div class="eje" aria-hidden="true"><i></i><div>{axis}</div><i></i></div><ul class="dumb">{"".join(out)}</ul></div>'


def works(g: Data) -> Page:
    w = g.d["works"]
    going = [x for x in w if x["estado"] == "en obras"]
    going.sort(key=lambda x: (month(x["fin_previsto"]) or 10 ** 6, x["obra"]))
    n = g.works
    soon = n["aprobada"] + n["adjudicada"] + n["pendiente"]
    before_tax = lambda x: re.search(r"([\d.]+) € sin IVA", x["nota"])  # noqa: E731
    cost = lambda x: money(float(x["importe"])) if x["importe"] else f"{before_tax(x)[1]} € sin IVA" if before_tax(x) else "sin publicar"  # noqa: E731
    row = lambda x: [f'{link(x["enlace"], x["obra"])}<br><small>{esc(x["zona"])}</small>', cost(x), x["paga"], x["nota"]]  # noqa: E731
    cols = [("Obra", "o"), ("Precio", "n"), ("Quién paga", "w"), ("Qué hay que saber", "w")]
    lag = g.d["accounts"]["2025"]["gastos"]["6"]
    outside = sum(not x["paga"].startswith("Ayuntamiento") for x in w)
    body = [
        stats([("En marcha", num(n["en obras"]), "obras a finales de diciembre de 2026"), ("Por empezar", num(soon), "aprobadas, adjudicadas o en concurso"), ("Terminadas", num(n["terminada"]), "desde 2025"), ("Las paga otro, entera o en parte", f"{outside} de {len(w)}", "Comunidad, Estado, empresas o vecinos")]),
        section("¿Cuándo acaba cada obra?", figure("calendario", f"De las {n['en obras']} obras en marcha, {sum(bool(x['fin_previsto']) for x in going)} tienen fecha de fin publicada", gantt(going, 2026 * 12 + 2, 2027 * 12 + 11, 2026 * 12 + 11.97),
                       dek="Cada barra va del mes en que empezó la obra al mes en que debe acabar. La línea discontinua es hoy.", source=f"[Ayuntamiento de Galapagar]({WEB}), notas de cada obra; {got()}.", notes="Son los plazos anunciados al empezar. No hemos encontrado un seguimiento público de los retrasos. Las barras que tocan el borde izquierdo no tienen fecha de inicio publicada o empezaron antes de marzo de 2026.",
                       table_html=table([("Obra", "w"), "Empezó", "Fin previsto"], [[x["obra"], fecha(x["inicio"]) if x["inicio"] else "sin publicar", x["fin_previsto"] or "sin publicar"] for x in going], sort=False)), id="calendario"),
        section("Obras en marcha", table(cols, [row(x) for x in going], raw=(0,), sort=False, caption="Precio con IVA según el Ayuntamiento, salvo que se diga otra cosa. Cada obra enlaza con su anuncio."), id="en-marcha"),
        section("Las que están por empezar", table(cols, [row(x) for x in w if x["estado"] in ("aprobada", "adjudicada", "pendiente")], raw=(0,), sort=False), id="por-empezar"),
        section("Terminadas desde 2025", table(cols, [row(x) for x in w if x["estado"] == "terminada"], raw=(0,), sort=False), id="terminadas"),
        section("La que se canceló", prose(f"**El centro de servicios sociales.** Se adjudicó en enero de 2025 y se paró en noviembre con un 4 % hecho. En mayo de 2026 el Ayuntamiento y la empresa acordaron no seguir. [La cronología completa](/{BASE}contratos/#servicios-sociales)."), id="cancelada"),
        section("¿Se hace todo lo que se anuncia?", prose(f"**No al ritmo previsto.** En 2025 el Ayuntamiento presupuestó {num1(lag[0] / 1e6)} millones para inversiones e hizo {num1(lag[1] / 1e6)}, el {pct(100 * lag[1] / lag[0], 0)}. En 2024 fue el {pct(100 * g.d['accounts']['2024']['gastos']['6'][1] / g.d['accounts']['2024']['gastos']['6'][0], 0)}. [Cuánto se invierte cada año](/{BASE}presupuesto/#ejecucion).",
                      "Aquí solo están las obras de más de unos 200.000 € o que afectan a una zona entera. ¿Falta alguna? " + f"[Avísanos]({kit.REPO}/issues)."), id="ritmo"),
    ]
    css = (".o{min-width:11rem}.gantt{margin:14px 0;position:relative}.gantt .dumb{gap:0}.gantt .dumb li{padding:6px 0;margin:0!important;grid-template-columns:minmax(110px,min(34%,290px)) 1fr 132px}.gantt .bl{font-weight:600}.gantt .dt{height:22px;border:0;background:linear-gradient(var(--grid),var(--grid)) 0 50%/100% 1px no-repeat}"
           ".gantt .dt i{top:5px;height:12px;border-radius:4px;margin:0;background:var(--s1);box-shadow:none}.gantt .dt .ab{background:linear-gradient(90deg,#b9d3f1 70%,#b9d3f100);border-radius:4px 0 0 4px}.gantt .dt::before{content:\"\";position:absolute;left:var(--hoy);top:-6px;bottom:-6px;border-left:1.5px dashed var(--ink2)}.gantt .dumb b{font-weight:500;font-size:.86rem;text-align:left}"
           ".gantt .eje{display:grid;grid-template-columns:minmax(110px,min(34%,290px)) 1fr 132px;gap:10px;font-size:.76rem;color:var(--mute)}.gantt .eje div{position:relative;height:1.2rem}.gantt .eje span{position:absolute;white-space:nowrap}"
           "@media(max-width:560px){.gantt .dumb li{grid-template-columns:1fr auto}.gantt .bl{grid-column:1/-1}.gantt .eje{grid-template-columns:1fr 104px}.gantt .eje i{display:none}.gantt .eje span:nth-child(2n){display:none}.gantt .dumb b{width:104px}}")
    return topic(g, "obras", title="Obras en Galapagar: cuáles hay, cuánto cuestan y cuándo acaban", h1=f"Galapagar tiene {n['en obras']} obras en marcha: cuánto cuestan, quién las paga y cuándo acaban", card=(f"{n['en obras']} obras", "en marcha en Galapagar, del puente de La Navata a El Toril: precio, quién paga y cuándo acaban."),
                 description=f"El puente de La Navata, El Toril, Parquelagos, la estación y {len(w) - 4} obras más en Galapagar: precio, quién las paga, en qué punto están y cuándo deben acabar.",
                 dek=f"El **puente de La Navata** sigue con un solo carril hasta la primavera de 2027. **El Toril** y la **estación de La Navata** deberían acabar en enero, y las pistas de **Parquelagos**, en octubre.", body=body,
                 questions=[("¿Cuándo termina la obra del puente de La Navata?", "En la primavera de 2027, según el Ayuntamiento. Empezó el 7 de septiembre de 2026 y mientras tanto hay un solo carril con semáforos."), ("¿Qué se construye en El Toril?", "Un parque con un museo taurino al aire libre. Se adjudicó por 957.826 € sin IVA y debe acabar en enero de 2027."),
                            ("¿Cuándo estarán las pistas de Parquelagos?", "En octubre de 2027. La obra empezó el 3 de noviembre de 2026 y cuesta 1,6 millones."), ("¿Se va a arreglar la calle Soberanía?", f"El presupuesto de 2027 reserva 150.000 € para esa calle, según el concejal de Hacienda ({g.at('2026-12-17', '0:26:46')}). No hemos encontrado el proyecto."), ("¿Quién hace las obras de la estación de La Navata?", "Adif, que es del Estado: 550.000 € en accesos, luz y andenes, hasta enero de 2027.")],
                 refs=[("Notas de cada obra", WEB, "Ayuntamiento de Galapagar; el enlace está en cada fila"), ("Plataforma de Contratación", SRC["placsp"], "precios de adjudicación"), ("Liquidación de presupuestos", SRC["conprel"], "Ministerio de Hacienda, 2024 y 2025")], data=("obras", "contratos"),
                 links=[("Cuándo acaban", "#calendario"), ("En marcha", "#en-marcha"), ("Por empezar", "#por-empezar"), ("Terminadas", "#terminadas")], style=css, modified=UPDATE)


# --- housing ---------------------------------------------------------------------------------------------------------------------

def housing(g: Data) -> Page:
    s = g.d["series"]
    price = [(int(q[:4]) + (int(q[-1]) - 1) / 4, v) for q, v in s["precio_m2"]]
    last, year_ago = s["precio_m2"][-1][1], s["precio_m2"][-5][1]
    by_year = defaultdict(list)
    for q, v in s["precio_m2"]:
        by_year[int(q[:4])].append(v)
    mean = {y: st.mean(v) for y, v in by_year.items()}
    income = g.town["renta_hogar"]
    sold = defaultdict(int)
    quarters = Counter()
    for q, v in s["compraventas_total"]:
        sold[int(q[:4])] += v
        quarters[int(q[:4])] += 1
    full = [(str(y), v) for y, v in sorted(sold.items()) if quarters[y] == 4]
    part = max(sold)
    rent, rent_m2 = s["alquiler_mes"][-1][1], s["alquiler_m2"][-1][1]
    areas = sorted(g.d["areas"], key=lambda a: a["renta_hogar"])
    flat = 90 * last
    years = {y: 90 * mean[y] / income[y] for y in income if y in mean}
    order = ["Hasta 1900", "Entre 1901 y 1920", "Entre 1921 y 1940", "Entre 1941 y 1950", "Entre 1951 y 1960", "Entre 1961 y 1970", "Entre 1971 y 1980", "Entre 1981 y 1990", "Entre 1991 y 2000", "Entre 2001 y 2005", "Entre 2006 y 2010", "Entre 2011 y 2015", "Entre 2016 y 2020", "Entre 2021 y 2025"]
    k = {a: v for a, v in g.d["stock"]}
    built = [("Antes de 1961", sum(k[x] for x in order[:5])), ("1961 a 1970", k[order[5]]), ("1971 a 1980", k[order[6]]), ("1981 a 1990", k[order[7]]), ("1991 a 2000", k[order[8]]), ("2001 a 2010", k[order[9]] + k[order[10]]), ("2011 a 2020", k[order[11]] + k[order[12]]), ("2021 a 2023", k[order[13]])]
    burden = lambda a: 100 * 12 * rent / a["renta_hogar"]  # noqa: E731
    ipv = dict(map(tuple, s["ipv"]))
    body = [
        stats([("Valor de tasación", f"{num(last)} €/m²", f"un {pct(100 * (last / year_ago - 1), 0)} más que un año antes; segundo trimestre de 2026"), ("Un piso de 90 m²", eur(round(flat, -3)), f"{num1(flat / income[2024])} años de ingresos netos de un hogar medio"), ("Alquiler medio", f"{num(rent)} € al mes", f"{num1(rent_m2)} €/m², contratos en vigor en 2024"), ("Ventas en 2025", num(sold[2025]), f"viviendas; en 2004 fueron {num(sold[2004])}")]),
        section("¿Cuánto cuesta una casa en Galapagar?", prose(f"**{num(last)} € por metro**, según las tasaciones de viviendas de más de cinco años. Es el valor más alto desde que hay datos: en 2013 eran {num(mean[2013])}; en 2015, el año más barato, {num(mean[2015])}, y en 2019, {num(mean[2019])}. El índice de precios de segunda mano de la Comunidad sube menos: un {pct(100 * (ipv['2026-T3'] / ipv['2025-T3'] - 1))} en un año, y en el tercer trimestre bajó un poco."),
                figure("precio", f"El metro cuadrado se tasa a {num(last)} €; en 2013 eran {num(mean[2013])} y en 2019, {num(mean[2019])}", lines([{"name": "Galapagar", "color": SERIES[0], "points": price}], lambda v: f"{num(v)} €", xticks=list(range(2013, 2027)), label_ends=False), dek="Valor medio de tasación por trimestre, en euros de cada momento.",
                       source=f"{cm('valor_tasado_vivienda_municipio_antiguedad')}; {got()}.", notes="Son tasaciones, casi siempre para hipotecas: no es lo que se pide en los anuncios ni lo que se escritura. La serie de Galapagar empieza en 2013.", table_html=table(["Trimestre", ("€ por m²", "n")], [[q.replace("-T", ", trimestre "), (num(v), v)] for q, v in s["precio_m2"]])), id="precio"),
        section("¿Se puede pagar con lo que se gana aquí?", prose(f"**Cada vez cuesta más.** Un piso de 90 m² equivalía a {num1(years[2015])} años de ingresos netos de un hogar medio en 2015, cuando los precios tocaron fondo; a {num1(years[2019])} en 2019, y a {num1(years[2024])} en 2024. Con los precios de 2026 y la renta de 2024, la última publicada, son {num1(flat / income[2024])}: algo menos si la renta ha subido.",
                      "Pero el hogar medio no existe. Esto es lo que supone la misma vivienda y el mismo alquiler según dónde se viva:"),
                table(["Zona", ("Años para comprar", "n"), ("Alquiler", "n"), ("Ingresos al año", "n")], [[a["nombre"], (num1(flat / a["renta_hogar"]), flat / a["renta_hogar"]), (pct(burden(a), 0), burden(a)), (eur(a["renta_hogar"]), a["renta_hogar"])] for a in areas] + [["Todo el municipio", (num1(flat / income[2024]), flat / income[2024]), (pct(1200 * rent / income[2024], 0), 1200 * rent / income[2024]), (eur(income[2024]), income[2024])]], sort=False,
                      caption=f"Años de ingresos netos del hogar que cuestan 90 m², parte de los ingresos que se iría en el alquiler medio e ingresos netos por hogar en 2024. Con el mismo precio ({num(last)} €/m²) y el mismo alquiler ({num(rent)} €) en todas las zonas, porque no se publican por barrio."),
                prose(f"[Renta, edad y voto en cada zona](/{BASE}barrios/)."), id="esfuerzo"),
        section("¿Cuánto cuesta alquilar?", prose(f"**{num(rent)} € al mes de media en 2024**, por {num1(rent_m2)} € el metro. En 2023 eran {num(s['alquiler_mes'][0][1])}. Sale de las declaraciones de la renta de los propietarios, así que mezcla contratos nuevos con otros firmados hace años. No es lo que se pide hoy en los anuncios: de eso no hay dato oficial.",
                      f"Hacienda cuenta {num(g.d['homes']['Viviendas habituales arrendadas'])} viviendas alquiladas como casa habitual. Vivienda pública hay poca: {num(g.d['social_homes'])} de la Comunidad de Madrid, según su agencia de vivienda social."), id="alquiler"),
        section("¿Cuántas casas se venden?", figure("ventas", f"En 2025 se vendieron {num(sold[2025])} viviendas, lejos de las {num(sold[2004])} de 2004", columns(full, num, every=3), dek="Compraventas de vivienda libre cada año.", source=f"{cm('transacciones_inmobiliarias_municipio')}; {got()}.", notes=f"En {part} van {num(sold[part])} hasta septiembre.",
                table_html=table(["Año", ("Viviendas vendidas", "n")], [[y, v] for y, v in full])), id="ventas"),
        section("¿De cuándo son las casas de Galapagar?", prose(f"**Una de cada tres es de los años noventa.** Desde 2011 se han hecho {num(sum(v for _, v in built[-2:]))}, menos que en cualquier década desde los setenta. Las dos promociones en trámite, [Los Altos de La Navata y la U-1](/{BASE}altos-de-la-navata/), sumarían hasta {num(652 + 86)}: un {pct(100 * (652 + 86) / k['Total'], 0)} de las {num(k['Total'])} que había en {g.d['stock_year']}."),
                bars([(n, v) for n, v in built]), f'<p class="note">Viviendas por año de construcción. Fuente: {link(CM + "censo_anual_vivienda_por_antiguedad", "censo anual de vivienda de 2023")}, Comunidad de Madrid, {got()}.</p>', id="antiguedad"),
    ]
    return topic(g, "vivienda", title="Precio de la vivienda en Galapagar en 2026: compra y alquiler", h1=f"La vivienda en Galapagar se tasa a {num(last)} €/m², un {pct(100 * (last / year_ago - 1), 0)} más que hace un año", card=(f"{num(last)} €/m²", f"es el valor de una vivienda en Galapagar, un {pct(100 * (last / year_ago - 1), 0)} más que hace un año. Un piso de 90 m² son casi cinco años de ingresos de un hogar medio."),
                 description=f"Precio del metro cuadrado, alquiler medio y ventas de vivienda en Galapagar, y cuántos años de ingresos cuesta un piso según la zona. Datos oficiales de 2013 a 2026.",
                 dek=f"Un piso de 90 m² se tasa en unos **{num(round(flat, -3))} €**: {num1(flat / income[2024])} años de ingresos netos de un hogar medio, y en 2019 eran {num1(years[2019])}. Para un hogar del centro son más de siete.", body=body,
                 questions=[("¿Cuánto cuesta el metro cuadrado en Galapagar?", f"{num(last)} € de media en el segundo trimestre de 2026, según las tasaciones de viviendas de más de cinco años."), ("¿Cuánto cuesta alquilar en Galapagar?", f"La media de los contratos en vigor en 2024 era de {num(rent)} € al mes. Mezcla alquileres nuevos y antiguos; de los anuncios no hay dato oficial."),
                            ("¿Hay vivienda protegida en Galapagar?", f"La Comunidad de Madrid tiene {num(g.d['social_homes'])} viviendas. Se tramitan 331 protegidas en dos promociones, pero ninguna está aprobada del todo ni se puede pedir."), ("¿Está subiendo el precio?", f"Sí: un {pct(100 * (last / year_ago - 1), 0)} en un año según las tasaciones y un {pct(100 * (ipv['2026-T3'] / ipv['2025-T3'] - 1), 0)} según el índice de precios de la Comunidad.")],
                 refs=[("Valor tasado de la vivienda", CM + "valor_tasado_vivienda_municipio_antiguedad", "Comunidad de Madrid, por trimestre"), ("Compraventas de vivienda", CM + "transacciones_inmobiliarias_municipio", "Comunidad de Madrid"), ("Alquiler de la vivienda habitual", CM + "alquiler_medio_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000", "Comunidad de Madrid, 2023 y 2024"), ("Atlas de distribución de renta", SRC["adrh"], "INE, 2015 a 2024")],
                 data=("indicadores", "zonas"), links=[("Precio de compra", "#precio"), ("Lo que cuesta según la zona", "#esfuerzo"), ("Alquiler", "#alquiler"), ("Ventas", "#ventas")])


# --- areas --------------------------------------------------------------------------------------------------------------------------

RAMP = ((38_000, "#cce3fd"), (45_000, "#9dc8f7"), (58_000, "#6aabf1"), (66_000, "#257de0"), (75_000, "#1757ac"), (10 ** 9, "#0e3d7e"))
CPI = 1.235        # INE, series IPC290751: mean of 2024 over mean of 2015


def areas(g: Data) -> Page:
    d = g.d
    rank = sorted(d["areas"], key=lambda a: -a["renta_hogar"])
    rich, poor = rank[0], rank[-1]
    fill = lambda v: next(c for top, c in RAMP if v < top)  # noqa: E731
    box = d["box"]
    shapes, tags = [], []
    for i, a in enumerate(rank, 1):
        c = fill(a["renta_hogar"])
        shapes.append(f'<path d="{a["path"]}" fill="{c}" data-tip="{esc(a["nombre"])}: {esc(eur(a["renta_hogar"]))} por hogar"/>')
        ink = kit.ink_on(c)
        if a["km2"] > 0.6:
            tags.append(f'<text x="{a["cx"]:.0f}" y="{a["cy"] + 12:.0f}" fill="{ink}" stroke="{c}">{i}</text>')
    plan = f'<div class="plano chart"><svg viewBox="0 0 {box["w"]} {box["h"]}" role="img" aria-label="Mapa de Galapagar en 13 zonas según la renta de los hogares">{"".join(shapes)}{"".join(tags)}</svg></div>'
    listing = bars([(f"{i}. {a['nombre']}", a["renta_hogar"], None, fill(a["renta_hogar"]), a["detalle"]) for i, a in enumerate(rank, 1)], eur)
    small = [str(i) for i, a in enumerate(rank, 1) if a["km2"] <= 0.6]
    votes = d["elections"]["zonas_2023"]
    names = ["PP", "PSOE", "Vox", "Más Madrid", "Podemos-IU"]
    cells = {(a["nombre"], p): (100 * votes[a["id"]][p] / votes[a["id"]]["votos"], f"{a['nombre']}, {p}: {num(votes[a['id']][p])} votos de {num(votes[a['id']]['votos'])}") for a in rank for p in names}
    turnout = {a["id"]: 100 * votes[a["id"]]["votos"] / votes[a["id"]]["censo"] for a in rank}
    for a in rank:
        cells[(a["nombre"], "Participación")] = (turnout[a["id"]], f"{a['nombre']}: votó el {pct(turnout[a['id']])} del censo")
    inc, gini = g.town["renta_hogar"], g.town["gini"]
    ratio = rich["renta_hogar"] / poor["renta_hogar"]
    old = {a["id"]: a["antes"] for a in d["areas"]}
    foreign = max(d["areas"], key=lambda a: 100 - a["espanoles"])
    aged = max(d["areas"], key=lambda a: a["mayores"])
    young = max(d["areas"], key=lambda a: a["menores"])
    top_pp = max(rank, key=lambda a: cells[(a["nombre"], "PP")][0])
    low = min(rank, key=lambda a: turnout[a["id"]])
    high = max(rank, key=lambda a: turnout[a["id"]])
    body = [
        stats([("Más renta", rich["nombre"], f"{eur(rich['renta_hogar'])} netos por hogar en 2024"), ("Menos renta", "Centro, Alfonso X", f"{eur(poor['renta_hogar'])} por hogar"), ("Todo Galapagar", eur(inc[2024]), "por hogar; en 2015 eran " + eur(inc[2015])), ("Desigualdad", f"{num1(gini[2024])} puntos", f"índice de Gini; en 2015, {num1(gini[2015])}. Cuanto más bajo, más igualdad")]),
        section("Mapa de la renta de Galapagar por zonas", figure("mapa", f"Un hogar de {rich['nombre']} ingresa {num1(ratio)} veces lo que uno del centro de Galapagar", f'<div class="duo">{plan}<div>{listing}</div></div>',
                dek="Renta neta media por hogar en 2024, después de impuestos y con pensiones y ayudas. Más oscuro, más renta.", source=f"[INE, Atlas de distribución de renta de los hogares]({SRC['adrh']}); {got()}.",
                notes=f"Son las 13 secciones censales del municipio. El INE no les pone nombre: los nombres son nuestros, por las calles y urbanizaciones que incluyen, y no son barrios oficiales. Las zonas {join(small)} son las del casco y no llevan número en el mapa porque son muy pequeñas.",
                table_html=table([("Zona", "w"), ("Renta por hogar", "n"), ("Renta por persona", "n"), ("Habitantes", "n"), ("Edad media", "n"), ("Menores de 18", "n"), ("65 o más", "n"), ("Nacionalidad española", "n"), ("Viven solos", "n")],
                                 [[a["nombre"], (eur(a["renta_hogar"]), a["renta_hogar"]), (eur(a["renta_persona"]), a["renta_persona"]), (num(a["habitantes"]), a["habitantes"]), (num1(a["edad"]), a["edad"]), (pct(a["menores"]), a["menores"]), (pct(a["mayores"]), a["mayores"]), (pct(a["espanoles"]), a["espanoles"]), (pct(a["solos"]), a["solos"])] for a in rank]))
                , prose("**Es una media de cada zona, no de cada calle.** Dentro de Parquelagos o del centro hay hogares muy distintos, y parte de la diferencia es que en Parquelagos los hogares son más grandes: 3,2 personas frente a 2,8. Por persona, la distancia es de " + num1(rich["renta_persona"] / poor["renta_persona"]) + " veces."), id="mapa-de-renta"),
        section("¿Se separan los barrios?", prose(f"**Depende de cómo se mida.** Entre la zona con más renta y la que menos, la distancia pasó de {num1(old[rich['id']] / old[poor['id']])} veces en 2015 a {num1(ratio)} en 2024. Pero si se mira a todos los hogares, la desigualdad bajó: el índice de Gini pasó de {num1(gini[2015])} a {num1(gini[2024])}.",
                f"La renta media por hogar subió un {pct(100 * (inc[2024] / inc[2015] - 1), 0)} en esos nueve años, y los precios, un {pct(100 * (CPI - 1), 0)}."),
                figure("cambio", "Todas las zonas de Galapagar ingresan más que en 2015", dumbbell([(a["nombre"], a["antes"], a["renta_hogar"]) for a in rank], "2015", "2024", eur), dek="Renta neta media por hogar, en euros de cada año.", source=f"[INE, Atlas de distribución de renta de los hogares]({SRC['adrh']}); {got()}.",
                       table_html=table([("Zona", "w"), ("2015", "n"), ("2024", "n"), ("Subida", "n")], [[a["nombre"], (eur(a["antes"]), a["antes"]), (eur(a["renta_hogar"]), a["renta_hogar"]), (pct(100 * (a["renta_hogar"] / a["antes"] - 1), 0), a["renta_hogar"] / a["antes"])] for a in rank])), id="cambio-de-renta"),
        section("¿Quién vive en cada zona?", bullets([
            f"**Más mayores:** {aged['nombre']}. El {pct(aged['mayores'], 0)} tiene 65 años o más.", f"**Más menores:** {young['nombre']}. El {pct(young['menores'], 0)} no ha cumplido 18.",
            f"**Más extranjeros:** {foreign['nombre'].replace('Centro: ', 'el centro, ')}. El {pct(100 - foreign['espanoles'], 0)} no tiene la nacionalidad española; en todo el municipio, el {pct(100 - g.town['espanoles'][2024], 0)}."]), id="vecinos"),
        section("¿Qué vota cada zona?", prose(f"**El PP ganó en todas en las autonómicas de mayo de 2023**, con el máximo en {top_pp['nombre']} ({pct(cells[(top_pp['nombre'], 'PP')][0], 0)}). La participación también cambia mucho: del {pct(turnout[low['id']], 0)} en {low['nombre'].replace('Centro: ', 'el centro, ')} al {pct(turnout[high['id']], 0)} en {high['nombre']}."),
                figure("voto", f"El PP ganó en las 13 zonas en 2023; votó del {pct(turnout[low['id']], 0)} al {pct(turnout[high['id']], 0)} del censo", heat([a["nombre"] for a in rank], [*names, "Participación"], cells, corner="De más a menos renta"), dek="Parte de los votos emitidos en las elecciones a la Asamblea de Madrid del 28 de mayo de 2023.",
                       source=f"{cm('23a6a982-110a-4f87-859f-4c036e493aac', 'Comunidad de Madrid')}, resultados por sección; {got()}.", notes="Usamos las autonómicas porque son las que se publican por sección censal. Las municipales fueron el mismo día. Que renta y voto vayan juntos en un mapa no explica por qué vota así cada persona.",
                       table_html=table([("Zona", "w"), *((p, "n") for p in names), ("Votos", "n"), ("Censo", "n")], [[a["nombre"], *(num(votes[a["id"]][p]) for p in names), num(votes[a["id"]]["votos"]), num(votes[a["id"]]["censo"])] for a in rank])),
                prose(f"[Resultados de todas las elecciones desde 1986](/{BASE}elecciones/)."), id="voto-por-zona"),
    ]
    return topic(g, "barrios", title="Barrios y urbanizaciones de Galapagar: renta, edad y voto", h1=f"Un hogar de {rich['nombre']} ingresa {num1(ratio)} veces lo que uno del centro de Galapagar", card=(f"{num1(ratio)} veces", f"ingresa un hogar de {rich['nombre']} lo que uno del centro de Galapagar. Mapa de las 13 zonas."),
                 description=f"Mapa de Galapagar por zonas: renta de los hogares en {rich['nombre']}, La Navata, El Guijo, Los Ranchos o el centro, quién vive en cada una y qué vota.",
                 dek=f"Son **{eur(rich['renta_hogar'])} al año frente a {eur(poor['renta_hogar'])}**. La distancia entre esos dos extremos ha crecido un poco desde 2015, aunque la desigualdad en el conjunto del municipio ha bajado.", body=body,
                 questions=[("¿Cuál es la zona con más renta de Galapagar?", f"{rich['nombre']}, con {eur(rich['renta_hogar'])} netos por hogar en 2024. Le siguen {rank[1]['nombre']} y {rank[2]['nombre'].replace('La Navata: ', 'La Navata, ')}."), ("¿Y la que menos?", f"La parte del centro que rodea la calle de Alfonso X, con {eur(poor['renta_hogar'])} por hogar."),
                            ("¿Cuál es la renta media en Galapagar?", f"{eur(inc[2024])} netos por hogar y {eur(g.town['renta_persona'][2024])} por persona en 2024."), ("¿Son estos los barrios oficiales?", "No. Son las 13 secciones censales, que es el detalle más fino que publica el INE. Los nombres los hemos puesto nosotros.")],
                 refs=[("Atlas de distribución de renta de los hogares", SRC["adrh"], "INE, 2015 a 2024"), ("Resultados por sección censal", CM + "23a6a982-110a-4f87-859f-4c036e493aac", "Comunidad de Madrid, 28-5-2023"), ("Límites de las secciones censales", "https://www.ine.es/ss/Satellite?L=es_ES&c=Page&cid=1259952026632&p=1259952026632&pagename=ProductosYServicios%2FPYSLayout", "INE"), ("Índice de precios de consumo", "https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736176802&idp=1254735976607", "INE, medias anuales")],
                 data=("zonas", "indicadores"), links=[("Mapa", "#mapa-de-renta"), ("Cómo ha cambiado", "#cambio-de-renta"), ("Qué vota cada zona", "#voto-por-zona")], style=STYLE["mapa"])


# --- schools, health centre and library -----------------------------------------------------------------------------------------------

HEALTH_PAGE = "https://www.comunidad.madrid/centros/centro-salud-galapagar"
RESULTS = "https://observatorioresultados.sanidadmadrid.org/AtencionPrimariaLista.aspx"
SURVEY = "https://gestiona3.madrid.org/bvirtual/BVCM051814.pdf"
ASKED = re.compile(r"(?i)coleg|escol|escuel|educativ|centro de salud|urgencias|hospital")


DOWN = {"28056916", "28047320"}                                                # their websites did not answer on 30 December 2026: named without a link


def services(g: Data) -> Page:
    d, s, h = g.d, g.d["series"], g.d["health"]
    rank, series = h["puesto"], h["series"]
    ease, whole = {y: a for y, a, _ in series["cita"]}, {y: b for y, _, b in series["cita"]}
    pupils, public, size = (dict(map(tuple, s[k])) for k in ("alumnos", "alumnos_publica", "alumnos_clase"))
    year = max(pupils)
    c, visits, loans, culture = (g.cmp[k] for k in ("clase", "visitas", "prestamos", "cultura"))
    lent = dict(map(tuple, s["biblioteca_prestamos"]))
    came = dict(map(tuple, s["biblioteca_visitas"]))
    first, assigned = h["asignada"][0], h["asignada"][-1]
    asked = [m for m in d["motions"] if ASKED.search(m["asunto"])]
    kinds = Counter((x["tipo"], x["titularidad"]) for x in d["schools"])
    points = lambda col: [(y, next((r[col] for r in series["cita"] if r[0] == y), None)) for y in range(2014, h["year"] + 1)]  # noqa: E731
    place = lambda k: f"{rank[k]['puesto']}.º de {rank[k]['de']}"  # noqa: E731
    load = [("Medicina de familia", "medicina"), ("Enfermería", "enfermeria"), ("Pediatría", "pediatria")]
    works = next(w for w in d["works"] if w["obra"] == "Centro de Salud")
    body = [
        stats([("Un centro de salud para", num(assigned[1]), f"personas, con Colmenarejo; el {rank['asignada']['puesto']}.º con más población de {rank['asignada']['de']}"), ("Ve fácil conseguir cita", pct(rank["cita"]["valor"], 0), f"de los pacientes, en 2025; el {pct(rank['cita']['region'], 0)} en la Comunidad"),
               ("Alumnos", num(pupils[year]), f"en el curso {year - 1}-{year % 100}; el {pct(100 * public[year] / pupils[year], 0)}, en centros públicos"), ("Alumnos por clase", num1(c["valor"]), f"en 1994 eran {num1(size[1994])}")]),
        section("Centro de salud de Galapagar: teléfono, urgencias y especialistas", table(["Qué", ("Dato", "w")], [
            ["Dirección", "Avenida de las Víctimas del Terrorismo, 3"], ["Teléfono", "91 858 19 82 y 91 858 62 28"], ["Pedir cita", link("https://www.comunidad.madrid/salud/cita-sanitaria", "Cita sanitaria de la Comunidad de Madrid")],
            ["Urgencias", "De lunes a viernes, de 21:00 a 8:00. Sábados, domingos y festivos, las 24 horas."], ["Especialistas", "Cirugía general, dermatología, ginecología y reumatología, con profesionales del Hospital de El Escorial"], ["A quién atiende", "A Galapagar y a Colmenarejo, que tiene un consultorio"],
        ], raw=(1,), sort=False, caption=f"Fuente: [Comunidad de Madrid]({HEALTH_PAGE}), {got()}."),
                prose(f"El edificio está en obras: {works['nota'][:1].lower() + works['nota'][1:].split('. ')[0]}. Lo paga la Comunidad de Madrid, que es quien lleva la sanidad: {eur(float(works['importe']))}. El pleno había pedido la reparación en abril de 2025, a propuesta del PSOE. [Todas las obras](/{BASE}obras/)."), id="centro-de-salud"),
        section("¿Cuesta conseguir cita con el médico?", prose(f"**Menos que en 2021 y 2022, y más que en 2019.** El {pct(ease[2025], 0)} de los pacientes está satisfecho con la facilidad para conseguir cita. En 2019 era el {pct(ease[2019], 0)} y en 2022, la mitad. En toda la Comunidad es el {pct(whole[2025], 0)}."),
                figure("cita", f"El {pct(ease[2025], 0)} de los pacientes ve fácil conseguir cita en Galapagar; en 2021 y 2022 era la mitad", lines([{"name": "Galapagar", "color": HOT, "points": points(1)}, {"name": "Comunidad", "color": MUTED, "points": points(2)}], lambda v: pct(v, 0), ymax=100, xticks=[2014, 2016, 2018, 2020, 2022, 2024]),
                       dek="Pacientes satisfechos o muy satisfechos con la facilidad para conseguir cita con el médico de familia o pediatra. De 2020 no hay encuesta.", source=f"[Observatorio de resultados del Servicio Madrileño de Salud]({RESULTS}); {got()}.",
                       notes=f"Es una [encuesta telefónica]({SURVEY}) a 101 pacientes de cada centro que fueron a consulta en una semana de septiembre: no pregunta a quien se quedó sin cita. Con tan pocas personas, 8 o 9 puntos arriba o abajo pueden ser casualidad, y eso es más o menos lo que separa a Galapagar de la media.",
                       table_html=table(["Año", ("Galapagar", "n"), ("Comunidad de Madrid", "n")], [[str(y), (pct(a), a), (pct(b), b)] for y, a, b in series["cita"]])), id="cita"),
        section("¿Está más cargado que otros centros de salud?", prose(f"**En enfermería, sí: es el {rank['enfermeria']['puesto']}.º de {rank['enfermeria']['de']}.** Cada profesional atiende a {num1(rank['enfermeria']['valor'])} personas al día. En medicina de familia está en la media y en pediatría, por debajo. La gente asignada ha crecido un {pct(100 * (assigned[1] / first[1] - 1), 0)} desde {first[0]}."),
                figure("carga", f"Cada profesional de enfermería atiende a {num(rank['enfermeria']['valor'])} personas al día en Galapagar y a {num(rank['enfermeria']['region'])} en la Comunidad", dumbbell([(n, rank[k]["region"], rank[k]["valor"]) for n, k in load], "Comunidad de Madrid", "Galapagar", num1, cb=HOT),
                       dek="Personas atendidas al día por profesional, 2025. Cuenta los días que de verdad se trabajaron.", source=f"[Observatorio de resultados del Servicio Madrileño de Salud]({RESULTS}); {got()}.",
                       table_html=table([("Medida, 2025", "w"), ("Galapagar", "n"), ("Comunidad de Madrid", "n"), ("Puesto, de más a menos", "n")], [[f"Personas al día, {n.lower()}", (num1(rank[k]["valor"]), rank[k]["valor"]), (num1(rank[k]["region"]), rank[k]["region"]), place(k)] for n, k in load]
                                        + [["Satisfacción global con la atención", pct(rank["satisfaccion"]["valor"]), pct(rank["satisfaccion"]["region"]), place("satisfaccion")], ["Reclamaciones por 10.000 consultas", num1(rank["reclamaciones"]["valor"]), num1(rank["reclamaciones"]["region"]), place("reclamaciones")]], sort=False)),
                prose(f"En la nota global de los pacientes está algo por debajo de la media: el {pct(rank['satisfaccion']['valor'], 0)} está satisfecho, frente al {pct(rank['satisfaccion']['region'], 0)}. No hemos encontrado publicado cuántos profesionales faltan ni cuántos días se espera."), id="carga-de-trabajo"),
        section("Colegios e institutos de Galapagar", prose(f"**{kinds[('Colegio de infantil y primaria', 'público')]} colegios y {kinds[('Instituto', 'público')]} institutos públicos, un colegio concertado y tres privados**, además de cinco escuelas infantiles, dos de ellas públicas. La lista es la del registro de la Comunidad de Madrid."),
                table(["Centro", ("Qué es", "w"), "De quién es", ("Dirección", "w")], [[link(x["web"], x["nombre"]) if x["web"] and x["codigo"] not in DOWN else esc(x["nombre"]), x["tipo"], cap(x["titularidad"]), f"{cap(x['direccion'])}, {x['codigo_postal']}"] for x in d["schools"]], raw=(0,), sort=False, caption=f"Fuente: {cm('centros_educativos', 'Comunidad de Madrid')}, {got()}. Los concertados son privados con dinero público.")
                , id="colegios"),
        section("¿Cuántos alumnos hay por clase?", prose(f"**{num1(c['valor'])} de media, menos que en los otros 12 municipios madrileños de su tamaño.** En total son {num(pupils[year])} alumnos, {num(max(pupils.values()) - pupils[year])} menos que en el máximo, el curso {max(pupils, key=pupils.get) - 1}-{max(pupils, key=pupils.get) % 100}."),
                figure("alumnos-por-clase", f"Galapagar tiene {num1(c['valor'])} alumnos por clase; el municipio del medio, {num1(c['mediana'])}", bars([(g.towns[i]["municipio"], v, None, HOT if i == INE else REST) for i, v in sorted(c["valores"].items(), key=lambda x: -x[1])], num1, ref=("la mediana", c["mediana"])),
                       dek="Alumnos por clase en centros públicos y privados, de infantil a bachillerato y formación profesional. Curso 2024-25.", source=f"{cm('501127', 'Comunidad de Madrid, Consejería de Educación')}; {got()}.", notes="Es una media de todos los centros: una clase concreta puede tener muchos más. Tener menos alumnos por clase no dice si se aprende más, y los resultados de cada centro no están en esta estadística.",
                       table_html=table(["Municipio", ("Alumnos por clase", "n")], [[g.towns[i]["municipio"], (num1(v), v)] for i, v in sorted(c["valores"].items(), key=lambda x: -x[1])])),
                stacked([(x["ensenanza"], [x["publica"], x["privada_o_concertada"]]) for x in d["pupils"]], ["Pública", "Privada o concertada"], [SERIES[0], MUTED], num, total=True), f'<p class="note">Alumnos por enseñanza, curso {d["pupils"][0]["curso"]}. Fuente: {link(CM + "alumnos_no_universitarios_general_por_tipo_y_ensenanza", "Comunidad de Madrid")}.</p>', id="alumnos"),
        section("Becas escolares del Ayuntamiento", prose(f"**De 120 a 150 € por alumno.** Son 120 € en general, 130 para familias numerosas y 150 en casos de vulnerabilidad, familias numerosas especiales o aulas para alumnado con autismo. Vale para centros públicos, concertados y privados, si el alumno está empadronado antes de empezar el curso.",
                f"En 2026 se pidieron [desde el 11 de marzo]({WEB}becas-escolares-2/) y llegaron a [1.775 alumnos]({WEB}ayudas-listado-definitivo/), con 220.000 €. La convocatoria de 2027 no está publicada."), id="becas"),
        section("La biblioteca", prose(f"**Se usa como la de un municipio medio, aunque Galapagar es el que menos gasta en cultura de su grupo.** En 2025 tuvo {num(came[2025])} visitas y {num(lent[2025])} préstamos: {num1(visits['valor'])} y {num1(loans['valor'])} por habitante, y la mediana es {num1(visits['mediana'])} y {num1(loans['mediana'])}. En gasto en cultura, {eur(culture['valor'])} por habitante frente a {eur(culture['mediana'])}.",
                f"Se llama Ricardo León. Presta libros 30 días, juegos de mesa 15, y revistas y películas 7. [Reservar sitio, renovar y ver actividades]({WEB}areas-municipales/biblioteca/)."),
                columns([(str(y), came.get(y)) for y in sorted(came)], num, every=2), f'<p class="note">Visitas a la biblioteca de Galapagar, por año. Fuente: {link(CM + "1928360", "Comunidad de Madrid")}, {got()}.</p>', id="biblioteca"),
        section("Qué se ha pedido en el pleno", table([("Pleno", "d"), "Presenta", ("Moción", "w"), "Resultado"], [[(short(m["fecha"]), m["fecha"]), join(m["presenta"].split("+")), m["asunto"], cap(m["resultado"])] for m in reversed(asked)], caption=f"Mociones sobre colegios y sanidad desde 2023. [Las {len(d['motions'])} del mandato](/{BASE}plenos/#mociones).", sort=False),
                prose(f"El pleno pidió en 2024 climatizar los colegios. En junio de 2026 el gobierno respondió que lo están todas las aulas de las escuelas infantiles públicas y que en los colegios hay espacios refrigerados ({g.at('2026-06-25')}). El [contrato de energía]({WEB}inversion-mejoras-colegios-galapagar/) prevé dos millones para aislar cuatro colegios."), id="pleno"),
    ]
    return topic(g, "colegios-y-salud", title="Colegios, centro de salud y biblioteca de Galapagar", h1=f"Galapagar tiene {num(c['valor'])} alumnos por clase y un centro de salud para {num(assigned[1])} personas", card=(f"{num(c['valor'])} alumnos por clase", f"en Galapagar, menos que en los otros 12 municipios de su tamaño, y un centro de salud para {num(assigned[1])} personas."),
                 description="Teléfono y urgencias del centro de salud de Galapagar, lo que cuesta conseguir cita, lista de colegios e institutos, becas, alumnos por clase y biblioteca.",
                 dek=f"El {pct(ease[2025], 0)} de los pacientes ve fácil conseguir cita con el médico, y en 2022 era la mitad. Hay **cuatro colegios y dos institutos públicos**, y la beca del Ayuntamiento es de 120 a 150 € por alumno.", body=body,
                 questions=[("¿Cuál es el teléfono del centro de salud de Galapagar?", "91 858 19 82 y 91 858 62 28. Está en la avenida de las Víctimas del Terrorismo, 3."), ("¿Hay urgencias de noche en Galapagar?", "Sí, en el centro de salud: de lunes a viernes de 21:00 a 8:00, y las 24 horas los sábados, domingos y festivos."),
                            ("¿Hay hospital en Galapagar?", "No. Los especialistas que pasan consulta en el centro de salud dependen del Hospital de El Escorial."), ("¿Qué colegios públicos hay en Galapagar?", "Cuatro de infantil y primaria: Carlos Ruiz, Jacinto Benavente, La Navata y San Gregorio. Y dos institutos: Cañada Real e Infanta Elena."),
                            ("¿Cuánto es la beca escolar del Ayuntamiento?", "120 € por alumno, 130 si la familia es numerosa y 150 en casos especiales. En 2026 se pidió desde el 11 de marzo.")],
                 refs=[("Centro de Salud Galapagar", HEALTH_PAGE, "Comunidad de Madrid"), ("Observatorio de resultados de atención primaria", RESULTS, "Servicio Madrileño de Salud, 2014 a 2025"), ("Registro de centros educativos", CM + "centros_educativos", "Comunidad de Madrid"), ("Alumnos por clase", CM + "501127", "Comunidad de Madrid, de 1994 a 2025"),
                       ("Visitas y préstamos de las bibliotecas", CM + "bibliotecas_publicas_prestamos_por_tipo", "Comunidad de Madrid, Estadística de Bibliotecas"), ("Becas escolares", WEB + "becas-escolares-2/", "Ayuntamiento de Galapagar, 11-3-2026")],
                 data=("colegios", "alumnos", "centro-de-salud", "comparacion"), links=[("Centro de salud", "#centro-de-salud"), ("Colegios", "#colegios"), ("Becas", "#becas"), ("Biblioteca", "#biblioteca")])


# --- crime ---------------------------------------------------------------------------------------------------------------------------

KIND = {"casas": "Robos en casas", "ciber": "Delitos por internet", "hurtos": "Hurtos", "lesiones": "Lesiones y riñas graves", "violencia": "Robos con violencia", "sexual": "Delitos sexuales", "vehiculos": "Robos de vehículos", "drogas": "Tráfico de drogas"}


def safety(g: Data) -> Page:
    c = g.d["crime"]
    rank, pop = c["puesto"], dict(map(tuple, c["pop"]))
    homes = dict(map(tuple, c["town"]["casas"]))
    whole = dict(map(tuple, c["town"]["total"]))
    net, hurt = dict(map(tuple, c["town"]["ciber"])), dict(map(tuple, c["town"]["lesiones"]))
    span = f"{c['desde']} a {c['year']}"
    towns = sorted((t for t in c["towns"] if t["casas"] is not None), key=lambda t: -t["casas"])
    pol = g.d["accounts"]["2025"]["politicas"]["policia"]
    order = sorted(KIND, key=lambda k: -max(rank[k]["media"], rank[k]["mediana"]))
    said = {q["pregunta"]: q for q in g.d["questions"]}
    bh = next(q for t, q in said.items() if "patrulla Búho" in t)
    body = [
        stats([("Robos en casas en 2025", num(homes[2025]), f"en 2024 fueron {num(homes[2024])}; el máximo desde 2016, {num(max(homes.values()))} en 2019"), ("Puesto en robos en casas", f"{rank['casas']['puesto']}.º de {rank['casas']['de']}", f"municipios madrileños de más de 20.000 habitantes, media de {span}"), ("Puesto en hurtos", f"{rank['hurtos']['puesto']}.º de {rank['hurtos']['de']}", "de más a menos, por habitante"), ("Policía Local", "62 plazas", "8 sin cubrir, según el presupuesto de 2027")]),
        section("¿Es seguro Galapagar?", prose(f"**Depende del delito.** En robos en casas tiene {num1(rank['casas']['media'] / rank['casas']['mediana'])} veces la tasa del municipio madrileño del medio, y también es segundo en lesiones y riñas graves, con {num(hurt[2025])} casos en 2025 y {num(hurt[2023])} en 2023. Los hurtos, en cambio, son la mitad, y se roban muy pocos coches. Sumando todo, Galapagar es el {rank['total']['puesto']}.º de {rank['total']['de']}: {num1(rank['total']['media'])} infracciones al año por cada 1.000 habitantes, y la mediana es {num1(rank['total']['mediana'])}."),
                figure("por-tipo", f"Robos en casas: {num1(rank['casas']['media'])} al año por cada 1.000 habitantes en Galapagar y {num1(rank['casas']['mediana'])} en el municipio del medio", dumbbell([(KIND[k], rank[k]["mediana"], rank[k]["media"]) for k in order], "Municipio del medio", "Galapagar", lambda v: num(v, 1), cb=HOT),
                       dek=f"Hechos conocidos por la policía al año por cada 1.000 habitantes. Media de {span}, en los municipios madrileños de más de 20.000 habitantes con datos.", source=f"[Ministerio del Interior, vía Comunidad de Madrid]({SRC['crimen']}); {got()}.",
                       notes="Los delitos por internet se cuentan aparte desde 2024: su media es de dos años. Los datos de 2025 son provisionales. Con pocos casos al año, como en lesiones o delitos sexuales, el puesto baila mucho.",
                       table_html=table([("Delito", "w"), ("Galapagar, por 1.000 hab.", "n"), ("Mediana", "n"), ("Puesto, de más a menos", "n"), ("Casos en 2025", "n")], [[KIND[k], (num(rank[k]["media"], 2), rank[k]["media"]), (num(rank[k]["mediana"], 2), rank[k]["mediana"]), (f"{rank[k]['puesto']}.º de {rank[k]['de']}", rank[k]["puesto"]), dict(map(tuple, c["town"][k]))[2025]] for k in KIND] + [["Todas las infracciones", (num(rank["total"]["media"], 2), rank["total"]["media"]), (num(rank["total"]["mediana"], 2), rank["total"]["mediana"]), (f"{rank['total']['puesto']}.º de {rank['total']['de']}", rank["total"]["puesto"]), whole[2025]]]))
                , id="comparacion"),
        section("Robos en casas: dónde hay más", prose("Arriba están sobre todo municipios de chalés y urbanizaciones: Villaviciosa de Odón, Galapagar, Torrelodones y Villanueva de la Cañada. El dato no separa por barrios, así que no se sabe en qué zonas de Galapagar hay más."),
                figure("robos-en-casas", f"Solo {towns[0]['municipio']} tiene más robos en casas por habitante que Galapagar", bars([(t["municipio"], t["casas"], None, HOT if t["municipio"] == "Galapagar" else REST) for t in towns[:15]], lambda v: num(v, 2), ref=("la mediana", rank["casas"]["mediana"])),
                       dek=f"Robos con fuerza en domicilios al año por cada 1.000 habitantes, media de {span}. Los 15 primeros de {len(towns)}.", source=f"[Ministerio del Interior, vía Comunidad de Madrid]({SRC['crimen']}); {got()}.",
                       table_html=table(["Municipio", ("Robos en casas por 1.000 hab.", "n"), ("Todas las infracciones", "n"), ("Hurtos", "n"), ("Habitantes", "n")], [[t["municipio"], (num(t["casas"], 2), t["casas"]), (num(t["total"], 1), t["total"]) if t["total"] is not None else ("·", -1), (num(t["hurtos"], 1), t["hurtos"]) if t["hurtos"] is not None else ("·", -1), (num(t["pop"]), t["pop"])] for t in towns], filter_label="Buscar un municipio")),
                id="robos"),
        section("¿Va a más o a menos?", prose(f"**Los robos en casas suben y bajan sin una tendencia clara.** Hubo {num(homes[2019])} en 2019, {num(homes[2022])} en 2022 y {num(homes[2025])} en 2025. Lo que sí crece es internet: {num(net[2024])} casos en 2024 y {num(net[2025])} en 2025, uno de cada tres. Homicidios no consta ninguno desde 2017."),
                figure("robos-por-ano", f"{num(homes[2025])} robos en casas en 2025, menos que el máximo de {num(max(homes.values()))} de 2019", columns([(str(y), v) for y, v in homes.items()], num), dek="Robos con fuerza en domicilios de Galapagar, por año.", source=f"[Ministerio del Interior, vía Comunidad de Madrid]({SRC['crimen']}); {got()}.",
                       table_html=table(["Año", ("Robos en casas", "n"), ("Todas las infracciones", "n"), ("Habitantes", "n")], [[str(y), homes[y], num(whole[y]), num(pop[y])] for y in homes])), id="evolucion"),
        section("Qué hace el Ayuntamiento", bullets([
            f"**Gasto:** {eur(pol['hab'])} por habitante en policía y seguridad en 2025. La mediana de los municipios madrileños parecidos es de {eur(st.median(pol['cerca'].values()))}, y la de los españoles, {eur(pol['mediana'])}.", "**Plantilla:** 62 plazas de Policía Local en el presupuesto de 2027, 8 de ellas vacantes. La investigación de los robos es sobre todo de la Guardia Civil, que depende del Estado.",
            f"**Patrulla Búho:** vigila de noche las urbanizaciones desde julio de 2026. Hasta el 19 de noviembre hizo 77 jornadas en 26 urbanizaciones e identificó a 164 personas ({g.at(bh['fecha'], bh['minuto'])}). La respuesta no dice si bajan los robos, y aún no hay datos oficiales de esos meses.",
            f"**Tráfico:** en una semana de junio pasaron 45.460 vehículos por la carretera de La Navata, y unos 6.500 iban a más de 41 km/h ({g.at('2026-06-25', '3:21:45')})."]), id="medidas"),
        section("Lo que este dato no dice", bullets(["**Cuenta lo que se denuncia o conoce la policía**, no todo lo que ocurre.", "**Se divide entre los empadronados.** Un sitio con mucho comercio o visitantes, como Arroyomolinos, sale alto en hurtos aunque sus vecinos no los sufran.", "**No distingue barrios**, ni si la casa estaba habitada.", "**No explica por qué.** Que haya más robos donde hay más chalés no prueba que esa sea la causa."]), id="limites"),
    ]
    return topic(g, "seguridad", title="Seguridad en Galapagar: robos en casas, delitos y policía", h1=f"Galapagar, segundo de {rank['casas']['de']} municipios madrileños en robos en casas por habitante", card=(f"{rank['casas']['puesto']}.º de {rank['casas']['de']}", "en robos en casas por habitante entre los municipios madrileños grandes. En hurtos, Galapagar es el penúltimo."),
                 description=f"Delitos en Galapagar: {num(homes[2025])} robos en casas en 2025, segundo puesto por habitante en Madrid, y muy pocos hurtos. Comparación con {rank['casas']['de'] - 1} municipios y qué hace la policía.",
                 dek=f"Hubo **{num(homes[2025])} en 2025**, más que en 2024 y menos que en 2019. A la vez, está entre los que menos **hurtos** y robos de coches tienen. Los datos son del Ministerio del Interior.", body=body,
                 questions=[("¿Cuántos robos en casas hay en Galapagar?", f"{num(homes[2025])} en 2025, según el Ministerio del Interior. Fueron {num(homes[2024])} en 2024 y {num(homes[2023])} en 2023."), ("¿Es Galapagar más peligroso que otros municipios?", f"En robos en casas está muy por encima de la mediana. En el total de infracciones, algo por encima, y en hurtos y robos de coches, muy por debajo."),
                            ("¿Qué es la patrulla Búho?", "Un grupo nocturno de la Policía Local que vigila las urbanizaciones desde julio de 2026. El pleno lo aprobó por unanimidad."), ("¿Cuántos policías locales hay?", "La plantilla tiene 62 plazas, y 8 están sin cubrir según el presupuesto de 2027.")],
                 refs=[("Hechos conocidos de infracciones penales", SRC["crimen"], "Ministerio del Interior, vía Comunidad de Madrid, 2016 a 2025"), ("Plantilla municipal", SRC["presupuesto"], "BOCM, 29-12-2026"), ("Vídeos de los plenos", SRC["videos"], "Ayuntamiento de Galapagar")],
                 data=("indicadores", "comparacion", "preguntas"), links=[("Comparación", "#comparacion"), ("Robos en casas", "#robos"), ("Evolución", "#evolucion"), ("Qué se hace", "#medidas")])


# --- elections -----------------------------------------------------------------------------------------------------------------------------

LEFT = "IU, Podemos y otras"


def voting(g: Data) -> Page:
    e = g.d["elections"]
    lists = defaultdict(list)
    for x in g.d["locals"]:
        lists[int(x["anio"])].append(x)
    fam = {"PP": "PP", "PSOE": "PSOE", "Vox": "Vox", "Izquierda": LEFT}
    names, colors = ["PP", "Vox", "PSOE", LEFT, "Otras listas"], [PARTY["PP"], PARTY["Vox"], PARTY["PSOE"], PARTY["Izquierda"], MUTED]
    seats = []
    for y in sorted(lists):
        n = Counter()
        for x in lists[y]:
            n[fam.get(x["familia"], "Otras listas")] += int(x["concejales"])
        seats.append((str(y), [n[k] for k in names]))
    mun = {x["year"]: x for x in e["municipales"]}
    turnout = lambda x: 100 * x["votantes"] / x["electores"]  # noqa: E731
    at = {"abr. 2019": 2019.3, "nov. 2019": 2019.86}
    when_ = lambda x: at.get(x["label"], x["year"])  # noqa: E731
    share = lambda x, p: 100 * x["votos"][p] / x["validos"] if x["votos"].get(p) else None  # noqa: E731
    gen = e["generales"]
    series = [{"name": LEFT if p == "Izquierda" else p, "color": c, "points": [(when_(x), share(x, p)) for x in gen]} for p, c in (("PP", PARTY["PP"]), ("PSOE", PARTY["PSOE"]), ("Vox", PARTY["Vox"]), ("Izquierda", PARTY["Izquierda"]), ("Ciudadanos", MUTED))]
    g23, g26 = g.general(2023), g.general(2026)
    now = lists[2023]
    inside = [(x["candidatura"], int(x["votos"]), int(x["concejales"])) for x in now if int(x["concejales"])]
    last = min(v / s for _, v, s in inside)                                                       # quotient that took the 21st seat
    pp = next(v for n, v, _ in inside if n == "PP")
    short = int(last * 11) + 1 - pp
    out = next(x for x in now if x["candidatura"] == "Podemos-Alianza Verde")
    need = -(-mun[2023]["validos"] * 5 // 100)
    rows = [[x["candidatura"], (num(int(x["votos"])), int(x["votos"])), (pct(100 * int(x["votos"]) / mun[2023]["validos"]), int(x["votos"])), int(x["concejales"])] for x in sorted(now, key=lambda x: -int(x["votos"]))]
    allv = []
    for kind, label in (("municipales", "Municipales"), ("generales", "Generales"), ("autonomicas", "Autonómicas"), ("europeas", "Europeas")):
        for x in e[kind]:
            allv.append([x.get("label", str(x["year"])), label, *((pct(share(x, p)), share(x, p)) if share(x, p) else ("·", -1) for p in ("PP", "PSOE", "Vox", "Izquierda", "Ciudadanos", "Resto")), (pct(turnout(x)), turnout(x)), x["year"]])
    allv = [r[:-1] for r in sorted(allv, key=lambda r: (-r[-1], r[1]))]
    body = [
        stats([("Próximas municipales", "23 de mayo", "de 2027, domingo"), ("Puestos en juego", "21", "la mayoría absoluta está en 11"), ("Ganó en 2023", f"PP, {pct(share(mun[2023], 'PP'))}", "10 concejales; gobierna con Vox"), ("Votó en 2023", pct(turnout(mun[2023])), f"{num(mun[2023]['votantes'])} de {num(mun[2023]['electores'])} personas")]),
        section("Resultados de las municipales de 2023 en Galapagar", table(["Lista", ("Votos", "n"), ("Parte de los válidos", "n"), ("Concejales", "n")], rows, caption=f"28 de mayo de 2023. Fuente: {cm('elecciones_locales', 'Comunidad de Madrid')}.", sort=False),
                prose(f"**Los dos últimos puestos se decidieron por muy poco.** Con los votos de los demás sin cambios, al PP le faltaron {num(short)} votos para llegar a 11 concejales y gobernar sin Vox. Y a Podemos le faltaron {num(need - int(out['votos']))} para superar el 5 % que da derecho a entrar: habría tenido un concejal.",
                      "Desde entonces, una concejala elegida en la lista de Vox ha dejado el grupo. [Cómo vota cada grupo en el pleno](/" + BASE + "plenos/)."), id="resultados"),
        section("¿Quién ha ganado las municipales desde 1987?", prose("**El PP ha sido la lista más votada en las diez**, pero casi siempre sin mayoría absoluta: solo la tuvo en 2003. En 2019 ganó con 6 concejales y gobernó el PSOE."),
                figure("concejales", "El PP ha tenido mayoría absoluta en Galapagar una vez, en 2003, con 12 de 21 concejales", stacked(seats, names, colors, num, total=True), dek="Concejales por lista en cada elección municipal.", source=f"{cm('elecciones_locales', 'Comunidad de Madrid')}, series históricas; {got()}.",
                       notes="«IU, Podemos y otras» son sus listas y las de Más Madrid, solas o juntas; en 2023, Por Galapagar y Podemos-Alianza Verde. «Otras listas» son partidos locales y Ciudadanos, que tuvo 3 concejales en 2015 y 4 en 2019. El pleno tenía 13 puestos hasta 1991, 17 hasta 1999 y 21 desde 2003.", table_html=table(["Año", *((n, "n") for n in names)], [[y, *p] for y, p in seats])), id="municipales"),
        section("¿Qué votó Galapagar en las generales de noviembre de 2026?", prose(f"**Ganó el PP con el {pct(share(g26, 'PP'))}**, algo menos que en 2023 ({pct(share(g23, 'PP'))}). Bajó el PSOE, del {pct(share(g23, 'PSOE'))} al {pct(share(g26, 'PSOE'))}, y subió Vox, del {pct(share(g23, 'Vox'))} al {pct(share(g26, 'Vox'))}. Votó el {pct(turnout(g26))} del censo, frente al {pct(turnout(g23))} de 2023. Es un recuento provisional."),
                figure("generales", f"En las generales, el PP gana en Galapagar desde 1989 salvo en abril de 2019", lines(series, lambda v: pct(v, 0), xticks=[x["year"] for x in gen if x["year"] not in (1989, 2016, 2020)]), dek="Parte de los votos válidos en cada elección al Congreso, de 1986 a 2026.",
                       source=f"{cm('elecciones_congreso', 'Comunidad de Madrid')} y [recuento provisional de 2026]({SRC['madridactual']}); {got()}.", notes=f"«{LEFT}» suma a IU, Podemos, Más País, Sumar, Frente Amplio y sus alianzas, según el año. No se dibujan UPyD ni los partidos pequeños.",
                       table_html=table(["Elección", ("PP", "n"), ("PSOE", "n"), ("Vox", "n"), (LEFT, "n"), ("Ciudadanos", "n"), ("Participación", "n")], [[x["label"], *((pct(share(x, p)), share(x, p)) if share(x, p) else ("·", -1) for p in ("PP", "PSOE", "Vox", "Izquierda", "Ciudadanos")), (pct(turnout(x)), turnout(x))] for x in reversed(gen)])),
                prose("**Unas generales no predicen unas municipales.** En mayo cuentan la persona candidata y las listas locales, y suele votar menos gente: en 2023, el " + pct(turnout(mun[2023]), 0) + " en las municipales y el " + pct(turnout(g23), 0) + " en las generales de dos meses después."), id="generales-2026"),
        section("Cómo se elige al próximo gobierno municipal", bullets([
            "**Votas una lista cerrada** de 21 nombres. Los puestos se reparten entre las que superan el 5 % de los votos válidos, con la regla D'Hondt.", "**El pleno elige alcaldía** veinte días después, el 12 de junio, si no hay recursos. Hacen falta 11 votos; si nadie los tiene, es para quien encabece la lista más votada.",
            "**Ese mismo día se vota la Asamblea de Madrid**, con otra papeleta.", "**Aún no hay candidaturas oficiales.** Se presentan y se publican en abril. Las añadiremos aquí.", "**El censo se cierra el 1 de enero de 2027.** Quien se empadrone después vota donde estaba antes."]),
            prose("[Plazos para votar por correo, censo y resto de fechas](/calendario-electoral/) · [¿A qué partido te pareces?](/citizen/vota/)"), id="como-funciona"),
        section("Todas las elecciones en Galapagar desde 1986", table(["Año", "Elección", ("PP", "n"), ("PSOE", "n"), ("Vox", "n"), (LEFT, "n"), ("Ciudadanos", "n"), ("Otros", "n"), ("Participación", "n")], allv, caption="Parte de los votos válidos. El resto, hasta 100, son votos en blanco.", filter_label="Buscar por año o tipo"), id="todas"),
    ]
    return topic(g, "elecciones", title="Elecciones en Galapagar 2027: fecha y todos los resultados", h1="Galapagar vota el 23 de mayo de 2027: así ha votado en cada elección desde 1986", card=("23 de mayo", f"de 2027: elecciones municipales en Galapagar. En 2023, al PP le faltaron {num(short)} votos para gobernar sin Vox."),
                 description=f"Fecha de las próximas elecciones en Galapagar, resultados de 2023 y de las generales de 2026, y todos los votos desde 1986. Al PP le faltaron {num(short)} votos para la mayoría.",
                 dek=f"Se eligen 21 concejales. En 2023 ganó el **PP con el {pct(share(mun[2023], 'PP'))}** y se quedó a **{num(short)} votos** de la mayoría absoluta. No hacemos pronósticos: aquí están los resultados de todas las elecciones.", body=body,
                 questions=[("¿Cuándo son las elecciones municipales en Galapagar?", "El domingo 23 de mayo de 2027, junto con las autonómicas."), ("¿Quién ganó las elecciones de 2023 en Galapagar?", f"El PP, con {num(pp)} votos y 10 de los 21 concejales. Después fueron PSOE y Vox, con 4 cada uno, Por Galapagar, con 2, y Galapagar Entre Todos, con 1."),
                            ("¿Quién se presenta en 2027?", "No hay listas oficiales todavía. Se publican en abril."), ("¿Quién ganó las generales de 2026 en Galapagar?", f"El PP, con el {pct(share(g26, 'PP'))} de los votos válidos, según el recuento provisional.")],
                 refs=[("Resultados electorales por municipio", CM + "elecciones_locales", "Comunidad de Madrid, series desde 1986"), ("Generales del 29 de noviembre de 2026", SRC["madridactual"], "recuento provisional por municipio, publicado por Madrid Actual"), ("Ley Orgánica del Régimen Electoral General", "https://www.boe.es/buscar/act.php?id=BOE-A-1985-11672", "artículos 39, 163, 180, 195 y 196")],
                 data=("elecciones", "elecciones-municipales", "zonas"), links=[("Resultados de 2023", "#resultados"), ("Desde 1987", "#municipales"), ("Generales de 2026", "#generales-2026"), ("Cómo se elige", "#como-funciona")])


# --- people ----------------------------------------------------------------------------------------------------------------------------------

def people(g: Data) -> Page:
    d, s, t = g.d, g.d["series"], g.town
    pop = [(y, v) for y, v in s["poblacion"]]
    first, last = pop[0], pop[-1]
    jobs, home = dict(map(tuple, s["empleos"])), dict(map(tuple, s["afiliados_residentes"]))
    c = g.cmp["empleos"]
    nov = [(str(y), v) for y, v in s["paro_noviembre"]]
    peak = max(s["paro_noviembre"], key=lambda x: x[1])
    move = {(y, k): v for y, k, v in s["saldo_migratorio"]}
    trade = sorted(((k, v) for k, v in d["jobs"].items() if k != "Total"), key=lambda x: -x[1])
    short = {"Servicios de distribución y hostelería": "Comercio, transporte y hostelería", "Otros servicios": "Educación, sanidad, administración y otros servicios"}
    cars, badge = dict(map(tuple, s["vehiculos"])), {(y, k): v for y, k, v in d["badges"]}
    tramos = d["brackets"]
    low = sum(v for k, v in tramos.items() if k.startswith(("Menor", "Entre 6.", "Entre 12.")))
    water = dict(map(tuple, s["agua_habitante"]))
    body = [
        stats([("Habitantes", num(last[1]), f"a 1 de enero de 2026, {num(last[1] - pop[-2][1])} más que un año antes"), ("Empleos en el municipio", num(jobs[2025]), f"uno por cada {num1(1000 / c['valor'])} habitantes"), ("Personas en paro", num(s["paro_noviembre"][-1][1]), "registradas en noviembre de 2026"), ("Edad media", f"{num1(t['edad'][2024])} años", f"en 2015 eran {num1(t['edad'][2015])}")]),
        section("¿Cuántos habitantes tiene Galapagar?", prose(f"**{num(last[1])}.** Creció muy deprisa hasta 2005, perdió algunos entre 2012 y 2015 y desde 2022 suma unos {num(round((last[1] - dict(pop)[2022]) / 4, -2))} al año."),
                figure("habitantes", f"Galapagar ha pasado de {num(first[1])} habitantes en {first[0]} a {num(last[1])} en {last[0]}", columns([(str(y), dict(pop).get(y)) for y in range(first[0], last[0] + 1)], num, every=5), dek="Personas empadronadas a 1 de enero.", source=f"INE, vía {cm('padron_por_sexo', 'Comunidad de Madrid')}; {got()}.", notes="En 1996 el padrón se hizo a 1 de mayo; de 1997 no hay cifra.", table_html=table(["Año", ("Habitantes", "n")], [[str(y), (num(v), v)] for y, v in pop])),
                prose(f"**Quien llega viene sobre todo del extranjero.** En 2024 el municipio ganó {num(move[(2024, 'Extranjero')])} personas con otros países y perdió {num(-move[(2024, 'Resto de las Comunidades Autónomas')])} con el resto de comunidades. El dato no incluye los cambios con otros municipios de Madrid. "
                      f"Los menores de 18 años pasaron del {pct(t['menores'][2015], 0)} al {pct(t['menores'][2024], 0)} entre 2015 y 2024, y los de 65 o más, del {pct(t['mayores'][2015], 0)} al {pct(t['mayores'][2024], 0)}."), id="habitantes"),
        section("¿Hay trabajo en Galapagar?", prose(f"**Poco, para la gente que vive aquí.** Hay {num(jobs[2025])} puestos de trabajo y {num(home[2025])} vecinos afiliados a la Seguridad Social. Aunque todos los puestos fueran para vecinos, seis de cada diez tendrían que trabajar fuera. Es el municipio de su tamaño en Madrid con menos empleo por habitante."),
                figure("empleo-comparado", f"Galapagar tiene {num(c['valor'])} empleos por cada 1.000 habitantes; el municipio del medio, {num(c['mediana'])}", bars([(g.towns[i]["municipio"], v, None, HOT if i == INE else REST) for i, v in sorted(c["valores"].items(), key=lambda x: -x[1])], num, ref=("la mediana", c["mediana"])),
                       dek="Personas afiliadas que trabajan en cada municipio, por cada 1.000 habitantes, 2025.", source=f"{cm('afiliados_por_ubicacion_y_rama')}; {got()}.", table_html=table(["Municipio", ("Empleos por 1.000 hab.", "n")], [[g.towns[i]["municipio"], (num(v, 1), v)] for i, v in sorted(c["valores"].items(), key=lambda x: -x[1])])),
                prose(f"Los empleos del municipio son {num(jobs[2025] - jobs[2008])} más que en 2008, aunque la población creció en {num(dict(pop)[2025] - dict(pop)[2008])}. ¿En qué se trabaja?"), bars([(short.get(k, k), v) for k, v in trade], num), f'<p class="note">Afiliados que trabajan en Galapagar por sector, 2025. Fuente: {link(CM + "afiliados_por_ubicacion_y_rama", "Comunidad de Madrid")}.</p>', id="empleo"),
        section("¿Cuánto paro hay?", figure("paro", f"{num(s['paro_noviembre'][-1][1])} personas en paro en noviembre de 2026; el máximo fue de {num(peak[1])} en {peak[0]}", columns(nov, num, every=3), dek="Paro registrado cada mes de noviembre.", source=f"{cm('paro_registrado_sexo_municipio')}; {got()}.", notes="Comparar el mismo mes evita el efecto del verano y de la Navidad.", table_html=table(["Noviembre de", ("Personas", "n")], [[y, (num(v), v)] for y, v in nov])),
                prose(f"Son {num(g.cmp['paro']['valor'])} por cada 1.000 habitantes, igual que la mediana de los municipios madrileños de su tamaño. De ellas, 864 son mujeres y 686, hombres."), id="paro"),
        section("¿Cuánto se gana?", prose(f"**{eur(t['renta_persona'][2024])} netos por persona en 2024**, y {eur(t['renta_hogar'][2024])} por hogar. En 2015, el primer año con datos, eran {eur(t['renta_persona'][2015])} y {eur(t['renta_hogar'][2015])}. Los precios subieron un {pct(100 * (CPI - 1), 0)} en ese tiempo, así que en capacidad de compra el hogar medio gana un {pct(100 * (t['renta_hogar'][2024] / t['renta_hogar'][2015] / CPI - 1), 0)} más.",
                f"La media esconde mucho: de {num(tramos['Total'])} declaraciones de la renta, {num(low)} no llegan a 18.030 € de base imponible y {num(tramos['Más de 60.101,21 euros'])} pasan de 60.101 €. [La renta de cada zona](/{BASE}barrios/)."), id="renta"),
        section("Coches, autobuses y tren", prose(f"**Hay {num(cars[2025])} vehículos: siete por cada diez habitantes.** Los que no tienen distintivo ambiental bajaron de {num(badge[(2021, 'Sin distintivo')])} a {num(badge[(2025, 'Sin distintivo')])} entre 2021 y 2025.",
                f"En el municipio paran los trenes de Cercanías en La Navata y en San Yago, las dos en obras. El autobús 634 debe llegar a Parquelagos con el nuevo mapa regional, que según el gobierno municipal se adjudicará a lo largo de 2027 ({g.at('2026-09-24', '2:52:44')}). [Qué obras hay y cuándo acaban](/{BASE}obras/)."), id="transporte"),
        section("Agua", prose(f"Se gastaron {num(water[2025])} m³ por habitante en 2025, un {pct(100 - 100 * water[2025] / water[1996], 0)} menos que en 1996 ({num(water[1996])})."), id="agua"),
    ]
    return topic(g, "poblacion", title="Población de Galapagar: habitantes, empleo, paro y renta", h1=f"Galapagar tiene {num(last[1])} habitantes, más del doble que en 1996, y un empleo por cada seis", card=(num(last[1]), "habitantes tiene Galapagar, más del doble que en 1996. Hay un empleo por cada seis."),
                 description=f"Galapagar tiene {num(last[1])} habitantes. Cómo ha crecido desde 1996, cuánta gente trabaja en el municipio, paro, renta, edad, coches y transporte, con datos oficiales.",
                 dek=f"Es el municipio de su tamaño en Madrid con **menos puestos de trabajo por habitante**: la mayoría de quienes trabajan lo hacen fuera. Hay {num(s['paro_noviembre'][-1][1])} personas en paro, y la renta neta es de {eur(t['renta_persona'][2024])} por persona.", body=body,
                 questions=[("¿Cuántos habitantes tiene Galapagar en 2026?", f"{num(last[1])} a 1 de enero de 2026."), ("¿Cuánta gente está en paro en Galapagar?", f"{num(s['paro_noviembre'][-1][1])} personas en noviembre de 2026. Un año antes eran {num(s['paro_noviembre'][-2][1])}."), ("¿Cuál es la renta media en Galapagar?", f"{eur(t['renta_persona'][2024])} netos por persona y {eur(t['renta_hogar'][2024])} por hogar en 2024."),
                            ("¿Hay tren en Galapagar?", "Sí, Cercanías, con paradas en La Navata y en San Yago.")],
                 refs=[("Padrón municipal", CM + "padron_por_sexo", "INE, vía Comunidad de Madrid, 1996 a 2026"), ("Afiliados por lugar de trabajo", CM + "afiliados_por_ubicacion_y_rama", "Comunidad de Madrid, 1999 a 2025"), ("Afiliados por lugar de residencia", CM + "afiliados_por_residencia_y_rama", "Comunidad de Madrid, 2014 a 2026"), ("Paro registrado", CM + "paro_registrado_sexo_municipio", "Comunidad de Madrid, 2005 a 2026"), ("Atlas de distribución de renta", SRC["adrh"], "INE, 2015 a 2024")],
                 data=("indicadores", "comparacion"), links=[("Habitantes", "#habitantes"), ("Empleo", "#empleo"), ("Paro", "#paro"), ("Transporte", "#transporte")])


# --- all of them ---------------------------------------------------------------------------------------------------------------------------------

def highlight(ctx) -> list[dict]:
    g = Data(ctx)
    return [{"big": f"{len(g.passed)} de {len(g.against)}", "text": "propuestas de la oposición ha aprobado el pleno de Galapagar desde noviembre de 2025, contadas una a una en vídeo.", "href": f"/{BASE}plenos/"}]


def pages(ctx):
    g, m = Data(ctx), municipios.Data(ctx)
    yield hub(g, m)
    yield altos(g)
    yield taxes(g)
    yield budget(g, m)
    yield pay(g)
    yield council(g)
    yield works(g)
    yield deals(g, m)
    yield record(g)
    yield housing(g)
    yield areas(g)
    yield services(g)
    yield safety(g)
    yield voting(g)
    yield people(g)
