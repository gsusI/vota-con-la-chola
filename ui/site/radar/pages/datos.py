"""/datos/: catalogue of the open files, with their dictionary, licence and a Frictionless datapackage.json."""
from __future__ import annotations

import csv
import json

import kit
from catalog import field_for, published
from kit import Page, bullets, code, esc, fecha, join, link, num, prose, section, table

HF = "https://huggingface.co/datasets/JesusIC/vota-con-la-chola-data"
HF_LOAD = """
from datasets import load_dataset

pueblos = load_dataset("JesusIC/vota-con-la-chola-data", "municipios", split="train").to_pandas()
"""
PANDAS = """
import pandas as pd

url = "https://votaconlachola.org/datos/municipios/municipios.csv"
web = {"User-Agent": "pandas"}
pueblos = pd.read_csv(url, dtype={"ine": str}, storage_options=web)
print(pueblos[pueblos.cuenta_2024 == "no"].nlargest(10, "habitantes_2026"))
"""
DUCKDB = """
SELECT comunidad, count(*) AS sin_presentar_las_cuentas_de_2024
FROM 'https://votaconlachola.org/datos/municipios/municipios.csv'
WHERE cuenta_2024 = 'no'
GROUP BY 1 ORDER BY 2 DESC;
"""
ABOUT = {"municipios": "ayuntamientos", "galapagar": "Galapagar al detalle", "contratos": "contratos públicos", "subvenciones": "subvenciones", "lobbies": "lobbies", "enmiendas": "enmiendas", "corrupcion": "corrupción", "deberes": "deberes incumplidos", "doble-vara": "votos del Congreso", "puertas": "puertas giratorias", "carteles": "cárteles", "vetadas": "empresas vetadas", "defensa": "préstamos para armamento", "empresas": "grupos de empresas", "partidos": "cuentas de los partidos", "sueldos": "sueldos de los cargos públicos"}
TYPES = {"string": "texto", "integer": "número entero", "number": "número", "date": "fecha", "boolean": "si o no"}
JSON_TYPE = {"boolean": {"type": "boolean", "trueValues": ["si"], "falseValues": ["no"]}}


def size(n: int) -> str:
    return f"{num(n / 1e6, 1)} MB" if n >= 1e5 else f"{num(n / 1e3)} kB"


