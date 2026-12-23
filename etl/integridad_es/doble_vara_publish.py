#!/usr/bin/env python3
"""Does a party vote on the text or on the signature? Data for /doble-vara/ and its open CSVs.

Three measurements over the roll-call votes of the Congreso (Oct 2022 on, ``vote_atlas_v1.json``):

1. The same amendment text signed by different parties, voted alone in the Pleno (``enmiendas_build.py`` finds the
   pairs). The text layer of the PDF loses the strikethrough, so each pair is compared on the printed page: every
   candidate needs a decision in ``etl/data/seeds/integridad_mismo_texto_v1.json`` (accepted, or discarded with its
   reason) or this step fails.
2. How often each party votes yes, by who signs the proposal (motions, non-binding proposals and bill admissions).
3. The same, only for proposals that push where the voting party usually pushes (automatic classification of the atlas).

    python3 -m etl.integridad_es.doble_vara_publish            # writes the page data and the CSVs
    python3 -m etl.integridad_es.doble_vara_publish --pending  # lists candidates without a decision
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from etl.integridad_es.enmiendas_build import DEPUTIES, LAWS, OUT, ROOT, core, fold, words

ATLAS = ROOT / "ui/site/public/citizen/data/vote_atlas_v1.json"
DOCS = ROOT / "etl/data/seeds/vote_atlas_amendment_docs_v1.json"
SEED = ROOT / "etl/data/seeds/integridad_mismo_texto_v1.json"
PAGE = ROOT / "ui/site/radar/data/doble_vara.json"
CSVS = ROOT / "ui/site/public/datos/doble-vara"
VOTE_URL = "https://www.congreso.es/webpublica/opendata/votaciones/"

# Party of the vote atlas -> names used as signatories.
NAMES = {"psoe": "PSOE", "pp": "PP", "vox": "Vox", "sumar": "Sumar", "podemos": "Podemos", "erc": "ERC", "junts": "Junts",
         "bildu": "EH Bildu", "pnv": "PNV", "bng": "BNG", "cc": "Coalición Canaria", "upn": "UPN"}
MOTIONS = ("pnl", "pnl_punto", "mocion", "mocion_punto", "toma")
SIGNERS = (("popular", "PP"), ("vox", "Vox"), ("socialista", "PSOE"), ("plurinacional sumar", "Sumar"), ("sumar", "Sumar"),
           ("unidas podemos", "Unidas Podemos"), ("republicano", "ERC"), ("junts per catalunya", "Junts"), ("vasco", "PNV"),
           ("euskal herria bildu", "EH Bildu"), ("ciudadanos", "Ciudadanos"))
SURNAMES = {"rego": "BNG", "belarra": "Podemos", "santana": "Podemos", "catalan": "UPN", "valido": "Coalición Canaria",
            "oramas": "Coalición Canaria", "errejon": "Más País", "baldovi": "Compromís", "mico": "Compromís", "botran": "CUP",
            "vehi": "CUP", "nogueras": "Junts", "bel accensi": "PDeCAT", "boadella": "PDeCAT", "guitarte": "Teruel Existe",
            "mazon": "PRC", "martinez oblanca": "Foro Asturias", "quevedo": "Nueva Canarias", "sabanes": "Más País",
            "illamola": "Junts", "calvo gomez": "Junts", "canadell": "PDeCAT", "pages": "Junts", "miquel": "PDeCAT"}
CODE = {"S": "a favor", "N": "en contra", "A": "abstención"}
SAME_TEXT = 0.97      # share of equal words, without the sentence that introduces the text
ALREADY_IN = 0.90     # a text this present in the committee version was already going to pass
MIN_OWN = 0.35        # a party has a direction on a topic when its votes lean at least this much
MIN_CELL = 15


def load() -> tuple[list[dict], dict, dict]:
    rows = json.loads((OUT / "enmiendas.json").read_text(encoding="utf-8"))
    copies = json.loads((OUT / "enmiendas_copias.json").read_text(encoding="utf-8"))
    atlas = json.loads(ATLAS.read_text(encoding="utf-8"))
    return rows, copies, atlas


def ref(row: dict) -> str:
    """BOCG number + amendment: "15-A-9-4/126"."""
    return f"{row['url'].rsplit('/', 1)[-1][5:-4]}/{row['n']}"


def votes_of(rows: list[dict], atlas: dict) -> dict[int, dict]:
    """Index of the amendment -> its vote, only when the Pleno voted that amendment and nothing else."""
    by_path = {v["path"]: v for v in atlas["votes"]}
    at = {(r["url"], r["n"]): i for i, r in enumerate(rows)}
    out = {}
    for bill in json.loads(DOCS.read_text(encoding="utf-8"))["bills"].values():
        for key, link in bill.get("votes", {}).items():
            vote = by_path.get(key.split("/votaciones/")[-1])
            if not vote or link["resolution"] != "numeros" or len(link["numbers"]) != 1:
                continue
            for url in bill["doc_urls"].get("enmiendas", []):
                i = at.get((url, int(link["numbers"][0])))
                if i is not None:
                    out[i] = vote
    return out


def ballots(vote: dict, order: list[str]) -> dict[str, str]:
    return {NAMES[p]: c for p, c in zip(order, vote["parties"]) if c in "SNA"}


def equal(a: str, b: str) -> float:
    x, y = words(core(a)), words(core(b))
    m = SequenceMatcher(None, x, y, autojunk=False)
    return 2 * sum(k.size for k in m.get_matching_blocks()) / max(1, len(x) + len(y))


def quoted(quote: str, text: str) -> bool:
    """Every piece of the quote is literal in the text and in order; […] stands for words left out."""
    rest = f" {' '.join(words(text))} "
    for piece in quote.split("[…]"):
        found = rest.find(f" {' '.join(words(piece))} ")
        if found < 0:
            return False
        rest = rest[found + len(" ".join(words(piece))) + 1:]
    return True


def switches(group: list[int], rows: list[dict], voted: dict[int, dict], order: list[str]) -> list[dict]:
    """Parties that did not vote the same text the same way, or not as their own signature."""
    out = []
    for party in NAMES.values():
        cast = {i: ballots(voted[i], order).get(party) for i in group if i in voted}
        cast = {i: c for i, c in cast.items() if c}
        mine = [i for i in group if party in rows[i]["parties"]]
        against = [i for i, c in cast.items() if c in "NA" and party not in rows[i]["parties"]]
        yes = [i for i, c in cast.items() if c == "S"]
        if against and (mine or yes):
            out.append({"party": party, "signed": mine, "yes": yes, "against": [(i, cast[i]) for i in against]})
    return out


def pairs(copies: dict, rows: list[dict]) -> list[tuple[int, int]]:
    return [(i, j) for i, j, *_ in copies["text"] if equal(rows[i]["text"], rows[j]["text"]) >= SAME_TEXT]


def candidates(rows: list[dict], copies: dict, voted: dict[int, dict], order: list[str]) -> list[tuple[int, int]]:
    return [(i, j) for i, j in pairs(copies, rows) if (i in voted or j in voted) and switches([i, j], rows, voted, order)]


# --- who signs --------------------------------------------------------------------------------------------------------

def signatory(title: str) -> str | None:
    """Party that signs a motion or bill, read in its title. None when several sign or it cannot be read."""
    t = fold(title)
    m = re.search(r"grupos? parlamentarios? (.+?)(?:,| para | sobre | relativ| por | de modific| de reform|\.|$)", t)
    if not m:
        return None
    if re.match(r"(mixto|plural)", m.group(1)):
        found = {party for name, party in SURNAMES.items() if re.search(rf"\b{name}\b", t[m.start(): m.start() + 160])}
        found |= {party for name, party in DEPUTIES.items() if name in t[m.start(): m.start() + 160]}
        return found.pop() if len(found) == 1 else None
    found = {party for key, party in SIGNERS if key in m.group(1)}
    return found.pop() if len(found) == 1 else None


def support(votes: list[dict], order: list[str]) -> dict[tuple[str, str], Counter]:
    out: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for v in votes:
        for party, code in ballots(v, order).items():
            out[(party, v["by"])][code] += 1
    return out


def own_direction(motions: list[dict], everything: list[dict], order: list[str]) -> dict[tuple[str, str], Counter]:
    """Support for the proposals that push where the party itself pushes, measured on the votes of other signatories."""
    sign = {"+": 1, "-": -1}
    value = {"S": 1, "N": -1, "A": 0}
    out: dict[tuple[str, str], Counter] = defaultdict(Counter)
    signers = sorted({v["by"] for v in motions})
    for party in NAMES.values():
        cast = [(v, ballots(v, order).get(party)) for v in everything if v["axes"]]
        cast = [(v, c) for v, c in cast if c]
        for signer in signers:
            if signer == party:
                continue
            lean: dict[str, list[float]] = defaultdict(list)
            for v, c in cast:
                if v.get("by") != signer:
                    for axis, s, _ in v["axes"]:
                        lean[axis].append(value[c] * sign[s])
            way = {a: sum(x) / len(x) for a, x in lean.items() if len(x) >= 10}
            for v in motions:
                code = ballots(v, order).get(party)
                if v["by"] != signer or not code or not v["axes"]:
                    continue
                pushes = [sign[s] * way[a] for a, s, _ in v["axes"] if abs(way.get(a, 0)) >= MIN_OWN]
                if pushes and all(x > 0 for x in pushes):
                    out[(party, signer)][code] += 1
    return out


# --- output -----------------------------------------------------------------------------------------------------------

def vote_block(v: dict, order: list[str]) -> dict:
    return {"id": v["id"], "date": v["date"], "url": VOTE_URL + v["path"], "yes": v["totals"][0], "no": v["totals"][1], "abst": v["totals"][2],
            "approved": bool(v.get("approved")), "by": ballots(v, order)}


def listing(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} {'e' if items[-1].startswith(('I', 'Hi')) else 'y'} {items[-1]}"


def texts(ids: list[int], rows: list[dict], preposition: str) -> str:
    """"del texto de ERC (n.º 57)", "en los textos del BNG (n.º 22) y de Vox (n.º 31)"."""
    of = lambda p: f"del {p}" if p in ("PP", "PSOE", "PNV", "BNG", "PDeCAT") else f"de {p}"  # noqa: E731
    named = [f"{listing([of(p) for p in rows[i]['parties']])} (n.º\u00a0{rows[i]['n']})" for i in ids]
    head = {"de": ("del texto", "de los textos"), "en": ("en el texto", "en los textos")}[preposition][len(ids) > 1]
    return f"{head} {listing(named)}"


def phrase(s: dict, rows: list[dict]) -> str:
    """"EH Bildu votó a favor del texto de ERC (n.º 53) y se abstuvo en el texto del PDeCAT (n.º 77)"."""
    no = [i for i, c in s["against"] if c == "N"]
    out = [i for i, c in s["against"] if c == "A"]
    others = [i for i in s["yes"] if s["party"] not in rows[i]["parties"]]
    start = [f"firmó este texto (n.º\u00a0{listing([str(rows[i]['n']) for i in s['signed']])})"] if s["signed"] else []
    if others:
        start.append("votó a favor " + texts(others, rows, "de"))
    end = ["votó en contra " + texts(no, rows, "de")] if no else []
    if out:
        end.append("se abstuvo " + texts(out, rows, "en"))
    who = f"El {s['party']}" if s["party"] in ("PP", "PSOE", "PNV", "BNG") else s["party"]
    return f"{who} {' y '.join(start)}{', pero ' if s['signed'] else ' y '}{' y '.join(end)}"


def case_block(case: dict, at: dict[str, int], rows: list[dict], voted: dict[int, dict], order: list[str], report: dict[int, float]) -> dict:
    group = [at[r] for r in case["amendments"]]
    base = rows[group[0]]
    for i in group:
        got = equal(base["text"], rows[i]["text"])
        if got < SAME_TEXT and not case.get("read"):
            raise SystemExit(f"{case['id']}: {ref(rows[i])} solo coincide al {got:.0%}")
        if not quoted(case["quote"], rows[i]["text"]):
            raise SystemExit(f"{case['id']}: la cita no está literal en {ref(rows[i])}")
        if i in voted and report.get(i, 0) >= ALREADY_IN:
            raise SystemExit(f"{case['id']}: {ref(rows[i])} ya estaba en el dictamen")
    found = switches(group, rows, voted, order)
    if not found:
        raise SystemExit(f"{case['id']}: ningún partido cambia")
    return {
        "id": case["id"], "title": case["title"], "asks": case["asks"], "quote": case["quote"], "note": case.get("note", ""),
        "laws": list(dict.fromkeys(LAWS[ref(rows[i]).split("/")[0]] for i in group)),
        "amendments": [{"n": rows[i]["n"], "by": rows[i]["parties"], "url": f"{rows[i]['url']}#page={rows[i]['page']}", "bulletin": ref(rows[i]).split("/")[0],
                        "law": rows[i]["law"], "vote": vote_block(voted[i], order) if i in voted else None} for i in group],
        "changes": [{"party": s["party"], "signed": bool(s["signed"]), "text": phrase(s, rows)} for s in found],
    }


def write_csv(name: str, header: list[str], lines: list[list]) -> None:
    CSVS.mkdir(parents=True, exist_ok=True)
    with (CSVS / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pending", action="store_true", help="only list the candidates without a decision in the seed")
    args = ap.parse_args(argv)
    rows, copies, atlas = load()
    order = [p["party_id"] for p in atlas["parties"]]
    at = {ref(r): i for i, r in enumerate(rows)}
    voted = votes_of(rows, atlas)
    report = {int(k): v for k, v in copies["in_report"].items()}
    seed = json.loads(SEED.read_text(encoding="utf-8")) if SEED.exists() else {"cases": [], "discarded": [], "requests": []}

    decided = [set(c["amendments"]) for c in seed["cases"]] + [set(c["amendments"]) for c in seed["discarded"]]
    found = candidates(rows, copies, voted, order)
    pending = [(i, j) for i, j in found if not any({ref(rows[i]), ref(rows[j])} <= d for d in decided)]
    if args.pending or pending:
        for i, j in pending:
            print("\n##", ref(rows[i]), "+".join(rows[i]["parties"]), report.get(i), "|", ref(rows[j]), "+".join(rows[j]["parties"]), report.get(j),
                  "|", f"{equal(rows[i]['text'], rows[j]['text']):.3f}", "|", rows[i]["law"][:70])
            for s in switches([i, j], rows, voted, order):
                print("   ", phrase(s, rows))
            print("    A:", core(rows[i]["text"])[:700])
            print("    B:", core(rows[j]["text"])[:700])
        print(f"\n{len(found)} candidatos, {len(pending)} sin decidir")
        return 0 if args.pending else 1

    cases = [case_block(c, at, rows, voted, order, report) for c in seed["cases"]]

    # The denominator: every time a party met, signed by someone else, a text it had signed too.
    accepted = [set(c["amendments"]) for c in seed["cases"]]
    met: dict[str, Counter] = defaultdict(Counter)
    seen = set()
    for i, j in pairs(copies, rows):
        for a, b in ((i, j), (j, i)):
            if b not in voted or report.get(b, 0) >= ALREADY_IN:
                continue
            for party in set(rows[a]["parties"]) - set(rows[b]["parties"]):
                code = ballots(voted[b], order).get(party)
                if not code or (party, b) in seen:
                    continue
                ok = code == "S" or any({ref(rows[a]), ref(rows[b])} <= s for s in accepted)
                if ok:
                    seen.add((party, b))
                    met[party][code] += 1
    total = sum(met.values(), Counter())

    # Motions, non-binding proposals and bill admissions by who signs them.
    titles = atlas["titles"]
    for v in atlas["votes"]:
        v["by"] = signatory(titles[v["t"]]) if v["kind"] in MOTIONS else None
    motions = [v for v in atlas["votes"] if v["by"]]
    by_signer = support(motions, order)
    own = own_direction(motions, atlas["votes"], order)

    def table(src: dict[tuple[str, str], Counter]) -> list[dict]:
        out = []
        for (party, signer), c in sorted(src.items()):
            n = sum(c.values())
            if party != signer:
                out.append({"party": party, "signer": signer, "n": n, "yes": c["S"], "no": c["N"], "abst": c["A"]})
        return out

    requests = []
    by_id = {v["id"]: v for v in atlas["votes"]}
    for r in seed["requests"]:
        items = []
        for it in r["items"]:
            v = by_id[it["vote"]]
            items.append({"by": it["by"], "text": it["text"], "url": it["url"], "source": it["source"], "vote": vote_block(v, order)})
        cast = [i["vote"]["by"] for i in items]
        change = [p for p in NAMES.values() if p in cast[0] and p in cast[1] and cast[0][p] != cast[1][p]]
        requests.append({"title": r["title"], "note": r.get("note", ""), "items": items, "changes": [(p, cast[0][p], cast[1][p]) for p in change]})

    dates = [v["date"] for v in atlas["votes"]]
    meta = {"first": min(dates), "last": max(dates), "checked": seed["meta"]["checked"], "amendments": len(rows), "bulletins": len({r["url"] for r in rows}),
            "voted_alone": len(voted), "candidates": len(found), "motions": len(motions), "motions_all": sum(v["kind"] in MOTIONS for v in atlas["votes"]),
            "same_text_met": sum(total.values()), "same_text_yes": total["S"], "same_text_no": total["N"], "same_text_abst": total["A"],
            "discarded": Counter(d["reason"] for d in seed["discarded"])}
    PAGE.write_text(json.dumps({"meta": meta, "cases": cases, "requests": requests, "met": {p: dict(c) for p, c in sorted(met.items())},
                                "support": table(by_signer), "own": table(own), "discarded": seed["discarded"]}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    cols = list(NAMES.values())
    lines = []
    for c in cases:
        for a in c["amendments"]:
            v = a["vote"]
            lines.append([c["id"], c["title"], a["law"], a["bulletin"], a["n"], a["url"], " + ".join(a["by"]), v["date"] if v else "", v["id"] if v else "",
                          v["url"] if v else "", ("aprobada" if v["approved"] else "rechazada") if v else "no se votó sola", *([v["yes"], v["no"], v["abst"]] if v else ["", "", ""]),
                          *(CODE.get(v["by"].get(p), "") if v else "" for p in cols), "; ".join(ch["party"] for ch in c["changes"])])
    write_csv("mismo-texto-distinto-voto.csv", ["caso", "asunto", "ley", "boletin", "enmienda", "url_enmienda", "firman", "fecha_votacion", "votacion", "url_votacion",
                                                "resultado", "si", "no", "abstenciones", *(f"voto_{fold(p).replace(' ', '_')}" for p in cols), "partidos_que_cambian"], lines)
    lines = []
    for scope, src in (("todas", by_signer), ("en la dirección del partido que vota", own)):
        for r in table(src):
            lines.append([r["party"], r["signer"], scope, r["n"], r["yes"], r["no"], r["abst"], round(100 * r["yes"] / r["n"], 1)])
    write_csv("apoyo-segun-quien-firma.csv", ["partido_que_vota", "partido_que_firma", "propuestas", "votaciones", "a_favor", "en_contra", "abstencion", "pct_a_favor"], lines)
    write_csv("casos-descartados.csv", ["enmiendas", "motivo", "explicacion"], [["; ".join(d["amendments"]), d["reason"], d["why"]] for d in seed["discarded"]])
    print(f"{len(cases)} casos publicados, {len(seed['discarded'])} descartados; {dict(total)} veces con un texto propio firmado por otro; {len(motions)} mociones con firmante")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
