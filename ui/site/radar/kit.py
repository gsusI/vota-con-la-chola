"""Page kit for the integrity section: one light HTML shell, Spanish number formats and server-side charts.

Why not Next here: the static host allows 20,000 files and a Next page costs about ten; these pages are one file each,
with no framework script, so a town page weighs a few KB. Standard library only (it runs inside the site build).

A page module (pages/<name>.py) exposes `pages(ctx) -> iterable[Page]` and builds bodies with the blocks below.
Every figure needs: a title that states the finding with its number, a source link with its retrieval date, and a table
view (`table=`). Text goes through `esc` unless the argument is documented as HTML.
"""
from __future__ import annotations

import html
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

SITE = "https://votaconlachola.org"
BRAND = "Vota Con La Chola"
REPO = "https://github.com/gsusI/vota-con-la-chola"
SERIES = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#4a3aa7")
MUTED = "#b4b2a9"
# The sections of the site bar, shared with the Next.js pages. "live" is the release switch: a full build leaves out the
# module of a section that is not live yet, so unfinished work never ships.
SECTIONS = json.loads((Path(__file__).parent / "nav.json").read_text(encoding="utf-8"))
NAV = [(s["label"], s["href"]) for s in SECTIONS]


# --- text and numbers -------------------------------------------------------------------------------------------------

def esc(v) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def num(v, dec: int = 0) -> str:
    """1234567.8 -> 1.234.568 (Spanish separators, and a minus sign instead of a hyphen)."""
    if v is None:
        return "sin dato"
    s = f"{round(v, dec):,.{dec}f}"
    if float(s.replace(",", "")) == 0:
        s = s.replace("-", "")
    return s.replace(",", "·").replace(".", ",").replace("·", ".").replace("-", "\u2212")


def pct(v, dec: int = 1) -> str:
    return "sin dato" if v is None else f"{num(v, dec)} %"


def num1(v) -> str:
    """One decimal, dropped when it is zero: 124,0 -> 124; 12,34 -> 12,3."""
    return num(v, 1).removesuffix(",0")


def people(n) -> str:
    """24.072.083 -> 24,1 millones de habitantes; 38.123 -> 38.123 habitantes."""
    return f"{num(n / 1e6, 1)} millones de habitantes" if n >= 1e6 else f"{num(n)} habitantes"


def eur(v, dec: int = 0) -> str:
    return "sin dato" if v is None else f"{num(v, dec)} €"


def big_eur(v) -> str:
    """Compact euros: 12.345.678 -> 12,3 millones €."""
    if v is None:
        return "sin dato"
    a = abs(v)
    if a >= 1e9:
        return f"{num(v / 1e6)} millones €" if a < 1e10 else f"{num(v / 1e9, 1)} mil millones €"
    if a >= 1e6:
        return f"{num1(v / 1e6)} millones €" if round(a / 1e5) != 10 else "1 millón €"
    return eur(v)


MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")


def join(items: list[str]) -> str:
    """Spanish enumeration: a, b y c (e before an i- sound)."""
    items = [i for i in items if i]
    if len(items) < 2:
        return "".join(items)
    y = "e" if re.match(r"(?:h?i)(?![ae])", items[-1], re.I) else "y"
    return f"{', '.join(items[:-1])} {y} {items[-1]}"


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def fecha(iso: str) -> str:
    """2026-12-21 -> 21 de diciembre de 2026; 2026-12 -> diciembre de 2026."""
    p = iso.split("-")
    if len(p) == 2:
        return f"{MONTHS[int(p[1]) - 1]} de {p[0]}"
    return f"{int(p[2])} de {MONTHS[int(p[1]) - 1]} de {p[0]}"


def link(href: str, text: str) -> str:
    ext = href.startswith("http") and not href.startswith(SITE)
    return f'<a href="{esc(href)}"{" rel=\"noopener\"" if ext else ""}>{esc(text)}</a>'


