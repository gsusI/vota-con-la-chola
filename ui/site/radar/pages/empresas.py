"""/empresas/: the groups of companies that win the most public contracts and what else is on record about each of them.

Every figure comes from data/empresas.json, written by etl/integridad_es/empresas_build.py from the official files and the open tables
of the other sections.

Rules of these pages: a group standing in two registers does not mean that one thing led to the other, so registers are never added
up into a score and every list goes by public money. Permits of former high officials show the office, never the name. A joint
venture is told apart, because nobody publishes the share of each partner."""
from __future__ import annotations

import json
import re

import kit
from kit import MUTED, SERIES, Page, bars, big_eur, bullets, cap, columns, dataset_ld, dumbbell, esc, eur, fecha, figure, join, link, num, num1, pct, prose, section, sources, stats, table

BASE = "empresas/"
PUBLISHED = "2026-12-23"
CSV = "/datos/empresas/"
PLACSP = "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"
BDNS = "https://www.infosubvenciones.es/bdnstrans/GE/es/concesiones"
GLEIF = "https://www.gleif.org/es/lei-data/gleif-golden-copy/download-the-golden-copy"
CNMV = "https://www.cnmv.es/portal/consultas/busqueda?id=25"
EU_REGISTER = "https://transparency-register.europa.eu/"
EU_CARD = "https://transparency-register.europa.eu/search-register-or-update/organisation-detail_es?id="
AGENDA = "https://analisi.transparenciacatalunya.cat/d/hd8k-y28e"
GVA = "https://gvaoberta.gva.es/es/activitats-d-influencia"
MADRID = "https://datos.madrid.es/"
SEPI = "https://www.sepi.es/es/sectores/empresas"
CNMC = "https://www.cnmc.es/"
SHOWN = 30                                          # groups in the first figure
WHY = {"cuentas": "La nombran las cuentas del grupo", "matriz": "Declara la misma matriz", "marca": "Lleva la marca del grupo", "ute": "Unión entre empresas del grupo"}
ENDED = {"confirmada": "Confirmada por los tribunales", "rebajada": "Rebajada", "sin sentencia en la página": "Sin sentencia conocida", "exenta de pagar por delatar": "Exenta por delatar el cártel"}
REGISTERS = (("cat", "Cataluña", "Generalitat de Catalunya"), ("val", "C. Valenciana", "Generalitat Valenciana"), ("mad", "Madrid", "Ayuntamiento de Madrid"), ("ue", "Bruselas", "Comisión Europea"))
STYLE = (
    ".mx{list-style:none;margin:8px 0 0;padding:0;font-size:.88rem;line-height:1.3}"
    ".mx li{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1.7fr) repeat(4,3.9rem) 3.9rem 3.9rem 4.6rem;gap:0 8px;align-items:center;min-height:40px;padding:4px 0;border-bottom:1px solid var(--grid);margin:0!important}"
    ".mx .he{color:var(--ink2);font-size:.76rem;align-items:end;border-bottom:1px solid #b9c0bd}.mx .he span{text-align:center}.mx .he span:nth-child(-n+2){text-align:left}"
    ".mx small{display:block;color:var(--ink2);font-size:.76rem;font-weight:400}.mx .mo{display:grid;grid-template-columns:minmax(0,1fr) 7.4rem;align-items:center;gap:8px}.mx .mo i{display:block;height:12px;border-radius:0 4px 4px 0;background:#2a78d6;min-width:2px}"
    ".mx .mo b{font-variant-numeric:tabular-nums;white-space:nowrap}.mx .c{border-radius:6px;text-align:center;padding:5px 2px;font-variant-numeric:tabular-nums;white-space:nowrap}.mx .c.on{background:#dbe8f8}.mx .c:not(.on){color:#9aa3a0}"
    "@media(max-width:760px){.mx .he{display:none}.mx li{grid-template-columns:1fr;gap:5px 0;padding:10px 0}.mx .c{display:none}.mx .c.on{display:inline-block;padding:3px 8px;margin:0 5px 5px 0}.mx .c.on:before{content:attr(data-l) ' ';color:var(--ink2)}.mx .cs{display:block}}"
    "@media(min-width:761px){.mx .cs{display:contents}.mx .u{display:none}}"
    "td small{display:block;color:var(--ink2)}"
)


def n_(v: int, one: str, several: str) -> str:
    return f"{num(v)} {one if v == 1 else several}"


def meur(v: float) -> str:
    """Millions of euros for a table: one decimal under a hundred."""
    return num1(v / 1e6) if abs(v) < 1e8 else num(v / 1e6)


def called(title: str) -> str:
    """Title of a contract without the closing full stop and the doubled apostrophes some buyers type."""
    title = re.sub(r"[’'´`]{2}", "'", title).rstrip(" .")
    return title + ")" * (title.count("(") == title.count(")") + 1 and not title.endswith("…"))


def small(v: float) -> str:
    """Millions for a table where a little money is not nothing."""
    return meur(v) if v >= 5e4 else "<0,1" if v else "·"


def share(v: float) -> str:
    """A percentage for a table, where a small part is never nothing."""
    return "<0,1 %" if 0 < v < 0.05 else pct(v, 1)


def low(text: str) -> str:
    return text[:1].lower() + text[1:] if text[1:2].islower() else text


class Data:
    def __init__(self, ctx):
        d = ctx.data("empresas.json")
        self.total, self.bands, self.compare, self.cat, self.top, self.groups = (d[k] for k in ("total", "bands", "compare", "catalonia", "top", "groups"))
        self.last, self.read = d["last"], d["read"]
        self.span = f"entre enero de {d['since']} y {fecha(self.last[:7])}"
        names = ctx.data("contratos/nombres.json")
        self.sn, self.bn = names["s"], names["b"]
        self.page = {g["slug"] for g in self.groups}
        state = ctx.data("contratos/nacional.json")["direct_level"]
        self.state = next(x["total_eur"] for x in state if x["level"] == "Estado")
        self.all = sum(x["total_eur"] for x in state)
        d3 = ctx.data("defensa.json")
        self.loans, self.lent = d3["groups"], {r["id"]: r for r in d3["loans"]}
        self.rejected = ctx.data("lobbies.json")["mapa"]["administraciones"][0]

    def firm(self, nif: str, fallback: str) -> str:
        name, slug = self.sn.get(nif, (fallback, None))
        return link(f"/contratos-publicos/empresa/{slug}/", name) if slug else esc(fallback or name)

    def buyer(self, nif: str | None, fallback: str) -> str:
        name, slug = self.bn.get(nif, (fallback, None))
        return link(f"/contratos-publicos/organismo/{slug}/", name) if slug else esc(fallback or name)

    def group(self, key: str, name: str) -> str:
        return link(f"/{BASE}{key}/", name) if key in self.page else esc(name)

    def label(self, x: dict) -> str:
        """A group with its page here, or the page a single company has among the contracts."""
        if x["page"]:
            return self.group(x["key"], x["name"])
        slug = self.sn.get(x["nif"], ("", None))[1]
        return link(f"/contratos-publicos/empresa/{slug}/", x["name"]) if slug and x["firms"] == 1 else esc(x["name"])


