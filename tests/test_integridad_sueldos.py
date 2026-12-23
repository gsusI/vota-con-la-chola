"""/sueldos-politicos/: reading traps of the official lists and gazette notices, totals that must add up, and the figures the pages quote.

Offline: small fixtures with invented names for the parsing, and the published files for the rest. The checks that need the
raw files are skipped when these are not on disk.
"""
from __future__ import annotations

import csv
import html
import json
import re
import statistics
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
OPEN = ROOT / "ui" / "site" / "public" / "datos" / "sueldos"
RAW = ROOT / "etl" / "data" / "raw" / "integridad" / "sueldos"
sys.path.insert(0, str(RADAR))

import kit  # noqa: E402
from pages import sueldos as S  # noqa: E402

READY = find_spec("openpyxl") and find_spec("requests")


class Ctx:
    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))

    def public(self, rel: str) -> Path:
        return ROOT / "ui" / "site" / "public" / rel


DATA = Ctx().data("sueldos.json")
D = S.Data(Ctx())
PAGES = {p.path.removeprefix("sueldos-politicos/"): p for p in S.pages(Ctx())}
TEXT = {path: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.body))).replace("\xa0", " ").replace("\u202f", " ") for path, p in PAGES.items()}


def rows(name: str) -> list[dict]:
    with (OPEN / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@unittest.skipUnless(READY, "needs the environment of the integrity slices")
class Reading(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        sys.path.insert(0, str(ROOT / "etl" / "integridad_es"))
        import sueldos_bienes
        import sueldos_build
        import sueldos_ley
        cls.b, cls.w, cls.law = sueldos_build, sueldos_bienes, sueldos_ley

    def test_amounts_with_both_decimal_marks(self) -> None:
        self.assertEqual(self.b.money("95.943,96 €"), 95943.96)
        self.assertEqual(self.b.money("95943.96"), 95943.96)
        self.assertIsNone(self.b.money("sin dato"))

    def test_posts_lose_seniority_and_dates(self) -> None:
        self.assertEqual(self.b.label("DIRECTORA GENERAL DE COMERCIO (8T)(*)"), "Directora General de Comercio")
        self.assertNotIn("2024", self.b.label("Subsecretario de Industria (desde 12/03/2024)"))

    def test_a_date_marks_part_of_the_year_unless_it_is_the_whole_year(self) -> None:
        self.assertTrue(self.b.PARTIAL.search("SUBSECRETARIO (hasta 14/06)"))
        self.assertTrue(self.b.WHOLE.search("SUBSECRETARIO (del 01/01 al 31/12)"))
        self.assertFalse(self.b.PARTIAL.search("SUBSECRETARIO DE DEFENSA (7T)"))

    def test_kind_of_post(self) -> None:
        for post, body, kind in (("PRESIDENTE DEL GOBIERNO", "", "presidente"), ("MINISTRA DE SANIDAD", "Ministerio de Sanidad", "ministros"), ("SECRETARIA DE ESTADO DE COMERCIO", "Ministerio de Economía", "secretarios"),
                                 ("DIRECTOR GERENTE", "Mutuas", "mutuas"), ("EMBAJADORA EN ALGUN PAIS", "Ministerio de Asuntos Exteriores", "embajadas"), ("DIRECTOR DEL GABINETE DE LA MINISTRA", "Ministerio de Sanidad", "gabinetes"),
                                 ("SECRETARIO GENERAL TECNICO", "Ministerio de Sanidad", "direcciones"), ("PRESIDENTA", "Empresa Inventada, S.A.", "organismos")):
            self.assertEqual(self.b.kind(post, body), kind, post)

    def test_unknown_broken_letters_stop_the_build(self) -> None:
        self.assertEqual(self.b.repair("Uni\u00a2n"), "Unión")
        with self.assertRaises((SystemExit, KeyError)):
            self.b.repair("Palabra\ufffdnueva")

    def test_budget_acts_in_pesetas_and_in_euros(self) -> None:
        old = "Presidente del Gobierno 10.000.000 Vicepresidente del Gobierno 9.000.000 Ministro del Gobierno 8.000.000 Secretario de Estado 7.000.000"
        self.assertEqual(self.law.printed(old, "x")["president"], round(10_000_000 / 166.386, 2))
        self.assertEqual(self.law.printed(old, "x")["secretary"], round(7_000_000 / 166.386, 2))
        both = "Presidente del Gobierno 13.292.736 79.890,95 Vicepresidente del Gobierno 12.000.000 72.121,45 Ministro del Gobierno 11.000.000 66.111,33"
        self.assertEqual(self.law.printed(both, "x")["president"], 79890.95)

    def test_names_match_whatever_the_order_and_the_accents(self) -> None:
        self.assertTrue(self.w.same(self.w.words("PÉREZ EJEMPLO, ANA"), self.w.words("Ana Perez Ejemplo")))
        self.assertFalse(self.w.same(self.w.words("Ana Pérez Ejemplo"), self.w.words("Luis Gómez Muestra")))

    @unittest.skipUnless((RAW / "manifest.json").is_file(), "raw files not on disk")
    def test_every_quoted_amount_is_in_its_document(self) -> None:
        self.assertEqual(len(self.b.offices()), len(DATA["offices"]))
        self.b.check_congress()


class Totals(unittest.TestCase):
    def test_share_above_the_president(self) -> None:
        now = DATA["years"][-1]
        lines = [r for r in rows("altos_cargos.csv") if r["anio"] == str(now["year"])]
        boss = next(float(r["retribucion_eur"]) for r in lines if r["grupo"] == "Presidencia del Gobierno")
        self.assertEqual(boss, now["president"])
        whole = [r for r in lines if r["parte_del_anio"] == "no" and r["grupo"] != "Presidencia del Gobierno"]
        above = [r for r in whole if float(r["retribucion_eur"]) > boss]
        self.assertEqual((len(above), len(whole)), (now["above"], now["full"] - 1))
        self.assertEqual({r["cobra_mas_que_el_presidente"] for r in above}, {"sí"})

    def test_no_flag_in_the_years_without_the_president(self) -> None:
        without = {str(y["year"]) for y in DATA["years"] if y["president"] is None}
        self.assertEqual(without, {"2019", "2020"})
        self.assertEqual({r["cobra_mas_que_el_presidente"] for r in rows("altos_cargos.csv") if r["anio"] in without}, {""})

    def test_the_law_and_the_list_give_the_same_pay(self) -> None:
        listed = {y["year"]: y["president"] for y in DATA["years"]}
        for r in DATA["law"]:
            if r[0] in listed and listed[r[0]] and r[0] not in (2015, 2016, 2018, 2022):      # an extra month paid back, a change of government and a raise during the year
                self.assertLess(abs(listed[r[0]] / r[1] - 1), .011, r[0])

    def test_series_without_holes_of_our_own(self) -> None:
        years = [r[0] for r in DATA["law"]]
        self.assertEqual(sorted(set(range(1986, 2026)) - set(years)), [2019, 2020])

    def test_bonus_is_what_is_left(self) -> None:
        posts = rows("plus_altos_cargos.csv")
        for r in posts:
            self.assertAlmostEqual(float(r["retribucion_eur"]), float(r["fijado_por_ley_eur"]) + float(r["trienios_eur"]) + float(r["productividad_calculada_eur"]), places=1)
        last = str(DATA["bonus"]["last"])
        v = [float(r["productividad_calculada_eur"]) for r in posts if r["anio"] == last and r["rango"] == "Secretaría de Estado"]
        se = DATA["bonus"]["years"][last]["secretarios"]
        self.assertEqual(len(v), se["n"])
        self.assertAlmostEqual(statistics.median(v), se["bonus"], places=1)

    def test_declared_assets_add_up(self) -> None:
        parts = ("inmuebles_eur", "cuentas_eur", "valores_negociados_eur", "valores_no_negociados_eur", "seguros_eur", "otros_eur", "resto_sin_desglose_eur")
        table = rows("patrimonio_gobierno.csv")
        self.assertEqual(len(table), sum(len(p["rows"]) for p in DATA["people"]))
        off = [r["nombre"] for r in table if abs(sum(float(r[c] or 0) for c in parts) - float(r["total_activo_eur"])) > 1]
        self.assertEqual(off, [])
        for r in table:
            self.assertAlmostEqual(float(r["total_activo_eur"]) - float(r["deudas_eur"]), float(r["patrimonio_neto_eur"]), places=1)

    def test_compensation_states_follow_the_rule_of_the_portal(self) -> None:
        for r in rows("indemnizaciones.csv"):
            if r["situacion"]:
                self.assertEqual(r["total_percibido_eur"], "")
                self.assertEqual(r["situacion"], "renunció" if r["fin"] < "2025-03-17" else "la cobraba")


class Pages(unittest.TestCase):
    def test_seven_pages_with_the_official_source(self) -> None:
        self.assertEqual(set(PAGES), {"", "presidente-del-gobierno/", "diputados-y-senadores/", "presidentes-autonomicos/", "cobran-mas-que-el-presidente/", "al-dejar-el-cargo/", "patrimonio-ministros/"})
        for path, p in PAGES.items():
            self.assertTrue('id="fuentes"' in p.body, path)

    def test_figures_of_the_hub(self) -> None:
        now = DATA["years"][-1]
        above, here = now["above"] - now["above_abroad"], now["full"] - now["abroad"] - 1
        for said in (kit.num(above), kit.num(here), kit.pct(100 * above / here, 0), kit.eur(now["president"])):
            self.assertTrue(said.replace("\xa0", " ").replace("\u202f", " ") in TEXT[""], said)

    def test_several_base_years(self) -> None:
        text = TEXT["presidente-del-gobierno/"]
        self.assertTrue(all(f"{y}" in text for y in (1990, 2009, 2013)))

    def test_what_cannot_be_known_is_said(self) -> None:
        self.assertTrue("Lo que no se puede saber" in TEXT[""])
        self.assertTrue("valor catastral" in TEXT["patrimonio-ministros/"])
        self.assertTrue("Un cambio no prueba nada por sí solo" in TEXT["patrimonio-ministros/"])

    def test_the_list_of_posts_carries_no_names(self) -> None:
        named = {n for m in DATA["ministers"] for n in m["names"]} | {r["holder"] for r in DATA["offices"] if r["holder"]}
        posts = " ".join(p[0] for p in DATA["posts"])
        self.assertEqual([n for n in named if n and n in posts], [])

    def test_no_accusing_words(self) -> None:
        for path, text in TEXT.items():
            self.assertIsNone(re.search(r"(?i)\b(corrupt\w+|enchuf\w+|despilfarr\w+|escándalo|chollo|saque\w+|robo|robar|casta|mangante\w*|enriqueci\w+)\b", text), path)

    def test_dictionary_describes_every_column(self) -> None:
        files = Ctx().data("sueldos-catalogo.json")["files"]
        self.assertEqual({Path(p).name for p in files}, {p.name for p in OPEN.glob("*.csv")})
        for path, (_, columns) in files.items():
            with Ctx().public(path).open(encoding="utf-8", newline="") as f:
                self.assertEqual(next(csv.reader(f)), list(columns), path)


if __name__ == "__main__":
    unittest.main()
