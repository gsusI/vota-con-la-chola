"""/lobbies/enmiendas-calcadas/: amendments that different parties sign with the same words, and one page per law.

Data: data/enmiendas.json, written by etl/integridad_es/enmiendas_publish.py from the official bulletins (BOCG).
"""
from __future__ import annotations

import kit
from kit import Page, bars, bullets, callout, dataset_ld, esc, fecha, figure, join, link, md, num, pct, prose, section, sources, stats, table

BASE = "lobbies/enmiendas-calcadas/"
PUBLISHED = "2026-12-23"
CRUMBS = [("Lobbies", "/lobbies/")]
RULES = "https://www.boe.es/buscar/act.php?id=BOE-A-1982-5196"
BOCG = "https://www.congreso.es/es/indice-de-publicaciones"
SRC = [("Boletín Oficial de las Cortes Generales, enmiendas al articulado", BOCG)]
MIN_LAW = 5       # repeated texts a law needs to get its own page
MIN_PARTY = 40    # amendments a party needs to enter the chart


class Data:
    def __init__(self, ctx) -> None:
        d = ctx.data("enmiendas.json")
        self.meta, self.texts, self.traces, self.pairs = d["meta"], d["texts"], d["traces"], d["pairs"]
        self.parties = [tuple(p) for p in d["parties"]]
        self.laws = [x for x in d["laws"] if x["texts"]]
        self.paged = [x for x in self.laws if x["texts"] >= MIN_LAW]
        self.path = {x["name"]: f"/{BASE}{x['slug']}/" for x in self.paged}
        self.period = f"{fecha(self.meta['first'][:7])} a {fecha(self.meta['last'][:7])}"

    def law(self, name: str) -> str:
        return link(self.path[name], name) if name in self.path else esc(name)


def signed(items: list[list]) -> str:
    """"PP (n.º 312), Junts (n.º 288) y PDeCAT (n.º 168 y 169)", every number linked to its page of the bulletin."""
    by: dict[str, list[str]] = {}
    for x in items:
        by.setdefault(x[0], []).append(link(x[2], num(x[1])))
    return join([f"{esc(who)} (n.º {join(ns)})" for who, ns in by.items()])


def text_rows(texts: list[dict], d: Data, with_law: bool) -> list[list]:
    rows = []
    for t in texts:
        cell = f"{esc(t['quote'])}<small>{signed(t['in'])}</small>"
        rows.append([*([d.law(t["law"])] if with_law else []), (join([esc(p) for p in t["parties"]]), len(t["parties"])), cell, (num(t["words"]), t["words"])])
    return rows


def limits(d: Data) -> str:
    m = d.meta
    return section("Qué dice este dato y qué no", bullets([
        "**No es ilegal.** Una asociación, un sindicato, una empresa o un gobierno autonómico pueden mandar un texto a los partidos, y a menudo es la manera de que una queja llegue a la ley. Lo que falta es saberlo.",
        "**No sabemos quién copió a quién.** Dos partidos pueden tener el mismo texto porque se lo mandó alguien de fuera, porque trabajaron juntos o porque uno lo tomó del otro. Solo damos un nombre cuando el propio texto lo dice.",
        f"**Solo contamos coincidencias claras.** Dos explicaciones son la misma si coincide al menos el 90 % de sus palabras en el mismo orden, y tienen 15 palabras o más. Las que solo dicen «Mejora técnica» quedan fuera. La mediana de los textos repetidos es de {num(m['median_words'])} palabras.",
        f"**No están todas las leyes.** Son las {num(m['laws'])} que llegaron al Pleno entre {d.period} con enmiendas votadas una a una o por bloques. Las que se cerraron en comisión no están.",
        "**Un porcentaje bajo no es más limpio.** El PP presentó miles de enmiendas a los Presupuestos, casi todas partida a partida, y eso baja su media. Además, quien reescribe el texto antes de presentarlo no sale aquí.",
    ]), id="limites")


