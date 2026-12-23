"""Downloads the official records behind /contratos-publicos/carteles/ and writes down where each file came from.

    .venv-integridad/bin/python etl/integridad_es/carteles_fetch.py [--group lista|expedientes|documentos|enlaces] [--force]

Files land in etl/data/raw/integridad/carteles/ (not versioned). `manifest.json` keeps url, sha256, size and retrieval
date of each one. A second run downloads only what is missing, so an interrupted crawl continues where it stopped.

    lista        result pages of the CNMC case search: every conduct case, regional case and follow-up case
    expedientes  the page of each of those cases (chronology, companies, links to decisions and rulings)
    documentos   the decisions, rulings and press notes of the cases chosen by carteles_cases.py
    enlaces      the other official pages in carteles_catalog.LINKS (laws, Treasury, regional registers and authorities)

Manners: a generic user agent; one request every few seconds to the CNMC search, which answers 429 when asked faster, and
three parallel requests at most for everything else. A host that refuses scripts is reported, never worked around.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import html
import json
import re
import sys
import threading
import time
import urllib.parse
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

RAW = ROOT / "etl/data/raw/integridad/carteles"
WORK = ROOT / "etl/data/derived/integridad/carteles"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
CNMC = "https://www.cnmc.es"
PROCEDURES = {"conductas": "Conductas", "ccaa": "Sancionadores CCAA", "vigilancia": "Vigilancia"}
PER_PAGE = 25
SEARCH_DELAY = 6.0                       # seconds between two requests to the search
TODAY = dt.datetime.now(dt.timezone.utc).date().isoformat()

_local = threading.local()
_lock = threading.Lock()


def session() -> requests.Session:
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update({"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9"})
    return _local.s


def get(url: str, tries: int = 6) -> requests.Response:
    for i in range(tries):
        try:
            r = session().get(url, timeout=90)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            if i == tries - 1 or (code and 400 <= code < 500 and code != 429):
                raise
            time.sleep(min(60, 5 * 2 ** i))
    raise AssertionError("unreachable")


class Manifest:
    """url, sha256, bytes and retrieval date of each file; saved as it grows, so a stopped run loses nothing."""

    def __init__(self) -> None:
        self.path = RAW / "manifest.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def save(self) -> None:
        with _lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(sorted(self.data.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            tmp.replace(self.path)

    def fetch(self, rel: str, url: str, force: bool = False) -> bytes | None:
        """The file, from disk when we already have it; None if the host says it does not exist."""
        path = RAW / rel
        if path.is_file() and not force:
            if rel not in self.data:
                self.note(rel, url, path.read_bytes())
            return path.read_bytes()
        try:
            body = get(url).content
        except requests.HTTPError as e:
            print(f"  {e}: {url}", file=sys.stderr)
            with _lock:
                self.data[rel] = {"url": url, "error": str(e)[:80], "retrieved": TODAY}
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        self.note(rel, url, body)
        return body

    def note(self, rel: str, url: str, body: bytes) -> None:
        with _lock:
            self.data[rel] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": TODAY}


def search_url(procedure: str, page: int) -> str:
    q = [("t", "expediente"), ("f[0]", "type:Expedientes"), ("f[1]", f"procedimiento:{procedure}"), ("items_per_page", PER_PAGE)] + ([("page", page)] if page else [])
    return f"{CNMC}/buscador?{urllib.parse.urlencode(q)}"


def clean(s: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


def results(text: str) -> tuple[int, list[dict]]:
    """(number of results, the cases on this page) of a search page."""
    flat = re.sub(r"(\|\s*)+", "|", html.unescape(re.sub(r"<[^>]+>", "|", text)))
    m = re.search(r"\|([\d.]+)\|resultado\(s\)", flat)
    out = []
    for block in re.split(r'<div class="row m-bott-20[^"]*views-row', text)[1:]:
        a = re.search(r'<a href="(/expedientes/[^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if a:
            state = re.search(r"field--name-title[^>]*>(.*?)</span>", block, re.S)
            day = re.search(r'datetime="(\d{4}-\d\d-\d\d)', block)
            kind = re.search(r'<p class="gey-3 hidden-xs">(.*?)</p>', block, re.S)
            out.append({"id": a[1].rsplit("/", 1)[1], "url": CNMC + a[1], "name": clean(a[2]), "state": clean(state[1]) if state else "", "date": day[1] if day else "", "kind": clean(kind[1]) if kind else ""})
    return int(m[1].replace(".", "")) if m else 0, out


def listing(man: Manifest, force: bool) -> None:
    cases: dict[str, dict] = {}
    for key, procedure in PROCEDURES.items():
        page, pages, total = 0, 1, 0
        while page < pages:
            rel = f"buscador/{key}-{page:03d}.html"
            fresh = force or not (RAW / rel).is_file()
            body = man.fetch(rel, search_url(procedure, page), force)
            total, rows = results((body or b"").decode("utf-8", "replace"))
            if not rows:
                raise SystemExit(f"{rel}: no results, the search changed")
            pages = -(-total // PER_PAGE)
            for r in rows:
                cases.setdefault(r["id"], {**r, "procedure": procedure})
            page += 1
            if fresh:
                man.save()
                time.sleep(SEARCH_DELAY)
        found = sum(c["procedure"] == procedure for c in cases.values())
        print(f"{procedure}: {found} cases of {total}", flush=True)
    (WORK / "lista.json").write_text(json.dumps(sorted(cases.values(), key=lambda c: c["id"]), ensure_ascii=False, indent=0), encoding="utf-8")


def many(man: Manifest, jobs: list[tuple[str, str]], force: bool) -> None:
    done = 0
    with cf.ThreadPoolExecutor(3) as ex:
        for _ in ex.map(lambda j: man.fetch(j[0], j[1], force), jobs):
            done += 1
            if done % 60 == 0:
                man.save()
                print(f"  {done} of {len(jobs)}", flush=True)
    man.save()


def case_pages(man: Manifest, force: bool) -> None:
    cases = json.loads((WORK / "lista.json").read_text(encoding="utf-8"))
    # Cases of the old court (TDC) end before 2007, under another law.
    many(man, [(f"expedientes/{c['id']}.html", c["url"]) for c in cases if "TDC" not in c["kind"]], force)


def documents(man: Manifest, force: bool) -> None:
    jobs = json.loads((WORK / "documentos.json").read_text(encoding="utf-8"))
    many(man, [(j["file"], j["url"]) for j in jobs], force)


def links(man: Manifest, force: bool) -> None:
    from etl.integridad_es.carteles_catalog import LINKS, POSTS
    many(man, [(f"enlaces/{name}", url) for name, url in LINKS.items()], force)
    for name, url in POSTS.items():
        path = RAW / "enlaces" / name
        if force or not path.is_file():
            r = session().post(url, json={}, timeout=60)
            r.raise_for_status()
            path.write_bytes(r.content)
            man.note(f"enlaces/{name}", url, r.content)


GROUPS = {"lista": listing, "expedientes": case_pages, "documentos": documents, "enlaces": links}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", choices=GROUPS, action="append")
    ap.add_argument("--force", action="store_true", help="download again what is already on disk")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    man = Manifest()
    for name in a.group or GROUPS:
        print(f"== {name}", flush=True)
        GROUPS[name](man, a.force)
        man.save()
    bad = [k for k, v in man.data.items() if "error" in v]
    print(f"{len(man.data)} files in the manifest, {len(bad)} not available")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
