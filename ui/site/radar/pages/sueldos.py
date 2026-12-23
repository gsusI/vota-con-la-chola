"""/sueldos-politicos/: what politicians and senior officials are paid, what they get on leaving and what they declare they own.

Data: data/sueldos.json, written by etl/integridad_es/sueldos_build.py from the Transparency Portal, the gazette, both
chambers, the seventeen regional governments and official documents of six other countries. Names only for members of
the Government, regional presidents and the people the portal itself names in its compensation register.
"""
from __future__ import annotations

import statistics
from collections import defaultdict

import kit
from kit import MUTED, SERIES, Page, bars, bullets, callout, columns, dataset_ld, esc, eur, faq, fecha, figure, join, legend, lines, link, num, pct, prose, scatter, section, sources, stats, table

BASE = "sueldos-politicos/"
PUBLISHED = "2026-12-23"
CRUMBS = [("Sueldos de los políticos", f"/{BASE}")]
LIST = "https://transparencia.gob.es/publicidad-activa/por-materias/altos-cargos/retribuciones"
PAID = "https://transparencia.gob.es/publicidad-activa/por-materias/altos-cargos/indemnizaciones-abandono"
CONGRESS = "https://www.congreso.es/es/cem/regecodip"
RULING = "https://www.congreso.es/docu/transp/recursos/Resol_2025_111.pdf"
SENATE = "https://www.senado.es/web/composicionorganizacion/senadores/regimeneconomico/index.html"
WAGES = "https://www.ine.es/jaxiT3/Tabla.htm?t=28191"
PRICES = "https://www.ine.es/jaxiT3/Tabla.htm?t=50934"
EUROSTAT = "https://ec.europa.eu/eurostat/databrowser/view/nama_10_fte/default/table"
HOUSEHOLDS = "https://www.bde.es/f/webbe/SES/Secciones/Publicaciones/PublicacionesSeriadas/DocumentosOcasionales/26/Fich/do2610.pdf"
CABINETS = "https://www.lamoncloa.gob.es/gobierno/gobiernosporlegislaturas/Paginas/index.aspx"
NOTICE = "https://www.boe.es/diario_boe/txt.php?id="
OLD_RULE = "https://www.boe.es/buscar/act.php?id=BOE-A-2009-6168"
NEW_RULE = "https://www.boe.es/buscar/act.php?id=BOE-A-2018-13186"
LAW = "https://www.boe.es/buscar/act.php?id=BOE-A-2015-3444"
ACT = "https://www.boe.es/buscar/doc.php?id="
OECD = "https://data-explorer.oecd.org/vis?df[ds]=dsDisseminateFinalDMZ&df[id]=DSD_EARNINGS%40AV_AN_WAGE&df[ag]=OECD.ELS.SAE"
FORM = "https://www.boe.es/buscar/doc.php?id=BOE-A-2015-6790"
CADASTRE = "https://www.boe.es/buscar/act.php?id=BOE-A-2004-4163#a23"
# Net wealth of Spanish households at the end of 2024 (Survey of Household Finances of the Bank of Spain, table 1.B)
HOUSEHOLD = {"todos": 160_800, "45-54": 145_900, "55-64": 214_500, "universitarios": 292_000, "media": 344_700}
MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
USUAL = {"María del Carmen Calvo Poyato": "Carmen Calvo Poyato", "María Isabel Celaá Diéguez": "Isabel Celaá Diéguez", "Nadia María Calviño Santamaría": "Nadia Calviño Santamaría", "María Luisa Carcedo Roces": "María Luisa Carcedo Roces",
         "Pedro Francisco Duque Duque": "Pedro Duque Duque", "María Soraya Sáenz de Santamaría Antón": "Soraya Sáenz de Santamaría Antón", "María Fátima Báñez García": "Fátima Báñez García",
         "Miquel Octavi Iceta i Llorens": "Miquel Iceta i Llorens", "María Jesús Montero Cuadrado": "María Jesús Montero"}
GOVERNED = ((1986, "Felipe González"), (1996, "González y Aznar"), (1997, "José María Aznar"), (2004, "Aznar y Zapatero"), (2005, "José Luis Rodríguez Zapatero"), (2011, "Zapatero y Rajoy"), (2012, "Mariano Rajoy"),
            (2018, "Rajoy y Sánchez"), (2019, "Pedro Sánchez"))
DASH = "·"


class Data:
    def __init__(self, ctx) -> None:
        d = ctx.data("sueldos.json")
        self.j = d
        self.years = {y["year"]: y for y in d["years"]}
        self.year = d["real_year"]
        self.now = self.years[self.year]
        self.boss = self.now["president"]
        self.retrieved = fecha(d["retrieved"])
        self.kinds = d["kinds"]
        self.wage = d["wages"]["mean"]["2024"]
        self.median_wage = d["wages"]["median"]["2024"]
        self.offices: dict[str, dict[str, dict]] = defaultdict(dict)
        for o in d["offices"]:
            self.offices[o["scope"]][o["office"]] = o
        keys = ("post", "body", "ministry", "eur", "seniority", "part", "kind")
        self.posts = [dict(zip(keys, p)) for p in d["posts"]]
        self.full = [p for p in self.posts if not p["part"]]
        self.here = [p for p in self.full if p["kind"] not in ("embajadas", "presidente")]
        self.above = [p for p in self.full if p["eur"] > self.boss]
        self.above_here = [p for p in self.here if p["eur"] > self.boss]
        self.people = [p | {"name": USUAL.get(p["name"], p["name"])} for p in d["people"]]
        self.ministers = [m | {"names": [USUAL.get(n, n) for n in m["names"]]} for m in d["ministers"]]
        self.law = {r[0]: dict(zip(("year", "president", "vice", "minister", "secretary", "law", "note"), r)) for r in d["law"]}
        self.fulltime = {int(y): v for y, v in d["wages"]["fulltime"].items()}
        self.bonus = d["bonus"]["years"][str(d["bonus"]["last"])]
        self.declared = [p for p in self.people if p["rows"]]
        self.changed = [p for p in self.declared if len(p["rows"]) > 1 and p["rows"][0]["date"][:7] != p["rows"][-1]["date"][:7]]
        self.list = f"[Retribuciones de altos cargos, Portal de la Transparencia]({LIST}), descarga del {self.retrieved}."

    def real(self, value: float, year: int) -> float:
        """Euros of the last year with pay data."""
        return value * self.j["cpi"][str(self.year)] / self.j["cpi"][str(year)]

    def times(self, year: int) -> float:
        """Average full-time wages the president earned that year."""
        return self.law[year]["president"] / self.fulltime[year]

    def month(self, scope: str, office: str) -> float:
        return self.offices[scope][office]["month"]

    def chamber(self, scope: str, where: str = "fuera de Madrid") -> tuple[float, float]:
        """Monthly pay and monthly untaxed allowance of a member without other posts."""
        return self.month(scope, "Asignación constitucional"), self.month(scope, "Indemnización fuera de Madrid" if where == "fuera de Madrid" else "Indemnización de Madrid")


def net(r: dict) -> float:
    return r["assets"] - r["debts"]


def when(day: str) -> str:
    return f"{MONTHS[int(day[5:7]) - 1]} {day[:4]}"


def cards(items: list[tuple[str, str, str]]) -> str:
    return '<ul class="cards">' + "".join(f"<li>{link(u if u.startswith('/') else f'/{BASE}{u}/', t)}<p>{esc(x)}</p></li>" for u, t, x in items) + "</ul>"


def share(new: float, old: float) -> float:
    return 100 * (new / old - 1)


def signed(v: float) -> str:
    return ("+" if v > 0 else "") + eur(v)


def lower(post: str) -> str:
    return post[:1].lower() + post[1:]


def downloads() -> str:
    return section("Descargar los datos", prose("[Altos cargos desde 2013](/datos/sueldos/altos_cargos.csv), [parlamentarios, presidentes autonómicos y Casa Real](/datos/sueldos/cargos_electos.csv), [jefes de Gobierno europeos](/datos/sueldos/jefes_de_gobierno.csv), "
                                                "[sueldo por ley desde 1986](/datos/sueldos/sueldos_por_ley.csv), [plus de los altos cargos](/datos/sueldos/plus_altos_cargos.csv), [indemnizaciones](/datos/sueldos/indemnizaciones.csv) y [declaraciones de bienes del Gobierno](/datos/sueldos/patrimonio_gobierno.csv) (CSV). Qué significa cada columna, en [Datos](/datos/#sueldos)."), id="descargas")


# --- hub --------------------------------------------------------------------------------------------------------------

def _strip(rows: list[tuple[str, list[float]]], boss: float, wage: float, w: int, cls: str) -> str:
    """One dot per post on a shared scale from zero, a row per kind of post, with two reference lines."""
    wide = w > 500
    left, right, r = (250, 16, 2.9) if wide else (8, 8, 1.9)
    top_eur = max(max(v) for _, v in rows) * 1.02
    px = lambda v: left + v / top_eur * (w - left - right)  # noqa: E731
    step, y, out = 2 * r + .5, 44.0, []
    grid_top = y - 12
    for name, values in rows:
        piles: dict[int, int] = defaultdict(int)
        dots = []
        for v in sorted(values):
            col = round(px(v) / step)
            dots.append((col * step, piles[col], v > boss))
            piles[col] += 1
        tall = max(piles.values()) * step
        head = 0 if wide else 17
        base = y + head + tall + 4
        if wide:
            out.append(f'<text class="el" x="{left - 14}" y="{y + (tall + 8) / 2 + 4:.1f}" text-anchor="end">{esc(name)}</text>')
        else:
            out.append(f'<text class="el" x="{left}" y="{y + 12:.1f}">{esc(name)}</text>')
        for up, color in ((False, "#8a8f98"), (True, SERIES[0])):
            d = "".join(f"M{x:.1f},{base - (k + .5) * step:.1f}h0" for x, k, above in dots if above is up)
            if d:
                out.append(f'<path d="{d}" stroke="{color}" stroke-width="{2 * r}" stroke-linecap="round" fill="none"/>')
        out.append(f'<line class="gr" x1="{left}" x2="{w - right}" y1="{base + 2:.1f}" y2="{base + 2:.1f}"/>')
        y = base + (12 if wide else 9)
    h = y + 24
    marks = ""
    for value, text, row in ((wage, "Sueldo medio", 0), (boss, "Presidente del Gobierno", 1)):
        x = px(value)
        marks += f'<line class="rf" x1="{x:.1f}" x2="{x:.1f}" y1="{16 + 0 * row}" y2="{h - 24:.1f}"/><text class="rl" x="{x + 5:.1f}" y="{20}">{esc(text)}</text>'
    ticks = "".join(f'<text class="tk" x="{px(t):.1f}" y="{h - 6:.1f}" text-anchor="middle">{num(t)}</text>' for t in range(0, int(top_eur), 50_000 if wide else 100_000))
    label = f"Retribución de {sum(len(v) for _, v in rows)} puestos en 2025; {sum(x > boss for _, v in rows for x in v)} cobraron más que el presidente del Gobierno"
    return f'<svg class="{cls}" viewBox="0 0 {w} {h:.0f}" role="img" aria-label="{esc(label)}">{"".join(out)}{marks}{ticks}</svg>'


