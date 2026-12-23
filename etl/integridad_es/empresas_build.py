#!/usr/bin/env python3
"""One company across every register of this site: contracts, grants, lobby registers, permits of former high officials, cartel fines
and bans on public contracts. For /empresas/.

    .venv-integridad/bin/python -m etl.integridad_es.empresas_build

Input: contratos.duckdb (contracts_build), the LEI registry and the accounts of the listed groups (empresas_fetch.py and
empresas_cuentas.py), the EU register and its meetings (lobby_fetch.py), and the open tables the other sections already publish.
Output: ui/site/radar/data/empresas.json, empresas-consta.json and empresas-catalogo.json, and ui/site/public/datos/empresas/*.csv.

Rules:
  - a record belongs to a company by its tax number. Where a register gives a name and no number, the name has to be exactly the one
    of a single company in the official files, or be in the reviewed lists of this module;
  - companies are put together by group with the three proofs of empresas_grupos.py;
  - standing in two registers does not mean that one thing led to the other. Nothing here adds up registers into a score, and the
    order of every list is public money;
  - the permits of former officials go without the name of the person: office, ministry and dates.
"""
from __future__ import annotations

import bisect
import csv
import html
import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy

from etl.integridad_es import contracts_publish as contracts, empresas_columns as columns, lobby_catalunya as catalunya, lobby_europa as brussels
from etl.integridad_es.contracts_build import addresses
from etl.integridad_es.empresas_grupos import GROUPS, LISTS, MOVED, RAW, VENTURES, WORDS, called as names_of, inner, members, partners, registry, shares, top, venture
from etl.integridad_es.lobby_alias import norm, tight
from etl.integridad_es.lobby_nif import LEGAL_NIF, bridge
from etl.integridad_es.vetos_build import connect

ROOT = Path(__file__).resolve().parents[2]
TABLES = ROOT / "ui/site/public/datos"
OPEN = TABLES / "empresas"
DATA = ROOT / "ui/site/radar/data"
SINCE = 2024                                        # awards since January 2024, the window of /contratos-publicos/
BANDS = ((1, 100), (101, 500), (501, 1000), (1001, 5000), (5001, 20000), (20001, None))
KINDS = ("con", "sub", "lob", "pue", "mul", "vet")  # contracts, grants, lobby registers, permits, fines, bans
GRANT_YEARS = ("2022", "2023", "2024", "2025", "2026")
TOP = 300                                           # groups in the table of the first page
LONG = 16                                           # letters a company's name needs to be looked for anywhere inside the name of a joint venture
READ = "2026-12-23"                                 # day the registers were last read
MARKS = {"lob": "en un registro de lobbies", "mul": "multadas por la CNMC en un cártel", "pue": "destino de permisos a ex altos cargos"}
NAMES = {"solo": "un solo candidato", "sin": "negociado sin publicidad", "rebaja": "rebaja sobre el máximo anunciado"}
WAYS = {"cuentas": "la nombran las cuentas del grupo", "nombre": "el nombre de la unión", "nif": "publicada con el NIF de una empresa del grupo"}
CELLS = {"cpv2": "mismo organismo, tipo, división CPV y tramo de importe", "cpv4": "mismo organismo, tipo, clase CPV y tramo de importe", "resto": "igual que la anterior, sin medicamentos ni productos sanitarios", "salud": "igual, y solo medicamentos y productos sanitarios"}