def crumbs() -> list[tuple[str, str]]:
    return [("Empresas", f"/{BASE}")]


def pub(d: Data) -> dict:
    return {"published": PUBLISHED, "modified": max(PUBLISHED, d.read), "kind": "article", "eyebrow": "Empresas · datos oficiales"}


def finder() -> str:
    return (f'<form class="finder" data-index="/{BASE}indice.json" data-base="/{BASE}" role="search"><label for="quien">Busca un grupo o una de sus empresas</label>'
            '<input id="quien" type="search" autocomplete="off" placeholder="Por ejemplo: Dragados, Quirónsalud, Indra"><ul></ul></form>')


def origin(d: Data, *extra: tuple[str, str, str]) -> str:
    return section("De dónde salen los datos", sources([
        ("Plataforma de Contratación del Sector Público", PLACSP, f"contratos adjudicados {d.span}, sin IVA"),
        ("Registro mundial de empresas (LEI)", GLEIF, "qué matriz declara cada una"), ("CNMV", CNMV, "cuentas anuales de los grupos que cotizan, con la lista de sus empresas"),
        ("Base de Datos Nacional de Subvenciones", BDNS, "ayudas concedidas desde 2022"),
        ("Agenda de la Generalitat de Catalunya", AGENDA, "reuniones de altos cargos desde 2016"), ("Registro de transparencia de la UE", EU_REGISTER, "organizaciones inscritas y reuniones con la Comisión"), *extra]),
        prose(f"Leídos el {fecha(d.read)}. Descarga [los grupos]({CSV}grupos.csv), [las empresas de cada uno]({CSV}empresas.csv) y [sus uniones temporales]({CSV}uniones.csv). Qué significa cada columna, en [datos abiertos](/datos/#empresas)."), id="fuentes")


# --- the first page ---------------------------------------------------------------------------------------------------------

def cells(x: dict) -> str:
    """What stands in each register. A register without the group shows a dot, and one that lists it without meetings shows «sí»."""
    out = []
    for key, short, whole in REGISTERS:
        v = x[key]
        tip = f"{x['name']}, {whole}: " + ("no consta" if v is None else "inscrito, sin reuniones publicadas" if not v else n_(v, "reunión publicada", "reuniones publicadas"))
        out.append(f'<span class="c{" on" if v is not None else ""}" data-l="{esc(short)}" data-tip="{esc(tip)}">{"·" if v is None else num(v) if v else "sí"}</span>')
    for v, short, tip in ((x["pue"], "Permisos", n_(x["pue"], "permiso a un ex alto cargo", "permisos a ex altos cargos")), (x["mul"], "Multas", f"{n_(x['mul'], 'multa', 'multas')} de la CNMC por pactar contratos, {big_eur(x['mul_eur'])}")):
        out.append(f'<span class="c{" on" if v else ""}" data-l="{short}" data-tip="{esc(x["name"])}: {esc(tip) if v else "no consta"}">{num(v) if v else "·"}</span>')
    v = x["sub"]
    out.append(f'<span class="c{" on" if v else ""}" data-l="Ayudas (M€)" data-tip="{esc(x["name"])}: {esc(big_eur(v)) if v else "sin"} {"en " if v else ""}subvenciones desde 2022">{small(v)}</span>')
    return "".join(out)


def matrix(d: Data) -> str:
    rows, most = d.top[:SHOWN], d.top[0]["eur"]
    head = '<li class="he" aria-hidden="true"><span>Grupo</span><span>Contratos ganados (M€)</span><div class="cs">' + "".join(f"<span>{esc(x)}</span>" for x in ("Cataluña", "C. Valen­ciana", "Madrid", "Bruse­las", "Permisos", "Multas", "Ayudas (M€)")) + "</div></li>"
    body = "".join(f'<li><span>{d.label(x)}<small>{n_(x["firms"], "empresa", "empresas")}</small></span><span class="mo"><i style="width:{100 * x["eur"] / most:.1f}%"></i><b>{num(x["eur"] / 1e6)}<span class="u"> M€</span><small>{f"y {num(x["ute"][1] / 1e6)} en uniones" if x["ute"][1] >= 5e5 else ""}</small></b></span><div class="cs">{cells(x)}</div></li>' for x in rows)
    return f'<ul class="mx">{head}{body}</ul>'


def whole_table(d: Data) -> str:
    v = lambda x: ("·", -1) if x is None else (num(x), x)                                                                                          # noqa: E731
    rows = [[d.label(x), (meur(x["eur"]), round(x["eur"])), (meur(x["ute"][1]) if x["ute"][1] else "·", round(x["ute"][1])), (meur(x["sub"]) if x["sub"] else "·", round(x["sub"])),
             v(x["cat"]), v(x["val"]), v(x["mad"]), v(x["ue"]), (num(x["pue"]) if x["pue"] else "·", x["pue"]), (num(x["mul"]) if x["mul"] else "·", x["mul"])] for x in d.top]
    return table([("Grupo o empresa", "w"), ("Contratos (M€)", "n"), ("En uniones (M€)", "n"), ("Ayudas (M€)", "n"), ("Cataluña", "n"), ("C. Valenciana", "n"), ("Madrid", "n"), ("Bruselas", "n"), ("Permisos", "n"), ("Multas", "n")], rows, raw=(0,), filter_label="Busca un grupo",
                 limit_note=f"Un punto quiere decir que no consta. Un cero, que está inscrito y no hay reuniones publicadas. [Descarga la tabla entera]({CSV}grupos.csv).")


