"""/deberes-incumplidos/: legal duties with a deadline or a limit, who misses them, by how much and since when.

Hub (region x duty table and scoreboard), nine articles and one dependency page per region. Everything comes from
data/deberes.json and datos/deberes/*.csv, written by etl/integridad_es/deberes_build.py. Numbers in the copy are
computed here, never typed; tests/test_integridad_deberes.py checks the ones a reader is most likely to quote.
"""
from __future__ import annotations

import csv
import datetime as dt
import re
import statistics as st
from collections import Counter

import kit
from kit import Page, bars, big_eur, bullets, callout, cap, esc, eur, fecha, figure, join, legend, link, md, num, num1, pct, prose, section, slug, stats, table

BASE = "deberes-incumplidos/"
HUB = "/" + BASE
PUBLISHED = "2026-12-23"
HOT, BLUE, ORANGE, GREEN, GREY = "#d84a32", kit.SERIES[0], kit.SERIES[1], kit.SERIES[2], kit.MUTED
CSV = "/datos/deberes/"
BOE = "https://www.boe.es/buscar/act.php?id="
DOC = "https://www.boe.es/buscar/doc.php?id="
LAW = {   # every legal text the pages quote; deberes_build.py checks the wording against the version in force
    "dependencia": ("BOE-A-2006-21990#dfprimera", "Ley 39/2006, disposición final primera"),
    "ley4": ("BOE-A-2026-20528", "Ley 4/2026"), "rdl36": ("BOE-A-2026-23605", "Real Decreto-ley 36/2026"),
    "operaciones": ("BOE-A-2011-14190#an", "Real Decreto 1039/2011, anexo"),
    "estabilidad": ("BOE-A-2012-5730#a4", "Ley Orgánica 2/2012, artículo 4"), "regla": ("BOE-A-2012-5730#a12", "Ley Orgánica 2/2012, artículo 12"),
    "pmp": ("BOE-A-2014-8132#a5", "Real Decreto 635/2014, artículo 5"), "lcsp": ("BOE-A-2017-12902#a1-110", "Ley de Contratos, artículo 198"),
    "presupuesto": ("BOE-A-1978-31229#a134", "Constitución, artículo 134"), "lofca": ("BOE-A-1980-21166#avigesimoprimero", "Ley Orgánica 8/1980, artículo 21"),
    "inversion": ("BOE-A-2003-21614#a135", "Ley General Presupuestaria, artículo 135"), "transparencia": ("BOE-A-2013-12887#a20", "Ley 19/2013, artículo 20"),
    "temporalidad": ("BOE-A-2021-21651#a2", "Ley 20/2021, artículo 2"), "tc": ("BOE-A-1978-31229#a159", "Constitución, artículo 159"),
    "cgpj": ("BOE-A-1978-31229#a122", "Constitución, artículo 122"), "defensor": ("BOE-A-1981-10325#asegundo", "Ley Orgánica 3/1981, artículo 2"),
    "cuentas": ("BOE-A-1982-11584#atreinta", "Ley Orgánica 2/1982, artículo 30"), "rtve": ("BOE-A-2006-9958#a12", "Ley 17/2006, artículo 12"),
    "tc17": ("BOE-A-1979-23709#adiecisiete", "Ley Orgánica 2/1979, artículo 17"), "defensor5": ("BOE-A-1981-10325#aquinto", "Ley Orgánica 3/1981, artículo 5"),
    "gobierno": ("BOE-A-1997-25336#a21", "Ley 50/1997, artículo 21"),
}
INFR = "https://ec.europa.eu/implementing-eu-law/search-infringement-decisions/"
TFEU = "https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:12016E260"
STYLE = """.mx{table-layout:fixed;width:100%;min-width:0;font-size:.92rem}.mx th,.mx td{text-align:right;padding:6px 9px;border-bottom:2px solid #fff;font-variant-numeric:tabular-nums}.mx th:first-child,.mx td:first-child{text-align:left;width:19%}
.mx thead th{border:0;vertical-align:bottom}.mx thead small{display:block;font-weight:400;color:var(--mute)}.mx .g{background:#e3f1eb;color:#0b5a45}.mx .b{background:#fbe3de;color:#8c2b1b;font-weight:700}.mx .bb{background:#c23b24;color:#fff;font-weight:700}.mx .x{color:var(--mute)}
.key{display:flex;flex-wrap:wrap;gap:4px 16px;list-style:none;margin:6px 0 10px;padding:0;font-size:.86rem;color:var(--ink2)}.key i{display:inline-block;width:16px;height:12px;border-radius:3px;margin-right:6px}
.sb td{font-size:.92rem}.sb td:first-child{font-weight:700;min-width:9rem}.sb td b{font-size:1.02rem}.sb .tag{font-size:.74rem}
.yg{margin:10px 0}.yg>div{display:grid;grid-template-columns:minmax(86px,15%) repeat(var(--n),1fr);gap:2px;margin-bottom:2px;align-items:center;font-size:.88rem}.yg i{height:26px;border-radius:3px;font:600 .74rem/26px var(--sans);text-align:center;overflow:hidden}.yg .hd i{color:var(--mute);font-weight:400}
.yg .st{display:grid;height:auto;gap:2px;margin-bottom:10px;font-weight:700}.yg .st i{padding:0;border-radius:3px;font:600 .74rem/26px var(--sans)}.k0{background:#e3f1eb;color:#0b5a45}.k1{background:#fadfd8;color:#8c2b1b}.k2{background:#ee9a85;color:#17191f}.k3{background:#c23b24;color:#fff}
.gb{fill:#f2f4f1}.gl{font-size:11.5px;fill:var(--mute)}.bk{stroke:var(--ink2);stroke-width:1.2;stroke-dasharray:2 3}
.chart .pl,.chart .rl{paint-order:stroke;stroke:#fff;stroke-width:3.5px;stroke-linejoin:round}.hasref .bt b{position:relative;z-index:1;background:#fff;padding:0 3px}.fig>.key{max-width:var(--m);margin-left:auto;margin-right:auto}.full .ts{max-height:none}.ts th{white-space:normal}.nw{white-space:nowrap}td small{color:var(--mute)}
.dt s{position:absolute;top:-5px;bottom:-5px;border-left:1.5px dashed var(--ink2)}.dumb.gantt li{grid-template-columns:minmax(120px,25%) 1fr}.gt{position:relative;height:20px;display:block}.gt u{position:absolute;top:4px;height:12px;background:#c9d6d0;border-radius:2px}.gt i{position:absolute;top:0;height:20px;background:var(--hot);border-radius:2px;min-width:2px}.gt em{position:absolute;font:400 .74rem var(--sans);color:var(--mute);transform:translateX(-50%)}
@media(max-width:560px){.mx{font-size:.82rem}.mx th,.mx td{padding:5px 4px}.mx th:first-child,.mx td:first-child{width:29%;overflow-wrap:anywhere}.mx thead th:not(:first-child){writing-mode:vertical-rl;transform:rotate(180deg);text-align:left;height:9.2rem;box-shadow:none;position:static;font-size:.76rem;padding:4px 2px}
.sb,.sb tbody,.sb tr,.sb td{display:block}.sb thead{display:none}.sb tr{background:var(--tile);border-radius:10px;padding:12px 14px;margin-bottom:10px}.sb td{border:0;padding:3px 0}.sb td[data-h]::before{content:attr(data-h) ": ";color:var(--mute)}.sb td:first-child{font-size:1.04rem}
.yg>div{grid-template-columns:84px repeat(var(--n),1fr);gap:1px;font-size:.76rem;line-height:1.15}.yg i,.yg .st i{height:20px;line-height:20px;font-size:0;border-radius:2px}.yg .hd i{font-size:.58rem;overflow:visible}.dumb.gantt li{grid-template-columns:38% 1fr}}
@media(max-width:560px){.mx thead a{text-decoration:none}.ts caption{max-width:calc(100vw - 34px)}.ts th,.ts td{padding-left:5px;padding-right:5px}.ts th:first-child,.ts td:first-child{padding-left:0}.wide table{min-width:46rem}.checks li{grid-template-columns:1fr;justify-items:start}.checks p{grid-column:1}}"""


def wide(tab: str, cls: str = "wide") -> str:
    """A table with columns of text: on a phone it scrolls sideways instead of squeezing them."""
    return f'<div class="{cls}">{tab}</div>'


# --- data -------------------------------------------------------------------------------------------------------------

class Data:
    def __init__(self, ctx):
        self.j = ctx.data("deberes.json")
        n, slow, *_ = ctx.data("subvenciones/nacional.json")["all"]["late"]
        self.grants_late = 100 * slow / n
        self.today, self.names = self.j["today"], self.j["names"]
        with ctx.public("datos/deberes/fuentes.csv").open(encoding="utf-8", newline="") as fh:
            self.files = {r["archivo"]: r for r in csv.DictReader(fh)}
        self.gov = self.j["budgets"]["governments"]
        self.dep, self.inf, self.pay, self.bud = (self.j[k] for k in ("dependency", "infringements", "payment", "budgets"))
        self.cell: dict = {}
        self.limit: dict = {}
        for c, duty, value, _, limit, _ in self.j["matrix"]:
            self.cell.setdefault(duty, {})[c] = value
            self.limit[duty] = limit
        self.es = next(s for s in self.inf["states"] if s["ms"] == "ES")

    def name(self, c: str) -> str:
        return {"ES": "España", "CM": "Ceuta y Melilla"}.get(c) or self.names[c]

    def the(self, c: str) -> str:
        return in_(self.name(c))

    def all(self, codes) -> str:
        """Regions listed inside a sentence."""
        return join([self.the(c) for c in codes])

    def url(self, raw: str) -> str:
        return self.files[raw]["direccion"]

    def src(self, raw: str, label: str) -> str:
        """Inline source: the exact official file and the day it was downloaded."""
        return f"[{label}]({self.url(raw)}), descargado el {fecha(self.files[raw]['descargado'][:10])}"

    def miss(self, duty: str) -> list[str]:
        """Regions past the limit of a duty, worst first."""
        t = self.cell[duty]
        return sorted((c for c, v in t.items() if v is not None and v > self.limit[duty]), key=lambda c: -t[c])


def law(key: str, label: str = "") -> str:
    i, name = LAW[key]
    return f"[{label or name}]({BOE}{i})"


def in_(name: str) -> str:
    """Region inside a sentence: two of them carry an article."""
    return {"País Vasco": "el País Vasco", "Comunitat Valenciana": "la Comunitat Valenciana"}.get(name, name)


def dec(v: float) -> str:
    """Always one decimal, for numbers read in a column or side by side."""
    return num(v, 1)


def days1(v: float) -> str:
    return f"{dec(v)} días"


def of_(name: str) -> str:
    return "del País Vasco" if name == "País Vasco" else f"de {in_(name)}"


def when(cut: str) -> float:
    """2026-11 -> 2026 + 10/12, the axis the shared tooltip reads as "2026, mes 11"."""
    y, m = cut.split("-")
    return int(y) + (int(m) - 1) / 12


def quarter(q: str) -> float:
    return int(q[:4]) + (int(q[-1]) - 1) / 4


def iso_x(iso: str) -> float:
    d = dt.date.fromisoformat(iso)
    return d.year + (d.timetuple().tm_yday - 1) / 365.25


def after(iso: str, days: float) -> str:
    return fecha((dt.date.fromisoformat(iso) + dt.timedelta(round(days))).isoformat())


def legal(iso: str, months: int) -> str:
    """Last day of a term counted in months: the same day of the month, or the last one if there is none."""
    y, m, day = (int(x) for x in iso.split("-"))
    m += months
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    end = (dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(1)).day
    return fecha(f"{y}-{m:02d}-{min(day, end):02d}")


def surname(g: dict) -> str:
    return g["president"].split()[-1]


def short(cut: str) -> str:
    """2018-03 -> mar. 2018, for narrow tables."""
    return f"{kit.MONTHS[int(cut[5:7]) - 1][:3]}. {cut[:4]}"


