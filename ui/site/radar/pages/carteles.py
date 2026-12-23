"""/contratos-publicos/carteles/: who was fined for agreeing on public tenders, what the courts said and what they have won since.

Every figure comes from data/carteles.json, written by etl/integridad_es/carteles_build.py from the case pages of the CNMC, its
decisions, the rulings and the contracts database. COPY holds the hand-written words of each case; its numbers come from the data.

Two rules of this section: a fine that a court annulled never counts as a fine, and what a company won afterwards is shown next
to its fine as a separate fact, because winning contracts is legal unless a ban is in force. The bans in force come from
data/vetos.json, the same file as /contratos-publicos/vetadas/, so that both pages agree."""
from __future__ import annotations

import re
import unicodedata

import kit
from kit import MUTED, SERIES, Page, bars, big_eur, bullets, cap, dataset_ld, dumbbell, esc, eur, fecha, figure, join, link, md, num, num1, pct, prose, section, sources, stacked, stats, table

from .vetos import rigged, where, why

BASE = "contratos-publicos/carteles/"
BAN = BASE + "prohibicion-de-contratar/"
LISTED = "contratos-publicos/vetadas/"
PUBLISHED = "2026-12-23"
CNMC = "https://www.cnmc.es/buscador?t=licitaciones&f%5B0%5D=type%3Aexpediente"
PLACSP = "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"
LCSP = "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902"
LDC = "https://www.boe.es/buscar/act.php?id=BOE-A-2007-12946"
OIRESCON = "https://www.hacienda.gob.es/rsc/oirescon/informe-anual-supervision-2026/ias2026-modulo7.pdf"
RULINGS = "https://www.acco.cat/content/dam/acco/80_acco/documents/arxius/actuacions/sentencies_fermes/"
CSV = "/datos/carteles/"
INDRA = "A28599033"
INABENSA = "A41694266"
# state of a fine -> (name, colour, name in the plural). Order of the bars: what stands first, what fell last.
STATE = {"confirmada": ("Confirmada", "#1c5cab", "confirmadas"), "rebajada": ("Rebajada", "#6da7ec", "rebajadas"), "sin_sentencia": ("Sin sentencia", "#c9c7be", "sin sentencia"),
         "desconocida": ("No se sabe", "#c9c7be", "sin resultado conocido"), "devuelta": ("Devuelta por el Supremo", "#eda100", "devueltas por el Supremo"), "anulada": ("Anulada", "#d84a32", "anuladas"),
         "exenta": ("Exenta por delatar", "#e4e7e2", "exentas por delatar")}
GROUPS = (("Confirmada", ("confirmada",)), ("Rebajada", ("rebajada",)), ("Sin sentencia conocida", ("sin_sentencia", "desconocida")), ("Devuelta por el Supremo", ("devuelta",)), ("Anulada", ("anulada",)), ("Exenta por delatar", ("exenta",)))
COLORS = ["#1c5cab", "#6da7ec", "#c9c7be", "#eda100", "#d84a32", "#e4e7e2"]
SMALL = {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve", 10: "diez", 11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince"}
MON = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
LO, HI = 1990, 2027          # years of the timeline; the one agreement that starts before is labelled
STYLE = (
    ".cz{list-style:none;margin:6px 0 0;padding:0;font-size:.86rem;line-height:1.25}"
    ".cz li{display:grid;grid-template-columns:minmax(0,14rem) minmax(0,1fr) 4.4rem minmax(0,11rem) 5rem;gap:0 16px;align-items:center;min-height:28px;padding:2px 0;border-bottom:1px solid var(--grid)}"
    ".cz a{color:var(--ink);text-decoration-color:#b4bcb8}.cz .nu{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}"
    ".cz .yr{position:relative;height:22px;background:linear-gradient(var(--line),var(--line)) 0 0/1px 100% no-repeat,linear-gradient(var(--line),var(--line)) 27.03% 0/1px 100% no-repeat,linear-gradient(var(--line),var(--line)) 54.05% 0/1px 100% no-repeat,linear-gradient(var(--line),var(--line)) 81.08% 0/1px 100% no-repeat}"
    ".cz .yr i{position:absolute;top:4px;height:14px;min-width:4px;border-radius:3px;background:var(--teal);color:#fff;font:600 .72rem/14px var(--sans);padding-left:5px;overflow:hidden;white-space:nowrap}.cz .yr i.z{padding:0}"
    ".cz .yr s{position:absolute;top:10px;height:2px;background:#9aa3a0}.cz .yr b,.cz .yr u,.legend .dot{width:10px;height:10px;border-radius:50%;background:var(--ink)}"
    ".cz .yr b,.cz .yr u{position:absolute;top:6px;margin-left:-5px;box-shadow:0 0 0 2px #fff}.cz .yr u,.legend .ring{background:#fff;border:2.5px solid var(--ink)}"
    ".cz .ct{display:flex;align-items:center;gap:8px}.cz .ct em{font-style:normal;width:1.4rem;text-align:right;font-variant-numeric:tabular-nums}.cz .ct span{display:flex;flex:1;gap:2px;height:14px}.cz .ct i{display:block;border-radius:2px;min-width:3px}"
    ".cz .he{border-bottom:1px solid #b9c0bd;color:var(--ink2);font-size:.8rem;font-weight:600;align-items:end}.cz .he .yr{background:none;height:16px;font-weight:400}.cz .he .yr span{position:absolute;transform:translateX(-50%)}.cz .he .yr span:first-child{transform:none}"
    ".sq{white-space:nowrap}.sq i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}td .sq+small,td small a{color:inherit}"
    ".two .bt{gap:2px}.two .bt b{margin-left:6px}.two .bt i{border-radius:0}.two .bt i.a:last-of-type,.two .bt i.j{border-radius:0 4px 4px 0}.two .bt i.j{background:#a9c9ef}"
    ".radar section>.big td:first-child{min-width:170px}.big td:nth-child(2){min-width:230px}.con td{min-width:130px}.con td:nth-child(2){min-width:240px}.con td:first-child{min-width:0;white-space:nowrap}.con td:nth-child(4){font-size:.8rem}"
    ".said li{color:var(--ink2)}.said b{color:var(--ink)}"
    ".when{list-style:none!important;padding:0!important}.when li{display:grid;grid-template-columns:7rem 1fr;gap:12px;border-top:1px solid var(--grid);padding:8px 0;margin:0!important}.when b{font-variant-numeric:tabular-nums;white-space:nowrap}"
    "@media(max-width:860px){.cz li{grid-template-columns:minmax(0,9.5rem) minmax(0,1fr) 3.6rem minmax(0,7rem) 4rem;gap:0 10px}}"
    "@media(max-width:560px){.cz li{grid-template-columns:minmax(0,1fr) 5.6rem 3.4rem;grid-template-areas:'c c w' 'y q f';gap:3px 10px;padding:7px 0}.radar section>.big td:first-child{min-width:135px}.big td:nth-child(2){min-width:205px}.cz .nm{grid-area:c}.cz .yr{grid-area:y}.cz .ct{grid-area:q}.cz .mf{grid-area:f}.cz .wn{grid-area:w}.cz .ct em{width:1.2rem}.when li{grid-template-columns:6.2rem 1fr}}"
)


# --- data -------------------------------------------------------------------------------------------------------------

GENERIC = set("sociedad anonima limitada empresa empresas grupo servicios service services obras construccion construcciones constructora espana spain gestion sistemas transportes autobuses autocares hermanos infraestructuras consulting sau slu unipersonal residuos transporte".split())


def words(name: str) -> set[str]:
    s = "".join(c for c in unicodedata.normalize("NFD", name.lower()) if unicodedata.category(c) != "Mn")
    return {w for w in re.findall(r"[a-z0-9]{3,}", s) if w not in GENERIC}


def day(iso: str) -> str:
    """2026-06-29 -> 29 jun 2026."""
    y, m, d = iso.split("-")
    return f"{int(d)} {MON[int(m) - 1]} {y}"


def when(iso: str) -> str:
    """A date of the decision, which may be a year, a month or a day."""
    return iso if len(iso) == 4 else fecha(iso)


def year(iso: str) -> float:
    y, _, rest = iso.partition("-")
    return int(y) + ((int(rest[:2]) - 0.5) / 12 if rest else 0.5)


def count(n: int, one: str, many: str) -> str:
    return f"{SMALL.get(n, num(n)) if n > 1 else 'una' if one.endswith('a') else 'un'} {one if n == 1 else many}"


def meur(v: float) -> str:
    """Millions for the columns of a table that says so in its head: 203,6; 0,03."""
    m = v / 1e6
    return num(m, 2) if 0 < m < 0.1 else num(m, 1)


class Data:
    def __init__(self, ctx):
        self.d = d = ctx.data("carteles.json")
        names = ctx.data("contratos/nombres.json")
        self.sn, self.bn = names["s"], names["b"]
        cov = ctx.data("contratos/nacional.json")["coverage"]
        self.last, self.read = cov["last"], cov["read"]
        self.lists = lists = ctx.data("vetos.json")
        self.banned: dict[str, list[dict]] = {}
        for v in lists["vetos"]:
            if v["nif"]:
                self.banned.setdefault(v["nif"], []).append(v)
        self.rigged = rigged(lists)
        self.cases = d["cases"]
        self.by = {c["id"]: c for c in d["cases"]}
        self.money = {t["nif"]: t for t in d["money"]["top"]}
        self.st = d["status"]
        self.ruled = sum(self.st[k][0] for k in ("confirmada", "rebajada", "anulada", "devuelta"))
        self.span = f"entre enero de 2024 y {fecha(self.last[:7])}"

    def n(self, k: str) -> int:
        return self.st.get(k, [0, 0])[0]

    def e(self, k: str) -> float:
        return self.st.get(k, [0, 0.0])[1]

    def url(self, c: dict) -> str:
        return f"/{BASE}{c['id']}/" if c["page"] else c["follow"] or c["url"]

    def firm(self, name: str, nif: str) -> str:
        """HTML of a company: a link when it has a page among the contracts, and the name it uses there when it is another."""
        shown, key = self.sn.get(nif, (None, None)) if nif else (None, None)
        now = shown or (self.money.get(nif) or {}).get("now", "")
        other = f"<small>En los contratos: {esc(now)}</small>" if now and not words(now) & words(name) else ""
        return (link(f"/contratos-publicos/empresa/{key}/", name) if key else esc(name)) + other

    def buyer(self, name: str, nif: str) -> str:
        shown, key = self.bn.get(nif, (None, None))
        return link(f"/contratos-publicos/organismo/{key}/", shown) if key else esc(name)

    def bans(self, c: dict) -> list[str]:
        """What the public lists say today of the companies of a case, whatever the reason: one sentence for each ban."""
        out = []
        for f in c["firms"]:
            for v in self.banned.get(f["nif"], []):
                until = f" y el {fecha(v['hasta'])}" if v["hasta"] else ""
                out.append(f"**{f['name']}** no puede contratar {where(v)} {'entre' if until else 'desde'} el {fecha(v['desde'])}{until}, {why(v, self.rigged, True)}")
        return out

    def src(self, contracts: bool = True, extra: str = "") -> str:
        return (f"[CNMC, páginas, decisiones y sentencias de cada expediente]({CNMC}), descargadas el {fecha(self.d['asof'])}"
                + (f"; adjudicaciones, [Plataforma de Contratación del Sector Público]({PLACSP}), descargadas el {fecha(self.read)}" if contracts else "") + "." + (f" {extra}" if extra else ""))


def tiles(items: list[tuple[str, str, str]]) -> str:
    """Tiles whose amount may break before «millones €», so that it fits a phone: the page joins number and unit with a
    space that does not break, and a line feed escapes that."""
    return stats([(a, re.sub(r"(?<=\d) (?=millones|mil )", "\n", b), c) for a, b, c in items])


def low(name: str) -> str:
    """'Concursos de obras en Cantabria' in the middle of a sentence: only the first letter changes."""
    return name[0].lower() + name[1:]


def safe(url: str) -> str:
    """An address inside [text](address): its own brackets would cut it."""
    return url.replace("(", "%28").replace(")", "%29")


def crumbs(hub: bool = False) -> list[tuple[str, str]]:
    return [("Contratos públicos", "/contratos-publicos/")] + ([] if hub else [("Cárteles", f"/{BASE}")])


def done(p: Page) -> Page:
    p.ld = [kit.article_ld(p), *p.ld]
    return p


def mark(status: str, text: str = "") -> str:
    name, color, _ = STATE[status]
    return f'<span class="sq"><i style="background:{color}"></i>{esc(text or name)}</span>'


def quote(text: str, where: str, url: str) -> str:
    return f'<blockquote class="quote"><p>«{esc(text)}»</p><p>{link(url, where)}</p></blockquote>'