def unions(d: Data) -> str:
    """The joint ventures with the most money among the ones where a group of ours is known to be."""
    seen: dict[tuple, list] = {}
    for g in d.groups:
        for u in g["unions"]:
            seen.setdefault((u[0], u[6]), [u, []])[1].append((g["slug"], g["name"], u[8]))
    best = sorted(seen.values(), key=lambda x: (-x[0][2], x[0][0]))[:10]
    part = lambda s: f" ({num1(s)} %)" if s else ""                                                                                                 # noqa: E731
    return table([("Unión", "w"), ("Grupos que hemos encontrado dentro", "w"), ("Millones €", "n"), ("Quién compra", "w")],
                 [[link(u[6], u[0]), join([f"{d.group(k, n)}{part(s)}" for k, n, s in who]), (meur(u[2]), u[2]), d.buyer(u[4], u[3])] for u, who in best], raw=(0, 1, 3),
                 caption="Las diez uniones con más dinero en las que está alguno de los grupos con página. Entre paréntesis, su parte cuando la dicen sus cuentas.")


def hub(d: Data) -> Page:
    t, u, c = d.total, d.total["unions"], d.compare["lob"]
    first, rest = d.bands[0], d.bands[3:]
    tail = 100 * sum(b["lobby"] for b in rest) / sum(b["groups"] for b in rest)
    shown = d.top[:SHOWN]
    listed, fined, moved = (sum(any(k in x["kinds"] for k in (kind,)) for x in shown) for kind in ("lob", "mul", "pue"))
    names = [f"Los {num(first['to'])} primeros"] + [f"Del {num(b['from'])} al {num(b['to'])}" for b in d.bands[1:-1]] + [f"Los {num(d.bands[-1]['groups'])} siguientes"]
    one = d.top[0]
    tiles = stats([
        ("En un registro de lobbies", f"{num(first['lobby'])} de {num(first['groups'])}", "grupos que más contratos ganan"),
        ("Su parte del dinero", pct(100 * t["lobby_eur"] / t["eur"], 0), f"de los contratos es para los {num(t['lobby'])} grupos inscritos"),
        ("Los 100 primeros", pct(100 * t["top100_eur"] / t["eur"], 0), f"del dinero, entre {num(t['groups'])} grupos y empresas"),
        ("Sin saber para quién", big_eur(u["eur"]), "a uniones de empresas: no se publica el reparto"),
    ])
    fig = figure("quien-es-quien", f"{cap(one['name'])} es el grupo que más gana: {num(one['eur'] / 1e6)} millones desde 2024",
                 matrix(d), dek=f"Los {SHOWN} grupos con más dinero en contratos y lo que consta de cada uno en los registros públicos. {num(listed)} están en algún registro de lobbies; {num(moved)} han sido destino de ex altos cargos con permiso y {num(fined)} tienen multas por pactar contratos.",
                 source=f"[Contratación pública]({PLACSP}), [agendas](/lobbies/) y [registros de lobbies](/lobbies/), [permisos](/puertas-giratorias/), [CNMC](/contratos-publicos/carteles/) y [subvenciones](/subvenciones/). Datos hasta el {fecha(d.last)}.",
                 notes="Cataluña, C. Valenciana, Madrid (ciudad) y Bruselas: reuniones publicadas; «sí» es inscrito sin reuniones. Permisos: ex altos cargos autorizados a trabajar en el grupo desde 2014. Multas: por cárteles en contratos públicos, sin las anuladas. Ayudas: desde 2022. Figurar en varias casillas no quiere decir que una cosa lleve a la otra.")
    size = figure("tamano", f"En los registros de lobbies están {num(first['lobby'])} de los 100 que más ganan y {num1(tail)} de cada 100 a partir del puesto 1.000",
                  bars([(n, 100 * b["lobby"] / b["groups"], None, None, f"{num(b['lobby'])} de {num(b['groups'])}") for n, b in zip(names, d.bands)], lambda v: pct(v, 0 if v >= 10 else 1), top=100),
                  dek="Porcentaje de grupos y empresas que está en algún registro de lobbies, según su puesto por dinero ganado.", source=f"[Contratación pública]({PLACSP}) y registros de Cataluña, la Comunitat Valenciana, la ciudad de Madrid y la Unión Europea.",
                  notes="Un grupo grande tiene más que defender y más medios. Además, una empresa pequeña de una comunidad sin registro no puede aparecer en ninguno.",
                  table_html=table(["Puesto por dinero", ("Grupos y empresas", "n"), ("En un registro", "n"), ("Ganado (M€)", "n"), ("Por los inscritos (M€)", "n")], [[n, num(b["groups"]), num(b["lobby"]), num(b["eur"] / 1e6), num(b["lobby_eur"] / 1e6)] for n, b in zip(names, d.bands)], sort=False))
    a, b = c["solo"]["resto"], c["sin"]["salud"]
    ask = section("¿Ganan más por hacer lobby?", prose(
        f"Los que más ganan están en los registros, pero eso no dice por qué ganan. Fuera de la sanidad, al comparar compras iguales, los inscritos se quedan sin rivales casi las mismas veces que los demás: {pct(100 * a['like'][0], 0)} frente a {pct(100 * a['like'][1], 0)}. En la sanidad sí hay diferencia: reciben sin anuncio previo el {pct(100 * b['like'][0], 0)} de sus contratos y los demás, el {pct(100 * b['like'][1], 0)}.",
        f"[La comparación completa, y qué pasa antes y después de una reunión](/{BASE}lobby-y-contratos/)."), id="lobby")
    state = section("El mayor comprador no dice con quién se reúne", prose(
        f"El Estado adjudica el {pct(100 * d.state / d.all, 0)} del dinero de los contratos, más que las comunidades o los ayuntamientos. No tiene registro de lobbies: el que creó el Gobierno [duró tres semanas](/lobbies/registro-estatal/), hasta que el Congreso lo rechazó en septiembre de 2026. Lo que hacen estos grupos ante los ministerios no sale en esta página porque no se publica."), id="estado")
    joint = section(f"El {pct(100 * u['eur'] / (u['eur'] + t['eur']), 0)} del dinero va a uniones de empresas", prose(
        f"Varias empresas pueden presentarse juntas en una unión temporal (UTE). El contrato sale a nombre de la unión y no se publica cuánto es para cada una, así que ese dinero va aparte y no se suma a ningún grupo. Son {num(u['unions'])} uniones con {big_eur(u['eur'])}.",
        f"Hemos buscado quién está dentro en el nombre de la unión y en las cuentas de los grupos. En {num(u['known'])} hay al menos uno de los grupos con página, y suman el {pct(100 * u['known_eur'] / u['eur'], 0)} de ese dinero."), unions(d), id="uniones")
    all_ = section(f"Los {num(len(d.top))} grupos y empresas que más ganan", prose("Las columnas de Cataluña, C. Valenciana, Madrid y Bruselas son reuniones publicadas."), whole_table(d), id="tabla")
    top5 = join([f"{x['name']} ({num(x['eur'] / 1e6)} millones €)" for x in d.top[:5]])
    q, ld = kit.faq([
        ("¿Qué empresas ganan más contratos públicos en España?", f"Por grupos, desde enero de 2024: {top5}. Sin contar lo que ganan en uniones con otras empresas."),
        ("¿Cómo sabéis de qué grupo es cada empresa?", "Por tres pruebas: la nombran las cuentas del grupo, declara su matriz en el registro mundial de empresas o lleva la marca del grupo en su nombre oficial. En España no hay un registro abierto que diga de quién es cada empresa."),
        ("¿Estar en un registro de lobbies es malo?", "No. Inscribirse y publicar las reuniones es cumplir la norma. Quien habla con un cargo público y no lo publica no sale en ninguna lista."),
        ("¿Por qué falta mi empresa?", f"Tienen página {num(len(d.groups))} grupos: los que reúnen varias empresas, constan en tres registros o más y reciben más dinero público. Las demás están en [contratos públicos](/contratos-publicos/empresas/), si están entre las que más ganan, y en la [tabla descargable]({CSV}empresas.csv)."),
    ])
    limits = section("Qué no dicen estos datos", bullets([
        "Figurar en varios registros no quiere decir que una cosa lleve a la otra.",
        "No constar no quiere decir que no haya lobby: el Estado y la mayoría de las comunidades no tienen registro.",
        "El grupo es el de hoy. Lo que una empresa ganó o la multa que recibió con otro dueño cuenta en su grupo actual.",
        "Es lo adjudicado sin IVA, no lo cobrado. Un acuerdo marco es un techo de gasto y no suma.",
        "Las ONG, las universidades y las empresas públicas también aparecen en los registros; aquí solo tienen página los grupos de empresas.",
    ]))
    p = Page(path=BASE, title="Grandes empresas: contratos públicos, lobby, multas y ayudas", crumb="Empresas",
             description=f"Cuánto ganan en contratos públicos {num(len(d.groups))} grupos de empresas, con quién se reúnen, qué ayudas reciben y qué multas tienen. {num(first['lobby'])} de los 100 primeros están en un registro de lobbies.",
             h1=f"{num(first['lobby'])} de los 100 grupos que más contratos públicos ganan están en un registro de lobbies",
             dek="Juntamos por grupo lo que publican por separado diez registros oficiales: contratos, ayudas, reuniones con cargos públicos, multas y permisos a ex altos cargos.",
             body=finder() + tiles + fig + ask + size + state + joint + all_ + q + limits + origin(d, ("CNMC", CNMC, "multas por cárteles en contratos públicos"), ("SEPI", SEPI, "participaciones del Estado")), style=STYLE, card=(f"{num(first['lobby'])} de 100", "de los grupos que más contratos ganan están en un registro de lobbies"), **pub(d))
    p.ld = [kit.article_ld(p), ld, dataset_ld(BASE, "Grupos de empresas y registros públicos de España", "Contratos, subvenciones, reuniones de lobby, permisos a ex altos cargos, multas por cárteles y prohibiciones de contratar, por grupo de empresas.",
                                              [(f"{CSV}{x}.csv", "text/csv") for x in ("grupos", "empresas", "uniones", "comparacion", "reuniones-y-contratos")], [("Plataforma de Contratación del Sector Público", PLACSP), ("GLEIF", GLEIF), ("Registro de transparencia de la UE", EU_REGISTER)], f"2022-01-01/{d.last}", d.read,
                                              ["contratos públicos", "grupos de empresas", "lobby", "UTE", "subvenciones"])]
    return p