# EU Transparency Register: entry of the parent of each group, read one by one on 23-12-2026 (name, country and category).
BRUSSELS: dict[str, str] = {
    "airbus": "2732167674-76", "indra": "208351410839-33", "telefonica": "52431421-12", "iberdrola": "41816938101-07", "acs": "880653799089-37", "acciona": "451019811573-55", "siemens": "4266797770-31",
    "endesa": "47504237466-74", "caf": "008431330155-37", "johnson-johnson": "75617941310-89", "simetria": "091503992261-48", "elecnor": "6312979100873-76", "veolia": "72103751229-92",
    "repsol": "69240395197-02", "naturgy": "67833029261-54", "orange": "76704342721-41", "ibm": "7721359944-96", "abbott": "578132036311-72", "ge-healthcare": "579811952039-38", "roche": "18940431725-51",
    "bbva": "090350412968-04", "rover": "397548633961-04", "alstom": "43284012043-03", "engie": "90947457424-20", "air-liquide": "94857385769-70", "oesia": "931703935597-36", "quironsalud": "047428334069-39",
    "bayer": "3523776801-85", "becton-dickinson": "196359321438-80", "santander": "799142914971-03", "sabadell": "624745614829-92", "moeve": "473235716272-48", "caixabank": "055017716307-39", "deloitte": "823516326548-17",
    "kpmg": "65515368730-59", "pwc": "60402754518-05", "ey": "04458109373-91", "atos": "249876817241-03", "gmv": "162098243136-39", "prosegur": "741095747174-97", "grifols": "400747536239-04",
    "ferrovial": "1311671101221-45", "mapfre": "970705336248-40", "cellnex": "412366615831-33", "paprec": "352119431252-69", "talgo": "581229029921-20", "accenture": "34424201320-69", "redeia": "44688805318-45",
    "enagas": "905001612275-82", "stellantis": "986044541551-20", "volkswagen": "6504541970-40", "schneider": "46302264606-44", "vinci": "050566898538-12",
}
# The same for companies outside GROUPS whose parent abroad is there under another name: tax number -> entry.
BRUSSELS_FIRMS: dict[str, str] = {
    "B86631686": "6192339102155-25", "B88454954": "443206896403-76", "W0010878G": "332339598103-14", "A78989670": "91711831031-23", "A08152720": "91711831031-23", "A79201430": "91711831031-23",
    "A78507498": "06093891220-52", "A28206712": "248681416766-22", "B82173451": "515621495542-36", "A47329180": "946343776-69", "A47000518": "946343776-69", "A59596734": "3305029916-47", "A08015836": "329024735606-60",
    "B82736471": "789825038369-62", "A28058337": "859755023126-61", "W0186206I": "795654421523-14", "A28791069": "390498234996-75", "B87771499": "294466410821-65", "B62014485": "067438810848-61",
    "B28954170": "067438810848-61", "B84398874": "048639339015-29", "B61526414": "150331249562-81",
}
# And for the parents of the LEI registry: code -> entry.
BRUSSELS_PARENTS: dict[str, str] = {
    "959800D4AL4FC9DS3G64": "708107818892-23", "54930044YNH8CDC9EI36": "23527541824-60", "549300QQ45VPE4FXFX38": "1849405799-88", "959800V1ZEY37JFJTT88": "51773601133-57", "529900YZ9ZV221FG5561": "189510925414-06",
    "F5WCUMTUM4RKZ1MAIE39": "36423781099-10", "9598000YVELPLG74PP65": "401111262-07", "95980020140005214121": "629049847630-60",
}
# Destinations of the permits of former high officials, as norm() leaves them -> group, or tax number of the company.
PERMITS: dict[str, str] = {
    "acciona": "acciona", "airbus": "airbus", "bbva": "bbva", "banco santander": "santander", "deloitte": "deloitte", "ey": "ey", "el corte ingles": "el-corte-ingles", "enagas": "enagas",
    "everis aeroespacial y defensa": "ntt-data", "iberdrola": "iberdrola", "indra": "indra", "kpmg": "kpmg", "ntt data": "ntt-data", "oesia": "oesia", "pwc": "pwc", "redeia": "redeia", "seat": "volkswagen",
    "suez y agbar": "veolia", "telefonica": "telefonica", "inetum": "inetum", "moeve cepsa": "moeve", "petronor asesor": "repsol", "barcelo corporacion empresarial": "barcelo",
    "mapfre global risks y mapfre asistencia consejos de administracion": "mapfre", "orange espana": "orange", "helios healthcare spain": "quironsalud",
    "santa barbara sistemas": "A28093524", "escribano": "B81927709", "tecnicas reunidas": "A28092583", "laboratorios rovi": "A28041283", "atrevia": "B67253732", "uria menendez": "B28563963", "cuatrecasas": "B59942110",
    "llyc": "A81498669", "kreab": "B82861048", "thinking heads": "B83220475", "herbert smith freehills": "N8260361D", "gomez acebo pombo": "B81089328", "urbas": "A08049793", "garrigues": "B81709081",
    "roca junyent": "B60985421", "perez llorca": "B81917858", "mckinsey": "B28447431", "ashurst": "W6062419D", "ramon y cajal abogados of counsel": "B80340896", "business initiatives consulting broseta abogados": "B96818828",
    "typsa ingenieria": "A28171288", "grupo azvi consejo de administracion": "A41017088", "trc asesor": "B79513156", "secuoya grupo de comunicacion": "B18911651", "open cosmos": "B87855722",
    "orbital express launch": "A54585351", "visalia energia": "B67302489", "lyntia access": "A61648069", "maxi mobility spain cabify": "B86261823", "general de alquiler de maquinaria gam": "B33382433",
    "general logistics systems spain gls": "B61441523", "tinkle communications": "B61928768", "gestelcom servicios jefe de proyectos": "B83647792", "sapa placencia director de estrategia": "B20827333",
    "sener aeroespacial consultor": "A95291597", "telespazio": "B78317062", "amper ingenio presidente del consejo": "A28079226", "nec iberica consejo asesor": "B85944528", "mahou san miguel": "A28078202",
    "renault espana consejera independiente": "A47000518", "logista consejo de administracion": "A87008579", "dia": "A28164754", "maxam consultoria": "B84598754", "abengoa consultoria": "A41002288",
    "banco de credito cooperativo grupo cajamar": "A86853140", "fremap analisis de cuentas": "G28207017", "asepeyo y asociacion de mutuas de accidentes de trabajo asesor": "G08215824", "ignis energy holding": "B06904163",
}
# Stakes of the State holding (SEPI) in companies it does not control: name on its page -> group. The percentage is read from the page.
STAKES = {"INDRA": "indra", "TELEFÓNICA": "telefonica", "AIRBUS GROUP, NV": "airbus", "REDEIA": "redeia", "ENAGAS": "enagas", "TALGO": "talgo"}