def hub(d: Data) -> Page:
    m = d.meta
    top = d.texts[0]
    named = sum(t["who"][0].isupper() and "no se nombra" not in t["who"] and not t["who"].startswith("Una") for t in d.traces)
    share = 100 * m["copied"] / m["amendments"]
    tiles = stats([
        ("Textos que firman partidos distintos", num(m["texts"]), f"con la misma explicación, en {num(m['bulletins'])} boletines de enmiendas"),
        ("Enmiendas con un texto repetido", num(m["copied"]), f"el {pct(share)} de las {num(m['amendments'])} revisadas"),
        ("El más repetido", f"{len(top['parties'])} partidos", f"firman la misma enmienda a la {top['law']}"),
        ("Habla otra organización", num(len(d.traces)), f"textos en los que no habla el partido que firma; {num(named)} dan su nombre"),
    ])
    quotes = "".join(f'<blockquote class="quote"><p>«{esc(t["quote"])}…»</p></blockquote><p><strong>{esc(t["who"])}.</strong> La firma {signed(t["in"])}, {d.law(t["law"])}.{" " + esc(t["note"]) if t["note"] else ""}</p>' for t in d.traces)
    seen = section("Cuando en el texto habla otra organización",
                   prose("Cada enmienda lleva una explicación que se publica en el boletín del Congreso. En estas, quien habla no es el partido que firma. Son citas literales; el número lleva a la página del boletín."), quotes, id="autores")

    big = [x for x in d.laws if x["n"] >= 80 and x["copied"] >= 20]
    big.sort(key=lambda x: -x["copied"] / x["n"])
    first = big[0]
    by_law = figure("por-ley", f"En la {first['name']}, {num(100 * first['copied'] / first['n'])} de cada 100 enmiendas repiten el texto de otro partido",
                    bars([(x["name"], 100 * x["copied"] / x["n"], d.path.get(x["name"]), None, f"{num(x['copied'])} de {num(x['n'])}") for x in big], lambda v: pct(v, 0), ref=("Media de todas las leyes", share)),
                    dek="Porcentaje de las enmiendas de cada ley cuya explicación es la misma que la de otro partido. Leyes con 80 enmiendas o más y al menos 20 repetidas.",
                    source=f"[Boletín Oficial de las Cortes Generales]({BOCG}), enmiendas al articulado; descarga del 23 de diciembre de 2026",
                    table_html=table(["Ley", ("Enmiendas", "n"), ("Con texto repetido", "n"), ("Porcentaje", "n"), ("Textos", "n")],
                                     [[d.law(x["name"]), num(x["n"]), num(x["copied"]), (pct(100 * x["copied"] / x["n"]), round(1000 * x["copied"] / x["n"])), num(x["texts"])] for x in sorted(d.laws, key=lambda x: -x["copied"])], raw=(0,)))
    ps = sorted((p for p in d.parties if p[1] >= MIN_PARTY), key=lambda p: -p[2] / p[1])
    hi, pp, vox, psoe = ps[0], *(next(p for p in d.parties if p[0] == n) for n in ("PP", "Vox", "PSOE"))
    by_party = figure("por-partido", f"El {pct(100 * hi[2] / hi[1], 0)} de las enmiendas de {hi[0]} repite el texto de otro partido; en PP y Vox, menos del 2 %",
                      bars([(p[0], 100 * p[2] / p[1], None, None, f"{num(p[2])} de {num(p[1])}") for p in ps], lambda v: pct(v, 1 if v < 10 else 0)),
                      dek=f"Porcentaje de las enmiendas de cada partido con la misma explicación que la de otro. Partidos con {MIN_PARTY} enmiendas o más.",
                      source=f"[Boletín Oficial de las Cortes Generales]({BOCG}); descarga del 23 de diciembre de 2026",
                      notes=f"Los partidos pequeños tienen menos personal para redactar y presentan menos enmiendas propias. En los grandes pesan los Presupuestos de 2023, con miles de enmiendas de una línea. En número, PP firma {num(pp[2])} textos repetidos, Vox {num(vox[2])} y PSOE {num(psoe[2])}.",
                      table_html=table(["Partido", ("Enmiendas", "n"), ("Con texto repetido", "n"), ("Porcentaje", "n")], [[p[0], num(p[1]), num(p[2]), (pct(100 * p[2] / p[1]), round(1000 * p[2] / p[1]))] for p in sorted(d.parties, key=lambda p: -p[2])]))
    known = [p for p in d.pairs if p[3] is not None]
    far = [p for p in known if p[3] < 50]
    pairs = section("Quién comparte textos con quién",
                    prose(f"La pareja que más repite es {d.pairs[0][0]} y {d.pairs[0][1]}, con {num(d.pairs[0][2])} textos. "
                          f"También comparten partidos que casi nunca votan lo mismo: {join([f'{a} y {b} ({num(n)})' for a, b, n, _ in far[:4]])}."),
                    table(["Partidos", ("Textos en común", "n"), ("Votan igual", "n")], [[f"{a} y {b}", num(n), (pct(s, 0) if s is not None else "sin dato", s or 0)] for a, b, n, s in d.pairs[:40]],
                          limit_note=f"«Votan igual» es el porcentaje de las votaciones nominales del Pleno de {d.period} en que los dos hicieron lo mismo. Falta en los partidos cuyo voto propio no consta porque se sentaban en un grupo compartido. En el [fichero](/datos/#enmiendas) están todas las parejas."), id="parejas")
    many = [t for t in d.texts if len(t["parties"]) >= 4]
    cross = {tuple(sorted(p[:2])) for p in known if p[3] < 40}
    odd = [t for t in d.texts if any(tuple(sorted((a, b))) in cross for i, a in enumerate(t["parties"]) for b in t["parties"][i + 1:]) and len(t["parties"]) < 4]
    big_table = section(f"Los {num(len(many))} textos que firman cuatro partidos o más",
                        table(["Ley", "Partidos", "Explicación (empieza así) y enmiendas", ("Palabras", "n")], text_rows(many, d, True), raw=(0, 1, 2), filter_label="Filtra por ley, partido o tema"), id="cuatro-o-mas")
    odd_table = section("Textos que comparten partidos enfrentados", prose(f"Estos {num(len(odd))} los firman dos partidos que votan igual menos del 40 % de las veces."),
                        table(["Ley", "Partidos", "Explicación (empieza así) y enmiendas", ("Palabras", "n")], text_rows(odd, d, True), raw=(0, 1, 2)), id="enfrentados") if odd else ""
    laws = section("Ley por ley", prose("Cada página da todos los textos repetidos de esa ley, con los partidos que los firman y el enlace al boletín."),
                   '<ul class="links">' + "".join(f"<li>{link(d.path[x['name']], x['name'])} <small>{num(x['texts'])}</small></li>" for x in sorted(d.paged, key=lambda x: -x["texts"])) + "</ul>", id="leyes")
    why = section("Por qué no sabemos quién las escribe",
                  prose(f"El [Reglamento del Congreso]({RULES}) solo pide que la enmienda lleve la firma del grupo o del diputado. No obliga a decir si el texto viene de fuera. "
                        "En junio de 2025 empezó a tramitarse una reforma para crear un registro de grupos de interés del Congreso y dejar constancia de su participación en las leyes. Caducó en octubre de 2026, al disolverse las Cortes: [cómo votó cada partido](/lobbies/registro-estatal/).",
                        "A veces se sabe porque la propia organización lo cuenta. En marzo de 2022, [150 entidades sociales](https://www.eldiario.es/economia/bloque-investidura-salvo-psoe-respalda-enmiendas-ley-vivienda-150-organizaciones-sociales_1_8877766.html) anunciaron que varios partidos habían firmado sus enmiendas a la Ley de Vivienda."), id="autoria")
    faq_html, faq_ld = kit.faq([
        ("¿Qué es una enmienda?", "Una propuesta por escrito para cambiar, añadir o quitar algo en una ley que se está debatiendo. La presentan los grupos parlamentarios o los diputados, y se publica con su firma en el Boletín Oficial de las Cortes Generales."),
        ("¿Es legal que una enmienda la escriba una empresa o una asociación?", "Sí. El partido que la firma se hace responsable de ella. En España no hay obligación de decir quién la redactó."),
        ("¿Cómo sé que dos textos son el mismo?", "Comparamos las explicaciones palabra por palabra y en orden. Contamos las que coinciden al menos en un 90 %. Cada una enlaza a su página del boletín para que lo puedas ver."),
        ("¿Vota igual cada partido cuando el texto es el mismo?", "No siempre. En [Doble vara](/doble-vara/) están los casos en que un partido votó distinto el mismo texto según quién lo firmaba."),
    ])
    desc = f"{num(m['texts'])} textos de enmiendas del Congreso los firman partidos distintos con la misma explicación. En algunos habla una organización, no el partido. Con enlace al boletín."
    body = (tiles + seen + section("En qué leyes hay más", by_law, id="leyes-con-mas") + section("Qué partidos", by_party, id="partidos") + pairs + big_table + odd_table + laws + why + limits(d) + faq_html
            + section("Descargar los datos", prose(f"[Todas las enmiendas](/datos/enmiendas/enmiendas.csv) ({num(m['amendments'])}, con ley, número, firma y enlace) y [los textos repetidos](/datos/enmiendas/textos-repetidos.csv) (CSV). Qué significa cada columna, en [Datos](/datos/#enmiendas)."), id="descargas")
            + section("Fuentes", sources([("Boletín Oficial de las Cortes Generales, Congreso de los Diputados", BOCG, f"{num(m['bulletins'])} boletines con las enmiendas al articulado, en PDF; descarga del 23 de diciembre de 2026"),
                                          ("Votaciones del Pleno, datos abiertos del Congreso", "https://www.congreso.es/es/opendata/votaciones", f"voto de cada grupo, {d.period}"),
                                          ("Reglamento del Congreso, BOE", RULES, "artículos 109 y siguientes: cómo se presentan las enmiendas")]), id="fuentes"))
    return Page(path=BASE, title="Enmiendas calcadas: el mismo texto con firmas distintas", h1=f"Enmiendas calcadas: {num(m['texts'])} textos que firman partidos distintos", description=desc, crumb="Enmiendas calcadas",
                crumbs=CRUMBS, eyebrow="Quién escribe las leyes", dek=f"Hemos comparado {num(m['amendments'])} enmiendas presentadas en el Congreso. En {num(m['copied'])}, la explicación es la misma que la de otro partido: coincide al menos el 90 % de las palabras. El texto puede venir de fuera o haber pasado de uno a otro. El Congreso no publica quién lo escribió.",
                links=[("Cuando habla otro", "#autores"), ("Por leyes", "#leyes-con-mas"), ("Por partidos", "#partidos"), ("Partidos enfrentados", "#enfrentados")], body=body, published=PUBLISHED,
                ld=[faq_ld, dataset_ld(BASE, "Enmiendas del Congreso con el mismo texto firmadas por partidos distintos", desc, [("/datos/enmiendas/enmiendas.csv", "text/csv"), ("/datos/enmiendas/textos-repetidos.csv", "text/csv")], SRC,
                                       temporal=f"{m['first']}/{m['last']}", modified=PUBLISHED, keywords=["enmiendas", "Congreso de los Diputados", "lobbies", "BOCG", "leyes"])])