# --- does lobbying go with winning more? --------------------------------------------------------------------------------------

def points(x: dict) -> str:
    """'+2,0 puntos (entre 0,6 y 3,7)'."""
    sign = lambda v: ("+" if v > 0 else "−" if v < 0 else "") + num(abs(v), 1)                                                                       # noqa: E731
    return f"{sign(100 * x['diff'])} (de {sign(100 * x['low'])} a {sign(100 * x['high'])})"


def article(d: Data) -> Page:
    lob, cat, t = d.compare["lob"], d.cat, d.total
    f = cat["first"]
    rows = [(f"{name}: {where}", lob[o][c]) for o, name in (("solo", "Un solo candidato"), ("sin", "Sin anuncio previo"), ("rebaja", "Rebaja en el precio")) for c, where in (("resto", "todo menos sanidad"), ("salud", "sanidad"))]
    s, h = lob["solo"]["resto"], lob["sin"]["salud"]
    sure = lambda x: x["low"] > 0 or x["high"] < 0                                                                                                 # noqa: E731
    assert not sure(lob["solo"]["resto"]) and not sure(lob["sin"]["resto"]) and not sure(lob["rebaja"]["resto"]) and all(sure(lob[o]["salud"]) for o in ("solo", "sin", "rebaja")), "the title says where the difference is"
    tiles = stats([
        ("Del dinero de los contratos", pct(100 * t["lobby_eur"] / t["eur"], 0), f"es para los {num(t['lobby'])} grupos inscritos como lobby"),
        ("Un solo candidato, fuera de la sanidad", f"{pct(100 * s['like'][0], 0)} y {pct(100 * s['like'][1], 0)}", "inscritos y no inscritos, en compras iguales"),
        ("Sin anuncio previo, en sanidad", f"{pct(100 * h['like'][0], 0)} y {pct(100 * h['like'][1], 0)}", "inscritos y no inscritos, en compras iguales"),
        ("Contratos tras la primera reunión", f"{num(f['awards'][1])}", f"en el año siguiente; {num(f['awards'][0])} en el anterior"),
    ])
    fig = figure("iguales", "Los inscritos como lobby compiten menos en la sanidad; en lo demás no hay diferencia clara",
                 dumbbell([(n, 100 * x["like"][1], 100 * x["like"][0]) for n, x in rows], "Los demás", "Inscritos como lobby", lambda v: pct(v, 0)),
                 dek="Contratos del mismo organismo, el mismo tipo de producto y un tamaño parecido, ganados por un grupo inscrito y por otro que no lo está. En porcentaje.",
                 source=f"[Contratación pública]({PLACSP}) {d.span} y registros de lobbies de Cataluña, la Comunitat Valenciana, la ciudad de Madrid y la Unión Europea.",
                 notes="«Un solo candidato»: licitaciones abiertas a las que solo se presentó quien ganó. «Sin anuncio previo»: negociados sin publicidad. «Rebaja»: cuánto bajó el precio sobre el máximo anunciado.",
                 table_html=table(["Qué se compara", ("Inscritos", "n"), ("Los demás", "n"), ("Diferencia y margen, en puntos", "n"), ("Contratos comparados", "n")], [[n, pct(100 * x["like"][0], 1), pct(100 * x["like"][1], 1), points(x), num(x["used"])] for n, x in rows], sort=False,
                                  limit_note=f"El margen del 95 % sale de repetir la cuenta 400 veces sorteando grupos enteros. Si incluye el cero, la diferencia puede ser casualidad. [Tabla completa]({CSV}comparacion.csv)."))
    raw = lob["solo"]["cpv4"]
    read = section("Por qué hay que comparar compras iguales", prose(
        f"Si se comparan todos los contratos sin más, los inscritos se quedan sin rivales el {pct(100 * raw['raw'][0], 0)} de las veces y los demás, el {pct(100 * raw['raw'][1], 0)}. Parece mucho, pero venden otras cosas y a otros organismos. Con la misma compra, la distancia baja a {num1(100 * raw['diff'])} puntos, y la mayor parte de lo que queda está en los medicamentos y los productos sanitarios.",
        "En la sanidad hay una explicación posible que estos datos no pueden descartar. Un medicamento con patente solo lo vende una empresa, así que el hospital compra sin concurso o recibe una sola oferta. Las farmacéuticas con patentes suelen ser grandes, y las grandes suelen estar inscritas."), id="iguales-por-que")
    big = [a for a in cat["areas"] if a["eur"] >= 5e7][:9]
    share = lambda a, k: 100 * a[k] / a["eur"]                                                                                                      # noqa: E731
    before = figure("antes-y-despues", f"En Cataluña, el {pct(100 * cat['before'] / cat['eur'], 0)} del dinero fue a grupos que se habían reunido con ese departamento en el último año",
                    dumbbell([(a["name"], share(a, "after"), share(a, "before")) for a in big], "Reunión en el año siguiente", "Reunión en el año anterior", lambda v: pct(v, 0), top=100),
                    dek=f"Parte del dinero de cada departamento que ganaron grupos con alguna reunión en él. En el año siguiente a la adjudicación la cifra es parecida: el {pct(100 * cat['after'] / cat['eur'], 0)}.",
                    source=f"[agenda]({AGENDA}) y [registro de contratos](https://analisi.transparenciacatalunya.cat/d/ybgg-dgi6) de la Generalitat, de {fecha(cat['from'][:7])} a {fecha(cat['to'][:7])}. {num(cat['n'])} contratos, {big_eur(cat['eur'])}.",
                    notes=f"Sin las uniones de empresas ({num(cat['joint'][0])} contratos, {big_eur(cat['joint'][1])}): no se sabe quién se reunió en su nombre. Solo departamentos con más de 50 millones.",
                    table_html=table(["Departamento", ("Contratos (M€)", "n"), ("Reunión antes (M€)", "n"), ("Reunión después (M€)", "n"), ("Grupos con contratos", "n"), ("Con reunión antes", "n")], [[a["name"], meur(a["eur"]), meur(a["before"]), meur(a["after"]), num(a["groups"]), num(a["met"])] for a in cat["areas"]], sort=False))
    people = section("Se reúnen antes y también después", prose(
        "Si la reunión sirviera sobre todo para ganar el contrato, cabría esperar muchas más antes que después. No es lo que se ve: quien vende a un departamento se reúne con él de forma habitual. La agenda no dice de qué contrato se habló.",
        f"En Presidencia, {num(cat['areas'][[a['id'] for a in cat['areas']].index('presidencia')]['before'] / 1e6)} de {num(cat['areas'][[a['id'] for a in cat['areas']].index('presidencia')]['eur'] / 1e6)} millones fueron a grupos con reunión previa. De ella depende el centro que compra la informática y la telefonía de la Generalitat (CTTI)."),
        table([("Grupo", "w"), ("Contratos (M€)", "n"), ("Reuniones desde 2016", "n"), ("Departamento", "w")], [[d.group(next((g["slug"] for g in d.groups if g["name"] == p["name"]), ""), p["name"]) if p["page"] else d.firm(p["key"], p["name"]), (num1(p["eur"] / 1e6), p["eur"]), num(p["meetings"]), esc(p["area"])] for p in cat["pairs"]], raw=(0, 3),
              caption="Los quince grupos con más dinero en un departamento con el que se habían reunido en el último año."), id="habituales")
    new = section("La primera reunión cambia poco", prose(
        f"Miramos {num(f['pairs'])} primeras reuniones: un grupo que llevaba al menos dos años sin ver a un departamento. {num(f['any'])} ganaron allí algún contrato de 15.000 € o más en el año anterior o en el siguiente. **{num(f['won_before'])} ya habían ganado antes y {num(f['won_after'])} ganaron después.** {num(f['only_after'])} solo ganaron después y {num(f['only_before'])}, solo antes.",
        f"Los contratos pasan de {num(f['awards'][0])} a {num(f['awards'][1])}. Con el margen de error ({num(f['ratio'][1], 2)} a {num(f['ratio'][2], 2)} veces), puede ser casualidad. Frente a lo que ganaron esos mismos grupos en otros departamentos, la subida es mayor, de {num(100 * (f['against'][0] - 1))} %, con un margen que va del {num(100 * (f['against'][1] - 1))} al {num(100 * (f['against'][2] - 1))} %. Es el único indicio a favor, y es débil."), id="primera")
    m, p = d.compare["mul"], d.compare["pue"]
    other = section("Tampoco cambia con las multas ni con los ex altos cargos", prose("Hicimos la misma comparación con los grupos multados por pactar contratos y con los que han sido destino de ex altos cargos. En ninguno aparece una diferencia que no pueda ser casualidad."),
                    table([("En compras iguales", "w"), ("Un solo candidato", "n"), ("Los demás", "n"), ("Sin anuncio previo", "n"), ("Los demás ", "n")], [
                        ["Multados por pactar contratos", *(pct(100 * m[o]["cpv4"]["like"][i], 1) for o in ("solo", "sin") for i in (0, 1))],
                        ["Destino de ex altos cargos con permiso", *(pct(100 * p[o]["cpv4"]["like"][i], 1) for o in ("solo", "sin") for i in (0, 1))]], sort=False), id="otros")
    assert not any(sure(x[o]["cpv4"]) for x in (m, p) for o in ("solo", "sin"))
    q, ld = kit.faq([
        ("¿Ganan más contratos las empresas que hacen lobby?", f"Sí en total: {num(t['lobby'])} grupos inscritos se llevan el {pct(100 * t['lobby_eur'] / t['eur'], 0)} del dinero. Pero los grandes se inscriben mucho más que los pequeños. Con compras iguales, la diferencia de competencia solo se ve en la sanidad."),
        ("¿Prueba esto que el lobby no influye?", "No. Medimos competencia y precio. Una reunión puede influir en qué se compra, cuándo o con qué requisitos, y eso no se ve en estos datos."),
        ("¿Por qué Cataluña?", "Porque publica con qué grupo fue cada reunión, con qué cargo y qué día, y también todos sus contratos. El Estado no publica lo primero."),
    ])
    limits = section("Qué no dicen estos datos", bullets([
        "Que dos cosas coincidan no prueba que una cause la otra, ni que no.", "Hay lobby sin registrar, y entonces ese grupo está en el lado de «los demás».", "Un requisito hecho a medida no se ve comparando el resultado: haría falta leer los pliegos.",
        "En la Generalitat, el departamento que se reúne no siempre es la oficina que firma la compra."]))
    p_ = Page(path=f"{BASE}lobby-y-contratos/", title="¿Ganan más contratos las empresas que hacen lobby?", crumb="Lobby y contratos", crumbs=crumbs(),
              description=f"Los grupos inscritos como lobby ganan el {pct(100 * t['lobby_eur'] / t['eur'], 0)} del dinero de los contratos públicos. Comparamos compras iguales, y qué pasa antes y después de cada reunión en Cataluña.",
              h1="Quien hace lobby gana más contratos. En compras iguales, compite menos en la sanidad y casi igual en el resto",
              dek=f"Cruzamos los contratos públicos {d.span} con los registros de lobbies y la agenda de los altos cargos catalanes.",
              body=tiles + fig + read + before + people + new + other + q + limits + origin(d), card=(pct(100 * t["lobby_eur"] / t["eur"], 0), "del dinero de los contratos públicos es para grupos inscritos como lobby"), **pub(d))
    p_.ld = [kit.article_ld(p_), ld]
    return p_


