"""/subvenciones/: who receives public grants, with how much competition, and which administrations do not tell in time.

Hub, how grants are given, rankings, unions and employers, late registration, town halls without calls, checks, one page per
region and ministry, and one page per private organisation with 10 million euros or more since 2022.
Data: data/subvenciones/*.json, written by etl/integridad_es/subvenciones_build.py. Every figure in the copy is computed here
from those files; the few written by hand are checked by the tests.
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter

import kit
from kit import Page, bars, big_eur, bullets, callout, columns, dataset_ld, esc, fecha, figure, join, lines, link, num, num1, pct, prose, section, sources, stacked, stats, table

BASE = "subvenciones/"
PUBLISHED = "2026-12-23"
BLUE, ORANGE, GREEN, YELLOW, PINK, PURPLE = kit.SERIES
GREY = "#b4b2a9"
API = "https://www.infosubvenciones.es/bdnstrans/GE/es/"
CALL = API + "convocatorias/"
BOE = "https://www.boe.es/buscar/act.php?id="
IGAE = "https://www.igae.pap.hacienda.gob.es/sitios/igae/es-ES/"
SRC = {
    "bdns": ("Base de Datos Nacional de Subvenciones", API + "concesiones/consulta"), "grandes": ("Grandes beneficiarios, Base de Datos Nacional de Subvenciones", API + "grandesbeneficiarios"),
    "sanciones": ("Registro de sanciones, Base de Datos Nacional de Subvenciones", API + "sanciones"),
    "ley": ("Ley 38/2003, General de Subvenciones", BOE + "BOE-A-2003-20977"), "plazo": ("Real Decreto 130/2019", BOE + "BOE-A-2019-4671"),
    "invente": ("Inventario de entes del sector público", "https://www.pap.hacienda.gob.es/invente2/pagMenuPrincipalV2.aspx"),
    "eurostat": ("Eurostat, cuentas de las administraciones", "https://ec.europa.eu/eurostat/databrowser/view/gov_10a_main/default/table?lang=en"),
    "cuentas": ("Liquidaciones de presupuestos de las entidades locales, Ministerio de Hacienda", "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL"),
    "igae": ("Memorias anuales de la IGAE", IGAE + "Paginas/Memorias.aspx"),
}
WAYS = ("Se comparan las solicitudes", "Convocatoria abierta, sin comparar", "Sin convocatoria, a varios", "Sin convocatoria, a uno solo", "Forma sin consultar")
SHADES = (BLUE, GREEN, YELLOW, PURPLE, GREY)
WAY = {"comparada": "Comparando solicitudes", "abierta": "Convocatoria abierta", "varios": "Sin convocatoria, a varios", "uno": "Sin convocatoria, a uno solo", "": "Sin consultar"}
KIND = {"empresas": "Empresas privadas", "sociedad": "Asociaciones, fundaciones y otras sin ánimo de lucro", "otras": "Comunidades de propietarios y otras", "extranjeras": "Entidades extranjeras e internacionales",
        "locales": "Ayuntamientos y otras entidades locales", "administraciones": "Otras administraciones y universidades", "publicas": "Empresas y fundaciones públicas"}
PRIVATE, PUBLIC, ABROAD = ("empresas", "sociedad", "otras"), ("locales", "administraciones", "publicas"), "extranjeras"      # abroad: foreign and international bodies, neither private nor Spanish public
LEVEL = {"ESTADO": "Estado", "AUTONOMICA": "Comunidades autónomas", "LOCAL": "Entidades locales", "OTROS": "Otros organismos"}
GROUPS = {"sindicatos": "Sindicatos", "patronales": "Organizaciones de empresarios", "autonomos": "Organizaciones de autónomos", "campo": "Organizaciones agrarias"}
MONTH_END = "último día del mes siguiente"
ADI = "https://contrataciondelestado.es/wps/poc?uri=deeplink:detalle_licitacion&idEvl=e7KJl%2BSnnluKeVWTb9Scog%3D%3D"      # B88645338: tender of 9 August 2024, grant of 30 December 2024


# ---------------------------------------------------------------------- words and numbers

def mill(v: float) -> str:
    """18883685 -> 18,9 millones de euros; 933156 -> 933.156 euros."""
    if abs(v) < 999_500:
        return f"{num(v)} euros"
    s = num(v / 1e6) if abs(v) >= 1e8 else num1(v / 1e6)
    return f"{s} {'millón' if s == '1' else 'millones'} de euros"


def me(v: float) -> str:
    """For charts and tables: 5.892 M€; 18,9 M€; 0,04 M€; 2.500 €; 0."""
    return "0" if not v else f"{num(v)} €" if abs(v) < 1e4 else f"{num(v / 1e6, 0 if abs(v) >= 1e8 else 2 if abs(v) < 1e5 else 1)} M€"


def part(v: float) -> str:
    """A share without decimals, except next to 0 and 100: 45,7 -> 46 %; 99,5 -> 99,5 %; 0,1 -> 0,1 %."""
    return pct(v, 1 if 0 < v < 0.95 or 99 < v < 100 else 0)


def stop(name: str) -> str:
    """A name closing a sentence: 'Telefónica, S.A.' does not take another full stop."""
    return name if name.endswith(".") else name + "."


def src(*keys: str) -> str:
    return join([f"[{SRC[k][0]}]({SRC[k][1]})" for k in keys])


def add(rows) -> list[int]:
    return [sum(c) for c in zip(*rows)]


def of(p: dict, kinds=PRIVATE) -> list[int]:
    """EUR by way of giving, for a group of beneficiaries."""
    return add([p["kinds"].get(k, [0] * 5) for k in kinds])


def alone(p: dict) -> float:
    """Share of the private money given without a call and to one beneficiary only."""
    v = of(p)
    return 100 * v[3] / sum(v) if sum(v) else 0


def late(p: dict) -> float:
    return 100 * p["late"][1] / p["late"][0]


def official(call: str, text: str) -> str:
    return link(CALL + call, text)


def verb(n: int, one: str, many: str) -> str:
    return f"{num(n)} {one if n == 1 else many}"


def brief(name: str, size: int = 58) -> str:
    """A long name cut at a word, with its acronym if it has one: 'Asociación de Familiares y Amigos de… (Afaeps)'."""
    if len(name) <= size:
        return name
    m = re.search(r"\(([^()]{2,16})\)$", name)
    tail = f" ({m[1]})" if m else ""
    head = name[:len(name) - len(tail)] if m else name
    return head if len(head) <= size - 8 else head[:size - len(tail)].rsplit(" ", 1)[0].rstrip(" ,.-(") + "…" + tail


class Data:
    def __init__(self, ctx):
        self.ctx = ctx
        self.n, self.regions, self.ministries, self.orgs, self.families, self.names, self.index, self.rows = (ctx.data(f"subvenciones/{k}.json") for k in ("nacional", "comunidades", "ministerios", "organizaciones", "familias", "nombres", "indice", "filas"))
        self.place = {r["slug"]: r for r in ctx.data("corrupcion_comunidades.json")["comunidades"]}
        self.firms = ctx.data("contratos/nombres.json")["s"]
        self.year, self.first, self.last = self.n["year"], self.n["years"][0], self.n["years"][-1]
        self.day, self.all = fecha(self.n["read"]), self.n["all"]
        self.private, self.public = of(self.all), of(self.all, PUBLIC)
        self.slug = {o["nif"]: f"organizacion/{o['slug']}" for o in self.orgs} | {b[0]: f"sindicatos-y-patronales/{f['slug']}" for f in self.families for b in f["bodies"]}
        self.span = f"desde {self.first}"
        self.short = {o["nif"]: brief(o["name"]) for o in self.orgs}
        twice = {s for s, k in Counter(self.short.values()).items() if k > 1}
        self.short = {n: f"{s} ({n})" if s in twice else s for n, s in self.short.items()}

    def region(self, s: str) -> str:
        return self.place[s]["nombre"] if s in self.place else self.regions[s]["name"]

    def who(self, nif: str) -> str:
        """A beneficiary as a link to its page, if it has one."""
        name = self.names[nif][0] if nif in self.names else nif
        return link(f"/{BASE}{self.slug[nif]}/", name) if nif in self.slug else esc(name)


def finder(d: Data) -> str:
    return (f'<form class="finder" data-index="/{BASE}indice.json" data-base="/{BASE}" role="search"><label for="quien">Busca una empresa, una asociación o una fundación</label>'
            '<input id="quien" type="search" autocomplete="off" placeholder="Por ejemplo: Telefónica, Cruz Roja, UGT"><ul></ul></form>')


def cards(items: list[tuple[str, str, str]]) -> str:
    return '<ul class="cards">' + "".join(f"<li>{link(u, t)}<p>{esc(x)}</p></li>" for u, t, x in items) + "</ul>"


def done(d: Data, p: Page) -> Page:
    p.published, p.modified = PUBLISHED, d.n["read"]
    p.crumbs = p.crumbs or ([] if p.path == BASE else [("Subvenciones", f"/{BASE}")])
    if p.kind == "article":
        p.ld = [kit.article_ld(p)] + p.ld
    return p


def limits(*items: str) -> str:
    return section("Lo que estos datos no pueden decir", bullets(list(items)), id="limites")


GRANTED = "Es dinero concedido, no pagado: una parte se devuelve o no llega a cobrarse si no se cumplen las condiciones."
ONE = "Que haya un solo beneficiario no prueba que se eligiera sin motivo: a veces la ley obliga a pagarle, o ganó antes otro concurso."
SAME_CALL = "Lo recibido en una misma convocatoria va sumado en una fila, con el enlace a su ficha oficial."
EQUIV = "Los préstamos y avales cuentan por la ayuda que suponen, que calcula la propia base, y no por el dinero prestado."


def ways_table(rows: list[tuple[str, list[int]]], head: str) -> str:
    return table([head, *((w, "n") for w in WAYS), ("Total", "n")], [[n, *((me(v), v) for v in vs), (me(sum(vs)), sum(vs))] for n, vs in rows])


def alone_table(d: Data, rows: list[list], caption: str = "") -> str:
    """Grants without a call and to one beneficiary only: who, for what (official link), which body, how much."""
    return table(["Quién la recibe", ("Importe", "n"), ("Para qué", "w"), "Quién la da"], [[d.who(n), (me(e), e), official(c, t), esc(who)] for n, c, t, e, _, who in rows], raw=(0, 2, 3), caption=caption)


def top_table(d: Data, rows: list[list], label: str) -> str:
    return table([label, ("Subvenciones", "n"), (f"Concedido en {d.year}", "n")], [[d.who(n), num(k), (me(e), e)] for n, e, k in rows], raw=(0,))


# ---------------------------------------------------------------------- hub

def hub(d: Data) -> Page:
    n, p, tot = d.n, d.private, sum(d.private)
    share = [100 * v / tot for v in p]
    rows = [(KIND[k], d.all["kinds"][k]) for k in sorted((*PRIVATE, *PUBLIC, ABROAD), key=lambda k: -sum(d.all["kinds"][k]))]
    abroad = d.all["kinds"][ABROAD]
    fig = figure("formas", f"De cada 100 euros para empresas, asociaciones y otras entidades privadas, {num(share[0])} se dieron comparando solicitudes y {num(share[3])} sin convocatoria y a un solo beneficiario",
                 stacked(rows, list(WAYS), list(SHADES), me, total=True), dek=f"Subvenciones concedidas en {d.year} por todas las administraciones, según quién las recibe y cómo se dieron.",
                 table_html=ways_table(rows, "Quién la recibe"), source=f"{src('bdns')}, consultada el {d.day}. Público o privado, según el {src('invente')}.",
                 notes=f"No incluye el pago anual a plantas de energía renovable, que fija la ley ({me(n['apart']['renovables'][1])}), ni las ventajas fiscales ({me(n['apart']['fiscales'][1])}).")
    eu = n["europe"]["values"]
    names = {"EU27_2020": "Media de la UE", "ES": "España", "FR": "Francia", "DE": "Alemania", "IT": "Italia", "PT": "Portugal"}
    years = sorted(map(int, eu["ES"]))
    europe = figure("europa", f"España dedica a subvenciones menos que la media europea todos los años desde {years[0]}",
                    lines([{"name": names[g], "color": {"ES": ORANGE, "EU27_2020": BLUE}.get(g, GREY), "muted": g not in ("ES", "EU27_2020"), "points": [(y, eu[g].get(str(y))) for y in years]} for g in ("EU27_2020", "ES", "FR", "DE", "IT", "PT")], lambda v: pct(v, 1)),
                    dek="Subvenciones de todas las administraciones a empresas y otros productores, en % del PIB.", source=f"{src('eurostat')}, actualizado el {fecha(n['europe']['updated'])}.",
                    notes="Es una medida más estrecha que la de esta página: no cuenta lo que va a asociaciones ni a otras administraciones.",
                    table_html=table(["Año", *((names[g], "n") for g in names)], [[str(y), *((pct(eu[g].get(str(y)), 1), eu[g].get(str(y))) for g in names)] for y in reversed(years)]))
    lv = [(LEVEL[k], of(v)) for k, v in sorted(n["levels"].items(), key=lambda kv: -sum(of(kv[1])))]
    levels = figure("quien-da", "Los ayuntamientos y diputaciones son los que más dan sin convocatoria a un solo beneficiario", stacked([(a, b) for a, b in lv if a != LEVEL["OTROS"]], list(WAYS), list(SHADES), lambda v: pct(v, 0)),
                    dek=f"Reparto del dinero para entidades privadas en {d.year}, por administración.", source=f"{src('bdns')}, consultada el {d.day}.", table_html=ways_table(lv, "Administración"))
    firms, civil = [o for o in d.orgs if o["kind"] == "empresas"], [o for o in d.orgs if o["kind"] == "sociedad"]
    fam = {f["slug"]: f for f in d.families}
    small = join([f"el {pct(100 * k / t, 0)} en {w}" for lv_, t, k in n["sample"] if (w := {"AUTONOMICA": "las comunidades", "ESTADO": "el Estado", "LOCAL": "las entidades locales"}.get(lv_))])
    y = str(d.year)
    big = section("Mira quién las recibe y quién las da", cards([
        (f"/{BASE}sin-convocatoria/", "Sin convocatoria", f"{me(p[3])} fueron en {d.year} a un solo beneficiario privado sin que nadie más pudiera pedirlo."),
        (f"/{BASE}empresas/", "Empresas con más subvenciones", f"{firms[0]['name']} encabeza la lista, con {me(firms[0]['total'])} {d.span}."),
        (f"/{BASE}asociaciones-y-fundaciones/", "Asociaciones y fundaciones", f"{civil[0]['name']}, {me(civil[0]['total'])} {d.span}."),
        (f"/{BASE}sindicatos-y-patronales/", "Sindicatos y patronales", f"UGT, {me(fam['ugt']['years'][y])} en {y}; CCOO, {me(fam['ccoo']['years'][y])}; CEOE y CEPYME, {me(fam['ceoe']['years'][y])}."),
        (f"/{BASE}registro-tarde/", "Se registran tarde", f"El {part(late(d.all))} de las subvenciones de {d.year} entró en la base fuera del plazo legal."),
        (f"/{BASE}ayuntamientos-sin-convocatorias/", "Ayuntamientos sin convocatorias", f"{num(silent(d)[2])} gastaron más de 50.000 € en ayudas y no tienen ninguna registrada {d.span}."),
        (f"/{BASE}control/", "Cuánto se comprueba", f"{num(sum(r[1] for r in n['control']))} controles del Estado en trece años; el {pct(100 * sum(r[2] for r in n['control']) / sum(r[1] for r in n['control']), 0)} acabó pidiendo dinero de vuelta."),
        (f"/{BASE}comunidades/", "Por comunidad autónoma", "Cuánto da cada gobierno autonómico, a quién y cómo."), (f"/{BASE}ministerios/", "Por ministerio", "Los 22 ministerios, comparados con la misma vara.")]), id="paginas")
    qa, ld = kit.faq([
        ("¿Cuánto dinero se da en subvenciones en España?", f"En {d.year}, {mill(d.all['eur'])} a empresas, asociaciones, administraciones y otras entidades, sin contar las ayudas a personas. Más de la mitad fue para entidades privadas: {mill(tot)}."),
        ("¿Es legal dar una subvención sin convocatoria?", f"Sí, en tres casos: si el presupuesto nombra a quien la recibe, si la impone una ley o si hay razones de interés público que impidan convocarla. La {src('ley')} dice que lo ordinario es comparar solicitudes."),
        ("¿Dónde se consultan las subvenciones de una empresa?", f"En el buscador de esta página están las {num(len(d.index))} entidades privadas con un millón de euros o más {d.span}. El [buscador oficial]({SRC['bdns'][1]}) las tiene todas."),
    ])
    body = "".join([
        finder(d),
        stats([("Concedido en un año", f"{num(d.all['eur'] / 1e6)} M€", f"en {num(d.all['n'])} subvenciones a entidades, en {d.year}"), ("Para entidades privadas", f"{num(tot / 1e6)} M€", f"el {pct(100 * tot / d.all['eur'], 0)} del total"),
               ("Sin convocatoria y a uno solo", f"{num(p[3] / 1e6)} M€", f"el {pct(share[3], 0)} de lo que fue a entidades privadas"), ("Registradas fuera de plazo", part(late(d.all)), f"de las subvenciones de {d.year}")]),
        fig,
        section("Qué se puede concluir y qué no", prose(
            f"**No es verdad que la mayoría se reparta sin pedir solicitudes.** Casi tres de cada cuatro euros para entidades privadas ({pct(share[0] + share[1], 0)}) salieron de una convocatoria en la que cualquiera que cumpliera los requisitos podía presentarse.",
            f"**Tampoco es verdad que todo pase por un concurso.** El {pct(share[2] + share[3], 0)} se dio sin convocatoria: {mill(p[2])} a varios beneficiarios a la vez y {mill(p[3])} a uno solo.",
            f"**Entre administraciones es distinto.** Una comunidad que financia sus universidades o el Estado que reparte fondos entre comunidades no convoca un concurso, y eso es la mayor parte del dinero público que se da sin convocatoria. Tampoco se cuentan como privados los organismos internacionales, como el CERN o las agencias de la ONU: {me(abroad[3])} sin convocatoria."), id="lectura"),
        big, levels, europe,
        limits(GRANTED, EQUIV, ONE, f"La forma se ha consultado convocatoria a convocatoria: las que suman el {pct(100 * n['looked'][2] / n['looked'][3], 0)} del dinero y una muestra al azar de las pequeñas. En esa muestra, la mayoría se dio sin convocatoria: {small}. El resto aparece como «sin consultar».",
               "El País Vasco no envía aún todos sus datos a la base nacional: sus cifras son un mínimo.", "Las ayudas a personas no están: la ley protege sus nombres y la base los retira al año siguiente.",
               "En el buscador, las entidades sin ficha propia llevan el total que da la base, que suma también renovables y ventajas fiscales."),
        qa,
        section("De dónde salen los datos", sources([
            (*SRC["bdns"], f"las {num(d.all['n'])} subvenciones a entidades concedidas en {d.year} y la forma de {num(n['looked'][0])} convocatorias. Consultada el {d.day}. Datos de la Intervención General de la Administración del Estado"),
            (*SRC["grandes"], f"todas las entidades con 100.000 € o más en un año, de {d.first} a {d.last}"), (*SRC["invente"], "qué entidades son públicas"), (*SRC["eurostat"], "comparación con otros países"), (*SRC["cuentas"], "lo que gasta en ayudas cada ayuntamiento")]),
            prose("[Todas las tablas para descargar](/datos/#subvenciones). [Cómo se calcula cada cifra](/metodologia-integridad/)."), id="fuentes"),
    ])
    return done(d, Page(path=BASE, title="Subvenciones públicas en España: quién las recibe y cómo", kind="article",
                        description=f"{num(tot / 1e6)} millones de euros en subvenciones a empresas, asociaciones y fundaciones en {d.year}: quién las recibe, qué administración las da y cuáles se dieron sin convocatoria. Con buscador.",
                        h1=f"Las administraciones dieron {num(tot / 1e6)} millones de euros en subvenciones a entidades privadas en {d.year}: {num(p[3] / 1e6)} fueron sin convocatoria y a un solo beneficiario",
                        dek=f"Quién recibe el dinero, quién lo da y con cuánta competencia, según las {num(d.all['n'])} subvenciones a entidades que constan en la base oficial.", eyebrow="Subvenciones", crumb="Subvenciones", body=body,
                        card=(f"{num(p[3] / 1e6)} M€", f"en subvenciones a un solo beneficiario privado, sin convocatoria, en {d.year}"),
                        ld=[ld, dataset_ld(BASE, f"Subvenciones públicas a entidades en España, {d.first}-{d.last}", f"Beneficiarios de 100.000 euros o más al año, forma de concesión de {num(n['looked'][0])} convocatorias de {d.year}, retraso en el registro por organismo y ayuntamientos sin convocatorias.",
                                           [(f"datos/subvenciones/{k}", "text/csv") for k in d.rows], [SRC["bdns"], SRC["cuentas"], SRC["invente"]], temporal=f"{d.first}/{d.last}", modified=n["read"], keywords=["subvenciones", "concesión directa", "BDNS", "beneficiarios"])]))


def silent(d: Data) -> list:
    """The step of the town hall table used in the copy: [from EUR, town halls, without calls, EUR, never had one]."""
    return next(s for s in d.n["towns"]["steps"] if s[0] == 50_000)


# ---------------------------------------------------------------------- without a call

def without(d: Data) -> Page:
    n, p = d.n, d.private
    tot, firms, civil = sum(p), d.all["kinds"]["empresas"], d.all["kinds"]["sociedad"]
    ranked = sorted(((d.region(s), alone(r), of(r), f"/{BASE}comunidades/{s}/") for s, r in d.regions.items() if sum(of(r)) >= 5e7), key=lambda r: -r[1])
    mins = sorted(((m["name"], alone(m), of(m), s) for s, m in d.ministries.items() if sum(of(m)) >= 5e7), key=lambda r: -r[1])
    region_fig = figure("comunidades", f"{ranked[0][0]} es la comunidad que más dinero para entidades privadas da sin convocatoria a un solo beneficiario: el {pct(ranked[0][1], 0)}", bars([(a, b, u) for a, b, _, u in ranked], part),
                        dek=f"Porcentaje del dinero concedido a entidades privadas en {d.year}. Gobiernos autonómicos con 50 millones o más.", source=f"{src('bdns')}, consultada el {d.day}.", table_html=ways_table([(a, c) for a, _, c, _ in ranked], "Comunidad"))
    ministry_fig = figure("ministerios", f"Entre los ministerios, {mins[0][0]} es el que más da así: el {pct(mins[0][1], 0)}", bars([(a, b, f"/{BASE}ministerios/{s}/") for a, b, _, s in mins], part),
                          dek=f"Porcentaje del dinero concedido a entidades privadas en {d.year}. Ministerios con 50 millones o más.", source=f"{src('bdns')}, consultada el {d.day}.", table_html=ways_table([(a, c) for a, _, c, _ in mins], "Ministerio"))
    rep = n["repeated"]
    body = "".join([
        stats([("A un solo beneficiario privado", f"{num(p[3] / 1e6)} M€", f"sin convocatoria, en {d.year}"), ("Asociaciones y fundaciones", pct(100 * civil[3] / sum(civil), 0), "del dinero que recibieron llegó así"), ("Empresas", pct(100 * firms[3] / sum(firms), 0), "del dinero que recibieron llegó así"),
               ("Año tras año", num(len(rep)), "ayudas de este tipo que se repiten cuatro años o más")]),
        section("Qué dice la ley", prose(
            f"Lo ordinario es que la administración convoque la ayuda y compare las solicitudes. La {src('ley')} permite saltarse ese paso en tres casos (artículo 22): si el presupuesto ya nombra a quien la recibe, si la impone una ley o si hay razones de interés público, social, económico o humanitario que impidan convocarla.",
            "En los tres casos la ayuda debe registrarse en la base nacional con su importe y su destinatario. Por eso se puede hacer esta lista."), id="ley"),
        section(f"Las {len(d.all['alone'])} mayores de {d.year}", prose("Subvenciones a entidades privadas sin convocatoria y con un solo beneficiario. El enlace lleva a la ficha oficial de cada una."), alone_table(d, d.all["alone"]),
                prose(f"[Todas las de {d.year} en una tabla](/datos/subvenciones/un-solo-beneficiario-2024.csv)."), id="mayores"),
        section("Las que se repiten cada año", prose(f"La misma administración, la misma entidad y sin convocatoria durante cuatro años distintos o más {d.span}. Son {num(len(rep))} casos entre las entidades con ficha en esta web."),
                table(["Quién la recibe", "Quién la da", "Entre", ("Concedido así", "n")], [[d.who(r[0]), esc(r[1]), f'<span style="white-space:nowrap">{r[2][0]}-{r[2][-1]}</span>', (me(r[4]), r[4])] for r in rep], raw=(0, 1, 2)),
                prose("La lista es un mínimo: solo se conoce la forma de las mayores ayudas de cada entidad."), id="cada-ano"),
        region_fig, ministry_fig,
        limits(ONE, f"Entre las mayores hay ayudas que siguen a un concurso anterior. Por ejemplo, la de Asturias a Real Estate Adi es para los pisos de alquiler de un suelo que esa empresa había ganado en [una licitación]({ADI}) cuatro meses antes.",
               f"No están los organismos internacionales, como el CERN o las agencias de la ONU, que recibieron así {me(d.all['kinds'][ABROAD][3])}.",
               f"Las ayudas sin convocatoria a varios beneficiarios ({me(p[2])}) no están en estas listas. Muchas son derechos de quien cumple un requisito, como las ayudas al combustible o las de la DANA.", GRANTED),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}: la forma que declara cada convocatoria («instrumental» es la que no tiene acto de convocatoria) y el número de beneficiarios. [Descarga la tabla](/datos/subvenciones/un-solo-beneficiario-2024.csv)."), id="fuentes"),
    ])
    return done(d, Page(path=f"{BASE}sin-convocatoria/", title=f"Subvenciones sin convocatoria: quién las recibe ({d.year})", kind="article",
                        description=f"{num(p[3] / 1e6)} millones de euros en subvenciones directas a un solo beneficiario privado en {d.year}. Las {len(d.all['alone'])} mayores, las que se repiten cada año y qué comunidades y ministerios dan más así.",
                        h1=f"{num(p[3] / 1e6)} millones de euros en subvenciones a una sola entidad privada, sin convocatoria, en un año", dek=f"Es el {pct(100 * p[3] / tot, 0)} de lo que recibieron las entidades privadas en {d.year}. La ley lo permite como excepción.", eyebrow="Subvenciones", crumb="Sin convocatoria", body=body,
                        card=(f"{num(p[3] / 1e6)} M€", "en subvenciones sin convocatoria a una sola entidad privada, en un año")))


# ---------------------------------------------------------------------- rankings

def ranking(d: Data, kind: str) -> Page:
    firms = kind == "empresas"
    mine = [o for o in d.orgs if (o["kind"] == "empresas") == firms]
    ys = [str(y) for y in d.n["years"]]
    rows = [[link(f"/{BASE}organizacion/{o['slug']}/", o["name"]), *((num(o["years"].get(y, 0) / 1e6, 1), o["years"].get(y, 0)) for y in ys), (num(o["total"] / 1e6, 1), o["total"])] for o in mine]
    green = sorted(((o["name"], sum(o["green"].values()), o["slug"]) for o in d.orgs if o["green"]), key=lambda r: -r[1])
    top = mine[:20]
    what = "empresas" if firms else "asociaciones, fundaciones y otras entidades privadas"
    total = sum(o["total"] for o in mine)
    label = "Empresa" if firms else "Entidad"
    body = "".join([
        finder(d),
        stats([(f"Con 10 millones o más", num(len(mine)), f"{what} {d.span}"), ("Entre todas", f"{num(total / 1e6)} M€", "concedidos en ese tiempo"), ("La primera", me(mine[0]["total"]), mine[0]["name"]), ("Las diez primeras", pct(100 * sum(o["total"] for o in mine[:10]) / total, 0), "de lo que suma la lista")]),
        figure("primeras", f"Las veinte {'empresas' if firms else 'entidades'} con más subvenciones {d.span}", bars([(o["name"], o["total"], f"/{BASE}organizacion/{o['slug']}/") for o in top], me), dek=f"Concedido entre {d.first} y el {d.day}.", source=f"{src('bdns')}, consultada el {d.day}."),
        section("La lista completa", prose(f"Las {num(len(mine))} con 10 millones de euros o más. En millones de euros, por año de concesión; {d.last} llega hasta el {d.day}."), table([label, *((y, "n") for y in ys), ("Total", "n")], rows, raw=(0,), filter_label=f"Filtra por nombre"), id="lista"),
        section("Lo que no está en esta lista", prose(
            (f"**Las renovables van aparte.** Las plantas de energía renovable cobran cada año un complemento que fija la ley y que la base registra como subvención: {me(d.n['apart']['renovables'][1])} en {d.year}. No se suma aquí. Entre las empresas de la lista, las que más reciben así son " + join([f"[{a}](/{BASE}organizacion/{s}/) ({me(v)})" for a, v, s in green[:3]]) + "."
             if firms and green else "**Los sindicatos, las patronales y las organizaciones agrarias** tienen [su propia página](/subvenciones/sindicatos-y-patronales/), con todas sus entidades sumadas."),
            "**Las entidades públicas** (empresas municipales, universidades, fundaciones de una administración) no aparecen, según el " + src("invente") + ".",
            "**Los grupos de empresas no se suman.** Cada fila es una entidad con su identificación fiscal; una matriz y sus filiales van por separado."), id="fuera"),
        limits(GRANTED, EQUIV, "Recibir mucho no indica nada irregular: las mayores ayudas suelen ser planes industriales, redes de telecomunicaciones o programas sociales con convocatoria."),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}. [Descarga los {num(d.rows['beneficiarios.csv'])} beneficiarios con 100.000 € o más en un año](/datos/subvenciones/beneficiarios.csv)."), id="fuentes"),
    ])
    path = "empresas" if firms else "asociaciones-y-fundaciones"
    return done(d, Page(path=f"{BASE}{path}/", kind="article", eyebrow="Subvenciones", crumb="Empresas" if firms else "Asociaciones y fundaciones", body=body,
                        title="Empresas que más subvenciones reciben en España" if firms else "Asociaciones y fundaciones con más subvenciones públicas",
                        description=(f"Las {num(len(mine))} empresas con 10 millones de euros o más en subvenciones {d.span}, año a año: quién se las da y para qué. La primera, {stop(mine[0]['name'])}" if firms else
                                     f"Las {num(len(mine))} asociaciones, fundaciones y ONG con 10 millones de euros o más en subvenciones {d.span}: cuánto cada año, quién las da y para qué."),
                        h1=(f"{num(len(mine))} empresas han recibido 10 millones de euros o más en subvenciones {d.span}" if firms else f"{num(len(mine))} asociaciones, fundaciones y otras entidades tienen 10 millones de euros o más en subvenciones {d.span}"),
                        dek=f"La primera es **{mine[0]['name']}**, con {mill(mine[0]['total'])}. Cada nombre lleva a sus mayores ayudas, con el enlace oficial.",
                        card=(num(len(mine)), f"{'empresas' if firms else 'asociaciones y fundaciones'} con 10 millones de euros o más en subvenciones {d.span}")))


# ---------------------------------------------------------------------- one organisation

def when(a: str, b: str) -> str:
    """The day of a grant, or the years of several from the same call: 17/07/2024; 2024; 2022-2026."""
    return f"{b[8:]}/{b[5:7]}/{b[:4]}" if a == b else b[:4] if a[:4] == b[:4] else f"{a[:4]}-{b[:4]}"


def big_table(rows: list[list]) -> str:
    """The calls that gave the most. rows: [first day, last day, title, giver, EUR, aid, way, call, instrument, grants]"""
    out = []
    for a, b, title, giver, eur, aid, way, call, tool, n in rows:
        notes = ([f"{num(n)} subvenciones"] if n > 1 else []) + ([f"{'Préstamo' if tool == 'préstamo' else 'Aval' if tool == 'garantía' else 'Importe'} de {me(eur)}"] if eur > aid * 1.02 else [])
        out.append([(me(aid), aid), official(call, title) + (f" <small>{' · '.join(notes)}</small>" if notes else ""), esc(giver), WAY[way], (when(a, b), b)])
    return table([("Ayuda", "n"), ("Para qué", "w"), "Quién la da", "Cómo se dio", ("Fecha", "nw")], out, raw=(1, 2))


def org(d: Data, o: dict) -> Page:
    name, ys = o["name"], d.n["years"]
    f, k = o["family"], len(o["big"])
    seen = sum(r[5] for r in o["big"])
    one = [r for r in o["big"] if r[6] == "uno"]
    first = o["givers"][0]
    last = max((y for y in o["years"] if o["years"][y]), default=str(d.last))
    y = str(d.year)
    tiles = [("Concedido " + d.span, me(o["total"]), f"en {verb(o['n'], 'subvención', 'subvenciones')}"), (f"En {y}", me(o["years"].get(y, 0)), "concedido ese año"),
             ("Quien más le da", pct(100 * first[1] / o["total"], 0), f"{first[0]}, {me(first[1])}"),
             ("Sin convocatoria y solo para ella", me(sum(r[5] for r in one)) if one else "Ninguna", f"de sus {k} mayores ayudas" if k > 1 else "de su única ayuda")]
    body = [stats(tiles)]
    body.append(section("Cuánto recibe cada año", columns([(str(a), o["years"].get(str(a), 0)) for a in ys], me), f'<p class="note">Por fecha de concesión; {d.last} llega hasta el {d.day}.</p>', id="anos"))
    if len(o["givers"]) > 1:
        rest = o["ngivers"] - min(8, len(o["givers"]))
        body.append(section("Quién se las da", bars([(g[0], g[1], None, None, verb(g[2], "subvención", "subvenciones")) for g in o["givers"][:8]], me), prose(f"Y {verb(rest, 'administración', 'administraciones')} más, con importes menores.") if rest > 0 else "", id="quien"))
    head = f"Sus {k} mayores ayudas" if o["calls"] > k else f"Sus {k} ayudas" if k > 1 else "Su única ayuda"
    share = f" Suman el {pct(100 * seen / o['total'], 0)} del total." if o["calls"] > k and seen < o["total"] else ""
    body.append(section(head, prose(f"{SAME_CALL if o['n'] > o['calls'] else 'El enlace lleva a la ficha oficial de cada una.'}{share}"), big_table(o["big"]), id="mayores"))
    facts = []
    if o["late"][0] >= 5:
        facts.append(f"**{num(o['late'][1])} de sus {num(o['late'][0])} subvenciones** se registraron fuera del plazo legal. Esa obligación es de quien da la ayuda, no de quien la recibe. [Quién registra tarde](/{BASE}registro-tarde/).")
    if o["green"]:
        facts.append(f"**Aparte, {me(sum(o['green'].values()))}** {d.span} por el pago anual a plantas de energía renovable, que fija la ley. No suma en las cifras de esta página.")
    if o["tax"]:
        facts.append(f"**Aparte, {me(o['tax'])}** {d.span} en ventajas fiscales, que la base registra como ayuda. Tampoco suman aquí.")
    firm = d.firms.get(o["nif"])
    if firm and firm[1]:
        facts.append(f"También gana contratos públicos: [cuáles y de quién](/contratos-publicos/empresa/{firm[1]}/).")
    if facts:
        body.append(section("También consta", bullets(facts), id="consta"))
    body.append(section("Cómo leer estas cifras", prose(f"{GRANTED} {EQUIV} «Sin convocatoria, a uno solo» quiere decir que nadie más podía pedirla, no que sea irregular: [cuándo lo permite la ley](/{BASE}sin-convocatoria/)."), id="leer"))
    body.append(section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}. NIF {o['nif']}. [Descarga todas sus ayudas de 100.000 € o más](/datos/subvenciones/concesiones-mayores-beneficiarios.csv). [Más {'empresas' if o['kind'] == 'empresas' else 'asociaciones y fundaciones'}](/{BASE}{'empresas' if o['kind'] == 'empresas' else 'asociaciones-y-fundaciones'}/)."), id="fuentes"))
    short = d.short[o["nif"]]
    title = f"{short}: subvenciones públicas" if len(short) <= 44 else f"{short}: subvenciones"
    url = f"{kit.SITE}/{BASE}organizacion/{o['slug']}/"
    ld = {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "inLanguage": "es-ES", "dateModified": d.n["read"], "isPartOf": {"@id": f"{kit.SITE}/#website"}, "about": {"@type": "Organization", "name": name, "taxID": o["nif"]}}
    group = ("Empresas", f"/{BASE}empresas/") if o["kind"] == "empresas" else ("Asociaciones y fundaciones", f"/{BASE}asociaciones-y-fundaciones/")
    return done(d, Page(path=f"{BASE}organizacion/{o['slug']}/", title=title, brand=False, cls="perfil", eyebrow="Subvenciones · " + group[0].lower(), h1=name,
                        description=f"{mill(o['total'])[:1].upper() + mill(o['total'])[1:]} en {verb(o['n'], 'subvención', 'subvenciones')} a {short} {d.span}. {first[0]} es quien más le da. Para qué es cada una y cómo se concedió.",
                        dek=f"**{mill(o['total'])}** en {verb(o['n'], 'subvención pública', 'subvenciones públicas')} {d.span}" + (f", la última en {last}." if last != str(d.last) else "."), crumbs=[("Subvenciones", f"/{BASE}"), group], body="".join(body), ld=[ld]))


# ---------------------------------------------------------------------- unions, employers, farm organisations

def direct(f: dict) -> float:
    """Share without a call, out of the money whose form is known."""
    return 100 * (f["ways"][2] + f["ways"][3]) / sum(f["ways"][:4])


def unions(d: Data) -> Page:
    y, ys = str(d.year), [str(v) for v in d.n["years"]]
    fam = {f["slug"]: f for f in d.families}
    order = sorted(d.families, key=lambda f: -f["years"][y])
    rows = [[link(f"/{BASE}sindicatos-y-patronales/{f['slug']}/", f["full"]), GROUPS[f["group"]], *((num(f["years"].get(v, 0) / 1e6, 1), f["years"].get(v, 0)) for v in ys), (num(f["total"] / 1e6, 1), f["total"]), num(len(f["bodies"]))] for f in order]
    fig = figure("un-ano", f"CEOE y CEPYME, UGT y CCOO son las que más reciben: {me(fam['ceoe']['years'][y])}, {me(fam['ugt']['years'][y])} y {me(fam['ccoo']['years'][y])} en {y}",
                 bars([(f["short"], f["years"][y], f"/{BASE}sindicatos-y-patronales/{f['slug']}/", {"sindicatos": BLUE, "patronales": YELLOW, "autonomos": GREEN, "campo": PURPLE}[f["group"]], GROUPS[f["group"]]) for f in order], me),
                 dek=f"Subvenciones concedidas en {y} a todas las entidades de cada organización.", source=f"{src('bdns')}, consultada el {d.day}.")
    way = [(f["short"], f["ways"]) for f in order]
    tot = {g: sum(f["years"][y] for f in d.families if f["group"] == g) for g in GROUPS}
    cols = {"ugt": ORANGE, "ccoo": BLUE, "ceoe": YELLOW, "asaja": PURPLE}
    series = lines([{"name": fam[k]["short"], "color": c, "points": [(int(v), fam[k]["years"].get(v, 0) / 1e6) for v in ys[:-1]]} for k, c in cols.items()], lambda v: num(v, 0))
    body = "".join([
        stats([("Sindicatos", me(tot["sindicatos"]), f"en {y}, entre {sum(1 for f in d.families if f['group'] == 'sindicatos')}"), ("Patronales", me(tot["patronales"]), f"en {y}: CEOE y CEPYME y PIMEC"), ("Autónomos", me(tot["autonomos"]), f"en {y}: ATA y UPTA"), ("Organizaciones agrarias", me(tot["campo"]), f"en {y}: Asaja, COAG y UPA")]),
        fig,
        section("Año a año", figure("anos", f"Las subvenciones a UGT pasaron de {me(fam['ugt']['years'][ys[0]])} en {ys[0]} a {me(fam['ugt']['years'][ys[-2]])} en {ys[-2]}", series, dek=f"Millones de euros concedidos cada año. {ys[-1]} no aparece en el gráfico porque no ha acabado.", source=f"{src('bdns')}, consultada el {d.day}."),
                table(["Organización", "Tipo", *((v, "n") for v in ys), ("Total", "n"), ("Entidades", "n")], rows, raw=(0,)), f'<p class="note">En millones de euros; {ys[-1]} llega hasta el {d.day}.</p>', id="anos-tabla"),
        section("Cómo se cuenta", prose(
            "Un sindicato o una patronal no es una sola entidad: son decenas, con identificación fiscal propia, por territorios y sectores. Aquí se suman las que llevan el nombre de la organización y las que ella misma incluye en la lista de miembros que publica.",
            "**El total es un mínimo.** Las fundaciones o centros de formación que no dicen de quién son no se suman. Cada página enumera las entidades contadas y por qué."), id="como"),
        figure("formas", f"A UGT le llegó sin convocatoria el {pct(direct(fam['ugt']), 0)} del dinero; a CCOO, el {pct(direct(fam['ccoo']), 0)}, y a CEOE y CEPYME, el {pct(direct(fam['ceoe']), 0)}", stacked(way, list(WAYS), list(SHADES), lambda v: pct(v, 0)), dek=f"Forma de las subvenciones {d.span}. Se ha consultado la de las mayores ayudas de cada entidad y organización; los porcentajes del título son sobre lo consultado.",
               source=f"{src('bdns')}, consultada el {d.day}.", table_html=ways_table(way, "Organización")),
        limits(GRANTED, "No dice cuánto pesa en su presupuesto: los sindicatos y patronales no tienen que publicar sus cuentas en un registro común, como hacen los partidos.", "No incluye el patrimonio sindical cedido por el Estado ni las horas de los representantes sindicales en las empresas, que no son subvenciones."),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}. Las listas de miembros son las que publican CEOE, COAG, Asaja, ATA y UGT. [Descarga la tabla](/datos/subvenciones/sindicatos-y-patronales.csv)."), id="fuentes"),
    ])
    return done(d, Page(path=f"{BASE}sindicatos-y-patronales/", title="Subvenciones a sindicatos y patronales: cuánto recibe cada uno", kind="article", eyebrow="Subvenciones", crumb="Sindicatos y patronales", body=body,
                        description=f"Cuánto dinero público reciben UGT, CCOO, CSIF, USO, CEOE, CEPYME, ATA o Asaja: {me(fam['ugt']['years'][y])} UGT, {me(fam['ccoo']['years'][y])} CCOO y {me(fam['ceoe']['years'][y])} CEOE y CEPYME en {y}. Año a año y quién lo da.",
                        h1=f"Subvenciones a sindicatos y patronales: {me(tot['sindicatos'])} y {me(tot['patronales'])} en {y}", dek="Todas las entidades de cada organización, sumadas: cuánto reciben al año, quién se lo da y para qué.",
                        card=(me(tot["sindicatos"] + tot["patronales"]), f"en subvenciones a sindicatos y patronales en {y}")))


def family(d: Data, f: dict) -> Page:
    y, ys = str(d.year), d.n["years"]
    k = len(f["bodies"])
    same = [x for x in d.families if x["group"] == f["group"]]
    place = sorted(same, key=lambda x: -x["years"][y]).index(f) + 1
    first = f["givers"][0]
    known = sum(f["ways"][:4])
    rows = [[esc(n) + f" <small>{nif}</small>", {"nombre": "Lleva su nombre", "lista": "Está en su lista de miembros"}[why], (me(yy.get(y, 0)), yy.get(y, 0)), (me(t), t)] for nif, n, t, yy, why in f["bodies"]]
    body = "".join([
        stats([(f"Concedido en {y}", me(f["years"][y]), f"{place}.ª de {len(same)} {GROUPS[f['group']].lower()}" if len(same) > 1 else ""), ("Desde " + str(d.first), me(f["total"]), f"en {num(f['n'])} subvenciones"), ("Entidades que suman", num(k), "con identificación fiscal propia"),
               ("Quien más le da", pct(100 * first[1] / f["total"], 0), f"{first[0]}, {me(first[1])}")]),
        section("Cuánto recibe cada año", columns([(str(a), f["years"].get(str(a), 0)) for a in ys], me), f'<p class="note">Por fecha de concesión; {d.last} llega hasta el {d.day}.</p>', id="anos"),
        section("Quién se lo da", bars([(g[0], g[1], None, None, verb(g[2], "subvención", "subvenciones")) for g in f["givers"][:10]], me), id="quien"),
        section("Sus mayores ayudas", prose(SAME_CALL), big_table(f["big"]), id="mayores"),
        section("Cómo se dieron", stacked([(f["short"], f["ways"])], list(WAYS), list(SHADES), lambda v: pct(v, 0)), prose(f"De los {mill(known)} cuya forma se ha consultado, el {pct(direct(f), 0)} se dio sin convocatoria. [Cuándo lo permite la ley](/{BASE}sin-convocatoria/).") if known else "", id="formas"),
        section("Qué entidades se han sumado", prose("El total es un mínimo: las fundaciones o centros de formación que no dicen de quién son no están."), table(["Entidad", "Por qué se suma", (y, "n"), (f"Desde {d.first}", "n")], rows, raw=(0,)), id="entidades"),
        limits(GRANTED, "No dice qué parte de su presupuesto es: no hay un registro común de cuentas, como el de los partidos."),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}. [Descarga la tabla](/datos/subvenciones/sindicatos-y-patronales.csv). [Todas las organizaciones](/{BASE}sindicatos-y-patronales/)."), id="fuentes"),
    ])
    title = f"Subvenciones a {f['short']}: cuánto recibe y quién las da"
    return done(d, Page(path=f"{BASE}sindicatos-y-patronales/{f['slug']}/", title=title, cls="perfil", eyebrow="Subvenciones · " + GROUPS[f["group"]].lower(), crumb=f["short"], kind="article",
                        description=f"{f['full']}: {mill(f['years'][y])} en subvenciones públicas en {y} y {mill(f['total'])} {d.span}. Cuánto cada año, qué administraciones las dan y qué entidades suman.",
                        h1=f"{f['short']} recibió {mill(f['years'][y])} en subvenciones en {y}", dek=f"{f['full']}. Desde {d.first} suma {mill(f['total'])}, entre {num(k)} entidades de la organización." if k > 1 else f"{f['full']}. Desde {d.first} suma {mill(f['total'])}.",
                        crumbs=[("Subvenciones", f"/{BASE}"), ("Sindicatos y patronales", f"/{BASE}sindicatos-y-patronales/")], body=body, card=(me(f["years"][y]), f"en subvenciones públicas a {f['short']} en {y}")))


# ---------------------------------------------------------------------- registered late

def slow(d: Data) -> Page:
    n, a = d.n, d.all["late"]
    tot = a[0]
    waits = {k: (c, e) for k, c, e in n["wait"]}
    names = ["En plazo", "Tarde, antes de 3 meses", "De 3 a 6 meses", "De 6 meses a un año", "De uno a dos años", "Más de dos años"]
    dist = figure("cuanto", f"{num(a[5])} subvenciones de {d.year} tardaron más de un año en aparecer en la base pública", bars([(t, 100 * waits[i][0] / tot, None, GREEN if not i else None, f"{num(waits[i][0])} subvenciones") for i, t in enumerate(names) if i in waits], lambda v: pct(v, 1)),
                  dek="Tiempo desde que se concede hasta que se registra.", source=f"{src('bdns')}, consultada el {d.day}.")
    regions = sorted(((d.region(s), late(r), r["late"], f"/{BASE}comunidades/{s}/") for s, r in d.regions.items()), key=lambda r: -r[1])
    mins = sorted(((m["name"], late(m), m["late"], f"/{BASE}ministerios/{s}/") for s, m in d.ministries.items()), key=lambda r: -r[1])
    rows = lambda src_: table(["Administración", ("Subvenciones", "n"), ("Fuera de plazo", "n"), ("De las subvenciones", "n"), ("Del dinero", "n"), ("Días de mediana", "n")],  # noqa: E731
                              [[link(u, t), num(v[0]), num(v[1]), (pct(s, 1), s), (pct(100 * v[3] / v[2], 1), 100 * v[3] / v[2]), num(v[4])] for t, s, v, u in src_], raw=(0,))
    reg = figure("comunidades", f"{regions[0][0]} registra tarde el {pct(regions[0][1], 0)} de sus subvenciones; {regions[-1][0]}, el {pct(regions[-1][1], 0)}", bars([(t, s, u) for t, s, _, u in regions], part, top=100, ref=("todas las administraciones", late(d.all))),
                 dek=f"Porcentaje de subvenciones a entidades de {d.year} registradas fuera de plazo por cada gobierno autonómico.", source=f"{src('bdns')}, consultada el {d.day}.", table_html=rows(regions))
    word = lambda t: t.split(",")[0].split(" y ")[0]  # noqa: E731
    mini = figure("ministerios", f"{word(mins[0][0])} y {word(mins[1][0])} registran tarde casi todas; {word(mins[-1][0])} y {word(mins[-2][0])}, casi ninguna", bars([(t, s, u) for t, s, _, u in mins], part, top=100, ref=("todas las administraciones", late(d.all))),
                  dek=f"Porcentaje de subvenciones a entidades de {d.year} registradas fuera de plazo, por ministerio.", source=f"{src('bdns')}, consultada el {d.day}.", table_html=rows(mins))
    lv = n["levels"]
    tax, load = d.ministries["hacienda"], n["uploads"][0]
    agency = max(tax["bodies"], key=lambda b: b[2])
    assert mins[0][0] == "Hacienda" and agency[0] == load[1] == "Agencia Estatal de Administración Tributaria" and 365 < load[4] < 425
    keeper = prose(f"**La base la lleva Hacienda, y es el ministerio que más tarde registra**: el {part(late(tax))} de sus subvenciones de {d.year} entró fuera de plazo. Casi todas son ayudas de la Agencia Tributaria, que cargó {num(load[3])} el {fecha(load[0])}, más de un año después de concederlas.")
    past = {int(k): v for k, v in n["years_late"].items()}
    before = f" En {min(past)} fue el {pct(100 * past[min(past)][1] / past[min(past)][0], 0)}." if len(past) > 1 else ""
    up = n["uploads"]
    body = "".join([
        stats([("Fuera de plazo", part(late(d.all)), f"de las {num(tot)} subvenciones a entidades de {d.year}"), ("Del dinero", pct(100 * a[3] / a[2], 0), f"{num(a[3] / 1e6)} millones de euros"), ("Más de un año", num(a[5]), "subvenciones que tardaron más de doce meses"), ("La mediana", f"{num(a[4])} días", "entre concederla y registrarla")]),
        section("La norma", prose(
            f"El {src('plazo')} obliga a todas las administraciones a comunicar cada subvención a la base nacional, como tarde, el {MONTH_END} al de su concesión. Así cualquiera puede ver a quién se da el dinero, y las administraciones pueden comprobar que nadie supera los topes europeos de ayuda.",
            f"La {src('ley')} prevé una multa de 3.000 euros, que puede repetirse cada mes, para quien no cumpla. No hemos encontrado ninguna en las memorias que la Intervención del Estado publica desde 2013.",
            f"De las {num(tot)} subvenciones a entidades concedidas en {d.year}, {num(a[1])} se registraron después de ese plazo: el {part(late(d.all))}.{before}"), id="norma"),
        dist,
        section("Quién registra tarde", stats([(LEVEL[k], part(late(lv[k])), f"de {num(lv[k]['late'][0])} subvenciones") for k in ("ESTADO", "AUTONOMICA", "LOCAL")]), keeper, reg, mini, id="quien"),
        section("Los mayores envíos con retraso", prose("Parte del retraso viene de programas masivos que se cargan de una vez. Estas son las doce cargas con más subvenciones fuera de plazo."),
                table(["Fecha de registro", "Organismo", ("Subvenciones tarde", "n"), ("Días de mediana", "n")], [[(fecha(x[0]), x[0]), x[1], num(x[3]), num(x[4])] for x in up]), id="cargas"),
        limits("La fecha de registro es la que da la base. Las concesiones van numeradas y sus fechas siguen el mismo orden en más del 99,9 % de los casos, así que no parece que se cambien después.", "No mide si la ayuda se publicó en otro sitio, como el boletín oficial o la web del organismo.",
               "Quedan fuera las ventajas fiscales, que tienen once meses de plazo, y el pago anual a las renovables.", "Un porcentaje alto puede venir de un solo programa con miles de ayudas pequeñas. Por eso la tabla da también el porcentaje del dinero."),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}. [Descarga el retraso de los {num(d.rows['registro-por-organismo.csv'])} organismos](/datos/subvenciones/registro-por-organismo.csv). Más plazos legales sin cumplir, en [Deberes incumplidos](/deberes-incumplidos/)."), id="fuentes"),
    ])
    return done(d, Page(path=f"{BASE}registro-tarde/", title="Subvenciones registradas tarde: qué administraciones incumplen", kind="article", eyebrow="Subvenciones", crumb="Registro tarde", body=body,
                        description=f"El {part(late(d.all))} de las subvenciones a entidades de {d.year} entró en la base pública fuera del plazo legal. {regions[0][0]}, el {pct(regions[0][1], 0)}; {regions[-1][0]}, el {pct(regions[-1][1], 0)}. Por comunidades y ministerios.",
                        h1=f"El {part(late(d.all))} de las subvenciones se registró fuera del plazo legal", dek=f"La ley da de uno a dos meses para que cada ayuda aparezca en la base pública. En {d.year}, {num(a[5])} tardaron más de un año.", card=(part(late(d.all)), f"de las subvenciones de {d.year} se registró fuera del plazo legal")))


# ---------------------------------------------------------------------- town halls without calls

def towns(d: Data) -> Page:
    t, s = d.n["towns"], silent(d)
    data = d.ctx.data("subvenciones/ayuntamientos.json")
    place = town_names(d.ctx)
    rows = sorted(((i, v) for i, v in data.items() if v[3] and v[3] >= s[0] and not v[0]), key=lambda r: -r[1][3])
    assert len(rows) == s[2]
    pays, none = Counter(place[i][1] for i, v in data.items() if v[3] and v[3] >= s[0]), Counter(place[i][1] for i, _ in rows)
    by = sorted(((p, 100 * none[p] / n, n) for p, n in pays.items() if n >= 20), key=lambda r: (-r[1], r[0]))
    full = [p for p, v, _ in by if not v]
    prov = figure("provincias", f"En {by[0][0]}, {num(none[by[0][0]])} de los {num(by[0][2])} que gastan eso no registran nada; en {join(full) if len(full) < 4 else f'{num(len(full))} provincias, ninguno'}" + ("" if len(full) > 3 else ", todos lo hacen"),
                  bars([(p, v, None, None, f"{num(none[p])} de {num(n)}") for p, v, n in by], part), dek=f"Ayuntamientos con 50.000 € o más en ayudas en {d.year} y ninguna convocatoria {d.span}. Provincias con veinte o más ayuntamientos que gastan eso.", source=f"{src('bdns')} y {src('cuentas')}.")
    steps = [(f"{num(a)} € o más", 100 * c / b, None, None, f"{num(c)} de {num(b)} ayuntamientos") for a, b, c, *_ in t["steps"]]
    act = {int(k): v for k, v in t["active"].items()}
    body = "".join([
        stats([("Sin ninguna registrada", num(s[2]), f"ayuntamientos que gastaron 50.000 € o más en ayudas en {d.year}"), ("De cada cien", num(100 * s[2] / s[1]), f"de los {num(s[1])} que gastan eso"), ("Lo que gastaron", me(s[3]), f"en ayudas a familias y entidades, en {d.year}"), ("Nunca", num(s[4]), "no tienen ninguna convocatoria en la base desde 2014")]),
        section("La norma", prose(f"Todos los ayuntamientos deben comunicar sus subvenciones y convocatorias a la base nacional, según el {src('plazo')}. Esta página cruza dos registros oficiales: lo que cada ayuntamiento dice que gasta en transferencias a familias y entidades sin ánimo de lucro, y las convocatorias que constan a su nombre.",
                                  "Una subvención directa también se registra en esa base con una convocatoria, así que un ayuntamiento que solo dé ayudas directas tampoco debería quedarse a cero."), id="norma"),
        figure("tamano", f"Cuanto menos gasta un ayuntamiento, más frecuente es que no registre nada", bars(steps, lambda v: pct(v, 0)), dek=f"Ayuntamientos sin ninguna convocatoria registrada {d.span}, según lo que gastaron en ayudas en {d.year}.", source=f"{src('bdns')} y {src('cuentas')}."),
        prov,
        figure("evolucion", f"Son más del doble que hace diez años: {num(act[2016])} ayuntamientos registraron alguna en 2016 y {num(act[max(act)])} en {max(act)}", columns([(str(k), v) for k, v in act.items()], num), dek="Ayuntamientos con al menos una convocatoria registrada ese año.", source=f"{src('bdns')}, consultada el {d.day}."),
        section("Los ayuntamientos", prose(f"Los {num(s[2])} que declaran 50.000 euros o más en ayudas en {d.year} y no tienen ninguna convocatoria registrada {d.span}."),
                table(["Ayuntamiento", "Provincia", ("Habitantes", "n"), (f"Gasto en ayudas, {d.year}", "n"), ("Última registrada", "n")], [[link(f"/municipios/{place[i][2]}/", place[i][0]), place[i][1], num(v[6]), (f"{num(v[3])} €", v[3]), (fecha(v[2]) if v[2] else "nunca", v[2])] for i, v in rows], raw=(0,), filter_label="Filtra por ayuntamiento o provincia"), id="lista"),
        limits(f"No todo ese gasto son subvenciones que haya que registrar: el mismo apartado del presupuesto incluye becas, ayudas de emergencia social y asignaciones a los grupos políticos municipales. La Intervención del Estado sostiene que, en general, también las ayudas sociales y esas asignaciones se registran.",
               "Puede que el ayuntamiento conceda las ayudas a través de otra entidad, como una mancomunidad.", "En el País Vasco falta aún un acuerdo para que el gobierno autonómico envíe todos sus datos. Sus ayuntamientos registran por su cuenta, y la mayoría de los que gastan eso ya lo hace.", f"Solo se comparan los {num(t['with_accounts'])} ayuntamientos que entregaron sus cuentas de {d.year}."),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}, y {src('cuentas')}, ejercicio {d.year}. [Descarga la tabla de todos los ayuntamientos](/datos/subvenciones/ayuntamientos.csv). Otros plazos que incumplen los municipios, en [su sección](/municipios/)."), id="fuentes"),
    ])
    return done(d, Page(path=f"{BASE}ayuntamientos-sin-convocatorias/", title="Ayuntamientos que dan ayudas y no registran convocatorias", kind="article", eyebrow="Subvenciones", crumb="Ayuntamientos sin convocatorias", body=body,
                        description=f"{num(s[2])} ayuntamientos gastaron 50.000 euros o más en ayudas en {d.year} y no tienen ninguna convocatoria en la base nacional {d.span}. La lista completa, por provincia.",
                        h1=f"{num(s[2])} ayuntamientos gastan más de 50.000 euros al año en ayudas y no han registrado ninguna convocatoria {d.span}", dek=f"Son el {pct(100 * s[2] / s[1], 0)} de los que gastan esa cantidad. La ley obliga a todos a comunicarlas.",
                        card=(num(s[2]), f"ayuntamientos dan ayudas y no han registrado ninguna convocatoria {d.span}")))


def town_names(ctx) -> dict[str, tuple[str, str, str]]:
    """{ine: (name, province, address of its page)}, from the open table of the town hall section."""
    with ctx.public("datos/municipios/municipios.csv").open(encoding="utf-8") as fh:
        return {r["ine"]: (r["municipio"], r["provincia"], r["ruta"]) for r in csv.DictReader(fh)}


def town_block(ctx, r: dict) -> str:
    """Grants section of a town hall page. r: a row of the municipalities table."""
    v = ctx.data("subvenciones/ayuntamientos.json").get(r["ine"])
    if not v:
        return ""
    year = ctx.data("subvenciones/nacional.json")["year"]
    since, ever, last, aid, _, _, _, given, gave, slow_, wait, got_n, got = v
    paras = []
    if since:
        paras.append(f"Registró **{verb(since, 'convocatoria', 'convocatorias')} de subvenciones** desde 2022, la última el {fecha(last)}." + (f" En {year} concedió al menos {big_eur(gave)} en {verb(given, 'subvención', 'subvenciones')} a entidades; el {pct(100 * slow_ / given, 0)} se registró fuera del plazo legal." if given >= 5 else ""))
    elif aid is not None and aid >= 10_000:
        paras.append(f"Declara **{big_eur(aid)} en ayudas a familias y entidades** en {year} y no consta ninguna convocatoria suya en la base nacional de subvenciones desde 2022" + (f"; la última es del {fecha(last)}." if last else ".") + " La ley obliga a registrarlas.")
    if got_n:
        paras.append(f"Recibió **{big_eur(got)}** en {verb(got_n, 'subvención', 'subvenciones')} de otras administraciones en {year}.")
    if not paras:
        return ""
    paras.append(f"[Los ayuntamientos que no registran ninguna](/{BASE}ayuntamientos-sin-convocatorias/)" if not since and aid and aid >= 50_000 else f"[Quién recibe las subvenciones públicas](/{BASE})")
    return section(f"¿Qué subvenciones da y recibe el Ayuntamiento de {r['municipio']}?", prose(*paras), id="subvenciones")


# ---------------------------------------------------------------------- checks

def checks(d: Data) -> Page:
    c, pen = d.n["control"], d.n["penalties"]
    done_, back = sum(r[1] for r in c), sum(r[2] for r in c)
    a, b = c[0][0], c[-1][0]
    each = [100 * r[2] / r[1] for r in c]
    fig = figure("reintegro", f"Cada año, entre el {pct(min(each), 0)} y el {pct(max(each), 0)} de los controles acaba pidiendo dinero de vuelta", bars([(str(y), 100 * k / t, None, None, f"{num(k)} de {num(t)}") for y, t, k, _ in reversed(c)], lambda v: pct(v, 0), top=100),
                 dek="Controles terminados que acabaron proponiendo que se devolviera parte de la ayuda.", source=f"{src('igae')}, {a} a {b}.", table_html=table(["Año", ("Controles terminados", "n"), ("Piden dinero de vuelta", "n"), ("De la ayuda controlada", "n")], [[str(y), num(t), num(k), (pct(m, 1), m)] for y, t, k, m in reversed(c)]))
    share = sorted(r[3] for r in c)
    body = "".join([
        stats([("Controles terminados", num(done_), f"entre {a} y {b}, unos {num(done_ / len(c))} al año"), ("Pidieron dinero de vuelta", pct(100 * back / done_, 0), f"{num(back)} controles"), ("De la ayuda controlada", f"{num(share[0])} %-{num(share[-1])} %", "a devolver, según el año"), ("Multas muy graves", num(pen["n"]), f"en el registro público, por {num(pen['eur'])} €")]),
        section("Qué se comprueba", prose(
            f"La Intervención General de la Administración del Estado revisa después del pago una parte de las subvenciones que da el Estado. Desde {a} ha terminado {num(done_)} controles, y {num(back)} acabaron proponiendo que se devolviera dinero.",
            f"Son unos {num(done_ / len(c))} al año. Solo en {d.year}, el Estado concedió {num(d.n['levels']['ESTADO']['n'])} subvenciones a entidades."), id="que"),
        fig,
        section("Las multas que se publican", prose(
            f"La base nacional tiene un [registro público de sanciones]({SRC['sanciones'][1]}). El {d.day} había {num(pen['n'])}, a {verb(pen['firms'], 'empresa', 'empresas')}, todas de la Región de Murcia y del {fecha(pen['from'])}: {num(pen['eur'])} euros en total.",
            "No quiere decir que sean las únicas. La ley solo obliga a publicar una sanción cuando la administración que la impone lo decide así, y las menos graves no se publican."), id="multas"),
        limits("Los controles no se eligen al azar. El plan de cada año atiende al riesgo de fraude, a la visibilidad del control y a los medios disponibles. Que más de la mitad pida dinero de vuelta no significa que más de la mitad de las subvenciones esté mal justificada.", "Pedir que se devuelva no es cobrarlo: el organismo que dio la ayuda tiene que abrir después un procedimiento.",
               "Solo cubre los controles de las ayudas del Estado. Los de los fondos europeos y agrarios van aparte en las mismas memorias, y cada comunidad tiene su propio control."),
        section("De dónde salen los datos", prose(f"{src('igae')} de {a} a {b} y {src('sanciones')}, consultado el {d.day}. [Descarga la tabla](/datos/subvenciones/control-igae.csv)."), id="fuentes"),
    ])
    return done(d, Page(path=f"{BASE}control/", title="Control de las subvenciones: cuántas se revisan y devuelven", kind="article", eyebrow="Subvenciones", crumb="Control", body=body,
                        description=f"El Estado ha terminado {num(done_)} controles de subvenciones desde {a}. El {pct(100 * back / done_, 0)} acabó pidiendo dinero de vuelta. En el registro público de multas muy graves hay {num(pen['n'])}.",
                        h1=f"El Estado termina unos {num(done_ / len(c))} controles de subvenciones al año, y en más de la mitad pide dinero de vuelta", dek=f"Son {num(done_)} desde {a}. No se eligen al azar, así que no representan al conjunto.", card=(pct(100 * back / done_, 0), "de los controles a subvenciones del Estado acaba pidiendo dinero de vuelta")))


# ---------------------------------------------------------------------- regions and ministries

def portrait(d: Data, p: dict, who: str, de: str, path: str, title: str, h1: str, dek: str, desc: str, tiles: list, crumbs: list, crumb: str, note: str = "") -> Page:
    kinds = [(KIND[k], p["kinds"][k]) for k in sorted(p["kinds"], key=lambda k: -sum(p["kinds"][k])) if sum(p["kinds"][k]) > 0]
    v = of(p)
    ref = alone(d.all)
    parts = [stats(tiles), prose(note) if note else ""]
    parts.append(section("A quién va y cómo se da", stacked(kinds, list(WAYS), list(SHADES), me, total=True), prose(
        f"Del dinero para entidades privadas, el {part(alone(p))} se dio sin convocatoria y a un solo beneficiario. En el conjunto de las administraciones, el {pct(ref, 0)}. [Qué quiere decir](/{BASE}sin-convocatoria/)." if sum(v) else ""), ways_details(kinds), id="formas"))
    if p["top"]:
        parts.append(section("Quién recibe más", prose(f"Las entidades privadas con más dinero {de} en {d.year}."), top_table(d, p["top"], "Entidad"), id="quien"))
    if p["alone"]:
        parts.append(section("Sin convocatoria y a un solo beneficiario", prose(f"Las mayores de {d.year} a entidades privadas."), alone_table(d, p["alone"]), id="directas"))
    parts.append(section("Las convocatorias con más dinero", table([("Concedido", "n"), ("Para qué", "w"), "Cómo se da", ("Entidades", "n")], [[(me(e), e), official(c, t), WAY[f], num(o)] for c, t, f, e, o in p["calls"]], raw=(1,)), id="convocatorias"))
    lt = p["late"]
    parts.append(section("Cuánto tarda en registrarlas", prose(f"El **{part(late(p))}** de las subvenciones a entidades de {d.year} se registró fuera del plazo legal; en el conjunto de las administraciones, el {part(late(d.all))}. La mitad tardó más de {num(lt[4])} días, y {num(lt[5])} tardaron más de un año. [Cómo se mide](/{BASE}registro-tarde/)."),
                         table(["Organismo", ("Subvenciones", "n"), ("Concedido", "n"), ("Fuera de plazo", "n"), ("Días de mediana", "n")], [[b, num(n), (me(e), e), (part(100 * k / n), 100 * k / n), num(m)] for b, e, n, k, m in p["bodies"]]), id="plazo"))
    parts.append(limits(GRANTED, EQUIV, ONE))
    parts.append(section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}: subvenciones a entidades concedidas en {d.year}, sin ventajas fiscales ni el pago anual a las renovables. [Descarga las tablas](/datos/#subvenciones)."), id="fuentes"))
    return done(d, Page(path=path, title=title, description=desc, h1=h1, dek=dek, eyebrow="Subvenciones", crumbs=crumbs, crumb=crumb, body="".join(parts), cls="perfil"))


def ways_details(rows) -> str:
    return f'<details class="data"><summary>Ver los datos en tabla</summary>{ways_table(rows, "Quién la recibe")}</details>'


def region(d: Data, s: str) -> Page:
    r, name = d.regions[s], d.region(s)
    en = d.place[s]["en"] if s in d.place else f"en {name}"
    of_ = "de" + en[2:]                                                   # 'en Andalucía' -> 'de Andalucía'
    per = r["eur"] / r["people"] if r.get("people") else None
    v = of(r)
    tiles = [(f"Concedido en {d.year}", me(r["eur"]), f"en {num(r['n'])} subvenciones a entidades"), ("Por habitante", f"{num(per)} €", "a empresas, asociaciones, ayuntamientos y otros") if per else ("Entidades", num(r["orgs"]), "que recibieron alguna"),
             ("Sin convocatoria y a uno solo", part(alone(r)), "del dinero para entidades privadas"), ("Fuera de plazo", part(late(r)), "registradas más tarde de lo que manda la ley")]
    note = "El País Vasco aún no envía todos sus datos a la base nacional, según la Intervención del Estado: **sus cifras son un mínimo** y no se pueden comparar con las demás." if s == "pais-vasco" else ""
    top = d.names[r["top"][0][0]][0] if r["top"] else ""
    return portrait(d, r, name, "del gobierno autonómico", f"{BASE}comunidades/{s}/", f"Subvenciones {of_ if len(of_) < 26 else 'de ' + name}: quién las recibe",
                    f"El gobierno {of_} concedió {mill(r['eur'])} en subvenciones a entidades en {d.year}", f"El {pct(100 * sum(v) / r['eur'], 0)} fue para entidades privadas" + (f"; la que más recibió, {stop(top)}" if top else "."),
                    f"{mill(r['eur'])[:1].upper() + mill(r['eur'])[1:]} en {num(r['n'])} subvenciones {of_} en {d.year}: quién recibe más, cuáles se dieron sin convocatoria y cuánto tardó en registrarlas.", tiles, [("Subvenciones", f"/{BASE}"), ("Comunidades", f"/{BASE}comunidades/")], name, note)


def ministry(d: Data, s: str) -> Page:
    m = d.ministries[s]
    v = of(m)
    tiles = [(f"Concedido en {d.year}", me(m["eur"]), f"en {verb(m['n'], 'subvención', 'subvenciones')} a entidades"), ("Para entidades privadas", pct(100 * sum(v) / m["eur"], 0), me(sum(v))), ("Sin convocatoria y a uno solo", part(alone(m)), "del dinero para entidades privadas"),
             ("Fuera de plazo", part(late(m)), "registradas más tarde de lo que manda la ley")]
    top = d.names[m["top"][0][0]][0] if m["top"] else ""
    return portrait(d, m, m["name"], "del ministerio", f"{BASE}ministerios/{s}/", f"Ministerio de {m['name']}: subvenciones" if len(m["name"]) > 24 else f"Subvenciones del Ministerio de {m['name']}",
                    f"El Ministerio de {m['name']} concedió {mill(m['eur'])} en subvenciones a entidades en {d.year}", f"Incluye sus organismos y agencias." + (f" La entidad privada que más recibió fue {stop(top)}" if top else ""),
                    f"{mill(m['eur'])[:1].upper() + mill(m['eur'])[1:]} en subvenciones del Ministerio de {m['name']} en {d.year}: quién recibe más, cuáles se dieron sin convocatoria y cuánto tardó en registrarlas.", tiles, [("Subvenciones", f"/{BASE}"), ("Ministerios", f"/{BASE}ministerios/")], m["name"])


def index(d: Data, regions: bool) -> Page:
    src_ = d.regions if regions else d.ministries
    label, path = ("Comunidad", "comunidades") if regions else ("Ministerio", "ministerios")
    items = [(d.region(s) if regions else m["name"], s, m) for s, m in src_.items()]
    items.sort(key=lambda r: -r[2]["eur"])
    rows = [[link(f"/{BASE}{path}/{s}/", n), (me(m["eur"]), m["eur"]), *([(f"{num(m['eur'] / m['people'])} €" if m.get("people") else "", m["eur"] / m["people"] if m.get("people") else 0)] if regions else []), (me(sum(of(m))), sum(of(m))), (part(alone(m)), alone(m)), (part(late(m)), late(m)), (part(100 * m["late"][3] / m["late"][2]), 100 * m["late"][3] / m["late"][2])] for n, s, m in items]
    a = max((i for i in items if sum(of(i[2])) >= 5e7), key=lambda r: alone(r[2]))
    b = max(items, key=lambda r: late(r[2]))
    body = "".join([
        section("La comparación", table([label, ("Concedido", "n"), *([("Por habitante", "n")] if regions else []), ("Para entidades privadas", "n"), ("Sin convocatoria, a uno solo", "n"), ("Subvenciones fuera de plazo", "n"), ("Dinero fuera de plazo", "n")], rows, raw=(0,)),
                f'<p class="note">Subvenciones a entidades de {d.year}. «Sin convocatoria, a uno solo» es el porcentaje del dinero para entidades privadas.</p>', id="tabla"),
        section("Dos diferencias grandes", bullets([
            f"**{a[0]}** es {'la comunidad' if regions else 'el ministerio'} con más de 50 millones para entidades privadas que más da sin convocatoria a un solo beneficiario: el {part(alone(a[2]))}. La media de todas las administraciones es el {part(alone(d.all))}.",
            f"**{b[0]}** registró fuera de plazo el {part(late(b[2]))} de sus subvenciones. La media es el {part(late(d.all))}."]), id="diferencias"),
        limits(GRANTED, ONE, *(["El País Vasco no envía aún todos sus datos a la base nacional: sus cifras son un mínimo.", "Ceuta y Melilla no tienen cifra por habitante porque hacen también de ayuntamiento."] if regions else ["Un ministerio con pocas ayudas muy grandes puede cambiar mucho de un año a otro."])),
        section("De dónde salen los datos", prose(f"{src('bdns')}, consultada el {d.day}. [Descarga las tablas](/datos/#subvenciones)."), id="fuentes"),
    ])
    y = d.year
    return done(d, Page(path=f"{BASE}{path}/", title=f"Subvenciones por comunidad autónoma: quién da más y cómo ({y})" if regions else f"Subvenciones por ministerio: quién da más y cómo ({y})", eyebrow="Subvenciones", crumb="Comunidades" if regions else "Ministerios", body=body,
                        description=(f"Las 17 comunidades, Ceuta y Melilla comparadas en {y}: cuánto conceden en subvenciones, cuánto sin convocatoria a un solo beneficiario y cuántas registran fuera de plazo." if regions else f"Los 22 ministerios comparados en {y}: cuánto conceden en subvenciones, cuánto sin convocatoria a un solo beneficiario y cuántas registran fuera de plazo."),
                        h1=f"{items[0][0]}, {items[1][0]} y {items[2][0]} son {'las comunidades' if regions else 'los ministerios'} que más dinero conceden en subvenciones", dek=f"Datos de {y}, con la misma vara para {'todas' if regions else 'todos'}."))


# ---------------------------------------------------------------------- the section

def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    p, s = d.private, silent(d)
    fam = {f["slug"]: f for f in d.families}
    y = str(d.year)
    return [{"big": f"{num(p[3] / 1e6)} millones €", "text": f"en subvenciones a una sola entidad privada, sin convocatoria, en {y}.", "href": f"/{BASE}sin-convocatoria/"},
            {"big": part(late(d.all)), "text": f"de las subvenciones de {y} se registró fuera del plazo legal.", "href": f"/{BASE}registro-tarde/"},
            {"big": num(s[2]), "text": f"ayuntamientos dan ayudas y no han registrado ninguna convocatoria {d.span}.", "href": f"/{BASE}ayuntamientos-sin-convocatorias/"},
            {"big": me(fam["ugt"]["years"][y]), "text": f"en subvenciones a UGT en {y}; {me(fam['ccoo']['years'][y])} a CCOO y {me(fam['ceoe']['years'][y])} a CEOE y CEPYME.", "href": f"/{BASE}sindicatos-y-patronales/"}]


def pages(ctx):
    d = Data(ctx)
    # the search box: each union or employers' organisation once, with all its bodies; then everybody else, with or without a page
    found = [[f"{f['short']}, {f['full']}" if f["short"] not in f["full"] else f["full"], f["total"], f"sindicatos-y-patronales/{f['slug']}"] for f in d.families] + [[n, e, u] for n, _, u, e in d.index if not u.startswith("sindicatos")]
    ctx.write(f"{BASE}indice.json", json.dumps([[n, f"{me(e)} {d.span}", u, round(e / 1e3), 0, 0] for n, e, u in found], ensure_ascii=False, separators=(",", ":")))
    for make in (hub, without, unions, slow, towns, checks):
        yield make(d)
    yield ranking(d, "empresas")
    yield ranking(d, "sociedad")
    yield index(d, True)
    yield index(d, False)
    for s in d.regions:
        yield region(d, s)
    for s in d.ministries:
        yield ministry(d, s)
    for f in d.families:
        yield family(d, f)
    for o in d.orgs:
        yield org(d, o)
