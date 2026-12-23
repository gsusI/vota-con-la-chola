"""The open tables of /datos/ for the Hugging Face dataset: typed Parquet, one config per table, and the card that presents them.

Files, columns, types and sources come from the data dictionary of the site (ui/site/radar/catalog.py), so nothing is
described twice. The card keeps the technical part written by scripts/publicar_hf_snapshot.py under its own heading.
"""
from __future__ import annotations

import fnmatch
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
SITE = "https://votaconlachola.org"
REPO_URL = "https://github.com/gsusI/vota-con-la-chola"
PREFIX = "tablas"
MARK = "<!-- copia tecnica de la base de datos -->"
TITLE = "Datos públicos de España: ayuntamientos, contratos, corrupción, lobbies, sueldos, partidos y votos"
TAGS = ("spain", "politics", "government", "corruption", "public-procurement", "lobbying", "party-finance", "municipalities", "parliament", "transparency", "open-data")


def datasets() -> list[dict]:
    """Entries of the dictionary whose section is live and whose files are on disk."""
    if str(RADAR) not in sys.path:
        sys.path.insert(0, str(RADAR))
    import build
    import catalog

    return catalog.published(build.Ctx(ROOT / "ui" / "site" / "out"))


def config_name(path: str) -> str:
    """datos/municipios/pago-a-proveedores.csv -> municipios-pago-a-proveedores; datos/municipios/municipios.csv -> municipios."""
    parts = path.removeprefix("datos/").removesuffix(".csv").split("/")
    return "-".join(p for i, p in enumerate(parts) if i == 0 or p != parts[i - 1])


def field_for(column: str, fields: dict[str, tuple[str, str]]) -> tuple[str, str]:
    return fields.get(column) or next((v for k, v in fields.items() if "*" in k and fnmatch.fnmatch(column, k)), ("string", ""))


def export(dest: Path) -> list[dict[str, Any]]:
    """Writes <dest>/<config>.parquet and returns [{name, dataset, title, rows, path}] in the order of the dictionary."""
    import pyarrow as pa
    import pyarrow.csv as pc
    import pyarrow.parquet as pq

    kinds = {"string": pa.string(), "integer": pa.int64(), "number": pa.float64(), "date": pa.date32(), "boolean": pa.bool_()}
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for d in datasets():
        for path, (title, fields) in d["files"].items():
            src = ROOT / "ui" / "site" / "public" / path
            with src.open(encoding="utf-8") as fh:
                columns = fh.readline().rstrip("\n").split(",")
            types = {c: kinds[field_for(c, fields)[0]] for c in columns}
            table = pc.read_csv(src, parse_options=pc.ParseOptions(newlines_in_values=True), convert_options=pc.ConvertOptions(
                column_types=types, strings_can_be_null=True, null_values=[""], true_values=["si", "sí"], false_values=["no"]))
            table = table.cast(pa.schema([pa.field(c, types[c], metadata={"description": field_for(c, fields)[1]}) for c in columns]))
            name = config_name(path)
            pq.write_table(table, dest / f"{name}.parquet", compression="zstd")
            out.append({"name": name, "dataset": d["id"], "title": title, "rows": table.num_rows, "path": f"{PREFIX}/{name}.parquet",
                        "non_commercial": path.startswith(sys.modules["kit"].NON_COMMERCIAL)})   # kit comes with the dictionary
    return out