# --- one page per group --------------------------------------------------------------------------------------------------------

def often(hit: int, base: int, expected: float) -> str:
    return f"en {num(hit)} de {num(base)} licitaciones ({pct(100 * hit / base, 0)}). Vendiendo lo mismo a los mismos organismos, lo esperable serían {num(expected)}"


def facts(d: Data, g: dict) -> list[str]:
    """What stands out, in sentences. Each one has its section below."""
    out = []
    base, hit, exp = g["solo"]
    if base >= 30:
        out.append(f"**Única candidata** {often(hit, base, exp)}.")
    n, _, exp = g["direct"]
    if n:
        out.append(f"**{n_(n, 'contrato', 'contratos')} sin anuncio previo**, por {big_eur(g['direct_eur'])}" + (f": el {pct(100 * g['direct_eur'] / g['eur'], 0)} de lo que ganó" if g["eur"] else "") + (f". Lo esperable serían {num(exp)}." if exp >= 3 else "."))
    if g["stake"]:
        out.append(f"**El Estado es {'cliente y ' if g['n'] else ''}accionista**: la [SEPI]({SEPI}) tiene el {num1(g['stake'])} %.")
    if (x := d.loans.get(g["slug"])):
        own, joint = x["own"], x["union"]
        out.append(f"**Préstamos del Estado sin intereses**: {big_eur(own[1])} a sus empresas" + (f" y {big_eur(joint[1])} a uniones en las que participa" if joint[1] else "") + ". [Uno por uno](/contratos-publicos/defensa/)." if own[1] else
                   f"**Préstamos del Estado sin intereses**: {big_eur(joint[1])} a uniones en las que participa. [Uno por uno](/contratos-publicos/defensa/).")
    if g["mul"]:
        out.append(f"**{n_(g['mul'], 'multa', 'multas')} por pactar contratos públicos**, {big_eur(g['mul_eur'])} al ponerse.")
    if g["pue"]:
        out.append(f"**{n_(g['pue'], 'permiso', 'permisos')} a ex altos cargos** para trabajar en el grupo.")
    if g["vet"]:
        out.append(f"**{n_(g['vet'], 'prohibición', 'prohibiciones')} de contratar en vigor.**")
    return out


