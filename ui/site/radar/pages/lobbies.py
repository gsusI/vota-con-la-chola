"""/lobbies/: who meets the people who decide, from official registers and published agendas.

Hub, Catalonia, Brussels, the state register that Congress voted down, an index and one page per organisation with
enough meetings. Data: data/lobbies.json and data/lobbies_fichas.json, written by etl/integridad_es/lobby_build.py.
Every figure in the copy is computed here from those files; the few written by hand are checked by the tests.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from statistics import median

import kit
from kit import Page, bars, big_eur, bullets, callout, columns, dataset_ld, esc, eur, fecha, figure, join, legend, link, md, num, num1, pct, prose, section, sources, stats, table

BASE = "lobbies/"
PUBLISHED = "2026-12-23"
RED, GREEN, GREY = "#d84a32", "#1baf7a", "#8a8f98"
COLOR = {"empresa": "#2a78d6", "patronal": "#eb6834", "ong": GREEN, "consultora": "#4a3aa7", "corporacion": "#eda100"}
KIND = {"empresa": "Empresa", "patronal": "Patronal, gremio u organización agraria", "sindicato": "Sindicato", "corporacion": "Colegio profesional, cámara o consejo regulador", "ong": "Asociación, fundación u ONG",
        "deporte": "Club o federación deportiva", "consultora": "Consultora", "academia": "Universidad o centro de investigación", "religiosa": "Entidad religiosa", "eventos": "Medio u organizador de actos"}
OTHERS = {"empresa": "Otras empresas", "patronal": "Otras patronales, gremios y organizaciones agrarias", "sindicato": "Otros sindicatos", "corporacion": "Otros colegios profesionales, cámaras y consejos reguladores",
          "ong": "Otras asociaciones, fundaciones y ONG", "deporte": "Otros clubes y federaciones deportivas", "consultora": "Otras consultoras", "academia": "Otras universidades y centros de investigación", "religiosa": "Otras entidades religiosas",
          "eventos": "Otros medios y organizadores de actos"}
AREA = {"agricultura": "Agricultura", "presidencia": "Presidencia", "empresa": "Empresa y Trabajo", "social": "Derechos Sociales", "territorio": "Territorio", "cultura": "Cultura", "educacion": "Educación", "salud": "Salud",
        "president": "el presidente", "exterior": "Acción Exterior", "economia": "Economía", "justicia": "Justicia", "igualdad": "Igualdad", "interior": "Interior", "deportes": "Deportes", "digital": "Políticas Digitales",
        "universidades": "Universidades", "lengua": "Política Lingüística", "otros": "otros organismos"}
CAT = "https://analisi.transparenciacatalunya.cat/d/"
BOE = "https://www.boe.es/buscar/act.php?id="
SRC = {
    "agenda": ("Agenda de altos cargos con grupos de interés, Generalitat de Catalunya", CAT + "hd8k-y28e"), "registro": ("Registro de grupos de interés de Cataluña", CAT + "gwpn-de62"),
    "cargos": ("Cargos obligados a publicar su agenda, Generalitat", CAT + "37y5-gzur"), "contratos": ("Contratos públicos de Cataluña", CAT + "ybgg-dgi6"), "ayudas": ("Registro de subvenciones de Cataluña", CAT + "s9xt-n979"),
    "ue": ("Registro de transparencia de la Unión Europea", "https://data.europa.eu/data/datasets/transparency-register"), "ue_reuniones": ("Reuniones de la Comisión Europea con representantes de intereses", "https://data.europa.eu/data/datasets/european-commission-meetings-with-interest-representatives"),
    "gva": ("Actividades de influencia, Generalitat Valenciana", "https://dadesobertes.gva.es/dataset/sec-regia-actividades"), "gva_registro": ("Registro de grupos de interés, Generalitat Valenciana", "https://dadesobertes.gva.es/dataset/sec-regia-grupos"),
    "madrid": ("Agendas institucionales, Ayuntamiento de Madrid", "https://datos.madrid.es/dataset/300112-0-agendas-institucionales"), "madrid_registro": ("Registro de lobbies, Ayuntamiento de Madrid", "https://datos.madrid.es/dataset/300297-0-registro-lobbies"),
    "cam": ("Registro de Transparencia, Comunidad de Madrid", "https://www.comunidad.madrid/transparencia/inscritos-registro-transparencia"),
    "clm": ("Informes de reuniones con grupos, Castilla-La Mancha", "https://transparencia.castillalamancha.es/grupos-de-interes/estadisticas-e-informes/estadisticas"), "cnmc": ("Registro voluntario de la CNMC", "https://rgi.cnmc.es/"),
    "poblacion": ("Población a 1 de enero de 2025, Eurostat", "https://ec.europa.eu/eurostat/databrowser/view/demo_pjan/default/table"),
    "codigo": ("Código de Lobbies, BOE", "https://www.boe.es/biblioteca_juridica/codigos/pdf/475_Codigo_de_Lobbies.pdf"), "conducta": ("Código de conducta de las Cortes Generales", "https://www.senado.es/web/composicionorganizacion/senadores/codigodeConducta/index.html"),
    "disolucion": ("Real Decreto 806/2026, de disolución de las Cortes, BOE", "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-20742"),
    "decreto": ("Real Decreto-ley 21/2026, BOE", BOE + "BOE-A-2026-18148"), "derogacion": ("Acuerdo de derogación del Congreso, BOE", "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-19419"),
}
EU_CARD = "https://transparency-register.europa.eu/search-register-or-update/organisation-detail_es?id="
EXEMPT = "https://seu-e.cat/documents/1437609/7029807/Text+ref%C3%B2s+decret+1_2017/3a93e7f6-ae3e-49db-8cf0-5e2fe5631104"
FORMS = re.compile(r",?\s+(S\.?\s?A\.?\s?U?\.?|S\.?\s?L\.?\s?U?\.?|SCCL|Sccl)$")
# Names that need another short form in a chart.
CHART = {"Telefónica Soluciones de Informática y Comunicaciones de España, S.A.": "Telefónica", "Taula d'Entitats del Tercer Sector Social de Catalunya": "Taula del Tercer Sector", "Consell de l'Advocacia Catalana": "Abogacía Catalana",
         "Fundació per a la Universitat Oberta de Catalunya": "Universitat Oberta (UOC)", "Unió de Pagesos de Catalunya": "Unió de Pagesos", "Federació de Municipis de Catalunya": "Federació de Municipis",
         "Falck Servicios Sanitarios": "Falck", "Federació de Cooperatives Agràries de Catalunya": "Cooperatives Agràries", "Naturgy Energy Group, S.A.": "Naturgy", "Anprogapor, Asociación Nacional de Productores de Ganado Porcino": "Anprogapor (porcino)",
         "KPMG Asesores, S.L.": "KPMG", "T-Systems ITC Iberia, S.A.U.": "T-Systems", "Transport Sanitari de Catalunya": "Transport Sanitari", "UGT de Catalunya": "UGT", "CCOO de Catalunya": "CCOO", "Creu Roja a Catalunya": "Creu Roja",
         "ACM, Associació Catalana de Municipis i Comarques": "ACM (municipios)", "JARC, Joves Agricultors i Ramaders de Catalunya": "JARC (jóvenes agricultores)", "PIMEC, Micro, petita i mitjana empresa de Catalunya": "PIMEC (pymes)",
         "La Confederació, patronal del Tercer Sector Social de Catalunya": "La Confederació (tercer sector)", "FECIC, Federació Catalana d'Indústries de la Carn": "FECIC (industria cárnica)", "ARCA, Associació d'Iniciatives Rurals de Catalunya": "ARCA (desarrollo rural)", "Dincat, associació empresarial d'economia social": "Dincat (discapacidad intelectual)",
         "Banco Bilbao Vizcaya Argentaria": "BBVA", "Fundación Oceana": "Oceana", "Naturgy Energy Group": "Naturgy"}
# Topics in one or two words, for the table by department.
TOPIC = {"campo": "Campo", "social": "Servicios sociales", "cultura": "Cultura y lengua", "educacion": "Educación", "empresa": "Industria y comercio", "tecnologia": "Tecnología", "sanidad": "Sanidad", "ambiente": "Medio ambiente", "agua": "Agua",
         "energia": "Energía", "transporte": "Transporte", "vivienda": "Vivienda", "exterior": "Europa y exterior", "deporte": "Deporte", "trabajo": "Empleo", "justicia": "Justicia y seguridad", "igualdad": "Igualdad", "covid": "Covid-19",
         "hacienda": "Impuestos y banca", "ciencia": "Universidad y ciencia", "turismo": "Turismo"}
# The Valencian and Madrid lists have no page to explain who each one is.
LOCAL = {"CERMI CV": "CERMI CV (discapacidad)", "CERMI Comunidad de Madrid": "CERMI Comunidad de Madrid (discapacidad)", "AERTE": "AERTE (residencias de mayores)", "NTT Data Spain": "NTT Data (informática)",
         "Vinces Consulting SL": "Vinces Consulting (consultora de asuntos públicos)", "AstraZeneca Farmacéutica Spain": "AstraZeneca (farmacéutica)", "Federación de Asociaciones de Personas con Discapacidad Física y Orgánica de la Comunidad de Madrid (FAMMA-COCEMFE Madrid)": "FAMMA-COCEMFE Madrid (discapacidad física)"}


def n_(v: int, one: str, several: str) -> str:
    return f"{num(v)} {one if v == 1 else several}"


def short(name: str) -> str:
    """'PIMEC, Micro, petita i mitjana empresa de Catalunya' -> 'PIMEC'; drops the legal form."""
    s = FORMS.sub("", name)
    first = re.split(r",| - ", s)[0].strip()
    if "(" in first and ")" not in first:                  # 'IBM (International Business Machines, S.A.)'
        first = first.split("(")[0].strip()
    return first if len(first) >= 3 else s


def label(name: str) -> str:
    return CHART.get(name) or short(name)


def called(name: str) -> str:
    """The name for lists and breadcrumbs: the short form without the explanation in brackets."""
    c = CHART.get(name, "")
    return c if c and "(" not in c else short(name)


def kind(x: dict) -> str:
    """The type of one organisation; farming groups share the type of the employers' associations, and nobody calls a farmers' union that."""
    if x["t"] == "patronal":
        return "Patronal u organización agraria" if x["a"][0][0] == "agricultura" else "Patronal o gremio"
    return KIND[x["t"]]


def many(t: str) -> str:
    """'ong' -> 'asociaciones, fundaciones y ONG'."""
    return OTHERS[t].split(" ", 1)[1]


def tag(kind: str, text: str) -> str:
    return f'<span class="tag {kind}">{esc(text)}</span>'


def org(name: str, slug: str) -> str:
    return link(f"/{BASE}organizaciones/{slug}/", name) if slug else esc(name)


def own(x: dict) -> float | None:
    """Subsidies and contracts to the organisation's own tax number, 2023-2025; None when we do not know the number."""
    return sum(a + b for a, b, _ in x["eur"]) if x["eur"] else None


def money(x: dict) -> float | None:
    """The same plus the other companies of its group: the parent goes to the meeting and a subsidiary signs the contract."""
    return own(x) + sum(x["gr"]["y"] if x["gr"] else [0]) if x["eur"] else None


class Data:
    def __init__(self, ctx):
        self.ctx = ctx
        d = ctx.data("lobbies.json")
        self.meta, self.cat, self.eu, self.map = d["meta"], d["cat"], d["ue"], d["mapa"]
        self.cards = ctx.data("lobbies_fichas.json")
        self.day = fecha(self.meta["descargado"])
        self.topic = {t["id"]: t["tema"] for t in self.cat["temas"]["temas"]}
        self.ranked = self.cat["total"]["identificadas"] - self.cat["total"]["personas"]
        self.year = {y["y"]: y for y in self.cat["years"]}
        self.es = next(p for p in self.eu["paises"] if p["codigo"] == "ES")
        self.recent = sum(n for y, n in self.eu["altas"] if y >= "2025")

    def src(self, *keys: str) -> str:
        return join([f"[{SRC[k][0]}]({SRC[k][1]})" for k in keys]) + f". Consulta: {self.day}."

    def file(self, *names: str) -> str:
        return " · ".join(f"[{label}](/datos/lobbies/{f}) ({num(self.meta['csv'][f][0])} filas)" for f, label in names)


def done(d: Data, p: Page) -> Page:
    p.published, p.modified, p.kind = PUBLISHED, d.meta["descargado"], "article"
    p.crumbs = p.crumbs or ([] if p.path == BASE else [("Lobbies", f"/{BASE}")])
    p.ld = [kit.article_ld(p)] + p.ld
    return p


FINDER = ('<form class="finder" data-index="/lobbies/indice.json" data-base="/lobbies/organizaciones/" role="search"><label for="org">Busca una organización</label>'
          '<input id="org" type="search" autocomplete="off" placeholder="Endesa, Creu Roja, Foment..."><ul></ul></form>')


