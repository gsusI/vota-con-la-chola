#!/usr/bin/env python3
"""Downloads the official files behind /financiacion-partidos/ (public money of the parties and their audited accounts).

    .venv-integridad/bin/python etl/integridad_es/partidos_fetch.py                 # what is missing
    .venv-integridad/bin/python etl/integridad_es/partidos_fetch.py --only boe,ine  # some groups
    .venv-integridad/bin/python etl/integridad_es/partidos_fetch.py --refresh       # again, everything
    .venv-integridad/bin/python etl/integridad_es/partidos_fetch.py --check         # sha256 of what is on disk

Raw files stay out of git (etl/data/raw/integridad/partidos/) with a manifest: url, sha256, bytes, retrieval time. The build
copies that manifest to ui/site/public/datos/partidos/fuentes.csv, which is versioned.

Groups: bdns (national subsidies database, category «partidos políticos»), boe (quarterly State payments, results of the
general elections, orders and decrees), law (consolidated texts), tcu (reports of the Court of Auditors), sanciones (its lists
of sanctioning procedures), observatorio (who filed accounts, by year), nif (the same query by the tax number of each body
that appears in the subsidies database), ine (consumer prices and population) and pares (study of the European Parliament with
the share of public money in the income of the parties of each member state).

A file already on disk and not in the manifest is registered with its own date (it was downloaded by hand with the same URL).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/partidos"
UA = "Mozilla/5.0 (compatible; open-data-research)"
WORKERS = 3
LOCAL = threading.local()

BDNS = "https://www.infosubvenciones.es/bdnstrans/api/partidospoliticos/busqueda?vpd=GE&page={}&pageSize=1000&order=fechaConcesion&direccion=asc"
BOE, LAW = "https://www.boe.es/diario_boe/xml.php?id={}", "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{}/texto"
TCU = "https://www.tcu.es/export/sites/portal/repositorio2/INFORME/{}/I{}.pdf"
LISTS = "https://www.tcu.es/export/sites/portal/.galleries/Documentos-oficiales/Partidos-politicos/Procedimientos-sancionadores-contabilidad-{}.pdf"
OBS = "https://www.cuentaspartidospoliticos.es/es/observatorio-de-rendicion/index.html"

# Quarterly notices of the Ministry of the Interior: (quarter, yearly running costs, security). There is no notice of the first
# quarter of 2024 on its own: the one of the second quarter adds up both.
NOTICES = (("2021T4", "BOE-A-2022-2157", "BOE-A-2022-2158"), ("2022T1", "BOE-A-2022-6483", "BOE-A-2022-6484"), ("2022T2", "BOE-A-2022-11571", "BOE-A-2022-11572"),
           ("2022T3", "BOE-A-2022-17148", "BOE-A-2022-16961"), ("2022T4", "BOE-A-2023-1748", "BOE-A-2023-1749"), ("2023T1", "BOE-A-2023-9264", "BOE-A-2023-9265"),
           ("2023T2", "BOE-A-2023-16357", "BOE-A-2023-16358"), ("2023T3", "BOE-A-2023-21273", "BOE-A-2023-21274"), ("2023T4", "BOE-A-2024-1838", "BOE-A-2024-1839"),
           ("2024T2", "BOE-A-2024-14502", "BOE-A-2024-14503"), ("2024T3", "BOE-A-2024-20886", "BOE-A-2024-20887"), ("2024T4", "BOE-A-2025-693", "BOE-A-2025-694"),
           ("2025T1", "BOE-A-2025-7942", "BOE-A-2025-7943"), ("2025T2", "BOE-A-2025-13293", "BOE-A-2025-13292"), ("2025T3", "BOE-A-2025-20240", "BOE-A-2025-20241"),
           ("2025T4", "BOE-A-2026-1645", "BOE-A-2026-1646"), ("2026T1", "BOE-A-2026-8397", "BOE-A-2026-8348"), ("2026T2", "BOE-A-2026-15282", "BOE-A-2026-15283"),
           ("2026T3", "BOE-A-2026-21209", "BOE-A-2026-21210"))
RESULTS = {"2019": "BOE-A-2019-18147", "2023": "BOE-A-2023-18907"}          # official results; 2019 with the correction published on 18 December 2019
ORDERS = {"2026-subvencion-electoral": "BOE-A-2026-20962", "2026-decreto-adelantos": "BOE-A-2026-20977", "2026-convocatoria": "BOE-A-2026-20742"}
LAWS = {"BOE-A-2007-13022": "Ley Orgánica 8/2007, sobre financiación de los partidos políticos", "BOE-A-1985-11672": "Ley Orgánica 5/1985, del Régimen Electoral General",
        "BOE-A-2002-12756": "Ley Orgánica 6/2002, de Partidos Políticos", "BOE-A-2003-20977": "Ley 38/2003, General de Subvenciones"}
REPORTS = {1262: 2017, 1378: 2020, 1468: 2022, 1532: 2023, 1573: 2024, 1711: 2026, 1616: 2025}      # number: year of approval, as in the address
SANCTIONS = ("ordinaria", "electoral-2015", "electoral-2019", "electoral-2023")
OBS_YEARS, OBS_KINDS = (2025, 2022, 2019, 2016), "PDC"                       # each page shows that year and the two before it; parties, federations, coalitions
INE = "https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/{}?date=20140101:20261231"
PRICES = {"ipc-media-anual.json": INE.format("IPC278296"), "ipc-mensual.json": INE.format("IPC290751"), "poblacion.json": INE.format("ECP320")}
PEERS = "https://www.europarl.europa.eu/RegData/etudes/STUD/2021/694836/IPOL_STU%282021%29694836_EN.pdf"

STATIC = {
    "boe": [(f"boe/{i}.xml", BOE.format(i)) for q in NOTICES for i in q[1:]] + [(f"boe/{i}.xml", BOE.format(i)) for i in (*RESULTS.values(), *ORDERS.values())],
    "law": [(f"leyes/{i}.xml", LAW.format(i)) for i in LAWS],
    "tcu": [(f"tcu/I{n}.pdf", TCU.format(y, n)) for n, y in REPORTS.items()],
    "sanciones": [(f"tcu/sanciones-{k}.pdf", LISTS.format(k)) for k in SANCTIONS],
    "ine": list(PRICES.items()),
    "pares": [("pares/parlamento-europeo-2021.pdf", PEERS)],
}
GROUPS = ("bdns", *STATIC, "observatorio", "nif")
MAGIC = {"xml": b"<", "pdf": b"%PDF", "json": (b"{", b"["), "html": b"<"}


def session() -> requests.Session:
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
        LOCAL.s.headers.update({"User-Agent": UA})
    return LOCAL.s


def call(url: str, form: dict | None = None, tries: int = 4) -> bytes:
    """GET (or a form POST) with retries on network errors, 429 and 5xx. Any other refusal stops: it is reported, not evaded."""
    last = ""
    for k in range(tries):
        try:
            accept = {"Accept": "application/xml"} if "/datosabiertos/" in url else {}          # the BOE's API answers 400 without it
            r = session().post(url, data=form, timeout=120) if form else session().get(url, timeout=180, headers=accept)
            if r.status_code < 400:
                return r.content
            last = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            last = type(e).__name__
        time.sleep(2 * (k + 1))
    raise RuntimeError(f"{last} {url}")


class Store:
    def __init__(self, refresh: bool) -> None:
        self.path = RAW / "manifest.json"
        self.items = json.loads(self.path.read_text()) if self.path.is_file() else {}
        self.refresh, self.lock, self.errors = refresh, threading.Lock(), []

    def record(self, name: str, url: str, body: bytes, when: float, form: dict | None = None) -> None:
        rec = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": dt.datetime.fromtimestamp(when, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        if form:
            rec["post"] = form
        with self.lock:
            self.items[name] = rec

    def get(self, name: str, url: str, form: dict | None = None) -> bytes:
        path = RAW / name
        if path.is_file() and not self.refresh:
            body = path.read_bytes()
            if name not in self.items:
                self.record(name, url, body, path.stat().st_mtime, form)
            return body
        body = call(url, form)
        if not body.lstrip().startswith(MAGIC[name.rsplit(".", 1)[1]]):
            raise RuntimeError(f"unexpected content: {url}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        self.record(name, url, body, time.time(), form)
        return body

    def many(self, jobs: list[tuple]) -> None:
        def one(job: tuple) -> None:
            try:
                self.get(*job)
            except Exception as e:                                                         # noqa: BLE001 (every failure is listed at the end)
                self.errors.append(f"{job[0]}: {e}")
        with ThreadPoolExecutor(WORKERS) as ex:
            list(ex.map(one, jobs))

    def save(self) -> None:
        RAW.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(dict(sorted(self.items.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def bdns(st: Store) -> None:
    first = json.loads(st.get("bdns/pagina-00.json", BDNS.format(0)))
    st.many([(f"bdns/pagina-{p:02d}.json", BDNS.format(p)) for p in range(1, first["totalPages"])])


def grants() -> list[dict]:
    return [r for f in sorted((RAW / "bdns").glob("pagina-*.json")) for r in json.loads(f.read_text(encoding="utf-8"))["content"]]


def form(kind: str, year: int, nif: str = "") -> dict:
    return {"tipoFormacion": kind, "denominacion": "", "nif": nif, "ejercicio": str(year), "searchElement": "1"}


def observatorio(st: Store) -> None:
    st.many([(f"observatorio/{k}{y}.html", OBS, form(k, y)) for k in OBS_KINDS for y in OBS_YEARS])


def status(body: bytes) -> list[dict]:
    """Rows of the platform's table: name and status by year. Only the text of the cells is read."""
    from lxml import html as LH
    out = []
    for tab in LH.fromstring(body, parser=LH.HTMLParser(encoding="utf-8")).xpath('//table[@id="observatorio_rendicions"]'):
        rows = [[re.sub(r"\s+", " ", c.text_content()).strip() for c in tr.xpath("./td|./th")] for tr in tab.xpath(".//tr")]
        years = [re.search(r"\d{4}", c) for c in rows[0]]
        for r in rows[1:]:
            out.append({"nombre": r[1], "estado": {y.group(0): c for y, c in zip(years, r) if y}})
    return out


