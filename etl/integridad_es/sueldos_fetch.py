#!/usr/bin/env python3
"""Downloads the official files behind /sueldos-politicos/ (what politicians and senior officials are paid and own).

    .venv-integridad/bin/python etl/integridad_es/sueldos_fetch.py            # what is missing
    .venv-integridad/bin/python etl/integridad_es/sueldos_fetch.py --refresh  # again, everything

Raw files stay out of git (etl/data/raw/integridad/sueldos/) with a manifest: url, sha256, bytes, retrieval time.

- Pay by post since 2013 and compensation after leaving office: Transparency Portal, through the download link of each
  list (see puertas_fetch.py).
- Pay fixed by law: the state budget act of every year since 1986, and the decree that cut it in 2010.
- Declared assets: every notice of the gazette since the first one in 2009, with its corrections. The notice of 2018 came
  as 715 pictures of pages; only the pages with members of the Government are downloaded (sueldos_gobierno_2018.csv says
  which ones).
- Everything else is one document per office: sueldos_fuentes.csv says what each one proves. congreso.es and larioja.org
  refuse scripted downloads, so their official pages come from the copies web.archive.org keeps.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from puertas_fetch import CABINETS, LIST, REGISTERS, UA, export  # noqa: E402
from sueldos_ley import CUT, LAWS  # noqa: E402

RAW = ROOT / "etl/data/raw/integridad/sueldos"
SOURCES = Path(__file__).with_name("sueldos_fuentes.csv")
PICTURES = Path(__file__).with_name("sueldos_gobierno_2018.csv")
PAY = "https://transparencia.gob.es/servicios-buscador/buscar.htm?categoria=retribuciones&categoriasPadre=altcar&lang=es&anyo={}"
YEARS = range(2013, 2026)          # the portal has no year before 2013, and 2026 is not out yet
XML = "https://www.boe.es/diario_boe/xml.php?id="
SCANNED = "BOE-A-2018-13218"
# Declared assets, one notice a year, and the corrections printed later. None in 2015, 2016 and 2017.
NOTICES = ("BOE-A-2009-16468", "BOE-A-2009-16566", "BOE-A-2009-17695", "BOE-A-2010-14925", "BOE-A-2011-15351", "BOE-A-2012-11543", "BOE-A-2013-9449", "BOE-A-2014-9682",
           "BOE-A-2014-10894", SCANNED, "BOE-A-2019-4130", "BOE-A-2019-4654", "BOE-A-2020-4191", "BOE-A-2021-4751", "BOE-A-2021-5221", "BOE-A-2022-5049", "BOE-A-2023-8164",
           "BOE-A-2023-9190", "BOE-A-2024-6410", "BOE-A-2025-5822", "BOE-A-2026-7339")
INE = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/{}?nult={}"
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nama_10_fte?format=JSON&lang=EN&unit=EUR&sinceTimePeriod=2022"
FILES = {"salario-ine-28191.json": INE.format(28191, 12), "ipc-ine-50934.json": INE.format(50934, 20), "salario-eurostat.json": EUROSTAT,
         "portal-retribuciones.html": "https://transparencia.gob.es/publicidad-activa/por-materias/altos-cargos/retribuciones",
         "portal-indemnizaciones.html": "https://transparencia.gob.es/publicidad-activa/por-materias/altos-cargos/indemnizaciones-abandono",
         "congreso-2025-111.pdf": "http://web.archive.org/web/20260607015808id_/https://www.congreso.es/docu/transp/recursos/Resol_2025_111.pdf",
         "eff-2024.pdf": "https://www.bde.es/f/webbe/SES/Secciones/Publicaciones/PublicacionesSeriadas/DocumentosOcasionales/26/Fich/do2610.pdf",
         "rd-432-2009.xml": XML + "BOE-A-2009-6168", "rd-1208-2018.xml": XML + "BOE-A-2018-13186", "rdl-20-2012.xml": XML + "BOE-A-2012-9364"}
FILES |= {f"{i}.xml": XML + i for i in (*LAWS.values(), CUT)}
FILES |= {f"ipc-ine-{t}.csv": f"https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/{t}.csv" for t in (24077, 76134)}     # monthly index since 2002 and its yearly rate since 1962
FILES["salario-ocde.csv"] = "https://sdmx.oecd.org/public/rest/data/OECD.ELS.SAE,DSD_EARNINGS@AV_AN_WAGE,1.0/ESP......?startPeriod=1990&dimensionAtObservation=AllDimensions&format=csvfile"
FILES |= {f"moncloa-{c.lower()}.html": f"https://www.lamoncloa.gob.es/gobierno/gobiernosporlegislaturas/Paginas/{c}.aspx" for c in ("IXLegislatura", *CABINETS)}   # April 2008 onwards
MAGIC = {".xlsx": b"PK", ".pdf": b"%PDF", ".png": b"\x89PNG"}


def get(url: str, session: requests.Session) -> bytes:
    for attempt in range(6):
        try:
            r = session.get(url, timeout=120, headers={"User-Agent": UA})
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if attempt == 5:
                raise
            time.sleep(5 * (attempt + 1))   # web.archive.org goes offline for a while now and then
    raise AssertionError


def pay(year: int, session: requests.Session) -> bytes:
    return export("retribuciones", "", session, page_url=PAY.format(year))


def pages_with_members() -> list[int]:
    with PICTURES.open(encoding="utf-8") as f:
        return sorted({int(r["imagen"]) for r in csv.DictReader(f)})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    jobs = [(f"retribuciones-{y}.xlsx", PAY.format(y), lambda s, y=y: pay(y, s)) for y in YEARS]
    register = REGISTERS["indemnizaciones.xlsx"]
    jobs += [("indemnizaciones.xlsx", LIST.format(*register), lambda s: export(*register, s))]
    jobs += [(f"{i}.xml", XML + i, lambda s, i=i: get(XML + i, s)) for i in NOTICES]
    with SOURCES.open(encoding="utf-8") as f:
        documents = {r["archivo"]: r["descarga"] or r["fuente"] for r in csv.DictReader(f)}
    jobs += [(name, url, lambda s, url=url: get(url, s)) for name, url in (FILES | documents).items()]
    with requests.Session() as session:
        def run(name: str, url: str, fetch) -> None:
            if (RAW / name).is_file() and name in manifest and not a.refresh:
                return
            body = fetch(session)
            if not body.startswith(MAGIC.get(Path(name).suffix, b"")) or len(body) < 300:
                raise SystemExit(f"{name}: unexpected content ({len(body)} bytes)")
            (RAW / name).parent.mkdir(exist_ok=True)
            (RAW / name).write_bytes(body)
            manifest[name] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            print(f"{name}: {len(body):,} bytes", flush=True)
            time.sleep(.5)

        for job in jobs:
            run(*job)
        pictures = re.findall(r'<img[^>]+src="([^"]+)"', (RAW / f"{SCANNED}.xml").read_text(encoding="utf-8"))
        for n in pages_with_members():
            url = "https://www.boe.es" + pictures[n - 1]
            run(f"2018/{n:03d}.png", url, lambda s, url=url: get(url, s))
    print(f"{len(manifest)} files in {RAW.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
