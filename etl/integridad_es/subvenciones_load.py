#!/usr/bin/env python3
"""Loads the raw files of the grants section into one DuckDB file (etl/data/derived/integridad/subvenciones.duckdb).

    .venv-integridad/bin/python etl/integridad_es/subvenciones_load.py

Tables
  g      one row per grant: year, day granted, day registered, tax id, kind of beneficiary, money, call, level and body
  c      calls whose form is known: number, form, budget, why it was looked up
  who    one row per tax id: the most used spelling of its name and its kind
  big    beneficiary, year, EUR: what the database itself publishes as "large beneficiaries" (100,000 EUR a year or more)
  f      every grant since 2022 of the organisations with a page of their own
No name of a private person enters: a grant whose beneficiary has no tax id of an organisation keeps neither name nor id.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import pyarrow as pa

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from etl.integridad_es import subvenciones_fetch as F  # noqa: E402

DB = ROOT / "etl/data/derived/integridad/subvenciones.duckdb"
ORG = re.compile(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]")
# Kinds of beneficiary, from the first letter of the tax id and the State inventory of public bodies
KINDS = {
    "locales": "Ayuntamientos y otras entidades locales",
    "administraciones": "Otras administraciones, universidades y organismos públicos",
    "publicas": "Empresas, fundaciones y consorcios del sector público",
    "empresas": "Empresas privadas",
    "sociedad": "Asociaciones, fundaciones y otras entidades sin ánimo de lucro",
    "otras": "Comunidades de propietarios, de bienes y otras",
    "extranjeras": "Entidades extranjeras e internacionales",
}
FORMS = {"Concurrencia competitiva - canónica": "comparada", "Concesión directa - canónica": "abierta", "Concesión directa - instrumental": "directa"}
RENEWABLES = "919691"            # yearly payment to renewable plants set by law: registered as aid, unlike any other grant


def kind(nif: str, public: set[str]) -> str:
    if not ORG.fullmatch(nif) or (nif[0] in "AB" and nif[8].isalpha()):          # a company's id ends in a digit: 'A3213214D' is UNRWA
        return "extranjeras"
    k = nif[0]
    if k == "P":
        return "locales"
    if k in "QS":
        return "administraciones"
    if nif in public:
        return "publicas"
    if k in "ABCDFUW":
        return "empresas"
    if k in "GR":
        return "sociedad"
    return "extranjeras" if k == "N" else "otras"


def split(beneficiary: str) -> tuple[str, str]:
    """'P2807900B AYUNTAMIENTO DE MADRID' -> its id and its name; anything without the tax id of an organisation -> '', ''."""
    nif, _, name = beneficiary.partition(" ")
    nif = nif.strip().upper()
    if ORG.fullmatch(nif):
        return nif, re.sub(r"\s+", " ", name).strip()
    # foreign bodies come as 'NO SE DISPONE_3 ESO-...' or dots: the name says what they are; a person never comes this way
    return ("*", re.sub(r"\s+", " ", re.sub(r"^(SE DISPONE\S*|\.+)", "", name)).strip()) if nif in ("NO", ".......") else ("", "")


LEGAL = re.compile(r"\bS\.? ?[AL]\.?( ?U\.?)?$|\bS\.?[AL]\.?U?\.?\b|\b(SOCIEDAD|SDAD|COOP|SCCL|SAT|SAL|SLL|SLP|UTE|AIE|SOCIETAT)\b|SUCURSAL", re.I)
CUT = re.compile(r"\b(DE|DEL|LA|LAS|LOS|EL|Y|E|I|CON|PARA|POR|EN|A|AL|PER|DELS|LES|[B-DF-HJ-NP-X])$")       # a name that ends like this was cut
SHORT = set("YEAIOLSD")


def plain(s: str) -> str:
    return re.sub(r"[^A-Z0-9Ñ]", "", unicodedata.normalize("NFD", s.upper().replace("Ñ", "\0")).replace("\0", "Ñ"))


def words(s: str) -> list[str]:
    return re.findall(r"[A-ZÑ]+", re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", s.upper().replace("Ñ", "\0"))).replace("\0", "Ñ"))


def best_name(c: Counter, firm: bool, seen: Counter) -> str:
    """One name out of all the spellings of an organisation: the most used (for a firm, the most used that carries its legal
    form); if it came cut ('...PARA LA FORMACION Y EL'), the most used one that completes it; and among those that only differ
    in spaces ('DESARROLLO R URAL'), the one made of known words."""
    order = sorted(c, key=lambda s: (-c[s], -len(s), s))
    pick = next((s for s in order if LEGAL.search(s)), order[0]) if firm else order[0]
    keys = {s: plain(s) for s in order} if len(order) > 1 else {}
    for _ in range(4 if keys else 0):
        k = keys[pick]
        longer = [s for s in order if len(keys[s]) > len(k) + 1 and keys[s].startswith(k) and (CUT.search(pick) or re.match(r"[A-ZÁÉÍÓÚÑ]", s[len(pick):len(pick) + 1]))] if len(k) >= 20 else []
        if not longer:
            break
        pick = longer[0]
    same = [s for s in order if keys and keys[s] == keys[pick]]
    odd = lambda s: sum(1 for w in words(s) if (seen[w] < 25 if len(w) > 1 else w not in SHORT))  # noqa: E731
    return min(same, key=lambda s: (odd(s), -c[s], s)) if len(same) > 1 else pick


def table(rows: list[dict], public: set[str], names: dict[str, Counter]) -> pa.Table:
    out = defaultdict(list)
    for r in rows:
        nif, name = split(r["beneficiario"])
        if nif and name:
            names[nif if nif != "*" else "* " + name][name] += 1
        out["id"].append(r["id"])
        out["d"].append(r["fechaConcesion"])
        out["alta"].append(r["fechaAlta"])
        out["nif"].append(nif if nif != "*" else "* " + name)
        out["kind"].append(kind(nif, public))
        out["tool"].append((r["instrumento"] or "").strip())
        out["eur"].append(float(r["importe"] or 0))
        out["aid"].append(float(r["ayudaEquivalente"] or 0))
        out["call"].append(r["numeroConvocatoria"])
        out["title"].append(re.sub(r"\s+", " ", r["convocatoria"] or "").strip())
        out["l1"].append(r["nivel1"])
        out["l2"].append(r["nivel2"])
        out["l3"].append(r["nivel3"])
    return pa.table({k: pa.array(v, pa.float64()) if k in ("eur", "aid") else v for k, v in out.items()})


def main() -> int:
    DB.parent.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = duckdb.connect(str(DB))
    public, names = F.public_ids(), defaultdict(Counter)
    full = [y for y in F.YEARS if (F.RAW / f"concesiones/{y}-12-00.json.gz").is_file()]          # a year half downloaded does not count
    for t, files in (("g0", [f for y in full for f in sorted((F.RAW / "concesiones").glob(f"{y}-*.json.gz"))]), ("f0", sorted((F.RAW / "fichas").glob("*.json.gz")))):
        made, batch = False, []
        for i, f in enumerate(files):
            batch += F.read(f"{f.parent.name}/{f.name}")["content"]
            if len(batch) >= 100_000 or i == len(files) - 1:
                con.register("b", table(batch, public, names))
                con.execute(f"insert into {t} select * from b" if made else f"create table {t} as select * from b")
                made, batch = True, []
    con.execute("create table title as select call, any_value(title order by title) title from (select call, title from g0 union all select call, title from f0) group by call")
    for t in ("g", "f"):
        con.execute(f"""create table {t} as select id, year(d::date)::int y, d::date d, alta::date alta, nif, kind, tool, eur, aid, call, l1, l2, l3,
            alta::date > last_day((d::date + interval 1 month)::date) as late, datediff('day', d::date, alta::date) as wait from {t}0""")
        con.execute(f"drop table {t}0")
    rows = {**F.lines("convocatorias-fichas.jsonl.gz"), **F.lines(f"convocatorias-{F.YEAR}.jsonl.gz")}
    con.register("b", pa.table({"call": list(rows), "form": [FORMS.get(r["tipoConvocatoria"]) for r in rows.values()], "why": [r["por"] for r in rows.values()],
                                "budget": pa.array([float(r["presupuestoTotal"] or 0) for r in rows.values()], pa.float64()), "aim": [r["descripcionFinalidad"] for r in rows.values()],
                                "eu": [bool(r["mrr"]) for r in rows.values()], "received": [r["fechaRecepcion"] for r in rows.values()]}))
    con.execute("create table c as select * from b")
    big = defaultdict(float)
    for f in sorted((F.RAW / "grandes").glob("20*.json.gz")):
        for r in F.read(f"grandes/{f.name}")["content"]:
            nif, name = split(r["beneficiario"])
            if nif:
                key = nif if nif != "*" else "* " + name
                big[(key, r["ejercicio"])] += r["ayudaETotal"] or 0
                names[key][name] += 1
    con.register("b", pa.table({"nif": [k[0] for k in big], "y": [k[1] for k in big], "aid": pa.array(list(big.values()), pa.float64())}))
    con.execute("create table big as select * from b")
    seen = Counter(w for c in names.values() for s in c for w in set(words(s)))
    best = {n: best_name(c, kind(n, public) == "empresas", seen) for n, c in names.items()}
    con.register("b", pa.table({"nif": list(best), "name": list(best.values()), "kind": [kind(n, public) for n in best]}))
    con.execute("create table who as select * from b")
    con.execute("checkpoint")
    print(con.execute("select y, count(*), count(distinct id), sum(eur)/1e6, sum(aid)/1e6, count(*) filter (nif='') from g group by y order by y").fetchall())
    print(con.execute("select count(*) from f").fetchone(), con.execute("select count(*) from big").fetchone(), con.execute("select count(*) from who").fetchone(), con.execute("select form, count(*) from c group by 1").fetchall())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