def lobby(d: Data, g: dict) -> str:
    x, rows = g["lobby"], []
    for name, card, n, a, b, area in x["cat"]:
        rows.append(["Generalitat de Catalunya", link(card, name) if card else esc(name), (num(n), n), f"Del {fecha(a)} al {fecha(b)}, sobre todo con {esc(low(area))}" if n > 1 and area else (f"El {fecha(a)}" if a else "Inscrita, sin reuniones")])
    for name, n, posts in x["val"]:
        rows.append(["Generalitat Valenciana", esc(name), (num(n), n), f"Con {n_(posts, 'alto cargo', 'altos cargos')}, desde 2021" if n else "Inscrita, sin reuniones"])
    for name, n in x["mad"]:
        rows.append(["Ayuntamiento de Madrid", esc(name), (num(n), n), "Actos de su agenda con actividad de lobby, desde 2023"])
    for id_, name, _, since, n, last, passes, cost, _ in x["ue"]:
        spent = f"; declara gastar {'menos de 10.000' if cost[1] < 1e4 else f'entre {num(cost[0])} y {num(cost[1] + 1)}'} € al año" if cost else ""
        rows.append(["Comisión Europea", link(EU_CARD + id_, name), (num(n), n), f"Inscrita desde {since[:4]}{spent}" + (f"; {n_(passes, 'persona', 'personas')} con pase para el Parlamento" if passes else "")])
    rows.sort(key=lambda r: -r[2][1])
    return section("Con qué cargos públicos se reúne", prose("Lo que publican las cuatro administraciones que dicen con qué grupo se reúnen. El Gobierno central no lo publica."),
                   table([("Administración", "w"), ("Quién está inscrito", "w"), ("Reuniones", "n"), ("Detalle", "w")], rows, raw=(1, 3)),
                   '<p class="note">Las administraciones no cuentan lo mismo, así que no se suman. En Bruselas, la ficha de la matriz vale para todo el grupo.</p>', id="lobby")