def nif(st: Store) -> None:
    """One query per tax number of the subsidies database: is it a registered party, and did it file? Kept as one small file."""
    name = "observatorio/por-nif.json"
    if (RAW / name).is_file() and not st.refresh:
        return
    numbers = sorted({r["beneficiario"].split(" ", 1)[0] for r in grants()})
    numbers = [n for n in numbers if re.fullmatch(r"[A-HJNP-SUVW]\d{7}[0-9A-J]", n)]       # bodies only, never a natural person

    def ask(n: str) -> tuple[str, list]:
        got: dict = {}
        for y in (2025, 2022):
            for row in status(call(OBS, form("P", y, n))):
                got.setdefault(row["nombre"], {}).update(row["estado"])
            if not got:
                break
            time.sleep(0.1)
        return n, [{"nombre": k, "estado": v} for k, v in got.items()]
    with ThreadPoolExecutor(WORKERS) as ex:
        out = dict(ex.map(ask, numbers))
    body = json.dumps(out, ensure_ascii=False, indent=0).encode()
    (RAW / name).parent.mkdir(parents=True, exist_ok=True)
    (RAW / name).write_bytes(body)
    st.record(name, OBS, body, time.time(), {"tipoFormacion": "P", "ejercicio": "2025 y 2022", "nif": f"{len(numbers)} números de la BDNS, uno por consulta"})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    st = Store(a.refresh)
    if a.check:
        bad = [n for n, r in st.items.items() if not (RAW / n).is_file() or hashlib.sha256((RAW / n).read_bytes()).hexdigest() != r["sha256"]]
        raise SystemExit(f"{len(st.items)} files, {len(bad)} missing or changed {bad[:5]}" if bad else 0)
    todo = [g for g in GROUPS if not a.only or g in a.only.split(",")]
    for g in todo:
        t0, before = time.time(), len(st.items)
        try:
            {"bdns": bdns, "observatorio": observatorio, "nif": nif}[g](st) if g not in STATIC else st.many(STATIC[g])
        except Exception as e:                                                             # noqa: BLE001
            st.errors.append(f"{g}: {e}")
        st.save()
        print(f"{g}: +{len(st.items) - before} files, {time.time() - t0:.0f} s", flush=True)
    for e in st.errors:
        print("ERROR", e)
    raise SystemExit(1 if st.errors else 0)


if __name__ == "__main__":
    main()
