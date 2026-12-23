"""Town-hall radar: the published join, the fair party comparison and the light page builder."""
from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
DATA = ROOT / "ui" / "site" / "public" / "datos" / "municipios"
sys.path.insert(0, str(RADAR))

import kit  # noqa: E402
from pages import municipios as M  # noqa: E402


def rows(name: str) -> list[dict]:
    with (DATA / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class PublishedJoin(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rows = rows("municipios.csv")
        cls.by = {r["ine"]: r for r in cls.rows}

    def test_every_town_once(self) -> None:
        self.assertEqual(len(self.rows), 8132)
        self.assertEqual(len(self.by), 8132)
        self.assertEqual(len({r["ruta"] for r in self.rows}), 8132)
        self.assertTrue(all(re.fullmatch(r"\d{5}", i) for i in self.by))
        self.assertTrue(48e6 < sum(int(r["habitantes_2026"]) for r in self.rows) < 51e6)

    def test_known_towns(self) -> None:
        # Hand-checked against the source files: Hacienda (debt), ISPA (pay), Tribunal de Cuentas (accounts).
        madrid, jaen = self.by["28079"], self.by["23050"]
        self.assertEqual((madrid["municipio"], madrid["familia_partido"], round(float(madrid["sueldo_alcaldia_2024"]))), ("Madrid", "PP", 110688))
        self.assertEqual((jaen["cuenta_2022"], jaen["cuenta_2023"], jaen["cuenta_2024"]), ("no", "no", "no"))
        self.assertAlmostEqual(float(jaen["deuda_2025"]) / 1e6, 588.0, delta=0.5)

    def test_foral_towns_have_no_state_register(self) -> None:
        foral = [r for r in self.rows if r["comunidad"] in ("Navarra", "País Vasco")]
        self.assertGreater(len(foral), 500)
        self.assertTrue(all(r["cuenta_2024"] == "" for r in foral))
        self.assertTrue(all(r["cuenta_2024"] in ("si", "no") for r in self.rows if r["comunidad"] not in ("Navarra", "País Vasco")))

    def test_pay_cap_flag_excludes_basque_country_and_matches_its_own_numbers(self) -> None:
        for r in self.rows:
            if r["supera_tope_2024"] == "si":
                self.assertNotEqual(r["comunidad"], "País Vasco")
                self.assertGreater(float(r["sueldo_alcaldia_2024"]), float(r["tope_legal_2024"]))

    def test_payment_quarters_match_the_summary_columns(self) -> None:
        seen, late = Counter(), Counter()
        for r in rows("pago-a-proveedores.csv"):
            if r["dias_pago"] != "":
                seen[r["ine"]] += 1
                late[r["ine"]] += float(r["dias_pago"]) > 30
        for r in self.rows:
            self.assertEqual((int(r["trimestres_con_dato"] or 0), int(r["trimestres_mas_30_dias"] or 0)), (seen[r["ine"]], late[r["ine"]]), r["ine"])


class FairComparison(unittest.TestCase):
    def test_region_mix_is_removed(self) -> None:
        # Party A governs only where everyone fails half the time; B where nobody does. Same behaviour, different place.
        rs = [{"comunidad": "X", "band": 1, "familia_partido": "A" if i < 80 else "B", "bad": i % 2 == 0} for i in range(100)]
        rs += [{"comunidad": "Y", "band": 1, "familia_partido": "B", "bad": False} for _ in range(100)]
        e = M.expected(None, rs, lambda r: r["bad"])
        self.assertAlmostEqual(e["A"][1], 50.0)
        self.assertAlmostEqual(e["A"][2], 25.0)          # national share: 50 of 200
        self.assertIsNone(e["B"][2])                      # ten expected cases: too few to publish an adjusted share


class Kit(unittest.TestCase):
    def test_spanish_numbers(self) -> None:
        self.assertEqual(kit.num(1234567.8), "1.234.568")
        self.assertEqual(kit.num1(124.0), "124")
        self.assertEqual(kit.num1(12.34), "12,3")
        self.assertEqual(kit.big_eur(588_000_000), "588 millones €")
        self.assertEqual(kit.people(24_072_083), "24,1 millones de habitantes")

    def test_bars_share_one_scale_and_zero_is_empty(self) -> None:
        html = kit.bars([("a", 50), ("b", 100), ("c", 0)])
        self.assertEqual(re.findall(r"--w:([\d.]+)", html), ["0.5000", "1.0000", "0.0000"])

    def test_text_is_escaped(self) -> None:
        self.assertNotIn("<script>", kit.table(["a"], [["<script>"]]) + kit.md("<script>") + kit.bars([("<script>", 1)]))


class Builder(unittest.TestCase):
    def test_town_pages_build_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, str(RADAR / "build.py"), "--out", tmp, "--only", "municipios"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr[-2000:])
            doc = (Path(tmp) / "municipios" / "jaen" / "jaen" / "index.html").read_text(encoding="utf-8")
            self.assertIn('<link rel="canonical" href="https://votaconlachola.org/municipios/jaen/jaen/">', doc)
            self.assertLess(len(doc.encode()), 20_000)
            self.assertNotRegex(doc, r"\bnan\b|None|undefined")


if __name__ == "__main__":
    unittest.main()
