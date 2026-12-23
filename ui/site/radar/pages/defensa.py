"""/contratos-publicos/defensa/: the State's interest-free loans for weapons and military satellites.

Every figure comes from data/defensa.json, written by etl/integridad_es/defensa_build.py, which checks each loan against its royal
decree, its signed order, its entry in the grants database and its contract. The quotes were read in the official documents.

Rules of this page: observed facts and what official bodies say, never intent. What the free money costs is an estimate of ours and
says so. Officials who sign the orders are not named."""
from __future__ import annotations

import kit
from kit import SERIES, Page, bars, big_eur, bullets, columns, dataset_ld, esc, eur, fecha, figure, join, link, num, num1, pct, prose, section, sources, stats, table

BASE = "contratos-publicos/defensa/"
PUBLISHED = "2026-12-23"
CSV = "/datos/defensa/"
BOE = "https://www.boe.es/diario_boe/txt.php?id="
ACT = "https://www.boe.es/buscar/act.php?id="
BDNS = "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias"
PLACSP = "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"
TREASURY = "https://www.lamoncloa.gob.es/serviciosdeprensa/notasprensa/economia-comercio-empresa/Paginas/2026/211226-tesoro-demanda-estrategia.aspx"
COURT = ("https://www.poderjudicial.es/cgpj/es/Poder-Judicial/Tribunal-Supremo/Noticias-Judiciales/El-Tribunal-Supremo-desestima-la-medida-cautelar-solicitada-por-Santa-Barbara-Sistemas-para-suspender-"
         "los-prestamos-de-3-000-millones-a-la-UTE-Indra-Escribano")
AUDIT = BOE + "BOE-A-2017-7190"
SEPI = "https://www.sepi.es/es/sectores/empresas"
GDP = "https://ec.europa.eu/eurostat/databrowser/view/nama_10_gdp/default/table"
OUT, BACK = SERIES[0], SERIES[1]
FIRST, LAST = 2019, 2046
STYLE = (
    ".ln{list-style:none;margin:8px 0 0;padding:0;font-size:.88rem;line-height:1.3}"
    ".ln li{display:grid;grid-template-columns:minmax(0,21rem) minmax(0,1fr) 6rem;gap:0 18px;align-items:center;min-height:46px;padding:5px 0;border-bottom:1px solid var(--grid);margin:0!important}"
    ".ln small{display:block;color:var(--ink2);font-size:.78rem}.ln .nu{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}"
    ".ln .tr{position:relative;height:24px;background-image:" + ",".join(["linear-gradient(var(--line),var(--line))"] * 6) + ";background-position:" + ",".join(f"{100 * (y - 2019) / 28:.2f}% 0" for y in range(2020, 2046, 5)) + ";background-size:1px 100%;background-repeat:no-repeat}"
    ".ln .tr i{position:absolute;top:7px;height:10px;border-radius:3px;min-width:3px}.ln .tr s{position:absolute;top:0;height:24px;display:flex;align-items:center;text-decoration:none;font-size:.74rem;color:var(--ink2);white-space:nowrap}"
    ".ln .he{min-height:0;color:var(--ink2);font-size:.8rem;border-bottom:1px solid #b9c0bd}.ln .he .tr{height:18px;background-image:none}.ln .he .tr span{position:absolute;bottom:0}.ln .he .nu{font-weight:400}"
    ".ln .gr{display:block;min-height:0;padding:18px 0 6px;font-weight:600;border-bottom:1px solid #b9c0bd}"
    ".steps{counter-reset:s;list-style:none!important;padding:0!important}.steps li{counter-increment:s;position:relative;padding:0 0 0 2.4rem;margin:0 0 .8rem!important}.steps li:before{content:counter(s);position:absolute;left:0;top:.1rem;width:1.6rem;height:1.6rem;border-radius:50%;"
    "background:var(--ink);color:#fff;font:600 .85rem/1.6rem var(--sans);text-align:center}"
    "td small{display:block;color:var(--ink2)}"
    "@media(max-width:640px){.ln li{grid-template-columns:minmax(0,1fr) 5.4rem;gap:4px 10px;padding:9px 0}.ln .tr{grid-column:1/-1;order:3}.ln .he .nm{display:none}.ln .he .nu{display:none}}"
)