def tally(c: dict) -> str:
    """'13 confirmadas, una anulada y 3 sin sentencia', most common first."""
    order = list(STATE)
    rows = sorted(c["by"].items(), key=lambda kv: (-kv[1][0], order.index(kv[0])))
    one = {"sin_sentencia": "sin sentencia", "desconocida": "sin resultado conocido", "devuelta": "devuelta por el Supremo", "exenta": "exenta por delatar"}
    return join([f"{num(v[0]) if v[0] > 1 else 'una'}\u00a0{one.get(k, k) if v[0] == 1 else STATE[k][2]}" for k, v in rows])


# --- the figure that puts everything together --------------------------------------------------------------------------

def overview(d: Data) -> str:
    x = lambda v: max(0.0, min(100.0, 100 * (v - LO) / (HI - LO)))  # noqa: E731
    out = ['<li class="he"><span class="nm">Caso, del más reciente al más antiguo</span><span class="yr">' + "".join(f'<span style="left:{x(y):.2f}%">{y}</span>' for y in (1990, 2000, 2010, 2020))
           + '</span><span class="nu mf">Multa</span><span class="ct">Empresas y fallos</span><span class="nu wn">Ganado</span></li>']
    for c in d.cases:
        a, b, fine = year(c["start"]), year(c["end"]), year(c["date"])
        last = year(c["last"]) if c["last"] else None
        years = f"{num1(c['length'])} años" if c["length"] >= 2 else "un año o menos" if c["length"] <= 1 else f"{num1(c['length'])} años"
        early = a < LO
        inside = f"desde {c['start'][:4]}" if early else f"{num(c['length'])} años" if c["length"] >= 7.5 else ""
        tip = f"{c['name']}: de {c['start'][:4]} a {c['end'][:4]} ({years}); multa, {day(c['date'])}; " + (f"última sentencia, {day(c['last'])}" if last else "sin sentencias sobre las multas en su página")
        line = (f'<span class="yr" data-tip="{esc(tip)}"><s style="left:{x(b):.2f}%;width:{x(last or fine) - x(b):.2f}%"></s><i{"" if inside else " class=z"} style="left:{x(a):.2f}%;width:{max(0.6, x(b) - x(a)):.2f}%">{inside}</i>'
                f'<b style="left:{x(fine):.2f}%"></b>' + (f'<u style="left:{x(last):.2f}%"></u>' if last else "") + "</span>")
        n = len(c["firms"])
        parts = [(sum(c["by"].get(k, [0])[0] for k in keys), color) for (_, keys), color in zip(GROUPS, COLORS)]
        bar = "".join(f'<i style="flex:{v} 1 0;background:{color}"></i>' for v, color in parts if v)
        won = c["won"]["all"]["alone"]["money"]
        out.append(f'<li><span class="nm">{link(d.url(c), c["name"])}</span>{line}<span class="nu mf">{meur(c["imposed"])}</span>'
                   f'<span class="ct" data-tip="{esc(c["name"])}: {esc(tally(c))}"><em>{n}</em><span>{bar}</span></span><span class="nu wn">{"<b>" + meur(won) + "</b>" if c["won"]["nifs"] else "–"}</span></li>')
    keys = ('<ul class="legend"><li><i style="background:#0f766e"></i>Años que duró el pacto, según la decisión</li><li><i class="dot"></i>Decisión con la multa</li><li><i class="dot ring"></i>Última sentencia</li>'
            + "".join(f'<li><i style="background:{color}"></i>{esc(name)}</li>' for (name, _), color in zip(GROUPS, COLORS)) + "</ul>")
    rows = [[link(d.url(c), c["name"]), c["number"], (day(c["date"]), c["date"]), c["start"][:4], c["end"][:4], num(len(c["firms"])), (meur(c["imposed"]), round(c["imposed"])),
             *(num(sum(c["by"].get(k, [0])[0] for k in keys_)) for _, keys_ in GROUPS), (day(c["last"]), c["last"]) if c["last"] else "–",
             (meur(c["won"]["all"]["alone"]["money"]), round(c["won"]["all"]["alone"]["money"])) if c["won"]["nifs"] else "–", (meur(c["won"]["all"]["joint"]["money"]), round(c["won"]["all"]["joint"]["money"])) if c["won"]["nifs"] else "–"] for c in d.cases]
    view = table(["Caso", "Expediente", "Multa", ("Desde", "n"), ("Hasta", "n"), ("Empresas", "n"), ("Multa, millones €", "n"), *((g, "n") for g, _ in GROUPS), "Última sentencia", ("Ganado solas, millones €", "n"), ("En UTE, millones €", "n")], rows, raw=(0,))
    m = d.d["money"]
    return figure("panorama", f"Los tribunales han anulado {num(d.n('anulada'))} de {num(d.d['fines'])} multas; las empresas con alguna en pie han ganado {num(m['alone']['money'] / 1e6)} millones en contratos",
                  f'{keys}<div class="chart"><ul class="cz">{"".join(out)}</ul></div>',
                  dek=f"Las {num(len(d.cases))} decisiones, con lo que duró cada pacto, la multa impuesta, qué dijeron los tribunales de cada empresa y lo que esas empresas han ganado en contratos desde 2024. Importes en millones de euros.",
                  source=d.src(extra=f"[Descargar los datos]({CSV}decisiones.csv)."), table_html=view,
                  notes="Multa: la suma de lo impuesto, también lo que luego se anuló. Ganado: contratos que las empresas con multa en pie ganaron solas, sin las uniones temporales; un guion quiere decir que no queda ninguna multa en pie o que no encontramos contratos a nombre de esas empresas. "
                        f"Una empresa con dos multas cuenta en sus dos casos, así que la columna no se puede sumar: los {num(d.money[INDRA]['alone']['money'] / 1e6)} millones de Indra, casi todos de Defensa, están en la electrificación del tren y en la informática.")


# --- hub --------------------------------------------------------------------------------------------------------------

def grouped(by: dict, k: int) -> list[float]:
    """The six groups of the bars from {state: [n, euros]}; k: 0 fines, 1 euros."""
    return [sum(by.get(s, [0, 0])[k] for s in keys) for _, keys in GROUPS]


def courts_figure(d: Data) -> str:
    st, two = d.st, ("residuos", "transporte-escolar-navarra")
    rest = {k: [v[0] - sum(d.by[i]["by"].get(k, [0, 0])[0] for i in two), 0] for k, v in st.items()}
    left = sum(v[0] for v in rest.values())
    rows = [(f"Las {num(d.d['fines'])} multas", grouped(st, 0)), (f"Sin los dos casos con más anulaciones ({num(left)} multas)", grouped(rest, 0)), (f"El dinero: {num(d.d['imposed'] / 1e6)} millones €", grouped(st, 1))]
    means = {"confirmada": "Un tribunal ha rechazado el recurso", "rebajada": "Sigue en pie, con menos dinero", "sin_sentencia": "La página de la CNMC no muestra ninguna; no dice si hay recurso", "desconocida": "Hay sentencias, pero la página no dice de qué empresa son",
             "devuelta": "El Supremo revocó la anulación y la Audiencia Nacional tiene que volver a decidir", "anulada": "Un tribunal la ha dejado sin efecto", "exenta": "La empresa delató el pacto y no paga"}
    view = table(["Resultado", "Qué quiere decir", ("Multas", "n"), ("Del total", "n"), ("Millones €", "n"), ("Del total", "n")],
                 [[mark(k), means[k], num(st[k][0]), pct(100 * st[k][0] / d.d["fines"]), (meur(st[k][1]), round(st[k][1])), pct(100 * st[k][1] / d.d["imposed"])] for k in STATE if k in st], raw=(0,), sort=False)
    g, e = grouped(st, 0), grouped(st, 1)
    return figure("tribunales-datos", f"El {pct(100 * g[4] / sum(g), 0)} de las multas, anuladas; del dinero, el {pct(100 * e[4] / sum(e), 0)} anulado y el {pct(100 * e[2] / sum(e), 0)} sin sentencia conocida",
                  stacked(rows, [n for n, _ in GROUPS], COLORS, lambda v: pct(v, 0)),
                  dek="Cada multa cuenta una vez, con lo último que dice la página de la CNMC o la propia sentencia.", source=d.src(False, f"[Descargar los datos]({CSV}multas.csv)."), table_html=view,
                  notes=f"Los dos casos con más anulaciones son el de los residuos ({num(d.by['residuos']['by']['anulada'][0])}) y el de los autobuses escolares de Navarra ({num(d.by['transporte-escolar-navarra']['by']['anulada'][0])}).")


def reasons(d: Data) -> str:
    rows = [c for c in d.cases if c["why_plain"]]
    rows.sort(key=lambda c: -max(c["by"].get("anulada", [0])[0], c["by"].get("devuelta", [0])[0]))
    out = []
    for c in rows:
        k = "devuelta" if "devuelta" in c["by"] else "anulada"
        n, tot = c["by"][k][0], len(c["firms"])
        out.append(f"**[{c['name']}]({d.url(c)}), {num(n)} de {num(tot)}.** {c['why_plain']}")
    return bullets(out)


def top_figure(d: Data) -> str:
    m = d.d["money"]
    top = m["top"][:12]
    ind = top[0]
    rows = []
    for t in top:
        shown, key = d.sn.get(t["nif"], (None, None))
        now = shown or t["now"]
        rows.append((t["name"] if not now or words(now) & words(t["name"]) else f"{t['name']} (hoy {now})", t["alone"]["money"] / 1e6, f"/contratos-publicos/empresa/{key}/" if key else None, None, f"y {num(t['joint']['money'] / 1e6)} millones en uniones temporales" if t["joint"]["money"] > 5e5 else None))
    view = table(["Empresa", "Desde", ("Adjudicaciones", "n"), ("Ganado sola", "n"), ("En UTE", "n")], [[d.firm(t["name"], t["nif"]), (day(t["since"]), t["since"]), num(t["alone"]["n"]), (eur(t["alone"]["money"]), round(t["alone"]["money"])), (eur(t["joint"]["money"]), round(t["joint"]["money"]))] for t in m["top"][:40]], raw=(0,), limit_note=f"Las 40 primeras. [Descargar las {num(len(m['top']))}]({CSV}contratos-despues.csv).")
    dfn = d.d["indra_defence"]
    return figure("quien-gana", f"{ind['name'].split(',')[0].split()[0]} suma {num(ind['alone']['money'] / 1e6)} de los {num(m['alone']['money'] / 1e6)} millones; la siguiente, {top[1]['name'].split(',')[0]}, {num(top[1]['alone']['money'] / 1e6)}",
                  bars(rows, lambda v: f"{num(v)} millones €"), dek="Las doce empresas con alguna multa en pie que más han ganado solas en contratos públicos desde enero de 2024.", source=d.src(), table_html=view,
                  notes=f"El {pct(100 * dfn['money'] / ind['alone']['money'], 0)} de lo que ganó Indra ({num(dfn['money'] / 1e6)} millones) se lo adjudicó Defensa. Sus dos multas son de otros contratos: la informática de Hacienda, el SEPE y la Seguridad Social, y la electrificación del tren.")


def part(c: dict, key: str) -> tuple[float, float]:
    """Share of the activity (or of the same bodies) that the fined companies won: on their own, and through joint ventures."""
    w = c["won"]
    total = (w["activity"] if key == "act" else w["both_total"])["money"]
    return (w[key]["alone"]["money"] / total, w[key]["joint"]["money"] / total) if total else (0.0, 0.0)


