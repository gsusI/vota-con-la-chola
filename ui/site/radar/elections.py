"""When Spain votes next: a registry of last votes and the law that dates the next one. Standard library, no network.

Two rules of the electoral act (LOREG, art. 42) date everything except the European Parliament:

* Fixed: town halls, Ceuta, Melilla, the island councils and the regions whose law says so vote on the fourth Sunday of May
  every four years. The call is issued 55 days before and published the next day.
* At term: a chamber that runs its four years gets its call 25 days before the term ends, published the next day, and votes
  54 days after publication. That is always 30 days after the term ends, so it falls on the same weekday as the last vote.
  It is a latest date: a president who may dissolve the chamber can call the vote earlier.

`CHECKED` is the day the texts below were read. Update the registry after every regional or general election: `last`, `called`
and `decree` (test_calendario_electoral.py checks that each vote took place 54 days after its call).
"""
from __future__ import annotations

import csv
import io
from datetime import date, timedelta

CHECKED = "2026-12-23"
SCHEMA = "election-calendar.v2"
BOE = "https://www.boe.es/buscar/act.php?id="
TXT = "https://www.boe.es/diario_boe/txt.php?id="
LOREG = BOE + "BOE-A-1985-11672"
RULE = ("LOREG, art. 42", LOREG + "#acuarentaydos")
CE = BOE + "BOE-A-1978-31229"
SITE = "https://votaconlachola.org"
PAGE = "calendario-electoral/"