def strip(d: Data) -> str:
    groups = defaultdict(list)
    for p in d.here:
        groups[p["kind"]].append(p["eur"])
    order = sorted(groups, key=lambda k: statistics.median(groups[k]))
    rows = [(f"{d.kinds[k]} ({num(len(groups[k]))})", groups[k]) for k in order]
    short = {"Empresas públicas, reguladores y organismos": "Empresas públicas y organismos", "Subsecretarías y secretarías generales": "Subsecretarías y secr. generales", "Otros cargos de los ministerios": "Otros cargos de ministerios"}
    trim = [(next((n.replace(a, b) for a, b in short.items() if a in n), n), v) for n, v in rows]
    chart = legend([("Cobró más que el presidente", SERIES[0]), ("Cobró lo mismo o menos", "#8a8f98")]) + f'<div class="chart sc">{_strip(trim, d.boss, d.wage, 1100, "w")}{_strip(trim, d.boss, d.wage, 380, "p")}</div>'
    tab = [[d.kinds[k], num(len(groups[k])), num(sum(v > d.boss for v in groups[k])), eur(min(groups[k])), eur(statistics.median(groups[k])), eur(max(groups[k]))] for k in reversed(order)]
    n, m, under = len(d.above_here), len(d.here), [p for p in d.here if p["eur"] <= d.boss]
    return section("Los altos cargos del Estado, en un gráfico",
                   figure("altos-cargos", f"{num(n)} de los {num(m)} altos cargos cobraron más que el presidente del Gobierno en {d.year}", chart,
                          dek=f"Cada punto es un puesto cobrado el año entero, sin contar embajadas. La escala va en euros brutos al año. De los {num(len(under))} que no superan al presidente, {num(sum(p['kind'] == 'ministros' for p in under))} son ministros.",
                          source=d.list + f" Sueldo medio de 2024: [INE]({WAGES}).",
                          table_html=table(["Tipo de puesto", ("Puestos", "n"), ("Más que el presidente", "n"), ("Mínimo", "n"), ("Mediana", "n"), ("Máximo", "n")], tab)),
                   prose(f"El gráfico deja mal parados dos relatos. **«Quien más manda, más cobra»**: una secretaría de Estado cobra {eur(d.now['kinds']['secretarios']['median'])} en mediana, y el ministro que la dirige, {eur(d.now['minister'])}. "
                         f"**«Cobran como cualquiera»**: el puesto peor pagado de la lista, {eur(min(p['eur'] for p in d.here))}, equivale a {num(min(p['eur'] for p in d.here) / d.wage, 1)} sueldos medios."), id="todos")


def ladder(d: Data) -> str:
    o = d.offices
    best = lambda kind: max((p for p in d.full if p["kind"] == kind), key=lambda p: p["eur"])  # noqa: E731
    regions = sorted(r["eur"] for r in o["autonomias"].values())
    senator, deputy = sum(d.chamber("senado")) * 14, sum(d.chamber("congreso")) * 14
    top = max(o["autonomias"].values(), key=lambda r: r["eur"])
    head = {s: (d.month(s, "Asignación constitucional") + d.month(s, "Presidencia de la cámara")) * 14 for s in ("senado", "congreso")}
    rows = [("El rey", o["casa-real"]["El rey"]["eur"], "2026"), ("Presidencia de la SEPI", best("organismos")["eur"], "2025, el puesto mejor pagado de la lista"),
            ("Dirección de Fremap", best("mutuas")["eur"], "2025, la mutua que más paga"), ("Presidencia del Congreso", head["congreso"], "2026, con 14 pagas y sin la indemnización"),
            ("Presidencia del Senado", head["senado"], "2026, sin la indemnización"), (f"Presidencia de {top['office']}", top["eur"], "2026, la autonomía que más paga"),
            ("Secretaría de Estado", d.now["kinds"]["secretarios"]["median"], "2025, mediana"), ("Dirección general", d.now["kinds"]["direcciones"]["median"], "2025, mediana"),
            ("Presidente del Gobierno", d.boss, "2025"), ("Presidencia autonómica", statistics.median(regions), "2026, mediana de las 17"), ("Ministro o ministra", d.now["minister"], "2025, sin trienios"),
            ("Senador de fuera de Madrid", senator, "2026, con la indemnización"), ("Diputado de fuera de Madrid", deputy, "2026, con 14 pagas y la indemnización"), ("Sueldo medio en España", d.wage, "2024"),
            ("Sueldo mediano en España", d.median_wage, "2024, la mitad de los asalariados cobra menos")]
    rows.sort(key=lambda r: -r[1])
    return section("La escalera de sueldos públicos", figure("escalera", f"Un diputado cobra {num(deputy / d.wage, 1)} sueldos medios; el presidente, {num(d.boss / d.wage, 1)}; la dirección de una gran mutua, {num(best('mutuas')['eur'] / d.wage, 1)}",
                   bars([(n, v, None, SERIES[1] if n.startswith("Sueldo") else SERIES[0] if n == "Presidente del Gobierno" else "#7fa3cc", note) for n, v, note in rows], eur),
                   dek="Euros brutos al año. Bajo cada puesto, el año de la cifra.", source=f"{d.list} [Senado]({SENATE}), [Congreso]({CONGRESS}), [Casa Real]({o['casa-real']['El rey']['url']}), boletines autonómicos e [INE]({WAGES}).",
                   table_html=table(["Puesto", ("Al año", "n"), ("Sueldos medios", "n"), "Año"], [[n, eur(v), num(v / d.wage, 1), note] for n, v, note in rows]),
                   notes="La web del Congreso da las cuantías por mes y no dice cuántas pagas son. Calculamos con 14, las que cobra el Senado."), id="escalera")


def holes(d: Data) -> str:
    miss = [(y["year"], [m for m in y["missing"] if not m.startswith("Presidencia")]) for y in d.j["years"]]
    late = max(n["longest"] or 0 for n in d.j["notices"])
    hidden = [r["date"] for p in d.people for r in p["rows"] if r["notice"] == "BOE-A-2018-13218" and p["led"] == "Rajoy" and not r["left"]]
    assert min(hidden) == "2014-09" and max(hidden) == "2018-03-08"
    return section("Lo que no se puede saber", bullets([
        "**Cuánto cobró el presidente en 2019 y 2020.** La lista oficial de esos dos años no trae a nadie de Presidencia del Gobierno. Tampoco están los titulares de " + join([f"{join(ms)} en {y}" for y, ms in miss if ms]) + ".",
        f"**Si los ministros cobran, además, del Congreso.** Un ciudadano preguntó si Sánchez y cuatro ministros habían renunciado a la indemnización de diputado. La Mesa [se negó a decirlo]({RULING}) el 14 de abril de 2026.",
        "**Quién cobra ahora por haber dejado un alto cargo.** El [registro de indemnizaciones](/sueldos-politicos/al-dejar-el-cargo/) no se actualiza desde el 17 de marzo de 2025.",
        f"**Qué tenían los ministros que Rajoy nombró desde septiembre de 2014, mientras lo fueron.** El BOE no publicó ninguna declaración de bienes en cuatro años. Una esperó [{num(late)} meses](/sueldos-politicos/patrimonio-ministros/#cuatro-anos).",
        "**Los sueldos de 2026 del Gobierno.** El portal publica los de cada año a comienzos del siguiente."]), id="agujeros")


def global_share(d: Data, year: int) -> float:
    """Change of the president's pay since a year, prices taken out, in %."""
    return share(d.boss, d.real(d.law[year]["president"], year))