def share_figure(d: Data) -> str:
    rows = sorted((c for c in d.cases if c["won"]["nifs"] and sum(part(c, "act")) >= 0.03), key=lambda c: -sum(part(c, "act")))
    top = sum(part(rows[0], "act"))
    out = []
    for c in rows:
        a, j = part(c, "act")
        w = c["won"]
        tip = f"{c['name']}: {pct(100 * a)} ganado por las empresas solas" + (f" y {pct(100 * j)} por uniones temporales en las que están" if j >= 0.0005 else "")
        out.append(f'<li><span class="bl">{link(d.url(c), c["name"])}<small>{esc(cap(c["activity"]))}: {num(w["activity"]["winners"])} ganadores</small></span>'
                   f'<span class="bt"><i class="a" style="--w:{a / top:.4f}" data-tip="{esc(tip)}"></i>' + (f'<i class="j" style="--w:{j / top:.4f}" data-tip="{esc(tip)}"></i>' if j >= 0.0005 else "") + f"<b>{esc(pct(100 * (a + j)))}</b></span></li>")
    keys = kit.legend([("Ganado por las empresas solas", SERIES[0]), ("Por uniones temporales en las que están", "#a9c9ef")])
    chart = f'<ul class="bars two" style="--v:7ch">{"".join(out)}</ul>'
    table_rows = []
    for c in sorted((c for c in d.cases if c["won"]["nifs"]), key=lambda c: -sum(part(c, "act"))):
        w = c["won"]
        same = [(meur(w["both"]["alone"]["money"]), round(w["both"]["alone"]["money"])), (meur(w["both"]["joint"]["money"]), round(w["both"]["joint"]["money"])), (pct(100 * sum(part(c, "both"))), round(1000 * sum(part(c, "both")))), num(w["both_total"]["winners"])] if "both" in w and w["both_total"]["money"] else ["–"] * 4
        table_rows.append([link(d.url(c), c["name"]), cap(c["activity"]), num(w["nifs"]), (meur(w["act"]["alone"]["money"]), round(w["act"]["alone"]["money"])), (meur(w["act"]["joint"]["money"]), round(w["act"]["joint"]["money"])), (pct(100 * sum(part(c, "act"))), round(1000 * sum(part(c, "act")))), num(w["activity"]["winners"]), *same])
    view = table(["Caso", "Actividad", ("Empresas", "n"), ("Solas, millones €", "n"), ("En UTE, millones €", "n"), ("De la actividad", "n"), ("Ganadores", "n"), ("Mismos organismos: solas", "n"), ("En UTE", "n"), ("De lo que compran", "n"), ("Ganadores", "n")], table_rows, raw=(0,),
                 limit_note="«Mismos organismos»: lo que adjudicaron en la misma actividad los organismos del pacto, cuando la decisión nombra uno o unos pocos. En alimentos es Trabajo Penitenciario; en los concursos de 2009, la Dirección General de Carreteras; en los asfaltos de Cantabria, su Gobierno. Un guion: la decisión no los concreta.")
    big = [c for c in rows if sum(part(c, "act")) >= 0.2]
    b = d.by["constructoras"]
    return figure("mismo-sector", f"En {count(len(big), 'caso', 'casos')}, las empresas multadas ganan más de una quinta parte del dinero público de su actividad; en la obra pública, el {pct(100 * sum(part(b, 'act')), 0)}",
                  f'{keys}<div class="chart">{chart}</div>', dek="Parte del dinero adjudicado en la actividad del caso, desde enero de 2024 o desde la decisión si es posterior, que ganaron las empresas con una multa en pie. Casos por encima del 3 %.",
                  source=d.src(extra=f"[Descargar los datos]({CSV}decisiones.csv)."), table_html=view,
                  notes="La actividad se toma del código de contrato (CPV) y suele ser más amplia que lo que se pactó: «obras» son todas las obras públicas. En las uniones temporales cuenta el contrato entero, porque no se publica la parte de cada socia: es un máximo.")


def before_after(d: Data) -> str:
    rows, cells = [], []
    for key, name in (("agencias-viaje", "Agencias de viajes"), ("alimentos-prisiones", "Alimentos")):
        r = d.d["before_after"][key]
        s = {k: (100 * r[k]["own"] / r[k]["money"], 100 * r[k]["own_n"] / r[k]["n"]) for k in ("before", "after")}
        rows += [(f"{name}: del dinero", s["before"][0], s["after"][0]), (f"{name}: de los contratos", s["before"][1], s["after"][1])]
        for k, label in (("before", "antes"), ("after", "después")):
            cells.append([name, label, num(r[k]["n"]), num(r[k]["own_n"]), pct(s[k][1]), (eur(r[k]["money"]), round(r[k]["money"])), (eur(r[k]["own"]), round(r[k]["own"])), pct(s[k][0])])
    a, f = rows[0], rows[2]
    return figure("antes-despues", f"Antes y después de la multa: las agencias de viajes pasan del {pct(a[1], 0)} al {pct(a[2], 0)} del dinero; las de alimentos, del {pct(f[1], 0)} al {pct(f[2], 0)}",
                  dumbbell(rows, "Antes de la decisión", "Después", pct), dek="Parte de los contratos de su actividad que ganan solas las empresas multadas. Son los dos únicos casos con adjudicaciones suficientes a los dos lados de la decisión.", source=d.src(),
                  table_html=table(["Caso", "Momento", ("Contratos", "n"), ("De las multadas", "n"), ("Parte", "n"), ("Dinero", "n"), ("De las multadas", "n"), ("Parte", "n")], cells, sort=False),
                  notes=f"Antes: desde enero de 2024 hasta la decisión ({day(d.by['agencias-viaje']['date'])} en viajes, {day(d.by['alimentos-prisiones']['date'])} en alimentos). Después: hasta {fecha(d.last[:7])}. Un contrato grande mueve mucho la parte del dinero; la de los contratos es más estable. No prueba que la multa cambiara nada.")


def finder(d: Data) -> str:
    """Every company of the decisions, with its fines and what it won."""
    rows = []
    for name, nif, fines in d.d["entities"]:
        t = d.money.get(nif)
        what = "<br>".join(f"{link(d.url(d.by[i]), d.by[i]['name'])}: {esc(big_eur(imposed)) if imposed else 'sin multa que pagar'}. {mark(st)}" for i, st, imposed, _ in fines)
        ok = [f for f in fines if f[1] in ("confirmada", "rebajada", "sin_sentencia") and f[3] != 0]
        today = sum(f[3] or 0 for f in ok)
        shown = ("–", -1) if not ok else ("sin publicar", 0) if any(f[3] is None for f in ok) else (eur(today), round(today))
        rows.append([d.firm(name, nif), what, shown, (eur(t["alone"]["money"]), round(t["alone"]["money"])) if t else ("–", -1), (eur(t["joint"]["money"]), round(t["joint"]["money"])) if t else ("–", -1)])
    return table(["Empresa", "Caso, multa impuesta y qué dicen los tribunales", ("Multa que sigue en pie", "n"), ("Ganado sola desde 2024", "n"), ("En uniones temporales", "n")], rows, raw=(0, 1), filter_label="Escribe el nombre de una empresa o de un caso",
                 limit_note=f"Un guion en el dinero: ninguna multa suya sigue en pie, o no encontramos con seguridad contratos a su nombre. [Descargar las multas]({CSV}multas.csv) y [los contratos]({CSV}contratos-despues.csv).")


def ban_steps(d: Data) -> str:
    b = d.d["ban"]
    used = b["counts"]["fijada"] + b["counts"]["remitida"]
    rows = [("Decisiones con multa por pactar concursos públicos", len(d.cases)), (f"La conducta acabó después del {fecha(b['from'])}", b["open_after"], None, None, "la prohibición no alcanza a las anteriores"),
            ("La decisión invoca la prohibición de contratar", used), ("La decisión fija a qué contratos afecta y cuánto dura", b["counts"]["fijada"])]
    view = table(["Caso", "Fecha", "Qué hace la decisión con la prohibición"], [[link(d.url(c), c["name"]), (day(c["date"]), c["date"]), b["labels"][c["ban"]]] for c in d.cases], raw=(0,))
    return figure("prohibiciones", f"De {num(len(d.cases))} decisiones, {num(used)} invocan la prohibición de contratar y {'una' if b['counts']['fijada'] == 1 else num(b['counts']['fijada'])} la fija", bars(rows, num),
                  source=d.src(False, f"[Comunicación 1/2023 de la CNMC]({d.d['law']['desde']['url']})."), table_html=view)


def repeat_table(d: Data) -> str:
    rows = [[d.firm(r["name"], r["nif"]), "<br>".join(f"{link(d.url(d.by[i]), d.by[i]['name'])} ({d.by[i]['date'][:4]}): {esc('sin publicar' if today is None else big_eur(today))}. {mark(st)}" for i, st, today in r["cases"])] for r in d.d["repeat"]]
    return table(["Empresa", "Casos, multa en pie y qué dicen los tribunales"], rows, raw=(0, 1), sort=False)


def groups_table(d: Data) -> str:
    a, b = d.by["constructoras"], d.by["conservacion-carreteras"]
    fine = lambda c, n: next(f["imposed"] for f in c["firms"] if f["name"] == n)  # noqa: E731
    return table(["Grupo", f"Multa por la conservación de carreteras ({b['date'][:4]})", f"Multa por la obra civil ({a['date'][:4]})"],
                 [[g, f"{big_eur(fine(b, nb))}<small>{esc(nb)}</small>", f"{big_eur(fine(a, na))}<small>{esc(na)}</small>"] for g, na, _, nb, _ in d.d["groups"]], raw=(1, 2), sort=False)


def limits(d: Data) -> list[str]:
    m = d.d["money"]
    return ["**Qué pactos no se han descubierto.** Aquí está lo que la autoridad de competencia ha investigado y decidido.",
            "**Si alguien ha vuelto a pactar.** Ganar contratos después de una multa es legal salvo que haya una prohibición en vigor. Ponemos los dos hechos juntos, sin decir que uno explique el otro.",
            "**Si una multa está recurrida.** La página de la CNMC no lo dice hasta que hay sentencia. «Sin sentencia» quiere decir que no muestra ninguna: puede haber recurso, puede ser firme o puede faltar el documento.",
            f"**El dinero de {num(d.d['stands_firms'] - m['firms'])} de las {num(d.d['stands_firms'])} empresas con multa en pie.** No encontramos contratos a su nombre desde 2024, o no es seguro que sean la misma empresa.",
            "**Qué parte cobra cada socia de una unión temporal.** Las UTE tienen su propio NIF. Las contamos aparte, una vez, cuando su nombre dice sin duda quién está dentro.",
            "**Lo que ganan las matrices.** Muchas decisiones hacen responder de la multa también a la empresa matriz. No la contamos como otra empresa multada ni sumamos sus contratos, salvo que tenga una multa propia.",
            "**Lo que ganaron antes de 2024.** Tampoco sumamos los contratos menores, que se dan sin concurso, ni los acuerdos marco, que fijan un máximo y no una compra.",
            "**Las decisiones de las autoridades autonómicas** (Cataluña, País Vasco, Andalucía, Galicia…). No hay una lista común que permita recorrerlas todas igual, así que quedan fuera, salvo las que resolvió la propia CNMC.",
            "**Quién dio la orden.** En algunas decisiones también hay multas a directivos. Son particulares: ni los nombramos ni los contamos. Tampoco a los autónomos."]


def small_cases(d: Data) -> str:
    return bullets([f"**[{c['name']}]({d.url(c)})** ({c['date'][:4]}). {c['what']} Multa: {big_eur(c['imposed'])}; {tally(c)}." for c in d.cases if not c["page"]])


