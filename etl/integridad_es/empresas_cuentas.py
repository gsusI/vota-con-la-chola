#!/usr/bin/env python3
"""Which companies belong to a listed group: the list of subsidiaries of its consolidated accounts, for /empresas/.

    .venv-integridad/bin/python etl/integridad_es/empresas_cuentas.py            # what is missing
    .venv-integridad/bin/python etl/integridad_es/empresas_cuentas.py --refresh  # again, everything
    .venv-integridad/bin/python etl/integridad_es/empresas_cuentas.py --check    # sha256 of what is on disk

Source: the register of yearly financial reports of the stock market regulator (CNMV). A company that trades in the
market files there its consolidated accounts, audited, with the name of every company it controls. The register gives
no list: it is inside the notes, as text, and only the text stays on disk (nine tenths of a report are pictures and fonts).
The server closes every download at 60 seconds: of the longest reports only the first part arrives, and the manifest says how much.
Each report is offered as a ZIP and as a page; the page is read too when the ZIP came cut, and the longer text is kept.

Files, out of git, in etl/data/raw/integridad/empresas/cuentas/: <tax number>.txt.gz and manifest.json.
"""
from __future__ import annotations

import argparse
import codecs
import datetime as dt
import gzip
import hashlib
import html
import json
import re
import struct
import sys
import time
import zlib
from collections.abc import Iterable, Iterator
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/empresas/cuentas"
LISTING = "https://www.cnmv.es/portal/Consultas/IFA/ListadoIFA.aspx?id=0&nif={}"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; open-data-research)"}
# The listed parents of GROUPS (empresas_grupos.py), by tax number as the register writes it.
ISSUERS = """A-28004885 A08001851 A-28037224 A-28013811 A-48010573 A-48027056 A28015865 A-28599033 A20001020 A-28430882 A58389123 A-36046993 A08015497 A78374725 A-28023430 A-48010615 A64907306 A08055741
    A84453075 A-78003662 A-28294726 A08663619 A08000143 A39000013 A48265169""".split()


