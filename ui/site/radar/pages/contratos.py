"""/contratos-publicos/: who wins public contracts, with how much competition, and what falls out of the ordinary.

Every figure comes from data/contratos/*.json, written by etl/integridad_es/contracts_publish.py from the official archives."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter

import kit
from kit import MUTED, SERIES, Page, bars, big_eur, cap, columns, dataset_ld, dumbbell, esc, eur, fecha, figure, histogram, join, link, num, pct, prose, scatter, section, sources, stacked, stats, table

BASE = "contratos-publicos/"
LEVELS = ("Estado", "Autonómica", "Local", "Universidades")
LEVEL_NAME = {"Estado": "Estado", "Autonómica": "Comunidades autónomas", "Local": "Ayuntamientos y diputaciones", "Universidades": "Universidades"}
LEVEL_COLOR = dict(zip(LEVELS, SERIES))
PROC = {"1": "abierto", "2": "restringido", "3": "negociado sin publicidad", "4": "negociado con publicidad", "5": "diálogo competitivo", "6": "menor", "7": "basado en acuerdo marco",
        "8": "concurso de proyectos", "9": "abierto simplificado", "10": "asociación para la innovación", "11": "asociación para la innovación", "12": "sistema dinámico", "13": "licitación con negociación", "100": "normas internas", "999": "otros"}
KIND = {"1": "Suministros", "2": "Servicios", "3": "Obras"}
SRC = {
    "placsp": "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx",
    "agregadas": "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/LicitacionesAgregacion.aspx",
    "menores": "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/contratosmenores.aspx",
    "lcsp": "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902",
    "ue": "https://single-market-scoreboard.ec.europa.eu/business-framework-conditions/public-procurement_en",
    "oirescon": "https://www.hacienda.gob.es/rsc/oirescon/informe-anual-supervision-2026/ias2026-modulo1.pdf",
}
# Tragsa, expediente TSA0082382: its amendment notice of 29 June 2026 was read in the official portal.
TRAGSA = "A28476208"
EXAMPLE = "https://contrataciondelestado.es/wps/poc?uri=deeplink:detalle_licitacion&idEvl=DI3%2FilDUVZjIGlsa0Wad%2Bw%3D%3D"
PUBLISHED = "2026-12-23"
HOT = "#d84a32"
MIN_LOTS, MIN_MINORS, MIN_LATE = 30, 50, 30
IN_DEPTH = {"28061": "/municipios/madrid/galapagar/contratos/"}   # town halls whose contracts are listed one by one on a page of their own


class Data:
    def __init__(self, ctx):
        j = lambda n: ctx.data(f"contratos/{n}.json")  # noqa: E731
        self.nat, self.buyers, self.suppliers = j("nacional"), j("organismos"), j("empresas")
        names = j("nombres")
        self.sn, self.bn = names["s"], names["b"]
        self.pairs, self.days, self.over, self.direct = j("repetidos"), j("mismo-dia"), j("sobrecostes"), j("sin-publicidad")
        self.towns = j("ayuntamientos")
        cov = self.nat["coverage"]
        self.last, self.read = cov["last"], cov["read"]
        self.span = f"entre enero de 2024 y {fecha(self.last[:7])}"
        self.minor_span = f"entre enero de 2023 y {fecha(self.last[:7])}"
        self.routes = {}
        self.group = {n: x["group"] for n, x in ctx.data("empresas-consta.json").items() if "group" in x}      # companies of a group with its own page
        with ctx.public("datos/municipios/municipios.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                self.routes[r["ine"]] = (r["municipio"], f"/municipios/{r['ruta']}/")
        rate = self.nat["pairs"]["n"] / self.nat["pairs"]["base"]
        for b in self.buyers:
            b["regional"] = ":" in b["nif"]
            b["flags"] = flags(b, rate)
            b["n_flags"] = sum(f[0] == "no" for f in b["flags"])
            b["checked"] = sum(f[0] != "nd" for f in b["flags"])
        for group in (self.buyers, self.suppliers):
            used: set[str] = set()
            for x in group:
                name = x["name"]
                bare = re.sub(r" \([^()]*\)$", "", name)   # 'Parque y Centro de ... Helicópteros (Ejército de Tierra)'
                options = ([name] if len(name) <= 62 else []) + ([bare] if len(bare) <= 62 else []) + [shorten(name), shorten(bare)]
                x["short"] = next((o for o in options if o not in used), f"{shorten(name)} ({x['nif'].split(':')[-1]})")
                used.add(x["short"])

    def b(self, nif, fallback: str = "") -> str:
        """HTML of a buyer: a link when it has a page."""
        name, key = self.bn.get(nif, (fallback, None))
        return link(f"/{BASE}organismo/{key}/", name) if key else esc(name)

    def s(self, nif, fallback: str = "") -> str:
        name, key = self.sn.get(nif, (fallback, None))
        return link(f"/{BASE}empresa/{key}/", name) if key else esc(name or "Persona física o sin identificar")


def over_expected(n: float, exp: float, base: float, ratio: float) -> bool:
    """Clearly above what is normal: at least `ratio` times the expected number, and three standard deviations from it."""
    if exp <= 0 or base <= 0:
        return False
    sd = (exp * max(0.02, 1 - exp / base)) ** 0.5
    return n >= ratio * exp and n - exp >= 3 * sd


def flags(b: dict, pair_rate: float) -> list[tuple[str, str, str]]:
    """The five checks of a buyer: (state, name, explanation). States: no = stands out, si = normal, nd = no data.

    pair_rate: repeated cases per minor contract of 5,000 EUR or more in the whole country."""
    out = []
    if b["single_base"] >= MIN_LOTS:
        got, exp = 100 * b["single_n"] / b["single_base"], 100 * b["single_exp"] / b["single_base"]
        hit = over_expected(b["single_n"], b["single_exp"], b["single_base"], 1.2)
        out.append(("no" if hit else "si", "Un solo candidato", f"El {pct(got, 0)} de sus {num(b['single_base'])} lotes sacados a competición tuvo un único candidato. Comprando lo mismo, lo normal en España es el {pct(exp, 0)}."))
    else:
        out.append(("nd", "Un solo candidato", "Ha adjudicado menos de 30 lotes en competición: muy pocos para comparar."))
    if b["direct_base"] >= MIN_LOTS:
        got, exp = 100 * b["direct_n"] / b["direct_base"], 100 * b["direct_exp"] / b["direct_base"]
        hit = over_expected(b["direct_n"], b["direct_exp"], b["direct_base"], 2)
        text = f"Adjudicó {num(b['direct_n'])} de {num(b['direct_base'])} sin anuncio previo ({pct(got, 0)}), por {big_eur(b['direct_eur'])}. Lo normal en compras iguales es el {pct(exp, 0)}." if b["direct_n"] else f"Ninguno de sus {num(b['direct_base'])} lotes se adjudicó sin anuncio previo."
        out.append(("no" if hit else "si", "Negociado sin publicidad", text))
    else:
        out.append(("nd", "Negociado sin publicidad", "Muy pocas adjudicaciones para comparar."))
    if b["regional"] or b["near_base"] < MIN_MINORS:
        why = "Publica en la plataforma de su comunidad, que no envía los contratos menores al archivo estatal." if b["regional"] else "Tiene menos de 50 contratos menores de 5.000 € o más en el archivo."
        out += [("nd", "Contratos menores al límite", why)]
    else:
        got, exp = 100 * b["near_n"] / b["near_base"], 100 * b["near_exp"] / b["near_base"]
        hit = over_expected(b["near_n"], b["near_exp"], b["near_base"], 1.5)
        out.append(("no" if hit else "si", "Contratos menores al límite", f"{num(b['near_n'])} de sus {num(b['near_base'])} contratos menores de 5.000 € o más se quedan a menos de un 10 % del máximo legal: el {pct(got, 0)}. Comprando lo mismo, lo normal es el {pct(exp, 0)}."))
        n, exp = b["pairs_n"], b["pairs_base"] * pair_rate
        text = "Ninguna empresa recibió en un año tres o más contratos justo por debajo del límite." if not n else f"{num(n)} {'vez' if n == 1 else 'veces'} desde 2018 una misma empresa recibió en un año tres o más contratos justo por debajo del límite. Por su número de contratos, lo normal serían {num(exp, 1) if exp < 10 else num(exp)}."
        out.append(("no" if n >= 3 and over_expected(n, exp, b["pairs_base"], 2) else "si", "Contratos repetidos a la misma empresa", text))
    if b["late_base"] >= MIN_LATE:
        share = 100 * (b["late_share"] or 0)
        out.append(("no" if share >= 25 else "si", "Publicar a tiempo los contratos menores", f"Publicó tarde el {pct(share, 0)} de los de 5.000 € o más. La ley pide hacerlo cada trimestre."))
    return out


def src(d: Data, *keys: str) -> str:
    names = {"placsp": "Plataforma de Contratación del Sector Público, licitaciones", "agregadas": "licitaciones de las plataformas autonómicas", "menores": "contratos menores"}
    return "; ".join(f"[{names[k]}]({SRC[k]})" for k in keys) + f". Archivos descargados el {fecha(d.read)}."


def crumbs() -> list[tuple[str, str]]:
    return [("Contratos públicos", f"/{BASE}")]


def done(p: Page) -> Page:
    p.ld = [kit.article_ld(p), *p.ld]
    return p


def finder(label: str = "Busca un organismo o una empresa", example: str = "Por ejemplo: Aena, Servicio Andaluz de Salud, Indra") -> str:
    return (f'<form class="finder" data-index="/{BASE}indice.json" data-base="/{BASE}" role="search"><label for="quien">{esc(label)}</label>'
            f'<input id="quien" type="search" autocomplete="off" placeholder="{esc(example)}"><ul></ul></form>')


def cards(items: list[tuple[str, str, str]]) -> str:
    return '<ul class="cards">' + "".join(f"<li>{link(u, t)}<p>{esc(x)}</p></li>" for u, t, x in items) + "</ul>"


def cut(text: str, size: int) -> str:
    """A long title, cut at a word."""
    return text.rstrip(" .") if len(text) <= size else text[:size].rsplit(" ", 1)[0].rstrip(" ,.;:(") + "…"


HE = set("ayuntamiento ajuntament concello ministerio servicio servizo servei instituto institut consorcio consorci gobierno cabildo consell consejo consello hospital canal patronato patronat centro centre "
         "museo parque parc organismo organisme principado departamento ente ens grupo banco tribunal fondo puerto teatro teatre estado mando parlamento parlament senado congreso boletín defensor síndic".split())
SHE = set("diputación diputació deputación junta xunta generalitat comunidad ciudad universidad universitat universidade agencia agència axencia empresa sociedad societat sociedade fundación fundació mancomunidad "
          "mancomunitat mancomunidade autoridad dirección subdirección secretaría subsecretaría jefatura gerencia tesorería delegación consejería conselleria corporación corporació entidad entitat confederación cámara "
          "mutua comarca base oficina institución federación asociación associació presidencia demarcación comandancia intendencia compañía biblioteca academia asamblea sindicatura cuadrilla comisión guardia intervención inspección unidad".split())


def el(name: str) -> str:
    """A body's name with the article it takes inside a sentence: 'el Ayuntamiento de Madrid', 'la Junta de Andalucía', 'ADIF'."""
    first = name.split(" ")[0].lower()
    return ("el " if first in HE else "la " if first in SHE else "") + name


def offers(o, p=None) -> str:
    return "sin dato" if not o else "1 oferta" if o == 1 else f"{num(o)} ofertas"