def whole(block: str) -> str:
    """A short table shown complete: the shared style cuts tables at 640 px and adds a second scroll bar. The caption stays as wide as the screen, also on phones where the table is wider."""
    return block.replace('<div class="ts">', '<div class="ts" style="max-height:none">', 1).replace("<caption>", '<caption style="position:sticky;left:0;max-width:calc(100vw - 32px)">', 1)


# --- blocks shared by several pages -----------------------------------------------------------------------------------

# Four steps, from "you can see who met whom" to "there is no register". The tile map draws them; the table has the detail.
LEVELS = [("Registro en marcha y se sabe con qué grupo fue cada reunión", "#0d7a55", "#fff"), ("Registro en marcha, sin decir con quién", "#9fd9c0", "#12211b"), ("Registro aprobado por ley, sin funcionar", "#f3cf8e", "#2b2008"), ("Sin registro", "#dfe3e2", "#2a3036")]
# id: column, row, width in tiles, name on a narrow screen (one line per part)
TILES = {"estado": (0, 0, 3, "Gobierno central"), "cortes": (3, 0, 3, "Congreso y Senado"), "galicia": (0, 1, 1, "Galicia"), "asturias": (1, 1, 1, "Asturias"), "cantabria": (2, 1, 1, "Cantabria"), "euskadi": (3, 1, 1, "País|Vasco"), "navarra": (4, 1, 1, "Navarra"),
         "cyl": (1, 2, 2, "Castilla y León"), "rioja": (3, 2, 1, "La Rioja"), "aragon": (4, 2, 1, "Aragón"), "cataluna": (5, 2, 1, "Cataluña"), "extremadura": (1, 3, 1, "Extremadura"), "madrid": (2, 3, 1, "Madrid"), "clm": (3, 3, 1, "Castilla-|La Mancha"),
         "valenciana": (4, 3, 1, "Comunitat|Valenciana"), "baleares": (5, 3, 1, "Illes|Balears"), "andalucia": (1, 4, 2, "Andalucía"), "murcia": (3, 4, 1, "Murcia"), "canarias": (0, 5, 1, "Canarias"), "ceuta": (2, 5, 1, "Ceuta"), "melilla": (3, 5, 1, "Melilla")}


def level(a: dict) -> int:
    return 0 if a["grupos"] == "si" else {"si": 1, "ley": 2, "no": 3}[a["reg"]]


def tilemap(d: Data) -> str:
    """Spain in tiles, one per administration, coloured by what can be known. Every tile leads to its row in the table."""
    rows = {a["id"]: a for a in d.map["administraciones"] + d.map["otras"]}

    def draw(w: int, h: int, gap: int, size: float, cls: str) -> str:
        step = (w + gap) / 6
        o = [f'<svg class="{cls}" viewBox="0 0 {w} {6 * (h + gap) + 6}" role="group" aria-label="Mapa de España por casillas: qué administraciones tienen registro de lobbies y cuáles dicen con quién se reúnen">']
        for id_, (col, row, span, name) in TILES.items():
            a = rows[id_]
            text, fill, ink = LEVELS[level(a)]
            x, y, tw = col * step, row * (h + gap) + (6 if row else 0), span * step - gap
            parts = name.split("|") if cls == "p" else [name.replace("-|", "-").replace("|", " ")]
            first = y + h / 2 + size * .36 - (len(parts) - 1) * size * .6
            words = "".join(f'<text x="{x + tw / 2:.1f}" y="{first + i * size * 1.2:.1f}" text-anchor="middle" font-size="{size}" font-weight="600" fill="{ink}">{esc(p)}</text>' for i, p in enumerate(parts))
            o.append(f'<a href="#en-{id_}"><rect x="{x:.1f}" y="{y}" width="{tw:.1f}" height="{h}" rx="7" fill="{fill}" data-tip="{esc(a["n"])}: {esc(text[0].lower() + text[1:])}"/>{words}</a>')
        return "".join(o) + "</svg>"

    return legend([(t, c) for t, c, _ in LEVELS]) + f'<div class="chart">{draw(1100, 58, 6, 15, "w")}{draw(380, 40, 4, 9.4, "p")}</div>'


def opacity(d: Data) -> str:
    """The table behind the map: for each administration, what can be known, with the law and the portal."""
    reg = {"si": ("si", "Sí"), "ley": ("nd", "Parado"), "no": ("no", "No")}
    ag = {"datos": ("si", "Descarga"), "web": ("nd", "Web"), "parcial": ("nd", "Parcial"), "vieja": ("no", "Vieja"), "no": ("no", "No")}
    wide = lambda text, px: f'<div style="min-width:{px}px">{text}</div>'  # noqa: E731

    def cells(a: dict) -> list:
        to = a["reg_web"] or (a["reg_ley"][1] if a["reg_ley"] else "")
        r, g = tag(*reg[a["reg"]]), tag(*ag[a["ag"]])
        law = esc(a["reg_t"]) + (f". {link(a['reg_ley'][1], a['reg_ley'][0])}" if a["reg_ley"] else "")
        law = re.sub(r"\b\d{1,2}-\d{1,2}-\d{4}\b", r'<span style="white-space:nowrap">\g<0></span>', law)
        return [f'<span id="en-{a["id"]}">{esc(a["n"].replace("Estado (Gobierno central)", "Gobierno central"))}</span>', (f'<a href="{esc(to)}">{r}</a>' if to else r, list(reg).index(a["reg"])), (f'<a href="{esc(a["ag_web"])}">{g}</a>', list(ag).index(a["ag"])),
                (tag("si", "Sí") if a["grupos"] == "si" else tag("no", "No"), int(a["grupos"] != "si")), wide(law, 170), wide(link(a["ag_ley"][1], a["ag_ley"][0]) if a["ag_ley"] else "No encontrada", 140), wide(esc(a["nota"]), 260)]

    return whole(table(["Administración", "Registro", "Agenda", "Con quién", "Sobre el registro", "Norma que obliga a publicar la agenda", "Detalle"], [cells(a) for a in d.map["administraciones"] + d.map["otras"]], raw=tuple(range(7))))


def money_scatter(d: Data) -> str:
    m = d.cat["dinero"]
    pts = [[*p[:3], p[3] + p[6], p[4]] for p in m["puntos"] if p[2]]        # its own tax number plus its group
    doors, cash = sorted(pts, key=lambda p: -p[4])[:8], sorted(pts, key=lambda p: -p[3])[:5]
    show = {p[0]: 1 for p in doors} | {p[0]: 2 for p in cash}
    out = [{"x": max(1000, p[3]), "y": p[4], "name": label(p[0]), "size": 3 + p[2] ** .5 * .55, "color": COLOR.get(p[1], GREY), "label": show.get(p[0])} for p in pts]
    out += [{"x": s + c, "y": 0, "name": CHART.get(n, n), "size": 5, "color": RED, "label": 3 if n == "Falck Servicios Sanitarios" else None} for n, s, c, _ in m["dinero_sin_reuniones"]]
    axis = lambda v: "0" if v <= 1000 else f"{num(v / 1000)} mil" if v < 1e6 else "" if v >= 1e9 else f"{num1(v / 1e6)} M€"  # noqa: E731
    classes = [("Empresas", COLOR["empresa"]), ("Patronales y organizaciones agrarias", COLOR["patronal"]), ("Asociaciones, fundaciones y ONG", COLOR["ong"]), ("Consultoras", COLOR["consultora"]),
               ("Colegios profesionales y cámaras", COLOR["corporacion"]), ("Resto", GREY), ("Ninguna reunión publicada", RED)]
    return kit.scatter(out, xlabel="Subvenciones y contratos de 2023 a 2025 (M€: millones de euros)", ylabel="Cargos distintos con los que se reunió, 2023-2025", xfmt=axis, logx=True, classes=classes)


def eu_table(d: Data, codes: tuple[str, ...]) -> str:
    by = {p["codigo"]: p for p in d.eu["paises"]}
    tot = {k: sum(p[k] for p in d.eu["paises"]) for k in ("organizaciones", "poblacion", "acreditadas", "reuniones")}
    rows = [[by[c]["pais"], (num(by[c]["por_millon"], 1), by[c]["por_millon"]), (num(by[c]["acreditadas_millon"], 1), by[c]["acreditadas_millon"]), (num(by[c]["reuniones_por_org"], 1), by[c]["reuniones_por_org"])] for c in codes]
    rows.append(["UE, los 27", *[(num(v, 1), v) for v in (tot["organizaciones"] / tot["poblacion"] * 1e6, tot["acreditadas"] / tot["poblacion"] * 1e6, tot["reuniones"] / tot["organizaciones"])]])
    return table(["País", ("Inscritas", "n"), ("Con pase", "n"), ("Reuniones", "n")], rows,
                 caption="Inscritas: organizaciones por millón de habitantes. Con pase: personas con acceso al Parlamento, por millón de habitantes. Reuniones: media por organización con la Comisión.")


def party(name: str) -> str:
    return {"VOX": "Vox"}.get(name, name)


def vote_bars(d: Data) -> str:
    word = (("a favor", "a favor", GREEN), ("en contra", "en contra", RED), ("abstención", "abstenciones", GREY))
    rows = []
    for name, *v in d.map["estado"]["diputados"]:
        k = max(range(3), key=lambda i: v[i])
        count = [f"{v[i]} {word[i][v[i] != 1]}" for i in range(3) if v[i]]
        tie = sorted(v)[-1] == sorted(v)[-2]
        rows.append((party(name), sum(v), None, "#d5d3ca" if tie else word[k][2], join(count) if len(count) > 1 else word[k][0]))
    return legend([("A favor", GREEN), ("En contra", RED), ("Abstención", GREY)]) + bars(rows)


def limits(*items: str) -> str:
    return section("Lo que estos datos no pueden decir", bullets(list(items)), id="limites")


# --- hub --------------------------------------------------------------------------------------------------------------

