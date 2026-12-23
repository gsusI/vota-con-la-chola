"""Share images and llms.txt are written from the pages: they must say the same figures and cover every live section."""
from __future__ import annotations

import importlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

RADAR = Path(__file__).resolve().parents[1] / "ui" / "site" / "radar"
sys.path.insert(0, str(RADAR))
import build  # noqa: E402
import cards  # noqa: E402
import kit  # noqa: E402
import llms  # noqa: E402


class Cards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ctx = build.Ctx(Path(cls.tmp.name))
        cls.pages = [p for m in build.modules("") if m != "dossiers" for p in importlib.import_module(f"pages.{m}").pages(cls.ctx)]
        cls.cards = cards.build(cls.ctx, cls.pages)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_committed_list_is_up_to_date(self):
        self.assertEqual(json.loads(cards.FILE.read_text(encoding="utf-8")), self.cards, "run `python3 ui/site/radar/build.py --cards`")

    def test_every_image_has_text_that_fits_and_a_name_of_its_own(self):
        self.assertEqual(len({c["file"] for c in self.cards}), len(self.cards))
        self.assertLess(len(self.cards), 150)   # each one is a file of the static hosting plan
        for c in self.cards:
            line = cards.sentence(c)
            self.assertTrue(c["eyebrow"] and 15 < len(line) <= 170, (c["file"], len(line)))
            self.assertFalse(re.search(r"\bNone\b|\bnan\b|\*\*|\]\(", line), c["file"])

    def test_every_live_section_has_its_own_image_and_its_pages_inherit_it(self):
        own = {c["path"]: c["file"] for c in self.cards}
        cards.assign(self.pages, self.cards)
        by = {p.path: p for p in self.pages}
        for s in kit.SECTIONS:
            if s["live"] and s.get("module"):
                self.assertEqual(by[s["href"][1:]].image, f"/og/{own[s['href']]}")
        self.assertEqual(by["municipios/madrid/alcorcon/"].image, "/og/municipios.png")
        self.assertEqual(by[""].image, "/og/portada.png")
        article = next(d for d in by["contratos-publicos/sin-competencia/"].ld if d.get("@type") == "Article")
        self.assertEqual(article["image"], "https://votaconlachola.org/og/contratos-publicos-sin-competencia.png")

    def test_llms_txt_lists_every_live_section_once(self):
        text = llms.text(self.ctx, self.pages, self.cards)
        self.assertTrue(text.startswith("# Vota Con La Chola\n\n> "))
        for s in kit.SECTIONS:
            if s["live"] and s.get("module"):
                self.assertTrue(f"]({kit.SITE}{s['href']}): " in text, s["href"])
        links = re.findall(r"^- \[[^\]]+\]\((\S+)\): ", text, re.M)
        self.assertGreater(len(links), 60)
        self.assertLess(len(text.encode()), 40_000)


if __name__ == "__main__":
    unittest.main()