# rule: fixed (the law sets the fourth Sunday of May) | with_local (the law lets it fall on the local vote, and it does)
#       | needs_decree (May only if its president dissolves the chamber) | at_term (latest date)
# early: "no" (less than a year of the term is left) | "yes"; early_from: first day a new dissolution is allowed
REGIONS = [
    dict(id="asturias", name="Asturias", chamber="Junta General del Principado", rule="fixed", last="2023-05-28", called="2023-04-04", decree=("Decreto 11/2023", TXT + "BOE-A-2023-8465"),
         law=("Estatuto, art. 25.4", BOE + "BOE-A-1982-634#aveinticinco"), early="no", early_law=("Estatuto, art. 25.3", BOE + "BOE-A-1982-634#aveinticinco")),
    dict(id="cantabria", name="Cantabria", chamber="Parlamento de Cantabria", rule="fixed", last="2023-05-28", called="2023-04-04", decree=("Decreto 3/2023", TXT + "BOE-A-2023-8467"),
         law=("Estatuto, art. 10.3", BOE + "BOE-A-1982-635#adiez"), early="no", early_law=("Estatuto, art. 23", BOE + "BOE-A-1982-635#aveintitres")),
    dict(id="castilla-la-mancha", name="Castilla-La Mancha", chamber="Cortes de Castilla-La Mancha", rule="fixed", last="2023-05-28", called="2023-04-04", decree=("Decreto 32/2023", TXT + "BOE-A-2023-8477"),
         law=("Estatuto, art. 10.2", BOE + "BOE-A-1982-20820#adiez"), early="no", early_law=("Estatuto, art. 22", BOE + "BOE-A-1982-20820#aveintidos")),
    dict(id="la-rioja", name="La Rioja", chamber="Parlamento de La Rioja", rule="with_local", last="2023-05-28", called="2023-04-04", decree=("Decreto 3/2023", TXT + "BOE-A-2023-8470"),
         law=("Estatuto, art. 17.5", BOE + "BOE-A-1982-15030#adiecisiete"), early="no", early_law=("Estatuto, art. 17.6", BOE + "BOE-A-1982-15030#adiecisiete")),
    dict(id="madrid", name="Comunidad de Madrid", chamber="Asamblea de Madrid", rule="fixed", last="2023-05-28", called="2023-04-04", decree=("Decreto 15/2023", TXT + "BOE-A-2023-8491"),
         law=("Estatuto, art. 10.7", BOE + "BOE-A-1983-6317#adiez"), early="no", early_law=("Estatuto, art. 21", BOE + "BOE-A-1983-6317#aveintiuno")),
    dict(id="murcia", name="Región de Murcia", chamber="Asamblea Regional", rule="fixed", last="2023-05-28", called="2023-04-04", decree=("Decreto 24/2023", TXT + "BOE-A-2023-8471"),
         law=("Estatuto, art. 24.3", BOE + "BOE-A-1982-15031#aveinticuatro"), early="no", early_law=("Estatuto, art. 27.4", BOE + "BOE-A-1982-15031#aveintisiete")),
    dict(id="navarra", name="Navarra", chamber="Parlamento de Navarra", rule="fixed", last="2023-05-28", called="2023-04-04", decree=("Decreto Foral 3/2023", TXT + "BOE-A-2023-8485"),
         law=("Ley Foral 16/1986, art. 12.1, citada en la última convocatoria", TXT + "BOE-A-2023-8485"), early="no", early_law=("Amejoramiento, art. 30.3", BOE + "BOE-A-1982-20824#atreinta")),
    dict(id="canarias", name="Canarias", chamber="Parlamento de Canarias", rule="needs_decree", last="2023-05-28", called="2023-04-04", decree=("Decreto 26/2023", TXT + "BOE-A-2023-8478"),
         law=("Ley 1/2022, art. 16", BOE + "BOE-A-2022-10043#a1-8"), early="yes", early_law=("Estatuto, art. 56", BOE + "BOE-A-2018-15138#ar-56")),
    dict(id="comunitat-valenciana", name="Comunitat Valenciana", chamber="Les Corts", rule="needs_decree", last="2023-05-28", called="2023-04-04", decree=("Decreto 3/2023", TXT + "BOE-A-2023-8472"),
         law=("Estatuto, art. 23.4", BOE + "BOE-A-1982-17235#aveintitres"), early="yes", early_law=("Estatuto, art. 28.4", BOE + "BOE-A-1982-17235#aveintiocho")),
    dict(id="illes-balears", name="Illes Balears", chamber="Parlament de les Illes Balears", rule="needs_decree", last="2023-05-28", called="2023-04-04", decree=("Decreto 2/2023", TXT + "BOE-A-2023-8488"),
         law=("Estatuto, art. 52", BOE + "BOE-A-2007-4233#a52"), early="yes", early_law=("Estatuto, art. 55", BOE + "BOE-A-2007-4233#a55")),
    dict(id="galicia", name="Galicia", chamber="Parlamento de Galicia", rule="at_term", last="2024-02-18", called="2023-12-26", decree=("Diario Oficial de Galicia", "https://www.xunta.gal/dog/Publicados/2023/20231226/AnuncioC3B0-221223-0001_es.html"),
         law=("Ley 8/1985, art. 12", BOE + "BOE-A-1985-21380#a1-4"), early="yes", early_law=("Ley 1/1983, art. 24", BOE + "BOE-A-1983-23788#a24")),
    dict(id="pais-vasco", name="País Vasco", chamber="Parlamento Vasco", rule="at_term", last="2024-04-21", called="2024-02-27", decree=("Decreto 7/2024", "https://www.irekia.euskadi.eus/es/news/92051"),
         law=("Ley 5/1990, art. 46", BOE + "BOE-A-2012-2859#a46"), early="yes", early_law=("Ley 7/1981, art. 50", BOE + "BOE-A-2012-5927#a50")),
    dict(id="cataluna", name="Cataluña", chamber="Parlament de Catalunya", rule="at_term", last="2024-05-12", called="2024-03-19", decree=("Decreto 60/2024", "https://portaldogc.gencat.cat/utilsEADOP/PDF/9125/2018980.pdf"),
         law=("Estatuto, art. 56.4", BOE + "BOE-A-2006-13087#a56"), early="yes", early_law=("Estatuto, art. 75", BOE + "BOE-A-2006-13087#a75")),
    dict(id="extremadura", name="Extremadura", chamber="Asamblea de Extremadura", rule="at_term", last="2025-12-21", called="2025-10-28", decree=("Decreto 8/2025", TXT + "BOE-A-2025-21731"),
         law=("Estatuto, art. 18.4", BOE + "BOE-A-2011-1638#a18"), early="yes", early_law=("Estatuto, art. 27", BOE + "BOE-A-2011-1638#a27")),
    dict(id="aragon", name="Aragón", chamber="Cortes de Aragón", rule="at_term", last="2026-02-08", called="2025-12-16", decree=("Boletín Oficial de Aragón", "https://www.boa.aragon.es/cgi-bin/EBOA/BRSCGI?CMD=VEROBJ&MLKOB=1426594650303&type=pdf"),
         law=("Estatuto, art. 37.2", BOE + "BOE-A-2007-8444#a37"), early="yes", early_law=("Estatuto, art. 52", BOE + "BOE-A-2007-8444#a52")),
    dict(id="castilla-y-leon", name="Castilla y León", chamber="Cortes de Castilla y León", rule="at_term", last="2026-03-15", called="2026-01-20", decree=("Decreto 1/2026", TXT + "BOE-A-2026-1260"),
         law=("Estatuto, art. 21.5", BOE + "BOE-A-2007-20635#a21"), early="yes", early_law=("Estatuto, art. 37", BOE + "BOE-A-2007-20635#a37")),
    dict(id="andalucia", name="Andalucía", chamber="Parlamento de Andalucía", rule="at_term", last="2026-05-17", called="2026-03-24", decree=("Boletín Oficial de la Junta de Andalucía", "https://www.juntadeandalucia.es/boja/2026/505/1"),
         law=("Estatuto, art. 101.2", BOE + "BOE-A-2007-5825#a101"), early="yes", early_from="2027-03-24", early_law=("Estatuto, art. 127", BOE + "BOE-A-2007-5825#a127")),
]
LOCAL = dict(id="municipales", last="2023-05-28", called="2023-04-04", decree=("Real Decreto 207/2023", TXT + "BOE-A-2023-8458"), law=("LOREG, art. 42.3", RULE[1]))
GENERAL = dict(id="generales", last="2026-11-29", called="2026-10-06", decree=("Real Decreto 806/2026", TXT + "BOE-A-2026-20742"), law=RULE, early_from="2027-10-06",
               early_law=("Constitución, art. 115.3", CE + "#a115"), investiture=("Constitución, art. 99.5", CE + "#a99"), after=("LOREG, disposición adicional séptima", LOREG + "#septima-2"))
