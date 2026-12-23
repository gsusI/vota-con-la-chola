"""/contratos-publicos/vetadas/: how the five regional lists are read, which contracts count as won outside a ban, and every figure quoted.

Offline. Invented companies for the reading and the counting; the published files (ui/site/radar/data, ui/site/public/datos/vetadas) for
the rest. The checks against the official documents run when these are on disk.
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

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui/site/radar"
OPEN = ROOT / "ui/site/public/datos/vetadas"
sys.path[:0] = [str(ROOT), str(RADAR)]

from pages import carteles as C, vetos as P  # noqa: E402

FULL = bool(find_spec("duckdb"))
if FULL:
    from etl.integridad_es import vetos_build as B


class Ctx:
    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))


def rows(name: str) -> list[dict]:
    with (OPEN / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def visible(body: str) -> str:
    inline = re.sub(r"</?(?:a|b|strong|em)\b[^>]*>", "", re.sub(r"<style.*?</style>", " ", body, flags=re.S))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", inline))).strip()


def es(v: float, d: int = 0) -> str:
    whole, _, dec = f"{v:,.{d}f}".partition(".")
    dec = dec.rstrip("0")
    return whole.replace(",", ".") + ("," + dec if dec else "")


DATA = Ctx().data("vetos.json")
READ = DATA["leido"]
BANS, WON, BANK = rows("vetadas.csv"), rows("contratos-despues.csv"), rows("banco-mundial.csv")
FIXED = P.Data(Ctx(), today=READ)          # the day the lists were read: the tests do not change with the calendar
HUB, BANKS = P.hub(FIXED), P.bank_page(FIXED)
PAGES = {p.path: p for p in (HUB, BANKS)}
TEXT = {path: visible(f"{p.title} . {p.description} . {p.h1} . {p.dek} . {p.body}").replace("**", "") for path, p in PAGES.items()}
NIF = re.compile(r"^[A-HJNP-W]\d{7}[0-9A-J]$")


@unittest.skipUnless(FULL, "duckdb is not installed")
class Reading(unittest.TestCase):
    """The traps of each list, with companies that do not exist."""

    def test_article_and_day(self) -> None:
        self.assertEqual([B.article(t) for t in ("ART.71.1 B) LCSP", "71.1.b)", "Art. 71.2 c)", "71 . 2 . a", "artículo 71", "")], ["71.1.b", "71.1.b", "71.2.c", "71.2.a", "", ""])
        self.assertEqual([B.day(t) for t in ("25/06/24", "25.06.2024", "2024-06-25T00:00:00", "5/6/2024", "sin fecha")], ["2024-06-25", "2024-06-25", "2024-06-25", "2024-06-05", ""])

    def test_people_are_only_counted(self) -> None:
        for name in ("INVENTOS DEL SUR, S.L.", "Invent Hall SLU", "COOPERATIVA INVENTADA SCCL", "Fundación Inventada"):
            self.assertTrue(B.is_firm(name), name)
        for name in ("NOMBRE APELLIDO SEGUNDO", "Persona Inventada Primera"):
            self.assertFalse(B.is_firm(name), name)

    def test_catalan_list(self) -> None:
        head = "\ufeffDENOMINACIÓ SOCIAL;ÀMBIT DESCRIPCIÓ;DATA RESOLUCIÓ;DATA INICI EFECTES;DATA AIXECAMENT;CAUSA LEGAL\n"
        text = head + "INVENTOS DEL NORTE SL;Tot el sector públic;01/02/2026;03/02/2026;02/08/2026;ART.71.1 B) LCSP\nPERSONA INVENTADA PRIMERA;Ajuntament de X;01/02/2026;03/02/2026;02/08/2026;ART.71.1 A) LCSP\n;;;;;\n"
        firms, people = B.catalonia(text)
        self.assertEqual((len(firms), people), (1, 1))
        self.assertEqual({k: firms[0][k] for k in ("empresa", "nif", "resolucion", "desde", "hasta", "causa")}, {"empresa": "INVENTOS DEL NORTE SL", "nif": "", "resolucion": "2026-02-01", "desde": "2026-02-03", "hasta": "2026-08-02", "causa": "71.1.b"})
        with self.assertRaises(SystemExit):
            B.catalonia(text.replace("CAUSA LEGAL", "MOTIU"))

    def test_aragonese_list_leaves_people_out(self) -> None:
        row = {"id": 1, "nombre": " Inventos del Ebro, S.L. ", "txtoDoc": "B99999999", "ambitoOrg": "AYUNTAMIENTO DE X", "orgDeclarante": "AYUNTAMIENTO DE X", "fchaResolucion": "2026-01-10T00:00", "fchaExpiracion": "2028-01-09T00:00"}
        firms, people = B.aragon({"prohibiciones": [row, {**row, "id": 2, "txtoDoc": "***1234**", "nombre": "Persona Inventada"}]}, [{"id": 1, "causa": "71.2.d"}, {"id": 2, "causa": "71.1.a"}])
        self.assertEqual((len(firms), people, firms[0]["empresa"], firms[0]["causa"], firms[0]["hasta"]), (1, 1, "Inventos del Ebro, S.L.", "71.2.d", "2028-01-09"))

    def test_valencian_table_spreads_a_row_over_several_lines(self) -> None:
        text = "\n".join(["", "", "", "",
                          " INVENTOS DE LA                                                                    36 MESES. Del",
                          " COSTA, S.L.      B99999999    AYUNTAMIENTO DE X      25/06/2024      71.2 c)     25/06/2024 al 25/06/2027",
                          "",
                          " PERSONA          ***1234**    AYUNTAMIENTO DE Y      01/02/2025      71.1 a)     01/02/2025 al 01/02/2026", ""])
        firms, people = B.valencia(text)
        self.assertEqual((len(firms), people), (1, 1))
        self.assertEqual({k: firms[0][k] for k in ("empresa", "nif", "desde", "hasta", "causa")}, {"empresa": "INVENTOS DE LA COSTA, S.L.", "nif": "B99999999", "desde": "2024-06-25", "hasta": "2027-06-25", "causa": "71.2.c"})

    def test_world_bank_table(self) -> None:
        cell = lambda *c: "<tr>" + "".join(f"<td> {x} </td>" for x in c) + "</tr>"  # noqa: E731
        page = "<table>" + cell("INVENTOS GLOBALES, S.A. *123", "", "Calle", "Spain", "01-Feb-2024", "31-Jan-2030", "Cross Debarment: IDB") + cell("PERSONA INVENTADA", "", "Calle", "Spain", "01-Feb-2024", "Ongoing", "x") + cell("OTRA LTD", "", "St", "France", "01-Feb-2024", "31-Jan-2030", "x") + "</table>"
        firms, people, countries = B.world_bank(page)
        self.assertEqual((len(firms), people, countries), (1, 1, {"Spain": 2, "France": 1}))
        self.assertEqual((firms[0]["empresa"], firms[0]["desde"], firms[0]["hasta"]), ("INVENTOS GLOBALES, S.A.", "2024-02-01", "2030-01-31"))

    def test_reason_of_a_foreign_ban(self) -> None:
        said = [{"Entity": "Firm", "Title": "Inventos Globales S.A. / Inventos Globales Group S.A.", "From": "2024-01-15 00:00:00.000", "To": "2030-01-31 00:00:00", "Prohibited Practice": " Corruption, Fraud", "Country": " Panama", "Source": "IDB"},
                {"Entity": "Individual", "Title": "Persona Inventada", "From": "2024-01-15", "To": "Ongoing", "Prohibited Practice": "Fraud", "Country": "Panama", "Source": "IDB"}]
        firms = [{"empresa": "INVENTOS GLOBALES GROUP, S.A.", "desde": "2024-02-01", "hasta": "2030-01-31"}]
        B.explained(firms, said)
        self.assertEqual({k: firms[0][k] for k in ("motivos", "pais", "decide", "desde")}, {"motivos": ["corrupción", "fraude"], "pais": "Panamá", "decide": "Banco Interamericano de Desarrollo", "desde": "2024-01-15"})
        for other in ({"empresa": "OTRA INVENTADA, S.L.", "desde": "2024-02-01", "hasta": ""}, {"empresa": "INVENTOS GLOBALES, S.A.", "desde": "2024-02-01", "hasta": "2029-01-31"}):
            with self.assertRaises(SystemExit):
                B.explained([other], said)

    def test_scope(self) -> None:
        cases = {"Tot el sector públic": ("todo", "Todo el sector público"), "Tot el sector públic en el sector de avions": ("actividad", "Todo el sector público, solo en el sector de los aviones"),
                 "Comunidad Autónoma de Aragón": ("comunidad", "Toda la Administración de Aragón"), "Ajuntament de Girona i el seu sector públic": ("uno", "Ayuntamiento de Girona y su sector público"),
                 "AYUNTAMIENTO DE ZUERA (ZARAGOZA)": ("uno", "Ayuntamiento de Zuera (zaragoza)")}
        for text, (reach, shown) in cases.items():
            self.assertEqual(B.reach(text), reach, text)
            if "ZUERA" not in text:
                self.assertEqual(B.in_spanish(text), shown, text)
        self.assertEqual(B.in_spanish("AYUNTAMIENTO DE ZUERA"), "Ayuntamiento de Zuera")

    def test_a_contract_inside_the_ban_is_never_counted_as_legal(self) -> None:
        town = {"ambito": "Ajuntament de Girona i el seu sector públic"}
        self.assertTrue(B.inside(town, "Ajuntament de Girona", "Local", "Cataluña"))
        self.assertFalse(B.inside(town, "Ajuntament de Figueres", "Local", "Cataluña"))
        self.assertTrue(B.inside({"ambito": "Tot el sector públic"}, "Ministerio inventado", "Estado", ""))
        region = {"ambito": "Comunidad Autónoma de Aragón"}
        self.assertEqual([B.inside(region, "x", *a) for a in (("Autonómica", "Aragón"), ("Local", "Aragón"), ("Autonómica", "Galicia"))], [True, False, False])
        towns = {"ambito": "Tots els òrgans de contractació dels ens locals de Catalunya"}
        self.assertEqual([B.inside(towns, "x", *a) for a in (("Local", "Cataluña"), ("Autonómica", "Cataluña"), ("Local", "Aragón"))], [True, False, False])

    def test_a_name_leads_to_one_company_or_to_none(self) -> None:
        n = B.Names.__new__(B.Names)
        a, b, c = "B99999991", "B99999992", "B99999993"
        t = B.tight
        n.rows = {a: 100, b: 100, c: 1}
        n.own = defaultdict(set, {t("Inventos del Sur SL"): {a}, t("Duo Inventado SL"): {a, b}, t("Tecleado Mal SL"): {b, c}})
        n.any = defaultdict(Counter, {t("Inventos del Sur SL"): Counter({a: 90}), t("Tecleado Mal SL"): Counter({b: 100, c: 1}), t("Nombre Suelto SL"): Counter({a: 9, b: 1}), t("Nombre Dudoso SL"): Counter({a: 6, b: 4})})
        self.assertEqual([n.find(x) for x in ("INVENTOS DEL SUR, S.L.", "Duo Inventado, S.L.", "Tecleado mal S.L.", "Nombre suelto SL", "Nombre dudoso SL", "Nadie SL", "AB SL")], [a, "", b, a, "", "", ""])
        got = [{"empresa": "Inventos del Sur, S.L.", "nif": ""}, {"empresa": "Con NIF, S.L.", "nif": c}, {"empresa": "Inventos del Sur GmbH", "nif": ""}]
        B.identify(got, n, {})
        self.assertEqual([(g["nif"], g["nif_por"]) for g in got], [(a, "nombre"), (c, "lista"), ("", "")])


class Published(unittest.TestCase):
    def test_only_companies_and_no_masked_ids(self) -> None:
        for r in BANS + BANK:
            self.assertRegex(r["nif"] or "A00000000", NIF)
            self.assertRegex(r["nif"] or "A", r"^[ABCDFGJNPQRSUVW]", r["empresa"])
        for name in ("vetadas.csv", "contratos-despues.csv", "banco-mundial.csv"):
            self.assertNotIn("***", (OPEN / name).read_text(encoding="utf-8"), name)
            self.assertIsNone(re.search(r"\b\d{8}[A-Z]\b|\b[XYZ]\d{7}[A-Z]\b", (OPEN / name).read_text(encoding="utf-8")), name)
        self.assertNotIn("***", (RADAR / "data/vetos.json").read_text(encoding="utf-8"))

    def test_bans_in_force_the_day_they_were_read(self) -> None:
        self.assertEqual(len(BANS), len(DATA["vetos"]))
        self.assertEqual(sum(x["vetos"] for x in DATA["listas"].values()), len(BANS))
        for r in BANS:
            self.assertTrue(not r["hasta"] or r["hasta"] >= READ, r["empresa"])
            self.assertTrue(r["desde"] and r["donde"] and r["alcance"] in ("uno", "todo", "comunidad", "varios", "actividad"), r["empresa"])
        self.assertEqual([r["empresa"] for r in BANS if not r["hasta"]], ["Alumbrados Viarios, S.A."])

    def test_no_contract_inside_a_ban(self) -> None:
        mine = [r for r in WON if r["registro"] != "Banco Mundial"]
        self.assertEqual({r["dentro_del_ambito"] for r in mine}, {"no", "dudoso"})
        self.assertTrue(all(r["fecha"] >= r["veto_desde"] for r in WON))
        self.assertTrue(all(r["enlace"].startswith("https://") for r in WON))

    def test_totals_are_the_sum_of_the_detail(self) -> None:
        got: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0, 0.0])
        for r in WON:
            if r["dentro_del_ambito"] == "no":
                k = got[("wb:" if r["registro"] == "Banco Mundial" else "") + r["nif"]]
                at = 0 if r["tipo"] == "licitación" else 2
                k[at] += 1
                k[at + 1] += float(r["importe_eur"] or 0)
        for nif, f in DATA["empresas"].items():
            a = f["despues"]
            self.assertEqual((a["n"], a["menores"]), (got[nif][0], got[nif][2]), f["empresa"])
            self.assertAlmostEqual(a["eur"], got[nif][1], 1, f["empresa"])
        for b in DATA["banco"]:
            if b["nif"]:
                self.assertEqual(b["despues"]["n"], got["wb:" + b["nif"]][0], b["empresa"])
                self.assertAlmostEqual(b["despues"]["eur"], got["wb:" + b["nif"]][1], 1, b["empresa"])

    def test_dictionary_describes_every_column(self) -> None:
        files = json.loads((RADAR / "data/vetos-catalogo.json").read_text(encoding="utf-8"))["files"]
        self.assertEqual({f"datos/vetadas/{p.name}" for p in OPEN.glob("*.csv")}, set(files))
        for path, (_, columns) in files.items():
            with (ROOT / "ui/site/public" / path).open(encoding="utf-8", newline="") as f:
                self.assertEqual(list(columns), next(csv.reader(f)), path)


class Words(unittest.TestCase):
    def says(self, page, *phrases: str) -> None:
        for phrase in phrases:
            self.assertIn(phrase, TEXT[page.path], page.path)

    def test_titles_descriptions_and_links(self) -> None:
        names = Ctx().data("contratos/nombres.json")
        firms = {k for _, k in names["s"].values() if k}
        cartels = {f"/{p.path}": p for p in C.pages(Ctx())}
        for path, p in PAGES.items():
            self.assertLessEqual(len(p.title), 62, path)
            self.assertTrue(110 <= len(p.description) <= 176, f"{path}: {len(p.description)}")
            for href in re.findall(r'href="([^"]*)"', p.body):
                target, _, anchor = href.partition("#")
                if target.startswith("/datos/"):
                    self.assertTrue((ROOT / "ui/site/public" / target.strip("/")).is_file(), href)
                elif target.startswith("/contratos-publicos/empresa/"):
                    self.assertIn(target.split("/")[-2], firms, href)
                elif target.startswith("/contratos-publicos/carteles/"):
                    self.assertIn(target, cartels, href)
                elif target.startswith(f"/{P.BASE}") or not target:
                    q = PAGES[target.strip("/") + "/"] if target else p
                    self.assertTrue(not anchor or f'id="{anchor}"' in q.body, href)
                else:
                    self.assertTrue(href.startswith("https://"), href)

    def test_no_label_beyond_the_facts(self) -> None:
        for path, t in TEXT.items():
            for word in ("sospech", "aviso", "corrupt", "chanchull", "una persona ha revisado", "a mano", "irregular "):
                self.assertNotIn(word, t.lower(), f"{path}: {word}")
            self.assertNotRegex(t, r"\.\.(?!\.)", path)
            self.assertNotRegex(t, r"\b(nan|None|undefined)\b", path)

    def test_main_figures(self) -> None:
        after = [r for r in WON if r["registro"] != "Banco Mundial" and r["dentro_del_ambito"] == "no" and r["tipo"] == "licitación"]
        firms, money = {r["nif"] for r in after}, sum(float(r["importe_eur"] or 0) for r in after)
        entities = len({r["nif"] or r["empresa"] for r in BANS})
        self.says(HUB, f"{entities} empresas y entidades con prohibición de contratar: {len(firms)} ganaron después contratos en otra administración",
                  f"Las {len(BANS)} prohibiciones de contratar en vigor que publican cinco comunidades", f"{es(money / 1e6, 1)} millones €", f"{len(after)} contratos de {len(firms)} empresas, donde su prohibición no vale")
        one = sum(r["alcance"] == "uno" for r in BANS)
        self.says(HUB, f"{one} de los {len(BANS)} que están en vigor solo valen para el organismo que los puso")
        bank = [r for r in WON if r["registro"] == "Banco Mundial" and r["tipo"] == "licitación"]
        self.says(BANKS, f"El Banco Mundial veta a {P.few(len(BANK))} empresas con sede en España; {P.few(len({r['nif'] for r in bank}))} han ganado aquí {es(sum(float(r['importe_eur'] or 0) for r in bank) / 1e6, 1)} millones € desde 2024")

    def test_the_other_side_is_told(self) -> None:
        self.says(HUB, "Las tres cumplen la ley", "Ganar esos contratos era legal: la prohibición todavía no contaba", "no hay ni un contrato adjudicado por el organismo que puso el veto mientras valía")
        self.says(BANKS, "Que un organismo contrate a una de estas empresas no es una irregularidad", "Son números absolutos")
        corrupt = [r for r in BANK if "corrupción" in r["motivos"]]
        self.says(BANKS, f"a {P.few(len(corrupt))}, por corrupción; a las otras {P.few(len(BANK) - len(corrupt))}, por fraude u obstrucción", "una segunda decisión de 2024 le añadió corrupción y colusión, sin alargarlo")
        rest = [r for r in BANK if r["adjudicaciones"] == "0" and r["hasta"]]
        self.assertEqual({(r["motivos"], r["pais"], r["decide"]) for r in rest}, {("corrupción y fraude", "Panamá", "Banco Interamericano de Desarrollo")})
        self.assertEqual({int(r["hasta"][:4]) - int(r["desde"][:4]) for r in rest}, {9, 10})
        self.says(BANKS, "tienen vetos de nueve y diez años del Banco Interamericano de Desarrollo, todos por corrupción y fraude en Panamá")

    def test_a_ban_leaves_the_page_the_day_after_it_ends(self) -> None:
        later = P.Data(Ctx(), today="2027-02-01")
        self.assertTrue(all(not v["hasta"] or v["hasta"] >= "2027-02-01" for v in later.bans))
        self.assertEqual(len(later.bans), sum(not v["hasta"] or v["hasta"] >= "2027-02-01" for v in DATA["vetos"]))
        self.assertLess(len(later.bans), len(FIXED.bans))
        P.hub(later)
        ends = re.findall(r'class="vb" data-ends="([^"]*)"', HUB.body)
        self.assertEqual(Counter(ends), Counter(v["hasta"] for v in DATA["vetos"]))
        self.assertIn("[data-ends]", (RADAR / "radar.js").read_text(encoding="utf-8"))

    def test_words_shared_with_the_cartel_pages(self) -> None:
        ban = next(v for v in DATA["vetos"] if v["nif"] == "A41694266")
        self.assertEqual((ban["alcance"], ban["desde"]), ("todo", "2025-11-20"))
        text = visible({p.path: p for p in C.pages(Ctx())}[C.BAN].body)
        self.assertIn("Inabensa", text)
        self.assertIn("La Autoridad Catalana de la Competencia ha fijado la prohibición en su propia decisión siete veces", text)
        for v in DATA["vetos"]:
            self.assertTrue(P.where(v).startswith(("con ", "dentro ")), v["donde"])
            self.assertTrue(P.why(v, P.rigged(DATA)) and P.why(v, P.rigged(DATA), True))

    def test_highlight(self) -> None:
        h = P.highlight(Ctx())
        self.assertEqual([set(x) for x in h], [{"big", "text", "href"}] * len(h))
        self.assertTrue(all(x["href"].strip("/") + "/" in PAGES for x in h))


@unittest.skipUnless(FULL and (ROOT / "etl/data/raw/integridad/vetos/manifest.json").is_file(), "the official lists are not on disk")
class Documents(unittest.TestCase):
    def test_every_quote_is_in_its_document(self) -> None:
        B.checked()

    def test_published_list_is_what_the_documents_say(self) -> None:
        lists, (bank, people, _), read = B.read_all()
        self.assertEqual({k: (sum(not r["hasta"] or r["hasta"] >= read for r in a), p) for k, (a, p) in lists.items()}, {k: (x["vetos"], x["personas"]) for k, x in DATA["listas"].items()})
        self.assertEqual((len(bank), people, read), (len(BANK), DATA["banco_personas"], READ))


if __name__ == "__main__":
    unittest.main()
