"""Same text, different vote (/doble-vara/) and amendments signed by several parties (/lobbies/enmiendas-calcadas/).

Works on the committed data: no bulletin and no network needed. Every published ballot is compared with the vote atlas.
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ui/site/radar"))

import pages.doble_vara as doble_vara  # noqa: E402
import pages.enmiendas as enmiendas  # noqa: E402

DATA = ROOT / "ui/site/radar/data"
OPEN = ROOT / "ui/site/public/datos"
VOTE = "https://www.congreso.es/webpublica/opendata/votaciones/"
LETTER = {"S": "a favor", "N": "en contra", "A": "abstención"}


class Ctx:
    def data(self, name: str):
        return json.loads((DATA / name).read_text(encoding="utf-8"))

    def exists(self, rel: str) -> bool:
        return (ROOT / "ui/site/public" / rel).is_file()


def rows(rel: str) -> list[dict]:
    with (OPEN / rel).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def text_of(page) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(svg|style|script)\b.*?</\1>", " ", page.body, flags=re.S))))


class SameTextOtherVote(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.d = Ctx().data("doble_vara.json")
        cls.seed = json.loads((ROOT / "etl/data/seeds/integridad_mismo_texto_v1.json").read_text(encoding="utf-8"))
        atlas = json.loads((ROOT / "ui/site/public/citizen/data/vote_atlas_v1.json").read_text(encoding="utf-8"))
        cls.votes = {v["id"]: v for v in atlas["votes"]}
        cls.labels = [{"VOX": "Vox"}.get(p["label"], p["label"]) for p in atlas["parties"]]
        cls.page = next(iter(doble_vara.pages(Ctx())))
        cls.text = text_of(cls.page)

    def test_every_case_comes_from_the_reviewed_list(self) -> None:
        self.assertEqual([c["id"] for c in self.d["cases"]], [c["id"] for c in self.seed["cases"]])
        self.assertEqual(len(self.d["discarded"]), len(self.seed["discarded"]))
        self.assertEqual(Counter(x["reason"] for x in self.d["discarded"]), Counter(self.d["meta"]["discarded"]))

    def test_ballots_are_the_official_ones(self) -> None:
        for c in self.d["cases"]:
            self.assertGreaterEqual(len(c["amendments"]), 2, c["id"])
            for a in c["amendments"]:
                self.assertRegex(a["url"], r"^https://www\.congreso\.es/public_oficiales/.+\.PDF#page=\d+$")
                if not a["vote"]:       # voted in a block with others: the page says so and claims no ballot
                    continue
                v, official = a["vote"], self.votes[a["vote"]["id"]]
                self.assertEqual(v["url"], VOTE + official["path"])
                self.assertEqual([v["yes"], v["no"], v["abst"]], official["totals"])
                self.assertEqual(v["date"], official["date"])
                self.assertEqual(v["approved"], official["approved"])
                said = {p: b for p, b in zip(self.labels, official["parties"]) if b in LETTER}
                self.assertEqual(v["by"], said, f"{c['id']} n.º {a['n']}")

    def test_a_party_is_named_only_when_its_ballots_differ(self) -> None:
        for c in self.d["cases"]:
            self.assertTrue(c["changes"], c["id"])
            for x in c["changes"]:
                cast = {a["vote"]["by"].get(x["party"]) for a in c["amendments"] if a["vote"]} - {None}
                self.assertGreater(len(cast | ({"S"} if x["signed"] else set())), 1, f"{c['id']}: {x['party']}")
                self.assertEqual(x["signed"], any(x["party"] in a["by"] for a in c["amendments"]), f"{c['id']}: {x['party']}")
                self.assertTrue(" ".join(html.unescape(x["text"]).split()) in self.text, f"{c['id']}: {x['text']}")

    def test_figures_add_up(self) -> None:
        m = self.d["meta"]
        self.assertEqual(m["same_text_yes"] + m["same_text_no"] + m["same_text_abst"], m["same_text_met"])
        total = Counter()
        for by in self.d["met"].values():
            total.update(by)
        self.assertEqual([total[k] for k in "SNA"], [m["same_text_yes"], m["same_text_no"], m["same_text_abst"]])
        for r in self.d["support"] + self.d["own"]:
            self.assertEqual(r["yes"] + r["no"] + r["abst"], r["n"], r)
        self.assertGreater(m["motions"], 1000)

    def test_the_page_says_its_limits_and_no_verdicts(self) -> None:
        for phrase in ("No es una clasificación", "Fuentes"):
            self.assertTrue(phrase in self.text, phrase)
        self.assertIsNone(re.search(r"\b(hip[oó]crit\w*|hipocres[ií]a|mienten?|enga[nñ]\w+|traici\w+|undefined|None|nan)\b", self.text, re.I))
        for c in self.d["cases"]:
            self.assertTrue(f'id="{c["id"]}"' in self.page.body, c["id"])


class CopiedAmendments(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.d = Ctx().data("enmiendas.json")
        cls.all = rows("datos/enmiendas/enmiendas.csv"[6:])
        cls.texts = rows("datos/enmiendas/textos-repetidos.csv"[6:])
        cls.pages = list(enmiendas.pages(Ctx()))
        cls.hub = text_of(cls.pages[0])

    def test_totals_match_the_open_tables(self) -> None:
        m = self.d["meta"]
        self.assertEqual(len(self.all), m["amendments"])
        self.assertEqual(sum(bool(r["texto_repetido"]) for r in self.all), m["copied"])
        self.assertEqual(len(self.texts), m["texts"])
        self.assertIsNone(re.search(r"\b(idéntic\w+|olvidan|plagi\w+)\b", self.hub.split("Cuando en el texto")[0]))
        self.assertEqual({r["texto"] for r in self.texts}, {x for r in self.all for x in r["texto_repetido"].split("; ") if x})
        self.assertEqual(len({r["boletin"] for r in self.all}), m["bulletins"])
        self.assertEqual(sum(x["n"] for x in self.d["laws"]), m["amendments"])

    def test_a_repeated_text_has_two_parties_and_real_length(self) -> None:
        for t in self.d["texts"]:
            self.assertGreaterEqual(len(set(t["parties"])), 2, t["id"])
            self.assertGreaterEqual(t["same"], 0.9, t["id"])
            self.assertGreaterEqual(t["words"], 15, t["id"])
            self.assertEqual({p for p in t["parties"]}, {who for x in t["in"] for who in re.split(r", | y (?=[A-ZÁÉÍÓÚ])|\s\+\s", x[0])} & set(t["parties"]), t["id"])

    def test_every_amendment_links_its_page_of_the_bulletin(self) -> None:
        for r in self.all:
            self.assertRegex(r["url"], r"^https://www\.congreso\.es/public_oficiales/L\d+/CONG/BOCG/[AB]/BOCG-[\w-]+\.PDF#page=\d+$")

    def test_pages(self) -> None:
        paged = [x for x in self.d["laws"] if x["texts"] >= enmiendas.MIN_LAW]
        self.assertEqual(len(self.pages), 1 + len(paged))
        for what in ("path", "title", "description", "h1"):
            values = [getattr(p, what) for p in self.pages]
            self.assertEqual(len(values), len(set(values)), what)
        for p in self.pages:
            self.assertLessEqual(len(p.description), 230, p.path)
            body = text_of(p)
            self.assertIsNone(re.search(r"\b(undefined|None|nan)\b", body), p.path)
        for phrase in ("No es ilegal", "No sabemos quién copió a quién"):
            self.assertTrue(phrase in self.hub, phrase)

    def test_quotes_with_another_voice_keep_their_signature(self) -> None:
        by = {(r["boletin"], r["enmienda"]): r for r in self.all}
        for t in self.d["traces"]:
            self.assertTrue(t["quote"] and t["who"])
            for who, n, url, *rest in t["in"]:
                bulletin = re.search(r"BOCG-([\w-]+)\.PDF", url).group(1)
                self.assertIn((bulletin, str(n)), by, t["who"])


if __name__ == "__main__":
    unittest.main()