EUROPE = dict(id="europeas", last="2024-06-09", called="2024-04-16", decree=("Real Decreto 363/2024", TXT + "BOE-A-2024-7479"), first="2029-06-07", vote="2029-06-10",
              law=("Decisión 2002/772 del Consejo, sobre el Acta electoral de 1976", "https://www.boe.es/doue/2002/283/L00001-00004.pdf"))
# Five local calls and two that let the term run out: the rules must give these dates exactly.
PAST_LOCAL = [("2007-04-02", "2007-05-27", "BOE-A-2007-7018"), ("2011-03-28", "2011-05-22", "BOE-A-2011-5608"), ("2015-03-30", "2015-05-24", "BOE-A-2015-3448"),
              ("2019-04-01", "2019-05-26", "BOE-A-2019-4824"), ("2023-04-03", "2023-05-28", "BOE-A-2023-8458")]
PAST_TERM = [("Castilla y León", "2022-02-13", "2026-01-19", "2026-03-15", "BOE-A-2026-1260")]
INE_EU = ("INE, ciudadanos de la Unión Europea", "https://www.ine.es/dyngs/Prensa/EM2027CEREUE.htm")
INE_TREATY = ("INE, países con acuerdo", "https://www.ine.es/dyngs/Prensa/EM2027CEREARV.htm")
INE_ROLL = ("INE, formación del censo", "https://www.ine.es/dyngs/CEL/index.htm?cid=383")
TREATY = ["Bolivia", "Cabo Verde", "Chile", "Colombia", "Corea", "Ecuador", "Islandia", "Noruega", "Nueva Zelanda", "Paraguay", "Perú", "Reino Unido", "Trinidad y Tobago"]