def hub(d: Data) -> Page:
    j, m, t, b = d.d, d.d["money"], d.d["time"], d.d["ban"]
    alone = m["alone"]["money"]
    ind = m["top"][0]
    good = d.n("confirmada") + d.n("rebajada")
    worst = [d.by[i]["by"]["anulada"][0] for i in ("residuos", "transporte-escolar-navarra")]
    lone = b["counts"]["remitida"]
    slow = max((c for c in d.cases if c["court_lag"]), key=lambda c: c["court_lag"])
    long_ = max(d.cases, key=lambda c: c["length"])
    cons = d.by["constructoras"]
    top_tiles = [("Multas anuladas por los tribunales", f"{num(d.n('anulada'))} de {num(j['fines'])}", f"{num(sum(worst))} de ellas en dos casos: [residuos]({d.url(d.by['residuos'])}) y [autobuses escolares de Navarra]({d.url(d.by['transporte-escolar-navarra'])})"),
             ("Ganado en contratos desde 2024", big_eur(alone), f"al menos {num(m['winners'])} de las {num(j['stands_firms'])} empresas con alguna multa en pie; el {pct(100 * ind['alone']['money'] / alone, 0)} es de Indra, casi todo de Defensa"),
             ("Del inicio del pacto a la multa", f"{num1(t['total'])} años", f"mediana de los {num(len(d.cases))} casos; hasta la última sentencia, {num1(t['whole'])} en los {num(t['court_n'])} que tienen alguna"),
             ("Prohibición de contratar fijada", f"{num(b['counts']['fijada'])} de {num(len(d.cases))}", f"otras {num(lone)} decisiones la dejan en manos de Hacienda, que [no publica a quién se la pone](/{BAN})")]
    q, fld = kit.faq([
        ("¿Qué es el cártel de las constructoras?", f"Es como se conoce la decisión de la CNMC de {fecha(cons['date'][:7])} que multó con {big_eur(cons['imposed'])} a Acciona, Dragados, FCC, Ferrovial, OHL y Sacyr. Según la decisión, se reunían cada semana y compartían en secreto los trabajos técnicos de sus ofertas. No lo llama cártel. [Qué pasó y qué han ganado después]({d.url(cons)})."),
        ("¿Puede una empresa multada seguir ganando contratos públicos?", f"Sí. La ley impide contratar a las que tienen una multa firme por falsear la competencia, pero alguien tiene que fijar antes a qué contratos afecta y durante cuánto tiempo. En los concursos pactados, la CNMC lo ha hecho una vez; en los demás casos decide Hacienda, que no publica la lista. [Cómo funciona la prohibición de contratar](/{BAN})."),
        ("¿Por qué se anulan tantas multas?", f"Por el plazo, por la prueba o porque el acuerdo era necesario para poder presentarse. La mayoría de las anulaciones viene de dos casos. En los demás, los tribunales han anulado {num(d.n('anulada') - sum(worst))} de {num(j['fines'] - len(d.by['residuos']['firms']) - len(d.by['transporte-escolar-navarra']['firms']))}."),
        ("¿Qué pasa con la empresa que delata a las demás?", f"No paga. En estos casos hay {num(d.n('exenta'))} empresas exentas por haber contado el pacto a la CNMC antes que nadie. Otras tuvieron una rebaja por colaborar."),
        ("¿Puede la Administración reclamar lo que pagó de más?", f"Sí. Quien sufre un daño por un pacto prohibido tiene derecho a reclamarlo entero en los tribunales ([artículo 72 de la Ley de Defensa de la Competencia]({LDC}#a7-3)). Ni la CNMC ni la plataforma de contratos publican esas reclamaciones, así que aquí no aparecen."),
    ])
    body = (tiles(top_tiles) + overview(d)
            + section("Qué cuadra con el gráfico y qué no", bullets([
                f"**«Los tribunales lo tumban todo».** De las {num(d.ruled)} multas con sentencia, {num(good)} están confirmadas o rebajadas y {num(d.n('anulada'))} están anuladas. Las otras {num(d.n('devuelta'))} se anularon, pero el Supremo ha pedido que se vuelvan a juzgar.",
                f"**«La CNMC siempre acierta».** Las anulaciones son el {pct(100 * d.n('anulada') / d.ruled, 0)} de las multas con sentencia. En {count(len(j['all_annulled']), 'caso', 'casos')} no queda ninguna: " + join([f"[{low(d.by[i]['name'])}]({d.url(d.by[i])})" for i in reversed(j["all_annulled"])]) + ".",
                f"**«Una empresa multada no vuelve a trabajar para la Administración».** Al menos {num(m['winners'])} de las {num(j['stands_firms'])} con alguna multa en pie han ganado contratos desde 2024.",
                "**«Si siguen ganando es que siguen pactando».** Estos datos no lo dicen. Se ve quién gana, no cómo.",
                f"**Lo que queda abierto.** El {pct(100 * grouped(d.st, 1)[2] / j['imposed'], 0)} del dinero de las multas no tiene sentencia conocida. Ahí están tres de los casos más grandes: " + join([f"[{low(c['name'])}]({d.url(c)})" for c in sorted((c for c in d.cases if set(c["by"]) == {"sin_sentencia"}), key=lambda c: -c["imposed"])[:3]]) + "."]), id="que-cuadra")
            + section("Busca una empresa", prose(f"Las {num(j['companies'])} empresas de las {num(len(d.cases))} decisiones, con sus multas, lo que han dicho los tribunales y lo que han ganado en contratos {d.span}. Una multa anulada no cuenta como multa."), f'<div class="big">{finder(d)}</div>', id="empresas")
            + section("Qué han dicho los tribunales", courts_figure(d), prose("Los motivos de las anulaciones, en los casos con más:"), reasons(d), id="tribunales")
            + section("Cuánto han ganado después de la multa", prose(
                f"Contamos lo adjudicado a cada empresa con una multa que ningún tribunal ha anulado, desde enero de 2024 o desde la decisión si es posterior. Son {num(m['alone']['n'])} adjudicaciones por **{big_eur(alone)}**: el {pct(100 * alone / m['national']['money'])} de todo el dinero público adjudicado en ese tiempo.",
                f"De ese dinero, {num(m['upheld']['money'] / 1e6)} millones son de {num(m['upheld']['firms'])} empresas con alguna multa que un tribunal ya ha confirmado o rebajado. El resto, de {num(m['no_ruling']['firms'])} cuyas multas no tienen sentencia en la página de la CNMC.",
                f"Las uniones temporales en las que aparece su nombre ganaron otros {num(m['joint']['money'] / 1e6)} millones. Los dejamos aparte porque no se publica qué parte toca a cada socia."), top_figure(d), share_figure(d), before_after(d), id="contratos")
            + section("La prohibición de contratar", prose(f"La ley no deja contratar con la Administración a una empresa con una multa firme por falsear la competencia. Pero esa prohibición necesita que alguien fije su alcance y su duración, tres años como mucho. La única que ha fijado la propia CNMC en estos casos es la de las [agencias de viajes]({d.url(d.by['agencias-viaje'])}), de seis y tres meses."), ban_steps(d), prose(f"[Quién la decide, cuándo caduca y dónde se publica](/{BAN}). [Qué empresas la tienen hoy](/{LISTED})."), id="prohibicion")
            + section("Cuánto tarda", bullets([
                f"Un pacto de estos dura **{num1(t['length'])} años** y la multa llega {num1(t['lag'])} después de que acabe. Son medianas: la mitad de los casos está por encima y la mitad por debajo.",
                f"El más largo según la decisión es el de los [{low(long_['name'])}]({d.url(long_)}), de {long_['start'][:4]} a {long_['end'][:4]}. El de las [constructoras]({d.url(cons)}) duró {num(cons['length'])} años.",
                f"De la multa a la última sentencia pasan {num1(t['court'])} años de mediana. En los [{low(slow['name'])}]({d.url(slow)}), con multa de {slow['date'][:4]}, la última es de {fecha(slow['last'][:7])}."]), id="plazos")
            + section("Empresas y grupos con más de una multa", prose(f"{cap(count(len(j['repeat']), 'empresa', 'empresas'))} tienen dos multas en pie por pactos distintos."), repeat_table(d),
                      prose("Los seis grupos multados por la obra civil en 2022 tenían ya otra empresa multada por la conservación de carreteras menos de un año antes. Ninguna de esas doce multas tiene sentencia en la página de la CNMC."), groups_table(d), id="repiten")
            + section("Los casos más pequeños", prose("Lo que dice cada decisión, en una frase:"), small_cases(d), id="otros-casos")
            + section("Qué casos entran", prose(
                f"Partimos de las {num(j['universe'])} decisiones con multa por acuerdos prohibidos que la CNMC y su antecesora, la CNC, han publicado desde enero de 2010. Entran las que cumplen cuatro condiciones: las dictó su Consejo, declaran un acuerdo entre competidores contrario al [artículo 1 de la Ley de Defensa de la Competencia]({LDC}), imponen una multa y dicen, en su propio texto, que lo pactado eran concursos o contratos públicos. Decimos «pactar» y no «cártel» para el conjunto porque {num(sum(c['cartel'] for c in d.cases))} de las {num(len(d.cases))} usan esa palabra y las demás no."),
                prose("Estas se quedan fuera, aunque puedas esperar encontrarlas:"), bullets([f"**[{t_}]({u})** ({n}). {why}" for n, u, t_, _, why in j["excluded"]]),
                prose("Y estas siguen abiertas, sin decisión todavía: " + join([f"[{low(t_)}]({u})" for n, u, t_, _ in j["open"]]) + "."), id="que-casos-entran")
            + section("Qué no dicen estos datos", bullets(limits(d)), id="limites") + q
            + section("Fuentes y descargas", sources([
                ("Buscador de expedientes de la CNMC", CNMC, f"páginas de {num(j['files'])} expedientes, decisiones y sentencias, descargadas el {fecha(j['asof'])}"),
                ("Plataforma de Contratación del Sector Público", PLACSP, f"adjudicaciones {d.span}, sin IVA, descargadas el {fecha(d.read)}"),
                ("Ley 9/2017 de Contratos del Sector Público", LCSP, "artículos 71 a 73, sobre la prohibición de contratar"),
                ("Ley 15/2007 de Defensa de la Competencia", LDC, "artículos 1, 62 y 63, sobre los acuerdos prohibidos y sus multas")]),
                prose(f"Para descargar: [las decisiones]({CSV}decisiones.csv), [cada multa]({CSV}multas.csv), [cada sentencia]({CSV}sentencias.csv), [lo ganado después por cada empresa]({CSV}contratos-despues.csv) y [las prohibiciones fijadas]({CSV}prohibiciones-fijadas.csv)."), id="fuentes"))
    ds = dataset_ld(BASE, "Multas por pactar concursos públicos en España: decisiones, sentencias y contratos posteriores", f"Las {num(len(d.cases))} decisiones de la autoridad de competencia con multa por pactar contratos públicos desde 2010: cada empresa, su multa, qué dijeron los tribunales y lo que ha ganado en contratos desde 2024.",
                    [(CSV + f, "text/csv") for f in ("decisiones.csv", "multas.csv", "sentencias.csv", "contratos-despues.csv", "prohibiciones-fijadas.csv")], [("CNMC, expedientes", CNMC), ("Plataforma de Contratación del Sector Público", PLACSP)],
                    temporal=f"2010/{d.last[:4]}", modified=j["asof"], keywords=["cárteles", "CNMC", "contratos públicos", "cártel de las constructoras", "multas", "prohibición de contratar", "competencia"])
    p = Page(path=BASE, title=f"Cárteles en contratos públicos: {num(j['stands_firms'])} empresas multadas por la CNMC", crumb="Cárteles",
             description=f"Qué empresas multó la CNMC por pactar concursos públicos, qué dijeron los tribunales ({num(d.n('anulada'))} de {num(j['fines'])} multas, anuladas) y cuánto han ganado en contratos desde 2024.",
             h1=f"{num(alone / 1e6)} millones de euros en contratos desde 2024 para empresas multadas por pactar concursos públicos", eyebrow="Contratos públicos · decisiones de competencia",
             dek=f"Desde 2010, la autoridad de competencia ha dictado **{num(len(d.cases))} decisiones** por pactos en contratos públicos, con {num(j['fines'])} multas. Los tribunales han anulado **{num(d.n('anulada'))}**. Las empresas con alguna en pie siguen ganando contratos. Es legal mientras no tengan prohibido contratar. La CNMC ha fijado esa prohibición en uno de los {num(len(d.cases))} casos y en otros {num(lone)} la ha dejado en manos de Hacienda.",
             links=[("Busca una empresa", "#empresas"), ("Prohibición de contratar", f"/{BAN}"), ("Descargar los datos", "#fuentes")], body=body, kind="article", published=PUBLISHED, modified=j["asof"], crumbs=crumbs(True), style=STYLE)
    p.ld = [ds, fld]
    return done(p)


# --- ban on contracting -----------------------------------------------------------------------------------------------

def timeline(items: list[tuple[str, str]]) -> str:
    """[(date, inline markup)] -> dated list."""
    return '<ul class="when">' + "".join(f"<li><b>{esc(day(a) if len(a) == 10 else a if len(a) == 4 else f"{MON[int(a[5:7]) - 1]} {a[:4]}")}</b><span>{md(b)}</span></li>" for a, b in items) + "</ul>"


