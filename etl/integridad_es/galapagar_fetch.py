#!/usr/bin/env python3
"""Downloads what the deep page of Galapagar (Madrid) reads, for /municipios/madrid/galapagar/.

    .venv-integridad/bin/python etl/integridad_es/galapagar_fetch.py            # what is missing
    .venv-integridad/bin/python etl/integridad_es/galapagar_fetch.py web plenos # only some parts, and their new items
    .venv-integridad/bin/python etl/integridad_es/galapagar_fetch.py --manifest # sha256 of what is already on disk

Files, out of git, in etl/data/raw/integridad/galapagar/, each part with url, sha256 and retrieval date in manifest.json:
  web/            posts and pages of the town's web page (its public WordPress calls)
  transparencia/  every page of the transparency portal and the documents they link
  plenos/         agenda, speakers, transcript and speaking time of each council session (the calls the public video page makes)
  bocm/           every notice of the regional gazette that mentions the town, as the open JSON of each notice
  cm/             open datasets of the Comunidad de Madrid, filtered later by the town's code
  salud/          results of every health centre of the region, year by year (2014 to 2025)
  bocm_pdf/       the gazette notices quoted on the pages, as published
  ine/            income atlas by census area (2024), map of the areas and street index (2026)
  conprel/        accounts of every town hall as sent to Hacienda (2024 and 2025, Access files; unpack with accdb)

The files of plenos/ carry signed addresses of the videos: never copy an `url` of them into anything that is published.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import html
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/galapagar"
AGENT = "Mozilla/5.0 (compatible; open-data-research)"
WEB = "https://galapagar.es/wp-json/wp/v2/"
PORTAL = "https://transparencia.galapagar.es"
SESSIONS = "https://api.actadigital.com/api/public/v2"
VIDEOS = "https://videoactas.galapagar.es"
COUNCIL = "SP_MAD_MAD_P2806100J0.PLENOS."
BOCM = "https://www.bocm.es"
REGION = "https://datos.comunidad.madrid"
INE = {**{f"adrh_{t}.csv": f"https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/{t}.csv" for t in (31097, 31098, 31105, 37727)},
       "secc/seccionado_2026.zip": "https://www.ine.es/prodyser/cartografia/seccionado_2026.zip",
       "calle/caj_esp_072026.zip": "https://www.ine.es/prodyser/callejero/caj_esp/caj_esp_072026.zip"}
CONPREL = "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL/Consulta/DescargaFichero?CCAA=&TipoDato=Liquidaciones&Ejercicio={}&TipoPublicacion=Access"
DATASETS = """afiliados_por_residencia_y_rama afiliados_por_ubicacion_y_rama alquiler_medio_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000
alquiler_metro_cuadrado_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000 censo_2021_poblacion_por_estudios_nacionalidad_y_sexo
censo_2021_viviendas_familiares_por_anyo censo_2021_viviendas_familiares_por_tenencia censo_2021_viviendas_familiares_por_tipo elecciones_asamblea_votos_por_candidaturas
elecciones_asamblea elecciones_congreso_votos_por_candidaturas elecciones_congreso elecciones_locales elecciones_locales_votos_por_candidaturas
elecciones_locales_concejales_por_candidaturas_y_sexo elecciones_parlamento_europeo elecciones_parlamento_europeo_votos_por_candidaturas
hechos_conocidos_penales_por_tipologia_municipios_mayores_20000_por_municipio ibi ipvcm_base_2025_municipio irpf_base_imponible_total irpf_declaraciones_por_tramo
irpf_indicador_renta padron_por_sexo paro_registrado_sexo_municipio parque_vehiculos_por_distintivo parque_vehiculos_por_tipo presu_liq_gastos presu_liq_ingresos
rentabilidad_bruta_viviendas_arrendadas_valor_catastral_municipios_mas_20000 residentes_por_lugar_nacimiento residentes_por_nacionalidad residentes_por_rango_edad
saldo_migratorio_por_destino_y_sexo transacciones_inmobiliarias_municipio transacciones_vivienda_nueva_usada_municipio unidades_urbanas_por_uso valor_catastral_urbano
valor_tasado_vivienda_municipio_antiguedad viviendas_avs viviendas_valor_catastral_municipios_mas_20000_habitantes volumen_agua_facturado
censo_anual_vivienda_por_antiguedad centros_educativos centros_servicios_establecimientos_sanitarios alumnos_no_universitarios_por_tipo_y_regimen
alumnos_no_universitarios_general_por_tipo_y_ensenanza 501125 501127 701042 1928360 1928362 bibliotecas_publicas_prestamos_por_tipo bibliotecas_publicas_usuarios_por_tipo""".split()
# 501125 and 501127: pupils per teacher and per class; 701042, 1928360 and 1928362: public libraries, their visits and their staff
HEALTH = "https://observatorioresultados.sanidadmadrid.org/Descargas/resultados_ap_{}.csv"
NOTICES = """20231226-51 20241223-62 20241223-63 20250115-41 20250627-70 20250707-49 20250905-44 20251015-70 20251211-82 20251223-59 20251223-60 20260120-61 20260327-43
20260724-62 20260821-27 20261009-89 20261113-92 20261214-29 20261229-62""".split()
ASSEMBLY_2023 = "23a6a982-110a-4f87-859f-4c036e493aac"                       # votes of the 2023 regional election, table by table


def get(url: str, headers: dict | None = None, timeout: int = 90, tries: int = 3) -> bytes:
    error: Exception | None = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, **(headers or {})}), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - reported below with its address
            error = e
            time.sleep(1 + k)
    raise RuntimeError(f"{url}: {error}")


class Part:
    """One folder with its manifest: {file: {url, sha256, bytes, retrieved, ...}}."""

    def __init__(self, name: str) -> None:
        self.dir = RAW / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "manifest.json"
        old = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.files = old if isinstance(old, dict) else {x["file"]: {k: v for k, v in x.items() if k != "file"} for x in old}

    def note(self, name: str, url: str, blob: bytes | None = None, **more) -> None:
        f = self.dir / name
        h, n = hashlib.sha256(), 0
        if blob is None:
            with f.open("rb") as fh:
                while chunk := fh.read(1 << 20):
                    h.update(chunk)
                    n += len(chunk)
            when = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
        else:
            h.update(blob)
            n, when = len(blob), dt.date.today().isoformat()
        self.files[name] = {"url": url, "sha256": h.hexdigest(), "bytes": n, "retrieved": when, **more}

    def take(self, name: str, url: str, again: bool = False, headers: dict | None = None, **more) -> bytes | None:
        f = self.dir / name
        if f.exists() and f.stat().st_size and not again:
            if name not in self.files:
                self.note(name, url, **more)
            return None
        blob = get(url, headers)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(blob)
        self.note(name, url, blob, **more)
        return blob

    def many(self, jobs: list[tuple], workers: int = 8, again: bool = False) -> list[str]:
        bad = []
        with cf.ThreadPoolExecutor(workers) as pool:
            todo = {pool.submit(self.take, name, url, again): url for name, url in jobs}
            for t in cf.as_completed(todo):
                if t.exception():
                    bad.append(f"{todo[t]}: {t.exception()}")
        return bad

    def save(self, bad: list[str] | None = None) -> None:
        self.path.write_text(json.dumps(dict(sorted(self.files.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{self.dir.name}: {len(self.files)} files, {sum(x['bytes'] for x in self.files.values()) / 1e6:.1f} MB" + (f", {len(bad)} failed: {bad[:3]}" if bad else ""))


def web(disk: bool) -> None:
    p = Part("web")
    for kind in ("posts", "pages"):
        for n in range(1, 60):
            name, url = f"{kind}-{n}.json", f"{WEB}{kind}?per_page=100&page={n}" + ("&after=2025-01-01T00:00:00" if kind == "posts" else "")
            if disk:
                if (p.dir / name).exists():
                    p.note(name, url)
                continue
            blob = p.take(name, url, again=True)
            if len(json.loads(blob or b"[]")) < 100:
                break
    for name, url in (("categories.json", WEB + "categories?per_page=100"), ("types.json", WEB + "types")):
        p.note(name, url) if disk else p.take(name, url, again=True)
    p.save()


def slug(path: str) -> str:
    return hashlib.sha1(path.encode()).hexdigest()[:16] + ".html"


def transparencia(disk: bool) -> None:
    p, seen, bad = Part("transparencia"), {}, []
    if disk:
        seen = json.loads((p.dir / "pages.json").read_text(encoding="utf-8"))
        for path in seen:
            if (p.dir / "pages" / slug(path)).exists():
                p.note("pages/" + slug(path), PORTAL + path)
    todo = [] if disk else ["/"] + ["/b/" + b for b in "institucional economia urbanismo contratacion rrhh participacion opendata".split()]
    while todo and len(seen) < 900:
        bad += p.many([("pages/" + slug(x), PORTAL + x) for x in todo], again=True)
        texts = {x: (p.dir / "pages" / slug(x)).read_text(encoding="utf-8", errors="replace") for x in todo if (p.dir / "pages" / slug(x)).exists()}
        seen |= {x: len(t) for x, t in texts.items()}
        found = {html.unescape(h).removeprefix(PORTAL) or "/" for t in texts.values() for h in re.findall(r'href="([^"#]+)', t)}
        todo = sorted(h for h in found if h.startswith("/") and not h.startswith(("/doc/", "/static", "/theme", "/admin", "/buscar", "//")) and h not in seen)
    docs = {}
    for path in seen:
        f = p.dir / "pages" / slug(path)
        if f.exists():
            for h in re.findall(r'href="(/doc/[^"]+)"', f.read_text(encoding="utf-8", errors="replace")):
                docs.setdefault(h, path)
    if disk:
        for h, path in docs.items():
            if (p.dir / "docs" / h.rsplit("/", 1)[1]).exists():
                p.note("docs/" + h.rsplit("/", 1)[1], PORTAL + h, page=PORTAL + path)
    else:
        (p.dir / "pages.json").write_text(json.dumps(seen, indent=1), encoding="utf-8")
        bad += p.many([("docs/" + h.rsplit("/", 1)[1], PORTAL + h) for h in docs])
    p.save(bad)


def plenos(disk: bool) -> None:
    p, head = Part("plenos"), {"Origin": VIDEOS, "Referer": VIDEOS + "/"}
    listed = p.dir / "sesiones.json"
    if not disk:
        every = []
        for n in range(1, 40):
            page = json.loads(get(f"{SESSIONS}/sesiones?page={n}", head))["data"]
            every += page["data"]
            if n >= page["pagination"]["totalPages"]:
                break
        if every:
            listed.write_text(json.dumps(every, ensure_ascii=False), encoding="utf-8")
    p.note("sesiones.json", SESSIONS + "/sesiones?page=1")
    for s in json.loads(listed.read_text(encoding="utf-8")):
        code = s["info"]["id"].rsplit(".", 1)[1]
        url = f"{SESSIONS}/sesiones/detalle?Pleno={COUNCIL}{code}"
        if not disk or (p.dir / f"{code}.json").exists():
            p.take(f"{code}.json", url, headers=head)
    p.save()


def bocm(disk: bool) -> None:
    p, ids = Part("bocm"), set()
    if disk:
        ids = {f.stem.removeprefix("BOCM-") for f in p.dir.glob("BOCM-*.json")}
    else:
        def page(job: tuple) -> tuple[list[str], int]:
            a, b, n = job
            url = f"{BOCM}/advanced-search/p/field_bulletin_field_date/date__{a}/field_bulletin_field_date_1/date__{b}/busqueda/Galapagar/search_api_aggregation_2/Galapagar" + (f"/page/{n}" if n else "")
            t = get(url).decode("utf-8", "replace")
            last = re.search(r'class="pager-last"><a[^>]*?/page/(\d+)"', t)
            return re.findall(r'/bocm-(\d{8}-\d+(?:-\d+)?)"', t), int(last[1]) if last else 0
        halves = [(a, b, 0) for y in range(2021, dt.date.today().year + 1) for a, b in ((f"01-01-{y}", f"30-06-{y}"), (f"01-07-{y}", f"31-12-{y}"))]
        with cf.ThreadPoolExecutor(8) as pool:
            first = list(pool.map(page, halves))
            more = [(a, b, n) for (a, b, _), (_, last) in zip(halves, first) for n in range(1, last + 1)]
            for found, _ in [*first, *pool.map(page, more)]:
                ids |= set(found)
    url = lambda i: f"{BOCM}/boletin/CM_Orden_BOCM/{i[:4]}/{i[4:6]}/{i[6:8]}/BOCM-{i}.json"  # noqa: E731
    p.save(p.many([(f"BOCM-{i}.json", url(i)) for i in sorted(ids)]))


def cm(disk: bool) -> None:
    p, bad = Part("cm"), []

    def one(dataset: str) -> None:
        meta = json.loads(get(f"{REGION}/api/3/action/package_show?id={dataset}"))["result"]
        files = [r for r in meta["resources"] if (r.get("format") or "").lower() == "csv"][:3]
        for k, r in enumerate(files):
            name = (f"{dataset}{f'_{k}' if k else ''}.csv") if dataset != ASSEMBLY_2023 else f"asamblea_2023_{'cand' if 'candidaturas' in r['url'] else 'mesa'}.csv"
            p.take(name, r["url"], again=not disk, title=meta["title"], page=f"{REGION}/catalogo/dataset/{dataset}", license=meta.get("license_title"))

    with cf.ThreadPoolExecutor(8) as pool:
        todo = {pool.submit(one, d): d for d in ([ASSEMBLY_2023] if disk else [*DATASETS, ASSEMBLY_2023])}
        for t in cf.as_completed(todo):
            if t.exception():
                bad.append(f"{todo[t]}: {t.exception()}")
    p.save(bad)


def ine(disk: bool) -> None:
    p = Part("ine")
    for name, url in INE.items():
        p.note(name, url) if disk else p.take(name, url)
    p.save()


def conprel(disk: bool) -> None:
    p = Part("conprel")
    for y in (2024, 2025):
        p.note(f"liq_{y}.zip", CONPREL.format(y)) if disk else p.take(f"liq_{y}.zip", CONPREL.format(y))
    p.save()


def salud(disk: bool) -> None:
    p, bad = Part("salud"), []
    for y in range(2014, dt.date.today().year):
        name = f"resultados_ap_{y}.csv"
        if not disk:
            bad += p.many([(name, HEALTH.format(y))])
        elif (p.dir / name).exists():
            p.note(name, HEALTH.format(y))
    p.save(bad)


def bocm_pdf(disk: bool) -> None:
    p = Part("bocm_pdf")
    jobs = [(f"BOCM-{i}.PDF", f"{BOCM}/boletin/CM_Orden_BOCM/{i[:4]}/{i[4:6]}/{i[6:8]}/BOCM-{i}.PDF") for i in NOTICES]
    p.save(p.many([j for j in jobs if not disk or (p.dir / j[0]).exists()], workers=4))


PARTS = {"web": web, "transparencia": transparencia, "plenos": plenos, "bocm": bocm, "bocm_pdf": bocm_pdf, "cm": cm, "salud": salud, "ine": ine, "conprel": conprel}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*", choices=[*PARTS, []], help="all of them by default")
    ap.add_argument("--manifest", action="store_true", help="only write down what is already on disk")
    a = ap.parse_args()
    for name in a.parts or PARTS:
        PARTS[name](a.manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
