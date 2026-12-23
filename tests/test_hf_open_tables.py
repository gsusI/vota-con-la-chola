"""Open tables on Hugging Face: same rows and columns as the CSV files, typed and described, and a card that keeps the snapshots."""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from publicdata_publish import open_tables as o

try:
    import pyarrow.parquet as pq
except ImportError:
    pq = None

OLD = """---
language:
- es
license: other
configs:
- config_name: "parties"
  data_files:
  - split: train
    path:
    - "snapshots/2026-10-12/parquet/parties/*.parquet"
- config_name: "municipios"
  default: true
  data_files:
  - split: train
    path:
    - "tablas/municipios.parquet"
---

# Vota Con La Chola - Snapshots ETL

Texto técnico con `latest.json`.
"""
TABLES = [{"name": "municipios", "dataset": "municipios", "title": "Una fila por municipio", "rows": 8132, "path": "tablas/municipios.parquet"}]


class Card(unittest.TestCase):
    def test_open_tables_go_first_and_the_snapshot_part_stays(self):
        card = o.compose(OLD, TABLES, "someone/data")
        front, body = card.split("---\n", 2)[1:]
        self.assertEqual(front.count("- config_name:"), 2)   # the old copy of the open table is replaced, not repeated
        self.assertLess(front.index('"municipios"'), front.index('"parties"'))
        self.assertEqual(front.count("default: true"), 1)
        self.assertTrue(body.startswith(f"\n# {o.TITLE}\n"))
        self.assertTrue(body.rstrip().endswith("Texto técnico con `latest.json`."))
        self.assertNotIn("# Vota Con La Chola - Snapshots ETL", body)

    def test_the_card_says_which_tables_exclude_commercial_use(self):
        self.assertNotIn("BY-NC", o.compose(OLD, TABLES, "someone/data"))
        limited = [*TABLES, {"name": "partidos-sanciones", "dataset": "partidos", "title": "Multas", "rows": 1, "path": "tablas/partidos-sanciones.parquet", "non_commercial": True}]
        self.assertIn("(`partidos-sanciones`) llevan [CC BY-NC 4.0]", o.compose(OLD, limited, "someone/data"))

    def test_writing_the_card_twice_changes_nothing(self):
        once = o.compose(OLD, TABLES, "someone/data")
        self.assertEqual(o.compose(once, TABLES, "someone/data"), once)

    def test_config_names_are_short_and_unique(self):
        self.assertEqual(o.config_name("datos/municipios/municipios.csv"), "municipios")
        self.assertEqual(o.config_name("datos/municipios/pago-a-proveedores.csv"), "municipios-pago-a-proveedores")
        names = [o.config_name(f) for d in o.datasets() for f in d["files"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreater(len(names), 50)


@unittest.skipIf(pq is None, "pyarrow not installed")
class Tables(unittest.TestCase):
    def test_every_table_keeps_its_rows_and_describes_its_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            tables = {t["name"]: t for t in o.export(Path(tmp))}
            for d in o.datasets():
                for path in d["files"]:
                    with (o.ROOT / "ui/site/public" / path).open(encoding="utf-8", newline="") as fh:
                        rows = csv.reader(fh)
                        columns, n = next(rows), sum(1 for _ in rows)
                    schema = pq.read_schema(Path(tmp, f"{o.config_name(path)}.parquet"))
                    self.assertEqual((tables[o.config_name(path)]["rows"], schema.names), (n, columns), path)
                    for f in schema:
                        self.assertTrue((f.metadata or {}).get(b"description"), f"{path}: {f.name} has no description")


if __name__ == "__main__":
    unittest.main()