def listing(nif: str) -> dict:
    """The newest consolidated accounts of a company in the register."""
    r = requests.get(LISTING.format(nif), headers=HEADERS, timeout=90)
    r.raise_for_status()
    for row in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", r.text):
        cells = [re.sub(r"\s+", " ", html.unescape(re.sub("<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", row)]
        links = {re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", m[2])).strip(): html.unescape(m[1]) for m in re.finditer(r'(?s)<a[^>]*href="([^"]*verdocumento[^"]*)"[^>]*>(.*?)</a>', row)}
        if len(cells) > 3 and re.fullmatch(r"\d\d/\d\d/\d{4}", cells[1]) and "Consolidada" in links and "" in links:
            day = lambda v: "-".join(reversed(v.split("/")))  # noqa: E731
            return {"registro": cells[0], "cierre": day(cells[1]), "publicado": day(cells[2]), "auditor": cells[3], "zip": links[""], "pagina": links["Consolidada"]}   # the link to the ZIP is a picture
    raise RuntimeError(f"no consolidated accounts for {nif}")


class Pieces:
    """What the server sends before it closes the connection, and the sha256 and size of it."""

    def __init__(self, r: requests.Response):
        self.r, self.sha, self.size = r, hashlib.sha256(), 0

    def __iter__(self) -> Iterator[bytes]:
        try:
            for chunk in self.r.iter_content(1 << 16):
                self.sha.update(chunk)
                self.size += len(chunk)
                yield chunk
        except requests.RequestException:
            return


HEADER = re.compile(rb"PK(?:\x03\x04|\x01\x02)")               # of a file inside the ZIP, and of the index at its end


def report(chunks: Iterable[bytes]) -> Iterator[bytes]:
    """The report inside a ZIP that may arrive cut: its files come one after another, each one behind its own header."""
    it, keep = iter(chunks), b""
    while True:
        while not (m := HEADER.search(keep)) or len(keep) < m.start() + 30 or len(keep) < m.start() + 30 + sum(struct.unpack("<HH", keep[m.start() + 26:m.start() + 30])):
            more = next(it, None)
            if more is None:
                return
            keep += more
        keep = keep[m.start():]                                  # up to 24 bytes with the sizes of the file before may come first
        if keep[:4] != b"PK\x03\x04":
            return
        flags, method, size, name_len, extra = struct.unpack("<HH8xI4xHH", keep[6:30])
        wanted, keep = keep[30:30 + name_len].decode("utf-8", "replace").endswith((".xhtml", ".html")), keep[30 + name_len + extra:]
        if method == 0 and not wanted:                           # a folder, or a small file with no compression
            size = 0 if flags & 8 else size                      # its size comes behind it: the next header tells
            while len(keep) < size:
                more = next(it, None)
                if more is None:
                    return
                keep += more
            keep = keep[size:]
            continue
        if method != 8:
            raise RuntimeError(f"unexpected ZIP: method {method}, flags {flags}")
        unpack = zlib.decompressobj(-15)
        while not unpack.eof:
            keep = keep or next(it, b"")
            if not keep:
                return
            data, keep = unpack.decompress(keep), unpack.unused_data
            if wanted:
                yield data
        if wanted:
            return


def text(chunks: Iterable[bytes]) -> str:
    """The words of an XHTML report, without keeping its pictures in memory."""
    keep, out, inside = "", [], False
    decode = codecs.getincrementaldecoder("utf-8")("replace")
    for chunk in chunks:
        keep += decode.decode(chunk)
        while True:
            if inside:                                       # in the middle of a picture or a font: drop up to its closing quote
                m = re.search(r"[^A-Za-z0-9+/=\s]", keep)
                if not m:
                    keep = ""
                    break
                keep, inside = keep[m.start():], False
            m = re.search(r"data:[a-zA-Z0-9/+.-]+;base64,", keep)
            if m:
                out.append(keep[:m.start()])
                keep, inside = keep[m.end():], True
                continue
            out.append(keep[:-200])                          # the start of a picture may be cut between two pieces
            keep = keep[-200:]
            break
    out.append(keep)
    x = "".join(out)
    x = re.sub(r"(?s)<(style|script|ix:header)[^>]*>.*?</\1>", " ", x)
    x = re.sub(r"</?(span|a|b|i|sup|sub|ix:[a-zA-Z]+)\b[^>]*>", "", x)      # a word may be cut in several pieces: no space between them
    return re.sub(r"[ \t\r\f\v\u00a0]+", " ", re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "\n", x))))


def fetch(refresh: bool) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "manifest.json"
    man = json.loads(path.read_text()) if path.exists() else {}
    for nif in ISSUERS:
        key = nif.replace("-", "")
        if key in man and not refresh:
            continue
        try:
            d, best = listing(nif), None
            for form in ("zip", "pagina"):
                with requests.get(d[form], headers=HEADERS, timeout=300, stream=True) as r:
                    r.raise_for_status()
                    got = Pieces(r)
                    words = text(report(got) if form == "zip" else got)
                    seen = {"forma": form, "sha256_leido": got.sha.hexdigest(), "bytes_leidos": got.size, "bytes_total": int(r.headers.get("Content-Length") or 0)}
                if not best or len(words) > len(best[0]):
                    best = words, seen
                if seen["bytes_leidos"] == seen["bytes_total"]:
                    break
        except (requests.RequestException, RuntimeError, zlib.error) as e:
            print(key, "FAILED", str(e)[:160], flush=True)
            continue
        data = gzip.compress(best[0].encode(), mtime=0)
        (RAW / f"{key}.txt.gz").write_bytes(data)
        man[key] = {**{k: d[k] for k in ("registro", "cierre", "publicado", "auditor")}, "ficha": LISTING.format(nif), "leido": dt.date.today().isoformat(), **best[1], "sha256": hashlib.sha256(data).hexdigest()}
        path.write_text(json.dumps(man, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
        print(key, d["cierre"], best[1]["forma"], best[1]["bytes_leidos"], "of", best[1]["bytes_total"], len(best[0]), flush=True)
        time.sleep(1)


def check() -> int:
    man = json.loads((RAW / "manifest.json").read_text())
    bad = [k for k, v in man.items() if hashlib.sha256((RAW / f"{k}.txt.gz").read_bytes()).hexdigest() != v["sha256"]]
    print(len(man), "files; bad:", bad or "none")
    return 1 if bad else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.check:
        sys.exit(check())
    fetch(a.refresh)