def ban_page(d: Data) -> Page:
    j, b, law = d.d, d.d["ban"], d.d["law"]
    k, w = b["counts"], b["waiting"]
    used = k["fijada"] + k["remitida"]
    say = lambda key: quote(law[key]["quote"], law[key]["where"], law[key]["url"])  # noqa: E731
    sent = [c for c in d.cases if c["ban"] == "remitida"]
    win = b_total = j["ban_window"]["firms"]
    b_total = {q: sum(v[q] for v in win.values()) for q in ("n", "money")}
    clock = b["clock"][0]
    until = f"{int(clock[2][:4]) + 3}{clock[2][4:7]}"
    ina = d.banned[INABENSA][0]
    after = d.lists["empresas"][INABENSA]
    months = round((int(ina["hasta"][:4]) - int(ina["desde"][:4])) * 12 + int(ina["hasta"][5:7]) - int(ina["desde"][5:7]))
    rail = d.by["electrificacion-ferroviaria"]
    others = [s for c in d.cases for s in d.bans(c) if "Inabensa" not in s]
    acco = d.lists["decisiones"]
    active = {nif for c in acco for _, nif, since, _ in c["empresas"] if since}
    firms = sum(v["empresas"] for v in d.lists["listas"].values())
    top_tiles = [("Decisiones que la invocan", f"{num(used)} de {num(len(d.cases))}", f"{num(b['open_after'])} tratan de conductas posteriores a octubre de 2015, las únicas a las que alcanza"),
             ("Decisiones que la fijan", num(k["fijada"]), f"la de las [agencias de viajes](/{BASE}agencias-viaje/): seis meses para tres de ellas y tres meses para otra"),
             ("Dejadas en manos de Hacienda", num(k["remitida"]), "que no publica a quién se la pone. En 2025 tramitó [cinco casos de cárteles](#esperan)"),
             ("Duración máxima", "3 años", f"y el procedimiento caduca si no empieza en los tres años siguientes a que la multa sea firme ([artículo 72]({LCSP}#a7-4))")]
    q, fld = kit.faq([
        ("¿Una empresa multada por pactar concursos puede seguir ganando contratos públicos?", "Sí, mientras no haya una prohibición de contratar en vigor con su alcance y su duración fijados. Tener la multa no basta."),
        ("¿Quién fija la prohibición de contratar?", "La propia decisión que impone la multa, si dice a qué contratos afecta y cuánto dura. Si no lo dice, el Ministerio de Hacienda, a propuesta de la Junta Consultiva de Contratación Pública del Estado."),
        ("¿Se puede consultar qué empresas la tienen?", f"No hay una lista pública del Estado. Hacienda remite al certificado de cada empresa en el registro oficial de licitadores. Cinco comunidades sí publican la suya, y [las hemos juntado en una tabla](/{LISTED})."),
        ("¿Puede librarse una empresa?", "Sí. La ley la excluye si paga la multa, o se compromete a pagarla, y toma medidas para no repetir la infracción. Delatar el pacto cuenta entre esas medidas."),
    ])
    body = (tiles(top_tiles) + ban_steps(d)
            + section("Qué dice la ley", prose("Una empresa no puede contratar con la Administración si tiene una multa **firme** por falsear la competencia:"), say("causa"),
                      prose("Pero la prohibición no sale sola de la multa. Si la decisión que la impone dice a qué contratos afecta y cuánto dura, todas las administraciones la aplican:"), say("directa"),
                      prose("Si no lo dice, hay que abrir otro procedimiento para fijarlo. En las multas de la CNMC,"), say("quien"),
                      prose("El Tribunal Supremo lo explicó en 2021. Sin ese segundo paso, la prohibición no tiene efecto:"), say("supremo"),
                      prose("Hay cuatro límites más:"), bullets([
                          f"**Tiempo.** «{cap(law['maximo']['quote'])}» ([artículo 72.6]({LCSP}#a7-4)).",
                          f"**Caducidad.** El procedimiento «{law['reloj']['quote'].split(' contados')[0]}» desde que la multa es firme ([artículo 72.7]({LCSP}#a7-4)).",
                          f"**Salida.** No se aplica cuando la empresa «{law['salida']['quote']}» y adopta medidas para no repetirlo ([artículo 72.5]({LCSP}#a7-4)).",
                          f"**Fecha.** Según la CNMC, «{law['desde']['quote']}» ([Comunicación 1/2023]({law['desde']['url']}))."]), id="ley")
            + section("El caso que sí la tiene: cuatro agencias de viajes", prose(f"En diciembre de 2025, la CNMC fijó por primera vez el alcance y la duración de una prohibición por pactar concursos públicos: todo el territorio nacional, seis meses para tres agencias y tres meses para la cuarta. Esto pasó después con la de Viajes El Corte Inglés:"),
                      timeline([(a, f"{t} [Documento]({safe(u)}).") for a, t, u in b["story"]]),
                      prose(f"Entre el {fecha(j['ban_window']['days'][0])} y el {fecha(j['ban_window']['days'][1])}, las fechas que el registro dio a la prohibición de Viajes El Corte Inglés, las cuatro agencias ganaron {num(b_total['n'])} contratos públicos por {big_eur(b_total['money'])}: "
                            + join([f"{n} ({big_eur(win[t]['money'])})" for n, t in (("IAG7", "A84523505"), ("Viajes El Corte Inglés", "A28229813"), ("Ávoris", "B07012107"), ("Nautalia", "B86049137"))])
                            + ". La de Viajes El Corte Inglés estuvo suspendida desde enero. De las otras tres no hay ningún documento público que diga si la prohibición llegó a estar en vigor, así que no se puede saber si esos contratos eran compatibles con ella."), id="agencias-de-viajes")
            + section(f"Las {num(k['remitida'])} decisiones enviadas a Hacienda", prose(
                f"En {num(k['remitida'])} casos la CNMC envió la decisión a la Junta Consultiva para que se fijara la prohibición. En 2020, un letrado de la CNMC escribió que ni siquiera se había empezado:"), say("ninguno"),
                prose(f"Ahora sí se tramitan algunas. La [Oficina de Supervisión de la Contratación]({OIRESCON}) cuenta **cinco casos por cárteles en 2025** y tres por otros pactos contra la competencia en 2024. El informe no dice de qué empresas ni cuáles acabaron en prohibición. De los {num(d.lists['informe']['junta']['total'])} casos de todo tipo que llegaron a la junta estatal en 2025, {num(d.lists['informe']['medidas']['2025'][0])} se cerraron sin ella porque la empresa pagó y tomó medidas.",
                      f"Una empresa de estos casos sí aparece en la [lista que publica Cataluña]({d.lists['listas']['Cataluña']['url']}). **Instalaciones Inabensa**, multada en la [{low(rail['name'])}]({d.url(rail)}), no puede contratar con ninguna administración entre el {fecha(ina['desde'])} y el {fecha(ina['hasta'])}: {num(months)} meses. La lista dice que es por una sanción firme, sin decir cuál. {'Desde que empezó no ha ganado ningún contrato público' if not after['despues']['n'] + after['dentro']['n'] + after['dudoso']['n'] else 'Desde que empezó ha ganado contratos públicos'}, según las adjudicaciones publicadas hasta el {fecha(d.lists['hasta'])}.",
                      f"Otras {SMALL[len(others)]} empresas multadas en estos casos están en las listas de las comunidades por motivos distintos:"),
                bullets([s + "." for s in others]),
                prose(f"En las {num(k['remitida'])} decisiones hay {num(w['fines'])} multas que un tribunal ha confirmado o rebajado. Las {num(w['firms'])} empresas que hemos podido seguir han ganado {num(w['money'] / 1e6)} millones en contratos desde 2024: {num(w['indra'] / 1e6)} son de Indra, casi todos de Defensa, y {num((w['money'] - w['indra']) / 1e6)} de las otras {num(w['firms'] - 1)}. Es legal mientras la prohibición no esté en vigor. Si Hacienda se la ha puesto a alguna más, no se puede saber sin pedir su certificado.",
                      f"El plazo corre. La página de la CNMC marca como firmes {num(clock[1])} sentencias de {fecha(clock[2][:7])} sobre la [{low(d.by[clock[0]]['name'])}]({d.url(d.by[clock[0]])}). Si los tres años cuentan desde ese día, el procedimiento de esas empresas tiene que empezar antes de que acabe {fecha(until)}."),
                table(["Caso", "Decisión", "Multas"], [[link(d.url(c), c["name"]), (day(c["date"]), c["date"]), cap(tally(c))] for c in sent], raw=(0,)), id="esperan")
            + section("Las prohibiciones que ha fijado la CNMC", prose(f"Son {SMALL[len(b['fixed'])]} decisiones desde julio de 2025. Una es de concursos públicos pactados; las demás castigan otras conductas."),
                      table(["Empresas", "Por qué", ("Meses", "n"), "Decisión"], [[x["who"], cap(x["about"]), x["months"], f"{link(x['url'], x['number'])}, {day(x['date'])}"] for x in b["fixed"]], raw=(3,), sort=False), id="fijadas")
            + section("En Cataluña la fija quien pone la multa", prose(
                f"La Autoridad Catalana de la Competencia ha fijado la prohibición en su propia decisión {SMALL[len(acco)]} veces desde diciembre de 2019, todas por pactar concursos públicos: radares del tiempo, el autobús al aeropuerto de Barcelona, servicios de playa, pruebas médicas o el metro.",
                f"Varias empresas recurrieron. Entre diciembre de 2025 y febrero de 2026, el Tribunal Supremo le ha dado la razón a la autoridad en tres sentencias: [la primera]({RULINGS}20251216-STS-MCV_censurat.pdf) dice que puede fijar en la misma decisión a qué contratos afecta y cuánto dura. Hoy tienen la prohibición en vigor {SMALL[len(active)]} de esas empresas.",
                f"[Las {SMALL[len(acco)]} decisiones, sus fechas y qué han ganado entretanto](/{LISTED}#competencia)"), id="cataluna")
            + section("Dónde se publica", prose(f"Las prohibiciones se apuntan en el registro oficial de licitadores del Estado, el ROLECE. Hacienda ya no publica la lista. Su página dice que las prohibiciones"), say("certificado"),
                      prose(f"Ese certificado se pide empresa a empresa. {join(list(d.lists['listas']))} sí publican la lista de las suyas. Están todas en [Empresas con prohibición de contratar](/{LISTED}), con el organismo, el motivo y las fechas."), id="donde")
            + section("Cómo lo hacen fuera", prose(f"La [directiva europea de contratos]({law['directiva']['url']}) permite dejar fuera de un concurso a una empresa cuando el organismo tiene «{law['directiva']['quote']}», sin esperar a una prohibición general.",
                      f"En Alemania, las multas por cártel de 50.000 € o más se anotan en un [registro oficial]({law['alemania']['url']}), y la Administración tiene que consultarlo antes de adjudicar contratos de 30.000 € o más."), id="fuera")
            + section("Qué no dicen estos datos", bullets([
                "**A qué otras empresas se la ha puesto Hacienda.** El registro del Estado contesta empresa a empresa y pide un certificado electrónico. Puede haber más de las que aparecen aquí.",
                "**Qué sanción hay detrás de cada prohibición.** Las listas de las comunidades citan el artículo de la ley, no el expediente.",
                "**Si una empresa ha evitado la prohibición** pagando y tomando medidas. Tampoco se publica.",
                "**Si un organismo concreto ha dejado fuera de su concurso a una empresa multada.** No hay un registro de esas exclusiones."]), id="limites") + q
            + section("Fuentes", sources([
                ("Ley 9/2017 de Contratos del Sector Público", LCSP, "artículos 71, 72 y 73"), ("Comunicación 1/2023 de la CNMC", law["desde"]["url"], "criterios para fijar la prohibición"),
                ("Tribunal Administrativo Central de Recursos Contractuales, resolución 1014/2026", law["inscrita"]["url"], "el caso de Viajes El Corte Inglés"), ("Ministerio de Hacienda, prohibiciones de contratar", law["certificado"]["url"], "dónde se consultan"),
                ("Oficina Independiente de Regulación y Supervisión de la Contratación, informe de 2026, módulo VII", OIRESCON, "prohibiciones tramitadas por la Junta Consultiva en 2024 y 2025, páginas 111 a 123"),
                ("Listas de prohibiciones de las comunidades", f"/{LISTED}#fuentes", f"leídas el {fecha(d.lists['leido'])}"),
                ("CNMC, buscador de expedientes", CNMC, f"decisiones y sentencias, descargadas el {fecha(j['asof'])}")]),
                prose(f"[Descargar las prohibiciones fijadas]({CSV}prohibiciones-fijadas.csv) y [las {num(len(d.cases))} decisiones]({CSV}decisiones.csv)."), id="fuentes"))
    p = Page(path=BAN, title="Prohibición de contratar por cártel: quién la fija y cuánto dura", crumb="Prohibición de contratar",
             description=f"De {num(len(d.cases))} decisiones de la CNMC sobre concursos pactados, {num(used)} invocan la prohibición de contratar y una la fija. Hacienda tramitó cinco casos de cárteles en 2025 y no dice cuáles.",
             h1=f"{num(used)} decisiones de la CNMC invocan la prohibición de contratar por pactar concursos; una la fija", eyebrow="Contratos públicos · cárteles",
             dek=f"Las otras {num(k['remitida'])} la dejan en manos de Hacienda, que tramitó **cinco casos de cárteles en 2025** y no publica cuáles. Una de las multadas en estos casos, Instalaciones Inabensa, está en la lista de Cataluña: no puede contratar con ninguna administración hasta {fecha(ina['hasta'][:7])}.",
             body=body, kind="article", published=PUBLISHED, modified=j["asof"], crumbs=crumbs(), style=STYLE)
    p.ld = [fld]
    p.links = [("Empresas con prohibición de contratar", f"/{LISTED}"), ("Los casos", f"/{BASE}")]
    return done(p)


# --- one page per case ------------------------------------------------------------------------------------------------