def md(text: str) -> str:
    """Inline markup for trusted copy: **bold** and [label](url). Everything else is escaped."""
    t = esc(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*|#[^)\s]*)\)", lambda m: f'<a href="{m[2]}">{m[1]}</a>', t)


# --- page -------------------------------------------------------------------------------------------------------------

@dataclass
class Page:
    path: str                      # "municipios/jaen/jaen/" (no leading slash, trailing slash)
    title: str                     # <title> without the brand; aim for 60 characters
    description: str               # aim for 155 characters
    h1: str
    body: str                      # HTML built with the blocks below
    dek: str = ""                  # inline markup allowed (md)
    eyebrow: str = ""
    crumbs: list[tuple[str, str]] = field(default_factory=list)  # [(name, "/path/")] without Inicio nor the page itself
    crumb: str = ""                # name of this page in the trail (defaults to h1)
    ld: list[dict] = field(default_factory=list)
    image: str = "/og/site.png"
    image_alt: str = ""
    card: tuple[str, str] | None = None   # (big figure, text) of its share image when the h1 does not state it (cards.py)
    kind: str = "website"
    published: str | None = None
    modified: str | None = None
    robots: str | None = None
    links: list[tuple[str, str]] = field(default_factory=list)   # quick links under the dek
    wide: bool = False
    script: bool = True
    brand: bool = True             # False drops " | Vota Con La Chola" from <title> (long names)
    hero: str = ""                 # HTML that replaces the standard title block (home page)
    cls: str = ""                  # extra class on <main>: "perfil" keeps small charts in the text column
    style: str = ""                # CSS of one section only; what two sections share goes to radar.css


def json_ld(blocks: list[dict]) -> str:
    data = {"@context": "https://schema.org", "@graph": blocks}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + "</script>"


ORG = {"@id": f"{SITE}/#organization"}


def article_ld(p: Page) -> dict:
    d = {"@type": "Article", "@id": f"{SITE}/{p.path}#article", "mainEntityOfPage": f"{SITE}/{p.path}", "headline": p.h1[:110],
         "description": p.description, "inLanguage": "es-ES", "isAccessibleForFree": True, "author": ORG, "publisher": ORG,
         "image": SITE + p.image}
    if p.published:
        d["datePublished"] = p.published
    if p.modified or p.published:
        d["dateModified"] = p.modified or p.published
    return d


CC_BY = {"name": "CC-BY-4.0", "path": "https://creativecommons.org/licenses/by/4.0/deed.es", "title": "Creative Commons Reconocimiento 4.0"}
CC_BY_NC = {"name": "CC-BY-NC-4.0", "path": "https://creativecommons.org/licenses/by-nc/4.0/deed.es", "title": "Creative Commons Reconocimiento-NoComercial 4.0"}
# The Court of Auditors allows the use of its information for non-commercial purposes only (docs/legal/data-rights.md).
NON_COMMERCIAL = ("datos/partidos/tribunal-", "datos/partidos/sanciones.csv", "datos/partidos/cuentas-presentadas.csv", "datos/partidos/elecciones-2023-gastos.csv")


def license_of(path: str) -> dict:
    """Licence of an open table: never wider than what its source allows."""
    return CC_BY_NC if path.lstrip("/").startswith(NON_COMMERCIAL) else CC_BY


def dataset_ld(path: str, name: str, description: str, files: list[tuple[str, str]], sources: list[tuple[str, str]],
               temporal: str | None = None, modified: str | None = None, keywords: list[str] | None = None) -> dict:
    """files: [(site path, MIME)], sources: [(name, url)]."""
    d = {"@type": "Dataset", "@id": f"{SITE}/{path}#dataset", "name": name, "description": description, "url": f"{SITE}/{path}",
         "inLanguage": "es-ES", "isAccessibleForFree": True, "creator": ORG, "publisher": ORG,
         "license": (CC_BY_NC if any(license_of(f) is CC_BY_NC for f, _ in files) else CC_BY)["path"].removesuffix("deed.es"), "spatialCoverage": {"@type": "Place", "name": "España"},
         "distribution": [{"@type": "DataDownload", "encodingFormat": m, "contentUrl": SITE + f} for f, m in files],
         "isBasedOn": [{"@type": "CreativeWork", "name": n, "url": u} for n, u in sources]}
    if temporal:
        d["temporalCoverage"] = temporal
    if modified:
        d["dateModified"] = modified
    if keywords:
        d["keywords"] = keywords
    return d


def faq(items: list[tuple[str, str]]) -> tuple[str, dict]:
    """[(question, answer with inline markup)] -> visible block + FAQPage JSON-LD built from the same text."""
    rows = "".join(f"<h3>{esc(q)}</h3><p>{md(a)}</p>" for q, a in items)
    plain = lambda a: re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", a).replace("**", "")  # noqa: E731
    ld = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in items]}
    return f'<section class="faq"><h2>Preguntas frecuentes</h2>{rows}</section>', ld


def glue(html_text: str) -> str:
    """Keeps a number and its unit on the same line (12 %, 5.223 €, 588 millones €)."""
    return re.sub(r"(?<=\d) (?=[%€]|millones|mil |días|años)|(?<=millones) (?=€)", "\u00a0", html_text)