def table(name: str) -> list[dict]:
    with (TABLES / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def money(v) -> float:
    return float(v or 0)


ABROAD = re.compile(r"\b(ag|se|plc|inc|incorporated|n v|nv|ltd|limited|gmbh|s p a|spa|corp|corporation|holdings?|group|grupo|groupe|co|company|ab|publ|oyj|a s|sas|kgaa|llc|lp|b v|bv|"
                    r"aktiengesellschaft|societe anonyme|the)\b")


def plain(name: str) -> str:
    """The name of a company from anywhere without its legal form: 'Medtronic plc' and 'MEDTRONIC PUBLIC LIMITED COMPANY' -> 'medtronic'."""
    return tight(ABROAD.sub(" ", norm(name).replace("public limited company", " ")))


class World:
    """Every register, and the company or group each record belongs to."""

    def __init__(self, con):
        out = object.__new__(contracts.Out)
        out.con = con
        self.firms = {r["wnif"]: r for r in contracts.supplier_table(out)}          # every supplier, also those with one award
        self.grants = {r["nif"]: r for r in table("subvenciones/beneficiarios.csv")}
        self.cat, self.val, self.mad = (table(f"lobbies/{n}.csv") for n in ("organizaciones-cataluna", "comunidad-valenciana-organizaciones", "madrid-ciudad-organizaciones"))
        for r in self.cat + self.val + self.mad:                                    # three federations give two tax numbers: the one other registers know
            r["nif"] = next((x for x in r["nif"].split() if x in self.firms or x in self.grants), next(iter(r["nif"].split()), ""))
        self.fines, self.bans, self.bank, self.permits = table("carteles/multas.csv"), table("vetadas/vetadas.csv"), table("vetadas/banco-mundial.csv"), table("puertas/autorizaciones.csv")
        names: dict[str, str] = {}
        for rows, col in ((self.cat, "organizacion"), (self.val, "organizacion"), (self.mad, "organizacion"), (self.fines, "empresa"), (self.bans, "empresa"), (self.bank, "empresa"),
                          (self.grants.values(), "beneficiario")):
            names |= {r["nif"]: r[col] for r in rows if LEGAL_NIF.match(r["nif"])}
        names |= {n: r["name"] for n, r in self.firms.items()}                      # the name of the contracts pages wins
        self.names = names
        self.lei, self.registry = registry()
        self.member = members(names)
        self.bridge = bridge([(n, r["name"], r["lots"] + 1) for n, r in self.firms.items()] + [(n, r["beneficiario"], 1) for n, r in self.grants.items()]
                             + [(r["nif"], r["name"], 1) for r in self.registry.values() if r["nif"]])
        self.found: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
        self.read()
        self.ventures = ventures(con)
        self.unions = unions(self, self.ventures)
        self.ute = {k: [sum(r["n"] for r in v), round(sum(r["eur"] for r in v))] for k, v in self.unions.items()}

    def key(self, nif: str) -> str:
        """The group of a tax number: one of GROUPS, the top parent it declares today in the registry, or itself."""
        if nif in self.member:
            return self.member[nif][0]
        if nif[0] == "U":                                                           # a joint venture of several groups belongs to none
            return nif
        code = self.lei.get(nif)
        if not code:
            return nif
        root = top(code, self.registry)
        return f"lei:{root}" if root == code or not self.registry[code]["lapsed"] else nif

    def title(self, key: str) -> str:
        return GROUPS[key].name if key in GROUPS else self.registry[key[4:]]["name"] if key.startswith("lei:") else self.names.get(key, key)

    def read(self) -> None:
        add = lambda key, kind, row: self.found[key][kind].append(row)                                          # noqa: E731
        for n in self.firms:
            add(self.key(n), "con", n)
        for n in self.grants:
            add(self.key(n), "sub", n)
        for r in self.cat:
            n = r["nif"] or self.bridge.get(tight(r["organizacion"]))
            if n:
                add(self.key(n), "cat", r)
        for name, rows in (("val", self.val), ("mad", self.mad)):
            for r in rows:
                if r["nif"]:
                    add(self.key(r["nif"]), name, r)
        self.europe(add)
        for r in self.permits:
            where = PERMITS.get(norm(r["grupo"]) or norm(r["destino"])) or PERMITS.get(norm(r["destino"]))
            if not where and (n := self.bridge.get(tight(re.sub(r"\(.*?\)", " ", r["destino"])))):
                words = WORDS.get(self.key(n))                                      # a company of a group may have been bought after the permit
                where = n if self.key(n) not in GROUPS or words and words.search(norm(r["destino"])) else None
            if where:
                add(where if where in GROUPS else self.key(where), "pue", r)
        for r in self.fines:
            if r["nif"]:
                add(self.key(r["nif"]), "mul", r)
        for r in self.bans:
            if r["nif"]:
                add(self.key(r["nif"]), "vet", r | {"quien": r["lista"]})
        for r in self.bank:
            if r["nif"]:
                add(self.key(r["nif"]), "vet", r | {"quien": "Banco Mundial"})

    def europe(self, add) -> None:
        """Entries of the EU register: the reviewed one of each group, then exact names. A name shared by two entries is nobody's."""
        entries = {r["id"]: r for r in brussels.register()}
        seen, last = Counter(), {}
        for day, _, ids in brussels.meetings():
            for i in ids:
                seen[i] += 1
                last[i] = max(last.get(i, ""), day)
        passes = brussels.accredited()
        self.entries = {i: {"id": i, "name": brussels.tidy(r["name"]), "country": r["country"], "since": r["alta"], "meetings": seen[i], "last": last.get(i, ""), "passes": passes[i], "cost": brussels.cost_range(r["cost"]) if r["interest"] == brussels.OWN else None}
                        for i, r in entries.items() if r["cat"] == "Companies & groups" or i in {*BRUSSELS.values(), *BRUSSELS_FIRMS.values(), *BRUSSELS_PARENTS.values()}}
        taken = set()
        known = {**BRUSSELS, **{self.key(n): i for n, i in BRUSSELS_FIRMS.items() if n in self.names}, **{f"lei:{c}": i for c, i in BRUSSELS_PARENTS.items()}}
        for key, i in known.items():
            add(key, "ue", self.entries[i] | {"by": "revisada"})
            taken.add(i)
        by_name = defaultdict(list)
        for i, r in entries.items():
            if r["cat"] == "Companies & groups" and i not in taken:
                by_name[plain(r["name"])].append(i)
        roots = {f"lei:{top(c, self.registry)}" for c in self.lei.values()} & set(self.found) - set(known)
        for key in sorted(roots):
            hit = by_name.get(plain(self.registry[key[4:]]["name"]), [])
            if len(hit) == 1 and len(plain(self.registry[key[4:]]["name"])) > 3:
                add(key, "ue", self.entries[hit[0]] | {"by": "matriz"})
                taken.add(hit[0])
        for i, r in entries.items():
            n = self.bridge.get(tight(r["name"])) if r["country"] == "SPAIN" and i not in taken and r["cat"] == "Companies & groups" else None
            if n:
                add(self.key(n), "ue", self.entries[i] | {"by": "nombre"})

    def kinds(self, key: str) -> list[str]:
        v = self.found.get(key, {})
        return [k for k in KINDS if (any(v.get(x) for x in ("cat", "val", "mad", "ue")) if k == "lob" else v.get(k))]

    def won(self, key: str) -> float:
        return sum(self.firms[n]["eur"] for n in self.found.get(key, {}).get("con", ()))

    def got(self, key: str) -> float:
        return sum(money(self.grants[n]["total"]) for n in self.found.get(key, {}).get("sub", ()))


def union(key: str) -> bool:
    """A joint venture (UTE) of different groups with a tax number of its own: it is not a company, and its money is told apart."""
    return key[0] == "U" and bool(LEGAL_NIF.match(key))


# --- joint ventures with other companies -------------------------------------------------------------------------------------

JOINT = """mate is not null or (wnif like 'U%' and wnif not like 'US%')
           or (not regexp_matches(coalesce(wnif, ''), '^[A-HJNP-W][0-9]{7}[0-9A-J]$') and regexp_matches(upper(winner), '(^|[^A-Z])U[.,]? ?T[.,]? ?E($|[^A-Z])|UNI[OÓ]N TEMPORAL'))"""


def ventures(con) -> list[dict]:
    """Every award to a joint venture (UTE), by joint venture, the biggest first.

    A joint venture is published with a tax number of its own, with the one of a member (`mate`) or, before it is set up, with no valid
    number at all: then its name says it is one."""
    cols = ("mate", "nif", "name", "n", "eur", "buyer", "bnif", "title", "link", "last")
    rows = con.execute(f"""with s as (select *, coalesce(mate, '') m, case when mate is null and regexp_matches(coalesce(wnif, ''), '^U[0-9]{{7}}[0-9A-J]$') then wnif else '' end u from spend where {JOINT})
                           select m, u, arg_max(coalesce(case when u <> '' then sname end, winner), money) name, count(*) n, coalesce(sum(money), 0)::double eur, arg_max(coalesce(bname, buyer), money) buyer, arg_max(bnif, money) bnif, arg_max(title, money) title,
                                  arg_max(link, money) link, max(awarded)::varchar last
                           from (select s.*, t.buyer from s join tenders t using (entry_id) order by money desc nulls last, link, result_n) group by m, u, case when u = '' then upper(winner) end order by eur desc, u, m, name""").fetchall()
    return [dict(zip(cols, r)) for r in rows if r[2]]


# A first name at the start of a partner without a legal form that is not the name of any company: a person, who is never named.
GIVEN = set("""adrian agustin aitor alberto alejandro alex alfonso alfredo alicia alvaro ana andrea andres angel angela antonia antonio beatriz benito borja carlos carmen catalina cesar cristian cristina daniel david diego dolores domingo
    eduardo elena emilio encarnacion enrique ernesto esteban eugenio eva felipe felix fernando francisca francisco gabriel gerardo gonzalo gregorio guillermo hector hugo ignacio iker inmaculada irene isabel isidro ismael ivan jaime javier
    jesus joan joaquin jordi jorge jose josefa josep juan julia julian julio laura lorenzo lucia luis luisa manuel manuela marc marcos maria mariano mario marta martin mercedes miguel mikel monica montserrat nicolas nuria oscar pablo paula
    pedro pere pilar rafael ramon raquel raul ricardo roberto rocio rodrigo rosa ruben salvador santiago sara sebastian sergio silvia susana teresa tomas vicente victor xavier yolanda""".split())


def nobody(name: str, known: set[str]) -> str:
    """The name of a joint venture with its private partners as 'un particular'."""
    for x in {seg.strip(" .:'\"") for cut in partners(name) for seg in cut}:
        words = norm(x).split()
        if 2 <= len(words) <= 5 and words[0] in GIVEN and tight(x) not in known and not re.search(re.escape(x) + r"[\s,.]*(?:S\.? ?[ALC]\.? ?[ULP]?\b|S\.? ?COOP|e hijos|y c[ií]a|hermanos|hnos)", name, re.I):
            name = name.replace(x, "un particular")
    return name


def unions(w: World, rows: list[dict]) -> dict[str, list[dict]]:
    """The joint ventures with other companies each group of GROUPS takes part in, the biggest first.

    A group takes part in one if it was published with the number of one of its companies (`nif`), if the name carries the brand of the
    group or the whole name of one of its companies (`nombre`), or if the accounts of the group list it (`cuentas`), which also say its
    share. The whole award is given: the official data never say the split. The ones of companies of a single group are hers already
    (`ute` in members()) or, without a number of their own, 100 %."""
    share = {slug: shares(g.accounts) for slug, g in GROUPS.items() if g.accounts in VENTURES}
    own = names_of(w.member, w.names)
    long = {slug: {x for x in names if len(x) >= LONG} for slug, names in own.items()}
    out: dict[str, list[dict]] = defaultdict(list)
    known = {tight(x) for x in w.names.values()}
    for r in rows:
        if r["nif"] in w.member:
            continue
        words, whole, short = norm(r["name"]), tight(r["name"]), venture(r["name"])
        parts = {tight(x) for cut in partners(r["name"]) for x in cut}
        alone = inner(r["name"], own)
        found = {}
        for slug in GROUPS:
            mine = r["mate"] and w.member.get(r["mate"], ("",))[0] == slug
            pct = share.get(slug, {}).get(short) if re.search(r"\bute\b", words) else None
            if mine or pct is not None or (slug in WORDS and WORDS[slug].search(words)) or parts & own.get(slug, set()) or any(x in whole for x in long.get(slug, ())):
                found[slug] = "nif" if mine else "nombre" if pct is None else "cuentas", 100.0 if alone == slug else pct
        for slug, (by, pct) in found.items():
            out[slug].append({**r, "name": nobody(contracts.company(r["name"]), known), "by": by, "share": pct, "with": sorted(set(found) - {slug})})
    return out


def joint(w: World, rows: list[dict]) -> dict:
    """What joint ventures of different companies won: all of them, and the ones where at least one group of GROUPS is known to be."""
    rows = [r for r in rows if r["nif"] not in w.member]
    known = {(r["mate"], r["nif"], r["link"]) for v in w.unions.values() for r in v}
    hit = [r for r in rows if (r["mate"], r["nif"], r["link"]) in known]
    mine = [n for n, (_, why) in w.member.items() if why == "ute" and n in w.firms]
    return {"n": sum(r["n"] for r in rows), "eur": round(sum(r["eur"] for r in rows)), "unions": len(rows), "known": len(hit), "known_eur": round(sum(r["eur"] for r in hit)), "inner": len(mine), "inner_eur": round(sum(w.firms[n]["eur"] for n in mine))}


# --- size and lobby registers ---------------------------------------------------------------------------------------------

def bands(w: World) -> list[dict]:
    """Groups in order of what they won in contracts, by bands: how many are in a lobby register and how much of the money they hold."""
    order = sorted((k for k, v in w.found.items() if v.get("con") and w.won(k) > 0 and not union(k)), key=lambda k: (-w.won(k), k))
    out = []
    for a, b in BANDS:
        s = order[a - 1:b]
        hit = [k for k in s if "lob" in w.kinds(k)]
        out.append({"from": a, "to": b or len(order), "groups": len(s), "lobby": len(hit), "eur": round(sum(map(w.won, s))), "lobby_eur": round(sum(map(w.won, hit)))})
    return out


# --- like for like ----------------------------------------------------------------------------------------------------------

DRAWS = 400                                        # repetitions for the margin of error, drawing whole groups and not contracts
HEALTH = "33"                                      # CPV division of medicines and medical devices: patents leave one possible seller
OUTCOMES = {
    # A single candidate, in the lots where anyone could bid.
    "solo": "select bnif, wnif, kind, cpv, size, single::double y, n_winners from alone",
    # Awarded without a public call.
    "sin": "select bnif, wnif, kind, cpv, size, direct::double y, n_winners from nego",
    # Discount over the highest price announced, in open tenders.
    "rebaja": """select bnif, wnif, kind, cpv, case when budget < 60000 then 'a' when budget < 140000 then 'b' when budget < 1000000 then 'c' else 'd' end size, 1 - amt / budget y, n_winners
                 from aw where proc in ('1', '9') and sys = '0' and offers >= 1 and amt > 0 and budget > 0 and amt / budget between 0.2 and 1.001""",
}


def alike(cell, who, hit, y, draws: int = DRAWS) -> dict:
    """What the marked groups get against the rest in the same cell (same buyer, purchase and size), weighted by the marked awards.

    Only the cells with awards of both kinds count. The margin repeats the sum drawing whole groups, since the awards of one group
    are not independent of each other."""
    n = int(cell.max()) + 1

    def once(weight):
        n1, s1 = numpy.bincount(cell, weight * hit, n), numpy.bincount(cell, weight * hit * y, n)
        n0, s0 = numpy.bincount(cell, weight * ~hit, n), numpy.bincount(cell, weight * ~hit * y, n)
        ok = (n1 > 0) & (n0 > 0)
        total = n1[ok].sum()
        return s1[ok].sum() / total, (n1[ok] * s0[ok] / n0[ok]).sum() / total, total
    a, b, used = once(numpy.ones(len(y)))
    rng, diff = numpy.random.default_rng(20261223), []
    for _ in range(draws):
        x = once(rng.poisson(1, int(who.max()) + 1)[who].astype(float))
        diff.append(x[0] - x[1])
    low, high = numpy.percentile(diff, [2.5, 97.5])
    return {"n": int(hit.sum()), "used": int(used), "raw": [float(y[hit].mean()), float(y[~hit].mean())], "like": [float(a), float(b)], "diff": float(a - b), "low": float(low), "high": float(high)}


def compare(con, w: World) -> dict:
    """The same purchase, won by a group of each list and by the rest: single candidates, awards without a call and discount."""
    import pandas
    out: dict[str, dict] = {m: {} for m in MARKS}
    for what, sql in OUTCOMES.items():
        df = con.execute(f"select * exclude (n_winners) from ({sql}) where wnif is not null and n_winners = 1 order by all").df()
        df = df[df["wnif"].map(lambda n: n in w.firms and not union(w.key(n)))].reset_index(drop=True)                     # companies only: no people, no joint ventures of several groups
        code = lambda *cols: pandas.factorize(pandas.MultiIndex.from_arrays([df[c].fillna("") if isinstance(c, str) else c for c in cols]))[0]      # noqa: E731
        cpv = df["cpv"].fillna("")
        key = {n: w.key(n) for n in df["wnif"].unique()}
        kinds = {k: w.kinds(k) for k in set(key.values())}
        who, y = pandas.factorize(df["wnif"].map(key))[0], df["y"].to_numpy(float)
        cells = {"cpv2": code("bnif", "kind", cpv.str[:2], "size"), "cpv4": code("bnif", "kind", cpv.str[:4], "size")}
        rest = (cpv.str[:2] != HEALTH).to_numpy()
        for m in MARKS:
            hit = df["wnif"].map({n: m in kinds[k] for n, k in key.items()}).to_numpy(bool)
            cut = lambda c, mask: alike(pandas.factorize(cells[c][mask])[0], pandas.factorize(who[mask])[0], hit[mask], y[mask])                      # noqa: E731
            every = numpy.ones(len(y), bool)
            out[m][what] = {"cpv2": cut("cpv2", every), "cpv4": cut("cpv4", every), "resto": cut("cpv4", rest), "salud": cut("cpv4", ~rest)} if m == "lob" else {"cpv4": cut("cpv4", every)}
    return out


# --- Catalonia: meetings with a department and contracts of that same department ----------------------------------------------

YEAR = 365
PAIR = ("2024-01-01", "2025-11-30")                # awards with a whole year of agenda before and after them
FIRST = ("2024-01-01", "2025-08-31")               # first meetings with a whole year of contracts before and after them
QUIET = 2 * YEAR                                   # "first": none with that department in the two years before
SMALL = 15000                                      # minor contracts stay out of the before and after of the first meeting


def department(name: str) -> str:
    """Area of a body that awards contracts, as the pages of the agenda name it."""
    return "salud" if name.startswith("ICS") else "educacion" if name.startswith("Consorci d'Educ") else catalunya.area(name) if name else ""


def catalonia(w: World) -> dict:
    """Did the groups that win contracts of a department meet it, before or after? And what changes after the first meeting?"""
    import duckdb
    nif = {r["organizacion"]: r["nif"] or w.bridge.get(tight(r["organizacion"])) for r in w.cat}
    agenda = catalunya.Agenda()
    meet: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in agenda.rows:
        n = nif.get(agenda.name(r["key"])) if r["group"] and r["meeting"] and agenda.found(r) else None
        if n:
            meet[(w.key(n), r["area"])].append(r["day"])
    for v in meet.values():
        v.sort()
    db = duckdb.connect()
    catalunya.awards(db, ("2023", "2024", "2025", "2026"))
    rows = [(w.key(n), department(dep), day, float(eur)) for n, dep, day, eur in db.execute("select nif, dep, d, eur from one where dep <> '' order by all").fetchall()]
    joint = [r[3] for r in rows if union(r[0]) and PAIR[0] <= r[2] <= PAIR[1]]                                                # nobody says who met on behalf of a joint venture
    rows = [r for r in rows if not union(r[0])]
    shift = lambda day, n: (date.fromisoformat(day) + timedelta(n)).isoformat()                                                   # noqa: E731
    met = lambda days, a, b: (i := bisect.bisect_left(days, a)) < len(days) and days[i] < b                                       # noqa: E731  a <= day < b
    area: dict[str, dict] = defaultdict(lambda: {"n": 0, "eur": 0.0, "before": 0.0, "after": 0.0, "n_before": 0, "n_after": 0, "groups": set(), "met": set()})
    pairs: dict[tuple[str, str], float] = defaultdict(float)
    for k, a, day, eur in rows:
        if PAIR[0] <= day <= PAIR[1]:
            days, x = meet.get((k, a), []), area[a]
            before, after = met(days, shift(day, -YEAR), day), met(days, day, shift(day, YEAR))
            x["n"], x["eur"], x["n_before"], x["n_after"] = x["n"] + 1, x["eur"] + eur, x["n_before"] + before, x["n_after"] + after
            x["before"], x["after"] = x["before"] + eur * before, x["after"] + eur * after
            x["groups"].add(k)
            if before:
                x["met"].add(k)
                pairs[(k, a)] += eur
    total = lambda f: sum(x[f] for x in area.values())                                                                            # noqa: E731
    # The first meeting of a group with a department after two years without any: what it won there the year before and the year after,
    # and what it won in the other departments over the same two years.
    won = defaultdict(list)
    for k, a, day, eur in rows:
        if eur >= SMALL:
            won[k].append((day, a))
    first = []
    for (k, a), days in sorted(meet.items()):
        day = next((d for i, d in enumerate(days) if FIRST[0] <= d <= FIRST[1] and (i == 0 or d >= shift(days[i - 1], QUIET))), None)
        if day:
            lo, hi, own, other = shift(day, -YEAR), shift(day, YEAR), [0, 0], [0, 0]
            for d, x in won.get(k, ()):
                if lo <= d < hi:
                    (own if x == a else other)[d >= day] += 1
            first.append((k, *own, *other))
    m = numpy.array([x[1:] for x in first], float)
    s = m.sum(0)
    rng, draws = numpy.random.default_rng(20261223), []
    group = numpy.unique([x[0] for x in first], return_inverse=True)[1]
    for _ in range(2000):
        t = (m * rng.poisson(1, group.max() + 1)[group][:, None]).sum(0)
        draws.append((t[1] / t[0], t[1] / t[0] / (t[3] / t[2])))
    margin = numpy.percentile(numpy.array(draws), [2.5, 97.5], axis=0)
    return {
        "from": PAIR[0], "to": PAIR[1], "n": total("n"), "eur": round(total("eur")), "before": round(total("before")), "after": round(total("after")), "n_before": total("n_before"), "n_after": total("n_after"), "joint": [len(joint), round(sum(joint))],
        "areas": [{"id": a, "name": catalunya.AREA[a], "n": x["n"], "eur": round(x["eur"]), "before": round(x["before"]), "after": round(x["after"]), "groups": len(x["groups"]), "met": len(x["met"])} for a, x in sorted(area.items(), key=lambda z: -z[1]["eur"])],
        "pairs": [{"key": k, "area": catalunya.AREA[a], "eur": round(e), "meetings": len(meet[(k, a)])} for (k, a), e in sorted(pairs.items(), key=lambda z: (-z[1], z[0]))[:15]],
        "first": {"from": FIRST[0], "to": FIRST[1], "pairs": len(first), "groups": len({x[0] for x in first}), "any": int((m[:, 0] + m[:, 1] > 0).sum()), "won_before": int((m[:, 0] > 0).sum()), "won_after": int((m[:, 1] > 0).sum()),
                  "only_after": int(((m[:, 0] == 0) & (m[:, 1] > 0)).sum()), "only_before": int(((m[:, 0] > 0) & (m[:, 1] == 0)).sum()), "awards": [int(x) for x in s],
                  "ratio": [float(s[1] / s[0]), *map(float, margin[:, 0])], "against": [float(s[1] / s[0] / (s[3] / s[2])), *map(float, margin[:, 1])]},
    }


# --- the pages --------------------------------------------------------------------------------------------------------------

def stakes() -> dict[str, float]:
    """Share of each group in the hands of the State holding, as its page says."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", (RAW / "listas/sepi.html").read_text(encoding="utf-8"))))
    out = {}
    for name, slug in STAKES.items():
        m = re.search(rf"\b{re.escape(name)} https?://\S+ Participación:\s?(\d+,\d+)%", text)
        if not m:
            raise SystemExit(f"empresas_build: the page of SEPI no longer gives the stake in {name}")
        out[slug] = float(m[1].replace(",", "."))
    return out


def firms(w: World, key: str) -> list[str]:
    """Tax numbers of a group with any record, the ones that won the most public money first."""
    v = w.found.get(key, {})
    nifs = {*v.get("con", ()), *v.get("sub", ()), *(r["nif"] for k in ("cat", "val", "mad", "mul", "vet") for r in v.get(k, ()) if r["nif"])}
    worth = lambda n: (w.firms[n]["eur"] + w.firms[n]["minors_eur"] if n in w.firms else 0, money(w.grants[n]["total"]) if n in w.grants else 0)      # noqa: E731
    return sorted(nifs, key=lambda n: (*(-x for x in worth(n)), n))


def with_page(w: World, key: str) -> bool:
    """A page needs several companies and several registers; a single company already has its own in contracts or grants."""
    kinds, eur = w.kinds(key), w.won(key) + w.got(key)
    return key in GROUPS and len(firms(w, key)) > 1 and (len(kinds) >= 3 and eur >= 10e6 or len(kinds) >= 4 and eur >= 1e6)


def called(w: World, key: str) -> str:
    """The name of a key for a reader. A parent that the registry writes in another alphabet goes by its main company."""
    if key in GROUPS:
        return GROUPS[key].name
    nifs = firms(w, key)
    name = w.title(key)
    if key.startswith("lei:") and (len(nifs) == 1 or not re.search(r"[A-Za-z]{2}", name)):
        return w.names[nifs[0]]
    return contracts.company(name) if key.startswith("lei:") else name


def summary(w: World, key: str) -> dict:
    """One row per group: what stands in each register."""
    v = w.found.get(key, {})
    f = [w.firms[n] for n in v.get("con", ())]
    return {"key": key, "name": called(w, key), "firms": len(firms(w, key)), "n": sum(x["lots"] for x in f), "eur": round(sum(x["eur"] for x in f), 2), "direct_eur": round(sum(x["direct_eur"] or 0 for x in f), 2),
            "minors": sum(x["minors"] for x in f), "minors_eur": round(sum(x["minors_eur"] for x in f), 2), "sub": round(w.got(key), 2),
            "cat": sum(int(r["reuniones"]) for r in v["cat"]) if v.get("cat") else None, "val": sum(int(r["actividades_de_influencia"]) for r in v["val"]) if v.get("val") else None,
            "mad": sum(int(r["actos_con_actividad_de_lobby"]) for r in v["mad"]) if v.get("mad") else None, "ue": sum(r["meetings"] for r in v["ue"]) if v.get("ue") else None,
            "ute": w.ute.get(key) or [sum(x["shared_n"] or 0 for x in f), round(sum(x["shared_eur"] or 0 for x in f))],
            "pue": len(v.get("pue", ())), "mul": len(v.get("mul", ())), "mul_eur": round(sum(money(r["multa_eur"]) for r in v.get("mul", ()))), "mul_today": round(sum(money(r["multa_hoy_eur"]) for r in v.get("mul", ()))), "vet": len(v.get("vet", ()))}


def sheets(con, w: World) -> list[dict]:
    """Everything a group page shows, the groups with more money in contracts first."""
    import pandas
    keys = sorted((k for k in GROUPS if with_page(w, k)), key=lambda k: (-w.won(k), k))
    con.register("mine_df", pandas.DataFrame([(n, k) for k in keys for n in w.found[k].get("con", ())], columns=["nif", "g"]))
    con.execute("create or replace temp table mine as select * from mine_df")

    def grouped(sql: str) -> dict[str, list[list]]:
        out = defaultdict(list)
        for g, *r in con.execute(sql).fetchall():
            out[g].append([float(x) if isinstance(x, Decimal) else str(x) if isinstance(x, date) else x for x in r])
        return out
    years = grouped("select g, y, count(*), sum(money) from spend join mine on nif = wnif group by all order by all")
    buyers = grouped("""select g, bnif, any_value(coalesce(bname, buyer)), count(*), sum(money) e from (select s.*, t.buyer from spend s join tenders t using (entry_id)) join mine on nif = wnif group by g, bnif, case when bnif is null then buyer end
                        qualify row_number() over (partition by g order by sum(money) desc nulls last, bnif, any_value(buyer)) <= 10 order by g, e desc nulls last, bnif, 3""")
    big = grouped("""select g, wnif, bnif, bname, title, money, offers, proc, awarded, link from spend join mine on nif = wnif where money > 0
                     qualify row_number() over (partition by g order by money desc, link, result_n) <= 10 order by g, money desc, link, result_n""")
    many = {g: x for g, x in con.execute("select g, count(distinct coalesce(bnif, entry_id)) from spend join mine on nif = wnif group by 1").fetchall()}
    usual = {g: (int(a), float(b)) for g, a, b in con.execute("select g, sum(direct), sum(expected) from nego join mine on nif = wnif group by 1").fetchall()}
    sectors = grouped("select g, left(cpv, 2) d, count(*) c, sum(money) e from spend join mine on nif = wnif group by g, left(cpv, 2) qualify row_number() over (partition by g order by sum(money) desc nulls last, left(cpv, 2)) <= 4 order by g, e desc nulls last, d")
    stake, out = stakes(), []
    for k in keys:
        v, g = w.found[k], GROUPS[k]
        f = [w.firms[n] for n in v.get("con", ())]
        ute = w.unions.get(k, [])
        part = [r for r in ute if r["share"] and r["share"] < 100]
        total = lambda c: sum(x[c] or 0 for x in f)                                                                              # noqa: E731
        fine = lambda r: [r["expediente"], r["caso"], r["fecha_decision"], r["empresa"], money(r["multa_eur"]), r["resultado"], money(r["multa_hoy_eur"]) if r["multa_hoy_eur"] else None, r["enlace_expediente"]]      # noqa: E731
        ban = lambda r: [r["empresa"], r["quien"], r.get("organismo") or r.get("pais"), r.get("donde") or r.get("decide"), r.get("motivo") or r.get("motivos"), r["desde"], r["hasta"], r.get("fuente") or ""]              # noqa: E731
        out.append({**summary(w, k), "slug": k, "also": g.also, "kinds": w.kinds(k), "stake": stake.get(k),
                    "members": [[n, w.names[n], MOVED[n][1] if n in MOVED else w.member[n][1] if n in w.member else "", *(([x["lots"], round(x["eur"]), x["direct_n"], x["minors"], round(x["minors_eur"])] if (x := w.firms.get(n)) else [0, 0, 0, 0, 0])), round(money(w.grants[n]["total"])) if n in w.grants else 0] for n in firms(w, k)],
                    "buyers": many.get(k, 0), "years": years.get(k, []), "top": buyers.get(k, []), "big": [[*r[:3], contracts.cut(r[3] or "", 160), *r[4:]] for r in big.get(k, [])], "sectors": sectors.get(k, []),
                    "solo": [total("single_base"), total("single_n"), round(total("single_exp"), 1)], "direct": [total("direct_n"), *usual.get(k, (0, 0.0))], 
                    "unions": [[r["name"], r["n"], round(r["eur"]), r["buyer"], r["bnif"], contracts.cut(r["title"] or "", 160), r["link"], r["last"], r["share"], r["by"], r["with"]] for r in ute[:10]], "share": [sum(r["n"] for r in part), round(sum(r["eur"] for r in part)), round(sum(r["eur"] * r["share"] / 100 for r in part))],
                    "sub_years": [[y, round(sum(money(w.grants[n][y]) for n in v.get("sub", ())))] for y in GRANT_YEARS],
                    "lobby": {"cat": [[r["organizacion"], r["ficha"], int(r["reuniones"]), r["primer_apunte"], r["ultimo_apunte"], r["departamento_principal"]] for r in v.get("cat", ())],
                              "val": [[contracts.company(r["organizacion"]), int(r["actividades_de_influencia"]), int(r["cargos_distintos"])] for r in v.get("val", ())], "mad": [[contracts.company(r["organizacion"]), int(r["actos_con_actividad_de_lobby"])] for r in v.get("mad", ())],
                              "ue": [[r["id"], r["name"], r["country"], r["since"], r["meetings"], r["last"], r["passes"], r["cost"], r["by"]] for r in v.get("ue", ())]},
                    "permits": [[r["cargo"], r["ministerio"], r["fecha_cese"], r["destino"], r["fecha_autorizacion"]] for r in sorted(v.get("pue", ()), key=lambda r: r["fecha_autorizacion"], reverse=True)],
                    "fines": [fine(r) for r in sorted(v.get("mul", ()), key=lambda r: (r["fecha_decision"], r["expediente"], r["empresa"]), reverse=True)], "bans": [ban(r) for r in v.get("vet", ())]})
    return out


def elsewhere(w: World, pages: set[str]) -> dict[str, dict]:
    """For the pages that other sections already have about one company: its group, or what the other registers say of it."""
    j = lambda name: json.loads((DATA / name).read_text(encoding="utf-8"))                                                       # noqa: E731
    own = {x["nif"] for x in j("contratos/empresas.json")} | {r["nif"] for r in w.grants.values() if r["ficha"]} | {r["nif"] for r in w.cat if r["nif"] and r["ficha"]}
    out = {}
    for n in sorted(own):
        key = w.key(n)
        v = w.found.get(key, {})
        mine = lambda kind: [r for r in v.get(kind, ()) if r["nif"] == n or len(firms(w, key)) == 1]                              # noqa: E731
        row = {"group": [key, GROUPS[key].name] if key in pages else None, "eur": round(w.firms[n]["eur"]) if n in w.firms else 0, "n": w.firms[n]["lots"] if n in w.firms else 0, "sub": round(money(w.grants[n]["total"])) if n in w.grants else 0,
               "cat": [[r["ficha"], int(r["reuniones"])] for r in mine("cat")], "val": sum(int(r["actividades_de_influencia"]) for r in mine("val")) if mine("val") else None, "mad": sum(int(r["actos_con_actividad_de_lobby"]) for r in mine("mad")) if mine("mad") else None,
               "ue": [[r["id"], r["meetings"]] for r in v.get("ue", ())] if len(firms(w, key)) == 1 or key in GROUPS else [], "pue": len(v.get("pue", ())) if len(firms(w, key)) == 1 or key in GROUPS else 0,
               "mul": [[r["caso"], r["enlace_expediente"], money(r["multa_eur"]), r["resultado"]] for r in mine("mul")], "vet": [[r["quien"], r["hasta"]] for r in mine("vet")]}
        row = {k: x for k, x in row.items() if x}
        if set(row) - {"eur", "n", "sub"}:
            out[n] = row
    return out


def write(name: str, rows: list[dict]) -> None:
    OPEN.mkdir(parents=True, exist_ok=True)
    with (OPEN / name).open("w", encoding="utf-8", newline="") as fh:
        t = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        t.writeheader()
        t.writerows({k: "" if x is None else contracts.tidy(x) for k, x in r.items()} for r in rows)
    print(f"empresas_build: {name}: {len(rows):,} rows, {(OPEN / name).stat().st_size / 1e6:.1f} MB")


def main() -> None:
    con = connect()
    w = World(con)
    pages = sheets(con, w)
    slugs = {p["slug"] for p in pages}
    rows = {k: summary(w, k) for k in w.found}
    order = sorted(rows, key=lambda k: (-rows[k]["eur"], -rows[k]["sub"], k))
    kinds = {k: w.kinds(k) for k in rows}
    yes = lambda v: "si" if v else "no"                                                                                         # noqa: E731
    listed = [k for k in order if not union(k) and (set(kinds[k]) & {"lob", "pue", "mul", "vet"} or rows[k]["eur"] >= 5e6)]
    write("grupos.csv", [{"clave": k.removeprefix("lei:"), "grupo_o_empresa": r["name"], "empresas_con_registros": r["firms"], "adjudicaciones": r["n"], "importe_adjudicado_eur": r["eur"], "sin_publicidad_eur": r["direct_eur"], "uniones_temporales": r["ute"][0], "uniones_temporales_eur": r["ute"][1], "contratos_menores": r["minors"], "contratos_menores_eur": r["minors_eur"],
                          "subvenciones_eur": r["sub"], "lobby_cataluna": yes(r["cat"] is not None), "reuniones_generalitat": r["cat"], "lobby_comunitat_valenciana": yes(r["val"] is not None), "lobby_madrid_ciudad": yes(r["mad"] is not None), "lobby_union_europea": yes(r["ue"] is not None), "reuniones_comision_europea": r["ue"],
                          "registro_ue": " ".join(x["id"] for x in w.found[k].get("ue", ())), "permisos_a_ex_altos_cargos": r["pue"], "multas_cnmc": r["mul"], "multas_cnmc_eur": r["mul_eur"], "prohibiciones": r["vet"], "ficha": f"/empresas/{k}/" if k in slugs else ""} for k in listed for r in [rows[k]]])
    many = [(k, n) for k in listed if rows[k]["firms"] > 1 for n in firms(w, k)]
    write("empresas.csv", [{"nif": n, "empresa": w.names[n], "clave": k.removeprefix("lei:"), "grupo": rows[k]["name"], "por_que": w.member[n][1] if n in w.member else "matriz", "adjudicaciones": f["lots"] if f else 0, "importe_adjudicado_eur": round(f["eur"], 2) if f else 0,
                            "contratos_menores": f["minors"] if f else 0, "contratos_menores_eur": round(f["minors_eur"], 2) if f else 0, "subvenciones_eur": round(money(w.grants[n]["total"]), 2) if n in w.grants else 0} for k, n in many for f in [w.firms.get(n)]])
    write("uniones.csv", [{"clave": k, "grupo": GROUPS[k].name, "union": r["name"], "nif_union": r["nif"], "adjudicaciones": r["n"], "importe_adjudicado_eur": round(r["eur"], 2), "parte_del_grupo_pct": r["share"], "como_consta": WAYS[r["by"]], "otros_grupos": "; ".join(GROUPS[x].name for x in r["with"]),
                           "mayor_contrato": r["title"], "organismo": r["buyer"], "ultima_adjudicacion": r["last"], "enlace": r["link"]} for k in sorted(w.unions) for r in w.unions[k]])
    cross, cat = compare(con, w), catalonia(w)
    write("comparacion.csv", [{"empresas": MARKS[m], "resultado": NAMES[o], "comparacion": CELLS[c], "adjudicaciones": r["n"], "comparables": r["used"], "sin_igualar": round(r["raw"][0], 5), "resto_sin_igualar": round(r["raw"][1], 5), "igual_compra": round(r["like"][0], 5), "resto_igual_compra": round(r["like"][1], 5),
                               "diferencia": round(r["diff"], 5), "margen_desde": round(r["low"], 5), "margen_hasta": round(r["high"], 5)} for m, x in cross.items() for o, y in x.items() for c, r in y.items()])
    write("reuniones-y-contratos.csv", [{"departamento": a["name"], "adjudicaciones": a["n"], "importe_eur": a["eur"], "con_reunion_en_el_ano_anterior_eur": a["before"], "con_reunion_en_el_ano_siguiente_eur": a["after"], "empresas": a["groups"], "empresas_con_reunion_anterior": a["met"]} for a in cat["areas"]])
    won = [k for k in order if rows[k]["n"] and not union(k)]
    apart = joint(w, w.ventures)
    lobby = [k for k in won if "lob" in kinds[k]]
    nat = json.loads((DATA / "contratos/nacional.json").read_text(encoding="utf-8"))
    data = {
        "since": SINCE, "last": nat["coverage"]["last"], "read": max(nat["coverage"]["read"], READ), "gleif": json.loads((RAW / "manifest.json").read_text())["published"][:10],
        "total": {"groups": len(won), "eur": round(sum(rows[k]["eur"] for k in won)), "lobby": len(lobby), "lobby_eur": round(sum(rows[k]["eur"] for k in lobby)), "pages": len(pages), "members": len(w.member), "top100_eur": round(sum(rows[k]["eur"] for k in won[:100])), "unions": apart},
        "bands": bands(w), "compare": cross, "catalonia": cat | {"pairs": [p | {"name": called(w, p["key"]), "page": p["key"] in slugs, "key": firms(w, p["key"])[0]} for p in cat["pairs"]]},
        "top": [rows[k] | {"kinds": kinds[k], "page": k in slugs, "nif": firms(w, k)[0], "stake": stakes().get(k)} for k in won[:TOP]],
        "counts": {x: sum(x in kinds[k] for k in rows) for x in KINDS}, "groups": pages,
    }
    for name, x in (("empresas.json", data), ("empresas-consta.json", elsewhere(w, slugs))):
        (DATA / name).write_text(json.dumps(contracts.tidy(x), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"empresas_build: {name}: {(DATA / name).stat().st_size / 1e6:.2f} MB")
    (DATA / "empresas-catalogo.json").write_text(json.dumps(columns.entry(data), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"empresas_build: {len(pages)} group pages; {len(lobby):,} of {len(won):,} groups that win contracts are in a lobby register and hold {100 * data['total']['lobby_eur'] / data['total']['eur']:.1f} % of the money")


if __name__ == "__main__":
    main()