def hub(d: Data) -> Page:
    c, t, m, eu = d.cat, d.cat["total"], d.map, d.eu
    top, k = d.cards[:12], c["concentracion"]
    res, votes = m["resumen"], m["estado"]["votos"][-1]
    rate = {r["id"]: r for r in m["por_100000"]}
    share = 100 * res["pob_grupos"] / res["pob"]
    gva, mad, clm = m["valenciana"], m["madrid_ciudad"], dict(m["clm"]["reuniones"])
    y25 = {a: b for a, b, _ in mad["anos"]}
    money = c["dinero"]
    first, second = money["dinero_sin_reuniones"][:2]
    farm = d.cards[0]
    farm_eur = own(farm)
    tiles = stats([
        ("Comunidades que dicen con qué grupo se reúnen", f"{len(res['grupos'])} de 17", "En datos descargables: Cataluña y Comunitat Valenciana"),
        ("Registro estatal de lobbies", "No hay", f"El Congreso lo rechazó el {fecha(votes['fecha'])}, {votes['no']} votos contra {votes['si']}"),
        ("Reuniones con grupos publicadas en Cataluña", num(t["reuniones_grupos"]), f"Desde 2016, con {num(t['cargos'])} cargos"),
        ("Organizaciones españolas inscritas en Bruselas", num(eu["es"]), f"{num(d.es['por_millon'], 1)} por millón de habitantes; en la UE, {num(eu['ue27_por_millon'], 1)}"),
    ])
    matrix = figure("mapa", "Cuatro comunidades tienen un registro de lobbies en marcha y dos publican con qué grupo fue cada reunión", tilemap(d),
                    dek=f"Donde se puede saber quién se reúne con quién viven {num(res['pob_grupos'] / 1e6, 1)} millones de personas, el {pct(share, 0)} de España. Navarra, Asturias, Aragón y el País Vasco aprobaron el registro por ley y no lo han puesto en marcha.",
                    source=f"leyes en el BOE y portales de cada administración, enlazados en la tabla. Revisado el {fecha(m['revisado'])}.",
                    notes="Pulsa en una casilla para ver su [norma y su portal](#comunidades).")
    detail = section("Comunidad por comunidad: registro, agenda y con quién",
                     prose(f"**Registro**: si es obligatorio inscribirse y funciona; «parado» quiere decir que está en la ley y no se ha puesto en marcha. **Agenda**: cómo se publica; «vieja» es que no se actualiza. **Con quién**: si los datos que se descargan dicen qué grupo estaba al otro lado. La ley obliga a publicar la agenda en {num(res['agenda_ley'])} de las {num(len(m['administraciones']))} administraciones: el Gobierno central, 17 comunidades, Ceuta y Melilla. Tener agenda no basta: casi todas anuncian actos sin decir con qué grupo."),
                     opacity(d), prose(f"Revisado el {fecha(m['revisado'])}. «No encontrado» significa que lo buscamos en la ley de transparencia de esa comunidad, en el buscador del BOE y en su [Código de Lobbies]({SRC['codigo'][1]}), y no apareció."), id="comunidades")
    seen = figure("por-habitante", f"Por cada 100.000 habitantes, Cataluña publicó {num(rate['cataluna']['tasa'])} reuniones con grupos en 2025; Castilla-La Mancha, {num(rate['clm']['tasa'])}, y la Comunitat Valenciana, {num(rate['valenciana']['tasa'])}",
                  bars([(r["n"], r["tasa"], None, None, f"{num(r['reuniones'])} en total") for r in m["por_100000"]], num1),
                  dek="Más reuniones publicadas no quiere decir más lobby: quiere decir que se ve más. En el resto de España la cifra no se puede calcular.",
                  source=d.src("agenda", "gva", "clm", "madrid", "poblacion"),
                  notes="No cuentan exactamente lo mismo. Cataluña incluye a los subdirectores generales; Castilla-La Mancha solo da el total, en un PDF; el Ayuntamiento de Madrid cuenta los actos que él mismo marca como «actividad de lobby».",
                  table_html=table(["Administración", ("Reuniones en 2025", "n"), ("Habitantes", "n"), ("Por 100.000", "n"), "Qué se cuenta"], [[r["n"], (num(r["reuniones"]), r["reuniones"]), (num(r["poblacion"]), r["poblacion"]), (num(r["tasa"], 1), r["tasa"]), r["unidad"]] for r in m["por_100000"]]))
    who = figure("quien-entra", f"Las organizaciones agrarias encabezan las reuniones en Cataluña: Unió de Pagesos suma {num(farm['reu'])}",
                 legend([("Patronales y organizaciones agrarias", COLOR["patronal"]), ("Asociaciones, fundaciones y ONG", COLOR["ong"]), ("Sindicatos", GREY), ("Empresas", COLOR["empresa"])])
                 + bars([(label(x["n"]), x["reu"], f"/{BASE}organizaciones/{x['slug']}/", COLOR.get(x["t"], GREY), f"{num(x['car'])} cargos distintos") for x in top]),
                 dek=f"Reuniones publicadas de altos cargos de la Generalitat con cada grupo, de 2016 al 22 de diciembre de 2026. La primera gran empresa es Endesa, con {num(next(x['reu'] for x in d.cards if x['slug'] == 'endesa'))}.",
                 source=d.src("agenda", "registro"))
    entry = section("Quién entra en los despachos",
                    prose(f"De las administraciones que hemos revisado, Cataluña es la única que permite seguir desde 2016 quién se reúne con quién y para qué. De los {num(t['identificadas'])} grupos que hemos podido identificar, el 1 % con más reuniones ({k['n1']}) reúne el **{num(k['s1'], 1)} %** de las de todos ellos; el 10 %, el **{num(k['s10'], 1)} %**. En el otro extremo, {num(k['una'])} aparecen una sola vez.",
                          f"Entre las españolas que se reúnen con la Comisión Europea el reparto es casi idéntico: el 1 % suma el {num(eu['reuniones']['uno_pct'][1], 1)} % y el 10 %, el {num(eu['reuniones']['diez_pct'][1], 1)} %."),
                    FINDER, prose(f"Hay [ficha de las {len(d.cards)} organizaciones con más reuniones](/{BASE}organizaciones/) y un [análisis completo de Cataluña](/{BASE}cataluna/): departamentos, temas y dinero."), id="quien")
    cash = section("¿Más reuniones, más dinero público?",
                   prose(f"No van de la mano. **{first[0]}** ganó contratos por {big_eur(first[1] + first[2])} entre 2023 y 2025, casi todo en un concurso de ambulancias, y no aparece en ninguna agenda. **{farm['n']}** tuvo {num(sum(farm['y'][7:10]))} reuniones en esos tres años y recibió {big_eur(farm_eur)}.",
                         f"Entre las {num(money['organizaciones'])} organizaciones con 25 reuniones o más y NIF conocido, la relación entre reuniones y dinero es débil: {num(money['rho'], 2)}, donde 0 es ninguna relación y 1, una relación perfecta. Entre las {money['por_tipo']['consultora']['n']} consultoras, en cambio, es fuerte: {num(money['por_tipo']['consultora']['rho'], 2)}. Que coincidan no probaría influencia, y que no coincidan tampoco la descarta: solo dice dónde conviene preguntar.",
                         f"[Ver el gráfico con todas](/{BASE}cataluna/#dinero)."), id="dinero")
    brussels = section("Los lobbies españoles en Bruselas",
                       prose(f"La Unión Europea tiene desde 2011 un registro público común. En él hay **{num(eu['es'])} organizaciones con sede en España**. Por habitante son casi tantas como las francesas o las alemanas, con menos de la mitad de personas con pase para el Parlamento y cerca de la mitad de reuniones por organización."),
                       eu_table(d, ("ES", "FR", "DE", "IT", "PT", "PL", "NL")), prose(f"[Quién gasta más, quién se reúne más y la comparación con los 27](/{BASE}bruselas/)."), id="bruselas")
    state = section("El registro estatal que duró tres semanas",
                    prose(f"El Gobierno creó por decreto un registro obligatorio que entró en vigor el 27 de agosto de 2026. El Congreso lo rechazó el 16 de septiembre por **{votes['no']} votos en contra, {votes['si']} a favor y {votes['abs']} abstenciones**. PP, Vox, Junts y UPN votaron en contra; PNV y Podemos se abstuvieron.",
                          f"Hoy no hay registro estatal, y no hemos encontrado ninguna ley que obligue a los ministros a decir con qué grupos se reúnen. A diputados y senadores sí se lo pide su código de conducta, y según el BOE lo cumple una minoría. En 2024 tenían un registro público 15 de los 27 países de la Unión Europea, según el recuento que recoge [el BOE]({SRC['codigo'][1]}).",
                          f"[Qué exigía el decreto y qué votó cada partido](/{BASE}registro-estatal/)."), id="estado")
    others = section("Qué se ve en Valencia y en Madrid",
                     prose(f"La **Generalitat Valenciana** publicó {num(dict(gva['anos'])['2025'])} actividades de influencia en 2025 y {num(dict(gva['anos'])['2026'])} en lo que va de 2026, con el grupo y el cargo, sin el asunto. {num(gva['en_ambas'])} organizaciones aparecen también en las agendas catalanas con el mismo NIF.",
                           f"El **Ayuntamiento de Madrid** marcó como actividad de lobby {num(y25['2025'])} de los {num(next(b for a, _, b in mad['anos'] if a == '2025'))} actos de su agenda de 2025. La **Comunidad de Madrid** tiene {num(m['madrid']['registro'])} inscripciones en su registro, {num(m['madrid']['activos'])} activas, pero su agenda no identifica a los grupos. **Castilla-La Mancha** contó {num(clm['2025'])} reuniones en 2025 y no dice con quién fueron."),
                     table(["Generalitat Valenciana: las que más aparecen", ("Actividades", "n"), ("Cargos", "n")], [[LOCAL.get(a, kit.cap(a)), b, e] for a, b, e in gva["top"][:8]], caption="Actividades de influencia publicadas desde 2021, por NIF, y número de cargos distintos."),
                     table(["Ayuntamiento de Madrid: las que más aparecen", ("Actos", "n")], [[LOCAL.get(a, a), b] for a, b in mad["top"][:8]], caption=f"Actos marcados como actividad de lobby desde 2023. Solo organizaciones inscritas en su registro; {num(mad['sin_identificar'])} nombres no se publican porque no pudimos comprobar que no fueran personas."), id="otras")
    faq_html, faq_ld = kit.faq([
        ("¿Qué es un lobby?", "Una organización o persona que habla con quien decide para influir en una ley, una ayuda, un contrato o un permiso. Lo son una gran empresa, un sindicato agrario, una patronal o una ONG. La ley los llama «grupos de interés»."),
        ("¿Es legal hacer lobby en España?", "Sí. Reunirse con un cargo público para defender un interés es legal. Lo que algunas leyes autonómicas exigen es inscribirse antes en un registro público y dejar constancia de la reunión."),
        ("¿Hay un registro de lobbies en España?", f"No hay registro estatal obligatorio. Lo tienen en marcha Cataluña, la Comunitat Valenciana, la Comunidad de Madrid y Castilla-La Mancha, y también el Ayuntamiento de Madrid. La [CNMC]({SRC['cnmc'][1]}) tiene uno voluntario con {num(m['cnmc'])} inscritos."),
        ("¿Dónde puedo ver con quién se reúnen los ministros?", "La Moncloa publica cada día la [agenda del Gobierno](https://www.lamoncloa.gob.es/gobierno/agenda/Paginas/agenda.aspx). Es una lista de actos: no hay un campo que diga si al otro lado había un grupo de interés, ni un fichero para descargar."),
        ("¿Aparecer aquí es una mala señal?", "No. Publicar una reunión es cumplir la norma. Quien se reúne y no lo publica no sale en ninguna lista."),
    ])
    am = d.ctx.data("enmiendas.json")
    copied = section("Quién escribe las enmiendas",
                     prose(f"En el Congreso no hay registro, pero a veces queda rastro. **{num(am['meta']['copied'])} de {num(am['meta']['amendments'])} enmiendas** revisadas llevan la misma explicación que la de otro partido, y en {num(len(am['traces']))} textos habla una organización, no el partido que firma. El Congreso no publica de dónde viene cada una.",
                           f"[Los {num(am['meta']['texts'])} textos que firman partidos distintos, ley por ley](/{BASE}enmiendas-calcadas/)."), id="enmiendas")
    body = (tiles + matrix + seen + entry + who + cash + brussels + state + copied + others + detail
            + limits("Solo vemos lo publicado. Una llamada, un mensaje o una comida que nadie apuntó no existe en estos datos.", "Las administraciones no cuentan lo mismo, así que no sumamos unas con otras.",
                     "Una reunión no prueba influencia. Para eso haría falta comparar lo que pidió el grupo con lo que se decidió después, y casi ninguna administración lo publica.", "Las leyes autonómicas excluyen algunas actividades: no todo el que falta en un registro estaba obligado a inscribirse.")
            + faq_html
            + section("Descargar los datos", prose(d.file(("mapa-opacidad.csv", "Registros y agendas por administración"), ("organizaciones-cataluna.csv", "Organizaciones en Cataluña"), ("espanolas-en-bruselas.csv", "Españolas en Bruselas"),
                                                          ("comunidad-valenciana-organizaciones.csv", "Organizaciones en la Comunitat Valenciana"), ("madrid-ciudad-organizaciones.csv", "Organizaciones en el Ayuntamiento de Madrid"), ("reuniones-por-administracion.csv", "Reuniones por administración y año"))), id="descargas")
            + section("Fuentes", sources([(SRC[k][0], SRC[k][1], w) for k, w in (("agenda", f"cada reunión con cargo, grupo, asunto e inscripción; descargada el {d.day}"), ("registro", "grupos inscritos; sin datos de contacto de personas"), ("gva", "actividades de influencia desde 2021"), ("madrid", "agenda municipal con la marca de actividad de lobby"),
                                                                                  ("madrid_registro", "grupos inscritos en el Ayuntamiento"), ("cam", "grupos inscritos en la Comunidad de Madrid"), ("clm", "informes anuales de 2021 a 2025, en PDF"), ("ue", "organizaciones inscritas en Bruselas"), ("decreto", "registro estatal, derogado"), ("derogacion", "acuerdo del Congreso de 16 de septiembre de 2026"), ("codigo", f"normas sobre lobbies y recuento europeo de 2024, edición de {m['codigo_boe']}"))]), id="fuentes"))
    desc = f"Qué comunidades tienen registro de lobbies, {num(t['reuniones_grupos'])} reuniones publicadas en Cataluña, las {num(eu['es'])} españolas en Bruselas y quién votó contra el registro estatal."
    return done(d, Page(path=BASE, title="Lobbies en España: quién se reúne con quién", h1="Lobbies en España: quién se reúne con quién, y dónde no se puede saber", description=desc, crumb="Lobbies", body=body,
                        dek="Un lobby, o grupo de interés, es quien habla con un cargo público para influir en una ley, una ayuda o un permiso. Es legal. Lo que falta casi siempre es poder verlo: el Gobierno central no tiene registro y dos de las 17 comunidades publican con quién fue cada reunión.",
                        links=[("Cataluña", f"/{BASE}cataluna/"), ("Bruselas", f"/{BASE}bruselas/"), ("El registro estatal", f"/{BASE}registro-estatal/"), ("Enmiendas calcadas", f"/{BASE}enmiendas-calcadas/"), (f"{len(d.cards)} organizaciones", f"/{BASE}organizaciones/"), ("Tu comunidad", "#comunidades")],
                        ld=[faq_ld, dataset_ld(BASE, "Lobbies en España: registros, agendas y reuniones publicadas", desc, [(f"/datos/lobbies/{f}", "text/csv") for f in sorted(d.meta["csv"])], [SRC[k] for k in ("agenda", "registro", "gva", "madrid", "ue", "ue_reuniones")],
                                               temporal=f"2014-11-12/{d.meta['descargado']}", modified=d.meta["descargado"], keywords=["lobbies", "grupos de interés", "registro de lobbies", "agendas públicas", "transparencia"])]))


# --- Catalonia --------------------------------------------------------------------------------------------------------

