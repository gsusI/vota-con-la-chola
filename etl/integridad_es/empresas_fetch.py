#!/usr/bin/env python3
"""Downloads who owns whom among companies, for /empresas/ (one company in every official register).

    .venv-integridad/bin/python etl/integridad_es/empresas_fetch.py            # what is missing
    .venv-integridad/bin/python etl/integridad_es/empresas_fetch.py --refresh  # again, everything
    .venv-integridad/bin/python etl/integridad_es/empresas_fetch.py --check    # sha256 of what is on disk

Source: the Global LEI Index (GLEIF, CC0). Companies that trade in markets, borrow or bid abroad need an LEI code; the
registry keeps the tax number of the Spanish ones and the company that consolidates their accounts. The two files are
published three times a day. The large one (3.5 million companies, 500 MB) is read once and not kept: only the Spanish
companies and the ones that own them stay on disk, with the sha256 of the whole file in the manifest.

Two groups publish the list of companies they control in a document of their own (Vinci and Ferrovial), and the State holding (SEPI)
publishes its stakes in companies it does not control: those three documents are kept as they are.

Files, out of git, in etl/data/raw/integridad/empresas/:
  relaciones.csv.zip   as published: who consolidates whom
  espanolas.csv.gz     lei, nif, name, status and legal form of every company with a Spanish address or tax number
  matrices.csv.gz      lei, name and country of the owners of those
  listas/              vinci-sociedades.pdf, ferrovial-cuentas.pdf, sepi.html and their manifest.json
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import re
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/empresas"
LATEST = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; open-data-research)", "Accept-Encoding": "identity"}
NIF = re.compile(r"^(?:ES)?([A-HJNP-W]\d{7}[0-9A-J])$")
DIRECT, ULTIMATE = "IS_DIRECTLY_CONSOLIDATED_BY", "IS_ULTIMATELY_CONSOLIDATED_BY"
DOCS = {
    "vinci-sociedades.pdf": "https://www.vinci.com/sites/default/files/medias/file/2026/06/vinci-full-list-controlled-companies-2026-en.pdf",
    "ferrovial-cuentas.pdf": "https://static-iai.ferrovial.com/wp-content/uploads/sites/14/2026/05/14093919/estados-financieros-consolidados.pdf",
    "sepi.html": "https://www.sepi.es/es/sectores/empresas?title=All&tid=All&field_participacion_target_id=21",
}
FIELDS = ("lei", "nif", "nombre", "pais", "estado", "registro", "matriz_directa", "matriz_ultima")


def piece(url: str, start: int, end: int) -> requests.Response:
    for wait in (5, 20, 60, None):
        try:
            r = requests.get(url, headers=HEADERS | {"Range": f"bytes={start}-{end}"}, timeout=300)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if wait is None:
                raise
            time.sleep(wait)


def download(url: str, to, step: int = 4 << 20, workers: int = 4) -> tuple[str, int]:
    """In pieces, one connection each: the server slows down long downloads, and a cut costs one piece."""
    first = requests.head(url, headers=HEADERS, timeout=60)
    first.raise_for_status()
    total, tag = int(first.headers["Content-Length"]), first.headers.get("ETag")
    starts = range(0, total, step)
    sha = hashlib.sha256()
    with ThreadPoolExecutor(workers) as pool:
        for k, r in enumerate(pool.map(lambda s: piece(url, s, min(s + step, total) - 1), starts), 1):
            if r.headers.get("ETag") != tag or r.status_code != 206:
                raise RuntimeError(f"the file changed while it was being read: {url}")
            sha.update(r.content)
            to.write(r.content)
            if k % 10 == 0 or k == len(starts):
                print(f"{k} of {len(starts)} pieces", flush=True)
    to.flush()
    return sha.hexdigest(), total


def rows(path: Path):
    """The rows of the only CSV inside a zip."""
    with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", newline=""))


def tax_number(r: dict) -> str:
    """The Spanish tax number of a record: in its registration or among the other ids it was checked with."""
    ids = [r["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"], *(v for k, v in r.items() if v and k.endswith("ValidationAuthorityEntityID"))]
    for v in ids:
        if m := NIF.match(re.sub(r"[^A-Z0-9]", "", (v or "").upper())):
            return m[1]
    return ""


def write(path: Path, fields, data) -> int:
    n = 0
    with gzip.GzipFile(path, "wb", mtime=0) as g:
        t = io.TextIOWrapper(g, encoding="utf-8", newline="")
        w = csv.writer(t, lineterminator="\n")
        w.writerow(fields)
        for r in data:
            w.writerow(r)
            n += 1
        t.flush()
    return n


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    latest = requests.get(LATEST, headers=HEADERS, timeout=60).json()["data"]
    urls = {k: latest[k]["full_file"]["csv"] for k in ("rr", "lei2")}
    manifest = {"published": latest["publish_date"], "retrieved": now, "license": "CC0 1.0", "files": {}}
    kept = RAW / "relaciones.csv.zip"
    with kept.open("wb") as f:
        sha, size = download(urls["rr"]["url"], f)
    manifest["files"]["relaciones.csv.zip"] = {"url": urls["rr"]["url"], "sha256": sha, "bytes": size, "records": urls["rr"]["record_count"]}
    direct, top = {}, {}
    for r in rows(kept):
        if r["Relationship.RelationshipStatus"] != "ACTIVE":
            continue
        kind = r["Relationship.RelationshipType"]
        if kind in (DIRECT, ULTIMATE):
            (direct if kind == DIRECT else top)[r["Relationship.StartNode.NodeID"]] = r["Relationship.EndNode.NodeID"]
    owners = set(direct.values()) | set(top.values())
    print("relations", len(direct), len(top), "owners", len(owners), flush=True)
    mine, own = [], {}
    with tempfile.NamedTemporaryFile(suffix=".zip") as tmp:
        sha, size = download(urls["lei2"]["url"], tmp)
        print("companies file", size, sha, flush=True)
        for r in rows(Path(tmp.name)):
            lei, nif = r["LEI"], tax_number(r)
            country = r["Entity.LegalAddress.Country"]
            if country == "ES" or nif:
                mine.append((lei, nif, r["Entity.LegalName"], country, r["Entity.EntityStatus"], r["Registration.RegistrationStatus"], direct.get(lei, ""), top.get(lei, "")))
            if lei in owners:
                own[lei] = (lei, r["Entity.LegalName"], country)
    used = {x for r in mine for x in r[6:8] if x}
    # The owner of an owner: a Spanish company may only declare the first step
    for lei in list(used):
        while (lei := top.get(lei) or direct.get(lei) or "") and lei not in used:
            used.add(lei)
    up = [(*own[x], direct.get(x, ""), top.get(x, "")) for x in sorted(used) if x in own]
    n = {"espanolas.csv.gz": write(RAW / "espanolas.csv.gz", FIELDS, sorted(mine)), "matrices.csv.gz": write(RAW / "matrices.csv.gz", ("lei", "nombre", "pais", "matriz_directa", "matriz_ultima"), up)}
    for name, k in n.items():
        data = (RAW / name).read_bytes()
        manifest["files"][name] = {"from": urls["lei2"]["url"], "from_sha256": sha, "from_bytes": size, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "records": k}
    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v.get("records") for k, v in manifest["files"].items()}))


def documents(refresh: bool) -> None:
    """The three documents of DOCS, as published."""
    folder = RAW / "listas"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "manifest.json"
    man = json.loads(path.read_text()) if path.exists() else {}
    for name, url in DOCS.items():
        if name in man and not refresh:
            continue
        r = requests.get(url, headers=HEADERS, timeout=180)
        r.raise_for_status()
        (folder / name).write_bytes(r.content)
        man[name] = {"url": url, "retrieved": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "sha256": hashlib.sha256(r.content).hexdigest(), "bytes": len(r.content)}
        path.write_text(json.dumps(man, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        print(name, len(r.content), flush=True)


def check() -> int:
    manifest, docs = json.loads((RAW / "manifest.json").read_text())["files"], json.loads((RAW / "listas/manifest.json").read_text())
    bad = [k for k, v in {**manifest, **{f"listas/{k}": v for k, v in docs.items()}}.items() if hashlib.sha256((RAW / k).read_bytes()).hexdigest() != v["sha256"]]
    print("bad:", bad or "none")
    return 1 if bad else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.check:
        sys.exit(check())
    if a.refresh or not (RAW / "manifest.json").exists():
        fetch()
    documents(a.refresh)
