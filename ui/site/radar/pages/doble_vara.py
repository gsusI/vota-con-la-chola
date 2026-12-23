"""/doble-vara/: do parties vote on the text or on who signs it?

Data: data/doble_vara.json, written by etl/integridad_es/doble_vara_publish.py from the bulletins (BOCG) and the roll-call
votes. A case is here only after comparing the printed pages of the bulletin, strikethrough included.
"""
from __future__ import annotations

import kit
from kit import Page, bullets, callout, dataset_ld, esc, fecha, figure, heat, join, link, num, pct, prose, section, sources, stats, table

BASE = "doble-vara/"
PUBLISHED = "2026-12-23"
BOCG = "https://www.congreso.es/es/indice-de-publicaciones"
VOTES = "https://www.congreso.es/es/opendata/votaciones"
ORDER = ["Sumar", "Podemos", "EH Bildu", "BNG", "ERC", "PSOE", "PNV", "Junts", "PP", "Vox"]
FULL = ORDER[:7] + ["Junts", "Coalición Canaria", "PP", "UPN", "Vox"]
WORD = {"S": "a favor", "N": "en contra", "A": "abstención"}
REASON = {"cambia": "El texto cambia algo que importa", "ya_estaba": "El texto ya estaba en la ley que se votaba", "sin_comprobar": "No se pudo comprobar qué decía la ley que se votaba"}


class Data:
    def __init__(self, ctx) -> None:
        d = ctx.data("doble_vara.json")
        self.meta, self.cases, self.requests, self.met, self.discarded = d["meta"], d["cases"], d["requests"], d["met"], d["discarded"]
        self.support = {(r["party"], r["signer"]): r for r in d["support"]}
        self.own = {(r["party"], r["signer"]): r for r in d["own"]}
        self.period = f"{fecha(self.meta['first'][:7])} a {fecha(self.meta['last'][:7])}"

    def yes(self, party: str, signer: str) -> float:
        r = self.support[(party, signer)]
        return 100 * r["yes"] / r["n"]


def who_voted(by: dict[str, str], code: str) -> str:
    names = [p for p in FULL if by.get(p) == code]
    return join([esc(n) for n in names]) if names else "nadie"


def case(c: dict) -> str:
    rows = []
    for a in c["amendments"]:
        v = a["vote"]
        name = f"<strong>{esc(join(a['by']))}</strong><small>{link(a['url'], 'enmienda ' + num(a['n']))}</small>"
        if not v:
            rows.append([name, "No se votó sola", "", "", ""])
            continue
        result = "Aprobada" if v["approved"] else "Rechazada"
        rows.append([name, f"{link(v['url'], fecha(v['date']))}<small>{result}, {num(v['yes'])} a {num(v['no'])}</small>", who_voted(v["by"], "S"), who_voted(v["by"], "N"), who_voted(v["by"], "A")])
    t = table(["Quién firma", "Votación", "A favor", "En contra", "Abstención"], rows, raw=(0, 1, 2, 3, 4), sort=False)
    return (f'<section id="{c["id"]}"><h3>{esc(c["title"])}</h3>' + prose(f"{c['asks']} ({' y '.join(c['laws'])})") + f'<blockquote class="quote"><p>«{esc(c["quote"])}»</p></blockquote>'
            + bullets([ch["text"] + "." for ch in c["changes"]]) + (prose(c["note"]) if c["note"] else "") + t + "</section>")


def request(r: dict) -> str:
    rows = [[f"<strong>{esc(i['by'])}</strong><small>{link(i['url'], i['source'])}</small>", f"«{esc(i['text'])}»", f"{link(i['vote']['url'], fecha(i['vote']['date']))}<small>{num(i['vote']['yes'])} a {num(i['vote']['no'])}</small>",
             who_voted(i["vote"]["by"], "S"), who_voted(i["vote"]["by"], "N"), who_voted(i["vote"]["by"], "A")] for i in r["items"]]
    changed = join([f"{p} ({WORD[a]}, luego {WORD[b]})" for p, a, b in r["changes"]])
    return f"<h3>{esc(r['title'])}</h3>" + prose(f"Cambian de voto: {changed}." + (f" {r['note']}" if r["note"] else "")) + table(["Quién firma", "Qué pide, literal", "Votación", "A favor", "En contra", "Abstención"], rows, raw=(0, 1, 2, 3, 4, 5), sort=False)


