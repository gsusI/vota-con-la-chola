"""/contratos-publicos/defensa/: how decrees and signed orders are read, and every figure the page quotes.

Offline. Invented programmes and companies for the reading; the published files (ui/site/radar/data/defensa.json and
ui/site/public/datos/defensa) for the rest. The checks against the official documents run when these are on disk.
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
import unittest
from collections import defaultdict
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui/site/radar"
OPEN = ROOT / "ui/site/public/datos/defensa"
sys.path[:0] = [str(ROOT), str(RADAR)]

from pages import defensa as P  # noqa: E402

FULL = bool(find_spec("duckdb"))
if FULL:
    from etl.integridad_es import defensa_build as B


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


DATA = Ctx().data("defensa.json")
LOANS, YEARS, BUYS = rows("prestamos.csv"), rows("calendario.csv"), rows("contratos-defensa.csv")
PAGE = next(iter(P.pages(Ctx())))
TEXT = visible(f"{PAGE.title} . {PAGE.description} . {PAGE.h1} . {PAGE.dek} . {PAGE.body}")
NIF = re.compile(r"^[A-HJNP-W]\d{7}[0-9A-J]$")
MONEY = lambda xs, k="importe_eur": sum(float(x[k] or 0) for x in xs)  # noqa: E731
NEW = [r for r in LOANS if r["fecha_real_decreto"] >= "2025"]
DEALS = [r for r in LOANS if r["importe_contrato_eur"]]


@unittest.skipUnless(FULL, "duckdb is not installed")
class Reading(unittest.TestCase):
    """The shapes in which decrees and orders print their calendars, with amounts that do not exist."""

    def test_numbers_and_years(self) -> None:
        self.assertEqual([B.number(t) for t in ("1.234.000", "5,99", "1.000.000,00 €", "»", "2025", "1.23")], [1234000.0, 5.99, 1000000.0, None, 2025.0, None])
        self.assertEqual([B.year_of(t) for t in ("2025", "2026 (*)", "2027 – Euros", "2025-2030", "1.234", "1999")], [2025, 2026, 2027, None, None, None])

    def test_a_calendar_in_one_row_per_year(self) -> None:
        out = [["Año", "Importe"], ["2025", "10.000.000"], ["2026", "20.000.000"], ["Total", "30.000.000"]]
        back = [["Año", "Importe"], ["2030", "12.000.000"], ["2031", "18.000.000"]]
        self.assertEqual(B.calendars([out, back]), [{2025: 1e7, 2026: 2e7}, {2030: 1.2e7, 2031: 1.8e7}])

    def test_a_calendar_in_one_column_per_year(self) -> None:
        self.assertEqual(B.calendars([[["2025", "2026"], ["10.000.000", "20.000.000"]]]), [{2025: 1e7, 2026: 2e7}])

    def test_repayments_that_go_on_in_another_table(self) -> None:
        out, back, more = ([["2025"], ["9.000.000"]], [["2030", "2031"], ["1.000.000", "2.000.000"]], [["2032"], ["6.000.000"]])
        self.assertEqual(B.calendars([out, back, more]), [{2025: 9e6}, {2030: 1e6, 2031: 2e6, 2032: 6e6}])

    def test_one_programme_of_an_annex_with_several(self) -> None:
        d = {"id": "X", "tables": [[["Programa", "2025", "2026", "Total"], ["Primero (Uno)", "1,50", "2,50", "4,00"], ["Segundo (Dos)", "3,00", "", "3,00"], ["TOTAL", "4,50", "2,50", "7,00"]]]}
        self.assertEqual(B.yearly(d, "Uno"), {2025: 1.5e6, 2026: 2.5e6})
        self.assertEqual(B.yearly(d, "Dos"), {2025: 3e6})
        with self.assertRaises(SystemExit):
            B.yearly(d, "Tres")

    def test_a_signed_order(self) -> None:
        text = """
            Entidad: INVENTOS NAVALES, S.A.
            CIF: A00000000
            La entidad solicitó, en fecha 3 de octubre de 2025, el préstamo.
            Primero. Conceder a la entidad un préstamo de 30.000.000 euros.
                 Anualidad        2025          2026
                 Importe (€)      10.000.000    20.000.000
            NOMBRE INVENTADO PRUEBA - 2025-11-04 09:51:55 CET
            La devolución del préstamo al Tesoro se hará así:
                 Anualidad        2030          2031
                 Devolución al    12.000.000    18.000.000
            Segundo. El préstamo se destina a 99.000.000
                 2040             99.000.000
        """
        o = B.order(text)
        self.assertEqual((o["out"], o["back"]), ({2025: 1e7, 2026: 2e7}, {2030: 1.2e7, 2031: 1.8e7}))
        self.assertEqual((o["signed"], o["asked"], o["nif"]), ("2025-11-04", "2025-10-03", "A00000000"))
        self.assertNotIn("INVENTADO", json.dumps(o), "who signs the order is not kept")

    def test_cost_is_the_time_every_euro_is_out(self) -> None:
        out, back = {2025: 100.0, 2026: 100.0}, {2030: 200.0}
        self.assertAlmostEqual(B.cost(out, back, 2), 0.02 * (100 * 5 + 100 * 4))
        self.assertAlmostEqual(B.years_out(out, back), 4.5)
        self.assertEqual(B.cost({2025: 50.0}, {2025: 50.0}, 3), 0)


class Published(unittest.TestCase):
    def test_every_calendar_adds_up_to_its_loan(self) -> None:
        out, back = defaultdict(float), defaultdict(float)
        for r in YEARS:
            out[r["id"]] += float(r["entrega_eur"])
            back[r["id"]] += float(r["devolucion_eur"] or 0)
        self.assertEqual(len({r["id"] for r in LOANS}), len(LOANS))
        self.assertEqual(set(out), {r["id"] for r in LOANS})
        for r in LOANS:
            self.assertAlmostEqual(out[r["id"]], float(r["importe_eur"]), delta=1, msg=r["id"])
            self.assertAlmostEqual(back[r["id"]], float(r["importe_eur"]) if r["primera_devolucion"] else 0, delta=1, msg=r["id"])
            self.assertLessEqual(r["primera_entrega"], r["primera_devolucion"] or "9999", r["id"])

    def test_only_companies(self) -> None:
        for r in LOANS:
            self.assertTrue(NIF.match(r["nif"]) or (r["union_o_consorcio"] == "si" and not r["nif"]), r["id"])
            self.assertEqual(r["union_o_consorcio"] == "si", bool(r["miembros"]), r["id"])

    def test_every_loan_leads_to_its_documents(self) -> None:
        for r in LOANS:
            self.assertTrue(r["enlace_real_decreto"].startswith("https://www.boe.es/diario_boe/txt.php?id=BOE-A-20"), r["id"])
            self.assertEqual(bool(r["convocatoria_bdns"]), r["enlace_orden"].startswith("https://www.infosubvenciones.es/"), r["id"])
            self.assertEqual(bool(r["importe_contrato_eur"]), r["enlace_contrato"].startswith("https://"), r["id"])

    def test_the_page_data_is_the_open_table(self) -> None:
        t = DATA["total"]
        self.assertEqual((t["n"], t["new"], t["calls"]), (len(LOANS), len(NEW), sum(bool(r["convocatoria_bdns"]) for r in LOANS)))
        for key, value in (("eur", MONEY(LOANS)), ("new_eur", MONEY(NEW)), ("no_back_eur", MONEY([r for r in LOANS if not r["primera_devolucion"]])), ("cost", MONEY(LOANS, "intereses_estimados_eur"))):
            self.assertAlmostEqual(t[key], value, delta=len(LOANS), msg=key)
        self.assertEqual(DATA["deals"]["n"], len(DEALS))
        self.assertAlmostEqual(DATA["deals"]["eur"], MONEY(DEALS, "importe_contrato_eur"), delta=len(DEALS))
        flow = defaultdict(lambda: [0.0, 0.0])
        for r in YEARS:
            flow[int(r["ano"])][0] += float(r["entrega_eur"])
            flow[int(r["ano"])][1] += float(r["devolucion_eur"] or 0)
        for y, a, b in DATA["flows"]:
            self.assertAlmostEqual(a, flow[y][0], delta=60, msg=str(y))
            self.assertAlmostEqual(b, flow[y][1], delta=60, msg=str(y))
        self.assertAlmostEqual(sum(f["eur"] for f in DATA["firms"]), MONEY(LOANS), delta=1)

    def test_parts_never_pass_their_whole(self) -> None:
        for r in BUYS:
            self.assertLessEqual(max(float(r["sin_publicidad_eur"]), float(r["una_sola_oferta_eur"])), float(r["importe_eur"]), r["ano"])
        for r in DEALS:
            self.assertLessEqual(float(r["importe_eur"]), float(r["importe_contrato_eur"]), r["id"])

    def test_dictionary_describes_every_column(self) -> None:
        files = json.loads((RADAR / "data/defensa-catalogo.json").read_text(encoding="utf-8"))["files"]
        self.assertEqual({f"datos/defensa/{p.name}" for p in OPEN.glob("*.csv")}, set(files))
        for path, (_, columns) in files.items():
            with (ROOT / "ui/site/public" / path).open(encoding="utf-8", newline="") as f:
                self.assertEqual(list(columns), next(csv.reader(f)), path)


class Words(unittest.TestCase):
    def says(self, *phrases: str) -> None:
        for phrase in phrases:
            self.assertIn(phrase, TEXT)

    def test_title_description_and_links(self) -> None:
        self.assertLessEqual(len(PAGE.title), 66)
        self.assertTrue(110 <= len(PAGE.description) <= 190, len(PAGE.description))
        firms = {k for _, k in Ctx().data("contratos/nombres.json")["s"].values() if k}
        for href in re.findall(r'href="([^"]*)"', PAGE.body):
            if href.startswith("/contratos-publicos/empresa/"):
                self.assertIn(href.split("/")[-2], firms, href)
            elif href.startswith("/datos/defensa/"):
                self.assertTrue((ROOT / "ui/site/public" / href.strip("/")).is_file(), href)
            else:
                self.assertTrue(href.startswith("https://") or href == "/datos/#defensa", href)

    def test_no_label_beyond_the_facts(self) -> None:
        for word in ("sospech", "corrupt", "chanchull", "a dedo", "regalo", "irregular", "ocult", "una persona ha revisado", "a mano"):
            self.assertNotIn(word, TEXT.lower(), word)
        self.assertNotRegex(TEXT, r"\b(nan|None|undefined)\b")
        self.assertNotRegex(TEXT, r"\.\.(?!\.)")

    def test_main_figures(self) -> None:
        self.says(f"{es(MONEY(LOANS) / 1e6)} millones prestados sin intereses para armamento y satélites militares", f"{len(NEW)} de los {len(LOANS)} préstamos son de los últimos dieciséis meses")
        y25 = [r for r in LOANS if r["fecha_real_decreto"].startswith("2025")]
        self.says(f"De los {len(y25)} préstamos de 2025 hemos encontrado el contrato de {len(DEALS)}. Suman {es(MONEY(DEALS, 'importe_contrato_eur') / 1e6)} millones")
        self.assertEqual({r["fecha_adjudicacion"][:7] for r in DEALS}, {"2025-12"})
        self.assertEqual({(r["ofertas"], r["sin_publicidad"]) for r in DEALS}, {("1", "si")})
        before = sum(r["fecha_orden"] < r["fecha_adjudicacion"] for r in DEALS)
        self.says("Todos recibieron una sola oferta y todos se negociaron sin anuncio previo", f"En {before} de los {len(DEALS)}, la orden que concede el préstamo se firmó antes de la fecha de adjudicación")
        self.assertTrue(all(30 <= days(r["fecha_real_decreto"], r["fecha_adjudicacion"]) <= 100 for r in DEALS), "«entre uno y tres meses después»")
        buys = next(r for r in BUYS if r["ano"] == "2025")
        self.says(f"En 2025 Defensa adjudicó {es(float(buys['importe_eur']) / 1e6)} millones; el {es(100 * float(buys['una_sola_oferta_eur']) / float(buys['importe_eur']))} %, con una sola oferta")

    def test_what_is_missing_in_the_grants_database(self) -> None:
        self.assertEqual({r["concesiones_en_bdns"] for r in LOANS if r["convocatoria_bdns"]}, {"0"})
        dark = [r for r in LOANS if "2022" <= r["fecha_real_decreto"] < "2025"]
        self.assertFalse(any(r["convocatoria_bdns"] for r in dark))
        self.says(f"{len(dark)} préstamos de 2022 y 2023, sin ficha. Son {es(MONEY(dark) / 1e6)} millones", "aunque siguen en plazo")
        self.assertEqual(DATA["promise_missing"], [], "every decree since 2022 orders the publication")

    def test_the_other_side_is_told(self) -> None:
        self.says("La ley lo permite", "No: se devuelve", "Es una estimación nuestra, no un dato oficial", "El dato no dice si el precio es alto", "El Supremo no los suspendió", "Los contratos pueden tener ya descontado que la empresa cobra por adelantado",
                  "No encontrar un contrato no quiere decir que no exista")

    def test_highlight(self) -> None:
        h = P.highlight(Ctx())
        self.assertEqual([set(x) for x in h], [{"big", "text", "href"}] * len(h))
        self.assertTrue(all(x["href"] == f"/{P.BASE}" for x in h))


def days(a: str, b: str) -> int:
    from datetime import date
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


@unittest.skipUnless(FULL and (ROOT / "etl/data/raw/integridad/defensa/manifest.json").is_file(), "the official documents are not on disk")
class Documents(unittest.TestCase):
    def test_what_other_bodies_say_is_in_their_documents(self) -> None:
        self.assertEqual(B.checks(), {"promise_missing": []})

    def test_quotes(self) -> None:
        """What the page puts between quotation marks, in the official text. Those of the Court of Auditors are images in the BOE: read on the page."""
        text = lambda ref: B.clean((B.RAW / f"boe/{ref}.xml").read_text(encoding="utf-8"))  # noqa: E731
        decrees = {r["enlace_real_decreto"].split("=")[-1] for r in NEW}
        same = {ref for ref in decrees if re.search(r"capa(z|ces) de proveer la alternativa óptima", text(ref))}
        self.assertEqual({r["beneficiario"] for r in NEW if r["enlace_real_decreto"].split("=")[-1] not in same}, {"Hisdesat"}, "«casi todos los decretos»")
        self.assertIn("la obligación de hacer frente al pago de estos programas es periódica y por tanto, previsible y programable", text("BOE-A-2016-7733"))
        self.assertIn("debemos trasladar aquí cuanto hemos razonado en la STC 126/2016", text("BOE-A-2016-10667"))
        orders = [re.sub(r"\s+", " ", B.pdf(p.stem)) for p in sorted((B.RAW / "bdns").glob("*-*.pdf"))]
        self.assertTrue(any("efectuar el correspondiente ingreso en el Tesoro" in o for o in orders))


if __name__ == "__main__":
    unittest.main()
