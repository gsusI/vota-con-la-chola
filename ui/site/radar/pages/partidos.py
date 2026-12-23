"""/financiacion-partidos/: public money of the parties, their income and debt, and what the Court of Auditors writes.

Hub, one page per party (the 15 with most public money since 2022, a rule and not a choice) and the Court of Auditors.
Data: data/partidos.json, written by etl/integridad_es/partidos_build.py. Every figure in the copy is computed here from
that file; the few written by hand are checked by the tests.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date, timedelta

import kit
from kit import Page, bars, bullets, callout, columns, dataset_ld, esc, eur, fecha, figure, join, legend, lines, link, num, num1, pct, prose, section, sources, stats, table

BASE = "financiacion-partidos/"
PUBLISHED = "2026-12-23"
BLUE, ORANGE, GREEN, YELLOW, _, PURPLE = kit.SERIES
GREY = "#b4b2a9"
VOTE = date(2026, 11, 29)                                                            # day of the last general election; the deadlines of the law count from it
BOE = "https://www.boe.es/diario_boe/txt.php?id="
LAW = "https://www.boe.es/buscar/act.php?id="
SRC = {
    "pagos": ("Pagos trimestrales del Ministerio del Interior, BOE", BOE + "BOE-A-2026-21209"), "bdns": ("Base de Datos Nacional de Subvenciones, partidos políticos", "https://www.infosubvenciones.es/bdnstrans/GE/es/partidosPoliticos"),
    "votos23": ("Resultados oficiales de las elecciones de julio de 2023, BOE", BOE + "BOE-A-2023-18907"), "votos19": ("Resultados oficiales de las elecciones de noviembre de 2019, BOE", BOE + "BOE-A-2019-18147"),
    "ley": ("Ley Orgánica 8/2007, de financiación de los partidos", LAW + "BOE-A-2007-13022"), "loreg": ("Ley Orgánica 5/1985, del régimen electoral", LAW + "BOE-A-1985-11672"),
    "lopp": ("Ley Orgánica 6/2002, de partidos políticos", LAW + "BOE-A-2002-12756"), "lgs": ("Ley 38/2003, General de Subvenciones", LAW + "BOE-A-2003-20977"),
    "orden": ("Orden con las ayudas de las elecciones de 2026, BOE", BOE + "BOE-A-2026-20962"), "plataforma": ("Quién ha presentado cuentas, Tribunal de Cuentas", "https://www.cuentaspartidospoliticos.es/es/observatorio-de-rendicion/index.html"),
    "europa": ("Estudio del Parlamento Europeo sobre la financiación de los partidos, 2021", "https://www.europarl.europa.eu/RegData/etudes/STUD/2021/694836/IPOL_STU%282021%29694836_EN.pdf#page=17"),
    "ipc": ("Índice de precios de consumo, INE", "https://www.ine.es/dyngs/INEbase/es/operacion.htm?c=Estadistica_C&cid=1254736176802&idp=1254735976607"), "poblacion": ("Población residente, INE", "https://www.ine.es/jaxiT3/Tabla.htm?t=56934"),
}
LISTS = "https://www.tcu.es/export/sites/portal/.galleries/Documentos-oficiales/Partidos-politicos/Procedimientos-sancionadores-contabilidad-{}.pdf"
OPINION = {"favorable": ("Favorable", "✓", "#cfeadd", "#0b5a45"), "con salvedades": ("Con reparos", "≈", "#f8e6b8", "#5c4300"), "desfavorable": ("Desfavorable", "✕", "#f6c9c0", "#7d2114"), "sin opinión": ("Sin opinión", "?", "#dcdedd", "#3e4449")}
PARTS = (("publico", "Dinero público", BLUE), ("cargos", "Lo que entregan sus cargos", YELLOW), ("cuotas", "Cuotas de afiliados", GREEN), ("donaciones", "Donaciones", ORANGE), ("otros", "Otros ingresos", GREY))
GIVERS = (("estado", "El Estado, para funcionamiento y seguridad"), ("asambleas", "Grupos de los parlamentos autonómicos"), ("locales", "Grupos de ayuntamientos y diputaciones"), ("cortes", "Grupos del Congreso y el Senado"),
          ("electoral", "Ayudas por elecciones"), ("autonomicos", "Gobiernos autonómicos"))
FOR = {"funcionamiento": "Funcionamiento", "elecciones": "Elecciones", "grupos": "Grupos políticos", "otros": "Otros fines"}
# How each party is called inside a sentence: (with its article, what it is preceded by after «de»)
THE = {"pp": "el PP", "psoe": "el PSOE", "vox": "Vox", "psc": "el PSC", "erc": "ERC", "podemos": "Podemos", "iu": "Izquierda Unida", "cs": "Ciudadanos", "comuns": "Catalunya en Comú", "pnv": "el PNV", "bng": "el BNG",
       "upn": "UPN", "sumar": "Movimiento Sumar", "bildu": "EH Bildu", "junts": "Junts", "compromis": "Compromís"}
SLUG = {"cs": "ciudadanos", "comuns": "catalunya-en-comu", "iu": "izquierda-unida", "bildu": "eh-bildu", "sumar": "movimiento-sumar"}
CSS = """
.pmx{list-style:none;margin:14px 0 6px;padding:0;font-size:.92rem}.radar section .pmx li{margin:0}
.pmx li{display:grid;grid-template-columns:150px repeat(3,minmax(0,1fr));gap:4px 26px;align-items:center;padding:7px 0}
.pmx .hd{font-size:.84rem;color:var(--ink2);font-weight:600;align-items:end;line-height:1.35}
.pmx .who{font-weight:650;line-height:1.25}.pmx .who small{display:block;font-weight:400;color:var(--soft);font-size:.8rem}
.pmx .k{display:none}.pmx .t{position:relative;display:flex;height:22px;align-items:center;background:repeating-linear-gradient(90deg,var(--grid) 0 1px,transparent 1px 25%);border-right:1px solid var(--grid)}
.pmx .t>i{display:block;height:100%;font:600 .76rem/22px var(--sans);text-align:left;overflow:hidden;white-space:nowrap}
.pmx .t>i:first-child{border-radius:3px 0 0 3px;text-indent:7px}.pmx .t>b{font-weight:600;font-size:.84rem;margin-left:7px;white-space:nowrap}
.pmx .d{position:absolute;top:50%;width:12px;height:12px;border-radius:50%;margin:-6px 0 0 -6px}.pmx .ln{position:absolute;top:50%;height:3px;margin-top:-1.5px;background:var(--line)}
.pmx .v{position:absolute;font-weight:600;font-size:.84rem;margin-left:12px;white-space:nowrap}
.split{list-style:none;margin:12px 0;padding:0;display:grid;gap:7px;font-size:.92rem}.radar section .split li{margin:0}.split li{display:grid;grid-template-columns:var(--l,170px) 1fr;gap:12px;align-items:center}
.split .t{display:flex;align-items:center;height:20px}.split .t i{display:block;height:100%}.split .t i:first-child{border-radius:3px 0 0 3px}.split .t b{font-weight:600;font-size:.86rem;margin-left:8px;white-space:nowrap}.split .t .none{font-weight:400;color:var(--soft);margin-left:0}
.ops{border-collapse:separate;border-spacing:2px;margin:0 auto;font-size:.9rem}.ops th,.ops td{border:0;padding:7px 4px;text-align:center}.ops tbody th{text-align:left;font-weight:600;padding-right:12px;white-space:nowrap;position:sticky;left:0;background:#fff}
.ops td{min-width:44px;border-radius:4px;font-weight:700}.ops thead th{font-weight:600;color:var(--ink2);font-size:.84rem;background:none}.ops .na{background:repeating-linear-gradient(135deg,#f3f4f3 0 4px,#fff 4px 8px)}
.sym{display:inline-block;width:1.7em;border-radius:4px;text-align:center;font-weight:700;margin-right:6px}
.acc{border-top:1px solid var(--grid);font-size:.96rem;max-width:var(--m);margin:0 auto}.acc:last-of-type{border-bottom:1px solid var(--grid)}.acc summary{cursor:pointer;padding:11px 2px;font-weight:650}.acc summary small{font-weight:400;color:var(--soft);margin-left:6px;font-size:.88rem}
.said{list-style:none;margin:4px auto 18px;padding:0;max-width:var(--m);font-size:.96rem}.radar section .said li{margin:0 0 14px;padding-left:14px;border-left:3px solid var(--line);line-height:1.5}.said small{display:block;color:var(--soft);font-size:.86rem;margin-top:3px}
.years{display:grid;grid-template-columns:repeat(9,1fr);gap:4px;list-style:none;margin:14px 0;padding:0;font-size:.8rem}.radar section .years li{margin:0}.years li{border-radius:6px;padding:8px 4px;text-align:center;line-height:1.3}.years b{display:block;font-size:.92rem}
@media(max-width:560px){.pmx .hd{display:none}.pmx li{grid-template-columns:1fr;gap:3px;padding:10px 0 12px;border-top:1px solid var(--grid)}.pmx .who small{display:inline;margin-left:6px}
.pmx .p{display:grid;grid-template-columns:64px 1fr;align-items:center;gap:8px}.pmx .k{display:block;font-size:.76rem;color:var(--soft)}.pmx .t{height:18px}.pmx .t>i{line-height:18px}
.split li{grid-template-columns:var(--l,92px) 1fr;gap:8px}.ops{table-layout:fixed;width:100%}.ops thead th:first-child{width:84px}.ops tbody th{white-space:normal;font-size:.82rem;padding-right:4px;line-height:1.25;overflow-wrap:anywhere}.ops th,.ops td{padding:6px 0}.ops td{min-width:0}.ops thead th{font-size:.68rem}
.years{grid-template-columns:repeat(3,1fr)}
#dependencia .heat,#repetidos .heat{min-width:0;width:100%;table-layout:fixed}#dependencia .heat .co{width:80px;padding-left:0}#repetidos .heat .co{width:104px}#dependencia .heat th,#dependencia .heat td,#repetidos .heat th,#repetidos .heat td{padding:7px 0;font-size:.7rem}#dependencia .heat tbody th,#repetidos .heat tbody th{font-size:.82rem;overflow-wrap:anywhere;line-height:1.2}#repetidos .heat tbody th{font-size:.76rem;padding-right:4px}#dependencia .heat thead th{font-size:.64rem}#partidos th,#partidos td{padding:7px 4px}}
"""


def m1(v: float) -> str:
    """Millions with one decimal, without the unit: 18883685 -> 18,9."""
    return num(v / 1e6, 1)


def mill(v: float) -> str:
    """18883685 -> 18,9 millones de euros; 933156 -> 933.156 euros."""
    if abs(v) < 999_500:
        return f"{num(v)} euros"
    s = num1(v / 1e6)
    return f"{s} {'millón' if s == '1' else 'millones'} de euros"


def me(v: float) -> str:
    """For charts and tables: 18,9 M€; under 100.000 euros, 0,04 M€."""
    return f"{num(v / 1e6, 2 if 0 < abs(v) < 1e5 else 1)} M€"


def of(name: str) -> str:
    """'el PP' -> 'del PP'; 'Vox' -> 'de Vox'."""
    return "d" + name if name.startswith("el ") else "de " + name


def to(name: str) -> str:
    return "al " + name[3:] if name.startswith("el ") else "a " + name


def up(text: str) -> str:
    return text[:1].upper() + text[1:]


def whole(block: str) -> str:
    """A table shown complete: the shared style cuts tables at 640 px and adds a second scroll bar."""
    return block.replace('<div class="ts">', '<div class="ts" style="max-height:none">', 1)


def wide(text: str, px: int) -> str:
    return f'<div style="min-width:{px}px">{text}</div>'


def when(days: int) -> str:
    """Day and month, that many days after the election: 100 -> 9 de marzo."""
    return fecha((VOTE + timedelta(days)).isoformat()).rsplit(" de ", 1)[0]


def cite(q: str) -> str:
    return f"«{esc(q.rstrip('.'))}»"


class Data:
    def __init__(self, ctx):
        self.ctx = ctx
        self.d = d = ctx.data("partidos.json")
        self.name, self.day, self.rows = d["nombres"], fecha(d["consulta"]), d["csv"]
        self.year = {int(y): v for y, v in d["tribunal"]["anos"].items()}
        self.grant, self.reg, self.fines = d["formula"], d["registro"], d["sanciones"]
        self.ipc, self.people = {int(y): v for y, v in d["ine"]["ipc"].items()}, {int(y): v for y, v in d["ine"]["poblacion"].items()}
        self.last = max(self.year)                                                   # last audited year
        self.pages = [p for p, _ in d["fichas"]]
        self.audited = sorted((p for p in d["tribunal"]["partidos"] if self.income(p, self.last)), key=lambda p: -self.income(p, self.last)["total"])
        self.big = [p for p in self.audited if self.income(p, self.last)["total"] >= 2e6]
        self.opinions = Counter(o[0] for v in d["opiniones"].values() for o in v.values())
        self.owed = {int(y): v for y, v in d["deuda"]["total"].items()}
        # {year of the accounts: (day the Court approved its report, months since 30 June, the last day to file them)}
        self.wait = {a: (r["aprobado"], (date.fromisoformat(r["aprobado"]) - date(a + 1, 6, 30)).days / 30.4375) for r in d["informes"].values() if r["aprobado"] for a in r["anos"]}

        self.count = {(r["clave"], r["ejercicio"]): r for r in d["recuento"]}        # in how many parties the Court saw each breach

    def repeat(self, key: str) -> tuple[float, float]:
        """Lowest and highest share of the audited parties with that breach, over all the reports."""
        every = [100 * r["partidos"] / r["revisados"] for (k, _), r in self.count.items() if k == key]
        return min(every), max(every)

    # one source line for every chart
    def src(self, *keys: str, extra: str = "") -> str:
        own = join([f"[{SRC[k][0]}]({SRC[k][1]})" for k in keys])
        return own + (f"{' e ' if own else ''}{extra}" if extra else "") + f". Consulta: {self.day}."                            # every extra starts with «informe»

    def report(self, n: int) -> str:
        """[informe 1.711, cuentas de 2021 y 2022](...)"""
        r = self.d["informes"][str(n)]
        return f"[informe {num(n)} del Tribunal de Cuentas]({r['enlace']})"

    def reports(self) -> str:
        return join([f"[{num(int(n))}]({r['enlace']})" for n, r in self.d["informes"].items() if n != "1616"])

    def file(self, *names: tuple[str, str]) -> str:
        return " · ".join(f"[{label}](/datos/partidos/{f}) ({num(self.rows[f])} filas)" for f, label in names)

    def income(self, p: str, y: int) -> dict | None:
        a = self.d["tribunal"]["partidos"].get(p, {}).get(str(y))
        if not a or not (a.get("publica") or a.get("privada")):
            return None
        pub, pri = a.get("publica", {}), a.get("privada", {})
        out = {"publico": sum(pub.values()) + a.get("electoral", 0), "cargos": pri.get("cargos", 0), "cuotas": pri.get("cuotas", 0), "donaciones": pri.get("donaciones", 0), "otros": pri.get("otros", 0) + pri.get("electorales_privados", 0)}
        return {**out, "total": sum(out.values()), "giver": {**pub, "electoral": a.get("electoral", 0)}}

    def share(self, p: str, y: int) -> float | None:
        i = self.income(p, y)
        return 100 * i["publico"] / i["total"] if i and i["total"] > 0 else None

    def debt(self, p: str, y: int) -> float | None:
        x = self.d["deuda"]["partidos"].get(p, {}).get(str(y))
        return None if x is None else x[0] + (x[1] or 0)

    def state(self, p: str, y: int, concept: str = "o") -> float:
        """Paid by the Ministry of the Interior for that year: o, running costs; s, security."""
        return self.d["estado"]["ano"].get(p, {}).get(f"{y}{concept}", 0.0)

    def local(self, p: str) -> dict:
        """{(year, level): {purpose: euros}} of the subsidies database, without the State."""
        out: dict = {}
        for k, v in self.reg["partido"].get(p, {}).items():
            y, level, why = k.split(":")
            out.setdefault((int(y), level), {})[why] = v
        return out

    def opinion(self, p: str, y: int) -> list | None:
        return self.d["opiniones"].get(p, {}).get(str(y))

    def page(self, p: str) -> str:
        return f"/{BASE}{SLUG.get(p, kit.slug(self.name[p]))}/"

    def linked(self, p: str) -> str:
        return link(self.page(p), self.name[p]) if p in self.pages else esc(self.name[p])

    def real(self, v: float, y: int) -> float:
        """Euros of 2025."""
        return v * 100 / self.ipc[y]

    def sum(self, y: int) -> dict:
        a, c = self.year[y], self.year[y]["columnas"]
        pub = a["ordinaria"] + a["electoral"]
        return {"publico": pub, "privado": a["privada"], "total": pub + a["privada"], "cargos": c["p:cargos"], "cuotas": c["p:cuotas"], "donaciones": c["p:donaciones"], "partidos": a["partidos"]}


def done(d: Data, p: Page) -> Page:
    p.published, p.modified, p.kind, p.style = PUBLISHED, d.d["consulta"], "article", CSS
    p.crumbs = p.crumbs or ([] if p.path == BASE else [("Financiación de los partidos", f"/{BASE}")])
    p.ld = [kit.article_ld(p)] + p.ld
    return p


def limits(*items: str) -> str:
    return section("Lo que estos datos no pueden decir", bullets(list(items)), id="limites")


# --- blocks shared by several pages -----------------------------------------------------------------------------------

def mark(kind: str) -> str:
    text, sign, back, ink = OPINION[kind]
    return f'<span class="sym" style="background:{back};color:{ink}">{sign}</span>'


def opinion_legend() -> str:
    return '<ul class="legend">' + "".join(f"<li>{mark(k)}{esc(v[0])}</li>" for k, v in OPINION.items()) + "</ul>"


def split(rows: list[tuple[str, list[float] | None]], parts: list[tuple[str, str]], fmt, none: str = "") -> str:
    """Bars made of parts, all of them on one scale from zero. rows: (label html, values, or None when there are none); parts: (name, colour)."""
    top, short = max(sum(v) for _, v in rows if v), max(len(re.sub(r"<[^>]+>", "", n)) for n, _ in rows) <= 5
    out = []
    for name, vals in rows:
        if not vals:
            out.append(f'<li><span>{name}</span><span class="t"><b class="none">{esc(none)}</b></span></li>')
            continue
        seg = "".join(f'<i style="width:calc((100% - 5.4rem)*{v / top:.4f});background:{c}" data-tip="{esc(n)}: {esc(fmt(v))}"></i>' for v, (n, c) in zip(vals, parts) if v)
        out.append(f'<li><span>{name}</span><span class="t">{seg}<b>{esc(fmt(sum(vals)))}</b></span></li>')
    used = [part for k, part in enumerate(parts) if any(v and v[k] for _, v in rows)]
    return legend(used) + f'<ul class="split"{" style=--l:3.2rem" if short else ""}>{"".join(out)}</ul>'


def portrait(d: Data) -> str:
    """The consolidated figure: per 100 euros of income of each party, where they come from, what it owes and what the State gave before and after July 2023."""
    y = d.last
    head = ('<li class="hd"><span></span><span>De cada 100 euros que ingresó, de dónde salieron</span><span>Lo que debía al acabar el año, por cada 100 euros ingresados</span>'
            f'<span>Lo que le da el Estado al año, antes <span style="color:#7d7b73">●</span> y después <span style="color:{BLUE}">●</span> de julio de 2023</span></li>')
    body = []
    for p in d.big:
        i = d.income(p, y)
        seg = []
        for k, name, color in PARTS:
            v = 100 * i[k] / i["total"]
            if v >= 0.05:
                text = f"{num(v)}{' €' if k == 'publico' else ''}" if k == "publico" or v >= 9 else ""
                seg.append(f'<i style="width:{v:.2f}%;background:{color};color:{kit.ink_on(color)}{"" if k == "publico" else ";text-indent:5px"}" data-tip="{esc(name)}: {esc(pct(v))}">{text}</i>')
        owe = 100 * (d.debt(p, y) or 0) / i["total"]
        a, b = 100 * d.state(p, 2022) / i["total"], 100 * d.state(p, 2024) / i["total"]
        dots = (f'<span class="ln" style="left:{min(a, b):.2f}%;width:{abs(a - b):.2f}%"></span><span class="d" style="left:{a:.2f}%;background:#8f8d85"></span><span class="d" style="left:{b:.2f}%;background:{BLUE}"></span>'
                f'<span class="v" style="left:{max(a, b):.2f}%">{num(a)} → {num(b)}</span>')
        body.append(f'<li><span class="who">{d.linked(p)}<small>{m1(i["total"])} M€</small></span><span class="p"><span class="k">Ingresos</span><span class="t">{"".join(seg)}</span></span>'
                    f'<span class="p"><span class="k">Deuda</span><span class="t"><i style="width:{owe:.2f}%;background:{PURPLE}"></i><b>{num(owe) if owe >= .5 or not owe else "menos de 1"}</b></span></span>'
                    f'<span class="p"><span class="k">Del Estado</span><span class="t">{dots}</span></span></li>')
    return legend([(n, c) for _, n, c in PARTS] + [("Deuda", PURPLE)]) + f'<ul class="pmx">{head}{"".join(body)}</ul>'


def portrait_table(d: Data) -> str:
    y = d.last
    rows = []
    for p in d.audited:
        i, o = d.income(p, y), d.opinion(p, y)
        per = [100 * i[k] / i["total"] for k, _, _ in PARTS]
        rows.append([(d.linked(p), d.name[p]), (num(i["total"] / 1e6, 2), i["total"]), *[(num(v, 1), v) for v in per], (num((d.debt(p, y) or 0) / 1e6, 2), d.debt(p, y) or 0), (num(100 * (d.debt(p, y) or 0) / i["total"], 1), (d.debt(p, y) or 0) / i["total"]),
                     (num(d.state(p, 2022) / 1e6, 2), d.state(p, 2022)), (num(d.state(p, 2024) / 1e6, 2), d.state(p, 2024)), OPINION[o[0]][0]])
    return table(["Partido", ("Ingresos (M€)", "n"), ("Público %", "n"), ("Cargos %", "n"), ("Cuotas %", "n"), ("Donaciones %", "n"), ("Otros %", "n"), ("Deuda (M€)", "n"), ("Deuda por 100 €", "n"), ("Estado 2022 (M€)", "n"), ("Estado 2024 (M€)", "n"), "Opinión del Tribunal"],
                 rows, raw=(0,), caption=f"Los {len(rows)} partidos revisados por el Tribunal de Cuentas en {y}. «Estado» es la ayuda anual para funcionamiento.")


def opinion_matrix(d: Data, parties: list[str]) -> str:
    years = sorted(d.year)
    out = []
    for p in parties:
        cells = []
        for y in years:
            o = d.opinion(p, y)
            if not o:
                cells.append(f'<td class="na" data-tip="{esc(d.name[p])}, {y}: el Tribunal no revisó sus cuentas"></td>')
                continue
            text, sign, back, ink = OPINION[o[0]]
            cells.append(f'<td style="background:{back};color:{ink}" data-tip="{esc(d.name[p])}, {y}: {esc(text.lower())} (informe {num(o[1])}, página {o[2]} del PDF)">{sign}</td>')
        out.append(f'<tr><th scope="row">{d.linked(p)}</th>{"".join(cells)}</tr>')
    head = "".join(f'<th scope="col">{y}</th>' for y in years)
    return opinion_legend() + f'<div class="ts" style="max-height:none"><table class="ops"><thead><tr><th></th>{head}</tr></thead><tbody>{"".join(out)}</tbody></table></div>'


def cols(points: list[tuple[str, float | None]], fmt) -> str:
    """Columns with every value and every year on show; the kit names some of them when there are more than six."""
    out = columns(points, fmt, at={i for i, (_, v) in enumerate(points) if v is not None}).replace('<li class="c hot"', '<li class="c"')
    for lab, v in points:
        if v is None:
            out = out.replace(f'data-tip="{esc(lab)}: sin dato"><i style="height:100.0%"></i>', f'data-tip="{esc(lab)}: sin dato"><i style="height:100.0%"></i><span>{esc(lab)}</span>')
    return out


def said(q: dict, *about: str) -> str:
    """One literal sentence of the Court with what it is about and a link to its page."""
    return f"<li>{cite(q['cita'])}<small>{' · '.join(esc(a) for a in about if a)} · {link(q['enlace'], 'p.\u00a0' + str(q['pagina'] if 'pagina' in q else q['paginas'][0]))}</small></li>"


def years_of(q: dict) -> str:
    return "cuentas de " + q["ejercicios"].replace("-", " y ")


def found_list(d: Data, items: list[dict]) -> str:
    return '<ul class="said">' + "".join(said(q, d.d["temas"][q["tema"]], years_of(q)) for q in items) + "</ul>"


def breach_list(d: Data, items: list[dict], party: bool = True) -> str:
    who = lambda q: join([d.name[p] for p in q["partidos"]]) if party else ""  # noqa: E731
    return '<ul class="said">' + "".join(said(q, who(q), years_of(q), "artículo " + q["articulo"], "" if party else f"informe {num(q['informe'])}") for q in items) + "</ul>"


def acc(title: str, small: str, body: str, opened: bool = False) -> str:
    return f'<details class="acc"{" open" if opened else ""}><summary>{title}<small>{esc(small)}</small></summary>{body}</details>'


# Bank debt that was not paid, in plain words. The amounts are the ones of the quotes in data["impagos"], and the tests compare them.
UNPAID = {
    "ea": "**Eusko Alkartasuna.** Dejó de pagar cuatro operaciones con un banco hace más de 20 años. El banco le reclamó 2,55 millones de euros, con los intereses de demora. En 2018 un juez consideró prescritas tres de las cuatro, y el banco cobró 65.864 euros en 2021 ({0}).",
    "pp": "**PP.** En 2016 un banco dio de baja, por prescritos, 71.503 euros de créditos de más de veinte años. Eran de la Federación de Partidos de Alianza Popular. El PP alega que no tiene que anotarlos; el Tribunal considera que debe asumirlos ({0}).",
    "iu": "**Izquierda Unida.** En 2009 un banco aceptó perdonarle 589.192 euros de intereses de demora si devolvía el préstamo en sus plazos. El Tribunal dice que en 2016 no los cumplió y que el banco dejó esos intereses fuera del nuevo acuerdo; el partido alega que respetó lo pactado ({0}). Al acabar 2022 tenía 443.052 euros vencidos sin pagar ({1}).",
    "unio": "**Unió Democràtica de Catalunya.** Al acabar 2015 tenía 10,23 millones vencidos ({0}). En 2016 entró en concurso de acreedores, es decir, en quiebra. «Nunca antes» le había pasado a un partido, según los administradores del concurso ({1}).",
    "icv": "**Iniciativa per Catalunya Verds.** Un juzgado ordenó su liquidación en enero de 2020 ({0}). Al acabar 2019 debía 8,8 millones a los bancos ({1}).",
}


def unpaid(d: Data, *who: str) -> str:
    at = lambda p: [f"[informe {num(q['informe'])}, p.\u00a0{q['pagina']}]({q['enlace']})" for q in d.d["impagos"] if q["partido"] == p]  # noqa: E731
    return bullets([UNPAID[p].format(*at(p)) for p in who])


WHY = (("14\\. ?Seis", "no presentar las cuentas a tiempo"), ("[Dd]onaciones", "donaciones en contra de la ley"), ("[Aa]rtículo 15|control interno", "no tener control interno"), ("[Aa]rtículo 19|colaboración", "no colaborar con el Tribunal"))


def fine_table(d: Data, only: str = "") -> str:
    rows = []
    for f in d.fines["multas"]:
        if only and f["partido"] != only:
            continue
        end = f"Anulada por el Tribunal Supremo{fecha_of(f['resolucion'])}" if f["anulada"] else f"Recurso rechazado{fecha_of(f['resolucion'])}" if f["resolucion"] else "Recurrida, sin resolver en la lista" if f["recurso"] else "Sin recurso en la lista"
        why = up(join([text for pattern, text in WHY if re.search(pattern, f["infraccion"])]))
        head = f"{fecha(f['fecha'])}<small>cuentas de {esc(f['cuentas'])}</small>" if only else f"{d.linked(f['partido'])}<small>{fecha(f['fecha'])}, cuentas de {esc(f['cuentas'])}</small>"
        rows.append([(wide(head, 96), f["fecha"]), (num(f["importe"], 2), f["importe"]), wide(esc(end), 112), wide(f"{esc(why)}<small>«{esc(f['infraccion'])}»</small>", 190)])
    return whole(table(["Fecha y cuentas" if only else "Partido, fecha y cuentas", ("Multa (€)", "n"), "Qué pasó después", "Motivo y, debajo, cómo lo escribe la lista"], rows, raw=(0, 2, 3), sort=not only))


def fecha_of(text: str) -> str:
    """'ESTIMADO, anulada sanción 03/06/2026' -> ' (3 de junio de 2026)'."""
    part = text.split()[-1].split("/")
    return f" ({fecha('-'.join(reversed(part)))})" if len(part) == 3 else ""


# --- hub --------------------------------------------------------------------------------------------------------------

def hub(d: Data) -> Page:
    y, s, g = d.last, d.sum(d.last), d.grant
    share = 100 * s["publico"] / s["total"]
    inc = {p: d.income(p, y) for p in d.audited}
    big = {p: d.share(p, y) for p in d.big}
    lo, hi = min(big, key=big.get), max(big, key=big.get)
    owes = sorted(d.audited, key=lambda p: -(d.debt(p, y) or 0))
    five, total_debt = owes[:5], d.owed[y]
    five_share = 100 * sum(d.debt(p, y) for p in five) / total_debt
    fees, gifts = max(d.big, key=lambda p: inc[p]["cuotas"] / inc[p]["total"]), max(d.big, key=lambda p: inc[p]["donaciones"] / inc[p]["total"])
    of100 = lambda p, k: num(100 * inc[p][k] / inc[p]["total"])  # noqa: E731
    half = sum(1 for p in d.audited if d.share(p, y) > 50)
    under = next(p for p in d.audited if d.share(p, y) <= 50)
    c = d.year[y]["columnas"]
    giver = {k: c.get(k, 0) for k, _ in GIVERS}

    full = figure("retrato", f"Entre {num(big[lo])} y {num(big[hi])} de cada 100 euros que ingresan los partidos grandes son públicos, y cinco deben el {num(five_share)} % de todo lo que se debe", portrait(d),
                  dek=f"Los {len(d.big)} partidos que ingresaron más de 2 millones de euros en {y}. Los tres dibujos usan la misma escala: euros por cada 100 que ingresó el partido ese año. Cada raya gris son 25 euros.",
                  source=d.src("pagos", extra=d.report(1711)), table_html=portrait_table(d),
                  notes="«Dinero público» suma las ayudas del Estado y las comunidades, las de las elecciones y lo que pasan al partido sus grupos en parlamentos, ayuntamientos y diputaciones. Movimiento Sumar y Junts no estaban entre los partidos revisados en 2022.")
    myths = bullets([
        f"**«Viven de sus afiliados».** Las cuotas son {num(100 * s['cuotas'] / s['total'])} de cada 100 euros. De los {len(d.big)}, {THE[fees]} es el que más saca de ellas: {of100(fees, 'cuotas')} de cada 100.",
        f"**«Los pagan grandes donantes».** Las donaciones suman {num1(s['donaciones'] / 1e6)} millones, menos de 1 euro de cada 100. La excepción es {THE[gifts]}, con {of100(gifts, 'donaciones')} de cada 100.",
        f"**«Están en manos de los bancos».** Todo lo que deben equivale a {num(100 * total_debt / s['total'])} de cada 100 euros de un año de ingresos, y {join([THE[p] for p in five])} deben el {num(five_share)} %.",
        f"**«Con unas elecciones ganan todos».** La ayuda anual del Estado no crece al votar: son {num1(g['dotacion'] / 1e6)} millones, y lo que gana un partido lo pierde otro."])
    ps, pp = inc["psoe"]["giver"], inc["pp"]["giver"]

    gives = figure("quien-paga", f"El Estado pone {num(giver['estado'] / 1e6)} de los {num(s['publico'] / 1e6)} millones públicos, y los grupos de los parlamentos autonómicos, {num(giver['asambleas'] / 1e6)}",
                   bars([(n, giver[k], None, BLUE) for k, n in GIVERS], me), dek=f"Dinero público que ingresaron los {s['partidos']} partidos revisados en {y}, según quién lo dio.", source=d.src(extra=d.report(1711)),
                   table_html=table(["Quién lo da", ("Millones de euros", "n"), ("% del total", "n")], [[n, (num(giver[k] / 1e6, 2), giver[k]), (pct(100 * giver[k] / s["publico"]), giver[k])] for k, n in GIVERS]))

    yrs = sorted(d.year)
    run, vote = {a: d.real(d.year[a]["ordinaria"], a) for a in yrs}, {a: d.real(d.year[a]["electoral"], a) for a in yrs}
    top = max(yrs, key=lambda a: run[a] + vote[a])
    series = figure("por-ano", f"{num((run[top] + vote[top]) / 1e6)} millones públicos en {top}, con dos elecciones generales, y {num((run[y] + vote[y]) / 1e6)} en {y}, sin ninguna",
                    lines([{"name": "Para funcionar", "color": BLUE, "points": [(a, run[a] / 1e6) for a in yrs]}, {"name": "Por las elecciones", "color": ORANGE, "points": [(a, vote[a] / 1e6) for a in yrs]}], lambda v: f"{num(v)} M€"),
                    dek="Millones de euros de 2025, para poder comparar años con precios distintos.", source=d.src("ipc", "poblacion", extra=f"informes {d.reports()} del Tribunal de Cuentas"),
                    notes=f"Los partidos revisados cambian de un año a otro: {d.year[yrs[0]]['partidos']} en {yrs[0]} y {s['partidos']} en {y}. En 2018 y 2019 falta Nueva Canarias, que entregó sus cuentas con años de retraso y no está en los cuadros. En el informe de 2016 las ayudas electorales están contadas también dentro de las del Estado; aquí se cuentan una vez.",
                    table_html=table(["Año", ("Partidos", "n"), ("Para funcionar (M€)", "n"), ("Por las elecciones (M€)", "n"), ("Total (M€)", "n"), ("Total en euros de 2025 (M€)", "n"), ("Por habitante (€)", "n")],
                                     [[str(a), (str(d.year[a]["partidos"]), d.year[a]["partidos"]), (num(d.year[a]["ordinaria"] / 1e6, 1), d.year[a]["ordinaria"]), (num(d.year[a]["electoral"] / 1e6, 1), d.year[a]["electoral"]), (num(d.sum(a)["publico"] / 1e6, 1), d.sum(a)["publico"]),
                                       (num((run[a] + vote[a]) / 1e6, 1), run[a]), (num(d.sum(a)["publico"] / d.people[a], 2), d.sum(a)["publico"])] for a in yrs]))

    by = g["listas"]
    votes = figure("reparto", f"El PP cobra {m1(by[0]['total'])} millones al año del Estado; el PSOE, {m1(by[1]['total'])}, y Vox, {m1(by[2]['total'])}",
                   split([(esc(x["lista"]), [x["por_escanos"], x["por_votos"]]) for x in by], [("Por sus escaños", BLUE), ("Por sus votos", "#8fbbee")], me),
                   dek="Ayuda anual para funcionamiento de cada lista que sacó algún diputado en julio de 2023. Es la que rige en 2024, 2025 y 2026.", source=d.src("pagos", "votos23", "ley"),
                   table_html=table(["Lista", ("Votos", "n"), ("Diputados", "n"), ("Por escaños (€)", "n"), ("Por votos (€)", "n"), ("Total al año (€)", "n"), ("Euros por voto", "n")],
                                    [[x["lista"], (num(x["votos"]), x["votos"]), (str(x["escanos"]), x["escanos"]), (num(x["por_escanos"]), x["por_escanos"]), (num(x["por_votos"]), x["por_votos"]), (num(x["total"]), x["total"]), (num(x["por_voto"], 2), x["por_voto"])] for x in by]),
                   notes="La fórmula de la ley, aplicada a los resultados oficiales, da lo mismo que publica el BOE, lista por lista, con menos de 1 euro de diferencia.")
    least, most = min(by, key=lambda x: x["por_voto"]), max(by, key=lambda x: x["por_voto"])
    sumar = sorted(((d.state(p, 2025), p) for p in ("sumar", "podemos", "iu", "comuns", "masmadrid", "compromis", "equo", "alianzaverde", "drago", "mesmallorca")), reverse=True)

    moved = sorted((p for p in d.d["estado"]["ano"] if abs(d.state(p, 2024) - d.state(p, 2022)) > 1), key=lambda p: -(d.state(p, 2024) - d.state(p, 2022)))
    gain = {p: d.state(p, 2024) - d.state(p, 2022) for p in moved}
    show = [p for p in moved if abs(gain[p]) >= 4e5]
    before = figure("antes-y-despues", f"Tras las elecciones de julio de 2023 el PP cobra {num1(gain['pp'] / 1e6)} millones más al año, y Ciudadanos, {num1(-gain['cs'] / 1e6)} menos",
                    kit.dumbbell([(f"{d.name[p]} ({'+' if gain[p] > 0 else '−'}{m1(abs(gain[p]))})", d.state(p, 2022) / 1e6, d.state(p, 2024) / 1e6) for p in show], "2022, con los votos de 2019", "2024, con los votos de 2023", lambda v: f"{num(v, 1)} M€" if v else "0"),
                    dek="Ayuda del Estado para funcionamiento en un año completo. Entre paréntesis, la diferencia. Están los partidos que cambian más de 400.000 euros.", source=d.src("pagos"),
                    table_html=table(["Partido", ("2022 (€)", "n"), ("2024 (€)", "n"), ("Diferencia (€)", "n")], [[(d.linked(p), d.name[p]), (num(d.state(p, 2022)), d.state(p, 2022)), (num(d.state(p, 2024)), d.state(p, 2024)), (("+" if gain[p] > 0 else "") + num(gain[p]), gain[p])] for p in moved], raw=(0,)))

    order = d.d["norma"]["orden2026"]
    after = bullets([
        f"**La ayuda anual cambia de manos.** La ley la reparte según «las últimas elecciones al Congreso de los Diputados» ([artículo 3.2]({d.d['norma']['citas']['reparto']['enlace']})). En 2023 el reparto viejo se pagó hasta el 23 de julio, el día en que se votó, y el nuevo desde el 24.",
        f"**Las elecciones tienen su propia ayuda.** Son [{num(order['escano'], 2)} euros por diputado o senador, {num(order['voto_congreso'], 2)} euros por voto al Congreso y {num(order['voto_senado'], 2)} por voto al Senado]({BOE}{order['boe']}), y nunca más de lo que el partido demuestre haber gastado.",
        f"**Primero hay que enseñar las facturas.** Los partidos presentan las cuentas de la campaña [entre los 100 y los 125 días después de votar]({LAW}BOE-A-1985-11672#acientotreintaytres), del {when(100)} al {when(125)} de 2027, y el Tribunal de Cuentas tiene hasta el {when(200)} para revisarlas.",
        f"**Todavía no hay cifras por partido.** A {d.day} el BOE no había publicado los resultados oficiales. Cuando salgan, calcularemos el nuevo reparto; antes sería una suposición."])

    long = [p for p in d.pages if sum(d.share(p, a) is not None for a in yrs) >= 4]
    matrix = figure("dependencia", f"{half} de los {s['partidos']} partidos revisados en {y} sacaron de las administraciones más de la mitad de sus ingresos",
                    kit.heat([d.name[p] for p in long], [str(a) for a in yrs], {(d.name[p], str(a)): (v, f"{d.name[p]}, {a}: {pct(v)} de dinero público") for p in long for a in yrs if (v := d.share(p, a)) is not None}, corner="Partido"),
                    dek=f"Qué parte de los ingresos de cada partido es pública. Partidos con ficha y al menos cuatro años revisados. El único por debajo de la mitad en {y} es {d.name[under]} ({num(d.share(under, y))} %), que no está en el cuadro.",
                    source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas"), notes="En 2015, 2016 y 2019 hubo elecciones generales y ayudas de campaña. Podemos en 2014 y Vox en 2018 aún no tenían diputados en el Congreso, y EH Bildu ingresó en 2014 una donación de 100.000 euros y 56 céntimos más. Un guion: el Tribunal no revisó ese año las cuentas de ese partido.")

    peer = [{"pais": c, "pct": both if both is not None else plain, "euros": e} for c, plain, _, both, e in d.d["pares"]]
    spain = next(x for x in peer if x["pais"] == "España")
    priced, weighed = [x for x in peer if x["euros"] is not None], [x for x in peer if x["pct"] is not None]
    dearer, lighter, heavier = sum(x["euros"] > spain["euros"] for x in priced), sum(x["pct"] < spain["pct"] for x in weighed), [x["pais"] for x in weighed if x["pct"] > spain["pct"]]
    abroad = figure("europa", f"Por habitante, España da a sus partidos menos que {dearer} de {len(priced) - 1} países europeos; en sus ingresos pesa más que en {lighter} de {len(weighed) - 1}",
                    bars([(x["pais"], x["euros"], None, BLUE if x is spain else "#8fbbee", f"{num(x['pct'])} % de los ingresos" if x["pct"] is not None else "peso en los ingresos: sin cifra") for x in sorted(priced, key=lambda x: -x["euros"])], lambda v: f"{num(v, 2)} €"),
                    dek=f"En España son {num(spain['euros'], 2)} euros al año por habitante y el {num(spain['pct'])} % de los ingresos de los partidos, según un estudio del Parlamento Europeo de 2021. La barra son los euros; debajo de cada país está el peso en los ingresos.", source=d.src("europa"),
                    notes=f"Son estimaciones del estudio, con el último dato de cada país. Dejan fuera el dinero de los grupos políticos, y en España también el de las comunidades: por eso no se pueden poner al lado de los {num(s['publico'] / d.people[y], 2)} euros y el {num(share)} % de {y}. En los ingresos pesa más que en España en {join(heavier)}, y lo mismo en {join([x['pais'] for x in weighed if x['pct'] == spain['pct'] and x is not spain])}.",
                    table_html=table(["País", ("Euros por habitante", "n"), ("% de los ingresos para funcionar", "n"), ("% de los ingresos de campaña", "n"), ("% de las dos cosas juntas", "n")],
                                     [[c, *[("–" if v is None else num(v, 2 if k == 0 else 0), -1 if v is None else v) for k, v in enumerate((e, plain, vote, both))]] for c, plain, vote, both, e in d.d["pares"]], caption="Los 27 países de la Unión Europea. Un guion: el estudio no da la cifra."))

    a0, owed = min(d.owed), d.owed
    colors = dict(zip(five, (BLUE, ORANGE, GREEN, PURPLE, YELLOW)))
    debt_all = figure("deuda", f"La deuda de los partidos baja de {m1(owed[a0])} millones en {a0} a {m1(owed[y])} en {y}",
                      split([(str(a), [d.debt(p, a) for p in five] + [owed[a] - sum(d.debt(p, a) for p in five)] if a in owed else None) for a in range(a0, y + 1)], [(d.name[p], colors[p]) for p in five] + [("Los demás", GREY)], me, "sin cuadro completo en el informe"),
                      dek="Lo que debían a bancos y a otros prestamistas al acabar el año, en millones de euros de cada año. La tabla da el total también con precios de 2025.", source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas"),
                      table_html=table(["Año", *[(d.name[p], "n") for p in five], ("Total (M€)", "n"), ("En euros de 2025 (M€)", "n")], [[str(a), *[(num(d.debt(p, a) / 1e6, 1), d.debt(p, a)) for p in five], (num(v / 1e6, 1), v), (num(d.real(v, a) / 1e6, 1), d.real(v, a))] for a, v in sorted(owed.items())]))
    bank = lambda p, a: (x := d.d["deuda"]["partidos"].get(p, {}).get(str(a))) and x[0]  # noqa: E731
    pair = lambda a: m1(bank("psoe", a) + bank("pp", a))  # noqa: E731
    debt_by = figure("deuda-por-partido", f"El PSOE y el PP debían a los bancos {pair(2015)} millones en 2015 y {pair(y)} en {y}",
                     lines([{"name": d.name[p], "color": colors[p], "points": [(a, None if (v := bank(p, a)) is None else v / 1e6) for a in yrs]} for p in five], lambda v: f"{num(v)} M€"),
                     dek=f"Deuda con bancos de los cinco partidos que más debían al acabar {y}, en millones de euros de cada año.", source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas"),
                     notes="Los datos de 2014, 2015, 2018 y 2021 salen del balance de cada partido; los demás, del cuadro de deuda del Tribunal. No incluye a otros prestamistas.",
                     table_html=table(["Partido", *[(str(a), "n") for a in yrs]], [[(d.linked(p), d.name[p]), *["–" if (v := bank(p, a)) is None else (num(v / 1e6, 1), v) for a in yrs]] for p in owes if any((bank(p, a) or 0) > 1e6 for a in yrs)], raw=(0,), caption="Millones de euros. Partidos revisados en 2022 que alguna vez debieron más de 1 millón a los bancos."))

    op, late, court_says = d.opinions, d.fines["sin_presentar"], d.d["citas"]
    more = court_says["otros_acreedores"]
    missing, silent_web = (d.count[k, str(y)]["partidos"] for k in ("memoria", "web_donaciones"))
    inside = re.search(r"y (\d+) en 2022", court_says["grupos"]["cita"]).group(1)
    given, part = re.search(r"([\d,]+) millones en 2022, .* del (\d+) %", court_says["parlamentarios"]["cita"]).groups()
    guard = sum(d.state(p, 2025, "s") for p in d.d["estado"]["ano"])
    total_op = sum(op.values())
    reg22 = Counter()
    for p in d.reg["partido"]:
        for (a, level), v in d.local(p).items():
            if a == y:
                reg22[level] += sum(v.values())
    seen = figure("registro", f"Los grupos locales pasaron {m1(giver['locales'])} millones a sus partidos en {y}; el registro público de ayudas recoge {m1(reg22['loc'])}",
                  bars([("Ayuntamientos y diputaciones, según el Tribunal", giver["locales"], None, BLUE), ("Ayuntamientos y diputaciones, según el registro", reg22["loc"], None, "#8fbbee"),
                        ("Comunidades y sus parlamentos, según el Tribunal", giver["asambleas"] + giver["autonomicos"], None, BLUE), ("Comunidades y sus parlamentos, según el registro", reg22["aut"], None, "#8fbbee")], me),
                  table_html=table(["Quién da el dinero", ("Según el Tribunal (M€)", "n"), ("Según el registro (M€)", "n")], [["Ayuntamientos y diputaciones", (num(giver["locales"] / 1e6, 2), giver["locales"]), (num(reg22["loc"] / 1e6, 2), reg22["loc"])],
                                                                                                                                   ["Comunidades y sus parlamentos", (num((giver["asambleas"] + giver["autonomicos"]) / 1e6, 2), giver["asambleas"]), (num(reg22["aut"] / 1e6, 2), reg22["aut"])]]),
                  dek=f"La misma clase de dinero en dos fuentes oficiales, {y}.", source=d.src("bdns", extra=d.report(1711)))
    trap = next(v for k, v in d.reg["estatal"].items() if k == "2023:funcionamiento")
    paid23 = sum(d.state(p, 2023) for p in d.d["estado"]["ano"])

    def money(p: str) -> list:
        st = sum(d.state(p, a, k) for a in range(2022, 2027) for k in "os")
        loc = {lv: sum(sum(v.values()) for (_, level), v in d.local(p).items() if level == lv) for lv in ("aut", "loc")}
        return [(d.linked(p), d.name[p]), *[(num(v / 1e6, 2), v) for v in (st + sum(loc.values()), st, loc["aut"], loc["loc"])]]
    ask, ld = kit.faq([
        ("¿Cuánto dinero público reciben los partidos políticos?", f"En {y}, el último año revisado, {num1(s['publico'] / 1e6)} millones de euros entre {s['partidos']} partidos: {num(s['publico'] / d.people[y], 2)} euros por habitante. En {top}, con dos elecciones generales, fueron {num1(d.sum(top)['publico'] / 1e6)} millones."),
        ("¿Cuánto cobra un partido por cada voto y cada diputado?", f"Para su funcionamiento, {num(g['escano'])} euros al año por diputado y {num(g['voto'], 2)} euros al año por voto, con los resultados de julio de 2023. Solo cuentan las listas que sacan algún diputado."),
        ("¿Cuánto cobrarán los partidos por las elecciones generales de 2026?", f"Hasta {num(order['escano'], 2)} euros por cada diputado o senador, {num(order['voto_congreso'], 2)} euros por voto al Congreso y {num(order['voto_senado'], 2)} por voto al Senado, solo si sacan algún escaño y sin pasar de lo que demuestren haber gastado."),
        ("¿Qué partido recibe más dinero del Estado?", f"El PP: {mill(by[0]['total'])} al año para funcionamiento desde julio de 2023. Le siguen el PSOE, con {m1(by[1]['total'])} millones, y Vox, con {m1(by[2]['total'])}."),
        ("¿Cuánto deben los partidos a los bancos?", f"Al acabar {y} debían {mill(owed[y])} a bancos y otros prestamistas. {up(join([THE[p] for p in five]))} deben el {num(five_share)} %."),
        ("¿Pueden los bancos perdonar la deuda a un partido?", "No. La ley de financiación se lo prohíbe, entera o en parte. Pero los informes recogen deudas que no se pagaron: Eusko Alkartasuna dejó de pagar cuatro operaciones, un juez consideró prescritas tres y el banco cobró 65.864 euros de los 2,55 millones que reclamaba."),
        ("¿Quién controla las cuentas de los partidos?", f"El Tribunal de Cuentas. De {total_op} cuentas anuales que revisó entre 2014 y {y}, {op['favorable']} pasaron sin reparos."),
    ])
    files = [("estado-pagos.csv", "Pagos del Estado por trimestre"), ("registro-subvenciones.csv", "Registro nacional, ayuda por ayuda"), ("beneficiarios-y-partidos.csv", "Qué partido es cada beneficiario"), ("votos-y-escanos.csv", "Votos y escaños"),
             ("tribunal-ingresos.csv", "Ingresos por partido y año"), ("tribunal-totales.csv", "Totales por año"), ("tribunal-deuda.csv", "Deuda por partido y año"), ("pares-europeos.csv", "Otros países europeos"), ("fuentes.csv", "Archivos originales con su huella")]
    body = "".join([
        stats([("Ayuda del Estado para funcionamiento", f"{num1(g['dotacion'] / 1e6)} millones €", f"al año, entre los partidos con diputados. Otros {num1(guard / 1e6)} millones son para seguridad"),
               ("Por cada diputado", f"{num(g['escano'])} €", f"al año, y {num(g['voto'], 2)} € por cada voto, con los resultados de 2023"),
               (f"Deuda al acabar {y}", f"{m1(owed[y])} millones €", f"con bancos y otros prestamistas. En {a0} eran {m1(owed[a0])}"),
               ("Cuentas anuales sin reparos", f"{op['favorable']} de {total_op}", f"según el Tribunal de Cuentas, de 2014 a {y}")]),
        section("El retrato completo de cada partido", full, "<h3>Lo que se suele decir y lo que dicen las cuentas</h3>", myths,
                prose(f"Queda algo sin resolver: en {y}, {inside} de los {s['partidos']} partidos metieron en sus cuentas las de algunos o de todos sus grupos políticos, y el Tribunal dice que [no hacerlo no incumple la ley]({court_says['grupos']['enlace']}). El PSOE incluye {m1(ps['locales'])} millones de sus grupos en ayuntamientos y diputaciones; el PP, {m1(pp['locales'])}. Por eso el tamaño de dos partidos no se puede comparar sin más. Y el {num(share)} % es un mínimo: el dinero de los grupos que quedan fuera también es público."), id="retrato-completo"),
        section("Quién da el dinero público", prose(f"En {y} los partidos recibieron {num(s['publico'] / d.people[y], 2)} euros públicos por habitante. Una parte grande no es una ayuda directa: las instituciones pagan a los grupos políticos (el del Congreso, el del parlamento autonómico, el del ayuntamiento) y el grupo pasa dinero al partido. La ley lo cuenta como financiación pública.",
                f"Los grupos del Congreso, del Senado y de los parlamentos autonómicos pasaron así a sus partidos {given} millones en {y}: el {part} % de lo que recibieron, [según el Tribunal de Cuentas]({court_says['parlamentarios']['enlace']})."), gives, series, id="quien-lo-da"),
        section("Cuánto da el Estado a cada partido en 2026", prose(f"La cantidad es la misma desde finales de 2021: {num1(g['dotacion'] / 1e6)} millones al año. Con los precios de 2026 compra un {num(100 - 100 * d.ipc[2022] / d.ipc[2026], 0)} % menos que en 2022. Un tercio se reparte por escaños y dos tercios por votos."), votes,
                prose(f"Por eso un voto no vale igual en todas las listas: de {num(least['por_voto'], 2)} euros al año en {THE[least['id']]} a {num(most['por_voto'], 2)} en {THE[most['id']]}. Los {num(d.d['sin_escano']['votos'])} votos a listas sin diputado no dan derecho a nada: el {d.d['sin_escano']['primera'][0]}, con {num(d.d['sin_escano']['primera'][1])}, no recibe esta ayuda.",
                      f"Sumar se presentó como coalición y su ayuda se reparte entre los partidos que la forman: {join([f'{THE.get(p, d.name[p])} ({m1(v)}' + (' millones al año)' if i == 0 else ')') for i, (v, p) in enumerate(sumar) if v >= 1e5] + [f'otros {sum(v < 1e5 for v, _ in sumar)} con menos de 0,1 millones cada uno'])}."), id="estado-2026"),
        section("Qué cambia con cada elección", before, "<h3>Y ahora, después del 29 de noviembre de 2026</h3>", after, id="elecciones"),
        section("Cuánto dependen del dinero público", matrix,
                prose(f"El Tribunal de Cuentas habla de un 70 % en 2021 y en 2022: es lo que sale sin contar las ayudas por elecciones. Cree conveniente «equilibrar el peso» del dinero público y del privado ([p.\u00a0{d.d['citas']['equilibrar']['pagina']}]({d.d['citas']['equilibrar']['enlace']}))."), abroad, id="dependencia-publica"),
        section("Cuánto deben", debt_all, debt_by, "<h3>Deudas con bancos que no se pagaron, o no a tiempo</h3>",
                prose("La ley prohíbe desde 2015 que un banco perdone deuda a un partido. Los informes de 2014 a 2022 no dan una lista de deudas perdonadas, pero cuentan estos casos:"), unpaid(d, *UNPAID),
                prose(f"Los informes no dicen cuánto recuperaron los bancos en los dos últimos. El Tribunal recomienda ir más lejos: que «{more['cita'].rstrip('.')}» ([p. {more['pagina']}]({more['enlace']})), y que la norma no se esquive dejando de pagar «la deuda vencida de forma indefinida»."), id="deudas"),
        section("Qué dice el Tribunal de Cuentas", bullets([
            f"**{op['favorable']} de {total_op} cuentas anuales pasaron sin reparos** entre 2014 y {y}. En {op['desfavorable']} dijo que no reflejan bien la situación del partido, y en {op['sin opinión']} no pudo opinar.",
            f"**{d.fines['ordinaria']['multas']} multas en {d.fines['ordinaria']['expedientes']} expedientes** por las cuentas anuales. Suman {num1(d.fines['importe']['impuesto'] / 1e6)} millones, y el Tribunal Supremo ha anulado el {num(100 * d.fines['importe']['anulado'] / d.fines['importe']['impuesto'])} % de esa cantidad.",
            f"**{late['sin_multa']} de {late['expedientes']} expedientes por no presentar las cuentas** acabaron sin multa.",
            f"**A {missing} de los {s['partidos']} partidos les falta información obligatoria** en las cuentas de {y}, y {silent_web} no decían en su web si habían recibido donaciones de más de 25.000 euros.",
            f"**Lo mismo, año tras año.** Desde {yrs[0]}, entre el {num(d.repeat('cuotas')[0])} % y el {num(d.repeat('cuotas')[1])} % de los partidos ha metido cada año cuotas en cuentas bancarias que no son para eso. Publicar las cuentas en la web sí ha mejorado: en {yrs[0]} no lo hacía bien el {num(100 * d.count['web', str(yrs[0])]['partidos'] / d.count['web', str(yrs[0])]['revisados'])} %, y en {y} lo hicieron todos.",
            f"**Tardó {num(d.wait[y][1])} meses en revisar las cuentas de {y}.** La ley le da seis."]),
            prose(f"[Los detalles, con las frases del Tribunal y su página](/{BASE}tribunal-de-cuentas/)."), id="tribunal"),
        section("Lo que no se ve en el registro público de ayudas", prose(f"España tiene un registro nacional de subvenciones con una categoría para partidos: {num(d.reg['concesiones'])} ayudas y {num(d.reg['importe'] / 1e6)} millones de euros desde 2022. Sirve para seguir la ayuda del Estado, pero le falta casi todo lo demás."), seen,
                prose(f"En {y} registraron alguna ayuda a grupos políticos {num(d.reg['locales_que_registran'][str(y)])} ayuntamientos y diputaciones, de más de 8.000. La [Ley General de Subvenciones]({LAW}BOE-A-2003-20977) deja fuera el dinero de los grupos políticos, aunque la [ley de financiación de los partidos]({LAW}BOE-A-2007-13022) obliga a publicar cada año lo que se da a los partidos.",
                      f"Tiene además una trampa: en 2023 figuran {m1(trap)} millones de ayuda estatal para funcionamiento, y el Estado pagó {m1(paid23)}. El registro suma entero el reparto de antes de las elecciones y también el de después. Aquí usamos los pagos del BOE."), id="registro-publico"),
        section("Busca un partido", prose(f"Los {len(d.pages)} partidos con más dinero público localizado desde 2022, en millones de euros. «Locales» son los ayuntamientos y las diputaciones. **Es un mínimo**: faltan las ayudas que las administraciones no registran."),
                whole(table(["Partido", ("Total", "n"), ("Estado", "n"), ("Comunidades", "n"), ("Locales", "n")], [money(p) for p in d.pages], raw=(0,))),
                prose(f"De los {num(d.reg['nif'])} beneficiarios del registro, {next(k['nif'] for k in d.reg['clases'] if k['clase'] == 'no_partido')} no son partidos (sindicatos, ONG, fundaciones) y quedan fuera. Los reconocemos por su número fiscal o por su nombre, y [la lista completa está publicada](/datos/partidos/beneficiarios-y-partidos.csv)."), id="partidos"),
        limits(f"Las últimas cuentas revisadas son las de {y}. De 2023 en adelante se conocen los pagos del Estado, no los ingresos completos ni la deuda.", "Lo que entregan los cargos sale de su sueldo, que casi siempre paga una administración. El Tribunal lo cuenta como dinero privado, y aquí también.",
               "Las fundaciones de los partidos tienen su propio informe y no están sumadas.", f"{s['partidos'] - int(inside)} de los {s['partidos']} partidos no metieron en sus cuentas de {y} las de ninguno de sus grupos políticos. De esos grupos se conoce lo que pasan al partido, no lo que se quedan.",
               "Las coaliciones no se reparten entre sus miembros cuando el documento oficial no lo hace.", "Que un partido suba o baje tras unas elecciones es el resultado de la fórmula de la ley, no una decisión sobre ese partido."),
        ask,
        section("Descargar los datos", prose(d.file(*files)), id="datos"),
        section("Fuentes", sources([(*SRC["pagos"], f"{len(d.d['estado']['trimestres'])} anuncios de pago, de finales de 2021 a septiembre de 2026"), (*SRC["bdns"], f"{num(d.reg['concesiones'])} ayudas de 2022 a diciembre de 2026"),
                 *[(f"Informe {num(int(n))} del Tribunal de Cuentas", r["enlace"], ("cuentas anuales de " if n != "1616" else "cuentas de las elecciones generales de ") + join([str(a) for a in r["anos"]])) for n, r in sorted(d.d["informes"].items(), key=lambda x: x[1]["anos"][-1])],
                 (*SRC["votos23"], "votos y escaños de cada lista"), (*SRC["ley"], "reparto, límites y sanciones"), (*SRC["loreg"], "ayudas y plazos electorales"), (*SRC["orden"], "cantidades de noviembre de 2026"), (*SRC["ipc"], "para comparar años en euros de 2025"), (*SRC["poblacion"], "habitantes a mitad de año"), (*SRC["europa"], "peso del dinero público en otros países")]), id="fuentes"),
    ])
    return done(d, Page(BASE, "Subvenciones a los partidos políticos: cuánto reciben en 2026",
                        "Cuánto dinero público reciben los partidos políticos, quién se lo da, cuánto vale un voto y un escaño, cuánto deben y qué dice el Tribunal de Cuentas.",
                        f"El {num(share)} % de lo que ingresan los partidos es dinero público", body, eyebrow="Financiación de los partidos", crumb="Financiación de los partidos",
                        dek=f"En {y}, el último año que ha revisado el Tribunal de Cuentas, {s['partidos']} partidos ingresaron {num(s['total'] / 1e6)} millones de euros: **{num(s['publico'] / 1e6)} públicos**, {num(s['cargos'] / 1e6)} de sus cargos, {num(s['cuotas'] / 1e6)} de cuotas y {num1(s['donaciones'] / 1e6)} de donaciones.",
                        links=[("Cuánto cobran en 2026", "#estado-2026"), ("Cuánto deben", "#deudas"), ("El Tribunal de Cuentas", f"/{BASE}tribunal-de-cuentas/"), ("Busca un partido", "#partidos")],
                        card=(f"{num(share)} %", "de lo que ingresan los partidos es dinero público"),
                        ld=[ld, dataset_ld(BASE, "Dinero público, ingresos y deuda de los partidos políticos en España", "Pagos del Estado por trimestre, ayudas registradas, ingresos, deuda y opinión del Tribunal de Cuentas por partido y año.",
                                           [(f"/datos/partidos/{f}", "text/csv") for f, _ in files], [SRC["pagos"], SRC["bdns"]], f"2014/{d.d['consulta']}", d.d["consulta"], ["partidos políticos", "subvenciones", "Tribunal de Cuentas", "deuda", "financiación"])]))


# --- Court of Auditors ------------------------------------------------------------------------------------------------

def court(d: Data) -> Page:
    y, op, fines = d.last, d.opinions, d.fines
    total = sum(op.values())
    now = sorted((p for p in d.d["opiniones"] if d.opinion(p, y)), key=lambda p: (-len(d.d["opiniones"][p]), d.name[p]))
    streak = lambda k: [p for p in now if len(d.d["opiniones"][p]) == 9 and all(o[0] == k for o in d.d["opiniones"][p].values())]  # noqa: E731
    bad, fair = streak("desfavorable"), streak("con salvedades")
    quote = d.d["citas"]
    odd, now_page = (d.d["informes"][k]["enlace"].partition("#")[0] + "#page=" for k in ("1573", "1711"))
    many = [r for (_, when), r in d.count.items() if when == str(y) and r["partidos"]]
    prior = lambda r: d.count.get((r["clave"], str(y - 1)), {}).get("partidos")  # noqa: E731
    sells, bought, shy = re.search(r"total de (\d+) partidos .* acumulado de (\d+) millones .* ya que (\d+) las", quote["contratos"]["cita"]).groups()
    sample, signed, bare = re.search(r"muestra de (\d+) .* total de ([\d.]+) .* En un (\d+) %", quote["muestra"]["cita"]).groups()
    back = [float(v.replace('.', '').replace(',', '.')) for v in re.findall(r"[\d.]+,\d\d", quote["seguridad"]["cita"])]
    legal = re.search(r"cuales (\d+) iban dirigidas al Gobierno", quote["recomendaciones"]["cita"]).group(1)
    page = lambda k: f"[p.\u00a0{quote[k]['pagina']}]({quote[k]['enlace']})"  # noqa: E731
    common = figure("recuento", f"A {many[0]['partidos']} de los {len(now)} partidos les falta información obligatoria en la memoria de sus cuentas", bars([(r["asunto"], r["partidos"], None, BLUE, None if prior(r) in (None, r["partidos"]) else f"{prior(r)} en {y - 1}") for r in many], num, top=len(now)),
                    dek=f"En cuántos partidos, de los {len(now)} revisados en {y}, vio el Tribunal cada cosa. La barra llena serían los {len(now)}.", source=d.src(extra=f"[informe {num(1711)} del Tribunal de Cuentas, conclusiones]({many[0]['enlace']})"),
                    notes=f"La memoria es el texto que explica las cuentas. Donde pone un solo número, el informe da el mismo para {y - 1} y {y}, salvo en el sistema para prevenir delitos y en las normas para contratar: ahí solo habla del cierre de {y}. En las frases, «PCAFP» es el plan contable de los partidos; «SPRP», el sistema para prevenir delitos, y «LOPP», la ley de partidos.",
                    table_html=table(["Qué vio el Tribunal", (str(y - 1), "n"), (str(y), "n"), "Sus palabras", ("Página", "n")], [[r["asunto"], ("sin dato" if prior(r) is None else num(prior(r)), prior(r) or 0), (num(r["partidos"]), r["partidos"]), cite(r["cita"]), (link(r["enlace"], str(r["pagina"])), r["pagina"])] for r in many], raw=(3, 4)))
    again, part = {k for k, _ in AGAIN}, lambda r: 100 * r["partidos"] / r["revisados"]  # noqa: E731
    spans, short = sorted({e for k, e in d.count if k in again}), lambda e: e.replace("-20", "-")  # noqa: E731
    ratio = lambda k, e: f"{d.count[k, e]['partidos']} de {d.count[k, e]['revisados']}"  # noqa: E731
    was, left = (lambda k: num(part(d.count[k, spans[0]]))), (lambda k: num(part(d.count[k, str(y)])))  # noqa: E731
    sizes = [r["revisados"] for r in d.count.values()]
    repeated = figure("repetidos", f"En {y} todos publicaron sus cuentas en su web, pero {ratio('cuotas', str(y))} metieron cuotas en cuentas bancarias que no son para eso",
                      kit.heat([v for _, v in AGAIN], [short(e) for e in spans], {(v, short(e)): (part(r), f"{r['partidos']} de {r['revisados']} partidos, cuentas de {e.replace('-', ' y ')}") for k, v in AGAIN for e in spans if (r := d.count.get((k, e)))}, corner="% de los partidos revisados"),
                      dek="De cada 100 partidos revisados, en cuántos vio el Tribunal cada cosa. Están los incumplimientos que cuentan al menos cinco de los seis informes, vayan a mejor o a peor.", source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas, conclusiones"),
                      notes=f"* Desde 2020 el Tribunal cuenta también lo que pide el plan contable de los partidos, así que esos años no se comparan con los anteriores. Los partidos revisados van de {min(sizes)} a {max(sizes)} y no son siempre los mismos. Las cuentas de 2018 y 2019 comparten número, y las de 2014 y 2015, en la memoria y en el informe del Tribunal. Un guion: el informe no da la cifra o, en las normas para contratar de 2014, aún no eran obligatorias. En 2022 el informe cuenta {d.count['normas', str(y)]['partidos']} partidos sin esas normas, aunque [su apartado sobre Nueva Canarias]({now_page}255) dice que tampoco las tenía.",
                      table_html=table(["Qué vio el Tribunal", "Cuentas de", ("Partidos", "n"), ("Revisados", "n"), ("%", "n"), ("Informe", "n"), ("Página", "n")], [[d.count[k, e]["asunto"], e.replace("-", " y "), (num(r["partidos"]), r["partidos"]), (num(r["revisados"]), r["revisados"]), (num(part(r)), part(r)), (num(r["informe"]), r["informe"]), (link(r["enlace"], str(r["pagina"])), r["pagina"])] for k, _ in AGAIN for e in spans if (r := d.count.get((k, e)))], raw=(6,)))
    said = lambda k: f'<p class="quote">{cite(quote[k]["cita"])} <small>({link(quote[k]["enlace"], f"p. {quote[k]["pagina"]}")})</small></p>'  # noqa: E731
    grid = figure("opiniones", f"{up(join([THE[p] for p in bad]))} suma nueve opiniones desfavorables seguidas; {join([THE[p] for p in fair])}, nueve con reparos", opinion_matrix(d, now),
                  dek=f"Qué opinó el Tribunal de las cuentas anuales de cada partido. Están los {len(now)} revisados en {y}.", source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas"),
                  notes=f"Rayado: el Tribunal no revisó ese año las cuentas del partido. En 2020 [el gráfico del informe]({odd}436) da a Más Madrid una opinión con reparos, pero [su apartado]({odd}205) dice que las cuentas «no presentan fielmente» su situación: aquí figura como desfavorable.",
                  table_html=table(["Partido", "Año", "Opinión", ("Informe", "n"), ("Página del PDF", "n")], [[d.name[p], a, OPINION[o[0]][0], (num(o[1]), o[1]), (str(o[2]), o[2])] for p, v in sorted(d.d["opiniones"].items(), key=lambda x: d.name[x[0]]) for a, o in v.items()], caption=f"Las {total} opiniones, también las de partidos que ya no existen."))
    kinds = '<ul class="checks">' + "".join(f"<li>{mark(k)}<b>{esc(OPINION[k][0])}: {num(op[k])}</b><p>{esc(t)}</p></li>" for k, t in (
        ("favorable", "Las cuentas muestran bien la situación del partido."), ("con salvedades", "Muestran bien su situación, salvo en los puntos que el Tribunal señala. El informe los llama «salvedades»."),
        ("desfavorable", "No muestran bien la situación del partido, por el peso de los errores o de lo que falta."), ("sin opinión", "El Tribunal no tuvo pruebas suficientes para decidir."))) + "</ul>"

    found = d.d["hallazgos"]
    reasons = "".join(acc(esc(d.name[p]), f"{OPINION[d.opinion(p, y)[0]][0].lower()} en {y} · {len(mine)} {'frase' if len(mine) == 1 else 'frases'}", found_list(d, mine) + (prose(f"[La página {of(THE[p])}, con sus ingresos y su deuda]({d.page(p)}).") if p in d.pages else "")) for p in sorted(now, key=lambda p: d.name[p].lower()) if (mine := sorted((q for q in found if q["partido"] == p), key=lambda q: q["pagina"])))
    silent = [d.name[p] for p in now if not any(q["partido"] == p for q in found)]
    inf = d.d["infracciones"]
    who = Counter(p for q in inf for p in q["partidos"])
    first = who.most_common(1)[0]
    nobody = [p for p in ("psoe", "psc", "erc", "podemos") if p not in who]
    amount = fines["importe"]
    punctual = re.search(r"(\d+) partidos .* los otros (\d+)", quote["plazo"]["cita"]).groups()
    late = fines["sin_presentar"]
    filed = {int(a): v for a, v in d.d["presentadas"]["partidos"].items()}
    lack = {a: v["no presentadas"] for a, v in filed.items()}
    every = {a: sum(v.values()) for a, v in filed.items()}
    z = max(filed)
    cash = [c for c in d.d["presentadas"]["sin_cuentas_con_dinero"] if "COMPROMIS" not in c["formacion"] and "PARTIT DEMOCRATA" not in c["formacion"]]
    law = d.d["norma"]["citas"]
    tardy = [p for p in d.pages if d.d["presentadas"]["por_partido"][p].get("2023") == "fuera de plazo"]
    names = {"JOVENTUTS": "Joventuts d'Esquerra Republicana", "AHORA": "Ahora Amurrio", "DEFENDAMOS": "Defendamos Calpe", "AIKE": "Aike, de Guadalajara"}
    got = Counter()
    for c in cash:
        got[names[c["formacion"].split()[0].split("-")[0]]] += c["importe"]
    e = d.d["elecciones2023"]
    cuts = sorted((r for r in e["partidos"] if r["reduccion"]), key=lambda r: -r["reduccion"])
    local = [("2015", "electoral-2015"), ("2019", "electoral-2019"), ("2023", "electoral-2023")]
    files = [("tribunal-opiniones.csv", "Opiniones"), ("tribunal-citas.csv", "Frases del Tribunal con su página"), ("tribunal-recuento.csv", "Cuántos partidos por incumplimiento"), ("sanciones.csv", "Expedientes y multas"), ("cuentas-presentadas.csv", "Quién ha presentado cuentas"), ("elecciones-2023-gastos.csv", "Elecciones de 2023")]
    body = "".join([
        stats([("Cuentas anuales sin reparos", f"{op['favorable']} de {total}", f"de 2014 a {y}"), ("Expedientes que acabaron en multa", f"{fines['ordinaria']['multas']} de {fines['ordinaria']['expedientes']}", "por las cuentas anuales, según la lista de junio de 2026"),
               ("Dinero de esas multas que anuló el Tribunal Supremo", f"{num(100 * amount['anulado'] / amount['impuesto'])} %", f"{num(amount['anulado'])} de {num(amount['impuesto'])} euros"),
               (f"Partidos inscritos sin cuentas de {z}", f"{num(lack[z])} de {num(every[z])}", f"consulta: {d.day}")]),
        section("Qué opina de las cuentas de cada partido", prose("Los partidos entregan sus cuentas cada año y el Tribunal de Cuentas da una opinión, como un auditor. Hay cuatro posibles."), kinds, grid, id="opinion"),
        section(f"El último informe: cuentas de 2021 y {y}", prose(f"Es el [informe {num(1711)}]({d.d['informes']['1711']['enlace']}), aprobado el {fecha(d.d['informes']['1711']['aprobado'])}. Los {len(now)} partidos entregaron sus cuentas; cada año, [{punctual[0]} a tiempo y {punctual[1]} tarde]({quote['plazo']['enlace']}). Esto concluye:"), said("salvedades"), said("desfavorables"), said("sin_opinion"),
                "<h3>En cuántos partidos vio cada cosa</h3>", common, bullets([
                    f"**Sus contratos.** {sells} partidos dijeron que habían firmado contratos de más de 5.000 euros, por {bought} millones en total. {up(COUNTED[int(shy)])} no anunciaron ninguno. El Tribunal miró {sample} contratos de {signed}: en el {bare} % no consta un documento que explique por qué hacía falta contratar ({page('contratos')}).",
                    f"**El dinero para seguridad.** Tienen que devolver {num(back[0])} euros de 2021 y {num(back[1])} de 2022 ({page('seguridad')}).",
                    f"**Lo que pidió cambiar.** El informe anterior hacía {legal} recomendaciones al Gobierno para cambiar las normas. Las leyes siguen igual, así que «estas recomendaciones no han sido cumplidas» ({page('recomendaciones')})."]),
                "<h3>Lo que señala en cada partido</h3>", prose("Son las palabras del Tribunal. Entran, para todos igual, los motivos de la opinión y los incumplimientos que señala de la ley de financiación o del límite de pagos en efectivo. «LOFPP» es la ley de financiación de los partidos. Un reparo no es un delito, y tener más frases no significa haberlo hecho peor: unas hablan de 100 euros y otras, de millones.",
                      f"Además, un miembro del Tribunal votó en contra del informe porque, entre otras razones, da «una información diferente entre formaciones políticas» ([página {quote['voto']['pagina'] + 4} del PDF]({quote['voto']['enlace']})). Contar frases no sirve para comparar partidos."), reasons,
                prose(f"De {join(silent)} el informe no señala nada de esto.") if silent else "", id="ultimo-informe"),
        section("Qué se repite un año tras otro y qué mejora", repeated, bullets([
                    f"**Lo que mejora: publicar y entregar papeles.** En {spans[0]} el {was('web')} % no tenía sus cuentas completas en la web y el {was('informe_control')} % no entregó el informe de control interno, donde revisan cómo manejan su dinero. En {y}, ninguno. Sin normas para contratar, o sin publicarlas, estaban {ratio('normas', '2016')} partidos en 2016 y {ratio('normas', str(y))} en {y}.",
                    f"**Lo que no mejora con claridad: dónde se ingresa el dinero.** La ley obliga a ingresar las cuotas y las donaciones en cuentas bancarias que solo sirvan para eso. Las cuotas mal ingresadas pasan del {was('cuotas')} % de los partidos al {left('cuotas')} %, con subidas y bajadas; el dinero de los grupos locales, del {was('locales')} % al {left('locales')} %.",
                    f"**Lo que empeora: la información.** A la memoria le faltaban datos obligatorios en {ratio('memoria', '2020')} partidos en 2020 y en {ratio('memoria', str(y))} en {y}. Y aunque todos entregan ya el informe de control interno, en {ratio('control', str(y))} no dice qué resultado dio la revisión; en 2017 eran {ratio('control', '2017')}."]),
                prose("Las cifras no dicen por qué cambian: pueden cambiar los partidos y también lo que mira el Tribunal."), id="que-se-repite"),
        section("Las posibles infracciones que apunta, de 2014 a 2022", prose(f"Cada informe acaba con una lista de incumplimientos que «podrían constituir infracciones». Aquí están los {len(inf)}, completos. {up(THE[first[0]])} aparece en {first[1]}; {join([THE[p] for p in nobody])} no aparecen en ninguno. Que haya multa depende de otro expediente."),
                "".join(acc(f"Informe {num(r)}", f"cuentas de {join([str(a) for a in d.d['informes'][str(r)]['anos']])} · {len(mine)} {'incumplimiento' if len(mine) == 1 else 'incumplimientos'}", breach_list(d, mine), r == 1711) for r in sorted({q["informe"] for q in inf}, reverse=True) for mine in [[q for q in inf if q["informe"] == r]]), id="infracciones"),
        section("Cuánto tarda el Tribunal", figure("tardanza", f"La ley le da seis meses; con las cuentas de {y} tardó {num(d.wait[y][1])}", bars([(f"Cuentas de {a}", w, None, BLUE) for a, (_, w) in sorted(d.wait.items())], lambda v: f"{num(v)} meses", ref=("los seis meses que da la ley", 6)),
                       dek="Meses desde el 30 de junio, la fecha límite para entregar las cuentas, hasta que el Tribunal aprobó su informe.", source=d.src("ley", extra=f"informes {d.reports()} del Tribunal de Cuentas"),
                       notes="La ley cuenta los seis meses desde que el Tribunal recibe las cuentas; algunos partidos las entregan después del 30 de junio.",
                       table_html=table(["Cuentas de", "Informe aprobado el", ("Meses", "n")], [[str(a), (fecha(day), day), (num(w, 1), w)] for a, (day, w) in sorted(d.wait.items())])),
                prose(f"El [{law['seis_meses']['donde']}]({law['seis_meses']['enlace']}) dice que el Tribunal, «en el plazo de seis meses desde la recepción de la documentación […], emitirá un informe». El tiempo importa: las infracciones graves [prescriben a los tres años]({law['prescribir']['enlace']}) y las leves, a los dos. No hemos encontrado ningún documento que diga cuántas han prescrito por esta espera."), id="tardanza-del-tribunal"),
        section("Qué multas ha habido", prose(f"El Tribunal publica {fines['ordinaria']['expedientes']} decisiones sobre las cuentas anuales. En {fines['ordinaria']['multas']} puso una multa, en {fines['ordinaria']['sin_sancion']} decidió no sancionar y en {fines['ordinaria']['no_iniciados']}, no abrir expediente. Las multas suman {num(amount['impuesto'], 2)} euros, y {num(amount['anulado'], 2)} están anulados por el Tribunal Supremo."), fine_table(d),
                prose(f"Las campañas municipales tienen sus propias listas: {join([f'{num(fines[k]["multas"])} multas en {num(fines[k]["expedientes"])} expedientes por las elecciones de {a}' for a, k in local])}. Casi todas son a candidaturas locales por pasarse del límite de gasto.",
                      f"En 2024 el Tribunal Constitucional declaró inconstitucionales los importes mínimos de las multas por pasarse de ese límite. En virtud de esa sentencia, dice la lista, el Tribunal Supremo ha anulado {fines['electoral-2019']['anuladas']} de las multas de 2019, una de ellas en parte."), id="multas"),
        section("Quién no presenta las cuentas", figure("sin-cuentas", f"{num(lack[z])} de los {num(every[z])} partidos inscritos no han presentado las cuentas de {z}", cols([(str(a), 100 * lack[a] / every[a]) for a in sorted(filed)], num),
                       dek="Partidos inscritos sin cuentas presentadas, de cada 100. Las de cada año se entregan antes del 30 de junio del siguiente.", source=d.src("plataforma"),
                       notes="La lista no distingue a los partidos que siguen activos de los que ya no lo están. Los últimos años pueden bajar: hay partidos que entregan con años de retraso.",
                       table_html=table(["Cuentas de", ("A tiempo", "n"), ("Tarde", "n"), ("Sin presentar", "n"), ("Partidos", "n")], [[str(a), (num(v["en plazo"]), v["en plazo"]), (num(v["fuera de plazo"]), v["fuera de plazo"]), (num(v["no presentadas"]), v["no presentadas"]), (num(every[a]), every[a])] for a, v in sorted(filed.items())])),
                "<h3>Qué dice la ley</h3>", bullets([
                    f"**Sin cuentas no hay ayuda anual.** «{esc(law['retencion']['cita'][:-1])}» ([{law['retencion']['donde']}]({law['retencion']['enlace']})).",
                    "**Hay multa.** Faltar un año es una infracción grave; dos seguidos o tres alternos, muy grave.",
                    f"**Un juez puede declarar extinguido el partido** por «{esc(law['extincion']['cita'][0].lower() + law['extincion']['cita'][1:])}» ([{law['extincion']['donde']}]({law['extincion']['enlace']})). Antes hay un aviso y seis meses para ponerse al día."]),
                "<h3>Qué pasa en la práctica</h3>", bullets([
                    f"**Casi nunca hay multa.** Entre 2016 y 2020 no presentaron las cuentas más de {num(min(lack[a] for a in range(2016, 2021)) // 10 * 10)} partidos inscritos cada año. El Tribunal abrió {late['expedientes']} expedientes, casi todos por esos años, y {late['sin_multa']} acabaron sin multa. La lista no explica por qué.",
                    f"**Los 15 que más dinero público reciben han presentado todas las suyas**, hasta las de {z}. La plataforma marca como tardías las de 2023 {join([of(THE[tardy[0]])] + [THE[p] for p in tardy[1:]])}. El último día para entregarlas, el 30 de junio de 2024, fue domingo, y la lista no dice cuándo llegó cada una.",
                    f"**Los que reciben dinero suelen cumplir.** De los {d.d['presentadas']['inscritos_con_dinero']} partidos inscritos que aparecen en el registro de ayudas, {len(got)} cobraron algún año sin tener entregadas esas cuentas: {join([f'{n} ({num(v)} euros)' for n, v in got.most_common()])}.",
                    "**El PDeCAT es otro caso.** Tampoco constan sus cuentas de 2023, pero un juzgado lo declaró extinguido en diciembre de ese año. Compromís figura sin presentar con su número de partido porque las entrega como coalición, a tiempo."]), id="sin-presentar"),
        section("Las elecciones generales de julio de 2023", prose(f"El Tribunal dio por justificados {num1(e['total']['ordinarios'] / 1e6)} millones de euros de gasto de campaña y {num1(e['total']['envios'] / 1e6)} de envío de propaganda. Ningún partido pasó del límite de gasto."),
                figure("recortes-2023", f"{cuts[0]['nombre']} acumula {num(cuts[0]['reduccion'])} de los {num(e['total']['reduccion'])} euros de recorte que propuso el Tribunal", bars([(r["nombre"], r["reduccion"], None, BLUE) for r in cuts], eur), dek="Recorte de la ayuda electoral que propone a cada partido.",
                       source=f"[informe {num(1616)} del Tribunal de Cuentas, anexo I]({e['enlace']}). Consulta: {d.day}.", table_html=table(["Partido", ("Gasto justificado (€)", "n"), ("Envíos (€)", "n"), ("Recorte propuesto (€)", "n")], [[r["nombre"], (num(r["ordinarios"]), r["ordinarios"]), (num(r["envios"]), r["envios"]), (num(r["reduccion"], 2), r["reduccion"])] for r in sorted(e["partidos"], key=lambda r: -r["ordinarios"])])), id="elecciones-2023"),
        limits(f"El Tribunal revisa a los partidos que cobran ayudas anuales del Estado, de las comunidades o de las diputaciones vascas, no a los {num(every[z])} inscritos.", f"El último informe habla de {y}: no dice nada de cómo están las cuentas hoy.",
               "Una opinión habla de la calidad de las cuentas, no de la honradez de nadie.", f"Las frases son las que cumplen la regla escrita encima. El informe tiene {num(d.d['informes']['1711']['paginas'])} páginas y trata más asuntos, como la igualdad entre mujeres y hombres.",
               "No copiamos los pasajes que hablan de la conducta de una persona concreta, aunque el informe no dé su nombre. Están en el informe.",
               "La lista de multas no detalla los motivos de cada decisión ni por qué el Tribunal Supremo anuló algunas."),
        section("Descargar los datos", prose(d.file(*files)), id="datos"),
        section("Fuentes", sources([*[(f"Informe {num(int(n))} del Tribunal de Cuentas", r["enlace"], ("cuentas anuales de " if n != "1616" else "elecciones generales de ") + join([str(a) for a in r["anos"]])) for n, r in sorted(d.d["informes"].items(), key=lambda x: x[1]["anos"][-1])],
                 ("Expedientes por las cuentas anuales, Tribunal de Cuentas", LISTS.format("ordinaria"), "lista de junio de 2026"), *[(f"Expedientes de las elecciones locales de {a}, Tribunal de Cuentas", LISTS.format(k), "lista oficial") for a, k in local],
                 (*SRC["plataforma"], "estado de cada partido, año a año"), (*SRC["ley"], "obligaciones y multas"), (*SRC["lopp"], "extinción por no presentar cuentas")]), id="fuentes"),
    ])
    return done(d, Page(BASE + "tribunal-de-cuentas/", "Tribunal de Cuentas y partidos políticos: qué ha encontrado",
                        f"Qué dice el Tribunal de Cuentas de las cuentas de cada partido entre 2014 y {y}, con sus palabras y la página: opiniones, incumplimientos, multas y quién no las presenta.",
                        f"{op['favorable']} de {total} cuentas de partidos pasaron sin reparos el examen del Tribunal de Cuentas", body, eyebrow="Financiación de los partidos", crumb="Tribunal de Cuentas",
                        dek=f"Los {COUNT[len(d.d['informes']) - 1]} informes sobre las cuentas anuales de los partidos, de 2014 a {y}, en una página: qué opina el Tribunal de cada uno, qué le reprocha con sus propias palabras y qué pasó después.",
                        links=[("Opinión por partido", "#opinion"), ("Lo que señala", "#ultimo-informe"), ("Cuánto tarda", "#tardanza-del-tribunal"), ("Multas", "#multas"), ("Quién no presenta cuentas", "#sin-presentar")],
                        card=(f"{op['favorable']} de {total}", "cuentas anuales de partidos pasaron sin reparos el examen del Tribunal de Cuentas"),
                        ld=[dataset_ld(BASE + "tribunal-de-cuentas/", "Opiniones, incumplimientos y multas del Tribunal de Cuentas a los partidos políticos", "Opinión sobre las cuentas de cada partido y año, frases literales con su página, expedientes sancionadores y presentación de cuentas.",
                                       [(f"/datos/partidos/{f}", "text/csv") for f, _ in files], [("Tribunal de Cuentas", "https://www.tcu.es/"), SRC["plataforma"]], f"2014/{d.d['consulta']}", d.d["consulta"], ["Tribunal de Cuentas", "partidos políticos", "sanciones", "cuentas anuales"])]))


# --- one page per party -----------------------------------------------------------------------------------------------

# Breaches that at least five of the six reports count, with a short name for the grid
AGAIN = (("cuotas", "Cuotas en cuentas bancarias que no son para eso"), ("locales", "Dinero de grupos locales en la cuenta del partido"), ("donaciones", "Donaciones en cuentas que no son solo para eso"), ("efectivo", "Pagos en efectivo de más de 2.500 euros"),
         ("memoria", "Falta información obligatoria en la memoria*"), ("informe_control", "Sin el informe de control interno"), ("web", "Cuentas sin publicar en su web, o incompletas"), ("web_informe", "Informe del Tribunal sin publicar en su web"), ("normas", "Sin normas para contratar, o sin publicarlas"))
COUNTED = ("", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce")
COUNT = ("", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve")
ORDINAL = ("", "primer", "segundo", "tercer", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno", "décimo", "undécimo", "duodécimo", "decimotercer", "decimocuarto", "decimoquinto")
GIVES = {"estado": "el Estado", "asambleas": "sus grupos en los parlamentos autonómicos", "locales": "sus grupos en ayuntamientos y diputaciones", "cortes": "sus grupos en el Congreso y el Senado", "electoral": "las ayudas por elecciones", "autonomicos": "los gobiernos autonómicos"}
MEMBER_DEBT = {"pp": "pp", "iu": "iu", "bildu": "ea"}                                  # Eusko Alkartasuna is one of the parties of EH Bildu, which files its accounts
IN_SUMAR = ("sumar", "podemos", "iu", "comuns", "compromis")


def two(a: float, b: float, first: str, second: str) -> str:
    """Two amounts in the same unit: «14,4 millones de euros en 2022 y 14,8 en 2024»."""
    if min(x for x in (a, b) if x) >= 999_500:
        return f"{num1(a / 1e6)} millones de euros {first} y {num1(b / 1e6)} {second}"
    return f"{num(a)} euros {first} y {num(b)} {second}"


def party(d: Data, p: str, total: float, rank: int) -> Page:
    name, the, y, yrs = d.name[p], THE[p], d.last, sorted(d.year)
    full = d.d["completos"][p]
    i, s, o = d.income(p, y), d.sum(y), d.opinion(p, y)
    paid = {a: d.state(p, a) for a in range(2022, 2027)}
    vote = next((x for x in d.grant["listas"] if x["id"] == p and p != "sumar"), None)
    loc = d.local(p)
    st = sum(d.state(p, a, k) for a in paid for k in "os")
    aut, mun = (sum(sum(v.values()) for (_, lv), v in loc.items() if lv == k) for k in ("aut", "loc"))
    known = {a: v for a in yrs if (v := d.debt(p, a)) is not None}
    owe = known.get(y, 0)
    seats = lambda n: f"{num(n)} {'diputado' if n == 1 else 'diputados'}"  # noqa: E731
    big = lambda v: f"{num1(v / 1e6)} {'millón' if num1(v / 1e6) == '1' else 'millones'} €" if v >= 999_500 else eur(v)  # noqa: E731

    amount = f"{num1(math.floor(total / 1e5) / 10)} millones"                         # «al menos»: never rounded up

    tiles = [("Ayuda anual del Estado", big(paid[2025]), (f"por {seats(vote['escanos'])} y {num(vote['votos'])} votos en 2023" if vote else "su parte de la coalición Sumar") if paid[2025] else "no sacó diputados en julio de 2023")]
    if i:
        good = sum(x[0] == "favorable" for x in d.d["opiniones"][p].values())
        tiles += [(f"Dinero público en sus ingresos de {y}", f"{num(100 * i['publico'] / i['total'])} %", f"en el conjunto de los partidos, {num(100 * s['publico'] / s['total'])} %"),
                  (f"Deuda al acabar {y}", big(owe), f"{num(100 * owe / i['total'])} euros por cada 100 que ingresó ese año" if owe >= 0.005 * i["total"] else "con bancos y otros prestamistas"),
                  (f"Opinión del Tribunal, cuentas de {y}", OPINION[o[0]][0], f"{good} {'favorable' if good == 1 else 'favorables'} en {len(d.d['opiniones'][p])} años revisados" if good else f"ninguna favorable en {len(d.d['opiniones'][p])} años revisados")]
    else:
        tiles += [("Dinero público localizado", f"{amount} €", "como mínimo, desde 2022: Estado, comunidades y ayuntamientos"), ("Cuentas revisadas por el Tribunal", "Ninguna", f"su último informe llega a {y}")]

    # 1. the State
    head = (f"{up(the)} cobró del Estado {mill(paid[2022])} en 2022 y nada desde julio de 2023" if not paid[2024] else f"{up(the)} cobra del Estado {mill(paid[2025])} al año desde julio de 2023" if not paid[2022] else
            f"{up(the)} cobró del Estado {two(paid[2022], paid[2024], 'en 2022', 'en 2024')}")
    say = [f"Con los resultados de julio de 2023 le tocan {num(vote['por_escanos'])} euros por {seats(vote['escanos'])} y {num(vote['por_votos'])} por sus votos: {num(vote['por_voto'], 2)} euros al año por cada voto."] if vote and paid[2025] else []
    if p in IN_SUMAR:
        say.append(f"Se presentó dentro de la coalición Sumar, que cobra {mill(next(x for x in d.grant['listas'] if x['id'] == 'sumar')['total'])} al año y los reparte entre sus partidos.")
    blocks = [section("Lo que le paga el Estado", figure("pago-anual", head, cols([(str(a) if a < 2026 else "2026*", v / 1e6) for a, v in paid.items()], lambda v: num(v, 2) if v else "0"),
                      dek="Ayuda anual para funcionamiento, en millones de euros de cada año; la tabla la da también con precios de 2025. El asterisco: 2026 solo hasta septiembre, tres de los cuatro pagos.", source=d.src("pagos"),
                      table_html=table(["Año", ("Funcionamiento (€)", "n"), ("En euros de 2025", "n"), ("Seguridad (€)", "n")], [[str(a) + (" (hasta septiembre)" if a == 2026 else ""), (num(v, 2), v), (num(d.real(v, a)), d.real(v, a)), (num(d.state(p, a, "s"), 2), d.state(p, a, "s"))] for a, v in paid.items()])),
                      prose(*say, "Las elecciones del 29 de noviembre de 2026 cambiarán el reparto. El BOE aún no ha publicado los resultados oficiales."), id="estado")]
    # 2. income
    if i:
        have = [a for a in yrs if d.income(p, a)]
        g = i["giver"]
        lead = max(GIVES, key=lambda k: g.get(k, 0))
        rows = [(str(a), [d.income(p, a)[k] for k, _, _ in PARTS] if a in have else None) for a in yrs if a >= have[0]]
        private = f"Las cuotas de afiliados fueron {mill(i['cuotas'])}, y las donaciones, {mill(i['donaciones'])}." if i["cuotas"] and i["donaciones"] else f"Las cuotas de afiliados fueron {mill(i['cuotas'])}. No declaró donaciones." if i["cuotas"] else f"Las donaciones fueron {mill(i['donaciones'])}. No declaró cuotas de afiliados." if i["donaciones"] else "No declaró cuotas de afiliados ni donaciones."
        blocks.append(section("De qué vive", figure("ingresos-por-ano", f"{up(the)} ingresó {mill(i['total'])} en {y}, y {num(100 * i['publico'] / i['total'])} de cada 100 euros eran públicos", split(rows, [(n, c) for _, n, c in PARTS], me, "sin revisar por el Tribunal"),
                              dek="Ingresos según de dónde salieron, en millones de euros de cada año; la tabla da también el total con precios de 2025.", source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas"), notes="En 2015, 2016 y 2019 hubo elecciones generales y ayudas de campaña." if have[0] <= 2016 else "",
                              table_html=table(["Año", *[(n + " (€)", "n") for _, n, _ in PARTS], ("Total (€)", "n"), ("Total en euros de 2025", "n"), ("Público %", "n")], [[str(a), *[(num(x[k]), x[k]) for k, _, _ in PARTS], (num(x["total"]), x["total"]), (num(d.real(x["total"], a)), d.real(x["total"], a)), (num(100 * x["publico"] / x["total"], 1), x["publico"] / x["total"])] for a in have for x in [d.income(p, a)]])),
                              figure("quien", f"Su mayor fuente pública en {y}: {GIVES[lead]}, con {mill(g[lead])}", bars([(n, g.get(k, 0), None, BLUE) for k, n in GIVERS], me), dek=f"Dinero público que ingresó {the} en {y}, según quién lo dio.", source=d.src(extra=d.report(1711)),
                                     table_html=table(["Quién lo da", ("Euros", "n")], [[n, (num(g.get(k, 0), 2), g.get(k, 0))] for k, n in GIVERS])), prose(private), id="ingresos"))
        # 3. debt
        peak = max(known, key=lambda a: known[a])
        if known[peak] >= 2e5:
            title = f"Debía {mill(owe)} al acabar {y}" if peak == y else f"Debía {mill(known[peak])} al acabar {peak} y nada al acabar {y}" if not owe else f"Debía {two(known[peak], owe, f'al acabar {peak}', f'al acabar {y}')}"
            blocks.append(section("Cuánto debe", figure("deuda-por-ano", title, cols([(str(a), known[a] / 1e6 if a in known else None) for a in yrs if a >= min(known)], lambda v: num(v, 1 if known[peak] >= 1e6 else 2) if v >= 0.05 else "0"),
                                  dek="Deuda al acabar el año, en millones de euros de cada año; la tabla la da también con precios de 2025.", source=d.src(extra=f"informes {d.reports()} del Tribunal de Cuentas"),
                                  notes="En 2014, 2015, 2018 y 2021 es la deuda con bancos que figura en el balance; el resto de años suma otros prestamistas.", table_html=table(["Año", ("Deuda (€)", "n"), ("En euros de 2025", "n")], [[str(a), (num(v), v), (num(d.real(v, a)), d.real(v, a))] for a, v in known.items()])),
                                  *(["<h3>Lo que no se pagó, o no a tiempo</h3>", unpaid(d, MEMBER_DEBT[p])] if p in MEMBER_DEBT else []), id="deuda"))
    # 4. the register
    if loc:
        cell = lambda a, lv: loc.get((a, lv), {})  # noqa: E731
        rows = [[str(a) + ("*" if a == 2026 else ""), *[(num(cell(a, "aut").get(k, 0)), cell(a, "aut").get(k, 0)) for k in FOR], (num(sum(cell(a, "loc").values())), sum(cell(a, "loc").values()))] for a in sorted({a for a, _ in loc})]
        both = join(([f"{mill(aut)} de comunidades autónomas y sus parlamentos"] if aut else []) + ([f"{mill(mun)} de ayuntamientos y diputaciones"] if mun else []))
        shades = [(f"Comunidades: {n.lower()}", c) for n, c in zip(FOR.values(), (BLUE, ORANGE, GREEN, GREY))] + [("Ayuntamientos y diputaciones", PURPLE)]
        bar = [(r[0], [x[1] for x in r[1:]]) for r in rows]
        blocks.append(section("Lo que registran comunidades y ayuntamientos", prose(f"El registro nacional recoge {both} para {the} desde 2022. **Es un mínimo**: la mayoría de administraciones no registra lo que da a los grupos políticos."),
                              figure("ayudas-registradas", f"{mill(max(sum(v) for _, v in bar))} registrados en {max(bar, key=lambda r: sum(r[1]))[0].rstrip('*')}, el año con más", split(bar, shades, me), dek=f"Ayudas registradas a nombre del partido y de sus grupos, en millones de euros. El asterisco: hasta el {fecha(d.reg['hasta'])}.", source=d.src("bdns"),
                                     table_html=table(["Año", *[(f"Comunidades: {n.lower()} (€)", "n") for n in FOR.values()], ("Ayuntamientos y diputaciones (€)", "n")], rows)), id="registro"))
    # 5. the Court
    part, filed = [], d.d["presentadas"]["por_partido"][p]
    if d.d["opiniones"].get(p):
        part += ['<ul class="years">' + "".join(f'<li style="background:{OPINION[x[0]][2]};color:{OPINION[x[0]][3]}"><b>{a}</b>{OPINION[x[0]][0]}</li>' if (x := d.opinion(p, a)) else f'<li style="background:#f3f4f3;color:#6b7078"><b>{a}</b>No revisado</li>' for a in yrs) + "</ul>",
                 prose(f"Qué significa cada opinión y cómo salen los demás: [el Tribunal de Cuentas y los partidos](/{BASE}tribunal-de-cuentas/).")]
        found, inf = sorted((q for q in d.d["hallazgos"] if q["partido"] == p), key=lambda q: q["pagina"]), [q for q in d.d["infracciones"] if p in q["partidos"]]
        if found:
            groups = [("Incumplimientos que señala", [q for q in found if q["tema"] != "opinion"]), ("Motivos de su opinión sobre las cuentas", [q for q in found if q["tema"] == "opinion"])]
            part += [f"<h3>Lo que señala en las cuentas de 2021 y {y}</h3>", prose(f"Son frases del [informe {num(1711)}]({d.d['informes']['1711']['enlace']}). Para todos los partidos se eligen igual: los incumplimientos de la ley de financiación («LOFPP» en el texto) o del límite de pagos en efectivo, y los motivos de la opinión."),
                     *[acc(name_, f"{len(qs)} {'frase' if len(qs) == 1 else 'frases'}", found_list(d, qs), k == 0) for k, (name_, qs) in enumerate(g for g in groups if g[1])]]
        part += ["<h3>Posibles infracciones que apuntaron los informes de 2014 a 2022</h3>", breach_list(d, inf, party=False) if inf else prose(f"Ninguna: {the} no aparece en las listas de incumplimientos que «podrían constituir infracciones».")]
    fines = [f for f in d.fines["multas"] if f["partido"] == p]
    part += ["<h3>Multas por las cuentas anuales</h3>", fine_table(d, p) if fines else prose(f"No hay ninguna multa {to(the)} en la [lista del Tribunal]({LISTS.format('ordinaria')}), de junio de 2026.")]
    cost = next((r for r in d.d["elecciones2023"]["partidos"] if r["partido"] == p), None)
    late, news = [a for a, v in filed.items() if v == "fuera de plazo" and int(a) > y], join([a for a, v in filed.items() if v != "no presentadas" and int(a) > y])
    part += [f"<h3>Lo más reciente: elecciones de 2023 y cuentas de 2023 a {max(filed)}</h3>",
             prose((f"El Tribunal le dio por justificados {mill(cost['ordinarios'])} de gasto en las elecciones generales de julio de 2023 y " + (f"propuso recortar {num(cost['reduccion'])} euros de su ayuda" if cost["reduccion"] else "no propuso recortar su ayuda") + f" ([informe {num(1616)}]({d.d['elecciones2023']['enlace']}))." if cost and p != "sumar" else ""),
                   (f"Ha presentado las cuentas de {news}. La [plataforma del Tribunal]({SRC['plataforma'][1]}) marca como tardías las de {join(late)}." if late else f"Ha presentado a tiempo las cuentas de {news}, según la [plataforma del Tribunal]({SRC['plataforma'][1]}).") + " Aún no hay informe sobre ellas.")]
    blocks.append(section("Qué dice el Tribunal de Cuentas", *part, id="tribunal"))

    miss = [] if i else [f"El Tribunal de Cuentas aún no ha publicado ninguna revisión de las cuentas anuales {of(the)}. No sabemos qué parte de sus ingresos es pública ni cuánto debe."]
    blocks += [limits(*miss, "El total es un mínimo: suma lo que paga el Estado según el BOE y lo que comunidades y ayuntamientos han registrado.", *([f"Las últimas cuentas revisadas son las de {y}. Lo que ha pasado desde entonces con sus ingresos y su deuda no se conoce."] if i else []),
                      "Las ayudas del Estado por las elecciones generales de 2023 no están en el registro, y por eso no aparecen."),
               section("Otros partidos", '<ul class="links">' + "".join(f"<li>{d.linked(q)}</li>" for q in d.pages if q != p) + "</ul>", id="otros"),
               section("Descargar los datos", prose(d.file(("estado-pagos.csv", "Pagos del Estado"), ("registro-subvenciones.csv", "Ayudas registradas"), ("tribunal-ingresos.csv", "Ingresos"), ("tribunal-deuda.csv", "Deuda"), ("tribunal-citas.csv", "Frases del Tribunal"))), id="datos"),
               section("Fuentes", sources([(*SRC["pagos"], "ayuda para funcionamiento y seguridad, por trimestre"), (*SRC["bdns"], "ayudas de comunidades y ayuntamientos"), (*SRC["votos23"], "votos y diputados"),
                                           *([(f"Informe {num(1711)} del Tribunal de Cuentas", d.d["informes"]["1711"]["enlace"], "cuentas de 2021 y 2022")] if i else []), (*SRC["plataforma"], "cuentas presentadas"), (*SRC["ipc"], "para los euros de 2025")]), id="fuentes")]
    tail = ", de qué vive, cuánto debe y qué opina el Tribunal de Cuentas." if i else ", cuánto le toca de la ayuda del Estado y qué registran los ayuntamientos."
    parts = [(st, "del Estado"), (aut, "de las comunidades"), (mun, "de ayuntamientos y diputaciones")]
    shown = [f"{num1(v / 1e6)}, {w}" for v, w in parts if v >= 5e4]
    shown[0] = f"{num1(parts[0][0] / 1e6)} millones vienen {parts[0][1]}"
    whence = "Todos vienen del Estado" if len(shown) == 1 else f"De ellos, {shown[0]}; {shown[1]}, y {shown[2]}" if len(shown) == 3 else f"De ellos, {shown[0]}, y {shown[1]}"
    return done(d, Page(d.page(p).lstrip("/"), f"Financiación {of(the)}: subvenciones, deuda y cuentas" if i else f"Financiación {of(the)}: cuánto dinero público recibe",
                        f"Cuánto dinero público recibe {the}{f' ({full})' if full.lower() not in (name.lower(), the.removeprefix('el ').lower()) and len(full) < 40 else ''} cada año, quién se lo da" + tail, f"{up(the)} ha recibido al menos {amount} de euros públicos desde 2022",
                        stats(tiles) + "".join(blocks), eyebrow="Financiación de los partidos", crumb=name, card=(amount, f"de euros públicos, como mínimo, para {the} desde 2022"),
                        dek=f"{whence}. Es el {ORDINAL[rank] + ' ' if rank > 1 else ''}partido con más dinero público localizado."))


def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    s, op, g = d.sum(d.last), d.opinions, d.grant
    return [
        {"big": f"{num(100 * s['publico'] / s['total'])} %", "text": f"de lo que ingresaron los partidos en {d.last} era dinero público. Las donaciones no llegaron al 1 %.", "href": f"/{BASE}"},
        {"big": f"{op['favorable']} de {sum(op.values())}", "text": f"cuentas anuales de partidos pasaron sin reparos el examen del Tribunal de Cuentas entre 2014 y {d.last}.", "href": f"/{BASE}tribunal-de-cuentas/"},
        {"big": f"{num(g['escano'])} €", "text": f"cobra un partido al año por cada diputado, y {num(g['voto'], 2)} € por cada voto.", "href": f"/{BASE}#estado-2026"},
        {"big": f"{num1(d.owed[d.last] / 1e6)} millones €", "text": f"debían los partidos al acabar {d.last}. En {min(d.owed)} eran {num1(d.owed[min(d.owed)] / 1e6)}.", "href": f"/{BASE}#deudas"},
    ]


def pages(ctx):
    d = Data(ctx)
    out = [hub(d), court(d)]
    out += [party(d, p, total, k) for k, (p, total) in enumerate(d.d["fichas"], 1)]
    return out
