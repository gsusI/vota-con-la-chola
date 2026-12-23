#!/usr/bin/env python3
"""Builds the data of /financiacion-partidos/ from the official files that partidos_fetch.py downloads.

    .venv-integridad/bin/python etl/integridad_es/partidos_build.py

Writes ui/site/radar/data/partidos.json, ui/site/radar/data/partidos-catalogo.json and the tables of
ui/site/public/datos/partidos/. It stops if a table of the Court does not add up, if a quote is not literal in its PDF, if the
opinions read do not match the counts the Court prints, if a beneficiary is a natural person, or if a file is too big.

What each figure is:
    estado      what the BOE says the Ministry of the Interior paid each quarter (not the grants of the subsidies database:
                that one keeps the two splits of 2023 in full, the old and the new, and adds up more than was paid)
    registro    the national subsidies database, category «partidos políticos»: regions and councils, always a minimum
    tribunal    the audited accounts: income by source, debt and opinion, 2014 to 2022
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import partidos_catalogo as C
import partidos_hallazgos as H
import partidos_lectura as L
from partidos_fetch import LAWS, NOTICES, OBS_YEARS, ORDERS, RAW, REPORTS, RESULTS, ROOT, SANCTIONS, TCU, grants, status
from partidos_mapa import NIF, PARTIES, classify, person, plain

TXT = ROOT / "etl/data/derived/integridad/partidos/txt"
SITE, PUBLIC = ROOT / "ui/site/radar/data", ROOT / "ui/site/public/datos/partidos"
YEARS, AUDITED = range(2022, 2027), range(2014, 2023)
NAME = {k: v[1] for k, v in PARTIES.items()} | L.COURT_LABEL | {"sumar": "Movimiento Sumar", "maspais": "Más País", "bcomu": "Barcelona en Comú", "sobiranistes": "Sobiranistes"}
FULL = {k: v[0] for k, v in PARTIES.items()}


def r2(x: float) -> float:
    return round(x + 0.0, 2)


def add(d: dict, key, x: float) -> None:
    d[key] = r2(d.get(key, 0) + x)


# ── State ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def state() -> tuple[dict, list[dict]]:
    quarters, rows, year = [], [], defaultdict(dict)
    for period, *ids in NOTICES:
        rec = {"periodo": period, "boe": ids, "publicado": []}
        for concept, bid in zip(("ordinaria", "seguridad"), ids):
            xml = (RAW / f"boe/{bid}.xml").read_text(encoding="utf-8")
            pairs, printed = L.notice(xml)
            rec[concept] = r2(sum(v for _, v in pairs))
            if printed is not None and abs(printed - rec[concept]) > 0.015:
                raise SystemExit(f"{bid}: rows {rec[concept]} and printed total {printed}")
            d = re.search(r"<fecha_publicacion>(\d{4})(\d\d)(\d\d)<", xml)
            rec["publicado"].append("-".join(d.groups()))
            for pid, euros in pairs:
                rows.append({"periodo": period, "ejercicio": int(period[:4]), "partido_id": pid, "partido": NAME[pid], "concepto": concept, "importe": euros, "boe": bid,
                             "enlace": f"https://www.boe.es/diario_boe/txt.php?id={bid}"})
                add(year[pid], f"{period[:4]}{concept[0]}", euros)
        quarters.append(rec)
    return {"trimestres": quarters, "ano": {p: dict(v) for p, v in year.items()}}, rows


def without_seat() -> dict:
    """Votes of July 2023 to lists that won no seat: they give no right to the yearly grant."""
    lost = L.no_seats(RAW / f"boe/{RESULTS['2023']}.xml")
    first = max(lost, key=lambda x: x[1])
    return {"listas": len(lost), "votos": sum(v for _, v in lost), "primera": [re.search(r"\(([^()]+)\)$", first[0])[1], first[1]]}


def elections() -> dict:
    out = {}
    for y, bid in RESULTS.items():
        lists = L.seats(RAW / f"boe/{bid}.xml")
        if sum(x[3] for x in lists) != 350:
            raise SystemExit(f"{bid}: seats do not add up to 350")
        out[y] = {"boe": bid, "listas": [{"id": a, "lista": b, "votos": c, "escanos": d} for a, b, c, d in lists]}
    return out


# Parties that share the State money of each list of July 2023, by their own agreement.
MEMBERS = {"sumar": ("sumar", "iu", "podemos", "comuns", "masmadrid", "compromis", "equo", "alianzaverde", "drago", "mesmallorca")}


def formula(est: dict, votes: dict) -> dict:
    """Article 3.2 of the law applied to the result of July 2023: a third by seats, two thirds by votes. It has to give what the BOE paid in 2025, list by list."""
    lists = votes["2023"]["listas"]
    grant = r2(sum(v.get("2025o", 0) for v in est["ano"].values()))
    seat, vote = grant / 3 / 350, grant * 2 / 3 / sum(x["votos"] for x in lists)
    out = []
    for x in lists:
        paid = r2(sum(est["ano"].get(p, {}).get("2025o", 0) for p in MEMBERS.get(x["id"], (x["id"],))))
        mine = x["escanos"] * seat + x["votos"] * vote
        if abs(paid - mine) > 1:
            raise SystemExit(f"{x['lista']}: {paid} paid and {mine:.2f} by the formula")
        out.append({**x, "por_escanos": r2(x["escanos"] * seat), "por_votos": r2(x["votos"] * vote), "total": paid, "por_voto": round(paid / x["votos"], 2)})
    return {"dotacion": grant, "escano": r2(seat), "voto": round(vote, 4), "listas": out}


def law_text(path: Path) -> str:
    """Plain text; of a consolidated law, only the last version of each article."""
    from lxml import etree
    root = etree.fromstring(path.read_bytes())
    blocks = [v[-1] for v in (b.findall("version") for b in root.iter("bloque")) if v] or [root]
    return re.sub(r"\s+", " ", " ".join(" ".join(x.itertext()) for x in blocks)).strip()


def rules() -> dict:
    """The sentences of the laws still have to be in force, and the amounts of the 2026 order are read from the BOE."""
    text = {i: law_text(RAW / f"leyes/{i}.xml") for i in LAWS}
    bad = H.check_law(text)
    if bad:
        raise SystemExit("law quotes that changed:\n" + "\n".join(bad))
    order = law_text(RAW / f"boe/{ORDERS['2026-subvencion-electoral']}.xml")
    pick = {"escano": r"([\d.]+,\d\d) euros por cada escaño", "voto_congreso": r"(\d,\d\d) euros por cada uno de los votos (?:conseguidos|obtenidos) por cada candidatura al Congreso", "voto_senado": r"(\d,\d\d) euros por cada uno de los votos (?:conseguidos|obtenidos) por cada candidat"}
    got = {}
    for k, rx in pick.items():
        m = [L.number(x) for x in re.findall(rx, order)]
        if not m:
            raise SystemExit(f"order of 2026: {k} not found")
        got[k] = m[-1]
    return {"citas": {k: {"norma": i, "donde": w, "cita": q, "enlace": f"https://www.boe.es/buscar/act.php?id={i}"} for k, (i, w, q) in H.LAW.items()}, "orden2026": {**got, "boe": ORDERS["2026-subvencion-electoral"]}}


# ── National subsidies database ───────────────────────────────────────────────────────────────────────────────────────────
def purpose(row: dict) -> str:
    """What the money is for, by the text of the call. Order matters: the electoral grants of a region also mention its parliament."""
    t = plain(row["convocatoria"])
    if row["nivel1"] == "ESTADO":
        return "funcionamiento" if "FINANCIACION ORDINAR" in t else "seguridad" if "SEGURIDAD" in t else "otros"
    if re.search(r"ELECTORAL|ELECCION|ELECIONES|VOTOS|MAILING|ENVIOS", t):
        return "elecciones"
    if row["nivel1"] == "LOCAL":
        return "grupos"
    if re.search(r"GRUPOS PARLAMENTARIOS|GRUPOS PARLM", t):
        return "grupos"
    if "ASOCIACIONES JUVENILES" not in t and re.search(r"FUNCIONAM|CONDICIONADAS|FINANCIACION DE LAS FORMACIONES POLITICAS", t):    # one call has «funcionameniento»
        return "funcionamiento"
    return "otros"


def register() -> tuple[dict, list[dict], list[dict]]:
    filed = json.loads((RAW / "observatorio/por-nif.json").read_text(encoding="utf-8"))
    raw = grants()
    kinds, seen, rows = {}, {}, []
    for g in raw:
        nif, _, name = g["beneficiario"].partition(" ")
        if person(nif):
            raise SystemExit("a beneficiary has the tax number of a natural person: decide before publishing")
        if nif not in kinds:
            kinds[nif] = classify(nif, name, bool(filed.get(nif)))
        kind, pid, rule = kinds[nif]
        s = seen.setdefault(nif, {"nif": nif, "beneficiario": name.strip(), "clase": kind, "partido_id": pid, "partido": NAME.get(pid, ""), "regla": rule, "concesiones": 0, "importe": 0.0})
        s["concesiones"] += 1
        s["importe"] = r2(s["importe"] + g["importe"])
        rows.append({"fecha": g["fechaConcesion"][:10], "nivel": {"ESTADO": "estatal", "AUTONOMICA": "autonómico", "LOCAL": "local", "OTROS": "otros"}[g["nivel1"]], "administracion": g["nivel2"] or "",
                     "organo": g["nivel3"] or "", "beneficiario": name.strip(), "nif": nif, "clase": kind, "partido_id": pid, "partido": NAME.get(pid, ""), "finalidad": purpose(g), "importe": g["importe"],
                     "convocatoria": re.sub(r"file:/\S+", "(el registro publica una ruta interna en lugar del título)", re.sub(r"\s+", " ", g["convocatoria"] or "").strip()), "numero_convocatoria": g["numeroConvocatoria"],
                     "enlace": f"https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/{g['numeroConvocatoria']}"})
    classes = [{"clase": k, "nif": sum(s["clase"] == k for s in seen.values()), "concesiones": sum(s["concesiones"] for s in seen.values() if s["clase"] == k),
                "importe": r2(sum(s["importe"] for s in seen.values() if s["clase"] == k))} for k in ("partido", "coalicion", "otro", "no_partido", "sin_identificar")]
    by, region, councils, level, natl = defaultdict(dict), defaultdict(dict), defaultdict(set), defaultdict(dict), {}
    for r in rows:
        y = r["fecha"][:4]
        add(level[y], r["nivel"], r["importe"])
        if r["nivel"] == "estatal":
            add(natl, f"{y}:{r['finalidad']}", r["importe"])
        if r["clase"] == "no_partido":
            continue
        if r["nivel"] == "autonómico":
            add(region[r["administracion"]], f"{y}:{r['finalidad']}", r["importe"])
        if r["nivel"] == "local":
            councils[y].add((r["administracion"], r["organo"]))
        if r["partido_id"] and r["nivel"] != "estatal":
            add(by[r["partido_id"]], f"{y}:{r['nivel'][:3]}:{r['finalidad']}", r["importe"])
    out = {"concesiones": len(rows), "importe": r2(sum(r["importe"] for r in rows)), "nif": len(seen), "desde": min(r["fecha"] for r in rows), "hasta": max(r["fecha"] for r in rows), "clases": classes,
           "ano_nivel": {k: dict(v) for k, v in sorted(level.items())}, "estatal": natl, "regiones": {k: dict(v) for k, v in sorted(region.items())}, "locales_que_registran": {k: len(v) for k, v in sorted(councils.items())},
           "partido": {k: dict(v) for k, v in by.items()}, "sedes": sum(1 for s in seen.values() if s["nif"] in NIF)}
    return out, rows, sorted(seen.values(), key=lambda s: -s["importe"])


# ── Court of Auditors ─────────────────────────────────────────────────────────────────────────────────────────────────────
def pdf(rep: int) -> Path:
    return RAW / f"tcu/I{rep}.pdf"


def link(rep: int, page: int | None = None) -> str:
    return TCU.format(REPORTS[rep], rep) + (f"#page={page}" if page else "")


# The two sums that do not match the printed total, both of them misprints of the Court's annexes (see the method note).
KNOWN = {(1378, "deuda"): "-500.78 de UPyD no restados", (1573, "publica"): "total impreso con un decimal menos"}


def one_table(job: tuple) -> tuple:
    rep, page, kind, year = job
    rows, total = L.court_table(pdf(rep), rep, page, kind, year)
    return job, rows, total, L.table_faults(rows, total)


def court() -> tuple[dict, dict, list[str]]:
    with ProcessPoolExecutor(4) as ex:
        got = list(ex.map(one_table, L.TABLES))
    acc: dict = defaultdict(lambda: defaultdict(dict))
    debt: dict = defaultdict(dict)
    faults, printed = [], defaultdict(dict)
    for (rep, page, kind, year), rows, total, bad in got:
        for b in bad:
            if (rep, kind) not in KNOWN:
                raise SystemExit(f"I{rep} p. {page}: {b}")
            faults.append(f"I{rep} p. {page}: {b}")
        for pid, cells in rows:
            if kind == "electoral":
                for y, v in cells.items():
                    acc[pid][int(y)]["electoral"] = v
            elif kind == "deuda":
                banks = sum(cells.get(c, 0) for c in ("electoral", "hipotecaria", "no_hipotecaria"))
                debt[pid][year] = {"bancos": r2(banks), "terceros": r2(cells.get("terceros_electoral", 0) + cells.get("terceros_ordinaria", 0)), "pct": cells.get("pct"), "fuente": "anexo", "informe": rep, "pagina": page}
            else:
                acc[pid][year][kind] = {c: v for c, v in cells.items() if c != "total"}
                acc[pid][year]["informe"] = rep
        for c, v in total.items():
            if kind == "electoral":
                printed[int(c)]["electoral"] = v
            elif c == "total":
                printed[year][kind] = v
    # The annex of 2016 counts the election subsidies twice over: inside «Subvenciones estatales» and again in their own annex.
    for pid, years in acc.items():
        if 2016 in years and years[2016].get("electoral") and "publica" in years[2016]:
            p = years[2016]["publica"]
            p["estado"] = r2(p.get("estado", 0) - years[2016]["electoral"])
            if p["estado"] < -0.01:
                raise SystemExit(f"2016 {pid}: more election money than State money")
    printed[2016]["publica"] = r2(printed[2016]["publica"] - printed[2016]["electoral"])
    # Two lines of the annexes are all zeros: a party created the year after and one whose accounts were not audited. They are not accounts.
    for v in acc.values():
        for y in [y for y, a in v.items() if not a.get("electoral") and not any(x for k in ("publica", "privada") for x in a.get(k, {}).values())]:
            del v[y]
    years = {}
    for y in AUDITED:
        rows = [(p, v[y]) for p, v in acc.items() if y in v]
        cols: dict = {}
        for _, v in rows:
            for c, x in v.get("publica", {}).items():
                add(cols, c, x)
            for c, x in v.get("privada", {}).items():
                add(cols, "p:" + c, x)
            add(cols, "electoral", v.get("electoral", 0))
        pub, pri = r2(sum(v for c, v in cols.items() if c != "electoral" and not c.startswith("p:"))), r2(sum(v for c, v in cols.items() if c.startswith("p:")))
        for mine, theirs in ((pub, printed[y]["publica"]), (cols["electoral"], printed[y]["electoral"]), (pri, printed[y]["privada"])):
            if abs(mine - theirs) > 0.1:
                raise SystemExit(f"{y}: {mine} read and {theirs} printed")
        years[y] = {"partidos": sum(1 for _, v in rows if "publica" in v or "privada" in v), "ordinaria": pub, "electoral": cols["electoral"], "privada": pri, "columnas": cols}
    return {"anos": years, "partidos": {p: {y: v[y] for y in sorted(v)} for p, v in acc.items() if v}}, debt, faults


def debts(debt: dict, text: dict) -> tuple[dict, list[dict]]:
    """Annex where there is one; the balance sheet of the party in the other years. The balance has only bank debt."""
    annex = {y for v in debt.values() for y in v}
    for rep in H.OFFSET:
        if rep == 1616:
            continue
        for b in L.balances(text[rep]):
            y = b["ejercicio"]
            if y not in annex or (y == 2021):
                debt[b["partido"]].setdefault(y, {"bancos": b["bancos"], "terceros": None, "pct": None, "fuente": "balance", "informe": rep, "pagina": b["pagina"]})
    rows = [{"partido_id": p, "partido": NAME[p], "ejercicio": y, "bancos": d["bancos"], "terceros": d["terceros"], "total": r2(d["bancos"] + (d["terceros"] or 0)), "pct_balance": d["pct"], "fuente": d["fuente"],
             "informe": d["informe"], "pagina_pdf": d["pagina"], "enlace": link(d["informe"], d["pagina"])} for p, v in sorted(debt.items()) for y, d in sorted(v.items())]
    total = {y: r2(sum(r["total"] for r in rows if r["ejercicio"] == y)) for y in sorted(annex)}
    return {"partidos": {p: {y: [d["bancos"], d["terceros"], d["fuente"], d["pct"]] for y, d in sorted(v.items())} for p, v in debt.items()}, "total": total}, rows


# Printed by the Court: accounts with exceptions or worse, unfavourable, and without opinion. The summary of 2020 leaves out Más Madrid, whose section says «no presentan fielmente».
PRINTED_OPINIONS = {2014: (27, 7, 2), 2015: (28, 9, 2), 2016: (28, 10, 0), 2017: (24, 10, 0), 2018: (20, 9, 1), 2019: (23, 9, 2), 2020: (20, 4, 0), 2021: (16, 3, 2), 2022: (16, 3, 2)}


def opinions(text: dict) -> tuple[dict, list[dict]]:
    rows = [r for rep in L.REPORT_YEARS for r in L.opinions(text[rep], rep)]
    for y, want in PRINTED_OPINIONS.items():
        c = Counter(r["opinion"] for r in rows if r["ejercicio"] == y)
        if (c["con salvedades"] + c["desfavorable"], c["desfavorable"], c["sin opinión"]) != want:
            raise SystemExit(f"opinions of {y}: {dict(c)}, the Court prints {want}")
    table: dict = defaultdict(dict)
    for r in rows:
        table[r["partido"]][r["ejercicio"]] = [r["opinion"], r["informe"], r["pagina"]]
    out = [{"partido_id": r["partido"], "partido": NAME[r["partido"]], "ejercicio": r["ejercicio"], "opinion": r["opinion"], "informe": r["informe"], "pagina_pdf": r["pagina"], "enlace": link(r["informe"], r["pagina"])} for r in rows]
    return {p: dict(sorted(v.items())) for p, v in table.items()}, sorted(out, key=lambda r: (r["ejercicio"], r["partido"]))


def findings(text: dict) -> tuple[list, list, list, list[dict]]:
    bad = H.check(text, L.STAMP)
    if bad:
        raise SystemExit("quotes that are not literal:\n" + "\n".join(bad))
    gaps = H.missing(L.reproaches(text[1711]))
    if gaps:
        raise SystemExit("report 1711 says this about a party and it is neither quoted nor set aside:\n" + "\n".join(gaps))
    a = [{"informe": rep, "paginas": list(p), "ejercicios": y, "partidos": list(who), "articulo": art, "cita": q, "enlace": link(rep, p[0] + H.OFFSET[rep])} for rep, p, y, who, art, q in H.INFRINGEMENTS]
    b = [{"partido": who, "pagina": p, "ejercicios": y, "tema": t, "cita": q, "enlace": link(1711, p + H.OFFSET[1711])} for who, p, y, t, q in H.FINDINGS]
    rows = [{"lista": "posibles infracciones de los informes de 2014 a 2022", "partido": "; ".join(NAME[w] for w in r["partidos"]), "ejercicios": r["ejercicios"], "asunto": "artículo " + r["articulo"] + " de la LOFPP", "cita": r["cita"],
             "informe": r["informe"], "pagina_impresa": r["paginas"][0], "enlace": r["enlace"]} for r in a]
    rows += [{"lista": "resultados por partido del informe 1.711 (2021 y 2022)", "partido": NAME[r["partido"]], "ejercicios": r["ejercicios"], "asunto": H.TOPICS[r["tema"]], "cita": r["cita"], "informe": 1711, "pagina_impresa": r["pagina"],
              "enlace": r["enlace"]} for r in b]
    owed = [{"informe": rep, "pagina": p, "partido": who, "ejercicios": y, "cita": q, "enlace": link(rep, p + H.OFFSET[rep])} for rep, p, who, y, q in H.UNPAID]
    rows += [{"lista": "deudas con bancos sin pagar o en duda", "partido": NAME[r["partido"]], "ejercicios": r["ejercicios"], "asunto": "Deuda con bancos", "cita": r["cita"], "informe": r["informe"], "pagina_impresa": r["pagina"], "enlace": r["enlace"]} for r in owed]
    return a, b, owed, rows


def counts(op_rows: list[dict]) -> list[dict]:
    """In how many of the parties audited each year the Court saw each breach. Report 1.532 gives one number for 2018 and 2019 together."""
    seen = defaultdict(set)
    for r in op_rows:
        seen[str(r["ejercicio"])].add(r["partido_id"])
    seen["2018-2019"] = seen["2018"] | seen["2019"]
    return [{"clave": k, "asunto": H.COUNT_LABEL[k], "ejercicio": y, "partidos": n, "revisados": len(seen[y]), "informe": rep, "pagina": p, "cita": q, "enlace": link(rep, p + H.OFFSET[rep])} for k, rep, p, years, q in H.COUNTS for y, n in years.items()]


def sanction_lists() -> dict[str, list[dict]]:
    """The slow reader (ruled PDFs). Its result is kept in the derived folder while neither the lists nor the reader change."""
    files = [RAW / f"tcu/sanciones-{k}.pdf" for k in SANCTIONS]
    key = hashlib.sha256(b"".join(f.read_bytes() for f in (*files, Path(L.__file__)))).hexdigest()
    keep = TXT.parent / "sanciones.json"
    if keep.is_file():
        got = json.loads(keep.read_text(encoding="utf-8"))
        if got["key"] == key:
            return got["lists"]
    with ProcessPoolExecutor(4) as ex:
        lists = dict(zip(SANCTIONS, ex.map(L.sanctions, files)))
    keep.write_text(json.dumps({"key": key, "lists": lists}, ensure_ascii=False), encoding="utf-8")
    return lists


def sanction_rows() -> tuple[dict, list[dict]]:
    names = {"ordinaria": "cuentas anuales", "electoral-2015": "elecciones locales de 2015", "electoral-2019": "elecciones locales de 2019", "electoral-2023": "elecciones locales de 2023"}
    lists = sanction_lists()
    rows, digest = [], {}
    for k, got in lists.items():
        for r in got:
            if person(r["nif"]) and re.match(r"[\dXYZKLM]", r["nif"]):
                raise SystemExit("a sanction list has the tax number of a natural person")
            annulled = bool(re.search(r"(?i)^estimado", r["resolucion"]))
            rows.append({"lista": names[k], "origen": r["origen"], "partido": r["partido"], "nif": r["nif"] if r["nif"] != "NONIF" else "", "fecha": r["fecha"], "infraccion": r["infraccion"], "resultado": r["resultado"],
                         "norma": r["norma"], "importe_impreso": r["importe_impreso"], "recurso": r["recurso"], "resolucion_recurso": r["resolucion"], "anulada": "si" if annulled else "no", "pagina": r["pagina"],
                         "enlace": "https://www.tcu.es/export/sites/portal/.galleries/Documentos-oficiales/Partidos-politicos/Procedimientos-sancionadores-contabilidad-" + k + ".pdf"})
        c = Counter(r["resultado"] for r in got)
        digest[k] = {"expedientes": len(got), "multas": c["multa"], "sin_sancion": c["sin sanción"], "no_iniciados": c["no iniciado"], "anuladas": sum(bool(re.search(r"(?i)^estimado", r["resolucion"])) for r in got)}
    plain_ = [r for r in lists["ordinaria"] if r["resultado"] == "multa"]
    ids = {"PARTIDO ARAGONÉS": "par", "IZQUIERDA UNIDA": "iu", "NUEVA CANARIAS": "nc", "MÉS PER MALLORCA": "mesmallorca", "MÁS PAÍS": "maspais", "VOX": "vox", "CATALUNYA EN COMÚ": "comuns"}
    digest["multas"] = [{"partido": ids.get(r["partido"]) or ("pdecat" if "EUROPEU" in r["partido"] else "pnv"), "cuentas": re.sub(r"\s*-\s*", "-", r["origen"].replace("CONTABILIDAD ANUAL ", "")).lower(), "fecha": r["fecha"],
                         "infraccion": r["infraccion"], "importe": r2(sum(r["importes"])), "recurso": r["recurso"], "resolucion": r["resolucion"], "anulada": bool(re.search(r"(?i)^estimado", r["resolucion"])), "pagina": r["pagina"]} for r in plain_]
    late = [r for r in lists["ordinaria"] if re.match(r"(?i)art[íi]culo 14\. ?seis", r["infraccion"])]
    digest["sin_presentar"] = {"expedientes": len(late), "sin_multa": sum(r["resultado"] != "multa" for r in late), "multados": sorted({r["partido"] for r in late if r["resultado"] == "multa"})}
    digest["importe"] = {"impuesto": r2(sum(m["importe"] for m in digest["multas"])), "anulado": r2(sum(m["importe"] for m in digest["multas"] if m["anulada"]))}
    return digest, rows


# ── Who filed ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
# How the Court's platform names the parties that have a page: some file as a federation or as a coalition, not with their tax number.
FILERS = {"pp": ("partido", "PARTIDO POPULAR"), "psoe": ("partido", "Partido Socialista Obrero Español"), "vox": ("partido", "VOX"), "psc": ("partido", "PARTIT DELS SOCIALISTES DE CATALUNYA"), "erc": ("partido", "ESQUERRA REPUBLICANA DE CATALUNA"),
          "podemos": ("partido", "PODEMOS"), "iu": ("federación", "Izquierda Unida"), "cs": ("partido", "CIUDADANOS PARTIDO DE LA CIUDADANÍA"), "comuns": ("partido", "CATALUNYA EN COMÚ"), "pnv": ("partido", "EUZKO ALDERDI JELTZALEA"),
          "bng": ("partido", "BLOQUE NACIONALISTA GALEGO"), "sumar": ("partido", "MOVIMIENTO SUMAR"), "bildu": ("federación", "EUSKAL HERRIA BILDU"), "junts": ("partido", "JUNTS PER CATALUNYA"), "compromis": ("coalición", "COALICIO COMPROMIS")}


def filed_by(rows: list[dict]) -> dict:
    """{party: {year: status}} of the parties with a page. One name has to match one row, or the build stops."""
    out = {}
    for p, (kind, name) in FILERS.items():
        exact = {r["formacion"] for r in rows if r["tipo"] == kind and r["formacion"] == name} or {r["formacion"] for r in rows if r["tipo"] == kind and r["formacion"].startswith(name)}
        if len(exact) != 1:
            raise SystemExit(f"filing platform: {p} matches {sorted(exact)}")
        out[p] = {str(r["ejercicio"]): r["estado"] for r in rows if r["tipo"] == kind and r["formacion"] in exact and r["ejercicio"] >= 2021}
    return out


def filing(reg_rows: list[dict]) -> tuple[dict, list[dict]]:
    label = {"P": "partido", "D": "federación", "C": "coalición"}
    rows, count = [], defaultdict(Counter)
    for kind in "PDC":
        got: dict = defaultdict(dict)
        for y in OBS_YEARS:
            twins: Counter = Counter()                                          # two parties with the same name are two rows
            for r in status((RAW / f"observatorio/{kind}{y}.html").read_bytes()):
                twins[r["nombre"]] += 1
                got[(r["nombre"], twins[r["nombre"]])].update(r["estado"])
        for (name, _), st in sorted(got.items()):
            for y, s in sorted(st.items()):
                if s not in L.STATUS:
                    raise SystemExit(f"unknown filing status: {s}")
                if L.STATUS[s] == "no aplica":
                    continue
                rows.append({"formacion": name, "tipo": label[kind], "ejercicio": int(y), "estado": L.STATUS[s]})
                count[(kind, int(y))][L.STATUS[s]] += 1
    by_nif = json.loads((RAW / "observatorio/por-nif.json").read_text(encoding="utf-8"))
    money: dict = defaultdict(float)
    for r in reg_rows:
        money[(r["nif"], int(r["fecha"][:4]))] += r["importe"]
    cross = []
    for nif, got in by_nif.items():
        for g in got:
            for y, s in g["estado"].items():
                if s == "No rendido" and money.get((nif, int(y)), 0) > 0:
                    cross.append({"nif": nif, "formacion": g["nombre"], "ejercicio": int(y), "importe": r2(money[(nif, int(y))])})
    return {"por_partido": filed_by(rows), "partidos": {y: dict(c) for (k, y), c in sorted(count.items()) if k == "P"}, "inscritos_con_dinero": sum(bool(v) for v in by_nif.values()), "sin_cuentas_con_dinero": sorted(cross, key=lambda c: (c["formacion"], c["ejercicio"]))}, rows


# ── Prices and people ─────────────────────────────────────────────────────────────────────────────────────────────────────
def ine() -> dict:
    def series(name: str) -> list[tuple[dt.date, float]]:
        return [(dt.datetime.fromtimestamp(d["Fecha"] / 1000 + 7200, dt.timezone.utc).date(), d["Valor"]) for d in json.loads((RAW / name).read_text(encoding="utf-8"))["Data"]]
    index = {d.year: v for d, v in series("ipc-media-anual.json")}
    index = {y: v / index[2025] * 100 for y, v in index.items()}
    month = [v for d, v in series("ipc-mensual.json") if d.year == 2026]
    index[2026] = sum(month) / len(month)                                       # average of the months published, base 2025
    return {"ipc": {y: round(v, 3) for y, v in sorted(index.items())}, "meses_2026": len(month), "poblacion": {d.year: int(v) for d, v in series("poblacion.json") if d.month == 7}}


def peers() -> list[dict]:
    """Table 1 of the study of the European Parliament: share of public money in the income of the parties and euros per inhabitant."""
    rows = L.peers(RAW / "pares/parlamento-europeo-2021.pdf")
    if [r["pais"] for r in rows] != list(L.COUNTRIES.values()):
        raise SystemExit(f"study of the European Parliament: {len(rows)} rows read, not the 27 countries in order")
    return rows


# ── Output ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
ROWS: dict[str, int] = {}


def write(name: str, rows: list[dict]) -> None:
    ROWS[name] = len(rows)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    path = PUBLIC / name
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows([{k: ("" if v is None else f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else v) for k, v in r.items()} for r in rows])
    if path.stat().st_size > 8e6:
        raise SystemExit(f"{name}: {path.stat().st_size / 1e6:.1f} MB")


def catalogue(day: str) -> None:
    """Column dictionary for the open data page; it has to describe exactly the columns written."""
    for name, (_, cols) in C.FILES.items():
        with (PUBLIC / name).open(encoding="utf-8", newline="") as fh:
            if next(csv.reader(fh)) != list(cols):
                raise SystemExit(f"{name}: columns differ from partidos_catalogo.py")
    if set(C.FILES) != set(ROWS):
        raise SystemExit(f"tables without a dictionary: {set(ROWS) ^ set(C.FILES)}")
    sources = [("Pagos trimestrales a partidos, Ministerio del Interior (BOE)", "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-21209"), ("Base de Datos Nacional de Subvenciones, partidos políticos", "https://www.infosubvenciones.es/bdnstrans/GE/es/partidosPoliticos"),
               ("Informe 1.711 del Tribunal de Cuentas, cuentas de 2021 y 2022", link(1711)), ("Quién ha presentado cuentas, Tribunal de Cuentas", "https://www.cuentaspartidospoliticos.es/es/observatorio-de-rendicion/index.html")]
    (SITE / "partidos-catalogo.json").write_text(json.dumps(C.entry(day, sources), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    manifest = json.loads((RAW / "manifest.json").read_text())
    with ProcessPoolExecutor(4) as ex:
        text = dict(zip(L.REPORT_YEARS, ex.map(L.pages, [pdf(r) for r in L.REPORT_YEARS], [TXT / f"I{r}.txt" for r in L.REPORT_YEARS])))
    est, est_rows = state()
    votes = elections()
    reg, reg_rows, mapping = register()
    law, share = rules(), formula(est, votes)
    tri, debt, faults = court()
    owed, debt_rows = debts(debt, text)
    ops, op_rows = opinions(text)
    infr, find, unpaid, quote_rows = findings(text)
    fines, fine_rows = sanction_rows()
    filed, filed_rows = filing(reg_rows)
    series = ine()
    costs, costs_total = L.election_costs(pdf(1616))
    for c in costs_total:
        if abs(sum(r[c] for r in costs) - costs_total[c]) > 0.015:
            raise SystemExit(f"election of 2023: {c} does not add up")

    write("estado-pagos.csv", est_rows)
    write("registro-subvenciones.csv", reg_rows)
    write("beneficiarios-y-partidos.csv", mapping)
    write("votos-y-escanos.csv", [{"eleccion": y, **{k: v for k, v in r.items() if k != "id"}, "enlace": f"https://www.boe.es/diario_boe/txt.php?id={e['boe']}"} for y, e in votes.items() for r in e["listas"]])
    cols_pub, cols_pri = ("estado", "autonomicos", "cortes", "asambleas", "locales", "otras"), ("cuotas", "cargos", "donaciones", "electorales_privados", "otros")
    income = []
    for p, v in sorted(tri["partidos"].items()):
        for y, a in v.items():
            pub, pri = a.get("publica", {}), a.get("privada", {})
            total_pub, total_pri = r2(sum(pub.values()) + a.get("electoral", 0)), r2(sum(pri.values()))
            income.append({"partido_id": p, "partido": NAME[p], "ejercicio": y, **{c: pub.get(c, 0.0) for c in cols_pub}, "electoral": a.get("electoral", 0.0), "publico": total_pub, **{c: pri.get(c, 0.0) for c in cols_pri}, "privado": total_pri,
                           "ingresos": r2(total_pub + total_pri), "pct_publico": round(100 * total_pub / (total_pub + total_pri), 1) if total_pub + total_pri > 0 else None, "informe": a.get("informe") or "", "enlace": link(a["informe"]) if a.get("informe") else ""})
    write("tribunal-ingresos.csv", income)
    write("tribunal-totales.csv", [{"ejercicio": y, "partidos": a["partidos"], "publico_ordinario": a["ordinaria"], "electoral": a["electoral"], "publico": r2(a["ordinaria"] + a["electoral"]), "privado": a["privada"],
                                    "publico_euros_2025": r2((a["ordinaria"] + a["electoral"]) * 100 / series["ipc"][y]), "publico_por_habitante": round((a["ordinaria"] + a["electoral"]) / series["poblacion"][y], 2)} for y, a in tri["anos"].items()])
    write("tribunal-deuda.csv", debt_rows)
    write("tribunal-opiniones.csv", op_rows)
    write("tribunal-citas.csv", quote_rows)
    many = counts(op_rows)
    write("tribunal-recuento.csv", [{"asunto": r["asunto"], "ejercicio": r["ejercicio"], "partidos": r["partidos"], "partidos_revisados": r["revisados"], "cita": r["cita"], "informe": r["informe"], "pagina_impresa": r["pagina"], "enlace": r["enlace"]}
                                    for r in sorted(many, key=lambda r: (r["asunto"], r["ejercicio"]))])
    write("sanciones.csv", fine_rows)
    write("cuentas-presentadas.csv", filed_rows)
    write("elecciones-2023-gastos.csv", [{**{k: v for k, v in r.items() if k != "partido"}, "enlace": link(1616, 77)} for r in costs])
    europe = peers()
    write("pares-europeos.csv", [{"pais": r["pais"], "pct_ordinario": r["ordinario"], "pct_electoral": r["electoral"], "pct_conjunto": r["ambos"], "euros_por_habitante": r["por_habitante"], "pagina_pdf": r["pagina"],
                                  "enlace": f"{manifest['pares/parlamento-europeo-2021.pdf']['url']}#page={r['pagina']}"} for r in europe])
    write("fuentes.csv", [{"archivo": k, "url": v["url"], "sha256": v["sha256"], "bytes": v["bytes"], "descargado": v["retrieved"][:10]} for k, v in sorted(manifest.items())])

    public = {p: r2(sum(x for k, x in v.items() if k[:4] >= "2022") + sum(reg["partido"].get(p, {}).values())) for p, v in est["ano"].items()}
    cards = sorted(public, key=lambda p: -public[p])[:15]
    data = {"fichas": [[p, public[p]] for p in cards], "csv": ROWS, "formula": share, "sin_escano": without_seat(), "norma": law, "consulta": max(v["retrieved"] for v in manifest.values())[:10], "nombres": NAME, "completos": FULL, "estado": est, "elecciones": votes, "registro": reg, "tribunal": tri, "deuda": owed, "opiniones": ops,
            "infracciones": infr, "hallazgos": find, "impagos": unpaid, "recuento": many, "temas": H.TOPICS, "citas": {k: {"pagina": p, "cita": q, "enlace": link(1711, p + 4)} for k, (p, q) in H.GENERAL.items()}, "sanciones": fines, "presentadas": filed, "ine": series,
            "elecciones2023": {"partidos": costs, "total": costs_total, "enlace": link(1616, 77)}, "pares": [[r["pais"], r["ordinario"], r["electoral"], r["ambos"], r["por_habitante"]] for r in europe],
            "informes": {r: {"anos": list(L.REPORT_YEARS.get(r, (2023,))), "paginas": len(text[r]) - 1 if r in text else None, "aprobado": L.approved(text[r]) if r in text else None, "enlace": link(r)} for r in REPORTS}, "no_cuadra": faults}
    SITE.mkdir(parents=True, exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    if len(body.encode()) > 2e6:
        raise SystemExit("partidos.json is over 2 MB")
    (SITE / "partidos.json").write_text(body + "\n", encoding="utf-8")
    catalogue(data["consulta"])
    print(f"partidos.json {len(body.encode()) / 1e3:.0f} kB; tables:", ", ".join(f"{p.name} {p.stat().st_size / 1e3:.0f} kB" for p in sorted(PUBLIC.glob("*.csv"))))
    print("no cuadra (conocido):", faults)


if __name__ == "__main__":
    main()
