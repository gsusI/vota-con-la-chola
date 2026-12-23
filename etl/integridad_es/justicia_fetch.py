"""Downloads the official records behind /corrupcion/ and writes down where each file came from.

    .venv-integridad/bin/python etl/integridad_es/justicia_fetch.py [--group cgpj|boe|ine|...] [--force]

Files land in etl/data/raw/integridad/justicia/ (not versioned). `manifest.json` keeps url, sha256, size and retrieval
date of each one. A second run downloads only what is missing, so an interrupted crawl continues where it stopped.
Several groups can run at the same time in separate processes: every save merges with what is on disk.

Manners: a generic user agent, one request every 5 seconds to poderjudicial.es (its robots.txt asks for it), four
parallel requests at most to boe.es, and no request at all for the documents that boe.es excludes in its robots.txt.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import fcntl
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

import requests

RAW = Path("etl/data/raw/integridad/justicia")
UA = "Mozilla/5.0 (compatible; open-data-research)"
CGPJ = "https://www.poderjudicial.es"
REPO = CGPJ + "/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion"
BOE = "https://www.boe.es"
LAST = (2026, 3)                          # last quarter published by the CGPJ
DELAY = {"www.poderjudicial.es": 5.0}     # seconds between two requests to the same host
TODAY = dt.datetime.now(dt.timezone.utc).date().isoformat()

_local = threading.local()
_locks: dict[str, threading.Lock] = {}
_last: dict[str, float] = {}


def session() -> requests.Session:
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update({"User-Agent": UA, "Accept-Language": "es-ES,es;q=0.9,en;q=0.5"})
    return _local.s


def get(url: str, tries: int = 4, **kw) -> requests.Response:
    host = urllib.parse.urlsplit(url).netloc
    wait = DELAY.get(host, 0)
    for i in range(tries):
        if wait:
            with _locks.setdefault(host, threading.Lock()):
                time.sleep(max(0.0, _last.get(host, 0) + wait - time.monotonic()))
                _last[host] = time.monotonic()
        try:
            r = session().get(url, timeout=60, **kw)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            if i == tries - 1 or (code and 400 <= code < 500 and code != 429):
                raise
            time.sleep(3 * 2 ** i)
    raise AssertionError("unreachable")


class Manifest:
    def __init__(self) -> None:
        self.path = RAW / "manifest.json"
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.mine: dict[str, dict] = {}
        self.lock = threading.Lock()
        self.failed: list[str] = []

    def add(self, name: str, url: str, body: bytes, retrieved: str = TODAY, **extra) -> None:
        """Records one file. Another process may be writing the same manifest, so what is on disk is read again first."""
        with self.lock, (RAW / ".manifest.lock").open("w") as gate:
            fcntl.flock(gate, fcntl.LOCK_EX)
            self.mine[name] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": retrieved} | extra
            disk = json.loads(self.path.read_text()) if self.path.exists() else {}
            self.data = dict(sorted((disk | self.mine).items()))
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1) + "\n")
            tmp.replace(self.path)

    def fetch(self, name: str, url: str, *, magic: bytes | None = None, must: str = "", force: bool = False, params: dict | None = None,
              verify: bool = True, **extra) -> bytes | None:
        """Downloads `url` to RAW/name unless it is already there. A file on disk without a record gets one, dated by the file itself."""
        path = RAW / name
        if path.exists() and not force:
            body = path.read_bytes()
            if name not in self.data:
                full_url = requests.Request("GET", url, params=params).prepare().url
                self.add(name, full_url, body, dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc).date().isoformat(), **extra)
            return body
        try:
            r = get(url, params=params, verify=verify)
            body = r.content
            if magic and not body.startswith(magic):
                raise ValueError(f"unexpected content {body[:24]!r}")
            if must and must not in r.text:
                raise ValueError(f"expected text not found: {must!r}")
        except Exception as e:  # noqa: BLE001 - listed at the end; the run continues with the rest
            self.failed.append(f"{name}: {e} <- {url}")
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        self.add(name, r.url, body, **extra)
        return body


# --- CGPJ repository of corruption proceedings ------------------------------------------------------------------------

def quarters() -> list[tuple[int, int]]:
    return [(y, q) for y in range(2015, LAST[0] + 1) for q in (1, 2, 3, 4) if (2015, 3) <= (y, q) <= LAST]


def cgpj(m: Manifest, force: bool) -> None:
    m.fetch("cgpj/informacion_general.html", REPO + "/Informacion--general/", must="Se consideran delitos relacionados")
    periods = [(f"{y}T{q}", y, q) for y, q in quarters()] + [(f"{y}A", y, 0) for y in range(2016, LAST[0])]
    for label, y, q in sorted(periods, reverse=True):
        for short, fmt, kind in (("rn", 1, "RN"), ("ccaa", 4, "CCAA")):
            m.fetch(f"cgpj/{short}_{label}.html", f"{REPO}/ch.Consulta-de-datos.formato{fmt}/?anio={y}&trimestre={q}&tipo={kind}",
                    must="PROCEDIMIENTOS ABIERTOS", force=force)
        print(f"cgpj {label}", flush=True)


def links(body: bytes, pattern: str) -> list[tuple[str, str]]:
    text = body.decode("utf-8", "replace")
    out = []
    for h, label in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', text, flags=re.S):
        h = html.unescape(h)
        if re.search(pattern, h):
            out.append((h, re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", label))).strip()))
    return out


def full(href: str) -> str:
    return CGPJ + urllib.parse.quote(urllib.parse.unquote(href), safe="/") if href.startswith("/") else href


QNAMES = {"primer": 1, "segundo": 2, "tercer": 3, "cuarto": 4}


def cgpj_files(m: Manifest, force: bool) -> None:
    """Final convictions (one PDF per quarter), prison population, and the reusable workbooks used as a cross-check."""
    base = REPO + "/Poblacion-reclusa-y-condenas-por-procesos-corrupcion/"
    body = m.fetch("cgpj/condenas_firmes.html", base + "Condenas-por-sentencia-firme", force=force)
    for h, label in links(body or b"", r"/stfls/.*\.pdf"):
        q = re.search(r"(primer|segundo|tercer|cuarto) trimestre de (\d{4})", label, re.I)
        if q:
            m.fetch(f"cgpj/condenas_firmes/{q[2]}T{QNAMES[q[1].lower()]}.pdf", full(h), magic=b"%PDF", force=force)
    body = m.fetch("cgpj/poblacion_reclusa.html", base + "Poblacion-reclusa-por-delitos-relacionados-con-la-corrupcion", force=force)
    for h, _ in links(body or b"", r"/stfls/.*\.pdf"):
        name = re.sub(r"[^A-Za-z0-9]+", "_", urllib.parse.unquote(h).rsplit("/", 1)[1][:-4].encode("ascii", "ignore").decode()).strip("_").lower()
        m.fetch(f"cgpj/poblacion_reclusa/{name}.pdf", full(h), magic=b"%PDF", force=force)


def cgpj_xlsx(m: Manifest, force: bool) -> None:
    """Workbooks since 2022, used only to check the figures read from the web pages (one request every five seconds)."""
    for y in range(LAST[0], 2021, -1):
        body = m.fetch(f"cgpj/ficheros_{y}.html", f"{REPO}/Ficheros-reutilizables/?filtroAnio={y}&filtroPeriodo=", force=force)
        for h, label in links(body or b"", r"Ficheros-reutilizables/Datos-"):
            slug = h.rstrip("/").rsplit("/", 1)[1]
            page = m.fetch(f"cgpj/ficheros/{slug}.html", full(h), force=force)
            for f, _ in links(page or b"", r"/stfls/.*\.xlsx?$"):
                m.fetch(f"cgpj/ficheros/{slug}{Path(f).suffix.lower()}", full(f), force=force)
        print(f"cgpj xlsx {y}", flush=True)


# --- BOE: pardons -----------------------------------------------------------------------------------------------------

def boe_query(word: str, first: str, last: str, text: str = "") -> dict:
    p = {"campo[1]": "TITULOS", "dato[1]": word, "operador[1]": "and", "campo[6]": "FPU", "dato[6][0]": first, "dato[6][1]": last,
         "page_hits": "2000", "sort_field[0]": "FPU", "sort_order[0]": "asc", "accion": "Buscar"}
    if text:
        p |= {"campo[2]": "DOC", "dato[2]": text, "operador[2]": "and"}
    return p


def boe_lists(m: Manifest, force: bool) -> dict[str, dict]:
    """Every document whose title says «indulta» or «indulto», year by year, from the official search page."""
    found: dict[str, dict] = {}
    for y in range(1996, LAST[0] + 1):
        for word in ("indulta", "indulto"):
            body = m.fetch(f"boe/listado_{word}_{y}.html", BOE + "/buscar/boe.php", params=boe_query(word, f"{y}-01-01", f"{y}-12-31"),
                           must="Resultados", force=force and y == LAST[0])
            for it in parse_results((body or b"").decode("utf-8", "replace")):
                found.setdefault(it["id"], it | {"year": y})
    return found


def parse_results(page: str) -> list[dict]:
    clean = lambda v: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", v))).strip()  # noqa: E731
    out = []
    for li in page.split('<li class="resultado-busqueda">')[1:]:
        ident = re.search(r"id=(BOE-[A-Z]-\d{4}-\d+)", li)
        dep = re.search(r'<p class="linea-dem">(.*?)</p>', li, flags=re.S)
        pub = re.search(r'<p class="linea-pub">.*?de (\d\d)/(\d\d)/(\d{4})(.*?)</p>', li, flags=re.S)
        title = re.search(r"<p>(.*?)</p>", li, flags=re.S)
        if ident and title:
            out.append({"id": ident[1], "titulo": clean(title[1]), "departamento": clean(dep[1]) if dep else "",
                        "publicado": f"{pub[3]}-{pub[2]}-{pub[1]}" if pub else "", "seccion": clean(pub[4]).lstrip("- ") if pub else ""})
    return out


def robots_excluded(body: bytes) -> set[str]:
    return set(re.findall(r"BOE-[A-Z]-\d{4}-\d+", body.decode("utf-8", "replace")))


def boe_text(ident: str) -> dict:
    url = f"{BOE}/diario_boe/txt.php?id={ident}"
    r = get(url)
    page = r.text
    m = re.search(r'<div id="textoxslt">(.*?)</div>\s*(?:<!--|<div|</div)', page, flags=re.S)
    if not m:
        raise ValueError("no text block")
    paras = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p))).strip() for p in re.findall(r"<(?:p|h\d)\b[^>]*>(.*?)</(?:p|h\d)>", m[1], flags=re.S)]
    dep = re.search(r"<dt>Departamento:</dt>\s*<dd>(.*?)</dd>", page, flags=re.S)
    pub = re.search(r"«BOE» núm\. \d+, de (\d+) de (\w+) de (\d{4})", html.unescape(re.sub(r"<[^>]+>", "", page)))
    title = re.search(r'<h3 class="documento-tit">(.*?)</h3>', page, flags=re.S)
    clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()  # noqa: E731
    months = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    return {"id": ident, "url": url, "sha256": hashlib.sha256(r.content).hexdigest(), "bytes": len(r.content), "retrieved": TODAY,
            "titulo": clean(title[1]) if title else "", "departamento": clean(dep[1]) if dep else "",
            "publicado": f"{pub[3]}-{months.index(pub[2].lower()) + 1:02d}-{int(pub[1]):02d}" if pub else "",
            "texto": "\n".join(p for p in paras if p)}


def boe(m: Manifest, force: bool) -> None:
    excluded = robots_excluded(m.fetch("boe/robots.txt", BOE + "/robots.txt", must="Disallow", force=force) or b"")
    found = boe_lists(m, force)
    (RAW / "boe").mkdir(parents=True, exist_ok=True)
    (RAW / "boe/listado.json").write_text(json.dumps({"excluidos_robots": sorted(excluded & set(found)), "documentos": found}, ensure_ascii=False, indent=0))
    path = RAW / "boe/textos.jsonl"
    if path.exists() and (body := path.read_bytes()) and not body.endswith(b"\n"):  # a killed run can leave half a line
        path.write_bytes(body[:body.rfind(b"\n") + 1])
    done = {json.loads(line)["id"] for line in path.open(encoding="utf-8")} if path.exists() else set()
    todo = [i for i in found if i not in done and i not in excluded and i.startswith("BOE-A-")]
    print(f"boe: {len(found)} documents listed, {len(excluded & set(found))} excluded by robots.txt, {len(done)} already here, {len(todo)} to fetch", flush=True)
    lock, n = threading.Lock(), 0
    with path.open("a", encoding="utf-8") as f, cf.ThreadPoolExecutor(4) as pool:
        for fut in cf.as_completed([pool.submit(boe_text, i) for i in todo]):
            try:
                rec = fut.result()
            except Exception as e:  # noqa: BLE001
                m.failed.append(f"boe text: {e}")
                continue
            with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n += 1
                if n % 250 == 0:
                    f.flush()
                    print(f"boe: {n}/{len(todo)}", flush=True)
    if todo or "boe/textos.jsonl" not in m.data:
        m.add("boe/textos.jsonl", BOE + "/diario_boe/txt.php?id={id}", path.read_bytes(), note="one line per decree, each with its own url, sha256 and date")


def boe_days(m: Manifest, force: bool) -> None:
    """The search page misses about 2 % of the decrees. The official daily summaries (open data API) are complete, so every
    issue since 1996 is read (Monday to Saturday, plus any Sunday with a known pardon) and what the search did not show is
    added to the texts. Four requests at a time; about half an hour the first time, and it continues where it stopped."""
    docs = json.loads((RAW / "boe/listado.json").read_text())["documentos"]
    known = {d["publicado"] for d in docs.values() if d["publicado"] and d["id"].startswith("BOE-A-")}
    first = dt.date(1996, 1, 1)
    every = (first + dt.timedelta(n) for n in range((dt.date.fromisoformat(TODAY) - first).days))
    days = sorted(known | {d.isoformat() for d in every if d.weekday() < 6})
    path = RAW / "boe/sumarios.jsonl"
    if path.exists() and (body := path.read_bytes()) and not body.endswith(b"\n"):
        path.write_bytes(body[:body.rfind(b"\n") + 1])
    done = {json.loads(line)["dia"] for line in path.open(encoding="utf-8")} if path.exists() else set()
    todo = [d for d in days if d not in done]
    print(f"boe summaries: {len(days)} days, {len(todo)} to fetch", flush=True)

    def one(day: str) -> dict:
        url = f"{BOE}/datosabiertos/api/boe/sumario/{day.replace('-', '')}"
        found: dict[str, str] = {}
        try:
            r = get(url, headers={"Accept": "application/json"})
        except requests.HTTPError as e:
            if getattr(e.response, "status_code", None) == 404:  # no issue that day
                return {"dia": day, "url": url, "sha256": "", "retrieved": TODAY, "indultos": {}}
            # For six days of 1999 and 2000 the API always answers 500; the web index of the same issue works.
            url = f"{BOE}/boe/dias/{day.replace('-', '/')}/"
            r = get(url)
            for li in re.findall(r'(?s)<li class="dispo">(.*?)</li>\s*(?=<li class="dispo">|</ul>|<h\d)', r.text):
                title, ident = re.search(r"(?s)<p>(.*?)</p>", li), re.search(r"BOE-A-\d{4}-\d+", li)
                if title and ident and re.search("indult", title[1], re.I):
                    found[ident[0]] = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title[1]))).strip()
            return {"dia": day, "url": url, "sha256": hashlib.sha256(r.content).hexdigest(), "retrieved": TODAY, "indultos": found}

        def walk(o) -> None:
            if isinstance(o, dict):
                if "identificador" in o and re.search("indult", o.get("titulo") or "", re.I):
                    found[o["identificador"]] = o["titulo"]
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(r.json())
        return {"dia": day, "url": url, "sha256": hashlib.sha256(r.content).hexdigest(), "retrieved": TODAY, "indultos": found}

    n = 0
    with path.open("a", encoding="utf-8") as f, cf.ThreadPoolExecutor(4) as pool:
        for fut in cf.as_completed([pool.submit(one, d) for d in todo]):
            try:
                f.write(json.dumps(fut.result(), ensure_ascii=False) + "\n")
            except Exception as e:  # noqa: BLE001
                m.failed.append(f"boe summary: {e}")
                continue
            n += 1
            if n % 100 == 0:
                f.flush()
                print(f"boe summaries: {n}/{len(todo)}", flush=True)
    m.add("boe/sumarios.jsonl", BOE + "/datosabiertos/api/boe/sumario/{AAAAMMDD}", path.read_bytes(), note="one line per day, only the titles about pardons")
    listed = {i for line in path.open(encoding="utf-8") for i in json.loads(line)["indultos"] if i.startswith("BOE-A-")}
    texts = RAW / "boe/textos.jsonl"
    have = {json.loads(line)["id"] for line in texts.open(encoding="utf-8")}
    extra = sorted(listed - have)
    print(f"boe summaries: {len(extra)} documents the search did not show", flush=True)
    with texts.open("a", encoding="utf-8") as f, cf.ThreadPoolExecutor(4) as pool:
        for rec in pool.map(boe_text, extra):
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if extra:
        m.add("boe/textos.jsonl", BOE + "/diario_boe/txt.php?id={id}", texts.read_bytes(), note="one line per decree, each with its own url, sha256 and date")


# --- INE: final convictions of adults, and population -------------------------------------------------------------------

def ine(m: Manifest, force: bool) -> None:
    """Table 25997 convictions by offence, 26017 by region (of the court), 80103 length of proceedings."""
    for t in (25997, 26017, 80103):
        m.fetch(f"ine/{t}.csv", f"https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/{t}.csv", params={"nocab": 1}, must=";", force=force)
    # Table 56940 weighs 80 MB; the service returns only «all ages, both sexes» for each region.
    m.fetch("ine/poblacion_ccaa.json", "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/56940",
            params=[("tip", "AM"), ("tv", "356:15668"), ("tv", "18:451"), ("nult", 50)], must="Total Nacional", force=force)
    # How many people are in prison in all, to read the few held for corruption offences: the Ombudsman adds up the three administrations.
    m.fetch("ine/presos_2024.pdf", "https://www.defensordelpueblo.es/wp-content/uploads/2026/12/ANEXO-6.1_CP-2024.pdf", magic=b"%PDF", force=force)


# --- Waiting times, open cases and seized money: Anti-Corruption Prosecutor, CGPJ and the asset recovery office ---------

FGE = "https://www.fiscal.es/memorias/memoria2026/FISCALIA_SITE/"
OTHERS = {
    "fiscalia_resumen.html": (FGE + "capitulo_II/cap_II_6_1.html", None, "report for 2025, 6.1: activity in short"),
    "fiscalia_esperas.html": (FGE + "capitulo_II/cap_II_6_6.html", None, "report for 2025, 6.6: from the accusation to the trial, case by case"),
    "fiscalia_sentencias.html": (FGE + "capitulo_IV/cap_IV_1_1.html", None, "report for 2025, IV 1.1: rulings, acquittals and plea agreements, all offences"),
    "fiscalia_administracion.html": (FGE + "capitulo_III/cap_III_13_7.html", None, "report for 2025, III 13.7: no reliable figures on open cases"),
    "fiscalia_actividad.xlsx": (FGE + "recursos/fiscalias/info_estadistica/Fiscalia_contra_corrupcion_2025.xlsx", b"PK", "yearly series"),
    "justicia_dato_a_dato_2025.pdf": (CGPJ + "/stfls/ESTADISTICA/FICHEROS/JusticaDatoaDato/Justicia%20Dato%20a%20Dato%20-%20A%C3%B1o%202025.pdf", b"%PDF", "estimated length of cases, all offences"),
    "orga_2025.pdf": ("https://www.mjusticia.gob.es/documents/d/asset-library-280467/Datos_estadisticos_2025-Gestion_de_activos", b"%PDF", "asset recovery and management office"),
}


def otros(m: Manifest, force: bool) -> None:
    for name, (url, magic, note) in OTHERS.items():
        m.fetch(f"otros/{name}", url, magic=magic, force=force, note=note, **({} if magic else {"must": "FISCAL"}))


# --- Europe: perception and pending recommendations ---------------------------------------------------------------------

COM = "https://commission.europa.eu/document/download/"
EB = "https://europa.eu/eurobarometer/api/deliverable/download/file?deliverableId="
EUROPE = {
    "cpi_2025.xlsx": ("https://images.transparencycdn.org/images/CPI2025_Results.xlsx", b"PK", ""),
    "estado_derecho_2022.pdf": (COM + "abdcd1f9-681e-43be-980b-f4205c3e0556_es?filename=24_1_194017_coun_chap_spain_es.pdf", b"%PDF", ""),
    "estado_derecho_2023.pdf": (COM + "62fdb34b-78d4-4d53-b9ea-67286facc01e_es?filename=24_1_52576_coun_chap_spain_es.pdf", b"%PDF", ""),
    "estado_derecho_2024.pdf": (COM + "2bd09a6f-ef56-494a-8303-e0de808ee981_es?filename=24_1_58063_coun_chap_spain_es_0.pdf", b"%PDF", ""),
    "estado_derecho_2025.pdf": (COM + "3457bf3b-e321-49af-80fd-de0617ef5b28_es?filename=13_2_63946_coun_chap_spain_es.pdf", b"%PDF", ""),
    "estado_derecho_2026.pdf": (COM + "82ce1391-cde5-49e9-9d1b-3f14f4975eb7_es?filename=13_2_coun_chap_spain_es.pdf", b"%PDF", ""),
    "cuadro_justicia_2026.pdf": (COM + "d1367f58-9eed-4ebd-8eb3-68646b7c7ddc_en?filename=2026_eu_justice_scoreboard.PDF", b"%PDF", ""),
    "eurobarometro_2013.pdf": (EB + "40538", b"%PDF", "Special Eurobarometer 397, report"),
    "eurobarometro_2017.pdf": (EB + "63943", b"%PDF", "Special Eurobarometer 470, report"),
    "eurobarometro_2019.pdf": (EB + "72934", b"%PDF", "Special Eurobarometer 502, report"),
    "eurobarometro_2022.pdf": (EB + "83154", b"%PDF", "Special Eurobarometer 523, data annex"),
    "eurobarometro_2023.pdf": (EB + "87716", b"%PDF", "Special Eurobarometer 534, data annex"),
    "eurobarometro_2024.pdf": (EB + "93518", b"%PDF", "Special Eurobarometer 548, data annex"),
    "eurobarometro_2025.pdf": (EB + "96631", b"%PDF", "Special Eurobarometer 561, data annex"),
    "eurobarometro_2026.pdf": (EB + "105741", b"%PDF", "Special Eurobarometer 573, data annex"),
    "eurobarometro_2026_espana.pdf": (EB + "105782", b"%PDF", "Special Eurobarometer 573, factsheet for Spain"),
    # coe.int answers 403 to every script, so its two documents are read from public copies.
    "greco_rc5_2025_17.pdf": ("https://web.archive.org/web/20260308225410id_/https://rm.coe.int/grecorc5-2025-17-final-eng-add-to-2nd-compliance-report-spain-public/1680b6ce89",
                              b"%PDF", "official: https://rm.coe.int/grecorc5-2025-17-final-eng-add-to-2nd-compliance-report-spain-public/1680b6ce89"),
    "greco_informe_general_2025.pdf": ("https://www.marinacastellaneta.it/blog/wp-content/uploads/2026/07/GRECO-2026.pdf",
                                       b"%PDF", "official: https://rm.coe.int/greco-general-activity-report-2026-eng/48802e253b"),
}


def europa(m: Manifest, force: bool) -> None:
    def one(item: tuple[str, tuple[str, bytes, str]]) -> None:
        name, (url, magic, note) = item
        m.fetch(f"europa/{name}", url, magic=magic, force=force, **({"note": note} if note else {}))
    with cf.ThreadPoolExecutor(4) as pool:
        list(pool.map(one, EUROPE.items()))


# --- Final rulings of the ledger -----------------------------------------------------------------------------------------

# CENDOJ, the public database of rulings, answers 403 to every script. What can be read is the note each court published and,
# for a few cases, the ruling attached to it. The addresses are the numbered ones, because the readable ones carry surnames.
NOTE = CGPJ + "/portal/site/cgpj/menuitem.65d2c4456b6ddb628e635fc1dc432ea0/?vgnextoid={}&vgnextfmt=default&vgnextlocale=es_ES"
_S, _M = "VgnVCM1000006f48ac0aRCRD", "VgnVCM1000004648ac0aRCRD"
NOTES = {
    "maquillaje": "75483dfa12cb1410" + _S, "maquillaje_ap": "2e17311951098310" + _S, "palma_arena": "853a5025c1c00410" + _S, "jerez": "c6ed01b81dd88410" + _S,
    "cooperacion": "88495b1aa6ddd410" + _S, "cooperacion_2": "50a32b1dbef25810" + _M, "malaya": "7aea70b1db9de410" + _S, "montcada": "0b0e2bca7f213510" + _S,
    "can_domenge": "f0a3c9292ed01610" + _S, "catalunya_territori": "daaffb5680e43610" + _S, "fitur": "f8f2fe4cc6f33610" + _S, "fitur_tsj": "683b8f62b372a510" + _S,
    "noos": "3d59fa62e43f3610" + _S, "itv": "9be173d79c138610" + _S, "teresitas": "719657f7293c9610" + _S, "teresitas_ap": "996dd4901feab510" + _S,
    "opera": "6b04ab59f1a6b610" + _S, "marea": "a3d1e11c1983d610" + _S, "marea_firme": "7d179e374759d610" + _S, "campanas_ppcv": "49d55a7dc6a6b610" + _S,
    "palau": "789aaf611fac1710" + _S, "gurtel_1": "ea8bd02a2e625710" + _S, "pretoria": "5204e1eb20486710" + _S, "pretoria_an": "1ed26595d4b54610" + _S,
    "son_espases": "551e13fcf80ec710" + _M, "la_muela": "900a2a4a1e35e710" + _M, "alicante": "3ca781ce662b0810" + _M, "ere": "08f7758378b33810" + _M,
    "ere_tjue": "a84a55c46cc08910" + _M, "arrecife": "20ae98ba02383810" + _M, "invercaria": "a9a6f314935f3810" + _M, "alava": "8710b22151b95810" + _M,
    "boadilla": "d809a142747fb810" + _M, "boadilla_an": "0e93e58a6f700810" + _M, "sede_pp": "13cc837971f23910" + _M, "linares": "da942356910d7910" + _M,
    "lletres": "465f615961237810" + _M, "lletres_firme": "20e64c909dbd5910" + _M, "mascarillas": "c138492cfdeee910" + _M,
    "mascarillas_ejecucion": "5d96a681919a1a10" + _M, "imelsa": "3223734984ee1a10" + _M, "imelsa_ap": "0b056fb683ddb810" + _M,
    "cursos_formacion": "38625f07e9b7f410" + _S,
    # read and left out of the ledger, each for a stated reason
    "emarsa": "e453201c5c624610" + _S, "emarsa_firme": "dd07192898b85710" + _S, "erial": "5d9ece060df82910" + _M, "calpe": "88ee819f893bc910" + _M,
    "casares": "e21132e687797610" + _S, "over": "6a0dc6ad7746b610" + _S, "filtracion_punica": "6cb0ef9c13b79610" + _S, "servivation": "6108dedd1fe7f910" + _M,
    "proces_amnistia": "a296b87772242910" + _M,
}
ATTACHED = ("montcada", "can_domenge", "catalunya_territori", "fitur", "fitur_tsj", "imelsa_ap", "itv")   # notes whose ruling can be downloaded
TC = "https://hj.tribunalconstitucional.es/es-ES/Resolucion/Show/"
DOCS = {     # Constitutional Court, BOE, and the official document that shows the party of whoever held the office
    "stc_124_2001.html": TC + "4420", "stc_111_2011.html": TC + "6893", "stc_126_2011.html": BOE + "/diario_boe/txt.php?id=BOE-A-2011-13947",
    "stc_99_2024.html": BOE + "/diario_boe/txt.php?id=BOE-A-2024-17480", "stc_101_2024.html": BOE + "/diario_boe/txt.php?id=BOE-A-2024-17482",
    "stc_67_2026.html": BOE + "/diario_boe/txt.php?id=BOE-A-2026-23753",
    "stc_162_1999.html": TC + "3904", "stc_27_2009.html": BOE + "/diario_boe/txt.php?id=BOE-A-2009-3335",
    "sts_1000_2025.pdf": CGPJ + "/stfls/TRIBUNAL%20SUPREMO/DOCUMENTOS%20DE%20INTER%C3%89S/2025-12-09%20SENTENCIA%201000-2025%20de%209%20diciembre.pdf",
    "cantabria_gobiernos.html": "https://28dejulio.cantabria.es/organigrama",
    "electos_1996.html": BOE + "/diario_boe/txt.php?id=BOE-A-1996-7025", "electos_2019.pdf": BOE + "/boe/dias/2019/12/02/pdfs/BOE-A-2019-17344.pdf",
    "senado_marbella_2006.pdf": "https://www.senado.es/legis8/publicaciones/pdf/senado/ds/PS0078.PDF",
    "balears_memoria_vi.pdf": "https://contingutsweb.parlamentib.es/Biblioteca/PIB_absys/PIB_mem_06.pdf",
    "valencia_electos_2007.pdf": "https://dogv.gva.es/datos/2007/06/14/pdf/docv_5534.pdf",
    "andalucia_diario_2008.pdf": "https://www.parlamentodeandalucia.es/webdinamica/portal-web-parlamento/pdf.do?tipodoc=diario&id=25753",
    "aragon_boletin_151.pdf": "https://bases.cortesaragon.es/bases/original.nsf/(BOCAID)/631308473E3757AEC1258CD900248099/$File/BOCA_151.pdf?OpenElement=",
    "asturias_diario_2019.pdf": "https://agoranet.jgpa.es/documentos/Diarios/PDF/11J011.pdf",
    "cataluna_investidura_2012.html": "https://www.parlament.cat/web/actualitat/noticies/index.html?p_id=127865829",
}


def sentencias(m: Manifest, force: bool) -> None:
    for key, oid in NOTES.items():
        page = m.fetch(f"sentencias/{key}.html", NOTE.format(oid), must="Poder Judicial", force=force)
        path = RAW / f"sentencias/{key}.pdf"
        if key in ATTACHED and page and (force or not path.exists()):
            files = links(page, r"/stfls/.*\.pdf")
            try:
                body = get(full(files[0][0])).content
                if not body.startswith(b"%PDF"):
                    raise ValueError("not a PDF")
                path.write_bytes(body)
            except Exception as e:  # noqa: BLE001
                m.failed.append(f"{path.name}: {e}")
        if path.exists() and f"sentencias/{key}.pdf" not in m.data:
            m.add(f"sentencias/{key}.pdf", NOTE.format(oid), path.read_bytes(), note="ruling attached to that note")
    for name, url in DOCS.items():
        # The Balearic parliament signs with the Spanish Mint's certificate, which Python's list of authorities does not carry.
        m.fetch(f"sentencias/{name}", url, magic=b"%PDF" if name.endswith("pdf") else None, force=force, verify="parlamentib.es" not in url)
    scan, text = RAW / "sentencias/itv.pdf", RAW / "sentencias/itv_ocr.txt"
    if scan.exists() and not text.exists() and shutil.which("tesseract") and shutil.which("pdftoppm"):   # that ruling is a scanned image
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["pdftoppm", "-r", "200", "-gray", "-png", str(scan), f"{tmp}/p"], check=True)
            pages = [subprocess.run(["tesseract", str(p), "-", "-l", "spa"], capture_output=True, check=True).stdout for p in sorted(Path(tmp).glob("p*.png"))]
        text.write_bytes(b"\n".join(pages))
        m.add("sentencias/itv_ocr.txt", NOTE.format(NOTES["itv"]), text.read_bytes(), note="text of itv.pdf read with tesseract")


GROUPS = {"cgpj": cgpj, "cgpj_files": cgpj_files, "cgpj_xlsx": cgpj_xlsx, "boe": boe, "boe_days": boe_days, "ine": ine, "europa": europa, "otros": otros, "sentencias": sentencias}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", action="append", choices=sorted(GROUPS))
    ap.add_argument("--force", action="store_true", help="download again the files that change with time")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    m = Manifest()
    for g in a.group or list(GROUPS):
        GROUPS[g](m, a.force)
    if m.failed:
        print("FAILED\n  " + "\n  ".join(m.failed), file=sys.stderr)
    return 1 if m.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