# --- national figures ---------------------------------------------------------------------------------------------------

def by_party(d: Data) -> tuple[list[dict], str]:
    """Families with enough contracts to compare, and the figure."""
    rows = [r for r in d.nat["party"] if r["fam"] not in (None, "Otros e independientes") and (r["single_exp"] or 0) >= 60 and (r["near_exp"] or 0) >= 60]
    base = 100 * d.nat["town_single"]
    name = lambda r: f"{r['fam']} ({num(r['towns'])})"  # noqa: E731
    data = [(name(r), 100 * r["single_n"] / r["lots"], base * r["single_n"] / r["single_exp"]) for r in rows]
    pp, ps = (next(x for x in data if x[0].startswith(k)) for k in ("PP ", "PSOE "))
    t = table(["Partido de la alcaldía", ("Ayuntamientos", "n"), ("Lotes en competición", "n"), ("Un solo candidato", "n"), ("A igualdad de compras y comunidad", "n"), ("Contratos menores de 5.000 € o más", "n"), ("Al límite", "n"), ("Al límite, esperado", "n")],
              [[r["fam"], num(r["towns"]), num(r["lots"]), pct(100 * r["single_n"] / r["lots"]), pct(base * r["single_n"] / r["single_exp"]), num(r["minors"]), pct(100 * r["near_n"] / r["minors"]), pct(100 * r["near_exp"] / r["minors"])]
               for r in d.nat["party"] if r["fam"] and r["lots"] and r["minors"]])
    fig = figure("por-partido", f"El partido casi no cambia nada: {pct(pp[2], 0)} de lotes con un solo candidato con alcaldes del PP y {pct(ps[2], 0)} con alcaldes del PSOE",
                 dumbbell(data, "Dato bruto", "A igualdad de compras y comunidad", lambda v: pct(v, 1), top=45),
                 dek=f"Ayuntamientos, {d.span}. El segundo punto compara a cada uno con los de su comunidad que compran lo mismo.",
                 source=src(d, "placsp", "agregadas"), table_html=t, notes="Entre paréntesis, ayuntamientos con contratos. El partido es el de la alcaldía actual. Solo se dibujan las familias con contratos suficientes; las demás, en la tabla.")
    return rows, fig


def map_of_flags(d: Data) -> str:
    """The consolidated figure: competition and minor contracts at once, both against what is normal for the same purchases."""
    pool = [b for b in d.buyers if b["single_base"] >= 60 and b["near_base"] >= 60 and not b["regional"]]
    pts = []
    for b in pool:
        x, y = b["single_n"] / b["single_exp"], b["near_n"] / b["near_exp"] if b["near_exp"] else 0
        pts.append({"x": min(x, 3), "y": min(y, 3), "name": b["name"], "size": 3.5 + min(14, ((b["eur"] or 0) / 1e8) ** 0.5 * 4), "color": LEVEL_COLOR[b["level"]], "b": b, "rx": x, "ry": y})
    both = [p for p in pts if any(f[0] == "no" and f[1] == "Un solo candidato" for f in p["b"]["flags"]) and any(f[0] == "no" and f[1] == "Contratos menores al límite" for f in p["b"]["flags"])]
    big = {p["name"] for p in sorted(pts, key=lambda p: -(p["b"]["eur"] or 0))[:14]}
    far = {p["name"] for p in sorted(pts, key=lambda p: -(p["rx"] ** 1.6 + p["ry"]))[:14]}
    for p in pts:
        p["label"] = 3 if p["name"] in big and len(p["name"]) < 34 else 2 if p["name"] in far and len(p["name"]) < 40 else None
    calm = sum(p["rx"] < 1 and p["ry"] < 1 for p in pts)
    lv = Counter(p["b"]["level"] for p in both)
    chart = scatter([{k: v for k, v in p.items() if k not in ("b", "rx", "ry")} for p in pts], xlabel="Lotes con un solo candidato, respecto a lo normal en compras iguales (1 = lo normal)",
                    ylabel="Contratos menores al límite, respecto a lo normal en compras iguales (1 = lo normal)", xfmt=lambda v: num(v, 1), yfmt=lambda v: num(v, 1), xref=("Lo normal", 1), yref=("Lo normal", 1),
                    classes=[(LEVEL_NAME[k], LEVEL_COLOR[k]) for k in LEVELS])
    rows = [[d.b(p["b"]["nif"], p["name"]), LEVEL_NAME[p["b"]["level"]], (big_eur(p["b"]["eur"]), round(p["b"]["eur"] or 0)), pct(100 * p["b"]["single_n"] / p["b"]["single_base"], 0), num(p["rx"], 2), pct(100 * p["b"]["near_n"] / p["b"]["near_base"], 0), num(p["ry"], 2)]
            for p in sorted(pts, key=lambda p: -(p["b"]["eur"] or 0))]
    t = table(["Organismo", "Administración", ("Adjudicado", "n"), ("Un solo candidato", "n"), ("Veces lo normal", "n"), ("Menores al límite", "n"), ("Veces lo normal", "n")], rows, raw=(0,), filter_label="Filtrar por nombre")
    return figure("mapa-de-organismos", f"{num(len(both))} de {num(len(pts))} grandes compradores se salen de lo normal en las dos cosas a la vez; {num(calm)} están por debajo en ambas", chart,
                  dek="Cada círculo es un organismo y su tamaño, el dinero que adjudica. A la derecha, más contratos con un solo candidato que quienes compran lo mismo; arriba, más contratos menores pegados al límite legal. Con los dos ejes y el tipo de compra descontado no se puede elegir solo el dato que conviene.",
                  source=src(d, "placsp", "menores"), table_html=t,
                  notes=f"Organismos con al menos 60 lotes en competición y 60 contratos menores de 5.000 € o más. En las dos cosas a la vez: {join([f'{n} del Estado' if k == 'Estado' else f'{n} de {LEVEL_NAME[k].lower()}' for k, n in lv.most_common()])}. Los que publican en plataformas autonómicas no aparecen: no envían sus contratos menores. Los valores de más de 3 se dibujan en 3; el dato exacto está en la tabla.")


def flags_by_level(d: Data) -> str:
    rows, t = [], []
    for lv in LEVELS:
        g = [b for b in d.buyers if b["level"] == lv and b["checked"] >= 4]
        if len(g) < 15:
            continue
        c = [sum(b["n_flags"] == k for b in g) for k in (0, 1, 2)] + [sum(b["n_flags"] >= 3 for b in g)]
        rows.append((f"{LEVEL_NAME[lv]} ({num(len(g))})", c))
        t.append([LEVEL_NAME[lv], num(len(g)), *map(num, c)])
    worst = max(rows, key=lambda r: sum(r[1][1:]) / sum(r[1]))
    share = {r[0]: 100 * sum(r[1][1:]) / sum(r[1]) for r in rows}
    return figure("por-tipo-de-administracion", f"Ninguna administración se libra: algo se sale de lo normal en el {pct(share[worst[0]], 0)} de los organismos {'del Estado' if worst[0].startswith('Estado') else 'de ' + worst[0].rsplit(' (', 1)[0].lower()}",
                  stacked(rows, ["Nada fuera de lo normal", "Una cosa", "Dos", "Tres o más"], ["#6d8fb3", "#e3a08f", "#d8694f", "#a32f1a"], lambda v: pct(v, 0)),
                  dek="Organismos según cuántas de las cinco comprobaciones se salen de lo normal. Entre paréntesis, los que tienen datos de al menos cuatro.",
                  source=src(d, "placsp", "menores"), table_html=table(["Administración", ("Organismos", "n"), ("Ninguno", "n"), ("Uno", "n"), ("Dos", "n"), ("Tres o más", "n")], t))


def discount_figure(d: Data, id: str = "rebaja") -> str:
    rows = d.nat["discount_all"]
    lab = lambda o: "1 candidato" if o == 1 else "6 o más" if o == 6 else f"{o} candidatos"  # noqa: E731
    one, six = rows[0], rows[-1]
    return figure(id, f"Con un solo candidato el precio baja un {pct(100 * one['med'], 1)}; con seis o más, un {pct(100 * six['med'], 0)}",
                  bars([(lab(r["offers"]), 100 * r["med"], None, HOT if r["offers"] == 1 else None, f"{num(r['n'])} lotes") for r in rows], lambda v: pct(v, 1)),
                  dek="Rebaja mediana del precio final frente al máximo que anunció la Administración, según cuántas empresas se presentaron.",
                  source=src(d, "placsp", "agregadas"), notes=f"Procedimientos abiertos {d.span}. Que ocurran juntas no prueba que una cause la otra: los contratos con pocos candidatos suelen ser distintos. Con uno solo, el {pct(100 * one['none'], 0)} se adjudicó por el 99 % del máximo o más.",
                  table_html=table(["Candidatos", ("Lotes", "n"), ("Rebaja mediana", "n"), ("Adjudicados al 99 % del máximo o más", "n")], [[lab(r["offers"]), num(r["n"]), pct(100 * r["med"], 1), pct(100 * r["none"], 0)] for r in rows]))


def pile(d: Data, works: bool) -> str:
    """The pile moves with the law: same histogram before and after the limit changed, on the same axes."""
    key, step, lo, hi = ("obras", 1000, 20000, 55000) if works else ("servicios", 500, 5000, 20000)
    lim = (50000, 40000) if works else (18000, 15000)
    panels, rows = [], []
    for name, k, limit in (("Antes del 9 de marzo de 2018", "antes", lim[0]), ("Desde el 9 de marzo de 2018", "despues", lim[1])):
        pts = {b: n for b, n in d.nat["pile"][f"{key}_{k}"] if lo < b <= hi}
        tot = sum(pts.values())
        panels.append((f"{name}. Límite: {eur(limit)}", [(b, 100 * pts.get(b, 0) / tot) for b in range(lo + step, hi + 1, step)], limit))
        rows.append((pts, tot, limit))
    after = rows[1]
    last, nxt = after[0].get(after[2], 0), after[0].get(after[2] + step, 0)
    what = "obras" if works else "servicios y compras"
    title = (f"En obras, {num(last)} contratos se quedan a 1.000 € o menos del límite; justo por encima hay {num(nxt)}" if works else
             f"{num(last)} contratos de servicios y compras se quedan a 500 € o menos del límite; justo por encima hay {num(nxt)}")
    t = table([("Importe hasta", "n"), ("Contratos antes", "n"), ("% del periodo", "n"), ("Contratos después", "n"), ("% del periodo", "n")],
              [[eur(b), num(rows[0][0].get(b, 0)), pct(100 * rows[0][0].get(b, 0) / rows[0][1], 2), num(rows[1][0].get(b, 0)), pct(100 * rows[1][0].get(b, 0) / rows[1][1], 2)] for b in range(lo + step, hi + 1, step)], sort=False)
    return figure("pila-obras" if works else "pila-servicios", title, histogram(panels, step, eur, lambda v: pct(v, 0)),
                  dek=f"Contratos menores de {what} según su importe sin IVA. Cuando la ley bajó el límite de {eur(lim[0])} a {eur(lim[1])}, el montón se movió con él.",
                  source=src(d, "menores"), table_html=t, notes=f"Porcentaje de los contratos de {eur(lo)} a {eur(hi)} de cada periodo; ambos paneles usan la misma escala. En rojo, el último 10 % antes del límite.")


# --- pages --------------------------------------------------------------------------------------------------------------

