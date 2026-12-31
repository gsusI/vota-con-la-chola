"""/municipios/madrid/galapagar/: the votes add up, the tables agree with each other, nobody private is named and every page is fit to read.

Offline: the published files (ui/site/radar/data/galapagar.json and ui/site/public/datos/galapagar) and the pages made from them.
"""
from __future__ import annotations

import csv
import html
import json
import re
import statistics as st
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui/site/radar"
OPEN = ROOT / "ui/site/public/datos/galapagar"
sys.path[:0] = [str(ROOT), str(RADAR)]

from pages import galapagar as P  # noqa: E402


class Ctx:
    def __init__(self):
        self.written: dict[str, str] = {}

    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))

    def public(self, rel: str) -> Path:
        return ROOT / "ui/site/public" / rel

    def write(self, path: str, text: str) -> None:
        self.written[path] = text


def rows(name: str) -> list[dict]:
    with (OPEN / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def visible(body: str) -> str:
    inline = re.sub(r"</?(?:a|b|strong|em)\b[^>]*>", "", re.sub(r"<style.*?</style>", " ", body, flags=re.S))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", inline))).strip()


CTX = Ctx()
DATA = CTX.data("galapagar.json")
G = P.Data(CTX)
PAGES = {p.path.removeprefix(P.BASE).strip("/") or "hub": p for p in P.pages(CTX)}
TEXT = {k: visible(f"{p.title} . {p.description} . {p.h1} . {P.md(p.dek)} . {p.body}") for k, p in PAGES.items()}
SEATS = {"pp": 10, "vox": 3, "no_adscrita": 1, "psoe": 4, "por_galapagar": 2, "get": 1}


class Council(unittest.TestCase):
    """Heard in the recordings, so the arithmetic is the control."""

    def test_groups_hold_the_votes_counted(self) -> None:
        missing = {}
        for v in rows("votaciones"):
            count = {"si": int(v["a_favor"]), "no": int(v["en_contra"]), "abstencion": int(v["abstenciones"])}
            held = Counter()
            for k, n in SEATS.items():
                held[v[k]] += n
            if held["dividido"]:
                self.assertEqual(sum(count.values()), 21, v["asunto"])
            else:
                for k, n in count.items():
                    self.assertGreaterEqual(held[k], n, f"{v['fecha']} {v['asunto']}: {k}")
            missing[(v["fecha"], v["minuto"])] = 21 - sum(count.values())
            self.assertEqual(count["si"] > count["no"], v["resultado"] == "aprobado", v["asunto"])
        self.assertLessEqual(max(missing.values()), 3)

    def test_every_sitting_with_votes_is_there(self) -> None:
        self.assertEqual(sorted({v["fecha"] for v in rows("votaciones")}), ["2025-11-27", "2025-12-18", "2026-01-29", "2026-02-26", "2026-03-26", "2026-04-30", "2026-05-28", "2026-06-25", "2026-07-30", "2026-09-24", "2026-11-03", "2026-11-26", "2026-12-17"])

    def test_motions_and_votes_say_the_same(self) -> None:
        listed = {(m["fecha"], m["asunto"]): m for m in rows("mociones")}
        self.assertEqual(len(listed), len(rows("mociones")))
        for v in rows("votaciones"):
            if v["tipo"] == "mocion" and "no moción" not in v["nota"]:                # one was a request, not a motion
                m = listed[(v["fecha"], v["asunto"])]
                self.assertEqual((set(m["presenta"].split("+")), m["resultado"][:5]), (set(v["presenta"].split("+")), {"aprobado": "aprob", "rechazado": "recha"}[v["resultado"]]), v["asunto"])
        self.assertEqual({m["resultado"] for m in listed.values()} - {"aprobada", "aprobada con cambios", "rechazada", "retirada", "aplazada"}, set())

    def test_headline_figures(self) -> None:
        self.assertEqual(len(G.lost), 0)
        self.assertEqual([(G.motions[y]["si"], G.motions[y]["si"] + G.motions[y]["no"]) for y in ("2023", "2024", "2025")], [(5, 12), (19, 29), (12, 33)])
        self.assertIn(f"{len(G.passed)} de las {len(G.against)} propuestas", TEXT["plenos"])
        self.assertIn(f"ninguna de las {len(DATA['votes'])} votaciones", TEXT["hub"])

    def test_words_that_were_written_by_hand(self) -> None:
        self.assertEqual({(v["asunto"].split(" ")[0], v["presenta"], v["pp"]) for v in G.passed}, {("Usos", "GET", "si"), ("Sitio", "GET", "abstencion"), ("Nacionalidad", "Por Galapagar", "si")})
        tight = min((v for v in G.against if v["resultado"] == "rechazado"), key=lambda v: int(v["en_contra"]) - int(v["a_favor"]))
        self.assertIn(tight["asunto"], P.TIGHT)
        self.assertEqual(tight["vox"], "abstencion")
        again = next(v for v in G.against if v["asunto"] == "Seguir con el proyecto Galapagar Río")
        self.assertEqual((tight["fecha"], again["fecha"], again["en_contra"], again["a_favor"]), ("2026-02-26", "2026-03-26", "10", "8"))
        both = {v["asunto"]: (v["pp"], v["vox"]) for v in G.apart}
        self.assertEqual(both["Entrar en el Pacto de las Alcaldías por el clima y la energía"], ("si", "no"))
        self.assertEqual(both["Contra las balizas V16"], ("no", "si"))
        self.assertEqual(both["Contra la «inmigración masiva»"], ("abstencion", "si"))
        self.assertEqual({k for k, v in both.items() if "abstencion" not in v}, {"Entrar en el Pacto de las Alcaldías por el clima y la energía", "Contra las balizas V16"})
        halal = next(m for m in DATA["motions"] if "halal" in m["asunto"])
        self.assertEqual((halal["fecha"], halal["presenta"], halal["resultado"]), ("2026-03-26", "Vox", "retirada"))
        water = next(v for v in DATA["votes"] if v["asunto"] == "Ampliar el contrato del agua")
        lapsed = next(v for v in DATA["votes"] if v["asunto"].startswith("Dar por prescritos"))
        for v in (water, lapsed):
            self.assertEqual((v["a_favor"], v["en_contra"], v["abstenciones"]), ("13", "0", "7"))
        self.assertIn("2.731.993,24 €", TEXT["presupuesto"])

    def test_seats(self) -> None:
        self.assertEqual(Counter(c["partido"] for c in rows("concejales")), Counter({"PP": 10, "Vox": 3, "No adscrita": 1, "PSOE": 4, "Por Galapagar": 2, "GET": 1}))


class Money(unittest.TestCase):
    def test_budget_balances(self) -> None:
        total = defaultdict(float)
        for r in rows("presupuesto"):
            if r["fase"] == "presupuesto":
                total[(r["anio"], r["lado"])] += float(r["euros"])
        self.assertAlmostEqual(total[("2027", "gastos")], 41_282_572.60, places=2)
        self.assertAlmostEqual(total[("2026", "gastos")], 42_002_170.93, places=2)
        for y in ("2026", "2027"):
            self.assertAlmostEqual(total[(y, "gastos")], total[(y, "ingresos")], places=2)

    def test_contracts_name_no_person(self) -> None:
        for r in rows("contratos"):
            self.assertNotRegex(r["nif"], r"^(\d{8}[A-Z]|[XYZ]\d{7}[A-Z]|E\d{7}[0-9A-Z])$")
            if not r["nif"]:
                self.assertRegex(r["empresa"], r"^(un particular|una comunidad de bienes)$|U\.?T\.?E|S\.?[AL]\.?|Soltec", r["expediente"])       # joint ventures and one firm come without a number

    def test_figures_of_the_contracts_page(self) -> None:
        won = [r for r in rows("contratos") if r["fecha"] >= "2024"]
        self.assertAlmostEqual(sum(float(r["euros"]) for r in won), sum(c["euros"] for c in G.won), places=2)
        fcc = sum(float(r["euros"]) for r in won if r["empresa"].startswith("FCC"))
        self.assertIn(f"{round(fcc / 1e6)} de los {round(sum(float(r['euros']) for r in won) / 1e6)} millones", TEXT["contratos"])

    def test_bills_without_a_contract_are_the_ones_voted(self) -> None:
        voted = [re.search(r"([\d.]+,\d\d) €", v["asunto"])[1] for v in rows("votaciones") if "facturas sin contrato" in v["asunto"]]
        self.assertEqual(len(voted), 5)
        for x in voted:
            self.assertIn(x, TEXT["contratos"])
        self.assertIn(f"{sum(float(x.replace('.', '').replace(',', '.')) for x in voted) / 1e6:.1f}".replace(".", ",") + " millones en cinco votaciones", TEXT["contratos"])


    def test_amounts_the_platform_got_wrong(self) -> None:
        right = {("62/2025", ""): 53902.5, ("22/2025", ""): 722202.16, ("32/2024", ""): 115702.48, ("13/2021", "1"): 89256.2, ("13/2021", "2"): 20495.87, ("13/2021", "3"): 5950.41, ("47/2021", ""): 312000}
        told = {(r["expediente"], r["lote"]): r for r in rows("contratos") if r["nota"]}
        self.assertEqual({k: float(r["euros"]) for k, r in told.items()}, right)
        self.assertTrue(all(float(r["euros_en_la_plataforma"] or 0) != float(r["euros"]) for r in told.values()))
        self.assertGreater(min(float(r["euros"]) for r in rows("contratos")), 100)
        for x in ("53.902,50", "722.202,16", "115.702,48", "Corrección del 31 de diciembre de 2026"):
            self.assertIn(x, TEXT["contratos"])

    def test_minor_contracts_against_the_towns_of_its_size(self) -> None:
        last = {r["municipio"]: int(r["publicados"]) for r in rows("contratos-menores") if r["anio"] == "2026"}
        self.assertEqual((len(last), last["Galapagar"], sum(bool(n) for n in last.values())), (13, 0, 10))
        self.assertIn("De los 13 municipios madrileños de su tamaño, 10 han publicado", TEXT["contratos"])


class Record(unittest.TestCase):
    """The page on irregularities: every case has its document and what the town hall answers."""

    def test_every_case_has_a_document_and_an_answer(self) -> None:
        cases = DATA["cases"]
        self.assertEqual([(c["titulo"], c["enlace"]) for c in cases], [(c["titulo"], c["enlace"]) for c in rows("irregularidades")])
        self.assertEqual(Counter(c["parte"] for c in cases), {"organismo": 9, "ayuntamiento": 8})
        for c in cases:
            self.assertRegex(c["enlace"], r"^https://", c["id"])
            self.assertGreater(len(c["respuesta"]), 30, c["id"])
            self.assertLessEqual(c["fecha"], P.UPDATE, c["id"])
            self.assertIn(f'id="{c["id"]}"', PAGES["irregularidades"].body)
            self.assertIn(f'href="#{c["id"]}"', PAGES["irregularidades"].body)
        self.assertEqual(PAGES["irregularidades"].body.count("<h4>La respuesta</h4>"), 17)
        self.assertEqual((PAGES["irregularidades"].published, PAGES["contratos"].modified), (P.UPDATE, P.UPDATE))

    def test_links_to_a_case_lead_to_one(self) -> None:
        for k, p in PAGES.items():
            for a in re.findall(rf"/{P.BASE}irregularidades/#([\w-]+)", p.body):
                self.assertIn(f'id="{a}"', PAGES["irregularidades"].body, (k, a))

    def test_bills_of_2026_are_the_sum_of_its_votes(self) -> None:
        bills = sum(float(r["euros"]) for r in rows("facturas-sin-contrato") if r["fecha"].startswith("2026"))
        year = next(float(r["euros"]) for r in rows("control-del-gasto") if r["anio"] == "2026")
        self.assertAlmostEqual(bills, year, places=2)
        self.assertAlmostEqual(year, float(next(c["euros"] for c in DATA["cases"] if c["id"] == "facturas")), places=2)
        self.assertIn("4,7 millones en facturas sin contrato en vigor en 2026, el 11 % del presupuesto. En 2018, el otro año con ese dato, fueron 1,1, el 4 % de lo gastado", TEXT["irregularidades"])

    def test_the_vote_of_september_was_not_about_los_altos(self) -> None:
        self.assertEqual([v["fecha"] for v in rows("votaciones") if "Los Altos" in v["asunto"]], ["2026-06-25"])
        self.assertIn("red de municipios gastronómicos", next(v["asunto"] for v in rows("votaciones") if (v["fecha"], v["minuto"]) == ("2026-09-24", "0:48:51")))
        self.assertNotIn("13-8", TEXT["altos-de-la-navata"])


class People(unittest.TestCase):
    def test_elections_add_up(self) -> None:
        polls, valid = defaultdict(int), {}
        for r in rows("elecciones"):
            k = (r["eleccion"], r["convocatoria"])
            polls[k] += int(r["votos"])
            valid[k] = int(r["validos"])
        self.assertEqual({k[0] for k in polls}, {"generales", "autonomicas", "europeas", "municipales"})
        for k, n in polls.items():
            self.assertTrue(0.93 * valid[k] < n <= valid[k], (k, n, valid[k]))                       # the rest are blank ballots

    def test_local_seats(self) -> None:
        by = defaultdict(int)
        for r in rows("elecciones-municipales"):
            by[r["anio"]] += int(r["concejales"] or 0)
        self.assertEqual(by["2023"], 21)

    def test_comparison_has_the_right_median_and_place(self) -> None:
        table = defaultdict(dict)
        for r in rows("comparacion"):
            if r["valor"]:
                table[r["indicador"]][r["municipio"]] = float(r["valor"])
        for c in DATA["compare"]:
            vals = table[c["nombre"]]
            self.assertAlmostEqual(vals["Galapagar"], c["valor"])
            self.assertAlmostEqual(st.median(vals.values()), c["mediana"], delta=0.051)
            self.assertEqual(1 + sum(v > c["valor"] for v in vals.values()), c["puesto"])

    def test_zones_cover_the_town(self) -> None:
        zones = rows("zonas")
        self.assertEqual(len(zones), 13)
        self.assertEqual(sum(int(z["habitantes"]) for z in zones), dict(DATA["town"]["habitantes"])[2024])


class Copy(unittest.TestCase):
    def test_fifteen_pages_with_their_own_title(self) -> None:
        self.assertEqual(set(PAGES), {"hub", *P.NAME})
        for field in ("title", "description", "h1"):
            self.assertEqual(len({getattr(p, field) for p in PAGES.values()}), 15)
        for k, p in PAGES.items():
            self.assertLessEqual(len(p.title), 65, k)
            self.assertTrue(90 <= len(p.description) <= 175, (k, len(p.description)))
            self.assertRegex(p.h1 + p.dek, r"\d", k)

    def test_nothing_broken_in_the_text(self) -> None:
        for k, t in TEXT.items():
            self.assertNotRegex(t, r"\bnan\b|\bNone\b|undefined|\{|\}|sin publicar\b.*sin publicar\b.*mocion", k)
            self.assertNotRegex(t, r"[‘’“”]", k)
            self.assertNotRegex(t, r"\*\*|\]\(", k)

    def test_only_public_offices_are_named(self) -> None:
        council = {c["nombre"] for c in rows("concejales")}
        self.assertEqual(len(council), 21)
        self.assertNotRegex(" ".join(TEXT.values()), r"\b\d{8}[A-Z]\b|\b[XYZ]\d{7}[A-Z]\b")

    def test_every_page_says_where_it_comes_from(self) -> None:
        for k, p in PAGES.items():
            self.assertIn('id="fuentes"', p.body, k)
            self.assertIn("https://", p.body.split('id="fuentes"')[1], k)
            self.assertIn("/datos/", p.body, k)

    def test_links_to_the_other_subjects(self) -> None:
        for k, p in PAGES.items():
            for s in P.NAME:
                if s != k:
                    self.assertIn(f'href="/{P.BASE}{s}/"', p.body, (k, s))


if __name__ == "__main__":
    unittest.main()
