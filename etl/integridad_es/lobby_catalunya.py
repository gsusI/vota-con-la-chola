"""Catalonia: who meets the senior officials of the Generalitat, about what, and what they receive from it.

Input: the raw files of lobby_fetch.py. Output of `build()`: one dict for the pages and the rows of the open tables.

Unit of count. Each row of the official agenda is ONE official, ONE group, ONE act: «un apunte». If two officials go to
the same meeting there are two rows, and if three groups go, three. `reuniones` are the rows whose activity is «Reunió»
(the rest are acts: inaugurations, awards, visits). Rows whose group is an administration, a university or a public
body, or that name no group, are counted apart: those bodies have no duty to register.
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

from etl.integridad_es import lobby_alias as alias
from etl.integridad_es import lobby_nif as nifs
from etl.integridad_es import lobby_temas as temas
from etl.integridad_es.lobby_alias import norm, tight

RAW = Path("etl/data/raw/integridad/lobby")
YEARS = [str(y) for y in range(2016, 2027)]
WINDOW = ("2023", "2024", "2025")     # full years with contracts, subsidies and meetings
MIN_PAGE, MAX_PAGES = 25, 300

# Departments change name with every government: one area per subject, in the order of the page.
AREAS: list[tuple[str, str, str]] = [
    ("agricultura", "Agricultura, ganadería, pesca y alimentación", r"agricultura|accio climatica"),
    ("presidencia", "Presidencia", r"^departament de la presidencia"),
    ("empresa", "Empresa y trabajo", r"^departament d empresa"),
    ("social", "Derechos sociales", r"drets socials|afers socials"),
    ("territorio", "Territorio, vivienda y transportes", r"territori"),
    ("cultura", "Cultura", r"^departament de cultura"),
    ("educacion", "Educación", r"d educacio|d ensenyament"),
    ("salud", "Salud", r"^departament de salut"),
    ("president", "Presidente de la Generalitat", r"^president de la generalitat"),
    ("exterior", "Acción exterior y Unión Europea", r"exterior"),
    ("economia", "Economía y hacienda", r"economia i (hisenda|finances)"),
    ("justicia", "Justicia", r"^departament de justicia"),
    ("igualdad", "Igualdad y feminismo", r"igualtat"),
    ("interior", "Interior", r"d interior"),
    ("deportes", "Deportes", r"d esports"),
    ("digital", "Administración pública y políticas digitales (hasta 2021)", r"politiques digitals i administracio|governacio"),
    ("universidades", "Investigación y universidades", r"recerca i universitats"),
    ("lengua", "Política lingüística", r"politica linguistica"),
    ("otros", "Otros organismos", r""),
]
_AREAS = [(k, re.compile(p)) for k, _, p in AREAS]
AREA = {k: n for k, n, _ in AREAS}
STATUS = {"si": "Inscrito", "tramite": "Trámite iniciado", "no": "No inscrito, de baja o exento", "nd": "Sin publicar"}


def rows(name: str) -> list[dict]:
    with (RAW / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def area(department: str) -> str:
    # The name of one department of 2021 came with its accents broken.
    n = norm(department.encode("latin-1", "ignore").decode("utf-8", "ignore") if "Ã" in department else department)
    return next(k for k, p in _AREAS if p.search(n))


def status(text: str) -> str:
    n = norm(text)
    if not n:
        return "nd"
    if n.startswith(("inscrit", "alta manual")):
        return "si"
    return "tramite" if n.startswith(("en proces", "declaracio")) else "no"


def act_id(row_id: str) -> str:
    """racc-<act>-<group> -> racc-<act>: the same act once, whatever the number of groups in it."""
    p = row_id.split("-")
    return "-".join(p[:2]) if len(p) == 3 else row_id


def person(name: str) -> str:
    """Key for one official, whose name is written in several ways («Joan Pérez i Gil», «Joan Pérez Gil»)."""
    return " ".join(w for w in norm(name).split() if w not in ("i", "de", "la", "del", "d", "sr", "sra", "les", "el"))


def tidy(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def pct(a: float, b: float, d: int = 1) -> float:
    return round(100 * a / b, d) if b else 0.0


class Agenda:
    """The rows of the agenda from 2016, each one with its organisation, area, subject and status."""

    def __init__(self) -> None:
        raw, register = rows("gencat_agenda.csv"), rows("gencat_registro.csv")
        self.total = len(raw)
        self.rows = [r for r in raw if YEARS[0] <= r["data"][:4] <= YEARS[-1]]
        self.early = Counter(r["data"][:4] for r in raw if not YEARS[0] <= r["data"][:4] <= YEARS[-1])
        self.resolve = alias.Resolver(register, self.rows)
        self.codes = self.resolve.codes
        # The same unit is written «Direcció General» and «Direcció general»: the most common spelling stands for all.
        spelled: dict[str, Counter] = defaultdict(Counter)
        for u, n in Counter(tidy(r["unitat_org_nica"]) for r in self.rows).items():
            spelled[norm(u)][u] = n
        unit = {u: max(sorted(v), key=v.get) for v in spelled.values() for u in v}
        memo: dict[tuple[str, str], tuple[str, str]] = {}
        subjects: dict[str, tuple] = {}
        for r in self.rows:
            k = (r["grup_d_inter_s"], r["n_mero_de_rgi"].strip())
            if k not in memo:
                memo[k] = self.resolve(*k)
            r["key"], r["how"] = memo[k]
            r["year"], r["day"] = r["data"][:4], r["data"][:10]
            r["area"] = area(r["departament"])
            r["meeting"] = norm(r["activitat"]) == "reunio"
            r["status"] = status(r["inscripci_al_rgi"])
            r["who"] = person(r["nom_i_cognoms"])
            r["unit"] = unit[tidy(r["unitat_org_nica"])]
            n = norm(r["tema"])
            if n not in subjects:
                subjects[n] = (temas.topics(n), temas.asks(n))
            r["topics"], r["asks"] = subjects[n]
            r["empty"] = not r["topics"] and temas.says_nothing(n, r["grup_d_inter_s"])
            # Groups that lobby: everybody but administrations, public bodies and rows without a group.
            r["group"] = r["how"] not in ("public", "nobody")

    def found(self, r: dict) -> bool:
        """The group was identified as one organisation of the register or of the reviewed list."""
        return bool(r["key"]) and not r["key"].startswith("~")

    def private_person(self, key: str) -> bool:
        g = self.codes.get(key)
        return bool(g) and alias.is_person(g["tipus_grup"], g["nom"])

    def name(self, key: str) -> str:
        if key in alias.ENTITIES:
            return alias.ENTITIES[key][0]
        return alias.DISPLAY.get(key) or tidy(self.codes[key]["nom"])

    def kind(self, key: str) -> str:
        if key in alias.ENTITIES:
            return alias.ENTITIES[key][1]
        g = self.codes[key]
        return alias.kind(g["categoria_registre"], g["subcategoria_registre"], g["nom"], key)


# --- money ------------------------------------------------------------------------------------------------------------

# Left out of the contract totals, and why (the page says so).
NOT_SPENDING = ("Administratiu especial",)   # the company pays: 428 million of the IDIADA test tracks in 2024
TYPOS = {("SA-2023-39", "21"): "670 millones por un lote de medicamentos; el siguiente lote del mismo concurso es de 12"}


def awards(db, years: tuple[str, ...] = WINDOW) -> None:
    """Contracts of the Generalitat and its bodies in the DuckDB session `db`: table `k` as published, `ok` without what is not a purchase,
    and `one` with each award once (file, tax number, year, euros, whether it comes from the yearly list of small contracts, day, department)."""
    db.execute(f"""create table k as select *, try_cast(import_adjudicacio_sense as double) as eur, substr(data_adjudicacio_contracte, 1, 4) as y,
                   regexp_replace(upper(identificacio_adjudicatari), '[^A-Z0-9]', '', 'g') as nif, es_agregada = 'SÍ' as agg
                   from read_csv('{RAW}/gencat_contratos.csv.gz', all_varchar=true, header=true, quote='"', escape='"')
                   where substr(data_adjudicacio_contracte, 1, 4) in {years}""")
    typos = ", ".join(f"('{a}', '{b}')" for a, b in TYPOS)
    db.execute(f"""create table ok as select * from k where eur > 0 and fase_publicacio <> 'Anul·lació' and coalesce(resultat, '') not in ('Desistiment', 'Desert', 'Renúncia')
                   and coalesce(racionalitzacio_contractacio, '') not in ('Acord Marc', 'Sistema Dinàmic d''adquisició') and tipus_contracte not in {NOT_SPENDING + ('',)}
                   and (codi_expedient, coalesce(numero_lot, '')) not in ({typos}) and regexp_matches(nif, '^[A-HJNP-W][0-9]{{7}}[0-9A-J]$')""")
    # One tender shows up again when it changes phase, or inside the yearly list of small contracts: count it once.
    db.execute("""create table one as
        with solo as (select codi_expedient e, coalesce(numero_lot, '') l, nif, y, eur, min(substr(data_adjudicacio_contracte, 1, 10)) d, coalesce(min(nom_departament_ens), '') dep from ok where not agg group by 1, 2, 3, 4, 5),
             list as (select codi_expedient e, coalesce(numero_lot, '') l, nif, y, eur, data_adjudicacio_contracte d, coalesce(min(nom_departament_ens), '') dep from ok where agg group by 1, 2, 3, 4, 5, 6)
        select e, nif, y, eur, false as agg, d, dep from solo
        union all select e, nif, y, eur, true, substr(d, 1, 10), dep from list where (e, nif, eur) not in (select e, nif, eur from solo)""")


def money() -> tuple[dict[str, dict], dict, dict]:
    """tax number -> {year: {sub, loan, con}} in euros for WINDOW, plus what was left out."""
    import duckdb   # here, so that the rest of the module can be tested without it
    db = duckdb.connect()
    q = lambda s: db.execute(s).fetchall()  # noqa: E731
    awards(db)
    out: dict[str, dict] = defaultdict(lambda: {y: {"sub": 0.0, "loan": 0.0, "con": 0.0} for y in WINDOW})
    exact = "sum(cast(eur as decimal(24, 6)))"       # adding decimals gives the same euros whatever the order of the rows
    for nif, y, e in q(f"select nif, y, {exact} from one group by all"):
        out[nif][y]["con"] += float(e)
    names: dict[str, Counter] = defaultdict(Counter)
    for nif, name, e in q(f"select nif, denominacio_adjudicatari, {exact} from ok where denominacio_adjudicatari is not null group by all order by all"):
        names[nif][tidy(name)] += float(e)
    for r in rows("gencat_subvenciones.csv"):
        nif = nifs.clean_nif(r["nif"])
        if r["anyo"] in WINDOW and nifs.LEGAL_NIF.match(nif):
            out[nif][r["anyo"]]["loan" if norm(r["instrumento"]).startswith("prestec") else "sub"] += float(r["importe"] or 0)
            names[nif][tidy(r["nombre"])] += float(r["importe"] or 0)
    skipped = {
        "annulled": q("select count(*) from k where fase_publicacio = 'Anul·lació' or resultat in ('Desistiment', 'Desert', 'Renúncia')")[0][0],
        "framework": q("select count(*) from k where racionalitzacio_contractacio in ('Acord Marc', 'Sistema Dinàmic d''adquisició')")[0][0],
        "not_spending": [q("select count(*), cast(round(sum(cast(eur as decimal(24, 6)))) as bigint) from k where tipus_contracte = 'Administratiu especial'")[0]][0],
        "several": q("select count(*) from k where identificacio_adjudicatari like '%||%'")[0][0],
        "repeated": q("select (select count(*) from ok) - (select count(*) from one)")[0][0],
        "typos": len(TYPOS), "rows": q("select count(*) from k")[0][0], "counted": q("select count(*) from one")[0][0],
    }
    files = {(nif, e): float(v) for nif, e, v in q(f"select nif, e, {exact} from one group by all having sum(eur) >= 20000")}
    totals = {n: {"name": max(names[n].items(), key=lambda x: (x[1], x[0]))[0] if names[n] else "", **y} for n, y in out.items()}
    return totals, skipped, files


SAME = re.compile(r"\b(conveni\w*|resoluci\w*|acord|acuerdo|convocator\w*|pel qual|per la qual|por el cual|por la cual|\d+)\b")


def purposes(files: dict) -> dict[str, list]:
    """Tax number -> [(what it is, official text, euros)]: grants by the title of their call, contracts by their object."""
    out: dict[str, Counter] = defaultdict(Counter)
    seen = set()
    for r in rows("gencat_para_que.csv"):
        nif, text = nifs.clean_nif(r["nif"]), " ".join((r["titulo"] if r["tipo"] == "ayuda" else r["objeto"]).split()) or " ".join(r["objeto"].split() or r["titulo"].split())
        if r["tipo"] == "ayuda":
            if not norm(r["instrumento"]).startswith("prestec"):
                out[nif][("sub", text)] += float(r["importe"] or 0)
        elif (nif, r["expediente"]) in files and (nif, r["expediente"]) not in seen:
            seen.add((nif, r["expediente"]))
            out[nif][("con", text)] += files[(nif, r["expediente"])]
    return {n: [(a, t, e) for (a, t), e in c.items()] for n, c in out.items()}


def largest(items: list, top: int = 4) -> list[list]:
    """The largest purposes; the same call or contract of several years counts once, with the text of its largest one."""
    sums, best = Counter(), {}
    for kind, text, e in items:
        key = (kind, " ".join(SAME.sub(" ", norm(text)).split())[:90])
        sums[key] += e
        if key not in best or e > best[key][1]:
            best[key] = (text, e)
    return [[k[0], clip(best[k][0]), round(v)] for k, v in sorted(sums.items(), key=lambda x: (-x[1], x[0])) if v >= 20_000][:top]


# The register leaves blanks for the number and date of each decision, and many titles lost their accents.
TRIM = [(re.compile(a), b) for a, b in (
    (r"^RESOLUCI[OÓ]N\b", "Resolución"), (r"\bano(s?)\b", r"año\1"), (r"(\w)cion\b", r"\1ción"), (r"(\w)sion\b", r"\1sión"), (r"\bCataluna\b", "Cataluña"), (r"\binteres general", "interés general"), (r"\bambito\b", "ámbito"), (r"\btraves\b", "través"),
    (r"energetic([ao])", r"energétic\1"), (r"electric([ao])", r"eléctric\1"), (r"economic([ao])", r"económic\1"), (r"\bareas\b", "áreas"), (r"\bpublic([ao])\b", r"públic\1"), (r"\bvehiculos\b", "vehículos"), (r"\s+", " "),
    (r"(?i)^(resoluci[oó]n?|orden|ordre|[a-z]{3,4}/).{0,60}?\b(por la que|por la cual|per la qual)\s+(se\s+|es\s+)?", ""), (r"(?i)^(por|per|pel) (la|el) (que|cual|qual)\s+(se\s+|es\s+)?", ""),
    (r"(?i)^(abren?|convocan?|aprueban?|obre|hace pública)\s+", ""), (r"(?i)^(resolución de |procedimiento de )?(la\s+)?convocatoria( del procedimiento)?( pública)?,?\s+", ""),
    (r"(?i)^(del?|para) (el |los )?(años? )?\d{4}(-\d{4})?,?\s+", ""), (r"(?i)^(en relación con|para|de)\s+", ""), (r"(?i)^la concesión de\s+", ""), (r"(?i)^(las|los|la|el)\s+(?=ayudas|subvenciones|actuaciones|programas?)", ""),
    (r"(?i)^l.objecte\s.{0,70}?\s(és|consisteix en)\s+", ""))]


def clip(text: str, size: int = 180) -> str:
    text = re.sub(r"\s*\((?:ref\. ?)?BDNS[ .*x\d]*\)|(?<=\.)\.+|\*{2,}", "", text.translate(str.maketrans("‘’“”", "''«»")))
    if sum(c.isupper() for c in text) > 0.6 * sum(c.isalpha() for c in text):
        text = text.capitalize()
    for pattern, new in TRIM:
        text = pattern.sub(new, text.strip())
    text = text.strip(" .;:,«»\"")
    text = text[:1].upper() + text[1:]
    return text if len(text) <= size else text[:size].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def total(m: dict | None, *kinds: str) -> float:
    return sum(m[y][k] for y in WINDOW for k in kinds) if m else 0.0


# Legal persons with the largest awards and no entry in the agendas, checked by hand on 23-12-2026: neither the name nor
# its root («falck», «philips»...) shows up as a group or in the subject of any act. Groups whose parent or sister
# company does meet officials (Seidor, Indra, Telefónica, Endesa, Comsa...) are not here.
NO_MEETINGS: dict[str, tuple[str, str, str]] = {      # tax number: (name, root of the name, what most of the money is for)
    "B58552712": ("Falck Servicios Sanitarios", "falck", "Ambulancias"), "B62003280": ("Transport Sanitari de Catalunya", "transport sanitari de catalunya", "Ambulancias"),
    "A84664986": ("Sanir Movilidad Sanitaria", "sanir", "Ambulancias"), "A83052407": ("Correos", "correos", "Cartas y notificaciones"), "A28017143": ("Philips Ibérica", "philips", "Equipos médicos y su mantenimiento"),
    "A62332580": ("Nexus Energía", "nexus energia", "Electricidad y gas"), "A91001438": ("Alphabet España Fleet Management", "alphabet", "Alquiler de vehículos"),
    "B60359726": ("Aramark Servicios de Catering", "aramark", "Comidas de hospital"), "A50140706": ("Becton Dickinson", "becton", "Material sanitario"),
    "A08615114": ("Construcciones Caler", "construcciones caler", "Rehabilitación de edificios"), "A07044530": ("Transportes Blindados", "blindados", "Vigilancia y seguridad"),
    "B28871192": ("Algeco Construcciones Modulares", "algeco", "Aulas prefabricadas en alquiler"),
}


# Companies the Generalitat pays under a concession older than WINDOW: «0 €» would be false.
CONCESSION = {"805"}                                             # Cedinsa Ter, «concessionària de la Generalitat»


def ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out, i = [0.0] * len(xs), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def spearman(a: list[float], b: list[float]) -> float:
    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    return cov / (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** .5


def top_share(counts: list[int], share: float) -> tuple[int, float]:
    """(number of organisations in the top share, percentage of the total they hold)."""
    c = sorted(counts, reverse=True)
    n = max(1, round(len(c) * share))
    return n, pct(sum(c[:n]), sum(c))


def unit_key(unit: str) -> str:
    """«Institut d'Estudis de l'Autogovern (IEA)» and «Institut d'Estudis de l'Autogovern» are the same unit."""
    return person(re.sub(r"\([^)]*\)|\b(SA|SL|AIE)\b", " ", unit).replace("Consellera", "Conseller").removeprefix("Societat "))


def post_key(post: str) -> str:
    """«Directora artística del Teatre Nacional» -> the same key as her predecessor; "" when it could be any department."""
    t = [{"directora": "director", "gerenta": "gerent", "presidenta": "president", "consellera": "conseller", "secretaria": "secretari", "vicepresidenta": "vicepresident"}.get(w, w) for w in unit_key(post).split()]
    return " ".join(t) if len(t) >= 4 else ""


def posts(a: Agenda, until: str) -> tuple[list[dict], dict]:
    """Every post obliged to publish its agenda today, with the last entry found for its holder, its unit or its title."""
    last: dict[tuple[str, str], str] = {}
    count: Counter = Counter()
    since = f"{int(until[:4]) - 1}{until[4:]}"
    for r in a.rows:
        for k in {("who", r["who"]), ("unit", unit_key(r["unit"])), ("post", post_key(r["c_rrec"]))}:
            last[k] = max(last.get(k, ""), r["day"])
            count[k] += r["day"] > since
    out = []
    for p in rows("gencat_cargos_obligados.csv"):
        keys = [k for k in (("who", person(p["resp"])), ("unit", unit_key(p["nom"])), ("post", post_key(p["carrec"]))) if k[1]]
        day = max((last.get(k, "") for k in keys), default="")
        n = max((count[k] for k in keys), default=0)
        senior = "ALT" in p["tipologia"].upper()
        out.append({"area": area(p["dep"]), "departamento": tidy(p["dep"]), "unidad": tidy(p["nom"]), "cargo": tidy(p["carrec"]), "tipo": "alto cargo" if senior else "subdirección",
                    "ultimo": day, "apuntes": n, "estado": "publica" if day > since else ("antes" if day else "nunca")})
    seen, uniq = set(), []
    for p in out:
        k = (p["departamento"], p["unidad"], p["cargo"])
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    c = {t: dict(Counter(p["estado"] for p in uniq if p["tipo"] == t)) for t in ("alto cargo", "subdirección")}
    return uniq, c


def build(until: str) -> tuple[dict, dict[str, tuple[list[str], list[list]]]]:
    """(data for the pages, {csv name: (header, rows)}). `until`: day the agenda was downloaded."""
    a = Agenda()
    R = a.rows
    euros, skipped, files = money()
    reasons = purposes(files)
    official = [(nifs.clean_nif(x[k]), x[n], int(x.get("n") or 1)) for f, k, n in (("gencat_subvenciones.csv", "nif", "nombre"), ("gencat_adjudicatarios.csv", "nif", "nombre"),
                ("gva_registro.csv", "nif", "nombre_gi"), ("madrid_comunidad_registro.csv", "nif", "denominacion")) for x in rows(f)]
    by_name = nifs.bridge(official)

    def nif_of(key: str) -> tuple[str, ...]:
        if key in nifs.REVIEWED:
            return nifs.REVIEWED[key]
        n = by_name.get(tight(a.codes[key]["nom"])) if key in a.codes else None
        return (n,) if n else ()

    # --- volume
    lobby = [r for r in R if r["group"]]
    meet = [r for r in lobby if r["meeting"]]
    years = []
    for y in YEARS:
        ry = [r for r in R if r["year"] == y]
        st = Counter(r["status"] for r in ry if r["group"])
        years.append({"y": y, "apuntes": len(ry), "reuniones": sum(r["meeting"] for r in ry), "con_grupos": sum(st.values()), "reuniones_grupos": sum(r["group"] and r["meeting"] for r in ry),
                      "citas": len({act_id(r["id"]) for r in ry if r["group"] and r["meeting"]}), "cargos": len({r["who"] for r in ry}),
                      "vacias": sum(r["empty"] for r in ry if r["group"] and r["meeting"]), "con_tema": sum(bool(r["topics"]) for r in ry if r["group"] and r["meeting"]), "estado": {k: st[k] for k in STATUS}})
    months = {y: [sum(1 for r in R if r["day"][:7] == f"{y}-{m:02d}") for m in range(1, 13)] for y in ("2024", "2025", "2026")}

    # --- departments
    areas = []
    post_rows, post_counts = posts(a, until)
    for k, label, _ in AREAS:
        ra = [r for r in R if r["area"] == k]
        r25 = [r for r in ra if r["year"] == "2025"]
        m25 = [r for r in r25 if r["group"]]
        mm = [r for r in ra if r["group"] and r["meeting"]]
        tp = Counter(t for r in mm for t in r["topics"])
        pc = Counter(p["estado"] for p in post_rows if p["area"] == k and p["tipo"] == "alto cargo")
        areas.append({"id": k, "area": label, "apuntes": len(ra), "por_ano": [sum(r["year"] == y for r in ra) for y in YEARS], "n2025": len(r25), "cargos2025": len({r["who"] for r in r25}),
                      "nd2025": pct(sum(r["status"] == "nd" for r in m25), len(m25)), "si2025": pct(sum(r["status"] == "si" for r in m25), len(m25)), "grupos2025": len(m25), "reuniones": len(mm),
                      "vacias": pct(sum(r["empty"] for r in mm), len(mm)), "temas": [[t, n] for t, n in tp.most_common(6)],
                      "cargos": {s: pc[s] for s in ("publica", "antes", "nunca")}})

    # --- organisations
    org: dict[str, list[dict]] = defaultdict(list)
    for r in lobby:
        if a.found(r):
            org[r["key"]].append(r)
    people = {k for k in org if a.private_person(k)}
    m_of = {k: [r for r in v if r["meeting"]] for k, v in org.items()}
    counts = {k: len(v) for k, v in m_of.items() if v}
    unknown = Counter(r["key"] for r in meet if not a.found(r))
    n1, s1 = top_share(list(counts.values()), .01)
    n10, s10 = top_share(list(counts.values()), .10)
    f1, g1 = top_share(list(counts.values()) + list(unknown.values()), .01)
    f10, g10 = top_share(list(counts.values()) + list(unknown.values()), .10)
    kinds = {}
    for t, label in alias.TYPES.items():
        ks = [k for k in counts if a.kind(k) == t]
        kinds[t] = {"tipo": label, "organizaciones": len(ks), "reuniones": sum(counts[k] for k in ks), "cargos_media": round(sum(len({r["who"] for r in m_of[k]}) for k in ks) / max(1, len(ks)), 1),
                    "por_ano": [sum(1 for k in ks for r in m_of[k] if r["year"] == y) for y in YEARS]}

    by_area: dict[str, Counter] = defaultdict(Counter)
    for k, v in m_of.items():
        if k not in people:
            for r in v:
                by_area[r["area"]][k] += 1

    # --- subjects
    with_topic = [r for r in meet if r["topics"]]
    tcount = Counter(t for r in meet for t in r["topics"])
    tyear = {t: Counter(r["year"] for r in meet if t in r["topics"]) for t in tcount}
    torg: dict[str, Counter] = defaultdict(Counter)
    for k, v in m_of.items():
        if k not in people:
            for r in v:
                for t in r["topics"]:
                    torg[t][k] += 1
    subjects = {
        "reuniones": len(meet), "con_tema": len(with_topic), "vacias": sum(r["empty"] for r in meet), "sin_tema": sum(not r["topics"] and not r["empty"] for r in meet),
        "piden": {k: sum(k in r["asks"] for r in meet) for k, _, _ in temas.ASKS},
        "temas": [{"id": t, "tema": temas.LABEL[t], "reuniones": n, "por_ano": [tyear[t][y] for y in YEARS], "quien": [[a.name(k), c] for k, c in torg[t].most_common(3)]} for t, n in tcount.most_common()]}

    # --- money next to meetings, same three years
    order = sorted((k for k in counts if k not in people), key=lambda k: (-counts[k], a.name(k)))
    info = {}
    for k in order:
        ns = nif_of(k)
        win = sum(r["year"] in WINDOW for r in m_of[k])
        info[k] = {"nif": ns, "sub": sum(total(euros.get(n), "sub") for n in ns), "loan": sum(total(euros.get(n), "loan") for n in ns), "con": sum(total(euros.get(n), "con") for n in ns), "win": win}
    big = [k for k in order if counts[k] >= MIN_PAGE]
    pages = big[:MAX_PAGES]
    for r in R:                      # the list of groups without meetings is checked again on every run
        n = norm(r["grup_d_inter_s"] + " " + r["tema"])
        for _, root, _ in NO_MEETINGS.values():
            if re.search(rf"\b{root}\b", n):
                raise SystemExit(f"{root}: now shows up in the agendas, review NO_MEETINGS")
    known = [k for k in big if info[k]["nif"]]
    # Other companies of the same group, each tax number once. Joint ventures are listed, never added up.
    taken = {n for k in big for n in info[k]["nif"]}
    plain = {n: norm(m["name"]) for n, m in euros.items()}
    ventures = {n for n, name in plain.items() if nifs.joint(n, name)} - nifs.INNER
    for k in big:
        found = sorted(((n, total(euros[n], "sub", "con")) for n in nifs.group(k, plain, taken)), key=lambda x: -x[1])
        info[k]["group"] = [x for x in found if x[1] > 0 and x[0] not in ventures]
        info[k]["joint"] = [x for x in found if x[1] > 0 and x[0] in ventures]
        info[k]["rest"] = sum(e for _, e in info[k]["group"])
    own = lambda k: info[k]["sub"] + info[k]["con"]  # noqa: E731
    eur = lambda k: own(k) + info[k]["rest"]  # noqa: E731
    nothing = lambda k: eur(k) + sum(e for _, e in info[k]["joint"]) < 1000 and k not in CONCESSION  # noqa: E731
    doors = lambda k: len({r["who"] for r in m_of[k] if r["year"] in WINDOW})  # noqa: E731
    rho = lambda ks, x, y: round(spearman([x(k) for k in ks], [y(k) for k in ks]), 2)  # noqa: E731
    met = lambda k: info[k]["win"]  # noqa: E731
    by_kind = {}
    for t in alias.TYPES:
        ks = [k for k in known if a.kind(k) == t]
        if len(ks) >= 15:
            by_kind[t] = {"n": len(ks), "rho": rho(ks, met, eur), "rho_nif": rho(ks, met, own), "sin_dinero": sum(map(nothing, ks)), "mediana": sorted(eur(k) for k in ks)[len(ks) // 2]}
    slugs = slug_table([(k, a.name(k)) for k in pages])
    for x in areas:
        x["quien"] = [[a.name(k), n, slugs.get(k, "")] for k, n in by_area[x["id"]].most_common(5)]
        x["organizaciones"] = len(by_area[x["id"]])
    desk = defaultdict(list)
    for r in meet:
        if r["year"] == "2025":
            desk[(r["unit"], r["area"])].append(r["key"])
    cash = {
        "organizaciones": len(known), "sin_nif": len(big) - len(known), "rho": rho(known, met, eur), "rho_nif": rho(known, met, own), "por_tipo": by_kind, "omitido": {**skipped, "not_spending": [skipped["not_spending"][0], round(skipped["not_spending"][1])]},
        "sin_dinero": sum(map(nothing, known)), "con_grupo": sum(info[k]["rest"] > 0 for k in known),
        "puntos": [[a.name(k), a.kind(k), info[k]["win"], round(own(k)), doors(k), slugs.get(k, ""), round(info[k]["rest"])] for k in known], "rho_cargos": rho(known, doors, eur), "rho_cargos_nif": rho(known, doors, own),
        "muchas_sin_dinero": [[a.name(k), info[k]["win"], round(eur(k)), slugs.get(k, "")] for k in sorted(known, key=lambda k: -info[k]["win"]) if nothing(k)][:10],
        "ute": {"n": sum(total(euros[n], "con") > 0 for n in ventures), "eur": round(sum(total(euros[n], "con") for n in ventures)), "todo": round(sum(total(m, "con") for m in euros.values()))},
        "dinero_sin_reuniones": sorted(([name, round(total(euros[n], "sub")), round(total(euros[n], "con")), what] for n, (name, _, what) in NO_MEETINGS.items()), key=lambda x: -x[1] - x[2]),
        "totales": {y: {t: round(sum(m[y][t] for m in euros.values())) for t in ("sub", "loan", "con")} for y in WINDOW},
        "endesa_energia": round(total(euros["A81948077"], "con"))}

    # --- one record per organisation with its own page
    def register(k: str) -> dict | None:
        g = a.codes.get(k)
        return {"codigo": k, "alta": g["data_alta"][:10], "categoria": tidy(g["subcategoria_registre"] or g["categoria_registre"])} if g else None

    cards = []
    place = {k: i + 1 for i, k in enumerate(order)}
    for k in pages:
        v, m = org[k], m_of[k]
        ar, un, tp = Counter(r["area"] for r in m), Counter((r["unit"], r["area"]) for r in m), Counter(t for r in m for t in r["topics"])
        st = Counter(r["status"] for r in v)
        ns = info[k]["nif"]
        cards.append({
            "k": k, "slug": slugs[k], "n": a.name(k), "t": a.kind(k), "pos": place[k], "reu": len(m), "act": len(v) - len(m), "car": len({r["who"] for r in m}), "dias": len({r["day"] for r in m}),
            "y": [sum(r["year"] == y for r in m) for y in YEARS], "a": [[x, n] for x, n in ar.most_common(6)], "na": len(ar), "u": [[x, z, n] for (x, z), n in un.most_common(8)], "nu": len(un),
            "te": [[t, n] for t, n in tp.most_common(6)], "ct": sum(bool(r["topics"]) for r in m), "va": sum(r["empty"] for r in m), "st": [st[s] for s in STATUS], "r": register(k),
            "first": min(r["day"] for r in v), "last": max(r["day"] for r in v), "nif": list(ns),
            "eur": [[round(sum(euros[n][y][t] for n in ns if n in euros)) for t in ("sub", "con", "loan")] for y in WINDOW] if ns else None,
            # other companies of the group: money per year, the two largest, how many; joint ventures: money and how many
            "gr": {"y": [round(sum(euros[n][y]["sub"] + euros[n][y]["con"] for n, _ in info[k]["group"])) for y in WINDOW], "top": [[nifs.NICE.get(n) or tidy(euros[n]["name"]), round(e)] for n, e in info[k]["group"][:2]], "n": len(info[k]["group"]),
                   "ute": round(sum(e for _, e in info[k]["joint"])), "nu": len(info[k]["joint"])} if ns and (info[k]["group"] or info[k]["joint"]) else None,
            "para": largest([x for n in [*ns, *(n for n, _ in info[k]["group"])] for x in reasons.get(n, [])]),
            "union": any(n in ventures for n in ns), "gemela": [a.name(nifs.TWINS[k]), slugs.get(nifs.TWINS[k], "")] if k in nifs.TWINS else None})
    data = {
        "years": years, "months": months, "areas": areas, "tipos": kinds, "temas": subjects, "dinero": cash, "cargos": post_counts, "estado": STATUS,
        "total": {"filas": a.total, "apuntes": len(R), "fuera": sum(a.early.values()), "citas": len({act_id(r["id"]) for r in R}), "reuniones": sum(r["meeting"] for r in R), "con_grupos": len(lobby),
                  "reuniones_grupos": len(meet), "citas_grupos": len({act_id(r["id"]) for r in meet}), "publicos": sum(r["how"] == "public" for r in R), "sin_grupo": sum(r["how"] == "nobody" for r in R),
                  "cargos": len({r["who"] for r in R}), "declaran_nada": sum(norm(r["activitat"]).startswith("sense activitats") for r in R), "identificadas": len(counts), "reuniones_identificadas": sum(counts.values()), "nombres_sin_identificar": len(unknown),
                  "reuniones_sin_identificar": sum(unknown.values()), "personas": len(people & set(counts)), "reuniones_personas": sum(counts.get(k, 0) for k in people), "registro": len(a.codes),
                  "registro_sin_apuntes": sum(1 for c in a.codes if c == a.resolve.canon[c] and c not in org), "con_25": len(big), "paginas": len(pages), "how": dict(Counter(r["how"] for r in R))},
        "concentracion": {"n1": n1, "s1": s1, "n10": n10, "s10": s10, "todas_n1": f1, "todas_s1": g1, "todas_n10": f10, "todas_s10": g10, "una": sum(v == 1 for v in counts.values()),
                          "mitad": half(list(counts.values())), "curva": curve(list(counts.values()))},
        "despachos": [[u, z, len(v), len(set(v))] for (u, z), v in sorted(desk.items(), key=lambda x: (-len(x[1]), x[0]))[:15]],
        "mas_cargos": [[a.name(k), len({r["who"] for r in m_of[k]}), counts[k], slugs.get(k, "")] for k in sorted(order, key=lambda k: -len({r["who"] for r in m_of[k]}))[:15]],
        "sin_registro": [[a.name(k), counts[k], slugs.get(k, "")] for k in order if k in alias.ENTITIES][:12]}
    tables = {
        "organizaciones-cataluna.csv": (
            ["organizacion", "codigo_registro", "tipo", "reuniones", "actos", "cargos_distintos", "dias_distintos", *[f"reuniones_{y}" for y in YEARS], "primer_apunte", "ultimo_apunte", "departamento_principal",
             "nif", "subvenciones_2023_2025_eur", "contratos_2023_2025_eur", "prestamos_2023_2025_eur", "otras_empresas_del_grupo_2023_2025_eur", "ficha"],
            [[a.name(k), k if k in a.codes else "", alias.TYPES[a.kind(k)], len(m_of[k]), len(org[k]) - len(m_of[k]), len({r["who"] for r in m_of[k]}), len({r["day"] for r in m_of[k]}),
              *[sum(r["year"] == y for r in m_of[k]) for y in YEARS], min(r["day"] for r in org[k]), max(r["day"] for r in org[k]), AREA[Counter(r["area"] for r in m_of[k]).most_common(1)[0][0]],
              " ".join(info[k]["nif"]), *([round(info[k][t], 2) for t in ("sub", "con", "loan")] if info[k]["nif"] else ["", "", ""]), round(info[k]["rest"], 2) if info[k]["nif"] and info[k].get("group") else "", f"/lobbies/organizaciones/{slugs[k]}/" if k in slugs else ""] for k in order]),
        "empresas-del-mismo-grupo.csv": (
            ["organizacion", "nif", "nombre_oficial", "union_de_empresas", "subvenciones_2023_2025_eur", "contratos_2023_2025_eur"],
            [[a.name(k), n, " ".join(euros[n]["name"].split()), "si" if n in ventures else "no", round(total(euros[n], "sub"), 2), round(total(euros[n], "con"), 2)] for k in known for n, _ in info[k]["group"] + info[k]["joint"]]),
        "departamentos-cataluna.csv": (
            ["departamento", "ano", "apuntes", "reuniones_con_grupos", "cargos_con_apuntes", *[f"grupos_{s}" for s in ("inscritos", "en_tramite", "no_inscritos", "sin_publicar")], "reuniones_sin_asunto_concreto"],
            [[AREA[k], y, len(x), sum(r["group"] and r["meeting"] for r in x), len({r["who"] for r in x}), *[sum(r["group"] and r["status"] == s for r in x) for s in STATUS], sum(r["empty"] and r["group"] and r["meeting"] for r in x)]
             for k in AREA for y in YEARS if (x := [r for r in R if r["area"] == k and r["year"] == y])]),
        "temas-cataluna.csv": (
            ["tema", "departamento", "ano", "reuniones"],
            [[temas.LABEL[t], AREA[k], y, n] for (t, k, y), n in sorted(Counter((t, r["area"], r["year"]) for r in meet for t in r["topics"]).items())]),
        "cargos-cataluna.csv": (
            ["departamento", "unidad", "cargo", "tipo", "apuntes_ultimos_12_meses", "ultimo_apunte", "situacion"],
            [[p["departamento"], p["unidad"], p["cargo"], p["tipo"], p["apuntes"], p["ultimo"], {"publica": "publica", "antes": "sin apuntes en 12 meses", "nunca": "ningún apunte"}[p["estado"]]] for p in post_rows])}
    return {"cat": data, "cards": cards, "lookup": {k: [a.name(k), list(info[k]["nif"]), counts[k], slugs.get(k, "")] for k in order}}, tables


def half(counts: list[int]) -> int:
    """How many organisations add up to half of the meetings."""
    c, run, goal = sorted(counts, reverse=True), 0, sum(counts) / 2
    for i, v in enumerate(c, 1):
        run += v
        if run >= goal:
            return i
    return len(c)


def curve(counts: list[int]) -> list[list[float]]:
    """Share of meetings held by the most frequent 1, 2, 5, 10, 20, 50 and 100 % of organisations."""
    return [[p, top_share(counts, p / 100)[1]] for p in (1, 2, 5, 10, 20, 50, 100)]


def slug_table(names: list[tuple[str, str]]) -> dict[str, str]:
    """key -> short unique slug: initials and first words, without legal form."""
    out, used = {}, set()
    for k, name in names:
        words = re.sub(r"\b(s a u|s l u|s a|s l|s r l|sccl)$", "", re.sub(r"[^a-z0-9]+", " ", _plain(name)).strip()).strip().split()
        s = "-".join(words)
        while len(s) > 60:
            words = words[:-1]
            s = "-".join(words)
        while words and words[-1] in ("de", "del", "dels", "la", "les", "i", "a", "d", "l", "el", "els", "per", "en", "y"):
            words = words[:-1]
        s = "-".join(words)
        if s in used:
            s = f"{s}-{norm(k).replace(' ', '-')[-6:]}"
        used.add(s)
        out[k] = s
    return out


def _plain(s: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFKD", s.replace("·", "")).encode("ascii", "ignore").decode().lower()