class X:
    """The figures of a case as text, for COPY."""

    def __init__(self, c: dict):
        self.c, w = c, c["won"]
        ok = [f for f in c["firms"] if f["stands"]]
        self.n = len(c["firms"])
        self.fine = big_eur(c["imposed"])
        self.today = big_eur(sum(f["today"] or 0 for f in ok))
        self.k = lambda s: c["by"].get(s, [0])[0]  # noqa: E731
        self.w = lambda s: SMALL.get(self.k(s), num(self.k(s)))  # noqa: E731
        self.won, self.won_n = big_eur(w["all"]["alone"]["money"]), num(w["all"]["alone"]["n"])
        self.act = pct(100 * sum(part(c, "act")), 0) if w["activity"]["money"] else ""
        self.both = pct(100 * sum(part(c, "both")), 0) if "both" in w and w["both_total"]["money"] else ""
        self.buy = big_eur(w["buy"]["alone"]["money"]) if "buy" in w else ""
        self.month = fecha(c["date"][:7])
        self.year = c["date"][:4]


# id -> words of its page. title: 60 characters or so; h1 states the figure; desc: 155 or so; dek: what a hurried reader needs.
COPY = {
    "agencias-viaje": lambda x: dict(
        title=f"Cártel de las agencias de viajes: {x.fine} y una prohibición", h1=f"Las cuatro agencias de viajes multadas ganan el {x.act} del dinero público en viajes",
        desc=f"Viajes El Corte Inglés, Nautalia, Ávoris e IAG7: {x.fine} de multa por pactar dos concursos públicos y la única prohibición de contratar fijada.",
        dek=f"La CNMC las multó en {x.month} por pactar concursos del Banco de España y de la Universidad Complutense. De todas las decisiones sobre concursos pactados, es la única que fija cuánto dura la prohibición de contratar."),
    "alimentos-prisiones": lambda x: dict(
        title="Cártel de la comida de las cárceles: siete distribuidoras multadas", h1=f"{x.won} en contratos públicos para las distribuidoras multadas por pactar concursos de comida",
        desc=f"Femar, Acacio, Serviline y otras cuatro: {x.fine} de multa en {x.year} por repartirse concursos de alimentos, también de cárceles, y lo que han ganado después.",
        dek=f"Es lo que han ganado desde la decisión, de {x.month}. Trabajo Penitenciario, el organismo que compra para las cárceles, les ha adjudicado {x.buy}: el {x.both} de lo que adjudica en alimentos."),
    "material-militar": lambda x: dict(
        title=f"Cártel de los vehículos del Ejército: 4 empresas y {x.fine}", h1=f"{x.buy} de Defensa desde 2024 para cuatro empresas multadas por repartirse sus contratos",
        desc=f"Cohemo, Star Defence, JPG y Casli: {x.fine} de multa en {x.year} por repartirse el mantenimiento de vehículos militares y la compra de contenedores.",
        dek=f"La CNMC las multó en {x.month} con {x.fine} por repartirse durante casi seis años el mantenimiento de vehículos militares y la compra de contenedores. Su página no muestra ninguna sentencia."),
    "constructoras": lambda x: dict(
        title=f"«Cártel de las constructoras»: {x.fine} de multa, sin sentencia", h1=f"El llamado cártel de las constructoras: {x.fine} de multa y ninguna sentencia publicada sobre ella",
        desc="Acciona, Dragados, FCC, Ferrovial, OHL y Sacyr, multadas por compartir en secreto trabajos de sus ofertas. Qué dicen los tribunales y qué han ganado después.",
        dek=f"La CNMC multó en {x.month} a Acciona, Dragados, FCC, Ferrovial, OHL y Sacyr por compartir en secreto, desde 1992, los trabajos técnicos de sus ofertas. La decisión no lo llama cártel: dice que no fue el típico acuerdo de precios o de reparto."),
    "seguridad-ferroviaria": lambda x: dict(
        title=f"Cártel de la seguridad del tren: 8 empresas y {x.fine}", h1=f"Las ocho empresas multadas por repartirse la seguridad del tren ganan el {x.act} de esos contratos",
        desc=f"Alstom, Siemens, Thales, Cobra, Nokia, CAF y Bombardier: {x.fine} de multa en {x.year} por repartirse los contratos de señalización de ADIF.",
        dek=f"La CNMC les impuso {x.fine} en {x.month} por repartirse los contratos de señalización y comunicaciones de ADIF entre 2002 y 2017. Su página no muestra ninguna sentencia sobre esas multas."),
    "conservacion-carreteras": lambda x: dict(
        title=f"Cártel de conservación de carreteras: 12 empresas y {x.fine}", h1="Doce empresas se llevaron 71 de los 101 concursos para conservar las carreteras del Estado",
        desc=f"API Movilidad, Matinsa, Alvac, Copasa, Ferroser, Sacyr y otras seis: {x.fine} de multa por coordinar sus rebajas con una bolsa de puntos, y lo que ganan ahora.",
        dek=f"La CNMC las multó en {x.month} con {x.fine} por coordinar las rebajas de sus ofertas. Desde 2024, ellas y las uniones temporales en las que están han ganado el {x.both} de lo que el mismo organismo paga por conservar carreteras."),
    "consultoras": lambda x: dict(
        title=f"Cártel de las consultoras: {num(x.k('confirmada'))} de {num(x.n)} multas confirmadas", h1=f"Las consultoras que se pedían ofertas ficticias: {num(x.k('confirmada'))} de {num(x.n)} multas, confirmadas",
        desc=f"Deloitte, PwC, Idom, KPMG y otras: {x.fine} de multa por pasarse ofertas de relleno para contratos públicos pequeños, y las sentencias de {x.c['last'][:4]}.",
        dek=f"Invitadas al mismo contrato, unas presentaban propuestas de relleno para que ganara la que ya estaba acordada. La CNMC las multó en {x.month} con {x.fine}. Las sentencias han llegado en el verano de {x.c['last'][:4]}."),
    "radiofarmacos": lambda x: dict(
        title=f"Cártel de los radiofármacos: 2 fabricantes y {x.fine}", h1=f"Los dos fabricantes multados por repartirse los hospitales ganan el {x.act} del dinero público en radiofármacos",
        desc=f"Advanced Accelerator Applications y Curium: {x.fine} de multa por repartirse por zonas los hospitales que compran el producto de las pruebas PET.",
        dek=f"Fabrican el producto que se usa en las pruebas PET para diagnosticar el cáncer. La CNMC los multó en {x.month} con {x.fine} por repartirse a los clientes. Su página no muestra ninguna sentencia."),
    "transporte-escolar-navarra": lambda x: dict(
        title=f"Autobuses escolares de Navarra: {num(x.k('anulada'))} de {num(x.n)} multas anuladas", h1=f"Anuladas {num(x.k('anulada'))} de las {num(x.n)} multas por repartirse los autobuses escolares de Navarra",
        desc=f"La CNMC multó con {x.fine} a las empresas de autobuses y a su asociación. La Audiencia Nacional las anuló porque la decisión llegó fuera de plazo.",
        dek="No fue porque los jueces negaran el reparto. La CNMC corrigió su decisión en abril de 2021 y la Audiencia Nacional entendió que así había terminado fuera de plazo."),
    "transporte-escolar-murcia": lambda x: dict(
        title=f"Autobuses escolares de Murcia: {num(x.k('anulada'))} de {num(x.n)} multas anuladas", h1=f"Autobuses escolares de Murcia: {num(x.k('anulada'))} multas anuladas y {num(x.k('confirmada'))} confirmadas",
        desc=f"La CNMC multó en {x.year} con {x.fine} a las empresas de autobuses por repartirse las rutas escolares. Qué dijo la Audiencia Nacional de cada una.",
        dek=f"La CNMC multó en {x.month} con {x.fine} a empresas y asociaciones por repartirse las rutas. En noviembre de 2024 la Audiencia Nacional anuló la mitad de las multas: no veía probado que esas empresas participaran en un plan común."),
    "electrificacion-ferroviaria": lambda x: dict(
        title=f"Cártel de la electrificación del tren: {x.fine} en multas", h1=f"Al menos 24 concursos del AVE repartidos, con 1.109 millones de presupuesto, y {x.fine} en multas",
        desc=f"Cobra, Elecnor, Siemens, SEMI, Inabensa y otras, multadas por repartirse la electrificación del tren. {num(x.k('confirmada') + x.k('rebajada'))} multas siguen en pie, {num(x.k('rebajada'))} de ellas rebajadas.",
        dek=f"La CNMC multó a quince empresas por repartirse los contratos de Renfe y ADIF para electrificar las vías. En {fecha(x.c['last'][:7])}, la Audiencia Nacional confirmó {x.w('confirmada')} multas, rebajó {x.w('rebajada')} y anuló {x.w('anulada')}. Alstom no paga: contó el pacto a la CNMC."),
    "residuos-hospitales-baleares": lambda x: dict(
        title="Residuos de hospitales en Baleares: las dos multas, anuladas", h1="Anuladas las dos multas por los residuos de hospitales en Baleares: la CNMC se pasó de plazo",
        desc=f"La CNMC multó con {x.fine} a dos empresas por repartirse clientes en Baleares. La Audiencia Nacional anuló las multas porque el procedimiento caducó.",
        dek=f"Sumaban {x.fine}. La Audiencia Nacional las anuló porque el procedimiento había superado el plazo máximo que marca la ley."),
    "informatica": lambda x: dict(
        title="Cártel informático de Hacienda, el SEPE y la Seguridad Social", h1=f"{cap(x.w('confirmada'))} multas confirmadas por repartirse la informática de Hacienda, el SEPE y la Seguridad Social",
        desc=f"Indra, Software AG, Atos, IBM, Everis, Accenture y otras: {x.fine} de multa por repartirse contratos informáticos del Estado, y qué dijo el Supremo.",
        dek=f"La CNMC multó en {x.month} con {x.fine} a once tecnológicas. El Supremo confirmó la mayor, la de Indra, en mayo de 2026. En junio ordenó volver a juzgar la de Connectis, que la Audiencia Nacional había anulado."),
    "publicidad-institucional": lambda x: dict(
        title=f"Cártel de la publicidad institucional: {x.fine} de multa", h1=f"Cuatro agencias, {x.fine} de multa por repartirse las campañas de publicidad del Gobierno",
        desc=f"Carat, Inteligencia y Media, Media Sapiens y Persuade: {x.fine} por compartir información para repartirse las campañas de la Administración del Estado.",
        dek=f"Eran las agencias elegidas para competir por cada campaña y compartían información para repartírselas. La Audiencia Nacional se pronunció en {fecha(x.c['last'][:7])}; en una de las multas, la sentencia y la página de la CNMC no coinciden del todo."),
    "transporte-escolar-baleares": lambda x: dict(
        title=f"Autobuses escolares de Baleares: {num(x.k('devuelta'))} multas vuelven al juez", h1=f"El Supremo revoca la anulación de {num(x.k('devuelta'))} de las {num(x.n)} multas por los autobuses escolares de Baleares",
        desc=f"La CNMC multó con {x.fine} por fijar precios y repartirse las rutas escolares. La Audiencia Nacional anuló casi todas las multas y el Supremo las ha devuelto.",
        dek=f"La CNMC multó en {x.month} con {x.fine} por pactar precios mínimos y repartirse las rutas. La Audiencia Nacional anuló casi todas las multas en 2022 y el Supremo ha ordenado que vuelva a decidir."),
    "transporte-fondos": lambda x: dict(
        title=f"Prosegur y Loomis: anuladas las multas de {x.fine}", h1=f"Anuladas las dos multas a Prosegur y Loomis por repartirse el transporte de dinero, que sumaban {x.fine}",
        desc=f"La CNMC las multó en {x.year} por repartirse contratos de empresas públicas, como el metro de Madrid, y de bancos. La Audiencia Nacional anuló las multas en {x.c['last'][:4]}.",
        dek="La CNMC veía un reparto en los contratos de Metro de Madrid, Correos, Renfe y otras empresas públicas, además de bancos y comercios. La Audiencia Nacional no vio probado que siguieran un plan común."),
    "mudanzas": lambda x: dict(
        title=f"Cártel de las mudanzas: 18 años y {num(x.k('confirmada'))} multas confirmadas", h1=f"Casi dieciocho años pactando mudanzas, la mayoría públicas: {num(x.k('confirmada'))} de {num(x.n)} multas, confirmadas",
        desc=f"{x.fine} de multa por pactar quién ganaba cada mudanza internacional mientras las demás daban presupuestos más caros. Qué dijeron los tribunales.",
        dek=f"Las que no iban a ganar daban un presupuesto más caro, de acompañamiento. La mayoría de los traslados los pagaban las administraciones. La CNMC las multó en {x.month} con {x.fine}."),
    "desvios-ferroviarios": lambda x: dict(
        title="Desvíos de tren: anuladas las cuatro multas de la CNMC", h1="Anuladas las cuatro multas por los desvíos de tren: las empresas necesitaban presentarse juntas",
        desc=f"La CNMC multó con {x.fine} a los cuatro fabricantes de desvíos por ir juntos a los concursos de ADIF. La Audiencia Nacional les dio la razón.",
        dek=f"Sumaban {x.fine}. La CNMC veía un pacto en la unión temporal de los cuatro fabricantes. La Audiencia Nacional entendió probado que necesitaban ir juntos para atender los pedidos de ADIF."),
    "construcciones-modulares": lambda x: dict(
        title=f"Cártel de las aulas prefabricadas: {x.fine} en multas", h1=f"El reparto de las aulas prefabricadas: {x.w('confirmada')} multas confirmadas por {x.fine}",
        desc=f"Dragados, Alquibalat, ABC Modular, Remsa y Alquibarsa: {x.fine} de multa por repartirse concursos de módulos prefabricados. Algeco lo contó y no paga.",
        dek=f"Se repartían concursos y clientes de módulos prefabricados, como las aulas provisionales de los colegios, y fijaban precios. {num1(100 * max(f['imposed'] for f in x.c['firms']) / x.c['imposed'])} de cada 100 euros de multa son de Dragados. Algeco no paga: contó el pacto."),
    "residuos": lambda x: dict(
        title=f"Multas a las empresas de basura: las {num(x.n)}, anuladas", h1=f"Anuladas las {num(x.n)} multas a las empresas de residuos, que sumaban {x.fine}",
        desc=f"La CNMC multó en {x.year} con {x.fine} a las empresas de residuos y a tres asociaciones. La Audiencia Nacional las anuló todas entre 2017 y 2018.",
        dek=f"Es la mayor anulación de todas. La CNMC las multó en {x.month} por repartirse clientes públicos y privados, y la Audiencia Nacional no vio probado que todas formaran parte de un mismo plan."),
    "rodamientos-renfe": lambda x: dict(
        title=f"Cártel de los rodamientos de Renfe: 3 fabricantes multados", h1=f"Siete años de reparto en los rodamientos de Renfe: {x.fine} en multas a tres fabricantes",
        desc="Schaeffler, SKF y NSK, multadas por repartirse los rodamientos de los trenes de Renfe y fijar los precios de 2004 a 2011. Las multas y lo que han ganado después.",
        dek=f"La CNMC multó en {x.month} a Schaeffler, SKF y NSK por repartirse los suministros y fijar los precios entre 2004 y 2011. Dos de las multas siguen igual después de pasar por los tribunales."),
    "sobres-electorales": lambda x: dict(
        title="Cártel de los sobres electorales: de 1977 a 2010", h1=f"Los concursos de los sobres para votar se repartieron desde 1977: la multa ha bajado de {num1(x.c['imposed'] / 1e6)} a {x.today}",
        desc="Tompla, Antalis y otros fabricantes de sobres, multados por repartirse los concursos electorales desde las primeras elecciones. Qué queda de la multa.",
        dek=f"El pacto empezó con las primeras elecciones de la democracia y duró 33 años. La CNC multó en {x.month} a los fabricantes; los tribunales obligaron a recalcular las multas."),
    "asfaltos-cantabria": lambda x: dict(
        title=f"Cártel del asfalto de Cantabria: 11 empresas y {x.fine}", h1=f"Trece años repartiéndose el asfalto de Cantabria: {x.fine} en multas, que hoy son {num1(sum(f['today'] or 0 for f in x.c['firms'] if f['stands']) / 1e6)}",
        desc="Once empresas multadas por repartirse los concursos de asfaltado de Cantabria de 1998 a 2011. Qué multa le queda a cada una y qué contratos públicos ganan hoy.",
        dek=f"La CNC multó en {x.month} a once empresas por repartirse los concursos de carreteras y calles entre 1998 y 2011. Los tribunales han rebajado {x.w('rebajada')} de las multas."),
    "asfaltos": lambda x: dict(
        title="Cártel del asfalto de León, Burgos y País Vasco", h1=f"Las multas por el asfalto de León, Burgos y País Vasco han bajado de {num1(x.c['imposed'] / 1e6)} a {x.today}",
        desc=f"Doce empresas multadas por repartirse el mercado del asfalto entre 2007 y 2009. {cap(x.w('anulada'))} multas acabaron anuladas y {x.w('rebajada')}, rebajadas.",
        dek=f"La CNC multó en {x.month} a doce empresas por repartirse el mercado. {cap(x.w('anulada'))} multas están anuladas, entre ellas las tres mayores, y {x.w('rebajada')}, rebajadas."),
    "licitaciones-carreteras": lambda x: dict(
        title=f"Cártel del asfaltado de 2009: {num(x.n)} empresas multadas", h1=f"Multa a {num(x.n)} empresas por pactar las rebajas de los concursos de asfaltado de 2009: {num(x.k('confirmada') + x.k('rebajada'))} siguen en pie",
        desc=f"Pavasal, Becsa, Extraco, Misturas y otras: {x.fine} de multa por acordar en reuniones cuánto bajar el precio en los concursos de carreteras de 2009.",
        dek=f"La CNC las multó en {x.month} con {x.fine} por acordar en reuniones cuánto bajar el precio en concursos del Estado y de las comunidades. La última sentencia es de {fecha(x.c['last'][:7])}, trece años después."),
    "residuos-sanitarios": lambda x: dict(
        title="Reparto de los residuos de hospitales: tres multas rebajadas", h1=f"Tres empresas multadas en 2010 por repartirse los hospitales ganan el {x.act} de los residuos sanitarios",
        desc=f"Consenur, Cespa e Interlun, multadas por repartirse los residuos de los hospitales públicos durante diez años. La multa bajó de {num1(x.c['imposed'] / 1e6)} a {x.today}.",
        dek=f"La CNC multó en {x.month} a cuatro empresas por repartirse los hospitales públicos. Los tribunales anularon una multa y rebajaron las otras tres, de {num1(x.c['by']['rebajada'][1] / 1e6)} a {x.today}."),
}


