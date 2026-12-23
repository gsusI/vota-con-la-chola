#!/usr/bin/env python3
"""Downloads the official files behind /deberes-incumplidos/ (legal duties with a deadline or a limit).

    .venv-integridad/bin/python etl/integridad_es/deberes_fetch.py                 # what is missing
    .venv-integridad/bin/python etl/integridad_es/deberes_fetch.py --only pmp,epa  # some groups
    .venv-integridad/bin/python etl/integridad_es/deberes_fetch.py --refresh       # again, everything

Raw files stay out of git (etl/data/raw/integridad/deberes/) with a manifest: url, sha256, bytes, retrieval time. The
build step copies that manifest to ui/site/public/datos/deberes/fuentes.csv, which is versioned.

Groups: imserso (dependency), infr (EU infringement cases, one POST per member state), pmp (supplier payment),
eli (regional laws, the index of the Boletín Oficial del Estado), igae (state investment by region), ctbg (Council of
Transparency), sisle (surgery waiting lists), epa and pop (INE), ep (fiscal rules), fines (EU fines), funds (recovery
money the Commission held back or cut, and the ministry's note on temporary staff), law (legal texts),
acts (dissolution of the Cortes, outgoing government, vacancy of the Ombudsman, budget conflict), boe (daily summaries
since the last check of the bodies past their term).
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import hashlib
import html
import json
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/deberes"
UA = "Mozilla/5.0 (compatible; open-data-research)"
WORKERS = 4
MAGIC = {"xlsx": b"PK", "xls": b"\xd0\xcf", "pdf": b"%PDF", "json": (b"{", b"["), "xml": b"<", "html": b"<"}
LOCAL = threading.local()

IMSERSO = {"2012": "informes-publicados-2012", "2013": "informes-publicados-2013", "2014": "informes-publicados-2014", "2015": "informes-publicados-2015",
           "2016": "informes-publicados-2016", "2017": "informes-publicados-2017", "2018": "informes-publicados-2028", "2019": "informes-publicados-2019",
           "2020": "informes-publicados-2020", "2021": "informes-publicados-2021", "2022": "informes-publicados-2022", "2023": "2023", "2024": "2024-1",
           "2025": "2025-2", "2026": "2026-3"}   # the page "2028" is the one for 2018: the slug is the institute's typing error
DEATHS = {"2024": "2024-4", "2025": "2025-3", "2026": "2026-2"}
STATES = ("AT BE BG CY CZ DE DK EE EL ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK").split()
INFR = "https://ec.europa.eu/implementing-eu-law/search-infringement-decisions/api/infringements"
CTBG = "https://consejodetransparencia.es/content/dam/ctransparencia/portal-ctbg/reclamaciones"
IGAE = "https://www.igae.pap.hacienda.gob.es"
EC, RI = "https://commission.europa.eu", "https://reforms-investments.ec.europa.eu"   # decisions listed in {RI}/recovery-and-resilience-facility-1/country-pages/spains-recovery-and-resilience-plan_en
IGAE_PAGE = IGAE + "/sitios/igae/es-ES/Contabilidad/ContabilidadPublica/CPE/EjecucionPresupuestaria/Paginas/isdistribucioninversion{}.aspx"
EP = "https://www.hacienda.gob.es/cdi/estabilidad%20presupuestaria"
IGAE_CATALOGUE = IGAE + "/sitios/igae/es-ES/QuienesSomos/Publicaciones/Documents/c%202026%20INTERNET2%20.pdf"   # says that the investment report stopped
SISLE = "https://www.sanidad.gob.es/estadEstudios/estadisticas/inforRecopilaciones/docs"
CURIA = "https://curia.europa.eu/jcms/upload/docs/application/pdf"
BOE_LAW = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{}/texto"
LAWS = {"BOE-A-2006-21990": "Ley 39/2006, de dependencia", "BOE-A-2011-14190": "Real Decreto 1039/2011, garantía de tiempos máximos",
        "BOE-A-2021-21651": "Ley 20/2021, de temporalidad", "BOE-A-2013-12887": "Ley 19/2013, de transparencia",
        "BOE-A-2012-5730": "Ley Orgánica 2/2012, de estabilidad", "BOE-A-2003-21614": "Ley 47/2003, General Presupuestaria",
        "BOE-A-1978-31229": "Constitución Española", "BOE-A-1980-21166": "Ley Orgánica 8/1980, de financiación autonómica",
        "BOE-A-1979-23709": "Ley Orgánica 2/1979, del Tribunal Constitucional", "BOE-A-1981-10325": "Ley Orgánica 3/1981, del Defensor del Pueblo",
        "BOE-A-1982-11584": "Ley Orgánica 2/1982, del Tribunal de Cuentas", "BOE-A-2006-9958": "Ley 17/2006, de la radio y la televisión estatal",
        "BOE-A-2014-8132": "Real Decreto 635/2014, periodo medio de pago", "BOE-A-2017-12902": "Ley 9/2017, de Contratos del Sector Público",
        "BOE-A-1997-25336": "Ley 50/1997, del Gobierno"}
ACTS = ("BOE-A-2026-4670", "BOE-A-2026-20742", "BOE-A-2026-24124", "BOE-A-2026-25185", "BOE-A-2011-15160", "BOE-A-2015-13978", "BOE-A-2016-9962", "BOE-A-2019-6355",
        "BOE-A-2019-13558", "BOE-A-2020-231", "BOE-A-2023-17073", "BOE-A-2023-23302", "BOE-A-2018-1053", "BOE-A-2026-20528", "BOE-A-2026-23605")   # deberes_build.py says what each one proves
ELI = {"an": "l", "ar": "l", "as": "l", "cb": "l", "cl": "l", "cm": "l", "cn": "l", "ct": "l", "ex": "l", "ga": "l", "ib": "l", "mc": "l", "md": "l",
       "nc": "lf", "pv": "l", "ri": "l", "vc": "l"}
ELI_YEARS = range(2007, 2027)
BOE_FROM = dt.date(2026, 11, 9)   # /visualizaciones/democracia/ checked the appointments up to its own snapshot, two days later

STATIC = {
    "pmp": [("pmp-series.xlsx", "https://www.hacienda.gob.es/cdi/pmp/pmp-series-rd-1040-2017.xlsx")],
    "ctbg": [("resoluciones-age.xlsx", f"{CTBG}/nuestras-resoluciones/resoluciones-ámbito-estatal/ResolucionesAE.xlsx"),
             ("resoluciones-ccaa.xlsx", f"{CTBG}/nuestras-resoluciones/resoluciones-ámbito-autonómico-y-local/Resoluciones_AAyL.xlsx"),
             ("cumplimiento-age.xlsx", f"{CTBG}/estado-de-cumplimiento-de-las-resoluciones/cumplimiento-age/Seguimiento_AGE.xlsx"),
             ("cumplimiento-ccaa.xlsx", f"{CTBG}/estado-de-cumplimiento-de-las-resoluciones/Cumplimiento-CCAA/Seguimiento_CCAA_EELL.xlsx")],
    "sisle": [("sisle-ccaa-2026-06.pdf", f"{SISLE}/Datos_ccaa_jun2026_.pdf"), ("sisle-ccaa-2025-12.pdf", f"{SISLE}/Datos_ccaa_dic2025_rectificado.pdf"),
              ("sisle-ccaa-2025-06.pdf", f"{SISLE}/Datos_ccaa_jun2025.pdf")],
    "epa": [("epa-65330.json", "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/65330?date=20020101:20261231")],
    "pop": [("poblacion-ccaa.json", "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/2853?date=20120101:20261231")],
    "ep": [("estabilidad-2025.pdf", f"{EP}/informe-completo-ep-2025-2.pdf")],
    "fines": [("BOE-A-2020-3938.xml", "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2020-3938"), ("BOE-A-2021-17910.xml", "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2021-17910"),
              ("miteco-2022-09-26.pdf", "https://www.miteco.gob.es/content/dam/miteco/es/prensa/220926ndplamejoraenladepuracionenlosnucleosurbanosrebajaaunterciolamultaqueespanadebepagaralace_tcm30-545755.pdf"),
              ("curia-c-205-17.pdf", f"{CURIA}/2018-07/cp180120es.pdf"), ("curia-c-610-10.pdf", f"{CURIA}/2012-12/cp120162es.pdf"), ("curia-c-388-16.pdf", f"{CURIA}/2017-07/cp170077es.pdf"),
              ("c-184-11.html", "http://publications.europa.eu/resource/celex/62011CJ0184"), ("c-658-19.html", "http://publications.europa.eu/resource/celex/62019CJ0658")],
    "funds": [(f"fondos/c-{name}.pdf", f"{host}/document/download/{doc}_en?filename=C_{name[:4]}_{name[5:]}_1_EN_ACT_part1_v{v}.pdf") for host, name, doc, v in (
        (EC, "2024-5185", "fcd40894-5649-4c49-97b3-620bd66a63dd", 2), (EC, "2025-5438", "2f905024-9643-4a36-b64e-c9d533dc495e", 4), (EC, "2025-4643", "334f3b96-3656-4220-8096-a1c34fc5fecb", 2),
        (EC, "2025-5442", "651b0f11-a574-4fdd-af56-05b937aa8140", 3), (RI, "2026-5643", "64c40cfe-1a11-4db8-80b2-6c6b9d78656f", 5), (RI, "2026-5646", "747abcbf-a79e-4fd7-91c3-d745a2994152", 3),
        (RI, "2026-5647", "a922f48d-b218-41c9-9c50-8f896a38ed82", 5), (RI, "2026-8813", "767adc46-ab88-4b89-8508-c2f2b905da66", 6), (RI, "2026-9555", "0a0286df-6c83-49f1-8b62-9df28929aeb5", 4))]
        + [("nota-temporalidad-2026-06-30.pdf", "https://digital.gob.es/content/dam/portal-mtdfp/comunicacion/comunicacion_sefp/2026/06/20260629NDPtemporalidadcomisi%C3%B3n.pdf")],
    "law": [(f"{i}.xml", BOE_LAW.format(i)) for i in LAWS],
    "acts": [(f"{i}.xml", f"https://www.boe.es/diario_boe/xml.php?id={i}") for i in ACTS],
}


def session() -> requests.Session:
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
        LOCAL.s.headers.update({"User-Agent": UA})
    return LOCAL.s


def call(url: str, post: dict | None = None, headers: dict | None = None, tries: int = 4) -> requests.Response:
    """GET (or POST) with retries on network errors, 429 and 5xx."""
    last = ""
    for k in range(tries):
        try:
            r = session().post(url, json=post, timeout=90) if post else session().get(url, timeout=90, headers=headers)
            if r.status_code < 400:
                return r
            last = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            last = type(e).__name__
        time.sleep(1.5 * (k + 1))
    raise RuntimeError(f"{last} {url}")


class Store:
    def __init__(self, refresh: bool) -> None:
        self.path = RAW / "manifest.json"
        self.items = json.loads(self.path.read_text()) if self.path.is_file() else {}
        self.refresh, self.lock, self.errors = refresh, threading.Lock(), []

    def has(self, name: str) -> bool:
        return not self.refresh and name in self.items and (RAW / name).is_file()

    def put(self, name: str, url: str, body: bytes, post: dict | None = None) -> None:
        path = RAW / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        rec = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        if post:
            rec["post"] = post
        with self.lock:
            self.items[name] = rec

    def fetch(self, job: tuple) -> str:
        name, url, post, headers = (*job, None, None)[:4]
        if self.has(name):
            return "kept"
        try:
            body = call(url, post, headers).content
            magic = MAGIC[name.rsplit(".", 1)[1]]
            if not body.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(magic):
                raise RuntimeError(f"not a {name.rsplit('.', 1)[1]} file ({len(body)} bytes): {url}")
            self.put(name, url, body, post)
            return "new"
        except RuntimeError as e:
            self.errors.append(f"{name}: {e}")
            return "failed"

    def run(self, group: str, jobs: list[tuple]) -> None:
        t = time.time()
        with ThreadPoolExecutor(WORKERS) as ex:
            got = list(ex.map(self.fetch, jobs))
        self.save()
        print(f"{group}: {len(jobs)} files, {got.count('new')} new, {got.count('kept')} kept, {got.count('failed')} failed, {time.time() - t:.0f} s", flush=True)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(dict(sorted(self.items.items())), ensure_ascii=False, indent=1), encoding="utf-8")


def links(url: str) -> list[str]:
    return [html.unescape(u) for u in re.findall(r'href="([^"]+)"', call(url).text)]


def file_day(d: str) -> dt.date:
    """20120228 -> date; an impossible day in a file name (there is a 31 February) is read as the last of its month."""
    y, m, k = int(d[:4]), int(d[4:6]), int(d[6:])
    return dt.date(y, m, min(k, calendar.monthrange(y, m)[1]))


def imserso_jobs() -> list[tuple]:
    """Quarter-end workbook of each year since 2012 (earlier years are PDF only) and the latest month of the current year."""
    jobs = []
    with ThreadPoolExecutor(WORKERS) as ex:
        pages = dict(zip(IMSERSO, ex.map(lambda s: links(f"https://imserso.es/-/{s}"), IMSERSO.values())))
    for year, urls in pages.items():
        found = {}
        for u in urls:
            for part in urllib.parse.unquote(u).split("/"):
                m = re.fullmatch(r"estsisaad_?(\d{8})\.xlsx?", part)
                if m and m[1][:4] in (year, str(int(year) + 1)):
                    found[m[1]] = u
        keep = {}
        for q in ("0331", "0630", "0930", "1231"):   # some early files carry the first day of the next month
            end = dt.date(int(year), int(q[:2]), int(q[2:]))
            near = {abs((file_day(d) - end).days): d for d in sorted(found, reverse=True)}
            if near and min(near) <= 3:
                keep[near[min(near)]] = end
        if found and year == max(pages):
            last = max(found)
            keep[last] = file_day(last)
        for d, end in keep.items():
            ext = "xlsx" if ".xlsx" in found[d] else "xls"
            jobs.append((f"imserso/saad-{end:%Y-%m}.{ext}", urllib.parse.urljoin("https://imserso.es", found[d])))
    for year, slug in DEATHS.items():
        found = {}
        for u in links(f"https://imserso.es/-/{slug}"):
            m = re.search(r"evol?_per_fallecidas_(\d{8})\.xlsx", urllib.parse.unquote(u))
            if m:
                found[m[1]] = u
        d = max(found)
        jobs.append((f"imserso/fallecidas-{d[:4]}-{d[4:6]}.xlsx", urllib.parse.urljoin("https://imserso.es", found[d])))
    return jobs


def igae_jobs(store: Store) -> list[tuple]:
    """The year pages (also the empty ones: they are the evidence that the series stops) and the last workbook of each year."""
    pages = [(f"igae/pagina-{y}.html", IGAE_PAGE.format(y)) for y in range(2015, 2026)]
    store.run("igae pages", pages)
    jobs = []
    for name, _ in pages:
        if not (RAW / name).is_file():
            continue
        s = (RAW / name).read_text(encoding="utf-8", errors="replace")
        books = [html.unescape(u) for u in re.findall(r'href="([^"]+\.xlsx)"', s) if "TERRITORIAL" in u]
        for half, tag in (("SEGUNDO", "s2"), ("PRIMER", "s1")):
            pick = [u for u in books if half in u]
            if pick:
                jobs.append((f"igae/inversion-{name[12:16]}-{tag}.xlsx", IGAE + pick[0]))
                break
    return jobs


def eli_index(store: Store) -> None:
    """Every law of the 17 regions since 2007 in the State gazette's index: region, date, title, address. Pages are cached in raw/eli."""
    name = "eli-leyes-autonomicas.json"
    if store.has(name):
        print("eli: kept")
        return
    t, cache = time.time(), RAW / "eli"
    cache.mkdir(parents=True, exist_ok=True)

    def page(path: str) -> str:
        f = cache / (path.strip("/").replace("/", "_") + ".html")
        if not f.is_file() or store.refresh:
            f.write_text(call("https://www.boe.es" + path).text, encoding="utf-8")
        return f.read_text(encoding="utf-8")

    level = [f"/eli/es-{r}/{k}/{y}" for r, k in ELI.items() for y in ELI_YEARS]
    n = 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for _ in range(2):   # years -> months -> days
            texts = list(ex.map(page, level))
            n += len(level)
            level = [p for path, s in zip(level, texts) for p in sorted(set(re.findall(rf"href\s*=\s*['\"]({re.escape(path)}/\d\d)['\"]", s)))]
        texts = list(ex.map(page, level))
        n += len(level)
    laws = []
    for path, s in zip(level, texts):
        reg, _, y, m, d = path.strip("/").split("/")[1:]
        for li in re.findall(r"<li class='bullet'>(.*?)</li>", s, re.S):
            title = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<span class=.bloquep.*", "", li, flags=re.S)))
            url = re.findall(r"href='([^']+)'", li)
            laws.append([reg[3:], f"{y}-{m}-{d}", re.sub(r"\s+", " ", title).strip(), url[0].strip() if url else ""])
    body = json.dumps({"pages": n, "laws": laws}, ensure_ascii=False, indent=0).encode()
    store.put(name, "https://www.boe.es/eli/", body)
    store.save()
    print(f"eli: {len(laws)} laws from {n} index pages, {time.time() - t:.0f} s", flush=True)


