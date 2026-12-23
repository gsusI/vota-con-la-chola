"""/calendario-electoral/: when Spain votes next, which dates can still move and what to do before the local vote.

Dates come from elections.py (last votes, their official decree and two rules of the electoral act), worked out for the day of
the build, so a vote that has passed leaves the page on the next publish. No data file is committed: the JSON, CSV and ICS are
written next to the page.
"""
from __future__ import annotations

import json
import sys
from datetime import date

import elections as E
import kit
from kit import Page, bullets, callout, dataset_ld, esc, fecha, figure, join, link, md, num, prose, section, sources, stats, table

BASE = E.PAGE
PUBLISHED = "2026-12-23"
MON = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
BLUE = "#2a78d6"
WORDS = ("cero", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez")
STYLE = """.tl{margin:12px 0}.tl li{grid-template-columns:minmax(120px,min(36%,300px)) 1fr 92px}.tl .dt{height:20px;background:linear-gradient(90deg,var(--line) 1px,transparent 1px) 0 0/calc(100%/var(--y)) 100%;border-bottom-color:transparent;box-shadow:inset -1px 0 var(--line)}
.tl .dt u{top:7px;height:6px;border-radius:3px;background:#bcd3f2}.tl .dt i{top:4px;width:12px;height:12px;margin-left:-6px}.tl .dt i.lim{background:#fff;border:3px solid #2a78d6}.tl .yr{position:relative;height:1.2rem;font-size:.78rem;color:var(--mute)}.tl .yr span{position:absolute;padding-left:4px}
.legend i.lim{width:12px;height:12px;border-radius:50%;border:3px solid #2a78d6;vertical-align:-1px}.legend i.fix{width:12px;height:12px;border-radius:50%;vertical-align:-1px}
.radar section>.ag{list-style:none;padding:0;max-width:calc(var(--m) + 8rem);margin:18px auto}.radar section>.ag li{display:grid;grid-template-columns:11.5rem 1fr 9rem;gap:2px 16px;padding:9px 10px;margin:0;border-bottom:1px solid var(--grid);align-items:baseline}.ag time{font-weight:650;font-size:.95rem}.ag p{margin:1px 0 0;font-size:.92rem;color:var(--ink2);line-height:1.45}.ag a{font-size:.84rem}.radar section>.ag .key{background:#fdf1ee;border-radius:8px}
.tl b{white-space:nowrap;text-align:right}
@media(max-width:560px){.stat-v{font-size:1.28rem}.tl li{grid-template-columns:1fr 88px;gap:2px 10px}.tl .bl{grid-column:1/-1}.tl .ax .bl{display:none}.tl b{font-size:.86rem}.radar section>.ag li{grid-template-columns:1fr;padding:9px 0}.ag time{color:var(--ink2);font-size:.88rem}.radar section>.ag .key{padding:9px 10px}
#todas table,#todas tbody,#todas tr,#todas td{display:block}#todas thead{display:none}#todas tr{padding:11px 0;border-bottom:1px solid var(--line)}#todas td{padding:0;border:0;font-size:.86rem;color:var(--ink2)}#todas td:nth-child(-n+2){font-size:1rem;color:inherit}#todas td:nth-child(n+3){margin-top:3px}#todas td:nth-child(n+3) small{display:inline;margin-left:.4em}#todas td:nth-child(3):before{content:"¿Puede ser antes? "}#todas td:nth-child(4):before{content:"Última vez: "}#todas td:nth-child(5):before{content:"Ley que la fija: "}}"""


def short(iso: str) -> str:
    d = E.day(iso)
    return f"{d.day} {MON[d.month - 1]} {d.year}"


def word(n: int) -> str:
    return WORDS[n] if n < len(WORDS) else num(n)


def span(a: str, b: str) -> str:
    """5 a 12 abr 2027; 1 dic 2026 a 15 ene 2027."""
    x, y = E.day(a), E.day(b)
    if a == b:
        return short(a)
    head = f"{x.day}" if (x.year, x.month) == (y.year, y.month) else f"{x.day} {MON[x.month - 1]}" if x.year == y.year else short(a)
    return f"{head} a {short(b)}"


def names(rule: str) -> list[str]:
    return [r["name"].replace("Comunidad de ", "").replace("Región de ", "") for r in E.REGIONS if r["rule"] == rule]


def chart(events: list[dict]) -> str:
    """One row per date: a full dot when the day is set, a ring with a bar when the vote can come sooner."""
    first, last = int(events[0]["date"][:4]), max(int((e["date_end"] or e["date"])[:4]) for e in events)
    lo, days = date(first, 1, 1), (date(last + 1, 1, 1) - date(first, 1, 1)).days
    at = lambda iso: max(0.0, 100 * (E.day(iso) - lo).days / days)  # noqa: E731
    may = events[0]["date"]
    rows = [("Municipales", "También Ceuta, Melilla, cabildos, consejos insulares y Juntas Generales vascas", None, may, False),
            (join([e["territory"].replace("Comunidad de ", "").replace("Región de ", "") for e in events if e["level"] == "Autonómico" and e["date_precision"] == "day"]), "", None, may, False)]
    groups: dict[str, list[dict]] = {}
    for e in events:
        if e["date_precision"] in ("latest", "window"):
            groups.setdefault(e["date"], []).append(e)
    for g in groups.values():
        e = g[0]
        name = {"generales": "Generales", "europeas": "Europeas"}.get(e["event_id"]) or join([x["territory"] for x in g])
        # the earliest vote: 54 days after a call published on the first day it is allowed
        start = (E.day(e["earlier_from"]).toordinal() + 54) if e["earlier_from"] else lo.toordinal()
        rows.append((name, "", date.fromordinal(start).isoformat() if e["date_precision"] == "latest" else None, e["date_end"] or e["date"], e["date_precision"] == "latest"))
    out = []
    for name, note, a, b, lim in rows:
        bar = f'<u style="left:{at(a):.2f}%;width:{at(b) - at(a):.2f}%"></u>' if a else ""
        dot = f'<i class="lim" style="left:{at(b):.2f}%"></i>' if lim else f'<i style="left:{at(b):.2f}%;background:{BLUE}"></i>'
        tip = f"{name}: {'como muy tarde, el ' if lim else 'el '}{fecha(b)}"
        out.append(f'<li><span class="bl">{esc(name)}{f"<small>{esc(note)}</small>" if note else ""}</span><span class="dt" data-tip="{esc(tip)}">{bar}{dot}</span><b>{short(b)}</b></li>')
    n = last - first + 1
    axis = '<li class="ax" aria-hidden="true"><span class="bl"></span><span class="yr">' + "".join(f'<span style="left:{at(f"{y}-01-01"):.2f}%">{y}</span>' for y in range(first, last + 1)) + "</span><span></span></li>"
    key = f'<ul class="legend"><li><i class="fix" style="background:{BLUE}"></i>Día fijado</li><li><i class="lim"></i>Fecha límite: se puede votar antes, dentro de la barra</li></ul>'
    return f'{key}<ul class="dumb tl" style="--y:{n}">{axis}{"".join(out)}</ul>'


def agenda(steps: list[dict]) -> str:
    rows = "".join(f'<li{" class=\"key\"" if s["id"] == "votacion" else ""}><time datetime="{s["start"]}">{span(s["start"], s["end"])}</time><div><strong>{esc(s["title"])}</strong>{f"<p>{esc(s["notes"])}</p>" if s["notes"] else ""}</div>{link(s["source_url"], s["source"])}</li>' for s in steps)
    return f'<ol class="ag">{rows}</ol>'


def full_table(events: list[dict]) -> str:
    rows = []
    for e in events:
        who = e["territory"] if e["level"] == "Autonómico" else {"generales": "Generales", "europeas": "Europeas", "municipales": "Municipales"}.get(e["event_id"], e["election"])
        what = e["election"] if who != e["election"] else e["territory"]
        when = {"latest": f"Como muy tarde, {short(e['date'])}", "window": f"{fecha(e['date'][:7]).capitalize()}, previsto el domingo {E.day(e['date_end'] or e['date']).day}", "after": f"Después del {short(e['date'])}"}.get(e["date_precision"], short(e["date"]))
        early = "No" if not e["can_be_earlier"] else f"Sí, desde el {short(e['earlier_from'])}" if e["earlier_from"] else "Sí"
        why = f"<small>{link(e['early_source_url'], e['early_law'])}</small>" if e["early_law"] else ""
        rows.append([f'<span id="{esc(e["event_id"])}"><strong>{esc(who)}</strong></span><small>{esc(what)}</small>', (f'{esc(when)}<small>{esc(e["notes"])}</small>', e["date_end"] or e["date"]), f"{early}{why}",
                     (("Después del " if e["date_precision"] == "after" else "") + link(e["last_source_url"], short(e["last_date"])) + f"<small>{esc(e['last_call'])}</small>", e["last_date"]), link(e["source_url"], e["law"])])
    return table(["Elección", "Próxima fecha", "¿Puede ser antes?", "Última vez", "Ley que la fija"], rows, raw=(0, 1, 2, 3, 4))


def region_links(regions: list[dict]) -> str:
    return bullets([f"**{r['name']}**: [corrupción en los tribunales](/corrupcion/comunidades/{r['id']}/) · [espera de la dependencia](/deberes-incumplidos/lista-de-espera-dependencia/{r['id']}/)" for r in sorted(regions, key=lambda r: kit.slug(r["name"].replace("Comunidad de ", "").replace("Región de ", "")))])


def page(today: date) -> tuple[Page, dict]:
    snap = E.snapshot(today)
    ev = {e["event_id"]: e for e in snap["events"]}
    may = ev["municipales"]["date"]
    year = may[:4]
    gen, eu = ev.get("generales"), ev.get("europeas")
    fixed, extra, decree = names("fixed"), names("with_local"), names("needs_decree")
    seven = join(sorted(fixed + extra, key=kit.slug))
    limit = next(E.latest(r) for r in E.REGIONS if r["rule"] == "needs_decree").isoformat()
    rest = [r for r in E.REGIONS if r["rule"] == "at_term"]
    steps = [s for s in snap["local_election_calendar"] if s["end"] >= today.isoformat()]
    join_eu = next((s for s in steps if s["id"] == "europeos"), None)
    tiles = [("Elecciones municipales", short(may), "@@"),
             ("Comunidades que votan ese día", num(len(fixed) + len(extra)), f"seguras; otras {word(len(decree))}, si su presidencia lo decide"),
             ("Generales, como muy tarde", short(gen["date"]) if gen else "por confirmar", f"las últimas fueron el {fecha(E.GENERAL['last'])}")]
    if join_eu:
        tiles.insert(1, ("Si eres de otro país de la UE", short(join_eu["start"]), "último día para apuntarte y poder votar en las municipales"))
    head = stats(tiles).replace("@@", f'<span data-until="{may}">domingo</span>')
    urgent = callout(f"**¿Vives en España y eres de otro país de la Unión Europea?** Puedes votar en las municipales si te apuntas antes del final del **{fecha(join_eu['start'])}**, en tu ayuntamiento o en la [sede del INE](https://sede.ine.gob.es/tramite/manifestacion_voluntad_voto/). "
                     f"A finales de septiembre había 345.312 personas apuntadas; el INE escribió a otras 515.363 que no lo estaban ([nota del INE]({E.INE_EU[1]})). Para los residentes de {join(E.TREATY)}, el plazo acaba el **15 de enero de 2027** ([nota del INE]({E.INE_TREATY[1]}))."
                     ) if join_eu else ""
    agenda_block = section("Si vas a votar en mayo: fechas y plazos", urgent, agenda(steps),
                           f'<p class="note">Las fechas de {esc(year)} salen de contar los días que marca la ley. La convocatoria oficial las confirma cuando se publica.</p>', id="plazos")
    fig = figure("linea-de-tiempo", f"Solo tienen día las municipales, {word(len(fixed) + len(extra))} comunidades y las europeas; el resto, una fecha límite", chart(snap["events"]),
                 dek="Próxima votación de cada cámara. La barra va desde el primer día en que se podría votar hasta el último.",
                 source=f"cálculo propio con la [ley electoral, artículo 42]({E.RULE[1]}), los estatutos de autonomía y el decreto de la última convocatoria de cada cámara, consultados el {fecha(E.CHECKED)}. Cada uno está enlazado en [la tabla](#todas)")
    who = section(f"Qué comunidades votan el {E.day(may).day} de mayo de {year}", prose(
        f"**{kit.cap(word(len(fixed) + len(extra)))} votan ese día**: {seven}. En {word(len(fixed))}, la ley fija el cuarto domingo de mayo. En {join(extra)}, el Estatuto permite que coincida con las municipales, y así fue en 2023.",
        f"**En {join(decree)} no es automático.** Ninguna ley les fija el día. Si nadie hace nada, la legislatura acaba el 28 de mayo y se votaría el **{fecha(limit)}**. En 2023 coincidieron porque sus presidentes disolvieron la cámara a propósito. El [decreto balear]({E.TXT}BOE-A-2023-8488) lo explica: «Con la voluntad de que las elecciones al Parlamento de las Illes Balears coincidan […] con las elecciones locales, es necesario que la Presidenta de las Illes Balears haga uso de la facultad de disolución anticipada»."
        if limit >= today.isoformat() else "",
        f"{join([r['name'] for r in rest])} votan más adelante, salvo que se adelanten."), id="comunidades") if year == "2027" else ""
    everything = section("Todas las elecciones, con su ley y su última convocatoria", full_table(snap["events"]), id="todas")
    move = section("¿Se pueden adelantar?", bullets([
        "**Las municipales, no.** La ley fija el mismo día para todos los ayuntamientos.",
        *([f"**Las {word(len(fixed) + len(extra))} comunidades de mayo, tampoco.** Sus leyes impiden disolver la cámara cuando queda menos de un año de legislatura."] if year == "2027" else []),
        "**Las demás comunidades, sí.** Lo decide su presidente. Lo habitual es que no pueda si hay una moción de censura en marcha o si no ha pasado un año desde la última disolución.",
        f"**Las generales, sí, pero no enseguida.** Las Cortes se disolvieron el {fecha(E.GENERAL['called'])} y la [Constitución]({E.GENERAL['early_law'][1]}) exige que pase un año para volver a hacerlo. Hay una excepción: si dos meses después de la primera votación nadie ha logrado la [investidura]({E.GENERAL['investiture'][1]}), se convocan otras y se vota [47 días más tarde]({E.GENERAL['after'][1]})."]), id="adelanto")
    finder = ('<form class="finder" data-index="/municipios/indice.json" data-base="/municipios/" role="search"><label for="pueblo">Busca tu ayuntamiento</label>'
              '<input id="pueblo" type="search" autocomplete="off" placeholder="Escribe tu municipio"><ul></ul></form>')
    voting = [r for r in E.REGIONS if r["rule"] != "at_term"]
    before = section("Antes de votar, mira qué han hecho", prose("Cuánto cobra tu alcalde, cuánto debe el ayuntamiento, si paga a tiempo, si presenta sus cuentas y a quién contrata."), finder,
                     prose("Y en las comunidades que votan en 2027:") + region_links(voting) if year == "2027" else "",
                     prose("Para el Congreso, [compara tus opiniones con lo que votó cada partido](/citizen/vota/)."), id="antes-de-votar")
    how = section("Cómo calculamos las fechas", bullets([
        f"**Día fijo.** Cuarto domingo de mayo, cada cuatro años. El decreto se firma 55 días antes. La regla da el día exacto de las {word(len(E.PAST_LOCAL))} últimas municipales, de 2007 a 2023.",
        f"**Fecha límite.** Si una cámara agota sus cuatro años, el decreto se firma 25 días antes del final, se publica al día siguiente y se vota 54 días después. Siempre sale el mismo día de la semana que la vez anterior. Así cayeron las de Castilla y León el [{fecha(E.PAST_TERM[0][3])}]({E.TXT}{E.PAST_TERM[0][4]}).",
        "**Cataluña** cuenta distinto: su Estatuto pide convocar 15 días antes del final y votar entre 40 y 60 días después.",
        f"**Comprobación.** Las {num(len(E.REGIONS) + 3)} últimas votaciones de la tabla se celebraron 54 días después de publicarse su convocatoria."]), id="calculo")
    q, fld = kit.faq([
        ("¿Cuándo son las próximas elecciones municipales?", f"El domingo {fecha(may)}, en todos los ayuntamientos de España. La ley las fija en el cuarto domingo de mayo, cada cuatro años."),
        ("¿Cuándo son las próximas elecciones generales?", f"Como muy tarde, el {fecha(gen['date'])}. Las últimas fueron el {fecha(gen['last_date'])}. Se pueden adelantar, pero no antes de un año desde la última disolución, salvo que fracase la investidura." if gen else "Todavía no hay fecha."),
        *([(f"¿Qué comunidades votan en mayo de {year}?", f"{seven}. {join(decree)} también pueden votar ese día si su presidencia disuelve antes la cámara; si no, les toca como muy tarde el {fecha(limit)}.")] if year == "2027" else []),
        *([("¿Cuándo hay que estar empadronado para votar en mayo de 2027?", "Antes del 1 de enero de 2027. Ese día se cierra el censo; quien cambie de municipio después vota en el anterior.")] if year == "2027" else []),
        ("¿Puede votar un extranjero en las municipales?", "Sí, si es de otro país de la Unión Europea y se ha apuntado, o si es de uno de los trece países con acuerdo y pide la inscripción en cada elección. En las generales y las autonómicas solo vota quien tiene la nacionalidad española."),
        *([("¿Cuándo son las próximas elecciones europeas?", f"En junio de {eu['date'][:4]}. Se vota cada cinco años en las mismas fechas, así que lo previsto es el domingo {E.day(eu['date_end']).day}. El Consejo de la Unión Europea puede moverlas.")] if eu else []),
    ])
    files = [("Tabla (CSV)", "elecciones.csv"), ("Datos (JSON)", "data/election-calendar.json"), ("Añadir a tu calendario (ICS)", "elecciones.ics")]
    src = section("Descargas y fuentes", f'<p>{" · ".join(link(f"/{BASE}{f}", n) for n, f in files)}. {md("Si te suscribes con esta dirección, tu calendario se actualiza solo:")} <code>https://votaconlachola.org/{BASE}elecciones.ics</code></p>', sources([
        ("Ley Orgánica del Régimen Electoral General", E.LOREG, f"plazos y reglas de cada elección, texto consolidado consultado el {fecha(E.CHECKED)}"),
        ("Constitución Española", E.CE, "mandato de las Cortes, disolución e investidura (artículos 68, 99 y 115)"),
        ("INE, formación del censo para las municipales de 2027", E.INE_ROLL[1], "plazos para los residentes de otros países"),
        ("Decisión 2002/772 del Consejo", E.EUROPE["law"][1], "cuándo se celebran las elecciones europeas"),
        ("Estatutos y decretos de cada comunidad", "#todas", "enlazados en la tabla, uno por uno")]), id="fuentes")
    note = '<p class="note">La Junta Electoral Central y el portal Infoelectoral del Ministerio del Interior rechazan las consultas automáticas (<a href="/obstruction-tracker/">registro de bloqueos</a>), así que las fechas salen de los boletines oficiales.</p>'
    title = f"Próximas elecciones: municipales el {E.day(may).day} de mayo de {year}"
    p = Page(path=BASE, title=title, brand=False, h1="Próximas elecciones en España: qué se vota y cuándo", crumb="Próximas elecciones", eyebrow="Calendario electoral",
             description="Cuándo se vota en España: municipales, autonómicas, generales y europeas. Plazos para apuntarse, qué fechas pueden adelantarse y la ley que las fija.",
             dek=f"Las próximas son las **municipales, el domingo {fecha(may)}**." + (f" Ese día votan también {word(len(fixed) + len(extra))} comunidades, y otras {word(len(decree))} pueden sumarse." if year == "2027" else ""),
             links=[("Plazos para votar", "#plazos"), ("Todas las fechas", "#todas"), ("Añadir a tu calendario", f"/{BASE}elecciones.ics")],
             body=head + agenda_block + fig + who + everything + move + before + how + q + src + note, kind="article", published=PUBLISHED, modified=E.CHECKED, style=STYLE,
             card=(short(may), "es el día de las próximas elecciones municipales." + (f" Votan también {word(len(fixed) + len(extra))} comunidades." if year == "2027" else "")))
    p.ld = [kit.article_ld(p), fld, dataset_ld(BASE, "Calendario electoral de España", "Próxima fecha o fecha límite de cada elección en España, si puede adelantarse, la última votación, su convocatoria oficial y la ley que la fija.",
                                               [(f"/{BASE}elecciones.csv", "text/csv"), (f"/{BASE}data/election-calendar.json", "application/json"), (f"/{BASE}elecciones.ics", "text/calendar")],
                                               [("Ley Orgánica del Régimen Electoral General", E.LOREG), ("Constitución Española", E.CE)], modified=E.CHECKED, keywords=["elecciones", "elecciones municipales 2027", "calendario electoral", "elecciones autonómicas"])]
    return p, snap


def pages(ctx, today: date | None = None):
    today = max(today or date.today(), E.day(E.CHECKED))
    late = E.outdated(today)
    if late:
        print(f"radar: calendario: update the last vote of {', '.join(late)} in elections.py", file=sys.stderr)
    p, snap = page(today)
    ctx.write(f"{BASE}data/election-calendar.json", json.dumps(snap, ensure_ascii=False, indent=1) + "\n")
    ctx.write(f"{BASE}elecciones.csv", E.to_csv(snap))
    ctx.write(f"{BASE}elecciones.ics", E.to_ics(snap))
    yield p
