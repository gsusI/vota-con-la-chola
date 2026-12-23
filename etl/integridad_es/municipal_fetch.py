"""Downloads the official files behind the municipal radar and records where each one came from.

    python etl/integridad_es/municipal_fetch.py [--only regex] [--force]

Files land in etl/data/raw/integridad/municipios/ (not versioned); `manifest.json` keeps url, sha256,
size and retrieval date for each one, so any published figure can be traced to an exact official file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

RAW = Path("etl/data/raw/integridad/municipios")
UA = "Mozilla/5.0 (compatible; open-data-research)"
HAC = "https://www.hacienda.gob.es"
DEBT = HAC + "/cdi/sist financiacion y deuda/informacioneells/"
OLD_DEBT = HAC + "/sgfal/dgcfel/deudaviva/"
ISPA = "https://digital.gob.es/content/dam/portal-mtdfp/funcion-publica/dgfp/ispa/ispa2025/retrib_2024/"
RENDICION = "https://www.rendiciondecuentas.es/es/observatorioderendicion/"
# Town coordinates (only to place each one on a map): Wikidata, CC0, by INE code (property P772).
COORDS = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": (
    "SELECT ?ine (SAMPLE(?lat) AS ?la) (SAMPLE(?lon) AS ?lo) WHERE { ?m wdt:P772 ?ine; p:P625/psv:P625 ?c. "
    "?c wikibase:geoLatitude ?lat; wikibase:geoLongitude ?lon. } GROUP BY ?ine")})

DEBT_FILES = {
    2013: OLD_DEBT + "deuda viva ayuntamientos 2013_v20140709.xls",
    2014: OLD_DEBT + "deuda viva ayuntamientos 2014__ovel_20150630.xls",
    2015: OLD_DEBT + "deuda viva ayuntamientos 2015__ovel_20160506.xls",
    2016: DEBT + "2016/deuda_viva_ayuntamientos_2016__ovel_20170630.xlsx",
    2017: DEBT + "2017/deuda viva ayuntamientos 201712.xls",
    2018: DEBT + "2018/deuda_viva_ayuntamientos_20181231.xls",
    2019: DEBT + "2019/deuda_viva_ayuntamientos_20191231.xls",
    2020: DEBT + "2020/deuda-viva-ayuntamientos-20201231.xls",
    2021: DEBT + "2021/deuda-viva-ayuntamientos-20211231.xlsx",
    2022: DEBT + "2022/deuda-viva-ayuntamientos-202212.xlsx",
    2023: DEBT + "2023/deuda-viva-ayuntamientos-202312.xlsx",
    2024: DEBT + "2024/deuda-viva-ayuntamientos-202412.xlsx",
    2025: DEBT + "2025/deuda-viva-ayuntamientos-202512.xlsx",
}
PMP_QUARTERS = [f"{y}-{m:02d}" for y in range(2023, 2027) for m in (3, 6, 9, 12) if "2023-06" <= f"{y}-{m:02d}" <= "2026-09"]


def sources() -> dict[str, str]:
    out: dict[str, str] = {}
    for year, url in DEBT_FILES.items():
        out[f"deuda_ayuntamientos_{year}{'.xlsx' if url.endswith('xlsx') else '.xls'}"] = url
    out["deuda_diputaciones_2025.xlsx"] = DEBT + "2025/deuda-viva-dipycab-202512.xlsx"
    for q in PMP_QUARTERS:
        out[f"pmp-{q}.xlsx"] = f"{HAC}/cdi/pmp/publicacion-pmp-{q}.xlsx"
    for name in ("retribuciones_alcaldes", "retribuciones_concejales", "ayuntamientos_sin_remitir",
                 "presidentes_diputaciones"):
        out[f"ispa2024_{name}.xlsx"] = ISPA + name + ".xlsx"
    out["ine_pobmun.zip"] = "https://www.ine.es/pob_xls/pobmun.zip"
    out["ine_diccionario26.xlsx"] = "https://www.ine.es/daco/daco42/codmun/diccionario26.xlsx"
    out["cuentas_no_rendidas.pdf"] = RENDICION + "cuentaNoRendidas2015.pdf"
    out["coordenadas_wikidata.csv"] = COORDS
    return out


MAGIC = {".csv": b"ine,", ".xlsx": b"PK", ".zip": b"PK", ".xls": b"\xd0\xcf", ".pdf": b"%PDF"}


def fetch(url: str) -> bytes:
    parts = urllib.parse.urlsplit(url)
    safe = urllib.parse.urlunsplit(parts._replace(path=urllib.parse.quote(parts.path)))
    req = urllib.request.Request(safe, headers={"User-Agent": UA, "Accept": "text/csv" if "sparql" in url else "*/*"})
    with urllib.request.urlopen(req, timeout=180) as r:  # noqa: S310 - fixed official hosts
        return r.read()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    mpath = RAW / "manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    failed = []
    for name, url in sources().items():
        if a.only and not re.search(a.only, name):
            continue
        path = RAW / name
        if path.exists() and not a.force:
            body = path.read_bytes()
        else:
            try:
                body = fetch(url)
            except Exception as e:  # noqa: BLE001 - reported below, the run continues with the rest
                failed.append(f"{name}: {e}")
                continue
            if not body.startswith(MAGIC[path.suffix]):
                failed.append(f"{name}: unexpected content ({body[:30]!r})")
                continue
            path.write_bytes(body)
        sha = hashlib.sha256(body).hexdigest()
        if manifest.get(name, {}).get("sha256") != sha:
            day = dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc).date().isoformat()
            manifest[name] = {"url": url, "sha256": sha, "bytes": len(body), "retrieved": day}
        print(f"{name}: {len(body):,} bytes")
    zpath = RAW / "ine_pobmun.zip"
    if zpath.exists() and not (RAW / "ine_pobmun" / "pobmun").exists():
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                if re.fullmatch(r"pobmun/pobmun\d\d\.xlsx?", info.filename):
                    z.extract(info, RAW / "ine_pobmun")
    mpath.write_text(json.dumps(dict(sorted(manifest.items())), ensure_ascii=False, indent=1) + "\n")
    if failed:
        print("FAILED\n  " + "\n  ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
