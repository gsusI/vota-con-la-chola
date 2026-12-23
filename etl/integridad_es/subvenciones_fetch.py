#!/usr/bin/env python3
"""Downloads the official files behind /subvenciones/ (who receives public grants, and with how much competition).

    .venv-integridad/bin/python etl/integridad_es/subvenciones_fetch.py                    # what is missing
    .venv-integridad/bin/python etl/integridad_es/subvenciones_fetch.py --only grandes     # some groups
    .venv-integridad/bin/python etl/integridad_es/subvenciones_fetch.py --refresh          # again, everything
    .venv-integridad/bin/python etl/integridad_es/subvenciones_fetch.py --check            # sha256 of what is on disk

Almost everything comes from the open API of the national subsidies database (BDNS, infosubvenciones.es). Its terms allow
reuse, also commercial, with the source and without distorting the data. Files stay out of git, compressed, in
etl/data/raw/integridad/subvenciones/ with a manifest: address, sha256, bytes and retrieval time.

Groups, in this order:
  grandes        every beneficiary with 100,000 EUR or more in a year, and its total (2022 onwards)
  sanciones      the register of final penalties for very serious infringements
  recuentos      how many grants and calls the database holds, by year and level of government
  entes          the State inventory of public sector bodies, with their tax id: tells a public company from a private one
  europa         subsidies paid by all administrations as a share of GDP, by country (Eurostat, national accounts)
  organos        the tree of bodies that use the database
  locales        every call registered by local bodies since the database went public, 2014 onwards
  cuentas        the settled budgets of town halls for YEAR (Ministry of Finance), to see who spends on aid
  textos         the two rules behind the analysis, the manual that defines each kind of call, and the yearly reports of the
                 State auditor (IGAE), whose table of finished checks the build step quotes
  concesiones    every grant of YEARS to an organisation, one by one (1.2 million rows in 2024). The database withdraws the
                 names of private people at the end of the year after the grant, so years that old have organisations only
  convocatorias  the form of each call of YEAR: does it compare the applications, or is it a direct award? One request per
                 call, so only the calls that add up to COVER of the money of each level, and a random sample of the others
  solos          how many beneficiaries have the direct awards that gave out only part of their budget in YEAR: the number, not who
  fichas         every grant since 2022 of the organisations that get a page of their own, and the form of their largest ones
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import gzip
import hashlib
import io
import json
import random
import re
import sys
import tempfile
import threading
import time
import unicodedata
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from etl.integridad_es.subvenciones_grupos import FOLLOWED  # noqa: E402

RAW = ROOT / "etl/data/raw/integridad/subvenciones"
API = "https://www.infosubvenciones.es/bdnstrans/api/"
UA = "Mozilla/5.0 (compatible; open-data-research)"
WORKERS, PAUSE = 2, 0.3                     # two at a time, with a rest: the database is shared with everybody
YEAR, YEARS, FIRST = 2024, (2023, 2024), 2022
SIZE = 10_000
BUSY = b"ERR_MANTENIMIENTO"
LEVELS = {"C": "ESTADO", "A": "AUTONOMICA", "L": "LOCAL", "O": "OTROS"}
COVER = {"ESTADO": 0.98, "AUTONOMICA": 0.97, "LOCAL": 0.90, "OTROS": 0.98}     # town halls make tens of thousands of tiny calls
SAMPLE, SEED = 700, 2026
GROUPS = ("grandes", "sanciones", "recuentos", "entes", "europa", "organos", "locales", "cuentas", "textos", "concesiones", "convocatorias", "solos", "fichas")
PUBLIC = 2014                               # first year with calls in the database
PAGE_FROM = 10_000_000                      # EUR of grants since FIRST for an organisation to have a page of its own
PRIVATE = "ABCDFGNRUVW"                     # first letter of the tax id: companies, associations, foundations, churches... and no people
TOP = 15                                    # largest grants, and calls, of each organisation that are looked up
APART = re.compile(r"retribucion especifica|recore", re.I)      # the yearly payment to renewable plants set by law
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/gov_10a_main?format=JSON&lang=EN&unit=PC_GDP&sector=S13&na_item=D3PAY&sinceTimePeriod=2015"
INVENTORY = "https://www.pap.hacienda.gob.es/Invente2/api/EntidadesSPI"
ACCOUNTS = "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL/Consulta/DescargaFichero?CCAA=&TipoDato=Liquidaciones&Ejercicio={}&TipoPublicacion=Access"
HELP = "https://www.oficinavirtual.pap.hacienda.gob.es/sitios/oficinavirtual/es-ES/CatalogoSistemasInformacion/TESEOnet/Documents/"
IGAE = "https://www.igae.pap.hacienda.gob.es/sitios/igae/es-ES/QuienesSomos/Documents/"
LOCAL = threading.local()


def session() -> requests.Session:
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
        LOCAL.s.headers.update({"User-Agent": UA, "Accept": "application/json"})
    return LOCAL.s


def full(path: str) -> str:
    return path if path.startswith("https://") else API + path


def is_json(body: bytes) -> bool:
    """The gateway in front of the database now and then answers 200 with a notice of its own instead of the data."""
    try:
        json.loads(body)
        return True
    except ValueError:                          # not UTF-8, or not JSON
        return False


def call(path: str, tries: int = 5) -> bytes:
    """GET with retries on network errors, 429 and 5xx. Any other refusal stops: it is reported, not evaded."""
    last = ""
    for k in range(tries):
        try:
            r = session().get(full(path), timeout=300, headers={"Accept": "*/*"} if path.startswith("https://") else {})
            if r.status_code < 400 and BUSY not in r.content[:200] and (path.startswith("https://") or is_json(r.content)):
                return r.content
            last = f"HTTP {r.status_code}, {len(r.content)} bytes that are not the answer"
            if BUSY in r.content[:200]:               # answered with 200: wait, do not insist
                last = "database under maintenance"
                time.sleep(120)
            if r.status_code >= 400 and r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            last = type(e).__name__
        time.sleep(3 * (k + 1) ** 2)
    raise RuntimeError(f"{last} {full(path)}")


class Store:
    def __init__(self, refresh: bool) -> None:
        self.path = RAW / "manifest.json"
        self.items = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else {}
        self.mine: dict[str, dict] = {}
        self.refresh, self.lock = refresh, threading.Lock()

    def put(self, name: str, path: str, body: bytes) -> None:
        f = RAW / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(gzip.compress(body, 6, mtime=0) if name.endswith(".gz") else body)
        with self.lock:
            self.items[name] = self.mine[name] = {"url": full(path), "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

    def get(self, name: str, path: str) -> dict | list:
        if (RAW / name).is_file() and name in self.items and not self.refresh:
            return read(name)
        body = call(path)
        data = json.loads(body)
        self.put(name, path, body)
        time.sleep(PAUSE)
        return data

    def file(self, name: str, path: str, starts: bytes = b"") -> Path:
        """A document that is not JSON. A page of excuses instead of the document stops the run."""
        if not (RAW / name).is_file() or name not in self.items or self.refresh:
            body = call(path)
            if not body.startswith(starts):
                raise RuntimeError(f"{full(path)} did not answer with the expected kind of file")
            self.put(name, path, body)
            time.sleep(PAUSE)
        return RAW / name

    def save(self) -> None:
        """Adds to the manifest what this run has fetched. Two runs of different groups can work at the same time."""
        RAW.mkdir(parents=True, exist_ok=True)
        with (RAW / ".lock").open("w") as lock, self.lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            disk = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else {}
            self.path.write_text(json.dumps(dict(sorted((disk | self.mine).items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def read(name: str) -> dict | list:
    body = (RAW / name).read_bytes()
    return json.loads(gzip.decompress(body) if name.endswith(".gz") else body)


def spanish(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def pages(st: Store, stem: str, path: str) -> int:
    """All the pages of one search, one after another: each may take the server half a minute, and it gives up at one minute.
    The order is by a unique field, so that no row falls between two pages."""
    first = st.get(f"{stem}-00.json.gz", f"{path}&page=0&pageSize={SIZE}")
    with ThreadPoolExecutor(1) as ex:
        list(ex.map(lambda p: st.get(f"{stem}-{p:02d}.json.gz", f"{path}&page={p}&pageSize={SIZE}"), range(1, first["totalPages"])))
    return first["totalElements"]


def grandes(st: Store) -> None:
    years = [y["id"] for y in st.get("grandes/anios.json", "grandesbeneficiarios/anios?vpd=GE")]
    for y in years:
        n = pages(st, f"grandes/{y}", f"grandesbeneficiarios/busqueda?vpd=GE&anios={y}&order=beneficiario&direccion=asc")
        print(f"  {y}: {n} beneficiaries")


def sanciones(st: Store) -> None:
    d = st.get("sanciones.json", "sanciones/busqueda?vpd=GE&page=0&pageSize=10000")
    print(f"  {d['totalElements']} penalties")


def recuentos(st: Store) -> None:
    """Only the totals are kept: one row per query comes back, and it may name a private person."""
    if (RAW / "recuentos.json").is_file() and not st.refresh:
        return
    out: dict[str, dict] = defaultdict(dict)
    for kind in ("concesiones", "convocatorias"):
        out[kind]["todas"] = json.loads(call(f"{kind}/busqueda?vpd=GE&page=0&pageSize=1"))["totalElements"]
        for y in range(FIRST, dt.date.today().year + 1):
            for code, level in LEVELS.items():
                out[kind][f"{y}-{level}"] = json.loads(call(f"{kind}/busqueda?vpd=GE&page=0&pageSize=1&fechaDesde=01/01/{y}&fechaHasta=31/12/{y}&tipoAdministracion={code}"))["totalElements"]
                time.sleep(PAUSE)
    st.put("recuentos.json", "concesiones/busqueda", json.dumps(out, ensure_ascii=False, indent=1).encode())


def concesiones(st: Store) -> None:
    for y in YEARS:
        total = 0
        for m in range(1, 13):
            a = dt.date(y, m, 1)
            b = dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1)
            total += pages(st, f"concesiones/{y}-{m:02d}", f"concesiones/busqueda?vpd=GE&fechaDesde={spanish(a)}&fechaHasta={spanish(b)}&order=codConcesion&direccion=asc")
            st.save()
        print(f"  {y}: {total} grants", flush=True)


def entes(st: Store) -> None:
    print(f"  {len(st.get('entes.json.gz', INVENTORY)['EntidadesSPI'])} public bodies")


def europa(st: Store) -> None:
    st.get("eurostat-d3.json", EUROSTAT)


def organos(st: Store) -> None:
    for code, level in LEVELS.items():
        st.get(f"organos-{level}.json.gz", f"organos?vpd=GE&idAdmon={code}")


def locales(st: Store) -> None:
    for y in range(PUBLIC, dt.date.today().year + 1):
        n = pages(st, f"locales/{y}", f"convocatorias/busqueda?vpd=GE&tipoAdministracion=L&fechaDesde=01/01/{y}&fechaHasta=31/12/{y}&order=numeroConvocatoria&direccion=asc")
        print(f"  {y}: {n} calls of local bodies", flush=True)
    for i in namesakes():
        st.get(f"locales/organo-{i}.json.gz", f"convocatorias/busqueda?vpd=GE&tipoAdministracion=L&organos={i}&page=0&pageSize={SIZE}&order=numeroConvocatoria&direccion=asc")


def namesakes() -> list[int]:
    """Bodies of the towns that share their name with a town of another province: the list of calls gives the name only."""
    by: dict[str, list] = defaultdict(list)
    for province in read("organos-LOCAL.json.gz"):
        for town in province.get("children") or []:
            by[town["descripcion"]].append([b["id"] for b in town.get("children") or []])
    return sorted(i for groups in by.values() if len(groups) > 1 for ids in groups for i in ids)


def cuentas(st: Store) -> None:
    """The Ministry publishes an Access file inside a zip. Only the spending by chapter and by the articles on aid is kept."""
    small = f"cuentas/liquidaciones-{YEAR}.json.gz"
    path = ACCOUNTS.format(YEAR)
    z = st.file(f"cuentas/liquidaciones-{YEAR}.zip", path, b"PK")
    if (RAW / small).is_file() and not st.refresh:
        return
    from access_parser import AccessParser          # only needed here; pure Python, slow (about three minutes)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(io.BytesIO(z.read_bytes())) as f:
            name = next(n for n in f.namelist() if n.lower().endswith(".accdb"))
            db = AccessParser(f.extract(name, tmp))
        who, eco = db.parse_table("tb_inventario"), db.parse_table("tb_economica")
    out = {i: {"code": c.strip(), "name": n.strip(), "people": int(float(p or 0)), "state": s, "g": {}} for i, c, n, p, s in zip(who["idente"], who["codente"], who["nombreente"], who["poblacion"], who["estado"])}
    for i, kind, c, eur in zip(eco["idente"], eco["tipreig"], eco["cdcta"], eco["importer"]):
        c = c.strip()
        if kind == "G" and i in out and (len(c) == 1 or c in ("47", "48", "77", "78")):
            out[i]["g"][c] = float(eur or 0)
    st.put(small, path, json.dumps(sorted(out.values(), key=lambda r: r["code"]), ensure_ascii=False).encode())
    print(f"  {len(out)} local bodies with accounts for {YEAR}")


LAW = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{}/texto"           # the text in force, not the one first published
TEXTS = {"ley-38-2003.xml": LAW.format("BOE-A-2003-20977"), "rd-130-2019.xml": LAW.format("BOE-A-2019-4671"),
         "manual-convocatorias.pdf": HELP + "Manual%20BDNS%20Registro%20de%20convocatorias.pdf", "preguntas-2023.pdf": HELP + "RESPUESTAS%20FRECUENTES%20BDNS%20FAQ%202023%20-.pdf"}
REPORTS = {2013: "MemoriaFinal%28accesible%293.pdf", 2014: "Memoria_2014%20-%20okay.pdf", 2015: "Memoria_2015%20-%20oksubir0806.pdf", 2016: "MIGAE_VFinal.pdf",
           2017: "Memoria2017_Imagen_Institucional%20-%20Accesible.pdf", 2018: "Memoriadefinitiva2018%20-subir.pdf", 2019: "Memoria_2019.pdf", 2020: "Memoria%202020.pdf",
           2021: "220630%20memoria%202021.pdf", 2022: "Memoria%20IGAE%202022.pdf", 2023: "MEMORIAIGAE_2023.pdf", 2024: "Memoria%20IGAE-2024.pdf", 2025: "Memoria%20IGAE%202025.pdf"}


def textos(st: Store) -> None:
    for name, url in TEXTS.items():
        st.file(f"textos/{name}", url, b"%PDF" if name.endswith("pdf") else b"<?xml")
    for y, name in REPORTS.items():
        st.file(f"textos/memoria-igae-{y}.pdf", IGAE + name, b"%PDF")


def grants(year: int = YEAR):
    """The grants on disk, one by one."""
    for f in sorted((RAW / "concesiones").glob(f"{year}-*.json.gz")):
        yield from read(f"concesiones/{f.name}")["content"]


def chosen() -> dict[str, tuple[str, str]]:
    """Calls to look up: number -> (level, why). By level, the largest ones until COVER of the money, and SAMPLE of the rest at random."""
    money: dict[str, float] = defaultdict(float)
    level: dict[str, str] = {}
    for g in grants():
        money[g["numeroConvocatoria"]] += g["ayudaEquivalente"] or 0
        level[g["numeroConvocatoria"]] = g["nivel1"]
    out = {}
    for lv in sorted(set(level.values())):
        mine = sorted((c for c in money if level[c] == lv), key=lambda c: (-money[c], c))
        goal, run, big = COVER[lv] * sum(money[c] for c in mine), 0.0, []
        for c in mine:
            if run >= goal:
                break
            run += money[c]
            big.append(c)
        rest = sorted(set(mine) - set(big))
        out |= {c: (lv, "grande") for c in big} | {c: (lv, "muestra") for c in random.Random(f"{SEED}-{lv}").sample(rest, min(SAMPLE, len(rest)))}
        print(f"  {lv}: {len(mine)} calls, {len(big)} hold {COVER[lv]:.0%} of the money, {len(rest)} smaller")
    return out


KEEP = ("codigoBDNS", "organo", "fechaRecepcion", "tipoConvocatoria", "presupuestoTotal", "mrr", "descripcion", "tiposBeneficiarios", "instrumentos", "descripcionFinalidad", "descripcionBasesReguladoras",
        "urlBasesReguladoras", "sePublicaDiarioOficial", "abierto")


def lines(name: str) -> dict[str, dict]:
    return {r["codigoBDNS"]: r for r in map(json.loads, gzip.decompress((RAW / name).read_bytes()).decode().splitlines())} if (RAW / name).is_file() else {}


def look_up(st: Store, name: str, want: dict[str, str]) -> None:
    """One request per call. Its form goes to one compressed file of lines, written every few hundred so that it can stop and go on."""
    done = {} if st.refresh else lines(name)
    todo = [c for c in want if c not in done]
    print(f"  {len(want)} calls to read, {len(todo)} missing", flush=True)

    def one(c: str) -> None:
        d = json.loads(call(f"convocatorias?numConv={c}&vpd=GE"))
        with st.lock:
            done[c] = {k: d.get(k) for k in KEEP} | {"codigoBDNS": c, "por": want[c]}
        time.sleep(PAUSE)

    for i in range(0, len(todo), 600):
        with ThreadPoolExecutor(WORKERS) as ex:
            list(ex.map(one, todo[i:i + 600]))
        st.put(name, "convocatorias?numConv={código}&vpd=GE", "\n".join(json.dumps(done[c], ensure_ascii=False) for c in sorted(done)).encode())
        st.save()
        print(f"  {min(i + 600, len(todo))} of {len(todo)}", flush=True)


def convocatorias(st: Store) -> None:
    look_up(st, f"convocatorias-{YEAR}.jsonl.gz", {c: why for c, (_, why) in chosen().items()})


# In the State inventory without a tax id; matched by their exact name with the beneficiaries of the database
PUBLIC_WITHOUT_ID = {"A13716923", "A10638591", "G87450532", "A72668635", "A72668536", "B44579332", "G44565000", "G67897074", "A37290269", "G01829738", "G02928349", "A72744337", "B71460646"}


def public_ids() -> set[str]:
    """Tax ids of the public sector: every body of the State inventory (INVENTE), whatever administration it belongs to."""
    return PUBLIC_WITHOUT_ID | {n for x in read("entes.json.gz")["EntidadesSPI"] if (n := (x.get("nif") or "").strip().upper())}


def with_page() -> list[str]:
    """Tax ids of the private organisations with PAGE_FROM or more since FIRST, plus the ones followed for what they are (unions, employers)."""
    total: dict[str, float] = defaultdict(float)
    for f in sorted((RAW / "grandes").glob("20*.json.gz")):
        for r in read(f"grandes/{f.name}")["content"]:
            total[r["beneficiario"].split(" ", 1)[0]] += r["ayudaETotal"] or 0
    public = public_ids()
    big = {n for n, v in total.items() if v >= PAGE_FROM and n[:1] in PRIVATE and len(n) == 9 and n not in public}
    return sorted(big | set(FOLLOWED))


def solos(st: Store) -> None:
    """Calls without a competition whose only grant of YEAR is smaller than their budget: others may have received the rest in
    another year. Only the number of beneficiaries of each call is kept, never who they are."""
    forms = lines(f"convocatorias-{YEAR}.jsonl.gz")
    who, money = defaultdict(set), defaultdict(float)
    for g in grants():
        who[g["numeroConvocatoria"]].add(g["beneficiario"].split(" ", 1)[0])
        money[g["numeroConvocatoria"]] += g["importe"] or 0
    want = sorted(c for c, r in forms.items() if "instrumental" in (r["tipoConvocatoria"] or "") and len(who[c]) == 1 and money[c] < 0.9 * (r["presupuestoTotal"] or 0))
    out = {} if st.refresh or not (RAW / "solos.json").is_file() else read("solos.json")
    todo = [c for c in want if c not in out]
    print(f"  {len(want)} calls, {len(todo)} missing", flush=True)

    def one(c: str) -> None:
        rows = json.loads(call(f"concesiones/busqueda?vpd=GE&numeroConvocatoria={c}&page=0&pageSize=1000"))
        out[c] = max(len({g["beneficiario"] for g in rows["content"]}), 1 if rows["totalPages"] < 2 else 1000)
        time.sleep(PAUSE)
    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(one, todo))
    st.put("solos.json", "concesiones/busqueda?vpd=GE&numeroConvocatoria={código}", json.dumps(dict(sorted(out.items())), indent=1).encode())


def largest(grants: list[dict]) -> set[str]:
    """The calls of an organisation worth a look: those of its TOP largest grants and the TOP that gave it the most, all their
    grants together. The latter leave out what the pages keep apart, tax breaks and the yearly payment to renewable plants."""
    money: dict[str, float] = defaultdict(float)
    for g in grants:
        if g["instrumento"].strip() != "VENTAJA FISCAL" and not APART.search(unicodedata.normalize("NFD", g["convocatoria"] or "").encode("ascii", "ignore").decode()):
            money[g["numeroConvocatoria"]] += g["ayudaEquivalente"] or 0
    first = sorted(grants, key=lambda g: (-(g["ayudaEquivalente"] or 0), g["id"]))[:TOP]
    return {g["numeroConvocatoria"] for g in first} | set(sorted(money, key=lambda c: (-money[c], c))[:TOP])


def fichas(st: Store) -> None:
    who = with_page()
    print(f"  {len(who)} organisations", flush=True)
    with ThreadPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(lambda n: st.get(f"fichas/{n}.json.gz", f"concesiones/busqueda?vpd=GE&nifCif={n}&page=0&pageSize={SIZE}&order=codConcesion&direccion=asc"), who))
    st.save()
    known, want, folk = lines(f"convocatorias-{YEAR}.jsonl.gz"), {}, defaultdict(list)
    for n, r in zip(who, rows):
        folk[FOLLOWED.get(n, n)] += r["content"]
    for grants in [r["content"] for r in rows] + list(folk.values()):           # each organisation, and each union or employers' body as a whole
        for c in largest(grants):
            if c not in known:
                want[c] = "ficha"
    look_up(st, "convocatorias-fichas.jsonl.gz", dict(sorted(want.items())))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    st = Store(a.refresh)
    if a.check:
        bad = []
        for n, r in st.items.items():
            f = RAW / n
            body = f.read_bytes() if f.is_file() else b""
            if not body or hashlib.sha256(gzip.decompress(body) if n.endswith(".gz") else body).hexdigest() != r["sha256"]:
                bad.append(n)
        print(f"{len(st.items)} files, {len(bad)} missing or changed {bad[:5]}")
        return bool(bad)
    for g in GROUPS:
        if a.only and g not in a.only.split(","):
            continue
        t = time.time()
        print(g, flush=True)
        try:
            globals()[g](st)
        finally:
            st.save()
        print(f"  done in {time.time() - t:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
