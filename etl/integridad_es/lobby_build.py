"""Builds everything the lobbies pages and downloads need from the raw files.

    .venv-integridad/bin/python etl/integridad_es/lobby_build.py [--muestra 100]

Writes ui/site/radar/data/lobbies.json and lobbies_fichas.json (what the pages read) and the open tables in
ui/site/public/datos/lobbies/. It stops if a raw file is missing, differs from the manifest of lobby_fetch.py or lacks
something the pages say (a sentence of the decree, a reviewed organisation...), and if a file goes over its size limit.

`--muestra N` writes nothing: it prints N random meetings with the subjects assigned to each, to check the rules of
lobby_temas.py by hand. Subjects are free text and may name private people: they are never published.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from etl.integridad_es import lobby_catalunya, lobby_europa, lobby_mapa, lobby_temas  # noqa: E402

RAW = Path("etl/data/raw/integridad/lobby")
DATA = Path("ui/site/radar/data")
OPEN = Path("ui/site/public/datos/lobbies")
TOWNS = Path("ui/site/public/datos/municipios/municipios.csv")
LIMIT_JSON, LIMIT_CSV = 2_000_000, 8_000_000


def check_raw() -> str:
    """Every raw file is the one in the manifest. Returns the retrieval date of the Catalan agenda."""
    man = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    for name, m in man.items():
        p = RAW / name
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != m["sha256"]:
            raise SystemExit(f"{name}: missing or different from the manifest, run lobby_fetch.py")
    return man["gencat_agenda.csv"]["retrieved"][:10]


def write_csv(path: Path, header: list[str], rows: list[list]) -> int:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    b = out.getvalue().encode("utf-8")
    if len(b) > LIMIT_CSV:
        raise SystemExit(f"{path.name}: {len(b)} bytes, over the limit")
    path.write_bytes(b)
    return len(b)


def write_json(path: Path, data) -> int:
    b = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(b) > LIMIT_JSON:
        raise SystemExit(f"{path.name}: {len(b)} bytes, over the limit")
    path.write_bytes(b)
    return len(b)


def sample(n: int) -> None:
    a = lobby_catalunya.Agenda()
    for r in random.sample([r for r in a.rows if r["group"] and r["meeting"]], n):
        print(r["day"], "|", ", ".join(lobby_temas.LABEL[t] for t in sorted(r["topics"])) or ("(no dice nada)" if r["empty"] else "-"), "|", " ".join(r["tema"].split())[:220])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", type=int, default=0)
    args = ap.parse_args()
    if args.muestra:
        return sample(args.muestra)
    t = time.time()
    with ProcessPoolExecutor(3) as ex:
        until = ex.submit(check_raw)
        eu = ex.submit(lobby_europa.build)
        cat = ex.submit(lobby_catalunya.build, until.result())
        (eu_data, eu_tables, same), (c, tables) = eu.result(), cat.result()
    by_nif: dict[str, dict] = {}
    for key, (name, nifs, n, slug) in c["lookup"].items():
        for nif in nifs:
            if n > by_nif.get(nif, {"reu": 0})["reu"]:
                by_nif[nif] = {"n": name, "reu": n, "slug": slug}
    with TOWNS.open(encoding="utf-8", newline="") as fh:
        madrid = next(int(r["habitantes_2026"]) for r in csv.DictReader(fh) if r["ine"] == "28079")
    map_data, map_tables, elsewhere = lobby_mapa.build(by_nif, c["cat"]["years"], madrid)
    for f in c["cards"]:
        f["otros"] = {k: v for k, v in {
            "gva": sum(elsewhere["gva"][n]["reu"] for n in f["nif"] if n in elsewhere["gva"]), "madrid": sum(elsewhere["madrid"][n]["reu"] for n in f["nif"] if n in elsewhere["madrid"]),
            "ue": {k: same[f["k"]][k] for k in ("id", "reu", "acr", "coste")} if f["k"] in same else None}.items() if v}
    tables |= eu_tables | map_tables
    tables["perceptores-sin-reuniones.csv"] = (["organizacion", "subvenciones_2023_2025_eur", "contratos_2023_2025_eur", "principal_objeto_de_los_contratos"], c["cat"]["dinero"]["dinero_sin_reuniones"])
    for d in (DATA, OPEN):
        d.mkdir(parents=True, exist_ok=True)
    man = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    meta = {"descargado": until.result(), "ficheros": {k: {"url": m["url"], "fecha": m["retrieved"][:10]} for k, m in man.items()}, "csv": {}}
    for name, (header, rows) in sorted(tables.items()):
        meta["csv"][name] = [len(rows), write_csv(OPEN / name, header, rows)]
        print(f"{name}: {len(rows)} rows, {meta['csv'][name][1]:,} bytes")
    print("lobbies.json", f"{write_json(DATA / 'lobbies.json', {'meta': meta, 'cat': c['cat'], 'ue': eu_data, 'mapa': map_data}):,}", "| lobbies_fichas.json", f"{write_json(DATA / 'lobbies_fichas.json', c['cards']):,}", f"| {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