def ruling_cell(f: dict) -> str:
    """State of a fine and the rulings behind it, each with its official document."""
    links = " · ".join(link(url, f"{court}, {day(date)}") if url else esc(f"{court}, {day(date)}") for date, court, _, _, url in f["rulings"])
    end = {"si": "firme", "no": "no es firme", "no consta": "no consta si es firme"}.get(f["final"], "")
    note = f"<small>{esc(f['note'])}</small>" if f["note"] else ""
    return mark(f["status"]) + (f"<small>{links}{' · ' + end if end else ''}</small>" if links else "") + note


def firm_table(d: Data, c: dict) -> str:
    since = "desde 2024" if c["won"]["since"].endswith("-01-01") else f"desde {fecha(c['won']['since'][:7])}"
    any_won = c["won"]["nifs"] > 0
    changed = any(f["today"] not in (f["imposed"], 0) or (f["today"] == 0) != (f["imposed"] == 0) for f in c["firms"]) and set(c["by"]) != {"anulada"}
    rows, dash = [], False
    for f in sorted(c["firms"], key=lambda f: -f["imposed"]):
        t = d.money.get(f["nif"]) if f["stands"] else None
        dash = dash or not t
        row = [d.firm(f["name"], f["nif"]), ruling_cell(f), (eur(f["imposed"]), round(f["imposed"]))]
        if changed:
            row.append(("sin publicar" if f["today"] is None else eur(f["today"]), round(f["today"] or 0)))
        if any_won:
            row.append((eur(t["alone"]["money"]), round(t["alone"]["money"])) if t else ("–", -1))
        rows.append(row)
    less = [f for f in c["firms"] if f["gross"] > f["imposed"] and f["imposed"]]
    notes = [f"A {join([f['name'] for f in less])} se le{'s' if len(less) > 1 else ''} rebajó la multa por colaborar con la investigación: la tabla da la cifra ya rebajada." if less else "",
             f"Además hay {count(c['autonomos'], 'autónomo multado', 'autónomos multados')}, que no nombramos por ser {'un particular' if c['autonomos'] == 1 else 'particulares'}." if c["autonomos"] else "",
             "Un guion en el dinero: la multa no sigue en pie o no encontramos con seguridad contratos a su nombre." if any_won and dash else ""]
    head = ["Empresa", "Qué dicen los tribunales", ("Multa", "n")] + ([("Multa hoy", "n")] if changed else []) + ([(f"Ganado sola {since}", "n")] if any_won else [])
    return '<div class="big">' + table(head, rows, raw=(0, 1), limit_note=" ".join(n for n in notes if n)) + "</div>"


def indra(c: dict) -> bool:
    """Its defence contracts are most of the money of two cases that have nothing to do with defence: say it there."""
    return any(f["nif"] == INDRA and f["stands"] for f in c["firms"])


def won_section(d: Data, c: dict) -> str:
    w = c["won"]
    if not w["nifs"]:
        left = sum(f["stands"] for f in c["firms"])
        why = ("Las multas de este caso están anuladas, así que no miramos qué contratos han ganado estas empresas: para la ley no son empresas multadas por él." if set(c["by"]) == {"anulada"} else
               f"Quedan {count(left, 'multa', 'multas')} en pie y no encontramos con seguridad contratos a nombre de esas empresas desde 2024. De las que tienen la multa anulada{' o devuelta por el Supremo' if 'devuelta' in c['by'] else ''} no lo miramos.")
        return section("Por qué no contamos sus contratos", prose(why), id="contratos")
    since = "desde enero de 2024" if w["since"].endswith("-01-01") else f"desde la decisión, de {fecha(w['since'])}"
    a, j, act = w["all"]["alone"], w["all"]["joint"], w["act"]
    ok = sum(f["stands"] for f in c["firms"])
    many = w["nifs"] > 1
    who = f"las {count(w['nifs'], 'empresa', 'empresas')} con multa en pie" if w["nifs"] == ok else f"{num(w['nifs'])} de las {num(ok)} empresas con multa en pie" if many else f"una de las {num(ok)} empresas con multa en pie"
    if w["nifs"] == ok == 1:
        who = "la única empresa con multa en pie"
    paras = [f"{cap(since)}, {who} {'han' if many else 'ha'} ganado {'solas' if many else 'sola'} **{big_eur(a['money'])}** en {num(a['n'])} {'adjudicaciones' if a['n'] != 1 else 'adjudicación'} de todo tipo."
             + (f" De la{'s demás' if ok - w['nifs'] > 1 else ' otra'} no encontramos con seguridad contratos a su nombre." if w["nifs"] < ok else "")
             + (f" Indra pone {big_eur(d.money[INDRA]['alone']['money'])}: el {pct(100 * d.d['indra_defence']['money'] / d.money[INDRA]['alone']['money'], 0)} se lo adjudicó Defensa, que no aparece en este caso." if indra(c) else "")
             + (f" Las uniones temporales en las que aparece su nombre ganaron otros {big_eur(j['money'])}; no se publica qué parte toca a cada socia." if j["money"] >= 1000 else "")]
    total = act["alone"]["money"] + act["joint"]["money"]
    if total:
        paras.append(f"En {c['activity']}, la actividad del caso, son **{big_eur(act['alone']['money'])}**" + (f" solas y {big_eur(act['joint']['money'])} en uniones temporales" if act["joint"]["money"] >= 1000 else "")
                     + f": el {pct(100 * sum(part(c, 'act')))} del dinero público que se adjudicó en ella, entre {num(w['activity']['winners'])} ganadores.")
    else:
        paras.append(f"En {c['activity']}, la actividad del caso, no han ganado nada.")
    if "both" in w and w["both_total"]["money"]:
        both = w["both"]["alone"]["money"] + w["both"]["joint"]["money"]
        paras.append((f"Los mismos organismos del pacto ({c['same']}) les han adjudicado {big_eur(both)} en esa actividad: el {pct(100 * sum(part(c, 'both')))} de lo que adjudicaron, entre {num(w['both_total']['winners'])} ganadores.") if both else
                     f"Los mismos organismos del pacto ({c['same']}) no les han adjudicado nada en esa actividad.")
    paras.append(f"**¿Es legal?** Sí, mientras no haya una prohibición de contratar en vigor. Aquí la decisión fijó una: [qué se sabe de ella](#prohibicion). Que ganen mucho o poco no prueba que hayan vuelto a pactar." if c["ban"] == "fijada" else
                 f"**Es legal.** Una empresa multada puede ganar contratos mientras no tenga una [prohibición de contratar](/{BAN}) en vigor. Que gane mucho o poco no prueba que haya vuelto a pactar.")
    rows = [[(day(t["date"]), t["date"]), link(t["url"], tidy(t["title"])), d.buyer(t["buyer"], t["bnif"]), tidy(t["winner"], 90), (eur(t["money"]), round(t["money"]))] for t in w["top"]]
    top = '<div class="con">' + table(["Fecha", "Contrato", "Organismo", "Ganador", ("Importe, sin IVA", "n")], rows, raw=(1, 2), caption=f"Sus mayores contratos en {c['activity']}." if len(rows) > 1 else "") + "</div>" if rows else ""
    return section("Cuánto han ganado después en contratos públicos", prose(*paras), top, id="contratos")