def catalonia(d: Data) -> Page:
    c, t, k, m, tp = d.cat, d.cat["total"], d.cat["concentracion"], d.cat["dinero"], d.cat["temas"]
    ys, y25, y26, y16 = c["years"], d.year["2025"], d.year["2026"], d.year["2016"]
    st = lambda y, s: 100 * y["estado"][s] / y["con_grupos"]  # noqa: E731
    autumn = [sum(c["months"][y][8:11]) for y in ("2025", "2026")]
    farm = d.cards[0]
    farm_n, farm_eur = sum(farm["y"][7:10]), own(farm)
    first = m["dinero_sin_reuniones"][0]
    senior = c["cargos"]["alto cargo"]
    posts = sum(senior.values())
    areas = [a for a in c["areas"] if a["n2025"] >= 100 and a["id"] != "otros"]
    shy = sorted(areas, key=lambda a: -a["nd2025"])
    health = next(a for a in c["areas"] if a["id"] == "salud")
    kinds = sorted(((KIND[x], v) for x, v in c["tipos"].items()), key=lambda x: -x[1]["reuniones"])
    by_kind = c["tipos"]
    tiles = stats([
        ("Reuniones con grupos de interés", num(t["reuniones_grupos"]), f"de 2016 al 22 de diciembre de 2026, en {num(t['citas_grupos'])} citas distintas"),
        ("Cargos que han publicado agenda", num(t["cargos"]), f"{num(y16['cargos'])} en 2016; {num(y25['cargos'])} en 2025"),
        ("Las 49 organizaciones más frecuentes" if k["n1"] == 49 else f"Las {k['n1']} organizaciones más frecuentes", f"{num(k['s1'], 1)} %", f"de las reuniones con grupo identificado; son el 1 % de {num(t['identificadas'])}"),
        ("Sin decir de qué se habló", f"{num(100 * tp['vacias'] / tp['reuniones'])} %", "de las reuniones publican un asunto vacío, como «Reunió» o «Trobada»"),
    ])
    scat = figure("dinero", f"{first[0]} ganó {big_eur(first[1] + first[2])} sin una reunión publicada; {farm['n']} se reunió {num(farm_n)} veces y recibió {big_eur(farm_eur)}", money_scatter(d),
                  dek=f"Cada punto es una organización con 25 reuniones o más desde 2016 y NIF conocido. A la derecha, las que más subvenciones y contratos recibieron de la Generalitat entre 2023 y 2025, con las demás empresas de su grupo; arriba, las que se vieron con más cargos distintos; el tamaño son sus reuniones. En rojo, doce empresas con mucho dinero y ninguna reunión publicada.",
                  source=d.src("agenda", "contratos", "ayudas"),
                  notes=f"Hay de todo, y por eso ningún ejemplo suelto vale como prueba. La relación entre reuniones y dinero es débil: {num(m['rho'], 2)}, donde 0 es ninguna y 1, perfecta; con cargos distintos, {num(m['rho_cargos'], 2)}. Cambia por tipos: {num(m['por_tipo']['consultora']['rho'], 2)} entre consultoras, {num(m['por_tipo']['patronal']['rho'], 2)} entre patronales, {num(m['por_tipo']['empresa']['rho'], 2)} entre empresas y {num(m['por_tipo']['ong']['rho'], 2)} entre asociaciones y ONG. Sumamos el grupo porque a menudo se reúne la matriz y firma una filial; sin sumarlo, entre empresas sería {num(m['por_tipo']['empresa']['rho_nif'], 2)}. El eje de euros avanza multiplicando por diez.",
                  table_html=table(["Organización", "Tipo", ("Reuniones 2023-2025", "n"), ("Cargos distintos", "n"), ("Subvenciones y contratos a su NIF", "n"), ("A otras empresas de su grupo", "n")], [[org(p[0], p[5]), esc(KIND[p[1]]), num(p[2]), num(p[4]), (eur(p[3]), p[3]), (eur(p[6]), p[6])] for p in sorted(m["puntos"], key=lambda p: -p[2])], raw=(0, 1), filter_label="Filtra por nombre o tipo"))
    vol = figure("por-ano", f"De {num(y16['reuniones_grupos'])} reuniones publicadas en 2016 a {num(y25['reuniones_grupos'])} en 2025",
                 columns([(y["y"], y["reuniones_grupos"]) for y in ys]),
                 dek=f"Publican más cargos ({num(y16['cargos'])} en 2016 y {num(y25['cargos'])} en 2025) y cada uno publica más: de media pasaron de {num(y16['reuniones_grupos'] / y16['cargos'])} a {num(y25['reuniones_grupos'] / y25['cargos'])} reuniones al año. No sabemos cuántas había antes sin publicar.",
                 source=d.src("agenda"), notes="2026 llega al 22 de diciembre. Contamos una reunión por cada cargo y cada grupo: si van dos cargos, son dos.",
                 table_html=table(["Año", ("Reuniones con grupos", "n"), ("Citas distintas", "n"), ("Cargos", "n"), ("Reuniones por cargo", "n"), ("Sin asunto concreto", "n")],
                                  [[y["y"], num(y["reuniones_grupos"]), num(y["citas"]), num(y["cargos"]), num(y["reuniones_grupos"] / y["cargos"], 1), (pct(100 * y["vacias"] / y["reuniones_grupos"]), y["vacias"])] for y in ys]))
    drop = callout(f"**Cuidado con 2026.** En marzo la Generalitat cambió de sistema para publicar. De septiembre a noviembre hay {num(autumn[1])} apuntes en la agenda, frente a {num(autumn[0])} en los mismos meses de 2025. No sabemos si hubo menos reuniones, si se publican con retraso o si se dejan de publicar.")
    regd = figure("inscritos", f"En 2025, {num(st(y25, 'si'))} de cada 100 encuentros fueron con grupos inscritos; en {num(st(y25, 'nd'))} no se decía",
                  kit.stacked([(y["y"], [y["estado"][s] for s in ("si", "tramite", "no", "nd")]) for y in ys], ["Inscrito", "Trámite iniciado", "No inscrito, de baja o exento", "No lo dice"], [GREEN, "#eda100", RED, "#b4b2a9"], num),
                  dek=f"De cada 100 encuentros. En Cataluña los grupos de interés están obligados a inscribirse en un registro público. Con el sistema nuevo, en 2026 el dato falta en {num(st(y26, 'nd'))} de cada 100 encuentros.", source=d.src("agenda"),
                  notes="Encuentros: reuniones y actos con un grupo de interés. Los que fueron con ayuntamientos, universidades públicas u otras administraciones van aparte y no están aquí.",
                  table_html=table(["Año", ("Encuentros con grupos", "n"), ("Inscritos", "n"), ("En trámite", "n"), ("No inscritos, de baja o exentos", "n"), ("No lo dice", "n")], [[y["y"], num(y["con_grupos"]), *[num(y["estado"][s]) for s in ("si", "tramite", "no", "nd")]] for y in ys]))
    dept = figure("departamentos", f"En {AREA[shy[0]['id']]}, {num(shy[0]['nd2025'])} de cada 100 encuentros de 2025 no dicen si el grupo está inscrito; en {AREA[shy[-1]['id']]}, {num(shy[-1]['nd2025'])}",
                  bars([(a["area"], a["nd2025"], None, None, f"{num(a['grupos2025'])} encuentros") for a in shy], lambda v: pct(v, 0)),
                  dek="Misma ley, mismo gobierno y distinta forma de cumplir. Porcentaje de encuentros con grupos en 2025 sin el dato de inscripción.", source=d.src("agenda"),
                  table_html=table(["Departamento", ("Apuntes en 2025", "n"), ("Cargos que publican", "n"), ("Sin decir si está inscrito", "n"), ("Sin asunto concreto, 2016-2026", "n"), "Quién más se reúne desde 2016"],
                                   [[esc(a["area"]), num(a["n2025"]), num(a["cargos2025"]), (pct(a["nd2025"]), a["nd2025"]), (pct(a["vacias"]), a["vacias"]), org(a["quien"][0][0], a["quien"][0][2]) + f" ({num(a['quien'][0][1])})"] for a in areas], raw=(0, 5)))
    silent = figure("sin-agenda", f"{senior['nunca']} de los {posts} altos cargos obligados no tienen ningún encuentro publicado; {health['cargos']['nunca']} son de Salud",
                    kit.stacked([(a["area"], [a["cargos"]["publica"], a["cargos"]["antes"], a["cargos"]["nunca"]]) for a in sorted((a for a in c["areas"] if sum(a["cargos"].values()) >= 8), key=lambda a: -a["cargos"]["nunca"] / sum(a["cargos"].values()))],
                                ["Con encuentros en el último año", "Solo antes", "Ninguno"], [GREEN, "#b4b2a9", RED], num),
                    dek=f"De cada 100 altos cargos de cada departamento. Los de Salud son sobre todo gerentes de hospitales y empresas públicas, entre ellos el director gerente del Institut Català de la Salut. Tampoco aparecen la Agència de Residus ni la Autoritat del Transport Metropolità.", source=d.src("cargos", "agenda"),
                    notes=f"Es una señal, no un incumplimiento probado: el puesto puede estar vacante o ser reciente, su titular puede no haberse reunido con ningún grupo o publicarlo en otro sitio. La agenda permite declarar que en un trimestre no hubo contactos, y se ha usado {num(t['declaran_nada'])} veces desde 2016. Buscamos cada puesto por el nombre de quien lo ocupa, por la unidad y por el cargo.",
                    table_html=table(["Departamento", ("Con encuentros en el último año", "n"), ("Solo antes", "n"), ("Ninguno", "n")], [[a["area"], a["cargos"]["publica"], a["cargos"]["antes"], a["cargos"]["nunca"]] for a in c["areas"] if sum(a["cargos"].values())]))
    wide = lambda t: f'<span style="white-space:nowrap">{esc(t)}</span>'  # noqa: E731
    ranking = whole(table(["Organización", ("Reuniones", "n"), ("Cargos", "n"), ("Dinero, M€", "n"), ("Días", "n"), "¿Inscrita?", "Tipo"],
                    [[org(label(x["n"]), x["slug"]), num(x["reu"]), num(x["car"]), (num(money(x) / 1e6, 1), money(x)) if x["eur"] else ("sin dato", -1), num(x["dias"]), wide("Sí" if x["r"] else "No consta"), wide(kind(x))] for x in d.cards[:20]], raw=(0, 5, 6),
                    caption="Las 20 con más reuniones publicadas desde 2016. Cargos: con cuántos cargos distintos. Dinero: millones de euros en subvenciones y contratos de la Generalitat de 2023 a 2025. Días: en cuántos días distintos. Pulsa en una columna para ordenar.", limit_note=f"El dinero incluye a las demás empresas de su grupo. [Las {len(d.cards)} con ficha](/{BASE}organizaciones/) · {d.file(('organizaciones-cataluna.csv', 'Todas en CSV'))}"))
    union = next(x for x in d.cards if x["slug"] == "ugt-de-catalunya")
    pimec = next(x for x in d.cards if x["slug"].startswith("pimec"))
    entra = section("Quién entra en los despachos",
                    prose(f"Las que más se reúnen no son grandes empresas. Las tres primeras son del campo: {farm['n']} ({num(farm['reu'])}), la {d.cards[1]['n']} ({num(d.cards[1]['reu'])}) y {short(d.cards[2]['n'])} ({num(d.cards[2]['reu'])}). Las que llaman a más puertas distintas son UGT y PIMEC: {f"{num(union['car'])} cargos cada una" if union["car"] == pimec["car"] else f"{num(union['car'])} y {num(pimec['car'])} cargos"}.",
                          f"El acceso está concentrado: entre los grupos identificados, el 1 % suma el {num(k['s1'], 1)} % de las reuniones, el 10 % suma el {num(k['s10'], 1)} % y {num(k['mitad'])} suman la mitad. {num(k['una'])} se reunieron una sola vez."), ranking,
                    prose(f"Las asociaciones y ONG suman más reuniones ({num(by_kind['ong']['reuniones'])}) que las empresas ({num(by_kind['empresa']['reuniones'])}), con un número parecido de organizaciones ({num(by_kind['ong']['organizaciones'])} y {num(by_kind['empresa']['organizaciones'])}). Las que ven a más cargos distintos son los sindicatos, {num(by_kind['sindicato']['cargos_media'], 1)} de media; después van los colegios profesionales y cámaras ({num(by_kind['corporacion']['cargos_media'], 1)}) y las patronales ({num(by_kind['patronal']['cargos_media'], 1)}). Una empresa ve a {num(by_kind['empresa']['cargos_media'], 1)}."),
                    whole(table(["Tipo", ("Grupos", "n"), ("Reuniones", "n"), ("Por grupo", "n"), ("Cargos", "n")], [[a, num(v["organizaciones"]), num(v["reuniones"]), num(v["reuniones"] / v["organizaciones"], 1), num(v["cargos_media"], 1)] for a, v in kinds],
                          caption="Por grupo: reuniones de cada uno, de media. Cargos: con cuántos cargos distintos se reunió cada uno, de media.",
                          limit_note="El tipo sale de la categoría del registro, corregida cuando el propio nombre dice otra cosa («Gremi de…», «Col·legi de…»).")), id="quien")
    big, second = tp["temas"][0], tp["temas"][1]
    topics = figure("temas", f"El campo es el tema más repetido: {num(big['reuniones'])} reuniones, frente a {num(second['reuniones'])} de servicios sociales",
                    bars([(x["tema"], x["reuniones"], None, None, label(x["quien"][0][0])) for x in tp["temas"]]),
                    dek=f"Reuniones de 2016 a 2026 en las que el asunto permite saber de qué se habló: {num(tp['con_tema'])} de {num(tp['reuniones'])}. Debajo de cada tema, quien más se reunió por él. Una reunión puede tocar dos temas.", source=d.src("agenda"),
                    notes=f"Asignamos el tema por palabras del asunto publicado. Comprobamos una muestra de 100 reuniones al azar: 93 de cada 100 etiquetas eran correctas, y se nos escapaba uno de cada seis temas. En 2026 los asuntos son más largos, así que hay más reuniones con tema: no sirve para comparar años.",
                    table_html=table(["Tema", ("Reuniones", "n"), ("En 2025", "n"), "Quién más se reúne"], [[x["tema"], num(x["reuniones"]), num(x["por_ano"][9]), "; ".join(f"{label(a)} ({num(b)})" for a, b in x["quien"])] for x in tp["temas"]]))
    asks = section("Qué se pide en esas reuniones",
                   prose(f"**{num(tp['piden']['dinero'])}** reuniones mencionan dinero público: ayudas, contratos, tarifas o convenios. **{num(tp['piden']['normas'])}** mencionan una ley, un decreto o un plan. **{num(tp['piden']['permisos'])}**, permisos, licencias o expedientes. Son un mínimo, porque una de cada cinco no dice nada útil.",
                         "Por departamentos, el tema principal suele ser el esperable. Hay excepciones: en Interior es el transporte y en Presidencia, la tecnología."),
                   whole(table(["Departamento", "Temas más repetidos", ("Reuniones", "n")], [[a["area"], "; ".join(f"{TOPIC[x]}\u00a0({num(v)})" for x, v in a["temas"][:3]), num(a["reuniones"])] for a in sorted(c["areas"], key=lambda a: -a["reuniones"]) if a["reuniones"]],
                               caption="Los tres temas más repetidos en cada departamento desde 2016, con sus reuniones.")), id="que-piden")
    both = section("Muchas reuniones sin dinero, mucho dinero sin reuniones",
                   prose(f"Los dos casos existen, y son la razón para no sacar conclusiones de un solo nombre. {num(m['sin_dinero'])} de las {num(m['organizaciones'])} organizaciones con NIF conocido recibieron menos de 1.000 € entre 2023 y 2025, contando a su grupo."),
                   whole(table(["Se reúnen y no reciben", ("Reuniones", "n"), ("Recibido", "n")], [[org(a, s), num(b), (eur(e), e)] for a, b, e, s in m["muchas_sin_dinero"]], raw=(0,), caption="Muchas reuniones entre 2023 y 2025 y nada, o casi nada, en subvenciones y contratos.")),
                   whole(table(["Reciben y no aparecen", ("Contratos", "n"), "Sobre todo, para", ("Subvenciones", "n")], [[a, (big_eur(b), b), w, (eur(s), s)] for a, s, b, w in m["dinero_sin_reuniones"]], caption="Las que más dinero ganaron entre 2023 y 2025 sin salir en ninguna agenda desde 2016.",
                               limit_note="Comprobado empresa a empresa, por el nombre y por el asunto de cada acto. No están las empresas cuyo grupo sí aparece en las agendas ni las uniones de empresas (UTE).")),
                   prose(f"Dos matices. La patronal de las ambulancias (ACEA) sí tiene dos reuniones publicadas, y una de las empresas del mismo concurso, Ivemon, una. Y Endesa, S.A. no está en la primera tabla aunque su NIF no recibió nada: su filial Endesa Energía ganó contratos por {big_eur(m['endesa_energia'])}."), id="opuestos")
    absent = section("Las que se reúnen sin inscripción publicada",
                     prose(f"Algunas de las más frecuentes no aparecen en el registro con su nombre: {join([f'{short(a)} ({num(b)})' for a, b, _ in c['sin_registro'][:4]])}. No es por sí solo un incumplimiento: la norma catalana [no obliga a inscribirse]({EXEMPT}) a sindicatos y patronales cuando defienden los intereses económicos y sociales que les son propios.",
                           f"En sentido contrario, {num(t['registro_sin_apuntes'])} de los {num(t['registro'])} grupos inscritos no tienen ni un encuentro publicado con la Generalitat. El registro vale también para ayuntamientos y diputaciones, así que pueden haberse inscrito para tratar con ellos."), id="sin-inscripcion")
    how = d.meta["ficheros"]
    title = f"Lobbies en Cataluña: {num(t['reuniones_grupos'])} reuniones con el Govern"
    desc = f"Reuniones de lobbies con el Govern desde 2016: quién se reúne más, con qué departamento, de qué habla y cuánto recibe de la Generalitat. {num(t['identificadas'])} grupos identificados."
    return done(d, Page(path=f"{BASE}cataluna/", title=title, h1=f"Quién se reúne con el Govern: {num(t['reuniones_grupos'])} reuniones con grupos de interés", description=desc, crumb="Cataluña",
                        dek=f"La Generalitat publica desde 2016 con qué grupos de interés se reúne cada alto cargo. Lo hemos ordenado: {num(t['identificadas'])} grupos identificados, sus temas y el dinero público que reciben. Una reunión no prueba influencia, y aquí hay casos en los dos sentidos.",
                        links=[("Dinero", "#dinero"), ("Quién entra", "#quien"), ("Departamentos", "#departamentos"), ("Temas", "#temas"), ("Datos", "#descargas")],
                        body=tiles + scat + FINDER + entra + vol + drop + regd + dept + silent + topics + asks + both + absent
                        + limits("Solo cuenta lo que cada cargo publica. Las llamadas, los mensajes y las comidas sin apuntar no están.", f"{num(t['nombres_sin_identificar'])} nombres, con {num(t['reuniones_sin_identificar'])} reuniones, no se han podido asignar a una organización. Están en los totales, no en las listas. {num(t['personas'])} son personas físicas y no las nombramos.",
                                 f"El dinero son importes adjudicados o concedidos entre 2023 y 2025, sin IVA, no pagos. Faltan los acuerdos marco, las concesiones que pagan los usuarios y los conciertos educativos, sanitarios y sociales. Un contrato de años anteriores puede seguir cobrándose.",
                                 f"El {pct(100 * m['ute']['eur'] / m['ute']['todo'], 0)} de lo adjudicado fue a uniones de empresas (UTE), que tienen su propio NIF. No se publica cuánto va a cada socia, así que no lo sumamos a ninguna; cada ficha dice en cuáles participa.",
                                 f"Dejamos fuera {num(m['omitido']['several'])} contratos con varios adjudicatarios, porque el registro no dice cuánto va a cada uno, y uno de 670 millones que parece un error al teclear (el siguiente lote del mismo concurso es de 12).",
                                 "El registro de grupos no publica el NIF. Lo enlazamos por el nombre exacto o revisándolo uno a uno; si había duda, la organización sale sin dinero. Las empresas de cada grupo las hemos buscado por la marca y comprobado una a una: puede faltar alguna con otro nombre.")
                        + section("Descargar los datos", prose(d.file(("organizaciones-cataluna.csv", "Organizaciones"), ("departamentos-cataluna.csv", "Departamentos por año"), ("temas-cataluna.csv", "Temas por departamento y año"), ("cargos-cataluna.csv", "Cargos obligados y último apunte"), ("empresas-del-mismo-grupo.csv", "Otras empresas de cada grupo"), ("perceptores-sin-reuniones.csv", "Perceptores sin reuniones"))), id="descargas")
                        + section("Fuentes", sources([(SRC[x][0], SRC[x][1], w) for x, w in (("agenda", f"{num(t['filas'])} apuntes, de los que usamos los {num(t['apuntes'])} con fecha desde 2016"), ("registro", f"{num(t['registro'])} grupos inscritos; no guardamos datos de contacto de personas"),
                                                                                               ("cargos", "altos cargos y subdirecciones con obligación de publicar"), ("contratos", f"{num(m['omitido']['rows'])} filas de 2023 a 2025"), ("ayudas", "subvenciones concedidas a personas jurídicas"))]), id="fuentes"),
                        ld=[dataset_ld(f"{BASE}cataluna/", "Reuniones de altos cargos de la Generalitat de Catalunya con grupos de interés, por organización", desc, [(f"/datos/lobbies/{f}", "text/csv") for f in ("organizaciones-cataluna.csv", "departamentos-cataluna.csv", "temas-cataluna.csv", "cargos-cataluna.csv")],
                                       [SRC[x] for x in ("agenda", "registro", "contratos", "ayudas")], temporal=f"2016-01-01/{how['gencat_agenda.csv']['fecha']}", modified=d.meta["descargado"], keywords=["grupos de interés Cataluña", "lobbies", "Generalitat de Catalunya", "agenda pública"])]))


