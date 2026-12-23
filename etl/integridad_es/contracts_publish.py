"""Publish the contract checks: open tables (ui/site/public/datos/contratos) and what the pages need (ui/site/radar/data/contratos).

  .venv-integridad/bin/python -m etl.integridad_es.contracts_publish [--db FILE]

Every figure comes from contratos.duckdb (contracts_build). People's names and ids never leave this step: suppliers that
are not legal persons are only counted.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import html
import html.entities
import json
import math
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas

from . import contracts_build as B

ROOT = B.ROOT
OPEN = ROOT / "ui/site/public/datos/contratos"
DATA = ROOT / "ui/site/radar/data/contratos"
YEARS = (2024, 2025, 2026)          # main window: every monthly archive from January 2024
NEAR = 0.9                          # "just under the limit": the last tenth
# Shares of minor contracts at the limit are measured over those of 5,000 EUR or more: below that sum the law lets a body
# leave out what it pays from petty cash (Ley 9/2017 art. 63.4), so bodies that publish their small purchases would look
# better than bodies that do not (with every contract as base, the share mostly measured that: correlation 0.88).
FLOOR = 5000
BUYER_PAGES, SUPPLIER_PAGES = 1300, 1500
SLACK = 1.05                        # a page already published stays while it is this close to the cut: pages do not come and go
# https://www.hacienda.gob.es/rsc/oirescon/informe-anual-supervision-2026/ias2026-modulo1.pdf
OFFICIAL_2025 = {"lots": 250226, "eur": 112331.76e6, "direct_n": 24521, "direct_eur": 29727.82e6, "rest": 225695, "single": 94639, "levels": {"Estado": [60490, 53501.63e6], "Local": [110410, 25722.55e6], "Autonómica": [79326, 33107.59e6]}}
CPV = {"03": "productos agrícolas y ganaderos", "09": "energía y combustibles", "14": "productos de minería", "15": "alimentos y bebidas", "16": "maquinaria agrícola", "18": "ropa y calzado",
       "19": "textiles y plásticos", "22": "impresos y publicaciones", "24": "productos químicos", "30": "ordenadores y material de oficina", "31": "material eléctrico", "32": "equipos de telecomunicaciones",
       "33": "material médico y medicamentos", "34": "vehículos", "35": "seguridad, policía y defensa", "37": "deporte, juegos y música", "38": "equipos de laboratorio", "39": "muebles y limpieza",
       "41": "agua", "42": "maquinaria industrial", "43": "maquinaria de construcción", "44": "materiales de construcción", "45": "obras", "48": "programas informáticos", "50": "reparación y mantenimiento",
       "51": "instalación de equipos", "55": "hostelería y comedores", "60": "transporte", "63": "agencias de viajes y logística", "64": "correos y telecomunicaciones", "65": "agua, luz y gas",
       "66": "seguros y finanzas", "70": "inmobiliaria", "71": "arquitectura e ingeniería", "72": "servicios informáticos", "73": "investigación", "75": "servicios de la Administración", "76": "petróleo y gas",
       "77": "jardinería y montes", "79": "consultoría, seguridad y publicidad", "80": "formación", "85": "sanidad y servicios sociales", "90": "basura, limpieza y medio ambiente",
       "92": "cultura, deporte y ocio", "98": "otros servicios"}


def real(nif: str | None) -> str | None:
    """Buyers of the regional platforms carry a key of ours ('cat:...'), which is not a tax id."""
    return None if not nif or ":" in nif else nif


def open_rows(rows: list[dict], cols: str) -> list[dict]:
    """Columns of an open table: `bnif` and `wnif` go out as nif_organismo and nif_empresa, with our own keys blanked."""
    names = {"bnif": "nif_organismo", "wnif": "nif_empresa"}
    return [{names.get(k, k): real(x[k]) if k == "bnif" else x[k] for k in cols.split()} for x in rows]


def cut(text: str, size: int) -> str:
    """A long title, cut at a word."""
    return text if len(text) <= size else text[:size].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def r2(v, nd=2):
    """Rounds twice, so that what a sum in parallel leaves in the last digits never decides a half."""
    return None if v is None else round(round(float(v), nd + 2), nd)


def plain(text: str) -> str:
    """A title as it reads: some platforms send the codes of a web page inside it ('Metro de Madrid&nbsp;'). A cut may leave half a code."""
    text = re.sub(r"&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z]{2,8});", lambda m: html.unescape(m[0]), text)
    half = re.search(r"&(#\w{0,6}|[a-z]{2,8}|)$", text)                        # '&nb' is half a code; the end of 'EM&E' or 'AT&T' is a name
    if half and (not half[1] or half[1][0] == "#" or any(code.startswith(half[1]) for code in html.entities.html5)):
        text = text[:half.start()]
    return re.sub(r"\s+", " ", text).strip()


def tidy(v, nd: int = 6):
    """Rounds every float: cents for money, `nd` decimals for shares. Sums made in parallel differ in the last digits."""
    if isinstance(v, (float, Decimal)):
        return round(float(v), nd if abs(v) < 100 else 2)
    if isinstance(v, str):
        return plain(v) if "&" in v and not v.startswith("http") else v
    if isinstance(v, dict):
        return {k: tidy(x, nd) for k, x in v.items()}
    return [tidy(x, nd) for x in v] if isinstance(v, (list, tuple)) else v


class Out:
    def __init__(self, con: duckdb.DuckDBPyConnection):
        self.con = con
        OPEN.mkdir(parents=True, exist_ok=True)
        DATA.mkdir(parents=True, exist_ok=True)

    def rows(self, sql: str, *args) -> list[dict]:
        cur = self.con.execute(sql, args)
        cols = [d[0] for d in cur.description]
        return [{c: float(v) if isinstance(v, Decimal) else v for c, v in zip(cols, r)} for r in cur.fetchall()]

    def one(self, sql: str) -> dict:
        return self.rows(sql)[0]

    def csv(self, name: str, rows: list[dict]) -> None:
        with (OPEN / name).open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            for r in rows:
                w.writerow({k: "" if v is None else tidy(v, 4) for k, v in r.items()})
        print(f"contracts_publish: {name}: {len(rows):,} rows, {(OPEN / name).stat().st_size / 1e6:.1f} MB")

    def json(self, name: str, data) -> None:
        path = DATA / name
        path.write_text(json.dumps(tidy(data), ensure_ascii=False, separators=(",", ":"), default=str) + "\n", encoding="utf-8")
        print(f"contracts_publish: {name}: {path.stat().st_size / 1e6:.2f} MB")


# Joint ventures without a word for it in their name, checked in the file of the award.
VENTURES = {("TUSGSAL DIREXIS", "A58011339")}     # contractaciopublica.cat .../300160839: night and day buses of the north of Barcelona
# The name most bodies write for these tax ids is that of a subsidiary.
OFFICIAL = {"A48010615": "Iberdrola, S.A.", "A78374725": "Repsol, S.A."}


def shared(winner: str | None, own: str) -> bool:
    """An award to several companies published with the tax id of one of them, whose usual name is `own`.

    'UTE Acciona-Dragados-Rover' always is; two names with their legal form only if the second one is another company:
    'Ingeus SL Ingeus SL' and 'AXA Seguros Generales SA de Seguros y Reaseguros SA' are one."""
    if not B.joint(winner) or B.joint(own):
        return False
    mine, words = set(B.norm(own).split()), B.norm(re.sub(r"\(.*?\)", " ", winner)).split()
    return bool(B.JOINT.search(B.norm(winner))) or any(len(w) > 3 and w not in mine for w in words)


def views(con) -> None:
    """Working views shared by the national, buyer and supplier tables. Companies carry their readable name everywhere.

    Money and expected shares are decimals: their sums are exact, so the same archives always give the same files."""
    def keep(table: str, rows: list[tuple], cols: list[str]) -> None:
        con.register("rows_df", pandas.DataFrame(rows, columns=cols).astype("string"))
        con.execute(f"create or replace temp table {table} as select * from rows_df")
        con.unregister("rows_df")

    keep("named", [(k, OFFICIAL.get(k) or company(n)) for k, n in con.execute("select nif, name from suppliers").fetchall()], ["nif", "name"])
    # A joint venture has a tax id of its own. Published with the one of a member, the whole award would count as hers: it goes without
    # a company, and `mate` keeps the tax id it came with.
    pairs = con.execute("select distinct l.winner, l.wnif, s.name from lots l join named s on s.nif = l.wnif where l.wnif not like 'U%' and l.winner is not null").fetchall()
    keep("venture", sorted({(w, k) for w, k, own in pairs if (w, k) in VENTURES or shared(w, own)}), ["winner", "nif"])
    con.execute(f"""create or replace temp view aw as
      select l.* replace (l.money::decimal(18, 2) as money, case when v.nif is null then l.wnif end as wnif), v.nif mate, t.title, t.called, t.deadline, t.folder_id, b.name bname, b.level, b.region, b.slug bslug, s.name sname
      from lots l join tenders t using (entry_id) left join buyers b on b.nif = l.bnif left join venture v on v.nif = l.wnif and v.winner = l.winner left join named s on s.nif = l.wnif and v.nif is null
      where l.y between {YEARS[0]} and {YEARS[-1]}""")
    con.execute("create or replace temp view alone as select * from scored s anti join venture v on v.nif = s.wnif and v.winner = s.winner")
    # Direct award: negotiated without a call for tenders. Framework set-ups (sys 1, 2) are ceilings, not purchases: out of money.
    con.execute("create or replace temp view spend as select * from aw where sys not in ('1','2')")
    # How many of its contracts would be negotiated without a call if each buyer did as the country does with the same purchases.
    con.execute("""create or replace temp view nego as
      with b as (select *, coalesce(left(cpv, 2), '') div, case when money < 15000 then 'a' when money < 60000 then 'b' when money < 140000 then 'c' when money < 1000000 then 'd' when money is null then 'x' else 'e' end size, (proc = '3')::int direct, coalesce(kind, '') what from spend),
           c as (select what, div, size, count(*) n, avg(direct) p from b group by all), k as (select what, avg(direct) p from b group by 1)
      select b.*, (case when c.n >= 30 then c.p else k.p end)::decimal(9, 6) expected from b join c using (what, div, size) join k using (what)""")
    # Minor contracts, one row each. `big`: the base of the shares at the limit.
    con.execute(f"""create or replace temp view mn as
      select m.* replace (m.amt::decimal(18, 2) as amt), b.name bname, b.level, b.region, b.slug bslug, s.name sname, m.amt >= {NEAR} * m.lim and m.amt <= m.lim near, m.amt >= {FLOOR} and m.amt <= m.lim big, (m.kind = '3') works
      from minors m left join buyers b on b.nif = m.bnif left join named s on s.nif = m.wnif where m.amt > 0 and m.kind in ('1','2','3')""")
    # Share at the limit that a buyer, or a supplier, would have if it did as the country does with the same purchases.
    con.execute("""create or replace temp view mscored as
      with b as (select *, coalesce(left(cpv, 2), '') div from mn where big and y between 2023 and 2026),
           c as (select kind, div, count(*) n, avg(near::int) p from b group by all), k as (select kind, avg(near::int) p from b group by 1)
      select b.*, (case when c.n >= 300 then c.p else k.p end)::decimal(9, 6) expected from b join c using (kind, div) join k using (kind)""")


def national(o: Out) -> dict:
    con = o.con
    comp = f"proc in {B.COMPETITIVE} and sys = '0' and offers >= 1"
    d: dict = {}
    d["coverage"] = o.one("""select min(awarded) filter(where y >= 2024) first, max(awarded) filter(where y <= 2026) last, count(*) lots, sum(money) filter(where sys not in ('1','2')) eur,
                             count(distinct bnif) buyers, count(*) filter(where amt is not null and money is null) amounts_out from aw""")
    files = [p.name.split("_")[:2] for p in B.PARQUET.glob("*_folders.parquet")]
    d["coverage"]["months"] = {fam: sum(12 if len(p) == 4 else 1 for f, p in files if f == fam) for fam in ("main", "aggregated", "minor")}
    d["coverage"]["periods"] = sorted("_".join(f) for f in files)
    # The November archive already carries a few awards dated in December: the span ends with the last month archived.
    month = max(p for f, p in files if f == "main" and len(p) == 6)
    d["coverage"]["last"] = f"{month[:4]}-{month[4:]}-{calendar.monthrange(int(month[:4]), int(month[4:]))[1]}"
    d["coverage"]["read"] = max(json.loads(p.read_text(encoding="utf-8")).get("retrieved_at", "")[:10] for p in B.PARQUET.glob("*_receipt.json"))
    # Years whose twelve monthly archives of minor contracts are all here.
    d["full_minor_years"] = [y for y in range(2018, 2027) if ["minor", str(y)] in files or sum(f == "minor" and p.startswith(str(y)) for f, p in files) == 12]
    d["coverage"]["minors"] = o.rows("select y, count(*) n, sum(amt::decimal(18, 2)) eur from minors where y between 2018 and 2026 and amt > 0 and amt <= lim group by 1 order by 1")
    d["single_year"] = o.rows(f"""select y, count(*) n, avg((offers = 1)::int) filter(where proc <> '3' and offers >= 1) official, count(*) filter(where proc <> '3' and offers >= 1) n_official,
                                  avg((offers = 1)::int) filter(where {comp}) open, count(*) filter(where {comp}) n_open from lots where y between 2023 and 2026 group by 1 order by 1""")
    d["single_level"] = o.rows(f"select level, count(*) n, avg((offers = 1)::int) share from aw where {comp} and level is not null group by 1 order by 3 desc")
    d["single_kind"] = o.rows(f"select kind, count(*) n, avg((offers = 1)::int) share from aw where {comp} and kind in ('1','2','3') group by 1 order by 3 desc")
    d["single_sector"] = [r | {"name": CPV.get(r["div"], r["div"])} for r in o.rows(f"""select left(cpv, 2) div, count(*) n, avg((offers = 1)::int) share, sum(money) eur from aw where {comp} group by 1 having count(*) >= 300 order by 3 desc""")]
    d["single_region"] = o.rows(f"select region, count(*) n, avg((offers = 1)::int) share from aw where {comp} and region is not null group by 1 having count(*) >= 200 order by 3 desc")
    # Price against the announced ceiling, by number of bidders.
    d["discount"] = o.rows("""select kind, least(offers, 6) offers, count(*) n, median(1 - amt / budget) med, avg((amt / budget >= 0.99)::int) none,
                              quantile_cont(1 - amt / budget, 0.25) q1, quantile_cont(1 - amt / budget, 0.75) q3
                              from aw where proc in ('1','9') and sys = '0' and kind in ('1','2','3') and offers >= 1 and amt > 0 and budget > 0 and amt / budget between 0.2 and 1.001 group by 1, 2 order by 1, 2""")
    d["discount_all"] = o.rows("""select least(offers, 6) offers, count(*) n, median(1 - amt / budget) med, avg((amt / budget >= 0.99)::int) none
                              from aw where proc in ('1','9') and sys = '0' and offers >= 1 and amt > 0 and budget > 0 and amt / budget between 0.2 and 1.001 group by 1 order by 1""")
    d["direct"] = o.one("select count(*) filter(where proc = '3') n, count(*) total, sum(money) filter(where proc = '3') eur, sum(money) total_eur from spend")
    d["direct_year"] = o.rows("select y, count(*) filter(where proc = '3') n, count(*) total, sum(money) filter(where proc = '3') eur, sum(money) total_eur from spend group by 1 order by 1")
    d["direct_level"] = o.rows("select level, count(*) filter(where proc = '3') n, count(*) total, sum(money) filter(where proc = '3') eur, sum(money) total_eur from spend where level is not null group by 1 order by 1")

    # The same year counted as the official supervisor counts it (OIReScon, Informe Anual de Supervisión 2026, module I):
    # every lot awarded in 2025 outside framework set-ups, one bidder over everything not negotiated without a call.
    cols = "count(*) lots, sum(money) eur, count(*) filter(where proc = '3') direct_n, sum(money) filter(where proc = '3') direct_eur, count(*) filter(where proc <> '3') rest, count(*) filter(where proc <> '3' and offers = 1) single"
    d["benchmark"] = {"ours": o.one(f"select {cols} from spend where y = 2025"), "official": OFFICIAL_2025,
                      "levels": {r["level"]: [r["lots"], r["eur"]] for r in o.rows(f"select level, {cols} from spend where y = 2025 and level is not null group by 1 order by 1")},
                      "as_published": o.one("select lots, eur from as_published where y = 2025"), "once": o.one("select lots, rows_before, eur_before - eur_after eur from once where y = 2025"),
                      "republished": o.one("select lots, eur from republished where y = 2025")}
    # Awards the platform carries more than once (contracts_build.once), over the whole window.
    d["once"] = o.one("select sum(lots)::bigint lots, sum(rows_before)::bigint rows_before, sum(eur_before) eur_before, sum(eur_after) eur_after from once where y between 2024 and 2026")
    d["republished"] = o.one("select sum(lots)::bigint lots, sum(eur) eur from republished where y between 2024 and 2026")
    d["concentration"] = o.one("""with s as (select wnif, sum(money) eur from spend where sname is not null group by 1), r as (select eur, row_number() over (order by eur desc) k from s)
                                  select count(*) companies, sum(eur) eur, sum(eur) filter(where k <= 10) top10, sum(eur) filter(where k <= 100) top100, sum(eur) filter(where k <= 1000) top1000 from r""")
    d["town_single"] = o.one("select avg(single) s from scored join buyers b on b.nif = bnif where b.town")["s"]
    d["open_all"] = o.one(f"select count(*) n, avg((offers = 1)::int) share, count(*) filter(where offers = 1) single_n, sum(money) filter(where offers = 1) single_eur, sum(money) eur from aw where {comp}")
    # Minor contracts against the legal limit. Before 9 March 2018 it stood at 18,000 and 50,000 EUR.
    periods = [("antes", "awarded >= '2017-01-01' and awarded < '2018-03-09'"), ("despues", "awarded >= '2018-03-09'")]
    d["pile"] = {}
    for works, step, top in ((False, 500, 20000), (True, 1000, 55000)):
        for key, where in periods:
            d["pile"][f"{'obras' if works else 'servicios'}_{key}"] = [[int(r["b"]), r["n"]] for r in o.rows(
                f"select ceil(amt / {step}) * {step} b, count(*) n from mn where works = {works} and {where} and amt <= {top} group by 1 order by 1")]
    d["near_year"] = o.rows("""select y, count(*) filter(where not works and big) n_sv, count(*) filter(where not works and near) near_sv, count(*) filter(where works and big) n_ob, count(*) filter(where works and near) near_ob
                               from mn where y between 2018 and 2026 group by 1 order by 1""")
    d["near_level"] = o.rows("""select level, count(*) filter(where not works and big) n_sv, count(*) filter(where not works and near) near_sv, count(*) filter(where works and big) n_ob, count(*) filter(where works and near) near_ob
                                from mn where y between 2023 and 2026 and level is not null group by 1 order by 1""")
    d["near_top"] = o.rows("""select count(*) filter(where not works and amt > lim - 500 and amt <= lim) last500, count(*) filter(where not works and amt > lim and amt <= lim + 500) next500, count(*) filter(where not works and amt > lim - 3000 and amt <= lim - 2500) before500,
                               count(*) filter(where works and amt > lim - 1000 and amt <= lim) last1000, count(*) filter(where works and amt > lim and amt <= lim + 1000) next1000, count(*) filter(where works and amt > lim - 5000 and amt <= lim - 4000) before1000
                               from mn where awarded >= '2018-03-09'""")[0]
    d["late"] = o.one("""select count(*) n, count(*) filter(where published > date_trunc('quarter', awarded) + interval 6 month) late, median(date_diff('day', awarded, published)) med from minors
                         where published >= awarded and awarded >= '2023-01-01' and amt >= 5000 and amt <= lim""")
    return d


def repeated(o: Out) -> list[dict]:
    """Same contracting body, same company, same year: three or more minor contracts in the last tenth under the limit.

    By contracting body and not by tax id: a regional government signs with one id through a hundred boards that buy on their own."""
    rows = o.rows(f"""
      select bnif, bname organismo, bslug, mode(buyer order by buyer) organo, wnif, sname empresa, y ejercicio, case when works then 'obras' else 'servicios y suministros' end tipo, max(lim) limite,
        count(*) contratos, count(*) filter(where near) al_limite, sum(amt) importe, sum(amt) filter(where near) importe_al_limite, count(distinct awarded) filter(where near) fechas,
        list({{'t': left(title, 160), 'e': amt, 'd': awarded, 'l': link}} order by awarded, amt desc, link) filter(where near) detalle
      from mn where sname is not null and bname is not null and amt <= lim and y between 2018 and 2026 and awarded >= '2018-03-09'
      group by bnif, bname, bslug, coalesce(bpid, buyer), wnif, sname, y, works having count(*) filter(where near) >= 3 order by al_limite desc, importe_al_limite desc, bnif, wnif, organo, ejercicio, tipo, coalesce(bpid, buyer)""")
    return rows


def same_day(o: Out) -> list[dict]:
    """Same contracting body, same company, same award date: contracts that together exceed the limit each one respects."""
    return o.rows(f"""
      select bnif, bname organismo, bslug, mode(buyer order by buyer) organo, wnif, sname empresa, awarded fecha, case when works then 'obras' else 'servicios y suministros' end tipo, max(lim) limite,
        count(*) contratos, count(*) filter(where near) al_limite, sum(amt) importe, list({{'t': left(title, 160), 'e': amt, 'l': link}} order by amt desc, link)[1:12] detalle
      from mn where sname is not null and bname is not null and amt <= lim and awarded >= '2018-03-09' and y <= 2026
      group by bnif, bname, bslug, coalesce(bpid, buyer), wnif, sname, awarded, works having count(*) >= 2 and sum(amt) > max(lim) and count(*) filter(where near) >= 2 order by importe desc, bnif, wnif, organo, fecha, tipo, coalesce(bpid, buyer)""")


def overruns(o: Out) -> list[dict]:
    """Single-lot contracts, awarded by competition or not, whose signed amendments add up: final = award + amendments.

    A final price over ten times the announced ceiling is taken as a typing error (a row with tecleo=True, never published)."""
    rows = o.rows("""with a as (select entry_id, count(*) lots, max(amt) aw, any_value(winner) w, any_value(wnif) wnif, min(awarded) d, any_value(offers) offers from lots group by 1)
      select t.entry_id, t.bnif, b.name organismo, b.slug bslug, b.level, t.title titulo, t.link enlace, t.est, t.mods, t.kind, t.sys, t.urgency, a.aw, a.wnif, s.name empresa, a.w, a.d, a.offers
      from tenders t join a using (entry_id) join buyers b on b.nif = t.bnif left join venture v on v.nif = a.wnif and v.winner = a.w left join named s on s.nif = a.wnif and v.nif is null
      where t.n_mods > 0 and t.est > 0 and a.lots = 1 and a.aw > 0 and t.fam = 'main' and t.sys not in ('1','2') and not regexp_matches(lower(t.title), 'acuerdo marco|\\bam\\b')""")
    out = []
    for r in rows:
        mods = json.loads(r["mods"])
        finals, deltas = [m[2] for m in mods if m[2]], [m[1] for m in mods if m[1]]
        if not finals:
            continue
        final = max(finals)
        if abs(final - r["aw"] - sum(deltas)) > 0.02 * final or r["aw"] > 1.02 * r["est"] or final < r["aw"]:
            continue  # the three amounts must agree with each other
        ute = B.joint(r["w"])
        out.append({"organismo": r["organismo"], "bslug": r["bslug"], "bnif": r["bnif"], "nivel": r["level"], "titulo": r["titulo"], "tipo": B.KINDS.get(r["kind"], "otros"), "empresa": r["empresa"] or (company(r["w"]) if ute else None),
                    "wnif": r["wnif"] if r["empresa"] else None, "adjudicado": str(r["d"]), "ofertas": r["offers"], "importe": r["aw"], "valor_estimado": r["est"], "final": final, "cambios": len(deltas),
                    "sube_pct": final / r["aw"] - 1 if r["aw"] >= 0.05 * r["est"] else None,  # below that the award is a price per unit
                    "sobre_estimado": final - r["est"], "enlace": r["enlace"], "emergencia": r["urgency"] == "3", "tecleo": final > 10 * r["est"]})
    return sorted(out, key=lambda x: (-x["sobre_estimado"], x["enlace"]))


RENTAL = re.compile(r"(?i)alquiler|arrendamiento|maquinaria|cami[oó]n|retro|dumper|excavadora")


def rises(over: list[dict]) -> dict:
    """How the published rises pile up at the legal ceilings (works: 10, 15, 20 and 50 % of the first price), who reaches the
    last one, and how much of the rest could be plain extensions or emergency orders."""
    up = [x for x in over if x["sobre_estimado"] > 0]
    works = [x for x in over if x["tipo"] == "obras" and (x["sube_pct"] or 0) > 1e-4]
    points = [math.ceil(100 * x["sube_pct"] - 0.01) for x in works]          # 49.2 % and 50 % are both the 50th point; 0.01 for the cents
    who: dict[str, dict] = {}
    for x, p in zip(works, points):
        w = who.setdefault(x["bnif"], {"bnif": x["bnif"], "n": 0, "at50": 0, "eur": 0.0})
        w["n"] += 1
        w["at50"] += p == 50
        w["eur"] += (x["final"] - x["importe"]) if p == 50 else 0
    top = sorted((w for w in who.values() if w["at50"]), key=lambda w: (-w["at50"], -w["eur"]))
    first = top[0]["bnif"] if top else None
    rest = [p for x, p in zip(works, points) if x["bnif"] != first]
    rent = sum(p == 50 and x["bnif"] == first and bool(RENTAL.search(x["titulo"])) for x, p in zip(works, points))
    twice = lambda x: 2 * x["final"] / x["importe"]                          # noqa: E731  one and a half, two, two and a half times...
    longer = [x for x in up if x["tipo"] != "obras" and twice(x) > 2.9 and abs(twice(x) - round(twice(x))) < 0.01]
    rush = [x for x in up if x["emergencia"]]
    return {"n": len(works), "points": [points.count(k) for k in range(1, 61)], "more": sum(p > 60 for p in points), "top": top, "first_rent": rent, "rest": {k: rest.count(k) for k in (49, 50, 51)},
            "longer": [len(longer), sum(x["sobre_estimado"] for x in longer)], "rush": [len(rush), sum(x["sobre_estimado"] for x in rush)]}


def direct_awards(o: Out) -> tuple[list[dict], list[dict]]:
    """Negotiated without a call for tenders: the biggest contracts, and the sectors that use it most."""
    top = o.rows("""select bnif, bname organismo, bslug, level nivel, left(title, 220) titulo, case when sname is not null then wnif end wnif, sname empresa, n_winners, money importe, awarded fecha, kind, left(cpv, 2) cpv, link enlace
                    from spend where proc = '3' and money > 0 and bname is not null order by money desc, link, result_n, wnif limit 1000""")
    by = o.rows("""select left(cpv, 2) div, count(*) filter(where proc = '3') n, count(*) total, sum(money) filter(where proc = '3') eur, sum(money) total_eur from spend group by 1 having count(*) filter(where proc = '3') >= 40 order by 4 desc""")
    return top, [r | {"name": CPV.get(r["div"], "otros")} for r in by]


def by_party(o: Out) -> list[dict]:
    """Town halls by the party of their mayor: single-bid lots and minor contracts at the limit, observed and expected.

    Expected single bids: same kind, sector and size of contract, times what is normal among the town halls of its region.
    Expected minors at the limit: town halls of the same region and population band, works and the rest apart, over
    contracts of 5,000 EUR or more."""
    towns_csv = B.ROOT / "ui/site/public/datos/municipios/municipios.csv"
    o.con.execute(f"""create or replace temp table party as select b.nif, t.familia_partido fam, t.comunidad cc, least(3, (try_cast(t.habitantes_2026 as int) > 5000)::int + (try_cast(t.habitantes_2026 as int) > 20000)::int + (try_cast(t.habitantes_2026 as int) > 100000)::int) band
                      from buyers b join read_csv('{towns_csv}', all_varchar=true) t on t.ine = b.ine where b.town""")
    return o.rows("""
      with s as (select p.*, x.single, x.expected from scored x join party p on p.nif = x.bnif),
           r as (select cc, sum(single) / sum(expected) k from s group by 1),
           s2 as (select fam, count(*) lots, sum(single) single_n, sum(expected * k) single_exp, count(distinct nif) towns from s join r using (cc) group by 1),
           m as (select p.*, mn.works, mn.near::int near from mn join party p on p.nif = mn.bnif where y between 2023 and 2026 and big),
           c as (select cc, band, works, count(*) n, avg(near) p from m group by all), w as (select band, works, avg(near) p from m group by all),
           m2 as (select fam, count(*) minors, sum(near) near_n, sum(case when c.n >= 300 then c.p else w.p end) near_exp, count(distinct nif) towns_m from m join c using (cc, band, works) join w using (band, works) group by 1)
      select fam, lots, single_n, single_exp, towns, minors, near_n, near_exp, towns_m from s2 full join m2 using (fam) order by lots desc nulls last""")


def buyer_table(o: Out) -> list[dict]:
    con = o.con
    base = {r["nif"]: r for r in o.rows("select * from buyers")}
    out: dict[str, dict] = {k: dict(nif=k, name=v["name"], body=v["body"], level=v["level"], region=v["region"], province=v["province"], ine=v["ine"], slug=v["slug"]) for k, v in base.items()}

    def add(sql: str, *cols: str) -> None:
        for r in o.rows(sql):
            if r["bnif"] in out:
                for c in cols or [c for c in r if c != "bnif"]:
                    out[r["bnif"]][c] = r[c]

    add("select bnif, count(*) lots, sum(money) eur, count(*) filter(where proc = '3') direct_n, sum(money) filter(where proc = '3') direct_eur, count(distinct wnif) winners from spend group by 1")
    add("select bnif, count(*) single_base, sum(single) single_n, sum(expected::decimal(9, 6)) single_exp from scored group by 1")
    add("select bnif, count(*) direct_base, sum(expected) direct_exp from nego group by 1")
    add("""select bnif, median(1 - amt / budget) discount from aw where proc in ('1','9') and sys = '0' and offers >= 1 and amt > 0 and budget > 0 and amt / budget between 0.2 and 1.001 group by 1 having count(*) >= 20""")
    add("select bnif, count(*) minors, sum(amt) minors_eur from mn where y between 2023 and 2026 and amt <= lim group by 1")
    add("select bnif, count(*) near_base, count(*) filter(where near) near_n, sum(expected) near_exp from mscored group by 1")
    add("select bnif, count(*) pairs_base from mn where big and sname is not null and awarded >= '2018-03-09' and y <= 2026 group by 1")   # same span as repeated()
    add("""select bnif, avg((published > date_trunc('quarter', awarded) + interval 6 month)::int) late_share, count(*) late_base from minors where published >= awarded and awarded >= '2023-01-01' and amt >= 5000 and amt <= lim group by 1""")
    for r in out.values():
        for k in ("lots", "eur", "direct_n", "direct_eur", "winners", "single_base", "single_n", "single_exp", "minors", "minors_eur", "near_base", "near_n", "near_exp", "pairs_base", "late_base", "direct_base", "direct_exp"):
            r.setdefault(k, 0)
            r[k] = r[k] or 0
        r.setdefault("discount", None)
        r.setdefault("late_share", None)
    return [r for r in out.values() if r["lots"] or r["minors"]]


def supplier_table(o: Out) -> list[dict]:
    out: dict[str, dict] = {}
    for r in o.rows("""select wnif, any_value(sname) as name, count(*) lots, sum(money) eur, count(distinct coalesce(bnif, entry_id)) buyers, count(*) filter(where proc = '3') direct_n, sum(money) filter(where proc = '3') direct_eur
                       from spend where sname is not null group by 1"""):
        out[r["wnif"]] = r
    for r in o.rows("select wnif, count(*) single_base, sum(single) single_n, sum(expected::decimal(9, 6)) single_exp from alone where wnif is not null group by 1"):
        if r["wnif"] in out:
            out[r["wnif"]].update({k: r[k] for k in ("single_base", "single_n", "single_exp")})
    for r in o.rows("select mate wnif, count(*) shared_n, sum(money) shared_eur from spend where mate is not null group by 1"):
        out.setdefault(r["wnif"], {"wnif": r["wnif"], "name": o.rows("select name from named where nif = ?", r["wnif"])[0]["name"], "lots": 0, "eur": 0, "buyers": 0, "direct_n": 0, "direct_eur": 0}).update({k: r[k] for k in ("shared_n", "shared_eur")})
    for r in o.rows("select wnif, any_value(sname) as name, count(*) minors, sum(amt) minors_eur, count(*) filter(where near) near_n, count(distinct bnif) minor_buyers from mn where sname is not null and y between 2023 and 2026 and amt <= lim group by 1"):
        out.setdefault(r["wnif"], {"wnif": r["wnif"], "name": r["name"], "lots": 0, "eur": 0, "buyers": 0, "direct_n": 0, "direct_eur": 0}).update({k: r[k] for k in ("minors", "minors_eur", "near_n", "minor_buyers")})
    for r in out.values():
        for k in ("eur", "direct_eur", "single_base", "single_n", "single_exp", "minors", "minors_eur", "near_n", "minor_buyers", "shared_n", "shared_eur"):
            r[k] = r.get(k) or 0
    kept = B.addresses("empresa")
    seen = set(kept.values())
    for r in sorted(out.values(), key=lambda r: (-round(r["eur"] + r["minors_eur"], 2), r["wnif"])):
        base = B.slug(r["name"]) or r["wnif"].lower()
        r["slug"] = kept.get(r["wnif"]) or (base if base not in seen else f"{base}-{r['wnif'].lower()}")
        seen.add(r["slug"])
    return list(out.values())


# A winner without a valid tax id is named only when its own name says it is a firm or a joint venture, never a person.
FIRM = r"(^|[ ,.(])(UTE|U\.T\.E|S\. ?A|S\. ?L|SA|SL|SAU|SLU|SLP|SLL|SAS|SRL|GMBH|LTD|LIMITED|INC|B\.V|BV|AG|SPA|S\.P\.A|SARL|SCOOP|S\.COOP|LLC|PLC|CORP)([ ,.)]|$)|UNI[OÓ]N TEMPORAL|COOPERATIVA|FUNDACI|ASOCIACI|UNIVERSI"
UPPER = {"SA", "SL", "SAU", "SLU", "SLL", "SLP", "SME", "MP", "UTE", "SCOOP", "FCC", "OHL", "OHLA", "ACS", "TK", "IBM", "HP", "SAP", "GMV", "AXA", "NTT", "DKV", "ISS", "KPMG", "BBVA", "SGS", "ITV", "RTVE", "COPE", "SER", "IDCQ", "MAZ", "EMT", "ONCE", "IMESAPI", "TSK", "TDE", "TME", "TSOL"}
SMALL = {"de", "del", "la", "las", "los", "el", "y", "e", "en", "para", "por", "a", "al", "i", "d", "les", "dels", "und", "and", "of", "the"}


FORM = re.compile(r"(?i)[\s,.]+(s\.?\s?[al]\.?\s?[ulp]?\.?)$")                      # S.L., sa, S.A.U... closing a name
QUOTES = " \"'“”«»:"
VENTURE = re.compile(r"(?i)[\s,;.(-]*\b(en )?uni[oó]n temporal de empresas\b[\s,;.)-]*")
VENTURE_LAW = re.compile(r"(?i)^(ley )?18/(19)?82[\s,.-]*(de \d+ de \w+( de \d{4})?)?[\s,.-]*")
ROMAN = re.compile(r"^C{0,3}(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")


# What some bodies write inside the name of a firm and is not its name: who signs for it, tax ids, the code of its register.
SIGNS = re.compile(r"(?i)[\s,;.(-]*\b(representante( legal)?|representad[oa] por|en representaci[oó]n de|con d\.?n\.?i\b).*$")
IDS = re.compile(r"(?i)[\s,;(]*(\bcon )?\b[nc]\.?i\.?f\b[\s.:nº]*[a-z][\s-]?\d{7,8}[a-z0-9]?\b\)?|\s*\b\d{8,9}[ -]?[a-z]\b")
# A person inside a joint venture: 'UTE Don Nombre Apellido Apellido y Morante Bus SL'. Don Benito is a town.
PERSON = re.compile(r"(?i)\b(don|doña|dña\.?|dª\.?|d\.)\s+(?!benito\b)([a-záéíóúàèòüïñç]+\s+){2,4}[a-záéíóúàèòüïñç]+(?=\s*(,|\(|\)|$| [-–] | y | e | ute\b))")


def company(name: str) -> str:
    """The name of a firm in one readable spelling, without the people or tax ids that some bodies write next to it."""
    clean = spelling(IDS.sub("", SIGNS.sub("", html.unescape(name).replace("&' || '", "&"))))       # the escape of a database left inside the name
    return PERSON.sub("un particular", clean) if re.search(r"(?i)\bute\b|uni[oó]n temporal", clean) else clean


def spelling(name: str) -> str:
    """'ELECNOR SERVICIOS Y PROYECTOS, S.A.U.' -> 'Elecnor Servicios y Proyectos, S.A.U.'. Names already written with
    capitals keep them; only their legal form is tidied: 'Pinus,sa' -> 'Pinus, SA'."""
    name = re.sub(r"\s+", " ", name).strip()
    v = VENTURE.search(name)
    if v:   # 'Uno, S.A. y Dos, S.A., Unión Temporal de Empresas, Ley 18/1982, abreviadamente UTE UNO DOS' -> 'UTE Uno, S.A. y Dos, S.A.'
        head = re.sub(r"(?i)^(ute|u\.t\.e\.)[\s:-]+", "", name[:v.start()].strip(QUOTES))
        name = "UTE " + (head if len(head) > 5 else VENTURE_LAW.sub("", name[v.end():])).strip(QUOTES)
    form, m = "", FORM.search(name)
    if m:
        core = re.sub(r"[^A-Z]", "", m[1].upper())
        form = ("." + ".".join(core) + ".")[1:] if "." in m[1] else core
        name = name[:m.start()] + (", " if "," in m[0] else " ")
    else:
        name = name.strip(" .,;-")
    letters = [c for c in name if c.isalpha()]
    share = sum(c.isupper() for c in letters) / len(letters) if letters else 0.5
    if 0 < share < 0.8:
        return (name + form).strip()
    parts = re.split(r"([\s,/()&+-]+)", name)
    for i, w in enumerate(parts):
        core = re.sub(r"[^\w]", "", w).upper()
        if i % 2 or not core:
            continue
        alone = i and parts[i - 1].endswith(" ") and (i + 1 == len(parts) or parts[i + 1].startswith((" ", "(")))
        if core in UPPER or ("." in w and len(core) <= 5 and share) or (core.isalpha() and len(core) <= 5 and share and not re.search("[AEIOUÁÉÍÓÚÜY]", core)) or (len(core) > 1 and ROMAN.match(core)):
            parts[i] = w.upper()
        elif alone and core.lower() in SMALL:
            parts[i] = w.lower()
        else:
            parts[i] = re.sub(r"[^\W\d_]+", lambda m: m[0][0].upper() + m[0][1:], w.lower(), count=0 if "." in w else 1)
            parts[i] = re.sub(r"^([DL])'(\w)", lambda m: f"{m[1].lower() if alone else m[1]}'{m[2].upper()}", parts[i])
    return ("".join(parts) + form).strip()


def choose(rows, key: str, weight, size: int, published: dict[str, str]) -> list[dict]:
    """Who gets a page: the first `size` by weight, and those that already have one while they stay just behind."""
    ranked = sorted(rows, key=lambda r: (-round(weight(r), 6), r[key]))
    return ranked[:size] + [r for r in ranked[size:int(size * SLACK)] if r[key] in published]


def register(kind: str, pages: list[dict]) -> int:
    """Writes down the addresses of the new pages. A page that leaves keeps its own, in case it comes back."""
    rows = list(csv.DictReader(B.ADDRESSES.read_text(encoding="utf-8").splitlines())) if B.ADDRESSES.exists() else []
    known = {(r["tipo"], r["nif"]) for r in rows}
    new = [{"tipo": kind, "nif": p["nif"], "direccion": p["slug"]} for p in pages if (kind, p["nif"]) not in known]
    with B.ADDRESSES.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=("tipo", "nif", "direccion"), lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows + new, key=lambda r: (r["tipo"], r["nif"])))
    return len(new)


def details(o: Out, buyers: list[dict], suppliers: list[dict], pairs: list[dict], over: list[dict], more_b: set[str], more_s: set[str]) -> tuple[list[dict], list[dict]]:
    """What each buyer page and each supplier page lists."""
    con = o.con
    sslug = {s["wnif"]: (s["name"], s["slug"]) for s in suppliers}
    sname = {k: v[0] for k, v in sslug.items()}
    bname = {b["nif"]: (b["name"], b["slug"]) for b in buyers}

    def grouped(sql: str, key: str) -> dict[str, list[dict]]:
        out = defaultdict(list)
        for r in o.rows(sql):
            out[r.pop(key)].append(r)
        return out

    by_year_b = grouped("select bnif, y, count(*) n, sum(money) eur from spend where bnif is not null group by all order by y", "bnif")
    by_year_s = grouped("select wnif, y, count(*) n, sum(money) eur from spend where sname is not null group by all order by y", "wnif")
    top_s = grouped(f"""select bnif, wnif, count(*) n, sum(money) eur, count(*) filter(where offers = 1 and sys = '0' and proc in {B.COMPETITIVE}) alone from spend where bnif is not null and sname is not null
                       group by bnif, wnif qualify row_number() over (partition by bnif order by sum(money) desc nulls last, wnif) <= 8 order by bnif, eur desc nulls last, wnif""", "bnif")
    people = {r["bnif"]: r["n"] for r in o.rows("select bnif, count(*) n from spend where bnif is not null and regexp_matches(wnif, '^[0-9XYZKLM][0-9]{7}[A-Z]$') group by 1")}
    top_b = grouped("""select wnif, coalesce(bnif, '') bnif, any_value(coalesce(bname, buyer)) bname, count(*) n, sum(money) eur from (select s.*, t.buyer from spend s join tenders t using (entry_id)) where sname is not null
                       group by wnif, coalesce(bnif, ''), case when bnif is null then buyer end qualify row_number() over (partition by wnif order by sum(money) desc nulls last, coalesce(bnif, ''), any_value(buyer)) <= 10 order by wnif, eur desc nulls last, bnif, bname""", "wnif")
    cols = "left(title, 180) t, money e, offers o, proc p, awarded d, link l"
    firm = f"case when sname is null and regexp_matches(upper(winner), '{FIRM}') then winner end"
    big_b = grouped(f"select bnif, case when sname is not null then wnif end w, {firm} wn, n_winners nw, {cols} from spend where bnif is not null and money > 0 qualify row_number() over (partition by bnif order by money desc, link, result_n) <= 8 order by bnif, money desc, link, result_n", "bnif")
    big_s = grouped(f"select wnif, bnif b, bname bn, {cols} from spend where sname is not null and money > 0 qualify row_number() over (partition by wnif order by money desc, link, result_n) <= 8 order by wnif, money desc, link, result_n", "wnif")
    minor_s = grouped("""select bnif, wnif, count(*) n, sum(amt) eur, count(*) filter(where near) near from mn where bnif is not null and sname is not null and y between 2023 and 2026 and amt <= lim
                         group by bnif, wnif qualify row_number() over (partition by bnif order by sum(amt) desc, wnif) <= 6 order by bnif, eur desc, wnif""", "bnif")
    sector_s = grouped("select wnif, left(cpv, 2) div, count(*) n, sum(money) eur from spend where sname is not null group by wnif, left(cpv, 2) qualify row_number() over (partition by wnif order by count(*) desc, left(cpv, 2)) <= 4 order by wnif, n desc, div", "wnif")
    pair_b, pair_s = defaultdict(list), defaultdict(list)
    for p in pairs:
        pair_b[p["bnif"]].append(p)
        pair_s[p["wnif"]].append(p)
    over_b, over_s = defaultdict(list), defaultdict(list)
    for x in over:
        if x["sobre_estimado"] > 0:
            over_b[x["bnif"]].append(x)
            if x["wnif"]:
                over_s[x["wnif"]].append(x)

    def pair(p, who):
        other = {"w": p["wnif"]} if who == "b" else {"b": p["bnif"]}
        return {**other, "y": p["ejercicio"], "g": p["tipo"], "n": p["al_limite"], "e": r2(p["importe_al_limite"], 0), "lim": p["limite"]}

    def run(x, who):
        other = {"w": x["wnif"], "wn": x["empresa"]} if who == "b" else {"b": x["bnif"]}
        return {**other, "t": x["titulo"][:160], "aw": r2(x["importe"], 0), "est": r2(x["valor_estimado"], 0), "fin": r2(x["final"], 0), "l": x["enlace"], "d": x["adjudicado"]}

    # A page needs something to say: enough awards or minor contracts. The biggest first, up to the static-file budget.
    def weight(b):
        return b["lots"] + b["minors"] / 25 + (b["eur"] or 0) / 2e6 + 3 * len(pair_b.get(b["nif"], ()))
    chosen_b = choose((b for b in buyers if b["lots"] >= 25 or b["minors"] >= 150), "nif", weight, BUYER_PAGES, B.addresses("organismo"))
    # What it won with others, published with its tax id, counts to have a page, never in its figures.
    chosen_s = choose((s for s in suppliers if s["lots"] + s["shared_n"] >= 10 or (s["eur"] or 0) + s["shared_eur"] >= 5e6 or len(pair_s.get(s["wnif"], ())) >= 2), "wnif",
                      lambda s: s["lots"] + s["shared_n"] + ((s["eur"] or 0) + s["shared_eur"]) / 4e5 + s["minors"] / 25 + 3 * len(pair_s.get(s["wnif"], ())), SUPPLIER_PAGES, B.addresses("empresa"))
    in_b, in_s = {b["nif"] for b in chosen_b}, {s["wnif"] for s in chosen_s}

    pages_b = []
    for b in chosen_b:
        k = b["nif"]
        pages_b.append({**{c: b[c] for c in ("nif", "name", "body", "level", "region", "province", "ine", "slug")},
                        **{c: r2(b[c], 1) for c in ("lots", "eur", "direct_n", "direct_eur", "winners", "single_base", "single_n", "minors", "minors_eur", "near_base", "near_n", "pairs_base", "late_base", "direct_base")}, "direct_exp": r2(b["direct_exp"], 2),
                        "single_exp": r2(b["single_exp"], 2), "near_exp": r2(b["near_exp"], 2), "discount": r2(b["discount"], 4), "late_share": r2(b["late_share"], 4), "people": people.get(k, 0),
                        "years": [[r["y"], r["n"], r2(r["eur"], 0)] for r in by_year_b.get(k, [])],
                        "top": [[r["wnif"], r["n"], r2(r["eur"], 0), r["alone"]] for r in top_s.get(k, [])],
                        "big": [{**r, "wn": company(r["wn"])[:90] if r["wn"] else None, "e": r2(r["e"], 0), "d": str(r["d"])} for r in big_b.get(k, [])],
                        "minor_top": [[r["wnif"], r["n"], r2(r["eur"], 0), r["near"]] for r in minor_s.get(k, [])],
                        "pairs": [pair(p, "b") for p in pair_b.get(k, [])[:10]], "pairs_n": len(pair_b.get(k, [])), "over": [run(x, "b") for x in over_b.get(k, [])[:6]], "over_n": len(over_b.get(k, []))})
    pages_s = []
    for s in chosen_s:
        k = s["wnif"]
        pages_s.append({"nif": k, "name": s["name"], "slug": s["slug"], **{c: r2(s[c], 1) for c in ("lots", "eur", "buyers", "direct_n", "direct_eur", "single_base", "single_n", "minors", "minors_eur", "near_n", "minor_buyers", "shared_n", "shared_eur")},
                        "single_exp": r2(s["single_exp"], 2), "years": [[r["y"], r["n"], r2(r["eur"], 0)] for r in by_year_s.get(k, [])],
                        "top": [[r["bnif"] or None, bname.get(r["bnif"], (B.tidy(r["bname"] or ""),))[0], r["n"], r2(r["eur"], 0)] for r in top_b.get(k, [])],
                        "big": [{**r, "bn": None if r["b"] else B.tidy(r["bn"] or ""), "e": r2(r["e"], 0), "d": str(r["d"])} for r in big_s.get(k, [])],
                        "sectors": [[r["div"], r["n"]] for r in sector_s.get(k, [])],
                        "pairs": [pair(p, "s") for p in pair_s.get(k, [])[:10]], "pairs_n": len(pair_s.get(k, [])), "over": [run(x, "s") for x in over_s.get(k, [])[:6]], "over_n": len(over_s.get(k, []))})
    # Names used on the pages: every supplier or buyer mentioned, with its page if it has one.
    used_s = {t[0] for b in pages_b for t in b["top"] + b["minor_top"]} | {r["w"] for b in pages_b for r in b["big"] + b["pairs"] + b["over"] if r.get("w")} | {p["wnif"] for p in pairs} | in_s | more_s | {x["wnif"] for x in over if x["wnif"]}
    used_b = {t[0] for s in pages_s for t in s["top"] if t[0]} | {r["b"] for s in pages_s for r in s["big"] + s["pairs"] + s["over"] if r.get("b")} | {p["bnif"] for p in pairs} | in_b | more_b | {x["bnif"] for x in over}
    names = {"s": {k: [sname[k], sslug[k][1] if k in in_s else None] for k in sorted(used_s) if k in sname}, "b": {k: [bname[k][0], bname[k][1] if k in in_b else None] for k in sorted(used_b) if k in bname}}
    o.json("nombres.json", names)
    return pages_b, pages_s


def towns(o: Out) -> dict[str, dict]:
    """Contract block of each town hall page, keyed by INE code. Only the town hall itself, not its companies or boards."""
    rows = o.rows("select nif, ine, slug from buyers where town")
    return {r["ine"]: r["nif"] for r in rows}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=B.DB)
    a = ap.parse_args()
    con = duckdb.connect(str(a.db))
    views(con)
    o = Out(con)
    nat = national(o)
    pairs, days, every = repeated(o), same_day(o), overruns(o)
    over = [x for x in every if not x["tecleo"]]
    buyers, suppliers = buyer_table(o), supplier_table(o)
    nat["pairs"] = {"n": len(pairs), "base": sum(b["pairs_base"] for b in buyers), "contracts": sum(p["al_limite"] for p in pairs), "eur": sum(p["importe_al_limite"] for p in pairs), "buyers": len({p["bnif"] for p in pairs}), "companies": len({p["wnif"] for p in pairs}),
                    "years": {y: [sum(p["ejercicio"] == y for p in pairs), sum(p["al_limite"] for p in pairs if p["ejercicio"] == y)] for y in range(2018, 2027)}}
    nat["days"] = {"n": len(days), "contracts": sum(p["contratos"] for p in days), "eur": sum(p["importe"] for p in days)}
    up = [x for x in over if x["sobre_estimado"] > 0]
    works = [x for x in over if x["tipo"] == "obras"]
    nat["over"] = {"checked": len(over), "above": len(up), "eur": sum(x["sobre_estimado"] for x in up), "works": len(works), "works_20": sum((x["sube_pct"] or 0) > 0.2 for x in works), "typos": len(every) - len(over), **{"rises": rises(over)},
                   "works_med": sorted(x["final"] / x["importe"] - 1 for x in works)[len(works) // 2] if works else None, "works_eur": sum(x["final"] - x["importe"] for x in works), "works_base": sum(x["importe"] for x in works)}
    direct, nat["direct_sector"] = direct_awards(o)
    nat["party"] = by_party(o)
    pages_b, pages_s = details(o, buyers, suppliers, pairs, over, {d["bnif"] for d in direct[:120]}, {d["wnif"] for d in direct[:120] if d["wnif"]})
    print(f"contracts_publish: new addresses: {register('organismo', pages_b)} bodies, {register('empresa', pages_s)} companies")
    nat["counts"] = {"buyers": len(buyers), "suppliers": len(suppliers), "buyer_pages": len(pages_b), "supplier_pages": len(pages_s)}
    o.json("nacional.json", nat)
    o.json("organismos.json", pages_b)
    o.json("empresas.json", pages_s)
    slim = lambda rows, keep, n: [{k: (str(v) if k == "fecha" else v) for k, v in r.items() if k in keep} | {"detalle": r["detalle"][:n]} for r in rows]
    o.json("repetidos.json", slim(pairs[:150], {"bnif", "organo", "wnif", "ejercicio", "tipo", "limite", "contratos", "al_limite", "importe_al_limite", "fechas"}, 6))
    o.json("mismo-dia.json", slim(days[:80], {"bnif", "organo", "wnif", "fecha", "tipo", "limite", "contratos", "al_limite", "importe"}, 6))
    o.json("sobrecostes.json", up[:150])
    o.json("sin-publicidad.json", direct[:120])
    twn, byn = towns(o), {b["nif"]: b for b in buyers}
    page = {b["nif"] for b in pages_b}
    pn = defaultdict(int)
    for p in pairs:
        pn[p["bnif"]] += 1
    o.json("ayuntamientos.json", {ine: [b["lots"], r2(b["eur"], 0), b["single_base"], b["single_n"], b["minors"], r2(b["minors_eur"], 0), b["near_base"], b["near_n"], pn[nif], b["slug"] if nif in page else None]
                                  for ine, nif in sorted(twn.items()) if (b := byn.get(nif)) and (b["lots"] or b["minors"])})

    o.csv("organismos.csv", [{"nif": real(b["nif"]), "organismo": b["name"], "administracion": b["level"], "comunidad": b["region"], "municipio_ine": b["ine"], "adjudicaciones": b["lots"], "importe_eur": b["eur"], "empresas_distintas": b["winners"],
                              "lotes_con_concurrencia_posible": b["single_base"], "lotes_un_solo_licitador": b["single_n"], "un_solo_licitador_esperados": b["single_exp"], "rebaja_mediana": b["discount"], "negociado_sin_publicidad": b["direct_n"],
                              "negociado_sin_publicidad_esperados": b["direct_exp"], "negociado_sin_publicidad_eur": b["direct_eur"], "contratos_menores": b["minors"], "contratos_menores_eur": b["minors_eur"], "menores_desde_5000_eur": b["near_base"], "menores_al_limite": b["near_n"], "menores_al_limite_esperados": b["near_exp"],
                              "menores_publicados_tarde": b["late_share"]} for b in sorted(buyers, key=lambda b: (-(b["lots"] + b["minors"]), b["nif"])) if b["lots"] >= 5 or b["minors"] >= 20])
    o.csv("empresas.csv", [{"nif": s["wnif"], "empresa": s["name"], "adjudicaciones": s["lots"], "importe_eur": s["eur"], "organismos": s["buyers"], "lotes_con_concurrencia_posible": s["single_base"], "lotes_un_solo_licitador": s["single_n"],
                            "un_solo_licitador_esperados": s["single_exp"], "negociado_sin_publicidad": s["direct_n"], "negociado_sin_publicidad_eur": s["direct_eur"], "contratos_menores": s["minors"], "contratos_menores_eur": s["minors_eur"],
                            "menores_al_limite": s["near_n"], "adjudicaciones_en_ute": s["shared_n"], "importe_ute_eur": s["shared_eur"]} for s in sorted(suppliers, key=lambda s: (-round(s["eur"] + s["minors_eur"], 2), s["wnif"])) if s["lots"] >= 2 or s["minors"] >= 5])
    o.csv("menores-repetidos.csv", open_rows(pairs, "bnif organismo organo wnif empresa ejercicio tipo limite contratos al_limite importe importe_al_limite fechas"))
    o.csv("menores-mismo-dia.csv", [{**r, "enlace": p["detalle"][0]["l"]} for r, p in zip(open_rows(days, "bnif organismo organo wnif empresa fecha tipo limite contratos al_limite importe"), days)])
    o.csv("sobrecostes.csv", open_rows([x | {"titulo": cut(x["titulo"], 120)} for x in over], "bnif organismo nivel titulo tipo empresa wnif adjudicado ofertas importe valor_estimado final cambios sube_pct sobre_estimado enlace"))
    o.csv("sin-publicidad.csv", open_rows(direct, "bnif organismo nivel titulo wnif empresa importe fecha cpv enlace"))
    o.csv("importes-menores.csv", [{"tipo": k.split("_")[0], "periodo": {"antes": "hasta el 8 de marzo de 2018", "despues": "desde el 9 de marzo de 2018"}[k.split("_")[1]], "hasta_eur": b, "contratos": n} for k, v in nat["pile"].items() for b, n in v])
    o.csv("competencia-por-sector.csv", [{"cpv": r["div"], "sector": r["name"], "lotes": r["n"], "un_solo_licitador": r["share"], "importe_eur": r["eur"]} for r in nat["single_sector"]])


if __name__ == "__main__":
    main()
