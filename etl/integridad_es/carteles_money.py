"""Public money awarded since 2024 to the companies fined in the cases of carteles_catalog.

Counting rules:
  - money and period are those of /contratos-publicos/ (contracts_publish): awards of tenders from January 2024 to the end of the
    last monthly archive, without VAT, without framework set-ups (they are ceilings, not purchases) and without minor contracts;
  - the State's central purchasing office publishes again the contracts that other bodies sign under its framework agreements:
    same winner, same day and same amount, two files. They count once, in the body that uses them;
  - only fines that no court has annulled count, and only from the day of the decision when it is later than January 2024;
  - an award belongs to a company when it carries its tax number and the winner is that company alone;
  - a joint venture (UTE) has a tax number of its own. We add it only when its name states the member with the words of
    MEMBER below; each award counts once in every total, however many members were fined, and the money is that of the whole
    venture, because the share of each member is not published;
  - "same activity" is the CPV code of the contract (or words of its title) listed for the case in the catalogue; "same bodies"
    are the tax numbers of the buyers the decision names. A regional government uses one number for all its departments.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import duckdb

from etl.integridad_es import carteles_catalog as cat, carteles_fines as fines
from etl.integridad_es.contracts_publish import YEARS

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "etl/data/derived/integridad/contratos.duckdb"
FROM = f"{YEARS[0]}-01-01"
COVERAGE = ROOT / "ui/site/radar/data/contratos/nacional.json"
INDRA = "A28599033"
CENTRAL = "S2801213F"                                          # Dirección General de Racionalización y Centralización de la Contratación
STANDS = ("confirmada", "rebajada", "sin_sentencia")          # fines that no court has annulled or sent back


def standing(row: dict) -> bool:
    """A fine that is still there: not annulled, not sent back by the Supreme Court and not lowered to zero."""
    return row["status"] in STANDS and row["today"] != 0


FORM = r"(?:S ?A ?U|S ?L ?U|S ?A|S ?L|S COOP|SOCIEDAD ANONIMA|SOCIEDAD LIMITADA)"
FOREIGN = r"(?:LDA|LTDA|LTD|GMBH|SARL|S ?R ?L|S ?P ?A|INC)"      # partners from abroad in the name of a joint venture
JOINT = re.compile(r"\bU ?T ?E\b|UNION TEMPORAL|UNIO TEMPORAL|AGRUPACION TEMPORAL")
# How the name of a joint venture has to state each member. Short names only when no other company uses them.
MEMBER = {
    "A81638108": r"\bACCIONA CONSTRUCCION\b", "A15139314": r"\bDRAGADOS\b", "A28854727": r"\bFCC CONSTRUCCION\b", "A28019206": r"\bFERROVIAL CONSTRUCCION\b",
    "A48010573": r"\bOBRASCON HUARTE\b|\bOHLA?\b(?! SERVICIOS| INGESAN)", "A78366382": r"\bSACYR CONSTRUCCION\b", "A28582013": r"\bCHM\b", "A32015844": r"\bCOPASA\b",
    "A05010285": r"\bPADECASA\b", "A47015409": r"\bCOLLOSA\b|\bCONSTRUCCIONES Y OBRAS LLORENTE\b", "A32002644": r"\bEXTRACO\b", "A32118705": r"\bMISTURAS\b",
    "A28018083": r"\bSOCIEDAD ESPANOLA DE MONTAJES INDUSTRIALES\b", "A59920330": r"\bCYMI\b|\bCONTROL Y MONTAJES INDUSTRIALES\b", "A06006571": r"\bGEVORA\b",
    "A46015129": r"\bPAVASAL\b", "A46041711": r"\bBECSA\b", "A08436107": r"\bCOPISA\b", "A41441122": r"\bEIFFAGE INFRAESTRUCTURAS\b", "A40015851": r"\bALVAC\b",
    "A84408954": r"\bACEINSA MOVILIDAD\b", "B33302696": r"\bAUDECA\b", "A25007832": rf"\bSORIGUE {FORM}\b", "A48027056": rf"\bELECNOR {FORM}\b", "A46146387": r"\bCOBRA INSTALACIONES\b",
    "B80575731": r"\bCOHEMO\b", "B85489276": r"\bSDLE\b|\bSTAR DEFENCE\b", "A28002244": r"\bCASLI\b", "A81055279": r"\bECOASFALT\b", "A41694266": r"\bINABENSA\b",
    "A78931581": r"\bELECTREN\b", "A28337129": r"\bTELICE\b|\bTELEFONOS LINEAS Y CENTRALES\b", "B82387770": r"\bNTT DATA SPAIN\b(?! BPO| INFRA)|\bEVERIS SPAIN\b",
    "A80173115": r"\bMATINSA\b|(?<!ACCIONA )\bMANTENIMIENTO DE INFRAESTRUCTURAS S ?A\b", "A78015880": r"\bAPI MOVILIDAD\b", "A63001705": r"\bCOPTALIA\b", "A28006377": rf"\bSIEMENS {FORM}\b",
    "A28599033": r"\bINDRA SISTEMAS\b(?! DE SEGURIDAD| SEGURIDAD)", "A28017986": r"\bVIAS Y CONSTRUCCIONES\b(?! DEL NORTE)", "A64381072": r"\bCOMSA INSTALACIONES Y SISTEMAS\b",
}


def norm(s: str | None) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", (s or "").upper()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9&+]+", " ", s).strip()


def bare(name: str) -> str:
    """'Pavasal Empresa Constructora, S.A.' -> 'PAVASAL EMPRESA CONSTRUCTORA'."""
    return re.sub(rf"\s+{FORM}( UNIPERSONAL)?$", "", norm(re.sub(r"\(.*?\)", " ", name))).strip()


def joint(name: str) -> bool:
    """True when a winner is several companies: a UTE, or two names with their legal form in one field."""
    if JOINT.search(norm(name)):
        return True
    n = norm(re.sub(r"\(.*?\)", " ", name or ""))
    n = re.sub(r"SOCIEDAD (ANONIMA|LIMITADA)( UNIPERSONAL)?|UNIPERSONAL|SOCIEDAD LABORAL", " SA ", n)
    return len(re.findall(rf"\w{{3,}} (?:{FORM}|{FOREIGN})(?= |$)", n)) > 1


def members(nifs: dict[str, str]) -> dict[str, re.Pattern]:
    """nif -> what the name of a joint venture has to say. Default: the full name of the company."""
    return {n: re.compile(MEMBER.get(n) or rf"\b{re.escape(bare(name))}\b") for n, name in nifs.items()}


def last_day() -> str:
    """End of the last monthly archive, the one /contratos-publicos/ gives. An archive may carry an award with a later date."""
    return json.loads(COVERAGE.read_text(encoding="utf-8"))["coverage"]["last"]


def load(con, db: Path = DB, last: str | None = None) -> dict:
    """`s`: one row per award that is money spent, with the columns this module needs. Returns the copies left out."""
    con.execute(f"attach '{db.as_posix()}' as k (read_only)")
    con.execute(f"""create temp table s as
      select l.entry_id, l.result_n, l.lot_id, l.bnif, l.wnif, l.winner, l.cpv, l.money, l.awarded, l.link, l.offers, t.title, b.name bname
      from k.lots l join k.tenders t using (entry_id) left join k.buyers b on b.nif = l.bnif
      where l.awarded between '{FROM}' and '{last or last_day()}' and l.sys not in ('1','2')""")
    twice = f"bnif = '{CENTRAL}' and money > 0 and (wnif, awarded, money) in (select (wnif, awarded, money) from s where bnif <> '{CENTRAL}' and wnif is not null and money > 0)"
    n, eur = con.execute(f"select count(*), coalesce(sum(money), 0) from s where {twice}").fetchone()
    con.execute(f"delete from s where {twice}")
    return {"n": n, "money": round(eur, 2)}


def who(con, nifs: dict[str, str]) -> None:
    """`w`: (winner, wnif) -> the fined company it is (alone) or the ones it includes (joint)."""
    pats = members(nifs)
    rows = []
    for winner, wnif in con.execute(r"select distinct winner, wnif from s where wnif in (select unnest(?)) or wnif like 'U%' or regexp_matches(upper(winner), '\bU\.? ?T\.? ?E\b|TEMPORAL') or wnif is null", [list(nifs)]).fetchall():
        together = joint(winner) or (wnif or "").startswith("U")
        if together:
            n = norm(winner)
            rows += [(winner, wnif, m, True) for m in {k for k, p in pats.items() if p.search(n)} | ({wnif} if wnif in nifs else set())]
        elif wnif in nifs:
            rows.append((winner, wnif, wnif, False))
    con.execute("create or replace temp table w (winner varchar, wnif varchar, nif varchar, joint boolean)")
    if rows:
        con.executemany("insert into w values (?,?,?,?)", rows)
    con.execute("""create or replace temp table m as
      select s.*, w.nif, w.joint from s join w on s.winner is not distinct from w.winner and s.wnif is not distinct from w.wnif""")


def activity(case: dict) -> str:
    """SQL condition for 'the same activity as the case'."""
    cpv = " or ".join(f"starts_with(cpv, '{p}')" for p in case["cpv"])
    title = f"regexp_matches(lower(title), '{case['title_rx']}')" if case.get("title_rx") else ""
    return f"(({cpv}) and {title})" if cpv and title else f"({cpv or title})"


def buyers(case: dict) -> str:
    """SQL condition for 'the same public bodies', or '' when the decision does not name a closed list."""
    parts = ["bnif in (" + ",".join(f"'{b}'" for b in case["buyer_nifs"]) + ")"] if case["buyer_nifs"] else []
    if case.get("buyer_rx"):
        parts.append(f"regexp_matches(strip_accents(lower(bname)), '{case['buyer_rx']}')")
    return f"({' or '.join(parts)})" if parts else ""


def once(con, where: str, joint_too: bool | None = None) -> dict:
    """{n, money} of the awards in `m` that meet a condition, each counted once."""
    j = "" if joint_too is None else f" and joint = {str(joint_too).lower()}"
    n, eur = con.execute(f"select count(*), coalesce(sum(money), 0) from (select distinct entry_id, result_n, lot_id, money from m where {where}{j})").fetchone()
    return {"n": n, "money": round(eur, 2)}


def per_case(con, case: dict, rows: list[dict]) -> dict:
    """What the companies of one case won after the decision, and how big that is in its activity."""
    nifs = sorted({r["nif"] for r in rows if r["nif"] and standing(r)})
    since = max(FROM, case["date"])
    act, buy = activity(case), buyers(case)
    total_n, total, winners, bids = con.execute(f"select count(*), coalesce(sum(money),0), count(distinct wnif), median(offers) from s where awarded >= '{since}' and {act}").fetchone()
    out = {"since": since, "nifs": len(nifs), "activity": {"n": total_n, "money": round(total, 2), "winners": winners, "bids": bids}}
    base = f"awarded >= '{since}' and nif in ({','.join(repr(n) for n in nifs) or repr('')})"
    for key, extra in (("all", ""), ("act", f" and {act}"), *((("buy", f" and {buy}"), ("both", f" and {act} and {buy}")) if buy else ())):
        out[key] = {"alone": once(con, base + extra, False), "joint": once(con, base + extra, True)}
    if buy:
        n, eur, win = con.execute(f"select count(*), coalesce(sum(money),0), count(distinct wnif) from s where awarded >= '{since}' and {act} and {buy}").fetchone()
        out["both_total"] = {"n": n, "money": round(eur, 2), "winners": win}
    out["top"] = [{"date": str(d), "money": round(e, 2), "buyer": b, "bnif": k, "title": t, "winner": w, "url": u} for d, e, b, k, t, w, u in con.execute(
        f"select distinct awarded, money, bname, bnif, title, winner, link from m where {base} and {act} and money is not null order by money desc, awarded, link limit 8").fetchall()]
    return out


def per_company(con, firms: dict[str, str]) -> dict[str, dict]:
    """nif -> money since the first decision whose fine stands (`firms`: nif -> that date)."""
    out = {}
    for nif, day in firms.items():
        base = f"awarded >= '{max(FROM, day)}' and nif = '{nif}'"
        last = con.execute(f"select max(awarded) from m where {base}").fetchone()[0]
        now = con.execute(f"select winner from m where {base} and not joint group by 1 order by count(*) desc, 1 limit 1").fetchone()
        out[nif] = {"alone": once(con, base, False), "joint": once(con, base, True), "last": str(last) if last else "", "now": now[0] if now else ""}
    return out


def before_after(con, case: dict, rows: list[dict]) -> dict:
    """Share of the activity that the fined companies win on their own, before and after the decision."""
    nifs = ",".join(repr(r["nif"]) for r in rows if r["nif"] and standing(r))
    out = {}
    for key, op in (("before", "<"), ("after", ">=")):
        n, eur, own_n, own = con.execute(f"""select count(*), coalesce(sum(money),0), count(*) filter (wnif in ({nifs})), coalesce(sum(money) filter (wnif in ({nifs})), 0)
          from s where awarded {op} '{case['date']}' and {activity(case)}""").fetchone()
        out[key] = {"n": n, "money": round(eur, 2), "own_n": own_n, "own": round(own, 2)}
    return out


def window(con, rows: list[dict], lo: str, hi: str) -> dict:
    """nif -> awards to each company between two days, both included."""
    out = {}
    for r in rows:
        n, eur = con.execute("select count(*), coalesce(sum(money),0) from s where wnif = ? and awarded between ? and ?", [r["nif"], lo, hi]).fetchone()
        out[r["nif"]] = {"n": n, "money": round(eur, 2)}
    return out


def largest_buyer(con, nif: str, rx: str) -> dict:
    """How much of what a company won came from the buyers whose name matches."""
    n, eur = con.execute("select count(*), coalesce(sum(money),0) from s where wnif = ? and regexp_matches(strip_accents(lower(bname)), ?)", [nif, rx]).fetchone()
    return {"n": n, "money": round(eur, 2)}


def run(db: Path = DB) -> dict:
    con = duckdb.connect()
    copies = load(con, db)
    rows = defaultdict(list)
    names: dict[str, str] = {}
    first: dict[str, str] = {}
    day = {c["id"]: c["date"] for c in cat.CASES}
    for r in fines.rows():
        rows[r["case"]].append(r)
        if r["nif"] and standing(r):
            names.setdefault(r["nif"], r["name"])
            first[r["nif"]] = min(first.get(r["nif"], "9999"), day[r["case"]])
    who(con, names)
    total_n, total, lo, hi = con.execute("select count(*), sum(money), min(awarded), max(awarded) from s").fetchone()
    con.execute("create temp table f (nif varchar, since date)")
    con.executemany("insert into f values (?,?)", [(n, max(FROM, d)) for n, d in first.items()])
    con.execute("create or replace temp table m_all as select m.* from m join f using (nif) where m.awarded >= f.since")
    grand = {}
    for key, cond in (("alone", "not joint"), ("joint", "joint")):
        n, eur = con.execute(f"select count(*), coalesce(sum(money),0) from (select distinct entry_id, result_n, lot_id, money from m_all where {cond})").fetchone()
        grand[key] = {"n": n, "money": round(eur, 2)}
    by = cat.by_id()
    return {"national": {"n": total_n, "money": round(total, 2), "from": str(lo), "to": str(hi), "copies": copies}, "grand": grand, "first": first,
            "cases": {c["id"]: per_case(con, c, rows[c["id"]]) for c in cat.CASES}, "firms": per_company(con, first),
            # The only decisions with enough awards on both sides of their date.
            "before_after": {k: before_after(con, by[k], rows[k]) for k in ("agencias-viaje", "alimentos-prisiones")},
            "ban_window": window(con, rows["agencias-viaje"], *cat.BAN_WINDOW), "indra_defence": largest_buyer(con, INDRA, "defensa|ejercito|armada")}


if __name__ == "__main__":
    import sys
    json.dump(run(), sys.stdout, ensure_ascii=False, indent=1)