def hub(d: Data) -> Page:
    n = d.nat
    op, di, co = n["open_all"], n["direct"], n["concentration"]
    three = [b for b in d.buyers if b["n_flags"] >= 3]
    tiles = [
        ("Con un solo candidato", pct(100 * op["share"], 0), f"de los {num(op['n'])} lotes sacados a competición"),
        ("Sin anuncio previo", big_eur(di["eur"]), f"{pct(100 * di['eur'] / di['total_eur'], 0)} del dinero adjudicado"),
        ("Contratos menores pegados al límite", num(n["near_top"]["last500"]), f"a 500 € o menos del máximo legal; {num(n['near_top']['next500'])} justo por encima"),
        ("Repetidos a la misma empresa", num(n["pairs"]["n"]), "veces que una empresa recibió en un año tres o más contratos justo bajo el límite"),
    ]
    checks = cards([
        (f"/{BASE}sin-competencia/", "Un solo candidato", "En qué sectores, comunidades y organismos se presenta una sola empresa, y qué pasa con el precio."),
        (f"/{BASE}contratos-menores/", "Contratos menores", "Se adjudican sin concurso hasta un máximo legal. Miles se quedan a unos euros de él."),
        (f"/{BASE}contratos-repetidos/", "Contratos repetidos", "Misma empresa, mismo organismo, mismo año y siempre bajo el límite: caso a caso, con su expediente."),
        (f"/{BASE}sin-publicidad/", "Negociados sin publicidad", "Los mayores contratos adjudicados sin anunciarlos antes y los sectores que más usan esta vía."),
        (f"/{BASE}sobrecostes/", "Sobrecostes", f"{num(n['over']['rises']['points'][49])} contratos de obra subieron justo hasta el 50 %, el tope legal. {num(n['over']['above'])} contratos costaron más del máximo anunciado."),
        ("/contratos-publicos/carteles/", "Cárteles", "Empresas multadas por pactar concursos públicos y los contratos que han ganado después."),
        ("/contratos-publicos/vetadas/", "Empresas vetadas", "Quién tiene prohibido contratar, con qué administración, por qué y hasta cuándo."),
        ("/contratos-publicos/defensa/", "Préstamos para armamento", "Dinero prestado sin intereses a quien fabrica para Defensa: cuánto, a quién y cuándo se devuelve."),
        (f"/{BASE}organismos/", "Todos los organismos", f"{num(len(d.buyers))} compradores públicos, con lo que se sale de lo normal en cada uno."),
        (f"/{BASE}empresas/", "Empresas que más ganan", f"Las 100 primeras se llevan el {pct(100 * co['top100'] / co['eur'], 0)} del dinero."),
    ])
    _, party = by_party(d)
    top_b = sorted(d.buyers, key=lambda b: -(b["eur"] or 0))[:12]
    top_s = sorted(d.suppliers, key=lambda s: -(s["eur"] or 0))[:12]
    q, fld = kit.faq([
        ("¿Qué es un contrato menor?", f"El que se puede adjudicar directamente a una empresa, sin concurso: menos de 40.000 € en obras y menos de 15.000 € en servicios y compras, sin IVA ([artículo 118 de la Ley de Contratos]({SRC['lcsp']}#a1-30)). Trocear un contrato para no pasar del límite está prohibido ([artículo 99.2]({SRC['lcsp']}#a9-11))."),
        ("¿Es ilegal que se presente una sola empresa?", "No. Pero sin rivales la Administración no puede comparar precios. La Comisión Europea lo usa para medir la salud de la contratación: en 2024 pasó en el 33 % de los contratos en España y en el 28 % en el país típico de la UE ([Single Market Scoreboard](" + SRC["ue"] + "), [copia del 28 de noviembre de 2026](https://web.archive.org/web/20261128153126/" + SRC["ue"] + "))."),
        ("¿Se puede contratar sin publicidad?", f"Sí, en los casos tasados del [artículo 168]({SRC['lcsp']}#a1-80): un único proveedor posible, una emergencia, un concurso que quedó desierto… Muchos medicamentos con patente se compran así."),
        ("¿Salirse de lo normal significa que hay corrupción?", "No. Significa que ese dato se aleja de lo que hacen quienes compran lo mismo y que conviene pedir una explicación. Cada contrato enlaza a su expediente oficial para que lo compruebes."),
    ])
    body = (finder() + stats(tiles) + section("Qué hemos comprobado", checks, id="comprobaciones") + map_of_flags(d) + flags_by_level(d) + party
            + section("Quién adjudica más", table(["Organismo", "Administración", ("Adjudicado", "n"), ("Un solo candidato", "n"), ("Fuera de lo normal", "n")],
                                                  [[d.b(b["nif"], b["name"]), LEVEL_NAME[b["level"]], (big_eur(b["eur"]), round(b["eur"])), (pct(100 * b["single_n"] / b["single_base"], 0) if b["single_base"] >= MIN_LOTS else "pocos datos", round(100 * b["single_n"] / b["single_base"]) if b["single_base"] >= MIN_LOTS else -1), f"{b['n_flags']} de {b['checked']}"] for b in top_b], raw=(0,)),
                      prose(f"[Ver los {num(len(d.buyers))} organismos](/{BASE}organismos/)"), id="mayores-compradores")
            + section("Quién gana más", table(["Empresa", ("Ganado", "n"), ("Organismos", "n"), ("Un solo candidato", "n")],
                                              [[d.s(s["nif"], s["name"]), (big_eur(s["eur"]), round(s["eur"])), num(s["buyers"]), (pct(100 * s["single_n"] / s["single_base"], 0) if s["single_base"] >= 10 else "pocos datos", round(100 * s["single_n"] / s["single_base"]) if s["single_base"] >= 10 else -1)] for s in top_s], raw=(0,)),
                      prose(f"[Ver las {num(len(d.suppliers))} empresas](/{BASE}empresas/)"), id="mayores-empresas")
            + section("Qué no dicen estos datos", kit.bullets(limits(d)), id="limites") + q
            + section("Fuentes", src_list(d), id="fuentes"))
    ds = dataset_ld(BASE, "Contratos públicos de España: competencia, contratos menores y sobrecostes", f"Adjudicaciones, contratos menores y modificaciones de {num(n['counts']['buyers'])} organismos públicos españoles, con el número de candidatos, el importe frente al límite legal y el enlace a cada expediente.",
                    [(f"/datos/contratos/{f}", "text/csv") for f in ("organismos.csv", "empresas.csv", "menores-repetidos.csv", "menores-mismo-dia.csv", "sin-publicidad.csv", "sobrecostes.csv")],
                    [("Plataforma de Contratación del Sector Público: licitaciones", SRC["placsp"]), ("Licitaciones de las plataformas autonómicas", SRC["agregadas"]), ("Contratos menores", SRC["menores"])],
                    temporal=f"2018/{d.last[:4]}", modified=d.read, keywords=["contratos públicos", "contratos menores", "licitaciones", "fraccionamiento", "sobrecostes", "adjudicaciones"])
    p = Page(path=BASE, title="Contratos públicos en España: quién los gana y con qué competencia", h1=f"En {num(round(100 * op['share']))} de cada 100 licitaciones se presenta una sola empresa", crumb="Contratos públicos",
             description=f"Busca un organismo o una empresa: cuánto adjudica o gana, con cuántos rivales, sus contratos menores al límite y sus sobrecostes. {num(len(d.buyers) + len(d.suppliers))} fichas con datos oficiales.",
             eyebrow="Contratos públicos · datos oficiales", dek=f"Hemos revisado {num(n['coverage']['lots'])} adjudicaciones por {big_eur(n['coverage']['eur'])} y {num(sum(r['n'] for r in n['coverage']['minors']) / 1e6, 1)} millones de contratos menores para ver qué se sale de lo normal: quién, cuánto y con qué expediente.",
             links=[("Descargar los datos", "/datos/#contratos"), ("Cómo se hace", "/metodologia-integridad/#contratos")], body=body, kind="article", published=PUBLISHED, modified=d.read)
    p.ld = [ds, fld]
    return done(p)


def limits(d: Data) -> list[str]:
    return ["Decimos que algo se sale de lo normal cuando se aleja mucho de lo que hacen quienes compran lo mismo. No prueba una ilegalidad: puede haber una sola empresa capaz de hacer el trabajo, una urgencia o un error al publicar.",
            "Cataluña, País Vasco, Andalucía, Madrid, Galicia, Navarra y La Rioja publican en plataformas propias. Sus licitaciones están aquí; sus contratos menores no, porque no los envían al archivo estatal.",
            f"Contamos lo que cada organismo publica. Quitamos {num(d.nat['coverage']['amounts_out'])} importes imposibles (cero, o muy por encima del máximo del propio contrato) de las sumas, no de los recuentos.",
            "Los nombres de particulares que ganan contratos no se publican; solo se cuentan. Las uniones temporales de empresas (UTE) no se suman a sus socias, tampoco cuando el organismo publica la adjudicación con el NIF de una de ellas."]


def src_list(d: Data) -> str:
    return sources([("Licitaciones de la Plataforma de Contratación del Sector Público", SRC["placsp"], f"adjudicaciones y modificaciones de {num(d.nat['coverage']['months']['main'])} meses, descargadas el {fecha(d.read)}"),
                    ("Licitaciones de las plataformas autonómicas", SRC["agregadas"], "las que envían al archivo estatal"),
                    ("Contratos menores", SRC["menores"], "los publicados en la plataforma estatal desde 2018"),
                    ("Ley 9/2017 de Contratos del Sector Público", SRC["lcsp"], "límites, plazos y obligaciones de publicación"),
                    ("Informe anual de la Oficina Independiente de Regulación y Supervisión de la Contratación", SRC["oirescon"], "contraste de los totales de 2025")])


def pub(d: Data, **kw) -> dict:
    return {"kind": "article", "published": PUBLISHED, "modified": d.read, "crumbs": crumbs(), "eyebrow": "Contratos públicos", **kw}


