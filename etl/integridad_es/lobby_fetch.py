"""Downloads the official files behind the lobbies section and records where each one came from.

    .venv-integridad/bin/python etl/integridad_es/lobby_fetch.py [--only regex] [--force] [--check]

Files land in etl/data/raw/integridad/lobby/ (not versioned); `manifest.json` keeps url, sha256, size, rows and
retrieval date of each one, so any published figure can be traced to an exact official file. `--check` compares what
is on disk with the manifest and downloads nothing.

Personal data that is never stored:
- the Catalan register publishes the name, phone, e-mail and address of each group's representative: those columns are
  not requested (SOCRATA_SETS lists the organisation-level ones that are);
- the Valencian and Madrid registers come as whole files: contact columns and the names of authorised people are
  dropped before writing, and the name of a registered natural person is replaced by PERSON.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

RAW = Path("etl/data/raw/integridad/lobby")
OPEN = Path("ui/site/public/datos/lobbies")
PURPOSES = "gencat_para_que.csv"
UA = "Mozilla/5.0 (compatible; open-data-research)"
SOCRATA = "https://analisi.transparenciacatalunya.cat/resource/"
PAGE = 10_000
WORKERS = 4
PERSON = "Persona física"

GENCAT = "nom_ambit='Departaments i sector públic de la Generalitat de Catalunya'"
# file name -> (dataset id, columns or None for all, filter)
SOCRATA_SETS: dict[str, tuple[str, tuple[str, ...] | None, str]] = {
    "gencat_agenda.csv": ("hd8k-y28e", None, ""),
    # Organisation-level columns only. Left out on purpose: representative's name and surnames, e-mail, phone, street
    # address, `dades_json` (it repeats all of them) and free-text fields where people are named.
    "gencat_registro.csv": ("gwpn-de62", (
        "nom", "id_grup_interes", "identificador", "data_alta", "tipus_grup", "categoria_registre", "subcategoria_registre",
        "ambits_interes", "ambits_registre", "pressupost", "fons_p_blics", "rang_volum_anual", "volum_anual_negocis",
        "total_ingressos_clients", "contribucions", "data_modificacio", "data_max_prop_actualitzacio", "provincia", "registre"), ""),
    "gencat_cargos_obligados.csv": ("37y5-gzur", ("codi_d_informaci", "dep", "nom", "resp", "carrec", "tipologia"), ""),
    "gencat_contratos.csv.gz": ("ybgg-dgi6", (
        "codi_expedient", "numero_lot", "nom_departament_ens", "tipus_contracte", "fase_publicacio", "resultat", "es_agregada",
        "racionalitzacio_contractacio", "data_adjudicacio_contracte", "identificacio_adjudicatari", "denominacio_adjudicatari",
        "import_adjudicacio_sense"), GENCAT + " and identificacio_adjudicatari is not null and data_adjudicacio_contracte >= '2023-01-01'"),
}
# Tax numbers of legal persons only: they start with a letter A-W (K, L and M belong to natural persons).
LEGAL = "{0} >= 'A' and {0} < 'X' and not starts_with({0}, 'K') and not starts_with({0}, 'L') and not starts_with({0}, 'M')"
# file name -> (dataset id, select, where, group). Totals added up by the portal itself, one row per group.
AGGREGATES: dict[str, tuple[str, str, str, str]] = {
    "gencat_subvenciones.csv": (
        "s9xt-n979",
        "cif_beneficiari as nif,ra_social_del_beneficiari as nombre,date_extract_y(data_concessi) as anyo,"
        "tipus_d_instument_d_ajut_1 as instrumento,count(*) as n,sum(import_subvenci_pr_stec_ajut) as importe",
        "administraci_codi='001' and " + LEGAL.format("cif_beneficiari"),
        "nif,nombre,anyo,instrumento"),
    "gencat_adjudicatarios.csv": (
        "ybgg-dgi6", "identificacio_adjudicatari as nif,denominacio_adjudicatari as nombre,count(*) as n",
        GENCAT + " and identificacio_adjudicatari not like '%||%' and " + LEGAL.format("identificacio_adjudicatari"), "nif,nombre"),
}
GVA = "https://dadesobertes.gva.es/dataset/"
GVA_ACT = GVA + "073e744e-37d1-42c9-b521-48e79ccf6813/resource/"
AYTO = "https://datos.madrid.es/dataset/"
CAM = "https://datos.comunidad.madrid/dataset/68e332c4-e8ef-4f4e-8417-3b429d056fb9/resource/39b90526-8b7d-4cc3-b794-53575c4d9ce3/download/registro_transparencia_simplificado.csv"
# file name -> (url, columns kept, column that says who is a natural person and how it says it, column with the name)
CSV_SETS: dict[str, tuple[str, tuple[str, ...], tuple[str, str] | None, str]] = {
    "gva_actividades.csv": (GVA_ACT + "cc33efbd-d9ad-464f-9677-0341f7c81328/download/regia_actividades_de_influencia_actividades.csv",
                            ("id_reunion", "tipo", "fecha"), None, ""),
    "gva_actividades_grupos.csv": (GVA_ACT + "6f51d31e-db86-447f-a3c3-9a0c626c7356/download/regia_actividades_de_influencia_grupos.csv",
                                   ("id_reunion", "nombre_gi", "num_doc_identidad", "num_regia"), ("num_doc_identidad", r"^(\*|\d|[KLMXYZ]|$)"), "nombre_gi"),
    "gva_actividades_cargos.csv": (GVA_ACT + "84644298-3d37-46c1-aeda-3a4fd9da18d4/download/regia_actividades_de_influencia_altos_cargos.csv",
                                   ("id_reunion", "cargo"), None, ""),
    "gva_registro.csv": (GVA + "720f442d-e477-41ed-987a-b7d499be6076/resource/7332bd8e-103a-4669-aecc-612d68fd9f5c/download/sec_regia_grupos.csv",
                         ("nombre_gi", "num_regia", "nif", "fecha", "categoria", "subcategoria", "tipo_organizacion"),
                         ("tipo_organizacion", r"individual|f[ií]sica"), "nombre_gi"),
    "madrid_ciudad_agenda.csv": (AYTO + "300112-0-agendas-institucionales/resource/300112-1-agendas-institucionales/download",
                                 ("FECHA_DEL_EVENTO", "CARGO", "UNIDAD", "REUNION_CON_ACTIVIDAD_DE_LOBBY", "NOMBRE_DEL_LOBBY", "URL_DEL_EVENTO"), None, ""),
    "madrid_ciudad_registro.csv": (AYTO + "300297-0-registro-lobbies/resource/300297-0-registro-lobbies-csv/download",
                                   ("IDENTIFICADOR", "NOMBRE_O_RAZON_SOCIAL", "CATEGORIA", "SUBCATEGORIA", "FECHA_DE_INSCRIPCION", "FECHA_DE_BAJA", "ESTADO"),
                                   ("CATEGORIA", r"f[ií]sica"), "NOMBRE_O_RAZON_SOCIAL"),
    "madrid_comunidad_registro.csv": (CAM, ("numero_registro", "denominacion", "nif", "fecha_inscripcion", "fecha_caducidad_inscripcion", "estado_inscripcion",
                                            "categoria", "subcategoria", "actividades"), ("categoria", r"F[IÍ]SICAS|^$"), "denominacion"),
}
EU = "https://ec.europa.eu/transparencyregister/public/files/ODP/download/"
EU_MEET = "https://ec.europa.eu/transparency-initiative/meetings/data/meetings/dataxlsx?name="
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
CLM = "https://transparencia.castillalamancha.es/"
CLM_2026 = CLM + ("sites/default/files/2026-05/INFORME%20RELATIVO%20A%20LA%20ACTIVIDAD%20DE%20ASOCIACIONES%20Y%20GRUPOS%20DE%20INTER%C3%89S%20CON%20LA%20"
                  "ADMINISTRACI%C3%93N%20REGIONAL%20DE%20CASTILLA-LA%20MANCHA.%20A%C3%91O%20{}.pdf")
BOE = "https://www.boe.es/datosabiertos/api/legislacion-consolidada/id/{}/texto"
FILES: dict[str, str] = {
    "ue_registro.xls": EU + "XLS/latest",
    "ue_acreditados.xml": EU + "ACCRED_XML/latest",
    "ue_reuniones_1419.xlsx": EU_MEET + "meetingscommissionrepresentatives1419",
    "ue_reuniones_1924.xlsx": EU_MEET + "meetingscommissionrepresentatives1924",
    "ue_reuniones_2429.xlsx": EU_MEET + "meetingscommissionrepresentatives2429",
    "ue_reuniones_directivos.xlsx": EU_MEET + "meetingsdirectorgenerals",
    "eurostat_paises.json": EUROSTAT + "demo_pjan?format=JSON&sex=T&age=TOTAL&time=2025",
    "eurostat_regiones.json": EUROSTAT + "tgs00096?format=JSON&time=2025",
    "clm_registro.html": CLM + "grupos-de-interes/estadisticas-e-informes/estadisticas",
    "clm_informe_2021.pdf": CLM + "sites/default/files/documentos/pdf/20220525//informe_gi_2021.pdf",
    "clm_informe_2022.pdf": CLM + "sites/default/files/documentos/pdf/20230217//informe_gi_2022.pdf",
    "clm_informe_2023.pdf": CLM_2026.format(2023),
    "clm_informe_2024.pdf": CLM_2026.format(2024),
    "clm_informe_2025.pdf": CLM_2026.format(2025),
    "cnmc_registro.html": "https://rgi.cnmc.es/",
    "boe_rdl_21_2026.xml": BOE.format("BOE-A-2026-18148"),
    "boe_reglamento_congreso.xml": BOE.format("BOE-A-1982-5196"),
    "boe_codigo_lobbies.pdf": "https://www.boe.es/biblioteca_juridica/codigos/pdf/475_Codigo_de_Lobbies.pdf",
    "boe_disolucion_cortes.xml": "https://www.boe.es/diario_boe/xml.php?id=BOE-A-2026-20742",
    "senado_codigo_conducta.html": "https://www.senado.es/web/composicionorganizacion/senadores/codigodeConducta/index.html",
}
MAGIC = {".xls": b"\xd0\xcf", ".xlsx": b"PK", ".xml": b"<?xml", ".json": b"{", ".pdf": b"%PDF", ".html": b""}

_session = requests.Session()
_session.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})


def get(url: str, params: dict | None = None, timeout: int = 180, tries: int = 4) -> bytes:
    """GET with retries and growing waits; raises after the last one."""
    for i in range(tries):
        try:
            r = _session.get(url, params=params, timeout=timeout, headers={"Accept": "application/xml"} if "boe.es" in url else None)
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
    raise AssertionError("unreachable")


def to_csv(header: list[str], rows: list[list[str]]) -> bytes:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return out.getvalue().encode("utf-8")


def socrata_count(dataset: str, where: str = "") -> int:
    params = {"$select": "count(*) as n"} | ({"$where": where} if where else {})
    return int(json.loads(get(f"{SOCRATA}{dataset}.json", params))[0]["n"])


def socrata_csv(dataset: str, fields: tuple[str, ...] | None, where: str = "") -> tuple[bytes, int]:
    """Whole dataset as one CSV, read in stable pages; fails if there are fewer rows than the API counts."""
    total = socrata_count(dataset, where)
    base = {"$limit": PAGE, "$order": ":id"} | ({"$select": ",".join(fields)} if fields else {}) | ({"$where": where} if where else {})
    with ThreadPoolExecutor(WORKERS) as pool:
        pages = list(pool.map(lambda off: get(f"{SOCRATA}{dataset}.csv", base | {"$offset": off}), range(0, max(total, 1), PAGE)))
    rows, header = [], None
    for body in pages:
        page = list(csv.reader(io.StringIO(body.decode("utf-8"))))
        header = header or page[0]
        if page[0] != header:
            raise RuntimeError(f"{dataset}: columns changed between pages")
        rows += page[1:]
    if len(rows) < total:
        raise RuntimeError(f"{dataset}: {len(rows)} rows, the API counted {total}")
    return to_csv(header, rows), len(rows)


def socrata_group(dataset: str, select: str, where: str, group: str, size: int = 50_000) -> tuple[bytes, int]:
    """Grouped totals, page after page until one comes back short (the API cannot count the groups beforehand)."""
    rows, header, off = [], None, 0
    while True:
        body = get(f"{SOCRATA}{dataset}.csv", {"$select": select, "$where": where, "$group": group, "$order": group, "$limit": size, "$offset": off}, timeout=300)
        page = list(csv.reader(io.StringIO(body.decode("utf-8"))))
        header = header or page[0]
        rows += page[1:]
        if len(page) - 1 < size:
            break
        off += size
    return to_csv(header, rows), len(rows)


def purposes() -> tuple[bytes, int]:
    """What the public money of the organisations with a page was for: the title of each grant call and the object of each
    contract from 2023 to 2025, only for their tax numbers. The list comes from the published files (lobby_build.py)."""
    orgs, group = (list(csv.DictReader((OPEN / f).open(encoding="utf-8"))) for f in ("organizaciones-cataluna.csv", "empresas-del-mismo-grupo.csv"))
    names = {r["organizacion"] for r in orgs if r["ficha"]}
    nifs = sorted({n for r in orgs if r["ficha"] for n in r["nif"].split()} | {r["nif"] for r in group if r["organizacion"] in names and r["union_de_empresas"] != "si"})
    window, rows = "between '2023-01-01' and '2025-12-31T23:59:59'", []
    for i in range(0, len(nifs), 60):
        inside = ",".join(f"'{n}'" for n in nifs[i:i + 60])
        body, _ = socrata_group("s9xt-n979", "cif_beneficiari as nif,t_tol_convocat_ria_castell as titulo,objecte_de_la_convocat_ria as objeto,tipus_d_instument_d_ajut_1 as instrumento,sum(import_subvenci_pr_stec_ajut) as importe",
                                f"administraci_codi='001' and data_concessi {window} and cif_beneficiari in ({inside})", "nif,titulo,objeto,instrumento")
        rows += [["ayuda", r["nif"], "", r["titulo"], r["objeto"], r["instrumento"], r["importe"]] for r in csv.DictReader(io.StringIO(body.decode("utf-8")))]
        body, _ = socrata_csv("ybgg-dgi6", ("codi_expedient", "identificacio_adjudicatari", "objecte_contracte", "denominacio"), GENCAT + f" and data_adjudicacio_contracte {window} and identificacio_adjudicatari in ({inside})")
        rows += [list(x) for x in dict.fromkeys(("contrato", r["identificacio_adjudicatari"], r["codi_expedient"], r["denominacio"], r["objecte_contracte"], "", "") for r in csv.DictReader(io.StringIO(body.decode("utf-8"))))]
    return to_csv(["tipo", "nif", "expediente", "titulo", "objeto", "instrumento", "importe"], rows), len(rows)


def slim_csv(body: bytes, keep: tuple[str, ...], person: tuple[str, str] | None, name: str) -> tuple[bytes, int]:
    """Semicolon file with only the columns in `keep`; the name and tax number of natural persons are blanked."""
    src = list(csv.reader(io.StringIO(body.decode("utf-8-sig")), delimiter=";"))
    header = [h.strip() for h in src[0]]
    missing = [k for k in keep if k not in header]
    if missing:
        raise RuntimeError(f"columns not found: {missing}")
    at = [header.index(k) for k in keep]
    rows = [[r[i].strip() if i < len(r) else "" for i in at] for r in src[1:] if any(r)]
    if person:
        col, pattern = keep.index(person[0]), re.compile(person[1], re.I)
        ids = [i for i, k in enumerate(keep) if k in ("nif", "num_doc_identidad")]
        for r in rows:
            if pattern.search(r[col]):
                r[keep.index(name)] = PERSON
                for i in ids:
                    r[i] = ""
    return to_csv(list(keep), rows), len(rows)


def load_manifest() -> dict:
    path = RAW / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def record(name: str, url: str, body: bytes, **extra) -> None:
    (RAW / name).write_bytes(body)
    day = dt.datetime.now(dt.timezone.utc).date().isoformat()
    manifest = load_manifest()  # read again: another run may have added its own files meanwhile
    manifest[name] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "retrieved": day} | extra
    (RAW / "manifest.json").write_text(json.dumps(dict(sorted(manifest.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{name}: {len(body):,} bytes{', ' + format(extra['rows'], ',') + ' rows' if 'rows' in extra else ''}", flush=True)


def check() -> list[str]:
    """Problems between the files on disk and the manifest (empty list: every published figure is reproducible)."""
    manifest, bad = load_manifest(), []
    for name in [*SOCRATA_SETS, *AGGREGATES, *CSV_SETS, *FILES, PURPOSES]:
        path = RAW / name
        if name not in manifest or not path.exists():
            bad.append(f"{name}: missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != manifest[name]["sha256"]:
            bad.append(f"{name}: content is not the one in the manifest")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="regex over file names")
    ap.add_argument("--force", action="store_true", help="download again what is already on disk")
    ap.add_argument("--check", action="store_true", help="only compare the files on disk with the manifest")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    if a.check:
        bad = check()
        print("\n".join(bad) or "every file matches the manifest")
        return 1 if bad else 0
    manifest, failed = load_manifest(), []
    wanted = lambda n: re.search(a.only, n) and (a.force or n not in manifest or not (RAW / n).exists())  # noqa: E731

    def attempt(name: str, job) -> None:
        try:
            job()
        except Exception as e:  # noqa: BLE001 - reported at the end, the run goes on with the rest
            failed.append(f"{name}: {e}")

    def plain(name: str, url: str) -> None:
        body = get(url, None, 600)
        if not body.startswith(MAGIC[Path(name).suffix]):
            raise RuntimeError(f"unexpected content {body[:40]!r}")
        record(name, url, body)

    def slim(name: str) -> None:
        url, keep, person, label = CSV_SETS[name]
        body, n = slim_csv(get(url, None, 300), keep, person, label)
        record(name, url, body, rows=n, columns=list(keep))

    def whole(name: str) -> None:
        dataset, fields, where = SOCRATA_SETS[name]
        body, n = socrata_csv(dataset, fields, where)
        if name.endswith(".gz"):
            body = gzip.compress(body, 6, mtime=0)
        record(name, f"{SOCRATA}{dataset}.csv", body, rows=n, **({"query": {"where": where}} if where else {}))

    def grouped(name: str) -> None:
        dataset, select, where, group = AGGREGATES[name]
        body, n = socrata_group(dataset, select, where, group)
        record(name, f"{SOCRATA}{dataset}.csv", body, rows=n, query={"select": select, "where": where, "group": group})

    # One after another: small and plain files first, then the paged ones (each opens its own few connections).
    for name in filter(wanted, CSV_SETS):
        attempt(name, lambda: slim(name))
    for name in filter(wanted, FILES):
        attempt(name, lambda: plain(name, FILES[name]))
    for name in filter(wanted, SOCRATA_SETS):
        attempt(name, lambda: whole(name))
    for name in filter(wanted, AGGREGATES):
        attempt(name, lambda: grouped(name))
    if wanted(PURPOSES):
        def job() -> None:
            body, n = purposes()
            record(PURPOSES, f"{SOCRATA}s9xt-n979.csv y {SOCRATA}ybgg-dgi6.csv", body, rows=n)
        attempt(PURPOSES, job)
    if failed:
        print("FAILED\n  " + "\n  ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
