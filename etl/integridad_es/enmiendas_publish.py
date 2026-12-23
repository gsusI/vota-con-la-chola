#!/usr/bin/env python3
"""Page data and open CSVs of the amendments that several parties hand in with the same words (/lobbies/enmiendas-calcadas/).

Input: ``enmiendas_build.py``. The traces of an outside author ("Desde el CERMI, queremos expresar...") were found with a
search over every justification and read one by one; the seed keeps where each quote is, and this step fails if it is no
longer there word for word.

    python3 -m etl.integridad_es.enmiendas_publish
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict

from etl.integridad_es.doble_vara_publish import NAMES, ballots, load, ref, vote_block, votes_of
from etl.integridad_es.enmiendas_build import LAWS, ROOT, core, words

SEED = ROOT / "etl/data/seeds/integridad_huellas_enmiendas_v1.json"
PAGE = ROOT / "ui/site/radar/data/enmiendas.json"
CSVS = ROOT / "ui/site/public/datos/enmiendas"

QUOTE = 46  # words of each justification shown on the page; the bulletin is one click away


def slug(name: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def clip(text: str, n: int = QUOTE) -> str:
    w = text.split(" ")
    return text if len(w) <= n + 8 else " ".join(w[:n]).rstrip(" ,;:.(«") + "…"


def write_csv(name: str, header: list[str], lines: list[list]) -> None:
    CSVS.mkdir(parents=True, exist_ok=True)
    with (CSVS / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(lines)
    print(f"  {name}: {len(lines):,} filas, {(CSVS / name).stat().st_size / 1e6:.1f} MB")


def main() -> int:
    rows, copies, atlas = load()
    order = [p["party_id"] for p in atlas["parties"]]
    voted = votes_of(rows, atlas)
    bulletin = [ref(r).split("/")[0] for r in rows]
    missing = sorted(set(bulletin) - set(LAWS))
    if missing:
        raise SystemExit(f"leyes sin nombre: {missing}")
    names = [LAWS[b] for b in bulletin]
    url = lambda i: f"{rows[i]['url']}#page={rows[i]['page']}"  # noqa: E731

    ratio = {}
    for i, j, r, _ in copies["why"]:
        ratio[(i, j)] = r
    same_law_text = {tuple(sorted((i, j))) for i, j, *_ in copies["text"]}
    texts, group_of = [], {}
    for ids in copies["groups"]:
        parties = sorted({p for i in ids for p in rows[i]["parties"]})
        if len(parties) < 2:
            continue
        ids = sorted(ids, key=lambda i: (bulletin[i], rows[i]["n"]))
        tid = f"t{len(texts) + 1:03d}"
        longest = max(ids, key=lambda i: len(rows[i]["why"]))
        texts.append({
            "id": tid, "law": names[ids[0]], "laws": sorted({names[i] for i in ids}), "parties": parties, "words": len(words(rows[longest]["why"])),
            "same": min((r for (a, b), r in ratio.items() if a in ids and b in ids), default=1.0),
            "text_too": any(tuple(sorted((a, b))) in same_law_text for a in ids for b in ids if a < b),
            "quote": clip(rows[ids[0]]["why"]), "asks": clip(core(rows[ids[0]]["text"]), 34),
            "in": [[" + ".join(rows[i]["parties"]), rows[i]["n"], url(i), bulletin[i]] for i in ids],
        })
        for i in ids:
            group_of[i] = tid
    texts.sort(key=lambda t: (-len(t["parties"]), -t["words"]))

    total, copied = Counter(), Counter()
    pair: Counter = Counter()
    for i, r in enumerate(rows):
        for p in r["parties"]:
            total[p] += 1
            copied[p] += i in group_of
    for t in texts:
        for a in range(len(t["parties"])):
            for b in range(a + 1, len(t["parties"])):
                pair[(t["parties"][a], t["parties"][b])] += 1

    # How often two parties vote the same, over every roll call in the atlas: which shared texts cross the aisle.
    agree: Counter = Counter()
    both: Counter = Counter()
    for v in atlas["votes"]:
        cast = sorted(ballots(v, order).items())
        for a in range(len(cast)):
            for b in range(a + 1, len(cast)):
                k = (cast[a][0], cast[b][0])
                both[k] += 1
                agree[k] += cast[a][1] == cast[b][1]
    share = {k: round(100 * agree[k] / both[k], 1) for k in both if both[k] >= 200}

    laws: dict[str, dict] = {}
    for i, r in enumerate(rows):
        x = laws.setdefault(names[i], {"name": names[i], "slug": slug(names[i]), "titles": [], "bulletins": {}, "n": 0, "copied": 0, "parties": defaultdict(lambda: [0, 0]), "voted": 0, "approved": 0})
        if r["law"] not in x["titles"]:
            x["titles"].append(r["law"])
        x["bulletins"][bulletin[i]] = r["url"]
        x["n"] += 1
        x["copied"] += i in group_of
        for p in r["parties"]:
            x["parties"][p][0] += 1
            x["parties"][p][1] += i in group_of
        if i in voted:
            x["voted"] += 1
            x["approved"] += bool(voted[i].get("approved"))
    for x in laws.values():
        x["texts"] = sum(x["name"] in t["laws"] for t in texts)
        x["parties"] = sorted(([p, *c] for p, c in x["parties"].items()), key=lambda c: -c[1])

    traces = []
    at = {ref(r): i for i, r in enumerate(rows)}
    for t in json.loads(SEED.read_text(encoding="utf-8"))["traces"]:
        ids = [at[a] for a in t["amendments"]]
        for i in ids:
            if " ".join(words(t["quote"])) not in " ".join(words(rows[i]["why"])):
                raise SystemExit(f"la cita de {ref(rows[i])} no está literal en su justificación")
        traces.append({"who": t["who"], "quote": t["quote"], "note": t.get("note", ""), "law": names[ids[0]],
                       "in": [[" + ".join(rows[i]["parties"]), rows[i]["n"], url(i)] for i in ids]})

    votes = {t["id"]: [vote_block(voted[i], order) | {"n": rows[i]["n"]} for i, g in group_of.items() if g == t["id"] and i in voted] for t in texts}
    dates = [v["date"] for v in atlas["votes"]]
    unread = sum(not r["parties"] for r in rows)
    meta = {"amendments": len(rows), "bulletins": len(set(bulletin)), "laws": len(laws), "texts": len(texts), "copied": len(group_of), "unread": unread,
            "first": min(dates), "last": max(dates), "by_parties": Counter(len(t["parties"]) for t in texts), "median_words": sorted(t["words"] for t in texts)[len(texts) // 2],
            "reasoned": sum(len(words(r["why"])) >= 15 for r in rows)}
    keep = lambda t: {k: v for k, v in t.items() if k != "laws"} | ({"laws": t["laws"]} if len(t["laws"]) > 1 else {}) | ({"votes": votes[t["id"]]} if votes[t["id"]] else {})  # noqa: E731
    PAGE.write_text(json.dumps({"meta": meta, "parties": [[p, total[p], copied[p]] for p in sorted(total, key=lambda p: -total[p])],
                                "pairs": [[a, b, n, share.get(tuple(sorted((a, b))))] for (a, b), n in pair.most_common()],
                                "laws": sorted(laws.values(), key=lambda x: -x["copied"]), "traces": traces, "texts": [keep(t) for t in texts]},
                               ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(texts)} textos en {len(group_of)} enmiendas de {len(rows)}; {len(traces)} con el autor a la vista; {PAGE.stat().st_size / 1e6:.2f} MB")

    write_csv("enmiendas.csv", ["ley", "titulo_oficial", "legislatura", "boletin", "enmienda", "url", "firma", "tipo", "palabras_justificacion", "texto_repetido", "votacion"],
              [[names[i], r["law"], r["leg"], bulletin[i], r["n"], url(i), " + ".join(r["parties"]), r["kind"] or "", len(words(r["why"])), group_of.get(i, ""), voted[i]["id"] if i in voted else ""]
               for i, r in enumerate(rows)])
    write_csv("textos-repetidos.csv", ["texto", "ley", "partidos", "numero_de_partidos", "enmiendas", "palabras", "coincidencia_minima", "misma_propuesta", "justificacion", "url_primera"],
              [[t["id"], " / ".join(t["laws"]), "; ".join(t["parties"]), len(t["parties"]), "; ".join(f"{x[3]}/{x[1]} ({x[0]})" for x in t["in"]), t["words"], t["same"],
                "si" if t["text_too"] else "no", clip(rows[at[f"{t['in'][0][3]}/{t['in'][0][1]}"]]["why"], 220), t["in"][0][2]] for t in texts])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