def competition(d: Data) -> Page:
    n = d.nat
    op = n["open_all"]
    sec = [r for r in n["single_sector"] if r["div"]][:12]
    low = [r for r in n["single_sector"] if r["div"]][-5:]
    ref = ("Media", 100 * op["share"])
    f1 = figure("por-sector", f"En {sec[0]['name']}, {num(100 * sec[0]['share'])} de cada 100 lotes tuvieron un solo candidato; en {low[-1]['name']}, {num(100 * low[-1]['share'])}",
                bars([(cap(r["name"]), 100 * r["share"], None, None, f"{num(r['n'])} lotes") for r in sec + low], lambda v: pct(v, 0), ref=ref),
                dek="Los doce sectores con menos competencia y los cinco con más.", source=src(d, "placsp", "agregadas"),
                table_html=table(["Sector", ("Lotes", "n"), ("Un solo candidato", "n"), ("Adjudicado", "n")], [[cap(r["name"]), num(r["n"]), pct(100 * r["share"], 1), (big_eur(r["eur"]), round(r["eur"] or 0))] for r in n["single_sector"] if r["div"]]))
    reg = n["single_region"]
    f2 = figure("por-comunidad", f"De {reg[-1]['region']} ({pct(100 * reg[-1]['share'], 0)}) a {reg[0]['region']} ({pct(100 * reg[0]['share'], 0)})", bars([(r["region"], 100 * r["share"], None, None, f"{num(r['n'])} lotes") for r in reg], lambda v: pct(v, 0), ref=ref),
                dek="Lotes con un solo candidato en las administraciones autonómicas, locales y universidades de cada comunidad.", source=src(d, "placsp", "agregadas"))
    lev = n["single_level"]
    f3 = figure("por-administracion", f"{LEVEL_NAME[lev[0]['level']]}: {pct(100 * lev[0]['share'], 0)}. {LEVEL_NAME[lev[-1]['level']]}: {pct(100 * lev[-1]['share'], 0)}", bars([(LEVEL_NAME[r["level"]], 100 * r["share"], None, None, f"{num(r['n'])} lotes") for r in lev], lambda v: pct(v, 0), ref=ref), source=src(d, "placsp", "agregadas"))
    pool = [b for b in d.buyers if b["single_base"] >= 100]
    ex = sorted((b for b in pool if any(f[0] == "no" and f[1] == "Un solo candidato" for f in b["flags"])), key=lambda b: -(b["single_n"] - b["single_exp"]))
    good = sorted((b for b in pool if b["single_n"] <= 0.6 * b["single_exp"]), key=lambda b: b["single_n"] / b["single_exp"])[:15]
    row = lambda b: [d.b(b["nif"], b["name"]), LEVEL_NAME[b["level"]], num(b["single_base"]), pct(100 * b["single_n"] / b["single_base"], 0), pct(100 * b["single_exp"] / b["single_base"], 0), (num(b["single_n"] - b["single_exp"]), round(b["single_n"] - b["single_exp"]))]  # noqa: E731
    cols = ["Organismo", "Administración", ("Lotes en competición", "n"), ("Un solo candidato", "n"), ("Lo normal en compras iguales", "n"), ("Lotes de más", "n")]
    _, party = by_party(d)
    sy = {r["y"]: r for r in n["single_year"]}
    tiles = [("Lotes con un solo candidato", pct(100 * op["share"], 1), f"{num(op['single_n'])} de {num(op['n'])}, {d.span}"), ("Dinero adjudicado así", big_eur(op["single_eur"]), f"{pct(100 * op['single_eur'] / op['eur'], 0)} de lo que salió a competición"),
             ("España y la UE en 2024", "33 % y 28 %", f"contratos con un solo candidato en España y en el país típico de la UE ([Comisión Europea]({SRC['ue']}))"), ("Organismos fuera de lo normal", num(len(ex)), f"de {num(len(pool))} con 100 lotes o más: muy por encima de quienes compran lo mismo")]
    body = (stats(tiles) + discount_figure(d) + f1 + f2 + f3 + party
            + section("Organismos con menos competencia de la esperable", prose("Comparamos cada organismo con el resto de España comprando lo mismo: mismo tipo de contrato, mismo sector y tamaño parecido. «Lotes de más» son los que tuvieron un solo candidato por encima de lo normal."), table(cols, [row(b) for b in ex[:80]], raw=(0,), filter_label="Filtrar por nombre"), id="organismos")
            + section("Los que atraen a más empresas", prose("Mismo cálculo, al revés: compran lo mismo que los demás y consiguen más candidatos."), table(cols, [row(b) for b in good], raw=(0,)), id="buenos")
            + section("Por qué puede pasar", kit.bullets(["Solo una empresa puede hacerlo: una patente, un repuesto original, un equipo ya instalado.", "Las condiciones del concurso son tan concretas que encajan con una sola.", "El precio máximo no compensa, el plazo es corto o el pago llega tarde y las demás no se presentan.", "Las empresas se reparten los concursos. La autoridad de competencia ha sancionado varios casos."]), id="por-que")
            + section("Cómo se calcula", prose(f"Un lote cuenta si cualquier empresa podía presentarse (procedimiento abierto, simplificado, restringido o con negociación) y recibió al menos una oferta. Quedan fuera los contratos derivados de un acuerdo marco. [Más detalle](/metodologia-integridad/#contratos)."), id="calculo")
            + benchmark(d, sy[2025]["open"]))
    return done(Page(path=f"{BASE}sin-competencia/", title="Contratos públicos con un solo candidato: dónde falta competencia", h1=f"{num(op['single_n'])} contratos públicos tuvieron un solo candidato", crumb="Un solo candidato",
                     description=f"El {pct(100 * op['share'], 0)} de los lotes sacados a competición recibió una sola oferta. Por sector, comunidad, administración y partido, y los organismos que más se alejan de lo normal.",
                     dek=f"Es uno de cada {num(1 / op['share'])} de los que cualquiera podía ganar. Cuando nadie más se presenta, el precio apenas baja.", body=body, **pub(d)))


def benchmark(d: Data, strict: float) -> str:
    """The same year, counted as the official supervisor counts it."""
    bm = d.nat["benchmark"]
    us, them, raw, twice, again = bm["ours"], bm["official"], bm["as_published"], bm["once"], bm["republished"]
    share = lambda x: pct(100 * x["single"] / x["rest"], 1)  # noqa: E731
    less = lambda x, k: pct(100 * (1 - x[k] / them[k]), 0)  # noqa: E731
    rows = [["Lotes adjudicados", num(us["lots"]), num(them["lots"])], ["Importe", big_eur(us["eur"]), big_eur(them["eur"])],
            ["Sin publicidad, en lotes", pct(100 * us["direct_n"] / us["lots"], 1), pct(100 * them["direct_n"] / them["lots"], 1)], ["Sin publicidad, en dinero", pct(100 * us["direct_eur"] / us["eur"], 1), pct(100 * them["direct_eur"] / them["eur"], 1)],
            ["Un solo candidato, sobre el resto de lotes", share(us), share(them)]]
    return section("¿Cuadra con la cifra oficial?",
                   prose(f"En los porcentajes, sí. La Oficina Independiente de Regulación y Supervisión de la Contratación cuenta de otra forma: incluye contratos que solo podían ganar las empresas de un acuerdo marco. Con su definición, nuestra cuenta de 2025 da casi lo mismo que su [informe de 2026]({SRC['oirescon']}). Con la nuestra, más estricta, el dato de un solo candidato en 2025 es el {pct(100 * strict, 1)}."),
                   table(["Año 2025, con la definición oficial", ("Nuestra cuenta", "n"), ("Informe oficial", "n")], rows, sort=False),
                   prose(f"En dinero nos sale un {less(us, 'eur')} menos, y casi todo tiene explicación. Cuando gana una unión de empresas, la plataforma suele publicar la adjudicación dos veces: primero con un número provisional y luego con su NIF. Contamos una sola, y eso quita {big_eur(twice['eur'])} de 2025. También quitamos los importes imposibles y {num(again['lots'])} contratos, por {big_eur(again['eur'])}, que la central de compras del Estado publica otra vez cuando ya los había publicado el organismo que los firma. El informe oficial avisa de que no modifica los datos de la plataforma, salvo errores manifiestos.",
                         f"Sin esas correcciones y con la fecha del anuncio, salen {num(raw['lots'])} lotes y {big_eur(raw['eur'])}: un {less(raw, 'lots')} y un {less(raw, 'eur')} menos que el informe."), id="contraste")


def minor(d: Data) -> Page:
    n = d.nat
    nt, late = n["near_top"], n["late"]
    yr = [r for r in n["near_year"] if r["y"] in n["full_minor_years"]]
    tot = sum(r["n"] for r in n["coverage"]["minors"])
    lv = sorted(n["near_level"], key=lambda r: -(r["near_sv"] + r["near_ob"]) / (r["n_sv"] + r["n_ob"]))
    share = lambda r: 100 * (r["near_sv"] + r["near_ob"]) / (r["n_sv"] + r["n_ob"])  # noqa: E731
    f3 = figure("menores-por-administracion", f"{LEVEL_NAME[lv[0]['level']]}: el {pct(share(lv[0]), 0)} se queda al borde. {LEVEL_NAME[lv[-1]['level']]}: el {pct(share(lv[-1]), 0)}",
                bars([(LEVEL_NAME[r["level"]], share(r), None, None, f"{num(r['n_sv'] + r['n_ob'])} contratos") for r in lv], lambda v: pct(v, 0)),
                dek=f"Contratos menores de 5.000 € o más que se quedan en el último 10 % antes del límite legal, {d.minor_span}.", source=src(d, "menores"))
    ex = sorted((b for b in d.buyers if any(f[0] == "no" and f[1] == "Contratos menores al límite" for f in b["flags"])), key=lambda b: -(b["near_n"] - b["near_exp"]))
    rows = [[d.b(b["nif"], b["name"]), LEVEL_NAME[b["level"]], num(b["minors"]), (big_eur(b["minors_eur"]), round(b["minors_eur"])), num(b["near_base"]), num(b["near_n"]), pct(100 * b["near_n"] / b["near_base"], 0), pct(100 * b["near_exp"] / b["near_base"], 0)] for b in ex[:100]]
    tardy = sorted((b for b in d.buyers if b["late_base"] >= 100 and (b["late_share"] or 0) >= 0.25), key=lambda b: -b["late_share"] * b["late_base"])
    t2 = table(["Organismo", ("Contratos de 5.000 € o más", "n"), ("Publicados tarde", "n")], [[d.b(b["nif"], b["name"]), num(b["late_base"]), pct(100 * b["late_share"], 0)] for b in tardy[:40]], raw=(0,))
    tiles = [("Contratos menores revisados", num(tot), f"publicados desde 2018; {num(n['pairs']['n'])} casos repetidos con la misma empresa"), ("A 500 € o menos del límite", num(nt["last500"]), f"servicios y compras; en la franja siguiente, {num(nt['next500'])}"),
             ("Obras a 1.000 € o menos", num(nt["last1000"]), f"por encima del límite, {num(nt['next1000'])}"), ("Publicados tarde", pct(100 * late["late"] / late["n"], 0), "de los de 5.000 € o más: pasó más de un trimestre desde que acabó el suyo")]
    body = (stats(tiles) + pile(d, False) + pile(d, True) + f3
            + section("Quién se pega más al límite", prose(f"Organismos con muchos más contratos al borde del máximo que quienes compran lo mismo, {d.minor_span}. Ordenados por contratos de más. El porcentaje se calcula sobre los de 5.000 € o más: por debajo, la ley permite no publicar los que se pagan con la caja fija ([artículo 63.4]({SRC['lcsp']}#a6-5)) y la comparación sería injusta con quien los publica todos."),
                      table(["Organismo", "Administración", ("Contratos menores", "n"), ("Importe", "n"), ("De 5.000 € o más", "n"), ("Al límite", "n"), ("% al límite", "n"), ("Lo normal", "n")], rows, raw=(0,), filter_label="Filtrar por nombre"), id="organismos")
            + section("Quién publica tarde", prose(f"La ley obliga a publicar los contratos menores al menos cada trimestre ([artículo 63.4]({SRC['lcsp']}#a6-5)). Damos por tardío el que se publica más de un trimestre después de acabar el suyo."), t2, id="tarde")
            + section("Qué dice la ley", kit.bullets([f"Un contrato menor se adjudica directamente a cualquier empresa: menos de 15.000 € en servicios y compras y menos de 40.000 € en obras, sin IVA ([artículo 118]({SRC['lcsp']}#a1-30)). Hasta marzo de 2018 eran 18.000 € y 50.000 €.",
                                                      f"No se puede trocear un contrato para no llegar al límite ([artículo 99.2]({SRC['lcsp']}#a9-11)), y el expediente debe justificar que no se ha hecho.",
                                                      "Quedarse cerca del límite es legal. Un presupuesto ajustado a 14.900 € puede ser una casualidad; decenas de miles, no."]), id="ley"))
    years = join([str(y) for y in n["full_minor_years"]])
    return done(Page(path=f"{BASE}contratos-menores/", title="Contratos menores: el límite de 15.000 € y los que se quedan al borde", h1=f"{num(nt['last500'])} contratos sin concurso se quedan a menos de 500 € del límite legal", crumb="Contratos menores",
                     description=f"Qué es un contrato menor, cuál es el límite y quién lo apura. Hemos revisado {num(tot / 1e6, 1)} millones: el montón se movió de 18.000 a 15.000 € el mismo día que cambió la ley.",
                     dek=f"Por encima del límite hay que sacar el contrato a concurso. En los 500 € siguientes solo hay {num(nt['next500'])}." + (f" Años con archivo completo: {years}." if len(yr) < 8 else ""), body=body, **pub(d)))