# --- Brussels ---------------------------------------------------------------------------------------------------------

def cost(c: list | None) -> str:
    """What the register gives is a range of euros a year: [100000, 199999]."""
    if not c:
        return "No lo declara"
    return f"Menos de {num(c[1] + 1)} €" if not c[0] else f"{num(c[0])} € o más" if not c[1] else f"{num(c[0])} a {num(c[1])} €"


def band(c: list | None) -> str:
    """The same range in few characters, for the tables: [900000, 999999] -> «0,9 a 1 M€», [100000, 199999] -> «100 a 200 mil €»."""
    if not c or not c[0] or not c[1]:
        return cost(c)
    k, unit, d = (1e6, "M€", 2) if c[0] >= 500_000 else (1e3, "mil €", 0)
    a, b = (re.sub(r",?0+$", "", num(v / k, d)) if d else num(v / k) for v in (c[0], c[1] + 1))
    return f"{a} a {b} {unit}"


def eu_orgs(rows: list[dict], caption: str, by_cost: bool = False) -> str:
    """The two lists differ in the column that comes first, the one they are sorted by."""
    met, spent = ("Reuniones", "n"), ("Gasto al año", "n")
    cells = lambda r: ((num(r["reu"]), r["reu"]), (band(r["coste"]), r["coste"][0] if r["coste"] else -1))  # noqa: E731
    return table(["Organización", *((spent, met) if by_cost else (met, spent)), ("Con pase", "n"), "Tipo"],
                 [[link(EU_CARD + r["id"], label(r["n"])), *(cells(r)[::-1] if by_cost else cells(r)), num(r["acr"]), esc(r["tipo"])] for r in rows], raw=(0, 4), caption=caption)


