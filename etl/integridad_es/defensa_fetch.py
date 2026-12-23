#!/usr/bin/env python3
"""Download what the State publishes about its interest-free loans for weapons and military satellites.

Two official places. The BOE: every royal decree that grants loans or repayable advances directly, found by title and
kept as XML. The national grants database (BDNS): the entry of each loan, the signed order attached to it, and the
list of awards the database shows for that entry and for each company. Also what other official bodies say about them:
the Treasury (cost of the debt), the Supreme Court, the Constitutional Court and the Court of Auditors.

Raw files go to etl/data/raw/integridad/defensa/ (not in git) with a manifest of url, sha256, size and day read.
Usage: python3 etl/integridad_es/defensa_fetch.py [--refresh]
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/defensa"
UA = "Mozilla/5.0 (compatible; open-data-research)"
BOE = "https://www.boe.es/buscar/boe.php?campo%5B0%5D=ORIS&dato%5B0%5D%5B1%5D=1&campo%5B1%5D=TITULOS&dato%5B1%5D={}&accion=Buscar&sort_field%5B0%5D=FPU&sort_order%5B0%5D=desc&page_hits=200"
XML = "https://www.boe.es/diario_boe/xml.php?id={}"
BDNS = "https://www.infosubvenciones.es/bdnstrans/api/"
TITLES = ("concesión directa préstamo", "concesión directa préstamos", "concesión directa anticipos reembolsables")      # the singular of the last one finds nothing
CALLS = ("concesión directa de un préstamo", "anticipo reembolsable en la forma de préstamo", "anticipo reembolsable", "programa especial de modernización", "anticipo en forma de préstamo",
         "Hisdesat", "Navantia", "Airbus", "Eurofighter", "Euromale", "Tigre MKIII", "Halcón")
WHO = "INDUSTRIA"                           # ministry that lends
LOAN = re.compile(r"(?i)pr[eé]stamo|anticipo")
OLDER = {"A28006104": "Airbus Defence and Space", "A78648110": "Airbus Helicopters España", "A83048363": "Hisdesat", "A28599033": "Indra Sistemas", "A84076397": "Navantia", "A15047863": "Uro",
         "A28093524": "Santa Bárbara Sistemas", "A79144267": "SAES", "B19455682": "Indra Sistemas Aéreos Autónomos"}
# What other official bodies say: file, address and words that must be in it.
NOTES = (
    ("notas/tesoro.html", "https://www.lamoncloa.gob.es/serviciosdeprensa/notasprensa/economia-comercio-empresa/Paginas/2026/211226-tesoro-demanda-estrategia.aspx", "3,05"),
    ("notas/supremo.html", "https://www.poderjudicial.es/cgpj/es/Poder-Judicial/Tribunal-Supremo/Noticias-Judiciales/El-Tribunal-Supremo-desestima-la-medida-cautelar-solicitada-por-Santa-Barbara-Sistemas-para-suspender-los-prestamos-de-3-000-millones-a-la-UTE-Indra-Escribano", "Santa B"),
    ("notas/pib.json", "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nama_10_gdp?format=JSON&geo=ES&unit=CP_MEUR&na_item=B1GQ&sinceTimePeriod=2018", "B1GQ"),
    ("boe/BOE-A-2016-7733.xml", XML.format("BOE-A-2016-7733"), "<texto"),            # Constitutional Court, 126/2016
    ("boe/BOE-A-2016-10667.xml", XML.format("BOE-A-2016-10667"), "<texto"),          # Constitutional Court, 169/2016
    ("boe/BOE-A-2017-7190.xml", XML.format("BOE-A-2017-7190"), "<texto"),            # Court of Auditors, report 1.155
    ("boe/BOE-A-2019-4671.xml", XML.format("BOE-A-2019-4671"), "<texto"),            # rules of the grants database
)
PAUSE = 0.6


class Store:
    def __init__(self, refresh: bool):
        self.refresh = refresh
        self.path = RAW / "manifest.json"
        self.files = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}

    def get(self, rel: str, url: str, fresh: bool = False, check=None) -> bytes:
        """The file, from disk or from the network. An answer that `check` refuses is an error, never kept as data."""
        path = RAW / rel
        if path.exists() and rel in self.files and not (self.refresh or fresh):
            return path.read_bytes()
        for turn in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120) as r:
                    body = r.read()
                if check and not check(body):
                    raise OSError(f"unexpected answer: {body[:80]!r}")
                break
            except OSError as e:
                if turn == 3:
                    raise SystemExit(f"defensa_fetch: {url}: {e}")
                time.sleep(4 * (turn + 1))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        self.files[rel] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "leido": datetime.date.today().isoformat()}
        self.path.write_text(json.dumps(self.files, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        time.sleep(PAUSE)
        return body


def titles(page: str) -> dict[str, str]:
    """BOE id -> title, from a page of search results."""
    out = {}
    for m in re.finditer(r'(?s)<li class="resultado-busqueda">(.*?)</li>', page):
        text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m[1]))).strip()
        ref = re.search(r"BOE-A-\d{4}-\d+", text) or re.search(r"BOE-A-\d{4}-\d+", m[1])
        if ref:
            out[ref[0]] = text
    return out


def decrees(st: Store) -> list[str]:
    found: dict[str, str] = {}
    for k, q in enumerate(TITLES):
        page = st.get(f"boe/busqueda-{k + 1}.html", BOE.format(urllib.parse.quote_plus(q)), fresh=True, check=lambda b: b"resultado-busqueda" in b).decode("utf-8", "replace")
        n = re.search(r"Resultados \d+ a (\d+) de (\d+)", page)
        if not n or n[1] != n[2]:
            raise SystemExit(f"defensa_fetch: the BOE did not return every result for {q!r}")
        found |= titles(page)
    for ref in sorted(found):
        st.get(f"boe/{ref}.xml", XML.format(ref), check=lambda b: b"<texto" in b)
    return sorted(found)


def is_json(body: bytes) -> bool:
    try:
        json.loads(body)
        return True
    except ValueError:
        return False


def calls(st: Store) -> list[str]:
    found: dict[str, dict] = {}
    for k, q in enumerate(CALLS):
        page = 0
        while True:
            d = json.loads(st.get(f"bdns/busqueda-{k + 1}-{page}.json", f"{BDNS}convocatorias/busqueda?vpd=GE&descripcion={urllib.parse.quote(q)}&descripcionTipoBusqueda=1&page={page}&pageSize=50&order=fechaRecepcion&direccion=desc", fresh=True, check=is_json))
            found |= {r["numeroConvocatoria"]: r for r in d["content"] if WHO in (r.get("nivel2") or "") and LOAN.search(r["descripcion"])}
            page += 1
            if page >= d.get("totalPages", 1):
                break
            if page > 12:
                raise SystemExit(f"defensa_fetch: too many calls for {q!r}")
    for n in sorted(found):
        d = json.loads(st.get(f"bdns/{n}.json", f"{BDNS}convocatorias?vpd=GE&numConv={n}", check=is_json))
        st.get(f"bdns/{n}-concesiones.json", f"{BDNS}concesiones/busqueda?vpd=GE&numeroConvocatoria={n}&page=0&pageSize=50", fresh=True, check=is_json)
        for doc in d.get("documentos") or []:
            st.get(f"bdns/{n}-{doc['id']}.pdf", f"{BDNS}convocatorias/documentos?idDocumento={doc['id']}", check=lambda b: b[:4] == b"%PDF")
    return sorted(found)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true", help="download again what is already on disk")
    st = Store(ap.parse_args().refresh)
    refs, nums = decrees(st), calls(st)
    for nif in OLDER:
        st.get(f"bdns/empresa-{nif}.json", f"{BDNS}concesiones/busqueda?vpd=GE&nifCif={nif}&page=0&pageSize=10000&order=codConcesion&direccion=asc", fresh=True, check=is_json)
    for rel, url, words in NOTES:
        st.get(rel, url, check=lambda b, w=words: w.encode() in b)
    print(f"defensa_fetch: {len(refs)} decrees, {len(nums)} entries of the grants database, {len(st.files)} files")


if __name__ == "__main__":
    sys.exit(main())
