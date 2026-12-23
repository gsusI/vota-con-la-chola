#!/usr/bin/env python3
"""Downloads the public lists of companies banned from public contracts, for /contratos-publicos/vetadas/.

    .venv-integridad/bin/python etl/integridad_es/vetos_fetch.py            # what is missing
    .venv-integridad/bin/python etl/integridad_es/vetos_fetch.py --refresh  # again, everything
    .venv-integridad/bin/python etl/integridad_es/vetos_fetch.py --check    # sha256 of what is on disk

The State register (ROLECSP) has no list: it answers for one company at a time and asks for an electronic certificate. Five
regions publish theirs, each in its own way, and the World Bank publishes the firms it excludes. Every address is the one the
public page itself uses for any visitor; nothing here signs in anywhere.

Files, out of git, in etl/data/raw/integridad/vetos/, with url, sha256 and retrieval time in manifest.json:
  cataluna.csv          the export button of the public list
  aragon.json           the call the public page makes to fill its table; aragon-causas.json, the file of each company
  valencia.pdf          linked from valencia.html
  andalucia.pdf         linked from andalucia.html; its pages have no text, see vetos_andalucia.csv
  euskadi.html          notices, with the decrees they link in euskadi-*.pdf
  banco-mundial.html    the table as a browser shows it (the page fills it with a script)
  bid-sancionadas.json  open data of the Inter-American Development Bank: reason and country of the sanctions of five banks
  berd-applus.html      notice of the European Bank for Reconstruction and Development
  oirescon-modulo7.pdf  the supervisor's yearly report on bans, for what the State register does and does not show
  acco-*.pdf            decisions of the Catalan competition authority that set a ban, and its answers to one of the firms
  supremo-*.pdf         the three rulings of the Supreme Court on those bans, as the authority publishes them (scanned)
  bm-*.pdf              the two decisions of the World Bank's Sanctions Board on the firm of its list that sells most in Spain
  amb-autobuses.json    award notice of the Barcelona buses, with the call the page of the notice makes
  tacrc-*.pdf           two rulings of the central tribunal for public contracts that copy what the State register said of a company
  junta-54-2024.pdf     report of the State's advisory board: a banned person who bids through a company of their own
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/vetos"
AGENT = "Mozilla/5.0 (compatible; open-data-research)"
PAGES = {
    "valencia.html": "https://hisenda.gva.es/es/web/subsecretaria/contratacion-regcontratistas",
    "andalucia.html": "https://www.juntadeandalucia.es/temas/contratacion-publica/como-contratar/empresas-prohibicion.html",
    "euskadi.html": "https://www.contratacion.euskadi.eus/prohibiciones-para-contratar-registro-licitadores-empresas-clasificadas/webkpe00-kperoc/es/",
    "berd-applus.html": "https://www.ebrd.com/home/news-and-events/news/2026/ebrd-announces-settlement-with-spanish-company-applus-norcontrol.html",
}
CATALONIA = "https://relic.contractaciopublica.cat/relic_empresa/api/prohibicions/csv"
ARAGON = "https://aplicaciones.aragon.es/rlicbk/public/prohibiciones?page=0&pageSize=500"
ARAGON_ONE = "https://aplicaciones.aragon.es/rlicbk/public/prohibicion/"
WORLD_BANK = "https://projects.worldbank.org/en/projects-operations/procurement/debarred-firms"
FIVE_BANKS = "https://data.iadb.org/api/action/datastore_search?resource_id=cd0bd9ac-18c6-44bc-8592-9be468c2efd9&limit=5000"
OIRESCON = "https://www.hacienda.gob.es/rsc/oirescon/informe-anual-supervision-2026/ias2026-modulo7.pdf"
ACCO = "https://www.acco.cat/content/dam/acco/80_acco/documents/arxius/actuacions/"
BOARD = "https://www.worldbank.org/content/dam/documents/sanctions/sanctions-board/"
PAPERS = {                                                                   # documents that do not change: fetched once
    "acco-94-2018.pdf": ACCO + "20200121_Resolucion-exp.-94.18-PUB.pdf",
    "acco-100-2018.pdf": ACCO + "20200814_Resolucion-100.18-Aerobus-NC.pdf",
    "acco-103-2019.pdf": ACCO + "20210519_resolucion_exp_103_2019_esp_no_conf.pdf",
    "acco-105-2019.pdf": ACCO + "20210714_resolucio_exp_105_2019_esp.pdf",
    "acco-102-2019.pdf": ACCO + "20210721_resolucio_102_2019_esp.pdf",
    "acco-108-2020.pdf": ACCO + "20221013_resolucio_108_2020_esp.pdf",
    "acco-101-2018.pdf": ACCO + "20240307-resolucio-exp-101-2018-l9-l10-metro-esp.pdf",
    "acco-v-100-2018.pdf": "https://acco.gencat.cat/web/.content/80_acco/documents/arxius/actuacions/20211214_resolucio_v_100_esp.pdf",
    "acco-v-100-2018-bis.pdf": ACCO + "20230803_Resolucio-V100.2018-bis-V-102.2019-Aerobus-CAST-PUB.pdf",
    "supremo-1655-2025.pdf": ACCO + "sentencies_fermes/20251216-STS-MCV_censurat.pdf",
    "supremo-50-2026.pdf": ACCO + "sentencies_fermes/STS-ADASA-GC-2013.20_censurat.pdf",
    "supremo-181-2026.pdf": ACCO + "sentencies_fermes/20260218-STS-CRITERIS-PH-DE-CT.pdf",
    "bm-134.pdf": BOARD + "2021/nov/Sanctions%20Board%20Decision%20No.%20134.pdf",
    "bm-142.pdf": BOARD + "2024/feb/Sanctions%20Board%20Decision%20No.%20142R.pdf",
    "amb-autobuses.json": "https://contractaciopublica.cat/portal-api/detall-publicacio-expedient/300160839",
    "tacrc-1059-2023.pdf": "https://www.hacienda.gob.es/tacrc/resoluciones/a%C3%B1o%202023/recurso%200818-2023%20(res%201059)%2003-08-2023.pdf",
    "tacrc-1801-2025.pdf": "https://www.hacienda.gob.es/TACRC/Resoluciones/A%C3%B1o%202025/Recurso%201677-2025%20%28Res%201801%29%2004-12-2025.pdf",
    "junta-54-2024.pdf": "https://www.hacienda.gob.es/DGPatrimonio/Junta%20Consultiva/informes/informes2025/Informe202454AfectaciondeunaPCaunasociedadconstituidaporpersonafisicaalaquepreviamenteseleimpusoPC.pdf",
}
LINKS = {"valencia": r'href="([^"]*Listado\+prohibiciones[^"]*\.pdf[^"]*)"', "andalucia": r'href="([^"]*Listado_Prohibiciones[^"]*\.pdf)"', "euskadi": r'href="([^"]*kpecpe_reg_lici_prohibiciones[^"]*\.pdf)"'}


def browser() -> str:
    """A Chromium to open the one page that needs scripts: CHROME, or the newest one Playwright left on this machine."""
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    caches = [Path.home() / "Library/Caches/ms-playwright", Path.home() / ".cache/ms-playwright"]
    found = [p for c in caches for p in c.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")]
    if not found:
        raise SystemExit("no Chromium found: set CHROME to its path")
    return str(max(found, key=lambda p: int(re.search(r"shell-(\d+)", str(p))[1])))


def rendered(url: str) -> bytes:
    cmd = [browser(), "--use-mock-keychain", "--password-store=basic", "--disable-gpu", f"--user-agent={AGENT}", "--virtual-time-budget=45000", "--dump-dom", url]
    return subprocess.run(cmd, check=True, capture_output=True, timeout=180).stdout


def fetch(refresh: bool) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers["User-Agent"] = AGENT
    saved = json.loads((RAW / "manifest.json").read_text(encoding="utf-8")) if (RAW / "manifest.json").exists() else {}
    manifest: dict[str, dict] = {k: v for k, v in saved.items() if k in PAPERS or not refresh}

    def keep(name: str, url: str, data: bytes) -> None:
        (RAW / name).write_bytes(data)
        manifest[name] = {"url": url, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "retrieved": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}
        print(f"{name}: {len(data):,} bytes", flush=True)

    def get(url: str) -> bytes:
        r = s.get(url, timeout=120)
        r.raise_for_status()
        return r.content

    def close() -> None:
        (RAW / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    for name, url in PAPERS.items():
        if name not in manifest:
            keep(name, url, get(url))
    if "bid-sancionadas.json" not in manifest:
        data = subprocess.run(["curl", "-sSfL", "-m", "120", "-A", AGENT, FIVE_BANKS], check=True, capture_output=True).stdout      # its open data portal answers curl, not the library used for the rest
        found = json.loads(data)["result"]
        if found["total"] != len(found["records"]):
            raise SystemExit("bid-sancionadas.json: more rows than one page holds")
        keep("bid-sancionadas.json", FIVE_BANKS, data)
    if not set(PAGES) - set(manifest):
        return close()
    for name, url in PAGES.items():
        keep(name, url, get(url))
    for name, pattern in LINKS.items():
        found = list(dict.fromkeys(html.unescape(h) for h in re.findall(pattern, (RAW / f"{name}.html").read_text(encoding="utf-8", errors="replace"))))
        if not found:
            raise SystemExit(f"{name}: the page no longer links its list")
        for i, href in enumerate(found if name == "euskadi" else found[:1], 1):
            keep(f"{name}-{i}.pdf" if name == "euskadi" else f"{name}.pdf", urljoin(PAGES[f"{name}.html"], href), get(urljoin(PAGES[f"{name}.html"], href)))
    keep("cataluna.csv", CATALONIA, get(CATALONIA))
    r = s.post(ARAGON, json={}, timeout=120)
    r.raise_for_status()
    data = r.json()
    if len(data["prohibiciones"]) != data["pageable"]["totalElements"]:
        raise SystemExit("aragon: more rows than one page holds")
    keep("aragon.json", ARAGON, r.content)
    firms = [x["id"] for x in data["prohibiciones"] if re.match(r"[A-HJNP-W]\d{7}", x["txtoDoc"] or "")]      # the reason is only in the file of each one
    keep("aragon-causas.json", ARAGON_ONE, json.dumps([json.loads(get(ARAGON_ONE + i)) for i in firms], ensure_ascii=False).encode())
    keep("oirescon-modulo7.pdf", OIRESCON, get(OIRESCON))
    page = rendered(WORLD_BANK)
    if page.count(b"<tr") < 500:
        raise SystemExit("world bank: the table did not load")
    keep("banco-mundial.html", WORLD_BANK, page)
    close()


def check() -> int:
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    bad = [k for k, v in manifest.items() if not (RAW / k).exists() or hashlib.sha256((RAW / k).read_bytes()).hexdigest() != v["sha256"]]
    print("bad:", bad or "none")
    return 1 if bad else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--refresh", action="store_true", help="download the lists again")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if a.check:
        sys.exit(check())
    fetch(a.refresh)