def splitting(d: Data) -> Page:
    n = d.nat
    pr, dy = n["pairs"], n["days"]
    first = d.pairs[0]
    def item(p, when):
        name = d.b(p["bnif"])
        det = "".join(f"<li>{link(x['l'], x['t'])} · {eur(x['e'])}{' · ' + fecha(x['d']) if x.get('d') else ''}</li>" for x in p["detalle"])
        more = p["al_limite"] - len(p["detalle"]) if when == "y" else p["contratos"] - len(p["detalle"])
        tail = f"<li>y {num(more)} más</li>" if more > 0 else ""
        return f'<details><summary>{num(len(p["detalle"]))} expedientes</summary><ul>{det}{tail}</ul></details>'
    def firm(p):
        t = p["detalle"][0]["t"]
        return f'{d.s(p["wnif"])}<small>Por ejemplo: «{esc(cut(t, 88))}»</small>'
    rows = [[d.b(p["bnif"]) + (f'<small>{esc(p["organo"])}</small>' if p.get("organo") and kit.slug(p["organo"]) != kit.slug(d.bn.get(p["bnif"], ("",))[0]) else ""), firm(p), str(p["ejercicio"]), num(p["al_limite"]), (eur(p["importe_al_limite"]), round(p["importe_al_limite"])), eur(p["limite"]), item(p, "y")] for p in d.pairs]
    t1 = table(["Organismo", "Empresa", "Año", ("Contratos al límite", "n"), ("Suma", "n"), ("Límite de cada uno", "n"), "Expedientes"], rows, raw=(0, 1, 6), filter_label="Filtrar por organismo o empresa", limit_note=f"Los {len(d.pairs)} con más contratos. [Descarga los {num(pr['n'])} casos](/datos/contratos/menores-repetidos.csv).")
    rows2 = [[d.b(p["bnif"]), firm(p), (fecha(p["fecha"]), p["fecha"].replace("-", "")), num(p["contratos"]), (eur(p["importe"]), round(p["importe"])), eur(p["limite"]), item(p, "d")] for p in d.days]
    t2 = table(["Organismo", "Empresa", "Fecha", ("Contratos", "n"), ("Suma", "n"), ("Límite de cada uno", "n"), "Expedientes"], rows2, raw=(0, 1, 6), filter_label="Filtrar por organismo o empresa", limit_note=f"Los {len(d.days)} de mayor importe. [Descarga los {num(dy['n'])} casos](/datos/contratos/menores-mismo-dia.csv).")
    tiles = [("Casos repetidos en un año", num(pr["n"]), f"{num(pr['contracts'])} contratos por {big_eur(pr['eur'])}"), ("El mismo día", num(dy["n"]), f"grupos de contratos que juntos pasan del límite: {big_eur(dy['eur'])}"),
             ("Organismos", num(pr["buyers"]), "con al menos un caso"), ("Empresas", num(pr["companies"]), "con al menos un caso")]
    top = f"{el(d.bn[first['bnif']][0])} dio {num(first['al_limite'])} contratos a {d.sn[first['wnif']][0]} en {first['ejercicio']}"
    body = (stats(tiles) + section("Tres o más contratos al límite en un año", prose("Mismo órgano de contratación, misma empresa, mismo año y mismo tipo de contrato, cada uno a menos de un 10 % del máximo legal. Un único contrato por esa suma habría tenido que salir a concurso."), t1, id="repetidos")
            + section("Varios contratos el mismo día", prose("Dos o más contratos al límite adjudicados a la misma empresa en la misma fecha, que sumados pasan del máximo."), t2, id="mismo-dia")
            + section("Qué es fraccionar un contrato", kit.bullets([f"Fraccionar es dividir un contrato para no llegar al importe que obliga a sacarlo a concurso. Está prohibido ([artículo 99.2 de la Ley de Contratos]({SRC['lcsp']}#a9-11)).",
                                                             "Dos contratos con la misma empresa no son fraccionamiento si cubren necesidades distintas que se pueden contratar por separado.",
                                                             "Hay casos con explicación habitual: un espectáculo por contrato, inserciones de publicidad, obras en pueblos diferentes. El título del expediente ayuda a verlo.",
                                                             "Solo un órgano de control o un juez puede decidir si se fraccionó. Esta lista cuenta contratos; no juzga ninguno."]), id="que-es")
            + section("Cómo pedir explicaciones", prose("Cada expediente debe llevar un informe que justifique que el contrato no se ha dividido para evitar el límite. Puedes pedirlo por [transparencia](https://transparencia.gob.es/). Si no te convence, pueden revisarlo la intervención del organismo y el órgano de cuentas de tu comunidad."), id="preguntar"))
    return done(Page(path=f"{BASE}contratos-repetidos/", title="Contratos menores repetidos a la misma empresa, caso a caso", h1=f"{num(pr['n'])} veces una empresa recibió en un año tres o más contratos justo bajo el límite", crumb="Contratos repetidos",
                     description=f"Misma empresa, mismo organismo, mismo año y tres o más contratos justo bajo el límite legal: {num(pr['n'])} casos por {big_eur(pr['eur'])}, con enlace a cada expediente oficial.",
                     dek=f"{cap(top)}, por {eur(first['importe_al_limite'])}. No prueba una irregularidad: puede tener explicación.", body=body, **pub(d)))


def direct(d: Data) -> Page:
    n = d.nat
    di = n["direct"]
    sec = [r for r in n["direct_sector"] if r["total_eur"]][:10]
    sec = sorted(sec, key=lambda r: -(r["eur"] or 0))
    f1 = figure("sectores", f"{cap(sec[0]['name'])}: {big_eur(sec[0]['eur'])} adjudicados sin anuncio previo, el {pct(100 * sec[0]['eur'] / sec[0]['total_eur'], 0)} de lo que se gasta en el sector",
                bars([(cap(r["name"]), (r["eur"] or 0) / 1e6, None, None, f"{pct(100 * (r['eur'] or 0) / r['total_eur'], 0)} del sector") for r in sec], lambda v: f"{num(v)} millones €"),
                dek="Los diez sectores con más dinero adjudicado por negociado sin publicidad.", source=src(d, "placsp", "agregadas"),
                table_html=table(["Sector", ("Contratos sin publicidad", "n"), ("De un total de", "n"), ("Importe", "n"), ("% del sector", "n")], [[cap(r["name"]), num(r["n"]), num(r["total"]), (big_eur(r["eur"]), round(r["eur"] or 0)), pct(100 * (r["eur"] or 0) / r["total_eur"], 1) if r["total_eur"] else "sin dato"] for r in n["direct_sector"]]))
    lv = sorted(n["direct_level"], key=lambda r: -r["eur"] / r["total_eur"])
    f2 = figure("administracion", f"{LEVEL_NAME[lv[0]['level']]}: {pct(100 * lv[0]['eur'] / lv[0]['total_eur'], 0)} de su dinero. {LEVEL_NAME[lv[-1]['level']]}: {pct(100 * lv[-1]['eur'] / lv[-1]['total_eur'], 0)}",
                bars([(LEVEL_NAME[r["level"]], 100 * r["eur"] / r["total_eur"], None, None, big_eur(r["eur"])) for r in lv], lambda v: pct(v, 1)), dek="Porcentaje del dinero adjudicado que no se anunció antes.", source=src(d, "placsp", "agregadas"))
    rows = [[link(x["enlace"], x["titulo"]), d.b(x["bnif"], x["organismo"]), d.s(x["wnif"], x["empresa"] or ""), (big_eur(x["importe"]), round(x["importe"])), (fecha(x["fecha"]), x["fecha"].replace("-", ""))] for x in d.direct]
    t = table(["Contrato", "Organismo", "Empresa", ("Importe", "n"), "Fecha"], rows, raw=(0, 1, 2), filter_label="Filtrar por contrato, organismo o empresa", limit_note=f"Los {len(d.direct)} mayores. [Descarga los 1.000 mayores](/datos/contratos/sin-publicidad.csv).")
    ex = sorted((b for b in d.buyers if any(f[0] == "no" and f[1] == "Negociado sin publicidad" for f in b["flags"])), key=lambda b: -(b["direct_eur"] or 0))
    t2 = table(["Organismo", "Administración", ("Sin publicidad", "n"), ("Lo normal en compras iguales", "n"), ("Importe", "n")], [[d.b(b["nif"], b["name"]), LEVEL_NAME[b["level"]], pct(100 * b["direct_n"] / b["direct_base"], 0), pct(100 * b["direct_exp"] / b["direct_base"], 0), (big_eur(b["direct_eur"]), round(b["direct_eur"]))] for b in ex[:60]], raw=(0,), filter_label="Filtrar por nombre")
    tiles = [("Adjudicado sin publicidad", big_eur(di["eur"]), d.span), ("Del dinero total", pct(100 * di["eur"] / di["total_eur"], 1), f"{num(di['n'])} de {num(di['total'])} contratos"),
             ("Organismos fuera de lo normal", num(len(ex)), "lo usan mucho más que quienes compran lo mismo"), ("España y la UE en 2024", "8 % y 6 %", f"contratos sin convocatoria en España y en el país típico de la UE ([Comisión Europea]({SRC['ue']}))")]
    body = (stats(tiles) + f1 + f2 + section("Los mayores contratos sin anuncio previo", t, id="mayores") + section("Quién lo usa más de lo normal", prose("Comparado con el resto de España en el mismo tipo de contrato, sector y tamaño. Ordenados por importe."), t2, id="organismos")
            + section("Cuándo es legal", prose(f"La ley lo permite en casos cerrados ([artículo 168]({SRC['lcsp']}#a1-80)): solo hay un proveedor posible, el concurso anterior quedó desierto, hay una urgencia que no se pudo prever o el contrato es secreto. Por eso el armamento y los medicamentos con patente encabezan la lista. Lo que conviene mirar es el motivo que da cada expediente.", "Los mayores contratos de armamento llegan después de un [préstamo sin intereses del Estado](/contratos-publicos/defensa/) a la misma empresa."), id="ley"))
    return done(Page(path=f"{BASE}sin-publicidad/", title="Contratos sin publicidad: los mayores adjudicados sin concurso", h1=f"{big_eur(di['eur'])} adjudicados sin anunciarlo antes", crumb="Sin publicidad",
                     description=f"Los mayores contratos negociados sin publicidad de España {d.span}: qué se compró, a quién y por cuánto, con el enlace al expediente. Y qué organismos lo usan más de lo normal.",
                     dek="Es el «negociado sin publicidad»: la Administración elige a quién invita. Es legal en casos concretos y muchos tienen una razón clara.", body=body, **pub(d)))


