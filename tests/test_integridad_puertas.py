"""/puertas-giratorias/: reading traps of the official files, totals that must add up, and the figures the pages quote.

Offline: small fixtures for the parsing, and the published files (ui/site/radar/data and ui/site/public/datos) for the rest.
The checks that need the raw files or the contracts database are skipped when these are not on disk.
"""
from __future__ import annotations

import csv
import html
import importlib.util
import json
import re
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
OPEN = ROOT / "ui" / "site" / "public" / "datos" / "puertas"
RAW = ROOT / "etl" / "data" / "raw" / "integridad" / "puertas"
sys.path.insert(0, str(RADAR))

import kit  # noqa: E402
from pages import puertas as P  # noqa: E402

READY = find_spec("duckdb") and find_spec("openpyxl")


class Ctx:
    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))

    def public(self, rel: str) -> Path:
        return ROOT / "ui" / "site" / "public" / rel


DATA = Ctx().data("puertas.json")
ROWS, META = DATA["rows"], DATA["meta"]
PAGES = {p.path: p for p in P.pages(Ctx())}
TEXT = {path: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.body))) for path, p in PAGES.items()}


def build_module():
    sys.path.insert(0, str(ROOT / "etl" / "integridad_es"))
    spec = importlib.util.spec_from_file_location("puertas_build", ROOT / "etl" / "integridad_es" / "puertas_build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(READY, "needs the environment of the integrity slices")
class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.b = build_module()

    def test_names_keep_their_particles_and_the_full_stop_typo(self) -> None:
        self.assertEqual(self.b.person("GARCIA DE LA PEÑA, ANA"), "Ana Garcia de la Peña")
        self.assertEqual(self.b.person("FERNANDEZ PEREZ. MARIA"), "Maria Fernandez Perez")
        self.assertEqual(self.b.person("RUIZ-GALLARDON GOMEZ, LUIS"), "Luis Ruiz-Gallardon Gomez")

    def test_one_destination_text_one_key(self) -> None:
        self.assertEqual(self.b.key("Consejo  asesor de ACME, S.L."), self.b.key("CONSEJO ASESOR DE ACME, S.L."))
        self.assertNotEqual(self.b.key("ACME"), self.b.key("ACME 2"))

    def test_index_membership_depends_on_the_day(self) -> None:
        p = {"type": "energia", "group": "Técnicas Reunidas", "to": "Técnicas Reunidas"}
        self.assertTrue(self.b.in_ibex({**p, "granted": "2018-01-30"}))
        self.assertFalse(self.b.in_ibex({**p, "granted": "2020-01-30"}))
        self.assertFalse(self.b.in_ibex({"type": "fundaciones", "group": "Iberdrola", "to": "Fundación Iberdrola", "granted": "2018-06-29"}))

    @unittest.skipUnless((RAW / "moncloa-xlegislatura.html").is_file(), "raw files not on disk")
    def test_ministers_who_left_by_government(self) -> None:
        self.assertEqual(self.b.ministers("2026-04-28"), {"Rajoy": 24, "Sánchez": 34})


class Totals(unittest.TestCase):
    def test_rows_people_and_years_add_up(self) -> None:
        self.assertEqual(len(ROWS), META["permits"])
        self.assertEqual(len({r["name"] for r in ROWS}), META["people"])
        self.assertEqual(sum(n for _, n in DATA["years"]), META["permits"])
        self.assertEqual(sum(t["permits"] for t in DATA["types"]), META["permits"])
        self.assertEqual(sum(o["permits"] for o in DATA["origins"]), META["permits"])

    def test_matches_the_count_the_commission_quotes(self) -> None:
        """597 permits from 2014 to April 2025: note 110 of the 2026 Rule of Law report on Spain."""
        self.assertEqual(sum(r["granted"] <= "2025-04-30" for r in ROWS), 597)

    def test_open_table_is_the_same_list(self) -> None:
        with (OPEN / "autorizaciones.csv").open(encoding="utf-8", newline="") as f:
            table = list(csv.DictReader(f))
        self.assertEqual([(t["nombre"], t["destino"], t["fecha_autorizacion"]) for t in table], [(r["name"], r["to"], r["granted"]) for r in ROWS])
        self.assertEqual(sum(t["empresa_del_ibex35"] == "sí" for t in table), META["ibex_permits"])

    def test_no_private_person_in_a_destination(self) -> None:
        for r in ROWS:
            self.assertFalse(re.search(r"\b(?:Don|Doña|D\.|Dña\.|D\.ª|Sr\.|Sra\.)\s", r["to"]), r["to"])

    def test_half_years_are_complete(self) -> None:
        seen = [(h["year"], h["half"]) for h in DATA["halves"]]
        self.assertEqual(seen, sorted(set(seen)))
        self.assertEqual(len(seen), 2 * (seen[-1][0] - 2015) + seen[-1][1])
        self.assertEqual(sum(h["left_assets"] for h in DATA["halves"]), META["departures"])


class Pages(unittest.TestCase):
    def test_every_page_carries_the_limits_and_the_official_source(self) -> None:
        for path, p in PAGES.items():
            self.assertTrue("Un permiso no es una falta" in TEXT[path], path)
            self.assertTrue(P.PORTAL in p.body, path)
            self.assertTrue(len(p.title) <= 60, f"{path}: {len(p.title)}")
            self.assertTrue(110 <= len(p.description) <= 175, f"{path}: {len(p.description)}")

    def test_figures_of_the_hub(self) -> None:
        text = TEXT["puertas-giratorias/"]
        ibex = {r["name"] for r in ROWS if r["ibex"]}
        for said in (f"a {META['people']} personas", "3,3 %", "21 de 29", f"{len(ibex)} personas, con permiso para una empresa del Ibex 35", "De 22 resúmenes, 21 no lo dicen", "2.096 declaraciones"):
            self.assertTrue(said in text, said)

    def test_ten_half_years_without_proceedings(self) -> None:
        self.assertTrue(all(h["opened_office"] == 0 for h in DATA["halves"][-10:]))
        self.assertEqual(DATA["halves"][-11]["opened_office"], 1)

    def test_ministers_page_uses_both_denominators(self) -> None:
        text = TEXT["puertas-giratorias/ministros/"]
        for gov in ("Rajoy", "Sánchez"):
            n = len({r["name"] for r in ROWS if r["gov"] == gov})
            self.assertTrue(f"{n} de {META['ministers_left'][gov]}" in text, gov)

    def test_no_accusing_words(self) -> None:
        """A permit is an official approval: the pages may not call it a breach, a bribe or a favour."""
        for path, text in TEXT.items():
            found = re.findall(r"\b(?:corrupt\w+|sospechos\w+|soborn\w+|ilegal\w*|favores|enchuf\w+|a cambio de|premio|recompensa)\b", text, re.I)
            self.assertEqual(found, [], path)

    def test_defence_table_links_only_to_real_company_pages(self) -> None:
        for name, page in P.COMPANY.items():
            self.assertIn(name, DATA["defence"]["by"], name)
            self.assertEqual(page, kit.slug(page))


if __name__ == "__main__":
    unittest.main()