def brussels(d: Data) -> Page:
    e, m, c, a = d.eu, d.eu["reuniones"], d.eu["coste"], d.eu["acreditadas"]
    by = {p["codigo"]: p for p in e["paises"]}
    es, fr, de = by["ES"], by["FR"], by["DE"]
    away = ("BE", "LU", "MT")
    named = {"ES": 9, "FR": 6, "DE": 6, "IT": 5, "PT": 5, "NL": 4, "PL": 4, "FI": 4, "IE": 4, "SE": 3, "DK": 3, "RO": 2, "EE": 2, "AT": 2, "CY": 1, "LT": 1}
    per_org = sum(p["reuniones"] for p in e["paises"]) / e["ue27"]
    tiles = stats([
        ("Organizaciones españolas inscritas", num(e["es"]), f"{pct(100 * e['es'] / e['total'])} de las {num(e['total'])} del registro"),
        ("Personas con pase para el Parlamento", num(a["personas"]), f"de {num(a['organizaciones'])} organizaciones españolas; en total hay {num(a['total'])}"),
        ("Reuniones con la Comisión", num(m["con_espanolas"]), f"desde el {fecha(m['desde'])}, con {num(m['organizaciones'])} organizaciones"),
        ("Gasto declarado al año", f"{num(c['min'] / 1e6)} a {num(c['max'] / 1e6)} M€", f"suma de {num(c['declaran'])} organizaciones; M€: millones de euros"),
    ])
    pts = [{"x": p["por_millon"], "y": p["reuniones_por_org"], "name": p["pais"], "size": 4 + p["acreditadas_millon"] ** .5 * 2.6, "color": RED if p["codigo"] == "ES" else "#7fa3cc", "label": named.get(p["codigo"])} for p in e["paises"] if p["codigo"] not in away]
    peers = figure("comparacion", f"Una organización española suma de media {num(es['reuniones_por_org'], 1)} reuniones con la Comisión; una francesa, {num(fr['reuniones_por_org'], 1)}, y una alemana, {num(de['reuniones_por_org'], 1)}",
                   kit.scatter(pts, xlabel="Organizaciones inscritas por millón de habitantes", ylabel="Reuniones con la Comisión por organización inscrita, 2014-2026", yfmt=num1, xref=("Media de la UE", e["ue27_por_millon"]), yref=("Media de la UE", per_org),
                               classes=[("España", RED), ("Otros países de la UE", "#7fa3cc")]),
                   dek=f"Por habitante, España tiene casi tantas organizaciones inscritas ({num(es['por_millon'], 1)} por millón) como Francia ({num(fr['por_millon'], 1)}) o Alemania ({num(de['por_millon'], 1)}). El tamaño del punto son las personas con pase para el Parlamento por habitante: {num(es['acreditadas_millon'], 1)} por millón en España, {num(fr['acreditadas_millon'], 1)} en Francia y {num(de['acreditadas_millon'], 1)} en Alemania.",
                   source=d.src("ue", "ue_reuniones", "poblacion"),
                   notes="Bélgica, Luxemburgo y Malta están en la tabla y en la media, pero no en el gráfico: tienen entre 127 y 237 organizaciones por millón y encogerían el resto. Bélgica y Luxemburgo acogen las instituciones europeas y muchas sedes de asociaciones de toda la UE.",
                   table_html=table(["País", ("Organizaciones", "n"), ("Por millón de habitantes", "n"), ("Personas con pase", "n"), ("Pases por millón", "n"), ("Reuniones con la Comisión", "n"), ("Reuniones por organización", "n"), ("Gasto declarado, millones €", "n")],
                                    [[p["pais"], num(p["organizaciones"]), num(p["por_millon"], 1), num(p["acreditadas"]), num(p["acreditadas_millon"], 1), num(p["reuniones"]), num(p["reuniones_por_org"], 1), (f"{num1(p['coste_min'] / 1e6)} a {num1(p['coste_max'] / 1e6)}", p["coste_min"])] for p in e["paises"]]))
    first, second = e["mas_reuniones"][:2]
    top = figure("quien-se-reune", f"{label(first['n'])} suma {num(first['reu'])} reuniones con la Comisión desde 2014; {label(second['n'])}, {num(second['reu'])}",
                 bars([(label(r["n"]), r["reu"], EU_CARD + r["id"], COLOR.get({"Empresas": "empresa", "ONG y redes": "ong", "Patronales y asociaciones de empresas": "patronal", "Consultoras": "consultora"}.get(r["tipo"]), GREY), r["tipo"]) for r in e["mas_reuniones"][:12]]),
                 dek=f"Reuniones con comisarios, sus gabinetes y altos directivos. Las diez primeras suman el {num(m['diez_primeras_pct'], 1)} % de todas las españolas; {num(e['es'] - m['organizaciones'])} de las {num(e['es'])} inscritas no tienen ninguna.",
                 source=d.src("ue_reuniones", "ue"), notes="Cada nombre enlaza su ficha en el registro europeo, con lo que declara: clientes, normas que sigue, gasto y ayudas europeas que recibe.",
                 table_html=eu_orgs(e["mas_reuniones"], "Las 25 organizaciones españolas con más reuniones publicadas."))
    spend = figure("gasto", f"{num(c['menos_de_50000'])} de las {num(c['declaran'])} que declaran gasto dicen no llegar a 50.000 € al año",
                   bars([(cost([low, high]), n) for low, high, n in c["tramos"]]), dek="Lo que cada organización dice gastar al año para influir en la Unión Europea, por tramos.", source=d.src("ue"),
                   notes=f"Es una declaración propia, en tramos. Hemos apartado {num(c['dudosas'])} declaraciones de 900.000 € o más de organizaciones sin personas con pase ni reuniones: parecen su presupuesto entero. Otras {num(c['sin_interes_comercial'])} dicen no defender intereses comerciales y declaran su presupuesto total, no lo que gastan en influir.")
    who = section("Quién gasta más", prose(f"Las que más dicen gastar son {join([label(r['n']) for r in e['mas_gasto'][:3]])}. Las {num(c['clientes'])} que trabajan para clientes, como las consultoras de comunicación, declaran lo que les paga cada uno y no salen en esta tabla."),
                  whole(eu_orgs(e["mas_gasto"], "Las 15 con más gasto declarado. M€: millones de euros al año. Pulsa en una columna para ordenar.", True)), id="quien-gasta")
    cat = {x["tipo"]: x for x in e["categorias"]}
    firms, trade = cat["Empresas"], cat["Patronales y asociaciones de empresas"]
    kinds = section("Qué tipo de organizaciones hay", prose(f"Empresas y patronales son la mitad de las españolas ({pct(firms['es_pct'] + trade['es_pct'])}) y suman {num(100 * (firms['reuniones'] + trade['reuniones']) / m['pares'])} de cada 100 reuniones. Las ONG son el {pct(cat['ONG y redes']['es_pct'])} y suman {num(100 * cat['ONG y redes']['reuniones'] / m['pares'])} de cada 100."),
                    whole(table(["Tipo", ("Españolas", "n"), ("Reuniones", "n"), ("Con pase", "n"), ("% de las españolas", "n"), ("% de todo el registro", "n")], [[x["tipo"], num(x["es"]), num(x["reuniones"]), num(x["acreditadas"]), (pct(x["es_pct"]), x["es_pct"]), (pct(x["todas_pct"]), x["todas_pct"])] for x in e["categorias"]])), id="tipos")
    t0 = e["temas"][0]
    topics = figure("intereses", f"{t0['tema']} es el interés que más marcan las españolas: {num(t0['es_pct'])} de cada 100, frente a {num(t0['todas_pct'])} en todo el registro",
                    kit.dumbbell([(x["tema"], x["todas_pct"], x["es_pct"]) for x in e["temas"][:12]], "Todo el registro", "Españolas", lambda v: pct(v, 0)), dek="Cada organización marca los asuntos que le interesan, casi siempre varios. Estos son los doce más marcados por las españolas.", source=d.src("ue"),
                    table_html=table(["Asunto", ("Españolas", "n"), ("Todo el registro", "n")], [[x["tema"], (pct(x["es_pct"], 1), x["es_pct"]), (pct(x["todas_pct"], 1), x["todas_pct"])] for x in e["temas"]]))
    yy = {y: (a_, b_) for y, a_, b_ in m["por_ano"]}
    lost = {y: 100 * (g + k) / (f + h) for y, f, g, h, k in m["todas_por_ano"]}
    every = {y: f for y, f, *_ in m["todas_por_ano"]}
    share = lambda y: 100 * yy[y][0] / every[y]  # noqa: E731
    years = figure("por-ano", f"Las reuniones de españolas con comisarios pasaron de {num(yy['2024'][0])} en 2024 a {num(yy['2025'][0])} en 2025, un salto parecido al del resto de países",
                   kit.lines([{"name": "Comisarios y gabinetes", "color": "#2a78d6", "points": [(int(y), a_) for y, a_, _ in m["por_ano"]]}, {"name": "Directivos", "color": "#eb6834", "points": [(int(y), b_) for y, _, b_ in m["por_ano"]]}]),
                   dek=f"La parte española es casi la misma: {num(share('2024'), 1)} de cada 100 reuniones publicadas con comisarios y sus gabinetes en 2024 y {num(share('2025'), 1)} en 2025. El salto de los directivos, de {num(yy['2024'][1])} a {num(yy['2025'][1])}, coincide con una norma nueva: desde 2025 publican sus reuniones todos los cargos directivos, no solo los directores generales.",
                   source="[Decisión (UE) 2024/3082 de la Comisión](https://eur-lex.europa.eu/eli/dec/2024/3082/oj) y " + d.src("ue_reuniones"),
                   notes=f"2014 empieza en noviembre y 2026 llega al {fecha(m['hasta'])}. Los años antiguos están incompletos: de las organizaciones que ya no siguen en el registro no sabemos el país. En 2015 son el {num(lost['2015'])} % de las reuniones; en 2025, el {num(lost['2025'], 1)} %.",
                   table_html=table(["Año", ("Con comisarios y gabinetes", "n"), ("Con directivos", "n"), ("Todas las reuniones con comisarios, de cualquier país", "n"), ("Sin país conocido, comisarios y directivos", "n")], [[y, a_, b_, num(every[y]), (pct(lost[y], 1), lost[y])] for y, a_, b_ in m["por_ano"]]))
    title = f"Lobbies españoles en Bruselas: {num(e['es'])} organizaciones"
    desc = f"Qué empresas, patronales y ONG españolas se inscriben para influir en la Unión Europea, cuánto dicen gastar y cuántas reuniones suman con la Comisión, comparadas con las de otros países."
    files = [("espanolas-en-bruselas.csv", "Organizaciones españolas"), ("paises-en-bruselas.csv", "Comparación de los 27 países")]
    return done(d, Page(path=f"{BASE}bruselas/", title=title, h1=f"Lobbies españoles en Bruselas: {num(e['es'])} inscritos y, de media, la mitad de reuniones que los franceses", description=desc, crumb="Bruselas", ld=[dataset_ld(f"{BASE}bruselas/", "Organizaciones españolas en el registro de transparencia de la Unión Europea", desc, [(f"/datos/lobbies/{f}", "text/csv") for f, _ in files], [SRC[k] for k in ("ue", "ue_reuniones", "poblacion")], temporal=f"{m['desde']}/{m['hasta']}", modified=d.meta["descargado"], keywords=["lobbies españoles en Bruselas", "registro de transparencia", "Comisión Europea", "grupos de interés"])],
                        dek=f"Quien quiere reunirse con un comisario o tener un pase para entrar en el Parlamento Europeo tiene que inscribirse en un registro público. Hay {num(e['es'])} organizaciones con sede en España, y {num(d.recent)} se dieron de alta en 2025 y 2026.",
                        links=[("Con otros países", "#comparacion"), ("Reuniones", "#quien-se-reune"), ("Gasto", "#gasto"), ("Intereses", "#intereses"), ("Datos", "#descargas")],
                        body=tiles + peers + top + spend + who + kinds + topics + years
                        + limits("El gasto y los intereses los declara cada organización, y no los hemos podido comprobar por otra vía.", "Contamos sedes en España. La filial de una multinacional extranjera puede estar inscrita desde su país, y una patronal europea puede defender a empresas españolas sin aparecer aquí.",
                                 "Solo se publican las reuniones con comisarios, sus gabinetes y directivos de la Comisión. Las de los eurodiputados se publican aparte, en la web del Parlamento, y no están en estos datos.", "Cuando a la reunión va una consultora, puede constar ella y no el cliente que la paga.")
                        + section("Descargar los datos", prose(d.file(*files)), id="descargas")
                        + section("Fuentes", sources([(*SRC["ue"], f"{num(e['total'])} organizaciones y personas con pase por organización; descargado el {d.day}"), (*SRC["ue_reuniones"], f"{num(m['filas'])} reuniones publicadas"), (*SRC["poblacion"], "para calcular las cifras por habitante"),
                                                       ("Acuerdo interinstitucional de 20 de mayo de 2021", "https://eur-lex.europa.eu/eli/agree_interinstit/2021/611/oj", "quién debe inscribirse y para qué")]), id="fuentes")))


# --- the state register -----------------------------------------------------------------------------------------------