def overruns(d: Data) -> Page:
    o = d.nat["over"]
    rows = [[link(x["enlace"], cut(x["titulo"], 170)), d.b(x["bnif"], x["organismo"]), d.s(x["wnif"], x["empresa"] or "") if x["wnif"] or x["empresa"] else "sin dato", (big_eur(x["valor_estimado"]), round(x["valor_estimado"])), (big_eur(x["importe"]), round(x["importe"])), (big_eur(x["final"]), round(x["final"])), (big_eur(x["sobre_estimado"]), round(x["sobre_estimado"])), (f"+{pct(100 * x['sobre_estimado'] / x['valor_estimado'], 0)}", round(1000 * x["sobre_estimado"] / x["valor_estimado"]))] for x in d.over]
    t = table(["Contrato", "Organismo", "Empresa", ("Máximo anunciado", "n"), ("Adjudicado por", "n"), ("Precio final", "n"), ("De más", "n"), ("% de más", "n")], rows, raw=(0, 1, 2), filter_label="Filtrar por contrato, organismo o empresa", limit_note=f"Los {len(d.over)} que más se pasan. [Descarga los {num(o['checked'])} revisados](/datos/contratos/sobrecostes.csv).")
    w, r = d.over[0], o["rises"]
    law = lambda n, a: f"[artículo {n}]({SRC['lcsp']}#{a})"  # noqa: E731
    p50, p51, first, rest = r["points"][49], r["points"][50], r["top"][0], r["rest"]
    at_caps = sum(r["points"][k - 1] for k in (10, 15, 20, 50))
    others = (p50 - first["at50"]) / (r["n"] - first["n"])
    f1 = figure("topes", f"{num(at_caps)} de los {num(r['n'])} contratos de obra que subieron de precio se pararon justo en un tope legal",
                columns([(f"{k} %", v) for k, v in enumerate(r["points"], 1)], at={9, 14, 19, 49}),
                dek="Contratos de obra según cuánto subió su precio. En rojo, los cuatro topes que pone la ley.",
                notes=f"Cada columna es un punto: la del 50 % va de más de 49 a 50. Otros {num(r['more'])} subieron más de un 60 %.", source=src(d, "placsp"),
                table_html=table(["Subida", ("Contratos", "n")], [[f"{k} %", num(v)] for k, v in enumerate(r["points"], 1)] + [["Más del 60 %", num(r["more"])]], sort=False))
    who = table(["Organismo", ("Con subida", "n"), ("Justo hasta el 50 %", "n"), ("Parte de sus subidas", "n"), ("Euros de más", "n")],
                [[d.b(x["bnif"]), num(x["n"]), num(x["at50"]), pct(100 * x["at50"] / x["n"], 0), (big_eur(x["eur"]), round(x["eur"]))] for x in r["top"][:12]], raw=(0,))
    caps = section("Los cuatro topes", kit.bullets([f"**10 %**: lo que puede crecer la factura por ejecutar más unidades de las medidas, sin modificar el contrato ({law('242.4', 'a2-54')}).", f"**15 %**: a partir de ahí, un cambio en una obra se considera sustancial ({law('205.2', 'a2-17')}).",
                                                   f"**20 %**: el máximo de los cambios que el pliego ya preveía ({law(204, 'a2-16')}).", f"**50 %**: el máximo de los cambios por trabajos adicionales o por imprevistos ({law('205.2', 'a2-17')})."]), id="ley")
    reach = section("Quién llega al 50 %", prose(f"{d.bn[first['bnif']][0]}{', una empresa pública,' if first['bnif'] == TRAGSA else ''} reúne {num(first['at50'])} de los {num(p50)}. De sus {num(first['n'])} contratos de obra con subidas, el {pct(100 * first['at50'] / first['n'], 0)} acaba justo ahí; en el resto de organismos, el {pct(100 * others, 0)}. {num(r['first_rent'])} son alquileres de maquinaria para sus obras.",
                                                 f"Sin ella, el salto sigue: {num(rest['49'])} contratos se quedan en el 49 %, {num(rest['50'])} en el 50 % y {num(rest['51'])} en el 51 %.",
                                                 f"Un caso, según su [anuncio oficial]({EXAMPLE}): un alquiler de maquinaria de 2,8 millones € firmado en febrero de 2026 subió un 49 % en junio, por circunstancias que «un poder adjudicador diligente no podrá prever»."), who,
                    prose("**Es legal si el cambio está justificado**, y el tope también frena: quien necesita más tiene que sacar otro contrato, así que algunos quizá habrían subido más. El motivo de cada cambio consta en su expediente."), id="quien")
    tiles = [("Contratos de obra en el tope del 50 %", num(p50), f"de {num(r['n'])} con subidas"), ("Por encima del máximo anunciado", num(o["above"]), f"contratos; suman {big_eur(o['eur'])} de más"),
             ("Obras que subieron más de un 20 %", num(o["works_20"]), f"de {num(o['works'])} obras con cambios"), ("Subida típica en obras", pct(100 * o["works_med"], 1), "mediana entre las obras modificadas")]
    body = (stats(tiles) + f1 + caps + reach
            + section("Los que más se pasaron de lo anunciado", prose(f"El «máximo anunciado» es el valor estimado: ya incluye las prórrogas y los cambios previstos. Pasar de ahí significa que hubo cambios que el anuncio no contaba. El que más se pasó se anunció por un máximo de {big_eur(w['valor_estimado'])} y va por {big_eur(w['final'])}."), t, id="lista")
            + section("Límites de esta lista", kit.bullets([f"Solo entran contratos con un lote y en los que cuadran el precio inicial, los cambios y el precio final: {num(o['checked'])}. El sobrecoste real de España es mayor.",
                                                         f"{num(r['longer'][0])} de los {num(o['above'])} acaban justo en una vez y media, dos veces o más lo adjudicado: parecen prórrogas que el organismo no sumó al anunciar el máximo, como pide el {law(101, 'a1-13')}. Son {big_eur(r['longer'][1])} de los {big_eur(o['eur'])}.",
                                                         f"{num(r['rush'][0])} son encargos de emergencia ({big_eur(r['rush'][1])}): se contratan sin anuncio previo ({law(120, 'a1-32')}) y su máximo es una primera estimación.",
                                                         "Las plataformas autonómicas no envían las modificaciones, así que sus obras no están.", "Una subida puede deberse a la revisión de precios de 2022, a hallazgos en la obra o a más trabajo del previsto. El expediente lo explica.",
                                                         f"Se han quitado {num(o['typos'])} contratos con un precio final más de diez veces el anunciado: parecen errores al teclear."]), id="limites"))
    return done(Page(path=f"{BASE}sobrecostes/", title="Sobrecostes en obras públicas: las que suben hasta el tope legal", h1=f"{num(p50)} contratos de obra pública subieron de precio justo hasta el tope legal del 50 %", crumb="Sobrecostes",
                     description=f"Qué obras y servicios públicos costaron más de lo previsto, quién los contrató y qué empresa los hizo: {num(p50)} contratos de obra justo en el tope del 50 % y {num(o['above'])} contratos por encima del máximo anunciado.",
                     dek=f"Solo {num(p51)} se pasaron por un punto. Y {num(o['above'])} contratos de todo tipo acabaron costando más del máximo anunciado: {big_eur(o['eur'])} de más.", body=body, **pub(d)))


def buyers_index(d: Data) -> Page:
    bs = sorted(d.buyers, key=lambda b: (-b["n_flags"], -(b["eur"] or 0)))
    share = lambda n, base, lo, dec=0: (pct(100 * n / base, dec), round(1000 * n / base)) if base >= lo else ("·", -1)  # noqa: E731
    rows = [[d.b(b["nif"], b["name"]), {"Estado": "Estado", "Autonómica": "Comunidad", "Local": "Local", "Universidades": "Universidad"}[b["level"]], b["region"] or "·", (f"{b['n_flags']} de {b['checked']}", b["n_flags"]), (big_eur(b["eur"]), round(b["eur"] or 0)),
             share(b["single_n"], b["single_base"], MIN_LOTS), share(b["direct_n"], b["direct_base"], MIN_LOTS), share(b["near_n"], b["near_base"], MIN_MINORS) if not b["regional"] else ("·", -1), (num(b["pairs_n"]), b["pairs_n"])] for b in bs]
    t = table(["Organismo", "Tipo", "Comunidad", ("Fuera de lo normal", "n"), ("Adjudicado", "n"), ("Un solo candidato", "n"), ("Sin publicidad", "n"), ("Menores al límite", "n"), ("Repetidos", "n")], rows, raw=(0,), filter_label="Filtrar por nombre, tipo o comunidad")
    three = [b for b in bs if b["n_flags"] >= 3]
    clean = [b for b in bs if b["n_flags"] == 0 and b["checked"] >= 4]
    body = (flags_by_level(d) + section(f"Los {num(len(bs))} organismos, uno a uno", prose("Pulsa en una columna para ordenar. El nombre lleva a su ficha, con sus contratos y las empresas a las que compra. Un punto significa que no hay datos suficientes."), t, id="tabla")
            + section("Qué comprobamos", kit.bullets(["**Un solo candidato**: más lotes con una única empresa que quienes compran lo mismo.", "**Sin publicidad**: más contratos sin anuncio previo que quienes compran lo mismo.", "**Menores al límite**: más contratos menores pegados al máximo legal que quienes compran lo mismo.",
                                                      "**Repetidos**: más casos de una misma empresa con tres contratos al límite en un año de los que tocarían por su volumen.", "**Publicar a tiempo**: un 25 % o más de los contratos menores, publicados tarde."]), prose("[Las reglas exactas](/metodologia-integridad/#contratos)."), id="reglas"))
    return done(Page(path=f"{BASE}organismos/", title="Organismos públicos: a quién contratan y con cuánta competencia", h1=f"En {num(len(three))} organismos públicos hay tres o más cosas fuera de lo normal en sus contratos", crumb="Organismos",
                     description=f"Los {num(len(bs))} mayores compradores públicos de España: cuánto adjudican, con cuántos candidatos, cuánto sin publicidad y cuántos contratos menores al límite. Ordena y filtra.",
                     dek=f"En otros {num(len(clean))} no hay ninguna. Cada organismo se compara con los que compran lo mismo.", body=finder("Busca un organismo") + body, wide=True, **pub(d)))