def render(p: Page, css: str, js: str, nav_items=NAV) -> str:
    trail = [("Inicio", "/")] + p.crumbs + [(p.crumb or p.h1, f"/{p.path}")]
    if not p.path:
        trail = [("Inicio", "/")]
    crumbs = "".join(f"<li>{link(u, n)}</li>" for n, u in trail[:-1]) + f'<li aria-current="page">{esc(trail[-1][0])}</li>'
    ld = [{"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(trail)]}] + p.ld
    url = f"{SITE}/{p.path}"
    title = p.title if p.title.endswith(BRAND) or not p.brand else f"{p.title} | {BRAND}"
    here = max((u for _, u in nav_items if f"/{p.path}".startswith(u)), key=len, default="")
    nav = "".join(f'<a href="{u}"{" aria-current=\"true\"" if u == here else ""}>{esc(n)}</a>' for n, u in nav_items)
    quick = f'<p class="quick">{"".join(link(u, n) for n, u in p.links)}</p>' if p.links else ""
    head = [
        '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{esc(title)}</title>", f'<meta name="description" content="{esc(p.description)}">',
        f'<link rel="canonical" href="{url}">',
        f'<meta name="robots" content="{p.robots}">' if p.robots else '<meta name="robots" content="max-image-preview:large,max-snippet:-1">',
        f'<meta property="og:type" content="{p.kind}"><meta property="og:url" content="{url}"><meta property="og:site_name" content="{BRAND}"><meta property="og:locale" content="es_ES">',
        f'<meta property="og:title" content="{esc(p.title)}"><meta property="og:description" content="{esc(p.description)}">',
        f'<meta property="og:image" content="{SITE}{p.image}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="{esc(p.image_alt or p.title)}">',
        f'<meta name="twitter:card" content="summary_large_image">',
        f'<link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="{css}">',
        f"<style>{p.style}</style>" if p.style else "",
        f'<script src="{js}" defer></script>' if p.script else "",
        json_ld(ld),
    ]
    return (
        f'<!doctype html><html lang="es"><head>{"".join(head)}</head><body>'
        f'<a class="skip" href="#contenido">Saltar al contenido</a>'
        f'<header class="top"><a class="brand" href="/">{BRAND}</a><nav aria-label="Secciones">{nav}</nav><a class="vote" href="/citizen/vota/">¿A quién votar?</a></header>'
        + (f'<nav class="crumbs" aria-label="Ruta"><ol>{crumbs}</ol></nav>' if p.path else "") +
        f'<main id="contenido" class="radar{" wide" if p.wide else ""}{" " + p.cls if p.cls else ""}">' + (glue(p.hero) if p.hero else '<header class="hero">'
        + (f'<p class="eyebrow">{esc(p.eyebrow)}</p>' if p.eyebrow else "")
        + glue(f"<h1>{esc(p.h1)}</h1>" + (f'<p class="dek">{md(p.dek)}</p>' if p.dek else "")) + quick
        + "</header>") + f"{glue(p.body)}</main>"
        f'<footer class="foot"><p><strong>{BRAND}</strong> publica datos públicos de España con la fuente oficial a un clic. '
        f'Que un dato se salga de lo normal no es una acusación: conviene pedir una explicación.</p>'
        f'<p>{link("/datos/", "Descargar los datos")} · {link("/metodologia-integridad/", "Cómo se hace")} · {link(REPO, "Código abierto")} · '
        f'{link(REPO + "/issues", "Avisar de un error")}</p></footer></body></html>'
    )


# --- blocks -----------------------------------------------------------------------------------------------------------

def stats(items: list[tuple[str, str, str]]) -> str:
    """[(label, value, note)] -> tinted tiles; the note accepts inline markup. "13.207 millones €" may break after the figure (see glue)."""
    return '<div class="stats">' + "".join(
        f'<div class="stat"><span class="stat-l">{esc(a)}</span><span class="stat-v">{esc(b).replace(" mil", "&#32;mil")}</span><span class="stat-n">{md(c)}</span></div>' for a, b, c in items) + "</div>"


def prose(*paras: str) -> str:
    return "".join(f"<p>{md(p)}</p>" for p in paras if p)


def bullets(items: list[str], ordered: bool = False) -> str:
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(f"<li>{md(i)}</li>" for i in items) + f"</{tag}>"


def section(h2: str, *blocks: str, id: str | None = None) -> str:
    return f'<section id="{id or slug(h2)}"><h2>{esc(h2)}</h2>{"".join(blocks)}</section>'


WHOLE = 25


def table(cols: list, rows: list[list], *, caption: str = "", sort: bool = True, limit_note: str = "", filter_label: str = "", raw: tuple[int, ...] = ()) -> str:
    """cols: names, (name, "n") for right-aligned numbers or (name, "w") for long texts, which keep a readable width on phones.
    A cell may be (shown, sort value). Columns in `raw` hold HTML."""
    heads = [(c, "") if isinstance(c, str) else c for c in cols]
    th = "".join(f'<th scope="col"{f" class={k}" if k else ""}>{esc(n)}</th>' for n, k in heads)
    out = []
    for r in rows:
        tds = []
        for i, c in enumerate(r):
            shown, key = c if isinstance(c, tuple) else (c, None)
            cls = f" class={heads[i][1]}" if heads[i][1] else ""
            ds = f' data-v="{esc(key)}"' if key is not None else ""
            tds.append(f"<td{cls}{ds}>{shown if i in raw else esc(shown)}</td>")
        out.append(f"<tr>{''.join(tds)}</tr>")
    flt = f'<label class="filter">{esc(filter_label)}<input type="search" data-filter autocomplete="off"></label>' if filter_label else ""
    cap = f"<caption>{md(caption)}</caption>" if caption else ""
    note = f'<p class="note">{md(limit_note)}</p>' if limit_note else ""
    whole = len(rows) <= WHOLE and not filter_label  # short tables show every row instead of scrolling inside the page
    return f'<div class="tw">{flt}<div class="ts{" whole" if whole else ""}"><table{" data-sort" if sort else ""}>{cap}<thead><tr>{th}</tr></thead><tbody>{"".join(out)}</tbody></table></div>{note}</div>'


def figure(id: str, title: str, chart: str, *, dek: str = "", source: str = "", table_html: str = "", notes: str = "") -> str:
    """title: the finding with its number. source: inline markup with the official link and retrieval date."""
    t = f'<details class="data"><summary>Ver los datos en tabla</summary>{table_html}</details>' if table_html else ""
    cap = (f"<p>{md(notes)}</p>" if notes else "") + (f"<p>Fuente: {md(source)}</p>" if source else "")
    return (f'<figure id="{esc(id)}" class="fig"><h3>{esc(title)}</h3>' + (f'<p class="fdek">{md(dek)}</p>' if dek else "")
            + f'{chart}{t}<figcaption>{cap}</figcaption></figure>')


def legend(items: list[tuple[str, str]]) -> str:
    return '<ul class="legend">' + "".join(f'<li><i style="background:{c}"></i>{esc(n)}</li>' for n, c in items) + "</ul>"


def bars(rows: list[tuple], fmt=num, *, top: float | None = None, ref: tuple[str, float] | None = None) -> str:
    """Horizontal bars in HTML (text stays readable on phones). rows: (label, value[, href[, color[, note]]]). Negative values grow to the left of zero."""
    vals = [r[1] or 0 for r in rows]
    low = min(0, *vals)
    top = (top or max(vals + ([ref[1]] if ref else []) + [1e-9])) - low
    out = []
    room = max(len(fmt(v)) for v in vals) + 1   # characters kept free for the value, so every bar shares one scale
    for r in rows:
        label, v = r[0], r[1] or 0
        href, color, note = (list(r[2:]) + [None] * 3)[:3]
        name = link(href, label) if href else esc(label)
        c = (f"background:{color};" if color else "") + (f"--o:{(min(v, 0) - low) / top:.4f};" if low else "")
        out.append(f'<li><span class="bl">{name}{f"<small>{esc(note)}</small>" if note else ""}</span>'
                   f'<span class="bt"><i{" class=neg" if v < 0 else ""} style="{c}--w:{max(0.004, abs(v) / top) if v else 0:.4f}" data-tip="{esc(label)}: {esc(fmt(v))}"></i><b>{esc(fmt(v))}</b></span></li>')
    extra = f' style="--v:{room}ch' + (f';--ref-n:{(ref[1] - low) / top:.3f}' if ref else "") + '"'
    rl = f'<p class="refl">Línea: {esc(ref[0])} ({esc(fmt(ref[1]))})</p>' if ref else ""
    return f'<ul class="bars{" hasref" if ref else ""}"{extra}>{"".join(out)}</ul>{rl}'


def columns(points: list[tuple[str, float | None]], fmt=num, *, ref: tuple[str, float] | None = None, hot=None, every: int = 1, at: set[int] | None = None, each: bool = False) -> str:
    """Small column strip in HTML. points: (label, value or None); hot(value) -> True paints the warning color.
    at: positions to single out: painted with the warning color, and the only ones with a value and a name on the axis.
    each: a value on every column, for short ones ("1,1").

    With six columns or fewer every one carries its value if it fits on a phone; with more, the highest and the last, and the
    rest is in the tooltip and the aria label. A last label that would cover taller neighbours goes above them, with a line."""
    vals = [v for _, v in points if v is not None]
    if not vals:
        return ""
    n = len(points)
    top = max(vals + ([ref[1] * 1.15] if ref else []) + [1e-9])
    last = max(i for i, (_, v) in enumerate(points) if v is not None)
    peak = next(i for i, (_, v) in enumerate(points) if v == max(vals))
    height = [100.0 if v is None else (max(1.0, 100 * v / top) if v else 0.0) for _, v in points]
    wide = [0 if v is None else 6.3 * len(fmt(v)) * n / 350 for _, v in points]  # label width in columns, on a phone
    reach = max(height[max(0, last - math.ceil(wide[last] - 0.5)):last + 1]) if last == n - 1 else height[last]
    if each or (n <= 6 and max(wide) <= 1):
        marks, reach = {i for i, (_, v) in enumerate(points) if v is not None}, height[last]
    else:
        marks = {last}
        if last - peak > wide[last] + wide[peak] / 2 or (last != peak and height[peak] - reach > 16):
            marks.add(peak)
    if at is not None:
        marks, reach = set(at), height[last]
    side = ""
    if ref:  # the name of the reference line goes where no bar or value is in its way
        line, k = 100 * ref[1] / top, math.ceil((6.3 * len(ref[0]) + 12) * n / 350)
        taken = {i: reach if i == last else height[i] for i in marks}
        clash = lambda part: any(height[i] > line for i in part) or any(abs(taken[i] - line) < 15 for i in taken if i in part)  # noqa: E731
        if clash(range(k)):
            if not clash(range(n - max(k, math.ceil(wide[last])), n)):
                side = " r"
            elif peak != last and peak < k:
                marks.discard(peak)
    name = (6.3 * max(len(lab) for lab, _ in points) + 6) * n / 350  # width of a period's name in columns, on a phone
    step = every * math.ceil(name / every)
    # names a phone leaves out: counted from the last column when the first one falls in step with it, from the first one if not
    hides = (lambda i: (n - 1 - i) % step) if (n - 1) % every == 0 else (lambda i: i < n - 1 and (i % step or n - 1 - i < name))
    cols = []
    for i, (lab, v) in enumerate(points):
        tip = f"{lab}: {fmt(v)}" if v is not None else f"{lab}: sin dato"
        cls = " nd" if v is None else (" hot" if (hot and hot(v)) or (at and i in at) else "")
        h = height[i]
        up = i == last and h and reach - h > 1
        val = (f'<u style="height:{100 * (reach - h) / h:.0f}%"></u><b style="bottom:{100 * reach / h:.0f}%">' if up else "<b>") + f"{esc(fmt(v))}</b>" if i in marks else ""
        named = i in at if at is not None else i == n - 1 or (i % every == 0 and n - 1 - i >= min(every, 2))
        lab_ = f'<span{" class=x" if at is None and hides(i) else ""}>{esc(lab)}</span>' if named else ""
        cols.append(f'<li class="c{cls}" data-tip="{esc(tip)}"><i style="height:{h:.1f}%">{val}</i>{lab_}</li>')
    r = f'<div class="cref{side}" style="--y:{ref[1] / top:.3f}"><span>{esc(ref[0])}</span></div>' if ref else ""
    label = "; ".join(f"{a}: {fmt(b) if b is not None else 'sin dato'}" for a, b in points)
    return f'<div class="cols" role="img" aria-label="{esc(label)}"><ol>{"".join(cols)}</ol>{r}</div>'


def mirror(points: list[tuple[str, float, float]], up: str, down: str, fmt=num, *, colors: tuple[str, str] = SERIES[:2], every: int = 1) -> str:
    """Two amounts of opposite sense per period, on one scale: `up` grows from the line and `down` hangs from it. points: (label, up, down).
    The highest of each side carries its value; the rest is in the tooltip."""
    tops = max(p[1] for p in points), max(p[2] for p in points)
    whole = sum(tops) or 1
    peak = [next(i for i, p in enumerate(points) if p[k + 1] == tops[k]) for k in (0, 1)]
    out = []
    for i, (lab, a, b) in enumerate(points):
        half = lambda k, v: f'<i style="height:{100 * v / tops[k]:.2f}%;background:{colors[k]}">{f"<b>{esc(fmt(v))}</b>" if i == peak[k] else ""}</i>' if v else ""  # noqa: B023, E731
        tip = f"{lab}: {up.lower()}, {fmt(a)}; {down.lower()}, {fmt(b)}"
        out.append(f'<li data-tip="{esc(tip)}"><span class="u">{half(0, a)}</span><span class="d">{half(1, b)}</span>{f"<em>{esc(lab)}</em>" if i % every == 0 else ""}</li>')
    label = "; ".join(f"{lab}: {up.lower()} {fmt(a)}, {down.lower()} {fmt(b)}" for lab, a, b in points)
    return legend(list(zip((up, down), colors))) + f'<div class="mir" role="img" aria-label="{esc(label)}" style="--z:{100 * tops[0] / whole:.2f}%"><ol>{"".join(out)}</ol></div>'


def nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    span = hi - lo or 1
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw)
    t, out = math.ceil(lo / step) * step, []
    while t <= hi + 1e-9:
        out.append(0 if abs(t) < 1e-12 else round(t, 10))
        t += step
    return out


def lines(series: list[dict], fmt=num, *, ref: tuple[str, float] | None = None, ymax: float | None = None, ymin: float = 0, xticks: list | None = None, label_ends: bool = True) -> str:
    """Line chart as two inline SVGs (wide and phone). series: {name, color, points: [(x number, y or None)], muted?}.

    A None breaks the line: gaps are shown, never bridged. The x axis is numeric (years, or year + month / 12)."""
    xs = sorted({x for s in series for x, _ in s["points"]})
    ys = [y for s in series for _, y in s["points"] if y is not None]
    hi = ymax if ymax is not None else max(ys + ([ref[1]] if ref else [])) * 1.06
    ticks = nice_ticks(ymin, hi, 5)
    hi = max(hi, ticks[-1])

    def one(w: int, h: int, cls: str, max_x: int) -> str:
        left, right, topm, bottom = 8 + 7 * max(len(fmt(t)) for t in ticks), (16 + 7 * max(len(s["name"]) for s in series)) if label_ends and w > 500 else 14, 14, 26
        right = min(right, 190)
        px = lambda x: left + (x - xs[0]) / ((xs[-1] - xs[0]) or 1) * (w - left - right)  # noqa: E731
        py = lambda y: h - bottom - (y - ymin) / (hi - ymin) * (h - topm - bottom)  # noqa: E731
        o = [f'<svg class="{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(", ".join(s["name"] for s in series))}">']
        for t in ticks:
            o.append(f'<line class="gr" x1="{left}" x2="{w - right}" y1="{py(t):.1f}" y2="{py(t):.1f}"/><text class="tk" x="{left - 6}" y="{py(t) + 4:.1f}" text-anchor="end">{esc(fmt(t))}</text>')
        xt = xticks or [int(x) for x in xs if float(x).is_integer()]
        step = max(1, math.ceil(len(xt) / max_x))
        for x in xt[::step]:
            o.append(f'<text class="tk" x="{px(x):.1f}" y="{h - 8}" text-anchor="middle">{x if not isinstance(x, float) or not x.is_integer() else int(x)}</text>')
        if ref:
            o.append(f'<line class="rf" x1="{left}" x2="{w - right}" y1="{py(ref[1]):.1f}" y2="{py(ref[1]):.1f}"/><text class="rl" x="{left + 4}" y="{py(ref[1]) - 6:.1f}">{esc(ref[0])}</text>')
        ends = []
        for s in series:
            col = s.get("color") or MUTED
            seg: list[str] = []
            for x, y in s["points"] + [(None, None)]:
                if y is None:
                    if len(seg) > 1:
                        o.append(f'<polyline class="ln{" mu" if s.get("muted") else ""}" stroke="{col}" points="{" ".join(seg)}"/>')
                    elif seg:
                        a, b = seg[0].split(",")
                        o.append(f'<circle cx="{a}" cy="{b}" r="3" fill="{col}"/>')
                    seg = []
                else:
                    seg.append(f"{px(x):.1f},{py(y):.1f}")
            last = [(x, y) for x, y in s["points"] if y is not None][-1]
            o.append(f'<circle class="end" cx="{px(last[0]):.1f}" cy="{py(last[1]):.1f}" r="4" fill="{col}"/>')
            ends.append([py(last[1]), s["name"], px(last[0])])
        if label_ends and w > 500:
            ends.sort()
            for i in range(1, len(ends)):
                ends[i][0] = max(ends[i][0], ends[i - 1][0] + 15)
            for y, name, x in ends:
                o.append(f'<text class="el" x="{x + 9:.1f}" y="{y + 4:.1f}">{esc(name)}</text>')
        o.append("</svg>")
        return "".join(o)

    data = {"x": xs, "s": [{"n": s["name"], "c": s.get("color") or MUTED, "y": [dict(s["points"]).get(x) for x in xs]} for s in series]}
    data["t"] = [[fmt(v) if v is not None else "sin dato" for v in s["y"]] for s in data["s"]]
    for s in data["s"]:
        del s["y"]
    lg = legend([(s["name"], s.get("color") or MUTED) for s in series]) if len(series) > 1 else ""
    return (f'{lg}<div class="chart" data-line="{esc(json.dumps(data, ensure_ascii=False, separators=(",", ":")))}">'
            f'{one(1100, 420, "w", 16)}{one(380, 290, "p", 6)}</div>')


def _place(points: list[dict], px, py, w: float, right: float, topm: float, blocked: list[tuple]) -> list[tuple]:
    """Greedy label placement: right, left, above or below its point; a label that fits nowhere is left to the tooltip."""
    dots = [(px(p["x"]) - r, py(p["y"]) - r, px(p["x"]) + r, py(p["y"]) + r, p["name"]) for p in points for r in [p.get("size") or 4]]
    boxes, out = list(blocked), []
    for p in sorted((p for p in points if p.get("label")), key=lambda p: -float(p["label"])):
        x, y, r, tw = px(p["x"]), py(p["y"]), p.get("size") or 4, 6.7 * len(p["name"])
        for lx, ly, anchor in ((x + r + 4, y + 4, "start"), (x - r - 4, y + 4, "end"), (x, y - r - 5, "middle"), (x, y + r + 13, "middle")):
            x0 = lx if anchor == "start" else lx - tw if anchor == "end" else lx - tw / 2
            box = (x0 - 1, ly - 11, x0 + tw + 1, ly + 3)
            hit = lambda o: box[0] < o[2] and box[2] > o[0] and box[1] < o[3] and box[3] > o[1]  # noqa: B023, E731
            if box[0] > 2 and box[2] < w - 2 and box[1] > topm - 14 and not any(map(hit, boxes)) and sum(hit(d) for d in dots if d[4] != p["name"]) <= (1 if float(p["label"]) >= 2 else 0):
                boxes.append(box)
                out.append((lx, ly, anchor, p["name"]))
                break
    return out


def _scatter(points, w, h, cls, xlabel, ylabel, xfmt, yfmt, logx, xref, yref) -> str:
    left, right, topm, bottom = (58, 16, 26, 46) if w > 500 else (44, 10, 24 + 14 * (len(ylabel) * 6.4 > w - 20), 44 + 14 * (len(xlabel) * 6.4 > w - 20))
    xmax, ymax_ = max(p["x"] for p in points), max(p["y"] for p in points) * 1.05
    left = max(left, round(10 + 6.6 * max(len(yfmt(t)) for t in nice_ticks(0, ymax_, 5))))
    if logx:
        lo, hi = math.floor(math.log10(min(p["x"] for p in points))), math.ceil(math.log10(xmax))
        px = lambda x: left + (math.log10(x) - lo) / (hi - lo) * (w - left - right)  # noqa: E731
        xt = [10 ** e for e in range(lo, hi + 1)]
    else:
        xmax *= 1.06
        px = lambda x: left + x / xmax * (w - left - right)  # noqa: E731
        xt = nice_ticks(0, xmax, 6 if w > 500 else 4)
    py = lambda y: h - bottom - y / ymax_ * (h - topm - bottom)  # noqa: E731
    k = 1.0 if w > 500 else 0.62
    pts = [{**p, "size": (p.get("size") or 4) * k} for p in points]
    o = [f'<svg class="{cls}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(ylabel)} según {esc(xlabel)}">']
    for t in nice_ticks(0, ymax_, 5):
        o.append(f'<line class="gr" x1="{left}" x2="{w - right}" y1="{py(t):.1f}" y2="{py(t):.1f}"/><text class="tk" x="{left - 6}" y="{py(t) + 4:.1f}" text-anchor="end">{esc(yfmt(t))}</text>')
    for t in xt:
        o.append(f'<text class="tk" x="{px(t):.1f}" y="{h - bottom + 18}" text-anchor="middle">{esc(xfmt(t))}</text>')
    blocked = []
    if yref:
        o.append(f'<line class="rf" x1="{left}" x2="{w - right}" y1="{py(yref[1]):.1f}" y2="{py(yref[1]):.1f}"/><text class="rl" x="{w - right - 2}" y="{py(yref[1]) - 6:.1f}" text-anchor="end">{esc(yref[0])}</text>')
        blocked.append((w - right - 6.6 * len(yref[0]), py(yref[1]) - 18, w - right, py(yref[1]) + 2))
    if xref:
        o.append(f'<line class="rf" y1="{topm}" y2="{h - bottom}" x1="{px(xref[1]):.1f}" x2="{px(xref[1]):.1f}"/><text class="rl" x="{px(xref[1]) + 5:.1f}" y="{topm + 10}">{esc(xref[0])}</text>')
        blocked.append((px(xref[1]), topm - 2, px(xref[1]) + 6.6 * len(xref[0]), topm + 14))
    for p in sorted(pts, key=lambda p: -p["size"]):
        o.append(f'<circle class="pt" cx="{px(p["x"]):.1f}" cy="{py(p["y"]):.1f}" r="{p["size"]:.1f}" fill="{p.get("color") or SERIES[0]}" data-tip="{esc(p["name"])}: {esc(xfmt(p["x"]))} · {esc(yfmt(p["y"]))}"/>')
    for lx, ly, anchor, name in _place(pts, px, py, w, right, topm, blocked):
        o.append(f'<text class="pl" x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}">{esc(name)}</text>')
    def label(text: str, x: float, y: float, anchor: str, up: bool) -> str:
        words, rows = text.split(" "), [""]
        for word in words:
            if len(rows[-1]) + len(word) > (w - 20) / 6.4 and rows[-1]:
                rows.append("")
            rows[-1] = f"{rows[-1]} {word}".strip()
        first = y - 14 * (len(rows) - 1) if up else y
        return "".join(f'<text class="al" x="{x:.0f}" y="{first + 14 * k:.0f}" text-anchor="{anchor}">{esc(r)}</text>' for k, r in enumerate(rows))
    o.append(label(xlabel, w / 2 if w < 500 else (w + left) / 2, h - 6, "middle", True) + label(ylabel, 4, 12, "start", False) + "</svg>")
    return "".join(o)


def scatter(points: list[dict], *, xlabel: str, ylabel: str, xfmt=num, yfmt=num, logx: bool = False, xref: tuple[str, float] | None = None, yref: tuple[str, float] | None = None, classes: list[tuple[str, str]] = ()) -> str:
    """points: {x, y, name, color?, size? (radius), label? (True or a priority; 2 or more may touch a dot)}. Axes start at zero unless logx."""
    lg = legend(list(classes)) if classes else ""
    args = (xlabel, ylabel, xfmt, yfmt, logx, xref, yref)
    return f'{lg}<div class="chart sc">{_scatter(points, 1100, 560, "w", *args)}{_scatter(points, 380, 430, "p", *args)}</div>'


def project(lat: float, lon: float) -> tuple[int, int]:
    """Latitude and longitude to the 1000 x 930 map of Spain; the Canary Islands go in their usual corner."""
    if lat < 30:
        lat, lon = lat + 6.0, lon + 8.2
    return round((lon + 10.2) * 0.766 * 88.5), round((43.95 - lat) * 88.5)


def town_map(groups: list[tuple[str, str, list[tuple[float, float]]]], label: str, *, index: str = "/municipios/indice.json", r: float = 5.4, legend_: bool = True) -> str:
    """One dot per town. groups: (name, color, [(lat, lon)]) drawn in order, so the last one stays on top.

    The dots are two or three SVG paths of zero-length round strokes: 8,132 of them weigh about 30 kB compressed.
    radar.js adds the name of the nearest town and a link to its page, from the index the town finder already uses."""
    o = [f'<svg viewBox="0 0 1000 930" role="img" aria-label="{esc(label)}">']
    for _, color, pts in groups:
        xy = sorted({project(*p) for p in pts})
        o.append(f'<path d="{"".join(f"M{x} {y}h0" for x, y in xy)}" stroke="{color}" stroke-width="{r}" stroke-linecap="round"/>')
    return (legend([(n, c) for n, c, _ in groups]) if legend_ else "") + f'<div class="map" data-index="{index}" data-base="/municipios/">{"".join(o)}</svg></div>'


def dumbbell(rows: list[tuple[str, float, float]], a: str, b: str, fmt=num, *, ca: str = MUTED, cb: str = SERIES[0], top: float | None = None) -> str:
    """rows: (label, value a, value b) on one shared zero-based scale."""
    top = top or max(max(r[1], r[2]) for r in rows) * 1.02
    out = []
    for label, va, vb in rows:
        lo, hi = sorted((va, vb))
        out.append(f'<li><span class="bl">{esc(label)}</span><span class="dt" data-tip="{esc(label)}: {esc(a)} {esc(fmt(va))}, {esc(b)} {esc(fmt(vb))}">'
                   f'<u style="left:{100 * lo / top:.1f}%;width:{100 * (hi - lo) / top:.1f}%"></u><i style="left:{100 * va / top:.1f}%;background:{ca}"></i><i style="left:{100 * vb / top:.1f}%;background:{cb}"></i></span>'
                   f'<b>{esc(fmt(vb))}</b></li>')
    return legend([(a, ca), (b, cb)]) + f'<ul class="dumb">{"".join(out)}</ul>'


def ink_on(color: str) -> str:
    """Text color for a label printed on a fill: white, or dark ink where white would not reach 3:1."""
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = sum(w * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for w, c in ((0.2126, r), (0.7152, g), (0.0722, b)))
    return "#fff" if 1.05 / (lum + 0.05) >= 3 else "#14202b"


def stacked(rows: list[tuple], names: list[str], colors: list[str], fmt=pct, *, total: bool = False) -> str:
    """Segmented bars, one per row: (label, parts[, note]). Every row fills the width as 100 %; with total=True the bars keep their
    real length on one shared scale, fmt receives the amounts and the sum goes at the end. Parts too narrow for their label keep it
    in the tooltip and the table."""
    out = []
    most = max(sum(r[1]) for r in rows)
    room = max(len(fmt(sum(r[1]))) for r in rows) + 1
    for label, parts, *note in rows:
        base = most if total else sum(parts) or 1
        val = lambda v: fmt(v if total else 100 * v / base)  # noqa: B023, E731
        segs = "".join(f'<i{" class=s" if 0.12 < v / base < (0.45 if total else 0.2) else ""} style="{"--w" if total else "width"}:{f"{v / base:.4f}" if total else f"{100 * v / base:.2f}%"};background:{c};color:{ink_on(c)}" '
                       f'data-tip="{esc(label)} · {esc(n)}: {esc(val(v))}">{esc(val(v)) if v / base > 0.12 else ""}</i>' for v, n, c in zip(parts, names, colors) if v)
        out.append(f'<li><span class="bl">{esc(label)}{f"<small>{esc(note[0])}</small>" if note else ""}</span><span class="st">{segs}{f"<b>{esc(val(sum(parts)))}</b>" if total else ""}</span></li>')
    return legend(list(zip(names, colors))) + f'<ul class="stk{" abs" if total else ""}"{f" style=--v:{room}ch" if total else ""}>{"".join(out)}</ul>'


def _histogram(panels, step, xfmt, yfmt, w: int, h: int, cls: str) -> str:
    left, right, head, foot = 44, 24, 34, 30
    lo, hi = panels[0][1][0][0] - step, panels[0][1][-1][0]
    top = max(v for _, pts, _ in panels for _, v in pts) * 1.04
    ticks = nice_ticks(0, top, 4)
    px = lambda x: left + (x - lo) / (hi - lo) * (w - left - right)  # noqa: E731
    o = [f'<svg class="{cls}" viewBox="0 0 {w} {h * len(panels)}" role="img" aria-label="{esc("; ".join(p[0] for p in panels))}">']
    for k, (name, pts, limit) in enumerate(panels):
        y0 = h * k
        py = lambda v: y0 + h - foot - v / top * (h - head - foot)  # noqa: B023, E731
        o.append(f'<text class="hd" x="0" y="{y0 + 15}">{esc(name)}</text>')
        for t in ticks:
            o.append(f'<line class="gr" x1="{left}" x2="{w - right}" y1="{py(t):.1f}" y2="{py(t):.1f}"/><text class="tk" x="{left - 6}" y="{py(t) + 4:.1f}" text-anchor="end">{esc(yfmt(t))}</text>')
        for upper, v in pts:
            near = 0.9 * limit < upper <= limit
            x, bw = px(upper - step), px(upper) - px(upper - step)
            o.append(f'<rect x="{x + 0.75:.1f}" y="{py(v):.1f}" width="{bw - 1.5:.1f}" height="{max(0.0, py(0) - py(v)):.1f}" rx="{min(2.0, bw / 4):.1f}" fill="{"#d84a32" if near else "#7fa3cc"}" data-tip="De {esc(xfmt(upper - step))} a {esc(xfmt(upper))}: {esc(num(v, 1))} %"/>')
        o.append(f'<line class="rf" x1="{px(limit):.1f}" x2="{px(limit):.1f}" y1="{y0 + head - 8}" y2="{py(0):.1f}"/>')
        for x in nice_ticks(lo, hi, 7 if w > 500 else 3):
            o.append(f'<text class="tk" x="{px(x):.1f}" y="{py(0) + 17:.1f}" text-anchor="middle">{esc(xfmt(x))}</text>')
    return "".join(o) + "</svg>"


def histogram(panels: list[tuple[str, list[tuple[float, float]], float]], step: float, xfmt=eur, yfmt=pct) -> str:
    """Stacked histograms on shared axes. panels: (title, [(upper bound of the band, value)], limit).

    The bands in the last tenth under each limit take the warning color; the limit is the dashed line."""
    return (legend([("Contratos", "#7fa3cc"), ("Último 10 % antes del límite", "#d84a32")])
            + f'<div class="chart">{_histogram(panels, step, xfmt, yfmt, 1100, 210, "w")}{_histogram(panels, step, xfmt, yfmt, 380, 170, "p")}</div>')


def heat(rows: list[str], cols: list[str], cells: dict[tuple[str, str], tuple[float, str] | None], *, corner: str, fmt=lambda v: pct(v, 0)) -> str:
    """Matrix on one 0-100 scale, one hue from pale to mid blue so the figures stay readable. cells: (row, col) -> (value, note).

    A missing cell says why in the figure notes; the note of each cell goes in the tooltip."""
    def shade(v: float) -> str:
        a, b = (240, 244, 249), (111, 168, 232)
        return "#" + "".join(f"{round(x + (y - x) * min(1.0, v / 100)):02x}" for x, y in zip(a, b))
    head = "".join(f'<th scope="col">{esc(c)}</th>' for c in cols)
    body = []
    for r in rows:
        tds = []
        for c in cols:
            cell = cells.get((r, c))
            tds.append(f'<td style="background:{shade(cell[0])}" data-tip="{esc(cell[1])}">{esc(fmt(cell[0]))}</td>' if cell else '<td class="nd">–</td>')
        body.append(f'<tr><th scope="row">{esc(r)}</th>{"".join(tds)}</tr>')
    return f'<div class="ts"><table class="heat"><thead><tr><td class="co">{esc(corner)}</td>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def code(text: str) -> str:
    return f'<pre tabindex="0"><code>{esc(text.strip())}</code></pre>'


def related(items: list[tuple[str, str, str, str]]) -> str:
    """Closing block: one finding of other sections. items: [(href, section, figure, what it counts)]."""
    return '<section id="relacionado"><h2>Relacionado</h2><ul class="cards">' + "".join(f"<li>{link(h, t)}<p><strong>{esc(big)}</strong> {esc(text)}</p></li>" for h, t, big, text in items) + "</ul></section>"


def callout(text: str) -> str:
    return f'<p class="callout">{md(text)}</p>'


def sources(items: list[tuple[str, str, str]]) -> str:
    """[(name, url, what it gives and retrieval date)]."""
    return '<ul class="sources">' + "".join(f"<li>{link(u, n)}: {md(d)}</li>" for n, u, d in items) + "</ul>"