# --- the rules --------------------------------------------------------------------------------------------------------

def day(iso: str) -> date:
    return date.fromisoformat(iso)


def fourth_sunday_of_may(year: int) -> date:
    first = date(year, 5, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7 + 21)


def local_vote(today: date) -> date:
    """Next fourth Sunday of May of the four-year cycle (2023, 2027, 2031...)."""
    year = 2023
    while fourth_sunday_of_may(year) < today:
        year += 4
    return fourth_sunday_of_may(year)


def term_end(last: date) -> date:
    return last.replace(year=last.year + 4)


def at_term(last: date) -> dict[str, date]:
    """LOREG 42.2: call issued 25 days before the term ends, published the next day, vote 54 days after publication."""
    end = term_end(last)
    issued = end - timedelta(days=25)
    return {"end": end, "issued": issued, "published": issued + timedelta(days=1), "vote": issued + timedelta(days=55)}


def latest(r: dict) -> date:
    if r["id"] == "cataluna":  # its own Statute: call 15 days before the term ends, vote 40 to 60 days later
        return term_end(day(r["last"])) - timedelta(days=15) + timedelta(days=60)
    return at_term(day(r["last"]))["vote"]


def steps(vote: date) -> list[dict]:
    """What happens before and after a local election. The law counts its days from the publication of the call, 54 days before
    the vote. The first two dates are the ones the INE set for 2027; later cycles leave them out until it sets theirs."""
    pub = vote - timedelta(days=54)
    on = lambda n: pub + timedelta(days=n)  # noqa: E731
    law = lambda name, anchor: (f"LOREG, {'arts.' if ' y ' in name else 'art.'} {name}", f"{LOREG}#{anchor}")  # noqa: E731
    m = 12 * pub.year + pub.month - 3  # the first day of the second month before the call
    roll = date(m // 12, m % 12 + 1, 1)
    people = [] if vote.year != 2027 else [
        dict(id="acuerdo", start=date(2026, 12, 1), end=date(2027, 1, 15), title="Se apuntan los residentes de trece países con acuerdo", text=f"{', '.join(TREATY[:-1])} y {TREATY[-1]}. Hay que hacerlo para cada elección.", law=INE_TREATY),
        dict(id="europeos", start=date(2026, 12, 30), title="Último día para apuntarse si eres de otro país de la UE", text="También tienes que estar en el padrón ese día. Si te apuntaste para otras municipales, sigues en la lista.", law=INE_ROLL)]
    return people + [
        dict(id="censo", start=roll, title="Se cierra el censo que vale para mayo", text="Quien cambie de municipio desde ese día vota en el anterior.", law=law("39.1", "atreintaynueve")),
        dict(id="convocatoria", start=pub, title="Se publica la convocatoria", text="El decreto se firma el día anterior. Desde aquí cuentan todos los plazos.", law=law("42.3", "acuarentaydos")),
        dict(id="consulta", start=on(6), end=on(13), title="Puedes comprobar si estás en el censo", text="En tu ayuntamiento. También es el plazo para reclamar.", law=law("39", "atreintaynueve")),
        dict(id="listas", start=on(15), end=on(20), title="Los partidos presentan sus listas", text="Se publican el día 22 después de la convocatoria.", law=law("45", "acuarentaycinco")),
        dict(id="mesas", start=on(25), end=on(29), title="Sorteo de las mesas electorales", text="Cada ayuntamiento elige por sorteo público a quienes las forman.", law=law("26", "aveintiseis")),
        dict(id="candidaturas", start=on(28), title="Se publican las candidaturas definitivas", text="", law=law("47", "acuarentaysiete")),
        dict(id="campana", start=on(38), end=vote - timedelta(days=2), title="Campaña electoral", text="Dura quince días. La víspera de la votación no se puede pedir el voto.", law=law("51 y 53", "acincuentayuno")),
        dict(id="correo", start=vote - timedelta(days=10), title="Último día para pedir el voto por correo", text="Se puede pedir desde el día de la convocatoria.", law=law("72", "asetentaydos")),
        dict(id="encuestas", start=vote - timedelta(days=5), end=vote - timedelta(days=1), title="Sin encuestas nuevas", text="No se pueden publicar ni difundir en los cinco días anteriores.", law=law("69.7", "asesentaynueve")),
        dict(id="votacion", start=vote, title="Votación", text="", law=law("42.3", "acuarentaydos")),
        dict(id="constitucion", start=vote + timedelta(days=20), title="Toman posesión los nuevos ayuntamientos", text="Si hay recurso contra el resultado, veinte días más tarde.", law=law("195", "acientonoventaycinco")),
    ]


# --- the calendar -----------------------------------------------------------------------------------------------------

def _row(**k) -> dict:
    """Column names of the first version of this file (v1) kept where they mean the same."""
    base = dict(event_id="", level="", scope="", election="", territory="", date=None, date_end=None, date_precision="day", certainty="", can_be_earlier=False, earlier_from=None, last_date="", last_call="", last_source_url="", law="", source_url="", early_law="", early_source_url="", notes="")
    return {**base, **k}


def region_row(r: dict, may: date) -> dict:
    fixed = r["rule"] in ("fixed", "with_local")
    d = may if fixed else latest(r)
    notes = {"fixed": "La ley fija el cuarto domingo de mayo, cada cuatro años.", "with_local": "Su Estatuto permite votar el día de las municipales, como en 2023.",
             "needs_decree": f"Vota con las municipales, el {may.day} de mayo, solo si su presidencia disuelve antes la cámara, como en 2023. Si no lo hace, esta es la fecha.",
             "at_term": "Fecha si la legislatura dura cuatro años."}[r["rule"]]
    if r["id"] == "cataluna":
        notes = "Su Estatuto pide convocar quince días antes de acabar la legislatura y votar entre 40 y 60 días después."
    return _row(event_id=f"autonomicas-{r['id']}", level="Autonómico", scope="autonomico", election=r["chamber"], territory=r["name"], date=d.isoformat(), date_precision="day" if fixed else "latest",
                certainty={"fixed": "fijada por ley", "with_local": "habitual"}.get(r["rule"], "límite legal"), can_be_earlier=r["early"] == "yes", earlier_from=r.get("early_from"), last_date=r["last"], last_call=r["decree"][0], last_source_url=r["decree"][1],
                law=r["law"][0], source_url=r["law"][1], early_law=r["early_law"][0], early_source_url=r["early_law"][1], notes=notes)


def rows(today: date) -> list[dict]:
    may = local_vote(today)
    loc = dict(date=may.isoformat(), certainty="fijada por ley", last_date=LOCAL["last"], last_call=LOCAL["decree"][0], last_source_url=LOCAL["decree"][1])
    out = [
        _row(event_id="municipales", level="Municipal", scope="municipal", election="Ayuntamientos", territory="España", law=LOCAL["law"][0], source_url=LOCAL["law"][1], notes="Cuarto domingo de mayo, cada cuatro años. No se pueden adelantar.", **loc),
        _row(event_id="ceuta-melilla", level="Ciudades autónomas", scope="autonomico", election="Asambleas de Ceuta y Melilla", territory="Ceuta y Melilla", law="Estatutos de Ceuta y Melilla, art. 8.3", source_url=BOE + "BOE-A-1995-6358#a8", notes="El mismo día que las municipales.", **loc),
        _row(event_id="cabildos", level="Insular", scope="insular", election="Cabildos insulares", territory="Canarias", law="LOREG, art. 201", source_url=LOREG + "#adoscientosuno", notes="El mismo día que las municipales.", **loc),
        _row(event_id="consejos-insulares", level="Insular", scope="insular", election="Consejos insulares", territory="Illes Balears", law="Ley 7/2009, art. 6", source_url=BOE + "BOE-A-2010-1399#a6", notes="El mismo día que las municipales.",
             **{**loc, "last_call": "Decreto 3/2023", "last_source_url": TXT + "BOE-A-2023-8490"}),
        _row(event_id="juntas-generales", level="Territorios históricos", scope="foral", election="Juntas Generales de Araba, Bizkaia y Gipuzkoa", territory="País Vasco", law="Ley 1/1987, art. 7", source_url=BOE + "BOE-A-2012-3948#a7", notes="El mismo día que las municipales.",
             **{**loc, "last_call": "Decretos forales de 3 de abril de 2023", "last_source_url": "https://www.euskadi.eus/elecciones-municipales-y-a-juntas-generales-2023-normativa-electoral/web01-a3haux23/es/"}),
        _row(event_id="entidades-menores", level="Entidades locales menores", scope="municipal", election="Alcaldías pedáneas y juntas vecinales", territory="Municipios que las tienen", law="LOREG, art. 199", source_url=LOREG + "#acientonoventaynueve",
             notes="El mismo día que las municipales. Las convoca cada comunidad.", **{**loc, "certainty": "habitual", "last_call": "Decreto 2/2023 de Castilla y León, entre otros", "last_source_url": TXT + "BOE-A-2023-8493"}),
        _row(event_id="diputaciones", level="Provincial", scope="provincial", election="Diputaciones provinciales", territory="Provincias de régimen común", law="LOREG, arts. 204 a 206", source_url=LOREG + "#adoscientoscuatro", date_precision="after",
             notes="No se votan: las eligen los concejales después de las municipales.", **loc),
        *(region_row(r, may) for r in REGIONS),
        _row(event_id="generales", level="Estatal", scope="estatal", election="Congreso y Senado", territory="España", date=latest(GENERAL).isoformat(), date_precision="latest", certainty="límite legal", can_be_earlier=True, earlier_from=GENERAL["early_from"], last_date=GENERAL["last"],
             last_call=GENERAL["decree"][0], last_source_url=GENERAL["decree"][1], law=GENERAL["law"][0], source_url=GENERAL["law"][1], early_law=GENERAL["early_law"][0], early_source_url=GENERAL["early_law"][1],
             notes="Fecha si la legislatura dura cuatro años. Si nadie logra la investidura en los dos meses siguientes a la primera votación, se repiten antes."),
        _row(event_id="europeas", level="Europeo", scope="europeo", election="Parlamento Europeo", territory="España", date=EUROPE["first"], date_end=EUROPE["vote"], date_precision="window", certainty="prevista", last_date=EUROPE["last"], last_call=EUROPE["decree"][0], last_source_url=EUROPE["decree"][1],
             law=EUROPE["law"][0], source_url=EUROPE["law"][1], notes="Cada cinco años, en las mismas fechas de junio. El Consejo puede moverlas hasta dos meses antes o un mes después."),
    ]
    order = {k: i for i, k in enumerate(("Municipal", "Entidades locales menores", "Ciudades autónomas", "Insular", "Territorios históricos", "Provincial", "Autonómico", "Estatal", "Europeo"))}
    return sorted((r for r in out if (r["date_end"] or r["date"]) >= today.isoformat()), key=lambda r: (r["date"], order[r["level"]]))


def outdated(today: date) -> list[str]:
    """Chambers that have voted since the registry was updated: their date has passed and `last` still holds the vote before."""
    cycle = local_vote(today).year - 4
    late = [r["name"] for r in REGIONS if (latest(r) < today if r["rule"] in ("needs_decree", "at_term") else day(r["last"]).year < cycle)]
    late = (["Municipales"] if day(LOCAL["last"]).year < cycle else []) + late
    return late + [n for n, d in (("Generales", latest(GENERAL)), ("Europeas", day(EUROPE["vote"]))) if d < today]


def snapshot(today: date) -> dict:
    events = rows(today)
    vote = local_vote(today)
    legal = [dict(id=s["id"], start=s["start"].isoformat(), end=(s.get("end") or s["start"]).isoformat(), title=s["title"], notes=s["text"], source=s["law"][0], source_url=s["law"][1]) for s in steps(vote)]
    return {"schema_version": SCHEMA, "checked": CHECKED, "reference_date": today.isoformat(), "page": f"{SITE}/{PAGE}", "license": "https://creativecommons.org/licenses/by/4.0/",
            "next": events[0]["event_id"], "events": events, "local_election_calendar": legal,
            "counts": {"events": len(events), "fixed_by_law": sum(e["certainty"] == "fijada por ley" for e in events), "can_be_earlier": sum(e["can_be_earlier"] for e in events)}}


def to_csv(snap: dict) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(snap["events"][0]), lineterminator="\n")
    w.writeheader()
    w.writerows({k: {True: "sí", False: "no", None: ""}.get(v, v) if not isinstance(v, str) else v for k, v in e.items()} for e in snap["events"])
    return out.getvalue()