def group(d: Data, g: dict) -> Page:
    name, tot = g["name"], g["eur"] or 1
    also = f" ({g['also']})" if g["also"] else ""
    aids = [(y, v) for y, v in g["sub_years"] if v]
    ute = g["ute"]
    share_n, share_eur, part = g["share"]
    meetings = [(g[k], where) for k, where in (("cat", "en Cataluña"), ("ue", "con la Comisión Europea"), ("val", "en la C. Valenciana"), ("mad", "en la ciudad de Madrid")) if g[k]]
    listed = any(g[k] is not None for k in ("cat", "val", "mad", "ue"))
    tiles = [("Ganado en contratos", big_eur(g["eur"]) if g["n"] else "Nada", (f"{n_(g['n'], 'adjudicación', 'adjudicaciones')} de {n_(g['buyers'], 'organismo', 'organismos')}" if g["n"] else "no consta ninguna adjudicación") + f" {d.span}"),
             ("En uniones con otras empresas", big_eur(ute[1]) if ute[1] else "Nada", (f"su parte, donde se conoce: {big_eur(part)} de {big_eur(share_eur)}" if share_n else f"{n_(ute[0], 'contrato entero', 'contratos enteros')}; no se publica su parte") if ute[1] else "no consta en ninguna unión temporal"),
             ("Reuniones publicadas", f"{num(meetings[0][0])}" if meetings else "0" if listed else "No consta", f"{meetings[0][1]}" + (f"; {join([f'{num(v)} {w}' for v, w in meetings[1:]])}" if meetings[1:] else "") if meetings else "inscrito en un registro de lobbies, sin reuniones" if listed else "en ninguno de los cuatro registros de lobbies"),
             ("Subvenciones desde 2022", big_eur(g["sub"]) if g["sub"] else "Ninguna", f"la mayor parte en {max(aids, key=lambda x: x[1])[0]}" if len(aids) > 1 else f"en {aids[0][0]}" if aids else "en la base nacional")]
    body = [stats(tiles)]
    if (f := facts(d, g)):
        body.append(section("Lo más destacado", bullets(f), id="resumen"))
    if g["top"]:
        body.append(section(f"Quién contrata a {name}", table([("Organismo", "w"), ("Contratos", "n"), ("Importe", "n"), ("Del total", "n")], [[d.buyer(k, nm), num(n), (big_eur(e), round(e or 0)), (share(100 * (e or 0) / tot), e or 0)] for k, nm, n, e in g["top"]], raw=(0,)), id="organismos"))
    if g["big"]:
        offers = lambda o, p: "Sin anuncio previo" if p == "3" else "Una oferta" if o == 1 else f"{num(o)} ofertas" if o else "Sin dato"                        # noqa: E731
        names = {m[0]: m[1] for m in g["members"]}
        body.append(section("Sus mayores contratos", table([("Contrato y empresa", "w"), ("Importe", "n"), ("Competencia", "nw"), ("Organismo", "w"), ("Fecha", "nw")],
                                                            [[f"{link(url, called(title))}<small>{esc(names.get(w, ''))}</small>", (big_eur(e), round(e)), (offers(o, p), o or 0), d.buyer(b, bn or ""), (fecha(day), day)] for w, b, bn, title, e, o, p, day, url in g["big"]], raw=(0, 3)), id="contratos"))
    if len(g["years"]) > 1:
        body.append(section("Cuánto gana cada año", columns([(str(y), e) for y, _, e in g["years"]], big_eur), f'<p class="note">Según la fecha de adjudicación, sin IVA y sin uniones con otras empresas. {d.last[:4]} llega hasta {fecha(d.last[:7])}.</p>', id="anos"))
    if g["unions"]:
        rows = [[link(url, called(u)) + (f"<small>{esc(cap(called(title)))}</small>" if title and low(title) != low(u) else ""), (small(e), e), (f"{num1(sh)} %" if sh else "no se sabe", sh or 0), d.buyer(b, by), (fecha(day), day)] for u, _, e, by, b, title, url, day, sh, _, _ in g["unions"]]
        body.append(section("En uniones con otras empresas", prose(f"{name} está en {n_(ute[0], 'contrato', 'contratos')} de uniones temporales (UTE) por {big_eur(ute[1])}. Esa cifra es de la unión entera." + (f" Sus cuentas dicen qué parte tiene en {n_(share_n, 'de ellos', 'de ellos')}: {big_eur(part)} de {big_eur(share_eur)}." if share_n else " No se publica cuánto es para cada empresa.")),
                            table([("Unión", "w"), ("Millones €", "n"), ("Su parte", "n"), ("Organismo", "w"), ("Fecha", "nw")], rows, raw=(0, 3), limit_note=" ".join(x for x in ("Con el 100 %, todas las empresas de la unión son del grupo." if any(u[8] == 100 for u in g["unions"]) else "", f"Las {num(len(rows))} mayores. [Descarga todas]({CSV}uniones.csv)." if ute[0] > len(rows) else "") if x)), id="uniones"))
    if (x := d.loans.get(g["slug"])):
        lent = sorted((d.lent[i] for i in x["loans"]), key=lambda r: -r["eur"])
        body.append(section("Préstamos del Estado sin intereses", prose("Dinero que Industria adelanta para fabricar material militar y que se devuelve años después."),
                            table([("Programa", "w"), ("Millones €", "n"), ("Quién lo recibe", "w"), ("Decreto", "nw")], [[esc(r["name"]), (meur(r["eur"]), r["eur"]), esc(r["who"]), (link(r["decree"][3], fecha(r["decree"][1])), r["decree"][1])] for r in lent], raw=(0, 2, 3)), prose("[Cómo funcionan y qué falta por publicar](/contratos-publicos/defensa/)."), id="prestamos"))
    if listed:
        body.append(lobby(d, g))
    if g["permits"]:
        body.append(section("Ex altos cargos con permiso para trabajar en el grupo", prose("La Oficina de Conflictos de Intereses autoriza a quien deja un alto cargo y quiere trabajar en una empresa. Tener permiso no quiere decir que aceptara el puesto."),
                            table([("Cargo que dejó", "w"), ("Ministerio", "w"), ("Permiso para", "w"), ("Dejó el cargo", "nw"), ("Permiso", "nw")], [[a, b, to, (fecha(c), c), (fecha(e), e)] for a, b, c, to, e in g["permits"]]), prose("[Todos los permisos desde 2014](/puertas-giratorias/lista/)."), id="permisos"))
    if g["fines"]:
        body.append(section("Multas por pactar contratos públicos", prose("De la Comisión Nacional de los Mercados y la Competencia (CNMC). La multa es de la empresa: puede ser de cuando pertenecía a otro grupo."),
                            table([("Caso", "w"), ("Empresa", "w"), ("Decisión", "nw"), ("Multa", "n"), ("Hoy", "n"), ("Qué ha pasado", "w")], [[link(url, case), esc(firm), (fecha(day), day), (eur(v), v), ("sin dato" if now is None else eur(now), now or 0), esc(ENDED.get(state, cap(state)))] for _, case, day, firm, v, state, now, url in g["fines"]], raw=(0, 1, 5)),
                            prose("[Los casos, uno por uno](/contratos-publicos/carteles/)."), id="multas"))
    for firm, who, body_, where, why, since, until, url in g["bans"]:
        bank = who == "Banco Mundial"
        text = (f"El Banco Mundial tiene a {firm} en su lista de empresas vetadas {f'hasta el {fecha(until)}' if until else 'sin fecha de fin'}, por {why} en {body_}. Lo decidió el {where} y no impide contratar con la Administración española. [La lista completa](/contratos-publicos/vetadas/banco-mundial/)." if bank else
                f"{firm} no puede contratar {f'con {where}' if where else ''} desde el {fecha(since)}{f' hasta el {fecha(until)}' if until else ''}, según la lista de {who}. Motivo que consta: {low(why)}. [Qué alcance tiene cada veto](/contratos-publicos/vetadas/).")
        body.append(f'<div data-ends="{esc(until or "")}">' + section("Vetada por el Banco Mundial" if bank else "Prohibición de contratar", prose(text), id="veto") + "</div>")
    if len(aids) > 1:
        body.append(section("Subvenciones por año", columns([(y, v) for y, v in g["sub_years"]], big_eur), f'<p class="note">Concedidas a sus empresas, según la <a href="{BDNS}">Base de Datos Nacional de Subvenciones</a>. No incluye préstamos. 2026 llega hasta la fecha de lectura.</p>', id="ayudas"))
    rows = [[d.firm(n, nm) + f"<small>{esc(n)}</small>", (num(k), k), (small(e), e), (small(s), s), f"Comprada el {fecha(why)}" if why[:2] == "20" else WHY.get(why, "")] for n, nm, why, k, e, _, _, _, s in g["members"]]
    body.append(section(f"Las {num(len(rows))} empresas del grupo con registros públicos" if len(rows) > 2 else "Las dos empresas del grupo con registros públicos", table([("Empresa", "w"), ("Contratos", "n"), ("Millones €", "n"), ("Ayudas (M€)", "n"), ("Por qué está aquí", "w")], rows, raw=(0,), filter_label="Busca una empresa del grupo" if len(rows) > 12 else ""), id="empresas-del-grupo"))
    body.append(section("Qué no dice esta página", bullets(["Que una empresa gane contratos y además se reúna con cargos públicos no prueba que lo uno lleve a lo otro. [Lo hemos comparado](/empresas/lobby-y-contratos/).", "El grupo es el de hoy: incluye lo que ganó cada empresa antes de cambiar de dueño.",
                                                            "Es lo adjudicado sin IVA, no lo cobrado."])))
    body.append(origin(d, *([("CNMC", CNMC, "multas")] if g["fines"] else []), *([("SEPI", SEPI, "participación del Estado")] if g["stake"] else [])))
    bits = [x for k, x in (("lob", "lobby"), ("mul", "multas"), ("pue", "ex altos cargos"), ("sub", "ayudas")) if k in g["kinds"]]
    title = next(x for x in (f"{name}: contratos públicos, {join(bits[:i])}" if i else f"{name}: contratos públicos" for i in range(len(bits), -1, -1)) if len(x) <= 62)
    first = g["top"][0] if g["top"] else None
    more = [x for x in (f"{num(g['mul'])} {'multa' if g['mul'] == 1 else 'multas'} por cárteles" if g["mul"] else "", f"{big_eur(g['sub'])} en ayudas" if g["sub"] >= 1e5 else "", f"{num(meetings[0][0])} reuniones {meetings[0][1]}" if meetings and meetings[0][0] > 1 else "") if x]
    money = f"{big_eur(g['eur'])} en {n_(g['n'], 'contrato público', 'contratos públicos')} desde 2024"
    desc = next(x for x in (f"{name}: {money}" + (f", {join(more[:i])}" if i else "") + f". {end}" for i in range(len(more), -1, -1) for end in (f"Quién le compra, sus mayores contratos y sus {num(g['firms'])} empresas.", "Quién le compra y sus mayores contratos.")) if len(x) <= 165)
    url = f"{kit.SITE}/{BASE}{g['slug']}/"
    ld = {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "inLanguage": "es-ES", "dateModified": max(PUBLISHED, d.read), "isPartOf": {"@id": f"{kit.SITE}/#website"}, "about": {"@type": "Organization", "name": name}}
    dek = f"{'Suma lo que ganan' if g['eur'] >= 1e5 else 'Reúne lo que consta de'} sus {num(g['firms'])} empresas{also}." + (f" Quien más le compra es {el(d, first)}, con el {pct(100 * first[3] / tot, 0)} del dinero." if first and first[3] and g["eur"] >= 1e6 else "")
    return Page(path=f"{BASE}{g['slug']}/", title=title, description=desc, h1=f"{name}: {big_eur(g['eur'])} en contratos públicos desde 2024" if g["eur"] >= 1e5 else f"{name}: qué consta en los registros públicos", crumb=name, dek=dek,
                eyebrow="Grupo de empresas", crumbs=crumbs(), body="".join(body), ld=[ld], brand=False, cls="perfil", style="td small{display:block;color:var(--ink2)}")