def state(d: Data) -> Page:
    s = d.map["estado"]
    v = s["votos"][-1]
    by = {n: x for n, *x in s["diputados"]}
    against = sorted((n for n, x in by.items() if x[1] == sum(x)), key=lambda n: -by[n][1])
    bloc = sum(by[n][1] for n in against)
    word = {"S": tag("si", "Sí"), "N": tag("no", "No"), "A": tag("nd", "Abst.")}
    tiles = stats([
        ("Votos en contra del registro", num(v["no"]), f"frente a {num(v['si'])} a favor y {num(v['abs'])} abstenciones"),
        ("Tiempo en vigor", "Tres semanas", "del 27 de agosto al 18 de septiembre de 2026"),
        ("Multa más alta prevista", "40.000 €", "por influir con engaños o saltarse el registro más de una vez"),
        ("Registros estatales obligatorios hoy", "Ninguno", f"la CNMC tiene uno voluntario, con {num(d.map['cnmc'])} inscritos"),
    ])
    vote = figure("votacion", f"PP, Vox, Junts y UPN sumaron {num(bloc)} de los {num(v['no'])} votos que tumbaron el registro", vote_bars(d), dek=f"Votación del {fecha(v['fecha'])} para convalidar el decreto ley. El Congreso tiene 30 días para aprobar un decreto ley; si lo rechaza, deja de valer.",
                  source=f"[resultado oficial en congreso.es]({v['url']}) y [acuerdo de derogación en el BOE]({SRC['derogacion'][1]}).",
                  notes="Un diputado de Sumar votó en contra y tres se abstuvieron. La web del Congreso rechaza las descargas automáticas; estos votos salen de la copia que guarda nuestro [archivo de votaciones](/citizen/vota/temas/).",
                  table_html=table(["Partido", ("A favor", "n"), ("En contra", "n"), ("Abstención", "n")], [[party(n), *x] for n, x in by.items()]))
    asked = section("Qué exigía el decreto", prose("Se aplicaba al Gobierno, a la Administración del Estado y a sus organismos: ministros, altos cargos, asesores y directivos. El Congreso y el Senado quedaban fuera."),
                    whole(table(["Obligación", "Qué decía", "Artículo"], [
                        ["Registro público y gratuito", "Quién ejerce influencia, para quién, con qué presupuesto y cuánto dinero público recibe. En formatos que se puedan descargar.", "5, 6 y 7"],
                        ["Sin inscripción no hay reunión", "Como excepción valía un compromiso por escrito de inscribirse en tres días hábiles.", "7.5 y 7.6"],
                        ["Agenda en un mes", "Los cargos públicos debían publicar todas sus reuniones y contactos con grupos en el plazo de un mes.", "10"],
                        ["Papeles a la vista", "Los documentos entregados por el grupo eran públicos salvo excepción justificada, y las actas iban al registro.", "6.2 y 11"],
                        ["Huella en cada norma", "Un informe con lo que pidió cada grupo y qué cambió en el texto.", "13"],
                        ["Puertas giratorias", "Los grupos profesionales debían publicar quién de su equipo tuvo un puesto público en los cinco años anteriores. Los altos cargos no podían hacer lobby durante dos años sobre las materias de su departamento.", "8 y disp. final 1.ª"],
                        ["Multas", "De 5.000 a 40.000 € las muy graves, y de 2.000 a 5.000 € las graves. También la expulsión del registro.", "15"]], sort=False,
                        limit_note=f"Resumen nuestro del [texto publicado en el BOE]({SRC['decreto'][1]}).")), id="que-exigia")
    said = section("Qué alegaron quienes votaron en contra", prose(
        "Votar no al decreto no es lo mismo que oponerse a que haya registro. El PP defendió seguir con el proyecto de ley que llevaba parado desde 2025. Vox criticó que se legislara por decreto sin pasar por el debate del Congreso. Junts dijo que no se había negociado y que favorecía a las grandes empresas frente a las pequeñas.",
        "También hubo quejas entre los socios del Gobierno porque el texto trataba como grupos de interés a los sindicatos y a las patronales. El Gobierno prometió aclararlo en otra norma.",
        "Resumimos dos crónicas de prensa de aquella sesión, la de [Es Diari](https://www.menorca.info/actualidad/nacional/2026/09/16/2709899/confirma-rechazo-decreto-lobbies-impedira-convalidarlo-junts-vox.html) y la de [Demócrata](https://www.democrata.es/politica/congreso-y-senado/el-congreso-tumba-el-decreto-del-gobierno-sobre-lobbies-con-el-apoyo-de-pp-vox-y-junts/). El acta oficial está en la web del Congreso, que rechaza la lectura automática."), id="argumentos")
    heads = {"2025-03-25": "Devolver la ley, marzo de 2025", "2025-06-10": "Registro propio, junio de 2025", "2025-10-16": "Texto de Vox, octubre de 2025", "2026-09-16": "Decreto, sept. de 2026"}
    late = s["votos"][::-1]
    votes = section("Cómo ha votado cada partido desde 2025", prose("El registro llegó cuatro veces al Pleno. En dos de ellas se votaba una propuesta de Vox contra el texto, así que el «no» servía para seguir adelante."),
                    whole(table(["Partido", *[heads[x["fecha"]] for x in late]], [[esc(party(p)), *[word[x["grupos"][p]] for x in late]] for p in s["partidos"]], raw=(0, 1, 2, 3, 4), sort=False, caption="Lo que votó la mayoría de cada partido.")),
                    bullets([f"[{fecha(x['fecha'])}]({x['url']}). {x['que']}: {num(x['si'])} sí, {num(x['no'])} no y {num(x['abs'])} abstenciones." for x in late]), id="votaciones")
    line = section("Cronología", bullets([
        "**2021.** España se compromete con la Unión Europea, en el Plan de Recuperación, a crear un registro público obligatorio.",
        f"**{fecha(s['votos'][0]['fecha'])}.** El Congreso rechaza devolver al Gobierno su proyecto de ley de grupos de interés. El proyecto no llega a votarse.",
        f"**{fecha(s['votos'][1]['fecha'])}.** Se empieza a tramitar una reforma del Reglamento para que el Congreso tenga su propio registro. Tampoco se termina.",
        "**25 de agosto de 2026.** El Gobierno aprueba el registro por decreto ley. Se publica el 26 y entra en vigor el 27.",
        f"**{fecha(v['fecha'])}.** El Congreso lo rechaza. El BOE publica la derogación dos días después.",
        f"**5 de octubre de 2026.** Se disuelven las Cortes y caducan el proyecto de ley y la reforma del Reglamento. Para que haya registro hay que empezar de nuevo."]), id="cronologia")
    now = section("Qué se aplica hoy", bullets([
        "**Gobierno central:** no hemos encontrado ninguna ley que obligue a los ministros a publicar con qué grupos se reúnen. Ni la [Ley de Transparencia](https://www.boe.es/buscar/act.php?id=BOE-A-2013-12887) ni la [ley de altos cargos](https://www.boe.es/buscar/act.php?id=BOE-A-2015-3444) lo piden. La Moncloa publica una [agenda diaria](https://www.lamoncloa.gob.es/gobierno/agenda/Paginas/agenda.aspx) de actos.",
        f"**Diputados y senadores:** su [código de conducta]({SRC['conducta'][1]}) les pide desde 2020 publicar las reuniones con grupos de interés. El [BOE]({SRC['codigo'][1]}), que cita el informe de 2025 de las propias Cortes, dice que lo hace una minoría.",
        f"**Competencia:** la CNMC tiene un [registro voluntario]({SRC['cnmc'][1]}) con {num(d.map['cnmc'])} inscritos.",
        f"**Comunidades autónomas:** cuatro tienen registro obligatorio en marcha y dos publican con qué grupo fue cada reunión. [Ver la tuya](/{BASE}#comunidades).",
        "**Otros países:** en 2024 tenían un registro público de lobbies 15 de los 27 países de la UE, según un recuento de Transparencia Internacional que recoge el BOE."]), id="hoy")
    faq_html, faq_ld = kit.faq([
        ("¿Existe un registro de lobbies en el Estado español?", f"No. El que creó el Gobierno en agosto de 2026 quedó derogado al rechazarlo el Congreso el {fecha(v['fecha'])}."),
        ("¿Quién votó en contra del registro de lobbies?", f"PP, Vox, Junts y UPN, además de un diputado de Sumar y otro sin partido asignado: {num(v['no'])} votos. Votaron a favor {num(v['si'])} diputados y se abstuvieron {num(v['abs'])}."),
        ("¿Valió de algo mientras estuvo en vigor?", "No hemos encontrado ninguna inscripción publicada de esas tres semanas. El Consejo de Transparencia, que debía llevar el registro, ya no tiene página sobre él en su web."),
    ])
    title, desc = "Registro de lobbies estatal: qué exigía y quién lo tumbó", f"El Congreso rechazó el registro obligatorio de lobbies por {num(v['no'])} votos contra {num(v['si'])}. Qué obligaba a publicar, qué votó cada partido y qué norma se aplica hoy."
    files = [("votacion-registro-estatal.csv", "Votaciones por partido"), ("mapa-opacidad.csv", "Registros y agendas por administración")]
    return done(d, Page(path=f"{BASE}registro-estatal/", title=title, h1=f"El registro estatal de lobbies duró tres semanas: {num(v['no'])} votos contra {num(v['si'])}", description=desc, crumb="El registro estatal", ld=[faq_ld],
                        dek="En agosto de 2026 España tuvo por primera vez un registro obligatorio de grupos de interés para el Gobierno central. El Congreso lo rechazó en septiembre. Esto es lo que pedía, quién votó qué y qué queda hoy.",
                        links=[("La votación", "#votacion"), ("Qué exigía", "#que-exigia"), ("Argumentos", "#argumentos"), ("Qué se aplica hoy", "#hoy")],
                        body=tiles + vote + asked + said + votes + line + now
                        + limits("El voto fue sobre el decreto entero, que también cambiaba otras normas. No separa a quien rechazaba el registro de quien rechazaba la forma de aprobarlo.", "La columna de cada votación recoge lo que hizo la mayoría del partido; el gráfico de arriba cuenta diputado a diputado.")
                        + faq_html + section("Descargar los datos", prose(d.file(*files)), id="descargas")
                        + section("Fuentes", sources([(*SRC["decreto"], "texto que creó el registro"), (*SRC["derogacion"], "resolución de 16 de septiembre de 2026"), (*SRC["disolucion"], "fin de la legislatura"), (*SRC["codigo"], f"recopilación oficial de normas sobre lobbies, edición de {d.map['codigo_boe']}"), (*SRC["conducta"], "artículo 6, agenda de los parlamentarios"),
                                                       ("Reglamento del Congreso, BOE", BOE + "BOE-A-1982-5196", "artículo 207: al disolverse la Cámara caducan los asuntos pendientes")]), id="fuentes")))


# --- organisations ----------------------------------------------------------------------------------------------------

def index(d: Data) -> Page:
    n, last = len(d.cards), d.cards[-1]
    rows = [[org(x["n"], x["slug"]), num(x["reu"]), num(x["car"]), (big_eur(money(x)), money(x)) if x["eur"] else ("sin NIF enlazado", -1), kind(x), kit.cap(AREA[x["a"][0][0]]), "Sí" if x["r"] else "No\u00a0consta"] for x in d.cards]
    kinds = sorted(((many(t), sum(x["t"] == t for x in d.cards)) for t in {x["t"] for x in d.cards}), key=lambda x: (-x[1], x[0]))
    title = f"Los {n} grupos que más se reúnen con la Generalitat"
    desc = f"Lista con buscador de las {n} organizaciones con más reuniones publicadas con altos cargos de la Generalitat: tipo, departamento, inscripción y dinero público."
    return done(d, Page(path=f"{BASE}organizaciones/", title=title, h1=f"Las {n} organizaciones que más se reúnen con altos cargos de la Generalitat", description=desc, crumb="Organizaciones",
                        dek=f"Empresas, patronales, sindicatos, colegios profesionales y ONG con al menos {num(last['reu'])} reuniones publicadas desde 2016. Cada una tiene su ficha: con quién se reúne, de qué habla y qué dinero público recibe.",
                        body=table(["Organización", ("Reuniones", "n"), ("Cargos", "n"), ("Dinero 2023-2025", "n"), "Tipo", "Departamento principal", "¿Inscrita?"], rows, raw=(0,), filter_label="Filtra por nombre, tipo o departamento",
                                   limit_note=f"Pulsa en una columna para ordenar. Cargos: con cuántos cargos distintos se reunió. Dinero: subvenciones y contratos de la Generalitat, también a las demás empresas de su grupo. {d.file(('organizaciones-cataluna.csv', 'Todas las organizaciones en CSV'))}")
                        + section("Cómo leer esta lista", prose(f"Hay {join([f'{b} {a}' for a, b in kinds[:4]])}. Solo la Generalitat publica reuniones con el detalle que hace falta para una ficha así; por eso no hay fichas de quien se reúne con ministros.",
                                                                "Estar arriba no es una mala señal: quiere decir que sus reuniones se han publicado. Y recibir dinero público tampoco lo es: entre las que más cobran hay entidades que gestionan servicios sociales por encargo."), id="como-leer")
                        + section("Fuentes", sources([(*SRC["agenda"], f"descargada el {d.day}"), (*SRC["registro"], "categoría y fecha de alta"), (*SRC["contratos"], "adjudicaciones de 2023 a 2025"), (*SRC["ayudas"], "concesiones de 2023 a 2025")]), id="fuentes")))


def money_for(items: list, brief: str, grouped: bool) -> str:
    """The largest grants and contracts, each with its official text: what the money of the table above was for."""
    if not items:
        return ""
    rows = [[f'<span lang="{"ca" if k == "con" else "es"}">{esc(t)}</span>', "Contrato" if k == "con" else "Ayuda", (big_eur(e).replace("millones €", "M€"), e)] for k, t, e in items]
    return whole(table(["Para qué es la parte más grande", "Tipo", ("Importe", "n")], rows, raw=(0,), sort=False,
                       caption=f"Lo de más importe de 2023 a 2025{', con las empresas de su grupo' if grouped else ''}. Texto oficial de cada convocatoria o contrato, recortado y en el idioma en que se publicó. M€: millones de euros."))