def suppliers_index(d: Data) -> Page:
    co = d.nat["concentration"]
    ss = sorted(d.suppliers, key=lambda s: -(s["eur"] or 0))
    rows = [[d.s(s["nif"], s["name"]), (big_eur(s["eur"]), round(s["eur"] or 0)), (num(s["lots"]), s["lots"]), num(s["buyers"]), (pct(100 * s["single_n"] / s["single_base"], 0), round(100 * s["single_n"] / s["single_base"])) if s["single_base"] >= 10 else ("·", -1),
             (big_eur(s["direct_eur"]) if s["direct_eur"] else "0 €", round(s["direct_eur"] or 0)), (num(s["minors"]), s["minors"])] for s in ss]
    t = table(["Empresa", ("Ganado", "n"), ("Adjudicaciones", "n"), ("Organismos", "n"), ("Un solo candidato", "n"), ("Sin publicidad", "n"), ("Contratos menores", "n")], rows, raw=(0,), filter_label="Filtrar por nombre")
    parts = [100 * co["top10"] / co["eur"], 100 * (co["top100"] - co["top10"]) / co["eur"], 100 * (co["top1000"] - co["top100"]) / co["eur"], 100 * (co["eur"] - co["top1000"]) / co["eur"]]
    f1 = figure("concentracion", f"100 empresas se llevan el {pct(100 * co['top100'] / co['eur'], 0)} del dinero; {num(co['companies'])} se reparten el total",
                stacked([("Dinero adjudicado", parts)], ["Las 10 primeras", "De la 11 a la 100", "De la 101 a la 1.000", "Las demás"], ["#17365f", "#2a78d6", "#7fb0e6", "#c3cbd3"], lambda v: pct(v, 0)), dek=f"Adjudicaciones a empresas identificadas, {d.span}.", source=src(d, "placsp", "agregadas"),
                table_html=table(["Grupo", ("Dinero", "n"), ("%", "n")], [["Las 10 primeras", big_eur(co["top10"]), pct(parts[0], 1)], ["De la 11 a la 100", big_eur(co["top100"] - co["top10"]), pct(parts[1], 1)], ["De la 101 a la 1.000", big_eur(co["top1000"] - co["top100"]), pct(parts[2], 1)], ["Las demás", big_eur(co["eur"] - co["top1000"]), pct(parts[3], 1)]], sort=False))
    body = (f1 + section(f"Las {num(len(ss))} empresas con ficha", prose("Pulsa en una columna para ordenar. El nombre lleva a su ficha, con sus mayores contratos y sus clientes públicos."), t, id="tabla")
            + section("Cómo leerlo", kit.bullets(["Es lo adjudicado, no lo cobrado: un contrato de cinco años cuenta entero el año en que se gana.", "Cada empresa se cuenta por su NIF. Las filiales de un mismo grupo van por separado: [aquí están sumadas](/empresas/). Lo que gana una unión temporal (UTE) no se suma a ninguna de sus socias.",
                                                  f"Un acuerdo marco es un techo de gasto, no una compra: no suma aquí. [Descarga la tabla completa](/datos/contratos/empresas.csv)."]), id="lectura"))
    top = ss[0]
    return done(Page(path=f"{BASE}empresas/", title="Empresas que más contratos públicos ganan en España", h1=f"Las 100 empresas que más contratos ganan se llevan el {pct(100 * co['top100'] / co['eur'], 0)} del dinero", crumb="Empresas",
                     description=f"Clasificación de {num(len(ss))} empresas por contratos públicos ganados: importe, organismos que las contratan, cuántas veces fueron las únicas candidatas y contratos sin publicidad.",
                     dek=f"La primera es {top['name']}, con {big_eur(top['eur'])} {d.span}.", body=finder("Busca una empresa", "Por ejemplo: Ferrovial, Eulen, Indra") + body, wide=True, **pub(d)))


def contract_table(d: Data, rows: list[dict], who: str) -> str:
    out = []
    for r in rows:
        other = (d.s(r["w"], "") if r["w"] else esc(r.get("wn") or ("Varias empresas" if (r.get("nw") or 1) > 1 else "Persona física o sin identificar"))) if who == "b" else (d.b(r["b"]) if r["b"] else esc(r["bn"] or ""))
        out.append([link(r["l"], r["t"]), other, (big_eur(r["e"]), round(r["e"])), (offers(r["o"]) if r["p"] != "3" else "sin publicidad", r["o"] or 0), PROC.get(r["p"], "otros"), (fecha(r["d"]) if r["d"] != "None" else "sin fecha", r["d"].replace("-", ""))])
    return table(["Contrato", "Empresa" if who == "b" else "Organismo", ("Importe", "n"), "Competencia", "Procedimiento", "Fecha"], out, raw=(0, 1))


def tag(state: str) -> str:
    return {"no": '<span class="tag no">Fuera de lo normal</span>', "si": '<span class="tag si">Normal</span>', "nd": '<span class="tag nd">Sin dato</span>'}[state]


def shorten(name: str) -> str:
    """Long names keep both ends: many differ only in the last words."""
    return name if len(name) <= 62 else f"{name[:34].rsplit(' ', 1)[0]} … {name[-28:].split(' ', 1)[-1]}"


def buyer(d: Data, b: dict) -> Page:
    name = b["name"]
    warn = [f for f in b["flags"] if f[0] == "no"]
    single = 100 * b["single_n"] / b["single_base"] if b["single_base"] else None
    tiles = [("Adjudicado", big_eur(b["eur"]), f"{num(b['lots'])} contratos {d.span}"),
             ("Un solo candidato", pct(single, 0) if b["single_base"] >= MIN_LOTS else "pocos datos", f"lo normal en compras iguales: {pct(100 * b['single_exp'] / b['single_base'], 0)}" if b["single_base"] >= MIN_LOTS else "menos de 30 lotes en competición"),
             ("Empresas distintas", num(b["winners"]), "ganaron algún contrato"),
             ("Contratos menores", num(b["minors"]) if not b["regional"] else "sin dato", f"por {big_eur(b['minors_eur'])}, desde 2023" if b["minors"] else ("su plataforma no los envía al archivo estatal" if b["regional"] else "ninguno publicado desde 2023"))]
    body = [stats(tiles), section("Cinco comprobaciones", '<ul class="checks">' + "".join(f"<li>{tag(s)}<b>{esc(t)}</b><p>{esc(x)}</p></li>" for s, t, x in b["flags"]) + "</ul>", '<p class="note">Salirse de lo normal no es una falta ni un delito: puede tener explicación. <a href="/metodologia-integridad/#contratos">Cómo se calcula</a>.</p>', id="comprobaciones")]
    if b["top"]:
        tot = b["eur"] or 1
        first = b["top"][0]
        body.append(section(f"¿A quién compra {el(name)}?" if len(name) < 60 else "¿A quién compra?", prose(f"La empresa que más recibe es {d.sn[first[0]][0]}, con el {pct(100 * first[2] / tot, 0)} del dinero adjudicado." if first[2] and first[0] in d.sn else ""),
                            table(["Empresa", ("Contratos", "n"), ("Importe", "n"), ("Del total", "n"), ("Sin rival", "n")], [[d.s(w), num(n), (big_eur(e), round(e or 0)), pct(100 * (e or 0) / tot, 1), num(a)] for w, n, e, a in b["top"]], raw=(0,)),
                            f'<p class="note">«Sin rival»: contratos en los que fue la única candidata.{f" Además, {num(b["people"])} contratos fueron a particulares, que no se nombran." if b["people"] else ""}</p>', id="empresas"))
    if b["big"]:
        body.append(section("Sus mayores contratos", contract_table(d, b["big"], "b"), id="contratos"))
    if b["pairs"]:
        rows = [[d.s(p["w"]), str(p["y"]), num(p["n"]), (eur(p["e"]), round(p["e"])), p["g"]] for p in b["pairs"]]
        body.append(section("Contratos repetidos justo bajo el límite", prose("Misma empresa y mismo año, tres o más contratos a menos de un 10 % del máximo legal. Un único contrato por esa suma habría tenido que salir a concurso."), table(["Empresa", "Año", ("Contratos", "n"), ("Suma", "n"), "Tipo"], rows, raw=(0,)),
                            prose(f"[Todos los casos de España](/{BASE}contratos-repetidos/)" + (f" · Este organismo tiene {num(b['pairs_n'])}." if b["pairs_n"] > len(b["pairs"]) else "")), id="repetidos"))
    if b["minor_top"]:
        body.append(section("Quién recibe más contratos menores", table(["Empresa", ("Contratos", "n"), ("Importe", "n"), ("Al límite", "n")], [[d.s(w), num(n), (eur(e), round(e or 0)), num(k)] for w, n, e, k in b["minor_top"]], raw=(0,)), id="menores"))
    if b["over"]:
        rows = [[link(x["l"], x["t"]), d.s(x["w"], x.get("wn") or "") if x["w"] or x.get("wn") else "sin dato", (big_eur(x["est"]), round(x["est"])), (big_eur(x["fin"]), round(x["fin"])), (f"+{pct(100 * (x['fin'] / x['est'] - 1), 0)}", round(1000 * (x["fin"] / x["est"] - 1)))] for x in b["over"]]
        body.append(section("Contratos que pasaron del máximo anunciado", table(["Contrato", "Empresa", ("Máximo anunciado", "n"), ("Precio final", "n"), ("De más", "n")], rows, raw=(0, 1)), id="sobrecostes"))
    top = next((x for x in d.nat["over"]["rises"]["top"] if x["bnif"] == b["nif"] and x["at50"] >= 3), None)
    if top:
        body.append(section("Contratos que suben hasta el tope legal", prose(f"{num(top['at50'])} de sus {num(top['n'])} contratos de obra con subidas acabaron costando justo un 50 % más, el máximo que permite la ley: {big_eur(top['eur'])} añadidos. Es legal si cada cambio está justificado en su expediente.",
                                                                       f"[Cuántos llegan a ese tope en España](/{BASE}sobrecostes/#topes)"), id="topes"))
    if len(b["years"]) > 1:
        body.append(section("Cuánto adjudica cada año", columns([(str(y), e) for y, n, e in b["years"]], big_eur), f'<p class="note">Según la fecha de adjudicación, sin IVA. {d.last[:4]} llega hasta {fecha(d.last[:7])}.</p>', id="anos"))
    rel = []
    if b["ine"] in d.routes and name.lower().startswith(("ayuntamiento", "ajuntament", "concello")):
        rel.append(f"[Quién gobierna en {d.routes[b['ine']][0]}, cuánto cobra y cuánto debe]({d.routes[b['ine']][1]})")
    if b["ine"] in IN_DEPTH and rel:
        rel.insert(0, f"[Todos sus contratos, uno a uno]({IN_DEPTH[b['ine']]})")
    near = [x for x in d.buyers if x["level"] == b["level"] and x["region"] == b["region"] and x is not b]
    near = sorted(near, key=lambda x: abs((x["eur"] or 0) - (b["eur"] or 0)))[:8]
    body.append(section("Otros organismos parecidos", '<ul class="links">' + "".join(f"<li>{d.b(x['nif'], x['name'])}</li>" for x in near) + "</ul>", prose(" · ".join(rel + [f"[Todos los organismos](/{BASE}organismos/)"])), id="otros"))
    body.append(section("De dónde salen los datos", prose(src(d, *(("agregadas",) if b["regional"] else ("placsp", "menores"))) + f" [Descarga la tabla](/datos/contratos/organismos.csv)." + ("" if b["regional"] else f" NIF {b['nif']}.")), id="fuentes"))
    bits = [f"Adjudicó **{big_eur(b['eur'])}** en {num(b['lots'])} contratos {d.span}." if b["lots"] else f"Publicó **{num(b['minors'])} contratos menores** por {big_eur(b['minors_eur'])} {d.minor_span}."]
    bits.append(f"**{num(len(warn))} de {b['checked']} comprobaciones** se {'sale' if len(warn) == 1 else 'salen'} de lo normal: {join([w[1][0].lower() + w[1][1:] for w in warn])}." if warn else "Nada se sale de lo normal en las cinco comprobaciones." if b["checked"] == 5 else f"Nada se sale de lo normal en las {num(b['checked'])} comprobaciones con datos." if b["checked"] > 1 else "Hay muy pocos datos para compararlo con los demás." if not b["checked"] else "Nada se sale de lo normal en la única comprobación con datos.")
    short = b["short"]
    title = f"{name}: contratos públicos y empresas" if len(name) <= 48 else f"{short}: contratos"
    desc = (f"{short}: {big_eur(b['eur'])} adjudicados en {num(b['lots'])} contratos" + (f", {pct(single, 0)} con un solo candidato" if b["single_base"] >= MIN_LOTS else "") + ". Qué empresas ganan, los mayores contratos y los menores al límite.") if b["lots"] else f"{short}: {num(b['minors'])} contratos menores por {big_eur(b['minors_eur'])}, qué empresas los reciben y cuántos se quedan al borde del límite legal."
    url = f"{kit.SITE}/{BASE}organismo/{b['slug']}/"
    about = {"@type": "GovernmentOrganization", "name": name, **({"taxID": b["nif"]} if not b["regional"] else {})}
    ld = {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "inLanguage": "es-ES", "dateModified": d.read, "isPartOf": {"@id": f"{kit.SITE}/#website"}, "about": about}
    return Page(path=f"{BASE}organismo/{b['slug']}/", title=title, description=desc, h1=name, dek=" ".join(bits), eyebrow="Contratos públicos · " + (LEVEL_NAME[b["level"]] if b["level"] == "Estado" or not b["region"] else f"{LEVEL_NAME[b['level']]} · {b['region']}"),
                crumbs=[*crumbs(), ("Organismos", f"/{BASE}organismos/")], body="".join(body), ld=[ld], brand=False, cls="perfil")