def pages(ctx):
    sets, total, package = published(ctx), 0, []
    blocks = []
    for d in sets:
        rows = []
        for path, (title, fields) in d["files"].items():
            f = ctx.public(path)
            with f.open(encoding="utf-8", newline="") as fh:
                r = csv.reader(fh)
                cols = next(r)
                n = sum(1 for _ in r)
            total += n
            rows.append((path, title, n, f.stat().st_size, cols, fields))
            package.append({"name": path.removeprefix("datos/").removesuffix(".csv").replace("/", "-"), "title": title, "path": kit.SITE + "/" + path, "format": "csv", "mediatype": "text/csv", "encoding": "utf-8", "bytes": f.stat().st_size,
                            "schema": {"fields": [{"name": c, "description": t[1], **JSON_TYPE.get(t[0], {"type": t[0]})} for c in cols for t in [field_for(c, fields) or ("string", "")]]},
                            "sources": [{"title": a, "path": b} for a, b in d["sources"]], **({"licenses": [kit.CC_BY_NC]} if kit.license_of(path) is kit.CC_BY_NC else {})})
        files = table(["Archivo", "Qué contiene", ("Filas", "n"), ("Tamaño", "n")], [[link("/" + p, p.split("/")[-1]), t + (" (sin uso comercial)" if kit.license_of(p) is kit.CC_BY_NC else ""), (num(n), n), (size(b), b)] for p, t, n, b, _, _ in rows], raw=(0,), sort=False)
        dic = "".join(f'<details class="data"><summary>Columnas de {esc(p.split("/")[-1])}</summary>'
                      + table(["Columna", "Tipo", "Qué es"], [[k, TYPES[v[0]], v[1]] for k, v in fields.items()], sort=False) + "</details>" for p, _, _, _, _, fields in rows)
        blocks.append(section(d["title"], prose(d["summary"] + (f" [Ver el análisis]({d['page']})." if d.get("page") else "")), files, dic,
                              prose(f"Actualizado el {fecha(d['updated'])}. Fuentes: " + "; ".join(f"[{a}]({b})" for a, b in d["sources"]) + "."), id=d["id"]))
    ctx.write("datos/datapackage.json", json.dumps({
        "profile": "data-package", "name": "vota-con-la-chola-integridad", "title": "Radar de integridad de España", "homepage": kit.SITE + "/datos/", "licenses": [kit.CC_BY],
        "description": f"Datos oficiales de España unidos y limpios: {join([ABOUT[d['id']] for d in sets])}.",
        "version": max(d["updated"] for d in sets), "resources": package}, ensure_ascii=False, indent=1))
    more = section("Más datos del proyecto", bullets([
        f"[Hugging Face]({HF}): estas mismas tablas en Parquet y, además, las votaciones del Congreso, los cargos, las iniciativas y los textos.",
        "[Gráficos de cuentas públicas](/visualizaciones/): cada página enlaza su tabla en CSV y JSON.",
        f"[Código fuente]({kit.REPO}): cómo se descarga, une y comprueba cada fuente. Licencia MIT."]), id="mas")
    use = section("Cómo usarlos", prose(
        f"**Son libres**: puedes copiarlos, transformarlos y publicarlos si citas «Vota Con La Chola» y la fuente oficial de cada tabla (licencia [CC BY 4.0]({kit.CC_BY['path']})). Hay una excepción: el Tribunal de Cuentas solo permite usar su información [sin fines comerciales](https://www.tcu.es/es/informacion-legal/aviso-legal/), así que sus {num(sum(kit.license_of(f) is kit.CC_BY_NC for d in sets for f in d['files']))} tablas llevan la licencia [CC BY-NC 4.0]({kit.CC_BY_NC['path']}). [Qué permite cada fuente]({kit.REPO}/blob/main/docs/legal/data-rights.md).",
        "Son archivos CSV en UTF-8, separados por comas, con punto decimal y fechas AAAA-MM-DD. Una casilla vacía significa que la fuente no da el dato; nunca se rellena con un cero.",
        "**Con Python:**"), code(PANDAS), prose(
        "**Con SQL**, en [DuckDB](https://duckdb.org/), sin descargar nada antes:"), code(DUCKDB), prose(
        f"**En Parquet**, desde [Hugging Face]({HF}), con los tipos ya puestos. Cada tabla se pide por su nombre:"), code(HF_LOAD), prose(
        "[datapackage.json](/datos/datapackage.json) describe todos los archivos y sus columnas en el formato estándar [Data Package](https://specs.frictionlessdata.io/data-package/).",
        f"¿Has visto un error? [Avísanos]({kit.REPO}/issues) con el enlace a la fuente oficial y lo corregimos."), id="uso")
    n_files = sum(len(d["files"]) for d in sets)
    p = Page(path="datos/", title="Datos abiertos: ayuntamientos, corrupción, lobbies y votos", h1=f"Descarga los datos: {n_files} tablas con {num(total)} filas, todas con su fuente oficial",
             description=f"{n_files} tablas CSV gratuitas con {num(total)} filas de datos oficiales de España, ya unidos y limpios, con diccionario de columnas y licencia abierta.",
             crumb="Datos abiertos", eyebrow="Datos abiertos", dek="Todo lo que publica esta web se puede descargar, comprobar y reutilizar. Casi todo, también con fines comerciales.",
             links=[("Cómo se hacen", "/metodologia-integridad/"), ("datapackage.json", "/datos/datapackage.json")],
             body="".join(blocks) + use + more, modified=max(d["updated"] for d in sets))
    p.ld = [{"@type": "DataCatalog", "@id": f"{kit.SITE}/datos/#catalog", "name": "Datos abiertos de Vota Con La Chola", "url": f"{kit.SITE}/datos/", "inLanguage": "es-ES", "license": "https://creativecommons.org/licenses/by/4.0/", "publisher": kit.ORG,
             "dataset": [kit.dataset_ld(d["page"].strip("/") + "/", d["title"], d["summary"], [("/" + f, "text/csv") for f in d["files"]], d["sources"], temporal=d["temporal"], modified=d["updated"], keywords=d["keywords"]) for d in sets]}]
    yield p
