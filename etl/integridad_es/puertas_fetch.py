#!/usr/bin/env python3
"""Downloads the official files behind /puertas-giratorias/ (what high officials of the State do after leaving office).

    .venv-integridad/bin/python etl/integridad_es/puertas_fetch.py            # what is missing
    .venv-integridad/bin/python etl/integridad_es/puertas_fetch.py --refresh  # again, everything

Raw files stay out of git (etl/data/raw/integridad/puertas/) with a manifest: url, sha256, bytes, retrieval time.

Two registers of the Transparency Portal come through the "Descargar" link the portal itself puts on the full list: a
ZIP with one XLSX. The link carries the encoded search and changes with every page view, so the manifest keeps the
address of the list, which is stable. The half-yearly notices of the Boletín Oficial del Estado are listed by hand in
NOTICES because the gazette has no index of them: add the new one twice a year.

Four more documents give context: the cabinets of La Moncloa (how many ministers left, the denominator of the page about
them), the historical composition of the Ibex 35, one ruling of the Transparency Council and the French annual report.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import io
import json
import re
import time
import urllib.parse
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/puertas"
UA = "Mozilla/5.0 (compatible; open-data-research)"
PORTAL = "https://transparencia.gob.es"
LIST = PORTAL + "/servicios-buscador/buscar.htm?categoria={}&lang=es&orderBy={}&or=DESC"
REGISTERS = {"autorizaciones.xlsx": ("autorizaciones_ind", "fechaAutorizacion"), "indemnizaciones.xlsx": ("indemnizaciones_ind", "fechaCeseIndemnizacion")}
PAGES = {"portal-autorizaciones.html": PORTAL + "/publicidad-activa/por-materias/altos-cargos/actividad-privada-cese",
         "portal-indemnizaciones.html": PORTAL + "/publicidad-activa/por-materias/altos-cargos/indemnizaciones-abandono"}
# Summary of the reports to Congress, article 22.2 of Ley 3/2015, one per half-year since 2015
NOTICES = ("BOE-A-2015-8930", "BOE-A-2016-1659", "BOE-A-2016-7201", "BOE-A-2017-7133", "BOE-A-2018-42", "BOE-A-2018-9753", "BOE-A-2019-1600",
           "BOE-A-2019-10540", "BOE-A-2020-1053", "BOE-A-2020-8612", "BOE-A-2021-2301", "BOE-A-2021-14582", "BOE-A-2022-2153", "BOE-A-2022-12875",
           "BOE-A-2023-4782", "BOE-A-2023-18791", "BOE-A-2024-2317", "BOE-A-2024-16683", "BOE-A-2025-2970", "BOE-A-2025-16595", "BOE-A-2026-3366", "BOE-A-2026-16747")
CABINETS = ("XLegislatura", "xi-legislatura", "xii-legislatura", "xiiilegislatura", "xiv_legislatura", "xv_legislatura")   # December 2011 onwards
PAGES |= {f"moncloa-{c.lower()}.html": f"https://www.lamoncloa.gob.es/gobierno/gobiernosporlegislaturas/Paginas/{c}.aspx" for c in CABINETS}
PAGES |= {"ibex35-historico.pdf": "https://www.bolsasymercados.es/dam/descargas/indices/composicion-ibex-35-es-en.pdf",
          "ctbg-0362-2025.pdf": "https://consejodetransparencia.es/content/dam/ctransparencia/portal-ctbg/actividad/resoluciones/resolucionesage/AGE-2025/03marzo/R%20CTBG%202025-0362%20(Resoluci%C3%B3n%20expte.%202172-2024).pdf",
          "hatvp-informe-2025.pdf": "https://www.hatvp.fr/wordpress/wp-content/uploads/2026/05/HATVP_Rapport-dactivite-2025-planches.pdf"}
LAWS = {"BOE-A-2015-3444": "Ley 3/2015, del alto cargo", "BOE-A-2013-12887": "Ley 19/2013, de transparencia"}
BOE_TEXT = "https://www.boe.es/diario_boe/txt.php?id="
BOE_LAW = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{}/texto"


def get(url: str, session: requests.Session) -> bytes:
    for attempt in range(4):
        try:
            r = session.get(url, timeout=120, headers={"User-Agent": UA, "Accept": "application/xml" if "/datosabiertos/" in url else "*/*"})
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))
    raise AssertionError


def export(category: str, order: str, session: requests.Session, page_url: str = "") -> bytes:
    """The XLSX of a whole register, from the download link of its list."""
    page = get(page_url or LIST.format(category, order), session).decode("utf-8", "replace")
    href = re.search(r'href="(/servicios-buscador/buscar/expTab\.htm\?[^"]+)"', page)
    if not href:
        raise SystemExit(f"{category}: the list has no download link any more")
    body = get(PORTAL + urllib.parse.quote(html.unescape(href[1]), safe="/?&=%+"), session)
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".xlsx")]
        if len(names) != 1:
            raise SystemExit(f"{category}: expected one spreadsheet, found {names}")
        return z.read(names[0])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    jobs = [(name, LIST.format(*args), lambda s, args=args: export(*args, s)) for name, args in REGISTERS.items()]
    jobs += [(name, url, lambda s, url=url: get(url, s)) for name, url in PAGES.items()]
    jobs += [(f"{i}.html", BOE_TEXT + i, lambda s, i=i: get(BOE_TEXT + i, s)) for i in NOTICES]
    jobs += [(f"{i}.xml", BOE_LAW.format(i), lambda s, i=i: get(BOE_LAW.format(i), s)) for i in LAWS]
    with requests.Session() as session:
        for name, url, fetch in jobs:
            if (RAW / name).is_file() and name in manifest and not a.refresh:
                continue
            body = fetch(session)
            if not {".xlsx": body[:2] == b"PK", ".pdf": body[:4] == b"%PDF"}.get(Path(name).suffix, b"<" in body[:200]):
                raise SystemExit(f"{name}: unexpected content {body[:60]!r}")
            (RAW / name).write_bytes(body)
            manifest[name] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            print(f"{name}: {len(body):,} bytes")
            time.sleep(1)
    print(f"{len(manifest)} files in {RAW.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