def meur(v: float) -> str:
    return num1(v / 1e6) if v < 1e8 else num(v / 1e6)


def left(year: float) -> float:
    return 100 * (year - FIRST) / (LAST + 1 - FIRST)


def timeline(rows: list[dict]) -> str:
    """One line per loan: when the State pays it out and when the company pays it back."""
    ticks = "".join(f'<span style="left:{left(y):.2f}%">{y}</span>' for y in range(FIRST + 1, LAST, 5))
    out = [f'<li class="he" aria-hidden="true"><span class="nm">Préstamo y quién lo recibe</span><span class="tr">{ticks}</span><span class="nu">Millones de euros</span></li>']
    span = lambda part: (min(map(int, part)), max(map(int, part)))                                                              # noqa: E731
    for title, group in rows:
        out.append(f'<li class="gr">{esc(title)}</li>')
        for r in group:
            a, b = span(r["out"])
            bar = f'<i style="left:{left(a):.2f}%;width:{left(b + 1) - left(a):.2f}%;background:{OUT}"></i>'
            tip = f"{r['name']}: se entrega {years(a, b)}"
            if r["back"]:
                c, e = span(r["back"])
                bar += f'<i style="left:{left(max(c, b + 1) if c <= b < e else c):.2f}%;width:{left(e + 1) - left(max(c, b + 1) if c <= b < e else c):.2f}%;background:{BACK}{";top:17px;height:5px" if c <= b and e <= b else ""}"></i>'
                tip += f"; se devuelve {years(c, e)}"
            else:
                bar += f'<s style="left:{left(b + 1) + 1.2:.2f}%">devolución sin publicar</s>'
                tip += "; el calendario de devolución no está publicado"
            out.append(f'<li id="{esc(r["id"])}"><span class="nm">{esc(r["name"])}<small>{esc(r["who"])}. {esc(r["what"])}</small></span><span class="tr" role="img" aria-label="{esc(tip)}" data-tip="{esc(tip)}">{bar}</span><span class="nu">{meur(r["eur"])}</span></li>')
    return kit.legend([("El Estado entrega el dinero", OUT), ("La empresa lo devuelve", BACK)]) + f'<ul class="ln">{"".join(out)}</ul>'


def years(a: int, b: int) -> str:
    return f"en {a}" if a == b else f"de {a} a {b}"


def shorter(text: str) -> str:
    return text.split(" (")[0]