def hub(d: Data) -> Page:
    dep, untaxed = d.chamber("congreso")
    over = 100 * len(d.above_here) / len(d.here)
    tiles = stats([("Presidente del Gobierno", eur(d.boss), f"brutos en {d.year}"), ("Diputado de fuera de Madrid", f"{eur(dep + untaxed)} al mes", f"{eur(untaxed)} no pagan impuestos"),
                   ("Cobran más que el presidente", pct(over, 0), f"{num(len(d.above_here))} de {num(len(d.here))} altos cargos con puesto en España"), ("Sueldo medio en España", eur(d.wage), "brutos al año, en 2024")])
    regions = sorted(d.offices["autonomias"].values(), key=lambda r: -r["eur"])
    b, boss23 = d.bonus["secretarios"], d.years[d.j["bonus"]["last"]]["president"]
    assert b["fixed"] < boss23
    found = section("Lo que hemos encontrado", bullets([
        f"**El presidente cobra menos que el {pct(over, 0)} de los altos cargos.** Son {num(len(d.above_here))} de {num(len(d.here))} puestos en España. [Ver la lista](/{BASE}cobran-mas-que-el-presidente/).",
        f"**La diferencia sale de un plus que reparte cada ministro.** Sin él, una secretaría de Estado habría cobrado {eur(b['fixed'])} en {d.j['bonus']['last']}, menos que el presidente. Con él cobró {eur(b['total'])}. [Cómo se reparte](/{BASE}cobran-mas-que-el-presidente/#por-que).",
        f"**El presidente ganaba {num(d.times(1990), 1)} sueldos medios en 1990 y {num(d.times(d.year), 1)} en {d.year}.** Descontados los precios, cobra un {pct(-global_share(d, 1990), 0)} menos. [La serie desde 1986](/{BASE}presidente-del-gobierno/#evolucion).",
        f"**El {pct(100 * untaxed / (dep + untaxed), 0)} de lo que cobra un diputado de fuera de Madrid no paga impuestos.** Y el Congreso no dice [quién renuncia a esa parte](/{BASE}diputados-y-senadores/#no-se-publica).",
        f"**El patrimonio de los ministros estuvo cuatro años sin publicarse.** Las declaraciones de 2014 a 2018 salieron [de golpe y como imágenes](/{BASE}patrimonio-ministros/#cuatro-anos)."]), id="hallazgos")
    more = section("Cada sueldo, con su fuente", cards([
        ("presidente-del-gobierno", "Presidente y ministros", f"El presidente cobró {eur(d.boss)} en 2025. Qué cobró cada ministro y qué ganan sus iguales en Europa."),
        ("diputados-y-senadores", "Diputados y senadores", f"{eur(dep)} al mes, más {eur(untaxed)} que no tributan. Complementos por cada cargo."),
        ("presidentes-autonomicos", "Presidentes autonómicos", f"De {eur(regions[-1]['eur'])} a {eur(regions[0]['eur'])} al año. Los 17, con su boletín oficial."),
        ("cobran-mas-que-el-presidente", "Quién cobra más que el presidente", f"La lista de los {num(len(d.above))} puestos de 2025, con buscador."),
        ("al-dejar-el-cargo", "Al dejar el cargo", f"El 80 % del sueldo hasta dos años: {num(len(d.j['leaving']))} casos, con lo que cobró cada uno."),
        ("patrimonio-ministros", "Patrimonio de los ministros", f"Lo que {num(len(d.declared))} miembros del Gobierno declararon tener y deber desde 2009."),
        ("/municipios/sueldos-alcaldes/", "Alcaldes y alcaldesas", "Lo que cobra cada alcaldía de España, pueblo a pueblo.")]), id="paginas")
    faq_html, faq_ld = faq([
        ("¿Cuánto cobra el presidente del Gobierno?", f"{eur(d.boss)} brutos en 2025, según el Portal de la Transparencia. Son {num(d.boss / d.wage, 1)} veces el sueldo medio de 2024."),
        ("¿Cuánto cobra un ministro?", f"{eur(d.now['minister'])} brutos en 2025. Una vicepresidencia, unos {eur(round(min(m['eur'] for m in d.ministers if m['post'].startswith('Vicepresid')), -2))}. Quien es funcionario suma trienios: la ministra de Defensa llegó a {eur(d.ministers[0]['eur'])}."),
        ("¿Cuánto cobra un diputado?", f"En 2026, {eur(dep, 2)} al mes. Si no es de Madrid suma {eur(untaxed, 2)} al mes para gastos, que no pagan impuestos; si es de Madrid, {eur(d.chamber('congreso', 'Madrid')[1], 2)}."),
        ("¿Cuánto cobra el rey?", f"{eur(d.offices['casa-real']['El rey']['eur'])} brutos en 2026. La reina Letizia, {eur(d.offices['casa-real']['La reina Letizia']['eur'])}, y la reina Sofía, {eur(d.offices['casa-real']['La reina Sofía']['eur'])}."),
        ("¿Qué político cobra más en España?", f"De los cargos electos de esta página, y por lo que cobra cada mes, la presidencia del Congreso: {eur(d.month('congreso', 'Asignación constitucional') + d.month('congreso', 'Presidencia de la cámara'))}, más la indemnización. Entre los puestos de designación, la presidencia de la SEPI, con {eur(d.above[0]['eur'])} al año.")])
    limits = section("Qué cuentan estas cifras y qué no", bullets([
        "**Son sueldos brutos.** Lo que llega a la cuenta depende de cada persona y de su IRPF.",
        "**Ni casa, ni coche, ni escolta.** La Moncloa como vivienda, los coches oficiales o las dietas no están en la lista.",
        "**La lista del Estado no lleva nombres.** Solo ponemos nombre a los miembros del Gobierno, a los presidentes autonómicos y a quien el propio portal nombra en su registro de indemnizaciones.",
        "**Las embajadas van aparte.** En 2020 y 2021 la lista les daba más del doble que en los demás años, y no explica por qué.",
        "**Cobrar más que el presidente no es una falta.** Es una comparación con el sueldo de quien dirige el Gobierno."]), id="limites")
    path = "/datos/sueldos/"
    return Page(path=BASE, title="Cuánto cobran los políticos en España en 2026", h1="Cuánto cobran los políticos en España, cargo por cargo", crumb="Sueldos de los políticos", crumbs=[], eyebrow="Sueldos y patrimonio",
                description=f"Presidente, ministros, diputados, senadores, los 17 presidentes autonómicos y {num(len(d.posts))} altos cargos: sueldo oficial, indemnización al irse y patrimonio declarado.",
                dek="El presidente del Gobierno cobra menos que casi todos los altos cargos del Estado. Aquí está cada sueldo, con el documento oficial de donde sale.",
                links=[("Lo que hemos encontrado", "#hallazgos"), ("Los altos cargos", "#todos"), ("La escalera", "#escalera"), ("Lo que no se sabe", "#agujeros"), ("Preguntas", "#preguntas")], kind="article", published=PUBLISHED,
                ld=[faq_ld, dataset_ld(f"/{BASE}", "Sueldos, indemnizaciones y patrimonio declarado de los políticos en España", f"Retribuciones de {num(sum(y['lines'] for y in d.j['years']))} puestos de alto cargo desde 2013, sueldos de parlamentarios y presidentes autonómicos, indemnizaciones por cese y declaraciones de bienes de {num(len(d.declared))} miembros del Gobierno desde 2009.",
                                       [(f"{path}{n}.csv", n.replace("_", " ").capitalize()) for n in ("altos_cargos", "sueldos_por_ley", "plus_altos_cargos", "cargos_electos", "indemnizaciones", "patrimonio_gobierno", "jefes_de_gobierno")], [("Portal de la Transparencia", LIST), ("Boletín Oficial del Estado", "https://www.boe.es/")])],
                body=tiles + found + strip(d) + ladder(d) + more + holes(d) + limits + faq_html + downloads()
                + section("Fuentes", sources([("Retribuciones de altos cargos, Portal de la Transparencia", LIST, f"actualizado el 19 de enero de 2026, descarga del {d.retrieved}"), ("Régimen económico de los diputados, Congreso", CONGRESS, "cuantías de 2026; copia de archive.org, porque el Congreso bloquea las descargas automáticas"),
                                              ("Régimen económico de los senadores, Senado", SENATE, "cuantías de 2026"), ("Retribuciones de la Familia Real, Casa Real", d.offices["casa-real"]["El rey"]["url"], "2026"),
                                              ("Encuesta de Estructura Salarial, INE", WAGES, "sueldo medio y mediano de 2024"), ("Resolución de la Mesa del Congreso 2025/111", RULING, "14 de abril de 2026")]), id="fuentes"))


# --- president and ministers ------------------------------------------------------------------------------------------

def over_time(d: Data) -> str:
    years = range(min(d.law), d.year + 1)
    listed = {y["year"]: (y["kinds"].get("secretarios") or {}).get("median") for y in d.j["years"]}
    state = {y: (d.law[y]["secretary"] if y in d.law else None) or listed.get(y) for y in years}
    real = lambda v, y: d.real(v, y) if v else None  # noqa: E731
    boss = {y: d.law[y]["president"] if y in d.law else None for y in years}
    chart = lines([{"name": "Secretaría de Estado", "color": SERIES[2], "points": [(y, real(state[y], y)) for y in years]},
                   {"name": "Presidente", "color": SERIES[0], "points": [(y, real(boss[y], y)) for y in years]},
                   {"name": "Sueldo medio", "color": SERIES[1], "points": [(y, real(d.fulltime.get(y), y)) for y in years]}], eur)
    who = lambda y: next(n for since, n in reversed(GOVERNED) if since <= y)  # noqa: E731
    tab = []
    for y in reversed(years):
        r = d.law.get(y)
        doc = link(ACT + r["law"], "ley") if r and r["law"] else link(LIST, "lista del portal") if r else "sin ley ni dato"
        tab.append([str(y), who(y), eur(boss[y], 2) if boss[y] else DASH, eur(real(boss[y], y)) if boss[y] else DASH, num(boss[y] / d.fulltime[y], 1) if boss[y] and y in d.fulltime else DASH,
                    eur(r["minister"], 2) if r else DASH, eur(state[y]) if state[y] else DASH, doc])
    since = {y: global_share(d, y) for y in (1990, 2009, 2013)}
    wage = share(d.fulltime[d.year], d.real(d.fulltime[1990], 1990))
    ratio = {y: share(listed[y], d.law[y]["president"]) for y in (2013, d.year)}
    assert d.law[1997]["secretary"] < d.law[1997]["president"] and d.law[1998]["secretary"] is None and all(v < 0 for v in since.values()) and wage > 0
    return section("Cuánto ha cambiado desde 1986", figure("evolucion", f"En 1990 el presidente cobraba {num(d.times(1990), 1)} sueldos medios; en {d.year}, {num(d.times(d.year), 1)}", chart,
                   dek=f"Euros de {d.year}, brutos al año, descontada la subida de los precios. Donde se corta la línea no hay dato.",
                   source=f"presidente y ministros, leyes de presupuestos del Estado desde 1986 (enlazadas en la tabla) y, en 2024 y 2025, la [lista del portal]({LIST}). Secretarías de Estado: la ley hasta 1997 y, desde 2013, la mediana de la lista. Precios: [INE]({PRICES}). Sueldo medio a jornada completa: [OCDE]({OECD}).",
                   table_html=table(["Año", "Gobernaba", ("Presidente", "n"), (f"En euros de {d.year}", "n"), ("Sueldos medios", "n"), ("Ministro", "n"), ("Secretaría de Estado", "n"), "Fuente"], tab, sort=False, raw=(7,)),
                   notes="El INE publica su índice de precios desde 2002; hacia atrás lo encadenamos con sus propias tasas de cada mes. Hasta 2001 las leyes van en pesetas: 166,386 por euro."),
                   prose(f"Lo fija cada año la ley de presupuestos. Descontados los precios, el de {d.year} es un {pct(-since[1990], 0)} menor que el de 1990, un {pct(-since[2009], 0)} menor que el de 2009 y un {pct(-since[2013], 0)} menor que el de 2013. En ese tiempo, el sueldo medio a jornada completa ha subido un {pct(wage, 0)} desde 1990.",
                         f"**Los cargos que van justo debajo han hecho el camino contrario.** Hasta 1997 la ley pagaba menos a una secretaría de Estado ({eur(d.law[1997]['secretary'])}) que al presidente ({eur(d.law[1997]['president'])}). En 1998 la sacó de esa lista y le sumó un plus que reparte cada ministro. En 2013, primer año con datos, ya cobraba un {pct(ratio[2013], 0)} más que él; en {d.year}, un {pct(ratio[d.year], 0)}. [Cómo funciona ese plus](/{BASE}cobran-mas-que-el-presidente/#por-que).",
                         f"**Una bajada y un hueco.** En junio de 2010 un [decreto]({ACT}BOE-A-2010-8228) recortó el sueldo del presidente un 15 %. En 2019 y 2020 no hubo ley de presupuestos, y la lista oficial de esos años no trae a nadie de Presidencia del Gobierno."), id="evolucion-1986")


def cabinet(d: Data) -> str:
    ms = d.ministers
    rows = [[f"{esc(join(m['names']))}<small>{esc(m['post'])}</small>", (eur(m["eur"], 2), m["eur"]), str(m["seniority"] or DASH), "parte del año" if m["part"] else ""] for m in ms]
    over = [m for m in ms if m["eur"] > d.boss]
    low = min((m for m in ms if not m["part"]), key=lambda m: m["eur"])
    assert low["names"] == ["Óscar Puente"] and low["eur"] < d.now["minister"] - 5000
    return section(f"Cuánto cobró cada ministro en {d.year}", prose(f"El sueldo base es el mismo para todos: {eur(d.now['minister'], 2)}. Lo que cambia son la vicepresidencia y los trienios, el plus de antigüedad de quien ya era funcionario. Con ellos, {join([m['names'][0] for m in over])} cobraron más que el presidente.",
                                                                   f"A {low['names'][0]} la lista le pone {eur(low['eur'], 2)}, menos que el sueldo base, y no dice por qué."),
                   table(["Ministro o ministra", (f"Bruto en {d.year}", "n"), ("Trienios", "n"), "Nota"], rows, raw=(0,),
                         limit_note=f"El portal publica el puesto, sin nombre. El nombre sale de la [composición de los gobiernos]({CABINETS}) de La Moncloa. {d.list}"), id="ministros")


