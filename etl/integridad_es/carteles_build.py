"""Builds the published data of /contratos-publicos/carteles/ from the CNMC pages, the decisions, the rulings and the contracts.

    .venv-integridad/bin/python etl/integridad_es/carteles_build.py [--check]

Order of a full run: carteles_fetch.py --group lista --group expedientes, carteles_cases.py, carteles_fetch.py, carteles_cases.py, this.

Before writing anything it checks the hand-made tables against the official texts and stops with the list of what does not match:
  - every quote and every date of carteles_catalog is in the text of its document, word for word;
  - every pair of company and fine is in the decision, and every fine set afterwards is in a later decision or ruling;
  - every appeal number is on the case page, and its outcome agrees with the status we give to the fine;
  - the treatment of the ban on contracting agrees with the words of the decision.
Writes ui/site/radar/data/carteles.json, data/carteles-catalogo.json (what each column means) and the CSV files of
ui/site/public/datos/carteles/. `--check` only checks.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from etl.integridad_es import carteles_cases as docs, carteles_catalog as cat, carteles_columns as columns, carteles_fines as fines, carteles_money as money  # noqa: E402

DATA = ROOT / "ui/site/radar/data"
CSV = ROOT / "ui/site/public/datos/carteles"
CNMC = "https://www.cnmc.es/expedientes/"
# Fines that the automatic comparison cannot pair, with the words of the decision that prove them.
AS_PRINTED = {
    ("transporte-escolar-murcia", "Autocares Juan Gómez Sánchez, S.L."): "AUTOCARES JUAN GÓMEZ SÁNCHEZ, S.L., 23.32381 euros",       # 81 is a footnote
    ("transporte-las-palmas", "Autobuses Turísticos Canarios, S.A."): "43.800 € AUTARCA",
    ("residuos-sanitarios", "Consenur, S.A."): "Cuatro millones cuatrocientos mil euros (4,4 millones de euros) a CONSENUR, S.A.",
    ("residuos-sanitarios", "Cespa Gestión de Residuos, S.A."): "Dos millones de euros (2 millones de euros) a CESPA GESTION DE RESIDUOS, S.A.",
}
# Later amounts printed next to a short name of the company: document and words.
LATER = {
    ("electrificacion-ferroviaria", "Instalaciones Inabensa, S.A."): ("5726281", "procede reducir la sanción de INABENSA por la segunda infracción de la resolución de 14 de marzo de 2019 hasta 520.000 euros"),
    ("sobres-electorales", "Antalis Envelopes Manufacturing, S.L."): ("2102122_1", "ANTALIS ENVELOPES S.L. y solidariamente a su matriz ANTALIS INTERNATIONAL S.A.S., 290.928 euros"),
    ("sobres-electorales", "Hispapel, S.A."): ("2102122_1", "HISPAPEL, S.A. y solidariamente a su matriz MANUFACTURAS TOMPLA, S.A. (actualmente denominada PRINTEOS, S.A.), 0 euros"),
}
COMMON = set("SA SL SAU SLU SLL SCL SOC COOP COOPERATIVA DE DEL LA EL LOS LAS EN AUTOBUSES AUTOCARES TRANSPORTES TRANSPORTE SOCIEDAD ANONIMA LIMITADA EMPRESA CONSTRUCTORA CONSTRUCCIONES CONSTRUCCION SERVICIOS OBRAS ESPANA SPAIN GRUPO HERMANOS ANTERIORMENTE DENOMINADA MUDANZAS ASFALTOS CONSULTING OTRAS EMPRESAS SU TRES CINCO".split())


# ---------------------------------------------------------------------- checks

def core(name: str) -> list[str]:
    """The words of a company name that tell it from the others."""
    words = [w for w in money.norm(re.sub(r"\(.*?\)", " ", name)).split() if len(w) > 1]
    return [w for w in words if w not in COMMON] or words


def spanish(v: float) -> list[str]:
    """2824316.0 -> ['2.824.316']; 569925.92 -> ['569.925,92']."""
    whole, dec = f"{v:,.2f}".split(".")
    whole = whole.replace(",", ".")
    return [whole] if dec == "00" else [f"{whole},{dec}", f"{whole},{dec.rstrip('0')}"]


def paired(text: str, name: str, amount: float, span: int = 700) -> bool:
    """True if the amount stands within `span` characters of every distinctive word of the name."""
    words = [re.compile(rf"(?<![A-Z0-9]){re.escape(w)}(?![A-Z0-9])") for w in core(name)]
    for printed in spanish(amount):
        for m in re.finditer(rf"(?<![\d.,]){re.escape(printed)}(?!\d|[.,]\d)", text):
            for side in (text[max(0, m.start() - span):m.start()], text[m.end():m.end() + span]):
                if all(w.search(side) for w in words):
                    return True
    return False


def loud(name: str) -> str:
    """Text of a document in capitals, without accents, with its points and commas."""
    import unicodedata
    s = unicodedata.normalize("NFD", docs.text(name).upper())
    return re.sub(r"[^A-Z0-9&+,.]+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def appeal(n: str) -> str:
    """Appeal numbers as a key: '6/004/2020 DD.FF.' -> '6/004/2020'."""
    return re.sub(r"\s+|DD\.FF\.?", "", n.upper())


def rulings(case: dict) -> dict[str, list[dict]]:
    """appeal number -> what the case pages say about it, oldest first. The follow-up page (VS) carries the later word."""
    out: dict[str, list[dict]] = defaultdict(list)
    for page in filter(None, (case["page"], case["follow"])):
        for e in docs.page(page)["events"]:
            if not e["kind"].startswith("Sentencia") or e["date"] < case["date"]:
                continue
            def field(k: str, e: dict = e) -> str:
                return (e["fields"].get(k) or [""])[0]
            for n in re.split(r"\s*[;,]\s*|\s+y\s+", field("Nº Recurso")) if field("Nº Recurso") else []:
                out[appeal(n)].append({"date": e["date"], "court": field("Órgano jurisdiccional"), "result": field("Fallo sentencia"), "final": field("Tipo de sentencia"), "number": n.strip(), "url": e["docs"][0][0] if e["docs"] else "", "follow": page == case["follow"]})
    for v in out.values():
        v.sort(key=lambda r: (r["date"], r["follow"]))
    return out


def history(case: dict, row: dict, found: dict[str, list[dict]]) -> list[dict]:
    """The rulings on one fine, one per court and date."""
    seen: dict[tuple, dict] = {}
    for n in row["appeals"]:
        for r in found.get(appeal(n), []):
            seen[(r["date"], r["court"])] = r                       # the VS page comes last and wins
    return [seen[k] for k in sorted(seen)]


def later_documents(case: dict) -> list[str]:
    """Decisions of the CNMC and rulings published on the pages of a case after its decision."""
    out = []
    for page in filter(None, (case["page"], case["follow"])):
        for e in docs.page(page)["events"]:
            if e["date"] >= case["date"]:
                out += [docs.stem(u) for u, _ in e["docs"] if docs.stem(u) != case["doc"]]
    return list(dict.fromkeys(out))


def check(rows: dict[str, list[dict]], found: dict[str, dict]) -> list[str]:
    bad = []
    for c in cat.CASES:
        quotes = [*((c["doc"], q) for _, q in c["quotes"]), (c["doc"], c["dates"]), *((c["doc"], q) if isinstance(q, str) else q for q in c.get("extra_quotes", []))]
        bad += [f"{c['id']}: «{q[:70]}» no está en {doc}" for doc, q in quotes if not docs.says(doc, q)]
        if "why" in c and not docs.says(*c["why"]):
            bad.append(f"{c['id']}: el motivo no está en {c['why'][0]}")
        texts = [loud(d) for d in filter(None, (c["doc"], c.get("fines_doc")))]
        later = None
        for r in rows[c["id"]]:
            who = f"{c['id']}: {r['name']}"
            printed = AS_PRINTED.get((c["id"], r["name"]))
            if printed:
                bad += [] if docs.says(c["doc"], printed) else [f"{who}: «{printed}» no está en la decisión"]
            else:
                bad += [f"{who}: {spanish(a)[0]} no aparece junto al nombre" for a in r["parts"] if not any(paired(t, r["name"], a) for t in texts)]
            bad += [f"{who}: el recurso {n} no está en la página" for n in r["appeals"] if appeal(n) not in found[c["id"]]]
            h = history(c, r, found[c["id"]])
            last = h[-1]["result"] if h else ""
            if r["status"] in ("sin_sentencia", "desconocida") and h or r["status"] in ("confirmada", "rebajada", "anulada", "devuelta") and not h:
                bad.append(f"{who}: {r['status']} con {len(h)} sentencias")
            if r["status"] == "anulada" and not any(x["result"].startswith("Estimaci") for x in h):
                bad.append(f"{who}: anulada, pero ninguna sentencia estima el recurso")
            if r["status"] == "confirmada" and not last.startswith("Desestimaci") and not r["note"]:
                bad.append(f"{who}: confirmada, pero la última sentencia dice «{last}» y no hay nota que lo explique")
            if r["status"] == "devuelta" and h[-1]["court"] != "Tribunal Supremo":
                bad.append(f"{who}: devuelta, pero la última sentencia no es del Supremo")
            if (c["id"], r["name"]) in LATER:
                bad += [] if docs.says(*LATER[c["id"], r["name"]]) else [f"{who}: LATER no está en su documento"]
            elif r["status"] == "rebajada" and r["today"] is not None:
                later = later or [loud(d) for d in later_documents(c)]
                new = [r["today"]] if len(r["parts"]) == 1 else [r["today"], *(r["today"] - p for p in r["parts"]), r["today"] - sum(r["parts"][:-1])]
                if not any(v > 0 and paired(t, r["name"], v, 2500) for v in new for t in later):
                    bad.append(f"{who}: la multa de hoy, {spanish(r['today'])[0]}, no aparece en ningún documento posterior")
        text = docs.text(c["doc"])
        council, mention = "Junta Consultiva de Contrataci" in text, re.search(r"prohibici[oó]n(es)? de contratar", text, re.I)
        real = "fijada" if c["ban"] == "fijada" and council is not None and mention else "remitida" if council and mention and c["ban"] == "remitida" else "mencionada" if mention else "no consta"
        if real != c["ban"]:
            bad.append(f"{c['id']}: prohibición «{c['ban']}», pero el texto apunta a «{real}»")
    bad += [f"LAW {k}: no está en {f}" for k, (f, _, q) in cat.LAW.items() if not docs.says(f, q)]
    bad += [f"BAN_STORY {day}: no está en {doc}" for day, _, doc, q in cat.BAN_STORY if not docs.says(doc, q)]
    bad += [f"{b['number']}: «{b['quote'][:60]}» no está en {b['doc']}" for b in cat.BANS_FIXED if not docs.says(b["doc"], b["quote"])]
    names = {(r["case"], r["name"]) for v in rows.values() for r in v}
    for group, a, qa, b, qb in cat.SAME_GROUP:
        ok = ("constructoras", a) in names and ("conservacion-carreteras", b) in names and docs.says(cat.by_id()["constructoras"]["doc"], qa) and docs.says(cat.by_id()["conservacion-carreteras"]["doc"], qb)
        bad += [] if ok else [f"grupo {group}: no cuadra"]
    known = {c["page"] for c in cat.CASES} | {e[1] for e in cat.EXCLUDED}
    bad += [f"{p}: no hay página descargada" for p in known if not (docs.RAW / f"expedientes/{p}.html").is_file()]
    return bad


# ---------------------------------------------------------------------- output

RESULT = {"confirmada": "confirmada", "rebajada": "rebajada", "anulada": "anulada", "devuelta": "devuelta a la Audiencia Nacional",
          "sin_sentencia": "sin sentencia en la página", "desconocida": "no se puede saber", "exenta": "exenta de pagar por delatar"}


def moment(d: str) -> float:
    """'2014-02' -> 2014.08; a year alone counts from its middle, so that both ends of a period are treated alike."""
    y, _, rest = d.partition("-")
    if not rest:
        return int(y) + 0.5
    m, _, day = rest.partition("-")
    return int(y) + (int(m) - 1) / 12 + ((int(day) - 1) / 365.25 if day else 0)


def span(a: str, b: str) -> float:
    return round(moment(b) - moment(a), 2)


def firm(h: list[dict]) -> str:
    """Whether the last ruling is final, in the words of the case page."""
    last = h[-1]["final"] if h else ""
    return "" if not h else "si" if last == "Firme" else "no" if last else "no consta"


def compose(rows: dict[str, list[dict]], found: dict[str, dict], won: dict) -> dict:
    man = json.loads((docs.RAW / "manifest.json").read_text(encoding="utf-8"))
    cases = []
    for c in cat.CASES:
        page = docs.page(c["page"])
        firms, last = [], ""
        for r in rows[c["id"]]:
            h = history(c, r, found[c["id"]])
            last = max([last, *(x["date"] for x in h)])
            firms.append({"name": r["name"], "nif": "" if r["status"] == "anulada" else r["nif"], "parts": r["parts"] if len(r["parts"]) > 1 else [], "gross": r["gross"], "imposed": r["imposed"], "status": r["status"],
                          "today": r["today"], "stands": money.standing(r), "final": firm(h), "note": r["note"], "rulings": [[x["date"], x["court"], x["result"], x["number"], x["url"]] for x in h]})
        by: dict[str, list] = defaultdict(lambda: [0, 0.0])
        for f in firms:
            by[f["status"]][0] += 1
            by[f["status"]][1] += f["imposed"]
        decision = next((u for e in page["events"] for u, _ in e["docs"] if docs.stem(u) == c["doc"]), "")
        cases.append({**{k: c[k] for k in ("id", "number", "name", "date", "start", "end", "scope", "cartel", "what", "buyers", "activity", "ban", "quotes")},
                      "why_plain": c.get("why_plain", ""), "why": c["why"][1] if "why" in c else "", "why_url": next((u for v in found[c["id"]].values() for x in v for u in [x["url"]] if "why" in c and docs.stem(u or "/x.") == c["why"][0]), ""),
                      "extra": c.get("extra", []), "same": c.get("same") or c["buyers"], "autonomos": c.get("autonomos", 0), "url": CNMC + c["page"], "follow": CNMC + c["follow"] if c["follow"] else "", "pdf": decision,
                      "seen": man[f"expedientes/{c['page']}.html"]["retrieved"], "length": span(c["start"], c["end"]), "lag": span(c["end"], c["date"]), "total_lag": span(c["start"], c["date"]),
                      "last": last, "court_lag": span(c["date"], last) if last else None, "firms": firms, "by": dict(by), "imposed": round(sum(f["imposed"] for f in firms), 2),
                      "page": len(firms) >= 10 or sum(f["imposed"] for f in firms) >= 1_000_000, "won": won["cases"][c["id"]]})
    flat = [(c, f) for c in cases for f in c["firms"]]
    status: dict[str, list] = defaultdict(lambda: [0, 0.0])
    for _, f in flat:
        status[f["status"]][0] += 1
        status[f["status"]][1] = round(status[f["status"]][1] + f["imposed"], 2)
    stands = [(c, f) for c, f in flat if f["stands"]]
    entity: dict[str, list] = defaultdict(list)
    for r in (r for v in rows.values() for r in v):
        entity[r["nif"] or " ".join(core(r["name"]))].append(r)
    repeat = [{"name": v[-1]["name"], "nif": k if re.fullmatch(r"[A-Z]\d{8}", k) else "", "cases": [[r["case"], r["status"], r["today"]] for r in v]} for k, v in entity.items() if sum(money.standing(r) for r in v) > 1]
    sent = [c for c in cases if c["ban"] in ("remitida", "fijada")]
    clement = {"A46598363", "A28006377"}                               # out of the ban in S/DC/0598/16 because they reported the cartel
    pending = [f for c in sent if c["ban"] == "remitida" for f in c["firms"] if f["status"] in ("confirmada", "rebajada") and not (c["id"] == "electrificacion-ferroviaria" and f["nif"] in clement)]
    waiting = {f["nif"]: f["name"] for c in sent if c["ban"] == "remitida" for f in c["firms"] if f["nif"] and f["status"] in ("confirmada", "rebajada") and not (c["id"] == "electrificacion-ferroviaria" and f["nif"] in clement)}
    alone = {n: v["alone"]["money"] for n, v in won["firms"].items()}
    # Article 72.7 gives three years from the day the fine is final. The page marks as final these rulings; the day itself may be later.
    clock: dict[str, list[str]] = defaultdict(list)
    for c in sent:
        for f in c["firms"]:
            if c["ban"] == "remitida" and f["final"] == "si" and f["status"] in ("confirmada", "rebajada") and f["nif"] not in clement:
                clock[c["id"]].append(f["rulings"][-1][0])
    names: dict[str, str] = {}
    for _, f in stands:
        if f["nif"]:
            names[f["nif"]] = f["name"]
    med = statistics.median
    # The money of companies with a fine that a court has already confirmed or lowered, apart from the ones whose fines have no ruling yet.
    upheld = {f["nif"] for _, f in stands if f["nif"] and f["status"] in ("confirmada", "rebajada")}
    court = [c for c in cases if c["court_lag"] is not None]
    return {
        "asof": max(c["seen"] for c in cases), "universe": len(json.loads((docs.WORK / "decisiones.json").read_text(encoding="utf-8"))), "files": sum(1 for k in man if k.startswith("expedientes/")), "documents": sum(1 for k in man if k.startswith("documentos/")),
        "cases": cases, "status": dict(status), "fines": len(flat), "companies": len(entity), "imposed": round(sum(f["imposed"] for _, f in flat), 2), "stands": len(stands),
        "stands_eur": round(sum(f["today"] or 0 for _, f in stands), 2), "stands_unknown": sum(f["today"] is None for _, f in stands),
        "time": {"length": round(med(c["length"] for c in cases if c["length"]), 1), "lag": round(med(c["lag"] for c in cases), 1), "total": round(med(c["total_lag"] for c in cases), 1), "court": round(med(c["court_lag"] for c in court), 1), "court_n": len(court), "whole": round(med(span(c["start"], c["last"]) for c in court), 1)},
        "all_annulled": [c["id"] for c in cases if set(c["by"]) == {"anulada"}], "stands_firms": sum(any(money.standing(r) for r in v) for v in entity.values()),
        "money": {"national": won["national"], "alone": won["grand"]["alone"], "joint": won["grand"]["joint"], "firms": len(names), "winners": sum(v["alone"]["n"] > 0 for v in won["firms"].values()),
                  "upheld": {"firms": len(upheld), "money": round(sum(alone[n] for n in upheld), 2)}, "no_ruling": {"firms": len(names) - len(upheld), "money": round(sum(v for n, v in alone.items() if n not in upheld), 2)},
                  "top": [{"nif": n, "name": names[n], "since": max(money.FROM, won["first"][n]), **{k: v for k, v in won["firms"][n].items()}} for n in sorted(names, key=lambda n: -alone[n])]},
        "before_after": won["before_after"], "ban_window": {"days": list(cat.BAN_WINDOW), "firms": won["ban_window"]}, "indra_defence": won["indra_defence"],
        "entities": sorted(([v[-1]["name"], k if re.fullmatch(r"[A-Z]\d{8}", k) and any(money.standing(r) for r in v) else "", [[r["case"], r["status"], r["imposed"], r["today"]] for r in v]] for k, v in entity.items()), key=lambda e: money.norm(e[0])),
        "repeat": sorted(repeat, key=lambda r: -sum(x[2] or 0 for x in r["cases"])), "groups": [[g, a, qa, b, qb] for g, a, qa, b, qb in cat.SAME_GROUP],
        "ban": {"counts": {k: sum(c["ban"] == k for c in cases) for k in cat.BAN}, "labels": cat.BAN, "from": cat.BAN_FROM, "open_after": sum(moment(c["end"]) > moment(cat.BAN_FROM) for c in cases),
                "clock": [[k, len(v), min(v), max(v)] for k, v in sorted(clock.items(), key=lambda kv: min(kv[1]))], "waiting": {"fines": len(pending), "firms": len(waiting), "money": round(sum(alone.get(n, 0) for n in waiting), 2), "indra": round(alone.get(money.INDRA, 0), 2)},
                "fixed": [{**{k: b[k] for k in ("number", "date", "who", "months", "about", "tenders", "quote")}, "url": CNMC + b["page"]} for b in cat.BANS_FIXED],
                "story": [[when, text, cat.LINKS.get(doc) or next(c["pdf"] for c in cases if c["pdf"] and docs.stem(c["pdf"]) == doc)] for when, text, doc, _ in cat.BAN_STORY],
                "regions": [[name, cat.LINKS[file], day, n, note] for name, file, day, n, note in cat.REGIONS]},
        "law": {k: {"where": w, "quote": q, "url": cat.LINKS.get(f) or next((u for v in found.values() for x in v.values() for r in x for u in [r["url"]] if u and docs.stem(u) == f), "") or next((c["pdf"] for c in cases if c["pdf"] and docs.stem(c["pdf"]) == f), "")} for k, (f, w, q) in cat.LAW.items()},
        "excluded": [[n, CNMC + p, t, d, why] for n, p, t, d, why in cat.EXCLUDED], "open": [[n, CNMC + p, t, d] for n, p, t, d in cat.OPEN],
    }


def write_csv(name: str, head: list[str], lines: list[list]) -> int:
    CSV.mkdir(parents=True, exist_ok=True)
    def cell(v):
        return "" if v is None else ("si" if v else "no") if isinstance(v, bool) else round(v, 2) if isinstance(v, float) and v != int(v) else int(v) if isinstance(v, float) else v
    with (CSV / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows([[cell(v) for v in line] for line in lines])
    return (CSV / name).stat().st_size


def tables(d: dict) -> None:
    n = lambda c, k: c["by"].get(k, [0, 0])[0]  # noqa: E731
    write_csv("decisiones.csv", ["expediente", "caso", "fecha_decision", "desde", "hasta", "anos_duracion", "contratos", "la_decision_lo_llama_cartel", "que_se_pacto", "organismos", "empresas_multadas", "multa_impuesta_eur",
        "confirmadas", "rebajadas", "anuladas", "devueltas", "sin_sentencia", "no_se_puede_saber", "exentas", "ultima_sentencia", "prohibicion_de_contratar", "ganado_desde", "ganado_solas_eur", "ganado_solas_adjudicaciones", "ganado_en_ute_eur",
        "misma_actividad", "misma_actividad_eur", "misma_actividad_ute_eur", "total_actividad_eur", "ganadores_actividad", "organismos_comparados", "organismos_eur", "organismos_actividad_eur", "organismos_actividad_ute_eur", "organismos_total_actividad_eur", "enlace_expediente", "enlace_decision"],
        [[c["number"], c["name"], c["date"], c["start"], c["end"], c["length"], c["scope"], c["cartel"], c["what"], c["buyers"], len(c["firms"]), c["imposed"], n(c, "confirmada"), n(c, "rebajada"), n(c, "anulada"), n(c, "devuelta"),
          n(c, "sin_sentencia"), n(c, "desconocida"), n(c, "exenta"), c["last"], c["ban"], c["won"]["since"], c["won"]["all"]["alone"]["money"], c["won"]["all"]["alone"]["n"], c["won"]["all"]["joint"]["money"], c["activity"],
          c["won"]["act"]["alone"]["money"], c["won"]["act"]["joint"]["money"], c["won"]["activity"]["money"], c["won"]["activity"]["winners"],
          *([c["same"], c["won"]["buy"]["alone"]["money"], c["won"]["both"]["alone"]["money"], c["won"]["both"]["joint"]["money"], c["won"]["both_total"]["money"]] if "buy" in c["won"] else ["", None, None, None, None]), c["url"], c["pdf"]] for c in d["cases"]])
    write_csv("multas.csv", ["expediente", "caso", "fecha_decision", "empresa", "nif", "multa_eur", "multa_a_pagar_eur", "resultado", "multa_hoy_eur", "ultima_sentencia", "firme", "recursos", "nota", "enlace_expediente"],
        [[c["number"], c["name"], c["date"], f["name"], f["nif"], f["gross"], f["imposed"], RESULT[f["status"]], f["today"], f["rulings"][-1][0] if f["rulings"] else "", f["final"], " ".join(r[3] for r in f["rulings"]), f["note"], c["follow"] or c["url"]] for c in d["cases"] for f in c["firms"]])
    write_csv("sentencias.csv", ["expediente", "caso", "empresa", "fecha", "tribunal", "fallo", "recurso", "enlace"],
        [[c["number"], c["name"], f["name"], r[0], r[1], r[2], r[3], r[4]] for c in d["cases"] for f in c["firms"] for r in f["rulings"]])
    write_csv("contratos-despues.csv", ["nif", "empresa", "desde", "adjudicaciones", "importe_eur", "adjudicaciones_en_ute", "importe_ute_eur", "ultima_adjudicacion"],
        [[t["nif"], t["name"], t["since"], t["alone"]["n"], t["alone"]["money"], t["joint"]["n"], t["joint"]["money"], t["last"]] for t in d["money"]["top"]])
    write_csv("prohibiciones-fijadas.csv", ["expediente", "fecha", "empresas", "meses", "conducta", "concursos_publicos", "enlace"], [[b["number"], b["date"], b["who"], b["months"], b["about"], b["tenders"], b["url"]] for b in d["ban"]["fixed"]])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="check the tables against the official texts and stop")
    a = ap.parse_args()
    rows: dict[str, list[dict]] = defaultdict(list)
    for r in fines.rows():
        rows[r["case"]].append(r)
    found = {c["id"]: rulings(c) for c in cat.CASES}
    bad = check(rows, found)
    if bad:
        print("\n".join(bad))
        raise SystemExit(f"{len(bad)} comprobaciones fallidas")
    print(f"checked: {len(cat.CASES)} decisions, {sum(map(len, rows.values()))} fines, {len(cat.LAW)} legal quotes")
    if a.check:
        return 0
    d = compose(rows, found, money.run())
    out = DATA / "carteles.json"
    out.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    tables(d)
    (DATA / "carteles-catalogo.json").write_text(json.dumps(columns.entry(d["asof"], d["money"]["national"]["to"]), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1e3:.0f} kB; " + ", ".join(f"{f.name} {f.stat().st_size / 1e3:.0f} kB" for f in sorted(CSV.glob("*.csv"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