def _n(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def front_matter(tables: list[dict], snapshot_configs: str) -> str:
    lines = ["---", "language:", "- es", "license: other", "license_name: cc-by-4.0-y-condiciones-de-cada-fuente", f"license_link: {REPO_URL}/blob/main/docs/legal/data-rights.md",
             f'pretty_name: "{TITLE}"', "tags:", *(f"- {t}" for t in TAGS), "configs:"]
    for i, t in enumerate(tables):
        lines += [f'- config_name: "{t["name"]}"', *(["  default: true"] if i == 0 else []), "  data_files:", "  - split: train", "    path:", f'    - "{t["path"]}"']
    return "\n".join(lines) + "\n" + snapshot_configs + "---\n"


def intro(tables: list[dict], repo: str) -> str:
    sets = datasets()
    updated, rows = max(d["updated"] for d in sets), sum(t["rows"] for t in tables)
    limited = ", ".join(f"`{t['name']}`" for t in tables if t.get("non_commercial"))
    court = f"Excepción: las del Tribunal de Cuentas ({limited}) llevan [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.es), porque el Tribunal solo autoriza el uso no comercial. " if limited else ""
    out = ["", f"# {TITLE}", "",
           f"**English.** Official public data from Spain, cleaned, joined and typed: every town hall (mayor, party, pay, debt, days to pay suppliers, accounts filed), public contracts by body and company, bid rigging fines, corruption cases in court, pardons, lobby meetings, revolving doors, pay of politicians, party money, missed legal deadlines and votes in Congress. {len(tables)} tables, {rows:,} rows, every column described and every source linked. Updated {updated}. Column names are in Spanish.", "",
           f"**Español.** Datos oficiales de España, limpios, unidos y con tipos: {len(tables)} tablas y {_n(rows)} filas, con cada columna descrita y cada fuente enlazada. Son los mismos que usa [votaconlachola.org]({SITE}/). Actualizado el {updated}.", "",
           "## Empezar", "", "```python", "from datasets import load_dataset", "", f'pueblos = load_dataset("{repo}", "municipios", split="train").to_pandas()',
           'print(pueblos.groupby("comunidad")["deuda_2025"].sum().sort_values(ascending=False))', "```", "",
           "Sin descargar nada, con [DuckDB](https://duckdb.org/):", "", "```sql",
           "-- Ayuntamientos que no han presentado las cuentas de 2024, por partido de la alcaldía", "SELECT familia_partido, count(*) AS ayuntamientos",
           f"FROM 'hf://datasets/{repo}/{PREFIX}/municipios.parquet'", "WHERE cuenta_2024 = false GROUP BY 1 ORDER BY 2 DESC;", "```", "", "## Tablas", ""]
    for d in sets:
        mine = [t for t in tables if t["dataset"] == d["id"]]
        out += [f"### {d['title']}", "", f"{d['summary']} [Ver el análisis]({SITE}{d['page']}).", "", "| Tabla | Qué contiene | Filas |", "|---|---|---:|",
                *(f"| `{t['name']}` | {t['title'].replace('|', '/')} | {_n(t['rows'])} |" for t in mine), "",
                "Fuentes: " + "; ".join(f"[{a}]({b})" for a, b in d["sources"]) + ".", ""]
    out += ["## Antes de usarlos", "",
            "- **Son hechos de registros oficiales, no acusaciones.** Que un dato se salga de lo normal no prueba ninguna irregularidad.",
            "- **Una casilla vacía significa que la fuente no da el dato.** Nunca se rellena con un cero.",
            "- **Los particulares que contratan con la Administración no aparecen**, solo se cuentan. Las empresas figuran con su NIF.",
            f"- **Cómo se hace cada tabla y qué no puede decir:** [metodología]({SITE}/metodologia-integridad/). La descripción de cada columna viaja en los metadatos del Parquet y en [datapackage.json]({SITE}/datos/datapackage.json).",
            f"- **¿Un error?** [Avísanos]({REPO_URL}/issues) con el enlace a la fuente oficial.", "",
            "## Licencia y cita", "",
            f"Las tablas de `{PREFIX}/` se publican con licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es): cita «Vota Con La Chola» y la fuente oficial de la tabla. {court}El resto conserva las condiciones de cada fuente ([detalle]({REPO_URL}/blob/main/docs/legal/data-rights.md)).", "",
            "```bibtex", "@misc{votaconlachola,", "  title  = {Vota Con La Chola: datos públicos de España}, ", f"  year   = {{{updated[:4]}}},", f"  url    = {{{SITE}/datos/}},", f"  note   = {{Actualizado el {updated}}}", "}", "```", "",
            "## Copia técnica de la base de datos", "", MARK, ""]
    return "\n".join(out)


def compose(readme: str, tables: list[dict], repo: str) -> str:
    """Puts the open tables first and keeps the snapshot configs and the technical text of `readme`."""
    if not readme.startswith("---\n"):
        raise ValueError("the dataset card has no front matter")
    _, front, body = readme.split("---\n", 2)
    blocks = re.findall(r"^- config_name:.*\n(?:  .*\n)+", front, re.M)
    snapshot = "".join(b for b in blocks if f'"{PREFIX}/' not in b)
    technical = body.split(MARK, 1)[-1]
    technical = re.sub(r"^# .*\n", "", technical.lstrip("\n"), count=1)
    return front_matter(tables, snapshot) + intro(tables, repo) + "\n" + technical.strip("\n") + "\n"