def pages(ctx):
    d = ctx.data("defensa.json")
    names = ctx.data("contratos/nombres.json")["s"]
    t, deals, loans, day = d["total"], d["deals"], d["loans"], fecha(d["read"])
    firm = lambda nif, name: link(f"/contratos-publicos/empresa/{names[nif][1]}/", name) if nif in names and names[nif][1] else esc(name)      # noqa: E731
    flows = [(str(y), o, b) for y, o, b in d["flows"]]
    now = [f for f in d["flows"] if f[0] <= 2026]
    out_now, back_now = sum(f[1] for f in now), sum(f[2] for f in now)
    busiest, payback = max(d["flows"], key=lambda f: f[1]), max(d["flows"], key=lambda f: f[2])
    share_gdp = 100 * t["new_eur"] / 1e6 / d["gdp"]["2025"]
    g = d["groups"]
    group = lambda k: sum(g[k][x][1] for x in ("own", "union"))                                                                                # noqa: E731
    navantia = next(f for f in d["firms"] if f["name"] == "Navantia")
    indra_ute = next(f for f in d["firms"] if f["name"] == "UTE Indra – EM&E")
    y25 = next(r for r in d["awards"] if r[0] == 2025)
    y24 = next(r for r in d["awards"] if r[0] == 2024)
    older = [r for r in loans if r["decree"][1] < "2025"]
    dark = [r for r in older if r["decree"][1] >= "2022"]
    signed25 = [r for r in loans if r["call"] and r["call"]["order"] < "2026"]
    signed26 = [r for r in loans if r["call"] and r["call"]["order"] >= "2026"]
    moved = [r for r in loans if r["changed"] and r["id"] in ("euromale", "tigre")]
    pnt = [r for r in loans if not r["back"]]
    first = next(r for r in loans if r["id"] == "spainsat-ng")
    if any(int(y) <= 2026 for r in loans if r is not first for y in r["back"]):
        raise ValueError("defensa: another loan is being repaid; the first answer of the questions says there is one")

    how = section("Cómo funciona", prose(
        "Defensa encarga un sistema de armas y lo paga cuando lo recibe, años después. Mientras tanto, Industria adelanta parte del dinero a la empresa que lo fabrica. La empresa lo devuelve a medida que Defensa le paga."),
        '<ol class="steps">' + "".join(f"<li>{kit.md(x)}</li>" for x in (
            "**Un real decreto nombra a la empresa.** Se le da el préstamo directamente, sin convocatoria. Casi todos los decretos dan el mismo motivo: Defensa la considera «capaz de proveer la alternativa óptima».",
            "**Industria firma la orden** con el calendario de entregas y devoluciones. Interés: «0 %, fijo y no revisable». Sin garantías si el contrato con Defensa ya está firmado.",
            "**Defensa adjudica el contrato** a esa misma empresa.",
            "**La devolución se descuenta** de lo que Defensa le va pagando. Según las órdenes, la empresa devuelve «sin la necesidad» de «efectuar el correspondiente ingreso en el Tesoro Público».")) + "</ol>",
        prose(f"El sistema viene de 1996. El Tribunal de Cuentas [lo describió en 2017]({AUDIT}): se buscaban fórmulas que «permitiesen diferir largo tiempo el pago de esas adquisiciones» y las empresas empiezan el trabajo «sin coste financiero alguno». El Gobierno lo enmarca ahora en su plan industrial de seguridad y defensa de abril de 2025.", ), id="como-funciona")

    chart = figure("entregas-y-devoluciones", f"Hasta 2026 el Estado entrega {num(out_now / 1e6)} millones y recupera {num(back_now / 1e6)}",
                   kit.mirror(flows, "El Estado entrega", "Las empresas devuelven", lambda v: f"{num(v / 1e6)} M€", colors=(OUT, BACK), every=3),
                   dek=f"Millones de euros al año, según los calendarios de los decretos y las órdenes. El año de más entregas es {busiest[0]}; el de más devoluciones, {payback[0]}.",
                   source=f"[BOE]({BOE}{loans[0]['changed'][2].split('=')[-1]}) y órdenes de concesión en la [base de subvenciones]({BDNS}), consultados el {day}.",
                   notes=f"Faltan las devoluciones de {num(t['no_back'])} préstamos de 2026 ({num(t['no_back_eur'] / 1e6)} millones): su calendario no está publicado. Los del dron europeo y el helicóptero Tigre son los de 2022; el nuevo tampoco se ha publicado.",
                   table_html=table(["Año", ("El Estado entrega (M€)", "n"), ("Las empresas devuelven (M€)", "n")], [[y, num1(o / 1e6), num1(b / 1e6)] for y, o, b in flows], sort=False))

    who_rows = [(f["name"], f["eur"], None, SERIES[2] if f["union"] else OUT, f["members"] if f["union"] else (f"{num(f['n'])} préstamos" if f["n"] > 1 else "Un préstamo")) for f in d["firms"]]
    who = section("Quién recibe el dinero",
                  prose(f"Dos grupos y una empresa pública están en casi todo. **Indra** recibe {num(g['indra']['own'][1] / 1e6)} millones a través de empresas que controla (Hisdesat, TESS Defence y Sistemas Aéreos Autónomos incluidas) y participa en uniones que reciben otros {num(g['indra']['union'][1] / 1e6)}. "
                        f"**Airbus**, {num(g['airbus']['own'][1] / 1e6)} millones y {num(g['airbus']['union'][1] / 1e6)} en uniones y consorcios. **Navantia**, {num(navantia['eur'] / 1e6)}.",
                        f"El Estado presta, compra y además es accionista: Navantia es pública, y la [SEPI]({SEPI}) tiene el {pct(d['state']['indra'], 0)} de Indra y el {pct(d['state']['airbus'], 0)} de Airbus. Hisdesat es de Indra desde diciembre de 2025: {num(sum(r['eur'] for r in loans if r['firm'] == 'hisdesat' and r['decree'][1] < '2026') / 1e6)} de sus {num(sum(r['eur'] for r in loans if r['firm'] == 'hisdesat') / 1e6)} millones son anteriores."),
                  figure("beneficiarios", f"Una unión de Indra y Escribano recibe {num(indra_ute['eur'] / 1e6)} millones en cinco préstamos", kit.legend([("Una empresa", OUT), ("Unión o consorcio de varias", SERIES[2])]) + bars(who_rows, lambda v: f"{num(v / 1e6)} M€"),
                         dek=f"Millones de euros prestados sin intereses desde 2019, por beneficiario.", source=f"Reales decretos en el [BOE]({BOE}{loans[-1]['decree'][3].split('=')[-1]}), consultados el {day}.", notes="Lo de las uniones va entero: los documentos no dicen cuánto toca a cada empresa.",
                         table_html=table(["Beneficiario", ("Empresas", "w"), ("Préstamos", "n"), ("Millones de euros", "n")], [[f["name"], f["members"], num(f["n"]), num1(f["eur"] / 1e6)] for f in d["firms"]])), id="quien-recibe")

    with_deal = sorted((r for r in loans if r["contract"]), key=lambda r: (-r["contract"]["eur"], r["id"]))
    deal_rows = [[f'{esc(shorter(r["name"]))}<small>{firm(r["nif"], r["who"])}</small>', (link(r["contract"]["url"], num1(r["contract"]["eur"] / 1e6)), r["contract"]["eur"]), (num1(r["eur"] / 1e6), r["eur"]), pct(100 * r["eur"] / r["contract"]["eur"], 0),
                  (link(r["decree"][3], fecha(r["decree"][1])), r["decree"][1]), (link(r["call"]["doc"], fecha(r["call"]["order"])), r["call"]["order"]), (fecha(r["contract"]["date"]), r["contract"]["date"])] for r in with_deal]
    order = section("Primero el préstamo, después el contrato",
                    prose(f"De los {num(t['y25'])} préstamos de 2025 hemos encontrado el contrato de **{num(deals['n'])}**. Suman {num(deals['eur'] / 1e6)} millones y todos se adjudicaron en diciembre de 2025, entre uno y tres meses después de que los decretos nombraran a las empresas. **Todos recibieron una sola oferta** y todos se negociaron sin anuncio previo.",
                          f"En {num(deals['before'])} de los {num(deals['n'])}, la orden que concede el préstamo se firmó antes de la fecha de adjudicación. El préstamo cubre, de media, el {pct(100 * deals['loans'] / deals['eur'], 0)} del precio.",
                          f"La ley lo permite. Los decretos se apoyan en el artículo 346 del Tratado de la Unión Europea, que deja a cada país proteger su industria de defensa, y en el [artículo 22.2.c]({ACT}BOE-A-2003-20977#a22) de la Ley de Subvenciones, que admite ayudas sin convocatoria por razones de interés público."),
                    table([("Programa", "w"), ("Contrato (M€)", "n"), ("Préstamo (M€)", "n"), ("Parte prestada", "n"), ("Decreto", "nw"), ("Orden del préstamo", "nw"), ("Adjudicación", "nw")], deal_rows, raw=(0, 1, 4, 5), caption="Contratos de Defensa con préstamo de Industria. El importe lleva al expediente; las fechas, al decreto y a la orden firmada."),
                    prose(f"Los otros {num(t['y25'] - deals['n'])} de 2025 no los hemos encontrado en la Plataforma de Contratación: los cinco de Navantia, los satélites PAZ 2, el vehículo de apoyo de cadenas y el sistema antidrones. Los de 2026 aún no aparecen: los datos llegan hasta el 30 de noviembre."),
                    figure("compras-defensa", f"En 2025 Defensa adjudicó {num(y25[2] / 1e6)} millones; el {pct(100 * y25[4] / y25[2], 0)}, con una sola oferta", columns([(str(y) + (" (nov.)" if y == 2026 else ""), e) for y, _, e, _, _ in d["awards"]], lambda v: f"{num(v / 1e6)} M€"),
                           dek="Contratos adjudicados cada año por el Ministerio de Defensa y sus organismos, sin acuerdos marco y sin IVA.", source=f"[Datos abiertos de contratación]({PLACSP}), Ministerio de Hacienda.",
                           notes=f"En 2024 fueron {num(y24[2] / 1e6)} millones, y el {pct(100 * y24[4] / y24[2], 0)} tuvo una sola oferta.",
                           table_html=table(["Año", ("Contratos y lotes", "n"), ("Millones de euros", "n"), ("Sin publicidad previa", "n"), ("Con una sola oferta", "n")], [[str(y), num(n), num(e / 1e6), pct(100 * x / e, 0), pct(100 * o / e, 0)] for y, n, e, x, o in d["awards"]], sort=False)), id="contratos")

    price = section("Lo que cuesta prestar sin intereses",
                    prose(f"El Estado se endeuda para tener ese dinero. Su deuda nueva le costó de media un {num(d['rates']['2025'], 2)} % en 2025 y un {num(d['rates']['2026'], 2)} % en 2026, [según el Tesoro]({TREASURY}). Los {num(t['est'])} préstamos desde 2025 con calendario publicado suman {num(t['est_eur'] / 1e6)} millones, y cada euro pasa prestado {num1(t['est_years'])} años de media.",
                          f"**Con esas cifras, los intereses rondan los {num(round(t['cost'] / 1e6, -1))} millones de euros.** Es una estimación nuestra, no un dato oficial. Los contratos pueden tener ya descontado que la empresa cobra por adelantado; los documentos no lo dicen.",
                          f"No siempre fue gratis: en 2011, el [mismo tipo de préstamo a Hisdesat]({d['old']['url']}) llevaba un {num(d['old']['rate'], 2)} % de interés."), id="coste")

    gap = section("Lo que falta por publicar",
                  prose(f"Los decretos dicen que cada préstamo «será objeto de publicidad» en la Base de Datos Nacional de Subvenciones. El [real decreto que la regula]({ACT}BOE-A-2019-4671#a7) admite no publicar una concesión que dañe la defensa nacional, pero exige que la convocatoria lo diga. Ninguna de las {num(t['calls'])} fichas ni de sus órdenes lo dice. El {day} encontramos esto:"),
                  bullets([
                      f"**{num(len(signed25))} préstamos de 2025, sin concesión.** Está la ficha y está la orden firmada, pero el apartado de concesiones sale vacío un año después. Quien busque por el nombre de Indra, Navantia o Airbus no los encuentra. Los {num(len(signed26))} de diciembre de 2026 tampoco la tienen, aunque siguen en plazo.",
                      f"**{num(len(dark))} préstamos de 2022 y 2023, sin ficha.** Son {num(sum(r['eur'] for r in dark) / 1e6)} millones: {join([shorter(r['name']) if r['id'] != 'halcon' else 'los Eurofighter Halcón' for r in dark if r['id'] not in ('ef-2000',)])} y los EF-2000. No aparecen en la base, aunque sus decretos lo ordenan.",
                      f"**{num(len(moved))} calendarios de devolución que salen del BOE.** En noviembre de 2026 el Gobierno aplazó las entregas del [dron europeo]({moved[0]['changed'][2]}) y del [Tigre]({moved[1]['changed'][2]}), y dejó la devolución para una orden que no está publicada.",
                      f"**{num(len(pnt))} préstamos de noviembre de 2026, sin orden.** Son {num(sum(r['eur'] for r in pnt) / 1e6)} millones y aún no se sabe cuándo se devuelven.",
                  ]), id="sin-publicar")

    said = section("Qué han dicho los tribunales",
                   bullets([
                       f"**Tribunal de Cuentas, 2017.** Como los pagos no estaban en el presupuesto, desde 2012 se cubrían cada año con créditos extraordinarios. El informe lo llama «una situación presupuestaria estructural en defecto de una presupuestación realista». [Informe 1.155, página 51958 del BOE]({AUDIT}).",
                       f"**Tribunal Constitucional, 2016.** Anuló dos de esos créditos: el de [2014]({BOE}BOE-A-2016-7733), de 884 millones, y el de [2015]({BOE}BOE-A-2016-10667), de 856. Pagar estos programas es una obligación «previsible y programable», así que no cabía hacerlo con un decreto ley de urgencia.",
                       f"**Tribunal Supremo, 2026.** Santa Bárbara recurrió los préstamos para los obuses, 3.002 millones a la unión de Indra y Escribano. El Supremo [no los suspendió]({COURT}): el daño que alegaba la empresa era «una mera alegación carente de prueba». Queda por decidir el fondo.",
                   ]), id="tribunales")

    split = [("Desde septiembre de 2025", [r for r in loans if r["decree"][1] >= "2025"]), ("De 2019 a 2023", older)]
    split = [(name, sorted(rows, key=lambda r: (-r["eur"], r["id"]))) for name, rows in split]
    cell = lambda r: link(r["contract"]["url"], num1(r["contract"]["eur"] / 1e6)) if r["contract"] else "—"                                       # noqa: E731
    full = [[esc(r["name"]), firm(r["nif"], r["who"]) + (f"<small>{esc(r['members'])}</small>" if r["members"] else ""), (num1(r["eur"] / 1e6), r["eur"]), (link(r["decree"][3], r["decree"][0]), r["decree"][1]), link(r["call"]["doc"], fecha(r["call"]["order"])) if r["call"] else "—", (cell(r), r["contract"]["eur"] if r["contract"] else 0),
             f"{min(r['out'])}-{max(r['out'])}", f"{min(r['back'])}-{max(r['back'])}" if r["back"] else "Sin publicar"] for r in sorted(loans, key=lambda r: (-r["eur"], r["id"]))]
    every = section(f"Los {num(t['n'])} préstamos, uno por uno",
                    figure("todos", f"El mayor, de {num(loans[[r['id'] for r in loans].index('ef-2000-halcon')]['eur'] / 1e6)} millones, es para los Eurofighter y aún no tiene calendario de devolución", timeline(split), dek="Cuándo entrega el Estado cada préstamo y cuándo lo devuelve la empresa.",
                           source=f"Reales decretos del BOE y órdenes de concesión, consultados el {day}."),
                    table([("Programa", "w"), ("Quién lo recibe", "w"), ("Préstamo (M€)", "n"), ("Real decreto", "nw"), ("Orden", "nw"), ("Contrato (M€)", "n"), ("Entrega", "nw"), ("Devolución", "nw")], full, raw=(0, 1, 3, 4, 5), filter_label="Busca un programa o una empresa", caption="Todos los préstamos al 0 % desde 2019, con sus documentos."), id="prestamos")

    qs, ld = kit.faq([
        ("¿Las empresas han devuelto algún préstamo?", f"Uno. Según el último calendario, Hisdesat devuelve hasta 2026 {num(back_now / 1e6)} de los {num(first['eur'] / 1e6)} millones del SPAINSAT NG. La mayor parte vino del seguro del satélite que se perdió. Los demás empiezan a devolverse a partir de 2027."),
        ("¿Es legal prestar sin convocatoria?", "Sí. La Ley de Subvenciones lo admite por razones de interés público y el Tratado de la Unión Europea deja a cada país proteger su industria de defensa. El Supremo estudia un recurso contra los préstamos de los obuses."),
        ("¿Es dinero regalado?", "No: se devuelve. Lo que el Estado no cobra son los intereses. La devolución se descuenta de lo que Defensa paga por el contrato, así que las dos partes de la operación salen del presupuesto público."),
        ("¿Por qué presta Industria y no paga Defensa?", "Porque así el gasto de Defensa se reparte en los años en que recibe el material. El Tribunal de Cuentas lo describió como una forma de aplazar el pago sin subir de golpe el presupuesto de Defensa."),
    ])
    limits = section("Qué no dicen estos datos", bullets([
        "Los calendarios son los previstos. No hay un registro público de lo entregado y lo devuelto cada año.",
        "No encontrar un contrato no quiere decir que no exista: puede estar en otra oficina de Defensa o sin publicar.",
        "Una sola oferta es lo normal cuando solo se invita a una empresa. El dato no dice si el precio es alto.",
        "No comparamos con otros países: no hay una estadística europea de préstamos de este tipo.",
        f"Quedan fuera los préstamos para aviones civiles y los anteriores a 2019.",
    ]))
    origin = section("De dónde salen los datos", sources([
        ("BOE", "https://www.boe.es/buscar/boe.php", f"{num(t['new_decrees'] + 5)} reales decretos de concesión y sus cambios"), ("Base de Datos Nacional de Subvenciones", BDNS, f"{num(t['calls'])} fichas con sus órdenes firmadas"), ("Plataforma de Contratación del Sector Público", PLACSP, "contratos del Ministerio de Defensa"),
        ("Tesoro Público", TREASURY, "coste medio de la deuda nueva"), ("Eurostat", GDP, "PIB de España"), ("SEPI", SEPI, "participaciones del Estado")]),
        prose(f"Descarga [los {num(t['n'])} préstamos]({CSV}prestamos.csv), [el calendario año a año]({CSV}calendario.csv) y [los contratos de Defensa por año]({CSV}contratos-defensa.csv). Qué significa cada columna, en [datos abiertos](/datos/#defensa)."), id="fuentes")
    p = Page(path=BASE, title="Préstamos al 0 % para armamento: 29.605 millones, uno por uno".replace("29.605", num(t["eur"] / 1e6)),
             description=f"El Estado ha concedido {num(t['n'])} préstamos sin intereses a Indra, Navantia, Airbus y otras desde 2019. Quién recibe cada uno, cuándo lo devuelve, su contrato y lo que falta por publicar.",
             h1=f"{num(t['eur'] / 1e6)} millones prestados sin intereses para armamento y satélites militares",
             dek=f"Industria adelanta el dinero a las empresas; lo devuelven cuando Defensa les paga. {num(t['new'])} de los {num(t['n'])} préstamos son de los últimos dieciséis meses. Aquí está cada uno, con su decreto y, cuando se han publicado, su orden y su contrato.",
             eyebrow="Contratos públicos", crumbs=[("Contratos públicos", "/contratos-publicos/")], crumb="Préstamos para armamento", card=(f"{num(t['eur'] / 1e6)} M€", "prestados al 0 % para armamento y satélites militares"), kind="article", published=PUBLISHED, modified=max(PUBLISHED, d["read"]), style=STYLE,
             body="".join([stats([("Prestado desde 2019", big_eur(t["eur"]), f"{num(t['n'])} préstamos al 0 %"), ("Desde septiembre de 2025", big_eur(t["new_eur"]), f"{num(t['new'])} préstamos, el {num1(share_gdp)} % del PIB de 2025"),
                                  ("Con una sola oferta", f"{num(deals['one'])} de {num(deals['n'])}", "contratos de Defensa encontrados"), ("Concesiones publicadas", "0", f"en las {num(t['calls'])} fichas de la base de subvenciones")]),
                           how, section("Cuándo sale el dinero y cuándo vuelve", chart, id="calendario"), who, order, price, gap, said, every, qs, limits, origin]))
    p.ld = [kit.article_ld(p), ld, dataset_ld(BASE, "Préstamos sin intereses del Estado para armamento y satélites militares", f"Los {num(t['n'])} préstamos al 0 % concedidos desde 2019, con sus calendarios, órdenes y contratos.",
                                              [(f"{CSV}{x}.csv", "text/csv") for x in ("prestamos", "calendario", "contratos-defensa")], [("Boletín Oficial del Estado", "https://www.boe.es/"), ("Base de Datos Nacional de Subvenciones", BDNS)], f"2019-03-29/{d['read']}", d["read"])]
    yield p


def highlight(ctx) -> list[dict]:
    t = ctx.data("defensa.json")["total"]
    return [{"big": big_eur(t["eur"]), "text": f"prestados sin intereses a las empresas que fabrican armas y satélites para el Estado, en {num(t['n'])} préstamos desde 2019.", "href": f"/{BASE}"}]