def allowance(d: Data) -> str:
    m = d.chamber("congreso", "Madrid")[1]
    o = d.chamber("congreso")[1]
    return section("Lo que la cifra oficial no incluye", prose(
        f"Quien además es diputado o senador no cobra dos sueldos. Pero puede cobrar la indemnización por gastos de su cámara, y el propio portal lo avisa. En el Congreso son {eur(m, 2)} al mes para los elegidos por Madrid, como Pedro Sánchez, y {eur(o, 2)} para los demás. No paga impuestos.",
        f"En diciembre de 2025 un ciudadano preguntó si Pedro Sánchez, María Jesús Montero, Yolanda Díaz, Félix Bolaños y Óscar Puente habían renunciado a ella. La Mesa del Congreso [rechazó contestar]({RULING}) el 14 de abril de 2026: dice que identificar a los diputados «no es un dato necesario» para controlar el gasto, y que la cámara «nunca ha facilitado información económica relativa a diputados de forma individualizada».",
        "La lista tampoco cuenta la vivienda en La Moncloa, los coches ni la seguridad."), id="fuera-de-la-cifra")


def abroad(d: Data) -> str:
    e = d.j["wages"]["europe"]
    codes = {"Portugal": "PT", "Francia": "FR", "Países Bajos": "NL", "Irlanda": "IE", "Alemania": "DE", "Austria": "AT"}
    rows = [("España", d.boss, d.boss / e["ES"]["2025"], "2025", "")]
    for name, code in codes.items():
        r = d.offices["europa"][name]
        year = str(min(r["year"], 2025))
        rows.append((name, r["eur"], r["eur"] / e[code][year] if code in e else None, str(r["year"]), r["url"]))
    rows.sort(key=lambda r: -r[1])
    low = [r for r in rows if r[2]]
    es = next(r for r in rows if r[0] == "España")
    de = next(r for r in rows if r[0] == "Alemania")
    chart = bars([(n, v, None, SERIES[0] if n == "España" else "#7fa3cc", f"{num(m, 1)} sueldos medios de su país" if m else "sin dato de sueldo medio en Eurostat") for n, v, m, y, u in rows], eur)
    assert es[1] == min(r[1] for r in rows) and es[2] == min(r[2] for r in low)
    return section("Qué cobran sus iguales en Europa", figure("europa", f"El presidente español es el que menos cobra de siete países: {num(es[2], 1)} sueldos medios, frente a los {num(de[2], 1)} del canciller alemán", chart,
                   dek="Sueldo bruto anual del jefe del Gobierno. En Francia, el del presidente de la República.",
                   source="documentos oficiales de cada país, enlazados en la tabla. Sueldo medio a jornada completa: [Eurostat](" + EUROSTAT + ").",
                   table_html=table(["País", ("Al año", "n"), ("Sueldos medios", "n"), "Año", "Nota", "Fuente"], [[n, eur(v), num(m, 2) if m else DASH, y, d.offices["europa"][n]["note"] if u else "", link(u, "documento") if u else link(LIST, "portal")] for n, v, m, y, u in rows], raw=(5,)),
                   notes="En Portugal, Austria, Alemania y Francia el documento da la cuantía de un mes y la multiplicamos por 12. Portugal y Austria pagan además pagas extra, así que allí la distancia es mayor."),
                   prose("Son siete países con un documento oficial fácil de comprobar, no toda la Unión Europea. Ninguna cifra incluye vivienda, dietas ni pensión."), id="europa")


