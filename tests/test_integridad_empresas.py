"""/empresas/: which group a company belongs to, who is inside a joint venture, how like is compared with like, and every figure the pages quote.

Offline. Invented companies for the rules; the published files (ui/site/radar/data/empresas.json and ui/site/public/datos/empresas) for the rest.
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
import unittest
from collections import Counter, defaultdict
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui/site/radar"
OPEN = ROOT / "ui/site/public/datos/empresas"
sys.path[:0] = [str(ROOT), str(RADAR)]

from etl.integridad_es import empresas_grupos as G  # noqa: E402
from pages import empresas as P  # noqa: E402

FULL = bool(find_spec("duckdb") and find_spec("numpy"))
if FULL:
    import numpy

    from etl.integridad_es import empresas_build as B


class Ctx:
    def __init__(self):
        self.written: dict[str, str] = {}

    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))

    def write(self, path: str, text: str) -> None:
        self.written[path] = text


def rows(name: str) -> list[dict]:
    with (OPEN / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def visible(body: str) -> str:
    inline = re.sub(r"</?(?:a|b|strong|em)\b[^>]*>", "", re.sub(r"<style.*?</style>", " ", body, flags=re.S))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", inline))).strip()


CTX = Ctx()
DATA = CTX.data("empresas.json")
GROUPS, FIRMS, UNIONS = rows("grupos"), rows("empresas"), rows("uniones")
PAGES = {p.path: p for p in P.pages(CTX)}
HUB, ARTICLE = PAGES["empresas/"], PAGES["empresas/lobby-y-contratos/"]
SHEETS = {k: p for k, p in PAGES.items() if p not in (HUB, ARTICLE)}
TEXT = {k: visible(f"{p.title} . {p.description} . {p.h1} . {p.dek} . {p.body}") for k, p in PAGES.items()}
NIF = re.compile(r"^[A-HJNP-W]\d{7}[0-9A-J]$")


class Belonging(unittest.TestCase):
    """The proofs that put a company in a group, with companies that do not exist."""

    def find(self, names: dict[str, str], accounts: list[str] = (), lei: dict | None = None, firms: dict | None = None) -> dict:
        with mock.patch.object(G, "registry", lambda: (lei or {}, firms or {})), mock.patch.object(G, "lines", lambda key: list(accounts) if key == G.GROUPS["indra"].accounts else []):
            return G.members(names)

    def test_named_in_the_accounts(self) -> None:
        found = self.find({"A00000001": "Inventos Lejanos, S.A.", "B00000002": "Otra Cosa, S.L."}, ["Inventos Lejanos, S.A.", "Un párrafo cualquiera"])
        self.assertEqual(found, {"A00000001": ("indra", "cuentas")})

    def test_two_companies_with_one_name_are_not_told_apart(self) -> None:
        self.assertEqual(self.find({"A00000001": "Inventos Lejanos, S.A.", "B00000002": "Inventos Lejanos, S.A."}, ["Inventos Lejanos, S.A."]), {})

    def test_brand_only_when_no_other_parent_is_declared(self) -> None:
        firms = {"L1": {"name": "Indra Inventada", "nif": "A00000001", "up": "L2", "lapsed": False, "country": "ES"}, "L2": {"name": "Dueño Lejano", "nif": "", "up": "", "lapsed": False, "country": "FR"}}
        self.assertEqual(self.find({"A00000001": "Indra Inventada, S.A."}), {"A00000001": ("indra", "marca")})
        self.assertEqual(self.find({"A00000001": "Indra Inventada, S.A."}, lei={"A00000001": "L1"}, firms=firms), {})

    def test_foundations_and_public_bodies_stay_out(self) -> None:
        self.assertEqual(self.find({"G00000001": "Fundación Indra Inventada", "P0000000A": "Ayuntamiento de Indra"}), {})

    def test_parents_that_declare_each_other(self) -> None:
        self.assertEqual(G.top("a", {"a": {"up": "b"}, "b": {"up": "c"}, "c": {"up": "b"}}), "c")

    def test_partners_named_by_a_joint_venture(self) -> None:
        self.assertEqual(len(G.partners("OBRAS INVENTADAS, S.A. - PUENTES INVENTADOS, S.L. UTE")[0]), 2)
        self.assertEqual(G.venture("UTE PUENTE (Obras Inventadas S.A - Puentes Inventados)"), "puente")
        own = {"acs": {"obrasinventadas", "puentesinventados"}}
        self.assertEqual(G.inner("OBRAS INVENTADAS, S.A. - PUENTES INVENTADOS, S.L. UTE", own), "acs")
        self.assertIsNone(G.inner("OBRAS INVENTADAS, S.A. - CARPINTERÍA DE OTRO, S.L. UTE", own))

    def test_a_common_word_is_not_a_company(self) -> None:
        self.assertNotIn("infraestructuras", G.called({"A00000001": ("acs", "marca")}, {"A00000001": "Infraestructuras, S.A."})["acs"])


@unittest.skipUnless(FULL, "duckdb and numpy are not installed")
class Rules(unittest.TestCase):
    def test_people_in_the_name_of_a_joint_venture(self) -> None:
        self.assertEqual(B.nobody("UTE Obras Inventadas, S.L. - María Pérez Inventada", set()), "UTE Obras Inventadas, S.L. - un particular")
        self.assertEqual(B.nobody("UTE Obras Inventadas, S.L. - María Pérez Inventada, S.L.", set()), "UTE Obras Inventadas, S.L. - María Pérez Inventada, S.L.")

    def test_like_is_compared_with_like(self) -> None:
        # Cell 0 has both kinds; cell 1 only marked groups, so it does not count.
        cell, who = numpy.array([0, 0, 0, 0, 1, 1]), numpy.array([0, 1, 2, 3, 0, 1])
        hit, y = numpy.array([True, True, False, False, True, True]), numpy.array([1.0, 0.0, 0.0, 0.0, 1.0, 1.0])
        r = B.alike(cell, who, hit, y, draws=1)
        self.assertEqual((r["n"], r["used"], r["raw"], r["like"], r["diff"]), (4, 2, [0.75, 0.0], [0.5, 0.0], 0.5))

    def test_a_joint_venture_of_several_groups_is_nobodys(self) -> None:
        w = SimpleNamespace(member={"U00000001": ("acs", "ute")}, firms={"U00000001": {"eur": 7.0}}, unions={"acs": [{"mate": None, "nif": "U00000002", "link": "x"}]})
        got = B.joint(w, [{"nif": n, "mate": None, "link": "x", "n": 1, "eur": e} for n, e in (("U00000001", 7.0), ("U00000002", 5.0), ("U00000003", 3.0))])
        self.assertEqual((got["unions"], got["eur"], got["known"], got["known_eur"], got["inner"], got["inner_eur"]), (2, 8, 1, 5, 1, 7))

    def test_a_long_title_is_cut_at_a_word(self) -> None:
        for g in DATA["groups"]:
            for title in [b[3] for b in g["big"]] + [u[5] for u in g["unions"]]:
                self.assertLessEqual(len(title), 161, title)


class Published(unittest.TestCase):
    def test_only_companies(self) -> None:
        for r in FIRMS:
            self.assertRegex(r["nif"], NIF)
        for r in UNIONS:
            self.assertTrue(not r["nif_union"] or NIF.match(r["nif_union"]), r["union"])
        for r in GROUPS:
            self.assertRegex(r["clave"], r"^(?:[a-z0-9-]+|[0-9A-Z]{20}|[A-HJNP-W]\d{7}[0-9A-J])$")

    def test_a_company_has_one_group(self) -> None:
        self.assertEqual(max(Counter(r["nif"] for r in FIRMS).values()), 1)

    def test_groups_add_up_their_companies(self) -> None:
        eur, aid = defaultdict(float), defaultdict(float)
        for r in FIRMS:
            eur[r["clave"]] += float(r["importe_adjudicado_eur"] or 0)
            aid[r["clave"]] += float(r["subvenciones_eur"] or 0)
        for g in DATA["groups"]:
            self.assertAlmostEqual(eur[g["slug"]], g["eur"], delta=1 + len(g["members"]), msg=g["name"])
            self.assertAlmostEqual(aid[g["slug"]], g["sub"], delta=1 + len(g["members"]), msg=g["name"])
            self.assertAlmostEqual(sum(m[4] for m in g["members"]), g["eur"], delta=1 + len(g["members"]), msg=g["name"])
            self.assertAlmostEqual(sum(y[2] or 0 for y in g["years"]), g["eur"], delta=5, msg=g["name"])
            self.assertAlmostEqual(sum(v for _, v in g["sub_years"]), g["sub"], delta=10, msg=g["name"])

    def test_no_joint_venture_among_the_groups(self) -> None:
        self.assertFalse([r["grupo_o_empresa"] for r in GROUPS if r["clave"][0] == "U"])

    def test_the_first_hundred(self) -> None:
        best = sorted((r for r in GROUPS if r["importe_adjudicado_eur"]), key=lambda r: -float(r["importe_adjudicado_eur"]))[:100]
        lobby = [r for r in best if "si" in (r["lobby_cataluna"], r["lobby_comunitat_valenciana"], r["lobby_madrid_ciudad"], r["lobby_union_europea"])]
        self.assertEqual((len(lobby), DATA["bands"][0]["lobby"], DATA["bands"][0]["groups"]), (71, 71, 100))
        self.assertAlmostEqual(sum(float(r["importe_adjudicado_eur"]) for r in best), DATA["total"]["top100_eur"], delta=100)

    def test_bands_are_the_total(self) -> None:
        t = DATA["total"]                                                           # the bands leave out the groups whose awards carry no amount
        self.assertTrue(0 <= t["groups"] - sum(b["groups"] for b in DATA["bands"]) < 2000 and 0 <= t["lobby"] - sum(b["lobby"] for b in DATA["bands"]) < 30)
        self.assertAlmostEqual(sum(b["eur"] for b in DATA["bands"]), t["eur"], delta=10)
        self.assertAlmostEqual(sum(b["lobby_eur"] for b in DATA["bands"]), t["lobby_eur"], delta=10)

    def test_a_joint_venture_is_never_added_to_a_group(self) -> None:
        self.assertFalse([r["nif"] for r in FIRMS if r["nif"][0] == "U" and r["por_que"] != "ute"])
        inside = {r["nif"] for r in FIRMS}
        self.assertFalse([r["union"] for r in UNIONS if r["nif_union"] and r["nif_union"] in inside])
        self.assertTrue(all(not r["parte_del_grupo_pct"] or 0 < float(r["parte_del_grupo_pct"]) <= 100 for r in UNIONS))
        for g in DATA["groups"]:
            n, whole, part = g["share"]
            self.assertTrue(part <= whole <= g["ute"][1] + 1 and n <= g["ute"][0], g["name"])

    def test_every_page_stands_in_three_registers(self) -> None:
        for g in DATA["groups"]:
            self.assertGreaterEqual(len(g["kinds"]), 3, g["name"])
            self.assertGreaterEqual(g["firms"], 2, g["name"])

    def test_dictionary_describes_every_column(self) -> None:
        files = CTX.data("empresas-catalogo.json")["files"]
        self.assertEqual({f"datos/empresas/{p.name}" for p in OPEN.glob("*.csv")}, set(files))
        for path, (_, columns) in files.items():
            with (ROOT / "ui/site/public" / path).open(encoding="utf-8", newline="") as f:
                self.assertEqual(list(columns), next(csv.reader(f)), path)


class Words(unittest.TestCase):
    def test_titles_and_descriptions(self) -> None:
        self.assertEqual(len({p.title for p in PAGES.values()}), len(PAGES))
        self.assertEqual(len({p.description for p in PAGES.values()}), len(PAGES))
        for k, p in PAGES.items():
            self.assertLessEqual(len(p.title), 62, k)
            self.assertTrue(90 <= len(p.description) <= 176, (k, len(p.description), p.description))

    def test_no_label_and_no_cause(self) -> None:
        for k, t in TEXT.items():
            self.assertNotRegex(t.lower(), r"corrupt|sospech|irregular|\bamañ|\btramas?\b|enchuf|a dedo|gracias a|por culpa|a cambio de|señales? de alerta|puntuación|revisad[oa]s? a mano|una persona ha", k)
            self.assertNotRegex(t, r"\b(?:nan|None|undefined)\b|\{|\}", k)

    def test_every_group_says_it_is_no_proof(self) -> None:
        for k in SHEETS:
            self.assertIn("no prueba que lo uno lleve a lo otro", TEXT[k], k)

    def test_former_officials_have_no_name(self) -> None:
        posts = {(r[0], r[1]) for g in DATA["groups"] for r in g["permits"]}
        self.assertTrue(posts)
        with (ROOT / "ui/site/public/datos/puertas/autorizaciones.csv").open(encoding="utf-8", newline="") as fh:
            people = {r[c] for r in csv.DictReader(fh) for c in ("nombre", "persona", "alto_cargo") if r.get(c)}
        for k, t in TEXT.items():
            self.assertFalse([p for p in people if len(p) > 8 and p in t], k)

    def test_annulled_fines_are_not_shown(self) -> None:
        states = Counter(f[5] for g in DATA["groups"] for f in g["fines"])
        self.assertLessEqual(set(states), set(P.ENDED), states)

    def test_the_title_of_the_article_holds(self) -> None:
        lob = DATA["compare"]["lob"]
        sure = lambda x: x["low"] > 0 or x["high"] < 0                                                                       # noqa: E731
        self.assertTrue(all(sure(lob[o]["salud"]) and not sure(lob[o]["resto"]) for o in ("solo", "sin", "rebaja")))
        self.assertIn("compite menos en la sanidad y casi igual en el resto", ARTICLE.h1)
        self.assertIn("No. Medimos competencia y precio.", TEXT[ARTICLE.path])

    def test_main_figures(self) -> None:
        for words in ("71 de los 100 grupos", "47 % de los contratos es para los 1.541 grupos inscritos", "Indra es el grupo que más gana: 6.065 millones desde 2024", "44,1 mil millones €"):
            self.assertIn(words, TEXT["empresas/"])
        for words in ("781", "720", "32 % y 31 %", "26 % y 16 %", "92 ya habían ganado antes y 93 ganaron después"):
            self.assertIn(words, TEXT[ARTICLE.path])

    def test_a_page_without_contracts(self) -> None:
        self.assertIn("El Estado es accionista", TEXT["empresas/enagas/"])
        self.assertIn("no consta ninguna adjudicación", TEXT["empresas/enagas/"])
        self.assertIn("El Estado es cliente y accionista", TEXT["empresas/indra/"])

    def test_search_index(self) -> None:
        index = json.loads(CTX.written["empresas/indice.json"])
        self.assertEqual({r[2] for r in index}, {g["slug"] for g in DATA["groups"]})
        self.assertIn("acs", {r[2] for r in index if "dragados" in r[0].lower()})

    def test_highlight(self) -> None:
        h = P.highlight(CTX)[0]
        self.assertEqual((h["big"], h["href"]), ("71 de 100", "/empresas/"))


if __name__ == "__main__":
    unittest.main()
