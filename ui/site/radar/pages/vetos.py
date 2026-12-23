"""/contratos-publicos/vetadas/: which companies are banned from public contracts, where, why, and what they win meanwhile.

Every figure comes from data/vetos.json, written by etl/integridad_es/vetos_build.py from the lists of five regions, the World Bank's
list and the contracts database; the documents behind each date and quote are checked there.

Rules of this section: only legal persons, only bans in force, and what a company won elsewhere is always next to the scope of its
ban, because most bans cover one body and contracting with the others is legal. A ban leaves the page on the day it ends (data-ends,
radar.js), even if the site is not built again. where() and why() are shared with the pages about cartels."""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter

import kit
from kit import SERIES, Page, bars, big_eur, bullets, columns, dataset_ld, esc, eur, fecha, figure, join, link, md, num, num1, pct, prose, section, sources, stats, table

BASE = "contratos-publicos/vetadas/"
BANK = BASE + "banco-mundial/"
CARTELS = "/contratos-publicos/carteles/"
PUBLISHED = "2026-12-23"
CSV = "/datos/vetadas/"
LCSP = "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902"
PLACSP = "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"
ROLECE = "https://contrataciondelestado.es/wps/portal/rolece"
DEBARRED = "https://projects.worldbank.org/en/projects-operations/procurement/debarred-firms"
BID = "https://data.iadb.org/es/dataset/dataset-of-sanctioned-firms-and-individuals"
BEFORE, AFTER, DOUBT = "#9aa3a0", SERIES[0], SERIES[3]
SMALL = {1: "una", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve", 10: "diez", 11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince"}
MON = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
# Article 71 of the law, letter by letter: (name in a table, words in the middle of a sentence).
CAUSE = {
    "71.1.a": ("Condena penal firme", "por una condena penal firme"),
    "71.1.b": ("Sanción firme (la lista no dice cuál)", "por una sanción firme que la lista no identifica"),
    "71.1.e": ("Datos falsos o cambios sin comunicar", "por dar datos falsos o no comunicar un cambio"),
    "71.1.f": ("Sanción en subvenciones o impuestos", "por una sanción firme en subvenciones o impuestos"),
    "71.2.a": ("Retiró su oferta o no presentó los papeles", "por retirar su oferta o no presentar los papeles cuando iba a ganar"),
    "71.2.b": ("Ganó y no firmó", "por no firmar un contrato que había ganado"),
    "71.2.c": ("Incumplió una cláusula esencial", "por incumplir una cláusula esencial de un contrato"),
    "71.2.d": ("Le rescindieron un contrato por su culpa", "porque le rescindieron un contrato por su culpa"),
    "": ("La lista no lo dice", "sin que la lista diga por qué"),
}
RIGGED = ("Multa por pactar un concurso público", "por la multa que le puso la autoridad catalana de la competencia por pactar un concurso")
STYLE = (
    ".vt{list-style:none;margin:6px 0 0;padding:0;font-size:.86rem;line-height:1.25}"
    ".vt li{display:grid;grid-template-columns:minmax(0,19rem) minmax(0,1fr) 4.6rem 4.8rem;gap:0 16px;align-items:center;min-height:42px;padding:4px 0;border-bottom:1px solid var(--grid)}"
    ".vt a{color:var(--ink);text-decoration-color:#b4bcb8}.vt small{display:block;color:var(--ink2);font-size:.76rem;line-height:1.3}"
    ".vt .nu{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".vt svg{display:block;width:100%;height:24px}.vt path{fill:none;vector-effect:non-scaling-stroke}.vt .y{stroke:var(--line);stroke-width:1}.vt .o,.vt .n,.vt .d{stroke-width:2}.vt .s{stroke:var(--ink);stroke-width:2}.vt rect{fill:#e6eef8}"
    f".vt .o{{stroke:{BEFORE}}}.vt .n{{stroke:{AFTER}}}.vt .d{{stroke:{DOUBT}}}"
    ".vt .he{min-height:0;border-bottom:1px solid #b9c0bd;color:var(--ink2);font-size:.8rem;font-weight:600;align-items:end}.vt .he .yr{position:relative;height:16px;font-weight:400}.vt .he .yr span{position:absolute}.vt .he .nu{white-space:normal;line-height:1.15}"
    ".vt .gr{display:block;min-height:0;padding:16px 0 5px;font-weight:600;border-bottom:1px solid #b9c0bd}"
    ".wb li{grid-template-columns:minmax(0,17rem) minmax(0,1fr) 4.6rem 4.8rem}.wb .tk{position:relative;height:24px;background:linear-gradient(var(--line),var(--line)) 0 0/1px 100% no-repeat}.wb .tk i{position:absolute;top:6px;height:12px;border-radius:3px;min-width:4px}.wb .tk s{position:absolute;top:0;width:1px;height:24px;background:var(--line)}.wb .tk u{position:absolute;top:0;width:2px;height:24px;background:var(--ink)}"
    ".vb+.vb{margin-top:7px}.vb small{display:block;color:var(--ink2)}.radar .ban td:first-child{min-width:170px}.radar .ban td:nth-child(2){min-width:250px}td small{display:block}td small a{color:inherit}"
    ".when{list-style:none!important;padding:0!important}.when li{display:grid;grid-template-columns:7rem 1fr;gap:12px;border-top:1px solid var(--grid);padding:8px 0;margin:0!important}.when b{font-variant-numeric:tabular-nums;white-space:nowrap}"
    "@media(max-width:860px){.vt li,.wb li{grid-template-columns:minmax(0,12rem) minmax(0,1fr) 3.4rem 3.6rem;gap:0 10px}}"
    "@media(max-width:560px){.vt li,.wb li{grid-template-columns:minmax(0,1fr) 3.6rem 3.6rem;grid-template-areas:'c c c' 'y k m';gap:3px 10px;padding:8px 0}.vt .nm{grid-area:c}.vt .tr{grid-area:y}.vt .k{grid-area:k}.vt .m{grid-area:m}.vt .he .nm{display:none}.when li{grid-template-columns:6.2rem 1fr}}"
)


# --- words shared with the pages about cartels ------------------------------------------------------------------------

def where(v: dict) -> str:
    """With whom a company cannot contract, after «no puede contratar»."""
    d = v["donde"]
    fixed = {"Todo el sector público": "con ninguna administración", "Todo el sector público, solo en el sector de los aviones": "con ninguna administración en el sector de los aviones",
             "Todo el sector público, solo para construir (salvo derribos)": "con ninguna administración para construir (salvo derribos)", "La contratación centralizada del Estado": "dentro de la contratación centralizada del Estado",
             "Servicio Meteorológico de Cataluña, solo radares y estaciones": "con el Servicio Meteorológico de Cataluña (radares y estaciones)", "Área Metropolitana de Barcelona, solo transporte de viajeros": "con el Área Metropolitana de Barcelona (transporte de viajeros)",
             "Toda la Administración de Aragón": "con la Administración de Aragón", "Toda la Junta de Andalucía": "con la Junta de Andalucía", "Todos los ayuntamientos y entes locales de Cataluña": "con ningún ayuntamiento ni ente local de Cataluña",
             "Radio y Televisión de Andalucía": "con Radio y Televisión de Andalucía"}
    return fixed.get(d) or f"con {'la' if d.split()[0] in ('Diputación', 'Agencia', 'Mancomunidad', 'Conselleria') else 'el'} {d}"


def why(v: dict, rigged: set[tuple[str, str]], inline: bool = False) -> str:
    """Reason of a ban. rigged: (tax number, day) of the bans set by a decision of the Catalan competition authority."""
    return (RIGGED if (v["nif"], v["resolucion"]) in rigged else CAUSE[v["causa"]])[inline]


def rigged(d: dict) -> set[tuple[str, str]]:
    return {(nif, c["fecha"]) for c in d["decisiones"] for _, nif, since, _ in c["empresas"] if since}


# --- data -------------------------------------------------------------------------------------------------------------

def day(iso: str) -> str:
    """2026-06-29 -> 29 jun 2026."""
    y, m, d = iso.split("-")
    return f"{int(d)} {MON[int(m) - 1]} {y}"


def few(n: int, man: bool = False) -> str:
    return ("un" if n == 1 and man else SMALL.get(n)) or num(n)


def meur(v: float) -> str:
    return num(v / 1e6, 2 if 0 < v < 1e5 else 1)


def safe(url: str) -> str:
    """An address inside [text](address): its own brackets would cut it."""
    return url.replace("(", "%28").replace(")", "%29")


def many(n: int, one: str, more: str) -> str:
    return f"{num(n)} {one if n == 1 else more}"


class Data:
    def __init__(self, ctx, today: str | None = None):
        self.d = d = ctx.data("vetos.json")
        names = ctx.data("contratos/nombres.json")
        self.sn, self.bn = names["s"], names["b"]
        self.read, self.last = d["leido"], d["hasta"]
        now = max(self.read, today or dt.date.today().isoformat())
        self.bans = [v for v in d["vetos"] if not v["hasta"] or v["hasta"] >= now]
        self.rigged = rigged(d)
        self.by: dict[str, list[dict]] = {}
        for v in self.bans:
            self.by.setdefault(v["nif"] or v["empresa"], []).append(v)
        for rows in self.by.values():
            rows.sort(key=lambda v: v["desde"])
        self.firms = {k: f for k, f in d["empresas"].items() if k in self.by}
        self.won = sorted((k for k, f in self.firms.items() if f["despues"]["n"]), key=lambda k: -self.firms[k]["despues"]["eur"])
        self.n = sum(self.firms[k]["despues"]["n"] for k in self.won)
        self.eur = sum(self.firms[k]["despues"]["eur"] for k in self.won)
        self.people = sum(x["personas"] for x in d["listas"].values())
        self.reach = Counter(v["alcance"] for v in self.bans)
        self.national = [v for v in self.bans if v["alcance"] in ("todo", "actividad")]
        self.doubt = [k for k, f in self.firms.items() if f["dudoso"]["n"]]
        # Bans for all the public sector that had begun when the contracts data end, of firms that had won something since 2024.
        self.shut = sorted((k for k, f in self.firms.items() if f["ventana"]["n"] and self.whole(k) and self.by[k][0]["desde"] <= self.last), key=lambda k: -self.firms[k]["ventana"]["eur"])
        self.quiet = [k for k, f in self.firms.items() if f["ventana"]["n"] and not f["despues"]["n"] and not self.whole(k) and f["desde"] <= self.last]
        self.none = [k for k, f in self.firms.items() if not f["ventana"]["n"]]
        self.bank = d["banco"]
        self.bankers = [b for b in self.bank if b["despues"]["n"]]

    def whole(self, k: str) -> bool:
        return any(v["alcance"] in ("todo", "actividad") for v in self.by[k])

    def firm(self, name: str, nif: str, note: str = "") -> str:
        """HTML of a company, with a link when it has a page among the contracts."""
        key = (self.sn.get(nif) or (None, None))[1] if nif else None
        return (link(f"/contratos-publicos/empresa/{key}/", name) if key else esc(name)) + (f"<small>{note}</small>" if note else "")

    def tag(self, name: str, nif: str) -> str:
        """The same company inside a text with inline markup."""
        key = (self.sn.get(nif) or (None, None))[1]
        return f"[{name}](/contratos-publicos/empresa/{key}/)" if key else name


def crumbs(hub: bool = False) -> list[tuple[str, str]]:
    return [("Contratos públicos", "/contratos-publicos/")] + ([] if hub else [("Empresas vetadas", f"/{BASE}")])


def done(p: Page) -> Page:
    p.ld = [kit.article_ld(p), *p.ld]
    return p


# --- the figure that puts everything together --------------------------------------------------------------------------

def strip(f: dict, since: int, total: int, doubt: bool) -> str:
    """One company from January 2024 to the last day with contracts: a tick for each day with an award, and the ban behind them."""
    ticks = lambda days: "".join(f"M{x} 4V20" for x in days)  # noqa: E731
    old, new = [x for x in f["dias"] if x < since], [x for x in f["dias"] if x >= since]
    at = max(0, since)
    return (f'<svg viewBox="0 0 {total} 24" preserveAspectRatio="none" aria-hidden="true">' + (f'<rect x="{at}" y="0" width="{total - at}" height="24"/>' if since < total else "")
            + '<path class="y" d="M0 0V24M366 0V24M731 0V24"/>' + (f'<path class="o" d="{ticks(old)}"/>' if old else "") + (f'<path class="{"d" if doubt else "n"}" d="{ticks(new)}"/>' if new else "")
            + (f'<path class="s" d="M{since} 0V24"/>' if 0 <= since < total else "") + "</svg>")


def overview(d: Data) -> str:
    start = dt.date(2024, 1, 1)
    total = (dt.date.fromisoformat(d.last) - start).days
    left = lambda y: 100 * (dt.date(y, 1, 1) - start).days / total  # noqa: E731

    def row(k: str) -> str:
        f, bans = d.firms[k], d.by[k]
        since = (dt.date.fromisoformat(f["desde"]) - start).days
        after = f["dudoso"] if k in d.doubt else f["despues"]
        more = f" y {few(len(bans) - 1)} prohibiciones más" if len(bans) > 2 else " y otra prohibición" if len(bans) == 2 else ""
        old = f["ventana"]["n"] - after["n"]
        tip = f"{f['empresa']}: {many(old, 'contrato', 'contratos')} antes de la prohibición y {num(after['n'])} después, desde el {day(f['desde'])}"
        ends = max((v["hasta"] or "9999" for v in bans))
        return (f'<li data-tip="{esc(tip)}"><span class="nm" data-ends="{ends}">{d.firm(f["empresa"], k)}<small>{esc(bans[0]["donde"])}{more}, desde el {day(f["desde"])}</small></span>'
                f'<span class="tr">{strip(f, since, total, k in d.doubt)}</span><span class="nu k">{num(after["n"])}</span><span class="nu m">{"<b>" + meur(after["eur"]) + "</b>" if after["n"] else "–"}</span></li>')
    head = ('<li class="he"><span class="nm">Empresa y primera prohibición</span><span class="yr tr">' + "".join(f'<span style="left:{left(y):.2f}%">{y}</span>' for y in (2024, 2025, 2026))
            + '</span><span class="nu k">Contratos después</span><span class="nu m">Millones €</span></li>')
    out = head + f'<li class="gr">{num(len(d.won))} con contratos nuevos en otros sitios</li>' + "".join(row(k) for k in d.won)
    if d.shut:
        out += '<li class="gr">Vetadas en todo el sector público</li>' + "".join(row(k) for k in d.shut)
    keys = (f'<ul class="legend"><li><i style="background:{BEFORE}"></i>Día con un contrato, antes de la prohibición</li><li><i style="background:{AFTER}"></i>Día con un contrato, después</li>'
            + (f'<li><i style="background:{DOUBT}"></i>No se puede saber si le estaba prohibido</li>' if d.doubt else "") + '<li><i style="background:#e6eef8"></i>Con la prohibición en vigor</li></ul>')
    cells = []
    for k in d.won + d.shut:
        f, after = d.firms[k], d.firms[k]["dudoso" if k in d.doubt else "despues"]
        cells.append([d.firm(f["empresa"], k), join([v["donde"] for v in d.by[k]]), (day(f["desde"]), f["desde"]), num(f["ventana"]["n"] - after["n"]), num(after["n"]), (eur(after["eur"]), round(after["eur"])), num(after["organismos"])])
    t = table(["Empresa", ("Dónde no puede contratar", "w"), "Desde", ("Contratos antes", "n"), ("Contratos después", "n"), ("Importe después", "n"), ("Organismos después", "n")], cells, raw=(0,))
    notes = (f"Cada raya es un día con al menos un contrato ganado en concurso, entre enero de 2024 y el {fecha(d.last)}. No salen los contratos menores ni los ganados en unión temporal con otras empresas. "
             f"{few(sum(d.by[k][0]['alcance'] == 'actividad' for k in d.shut)).capitalize()} de las vetadas en todo el sector público lo están solo para el sector de los aviones. "
             + (f"{join([d.firms[k]['empresa'] for k in d.doubt])} ganó después {many(d.firms[d.doubt[0]]['dudoso']['n'], 'contrato', 'contratos')} del Ejército para mantener helicópteros: la lista no aclara si eso entra en «sector avions»." if d.doubt else ""))
    return figure("antes-despues", f"{num(len(d.won))} empresas ganaron contratos después del veto, siempre fuera de donde vale", keys + f'<div class="chart"><ul class="vt">{out}</ul></div>', table_html=t,
                  dek=f"Contratos de cada empresa antes y después de su primera prohibición en vigor. Abajo, las {few(len(d.shut))} vetadas en todo el sector público.", notes=notes, source=src(d))


def src(d: Data) -> str:
    return (f"listas de prohibiciones de {join([f'[{k}]({x['url']})' for k, x in d.d['listas'].items()])}, leídas el {fecha(d.read)}; adjudicaciones, [Plataforma de Contratación del Sector Público]({PLACSP}).")


# --- sections of the main page ----------------------------------------------------------------------------------------

def finder(d: Data) -> str:
    """Every company once, with its bans inside one cell: a company with six is still one row."""
    rows = []
    for bans in sorted(d.by.values(), key=lambda b: b[0]["empresa"].lower()):
        v = bans[0]
        f = d.firms.get(v["nif"])
        cell = "".join(f'<div class="vb" data-ends="{b["hasta"]}">{esc(b["donde"])}<small>{esc(why(b, d.rigged))}{f" · {day(b['desde'])} – {day(b['hasta']) if b['hasta'] else 'sin fecha publicada'}" if len(bans) > 1 else ""}</small></div>' for b in bans)
        other = f'En los contratos: {esc(v["en_contratos"])}' if v.get("en_contratos") else ""
        after = f["despues"] if f else None
        ends = max(b["hasta"] or "9999-12-31" for b in bans)
        rows.append([d.firm(v["empresa"], v["nif"], other), cell, (day(bans[0]["desde"]), bans[0]["desde"]), (day(ends) if ends[0] == "2" else "sin fecha", ends),
                     (meur(after["eur"]) if after and after["n"] else "0" if f else "sin NIF", round(after["eur"]) if f else -1)])
    return '<div class="ban">' + table(["Empresa", ("Dónde no puede contratar y por qué", "w"), ("Desde", "nw"), ("Hasta", "nw"), ("Ganado después en otros sitios, millones €", "n")], rows, raw=(0, 1), filter_label="Busca una empresa, un ayuntamiento o un motivo",
                 caption=f"{num(len(d.bans))} prohibiciones en vigor, según las listas leídas el {fecha(d.read)}",
                 limit_note="Una prohibición sale de esta tabla el día que termina. «Sin NIF»: la lista da solo el nombre y no hemos podido saber con seguridad qué empresa es en los contratos.") + "</div>"


def big_table(d: Data) -> str:
    top = [k for k in sorted(d.firms, key=lambda k: -d.firms[k]["ventana"]["eur"]) if d.firms[k]["ventana"]["eur"] >= 10e6]
    rows = [[d.firm(d.firms[k]["empresa"], k, f'En los contratos: {esc(d.by[k][0]["en_contratos"])}' if d.by[k][0].get("en_contratos") else ""), (meur(d.firms[k]["ventana"]["eur"]), round(d.firms[k]["ventana"]["eur"])),
             join(list(dict.fromkeys(v["donde"] for v in d.by[k]))), (day(d.by[k][0]["desde"]), d.by[k][0]["desde"]), why(d.by[k][0], d.rigged)] for k in top]
    late = [v for v in d.bans if v["desde"] > d.last]
    labs = "B86730421"
    signed = d.firms[labs]["mayor"] if labs in top and d.by[labs][0]["alcance"] == "todo" else None
    return section(f"{few(len(top)).capitalize()} han ganado más de 10 millones desde 2024",
                   prose("Una prohibición no es cosa de empresas pequeñas. Esta tabla cuenta todo lo que ganó cada una desde enero de 2024, casi todo antes de que empezara a contar."),
                   '<div class="ban">' + table(["Empresa", ("Ganado desde 2024, millones €", "n"), ("Dónde no puede contratar", "w"), ("Desde", "nw"), ("Motivo", "w")], rows, raw=(0,)) + "</div>",
                   prose("Media Sapiens y WPP Media compran espacios publicitarios para campañas del Estado. Lo que tienen vetado es la contratación centralizada, por donde se encargan." if {"B86016060", "A81922791"} <= set(top) else "",
                         f"El veto no rompe los contratos ya firmados. La ley solo lo mira dos veces: el día que acaba el plazo para presentar ofertas y el día de la firma ([artículo 140.4]({LCSP}#a1-52))." + (f" Health Diagnostic ganó en {fecha(signed[0][:7])} [los análisis de varios hospitales de Madrid]({safe(signed[3])}), por {big_eur(signed[2])}, y tiene vetado todo el sector público desde el {fecha(d.by[labs][0]['desde'])}." if signed else ""),
                         f"{num(len(late))} de las {num(len(d.bans))} prohibiciones empiezan después del {fecha(d.last)}, el último día con contratos en nuestros datos: de esas todavía no se puede ver ningún efecto."), id="mayores")


def examples(d: Data) -> str:
    a, b, c = (d.won + d.won)[:3]
    out = []
    for k in (a, b, c):
        f, bans = d.firms[k], d.by[k]
        first = bans[0]
        places = list(dict.fromkeys(v["donde"].removesuffix(" y su sector público").replace("Ayuntamiento de ", "") for v in bans))
        text = (f"**{d.tag(f['empresa'], k)}** no puede contratar {where(first)} {why(first, d.rigged, True)}. " if len(bans) == 1 else
                f"**{d.tag(f['empresa'], k)}** acumula {few(len(bans))} prohibiciones desde el {fecha(first['desde'])}: {join(places)}. ")
        out.append(text + f"Desde {'el ' + fecha(first['desde']) if len(bans) == 1 else 'la primera'} ha ganado {many(f['despues']['n'], 'contrato', 'contratos')} de {num(f['despues']['organismos'])} organismos distintos: {big_eur(f['despues']['eur'])}.")
    return section("Las tres que más ganaron después", bullets(out),
                   prose(f"Las tres cumplen la ley. En casos así, el [artículo 73]({LCSP}#a7-5) limita el veto al organismo que lo pone, que puede ampliarlo a todo su sector público: el ayuntamiento entero, la diputación entera. Llevarlo a todo el país es excepcional y lo decide el Ministerio de Hacienda."), id="ejemplos")


def reasons(d: Data) -> str:
    count = Counter(why(v, d.rigged) for v in d.bans)
    r = d.d["informe"]
    j = r["junta"]
    fig = figure("motivos", f"El {pct(100 * count.most_common(1)[0][1] / len(d.bans), 0)} de las prohibiciones viene de una sanción firme que las listas no identifican",
                 bars([(k, v) for k, v in count.most_common()]), dek="Prohibiciones en vigor según el motivo que da cada lista.", source=src(d))
    return section("Por qué las vetan", fig,
                   prose(f"Las listas citan el artículo de la ley, no el caso. Para saber algo más hay que ir al [informe anual del supervisor de la contratación]({r['url']}): de los {num(j['total'])} expedientes que tramitó la junta estatal en 2025, {num(j['laboral'])} venían de infracciones laborales. "
                         f"La más repetida es no pagar los salarios o pagarlos tarde ({num(j['salarios'])}); después, la cesión ilegal de trabajadores ({num(j['cesion'])}), poner trabas a la Inspección de Trabajo ({num(j['inspeccion'])}) y saltarse las normas de seguridad ({num(j['seguridad'])}). "
                         f"Los otros {few(j['carteles'], True)} eran de [cárteles]({CARTELS})."), id="motivos-de-veto")


def timeline(items: list[tuple[str, str, str]]) -> str:
    return '<ul class="when">' + "".join(f"<li><b>{day(a)}</b><span>{md(t)}{' ' + link(u, 'Documento') if u else ''}</span></li>" for a, t, u in sorted(items)) + "</ul>"


def rigging(d: Data) -> str:
    """The seven decisions of the Catalan authority: six years between the fine and the ban."""
    dec, w, story = d.d["decisiones"], d.d["radares"], d.d["historia"]
    waits = sorted((dt.date.fromisoformat(s) - dt.date.fromisoformat(c["fecha"])).days / 365.25 for c in dec for _, _, s, _ in c["empresas"] if s)
    rows = []
    for c in sorted(dec, key=lambda c: c["fecha"]):
        now = [f"{esc(n)}: del {day(a)} al {day(b)}" for n, _, a, b in c["empresas"] if a]
        rows.append([link(c["url"], c["caso"]), (day(c["fecha"]), c["fecha"]), join([n for n, *_ in c["empresas"]]), num(c["meses"]), "<br>".join(now) or "No está en la lista de hoy"])
    radar = [*story["radares"], [w["primera"], f"Adasa gana el primero de {few(w['n'], True)} contratos de ese mismo servicio desde 2024: {eur(w['eur'])} en total. En {few(w['una_oferta'], True)} fue la única candidata. El último es del {fecha(w['ultima'])}.", ""],
             [next(a for c in dec for n, nif, a, _ in c["empresas"] if nif == "A58596206"), "**La prohibición empieza a contar.**", d.d["listas"]["Cataluña"]["url"]]]
    for iso, firm, money, offers, url in w["despues"]:
        radar.append([iso, f"El mantenimiento de las estaciones se adjudica a otra empresa, {firm}, por {eur(money)}." + (" También es la única candidata." if offers == 1 else ""), url])
    began = [(a, n) for c in dec if c["id"] == "100/2018" for n, _, a, _ in c["empresas"] if a]
    buses = [*story["autobus"], *[[a, f"**La prohibición de {n} empieza a contar.**", d.d["listas"]["Cataluña"]["url"]] for a, n in began]]
    return section("Seis años entre la multa y el veto",
                   prose(f"Cuando la autoridad catalana de la competencia multa por pactar un concurso, puede fijar ella misma la prohibición. Lo ha hecho en {few(len(dec))} decisiones desde 2019; la [CNMC]({CARTELS}), que es la estatal, [en una]({CARTELS}prohibicion-de-contratar/). "
                         f"Pero no cuenta mientras un tribunal la tiene en suspenso, y los pleitos son largos. En las cuatro que hoy están en la lista pasaron entre {num1(waits[0])} y {num1(waits[-1])} años."),
                   '<div class="ban">' + table(["Concurso", ("Decisión", "nw"), "Empresas vetadas", ("Meses", "n"), "En vigor hoy"], rows, raw=(0, 4)) + "</div>",
                   "<h3>Los radares del Servicio Meteorológico</h3>", timeline(radar),
                   "<h3>Los autobuses de Barcelona</h3>", timeline(buses),
                   prose("Ganar esos contratos era legal: la prohibición todavía no contaba."), id="competencia")


def register(d: Data) -> str:
    """What the State keeps to itself, and what its own supervisor says about it."""
    r = d.d["informe"]
    years = sorted(r["inscritas"], key=int)
    top = r["inscritas"][years[-1]]
    fig = figure("inscritas", f"En {years[-1]} el Estado registró {num(top)} prohibiciones; ese año ganaron contratos {num(d.d['proveedores_2025'])} proveedores",
                 columns([(str(y), r["inscritas"][y]) for y in years]), dek="Prohibiciones de contratar inscritas cada año en el registro estatal, de empresas y de personas.",
                 source=f"[Oficina Independiente de Regulación y Supervisión de la Contratación, informe de 2026, módulo VII]({r['url']}); proveedores, [Plataforma de Contratación del Sector Público]({PLACSP}).")
    m = r["medidas"]
    ok = {y: 100 * a / b for y, (a, b) in m.items()}
    ys = sorted(ok, key=int)
    fig2 = figure("medidas", f"La junta estatal dio por buenas las medidas de la empresa en el {pct(ok[ys[0]], 0)} de los casos en {ys[0]} y en el {pct(ok[ys[-1]], 0)} en {ys[-1]}",
                  columns([(str(y), ok[y]) for y in ys], lambda v: pct(v, 0)), dek="Medidas correctoras aceptadas, en porcentaje de las presentadas. Si se aceptan, el caso se cierra sin prohibición.", source=f"[Informe de 2026, módulo VII, tabla 74]({r['url']}).")
    st = d.d["estado"]
    known = []
    for x in st:
        days = (dt.date.fromisoformat(x["suspendida"]) - dt.date.fromisoformat(x["desde"])).days
        known.append(f"**{d.tag(x['empresa'], x['nif'])}**: del {fecha(x['desde'])} al {fecha(x['hasta'])}, por una infracción muy grave en materia laboral o social. La Audiencia Nacional la suspendió a los {num(days)} días. Mientras valía se quedó fuera de un concurso: {x['contrato']} ([resolución {x['resolucion']}]({safe(x['url'])})).")
    known.append(f"**Viajes El Corte Inglés**: seis meses desde el 15 de diciembre de 2025, que fijó la CNMC en un caso de cártel. El registro la dio por suspendida el 14 de enero de 2026, con efecto desde el primer día. [El caso completo]({CARTELS}prohibicion-de-contratar/).")
    both = sum(x["ventana"]["eur"] for x in st)
    signed = Counter(v["resolucion"] for v in d.national).most_common(2)
    ruling = st[-1]
    return section("El Estado tiene una lista y no la enseña",
                   prose("El registro oficial de licitadores guarda las prohibiciones de todo el país. No se puede consultar entero: hay que preguntar empresa por empresa y con certificado electrónico. La oficina que supervisa la contratación pública pide otra cosa:"),
                   f'<blockquote class="quote"><p>«{esc(r["citas"]["lista"])}»</p><p>{link(r["url"], "Oficina de Supervisión de la Contratación, informe de 2026")}</p></blockquote>',
                   prose(f"**Cataluña enseña una parte.** Su lista incluye {num(len(d.national))} prohibiciones que valen en todo el país, de empresas de cualquier comunidad. Un veto así solo lo pueden poner Hacienda, un juez o la autoridad que multa. De ellas, {num(sum(n for _, n in signed))} se decidieron en dos días de 2026: el {fecha(min(a for a, _ in signed)).removesuffix(' de 2026')} y el {fecha(max(a for a, _ in signed)).removesuffix(' de 2026')}. La lista no dice quién las firmó."),
                   fig, prose("El supervisor ve pocas para tantos contratos y da una razón: muchos organismos apartan a una empresa de un concurso concreto y no abren el expediente que la dejaría fuera de los demás."), fig2,
                   "<h3>Tres vetos de todo el país que duraron semanas</h3>",
                   prose("Se conocen porque un tribunal copió los datos del registro al resolver un recurso:"), bullets(known),
                   prose(f"Eulen Seguridad y Prosegur han ganado {big_eur(both)} en contratos públicos desde enero de 2024. No hemos encontrado cómo acabó cada pleito. Solo salen aquí empresas que reclamaron ante ese tribunal: no sabemos qué pasa con las demás.",
                         f"Hay algo que no cuadra. El supervisor escribe que nadie recurrió ninguno de los {num(r['junta']['total'])} expedientes de 2025. La [resolución {ruling['resolucion']}]({safe(ruling['url'])}) recoge un recurso contra una prohibición firmada el 8 de septiembre de 2025, admitido a trámite nueve días después."),
                   "<h3>Qué comunidades publican la suya</h3>",
                   table(["Comunidad", ("Prohibiciones de empresas", "n"), ("De personas", "n"), "Dónde"], [[k, num(x["vetos"]), num(x["personas"]), link(x["url"], "Ver la lista")] for k, x in d.d["listas"].items()], raw=(3,)),
                   prose("Asturias, Cantabria, La Rioja, Murcia, Castilla-La Mancha, Extremadura, Madrid y Castilla y León remiten al registro estatal. Galicia enseña la suya solo a su personal. En Canarias, Navarra, Ceuta y Melilla el supervisor no encontró nada, y el enlace de Baleares no funcionaba."), id="registro")


def limits(d: Data) -> list[str]:
    blank = len({v["empresa"] for v in d.bans if not v["nif"]})
    return [f"**Las que no publica nadie.** Doce comunidades no enseñan las suyas y no sabemos si Cataluña incluye todas las del Estado. Una empresa que no sale aquí puede estar vetada: para saberlo hay que pedir su [certificado en el registro oficial]({ROLECE}).",
            f"**{num(d.people)} personas.** Las listas también incluyen a particulares, muchos con una condena penal. Solo los contamos.",
            f"**Qué ganaron {num(blank)} empresas.** Cataluña y Andalucía publican el nombre sin el NIF. Si no hay una sola empresa con ese nombre, no la buscamos en los contratos.",
            f"**Lo que pasó después del {fecha(d.last)}.** Ahí acaban los datos de contratos. Y un contrato adjudicado después de un veto puede venir de una oferta presentada antes.",
            "**Las uniones temporales.** Tienen NIF propio y no se suman a sus socias.",
            "**La fecha exacta en dos listas.** La de Andalucía es del 12 de noviembre de 2026 y la valenciana, del 7 de octubre: pueden faltar cambios posteriores. Aragón da el día de la decisión, no el de la entrada en vigor. Barakaldo no publica cuándo empezó a contar la suya, de tres años."]


def hub(d: Data) -> Page:
    j = d.d
    local, region = d.reach["uno"], d.reach["comunidad"]
    firms = len(d.by)
    lengths = sorted((dt.date.fromisoformat(v["hasta"]) - dt.date.fromisoformat(v["desde"])).days / 30.44 for v in d.bans if v["hasta"])
    median = lengths[len(lengths) // 2]
    money = sum(b["despues"]["eur"] for b in d.bankers)
    r = j["informe"]
    ok = r["medidas"]["2025"]
    q, fld = kit.faq([
        ("¿Qué es la prohibición de contratar?", f"Un veto temporal: la empresa no puede presentarse a contratos públicos. Se pone, entre otros motivos, por una condena, por una sanción grave, por mentir en los papeles o por incumplir un contrato ([artículo 71 de la Ley de Contratos]({LCSP}#a7-3))."),
        ("¿Dónde se consulta si una empresa la tiene?", f"En esta página están las de cinco comunidades. Las del Estado solo se ven pidiendo el certificado de esa empresa en el [registro oficial de licitadores]({ROLECE}), con certificado electrónico."),
        ("¿Cuánto dura?", f"Hasta tres años, o cinco si hay una condena penal ([artículo 72]({LCSP}#a7-4)). La mitad de las que están en vigor duran {num(round(median))} meses o menos."),
        ("¿Una empresa vetada puede ganar contratos en otro sitio?", f"Sí, si el veto no vale allí. {num(local)} de los {num(len(d.bans))} que están en vigor solo valen para el organismo que los puso. Llevarlos a todo el país es una excepción que decide Hacienda."),
        ("¿Puede seguir con otro nombre?", f"No debería. La prohibición alcanza a las empresas que sean continuación de otra vetada. En 2025 la [junta estatal de contratación]({j['junta_54']}) estudió el caso de una persona vetada tres años en La Rioja que se presentó con una sociedad que llevaba su nombre: dijo que había indicios para aplicarle el veto también a ella."),
        ("¿Puede librarse?", f"Sí. Si paga y demuestra que ha tomado medidas para que no se repita, el caso se cierra sin prohibición. En 2025 la junta estatal aceptó {num(ok[0])} de las {num(ok[1])} propuestas que recibió."),
    ])
    fits = section("Qué encaja con estos datos y qué no", bullets([
        f"**«Las vetadas siguen contratando como si nada».** A medias. {num(len(d.won))} ganaron {big_eur(d.eur)} después, siempre donde su prohibición no vale. Otras {few(len(d.quiet))} que ganaban concursos no han vuelto a ganar ninguno, aunque {few(sum(d.firms[k]['desde'] > '2026-06-01' for k in d.quiet))} llevan menos de seis meses vetadas. Y {num(len(d.none))} no ganan nada desde 2024.",
        f"**«Se saltan la prohibición».** No lo vemos: no hay ni un contrato adjudicado por el organismo que puso el veto mientras valía. Hay {few(sum(d.firms[k]['dudoso']['n'] for k in d.doubt), True)} en duda: los que ganó {join([d.firms[k]['empresa'] for k in d.doubt])} para mantener helicópteros del Ejército." if d.doubt else "**«Se saltan la prohibición».** No lo vemos: no hay ni un contrato adjudicado por el organismo que puso el veto mientras valía.",
        "**«Una empresa vetada no vuelve a cobrar del Estado».** Falso. Un ayuntamiento puede echar a una empresa por incumplir y el de al lado contratarla al mes siguiente. El veto del primero no obliga al segundo."]), id="que-encaja")
    bank = section("Nueve empresas vetadas por el Banco Mundial",
                   prose(f"El Banco Mundial publica la lista de empresas a las que no deja trabajar en sus proyectos por fraude, corrupción u otras prácticas. {few(len(d.bank)).capitalize()} tienen su sede en España, {few(sum('corrupción' in b['motivos'] for b in d.bank))} de ellas por corrupción, y {few(len(d.bankers))} han ganado aquí {big_eur(money)} en contratos públicos desde 2024. En España ese veto no cuenta.",
                         f"[Qué empresas son, por qué las vetó y quién las contrata](/{BANK})"), id="banco-mundial") if d.bankers else ""
    body = (stats([("Prohibiciones en vigor", num(len(d.bans)), f"de {num(firms)} empresas y entidades. Otras {num(d.people)} son de personas y aquí solo se cuentan"),
                   ("Valen para un solo organismo", num(local), f"el {pct(100 * local / len(d.bans), 0)}. Otras {num(len(d.national))} valen en todo el sector público y {num(region)}, en una comunidad"),
                   ("Ganado después en otros sitios", big_eur(d.eur), f"{num(d.n)} contratos de {num(len(d.won))} empresas, donde su prohibición no vale"),
                   ("Ganado donde lo tenían prohibido", "0", f"ningún contrato que sepamos; hay {few(sum(d.firms[k]['dudoso']['n'] for k in d.doubt), True)} en duda" if d.doubt else "ningún contrato")])
            + overview(d) + fits + section("Busca una empresa", finder(d), id="empresas") + examples(d) + big_table(d) + reasons(d) + rigging(d) + register(d) + bank
            + section("Qué no se puede saber", bullets(limits(d)), id="limites") + q
            + section("Descargas y fuentes", bullets([f"[Prohibiciones en vigor]({CSV}vetadas.csv): empresa, NIF, organismo, motivo, fechas y lo que ganó después.", f"[Contratos posteriores a cada veto]({CSV}contratos-despues.csv), con el enlace a su expediente.", f"[Empresas vetadas por el Banco Mundial]({CSV}banco-mundial.csv) con sede en España."]),
                      sources([*[(f"Lista de {k}", x["url"], f"leída el {fecha(d.read)}") for k, x in j["listas"].items()],
                               ("Informe de supervisión de la contratación pública 2026, módulo VII", r["url"], "prohibiciones registradas y tramitadas por el Estado"),
                               ("Ley 9/2017 de Contratos del Sector Público", LCSP, "artículos 71 a 73"),
                               ("Autoridad Catalana de la Competencia", "https://www.acco.cat/ca/actuacions/defensa-de-la-competencia/resolucions-llista/", "decisiones y sentencias sobre concursos pactados"),
                               ("Plataforma de Contratación del Sector Público", PLACSP, "adjudicaciones y contratos menores")]), id="fuentes"))
    p = Page(path=BASE, title="Empresas con prohibición de contratar: lista y motivos", crumb="Empresas vetadas",
             h1=f"{num(firms)} empresas y entidades con prohibición de contratar: {num(len(d.won))} ganaron después contratos en otra administración",
             description=f"Las {num(len(d.bans))} prohibiciones de contratar en vigor que publican cinco comunidades, juntas: empresa, organismo, motivo, fechas y lo que ganó después en otros sitios.",
             eyebrow="Contratos públicos", dek=f"El Estado no publica su lista de empresas vetadas. Hemos juntado las de las cinco comunidades que sí lo hacen. Casi la mitad de las prohibiciones vale para un solo organismo: contratar con los demás es legal.",
             links=[("Busca una empresa", "#empresas"), ("Vetadas por el Banco Mundial", f"/{BANK}"), ("Descargar los datos", "#fuentes")], body=body, kind="article", published=PUBLISHED, modified=d.read, crumbs=crumbs(True), style=STYLE, card=(num(len(d.bans)), "prohibiciones de contratar en vigor: quién las tiene, por qué y hasta cuándo"))
    p.ld = [dataset_ld(BASE, "Empresas con prohibición de contratar en España", f"{num(len(d.bans))} prohibiciones de contratar con el sector público en vigor, publicadas por cinco comunidades autónomas, con organismo, motivo, fechas y contratos ganados después.",
                       [(f"{CSV}vetadas.csv", "text/csv"), (f"{CSV}contratos-despues.csv", "text/csv")], [(f"Lista de {k}", x["url"]) for k, x in j["listas"].items()], temporal=f"2024-01-01/{d.last}", modified=d.read,
                       keywords=["prohibición de contratar", "empresas vetadas", "contratos públicos", "ROLECE", "licitadores"]), fld]
    return done(p)


# --- the World Bank's list --------------------------------------------------------------------------------------------

DECIDES = {"Banco Mundial": SERIES[0], "Banco Interamericano de Desarrollo": SERIES[2], "BERD": SERIES[1]}


def bank_figure(d: Data) -> str:
    lo, hi = 2015, 2033
    x = lambda iso: 100 * (int(iso[:4]) + (int(iso[5:7]) - 0.5) / 12 - lo) / (hi - lo)  # noqa: E731
    order = sorted(d.bank, key=lambda b: (-b["despues"]["eur"], b["desde"], b["empresa"]))
    now, rows, cells = x(d.read), [], []
    grid = "".join(f'<s style="left:{100 * (y - lo) / (hi - lo):.2f}%"></s>' for y in (2020, 2025, 2030))
    for b in order:
        a, z = x(b["desde"]), x(b["hasta"]) if b["hasta"] else 100
        w, name, what = b["despues"], b["decide"], f"{join(b['motivos']).capitalize()} en {b['pais']}"
        until = day(b["hasta"]) if b["hasta"] else "sin fecha de fin"
        tip = f"{b['empresa']}: {what.lower().replace(b['pais'].lower(), b['pais'])}; {day(b['desde'])} – {until}; lo decidió el {name}"
        rows.append(f'<li data-tip="{esc(tip)}"><span class="nm">{d.firm(b["empresa"], b["nif"])}<small>{esc(what)}</small></span><span class="tr tk">{grid}<i style="left:{a:.2f}%;width:{z - a:.2f}%;background:{DECIDES[name]}"></i><u style="left:{now:.2f}%"></u></span>'
                    f'<span class="nu k">{num(w["n"])}</span><span class="nu m">{"<b>" + meur(w["eur"]) + "</b>" if w["n"] else "–"}</span></li>')
        cells.append([d.firm(b["empresa"], b["nif"]), what, name, (day(b["desde"]), b["desde"]), (until, b["hasta"] or "9999"), num(w["n"]), (eur(w["eur"]), round(w["eur"])), num(w["organismos"])])
    head = '<li class="he"><span class="nm">Empresa y veto</span><span class="yr tr">' + "".join(f'<span style="left:{100 * (y - lo) / (hi - lo):.2f}%">{y}</span>' for y in (2015, 2020, 2025, 2030)) + '</span><span class="nu k">Contratos en España</span><span class="nu m">Millones €</span></li>'
    keys = '<ul class="legend">' + "".join(f'<li><i style="background:{c}"></i>Lo decidió el {esc(n)}{", el banco europeo" if n == "BERD" else ""}</li>' for n, c in DECIDES.items()) + '<li><i style="background:var(--ink);width:2px"></i>Hoy</li></ul>'
    return figure("nueve", f"{few(len(d.bankers)).capitalize()} de las {few(len(d.bank))} han ganado contratos públicos en España con el veto en vigor", keys + f'<div class="chart"><ul class="vt wb">{head}{"".join(rows)}</ul></div>',
                  dek=f"Duración de cada veto y contratos ganados en España mientras valía, desde enero de 2024 hasta el {fecha(d.last)}.",
                  table_html=table(["Empresa", "Motivo y país", "Quién lo decidió", ("Desde", "nw"), ("Hasta", "nw"), ("Contratos", "n"), ("Importe", "n"), ("Organismos", "n")], cells, raw=(0,)),
                  notes=f"El motivo es el del veto. A TPF Getinsa Euroestudios, una segunda decisión de 2024 le añadió corrupción y colusión, sin alargarlo. Las otras {few(len(d.bank) - len(d.bankers))} no aparecen con ese nombre entre quienes ganan contratos públicos en España.",
                  source=f"[Banco Mundial, lista de empresas y personas vetadas]({DEBARRED}); motivos, países y fechas, [datos abiertos del Banco Interamericano de Desarrollo]({BID}), leídos el {fecha(d.read)}; adjudicaciones, [Plataforma de Contratación del Sector Público]({PLACSP}).")


def bank_firm(d: Data, b: dict, paras: list[str], id: str) -> str:
    w = b["despues"]
    top = table([("Fecha", "nw"), "Organismo", ("Qué compró", "w"), ("Importe", "n")], [[(day(a), a), who, link(u, what), (eur(m), round(m))] for a, who, what, m, u in b["mayores"][:5]], raw=(2,), caption="Sus mayores contratos en España con el veto en vigor")
    who = join([f"{k} ({big_eur(v)})" for k, v in b["organismos"][:4]])
    return section(f"{b['empresa'].split(',')[0]}: {big_eur(w['eur'])} de {num(w['organismos'])} organismos",
                   prose(f"Vetada del {fecha(b['desde'])} al {fecha(b['hasta'])}." + (f" {d.tag('Ver todos sus contratos en España', b['nif'])}." if (d.sn.get(b["nif"]) or (None, None))[1] else ""), *paras, f"Quién más la contrata aquí: {who}."), top, id=id)


def bank_page(d: Data) -> Page:
    j = d.d
    by = {b["nif"]: b for b in d.bank if b["nif"]}
    tpf, tr, app = by["B84840685"], by["B21107677"], by["B15044357"]
    money, n = sum(b["despues"]["eur"] for b in d.bankers), sum(b["despues"]["n"] for b in d.bankers)
    idb = sum(b["decide"] == "Banco Interamericano de Desarrollo" for b in d.bank)
    corrupt = [b for b in d.bank if "corrupción" in b["motivos"]]
    panama = sum(b["pais"] == "Panamá" for b in corrupt)
    others = sorted((b for b in d.bank if not b["despues"]["n"]), key=lambda b: b["empresa"])
    short = lambda b: re.sub(r",? S\.[AL]\.(U\.)?$", "", b["empresa"])  # noqa: E731
    years = sorted({round((dt.date.fromisoformat(b["hasta"]) - dt.date.fromisoformat(b["desde"])).days / 365.25) for b in others if b["hasta"]})
    eu = list(j["banco_paises"].items())
    total = j["banco_personas"] + len(d.bank)
    board = "https://www.worldbank.org/content/dam/documents/sanctions/sanctions-board/"
    d134, d142 = board + "2021/nov/Sanctions%20Board%20Decision%20No.%20134.pdf", board + "2024/feb/Sanctions%20Board%20Decision%20No.%20142R.pdf"
    ebrd = "https://www.ebrd.com/home/news-and-events/news/2026/ebrd-announces-settlement-with-spanish-company-applus-norcontrol.html"
    q, fld = kit.faq([
        ("¿Es legal que la Administración española las contrate?", f"Sí. El veto solo vale para los proyectos que paga cada banco. El [artículo 71 de la Ley de Contratos]({LCSP}#a7-3) enumera los motivos para excluir a una empresa y las listas de estos bancos no están entre ellos."),
        ("¿Por qué el Banco Mundial veta a empresas que castigó otro banco?", f"Porque los grandes bancos de desarrollo firmaron en [abril de 2010]({ebrd}) un acuerdo para aplicar los vetos de los demás. {few(idb).capitalize()} de estas {few(len(d.bank))} empresas vienen del Banco Interamericano de Desarrollo."),
        ("¿Se puede salir antes?", "Depende de cada decisión. A veces el veto acaba en una fecha. En otras, la empresa sale solo si demuestra que ha puesto en marcha un programa para que no se repita."),
        ("¿Están aquí todas las empresas españolas?", "Están las que el banco sitúa en España por su dirección. Una filial con sede en otro país figura en ese país."),
    ])
    law = section("Fuera, vetada; aquí, contratada",
                  prose("Los bancos de desarrollo pagan carreteras, puertos y hospitales en medio mundo. Investigan a las empresas que cobran de ese dinero y, si una miente en su oferta, paga sobornos o estorba una auditoría, la dejan fuera de sus proyectos durante años. La lista es pública, con nombre y fechas.",
                        f"El Estado español no hace lo mismo: [no publica a quién veta](/{BASE}#registro). Y la ley no obliga a mirar esta otra lista. Que un organismo contrate a una de estas empresas no es una irregularidad; puede que ni lo sepa."), id="es-legal")
    body = (stats([("Empresas con sede en España", num(len(d.bank)), f"y {few(j['banco_personas'])} personas, que solo contamos"),
                   ("Ganan contratos públicos aquí", num(len(d.bankers)), f"{num(n)} contratos de {num(j['banco_organismos'])} organismos"),
                   ("Ganado con el veto en vigor", big_eur(money), "desde enero de 2024"),
                   ("Vetadas por corrupción", num(len(corrupt)), f"{few(panama)} de ellas, en Panamá. Las otras {few(len(d.bank) - len(corrupt))}, por fraude u obstrucción")])
            + bank_figure(d) + law
            + bank_firm(d, tpf, [
                f"La [decisión 134]({d134}) de la junta de sanciones del banco, de noviembre de 2021, trata de un proyecto en Da Nang (Vietnam). Dice que en sus ofertas se falseó la experiencia de dos expertos clave, que la empresa actuó como mínimo con temeridad y que entorpeció una auditoría. Fijó un veto de al menos seis años.",
                f"La [decisión 142]({d142}), de febrero de 2024, añade corrupción y colusión: su gerente allí pidió un pago a uno de los dos posibles candidatos a unos contratos a cambio de dejarle redactar las condiciones del concurso. La junta lo considera un caso muy grave («of an egregious nature»), pero tuvo en cuenta que la empresa tuvo un papel menor, que mejoró sus controles y que cambió a fondo su estructura y su dirección. Por eso no alargó el veto: le puso condiciones durante tres años y nueve meses.",
                "Las dos decisiones tapan el nombre de la empresa. Es la lista del banco la que enlaza cada una con su fila."], "tpf-getinsa-euroestudios")
            + bank_firm(d, tr, [f"La vetó el Banco Interamericano de Desarrollo por {join(tr['motivos'])} en {tr['pais']}, según sus [datos abiertos]({BID}), y el Banco Mundial aplica ese veto. Los datos dan el motivo, el país y las fechas. No cuentan qué pasó."], "tr-construya")
            + bank_firm(d, app, [f"Llegó a un [acuerdo con el banco europeo BERD]({ebrd}) en junio de 2026. El banco la había contratado para revisar las compras y la parte técnica de unos parques científicos en Serbia. A través de un empleado, contrató y pagó a un experto que el banco había rechazado, y eso lo trata como fraude. Rebajó el veto a 13 meses porque la empresa lo admitió, colaboró y tomó medidas contra el responsable. Alcanza también a sus 17 filiales."], "applus-norcontrol")
            + section(f"Las otras {few(len(others))}", prose(f"{join([short(b) for b in others if b['hasta']])} tienen vetos de {join([few(y) for y in years])} años del Banco Interamericano de Desarrollo, todos por corrupción y fraude en Panamá.", *[f"A {short(b)} la vetó el {b['decide']} en {b['desde'][:4]} por {join(b['motivos'])} en {b['pais']}. Sigue en la lista sin fecha de fin." for b in others if not b["hasta"]]), id="las-otras")
            + figure("paises", f"España es el país de la UE con más filas en la lista: {num(total)}", bars([({"Spain": "España", "Sweden": "Suecia", "Netherlands": "Países Bajos", "Cyprus": "Chipre", "Germany": "Alemania", "Bulgaria": "Bulgaria", "Denmark": "Dinamarca", "France": "Francia", "Greece": "Grecia", "Italy": "Italia"}[k], v) for k, v in eu[:10]]),
                     dek=f"Empresas y personas vetadas según el país de su dirección, sobre {num(j['banco_filas'])} en todo el mundo. Los diez países de la UE con más.", notes="Son números absolutos. Un país con más constructoras e ingenierías trabajando fuera tiene más ocasiones de aparecer.", source=f"[Banco Mundial]({DEBARRED}), leída el {fecha(d.read)}.")
            + section("Qué no se puede saber", bullets(["**Si el organismo lo sabía.** La ley no obliga a consultar esta lista.", "**Lo que ganan en unión temporal con otras empresas.** Esas uniones tienen NIF propio y no las sumamos.",
                                                      "**Si hay más empresas de los mismos dueños.** La lista nombra a cada sociedad y nosotros no añadimos ninguna.", "**Los contratos anteriores a 2024.** Nuestros datos empiezan en enero de ese año."]), id="limites") + q
            + section("Descargas y fuentes", bullets([f"[Las {few(len(d.bank))} empresas]({CSV}banco-mundial.csv), con sus fechas y lo que ganan en España.", f"[Cada contrato]({CSV}contratos-despues.csv), con el enlace a su expediente."]),
                      sources([("Banco Mundial: empresas y personas vetadas", DEBARRED, f"leída el {fecha(d.read)}"), ("Banco Interamericano de Desarrollo: empresas y personas sancionadas", BID, "datos abiertos (CC BY 4.0) de cinco bancos de desarrollo: motivo, país y fechas"), ("Junta de Sanciones, decisión 134", d134, "noviembre de 2021"), ("Junta de Sanciones, decisión 142", d142, "febrero de 2024"),
                               ("BERD: acuerdo con Applus Norcontrol", ebrd, "junio de 2026"), ("Plataforma de Contratación del Sector Público", PLACSP, "adjudicaciones y contratos menores")]), id="fuentes"))
    p = Page(path=BANK, title="Empresas españolas vetadas por el Banco Mundial", crumb="Vetadas por el Banco Mundial",
             h1=f"El Banco Mundial veta a {few(len(d.bank))} empresas con sede en España; {few(len(d.bankers))} han ganado aquí {big_eur(money)} desde 2024",
             description=f"Qué {few(len(d.bank))} empresas con sede en España veta el Banco Mundial, si es por corrupción o por fraude, hasta cuándo y qué organismos públicos contratan a {few(len(d.bankers))} de ellas.",
             eyebrow="Empresas vetadas", dek=f"El banco las deja fuera de los proyectos que financia: a {few(len(corrupt))}, por corrupción; a las otras {few(len(d.bank) - len(corrupt))}, por fraude u obstrucción. En España contratarlas es legal: la ley no tiene en cuenta esa lista.",
             body=body, kind="article", published=PUBLISHED, modified=d.read, crumbs=crumbs(), style=STYLE)
    p.ld = [dataset_ld(BANK, "Empresas con sede en España vetadas por el Banco Mundial y sus contratos públicos", f"{num(len(d.bank))} empresas de la lista del Banco Mundial con dirección en España, con las fechas del veto y los contratos públicos que han ganado aquí desde 2024.",
                       [(f"{CSV}banco-mundial.csv", "text/csv"), (f"{CSV}contratos-despues.csv", "text/csv")], [("Banco Mundial: Listing of Ineligible Firms and Individuals", DEBARRED), ("Banco Interamericano de Desarrollo: Dataset of Sanctioned firms and individuals", "https://doi.org/10.60966/7pfpgt0f"), ("Plataforma de Contratación del Sector Público", PLACSP)], temporal=f"2024-01-01/{d.last}", modified=d.read), fld]
    return done(p)


def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    money = sum(b["despues"]["eur"] for b in d.bankers)
    return [{"big": big_eur(d.eur), "text": f"en contratos ganaron {num(len(d.won))} empresas después de que una administración las vetara. Eran de otras: es legal.", "href": f"/{BASE}"},
            {"big": big_eur(money), "text": f"han ganado en España desde 2024 {few(len(d.bankers))} empresas que el Banco Mundial veta por fraude o corrupción.", "href": f"/{BANK}"}]


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    yield bank_page(d)