def law_page(x: dict, d: Data) -> Page:
    mine = [t for t in d.texts if x["name"] in t.get("laws", [t["law"]])]
    share = 100 * x["copied"] / x["n"]
    allp = sum(1 for p in x["parties"])
    top = max(x["parties"], key=lambda p: p[2])
    tiles = stats([
        ("Enmiendas presentadas", num(x["n"]), f"por {num(allp)} partidos"),
        ("Con un texto repetido", num(x["copied"]), f"el {pct(share)}"),
        ("Textos repetidos", num(x["texts"]), f"el más compartido lo firman {num(len(mine[0]['parties']))} partidos"),
        ("Votadas una a una en el Pleno", num(x["voted"]), f"{num(x['approved'])} aprobadas" if x["voted"] else "las demás se votaron por bloques o se resolvieron antes"),
    ])
    marks = [t for t in d.traces if t["law"] == x["name"]]
    seen = section("Quién habla en el texto", "".join(f'<blockquote class="quote"><p>«{esc(t["quote"])}…»</p></blockquote><p><strong>{esc(t["who"])}.</strong> La firma {signed(t["in"])}.</p>' for t in marks), id="autores") if marks else ""
    parties = section("Cuántas presentó cada partido", table(["Partido", ("Enmiendas", "n"), ("Con texto repetido", "n"), ("Porcentaje", "n")], [[p, num(n), num(c), (pct(100 * c / n), round(1000 * c / n))] for p, n, c in x["parties"]]), id="partidos")
    listed = section(f"{num(len(mine))} textos que firman partidos distintos", prose("La explicación de cada enmienda, tal como empieza en el boletín. Cada número lleva a su página."),
                     table(["Partidos", "Explicación (empieza así) y enmiendas", ("Palabras", "n")], text_rows(mine, d, False), raw=(0, 1), filter_label="Filtra por partido o tema"), id="textos")
    official = section("La ley y su boletín", bullets([*(md(t.rstrip(".")) for t in x["titles"][:2]), *(f"[Boletín {b}, enmiendas al articulado]({u})" for b, u in sorted(x["bulletins"].items()))]), id="boletin")
    names = join([p for p, _, c in sorted(x["parties"], key=lambda p: -p[2]) if c][:3])
    desc = f"{num(x['n'])} enmiendas a la {x['name']}: {num(x['texts'])} textos los firman partidos distintos con la misma explicación. Quién los presentó y enlace al boletín." if x["name"].startswith(("Ley", "Reforma", "Autoridad", "Agencia")) else f"{num(x['n'])} enmiendas ({x['name']}): {num(x['texts'])} textos los firman partidos distintos con la misma explicación. Quién los presentó y enlace al boletín."
    article = "a la " if x["name"].startswith(("Ley", "Reforma")) else "a los " if x["name"].startswith("Presupuestos") else "a: "
    return Page(path=f"{BASE}{x['slug']}/", title=f"Enmiendas {article}{x['name']}: textos repetidos", h1=f"Enmiendas {article}{x['name']}: {num(x['texts'])} textos con firmas distintas", description=desc, crumb=x["name"],
                crumbs=CRUMBS + [("Enmiendas calcadas", f"/{BASE}")], eyebrow="Enmiendas calcadas", dek=f"De las {num(x['n'])} enmiendas, {num(x['copied'])} llevan la misma explicación que la de otro partido. Los que más repiten son {names}.",
                body=tiles + seen + listed + parties + official + section("Cómo leerlo", prose(f"Repetir un texto es legal y no dice quién lo escribió. [Cómo lo comparamos y qué no se puede saber](/{BASE}#limites)."), id="como-leerlo"),
                published=PUBLISHED, ld=[])


def pages(ctx):
    d = Data(ctx)
    yield hub(d)
    for x in d.paged:
        yield law_page(x, d)


def highlight(ctx) -> list[dict]:
    m = Data(ctx).meta
    return [{"big": num(m["texts"]), "text": "textos de enmiendas los firman partidos distintos del Congreso con la misma explicación.", "href": f"/{BASE}"}]