def president(d: Data) -> Page:
    old = lambda y: eur(d.law[y]["president"], 2)  # noqa: E731
    faq_html, faq_ld = faq([
        ("¿Cuánto cobra Pedro Sánchez al mes?", f"{eur(d.boss, 2)} brutos en {d.year}. Entre 12 meses son {eur(d.boss / 12)} al mes."),
        ("¿Cuánto cobraban Rajoy, Zapatero y Aznar?", f"Mariano Rajoy, {old(2017)} en 2017, su último año completo. José Luis Rodríguez Zapatero, {old(2009)} en 2009 y {old(2011)} en 2011, tras el recorte. José María Aznar, {old(2003)} en 2003. En euros de {d.year} serían {eur(d.real(d.law[2017]['president'], 2017))}, {eur(d.real(d.law[2009]['president'], 2009))}, {eur(d.real(d.law[2011]['president'], 2011))} y {eur(d.real(d.law[2003]['president'], 2003))}."),
        ("¿Cuánto cobrará en 2026?", "Todavía no se sabe. El portal publica los sueldos de cada año en enero del siguiente."),
        ("¿Quién cobra más, un ministro o un secretario de Estado?", f"El secretario de Estado: {eur(d.now['kinds']['secretarios']['median'])} de mediana en 2025, frente a {eur(d.now['minister'])}."),
        ("¿Cuánto cobra un expresidente o un exministro?", "Al salir, el 80 % de su sueldo durante un máximo de dos años, y solo mientras no tenga otro ingreso. Los casos publicados están en [Al dejar el cargo](/sueldos-politicos/al-dejar-el-cargo/).")])
    tiles = stats([("Presidente", eur(d.boss), f"brutos en {d.year}"), ("Un ministro", eur(d.now["minister"]), "brutos, sin trienios"), ("En sueldos medios", num(d.times(d.year), 1), f"a jornada completa; en 1990 eran {num(d.times(1990), 1)}"),
                   ("Frente a 2009", pct(global_share(d, 2009), 0), "descontados los precios")])
    return Page(path=f"{BASE}presidente-del-gobierno/", title="Cuánto cobra el presidente del Gobierno y cada ministro", h1=f"El presidente del Gobierno cobra {eur(d.boss)} al año; un ministro, {eur(d.now['minister'])}", crumb="Presidente y ministros", crumbs=CRUMBS, eyebrow="Sueldos",
                description=f"Sueldo oficial de Pedro Sánchez y de cada ministro en 2025, la serie del presidente año a año desde 1986 y qué cobran los jefes de Gobierno de otros seis países.",
                dek=f"Son cifras brutas de {d.year}, las últimas publicadas. Los sueldos de 2026 saldrán a comienzos de 2027.", links=[("Desde 1986", "#evolucion"), ("Cada ministro", "#ministros"), ("Lo que no incluye", "#fuera-de-la-cifra"), ("En Europa", "#europa")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + over_time(d) + cabinet(d) + allowance(d) + abroad(d) + faq_html + downloads()
                + section("Fuentes", sources([("Retribuciones de altos cargos, Portal de la Transparencia", LIST, f"listas de 2013 a 2025, descarga del {d.retrieved}"), ("Leyes de presupuestos del Estado, BOE", ACT + "BOE-A-2022-22128", "la última, la de 2023; las demás, enlazadas en la tabla"), ("Composición de los gobiernos, La Moncloa", CABINETS, "quién ocupaba cada ministerio"), ("Resolución de la Mesa del Congreso 2025/111", RULING, "14 de abril de 2026"),
                                              ("Índice de Precios de Consumo, INE", PRICES, "media anual"), ("Sueldo medio anual a jornada completa, OCDE", OECD, "euros corrientes, desde 1990"), ("Sueldo medio a jornada completa, Eurostat", EUROSTAT, "tabla nama_10_fte")]), id="fuentes"))


# --- Congress and Senate ----------------------------------------------------------------------------------------------

def parliament(d: Data) -> Page:
    c, s = d.offices["congreso"], d.offices["senado"]
    dep, out = d.chamber("congreso")
    inside = d.chamber("congreso", "Madrid")[1]
    sen, sout = d.chamber("senado")
    sin = d.chamber("senado", "Madrid")[1]
    share = 100 * out / (dep + out)
    tiles = stats([("Sueldo de un diputado", f"{eur(dep, 2)}", "al mes, y paga IRPF"), ("Indemnización", eur(out, 2), f"al mes si no es de Madrid, libre de impuestos; {eur(inside, 2)} si lo es"), ("Un senador", f"{eur(sen, 2)}", f"al mes, más {eur(sout, 2)} o {eur(sin, 2)}"),
                   ("Presidencia del Congreso", eur(dep + c["Presidencia de la cámara"]["month"], 2), "al mes, más la indemnización")])
    color = [SERIES[0], SERIES[1]]
    rows = [("Diputado de fuera de Madrid", dep, out), ("Diputado por Madrid", dep, inside), ("Senador de fuera de Madrid", sen, sout), ("Senador por Madrid", sen, sin)]
    parts = figure("sin-impuestos", f"El {pct(share, 0)} de lo que cobra un diputado de fuera de Madrid no paga impuestos", kit.stacked([(n, [a, b]) for n, a, b in rows], ["Sueldo, paga IRPF", "Indemnización, no paga"], color),
                   dek="Reparto de lo que cobra cada mes un parlamentario sin otros cargos, en 2026.", source=f"[Congreso]({CONGRESS}) y [Senado]({SENATE}), descarga del {d.retrieved}. La del Congreso, por una copia de archive.org: su web bloquea las descargas automáticas.",
                   table_html=table(["Parlamentario", ("Sueldo al mes", "n"), ("Indemnización al mes", "n"), ("Total al mes", "n"), ("Total al año, con 14 pagas", "n")], [[n, eur(a, 2), eur(b, 2), eur(a + b, 2), eur((a + b) * 14)] for n, a, b in rows]))
    yearly = section("Cuánto es al año", prose(
        f"El Senado paga las dos cosas en 14 pagas: {eur((sen + sout) * 14)} al año para un senador de fuera de Madrid y {eur((sen + sin) * 14)} para uno de Madrid. La página del Congreso da la cifra del mes y no dice cuántas pagas son. Con 14 serían {eur((dep + out) * 14)} y {eur((dep + inside) * 14)}; con 12, {eur((dep + out) * 12)} y {eur((dep + inside) * 12)}.",
        f"Con 14 pagas, el diputado de fuera de Madrid cobra {num((dep + out) * 14 / d.wage, 1)} veces el sueldo medio en España y {num((dep + out) * 14 / d.median_wage, 1)} veces el sueldo mediano, el que deja a la mitad de los asalariados a cada lado."), id="al-ano")
    order = [k for k in c if k not in ("Asignación constitucional", "Indemnización fuera de Madrid", "Indemnización de Madrid")]
    extra = section("Los pluses por cargo", prose("Casi todos los parlamentarios con un puesto en la Mesa, en un grupo o en una comisión cobran un complemento. Se suma al sueldo y también paga IRPF."),
                    table(["Cargo", ("Congreso, al mes", "n"), ("Senado, al mes", "n")], [[k, f"+{eur(c[k]['month'], 2)}", f"+{eur(s[k]['month'], 2)}"] for k in order], sort=False,
                          limit_note="Suma de los conceptos que cada cámara paga al cargo: complemento, gastos de representación y gastos de libre disposición. En el Congreso no se acumulan los de un mismo grupo. En el Senado son incompatibles entre sí, salvo los de la presidencia de la cámara y las portavocías de grupo."), id="complementos")
    other = section("Qué más pagan las cámaras", bullets([
        "**Viajes.** Avión, tren, barco o coche. Si usan el suyo, 0,26 € por kilómetro, más peajes.", "**Taxi en Madrid.** Una tarjeta de hasta 3.000 € al año para quien no tiene coche oficial.",
        "**Dietas de viaje oficial.** 150 € al día en el extranjero y 120 € en España. No las hay por ir al Pleno o a una comisión.", "**Móvil y tableta.**",
        "**Dinero para los grupos.** En el Congreso, 30.346,72 € al mes por grupo y 1.746,16 € al mes por cada diputado. Lo reciben los grupos, no los diputados."]), id="otros")
    dark = section("El Congreso no dice cuánto cobra cada uno", prose(
        f"La cámara publica las tarifas, no lo que recibe cada persona. Lo explicó su Mesa el [14 de abril de 2026]({RULING}): conocer la identidad de los diputados «no es un dato necesario a efectos del control del gasto público de la Cámara en esta materia».",
        "La pregunta que rechazó era si el presidente y cuatro ministros habían renunciado a la indemnización, que se paga «por su condición de parlamentarios» y «diferenciada según la circunscripción». El Estado sí tiene que publicar el sueldo de cada alto cargo: se lo exige la ley. El Congreso contesta que él «goza de plena autonomía a la hora de determinar el modo de publicación de las retribuciones de los Diputados»."), id="no-se-publica")
    faq_html, faq_ld = faq([
        ("¿Cuánto cobra un diputado al mes?", f"{eur(dep, 2)} brutos en 2026, más una indemnización de {eur(out, 2)} si fue elegido fuera de Madrid o de {eur(inside, 2)} si lo fue por Madrid."),
        ("¿Por qué una parte no paga impuestos?", "Porque la ley del IRPF, en su artículo 17.2 b), deja fuera las cantidades que las cámaras dan a los parlamentarios para gastos de viaje y desplazamiento."),
        ("¿Cuánto cobra un senador?", f"{eur(sen, 2)} al mes en 14 pagas, más {eur(sout, 2)} de indemnización, o {eur(sin, 2)} si es de Madrid."),
        ("¿Cuánto cobra la presidencia del Congreso?", f"{eur(dep + c['Presidencia de la cámara']['month'], 2)} al mes en 2026, más la indemnización. La del Senado, {eur(sen + s['Presidencia de la cámara']['month'], 2)}."),
        ("¿Tienen que justificar la indemnización?", "Las páginas de las cámaras la describen como una cantidad fija al mes para cubrir gastos. No mencionan que haya que presentar facturas.")])
    return Page(path=f"{BASE}diputados-y-senadores/", title="Cuánto cobra un diputado y un senador en 2026", h1=f"Un diputado cobra {eur(dep)} al mes, y si no es de Madrid otros {eur(out)} sin impuestos", crumb="Diputados y senadores", crumbs=CRUMBS, eyebrow="Sueldos",
                description=f"Sueldo de 2026 en el Congreso y el Senado: asignación, indemnización libre de impuestos, complementos de portavoces, comisiones y Mesa, taxi, viajes y dietas.",
                dek="Todos los diputados tienen el mismo sueldo base. Lo que cambia es de dónde vienen y qué cargos suman.", links=[("Sin impuestos", "#sin-impuestos"), ("Al año", "#al-ano"), ("Pluses", "#complementos"), ("Lo que no se publica", "#no-se-publica")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + section("Qué parte paga impuestos", parts) + yearly + extra + other + dark + faq_html + downloads()
                + section("Fuentes", sources([("Régimen económico y ayudas de los miembros de la Cámara, Congreso", CONGRESS, "actualizado el 1 de diciembre de 2026"), ("Régimen económico de los senadores, Senado", SENATE, f"descarga del {d.retrieved}"), ("Resolución de la Mesa del Congreso 2025/111", RULING, "14 de abril de 2026"), ("Encuesta de Estructura Salarial, INE", WAGES, "2024")]), id="fuentes"))


# --- regional presidents ----------------------------------------------------------------------------------------------

INE_NAMES = {"Asturias": "Asturias, Principado de", "Islas Baleares": "Balears, Illes", "Castilla-La Mancha": "Castilla - La Mancha", "Comunidad Valenciana": "Comunitat Valenciana", "Comunidad de Madrid": "Madrid, Comunidad de", "Región de Murcia": "Murcia, Región de",
             "Navarra": "Navarra, Comunidad Foral de", "La Rioja": "Rioja, La"}


def regions(d: Data) -> Page:
    local = d.j["wages"]["regions"]
    rs = [r | {"wage": local[INE_NAMES.get(r["office"], r["office"])]} for r in d.offices["autonomias"].values()]
    rs.sort(key=lambda r: -r["eur"])
    top, low = rs[0], rs[-1]
    over = [r for r in rs if r["eur"] > d.boss]
    ratio = sorted(rs, key=lambda r: -r["eur"] / r["wage"])
    short = lambda name: name.replace("Comunidad de ", "").replace("Comunidad ", "C. ").replace("Región de ", "").replace("Islas ", "")  # noqa: E731
    chart = bars([(f"{r['office']}", r["eur"], None, "#7fa3cc" if r["eur"] <= d.boss else SERIES[0], r["holder"]) for r in rs], eur, ref=("presidente del Gobierno, 2025", d.boss))
    main = section("Los 17, de más a menos", figure("sueldos", f"{over[0]['office']}, {over[1]['office']} y {short(over[2]['office'])} pagan a su presidente más que el Estado al suyo", chart,
                   dek="Sueldo bruto anual del cargo, sin trienios personales. El último publicado: 2026 en la mayoría.", source="ley de presupuestos, boletín oficial o portal de transparencia de cada comunidad, enlazados en la tabla de abajo.",
                   notes="La cifra del presidente del Gobierno es de 2025; las autonómicas, casi todas de 2026."), id="sueldos")
    tab = [[f"{esc(r['office'])}<small>{link('https://www.boe.es/buscar/doc.php?id=' + r['decree'], r['holder'])}</small>", (eur(r["eur"], 2), r["eur"]), str(r["year"]), (num(r["eur"] / r["wage"], 1), r["eur"] / r["wage"]), f"{link(r['url'], r['doc'])}{'<small>' + esc(r['note']) + '</small>' if r['note'] else ''}"] for r in rs]
    whole = section("Quién, cuánto y dónde lo pone", table(["Comunidad y presidente", ("Al año", "n"), "Año", ("Sueldos medios", "n"), "Documento"], tab, raw=(0, 4),
                    limit_note=f"El nombre enlaza a su nombramiento en el BOE. Sueldos medios: cuántas veces el sueldo medio de su propia comunidad en 2024 ([INE]({WAGES}))."), id="tabla")
    dots = scatter([{"x": r["wage"], "y": r["eur"], "name": short(r["office"]), "label": 1, "color": SERIES[0]} for r in rs], xlabel="Sueldo medio en la comunidad, 2024 (euros al año)", ylabel="Sueldo de la presidencia (euros al año)", xfmt=eur, yfmt=eur, yref=("Presidente del Gobierno", d.boss))
    rich = sorted(rs, key=lambda r: -r["wage"])
    nav, last = rich[2], rich[-1]
    assert nav["office"] == "Navarra" and last["office"] == "Extremadura" and last["eur"] > nav["eur"] and all(r in over for r in rich[:2])
    cross = section("¿Cobran más donde se gana más?", figure("cruce", f"En {ratio[0]['office']} la presidencia cobra {num(ratio[0]['eur'] / ratio[0]['wage'], 1)} sueldos medios de su comunidad; en {ratio[-1]['office']}, {num(ratio[-1]['eur'] / ratio[-1]['wage'], 1)}", dots,
                    dek="Cada punto es una comunidad: a la derecha, sueldos medios más altos; arriba, presidentes mejor pagados.", source=f"los documentos de la tabla e [INE]({WAGES}).",
                    table_html=table(["Comunidad", ("Presidencia", "n"), ("Sueldo medio, 2024", "n"), ("Veces", "n")], [[r["office"], eur(r["eur"]), eur(r["wage"]), num(r["eur"] / r["wage"], 2)] for r in ratio])),
                    prose(f"No siempre. {rich[0]['office']} y {short(rich[1]['office'])} tienen los sueldos medios más altos y están entre las tres que más pagan a su presidencia. Pero en Navarra, la tercera en sueldos, la presidenta cobra {eur(nav['eur'])}: menos que la de Extremadura, donde el sueldo medio es el más bajo."), id="cruce")
    note = section("Dos casos que conviene leer despacio", bullets([
        "**Madrid.** La presidenta tiene el sueldo congelado, según el portal de la comunidad, y sus consejeros cobran 124.851,84 €: más que ella.",
        "**Murcia y Asturias.** El sueldo es el mismo para el presidente y para sus consejeros."]), id="casos")
    faq_html, faq_ld = faq([
        ("¿Qué presidente autonómico cobra más?", f"{top['holder']}, de {top['office']}: {eur(top['eur'], 2)} en {top['year']}."), ("¿Y cuál cobra menos?", f"{low['holder']}, de {low['office']}: {eur(low['eur'], 2)} en {low['year']}."),
        ("¿Cuánto cobra Isabel Díaz Ayuso?", f"{eur(next(r['eur'] for r in rs if r['office'] == 'Comunidad de Madrid'), 2)} brutos al año, según el portal de transparencia de Madrid."),
        ("¿Quién decide su sueldo?", "Cada comunidad, casi siempre en su ley anual de presupuestos.")])
    tiles = stats([("El más alto", eur(top["eur"]), top["office"]), ("El más bajo", eur(low["eur"]), low["office"]), ("La mitad cobra menos de", eur(statistics.median(r["eur"] for r in rs)), "la mediana de los 17"), ("Superan al presidente del Gobierno", num(len(over)), join([r["office"] for r in over]))])
    return Page(path=f"{BASE}presidentes-autonomicos/", title="Sueldo de los presidentes autonómicos: los 17, en 2026", h1=f"De {eur(top['eur'])} a {eur(low['eur'])}: lo que cobra cada presidente autonómico", crumb="Presidentes autonómicos", crumbs=CRUMBS, eyebrow="Sueldos",
                description="Cuánto cobran Illa, Pradales, Ayuso, Page, Moreno, Rueda y los demás presidentes autonómicos, con el boletín oficial de cada cifra y el sueldo medio de su comunidad.",
                dek="El más alto cobra casi el doble que el más bajo. Lo fija cada comunidad, casi siempre en su ley de presupuestos.", links=[("El orden", "#sueldos"), ("La tabla", "#tabla"), ("Frente al sueldo medio", "#cruce")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + main + whole + cross + note + faq_html + downloads() + section("Fuentes", sources([(r["office"], r["url"], r["doc"]) for r in rs] + [("Encuesta de Estructura Salarial, INE", WAGES, "sueldo medio por comunidad, 2024")]), id="fuentes"))


# --- posts paid more than the president -------------------------------------------------------------------------------

def why(d: Data) -> str:
    j = d.j["bonus"]
    last, b, first = j["last"], d.bonus, j["years"]["2013"]
    boss, minister = d.years[last]["president"], d.years[last]["minister"]
    se, su, dg = (b[k] for k in ("secretarios", "subsecretarias", "direcciones"))
    assert max(se["fixed"], su["fixed"], dg["fixed"]) < boss and min(r["fixed"] + r["bonus"] for r in (se, su, dg)) > boss
    top, low = j["ministries"][0], j["ministries"][-1]
    same = min(j["ministries"], key=lambda r: r[4] - r[3])
    assert "Transportes" in same[0] and same[4] - same[3] < 1
    act = f"{ACT}{j['law']}"
    rows = [("Presidente del Gobierno", [boss, 0]), ("Ministro o ministra", [minister, 0]), ("Secretaría de Estado", [se["fixed"], se["bonus"]]), ("Subsecretaría", [su["fixed"], su["bonus"]]), ("Dirección general", [dg["fixed"], dg["bonus"]])]
    short = lambda m: kit.cap(m.replace("Ministerio de la ", "").replace("Ministerio de ", "").replace("Ministerio del ", "").replace("Ministerio para la ", ""))  # noqa: E731
    split = figure("plus", f"Sin ese plus, una secretaría de Estado habría cobrado {eur(boss - se['fixed'])} menos que el presidente", kit.stacked(rows, ["Lo que fija la ley", "El plus del ministro"], ["#7fa3cc", SERIES[1]], eur, total=True),
                   dek=f"Euros brutos de {last}, sin contar la antigüedad. El plus es la mediana de los puestos de cada grupo que cobraron el año entero.",
                   source=f"[ley de presupuestos de {last}]({act}), artículo 21, y {d.list}",
                   table_html=table(["Puesto", ("Fija la ley", "n"), ("Plus, mediana", "n"), ("Plus, el menor", "n"), ("Plus, el mayor", "n"), ("Puestos", "n")],
                                    [[n, eur(p[0]), eur(p[1]) if p[1] else "0 €", *([eur(r["low"]), eur(r["high"]), num(r["n"])] if r else [DASH, DASH, DASH])] for (n, p), r in zip(rows, (None, None, se, su, dg))], sort=False),
                   notes=f"Los presupuestos de {last} son los últimos aprobados: para 2024 y 2025 no hay cuantías de ley con las que hacer la resta.")
    homes = figure("por-ministerio", f"El plus de una dirección general de Hacienda es un {pct(share(top[2], low[2]), 0)} mayor que el de una de Sanidad", bars([(short(m), med, None, None, f"{num(n)} direcciones, de {num(lo)} a {num(hi)} €") for m, n, med, lo, hi in j["ministries"]], eur),
                   dek=f"Mediana de {last} en los ministerios con tres o más direcciones generales comparables. Debajo, cuántas son y entre qué cifras se mueven.", source=f"cálculo propio con la [ley de presupuestos]({act}) y la [lista del portal]({LIST}). Puesto a puesto, en el [CSV](/datos/sueldos/plus_altos_cargos.csv).",
                   notes="No entran las direcciones de institutos, agencias y empresas, ni las de la Policía y la Guardia Civil: se pagan de otra forma.")
    (n, eq), (n0, eq0) = j["equal"][str(last)], j["equal"]["2013"]
    old = se["bonus"] / (first["secretarios"]["bonus"] * d.j["cpi"][str(last)] / d.j["cpi"]["2013"]) - 1
    assert abs(old) < .03 and "Hacienda" in top[0] and "Sanidad" in low[0]
    years = table(["Año", ("Secretaría de Estado: fija la ley", "n"), ("Plus, mediana", "n"), ("Dirección general: fija la ley", "n"), ("Plus, mediana", "n")],
                  [[y, eur(r["secretarios"]["fixed"]), eur(r["secretarios"]["bonus"]), eur(r["direcciones"]["fixed"]), eur(r["direcciones"]["bonus"])] for y, r in reversed(j["years"].items())], sort=False,
                  limit_note="Años con ley de presupuestos propia. Faltan 2015 y 2016, cuando se devolvió la paga extra retirada en 2012, y 2018, con el cambio de Gobierno.")
    return section("Por qué cobran más: un plus que reparte cada ministro",
                   prose(f"La [ley de presupuestos]({act}) fija lo que cobran el presidente y los ministros, sin más añadido que la antigüedad. A los cargos que van justo debajo les fija otra cantidad y les suma un «complemento de productividad» que «les asigne el titular del Departamento». Es decir, su ministro."),
                   split,
                   prose(f"**Según la ley, ese plus paga «el especial rendimiento, la actividad y dedicación extraordinarias».** En {last}, las {num(se['n'])} secretarías de Estado que cobraron el año entero recibieron todas entre {eur(se['low'])} y {eur(se['high'])}. En Transportes, las cuatro direcciones generales cobraron el mismo: {eur(same[2])}.",
                         f"En {num(eq)} de los {num(n)} ministerios comparables, la dirección general con más plus y la que menos no se separan ni un 5 %. En 2013 pasaba en {num(eq0)} de {num(n0)}."),
                   homes,
                   prose(f"**No es cosa de un Gobierno.** En 2013, con Rajoy, una secretaría de Estado recibía {eur(first['secretarios']['bonus'])} de plus; en {last}, con Sánchez, {eur(se['bonus'])}. Descontados los precios, es casi lo mismo.",
                         "**La lista oficial no separa esa parte.** Da un total por puesto. Hemos restado lo que fija la ley, con sus pagas extra, y la antigüedad de cada uno. Lo que queda es el plus."),
                   years, id="por-que")


def above(d: Data) -> Page:
    n, total = len(d.above), len(d.full) - 1
    ys = [y for y in d.j["years"]]
    parts = [(str(y["year"]), 100 * (y["above"] - y["above_abroad"]) / (y["full"] - y["abroad"] - (y["year"] != 2018)) if y["above"] else None) for y in ys]
    vals = [v for _, v in parts if v]
    chart = columns(parts, lambda v: pct(v, 0), every=1)
    always = section("No es de ahora", figure("desde-2013", f"Desde 2013, entre el {pct(min(vals), 0)} y el {pct(max(vals), 0)} de los altos cargos en España ha cobrado más que el presidente", chart,
                     dek="Parte de los puestos cobrados el año entero, sin embajadas, que superan el sueldo del presidente de ese año.", source=d.list, notes="De 2019 y 2020 no hay cifra: la lista oficial no trae el sueldo del presidente. En 2018, con el cambio de Gobierno, pocos puestos cobraron el año entero.",
                     table_html=table(["Año", ("Presidente", "n"), ("Puestos en España", "n"), ("Cobran más", "n"), ("Parte", "n")],
                                      [[str(y["year"]), eur(y["president"], 2) if y["president"] else "no consta", num(y["full"] - y["abroad"] - (1 if y["president"] and y["year"] != 2018 else 0)), num(y["above"] - y["above_abroad"]) if y["above"] else DASH, pct(v, 0) if v else DASH] for y, (_, v) in zip(ys, parts)], sort=False)), id="desde-2013")
    groups = defaultdict(list)
    for p in d.full:
        if p["kind"] != "presidente":
            groups[p["kind"]].append(p)
    kinds = sorted(groups, key=lambda k: -statistics.median(p["eur"] for p in groups[k]))
    by = section("Qué puestos son", table(["Tipo de puesto", ("Puestos", "n"), ("Cobran más", "n"), ("Mediana", "n"), ("El mejor pagado", "n")],
                 [[d.kinds[k], num(len(groups[k])), num(sum(p["eur"] > d.boss for p in groups[k])), eur(statistics.median(p["eur"] for p in groups[k])), eur(max(p["eur"] for p in groups[k]))] for k in kinds],
                 limit_note="Solo puestos cobrados el año entero."), id="tipos")
    rows = [[f"{esc(p['post'])}<small>{esc(p['body'] or p['ministry'])}</small>", (eur(p["eur"], 2), p["eur"]), (f"×{num(p['eur'] / d.boss, 2)}", p["eur"]), d.kinds[p["kind"]]] for p in d.above]
    whole = section(f"Los {num(n)}, uno a uno", table(["Puesto", ("Bruto en 2025", "n"), ("Frente al presidente", "n"), "Tipo"], rows, raw=(0,), filter_label="Puesto, organismo o tipo", limit_note=f"El presidente cobró {eur(d.boss, 2)}. La lista oficial no trae nombres. {d.list}"), id="lista")
    under = [p for p in d.here if p["eur"] <= d.boss]
    least = section("Quién cobra menos que el presidente", prose(f"Fuera de las embajadas, solo {num(len(under))} de {num(len(d.here))} puestos. {num(sum(p['kind'] == 'ministros' for p in under))} son ministros."),
                    table(["Puesto", ("Bruto en 2025", "n")], [[f"{esc(p['post'])}<small>{esc(p['body'] or p['ministry'])}</small>", (eur(p["eur"], 2), p["eur"])] for p in under], raw=(0,)), id="menos")
    first = d.above[0]
    tiles = stats([("Cobran más", num(n), f"de {num(total)} puestos con el año completo"), ("Sin contar embajadas", pct(100 * len(d.above_here) / len(d.here), 0), f"{num(len(d.above_here))} de {num(len(d.here))}"), ("El que más", eur(first["eur"]), "presidencia de la SEPI"), ("El presidente", eur(d.boss), "en 2025")])
    faq_html, faq_ld = faq([
        ("¿Quién es el alto cargo mejor pagado de España?", f"La presidencia de la SEPI, el grupo de empresas del Estado: {eur(first['eur'])} en 2025. Le siguen su vicepresidencia, con {eur(d.above[1]['eur'])}, y las direcciones de las grandes mutuas."),
        ("¿Por qué cobran más que el presidente?", f"Porque la ley de presupuestos les suma un plus de productividad que reparte cada ministro, y al presidente y a los ministros no. En {d.j['bonus']['last']} ese plus fue de {eur(d.bonus['secretarios']['bonus'])} en una secretaría de Estado y de {eur(d.bonus['direcciones']['bonus'])} en una dirección general, en mediana. Las empresas públicas y las mutuas tienen sus propias reglas."),
        ("¿Una mutua es un alto cargo?", "El portal incluye a los directores de las mutuas que gestionan bajas y accidentes de trabajo con dinero de la Seguridad Social.")])
    return Page(path=f"{BASE}cobran-mas-que-el-presidente/", title="Altos cargos que cobran más que el presidente: la lista", h1=f"{num(n)} altos cargos cobraron más que el presidente del Gobierno en 2025", crumb="Cobran más que el presidente", crumbs=CRUMBS, eyebrow="Sueldos",
                description=f"SEPI, mutuas, Enaire, Adif, CNMV, secretarías de Estado y direcciones generales: buscador con los {num(n)} puestos que superan los {eur(d.boss)} del presidente.",
                dek=f"Son tres de cada cuatro; sin contar embajadas, el {pct(100 * len(d.above_here) / len(d.here), 0)}. La diferencia sale de un plus que la ley deja en manos de cada ministro.", links=[("Por qué", "#por-que"), ("Desde 2013", "#desde-2013"), ("Por tipo", "#tipos"), ("La lista", "#lista"), ("Quién cobra menos", "#menos")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + why(d) + always + by + whole + least + faq_html + downloads()
                + section("Fuentes", sources([("Retribuciones de altos cargos, Portal de la Transparencia", LIST, f"listas de 2013 a 2025, descarga del {d.retrieved}"), (f"Ley de presupuestos del Estado para {d.j['bonus']['last']}, BOE", ACT + d.j["bonus"]["law"], "artículos 21 y 23")]), id="fuentes"))


# --- after leaving office ---------------------------------------------------------------------------------------------

def leaving(d: Data, both: dict) -> Page:
    rs = d.j["leaving"]
    total = sum(r["total"] for r in rs)
    paid = [r for r in rs if r["total"]]
    top = sorted(paid, key=lambda r: -r["total"])[:12]
    full = [r for r in rs if r["total"] and r["to"] and months_between(r["from"], r["to"]) >= 23]
    state = {k: [r for r in rs if not r["total"] and r["state"] == k] for k in ("la cobraba", "renunció", "")}
    today = d.j["retrieved"]
    stale_for = (int(today[:4]) - 2025) * 12 + int(today[5:7]) - 3
    misread = [r["name"] for r in state["la cobraba"] if r["to"] < today]
    assert "Alberto Carlos Garzón Espinosa" in misread and len(misread) == 4 and len(state["la cobraba"]) == 5
    rule = section("Cómo funciona", bullets([
        "**Quién tiene derecho.** Miembros del Gobierno, secretarios de Estado, fiscal general, responsables de los organismos reguladores y jefatura y secretaría general de la Casa del Rey.",
        "**Cuánto.** El 80 % del sueldo anual, repartido por meses.", "**Hasta cuándo.** Dos años como máximo.", "**Con otro sueldo, no.** Desde 2012 no se puede cobrar a la vez que otro ingreso, público o privado. También se puede renunciar."]), id="regla")
    chart = figure("quien-mas", f"El que más cobró, {eur(top[0]['total'])}", bars([(r["name"], r["total"], None, None, f"{r['post']}, cese en {r['left'][:4]}") for r in top], eur),
                   dek="Total percibido, según el registro oficial. Las doce cantidades más altas.", source=f"[Indemnizaciones por abandono del cargo, Portal de la Transparencia]({PAID}), descarga del {d.retrieved}. Los nombres son los que publica el portal.",
                   notes="Diez de los doce venían de un organismo regulador: allí los sueldos son más altos que en un ministerio." if sum(any(w in r["post"] for w in ("Comisión", "Consejo de Seguridad")) for r in top) == 10 else "")
    rows = [[f"{esc(r['name'])}<small>{esc(r['post'])}</small>", (when(r["left"]), r["left"]), (eur(r["month"], 2) if r["month"] else DASH, r["month"]), (eur(r["total"]) if r["total"] else r["state"] or "no consta", r["total"]), (span(r), months_between(r["from"], r["to"]) if r["to"] else 0)] for r in rs]
    whole = section("Todos los casos publicados", table(["Quién y qué dejó", ("Cese", "n"), ("Al mes", "n"), ("Total", "n"), ("Duración", "n")], rows, raw=(0,), filter_label="Nombre o cargo",
                    limit_note="Total: lo cobrado hasta marzo de 2025. «La cobraba» y «renunció»: el registro pone 0 € y lo leemos con la regla del propio portal, a la fecha de su última actualización. «No consta»: 0 € y sin fecha de fin."), id="lista")
    stale = section("El registro se paró en marzo de 2025", prose(
        f"La página oficial dice «Actualizado a 17/03/2025», y el último cese que recoge es del {fecha(rs[0]['left'])}. Desde entonces han salido del Gobierno, según [La Moncloa]({CABINETS}), Pilar Alegría en diciembre de 2025, María Jesús Montero en marzo de 2026 y Óscar Puente en noviembre de 2026.",
        "Con el registro así no se puede saber quién cobra hoy por haber dejado un alto cargo.",
        f"**Y lo que dice ya engaña.** El portal explica que un total de 0 € significa una de dos cosas: si la fecha de fin ya ha pasado, la persona renunció; si no ha pasado, la está cobrando. En marzo de 2025, {num(len(state['la cobraba']))} personas la cobraban según esa regla. Leída el {fecha(today)}, la misma regla dice que cuatro de ellas renunciaron, entre ellas el exministro Alberto Garzón."), id="parado")
    doors = section("La indemnización y el permiso para trabajar fuera", prose(
        f"{num(both['both'])} de estas {num(both['paid'])} personas pidieron también permiso para trabajar en lo privado. En {num(both['inside'])} permisos la indemnización seguía viva el día en que se concedió, y en {num(both['within_60'])} de ellos terminó en los 60 días siguientes. Es lo que manda la ley: se deja de cobrar al empezar otro trabajo.",
        "A dónde fueron, en [Puertas giratorias](/puertas-giratorias/)."), id="permiso")
    faq_html, faq_ld = faq([
        ("¿Cobran los ministros al dejar el cargo?", "Pueden cobrar el 80 % de su sueldo durante un máximo de dos años, siempre que no tengan otro ingreso."),
        ("¿Es una pensión para toda la vida?", "No. El registro oficial recoge pagos de dos años como máximo. La media de los casos cerrados es de " + num(statistics.mean(months_between(r["from"], r["to"]) for r in paid if r["to"])) + " meses."),
        ("¿Se puede cobrar a la vez que otro sueldo?", "Desde 2012, no: es incompatible con cualquier otra retribución pública o privada.")])
    tiles = stats([("Personas en el registro", num(len(rs)), "desde 2012"), ("Total que consta", kit.big_eur(total), f"cobrado por {num(len(paid))} personas"), ("Con dos años enteros", num(len(full)), "23 meses o más"), ("Última actualización", "marzo de 2025", f"{num(stale_for)} meses antes de esta consulta")])
    return Page(path=f"{BASE}al-dejar-el-cargo/", title="Cuánto cobra un ministro o alto cargo al dejar el puesto", h1="El 80 % del sueldo durante dos años: lo que cobran los altos cargos al irse", crumb="Al dejar el cargo", crumbs=CRUMBS, eyebrow="Sueldos",
                description=f"Los {num(len(rs))} ex altos cargos del registro oficial de indemnizaciones: cuánto cobraron al mes, cuántos meses y en total. Exministros, CNMV, CNMC y Consejo de Seguridad Nuclear.",
                dek="Una parte de los altos cargos del Estado puede cobrar una compensación cuando deja el puesto. El registro que lo cuenta se quedó parado en marzo de 2025.", links=[("La regla", "#regla"), ("Quién cobró más", "#quien-mas"), ("La lista", "#lista"), ("El registro parado", "#parado")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + rule + section("Quién ha cobrado más", chart) + whole + stale + doors + faq_html + downloads()
                + section("Fuentes", sources([("Indemnizaciones por el abandono del cargo, Portal de la Transparencia", PAID, f"actualizado el 17 de marzo de 2025, descarga del {d.retrieved}"), ("Ley 3/2015, del alto cargo, BOE", LAW, "artículo 6"), ("Real Decreto-ley 20/2012, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2012-9364", "incompatibilidad con otros ingresos")]), id="fuentes"))


def months_between(a: str, b: str) -> int:
    n = (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])
    return n + (int(b[8:10]) >= 28)


def span(r: dict) -> str:
    if not r["to"]:
        return "no consta"
    n = months_between(r["from"], r["to"])
    return f"{num(n)} {'mes' if n == 1 else 'meses'}" if n else "menos de un mes"


# --- declared assets --------------------------------------------------------------------------------------------------

def today(d: Data) -> str:
    now = [p for p in d.people if p["in_office"]]
    have = sorted((p for p in now if p["rows"]), key=lambda p: -net(p["rows"][-1]))
    none = [p["name"] for p in now if not p["rows"]]
    chart = bars([(p["name"], net(p["rows"][-1]), None, None, f"{p['post']}, dato de {when(p['rows'][-1]['date'])}") for p in have], eur)
    old = min(p["rows"][-1]["date"] for p in have)
    top, low = have[0], have[-1]
    return section("Los ministros de hoy", figure("gobierno-actual", f"De {eur(net(top['rows'][-1]))} a {eur(net(low['rows'][-1]))}: lo que declararon los {num(len(have))} miembros del Gobierno, descontadas las deudas", chart,
                   dek="Patrimonio neto (lo que tienen menos lo que deben) en la última declaración publicada de cada miembro del Gobierno.", source=f"BOE; enlaces en la [tabla completa](#todos). Composición del Gobierno: [La Moncloa]({CABINETS}), desde el 4 de noviembre de 2026.",
                   notes=f"Un saldo negativo no significa ruina: la casa se declara por su valor catastral, que por [ley]({CADASTRE}) no puede superar el de mercado, y la hipoteca, entera.",
                   table_html=table(["Quién", ("Bienes", "n"), ("Deudas", "n"), ("Neto", "n"), ("Fecha", "n")], [[p["name"], eur(p["rows"][-1]["assets"]), eur(p["rows"][-1]["debts"]), eur(net(p["rows"][-1])), (when(p["rows"][-1]["date"]), p["rows"][-1]["date"])] for p in have])),
                   prose(f"Son fotos del día en que llegaron a su cargo actual o cambiaron de ministerio. La más antigua es de {fecha(old[:7])}: la ley no pide publicar otra hasta que se vayan. "
                         + (f"De {join(none)}, ministro desde marzo de 2026, no hay ninguna publicada: tocará a comienzos de 2027." if none else "")), id="gobierno-actual")


def presidents(d: Data) -> str:
    names = ("José Luis Rodríguez Zapatero", "Mariano Rajoy Brey", "Pedro Sánchez Pérez-Castejón")
    rows = []
    for n in names:
        p = next(p for p in d.people if p["name"] == n)
        seen = set()
        for r in p["rows"]:
            key = (r["assets"], r["debts"])
            if key in seen:
                continue
            seen.add(key)
            rows.append([n, (when(r["date"]), r["date"]), eur(r["inmuebles"] or 0), eur(r["assets"] - (r["inmuebles"] or 0)), eur(r["debts"]), eur(net(r)), link(r["img"] or NOTICE + r["notice"], "BOE")])
    get = lambda n: [r for p in d.people if p["name"] == n for r in p["rows"]]  # noqa: E731
    s, r = get(names[2]), get(names[1])
    return section("Zapatero, Rajoy y Sánchez", prose(f"Pedro Sánchez declaró {eur(net(s[-1]))} netos en noviembre de 2023, {eur(net(s[-1]) - net(s[0]))} más que al llegar en junio de 2018. Mariano Rajoy pasó de {eur(net(r[0]))} en 2011 a {eur(net(r[-1]))} al salir en 2018."),
                   table(["Presidente", ("Fecha", "n"), ("Inmuebles", "n"), ("Resto de bienes", "n"), ("Deudas", "n"), ("Neto", "n"), "Fuente"], rows, raw=(6,), sort=False, limit_note="Euros de cada año. Los inmuebles, por su valor catastral."), id="presidentes")


BANDS = ((None, -250_000, "−250.000 o más"), (-250_000, -100_000, "−250.000 a −100.000"), (-100_000, -25_000, "−100.000 a −25.000"), (-25_000, 25_000, "menos de 25.000 de cambio"), (25_000, 100_000, "+25.000 a +100.000"), (100_000, 250_000, "+100.000 a +250.000"), (250_000, None, "+250.000 o más"))


def change(d: Data) -> str:
    ps = [(net(p["rows"][-1]) - net(p["rows"][0]), p) for p in d.changed]
    vs = [v for v, _ in ps]
    count = [(t, sum((a is None or v >= a) and (b is None or v < b) for v in vs)) for a, b, t in BANDS]
    up, down = sum(v >= 25_000 for v in vs), sum(v < -25_000 for v in vs)
    mid = statistics.median(vs)
    stay = statistics.median(years_between(p) for _, p in ps)
    chart = bars([(t, n, None, MUTED if t.startswith("menos") else SERIES[0]) for t, n in reversed(count)], num)
    return section("¿Tienen más que cuando llegaron?", figure("cambio", f"De {num(len(vs))} miembros del Gobierno, {num(up)} sumaron más de 25.000 € entre su primera y su última declaración y {num(down)} perdieron más de 25.000 €", chart,
                   dek="Personas según el cambio de su patrimonio neto (lo que tienen menos lo que deben), en euros de cada momento.", source="BOE, declaraciones publicadas de 2009 a 2026. Entran quienes tienen dos o más.",
                   table_html=table(["Cambio en euros", ("Personas", "n")], [[t, num(n)] for t, n in count], sort=False)),
                   prose(f"El cambio mediano es de {signed(mid)} en {num(stay, 1)} años. Como referencia, un ministro cobra {eur(d.now['minister'])} brutos al año.",
                         "**Un cambio no prueba nada por sí solo.** Una herencia, una hipoteca que se va pagando, una venta, un divorcio o una revisión del catastro mueven estas cifras, y el BOE no da el motivo."), id="cambio")


def years_between(p: dict) -> float:
    a, b = p["rows"][0]["date"], p["rows"][-1]["date"]
    return int(b[:4]) - int(a[:4]) + (int(b[5:7]) - int(a[5:7])) / 12


def everyone(d: Data) -> str:
    rows = []
    for p in sorted(d.declared, key=lambda p: -net(p["rows"][-1])):
        a, b = p["rows"][0], p["rows"][-1]
        ref = lambda r: link(r["img"] or NOTICE + r["notice"], when(r["date"]))  # noqa: E731
        same = len(p["rows"]) == 1 or a["date"][:7] == b["date"][:7]
        rows.append([f"{esc(p['name'])}<small>{esc(p['post'])} · {esc(p['led'])}</small>", (f"{eur(net(a))}<small>{ref(a)}</small>", net(a)), (f"{eur(net(b))}<small>{ref(b)}</small>" if not same else DASH, net(b) if not same else -9e9),
                     (signed(net(b) - net(a)) if not same else DASH, net(b) - net(a) if not same else -9e9), (eur(b["debts"]) if b["debts"] else "0 €", b["debts"])])
    return section(f"Los {num(len(d.declared))}, uno a uno", table(["Quién", ("Primera, neto", "n"), ("Última, neto", "n"), ("Diferencia", "n"), ("Deudas en la última", "n")], rows, raw=(0, 1, 2), filter_label="Nombre, ministerio o Gobierno",
                   limit_note="Neto: bienes menos deudas. La fecha enlaza a la página del BOE. Junto al ministerio, el presidente con el que entró cada uno."), id="todos")


def silence(d: Data) -> str:
    ns = d.j["notices"]
    late = next(n for n in ns if n["pictures"])
    far = [r["date"] for p in d.people for r in p["rows"] if r["notice"] == late["id"] and r["date"] < "2018"]
    gap = lambda day: (int(late["date"][:4]) - int(day[:4])) * 12 + int(late["date"][5:7]) - int(day[5:7])  # noqa: E731
    assert max(map(gap, far)) == late["longest"]
    rows = [[link(NOTICE + n["id"], fecha(n["date"])), num(n["declarations"]), num(n["members"]) if n["members"] else "ninguno", f"{num(n['longest'])} meses" if n["longest"] else DASH, "imágenes de páginas" if n["pictures"] else "texto"] for n in reversed(ns)]
    return section("Cuatro años sin publicar", prose(
        f"El reglamento de 2009 ordenaba publicar las declaraciones [cada año, antes del 30 de septiembre]({OLD_RULE}). Se hizo hasta 2014. En 2015, 2016 y 2017 no salió ninguna. El 29 de septiembre de 2018 el BOE publicó las de cuatro años de golpe: 1.487 declaraciones en 715 imágenes de páginas, sin texto que se pueda buscar ni copiar.",
        f"Así, {num(len(far))} declaraciones de ministros que entraron o salieron entre {fecha(min(far)[:7])} y {fecha(max(far)[:7])} se conocieron entre {num(min(map(gap, far)))} y {num(late['longest'])} meses después. El reglamento actual manda publicarlas [en el primer trimestre de cada año]({NEW_RULE}), y desde 2019 se ha cumplido."),
        table(["Publicación", ("Declaraciones", "n"), ("Del Gobierno", "n"), ("La que más esperó", "n"), "Formato"], rows, raw=(0,), sort=False, limit_note="Las demás declaraciones son de secretarios de Estado y, desde 2014, de los otros altos cargos."), id="cuatro-anos")


def officials(d: Data) -> str:
    o = d.j["officials"]
    return section("¿Y el resto de los altos cargos?", prose(
        f"De {num(o['people'])} personas que llegaron a un alto cargo del Estado entre 2018 y 2025, la mitad declaró más de {eur(o['net']['median'])} netos. Una de cada cuatro bajó de {eur(o['net']['p25'])} y una de cada cuatro superó los {eur(o['net']['p75'])}. {num(o['million'])} tenían un millón o más en bienes, {num(o['with_debt'])} tenían alguna deuda y {num(o['negative'])} debían más de lo que tenían.",
        f"Para comparar: el hogar mediano español tenía {eur(HOUSEHOLD['todos'])} a finales de 2024, y el encabezado por alguien con estudios universitarios, {eur(HOUSEHOLD['universitarios'])}, según el [Banco de España]({HOUSEHOLDS}). No es la misma medida. El Banco de España cuenta el hogar entero y la vivienda a precio de mercado; la declaración es de una sola persona y lleva el valor catastral, que suele ser menor."), id="altos-cargos")


def wealth(d: Data) -> Page:
    vs = [net(p["rows"][-1]) - net(p["rows"][0]) for p in d.changed]
    s = next(p for p in d.people if p["name"].startswith("Pedro Sánchez"))["rows"]
    mil = sum(p["rows"][-1]["assets"] >= 1e6 for p in d.declared)
    limits = section("Qué se ve y qué no", bullets([
        "**Los inmuebles van por su valor catastral.** Lo pide el [formulario oficial](" + FORM + "). El precio de mercado suele ser más alto.",
        "**Son siete sumas, no una lista.** El BOE no dice cuántas casas, qué acciones ni en qué banco: la ley manda omitir la localización y proteger la seguridad.",
        "**Solo hay foto de entrada y de salida.** Lo que pasa en medio no se publica.", "**Es de una persona, no de su familia.** La declaración de la pareja es voluntaria y no aparece.",
        "**Las cifras son las que declara cada uno.** Las publicamos como salen en el BOE, con sus correcciones de errores.",
        "**Las de 2018 las leímos en imágenes.** Las 69 del Gobierno están copiadas de la imagen de cada página y contrastadas con dos lecturas automáticas. Cada fecha enlaza a la suya.",
        "**Hasta 2014 había menos detalle:** inmuebles, el resto de los bienes, el total y las deudas."]), id="limites")
    faq_html, faq_ld = faq([
        ("¿Qué patrimonio tiene Pedro Sánchez?", f"En su última declaración publicada, de noviembre de 2023: {eur(s[-1]['assets'], 2)} en bienes y {eur(s[-1]['debts'], 2)} en deudas. En junio de 2018 eran {eur(s[0]['assets'], 2)} y {eur(s[0]['debts'], 2)}."),
        ("¿Quién es el ministro con más patrimonio?", (lambda p: f"De los que están hoy en el Gobierno, {p['name']}: {eur(net(p['rows'][-1]))} netos en su última declaración publicada, de {fecha(p['rows'][-1]['date'][:7])}.")(max((p for p in d.declared if p["in_office"]), key=lambda p: net(p["rows"][-1])))),
        ("¿Dónde se publican las declaraciones de bienes?", "En el BOE, en el primer trimestre de cada año, para quienes llegaron o se fueron el año anterior."),
        ("¿Y las de los diputados y senadores?", "Las publican el Congreso y el Senado en la ficha de cada parlamentario, con más detalle: cuentas, inmuebles, coches y préstamos. No están en esta página.")])
    tiles = stats([("Miembros del Gobierno", num(len(d.declared)), "con al menos una declaración desde 2009"), ("Declaraciones", num(sum(len(p["rows"]) for p in d.declared)), "al llegar, al irse o al cambiar de ministerio"), ("Con un millón o más", num(mil), "en bienes, en su última declaración"), ("Cambio mediano", signed(statistics.median(vs)), "de la primera a la última, descontadas las deudas")])
    return Page(path=f"{BASE}patrimonio-ministros/", title="Patrimonio de los ministros: qué declararon al llegar y al irse", h1=f"Qué patrimonio declaran los ministros: {num(len(d.declared))} nombres desde 2009", crumb="Patrimonio de los ministros", crumbs=CRUMBS, eyebrow="Patrimonio",
                description=f"Bienes y deudas de Pedro Sánchez, Rajoy, Zapatero y {num(len(d.declared) - 3)} ministros según el BOE: primera y última declaración de cada uno, y los cuatro años sin publicar.",
                dek="Quien entra en el Gobierno declara lo que tiene y lo que debe, y lo repite cuando se va. El BOE lo publica repartido en quince boletines; aquí está junto y con nombres.", links=[("El Gobierno de hoy", "#gobierno-actual"), ("Los tres presidentes", "#presidentes"), ("Cuánto cambia", "#cambio"), ("La tabla", "#todos"), ("Cuatro años sin datos", "#cuatro-anos")], kind="article", published=PUBLISHED, ld=[faq_ld],
                body=tiles + today(d) + presidents(d) + change(d) + everyone(d) + silence(d) + officials(d) + limits + faq_html + downloads()
                + section("Fuentes", sources([(f"BOE del {fecha(n['date'])}", NOTICE + n["id"], f"{num(n['declarations'])} declaraciones") for n in reversed(d.j["notices"])] + [("Composición de los gobiernos, La Moncloa", CABINETS, "nombres, cargos y fechas"), ("Encuesta Financiera de las Familias 2024, Banco de España", HOUSEHOLDS, "cuadro 1.B")]), id="fuentes"))


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    yield president(d)
    yield parliament(d)
    yield regions(d)
    yield above(d)
    yield leaving(d, ctx.data("puertas.json")["paid"])
    yield wealth(d)


def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    return [{"big": num(len(d.above)), "text": f"altos cargos cobraron en 2025 más que el presidente del Gobierno, que cobró {eur(d.boss)}. La lista, puesto a puesto.", "href": f"/{BASE}cobran-mas-que-el-presidente/"}]