def summaries(store: Store) -> None:
    """The gazette's index of every day since BOE_FROM: proof that no late renewal has been published. No issue on Sundays."""
    today = dt.datetime.now(dt.timezone.utc).date()
    days = [BOE_FROM + dt.timedelta(k) for k in range((today - BOE_FROM).days + 1)]
    store.run("boe", [(f"boe/{d:%Y%m%d}.json", f"https://www.boe.es/datosabiertos/api/boe/sumario/{d:%Y%m%d}", None, {"Accept": "application/json"}) for d in days if d.weekday() != 6])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="comma separated groups")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    only = set(filter(None, a.only.split(",")))
    want = lambda g: not only or g in only  # noqa: E731
    store = Store(a.refresh)
    xml, spa = {"Accept": "application/xml"}, {"Accept": "application/xhtml+xml, text/html;q=0.9", "Accept-Language": "spa, eng;q=0.5"}
    for group, files in STATIC.items():
        if want(group):
            store.run(group, [(n, u, None, spa if "publications.europa.eu" in u else xml if group == "law" else None) for n, u in files])
    if want("infr"):
        ask = lambda ms: {"memberState": ms, "page": 0, "size": 6000, "langCode": "EN", "order": "asc", "sortColumns": "leadDg"}  # noqa: E731
        store.run("infr", [(f"infr/{ms}.json", INFR, ask(ms)) for ms in STATES])
        store.run("infr fined", [(f"infr/multas-{ms}.json", INFR, {**ask(ms), "size": 500, "courtFinancialSanctions": True}) for ms in STATES])
    if want("imserso"):
        store.run("imserso", imserso_jobs())
    if want("igae"):
        store.run("igae", [*igae_jobs(store), ("igae/catalogo-2026.pdf", IGAE_CATALOGUE)])
    if want("eli"):
        eli_index(store)
        store.run("eli extra", [("ley-4-2017-cataluna.pdf", "https://www.boe.es/ccaa/dogc/2017/7340/f00001-00134.pdf")])   # the law the index skips
    if want("boe"):
        summaries(store)
    for e in store.errors:
        print("ERROR", e)
    return 1 if store.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