def readable(text: str) -> str:
    """Dates inside a sentence: 2026-11-11, 5-10-2026 and 13-02-2019 -> 11 de noviembre de 2026..."""
    text = re.sub(r"\b(\d{4})-(\d\d)-(\d\d)\b", lambda m: fecha(m[0]), text)
    return re.sub(r"\b(\d{1,2})-(\d{1,2})-(\d{4})\b", lambda m: fecha(f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"), text)


# --- charts this section adds to the kit ------------------------------------------------------------------------------

def timeline(series: list[dict], fmt=num, *, govs: list[dict] | None = None, refs: list[tuple] = (), breaks: list[tuple[float, str]] = (), at: float = 0) -> str:
    """kit.lines plus grey bands with who was in office, dashed marks where the count changes, and more than one limit.

    series: {name, color, points: [(x, y or None)], muted?}; refs: (label, value[, from x]). Zero-based axis.
    at: where a whole-year x stands inside its year (0.5 for yearly totals, 1 for the last day), so that the bands match."""
    xs = sorted({x for s in series for x, _ in s["points"]})
    x0, x1 = xs[0], xs[-1]
    hi = max([y for s in series for _, y in s["points"] if y is not None] + [r[1] for r in refs]) * 1.08
    ticks = kit.nice_ticks(0, hi, 5)
    hi = max(hi, ticks[-1])

    def one(w: int, h: int, cls: str, max_x: int) -> str:
        wide = w > 500
        left, top, bottom = 10 + 7 * max(len(fmt(t)) for t in ticks), 34 if govs else 16, 26
        right = min(190, 18 + 7 * max(len(s["name"]) for s in series)) if wide else 12
        px = lambda x: left + (x - x0) / ((x1 - x0) or 1) * (w - left - right)  # noqa: E731
        py = lambda y: h - bottom - y / hi * (h - top - bottom)  # noqa: E731
        o = [f'<svg class="{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(join([s["name"] for s in series]))}">']
        for k, g in enumerate(govs or []):
            a, b = max(iso_x(g["start"]) - at, x0), min(iso_x(g["end"]) - at if g["end"] else x1, x1)
            if b <= a:
                continue
            if k % 2:
                o.append(f'<rect class="gb" x="{px(a):.1f}" y="14" width="{px(b) - px(a):.1f}" height="{h - bottom - 14}"/>')
            if px(b) - px(a) > 6.4 * len(surname(g)):
                o.append(f'<text class="gl" x="{(px(a) + px(b)) / 2:.1f}" y="26" text-anchor="middle">{esc(surname(g))}</text>')
        for t in ticks:
            o.append(f'<line class="gr" x1="{left}" x2="{w - right}" y1="{py(t):.1f}" y2="{py(t):.1f}"/><text class="tk" x="{left - 6}" y="{py(t) + 4:.1f}" text-anchor="end">{esc(fmt(t))}</text>')
        years = [y for y in range(int(x0) + (x0 > int(x0)), int(x1) + 1)]
        step = -(-len(years) // max_x)
        for y in years[::step]:
            o.append(f'<text class="tk" x="{px(y):.1f}" y="{h - 8}" text-anchor="middle">{y}</text>')
        for x, label in breaks:
            end = px(x) > left + (w - left - right) * .55
            o.append(f'<line class="bk" x1="{px(x):.1f}" x2="{px(x):.1f}" y1="{top}" y2="{h - bottom}"/><text class="rl" x="{px(x) + (-6 if end else 6):.1f}" y="{top + 12}"{" text-anchor=\"end\"" if end else ""}>{esc(label)}</text>')
        ends = []
        for s in series:
            col, seg = s.get("color") or GREY, []
            for x, y in s["points"] + [(None, None)]:
                if y is None:
                    if len(seg) > 1:
                        o.append(f'<polyline class="ln{" mu" if s.get("muted") else ""}" stroke="{col}" points="{" ".join(seg)}"/>')
                    seg = []
                else:
                    seg.append(f"{px(x):.1f},{py(y):.1f}")
            x, y = [p for p in s["points"] if p[1] is not None][-1]
            o.append(f'<circle class="end" cx="{px(x):.1f}" cy="{py(y):.1f}" r="4" fill="{col}"/>')
            ends.append([py(y), s["name"], px(x)])
        for r in refs:   # last, so that its label stays on top of the lines
            a = px(max(r[2], x0)) if len(r) > 2 else left
            far = a > left + 40
            o.append(f'<line class="rf" x1="{a:.1f}" x2="{w - right}" y1="{py(r[1]):.1f}" y2="{py(r[1]):.1f}"/><text class="rl" x="{w - right - 2 if far else left + 4}" y="{py(r[1]) - 6:.1f}"{" text-anchor=\"end\"" if far else ""}>{esc(r[0])}</text>')
        if wide:
            ends.sort()
            for i in range(1, len(ends)):
                ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
            o += [f'<text class="el" x="{x + 9:.1f}" y="{y + 4:.1f}">{esc(n)}</text>' for y, n, x in ends]
        return "".join(o) + "</svg>"

    look = [dict(s["points"]) for s in series]
    data = {"x": [round(x, 4) for x in xs], "s": [{"n": s["name"], "c": s.get("color") or GREY} for s in series], "t": [[fmt(p[x]) if p.get(x) is not None else "sin dato" for x in xs] for p in look]}
    key = legend([(s["name"], s.get("color") or GREY) for s in series]) if len(series) > 1 else ""
    blob = esc(kit.json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return f'{key}<div class="chart" data-line="{blob}">{one(1100, 430, "w", 16)}{one(380, 300, "p", 6)}</div>'


def dumb(rows: list[tuple], a: str, b: str, fmt=num, *, refs: list[tuple[str, float]] = (), ca: str = GREY, cb: str = BLUE, top: float | None = None) -> str:
    """kit.dumbbell with dashed limits. rows: (label, value a, value b[, href]). A label with a comma already says its value: "límite legal, 30 días"."""
    top = top or max([max(r[1], r[2]) for r in rows] + [v for _, v in refs]) * 1.03
    marks = "".join(f'<s style="left:{100 * v / top:.1f}%"></s>' for _, v in refs)
    out = []
    for r in rows:
        lo, hi = sorted(r[1:3])
        name = link(r[3], r[0]) if len(r) > 3 else esc(r[0])
        out.append(f'<li><span class="bl">{name}</span><span class="dt" data-tip="{esc(r[0])}: {esc(a)} {esc(fmt(r[1]))}, {esc(b)} {esc(fmt(r[2]))}">{marks}'
                   f'<u style="left:{100 * lo / top:.1f}%;width:{100 * (hi - lo) / top:.1f}%"></u><i style="left:{100 * r[1] / top:.1f}%;background:{ca}"></i><i style="left:{100 * r[2] / top:.1f}%;background:{cb}"></i></span><b>{esc(fmt(r[2]))}</b></li>')
    note = f'<p class="refl">{"Líneas" if len(refs) > 1 else "Línea"} de puntos: {esc(join([n if "," in n else f"{n} ({fmt(v)})" for n, v in refs]))}.</p>' if refs else ""
    return legend([(a, ca), (b, cb)]) + f'<ul class="dumb">{"".join(out)}</ul>{note}'


def key(items: list[tuple[str, str]]) -> str:
    return '<ul class="key">' + "".join(f'<li><i class="{c}"></i>{esc(t)}</li>' for c, t in items) + "</ul>"


def signed(a: float, b: float, fmt) -> str:
    """Change from a to b with its sign; no sign when the shown figure is zero."""
    shown = fmt(abs(b - a))
    return shown if not re.search("[1-9]", shown) else ("+" if b > a else "−") + shown


def by_government(points: list[tuple[str, float]], govs: list[dict], fmt=num, *, what: str, change=None) -> str:
    """First and last value inside each term of office. points: (ISO date, value) in order."""
    rows = []
    for g in govs:
        inside = [(x, v) for x, v in points if x >= g["start"] and (not g["end"] or x < g["end"]) and v is not None]
        if len(inside) > 1:
            (a, va), (b, vb) = inside[0], inside[-1]
            rows.append([f"{esc(surname(g))} ({g['party']})<br><small>{short(a)} a {short(b)}</small>", fmt(va), fmt(vb), signed(va, vb, change or fmt)])
    return table(["Gobierno de España", ("Primer dato", "n"), ("Último", "n"), ("Cambio", "n")], rows, sort=False, raw=(0,),
                 caption=f"{what}, según quién presidía el Gobierno. Muestra qué pasó en cada etapa; no prueba quién lo causó.")


def bases(rows: list[tuple[str, float, float]], fmt=num, *, what: str, points: bool = False) -> str:
    """The same claim from several starting points: (label, value then, value now). points: the values are percentages, so the change is in points."""
    change = lambda a, b: signed(a, b, lambda v: f"{dec(v)} puntos") if points else signed(100, 100 * b / a, lambda v: pct(v, 0))  # noqa: E731
    return table(["Si se compara con", ("Entonces", "n"), ("Ahora", "n"), ("Cambio", "n")], [[cap(a), fmt(x), fmt(y), change(x, y)] for a, x, y in rows], sort=False, caption=what)


def downloads(files: list[tuple[str, str]]) -> str:
    return prose("Descargar los datos: " + " · ".join(f"[{t}]({CSV}{f})" for f, t in files) + f" · [todas las fuentes, con su huella]({CSV}fuentes.csv).")


def article(d: Data, path: str, *, title: str, h1: str, description: str, dek: str, crumb: str, body: list[str], faq: list[tuple[str, str]], files: list[tuple[str, str]], sources: list[tuple[str, str]],
            dataset: tuple[str, str], temporal: str, keywords: list[str], parents: list[tuple[str, str]] = (), links: list[tuple[str, str]] = ()) -> Page:
    q, fld = kit.faq(faq)
    p = Page(path=path, title=title, h1=h1, description=description, dek=dek, crumb=crumb, eyebrow="Deberes incumplidos · datos oficiales", crumbs=[("Deberes incumplidos", HUB), *parents] if path != BASE else [],
             links=list(links) or [("Todos los deberes", HUB), ("Descargar la tabla (CSV)", CSV + files[0][0])], style=STYLE, body="".join(body) + q, kind="article", published=PUBLISHED, modified=d.today, brand=len(title) <= 40)
    p.ld = [kit.article_ld(p), kit.dataset_ld(path, *dataset, [(CSV + f, "text/csv") for f, _ in files], sources, temporal=temporal, modified=d.today, keywords=keywords), fld]
    return p


# --- dependency -------------------------------------------------------------------------------------------------------

DEP = BASE + "lista-de-espera-dependencia/"
OLD, NEW = 180, 90   # days: six months until 11 November 2026, three months since then


def dep_facts(d: Data) -> dict:
    now, days = d.dep["now"], d.dep["days"]
    cuts = list(days)
    year = str(int(d.dep["cut"][:4]) - 1) + "-12"
    order = sorted(d.names, key=lambda c: -now[c]["days"])
    wait = {c: v["wait_grade"] + v["wait_benefit"] for c, v in now.items()}
    six = {c: v["over6_grade"] + v["over6_benefit"] for c, v in now.items()}
    # resolutions per year x mean days / 365 = people waiting at any moment, if the pace is steady
    guess = {c: v["graded_year"] * v["days_grade"] / 365 for c, v in now.items()}
    return {"now": now, "days": days, "cuts": cuts, "year": year, "order": order, "wait": wait, "six": six, "guess": guess, "es": now["ES"], "dead": {c: v[d.dep["cut"][:4]] for c, v in d.dep["deaths"].items()}}


JOINT = ("01", "02", "03", "05", "07", "13", "16")   # regions that usually decide the grade and the benefit together, says the institute's own note


def dep_source(d: Data) -> str:
    return d.src(f"imserso/saad-{d.dep['cut']}.xlsx", "IMSERSO, estadística mensual del sistema de dependencia")


def dependency(d: Data) -> Page:
    f = dep_facts(d)
    now, es, order, year, wait, six = f["now"], f["es"], f["order"], f["year"], f["wait"], f["six"]
    prev, cut = f["days"][year], d.dep["cut"]
    worst, best = order[0], order[-1]
    over = [c for c in order if now[c]["days"] > OLD]
    down = [c for c in order if now[c]["days"] < prev[c][2] - 1]
    up = [c for c in order if now[c]["days"] > prev[c][2] + 1]
    first = f["cuts"][0]
    dead = f["dead"]["ES"]
    tiles = [
        ("Días desde la solicitud", num(es["days"]), f"media de los doce meses hasta {fecha(cut)}; en {fecha(year)} eran {num(prev['ES'][2])}"),
        ("Personas en espera", num(wait["ES"]), f"{num(es['wait_grade'])} sin valorar y {num(es['wait_benefit'])} con derecho y sin prestación asignada"),
        ("Llevan seis meses o más", num(six["ES"]), "sin contar retrasos ajenos a la administración"),
        ("Murieron en la espera", num(dead[0] + dead[1]), f"de enero a {kit.MONTHS[dead[2] - 1]} de {cut[:4]}"),
    ]
    rows = [(d.name(c), prev[c][2], now[c]["days"], f"/{DEP}{slug(d.name(c))}/") for c in order]
    tab = table(["Comunidad", ("Días en total", "n"), ("Hasta la valoración", "n"), ("De ahí a la prestación", "n"), (f"Días, {fecha(year)}", "n"), ("En espera", "n"), ("Por mil mayores de 65", "n"), ("Seis meses o más", "n")],
                [[d.name(c), num(now[c]["days"]), num(now[c]["days_grade"]), num(now[c]["days_benefit"]), num(prev[c][2]), num(wait[c]), num1(1000 * wait[c] / now[c]["pop65"]), num(six[c])] for c in [*order, "ES"]])
    fig1 = figure("dias-por-comunidad", f"{d.name(worst)} tarda {num(now[worst]['days'])} días y {d.name(best)}, {num(now[best]['days'])}; desde {fecha(year)} la espera ha bajado en {len(down)} de 19 territorios",
                  dumb(rows, cap(fecha(year)), cap(fecha(cut)), lambda v: f"{num(v)} días", refs=[("límite actual", NEW), ("límite hasta el 11 de noviembre", OLD)]),
                  dek=f"Días de media entre la solicitud y la prestación, en los doce meses anteriores a cada fecha. En {NUMBER[len(over)]} territorios pasa de {OLD} días. Ha subido en {d.all(up)}.",
                  source=dep_source(d) + f". Límites: {law('dependencia')}.", table_html=tab,
                  notes="Cada territorio enlaza a su página. La media incluye expedientes antiguos resueltos en el año, y la mayoría se tramitaron cuando el límite era de 180 días. En la tabla, los dos pasos no suman el total: cada media cuenta a personas distintas.")
    # the queue since 2012
    series = {k: v["ES"] for k, v in d.dep["series"]}
    peak = max(series, key=lambda k: series[k][1])
    before = list(series)[list(series).index(peak) - 1]
    fig2 = figure("personas-en-espera", f"Con derecho y sin prestación: {num(es['wait_benefit'])} personas, frente a {num(series[peak][1])} en {fecha(peak)}",
                  timeline([{"name": "Con derecho, sin prestación", "color": BLUE, "points": [(when(k), v[1]) for k, v in series.items()]}, {"name": "Sin valorar", "color": ORANGE, "points": [(when(k), v[0]) for k, v in series.items()]}],
                           govs=d.gov, breaks=[(2015.5, "Julio de 2015: entra el grado I")]),
                  dek=f"Personas en espera en toda España al final de cada trimestre. En julio de 2015 la ley extendió el derecho a la dependencia moderada: la cola pasó de {num(series[before][1])} a {num(series[peak][1])} personas en un trimestre.",
                  source=f"[IMSERSO, estadísticas mensuales desde 2012]({'https://imserso.es/-/2026-3'}), descargadas el {fecha(d.today)}",
                  table_html=table(["Fecha", ("Sin valorar", "n"), ("Con derecho, sin prestación", "n"), ("Solicitudes registradas", "n")], [[(cap(fecha(k)), k), *map(num, v)] for k, v in reversed(series.items())]),
                  notes="Las franjas grises indican quién presidía el Gobierno de España. Tramitar la ayuda es tarea de cada comunidad; en Ceuta y Melilla, del Estado.")
    tot = {k: v[0] + v[1] for k, v in series.items()}
    ends = lambda k: f"{k}-{'31' if k[5:] in ('03', '12') else '30'}"  # noqa: E731
    change = (bases([(fecha(k), tot[k], tot[cut]) for k in ("2012-03", "2015-09", "2019-12", "2021-12", "2023-12", "2025-12")], what="Personas en espera (sin valorar o sin prestación), según desde cuándo se mire.")
              + by_government([(ends(k), v) for k, v in tot.items()], d.gov, what="Personas en espera al final del trimestre"))
    # official count against official days
    odd = [c for c in order if f["guess"][c] > 10 * now[c]["wait_grade"]]
    mad = "13"
    odd_tab = table(["Comunidad", ("Sin valorar (oficial)", "n"), ("Solicitudes nuevas en el mes", "n"), ("Días hasta valorar", "n"), ("Sin valorar (cálculo propio)", "n")],
                    [[d.name(c), num(now[c]["wait_grade"]), num(now[c]["new_month"]), num(now[c]["days_grade"]), num(round(f["guess"][c], -2))] for c in [*odd, "ES"]],
                    caption="La última columna es una estimación nuestra si el ritmo fuera estable: valoraciones de un año por días de media, entre 365. Con la cola bajando, puede quedarse algo alta.")
    count = section("Los días son más fiables que la lista", prose(
        f"La lista oficial de personas sin valorar no encaja con los plazos que publica el mismo informe. **{d.name(mad)}** declara {num(now[mad]['wait_grade'])} personas sin valorar. Pero en {fecha(cut)} recibió {num(now[mad]['new_month'])} solicitudes y tarda {num(now[mad]['days_grade'])} días de media en valorar.",
        "El propio IMSERSO avisa en una nota: «No se dispone de información completa de todas las CCAA relativa a las solicitudes que hay en tramitación». Por eso aquí comparamos comunidades por los días, no por el número de personas en lista."), odd_tab, id="lista-incompleta")
    dead_rows = sorted(d.names, key=lambda c: -(f["dead"][c][0] + f["dead"][c][1]))
    years = d.dep["deaths"]["ES"]
    deaths = section("Quienes murieron antes de recibir la ayuda", prose(
        f"De enero a {kit.MONTHS[dead[2] - 1]} de {cut[:4]} murieron **{num(dead[0])} personas sin valorar** y **{num(dead[1])} con el derecho reconocido y sin prestación asignada**. En todo 2025 fueron {num(sum(years['2025'][:2]))}; en 2024, {num(sum(years['2024'][:2]))}.",
        "Son personas mayores o enfermas, y el dato no dice que la espera causara la muerte. Dice que la ayuda no llegó a tiempo."),
        f'<details class="data"><summary>Ver por comunidad</summary>{table(["Comunidad", ("Sin valorar", "n"), ("Con derecho, sin prestación", "n"), ("Total", "n")], [[d.name(c), num(f["dead"][c][0]), num(f["dead"][c][1]), num(sum(f["dead"][c][:2]))] for c in dead_rows])}</details>',
        prose(f"Fuente: {d.src(f'imserso/fallecidas-{cut}.xlsx', 'IMSERSO, personas fallecidas')}."), id="fallecidos")
    pick = [worst, "01", "13", "09", best]
    ex = table(["Si vives en…", ("Días de media", "n"), "Respuesta, al ritmo actual"], [[d.name(c), num(now[c]["days"]), after(d.today, now[c]["days"])] for c in pick], sort=False,
               caption=f"Ejemplo: una persona que pide la ayuda el {fecha(d.today)}. La ley obliga a responder como muy tarde el {legal(d.today, 3)}.")
    right = section("Qué puedes hacer si no responden", prose(
        f"Desde el 12 de noviembre de 2026 la administración tiene **tres meses** para reconocer la prestación desde que se presenta la solicitud ({law('dependencia')}). Si no contesta, el derecho a la prestación empieza a contar al cumplirse los tres meses, aunque la resolución llegue después.",
        f"El plazo anterior era de seis meses. La {law('ley4')} puso tres en un artículo de la ley de dependencia desde el 23 de octubre, pero dejó seis en otro. El {law('rdl36')} lo corrigió desde el 12 de noviembre."), ex, id="derechos")
    body = [stats(tiles), fig1, fig2, section("Cómo ha cambiado según desde dónde se mire", change, id="evolucion"), count, deaths, right,
            section("Consulta tu comunidad", '<ul class="links">' + "".join(f"<li>{link(f'/{DEP}{slug(d.name(c))}/', d.name(c))}</li>" for c in d.names) + "</ul>", id="comunidades"),
            section("Qué no dicen estos datos", bullets([
                "La media mezcla los tres grados de dependencia y cuenta la primera prestación de cada persona. No es lo que tardará tu caso.",
                f"Hay además {num(es['unpaid'])} personas con la prestación ya asignada que todavía no la reciben. No están en las cifras de arriba.",
                "En Andalucía, Aragón, Asturias, Canarias, Castilla y León, Madrid y el País Vasco la valoración y la prestación se suelen resolver a la vez. Por eso comparamos el total de días y no cada paso.",
                "Los días de espera por comunidad aparecen en los informes mensuales que hemos usado desde junio de 2023. Antes de esa fecha comparamos el número de personas."]), id="limites"),
            downloads([("dependencia-comunidades.csv", "datos por comunidad"), ("dependencia-dias.csv", "días de espera"), ("dependencia-pendientes.csv", "personas en espera desde 2012"), ("dependencia-fallecidos.csv", "fallecidos")])]
    return article(d, DEP, title=f"Lista de espera de la dependencia por comunidades ({cut[:4]})", crumb="Lista de espera de la dependencia",
                   h1=f"La ayuda a la dependencia tarda {num(es['days'])} días de media; en {d.name(worst)}, {num(now[worst]['days'])}",
                   description=f"Días de espera de la dependencia en cada comunidad, de {num(now[best]['days'])} en {d.name(best)} a {num(now[worst]['days'])} en {d.name(worst)}, y {num(wait['ES'])} personas en lista. Datos del IMSERSO de {fecha(cut)}.",
                   dek=f"La ley daba seis meses para responder y desde noviembre de 2026 da tres. De los 19 territorios, {len(over)} pasan de {OLD} días de media.", body=body,
                   faq=[("¿Cuánto tarda la ayuda a la dependencia?", f"De media, {num(es['days'])} días desde la solicitud hasta que se asigna la prestación, según el IMSERSO ({fecha(cut)}). Va de {num(now[best]['days'])} días en {d.name(best)} a {num(now[worst]['days'])} en {d.name(worst)}."),
                        ("¿Cuál es el plazo legal en 2026?", f"Tres meses desde la solicitud, según la {law('dependencia')}, en la versión vigente desde el 12 de noviembre de 2026. Antes eran seis meses."),
                        ("¿Qué comunidad tarda más?", f"{join([f'{d.name(c)} ({num(now[c]["days"])} días)' for c in order[:3]])} son las que más tardan. Las más rápidas son {join([f'{d.name(c)} ({num(now[c]["days"])})' for c in order[-3:][::-1]])}."),
                        ("¿Cuántas personas están en lista de espera?", f"Son {num(wait['ES'])}: {num(es['wait_grade'])} sin valorar y {num(es['wait_benefit'])} con derecho reconocido y sin prestación. El IMSERSO advierte de que no todas las comunidades informan de todo lo que tienen en trámite.")],
                   files=[("dependencia-comunidades.csv", ""), ("dependencia-dias.csv", ""), ("dependencia-pendientes.csv", ""), ("dependencia-fallecidos.csv", "")],
                   sources=[("Estadística mensual del SAAD, IMSERSO", d.url(f"imserso/saad-{cut}.xlsx")), ("Personas fallecidas, IMSERSO", d.url(f"imserso/fallecidas-{cut}.xlsx"))],
                   dataset=("Lista de espera de la dependencia por comunidades", "Días de espera, personas pendientes de valoración o de prestación y fallecidos, por comunidad, desde 2012."), temporal=f"2012-03/{cut}",
                   keywords=["dependencia", "lista de espera", "IMSERSO", "comunidades autónomas"])


DUTY_NAMES = {"operaciones": "Operar antes de 180 días", "facturas": "Pagar a proveedores en 30 días", "presupuesto": "Aprobar el presupuesto antes del 1 de enero", "gasto": "Cumplir la regla de gasto", "temporalidad": "Bajar los empleos temporales"}


def region_checks(d: Data, c: str) -> str:
    """The other legal limits of a region, with the same figures as the hub."""
    year = d.today[:4]
    text = {
        "operaciones": lambda v: f"El {pct(v)} de quienes esperan una de las cinco operaciones con plazo máximo lleva más de seis meses. Parte puede haber perdido la garantía por rechazar otro centro.",
        "facturas": lambda v: f"Tarda {days1(v)} de media en los últimos doce meses.",
        "presupuesto": lambda v: f"El de {year} estaba aprobado al empezar el año." if not v else f"Ha estado {num(v)} días de {year} sin ley de presupuestos del año" + (": sigue sin aprobarla." if d.bud["regional"][c][year].get("never") else "."),
        "gasto": lambda v: f"Su gasto computable subió un {pct(v)} en 2025; el máximo era el {pct(d.limit['gasto'])}.",
        "temporalidad": lambda v: f"El {pct(v)} de los empleados públicos es temporal. La ley pide menos del 8 % de las plazas estructurales, una medida más estrecha.",
    }
    href = {"operaciones": SUR, "facturas": PAY, "presupuesto": BUD, "gasto": BASE + "#regla-de-gasto", "temporalidad": TEM}
    out = []
    for duty, name in DUTY_NAMES.items():
        v = d.cell[duty].get(c)
        if v is None:
            continue
        bad = v > d.limit[duty]
        out.append(f'<li><span class="tag {"no" if bad else "si"}">{"Pasa del límite" if bad else "Dentro del límite"}</span><b>{link("/" + href[duty], name)}</b><p>{md(text[duty](v))}</p></li>')
    return f'<ul class="checks">{"".join(out)}</ul>'


def dependency_region(d: Data, c: str) -> Page:
    f = dep_facts(d)
    v, es, name, cut, year, order = f["now"][c], f["es"], d.name(c), d.dep["cut"], f["year"], f["order"]
    pos, prev, first = order.index(c) + 1, f["days"][year][c][2], f["cuts"][0]
    start = f["days"][first][c][2]
    gap = lambda a, b: round(b) - round(a)  # noqa: E731
    word = lambda a, b: "igual que" if not gap(a, b) else f"{'un día' if abs(gap(a, b)) == 1 else f'{num(abs(gap(a, b)))} días'} {'más' if b > a else 'menos'} que"  # noqa: E731
    dead, wait, six = f["dead"][c], f["wait"][c], f["six"][c]
    rank = "es el territorio que más tarda de España" if pos == 1 else "es el territorio que menos tarda de España" if pos == 19 else f"ocupa el puesto {pos} de 19, de más a menos espera"
    tiles = [("Días de media", num(v["days"]), f"España: {num(es['days'])}; límite legal: tres meses"),
             ("Personas en espera", num(wait), f"{num(v['wait_grade'])} sin valorar y {num(v['wait_benefit'])} con derecho y sin prestación"),
             ("Llevan seis meses o más", num(six), "sin contar retrasos ajenos a la administración"),
             ("Murieron en la espera", num(dead[0] + dead[1]), f"de enero a {kit.MONTHS[dead[2] - 1]} de {cut[:4]}")]
    steps = v["days_grade"] - v["days_benefit"]
    split = ("Aquí las dos resoluciones suelen dictarse a la vez, así que ese reparto orienta poco." if c in JOINT else "Los dos pasos llevan un tiempo parecido." if abs(steps) < 10
             else f"Lo que más tiempo lleva es {'la valoración' if steps > 0 else 'asignar la prestación una vez valorada la persona'}.")
    para = [f"**{cap(d.the(c))} {rank}**. Tarda {word(prev, v['days'])} en {fecha(year)} y {word(start, v['days'])} en {fecha(first)}.",
            f"La valoración tarda {num(v['days_grade'])} días de media y, desde ahí, la prestación {num(v['days_benefit'])}. {split}" + (" No suman el total porque cada media cuenta a personas distintas." if abs(v["days_grade"] + v["days_benefit"] - v["days"]) >= 2 else "")]
    odd = f["guess"][c] > 10 * v["wait_grade"]
    dcol = HOT if v["days"] > OLD else BLUE
    pts = lambda k: [(when(q), t[k][2]) for q, t in f["days"].items()]  # noqa: E731
    fig1 = figure("dias", f"{name}: de {num(start)} días en {fecha(first)} a {num(v['days'])} en {fecha(cut)}",
                  timeline([{"name": name, "color": dcol, "points": pts(c)}, {"name": "España", "color": GREY, "points": pts("ES"), "muted": True}], lambda x: num(x), refs=[("180 días", OLD), ("90 días, el límite desde noviembre de 2026", NEW)]),
                  dek="Días de media entre la solicitud y la prestación, en los doce meses anteriores a cada fecha.", source=dep_source(d),
                  table_html=table(["Fecha", (name, "n"), ("España", "n")], [[(cap(fecha(q)), q), num(t[c][2]), num(t["ES"][2])] for q, t in reversed(f["days"].items())]))
    sk = c if c not in ("18", "19") else "CM"
    s = [(k, t[sk]) for k, t in d.dep["series"] if sk in t]
    top = max(s, key=lambda x: x[1][0] + x[1][1])
    fig2 = figure("lista", f"{d.name(sk)}: {num(sum(s[-1][1][:2]))} personas en espera; el máximo fue de {num(sum(top[1][:2]))} en {fecha(top[0])}",
                  timeline([{"name": "Con derecho, sin prestación", "color": BLUE, "points": [(when(k), t[1]) for k, t in s]}, {"name": "Sin valorar", "color": ORANGE, "points": [(when(k), t[0]) for k, t in s]}], breaks=[(2015.5, "Julio de 2015: entra el grado I")]),
                  dek="Personas en espera al final de cada trimestre." + (f" La tabla oficial unió a las dos ciudades hasta {fecha(d.dep['merged_to'])}; aquí van juntas en toda la serie." if sk == "CM" else ""), source=f"[IMSERSO, estadísticas mensuales desde 2012](https://imserso.es/-/2026-3), descargadas el {fecha(d.today)}",
                  table_html=table(["Fecha", ("Sin valorar", "n"), ("Con derecho, sin prestación", "n")], [[(cap(fecha(k)), k), num(t[0]), num(t[1])] for k, t in reversed(s)]))
    warn = callout(f"**Ojo con la lista.** {cap(d.the(c))} declara {num(v['wait_grade'])} personas sin valorar, pero en {fecha(cut)} recibió {num(v['new_month'])} solicitudes y tarda {num(v['days_grade'])} días en valorar. El IMSERSO avisa de que no tiene información completa de todas las comunidades. [Lo explicamos aquí](/{DEP}#lista-incompleta).") if odd else ""
    ex = section("Si pides la ayuda hoy", prose(
        f"Con una solicitud presentada el {fecha(d.today)}, la ley obliga a responder como muy tarde el **{legal(d.today, 3)}**. Al ritmo medio {of_(name)}, la respuesta llegaría hacia el **{after(d.today, v['days'])}**.",
        f"Pasados tres meses sin respuesta, el derecho a la prestación empieza a contar desde ese día ({law('dependencia')})."), id="si-la-pides-hoy")
    q, fld = kit.faq([(f"¿Cuánto tarda la ayuda a la dependencia en {in_(name)}?", f"Tarda {num(v['days'])} días de media desde la solicitud, según el IMSERSO ({fecha(cut)}). La media de España es de {num(es['days'])}."),
                      (f"¿Cuántas personas esperan en {in_(name)}?", f"Son {num(wait)}: {num(v['wait_grade'])} sin valorar y {num(v['wait_benefit'])} con derecho y sin prestación. Eso equivale a {num1(1000 * wait / v['pop65'])} por cada mil mayores de 65 años; en España, {num1(1000 * f['wait']['ES'] / es['pop65'])}.")])
    others = '<ul class="links">' + "".join(f"<li>{link(f'/{DEP}{slug(d.name(x))}/', f'{d.name(x)}: {num(f["now"][x]["days"])} días')}</li>" for x in order if x != c) + "</ul>"
    p = Page(path=f"{DEP}{slug(name)}/", title=f"Dependencia en {in_(name)}: {num(v['days'])} días de lista de espera", brand=False, crumb=name, crumbs=[("Deberes incumplidos", HUB), ("Dependencia", "/" + DEP)],
             h1=f"En {in_(name)}, la ayuda a la dependencia tarda {num(v['days'])} días de media", eyebrow="Lista de espera de la dependencia",
             description=f"Lista de espera de la dependencia en {in_(name)}: {num(wait)} personas y {num(v['days'])} días de media, frente a {num(es['days'])} en España. Plazo legal y evolución.",
             dek=f"Hay {num(wait)} personas a la espera de la valoración o de la prestación. La ley da tres meses para responder; hasta noviembre de 2026 daba seis.",
             links=[("Todas las comunidades", "/" + DEP), ("Descargar los datos (CSV)", CSV + "dependencia-comunidades.csv")],
             style=STYLE, body=stats(tiles) + prose(*para) + fig1 + warn + ex + fig2 + section(f"Otros límites legales en {in_(name)}", region_checks(d, c), id="otros-limites") + section("Días de media en las demás", others, id="comparar") + q,
             kind="article", published=PUBLISHED, modified=d.today, card=(f"{num(v['days'])} días", f"tarda de media la ayuda a la dependencia en {in_(name)}. La ley da tres meses."))
    p.ld = [kit.article_ld(p), fld]
    return p


# --- European Union ---------------------------------------------------------------------------------------------------

EU = BASE + "infracciones-union-europea/"
STAGES = ("carta de emplazamiento", "dictamen motivado", "ante el Tribunal", "sentencia sin cumplir")


def eu(d: Data) -> Page:
    sts, es, cases, yearly, fines = sorted(d.inf["states"], key=lambda s: -s["active"]), d.es, d.inf["spain"], d.inf["yearly"], d.j["fines"]
    mean = st.mean(s["active"] for s in sts)
    by = {s["ms"]: s for s in sts}
    second, low = sts[1], sts[-1]
    old2 = sorted(sts, key=lambda s: -s["old"])
    src = f"[Comisión Europea, buscador de procedimientos de infracción]({INFR}), consultado el {fecha(d.today)}"
    a260, fined = max(sts, key=lambda s: s["art260"]), sorted(sts, key=lambda s: -s["fined"])
    tiles = [("Expedientes abiertos", num(es["active"]), f"la media de los 27 países es {num1(mean)}; el segundo es {second['name']}, con {second['active']}"),
             ("Por leyes europeas sin adaptar a tiempo", num(es["late"]), "directivas que España no ha pasado del todo a su derecho en plazo"),
             ("Abiertos hace cinco años o más", num(es["old"]), f"el país con más; le sigue {old2[1]['name']}, con {old2[1]['old']}"),
             ("Multas con documento oficial, en millones de €", num1(fines["proven"] / 1e6), "sumas fijas de seis sentencias y las multas por retraso que constan pagadas")]
    tab = table(["País", ("Abiertos", "n"), ("Directivas sin adaptar a tiempo", "n"), ("Hace 5 años o más", "n"), ("En el Tribunal o con sentencia", "n"), ("Sentencia sin cumplir", "n"), ("Edad media (años)", "n")],
                [[s["name"], s["active"], s["late"], s["old"], s["court"], s["art260"], (num1(s["age"]), s["age"])] for s in sts])
    pts = [{"x": s["active"], "y": s["old"], "name": s["name"], "size": 5 + 1.3 * s["art260"], "color": HOT if s["ms"] == "ES" else BLUE, "label": 3 if s["ms"] in ("ES", "IT", "EL", "PL", "PT", "DE", "FR", "DK") else 1} for s in sts]
    fig1 = figure("paises", f"España es el país con más expedientes abiertos ({es['active']}) y con más casos que duran cinco años o más ({es['old']})",
                  kit.scatter(pts, xlabel="Expedientes abiertos", ylabel="Abiertos hace cinco años o más", classes=[("España", HOT), ("Los otros 26 países", BLUE)]),
                  dek=f"Cada círculo es un país. A la derecha, los que tienen más expedientes; arriba, los que más tiempo los arrastran. Cuanto mayor es el círculo, más sentencias sin cumplir: {a260['name']} tiene {a260['art260']} y España, {es['art260']}.",
                  source=src, table_html=tab, notes="No se divide por población porque las normas europeas que hay que cumplir son las mismas para todos los países.")
    ys = sorted(yearly)
    line = lambda k: [(int(y), yearly[y][k][0]) for y in ys]  # noqa: E731
    above = all(yearly[y]["ES"][0] > yearly[y]["mean"][0] for y in ys)
    lowest = min(ys, key=lambda y: yearly[y]["ES"][0])
    fig2 = figure("evolucion", f"España tenía {yearly[ys[0]]['ES'][0]} expedientes en {ys[0]}, bajó a {yearly[lowest]['ES'][0]} en {lowest} y ahora tiene {es['active']}",
                  timeline([{"name": "España", "color": HOT, "points": line("ES")}, {"name": "Media de la UE", "color": "#17191f", "points": line("mean")}, *({"name": by[k]["name"], "color": c, "points": line(k), "muted": True} for k, c in (("IT", BLUE), ("FR", GREEN), ("DE", GREY)))], govs=d.gov, at=1),
                  dek=("Expedientes abiertos al acabar cada año. España ha estado por encima de la media todos los años de la serie. " if above else "Expedientes abiertos al acabar cada año. ") + f"El último punto es el {fecha(d.today)}. La subida de este año no es solo de España: la media pasó de {num1(yearly[ys[-2]]['mean'][0])} a {num1(yearly[ys[-1]]['mean'][0])}.",
                  source=src, table_html=table(["Año", ("España", "n"), ("Media de la UE", "n"), ("Nuevos en España", "n"), ("Nuevos, media de la UE", "n")], [[y, yearly[y]["ES"][0], num1(yearly[y]["mean"][0]), yearly[y]["ES"][1], num1(yearly[y]["mean"][1])] for y in reversed(ys)]),
                  notes="Serie reconstruida con las fechas de apertura y archivo de cada expediente. Las franjas grises indican quién presidía el Gobierno de España. Las normas europeas obligan también a comunidades y ayuntamientos en sus competencias: la serie no mide solo al Gobierno central.")
    lastday = lambda y: min(f"{y}-12-31", d.today)  # noqa: E731
    change = bases([(f"Finales de {y}", yearly[y]["ES"][0], es["active"]) for y in ("2005", "2011", "2015", "2018", "2021", "2024")], what="Expedientes abiertos contra España, según desde cuándo se mire.") + by_government([(lastday(y), yearly[y]["ES"][0]) for y in ys], d.gov, what="Expedientes abiertos contra España a fin de año")
    pol, kinds, steps = (Counter(r[k] for r in cases).most_common() for k in ("policy", "kind", "stage"))
    steps = [(s, dict(steps)[s]) for s in STAGES]
    what = section("De qué son los expedientes", prose(f"**{cap(pol[0][0])}** y **{pol[1][0].lower()}** suman {pol[0][1] + pol[1][1]} de los {es['active']}. Por motivo, {es['late']} son directivas que España no ha convertido a tiempo en ley propia."),
                   bars([(p, n) for p, n in pol]), prose("**En qué fase están.** El procedimiento tiene varios pasos: carta de la Comisión, dictamen motivado, demanda ante el Tribunal de Justicia y, si el país no cumple la sentencia, un segundo proceso que puede acabar en multa."),
                   bars([(cap(s), n) for s, n in steps]), prose("**Por qué motivo.**"), bars([(cap(k), n) for k, n in kinds]), f'<p class="note">{md("Fuente: " + src + ".")}</p>', id="motivos")
    per_head = fines["proven"] / d.dep["now"]["ES"]["pop"]
    rows = [[f'<span class="nw">{link(r["url"], r["case"])}</span>', esc(r["what"]), fecha(r["judgment"]), (big_eur(r["lump"]), r["lump"]), esc(r["penalty"] or "no"), (link(r["paid_url"], eur(r["paid"], 2) if r["paid"] % 1 else eur(r["paid"])) + f'<br><small>{esc(r["paid_note"])}</small>') if r["paid"] else "no consta"] for r in fines["rows"]]
    water = fines["rows"][0]
    fu = d.j["funds"]
    ends = lambda r: "Sin decisión final publicada" if r["cut"] is None else ("Se acabó pagando" if not r["cut"] else "Recortado" if r["cut"] == r["held"] else f"Recortados {big_eur(r['cut'])}; el resto se pagó") + f" ({link(d.url(r['end_url']), 'decisión del ' + fecha(r['end_on']))})"  # noqa: E731
    cuts = section(f"Fondos europeos: {num1(fu['cut'] / 1e6)} millones recortados, más de {NUMBER[int(fu['cut'] / fines['proven'])]} veces las multas documentadas", prose(
        f"El plan de recuperación europeo paga a cambio de cumplir compromisos. La Comisión ha recortado a España **{num1(fu['cut'] / 1e6)} millones de euros** de forma definitiva por dos que considera incumplidos. Son el {pct(100 * fu['cut'] / fu['grants'], 0)} de las ayudas asignadas y unos {num(fu['cut'] / d.dep['now']['ES']['pop'])} € por habitante. No son multas y no están en la cuenta de arriba.",
        f"El recorte mayor es por [los contratos temporales del sector público](/{TEM}): la Comisión concluye que la ley española no castiga su abuso de forma eficaz. El otro es por la reforma fiscal, que debía subir el impuesto del gasóleo."),
        wide(table(["Compromiso", ("Dinero retenido", "n"), "Retenido el", "Qué pasó"], [[esc(r["what"]), (big_eur(r["held"]), r["held"]), link(d.url(r["held_url"]), fecha(r["held_on"])), ends(r)] for r in fu["rows"]], sort=False, raw=(0, 2, 3),
                   caption=f"Dinero del plan de recuperación retenido a España y en qué acabó, a {fecha(d.today)}. Fuente: decisiones de la Comisión Europea, enlazadas en cada fila.")),
        prose("No hemos reunido los recortes a otros países, así que no sabemos si España está mejor o peor que el resto."), id="fondos")
    money = section("Cuánto ha pagado España en multas europeas", prose(
        f"El Tribunal de Justicia ha impuesto a España multas en **seis sentencias**. Las sumas fijas son {num1(fines['lump'] / 1e6)} millones de euros. Con los pagos por retraso que figuran en documentos oficiales, la cuenta llega al menos a **{num1(fines['proven'] / 1e6)} millones**, unos {num1(per_head)} € por habitante.",
        f"La más cara es la de **las aguas residuales sin depurar**: {num1(water['paid'] / 1e6)} millones pagados hasta septiembre de 2022, según el Ministerio para la Transición Ecológica. La multa sigue corriendo cada semestre y no hemos encontrado una cifra oficial posterior, así que el total real es mayor."),
        wide(table(["Asunto", "Motivo", "Sentencia", ("Suma fija", "n"), "Multa por retraso", "Pagado, según documento oficial"], rows, raw=(0, 1, 3, 5), sort=False), "wide full"),
        prose(f"La base de la Comisión marca {es['fined']} expedientes de España con multa del Tribunal. {fined[0]['name']} tiene {fined[0]['fined']}, el país con más."), id="multas")
    listing = table([("Abierto", ""), "Asunto (título oficial, en inglés o francés)", "Política", "Motivo", "Fase", "Número"],
                    [[(fecha(r["opened"]), r["opened"].replace("-", "")), f'<span lang="en">{esc(r["title"])}</span>', r["policy"], cap(r["kind"]), cap(r["stage"]), r["id"]] for r in cases], raw=(1,), filter_label="Filtrar por tema, fase o número", caption=f"Los {es['active']} expedientes abiertos contra España, del más antiguo al más reciente.")
    temp = [r for r in cases if r["id"] in ("INFR(2014)4334", "INFR(2014)4224")]
    recent = f"El {fecha(max(r['last'] for r in temp))} la Comisión decidió llevar a España al Tribunal por el abuso de contratos temporales en el sector público. [Aquí están los datos de temporalidad](/{TEM})." if temp and all(r["stage"] == "ante el Tribunal" for r in temp) else ""
    body = [stats(tiles), fig1, fig2, section("Cómo ha cambiado según desde dónde se mire", change, id="cambio"), what, money, cuts, section(f"Los {es['active']} expedientes, uno a uno", prose(f"El más antiguo se abrió en {cases[0]['opened'][:4]}. {recent}"), wide(listing), id="lista"),
            section("Qué no dicen estos datos", bullets([
                "Un expediente abierto no es una condena. Muchos se archivan cuando el país corrige la norma.",
                f"En la edad media de los casos España no es la peor: {num1(es['age'])} años, frente a {num1(by['IT']['age'])} de Italia y {num1(by['EL']['age'])} de Grecia.",
                f"En sentencias sin cumplir hay {sum(s['art260'] > es['art260'] for s in sts)} países con más que España ({es['art260']}).",
                "La base no dice qué administración española causó cada caso.",
                "El Gobierno central publica las multas caso a caso. No hemos encontrado un registro oficial con todos los pagos."]), id="limites"),
            downloads([("infracciones-espana.csv", "expedientes de España"), ("infracciones-paises.csv", "comparación de países"), ("infracciones-por-anio.csv", "serie desde 2005"), ("multas-ue.csv", "multas"), ("fondos-europeos.csv", "fondos retenidos y recortados")])]
    return article(d, EU, title=f"Infracciones de España en la Unión Europea: {es['active']} abiertas", crumb="Infracciones ante la Unión Europea",
                   h1=f"España tiene {es['active']} expedientes abiertos por incumplir normas europeas, más que ningún otro país",
                   description=f"Los {es['active']} procedimientos de infracción de la Comisión Europea contra España: motivo, fase, antigüedad, comparación con los 27 y multas pagadas.",
                   dek=f"La media de los 27 es {num1(mean)}. De los expedientes contra España, {es['old']} llevan abiertos cinco años o más. Las multas documentadas suman al menos {num1(fines['proven'] / 1e6)} millones de euros.", body=body,
                   faq=[("¿Cuántos procedimientos de infracción tiene España?", f"Tiene {es['active']} abiertos a {fecha(d.today)}, según el buscador de la Comisión Europea. Es el país con más; {second['name']} tiene {second['active']} y {low['name']}, el que menos, {low['active']}."),
                        ("¿Cuánto ha pagado España en multas a la Unión Europea?", f"Al menos {num1(fines['proven'] / 1e6)} millones de euros que consten en documentos oficiales. La mayor es la de las aguas residuales: {num1(water['paid'] / 1e6)} millones hasta septiembre de 2022, y sigue corriendo. Aparte, la Comisión ha recortado {num1(fu['cut'] / 1e6)} millones de fondos de recuperación, que no son multas."),
                        ("¿Qué pasa cuando un país no cumple una sentencia?", f"La Comisión puede volver al Tribunal y pedir una multa: una suma fija, una cantidad por cada día o semestre de retraso, o las dos ([artículo 260 del Tratado de Funcionamiento de la UE]({TFEU}))."),
                        ("¿Qué es una directiva sin transponer?", "Una norma europea que cada país debe convertir en ley propia antes de una fecha. Si no lo hace a tiempo, la Comisión abre expediente.")],
                   files=[("infracciones-espana.csv", ""), ("infracciones-paises.csv", ""), ("infracciones-por-anio.csv", ""), ("multas-ue.csv", ""), ("fondos-europeos.csv", "")], sources=[("Buscador de infracciones, Comisión Europea", INFR)],
                   dataset=("Procedimientos de infracción de la Unión Europea contra España", "Expedientes abiertos por la Comisión Europea contra España, comparación con los 27 países desde 2005 y multas del Tribunal de Justicia."), temporal=f"2005/{d.today}",
                   keywords=["infracciones", "Comisión Europea", "España", "multas de Europa", "directivas"])


# --- supplier payment -------------------------------------------------------------------------------------------------

PAY = BASE + "pago-a-proveedores/"


def payment(d: Data) -> Page:
    p = d.pay
    months, regions, last = p["months"], p["regions"], p["months"][-1]
    n = len(months)
    late = {c: sum((v or 0) > 30 for v in t) for c, t in regions.items()}
    yr = {c: st.mean(t[-12:]) for c, t in regions.items()}
    ini = {c: st.mean(v for v in t[:12] if v is not None) for c, t in regions.items()}
    order = sorted(regions, key=lambda c: -regions[c][-1])
    over = [c for c in order if regions[c][-1] > 30]
    never = [c for c in regions if not late[c]]
    most = max(late, key=lambda c: late[c])
    src = d.src("pmp-series.xlsx", "Ministerio de Hacienda, serie del periodo medio de pago")
    cen, soc, allr = p["central"], p["social"], p["all_regions"]
    owed = p["pending"]["ES"]
    pop = sum(d.dep["now"][c]["pop"] for c in regions)
    tiles = [("Comunidades fuera de plazo", f"{len(over)} de 17", f"tardaron más de 30 días en {fecha(last)}"), ("Conjunto de las comunidades", days1(allr[-1]), f"en {fecha(last)}; máximo legal: 30"),
             ("Administración central", days1(cen[-1]), f"ha pasado de 30 en {sum(v > 30 for v in cen)} de {n} meses"), ("Pendiente de pago, en millones de €", num(owed / 1e6), f"lo que debían las comunidades a sus proveedores: {num(owed / pop)} € por habitante")]
    tab = table(["Comunidad", (cap(fecha(last)), "n"), ("Media de 12 meses", "n"), (f"Media, {fecha(months[0])} a {fecha(months[11])}", "n"), (f"Meses fuera de plazo, de {n}", "n"), ("Pendiente (mill. €)", "n")],
                [[d.name(c), dec(regions[c][-1]), dec(yr[c]), dec(ini[c]), late[c], dec(p["pending"][c] / 1e6)] for c in order])
    pts = [{"x": 100 * late[c] / n, "y": yr[c], "name": d.name(c), "size": 5, "color": HOT if yr[c] > 30 else BLUE, "label": 3 if c in (most, *never) else 2 if yr[c] > 27 else 1} for c in regions]
    fig1 = figure("cuantas-veces", f"{d.name(most)} ha pagado tarde en {late[most]} de {n} meses; {d.all(never)}, en ninguno",
                  kit.scatter(pts, xlabel="% de meses fuera de plazo desde 2018", ylabel="Días de media, últimos doce meses", xfmt=lambda v: pct(v, 0), yfmt=num1, yref=("Límite legal: 30 días", 30),
                              classes=[("Media de 12 meses fuera de plazo", HOT), ("Dentro de plazo", BLUE)]),
                  dek="Arriba, las que más tardan ahora. A la derecha, las que más veces se han pasado. Las dos medidas juntas separan un mal mes de una costumbre.", source=src + f". Límite: {law('estabilidad')}.", table_html=tab)
    fall = [c for c in regions if yr[c] < ini[c] - .5]
    rise = sorted((c for c in regions if yr[c] > ini[c] + .5), key=lambda c: ini[c] - yr[c])
    pr = sorted(regions, key=lambda c: -yr[c])
    fig2 = figure("cambio", f"{cap(NUMBER[len(fall)])} comunidades pagan antes que en 2018 y {NUMBER[len(rise)]} tardan más: {d.name(rise[0])} ha pasado de {dec(ini[rise[0]])} a {dec(yr[rise[0]])} días",
                  dumb([(d.name(c), ini[c], yr[c]) for c in pr], f"Media de {fecha(months[0])} a {fecha(months[11])}", f"Media de {fecha(months[-12])} a {fecha(last)}", days1, refs=[("límite legal, 30 días", 30)]),
                  dek="Media de doce meses al empezar la serie y ahora, para que un mes raro no decida la comparación.", source=src)
    fig3 = figure("serie", f"La Seguridad Social nunca ha pasado de 30 días; la administración central, en {sum(v > 30 for v in cen)} meses, y las comunidades, en {sum(v > 30 for v in allr)}",
                  timeline([{"name": "Comunidades", "color": BLUE, "points": [(when(m), v) for m, v in zip(months, allr)]}, {"name": "Administración central", "color": ORANGE, "points": [(when(m), v) for m, v in zip(months, cen)]},
                            {"name": "Seguridad Social", "color": GREEN, "points": [(when(m), v) for m, v in zip(months, soc)]}], num1, refs=[("Límite legal: 30 días", 30)]),
                  dek="Días de media, mes a mes. La serie empieza en abril de 2018, cuando cambió la forma de contar.", source=src,
                  notes="Casi todos los meses de la serie caen con el mismo presidente del Gobierno, Pedro Sánchez, en el cargo desde junio de 2018. Por eso no comparamos aquí unos gobiernos con otros.",
                  table_html=table(["Mes", ("Comunidades", "n"), ("Administración central", "n"), ("Seguridad Social", "n")], [[(cap(fecha(m)), m), dec(allr[i]), dec(cen[i]), dec(soc[i])] for i, m in reversed(list(enumerate(months)))]))
    avg = lambda t, y: st.mean(v for m, v in zip(months, t) if m[:4] == y and v is not None)  # noqa: E731
    base = bases([(f"Media de {y}", avg(allr, y), avg(allr, last[:4])) for y in ("2018", "2019", "2021", "2023", "2025")], days1, what=f"Conjunto de las comunidades: media de cada año frente a la de {last[:4]} (hasta {kit.MONTHS[int(last[5:]) - 1]}).")
    clock = section("El reloj oficial empieza tarde", prose(
        f"Los 30 días no se cuentan desde que la empresa entrega el trabajo o la factura. Se cuentan desde que la administración **da por buena** la entrega ({law('pmp')}). Para eso tiene otros 30 días.",
        f"Una empresa puede esperar dos meses y que la estadística diga que cobró a tiempo. Si pasan los 30 días, tiene derecho a intereses y a que le paguen los gastos de reclamar ({law('lcsp')})."), id="como-se-cuenta")
    body = [stats(tiles), fig1, fig2, fig3, section("Según desde dónde se mire", base, id="bases"), clock,
            section("Y los ayuntamientos", prose("Tienen el mismo límite. [Aquí puedes ver cuánto tarda el tuyo](/municipios/pago-a-proveedores/)."), id="ayuntamientos"),
            section("Qué no dicen estos datos", bullets(["Es una media: hay facturas pagadas en días y otras que esperan meses.", "Lo calcula cada administración y Hacienda lo publica.",
                                                         "Las facturas que se pagan con el fondo estatal de liquidez se dan por pagadas en la fecha de la propuesta de pago, no cuando llega el dinero.", "No hemos encontrado una cifra oficial de lo que cuesta a las empresas, así que no la damos."]), id="limites"),
            downloads([("pago-a-proveedores.csv", "serie mensual completa")])]
    return article(d, PAY, title="Periodo medio de pago de las comunidades autónomas en 2026", crumb="Pago a proveedores",
                   h1=f"{cap(NUMBER[len(over)])} comunidades pagan a sus proveedores fuera del plazo legal; {d.name(order[0])} tarda {num(regions[order[0]][-1])} días",
                   description=f"Días que tarda cada comunidad en pagar a sus proveedores, de {num(regions[order[-1]][-1])} en {d.name(order[-1])} a {num(regions[order[0]][-1])} en {d.name(order[0])}, y meses fuera del límite de 30 desde 2018.",
                   dek=f"La ley da 30 días. En {fecha(last)} lo superaron {d.all(over)}.", body=body,
                   faq=[("¿Cuál es el plazo legal para pagar a proveedores?", f"Son 30 días. Una administración no cumple el principio de deuda comercial sostenible si su periodo medio de pago lo supera ({law('estabilidad')})."),
                        ("¿Qué comunidad tarda más en pagar?", f"En {fecha(last)}, {d.name(order[0])} ({days1(regions[order[0]][-1])}), {d.name(order[1])} ({days1(regions[order[1]][-1])}) y {d.name(order[2])} ({days1(regions[order[2]][-1])})."),
                        ("¿Qué comunidad paga antes?", f"En {fecha(last)}, {d.name(order[-1])} ({days1(regions[order[-1]][-1])}). {cap(d.all(never))} {'es la única comunidad que no ha' if len(never) == 1 else 'no han'} pasado de 30 días en ningún mes desde {fecha(months[0])}.")],
                   files=[("pago-a-proveedores.csv", "")], sources=[("Serie del periodo medio de pago, Ministerio de Hacienda", d.url("pmp-series.xlsx"))],
                   dataset=("Periodo medio de pago a proveedores de las comunidades y el Estado", f"Días de pago de cada comunidad, la administración central y la Seguridad Social, mes a mes desde {fecha(months[0])}."), temporal=f"{months[0]}/{last}",
                   keywords=["periodo medio de pago", "comunidades autónomas", "proveedores", "morosidad"])


NUMBER = {0: "ninguna", 1: "una", 2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho", 9: "nueve", 10: "diez", 11: "once", 12: "doce", 13: "trece", 14: "catorce", 15: "quince", 16: "dieciséis", 17: "diecisiete"}
NUMBER_M = NUMBER | {0: "ninguno", 1: "uno"}


# --- budgets ----------------------------------------------------------------------------------------------------------

BUD = BASE + "presupuestos-prorrogados/"


def level(days: float, never: bool) -> int:
    return 3 if never else 0 if not days else 1 if days <= 90 else 2


def budget_grid(d: Data, order: list[str]) -> str:
    """One row per administration, one cell per year: green on time, darker the longer the year ran on the old budget."""
    this = int(d.today[:4])
    years = [str(y) for y in range(2008, this + 1)]
    state = {str(y["year"]): (y["days"], y["status"] == "prorrogado") for y in d.bud["state"]}
    rows = [("Estado", [state[y] for y in years])] + [(d.name(c), [(d.bud["regional"][c][y]["days"], bool(d.bud["regional"][c][y].get("never"))) for y in years]) for c in order]

    def cell(name: str, y: str, days: int, never: bool) -> str:
        tip = f"{name}, {y}: " + ("todo el año sin presupuesto nuevo" if never and int(y) < this else f"{num(days)} días sin presupuesto nuevo, y sigue" if never else "a tiempo" if not days else f"{num(days)} días sin presupuesto nuevo")
        return f'<i class="k{level(days, never)}" data-tip="{esc(tip)}">{days or ""}</i>'

    head = '<div class="hd"><span></span>' + "".join(f"<i>{y[2:]}</i>" for y in years) + "</div>"
    body = "".join(f'<div{" class=\"nat\"" if k == 0 else ""}><span>{f"<strong>{esc(n)}</strong>" if k == 0 else esc(n)}</span>{"".join(cell(n, y, *v) for y, v in zip(years, vals))}</div>' for k, (n, vals) in enumerate(rows))
    return key([("k0", "Presupuesto a tiempo"), ("k1", "Hasta 90 días tarde"), ("k2", "Más de 90 días tarde"), ("k3", "Todo el año sin presupuesto nuevo")]) + f'<div class="chart yg" style="--n:{len(years)}">{head}{body}</div>'


def budgets(d: Data) -> Page:
    reg, state, pres, this, acts = d.bud["regional"], d.bud["state"], d.bud["presentation"], d.today[:4], d.j["acts"]
    tot = {c: sum(v["days"] for v in t.values()) for c, t in reg.items()}
    span = (dt.date.fromisoformat(d.today) - dt.date(2008, 1, 1)).days + 1
    share = {c: 100 * v / span for c, v in tot.items()}
    es_days = sum(y["days"] for y in state if y["year"] >= 2008)
    es_share = 100 * es_days / span
    order = sorted(reg, key=lambda c: -tot[c])
    now_bad = sorted((c for c in reg if reg[c][this]["days"]), key=lambda c: -reg[c][this]["days"])
    none = [c for c in now_bad if reg[c][this].get("never")]
    whole = [y["year"] for y in state if y["status"] == "prorrogado"]
    lateyr = [y for y in state if y["status"] == "tarde"]
    lastlaw = max(y["year"] for y in state if y["law"])
    clean = [c for c in reg if not tot[c]]
    src = f"[Boletín Oficial del Estado, índice de leyes autonómicas]({'https://www.boe.es/eli/'}) y leyes de presupuestos del Estado, consultados el {fecha(d.today)}"
    tiles = [("Últimos presupuestos nuevos del Estado", str(lastlaw), f"{NUMBER[int(this) - lastlaw]} años seguidos con los mismos prorrogados"), ("Comunidades sin presupuesto a tiempo", f"{len(now_bad)} de 17", f"el 1 de enero de {this}"),
             ("Siguen sin aprobarlo", f"{len(none)}", f"{d.all(none)}, a {fecha(d.today)}"), (f"{d.name(order[0])}, desde 2008", pct(share[order[0]], 0), "de los días con el presupuesto de un año anterior")]
    grid_tab = table(["Administración", *[(str(y), "n") for y in range(2008, int(this) + 1)]], [["Estado", *[(num(y["days"]), y["days"]) for y in state if y["year"] >= 2008]]] + [[d.name(c), *[(num(v["days"]), v["days"]) for v in reg[c].values()]] for c in order], caption="Días de cada año sin ley de presupuestos nueva.")
    fig1 = figure("mapa-de-prorrogas", f"En {this} empezaron el año sin presupuesto nuevo el Estado y {NUMBER[len(now_bad)]} de las 17 comunidades",
                  budget_grid(d, order), dek="Cada casilla es un año. El número son los días que esa administración pasó sin ley de presupuestos propia de ese año. Están juntos el Estado y todas las comunidades, gobierne quien gobierne.", source=src, table_html=grid_tab,
                  notes=f"En las comunidades se cuenta hasta la fecha de la ley; su publicación suma algunos días más. El año {this} se cuenta hasta el {fecha(d.today)}. Si falta la ley de un año, hemos comprobado que la numeración oficial de leyes no tiene huecos.")
    rows = sorted([(d.name(c), share[c]) for c in reg] + [("Estado", es_share)], key=lambda r: -r[1])
    ncat = sum(bool(v.get("never")) for v in reg[order[0]].values())
    fig2 = figure("dias-prorrogados", f"{d.name(order[0])} ha pasado el {pct(share[order[0]], 0)} de los días desde 2008 con un presupuesto prorrogado; {d.all(clean)}, ninguno",
                  bars([(a, v, None, "#17191f" if a == "Estado" else None) for a, v in rows], lambda v: pct(v, 0)), dek=f"Porcentaje de días entre el 1 de enero de 2008 y el {fecha(d.today)} sin ley de presupuestos del año en curso. {d.name(order[0])} no la aprobó en {ncat} de los {len(reg[order[0]])} años.", source=src)
    gov_at = lambda iso: next((surname(g) for g in d.gov if g["start"] <= iso and (not g["end"] or iso < g["end"])), "")  # noqa: E731
    prow = [[p["year"], (fecha(p["presented"]), p["presented"].replace("-", "")) if p["presented"] else "no se presentó", (num(p["late"]), p["late"]) if p["late"] is not None else "—", gov_at(p["deadline"]), join([link(DOC + act, what) for what, act in p["pause"]]) or "—", esc(cap(readable(p["outcome"])))] for p in reversed(pres)]
    pause = [p["year"] for p in pres if p["pause"]]
    never = [p["year"] for p in pres if not p["presented"]]
    ontime = [y for y in range(2012, max(p["year"] for p in pres) + 1) if y not in {p["year"] for p in pres}]
    draft = section("El Gobierno debe presentar el proyecto antes del 1 de octubre", prose(
        f"La Constitución obliga a llevar los presupuestos al Congreso al menos tres meses antes de que acaben los anteriores ({law('presupuesto')}). De los {len(ontime) + len(pres)} presupuestos desde 2012, **{NUMBER[len(ontime)]} llegaron a tiempo** ({ontime[0]} a {ontime[-1]}), {NUMBER[len(pres) - len(never)]} llegaron tarde y **{NUMBER[len(never)]} no se presentaron**: {join([str(y) for y in never])}.",
        f"En {NUMBER_M[len(pause)]} de esos {NUMBER[len(pres)]} casos ({join([str(y) for y in pause])}) el plazo venció con las Cortes disueltas o con el Gobierno en funciones, que no puede aprobar el proyecto ({law('gobierno')}). La tabla lo indica.",
        f"Para los de 2027 el plazo acabó el 30 de septiembre y las Cortes se disolvieron el {fecha(acts['dissolved'])} ([decreto]({DOC}BOE-A-2026-20742)). Desde el {fecha(acts['acting'])} el Gobierno está en funciones.",
        f"El Senado llevó el caso de 2024, 2025 y 2026 al Tribunal Constitucional. El tribunal admitió el conflicto en {fecha(acts['budget_conflict'][:7])} y no consta que haya decidido ([resolución]({DOC}BOE-A-2026-4670)). No hay sanción prevista. [Más sobre este y otros controles](/visualizaciones/democracia/)."),
        wide(table(["Presupuesto de", "Se presentó", ("Días tarde", "n"), "Gobierno en la fecha límite", "Situación en la fecha límite", "Qué pasó"], prow, sort=False, raw=(4, 5), caption="Proyectos presentados fuera de plazo o nunca, desde 2012."), "wide full"), id="proyecto")
    hist = section("También pasó antes", prose(
        f"Desde 1983, el Estado ha funcionado **{NUMBER[len(whole)]} años enteros** con presupuestos prorrogados: {join([str(y) for y in whole])}. Otros {NUMBER[len(lateyr)]} se aprobaron con el año empezado: {join([str(y['year']) for y in lateyr])}, entre {num(min(y['days'] for y in lateyr))} y {num(max(y['days'] for y in lateyr))} días tarde. Ocurrió con gobiernos del PSOE y del PP."),
        table(["Gobierno de España", ("Años", "n"), ("A tiempo", "n"), ("Con el año empezado", "n"), ("Sin ley en todo el año", "n")], gov_rows(d), sort=False, caption="Cada presupuesto se asigna a quien gobernaba el 1 de enero de ese año. En 1996, 2012 y 2018 cambió el Gobierno durante el año o acababa de cambiar."), id="historia")
    what = section("Qué significa prorrogar", prose(
        f"Si la ley no llega a tiempo, siguen en vigor los presupuestos del año anterior ({law('presupuesto')}; para las comunidades, {law('lofca')}). La administración no se para: paga sueldos, pensiones y contratos en marcha.",
        "Lo que falta es la votación anual sobre cuánto gastar y en qué. No hemos encontrado una cifra oficial de lo que cuesta."), id="que-significa")
    body = [stats(tiles), fig1, fig2, draft, hist, what,
            section("Qué no dicen estos datos", bullets(["Prorrogar no es ilegal: la ley lo prevé. Lo que se incumple es el plazo para presentar o aprobar los nuevos.",
                                                         "En las comunidades miramos la fecha de la ley, no la del proyecto. No sabemos cuántas veces el Gobierno autonómico lo presentó tarde y cuántas lo tumbó el Parlamento.",
                                                         "Un retraso puede venir de unas elecciones, de la falta de acuerdo o del propio Gobierno. El dato no lo distingue: compara varios años antes de juzgar uno.", f"{cap(d.all(none))} constan como prorrogadas en {this} también en el registro de presupuestos del [Ministerio de Hacienda](https://serviciostelematicosext.hacienda.gob.es/SGCIEF/PublicacionPresupuestos/aspx/MenuREP.aspx)."]), id="limites"),
            downloads([("presupuestos-comunidades.csv", "comunidades, año a año, con la ley"), ("presupuestos-estado.csv", "Estado desde 1983"), ("presupuestos-proyectos.csv", "proyectos fuera de plazo")])]
    return article(d, BUD, title="Presupuestos prorrogados: el Estado y las comunidades, año a año", crumb="Presupuestos prorrogados",
                   h1=f"El Estado sigue con los presupuestos de {lastlaw} y {NUMBER[len(now_bad)]} comunidades empezaron {this} sin los suyos",
                   description=f"Qué comunidades siguen con presupuestos prorrogados en {this}, cuánto tiempo ha pasado así cada una desde 2008 y cuándo no se presentaron los del Estado.",
                   dek=f"{cap(d.all(none))} siguen sin aprobarlos. {cap(d.all(c for c in now_bad if c not in none))} lo hicieron con el año empezado.", body=body,
                   faq=[("¿Desde cuándo están prorrogados los presupuestos del Estado?", f"Los últimos aprobados son los de {lastlaw}. Se han prorrogado en {join([str(y) for y in whole if y > lastlaw])}."),
                        (f"¿Qué comunidades tienen los presupuestos prorrogados en {this}?", f"A {fecha(d.today)} siguen sin ley de presupuestos de {this}: {d.all(none)}. Los aprobaron tarde {join([f'{d.the(c)} ({fecha(reg[c][this]["date"])})' for c in now_bad if c not in none][::-1])}."),
                        ("¿Qué pasa si no se aprueban los presupuestos?", f"Se prorrogan solos los del año anterior hasta que haya unos nuevos ({law('presupuesto')}). No hay sanción para quien no los presenta a tiempo."),
                        ("¿Cuántas veces se han prorrogado los presupuestos del Estado?", f"Todo el año, {NUMBER[len(whole)]} veces desde 1983: {join([str(y) for y in whole])}. Otras {NUMBER[len(lateyr)]} se aprobaron con el año empezado.")],
                   files=[("presupuestos-comunidades.csv", ""), ("presupuestos-estado.csv", ""), ("presupuestos-proyectos.csv", "")], sources=[("Índice de legislación autonómica, BOE", "https://www.boe.es/eli/"), ("Constitución Española, artículo 134", BOE + "BOE-A-1978-31229#a134")],
                   dataset=("Presupuestos prorrogados del Estado y de las comunidades", "Días de cada año sin ley de presupuestos nueva, en el Estado desde 1983 y en las 17 comunidades desde 2008, con enlace a cada ley."), temporal=f"1983/{this}",
                   keywords=["presupuestos prorrogados", "Presupuestos Generales del Estado", "comunidades autónomas"])


def gov_rows(d: Data) -> list[list]:
    out = []
    for g in d.gov:
        ys = [y for y in d.bud["state"] if g["start"] <= f"{y['year']}-01-01" and (not g["end"] or f"{y['year']}-01-01" < g["end"])]
        if ys:
            c = Counter(y["status"] for y in ys)
            out.append([f"{surname(g)} ({g['party']})", len(ys), c["a_tiempo"], c["tarde"], c["prorrogado"]])
    return out


# --- state investment -------------------------------------------------------------------------------------------------

INV = BASE + "inversion-ejecutada/"


def investment(d: Data) -> Page:
    inv = d.j["investment"]
    ys, pop = inv["years"], inv["pop"]
    plan_years = [y for y in ys if len(y) == 4 and ys[y]["01"][0] is not None]
    full = [y for y in ys if len(y) == 4]
    per = {}
    for c in d.names:
        people = sum(pop[c][y] for y in plan_years)
        ini, exe = (sum(ys[y][c][k] for y in plan_years) for k in (0, 1))
        per[c] = {"plan": ini / people, "done": exe / people, "rate": 100 * exe / ini, "all": sum(ys[y][c][1] for y in full) / sum(pop[c][y] for y in full)}
    regs = [c for c in d.names if c not in ("18", "19")]
    order = sorted(regs, key=lambda c: -per[c]["rate"])
    rich = sorted(regs, key=lambda c: -per[c]["done"])
    tot = inv["totals"]
    rate = {y: 100 * tot[y]["executed"] / tot[y]["initial"] for y in full}
    last = full[-1]
    uns = 100 * tot[last]["unsplit"][1] / tot[last]["executed"]
    empty = [y for y, p in inv["pages"].items() if not p["files"]]
    src = f"[Intervención General del Estado, distribución territorial de la inversión]({d.url(f'igae/pagina-{last}.html')}), descargada el {fecha(d.today)}"
    popsrc = f"; población: [INE]({d.url('poblacion-ccaa.json')})"
    tiles = [(f"{d.name(order[0])}", pct(per[order[0]]["rate"], 0), "de lo presupuestado se llegó a invertir"), (d.name(order[-1]), pct(per[order[-1]]["rate"], 0), "de lo presupuestado, la que menos"),
             ("Toda España", f"{pct(min(rate.values()), 0)} a {pct(max(rate.values()), 0)}", f"ejecución de cada año, entre {full[0]} y {last}"), ("Último dato publicado", "junio de 2022", f"las páginas de {join(empty)} no tienen ningún archivo")]
    span = f"{plan_years[0]}-{plan_years[-2]} y {plan_years[-1]}"
    tab = table(["Comunidad", ("Previsto por habitante y año", "n"), ("Invertido por habitante y año", "n"), ("% ejecutado", "n"), (f"Invertido por habitante, media {full[0]}-{last}", "n")],
                [[d.name(c), eur(per[c]["plan"]), eur(per[c]["done"]), (pct(per[c]["rate"], 0), per[c]["rate"]), eur(per[c]["all"])] for c in sorted(d.names, key=lambda c: -per[c]["rate"])])
    fig1 = figure("previsto-e-invertido", f"En {d.name(order[0])} se invirtió el {pct(per[order[0]]['rate'], 0)} de lo previsto y en {in_(d.name(order[-1]))} el {pct(per[order[-1]]['rate'], 0)}; por habitante, la que más recibió fue {d.name(rich[0])}",
                  dumb([(d.name(c), per[c]["plan"], per[c]["done"]) for c in sorted(regs, key=lambda c: -per[c]["done"])], "Previsto en el presupuesto", "Invertido", lambda v: eur(v)),
                  dek=f"Euros por habitante y año, media de {span}: los años con reparto previsto por comunidad. Van juntas la promesa, lo gastado y la población, que es lo que hace falta para comparar.", source=src + popsrc + ".", table_html=tab,
                  notes="Ordenadas por lo invertido por habitante. Una comunidad extensa y poco poblada necesita más dinero por persona para la misma red de carreteras o tren.")
    fig2 = figure("ejecucion-por-anio", f"Ningún año se ha gastado todo lo previsto: el máximo fue el {pct(max(rate.values()), 0)} en {max(rate, key=rate.get)} y el mínimo el {pct(min(rate.values()), 0)} en {min(rate, key=rate.get)}",
                  bars([(y, rate[y]) for y in full], lambda v: pct(v, 0), ref=("todo lo previsto", 100)), dek="Inversión del Estado y sus empresas ejecutada cada año, en porcentaje de la prevista.", source=src,
                  table_html=table(["Año", ("Previsto (mill. €)", "n"), ("Invertido (mill. €)", "n"), ("% ejecutado", "n"), ("Sin asignar a una comunidad (mill. €)", "n")], [[y, num(tot[y]["initial"] / 1e6), num(tot[y]["executed"] / 1e6), pct(rate[y], 1), num(tot[y]["unsplit"][1] / 1e6)] for y in full]))
    # the same sums with and without the high-speed rail body, over every territory
    add = lambda t, k, codes: sum((t[y].get(c) or [0, 0])[k] for y in plan_years for c in codes)  # noqa: E731
    fast = {c: [add(inv["rail"], k, [c]) for k in (0, 1)] for c in d.names}
    rest = {c: 100 * (add(ys, 1, [c]) - fast[c][1]) / (add(ys, 0, [c]) - fast[c][0]) for c in regs}
    plan_all, gap_all = add(ys, 0, d.names), add(ys, 0, d.names) - add(ys, 1, d.names)
    plan_fast, gap_fast = sum(v[0] for v in fast.values()), sum(v[0] - v[1] for v in fast.values())
    slow, over = min(rest, key=rest.get), sorted((c for c in regs if rest[c] > 100 > per[c]["rate"]), key=lambda c: -rest[c])
    fig3 = figure("alta-velocidad", f"De cada 100 € que faltaron por invertir en las comunidades, {num(100 * gap_fast / gap_all)} eran de la alta velocidad. Sin contarla, {in_(d.name(slow))} {'sigue siendo' if slow == order[-1] else 'es'} la que menos ejecuta",
                  dumb([(d.name(c), per[c]["rate"], rest[c]) for c in sorted(regs, key=lambda c: -rest[c])], "Con la alta velocidad", "Sin ella", lambda v: pct(v, 0), refs=[("todo lo previsto, el 100 %", 100)]),
                  dek=f"Porcentaje de lo previsto que se invirtió en {span}, con toda la inversión y sin la de Adif Alta Velocidad. Esa entidad tenía el {pct(100 * plan_fast / plan_all, 0)} de lo previsto y dejó sin invertir {num(gap_fast / 1e6)} de los {num(gap_all / 1e6)} millones que faltaron. No entra la inversión que los informes dejan sin asignar a una comunidad.", source=src,
                  notes=f"{cap(d.all(over))} pasan del 100 % en todo lo demás. Donde los dos puntos coinciden, el presupuesto tenía muy poca alta velocidad o ninguna." if over else "",
                  table_html=table(["Comunidad", ("Alta velocidad: prevista (mill. €)", "n"), ("Invertida (mill. €)", "n"), ("% ejecutado", "n"), ("Lo demás, % ejecutado", "n")],
                                   [[d.name(c), num(fast[c][0] / 1e6), num(fast[c][1] / 1e6), (pct(100 * fast[c][1] / fast[c][0], 0), 100 * fast[c][1] / fast[c][0]) if fast[c][0] else "—", (pct(rest[c], 0), rest[c])] for c in sorted(regs, key=lambda c: -fast[c][0])]))
    head = [c for c in order if per[c]["rate"] > 100]
    low = order[::-1][:4]
    each = {y: {c: 100 * ys[y][c][1] / ys[y][c][0] for c in regs} for y in plan_years}
    ytab = table(["Comunidad", *[(y, "n") for y in plan_years]], [[d.name(c), *[(pct(each[y][c], 0), each[y][c]) for y in plan_years]] for c in order[::-1]], caption="Porcentaje de la inversión prevista que se ejecutó cada año. En 2019 y 2020 no hubo presupuesto nuevo, así que no había reparto por comunidad con el que comparar.")
    gap = section("Desde 2022 no se publica", prose(
        f"El último archivo con el reparto por comunidades es el del primer semestre de 2022. El {d.src('igae/catalogo-2026.pdf', 'catálogo de publicaciones de 2026')}, de la propia Intervención General, lo confirma: «A partir de 2023 esta publicación ha dejado de elaborarse». No explica por qué.",
        f"La ley no ha cambiado: la Intervención General tiene que dar esta información a las Cortes cada seis meses ({law('inversion')}). Sus páginas de {join([f'[{y}]({d.url(f"igae/pagina-{y}.html")})' for y in empty])} aún citan esa obligación, pero no contienen ningún archivo. No sabemos si diputados y senadores reciben el dato por otra vía."), id="sin-publicar")
    body = [stats(tiles), fig1, fig3, fig2, section("No es cosa de un año", prose(f"{cap(d.all(low))} son las comunidades donde menos se ha cumplido lo previsto en el conjunto de esos años. {cap(d.all(head))} pasan del 100 %."), f'<div class="full">{ytab}</div>', id="por-anio"), gap,
            section("Qué no dicen estos datos", bullets([
                "Presupuestar no obliga a gastar: es un compromiso, no un límite legal. El dato tampoco explica por qué una obra se retrasa.",
                f"El Estado encargó al Gobierno vasco construir el tramo guipuzcoano de la alta velocidad ([convenio de {fecha(d.j['acts']['basque_rail'][:7])}]({DOC}BOE-A-2018-1053)). Los informes no explican cómo se cuentan esas obras, y eso puede afectar al porcentaje del País Vasco.",
                f"En {last}, el {pct(uns, 0)} de lo invertido no se asigna a ninguna comunidad.", "Solo cuenta la inversión directa del Estado y sus empresas, como Adif, Renfe o Puertos del Estado. No incluye la de la propia comunidad ni las transferencias.",
                f"Los porcentajes salen de sumar {span}. Con un solo año la foto cambia: mira la tabla."]), id="limites"),
            downloads([("inversion-estatal.csv", "inversión prevista y ejecutada por comunidad y año")])]
    return article(d, INV, title="Ejecución de las inversiones del Estado por comunidades", crumb="Inversión prometida y ejecutada",
                   h1=f"El Estado invirtió el {pct(per[order[0]]['rate'], 0)} de lo previsto en {d.name(order[0])} y el {pct(per[order[-1]]['rate'], 0)} en {in_(d.name(order[-1]))}, y desde 2022 no publica el dato",
                   description=f"Inversión del Estado prevista y ejecutada en cada comunidad entre {full[0]} y {last}, en porcentaje y por habitante. Desde junio de 2022 no hay datos publicados.",
                   dek=f"Son datos de {span}. Por habitante, donde más se invirtió fue en {d.all(rich[:3])}; donde menos, en {d.all(rich[-3:][::-1])}.", body=body,
                   faq=[("¿Qué comunidad tiene la ejecución más baja?", f"{cap(in_(d.name(order[-1])))}, con el {pct(per[order[-1]]['rate'], 0)} de lo previsto en {span}. Le siguen {join([f'{d.the(c)} ({pct(per[c]["rate"], 0)})' for c in order[::-1][1:4]])}. Sin contar la alta velocidad, el dato {of_(d.name(slow))} es el {pct(rest[slow], 0)}{', también el más bajo' if slow == order[-1] else ', el más bajo'}."),
                        ("¿Dónde invierte más el Estado por habitante?", f"En {d.the(rich[0])}: {eur(per[rich[0]]['done'])} por habitante y año de media en {span}. En {d.the(rich[1])} fueron {eur(per[rich[1]]['done'])} y en {d.the(rich[-1])}, {eur(per[rich[-1]]['done'])}."),
                        ("¿Por qué no hay datos de 2023, 2024 y 2025?", "Porque la Intervención General dejó de elaborar el informe a partir de 2023. Lo dice en su catálogo de publicaciones, sin explicar el motivo.")],
                   files=[("inversion-estatal.csv", "")], sources=[("Distribución territorial de la inversión del sector público estatal, IGAE", d.url(f"igae/pagina-{last}.html"))],
                   dataset=("Inversión del Estado prevista y ejecutada por comunidades", f"Inversión real del sector público estatal prevista y ejecutada en cada comunidad, {full[0]}-{last} y primer semestre de 2022, con población."), temporal=f"{full[0]}/2022-06",
                   keywords=["inversión del Estado", "ejecución presupuestaria", "comunidades autónomas"])


# --- transparency -----------------------------------------------------------------------------------------------------

TRA = BASE + "transparencia/"
FOLLOW_CUT = "2026-09-30"   # date the Council gives on the page of the compliance files; the files themselves do not carry it


def transparency(d: Data) -> Page:
    t = d.j["transparency"]
    fol, last = t["follow"], t["last"]
    ys = sorted(fol["state"])
    since = [y for y in ys if y >= "2023"]
    add = lambda k: [sum(fol[k][y][i] for y in since) for i in range(3)]  # noqa: E731
    s3, l3 = add("state"), add("local")
    share = lambda v: 100 * v[1] / sum(v)  # noqa: E731
    this = ys[-1]
    sil = t["silence"]
    quiet = lambda k, y: 100 * sil[k][y][0] / sil[k][y][1]  # noqa: E731
    won = lambda k, y: 100 * t["outcome"][k][y][0] / t["outcome"][k][y][1]  # noqa: E731
    src = d.src("cumplimiento-age.xlsx", "Consejo de Transparencia, cumplimiento de resoluciones estatales") + "; " + d.src("cumplimiento-ccaa.xlsx", "autonómicas y locales")
    src2 = d.src("resoluciones-age.xlsx", "Consejo de Transparencia, resoluciones estatales") + "; " + d.src("resoluciones-ccaa.xlsx", "autonómicas y locales")
    tiles = [("Administración del Estado", num(s3[1]), f"resoluciones sin cumplimiento acreditado desde {since[0]}: el {pct(share(s3), 0)}"), ("Comunidades y ayuntamientos", num(l3[1]), f"desde {since[0]}: el {pct(share(l3), 0)}, en los territorios que dependen del Consejo estatal"),
             ("Reclamaciones por silencio", pct(quiet("state", this), 0), f"de las estatales de {this}; en {ys[0]} eran el {pct(quiet('state', ys[0]), 0)}"), ("El Consejo da la razón a quien reclama", pct(won("state", this), 0), f"de las resoluciones estatales de {this}, del todo o en parte")]
    tab = table(["Año de la resolución", ("Estado: cumplidas", "n"), ("No consta", "n"), ("En los tribunales", "n"), ("Comunidades y ayuntamientos: cumplidas", "n"), ("No consta", "n"), ("En los tribunales", "n")],
                [[y, *fol["state"][y], *(fol["local"].get(y) or ["—"] * 3)] for y in reversed(ys)])
    pts = lambda k: [(int(y), share(fol[k][y]) if y in fol[k] else None) for y in ys]  # noqa: E731
    fig1 = figure("cumplimiento", f"El Estado no ha acreditado el {pct(share(s3), 0)} de lo que se le ordenó desde {since[0]}; comunidades y ayuntamientos, el {pct(share(l3), 0)}",
                  timeline([{"name": "Comunidades y ayuntamientos", "color": ORANGE, "points": pts("local")}, {"name": "Estado", "color": BLUE, "points": pts("state")}], lambda v: pct(v, 0), govs=d.gov, at=.5),
                  dek=f"Porcentaje de resoluciones a favor del ciudadano en las que no consta que la administración haya entregado la información. Situación a {fecha(FOLLOW_CUT)} de las resoluciones dictadas hasta el {fecha(last['follow'])}.", source=src, table_html=tab,
                  notes="Los años recientes pueden mejorar: algunas administraciones cumplen con meses de retraso. Las franjas grises indican quién presidía el Gobierno de España, que no responde de comunidades y ayuntamientos.")
    mins = {m: [sum(v.get(y, [0, 0, 0])[i] for y in since) for i in range(3)] for m, v in t["ministries"].items()}
    big = sorted((m for m, v in mins.items() if sum(v) >= 40 and m != "Otros organismos"), key=lambda m: -share(mins[m]))
    zero = [m for m in big if not mins[m][1]]
    fig2 = figure("ministerios", f"{join([f'{m} ({pct(share(mins[m]), 0)})' for m in big[:2]])} son los ministerios con mayor proporción de resoluciones sin cumplimiento acreditado",
                  bars([(m, share(mins[m]), None, None, f"{mins[m][1]} de {sum(mins[m])}") for m in big], lambda v: pct(v, 0)),
                  dek=f"Resoluciones de {since[0]} a junio de {this} en las que no consta cumplimiento, sobre el total de cada ministerio. Solo los que tienen 40 o más.", source=d.src("cumplimiento-age.xlsx", "Consejo de Transparencia"),
                  notes="Cada ministerio incluye sus organismos y empresas. Los nombres se han unido por materia cuando cambió la estructura del Gobierno.")
    fig3 = figure("silencio", f"El {pct(quiet('state', this), 0)} de las reclamaciones contra el Estado resueltas en {this} fue por no recibir respuesta; en {ys[0]}, el {pct(quiet('state', ys[0]), 0)}",
                  timeline([{"name": "Comunidades y ayuntamientos", "color": ORANGE, "points": [(int(y), quiet("local", y) if y in sil["local"] else None) for y in ys]}, {"name": "Estado", "color": BLUE, "points": [(int(y), quiet("state", y)) for y in ys]}], lambda v: pct(v, 0), govs=d.gov, at=.5),
                  dek=f"Porcentaje de reclamaciones resueltas cuyo motivo fue el silencio: la administración no contestó en plazo. {this} llega hasta {kit.MONTHS[int(last['state'][5:]) - 1]}.", source=src2,
                  table_html=table(["Año", ("Estado: por silencio", "n"), ("Con motivo anotado", "n"), ("%", "n"), ("Comunidades y ayuntamientos: por silencio", "n"), ("Con motivo anotado", "n"), ("%", "n")],
                                   [[y, *map(num, sil["state"][y][:2]), pct(quiet("state", y), 0), *((num(sil["local"][y][0]), num(sil["local"][y][1]), pct(quiet("local", y), 0)) if y in sil["local"] else ("—",) * 3)] for y in reversed(ys)]))
    regs = {c: [sum(v.get(y, [0, 0, 0])[i] for y in since) for i in range(3)] for c, v in t["regions"].items()}
    rr = sorted((c for c in regs if sum(regs[c]) >= 20), key=lambda c: -share(regs[c]))
    regions = section("Por comunidad: solo donde el Consejo tiene competencia", prose(
        "La mayoría de comunidades tiene su propio órgano de transparencia. El Consejo estatal solo resuelve las reclamaciones de las que firmaron un convenio con él. Por eso no hay una comparación de las 17, y este deber no está en la tabla general."),
        table(["Territorio", ("Cumplidas", "n"), ("No consta", "n"), ("En los tribunales", "n"), ("% sin acreditar", "n")], [[d.name(c), *regs[c], (pct(share(regs[c]), 0), share(regs[c]))] for c in rr], caption=f"Resoluciones de {min(y for v in t['regions'].values() for y in v)} a junio de {this} (antes, los archivos no dicen la comunidad) que obligaban al gobierno autonómico o a los ayuntamientos de cada territorio. Solo los que tienen 20 o más. Fuente: {d.src('cumplimiento-ccaa.xlsx', 'Consejo de Transparencia')}."), id="comunidades")
    law_ = section("Qué dice la ley", prose(
        f"Cualquiera puede pedir información pública. La administración tiene **un mes** para contestar, ampliable a otro si la petición es compleja ({law('transparencia')}). Si no contesta, la petición se da por rechazada y se puede reclamar ante el Consejo de Transparencia.",
        "Si la administración no cumple una resolución del Consejo ni la recurre ante un juez, la ley de transparencia no prevé ninguna multa. El Consejo publica qué resoluciones siguen sin cumplirse, y de ahí salen estos datos."), id="ley")
    body = [stats(tiles), fig1, fig2, fig3, regions, law_, section("Qué no dicen estos datos", bullets([
        "«No consta» significa que el Consejo no ha recibido prueba de que se entregara la información. No siempre es una negativa.", "Quien no reclama no aparece: puede haber más solicitudes sin respuesta de las que se ven aquí.",
        "Los archivos descargables tienen algunas resoluciones menos que las tablas de la web del Consejo (por ejemplo, 599 frente a 606 estatales en 2022). Usamos los archivos.", "Con pocas resoluciones, un solo caso cambia mucho el porcentaje. Por eso dejamos fuera a los organismos con menos de 40."]), id="limites"),
        downloads([("transparencia-cumplimiento.csv", "cumplimiento por organismo y año"), ("transparencia-silencio.csv", "silencio y resultado")])]
    return article(d, TRA, title="Consejo de Transparencia: qué administraciones no cumplen", crumb="Transparencia",
                   h1=f"No consta que se cumplieran {num(s3[1] + l3[1])} resoluciones de transparencia dictadas desde {since[0]}",
                   description=f"Resoluciones del Consejo de Transparencia sin cumplimiento acreditado, por ministerio y comunidad, y solicitudes sin contestar, de {ys[0]} a {this}.",
                   dek=f"Daban la razón a quien pedía información: {num(s3[1])} obligaban al Estado y {num(l3[1])}, a comunidades y ayuntamientos. En {this}, el {pct(quiet('state', this), 0)} de las reclamaciones resueltas contra el Estado llegó porque nadie había contestado.", body=body,
                   faq=[("¿Cuánto tarda la Administración en responder a una petición de información?", f"La ley le da un mes, ampliable a dos ({law('transparencia')}). Si no responde, se puede reclamar ante el Consejo de Transparencia."),
                        ("¿Qué pasa si no cumple una resolución del Consejo de Transparencia?", "El Consejo lo hace público en su web. La ley de transparencia no prevé multas para ese caso."),
                        ("¿Qué ministerio cumple menos?", f"Entre los que tienen 40 resoluciones o más desde {since[0]}, {big[0]}: en {mins[big[0]][1]} de {sum(mins[big[0]])} no consta el cumplimiento." + (f" En {join(zero)} consta en todas." if zero else ""))],
                   files=[("transparencia-cumplimiento.csv", ""), ("transparencia-silencio.csv", "")], sources=[("Seguimiento del cumplimiento, Consejo de Transparencia y Buen Gobierno", d.url("cumplimiento-age.xlsx"))],
                   dataset=("Cumplimiento de las resoluciones del Consejo de Transparencia", "Resoluciones cumplidas, sin constancia de cumplimiento o recurridas, por ministerio y territorio, y reclamaciones por silencio."), temporal=f"{ys[0]}/{last['follow']}",
                   keywords=["Consejo de Transparencia", "acceso a la información", "silencio administrativo", "incumplimiento"])


# --- surgery over 180 days --------------------------------------------------------------------------------------------

SUR = BASE + "operaciones-mas-de-180-dias/"


def surgery(d: Data) -> Page:
    s = d.j["surgery"]
    cuts = sorted(s)
    a, b = cuts[0], cuts[-1]
    n = lambda cut, cs, ops=None: sum(v[0] for c in cs for o, v in s[cut][c].items() if not ops or o in ops)  # noqa: E731
    o6 = lambda cut, cs, ops=None: sum(v[0] * (v[1] or 0) / 100 for c in cs for o, v in s[cut][c].items() if not ops or o in ops)  # noqa: E731
    al = list(d.names)
    rate = {cut: {c: 100 * o6(cut, [c]) / n(cut, [c]) for c in al} for cut in cuts}
    es = {cut: (n(cut, al), o6(cut, al), 100 * o6(cut, al) / n(cut, al)) for cut in cuts}
    order = sorted(al, key=lambda c: -rate[b][c])
    big = sorted(al, key=lambda c: -o6(b, [c]))
    ops = sorted(s[b]["01"], key=lambda o: -100 * o6(b, al, [o]) / n(b, al, [o]))
    opr = {o: 100 * o6(b, al, [o]) / n(b, al, [o]) for o in ops}
    r100 = lambda v: num(round(v, -2))  # noqa: E731
    src = d.src(f"sisle-ccaa-{b}.pdf", "Ministerio de Sanidad, listas de espera por comunidad")
    tiles = [("Esperan más de seis meses", f"unas {r100(es[b][1])}", f"personas, el {pct(es[b][2])} de las {num(es[b][0])} que esperan una de estas cinco operaciones"), (d.name(order[0]), pct(rate[b][order[0]]), "el porcentaje más alto"),
             (cap(ops[0]), pct(opr[ops[0]]), "lleva más de seis meses en toda España"), ("Hace un año", pct(es[a][2]), f"en {fecha(a)}: unas {r100(es[a][1])} personas")]
    tab = table(["Comunidad", ("% con más de seis meses", "n"), (f"%, {fecha(a)}", "n"), ("Personas en espera", "n"), ("Más de seis meses (cálculo propio)", "n"), *[(cap(o) + ", %", "n") for o in ops[:3]]],
                [[d.name(c), (num1(rate[b][c]), rate[b][c]), num1(rate[a][c]), num(n(b, [c])), num(o6(b, [c])), *[num1(s[b][c][o][1]) if s[b][c][o][1] is not None else "—" for o in ops[:3]]] for c in order])
    up = [c for c in order if round(rate[b][c], 1) > round(rate[a][c], 1)]
    down = [c for c in order if round(rate[b][c], 1) < round(rate[a][c], 1)]
    fig1 = figure("por-comunidad", f"En {d.name(order[0])}, el {pct(rate[b][order[0]], 0)} de los pacientes ha pasado de los seis meses; en {d.name(order[-2])}, el {pct(rate[b][order[-2]], 0)}. En un año ha subido en {len(up)} territorios y bajado en {len(down)}",
                  dumb([(d.name(c), rate[a][c], rate[b][c]) for c in order], cap(fecha(a)), cap(fecha(b)), lambda v: pct(v)),
                  dek="Porcentaje de quienes esperan una de las cinco operaciones con plazo máximo de 180 días y llevan más de seis meses. Lo que marca la norma es cero.", source=src + f". Límite: {law('operaciones')}.", table_html=tab,
                  notes="El porcentaje de cada comunidad combina las cinco operaciones según sus pacientes. Los números de personas son cálculo propio: pacientes por el porcentaje publicado, que está redondeado.")
    fig2 = figure("por-operacion", f"La espera larga se concentra en las prótesis: el {pct(opr[ops[0]], 0)} en {ops[0].split(' de ')[-1]} y el {pct(opr[ops[1]], 0)} en {ops[1].split(' de ')[-1]}",
                  bars([(cap(o), opr[o], None, None, f"{num(n(b, al, [o]))} en espera") for o in ops], lambda v: pct(v)), dek=f"Porcentaje con más de seis meses de espera en toda España, {fecha(b)}.", source=src)
    people_ = section("En número de personas", prose(f"Las que suman más casos: {join([f'{d.the(c)} (unos {r100(o6(b, [c]))})' for c in big[:4]])}. Entre las cuatro reúnen el {pct(100 * sum(o6(b, [c]) for c in big[:4]) / es[b][1], 0)} de quienes esperan más de seis meses."), id="personas")
    law_ = section("Qué garantiza la ley", prose(
        f"Desde 2011, cinco operaciones tienen un plazo máximo de **180 días naturales** en toda España: cataratas, prótesis de cadera y de rodilla, válvulas del corazón y bypass coronario ({law('operaciones')}). Cada comunidad puede fijar plazos más cortos o cubrir más operaciones, pero no alargar este.",
        f"El plazo empieza cuando el paciente entra en el registro de espera, no en la primera consulta. Si rechaza operarse en otro centro que le ofrezcan, pierde la garantía, aunque sigue en la lista ([artículo 6]({BOE}BOE-A-2011-14190#a6))."), id="ley")
    body = [stats(tiles), fig1, fig2, people_, law_, section("Qué no dicen estos datos", bullets([
        "No todos los casos de más de seis meses son un incumplimiento: quien rechaza otro centro pierde la garantía y sigue en la lista. El Ministerio no los separa.", "Seis meses no son 180 días exactos: el Ministerio publica el corte en meses.", "Quienes ya se operaron no aparecen, tampoco si esperaron más de 180 días. La foto es de quien sigue esperando ese día.",
        "La espera hasta la primera consulta y las pruebas no se cuenta aquí.", "Cada comunidad registra sus listas y puede hacerlo de forma distinta."]) + prose("[Más datos de esperas y gasto sanitario](/visualizaciones/sanidad/)."), id="limites"),
        downloads([("operaciones-180-dias.csv", "pacientes y porcentaje por comunidad y operación")])]
    return article(d, SUR, title="Operaciones con más de 180 días de espera, por comunidades", crumb="Operaciones con plazo máximo",
                   h1=f"Unas {r100(es[b][1])} personas llevan más de seis meses esperando una operación que la ley obliga a hacer en 180 días",
                   description=f"Lista de espera de cataratas, cadera, rodilla y corazón: qué porcentaje pasa de seis meses en cada comunidad, del {pct(rate[b][order[-1]])} en {d.the(order[-1])} al {pct(rate[b][order[0]])} en {d.the(order[0])}.",
                   dek=f"Son cataratas, prótesis de cadera y rodilla, válvulas y bypass. En {fecha(b)}, el {pct(es[b][2])} de los pacientes llevaba más de seis meses; un año antes, el {pct(es[a][2])}.", body=body,
                   faq=[("¿Qué operaciones tienen un plazo máximo de 180 días?", f"Cataratas, prótesis de cadera, prótesis de rodilla, válvulas del corazón y bypass coronario ({law('operaciones')})."),
                        ("¿En qué comunidad se espera más?", f"{join([f'{d.name(c)} ({pct(rate[b][c])})' for c in order[:3]])}. Las que menos: {join([f'{d.name(c)} ({pct(rate[b][c])})' for c in order[-3:][::-1]])}."),
                        ("¿Ha mejorado en el último año?", f"No en conjunto: del {pct(es[a][2])} en {fecha(a)} al {pct(es[b][2])} en {fecha(b)}. En {d.name(min(al, key=lambda c: rate[b][c] - rate[a][c]))} es donde más ha bajado.")],
                   files=[("operaciones-180-dias.csv", "")], sources=[("Listas de espera del Sistema Nacional de Salud por comunidades, Ministerio de Sanidad", d.url(f"sisle-ccaa-{b}.pdf"))],
                   dataset=("Operaciones con plazo máximo de 180 días: esperas por comunidad", "Pacientes en espera y porcentaje con más de seis meses en las cinco operaciones con plazo máximo legal, por comunidad."), temporal=f"{a}/{b}",
                   keywords=["lista de espera quirúrgica", "180 días", "cataratas", "prótesis de rodilla", "comunidades autónomas"])


# --- temporary public staff -------------------------------------------------------------------------------------------

TEM = BASE + "temporalidad-empleo-publico/"


def temporary(d: Data) -> Page:
    t = d.j["temporary"]
    qs, ser = t["quarters"], t["series"]
    last = qs[-1]
    ref = "2021" + last[4:]   # same quarter before the law, so the season does not decide
    i0, es = qs.index(ref), ser["ES"]
    now, old = ({c: v[i] for c, v in ser.items()} for i in (-1, i0))
    fu = d.j["funds"]
    cut, off = next(r for r in fu["rows"] if r["mark"] == "hito 144"), fu["temporary"]
    qn = lambda q: f"{ {'1': 'primer', '2': 'segundo', '3': 'tercer', '4': 'cuarto'}[q[-1]] } trimestre de {q[:4]}"  # noqa: E731
    order = sorted(d.names, key=lambda c: -now[c])
    peak, low = max(range(len(qs)), key=lambda i: es[i]), min(range(len(qs)), key=lambda i: es[i])
    up = [c for c in order if now[c] > old[c]]
    src = f"[INE, Encuesta de Población Activa, tabla 65330](https://www.ine.es/jaxiT3/Tabla.htm?t=65330), descargada el {fecha(d.files['epa-65330.json']['descargado'][:10])}"
    tiles = [("Empleados públicos temporales", pct(now["ES"]), f"{qn(last)}; en el mismo trimestre de 2021, {pct(old['ES'])}"), ("Objetivo de la ley", "8 %", "de las plazas estructurales, una medida más estrecha que esta"),
             (d.name(order[0]), pct(now[order[0]]), "la comunidad con más"), ("Fondos europeos recortados, en millones de €", num1(cut["cut"] / 1e6), "porque la ley no castiga el abuso de forma eficaz, según la Comisión Europea")]
    fig1 = figure("serie", f"La temporalidad pública bajó del {pct(es[peak], 0)} en {qs[peak][:4]} al {pct(now['ES'], 0)}, pero sigue por encima del {pct(es[low], 0)} de {qs[low][:4]}",
                  timeline([{"name": "España", "color": BLUE, "points": [(quarter(q), v) for q, v in zip(qs, es)]}], lambda v: pct(v, 0), govs=d.gov, refs=[("Objetivo legal: 8 % de las plazas", 8, 2022)], breaks=[(2022.0, "Ley 20/2021")]),
                  dek="Porcentaje de asalariados del sector público con contrato temporal, por trimestre, desde 2002. El plazo para terminar los procesos de estabilización acabó el 31 de diciembre de 2024.", source=src + f". Objetivo: {law('temporalidad')}.",
                  table_html=table(["Trimestre", ("España", "n")], [[(cap(qn(q)), q.replace("T", "")), pct(v)] for q, v in reversed(list(zip(qs, es)))]))
    fig2 = figure("por-comunidad", f"Ha bajado en {19 - len(up)} de 19 territorios desde el {qn(ref)}; el más bajo es {d.the(order[-1])}, con el {pct(now[order[-1]])}",
                  dumb([(d.name(c), old[c], now[c]) for c in order], cap(qn(ref)), cap(qn(last)), lambda v: pct(v), refs=[("objetivo legal, el 8 % de las plazas estructurales", 8)]), dek="Se compara el mismo trimestre para que el verano, con más contratos temporales, no engañe." + (f" Ha subido en {d.all(up)}." if up else ""), source=src,
                  table_html=table(["Territorio", (cap(qn(last)), "n"), (cap(qn(ref)), "n"), ("Cambio (puntos)", "n")], [[d.name(c), pct(now[c]), pct(old[c]), signed(old[c], now[c], dec)] for c in order]))
    at = lambda q: es[qs.index(q)]  # noqa: E731
    same = last[4:]
    base = bases([(qn(y + same), at(y + same), now["ES"]) for y in ("2002", "2007", "2013", "2019", "2021", "2024")], pct, what="Temporales en el sector público en España: mismo trimestre de otros años frente al último.", points=True)
    mid = {q: v for q, v in zip(qs, es)}
    gov = by_government([(f"{q[:4]}-{int(q[-1]) * 3:02d}-28", v) for q, v in mid.items()], d.gov, pct, what="Temporalidad del sector público en España", change=lambda v: f"{dec(v)} puntos")
    cases = {r["id"]: r for r in d.inf["spain"]}
    two = [cases[k] for k in ("INFR(2014)4334", "INFR(2014)4224") if k in cases]
    europe = section(f"Bruselas ha recortado {num1(cut['cut'] / 1e6)} millones y ha llevado el caso al Tribunal", prose(
        f"España se comprometió con la Unión Europea a aprobar una ley que redujera los contratos temporales y castigara su abuso. En julio de 2025 la Comisión concluyó que el castigo no es eficaz, [retuvo el dinero]({d.url(cut['held_url'])}) y dio seis meses para corregirlo. El {fecha(cut['end_on'])} lo [recortó de forma definitiva]({d.url(cut['end_url'])}). Reconoce que la temporalidad ha bajado, pero dice que eso no prueba que el abuso se castigue.",
        f"La Comisión Europea tiene abiertos desde {two[0]['opened'][:4]} expedientes a España por el abuso de contratos temporales en el sector público. El {fecha(two[0]['last'])} decidió demandarla ante el Tribunal de Justicia. [Ver todos los expedientes](/{EU})."), id="europa") if two and two[0]["stage"] == "ante el Tribunal" else ""
    body = [stats(tiles), fig1, fig2, section("Según desde dónde se mire", base + gov, id="bases"), europe,
            section("Dónde se concentra", prose(
                f"El Ministerio de Función Pública da el dato por administración: un **{pct(off['regions'], 0)}** de temporales en las comunidades y un **{pct(off['state'])}** en la Administración General del Estado. En educación son el {pct(off['schools'], 0)} y en sanidad, el {pct(off['health'], 0)} ([nota del {fecha(off['date'])}]({d.url('nota-temporalidad-2026-06-30.pdf')})). No da el de los ayuntamientos."), id="administraciones"),
            section("Tres medidas que no son iguales", prose(
                f"La ley pide que los temporales ocupen **menos del 8 % de las plazas estructurales**, las que hacen falta siempre ({law('temporalidad')}). La encuesta del INE cuenta **todos los contratos temporales**, también las sustituciones por baja o los programas con fecha de fin.",
                f"El Gobierno envió a la Comisión Europea una tercera cifra, el **{pct(off['sent'], 2)}** en {fecha(off['month'])}, más alta que la de la encuesta. La decisión de la Comisión no detalla cómo se calcula.",
                "Por eso el 27 % no se puede restar del 8 % sin más. No hemos encontrado una estadística oficial, por comunidades, de la tasa que fija la ley. Lo que sí se puede ver es la distancia y hacia dónde va.") if round(now["ES"]) == 27 else "", id="medidas"),
            section("Qué no dicen estos datos", bullets(["Es una encuesta: en comunidades pequeñas el dato de un trimestre puede moverse varios puntos por azar.", "Mezcla las tres administraciones: en una comunidad cuentan también los empleados del Estado y de los ayuntamientos.",
                                                         "La encuesta no separa sanidad, educación y el resto."]) + prose("[Más sobre empleo y contratos](/visualizaciones/empleo/)."), id="limites"),
            downloads([("temporalidad-empleo-publico.csv", "serie trimestral por comunidad")])]
    return article(d, TEM, title=f"Temporalidad en el empleo público por comunidades ({last[:4]})", crumb="Temporalidad en el empleo público",
                   h1=f"El {pct(now['ES'], 0)} de los empleados públicos es temporal; la ley pide bajar del 8 % de las plazas",
                   description=f"Porcentaje de temporales en el sector público en cada comunidad, del {pct(now[order[-1]])} en {d.the(order[-1])} al {pct(now[order[0]])} en {d.the(order[0])}, desde 2002 y con el objetivo legal del 8 %.",
                   dek=f"El plazo para reducirla acabó en 2024. Desde 2021 ha bajado {num1(old['ES'] - now['ES'])} puntos. La Comisión Europea ha recortado {num1(cut['cut'] / 1e6)} millones de euros a España por esta reforma.", body=body,
                   faq=[("¿Cuántos empleados públicos son temporales?", f"El {pct(now['ES'])} en el {qn(last)}, según la Encuesta de Población Activa."), ("¿Qué dice la ley sobre los interinos?", f"Que la cobertura temporal debe estar por debajo del 8 % de las plazas estructurales y que los procesos para lograrlo debían acabar antes del 31 de diciembre de 2024 ({law('temporalidad')})."),
                        ("¿Qué comunidad tiene más temporales en el sector público?", f"{join([f'{d.name(c)} ({pct(now[c])})' for c in order[:3]])}.")],
                   files=[("temporalidad-empleo-publico.csv", "")], sources=[("Encuesta de Población Activa, INE", "https://www.ine.es/jaxiT3/Tabla.htm?t=65330")],
                   dataset=("Temporalidad en el empleo público por comunidades", "Porcentaje de asalariados del sector público con contrato temporal, por comunidad y trimestre."), temporal=f"2002/{last[:4]}", keywords=["temporalidad", "empleo público", "interinos", "comunidades autónomas"])


# --- bodies past their term -------------------------------------------------------------------------------------------

BOD = BASE + "organos-con-mandato-caducado/"
CHAMBERS = "2026-12-23"   # first sitting of the new Cortes, set by article 5 of the decree that dissolved the old ones


def chart_name(body: str) -> str:
    """Short name for a chart label: "Tribunal Constitucional: elegidos por el Senado" -> "Constitucional (Senado)"."""
    head, _, part = body.partition(": elegidos ")
    head = {"Consejo General del Poder Judicial": "Consejo del Poder Judicial", "Tribunal Constitucional": "Constitucional", "Consejo de RTVE": "RTVE"}.get(head, head)
    return head + (f" ({part.removeprefix('por el ') if part.startswith('por') else 'elegidos ' + part})" if part else "")


def bodies(d: Data) -> Page:
    rows, checked = d.j["bodies"]["rows"], d.j["bodies"]["checked_to"]
    due = [r for r in rows if "2000-01-01" <= r["end"] <= d.today]
    late = sorted((r for r in due if r["days"]), key=lambda r: -r["days"])
    now = sorted((r for r in rows if r["ongoing"]), key=lambda r: -r["days"])
    worst, tc, oth = late[0], next(r for r in now if "Constitucional" in r["body"]), next(r for r in now if r["body"] == "Defensor del Pueblo")
    acts, votes = d.j["acts"], sum(1 for r in due if not r["body"].endswith(("elegidos por el Gobierno", "elegidos por el Poder Judicial")) and "RTVE" not in r["body"])
    names = list(dict.fromkeys(r["body"] for r in rows))
    x0, x1 = 1980.0, iso_x(d.today)
    pos = lambda iso: 100 * (max(iso_x(iso), x0) - x0) / (x1 - x0)  # noqa: E731
    lanes = []
    for name in names:
        seg = []
        for r in (r for r in rows if r["body"] == name):
            stop = r["renewed"] or d.today
            legal = min(r["end"], stop)
            seg.append(f'<u style="left:{pos(r["start"]):.2f}%;width:{max(0, pos(legal) - pos(r["start"]) - .15):.2f}%" data-tip="{esc(name)}: mandato de {r["start"][:4]} a {r["end"][:4]}"></u>')
            if r["days"]:
                seg.append(f'<i style="left:{pos(r["end"]):.2f}%;width:{pos(stop) - pos(r["end"]):.2f}%" data-tip="{esc(name)}: {num(r["days"])} días caducado desde el {fecha(r["end"])}{"" if r["renewed"] else ", y sigue"}"></i>')
        lanes.append(f'<li><span class="bl">{esc(chart_name(name))}</span><span class="gt">{"".join(seg)}</span></li>')
    axis = '<li><span class="bl"></span><span class="gt">' + "".join(f'<em style="left:{100 * (y - x0) / (x1 - x0):.1f}%">{y}</em>' for y in range(1985, int(x1) + 1, 10)) + "</span></li>"
    gantt = legend([("Mandato en plazo", "#c9d6d0"), ("Mandato caducado, sin relevo", HOT)]) + f'<ul class="dumb gantt" role="img" aria-label="Mandatos en plazo y caducados de cada órgano, de 1980 a hoy">{"".join(lanes)}{axis}</ul>'
    src = f"[Boletín Oficial del Estado]({'https://www.boe.es/'}), nombramientos y ceses, revisado hasta el {fecha(checked)}"
    listing = table(["Órgano", "Fin del mandato", "Renovado", ("Días de retraso", "n"), "Nombramiento en el BOE"], [[r["body"], (fecha(r["end"]), r["end"].replace("-", "")), (fecha(r["renewed"]), r["renewed"].replace("-", "")) if r["renewed"] else "sin renovar", (num(r["days"]), r["days"]), link(r["url"], "ver")] for r in sorted(due, key=lambda r: r["end"], reverse=True)], raw=(4,))
    med = st.median(r["days"] for r in due)
    tiles = [("Renovaciones tardías desde 2000", f"{len(late)} de {len(due)}", f"la mitad tardó {num(med)} días o más"), ("El mayor retraso", f"{num(worst['days'])} días", f"{worst['body']}, hasta {fecha(worst['renewed'][:7])}"),
             ("Caducados hoy", num(len(now)), "el Defensor del Pueblo y un tercio del Constitucional"), ("Constitucional, turno del Senado", f"{num(tc['days'])} días", f"cuatro magistrados con el mandato vencido desde el {fecha(tc['end'])}")]
    fig1 = figure("mandatos", f"{'Las' if len(late) == len(due) else f'{len(late)} de las'} {len(due)} renovaciones que tocaban desde 2000 se retrasaron; la del Poder Judicial, {num(worst['days'])} días", gantt,
                  dek="Cada línea es un órgano o, entre paréntesis, la parte que elige cada institución. En rojo, el tiempo con el mandato vencido y sin relevo.", source=src, table_html=listing,
                  notes="El Tribunal Constitucional se renueva por turnos según quién elige a los magistrados, y el Tribunal de Cuentas, por mitades; aquí cada parte cuenta como una renovación. En RTVE el retraso se cuenta hasta julio de 2018, cuando el Congreso eligió a una administradora provisional: el consejo completo no llegó hasta marzo de 2021.")
    top = [r for r in late if r["days"] > 365]
    fig2 = figure("mayores-retrasos", f"{cap(NUMBER[len(top)])} renovaciones han tardado más de un año",
                  bars([(chart_name(r["body"]), r["days"], None, HOT if r["ongoing"] else None, f"vencido en {fecha(r['end'][:7])}" + (", sigue sin renovar" if r["ongoing"] else "")) for r in top], lambda v: f"{num(v)} días"), dek="Días entre el fin del mandato y el relevo, en los vencidos desde 2000.", source=src)
    gov = lambda iso: next((surname(g) for g in d.gov if g["start"] <= iso and (not g["end"] or iso < g["end"])), "")  # noqa: E731
    c = Counter(gov(r["end"]) for r in due)
    who = section("Con todos los gobiernos", prose(
        f"De los {len(due)} mandatos vencidos desde 2000, {join([f'{n} {"acabaron " if i == 0 else ""}con {g}' for i, (g, n) in enumerate(sorted(c.items(), key=lambda x: -x[1]))])} en el Gobierno. En {votes} de ellos el relevo necesita una mayoría de tres quintos en el Congreso, en el Senado o en los dos, y eso suele exigir un acuerdo entre partidos rivales."), id="gobiernos")
    law_ = section("Qué dice la ley", bullets([
        f"**Consejo General del Poder Judicial**: cinco años ({law('cgpj')}).", f"**Tribunal Constitucional**: nueve años, por tercios cada tres ({law('tc')}). Los magistrados siguen en el cargo hasta que llegan los nuevos ({law('tc17')}).",
        f"**Defensor del Pueblo**: cinco años ({law('defensor')}).", f"**Tribunal de Cuentas**: nueve años ({law('cuentas')}).", f"**Consejo de RTVE**: seis años ({law('rtve')})."]), id="ley")
    body = [stats(tiles), fig1, fig2, section("Caducados hoy", prose(
        f"**Cuatro magistrados del Tribunal Constitucional.** Los elige el Senado y su mandato acabó el {fecha(tc['end'])}, hace {num(tc['days'])} días. Siguen en su puesto hasta que haya relevo.",
        f"**Defensor del Pueblo.** El Congreso declaró vacante el cargo el {fecha(acts['ombudsman_vacant'])} ([resolución]({DOC}BOE-A-2026-24124)). Sus adjuntos hacen el trabajo de forma interina. La ley da un mes para empezar a buscar sustituto ({law('defensor5')}), pero las Cortes estuvieron disueltas del {fecha(acts['dissolved'])} al {fecha(CHAMBERS)}, por las elecciones.",
        f"Hemos revisado el BOE hasta el {fecha(checked)} y no consta el relevo de ninguno."), id="hoy"), who, law_,
            section("Qué no dicen estos datos", bullets(["Un órgano con el mandato vencido suele seguir trabajando en funciones. Lo que falla es el turno previsto para renovarlo.", "No dicen quién bloqueó cada acuerdo.",
                                                         "Faltan otros organismos con mandato fijo, como la Comisión Nacional de los Mercados y la Competencia, la de Valores o el Consejo de Seguridad Nuclear: no tenemos su serie completa."])
                    + prose("[Más sobre plazos y controles que se incumplen](/visualizaciones/democracia/)."), id="limites"),
            downloads([("organos-renovacion.csv", "mandatos, relevos y enlaces al BOE")])]
    return article(d, BOD, title="Órganos con el mandato caducado: Poder Judicial y Constitucional", crumb="Órganos con el mandato caducado",
                   h1=f"{'Ninguno' if len(late) == len(due) else len(due) - len(late)} de los {len(due)} relevos en cinco órganos del Estado desde 2000 llegó a tiempo",
                   description=f"Cuánto se retrasa la renovación del Poder Judicial, el Constitucional, el Tribunal de Cuentas, RTVE y el Defensor del Pueblo: {len(late)} de {len(due)} relevos, tarde.",
                   dek=f"El del Poder Judicial tardó {num(worst['days'])} días. Hoy faltan por renovar el {oth['body']} y cuatro magistrados del Tribunal Constitucional.", body=body,
                   faq=[("¿Cuánto tiempo estuvo caducado el Consejo General del Poder Judicial?", f"Estuvo {num(worst['days'])} días: del {fecha(worst['end'])} al {fecha(worst['renewed'])}. Entre 2006 y 2008 ya había estado {num(next(r['days'] for r in late if r['body'] == worst['body'] and r['end'].startswith('2006')))} días."),
                        ("¿Qué órganos tienen hoy el mandato caducado?", f"A {fecha(d.today)}, los cuatro magistrados del Tribunal Constitucional que elige el Senado, desde el {fecha(tc['end'])}, y el {oth['body']}, desde el {fecha(oth['end'])}."),
                        ("¿Qué pasa cuando caduca el mandato?", f"Los magistrados del Constitucional siguen en su puesto hasta que se nombra a los siguientes ({law('tc17')}). Al Defensor del Pueblo lo sustituyen sus adjuntos ({law('defensor5')}). No hay sanción para quien no los renueva.")],
                   files=[("organos-renovacion.csv", "")], sources=[("Boletín Oficial del Estado", "https://www.boe.es/")], dataset=("Mandatos y renovaciones de órganos del Estado", "Fin de mandato, fecha de relevo y días de retraso del Poder Judicial, el Tribunal Constitucional, el Tribunal de Cuentas, RTVE y el Defensor del Pueblo."),
                   temporal=f"1980/{d.today}", keywords=["CGPJ", "Tribunal Constitucional", "Defensor del Pueblo", "Tribunal de Cuentas", "RTVE", "mandato caducado"])


# --- hub --------------------------------------------------------------------------------------------------------------

COLS = (("dependencia", "Dependencia", "días de espera", DEP), ("operaciones", "Operaciones", "% con más de 6 meses", SUR), ("facturas", "Proveedores", "días en pagar", PAY),
        ("presupuesto", "Presupuesto 2026", "días sin ley nueva", BUD), ("gasto", "Gasto 2025", "% de subida", BASE + "#regla-de-gasto"), ("temporalidad", "Empleo público", "% de temporales", TEM))
WHOLE = ("dependencia", "presupuesto")   # duties counted in whole days; the rest carry one decimal


def matrix(d: Data) -> str:
    """Regions by duties, each cell in its own unit; red when it is past the limit, dark red the worst of the column. No total on purpose."""
    head = "".join(f'<th scope="col">{link("/" + href, name)} <small>{esc(unit)}</small></th>' for _, name, unit, href in COLS)
    lim = "".join(f"<td>{t}</td>" for t in ("180", "0", "30", "0", dec(d.limit["gasto"]), "8"))
    worst = {k: max((v for v in d.cell[k].values() if v is not None)) for k, *_ in COLS}
    rows = []
    for c in sorted(d.names, key=lambda c: slug(d.name(c))):
        tds = []
        for k, *_ in COLS:
            v = d.cell[k].get(c)
            if v is None:
                tds.append('<td class="x" data-v="-1">—</td>')
            else:
                cls = "g" if v <= d.limit[k] else "bb" if v == worst[k] and k != "presupuesto" else "b"
                tds.append(f'<td class="{cls}" data-v="{v}">{esc(num(v) if k in WHOLE else dec(v))}</td>')
        rows.append(f'<tr><td>{link(f"/{DEP}{slug(d.name(c))}/", d.name(c))}</td>{"".join(tds)}</tr>')
    return (key([("k0", "Dentro del límite"), ("k1", "Pasa del límite"), ("k3", "El peor de la columna")])
            + f'<table class="mx" data-sort><thead><tr><th scope="col">Comunidad</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody><tfoot><tr><td><strong>Límite</strong></td>{lim}</tr></tfoot></table>')


def scoreboard(d: Data) -> str:
    dep, days, pay, bud, inf = dep_facts(d), d.dep["days"], d.pay, d.bud, d.inf
    es, this = d.es, d.today[:4]
    prev = str(int(this) - 1)
    s, t, tr = d.j["surgery"], d.j["temporary"], d.j["transparency"]
    cuts = sorted(s)
    surg = {cut: 100 * sum(v[0] * (v[1] or 0) / 100 for r in s[cut].values() for v in r.values()) / sum(v[0] for r in s[cut].values() for v in r.values()) for cut in cuts}
    sr = sorted((v, c) for c, v in d.cell["operaciones"].items())
    pr = sorted((v[-1], c) for c, v in pay["regions"].items())
    y18 = st.mean(v for m, v in zip(pay["months"], pay["all_regions"]) if m[:4] == "2018")
    since = sorted(y for y in tr["follow"]["state"] if y >= "2023")
    miss = {k: 100 * sum(tr["follow"][k][y][1] for y in since) / sum(sum(tr["follow"][k][y]) for y in since) for k in ("state", "local")}
    late = {y: sum(1 for r in bud["regional"].values() if r[y]["days"]) for y in (prev, this)}
    whole = [y["year"] for y in bud["state"] if y["status"] == "prorrogado"]
    lastlaw = max(y["year"] for y in bud["state"] if y["law"])
    never = [p["year"] for p in bud["presentation"] if not p["presented"] and p["year"] > lastlaw]
    rule = sorted((v[2], c) for c, v in d.j["rule"]["growth"].items())
    lev = d.j["rule"]["levels"]
    te, same = t["series"]["ES"], t["quarters"].index("2021" + t["quarters"][-1][4:])
    tt = sorted((v[-1], c) for c, v in t["series"].items() if c != "ES")
    b = d.j["bodies"]["rows"]
    due, open_ = [r for r in b if "2000-01-01" <= r["end"] <= d.today], [r for r in b if r["ongoing"]]
    cost = [y for y, v in sorted(d.j["investment"]["years"].items())][-1]
    yy = inf["yearly"]
    hush = {y: 100 * v[0] / v[1] for y, v in tr["silence"]["state"].items()}
    move = lambda a, b, tol=0.0: "Parecido" if abs(b - a) <= tol else "Mejora" if b < a else "Empeora"  # noqa: E731
    rows = [
        ("no", "Responder a quien pide la ayuda a la dependencia", DEP, law("dependencia"), "Comunidades; el Estado en Ceuta y Melilla", "3 meses desde noviembre de 2026; antes, 6", f"**{num(dep['es']['days'])} días** de media y {num(dep['wait']['ES'])} personas en espera", f"Mejora: {num(days[dep['year']]['ES'][2])} días en {fecha(dep['year'])}",
         f"De {num(dep['now'][dep['order'][-1]]['days'])} ({d.name(dep['order'][-1])}) a {num(dep['now'][dep['order'][0]]['days'])} ({d.name(dep['order'][0])})"),
        ("no", "Operar a tiempo en cinco intervenciones", SUR, law("operaciones"), "Comunidades; el Estado en Ceuta y Melilla", "180 días", f"**{pct(surg[cuts[-1]])}** de los pacientes lleva más de seis meses", f"{'Empeora' if surg[cuts[-1]] > surg[cuts[0]] else 'Mejora'}: {pct(surg[cuts[0]])} en {fecha(cuts[0])}", f"De {pct(sr[0][0])} ({d.name(sr[0][1])}) a {pct(sr[-1][0])} ({d.name(sr[-1][1])})"),
        ("no", "Cumplir las normas europeas en plazo", EU, f"[Tratado de la UE, artículos 258 y 260]({TFEU})", "Todas las administraciones", "El plazo de cada norma", f"**{es['active']} expedientes** abiertos por la Comisión Europea", f"Empeora: {yy[prev]['ES'][0]} a finales de {prev}", f"El país con más; la media es {num1(yy[this]['mean'][0])}"),
        ("no", "Pagar a proveedores (comunidades)", PAY, law("estabilidad"), "Comunidades", "30 días", f"**{sum(v > 30 for v, _ in pr)} de 17** fuera de plazo en {fecha(pay['months'][-1])}", f"Mejora en conjunto: de {dec(y18)} días en 2018 a {dec(pay['all_regions'][-1])}", f"De {dec(pr[0][0])} ({d.name(pr[0][1])}) a {dec(pr[-1][0])} ({d.name(pr[-1][1])})"),
        ("si", "Pagar a proveedores (Estado)", PAY, law("estabilidad"), "Administración central y Seguridad Social", "30 días", f"**{dec(pay['central'][-1])} días** la administración central y {dec(pay['social'][-1])} la Seguridad Social", ("Mejora: la central lleva 12 meses sin pasar de 30" if not any(v > 30 for v in pay["central"][-12:]) else "La central ha vuelto a pasar de 30 en el último año") + f"; desde 2018 se pasó en {sum(v > 30 for v in pay['central'])} de {len(pay['months'])}", "La Seguridad Social no ha pasado de 30 ningún mes desde 2018"),
        ("no", "Presentar y aprobar los presupuestos del Estado", BUD, law("presupuesto"), "Gobierno y Cortes", "Proyecto antes del 1 de octubre; ley antes del 1 de enero", f"**Siguen los de {lastlaw}**; no se presentaron los proyectos de {join([str(y) for y in never]).replace(' y ', ' ni ')}", f"Empeora: {NUMBER[int(this) - lastlaw]} años seguidos prorrogados", f"Desde {bud['state'][0]['year']} se prorrogaron todo el año {NUMBER[len(whole)]} veces"),
        ("no", "Aprobar los presupuestos de las comunidades", BUD, law("lofca"), "Gobiernos y parlamentos autonómicos", "Antes del 1 de enero", f"**{late[this]} de 17** empezaron {this} sin ellos", f"{'Empeora' if late[this] > late[prev] else 'Mejora' if late[this] < late[prev] else 'Igual'}: {late[prev]} en {prev}", "Canarias, siempre a tiempo desde 2008; Cataluña, 15 de 19 años tarde" if not sum(v["days"] for v in bud["regional"]["05"].values()) and sum(bool(v["days"]) for v in bud["regional"]["09"].values()) == 15 else ""),
        ("nd", "Informar de la inversión del Estado por comunidades", INV, law("inversion"), "Intervención General del Estado", "A las Cortes, cada seis meses", f"**Sin archivos públicos** desde el primer semestre de {cost[:4]}: el informe «ha dejado de elaborarse»", "Empeora: hasta 2022 se publicaba", "Lo ejecutado iba del 43 % (País Vasco) al 130 % (Madrid)" if _inv_ok(d) else ""),
        ("no", "Contestar a quien pide información pública", TRA, law("transparencia"), "Todas las administraciones", "Un mes, ampliable a dos", f"**{pct(hush[this], 0)}** de las reclamaciones contra el Estado resueltas en {this} fue por silencio", " y ".join(f"{'peor' if hush[this] > hush[y] else 'mejor'} que en {y} ({pct(hush[y], 0)})" for y in ("2015", "2020")).capitalize(), f"Resoluciones sin cumplimiento acreditado desde {since[0]}: {pct(miss['state'], 0)} en el Estado y {pct(miss['local'], 0)} en comunidades y ayuntamientos"),
        ("no", "No subir el gasto por encima de la regla", BASE + "#regla-de-gasto", law("regla"), "Todas las administraciones", f"{pct(d.limit['gasto'])} en 2025", f"**{sum(v > d.limit['gasto'] for v, _ in rule)} de 17** comunidades lo superaron", "Solo tenemos los datos de 2025", f"Administración central {pct(lev['central'])}; comunidades {pct(lev['regions'])}; ayuntamientos {pct(lev['local'])}"),
        ("no", "Reducir los empleos temporales", TEM, law("temporalidad"), "Todas las administraciones", "Menos del 8 % de las plazas estructurales", f"**{pct(te[-1])}** de los empleados públicos es temporal", f"{move(te[same], te[-1])}: {pct(te[same])} en 2021", f"De {pct(tt[0][0])} ({d.name(tt[0][1])}) a {pct(tt[-1][0])} ({d.name(tt[-1][1])})"),
        ("no", "Renovar a tiempo los órganos del Estado", BOD, law("tc"), "Congreso, Senado, Gobierno y Poder Judicial", "Cinco, seis o nueve años", f"**{cap(NUMBER_M[len(open_)])}** con el mandato vencido hoy", f"{sum(1 for r in due if r['days'])} de {len(due)} relevos tarde desde 2000", f"El mayor retraso: {num(max(r['days'] for r in due))} días"),
    ]
    tag = {"no": "Fuera del límite", "si": "Dentro del límite", "nd": "Sin dato público"}
    heads = ("Deber", "Límite", "Último dato", "Tendencia", "Comparación", "Quién está obligado")
    body = "".join(f'<tr><td>{link("/" + href, name)}<br><span class="tag {k}">{tag[k]}</span></td><td data-h="Límite">{esc(limit)}<br><small>{md(lw)}</small></td><td data-h="Último dato">{md(val)}</td><td data-h="Tendencia">{esc(trend)}</td><td data-h="Comparación">{esc(peers)}</td><td data-h="Obligados">{esc(who)}</td></tr>'
                   for k, name, href, lw, who, limit, val, trend, peers in rows)
    return f'<table class="sb"><thead><tr>{"".join(f"<th scope=\"col\">{h}</th>" for h in heads)}</tr></thead><tbody>{body}</tbody></table>'


def _inv_ok(d: Data) -> bool:
    """Guards the two percentages typed in the scoreboard."""
    ys = d.j["investment"]["years"]
    plan = [y for y in ys if len(y) == 4 and ys[y]["01"][0] is not None]
    rate = lambda c: round(100 * sum(ys[y][c][1] for y in plan) / sum(ys[y][c][0] for y in plan))  # noqa: E731
    return rate("16") == 43 and rate("13") == 130


def hub(d: Data) -> Page:
    f, pay, rule = dep_facts(d), d.pay, d.j["rule"]
    es, this = d.es, d.today[:4]
    lastlaw = max(y["year"] for y in d.bud["state"] if y["law"])
    late = sum(1 for r in d.bud["regional"].values() if r[this]["days"])
    regs = list(pay["regions"])
    past = {c: [k for k, *_ in COLS if d.cell[k][c] > d.limit[k]] for c in regs}
    all6 = [c for c in regs if len(past[c]) == 6]
    few = min(regs, key=lambda c: len(past[c]))
    tiles = [("Esperan la ayuda a la dependencia", num(f["wait"]["ES"]), f"personas; {num(f['six']['ES'])} desde hace seis meses o más"), ("Expedientes europeos abiertos", num(es["active"]), "más que ningún otro país de la Unión"),
             ("Presupuestos del Estado en vigor", f"los de {lastlaw}", f"{late} de 17 comunidades también empezaron {this} sin los suyos"), ("Transparencia sin acreditar", num(sum(d.j["transparency"]["follow"][k][y][1] for k in ("state", "local") for y in d.j["transparency"]["follow"]["state"] if y >= "2023")), "resoluciones desde 2023 que dieron la razón al ciudadano y no consta que se cumplieran")]
    fig1 = figure("comunidades", f"{cap(d.all(all6))} pasan de los seis límites; ninguna comunidad está dentro de todos",
                  matrix(d), dek=f"Seis límites legales y dónde está cada comunidad en cada uno, con su propia unidad. {cap(d.the(few))} es la que menos supera: {NUMBER_M[len(past[few])]}. Pulsa en una columna para ordenar.",
                  source=f"IMSERSO ({fecha(d.dep['cut'])}), Ministerio de Sanidad ({fecha(max(d.j['surgery']))}), Ministerio de Hacienda ({fecha(pay['months'][-1])} y ejercicio 2025), Boletín Oficial del Estado ({fecha(d.today)}) e INE (tercer trimestre de {this}). [Tabla en CSV]({CSV}comunidades-por-deber.csv)",
                  notes="No hay una nota global, a propósito: esperar un año una ayuda y pagar una factura dos días tarde no pesan lo mismo. En operaciones, parte de los casos puede haber perdido la garantía por rechazar otro centro. En empleo temporal, la encuesta mide todos los contratos y la ley, solo las plazas estructurales. El límite de dependencia que se usa es el de 180 días, vigente en casi todo el periodo; el actual es de tres meses.")
    rr = sorted(rule["growth"], key=lambda c: -rule["growth"][c][2])
    spend = section("La regla de gasto: una de 17 la cumplió en 2025", prose(
        f"El gasto que cuenta para la regla no podía crecer más de un {pct(rule['limit'])} en 2025. El informe oficial lo resume así: «sólo la Comunidad Autónoma de La Rioja ha cumplido la regla de gasto». En conjunto, las comunidades subieron un {pct(rule['levels']['regions'])}; la administración central, un {pct(rule['levels']['central'])}, y los ayuntamientos, un {pct(rule['levels']['local'])}."),
        bars([(d.name(c), rule["growth"][c][2], None, None if rule["growth"][c][2] <= rule["limit"] else HOT) for c in rr], lambda v: pct(v), ref=("máximo permitido", rule["limit"])),
        f'<p class="note">{md(f"Fuente: {d.src("estabilidad-2025.pdf", "Ministerio de Hacienda, informe sobre el cumplimiento de la estabilidad de 2025")}. Es un solo ejercicio: no dice si 2025 fue mejor o peor que otros años. [Datos en CSV]({CSV}regla-de-gasto-2025.csv).")}</p>', id="regla-de-gasto")
    q15 = max(v["ES"][1] for _, v in d.dep["series"])
    soc, reg_never = pay["social"], [c for c in regs if not any((v or 0) > 30 for v in pay["regions"][c])]
    can = [v["05"][2] for v in d.dep["days"].values()]
    clean = [c for c in regs if not sum(v["days"] for v in d.bud["regional"][c].values())]
    good = section("Lo que se cumple o mejora", bullets([
        f"**La Seguridad Social paga en {dec(soc[-1])} días** y no ha pasado de 30 en ninguno de los {len(soc)} meses de la serie. La administración central está en {dec(pay['central'][-1])}.",
        f"**La espera de la dependencia baja**: de {num(f['days'][f['year']]['ES'][2])} a {num(f['es']['days'])} días en menos de un año. Canarias ha pasado de {num(can[0])} a {num(can[-1])} desde {fecha(f['cuts'][0])}.",
        f"**Baja la cola con derecho reconocido**: {num(f['es']['wait_benefit'])} personas esperan la prestación. En septiembre de 2015, al ampliarse el derecho a los casos moderados, llegaron a ser {num(q15)}.",
        f"**{cap(d.all(clean))}** {'ha' if len(clean) == 1 else 'han'} aprobado sus presupuestos a tiempo todos los años desde 2008, y {17 - late} de las 17 comunidades lo hicieron para {this}.",
        f"**{cap(d.all(reg_never))}** no {'ha' if len(reg_never) == 1 else 'han'} pagado tarde a sus proveedores ningún mes desde 2018.",
        f"**España tenía más expedientes europeos en 2005** ({d.inf['yearly']['2005']['ES'][0]}) que ahora ({es['active']}), aunque han subido desde 2015 ({d.inf['yearly']['2015']['ES'][0]})."]), id="lo-que-se-cumple")
    how = section("Qué cuenta como deber incumplido", prose(
        "Solo entran deberes con un plazo o un límite escrito en una norma y con un dato oficial que permita medirlo. Que una cifra pase del límite es un hecho medible; quién tiene la culpa, no. A veces falla una consejería, a veces falta un acuerdo en el Parlamento, a veces es un año de elecciones.",
        "Los ayuntamientos tienen [su propia sección](/municipios/): cuentas sin presentar, facturas y sueldos, uno a uno.",
        f"Registrar a tiempo las subvenciones también es obligatorio: [el {pct(d.grants_late, 0)} de las de 2024 entró tarde en la base pública](/subvenciones/registro-tarde/), por comunidades y ministerios."), id="criterio")
    gaps = section("Qué no hemos podido medir", bullets([
        "**Objetivos de déficit por comunidad.** El informe oficial de 2025 no dice quién cumplió el suyo.", "**Transparencia en las 17 comunidades.** La mayoría tiene su propio consejo y no hay una estadística común.",
        "**Primeras consultas y pruebas médicas.** No hay un plazo máximo igual en toda España.", "**Otros organismos con mandato fijo**, como los de competencia, bolsa o seguridad nuclear: falta reunir su serie."]), id="limites")
    cost = section("Lo que cuesta, cuando hay cifra oficial", bullets([
        f"**{num(sum(f['dead']['ES'][:2]))} personas** murieron entre enero y {kit.MONTHS[f['dead']['ES'][2] - 1]} de {d.dep['cut'][:4]} sin valorar o sin la prestación de dependencia asignada. El dato no dice que la espera causara la muerte. [Por comunidad](/{DEP}#fallecidos).",
        f"**{num1(d.j['funds']['cut'] / 1e6)} millones de euros** de fondos europeos, recortados por dos compromisos que la Comisión considera incumplidos. [Uno a uno](/{EU}#fondos).",
        f"**{num1(d.j['fines']['proven'] / 1e6)} millones de euros** en multas del Tribunal de Justicia de la Unión Europea que constan en documentos oficiales. [Sentencia a sentencia](/{EU}#multas).",
        "En lo demás no hemos encontrado una cifra oficial, y no la inventamos."]), id="coste")
    where = section("La dependencia, comunidad a comunidad", '<ul class="links">' + "".join(f"<li>{link(f'/{DEP}{slug(d.name(c))}/', d.name(c))}</li>" for c in d.names) + "</ul>", id="tu-comunidad")
    fig2 = section("Los deberes, uno a uno", scoreboard(d), id="marcador")
    body = [stats(tiles), fig1, fig2, cost, good, spend, how, gaps, where, downloads([("comunidades-por-deber.csv", "comunidades y límites"), ("regla-de-gasto-2025.csv", "regla de gasto")])]
    p = article(d, BASE, title="Plazos legales que incumplen el Estado y las comunidades", crumb="Deberes incumplidos",
                h1=f"Ninguna comunidad está dentro de los seis límites legales que medimos, y el Estado sigue con los presupuestos de {lastlaw}",
                description=f"Dependencia, operaciones, facturas, presupuestos, normas europeas y transparencia: qué plazos legales no cumplen el Estado y cada comunidad, con datos de {this}.",
                dek="Deberes con plazo o límite escrito en la ley, medidos con datos oficiales: quién se pasa, por cuánto y desde cuándo. También los que se cumplen.", body=body,
                faq=[("¿Qué comunidad incumple más límites legales?", f"{cap(d.all(all6))} pasan de los seis que medimos y {d.the(few)}, de {NUMBER_M[len(past[few])]}. No es una nota: cada límite mide una cosa distinta y no pesan lo mismo."),
                     ("¿Quién vigila que se cumplan estos plazos?", "Depende del deber: la Comisión Europea, el Consejo de Transparencia, el Ministerio de Hacienda o los tribunales. En varios, como presentar los presupuestos o renovar un órgano, no hay ninguna sanción prevista."),
                     ("¿De dónde salen los datos?", "De organismos oficiales: IMSERSO, Hacienda, Sanidad, INE, Intervención General del Estado, Consejo de Transparencia, Comisión Europea y Boletín Oficial del Estado. Cada figura enlaza su archivo.")],
                files=[("comunidades-por-deber.csv", ""), ("regla-de-gasto-2025.csv", "")], sources=[("Archivos oficiales usados, con su huella", kit.SITE + CSV + "fuentes.csv")],
                dataset=("Límites legales y su cumplimiento por comunidad", "Seis límites legales con el dato oficial más reciente de cada comunidad: dependencia, operaciones, pago a proveedores, presupuestos, regla de gasto y empleo temporal."), temporal=this,
                keywords=["comunidades autónomas", "plazos legales", "incumplimiento", "transparencia"], links=[("Dependencia", "/" + DEP), ("Infracciones europeas", "/" + EU), ("Presupuestos", "/" + BUD), ("Descargar la tabla (CSV)", CSV + "comunidades-por-deber.csv")])
    return p


def highlight(ctx) -> list[dict]:
    """Findings for the home page, strongest first."""
    d = Data(ctx)
    f = dep_facts(d)
    w = f["order"][0]
    lastlaw = max(y["year"] for y in d.bud["state"] if y["law"])
    return [
        {"big": num(f["six"]["ES"]), "text": f"personas llevan seis meses o más esperando la ayuda a la dependencia. En {d.name(w)} tarda {num(f['now'][w]['days'])} días.", "href": f"/{DEP}"},
        {"big": num(d.es["active"]), "text": "expedientes abiertos por incumplir normas europeas: España es el país con más.", "href": f"/{EU}"},
        {"big": f"{num1(d.j['funds']['cut'] / 1e6)} millones", "text": "de euros de fondos europeos ha recortado Bruselas a España por dos compromisos que considera incumplidos.", "href": f"/{EU}"},
        {"big": str(lastlaw), "text": "es el año de los últimos presupuestos nuevos del Estado. Desde entonces se prorrogan.", "href": f"/{BUD}"},
        {"big": f"{sum(v[-1] > 30 for v in d.pay['regions'].values())} de 17", "text": "comunidades pagan a sus proveedores fuera del plazo legal de 30 días.", "href": f"/{PAY}"},
    ]


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    for make in (dependency, eu, payment, budgets, investment, transparency, surgery, temporary, bodies):
        yield make(d)
    for c in d.names:
        yield dependency_region(d, c)