def el(d: Data, row: list) -> str:
    """The buyer with its article, as the pages of contracts write it."""
    from pages.contratos import el as with_article
    return with_article(d.bn.get(row[0], (row[1], None))[0])


# --- entry points ----------------------------------------------------------------------------------------------------------------

def highlight(ctx) -> list[dict]:
    b = ctx.data("empresas.json")["bands"][0]
    return [{"big": f"{num(b['lobby'])} de {num(b['groups'])}", "text": "grupos con más contratos públicos están en un registro de lobbies. Mira qué consta de cada uno.", "href": f"/{BASE}"}]


def pages(ctx):
    d = Data(ctx)
    index, seen = [], set()
    for g in d.groups:
        index.append([g["name"], f"{big_eur(g['eur'])} en contratos", g["slug"], round(g["eur"] / 1e3), 0, 0])
        for n, name, *_ in g["members"]:
            key = (re.sub(r"\W+", "", name.lower()), g["slug"])
            if key not in seen and re.sub(r"\W+", "", name.lower()) != re.sub(r"\W+", "", g["name"].lower()):
                seen.add(key)
                index.append([name, f"Del grupo {g['name']}", g["slug"], 1, 0, 0])
    ctx.write(f"{BASE}indice.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    yield hub(d)
    yield article(d)
    for g in d.groups:
        yield group(d, g)