def tidy(text: str, size: int = 150) -> str:
    """A title as published, without its HTML remains, cut at a word."""
    t = re.sub(r"\s+", " ", re.sub(r"&\w+;|<[^>]+>", " ", text or "")).strip(" .")
    return t if len(t) <= size else t[:size].rsplit(" ", 1)[0].rstrip(" ,.;:(") + "…"


def ban_text(d: Data, c: dict) -> str:
    law = d.d["law"]
    late = c["end"] >= d.d["ban"]["from"][:7]
    if c["ban"] == "fijada":
        t = "La decisión la fija: seis meses para Viajes El Corte Inglés, Nautalia y Ávoris, y tres para IAG7, en todo el territorio nacional. La de Viajes El Corte Inglés quedó suspendida en enero de 2026, con efecto desde el primer día. De las otras tres no hay ningún documento público que diga si llegó a estar en vigor."
    elif c["ban"] == "remitida":
        t = "La decisión la invoca y la envía a la Junta Consultiva de Contratación Pública del Estado para que se fije a qué contratos afecta y cuánto dura. Hacienda no publica a qué empresas se la ha puesto."
        if c["id"] == "electrificacion-ferroviaria":
            t += " Alstom y Siemens quedaron fuera de ella por haber colaborado con la investigación."
    elif c["ban"] == "mencionada":
        t = "La decisión habla de la prohibición de contratar, pero no la aplica."
    else:
        t = "La decisión no habla de ella."
    if not late:
        t += f" Según la CNMC, no alcanza a conductas que acabaron antes del {fecha(d.d['ban']['from'])}, como esta ([Comunicación 1/2023]({law['desde']['url']}))."
    bans = d.bans(c)
    return t + (f" Las listas que publican cinco comunidades sí recogen esto: {join(bans)}. [Todas las empresas con prohibición de contratar](/{LISTED})." if bans else f" Ninguna de estas empresas está en las [listas que publican cinco comunidades](/{LISTED})." if c["ban"] != "fijada" else "")


def steps(d: Data, c: dict) -> str:
    """The dates of a case, each with its document."""
    dates: dict[tuple, int] = {}
    urls: dict[tuple, str] = {}
    say = {"estimación": "da la razón a", "estimación parcial": "da la razón en parte a", "desestimación": "rechaza el recurso de"}
    for f in c["firms"]:
        before = ""
        for date, court, result, _, url in f["rulings"]:
            res = result.split("/")[0].lower()
            # Before the Audiencia Nacional the company is the one that appeals. Before the Supreme Court it may be the State.
            verb = say.get(res, res) if not court.startswith("Tribunal") or before == "desestimación" else "revoca la anulación de la multa a" if f["status"] == "devuelta" else "resuelve el recurso sobre la multa a"
            before = res
            key = (date, court, verb)
            dates[key] = dates.get(key, 0) + 1
            urls.setdefault(key, url)
    src = "según la decisión, hoy anulada" if set(c["by"]) == {"anulada"} else "según la decisión"
    items = [(c["start"], f"Empieza el pacto, {src}."), (c["end"], f"Acaba el pacto, {src}."), (c["date"], f"[Decisión con la multa]({safe(c['pdf'] or c['url'])}): {big_eur(c['imposed'])}.")]
    ruled = [(date, f"{'El ' if court.startswith('Tribunal') else 'La '}{court} {verb} {count(n, 'empresa', 'empresas')}." + (f" [Sentencia]({safe(urls[date, court, verb])})." if n == 1 and urls[date, court, verb] else "")) for (date, court, verb), n in sorted(dates.items())]
    if len(ruled) > 12:   # many small rulings: first and last of each court are enough, the table links every one
        by_court: dict[str, list[str]] = {}
        for (date, court, _), n in dates.items():
            by_court.setdefault(court, []).extend([date] * n)
        ruled = [(min(v), f"Primera de las {num(len(v))} sentencias {'del ' if k_.startswith('Tribunal') else 'de la '}{k_}. La última es del {fecha(max(v))}." if len(v) > 1 else f"{'El ' if k_.startswith('Tribunal') else 'La '}{k_} dicta una sentencia.") for k_, v in sorted(by_court.items(), key=lambda kv: min(kv[1]))]
    if c["ban"] == "fijada":
        ruled += [(a, t) for a, t, _ in d.d["ban"]["story"][1:]]
    if c["start"] == c["end"]:
        items = [(c["start"], f"{'Año' if len(c['start']) == 4 else 'Mes'} del pacto, {src}.")] + items[2:]
    return timeline(items + ruled)


def case_page(d: Data, c: dict) -> Page:
    x = X(c)
    copy, w = COPY[c["id"]](x), c["won"]
    gone = set(c["by"]) == {"anulada"}
    best = min(c["by"], key=lambda k: (-c["by"][k][0], list(STATE).index(k)))
    n = c["by"][best][0]
    verdict = "Sin sentencias" if best == "sin_sentencia" and n == x.n else f"{num(n)} de {num(x.n)}"
    courts = sorted({court for f in c["firms"] for _, court, res, _, _ in f["rulings"] if res.lower().startswith("estimación")})
    note = ("la página de la CNMC no muestra ninguna sobre las multas; " + ("en 2022 contó que el cobro de algunas estaba suspendido" if c["id"] == "constructoras" else "no dice si hay recurso")) if verdict == "Sin sentencias" else f"todas, por la {join(courts)}" if gone else tally(c)
    told = "según la decisión, hoy anulada" if gone else "según la decisión"
    span_ = "un año o menos" if c["length"] <= 1 else f"{num1(c['length'])} años"
    top_tiles = [("Multa anulada" if gone else "Multa", x.fine, f"a {count(x.n, 'empresa', 'empresas')}, el {fecha(c['date'])}"), ("Qué dicen los tribunales" if verdict == "Sin sentencias" else f"Multas {STATE[best][2]}", verdict, note),
             ("Duró el pacto", cap(span_), f"de {c['start'][:4]} a {c['end'][:4]}, {told}" if c["start"][:4] != c["end"][:4] else f"en {c['start'][:4]}, {told}")]
    top_tiles.append(("Ganado en contratos después", x.won, f"en {x.won_n} adjudicaciones a las empresas con multa en pie, {'desde enero de 2024' if w['since'].endswith('-01-01') else 'desde la decisión'}{'; el ' + pct(100 * d.money[INDRA]['alone']['money'] / w['all']['alone']['money'], 0) + ' es de Indra, casi todo de Defensa' if indra(c) else ''}") if w["nifs"] else
                 ("Hasta la última sentencia", f"{num1(c['court_lag'])} años", f"desde la multa; es de {fecha(c['last'][:7])}"))
    what = ([] if not gone else ["Esto es lo que decía la CNMC, en una decisión que los tribunales han anulado:"]) + [c["what"]]
    doc = (f"Decisión {c['number']}", c["pdf"] or c["url"])
    label = lambda t: "Lo que declaraba" if gone and t == "lo que declara" else cap(t)  # noqa: E731
    said = (f"<p>{esc(label(c['quotes'][0][0]))}:</p>{quote(c['quotes'][0][1], *doc)}" if len(c["quotes"]) == 1 else
            f"<p>Con sus palabras ({link(doc[1], 'texto completo')}):</p>" + '<ul class="said">' + "".join(f"<li><b>{esc(label(what_))}.</b> «{esc(q)}»</li>" for what_, q in c["quotes"]) + "</ul>") if c["quotes"] else ""
    not_cartel = "" if c["cartel"] or c["id"] == "constructoras" else "La decisión no usa la palabra «cártel»."
    body = [tiles(top_tiles), section("Qué dice la decisión", prose(*what), said, bullets(c["extra"]) if c["extra"] else "", prose(not_cartel) if not_cartel else "",
                                  prose(f"Organismos afectados: {c['buyers'][0].lower() + c['buyers'][1:] if c['buyers'].startswith(('Administraciones', 'Sobre', 'Organismos', 'Servicios', 'Ayuntamientos', 'Hospitales', 'Ministerios')) else c['buyers']}."), id="que-paso")]
    if c["id"] == "constructoras":
        s = d.d["law"]["suspension"]
        body.append(section("¿Están pagadas las multas?", prose(f"No se sabe. En diciembre de 2022 la CNMC contó que la Audiencia Nacional estaba suspendiendo el cobro de algunas mientras decide si son legales. Suspender no es anular:"), quote(s["quote"], s["where"], s["url"]), id="cobro"))
    mixed = [i for i, g in enumerate(grouped(c["by"], 0)) if g]
    only = lambda k_: [grouped(c["by"], k_)[i] for i in mixed]  # noqa: E731
    bar = figure("resultado", f"De {num(x.n)} multas, {tally(c)}", stacked([(f"Las {num(x.n)} multas", only(0)), (f"El dinero: {x.fine}", only(1))], [GROUPS[i][0] for i in mixed], [COLORS[i] for i in mixed], lambda v: pct(v, 0)), source=d.src(False)) if len(mixed) > 1 and x.n >= 10 else ""
    body.append(section("Las empresas, sus multas y qué dicen los tribunales", bar, firm_table(d, c), id="empresas"))
    if c["why_plain"]:
        body.append(section("Por qué se anularon", prose(c["why_plain"]), quote(c["why"], "Audiencia Nacional", c["why_url"]) if c["why"] else "", id="motivo"))
    body += [won_section(d, c), section("¿Tienen prohibido contratar?", prose(ban_text(d, c), f"[Cómo funciona la prohibición de contratar](/{BAN})."), id="prohibicion") if not gone else "", section("Fechas", steps(d, c), id="fechas")]
    i = d.cases.index(c)
    same = [o for o in d.cases if o["page"] and o is not c and (words(o["activity"]) & words(c["activity"]) or {f["nif"] for f in o["firms"] if f["nif"]} & {f["nif"] for f in c["firms"] if f["nif"]})]
    near = [o for o in d.cases[i + 1:] + d.cases[:i] if o["page"] and o not in same]
    more = (same + near)[:3]
    body.append(section("Otros casos", '<ul class="cards">' + "".join(f"<li>{link(d.url(o), o['name'])}<p>{esc(COPY[o['id']](X(o))['h1'])}.</p></li>" for o in more) + "</ul>", prose(f"[Los {num(len(d.cases))} casos](/{BASE})"), id="otros"))
    pages_ = [("CNMC, página del expediente " + c["number"], c["url"], f"empresas, fechas y documentos, descargada el {fecha(c['seen'])}")] + ([("CNMC, vigilancia del expediente", c["follow"], "sentencias por empresa")] if c["follow"] else []) + ([("Decisión del Consejo", c["pdf"], f"del {fecha(c['date'])}")] if c["pdf"] else [])
    if w["nifs"]:
        pages_.append(("Plataforma de Contratación del Sector Público", PLACSP, f"adjudicaciones {d.span}, sin IVA, descargadas el {fecha(d.read)}"))
    body.append(section("Fuentes", sources(pages_), prose(f"Para descargar: [las multas de todos los casos]({CSV}multas.csv) y [sus sentencias]({CSV}sentencias.csv). [Cómo se han contado los contratos y qué no dicen estos datos](/{BASE}#limites)."), id="fuentes"))
    return done(Page(path=f"{BASE}{c['id']}/", title=copy["title"], description=copy["desc"], h1=copy["h1"], dek=copy["dek"], crumb=c["name"], eyebrow=f"Expediente {c['number']} de la CNMC" if c["date"] >= "2013-10-07" else f"Expediente {c['number']} de la CNC, hoy CNMC",
                     body="".join(body), kind="article", published=PUBLISHED, modified=d.d["asof"], crumbs=crumbs(), style=STYLE))


# --- entry points -----------------------------------------------------------------------------------------------------

def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    j, m, b = d.d, d.d["money"], d.d["ban"]
    return [{"big": f"{num(m['alone']['money'] / 1e6)} millones €", "text": f"han ganado en contratos desde 2024 empresas multadas por pactar concursos públicos. Los tribunales han anulado {num(d.n('anulada'))} de las {num(j['fines'])} multas.", "href": f"/{BASE}"},
            {"big": f"{num(b['counts']['fijada'])} de {num(len(d.cases))}", "text": "decisiones por pactar concursos públicos fija la prohibición de contratar a las empresas multadas.", "href": f"/{BAN}"},
            {"big": big_eur(d.by["constructoras"]["imposed"]), "text": "de multa a seis constructoras en 2022 y ninguna sentencia publicada sobre ella.", "href": d.url(d.by["constructoras"])}]


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    yield ban_page(d)
    for c in d.cases:
        if c["page"]:
            yield case_page(d, c)