def supplier(d: Data, s: dict, sector_name: dict) -> Page:
    name = s["name"]
    twin = s["slug"].endswith("-" + s["nif"].lower()) and s["short"] == name   # another supplier has the same name: the tax id tells them apart
    single = 100 * s["single_n"] / s["single_base"] if s["single_base"] else None
    exp = 100 * s["single_exp"] / s["single_base"] if s["single_base"] else None
    hit = s["single_base"] >= MIN_LOTS and over_expected(s["single_n"], s["single_exp"], s["single_base"], 1.2)
    tiles = [("Ganado en contratos", big_eur(s["eur"]), f"{num(s['lots'])} adjudicaciones {d.span}"), ("Organismos que la contratan", num(s["buyers"]), "administraciones y empresas públicas distintas"),
             ("Única candidata", pct(single, 0) if s["single_base"] >= 10 else "pocos datos", f"de sus {num(s['single_base'])} lotes en competición; lo normal en ventas iguales, {pct(exp, 0)}" if s["single_base"] >= 10 else "menos de 10 lotes en competición"),
             ("Contratos menores", num(s["minors"]), f"por {big_eur(s['minors_eur'])}, desde 2023" if s["minors"] else "ninguno desde 2023")]
    body = [stats(tiles)]
    facts = []
    if hit:
        facts.append(f"**Fue la única candidata mucho más de lo normal**: en {num(s['single_n'])} de {num(s['single_base'])} lotes. Vendiendo lo mismo, lo esperable serían {num(s['single_exp'])}.")
    if s["direct_n"]:
        facts.append(f"**{num(s['direct_n'])} {'contrato' if s['direct_n'] == 1 else 'contratos'} sin anuncio previo**, por {big_eur(s['direct_eur'])}" + (f": el {pct(100 * s['direct_eur'] / s['eur'], 0)} de lo que ganó." if s["eur"] and s["direct_eur"] else "."))
    if s["shared_n"]:
        facts.append(f"**{num(s['shared_n'])} {'contrato' if s['shared_n'] == 1 else 'contratos'} en unión temporal con otras empresas**, por {big_eur(s['shared_eur'])} para la unión entera. El organismo {'lo publicó' if s['shared_n'] == 1 else 'los publicó'} con el NIF de esta empresa. No {'suma' if s['shared_n'] == 1 else 'suman'} en su cifra: no se publica qué parte le toca.")
    if s["pairs_n"]:
        facts.append(f"**{num(s['pairs_n'])} {'vez' if s['pairs_n'] == 1 else 'veces'}** recibió en un mismo año tres o más contratos menores al límite del mismo organismo.")
    if s["over_n"]:
        facts.append(f"**{num(s['over_n'])} {'contrato suyo acabó' if s['over_n'] == 1 else 'contratos suyos acabaron'} costando más** del máximo que se anunció.")
    if s["sectors"]:
        facts.append("Trabaja sobre todo en " + join([sector_name.get(k, "otros") for k, n in s["sectors"][:3] if k]) + ".")
    if s["nif"] in d.group:
        key, whole = d.group[s["nif"]]
        facts.append(f"**Es del grupo {whole}.** [Cuánto suman sus empresas y qué más consta](/empresas/{key}/).")
    body.append(section("Lo más destacado", kit.bullets(facts), id="resumen"))
    if s["top"]:
        tot = s["eur"] or 1
        body.append(section(f"¿Quién contrata a {name}?" if len(name) < 60 else "¿Quién la contrata?", table(["Organismo", ("Contratos", "n"), ("Importe", "n"), ("Del total", "n")], [[d.b(k, nm) if k else esc(nm), num(n), (big_eur(e), round(e or 0)), pct(100 * (e or 0) / tot, 1)] for k, nm, n, e in s["top"]], raw=(0,)), id="organismos"))
    if s["big"]:
        body.append(section("Sus mayores contratos", contract_table(d, s["big"], "s"), id="contratos"))
    if s["pairs"]:
        rows = [[d.b(p["b"]), str(p["y"]), num(p["n"]), (eur(p["e"]), round(p["e"])), p["g"]] for p in s["pairs"]]
        body.append(section("Contratos repetidos justo bajo el límite", prose("Del mismo organismo y en el mismo año, tres o más contratos a menos de un 10 % del máximo legal."), table(["Organismo", "Año", ("Contratos", "n"), ("Suma", "n"), "Tipo"], rows, raw=(0,)), prose(f"[Todos los casos de España](/{BASE}contratos-repetidos/)"), id="repetidos"))
    if s["over"]:
        rows = [[link(x["l"], x["t"]), d.b(x["b"]), (big_eur(x["est"]), round(x["est"])), (big_eur(x["fin"]), round(x["fin"])), (f"+{pct(100 * (x['fin'] / x['est'] - 1), 0)}", round(1000 * (x["fin"] / x["est"] - 1)))] for x in s["over"]]
        body.append(section("Contratos que pasaron del máximo anunciado", table(["Contrato", "Organismo", ("Máximo anunciado", "n"), ("Precio final", "n"), ("De más", "n")], rows, raw=(0, 1)), id="sobrecostes"))
    if len(s["years"]) > 1:
        body.append(section("Cuánto gana cada año", columns([(str(y), e) for y, n, e in s["years"]], big_eur), f'<p class="note">Según la fecha de adjudicación, sin IVA. {d.last[:4]} llega hasta {fecha(d.last[:7])}.</p>', id="anos"))
    body.append(section("De dónde salen los datos", prose(src(d, "placsp", "agregadas", "menores") + f" [Descarga la tabla](/datos/contratos/empresas.csv). NIF {s['nif']}. Es lo adjudicado sin IVA, no lo cobrado; lo que ganan las uniones temporales (UTE) en las que participa va aparte y no suma aquí. [Todas las empresas](/{BASE}empresas/)."), id="fuentes"))
    short = s["short"] + (f" ({s['nif']})" if twin else "")
    title = f"{name}: contratos públicos ganados" if len(name) <= 48 and not twin else f"{short}: contratos"
    desc = f"{short} ganó {big_eur(s['eur'])} en {num(s['lots'])} contratos públicos de {num(s['buyers'])} organismos" + (f"; en el {pct(single, 0)} fue la única candidata" if s["single_base"] >= 10 else "") + ". Quién la contrata y sus mayores contratos."
    url = f"{kit.SITE}/{BASE}empresa/{s['slug']}/"
    ld = {"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "inLanguage": "es-ES", "dateModified": d.read, "isPartOf": {"@id": f"{kit.SITE}/#website"}, "about": {"@type": "Organization", "name": name, "taxID": s["nif"]}}
    return Page(path=f"{BASE}empresa/{s['slug']}/", title=title, description=desc, h1=name, eyebrow="Contratos públicos · empresas",
                dek=(f"Ganó **{big_eur(s['eur'])}** en {num(s['lots'])} contratos de {num(s['buyers'])} {'organismo' if s['buyers'] == 1 else 'organismos'} {d.span}." if s["lots"] else f"Recibió **{num(s['minors'])} contratos menores** por {big_eur(s['minors_eur'])} {d.minor_span}."),
                crumbs=[*crumbs(), ("Empresas", f"/{BASE}empresas/")], body="".join(body), ld=[ld], brand=False, cls="perfil")


def town_block(ctx, r: dict) -> str:
    """Contracts section of a town hall page. r: a row of the municipalities table."""
    data = ctx.data("contratos/ayuntamientos.json").get(r["ine"])
    if not data:
        return ""
    lots, money, base, single, minors, minors_eur, big, near, pairs, key = data
    paras = []
    if lots:
        paras.append(f"Adjudicó **{num(lots)} {'contrato' if lots == 1 else 'contratos'} por {big_eur(money)}** desde enero de 2024." + (f" El {pct(100 * single / base, 0)} de los que sacó a competición tuvo un solo candidato; en el conjunto de los ayuntamientos, el {pct(100 * ctx.data('contratos/nacional.json')['town_single'], 0)}." if base >= 20 else ""))
    if minors:
        paras.append(f"Dio **{num(minors)} {'contrato menor' if minors == 1 else 'contratos menores'}**, sin concurso, por {big_eur(minors_eur)} desde 2023; de los {num(big)} de 5.000 € o más, {num(near)} se {'quedó' if near == 1 else 'quedaron'} a menos de un 10 % del máximo legal." + (f" En {num(pairs)} {'ocasión' if pairs == 1 else 'ocasiones'} una misma empresa recibió tres o más de esos en un año." if pairs else ""))
    paras.append(f"[Sus contratos y las empresas que los ganan](/{BASE}organismo/{key}/)" if key else f"[Buscar contratos públicos](/{BASE})")
    return section(f"¿A quién contrata el Ayuntamiento de {r['municipio']}?", prose(*paras), id="contratos")


def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    n = d.nat
    f = d.pairs[0]
    return [{"big": num(n["near_top"]["last500"]), "text": f"contratos sin concurso se quedan a menos de 500 € del límite legal. Justo por encima hay {num(n['near_top']['next500'])}.", "href": f"/{BASE}contratos-menores/"},
            {"big": pct(100 * n["open_all"]["share"], 0), "text": "de las licitaciones tuvieron un solo candidato. Mira quién contrata y quién gana.", "href": f"/{BASE}sin-competencia/"},
            {"big": num(n["over"]["rises"]["points"][49]), "text": f"contratos de obra subieron de precio justo hasta el 50 %, el tope legal. {num(n['over']['rises']['points'][50])} lo pasaron por un punto.", "href": f"/{BASE}sobrecostes/"},
            {"big": num(f["al_limite"]), "text": f"contratos al límite dio {el(d.bn[f['bnif']][0])} a una sola empresa en {f['ejercicio']}.", "href": f"/{BASE}contratos-repetidos/"}]


def pages(ctx):
    d = Data(ctx)
    names = {r["div"]: r["name"] for r in d.nat["single_sector"] if r["div"]} | {r["div"]: r["name"] for r in d.nat["direct_sector"] if r["div"]}
    index = [[b["name"], f"{LEVEL_NAME[b['level']]}{' · ' + b['region'] if b['region'] else ''}", f"organismo/{b['slug']}", round((b["eur"] or 0) / 1e3), 0, 0] for b in d.buyers]
    index += [[s["name"], "Empresa", f"empresa/{s['slug']}", round((s["eur"] or 0) / 1e3), 0, 0] for s in d.suppliers]
    ctx.write(f"{BASE}indice.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    for make in (hub, competition, minor, splitting, direct, overruns, buyers_index, suppliers_index):
        yield make(d)
    for b in d.buyers:
        yield buyer(d, b)
    for s in d.suppliers:
        yield supplier(d, s, names)