def to_ics(snap: dict) -> str:
    """An all-day calendar anyone can subscribe to. DTSTAMP is the day the texts were checked, so equal data gives equal bytes."""
    stamp = snap["checked"].replace("-", "") + "T000000Z"
    esc = lambda t: t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")  # noqa: E731

    def fold(line: str) -> str:
        out, cur = [], b""
        for ch in line:
            b = ch.encode()
            if len(cur) + len(b) > (75 if not out else 74):
                out.append(cur.decode())
                cur = b""
            cur += b
        return "\r\n ".join(out + [cur.decode()])

    items = [(f"municipales-{s['id']}-{s['start'][:4]}", s["start"], s["end"], ("Elecciones municipales" if s["id"] == "votacion" else f"Municipales: {s['title'][0].lower()}{s['title'][1:]}"), s["source"], s["source_url"])
             for s in snap["local_election_calendar"]]
    for e in snap["events"]:
        if e["level"] in ("Autonómico", "Estatal", "Europeo"):
            name = {"Estatal": "Elecciones generales", "Europeo": "Elecciones europeas"}.get(e["level"], f"Elecciones en {e['territory']}")
            when = e["date_end"] or e["date"]
            items.append((f"{e['event_id']}-{when[:4]}", when, when, name + (" (como muy tarde)" if e["date_precision"] == "latest" else " (fecha prevista)" if e["date_precision"] == "window" else ""), e["notes"], e["source_url"]))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//votaconlachola.org//Calendario electoral//ES", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:Elecciones en España", "X-WR-TIMEZONE:Europe/Madrid", "REFRESH-INTERVAL;VALUE=DURATION:P7D"]
    for uid, a, b, name, text, url in sorted(items, key=lambda i: (i[1], i[0])):
        end = (day(b) + timedelta(days=1)).isoformat().replace("-", "")
        lines += ["BEGIN:VEVENT", f"UID:{uid}@votaconlachola.org", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{a.replace('-', '')}", f"DTEND;VALUE=DATE:{end}", f"SUMMARY:{esc(name)}", f"DESCRIPTION:{esc(text)}\\n{esc(url)}\\n{SITE}/{PAGE}", f"URL:{SITE}/{PAGE}", "TRANSP:TRANSPARENT", "END:VEVENT"]
    return "\r\n".join(fold(x) for x in lines + ["END:VCALENDAR"]) + "\r\n"