def page(d: Data) -> Page:
    m = d.meta
    none = [p for p in ORDER if p not in ("Vox", "PP") and d.support[(p, "Vox")]["yes"] == 0]
    vox_n = max(r["n"] for (p, s), r in d.support.items() if s == "Vox")
    met, against = m["same_text_met"], m["same_text_no"] + m["same_text_abst"]
    changed = {ch["party"] for c in d.cases for ch in c["changes"]}
    tiles = stats([
        ("Mismo texto, otro voto", f"{num(len(d.cases))} casos", f"{num(len(changed))} partidos cambiaron su voto según quién firmaba"),
        ("Su propio texto, firmado por otro", f"{num(against)} de {num(met)}", "veces no lo apoyaron: votaron en contra o se abstuvieron"),
        ("Propuestas de Vox que apoyó el PSOE", f"{num(d.support[('PSOE', 'Vox')]['yes'])} de {num(d.support[('PSOE', 'Vox')]['n'])}", "igual que ERC, PNV, Junts, EH Bildu, Podemos y BNG"),
        ("Propuestas del PSOE que apoyó Vox", f"{num(d.support[('Vox', 'PSOE')]['yes'])} de {num(d.support[('Vox', 'PSOE')]['n'])}", f"el PP apoyó {num(d.support[('PP', 'PSOE')]['yes'])}"),
    ])
    vox_zero = [p for p in ORDER if p != "Vox" and (r := d.support.get(("Vox", p))) and r["yes"] == 0]
    cells = {}
    for p in ORDER:
        for s in ORDER:
            r = d.support.get((p, s))
            if r and r["n"] >= 15:
                cells[(p, s)] = (100 * r["yes"] / r["n"], f"{p} ante {num(r['n'])} propuestas de {s}: {num(r['yes'])} a favor, {num(r['no'])} en contra y {num(r['abst'])} abstenciones")
    fig = figure("quien-firma", f"{num(len(none))} partidos no apoyaron ninguna propuesta de Vox; el PP apoyó el {pct(d.yes('PP', 'Vox'), 0)}",
                 heat(ORDER, ORDER, cells, corner="Vota ↓ · Firma →"),
                 dek="Cada fila es el partido que vota y cada columna, el que firma la propuesta. El número es el porcentaje de votos a favor: cuanto más azul, más apoyo.",
                 source=f"[Votaciones nominales del Pleno, Congreso de los Diputados]({VOTES}), {d.period}; descarga del 13 de octubre de 2026",
                 notes=f"Cuentan {num(m['motions'])} votaciones de mociones, proposiciones no de ley y admisiones a trámite de leyes con un solo partido firmante; cada punto votado por separado cuenta uno. El voto de cada partido es el de la mayoría de sus diputados. La raya marca las propuestas propias.",
                 table_html=table(["Vota", "Firma", ("Votaciones", "n"), ("A favor", "n"), ("En contra", "n"), ("Abstención", "n"), ("% a favor", "n")],
                                  [[r["party"], r["signer"], num(r["n"]), num(r["yes"]), num(r["no"]), num(r["abst"]), (pct(100 * r["yes"] / r["n"], 0), round(1000 * r["yes"] / r["n"]))] for r in sorted(d.support.values(), key=lambda r: (r["party"], -r["n"])) if r["n"] >= 15]))
    matrix = section("A quién apoya cada partido", fig,
                     prose(f"**Entre los dos grandes, el rechazo es mutuo pero desigual.** El PSOE apoyó el {pct(d.yes('PSOE', 'PP'), 0)} de lo que propuso el PP, y el PP el {pct(d.yes('PP', 'PSOE'), 0)} de lo que propuso el PSOE. "
                           f"El PP propuso mucho más ({num(d.support[('PSOE', 'PP')]['n'])} votaciones frente a {num(d.support[('PP', 'PSOE')]['n'])}), y muchas de sus mociones critican al Gobierno, que dirige el PSOE.",
                           f"**Vox y la izquierda se rechazan casi del todo.** Vox tampoco votó a favor de ninguna propuesta de {join(vox_zero)}. Con el PP es distinto: el PP apoyó el {pct(d.yes('PP', 'Vox'), 0)} de las de Vox y votó en contra del {pct(100 * d.support[('PP', 'Vox')]['no'] / d.support[('PP', 'Vox')]['n'], 0)}; Vox apoyó el {pct(d.yes('Vox', 'PP'), 0)} de las del PP.",
                           "**Esto no prueba una doble vara.** Los partidos proponen cosas distintas, y rechazar algo que no compartes es coherente. Para medirla hace falta el mismo texto con dos firmas. Cuántas veces coincide cada pareja de partidos en todas las votaciones está en [Qué partidos votan juntos](/parliamentary-accountability/coalitions/)."), id="apoyo")
    listed = "".join(case(c) for c in d.cases)
    index = table(["Qué pide el texto", "Quién cambió"], [[link(f"#{c['id']}", c["title"]), esc(join([ch["party"] for ch in c["changes"]]))] for c in d.cases], raw=(0, 1), sort=False, filter_label="")
    same = section("El mismo texto, otro voto",
                   prose(f"Dos partidos presentan a veces la misma enmienda, con las mismas palabras o casi, y el Pleno vota una o las dos por separado. En estos {num(len(d.cases))} casos, al menos un partido no votó igual los dos textos o no apoyó el que él mismo había firmado.",
                         "Cada pareja se ha comparado en la página del boletín, también con las palabras que imprime tachadas. No entran las que cambiaban algo que importa ni las que ya estaban en la ley que se votaba."), index, id="mismo-texto") + listed
    share = table(["Partido", ("Veces", "n"), ("A favor", "n"), ("En contra", "n"), ("Abstención", "n")], [[p, num(sum(c.values())), num(c.get("S", 0)), num(c.get("N", 0)), num(c.get("A", 0))] for p, c in sorted(d.met.items(), key=lambda x: -sum(x[1].values()))],
                  caption="Veces que un partido votó un texto que también había firmado, presentado por otro. Cuentan las parejas con al menos el 97 % de las palabras iguales.")
    usual = section("¿Es lo normal?", prose(f"No. Lo más frecuente es apoyar tu texto aunque lo firme otro: pasó {num(m['same_text_yes'])} de {num(met)} veces, el {pct(100 * m['same_text_yes'] / met, 0)}. En las otras {num(against)}, el partido votó en contra o se abstuvo."), share, id="normal")
    asked = section("La misma petición con otra firma", prose("Aquí el texto no es idéntico, pero la petición sí. Son mociones: no obligan al Gobierno."), "".join(request(r) for r in d.requests), id="peticiones") if d.requests else ""
    rows = [[p, s, num(r["n"]), num(r["yes"]), (pct(100 * r["yes"] / r["n"], 0), round(1000 * r["yes"] / r["n"]))] for (p, s), r in sorted(d.own.items(), key=lambda x: 100 * x[1]["yes"] / x[1]["n"]) if r["n"] >= 25 and p in ORDER]
    psoe_vox, pp_vox, vox_pp = (d.own[k] for k in (("PSOE", "Vox"), ("PP", "Vox"), ("Vox", "PP")))
    psoe_pp = d.own.get(("PSOE", "PP"))
    own = section("Cuando la propuesta va en tu dirección", prose(
        f"Para comparar mejor, dejamos solo las propuestas que empujan hacia donde el partido suele votar en ese asunto. Aun así, el PSOE no apoyó ninguna de las {num(psoe_vox['n'])} de Vox que iban en su dirección" + (f" y apoyó {num(psoe_pp['yes'])} de las {num(psoe_pp['n'])} del PP" if psoe_pp else "")
        + f". El PP apoyó el {pct(100 * pp_vox['yes'] / pp_vox['n'], 0)} de las de Vox que iban en la suya, y Vox el {pct(100 * vox_pp['yes'] / vox_pp['n'], 0)} de las del PP.",
        "Esta parte es más débil que las anteriores. La dirección de cada propuesta la puso una clasificación automática, sin revisión de una persona, y una propuesta puede ir en tu dirección y llevar algo que no aceptas."),
        table(["Vota", "Firma", ("Propuestas en su dirección", "n"), ("A favor", "n"), ("% a favor", "n")], rows, limit_note="Con 25 propuestas o más. La dirección habitual de cada partido se calcula sin contar los votos sobre propuestas de quien firma. El [fichero](/datos/doble-vara/apoyo-segun-quien-firma.csv) tiene todas."), id="direccion")
    out = section("Lo que descartamos", prose(f"Otros {num(sum(m['discarded'].values()))} grupos de enmiendas se parecen mucho y se votaron distinto, pero no entran:"),
                  bullets([f"**{REASON[k]}:** {num(n)}." for k, n in sorted(m["discarded"].items(), key=lambda x: -x[1])]), prose("El [fichero](/datos/doble-vara/casos-descartados.csv) dice cuáles y por qué."), id="descartados")
    lim = section("Qué dice este dato y qué no", bullets([
        "**El Congreso no publica el motivo de cada voto.** Un partido puede rechazar un texto idéntico al suyo porque ya había pactado otro, porque la votación iba en paquete o por un error. Por eso contamos lo que votó y no por qué.",
        f"**Son pocos casos.** Solo comparamos las enmiendas que el Pleno votó de una en una ({num(m['voted_alone'])} de {num(m['amendments'])}). La mayoría se vota en bloque y ahí no se puede saber.",
        "**No es una clasificación.** Quien firma más textos compartidos tiene más ocasiones de aparecer, y un grupo que casi nunca presenta enmiendas no aparece.",
        "**Entre octubre de 2022 y mayo de 2023** no consta el voto propio de Unidas Podemos, Ciudadanos, PDeCAT, Más País, Compromís ni la CUP en nuestra tabla, porque compartían grupo o ya no existen.",
    ]), id="limites")
    local = section("¿Y donde gobiernan?", prose("Otra forma de medirlo es mirar lo que hace cada partido cuando manda. En los ayuntamientos, PP y PSOE dejan de presentar cuentas y pagan tarde casi en la misma proporción cuando se comparan pueblos parecidos: [los datos por partido](/municipios/partidos/)."), id="gobiernan")
    faq_html, faq_ld = kit.faq([
        ("¿Qué partido apoya más las propuestas de Vox?", f"El PP, sin contar a UPN: votó a favor del {pct(d.yes('PP', 'Vox'), 0)} de las {num(vox_n)} que se votaron en el Pleno, en contra del {pct(100 * d.support[('PP', 'Vox')]['no'] / d.support[('PP', 'Vox')]['n'], 0)} y se abstuvo en el resto."),
        ("¿El PSOE vota alguna vez con el PP?", f"Sí. Apoyó {num(d.support[('PSOE', 'PP')]['yes'])} de las {num(d.support[('PSOE', 'PP')]['n'])} propuestas del PP, el {pct(d.yes('PSOE', 'PP'), 0)}. Al revés, el PP apoyó {num(d.support[('PP', 'PSOE')]['yes'])} de {num(d.support[('PP', 'PSOE')]['n'])}."),
        ("¿Cómo puede haber dos enmiendas iguales?", "Muchas veces el texto lo escribe una asociación, un sindicato o una empresa y lo manda a varios partidos. Lo contamos en [Enmiendas calcadas](/lobbies/enmiendas-calcadas/)."),
        ("¿Cómo encuentro qué vota cada partido en un tema?", "El [test de voto](/citizen/vota/) compara tus respuestas con lo que votó cada partido en el Congreso."),
    ])
    desc = f"{num(len(d.cases))} textos idénticos que un partido apoyó o rechazó según quién los firmaba, y cuánto apoya cada partido las propuestas de los demás. Con enlace a cada votación."
    body = (tiles + matrix + same + usual + asked + own + local + out + lim + faq_html
            + section("Descargar los datos", prose("[Los casos, con el voto de cada partido](/datos/doble-vara/mismo-texto-distinto-voto.csv), [el apoyo según quién firma](/datos/doble-vara/apoyo-segun-quien-firma.csv) y [los descartados](/datos/doble-vara/casos-descartados.csv), en CSV. Qué es cada columna, en [Datos](/datos/#doble-vara)."), id="descargas")
            + section("Fuentes", sources([("Votaciones del Pleno, datos abiertos del Congreso", VOTES, f"voto nominal, {d.period}; descarga del 13 de octubre de 2026"),
                                          ("Boletín Oficial de las Cortes Generales", BOCG, "texto y firma de cada enmienda y de cada moción; descarga del 23 de diciembre de 2026")]), id="fuentes"))
    return Page(path=BASE, title="Doble vara en el Congreso: mismo texto, distinto voto", h1="Doble vara: el mismo texto, otro voto según quién lo firma", description=desc, crumb="Doble vara", eyebrow="Congreso de los Diputados",
                dek=f"¿Votan los partidos el contenido o a quien lo propone? Comparamos {num(m['amendments'])} enmiendas y {num(m['motions'])} votaciones de mociones y leyes. Tres de cada cuatro veces, un partido apoya su propio texto aunque lo firme otro. Estos son los {num(len(d.cases))} casos en que alguno cambió.",
                links=[("A quién apoya cada partido", "#apoyo"), ("Los casos", "#mismo-texto"), ("¿Es lo normal?", "#normal"), ("Límites", "#limites")], body=body, kind="article", published=PUBLISHED,
                ld=[faq_ld, dataset_ld(BASE, "Doble vara en el Congreso: mismo texto, distinto voto", desc, [(f"/datos/doble-vara/{f}", "text/csv") for f in ("mismo-texto-distinto-voto.csv", "apoyo-segun-quien-firma.csv", "casos-descartados.csv")],
                                       [("Votaciones del Pleno, Congreso de los Diputados", VOTES), ("Boletín Oficial de las Cortes Generales", BOCG)], temporal=f"{m['first']}/{m['last']}", modified=PUBLISHED, keywords=["votaciones", "Congreso de los Diputados", "partidos", "enmiendas", "coherencia de voto"])])


def pages(ctx):
    yield page(Data(ctx))


def highlight(ctx) -> list[dict]:
    d = Data(ctx)
    return [{"big": num(len(d.cases)), "text": "veces un partido votó distinto el mismo texto al cambiar quién lo firmaba.", "href": f"/{BASE}"},
            {"big": f"0 de {num(d.support[('PSOE', 'Vox')]['n'])}", "text": "propuestas de Vox apoyó el PSOE en el Pleno. El PP, el " + pct(d.yes("PP", "Vox"), 0) + ".", "href": f"/{BASE}#apoyo"}]
