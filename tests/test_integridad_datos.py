"""Every open table under /datos/: described column by column, well formed, and without the id of a private person."""
from __future__ import annotations

import csv
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ui/site/radar"))

import catalog  # noqa: E402
import kit  # noqa: E402

PUBLIC = ROOT / "ui/site/public"
# DNI (8 digits and a letter) and NIE (X, Y, Z): ids of people. Companies and public bodies start with another letter.
PERSON = re.compile(r"(?<![A-Z0-9])(?:\d{8}[A-HJ-NP-TV-Z]|[XYZ]\d{7}[A-Z]|[KLM]\d{7}[A-Z0-9])(?![A-Z0-9])")
NUMBER = re.compile(r"-?\d+(\.\d+)?([eE][-+]?\d+)?$")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")


class OpenTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sets = catalog.DATASETS + catalog.extra()
        cls.files = {path: fields for d in cls.sets for path, (_, fields) in d["files"].items()}
        # A slice that is not finished yet is not in the catalogue and its section is not live.
        live = {s["href"].strip("/") for s in kit.SECTIONS if s["live"]}
        cls.ready = {f"datos/{p.name}/" for p in (PUBLIC / "datos").iterdir() if p.is_dir() and any(f.startswith(f"datos/{p.name}/") for f in cls.files)}
        cls.live = live

    def tables(self):
        for path in sorted((PUBLIC / "datos").rglob("*.csv")):
            rel = path.relative_to(PUBLIC).as_posix()
            if any(rel.startswith(r) for r in self.ready):
                yield rel, path

    def test_every_table_and_column_is_described(self) -> None:
        for rel, path in self.tables():
            self.assertIn(rel, self.files, f"{rel} no está en el catálogo")
            with path.open(encoding="utf-8", newline="") as fh:
                header = next(csv.reader(fh))
            self.assertEqual(len(header), len(set(header)), rel)
            for column in header:
                self.assertIsNotNone(catalog.field_for(column, self.files[rel]), f"{rel}: columna sin describir: {column}")

    def test_catalogue_describes_nothing_that_is_gone(self) -> None:
        for d in self.sets:
            for rel, (_, fields) in d["files"].items():
                path = PUBLIC / rel
                if not path.is_file():
                    self.assertNotIn(d["page"].strip("/").split("/")[0], self.live, f"{rel}: en el catálogo, sin fichero y con la sección publicada")
                    continue
                with path.open(encoding="utf-8", newline="") as fh:
                    header = next(csv.reader(fh))
                for name in fields:
                    self.assertTrue(any(h == name or (name.endswith("*") and h.startswith(name[:-1])) for h in header), f"{rel}: {name} ya no existe")

    def test_values_match_their_type_and_no_person_id_leaks(self) -> None:
        for rel, path in self.tables():
            with path.open(encoding="utf-8", newline="") as fh:
                rows = csv.reader(fh)
                header = next(rows)
                kinds = [catalog.field_for(c, self.files[rel])[0] for c in header]
                ids = [i for i, c in enumerate(header) if c.startswith("nif")]
                for n, row in enumerate(rows, 2):
                    self.assertEqual(len(row), len(header), f"{rel}:{n}")
                    for i in ids:
                        self.assertIsNone(PERSON.search(row[i]), f"{rel}:{n}: {header[i]} lleva el documento de una persona")
                    for i, (value, kind) in enumerate(zip(row, kinds)):
                        if not value:
                            continue
                        ok = NUMBER.match(value) if kind in ("integer", "number") else DATE.match(value) if kind == "date" else value in ("si", "no") if kind == "boolean" else True
                        self.assertTrue(ok, f"{rel}:{n}: {header[i]} = {value!r} no es {kind}")
                        if kind == "integer":
                            self.assertNotIn(".", value, f"{rel}:{n}: {header[i]} = {value!r} no es entero")


if __name__ == "__main__":
    unittest.main()