def card(d: Data, x: dict, medians: dict[str, tuple[int, float, float]], near: list[dict]) -> Page:
    name, brief, reu = x["n"], short(x["n"]), x["reu"]
    area, share = AREA[x["a"][0][0]], 100 * x["a"][0][1] / reu
    years = [str(2016 + i) for i in range(11)]
    peak = max(range(11), key=lambda i: x["y"][i])
    mine, cash, r, gr = own(x), money(x), x["r"], x["gr"] or {"y": [0, 0, 0], "top": [], "n": 0, "ute": 0, "nu": 0}
    rest = sum(gr["y"])
    grouped = rest >= 10_000 and rest >= .01 * mine
    firms = ("empresa", "empresas") if x["t"] in ("empresa", "consultora", "eventos") else ("entidad", "entidades")
    tile_eur = lambda v: big_eur(v).replace("millones €", "M€")  # noqa: E731
    of_kind, mid_reu, mid_car = medians[x["t"]]
    tiles = stats([
        ("Reuniones publicadas", num(reu), f"puesto {x['pos']} de {num(d.ranked)} organizaciones"),
        ("Cargos distintos", num(x["car"]), f"en {num(x['dias'])} días"),
        ("¿Inscrita como grupo de interés?", "Sí" if r else "No consta", f"desde el {fecha(r['alta'])}, con el número {r['codigo']}" if r else "no aparece en el registro con este nombre"),
        ("Dinero público, 2023-2025", tile_eur(cash) if cash is not None else "Sin enlazar",
         "el registro no publica su NIF" if cash is None else ("millones de euros en " if cash >= 1e6 else "en ") + "subvenciones y contratos de la Generalitat" + (f" a su grupo; a su NIF, {tile_eur(mine)}" if grouped else "")),
    ])
    by_year = figure("por-ano", f"{years[peak]} fue el año con más reuniones: {num(x['y'][peak])}", columns(list(zip(years, x["y"]))), source=d.src("agenda"),
                     notes=f"2026 llega al 22 de diciembre y desde marzo hay menos apuntes en toda la agenda. En nuestra lista hay {of_kind} {many(x['t'])}: la mitad pasa de {num(mid_reu)} reuniones y de {num(mid_car)} cargos distintos." if of_kind > 2 else "2026 llega al 22 de diciembre y desde marzo hay menos apuntes en toda la agenda.")
    head = f"{num(share)} de cada 100 reuniones fueron con {area}" if share < 99.5 else f"Todas sus reuniones fueron con {area}"
    where = figure("departamentos", head, bars([(kit.cap(AREA[a]), n) for a, n in x["a"]]), dek=f"Se ha reunido con {n_(x['na'], 'departamento', 'departamentos')} de la Generalitat." + (f" Aquí están los {len(x['a'])} primeros." if x["na"] > len(x["a"]) else ""), source=d.src("agenda"),
                   notes="Juntamos los departamentos que cambiaron de nombre entre gobiernos.")
    units = whole(table(["Despacho u organismo", "Departamento", ("Reuniones", "n")], [[kit.cap(u), kit.cap(AREA[a]), num(n)] for u, a, n in x["u"]], caption=f"Dónde se reúne más {brief.rstrip('.')}.", limit_note=f"Y {n_(x['nu'] - len(x['u']), 'despacho más', 'despachos más')}." if x["nu"] > len(x["u"]) else ""))
    body = [tiles, by_year, where, units]
    if x["ct"] >= 5:
        first = d.topic[x["te"][0][0]]
        body.append(figure("temas", f"De qué se habló: {first if first.startswith('Unión Europea') else first[0].lower() + first[1:]} es el tema más repetido", bars([(d.topic[t], n) for t, n in x["te"]]),
                           dek=f"{num(x['ct'])} de sus {num(reu)} reuniones publican un asunto que permite saber el tema." + (f" {n_(x['va'], 'no dice', 'no dicen')} nada concreto." if x["va"] else ""), source=d.src("agenda"),
                           notes="Asignamos el tema por las palabras del asunto publicado; una reunión puede tener dos."))
    else:
        body.append(section("De qué se habló", prose(f"Casi nunca se puede saber: {'una' if x['ct'] == 1 else num(x['ct'])} de sus {num(reu)} reuniones {'tiene' if x['ct'] == 1 else 'tienen'} un asunto que permita reconocer el tema."), id="temas"))
    if x["eur"]:
        cell = lambda *v: [tile_eur(e) for e in v] if grouped else [eur(e) for e in v[:2]]  # five columns only fit on a phone with short amounts  # noqa: E731
        rows = [[str(2023 + i), num(x["y"][7 + i]), *cell(a, b, gr["y"][i])] for i, (a, b, _) in enumerate(x["eur"])]
        rows.append(["Total", num(sum(x["y"][7:10])), *cell(sum(a for a, _, _ in x["eur"]), sum(b for _, b, _ in x["eur"]), rest)])
        loans = sum(c for _, _, c in x["eur"])
        more = gr["n"] - len(gr["top"])
        names = [f"{a} ({big_eur(b)})" for a, b in gr["top"]] + ([f"{num(more)} más"] if more > 0 else [])
        about = [f"**Con su grupo suma más.** {f'Otra {firms[0]}' if gr['n'] == 1 else f'Otras {firms[1]}'} de su grupo, con otro NIF, {'recibió' if gr['n'] == 1 else 'recibieron'} {big_eur(rest)}: {join(names) if gr['n'] > 1 else gr['top'][0][0]}."] if grouped else []
        if gr["ute"] >= 10_000:
            about.append(f"En uniones con otras empresas (UTE) ganó contratos por {big_eur(gr['ute'])}. No se publica cuánto es para cada una, así que no lo sumamos.")
        if x["union"] and mine:
            about.append("Casi todo figura a nombre de una unión de empresas (UTE) con otra compañía.")
        if x["gemela"]:
            about.append(f"Las demás empresas de su grupo están en la ficha de [{FORMS.sub('', x['gemela'][0])}](/{BASE}organizaciones/{x['gemela'][1]}/)." if x["gemela"][1] else "")
        if x["k"] == "805":
            about.append("Es concesionaria de la Generalitat: lo que cobra por su concesión, anterior a 2023, no sale aquí.")
        body.append(section("Reuniones y dinero, uno al lado del otro",
                            prose(("No constan subvenciones ni contratos nuevos de la Generalitat a su NIF entre 2023 y 2025." if not mine else f"Entre 2023 y 2025 constan {big_eur(mine)} en subvenciones y contratos de la Generalitat a su NIF.") + (f" Además, préstamos por {big_eur(loans)}, que se devuelven." if loans else ""), *filter(None, about),
                                  f"Que haya reuniones y dinero a la vez no prueba que lo uno lleve a lo otro. [En el conjunto de Cataluña la relación es débil](/{BASE}cataluna/#dinero){'; entre las consultoras, fuerte' if x['t'] == 'consultora' else ''}."),
                            table(["Año", ("Reuniones", "n"), ("Ayudas", "n"), ("Contratos", "n"), *([("Su grupo", "n")] if grouped else [])], rows, sort=False, limit_note=f"Ayudas: subvenciones concedidas a su NIF ({join(x['nif'])}). Contratos: adjudicados a ese NIF, sin IVA. {'Su grupo: lo uno y lo otro a empresas de su grupo con otro NIF. M€: millones de euros. ' if grouped else ''}Los contratos ganados antes de 2023 no salen aunque sigan cobrándose. Fuente: {d.src('contratos', 'ayudas')}"),
                            money_for(x["para"], brief, bool(grouped)), id="dinero"))
    else:
        body.append(section("Dinero público", prose("No damos cifras. El registro de grupos no publica el NIF y no hemos podido comprobar con seguridad cuál es el de esta organización."), id="dinero"))
    more = []
    if x["otros"].get("gva"):
        more.append(f"**Generalitat Valenciana:** {n_(x['otros']['gva'], 'actividad de influencia publicada', 'actividades de influencia publicadas')} desde 2021.")
    if x["otros"].get("madrid"):
        more.append(f"**Ayuntamiento de Madrid:** {n_(x['otros']['madrid'], 'acto marcado', 'actos marcados')} como actividad de lobby.")
    if (u := x["otros"].get("ue")):
        more.append(f"**Bruselas:** está en el [registro de la Unión Europea]({EU_CARD}{u['id']}), {'sin reuniones publicadas con la Comisión' if not u['reu'] else 'con ' + n_(u['reu'], 'reunión', 'reuniones') + ' con la Comisión'} y {'sin personas' if not u['acr'] else n_(u['acr'], 'persona', 'personas')} con pase para el Parlamento." + (f" Declara un gasto anual de {cost(u['coste'])[0].lower() + cost(u['coste'])[1:]}." if u["coste"] else ""))
    if more:
        body.append(section("En otras administraciones", bullets(more), id="otras"))
    if not r:
        body.append(section("Por qué puede no estar inscrita", prose(f"No aparece en el registro catalán con este nombre. No es por sí solo un incumplimiento: puede estar inscrita con otro, y la norma [exime a sindicatos y patronales]({EXEMPT}) cuando defienden los intereses económicos y sociales que les son propios."), id="inscripcion"))
    body.append(section(OTHERS[x["t"]] if near else "Para seguir", ('<ul class="links">' + "".join(f"<li>{org(called(y['n']), y['slug'])} ({num(y['reu'])})</li>" for y in near) + "</ul>") if near else "",
                        prose(f"[Las {len(d.cards)} organizaciones](/{BASE}organizaciones/) · [Análisis de Cataluña](/{BASE}cataluna/) · [Lobbies en España](/{BASE})"), id="parecidas"))
    raw = f"https://analisi.transparenciacatalunya.cat/resource/hd8k-y28e.csv?$where=n_mero_de_rgi='{r['codigo']}'&$limit=5000" if r else ""
    body.append(limits("Contamos una reunión por cada cargo: si van dos cargos a la misma cita, son dos.", "Solo aparece lo que cada cargo publica. Una reunión no prueba influencia, y publicarla es cumplir la norma."))
    body.append(section("Fuentes", sources(([("Sus apuntes en la agenda oficial", raw, "descarga directa del portal de la Generalitat, por número de registro")] if r else []) + [(*SRC["agenda"], f"descargada el {d.day}"), (*SRC["registro"], r["categoria"].replace("’", "'") if r else "consultado por nombre")] + ([(*SRC["contratos"], "adjudicaciones"), (*SRC["ayudas"], "subvenciones")] if x["eur"] else [])), id="fuentes"))
    # A search result shows some 60 characters: long names give way to their short form.
    title = next((t for t in (f"{name}: {num(reu)} reuniones con la Generalitat", f"{brief}: {num(reu)} reuniones con la Generalitat") if len(t) <= 64), f"{brief}: {num(reu)} reuniones con el Govern")
    desc = f"{brief} se ha reunido {num(reu)} veces con {num(x['car'])} cargos de la Generalitat desde {x['first'][:4]}, sobre todo con {area}. Temas, inscripción y dinero público."
    p = Page(path=f"{BASE}organizaciones/{x['slug']}/", title=title, brand=len(title) < 46, h1=f"{name}: {num(reu)} reuniones con altos cargos de la Generalitat", description=desc, crumb=called(name), cls="perfil", body="".join(body),
             crumbs=[("Lobbies", f"/{BASE}"), ("Organizaciones", f"/{BASE}organizaciones/")],
             dek=f"{kind(x)}. Es la {'' if x['pos'] == 1 else str(x['pos']) + '.ª '}organización con más reuniones publicadas en la agenda de la Generalitat, entre el {fecha(x['first'])} y el {fecha(x['last'])}.")
    return done(d, p)


# --- entry points -----------------------------------------------------------------------------------------------------

def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    v, res, farm = d.map["estado"]["votos"][-1], d.map["resumen"], d.cards[0]
    return [
        {"big": f"{len(res['grupos'])} de 17", "text": "comunidades publican con qué lobby se reúne cada alto cargo. El Gobierno central no lo hace.", "href": f"/{BASE}"},
        {"big": f"{num(v['no'])} a {num(v['si'])}", "text": "El Congreso tumbó en septiembre el primer registro estatal de lobbies. Hoy no hay ninguno obligatorio.", "href": f"/{BASE}registro-estatal/"},
        {"big": num(farm["reu"]), "text": f"reuniones de {farm['n']} con la Generalitat desde 2016: es la organización que más se reúne.", "href": f"/{BASE}cataluna/"},
        {"big": num(d.eu["es"]), "text": "organizaciones españolas están inscritas para influir en la Unión Europea.", "href": f"/{BASE}bruselas/"},
    ]


def pages(ctx):
    d = Data(ctx)
    groups: dict[str, list[dict]] = defaultdict(list)
    for x in d.cards:
        groups[x["t"]].append(x)
    medians = {t: (len(g), median([x["reu"] for x in g]), median([x["car"] for x in g])) for t, g in groups.items()}
    ctx.write(f"{BASE}indice.json", json.dumps([[x["n"], f"{kind(x)} · {num(x['reu'])} reuniones", x["slug"], x["reu"]] for x in d.cards], ensure_ascii=False, separators=(",", ":")))
    yield hub(d)
    yield catalonia(d)
    yield brussels(d)
    yield state(d)
    yield index(d)
    for x in d.cards:
        g = groups[x["t"]]
        i = g.index(x)
        a = max(0, min(i - 4, len(g) - 9))
        yield card(d, x, medians, [y for y in g[a:a + 9] if y is not x][:8])
