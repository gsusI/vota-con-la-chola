"""/financiacion-partidos/: traps of the official documents, totals that must add up, and the figures quoted in the pages.

Offline: small invented fixtures for the readers, and the published files (ui/site/radar/data and ui/site/public/datos) for the rest.
The few checks that need the downloaded files are skipped when these are not on disk.
"""
from __future__ import annotations

import csv
import datetime as dt
import functools
import hashlib
import html
import json
import re
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RADAR, CSV = ROOT / "ui/site/radar", ROOT / "ui/site/public/datos/partidos"
RAW = ROOT / "etl/data/raw/integridad/partidos"
NOTE = ROOT / "docs/etl/sprints/INTEGRIDAD-20261223/partidos.md"
for folder in (RADAR, ROOT / "etl/integridad_es"):
    sys.path.insert(0, str(folder))

import partidos_catalogo as C  # noqa: E402
import partidos_hallazgos as H  # noqa: E402
import partidos_lectura as L  # noqa: E402
import partidos_mapa as M  # noqa: E402
from kit import join, num, num1  # noqa: E402
from pages import partidos as P  # noqa: E402

READY = bool(find_spec("requests") and find_spec("lxml"))       # the build and the readers of XML and HTML need them
if READY:
    import partidos_build as B  # noqa: E402
    from partidos_fetch import status  # noqa: E402


class Ctx:
    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))


DATA = Ctx().data("partidos.json")


@functools.cache
def table(name: str) -> list[dict]:
    with (CSV / f"{name}.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def total(rows, column: str) -> float:
    return sum(float(r[column] or 0) for r in rows)


def m1(v: float) -> str:
    return num(v / 1e6, 1)


def m2(v: float) -> str:
    return num(v / 1e6, 2)


def plain_text(body: str) -> str:
    body = re.sub(r"<(svg|style|script)\b.*?</\1>", " ", body, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"</?(?:a|b|em|strong|small|span)\b[^>]*>", "", body).replace("<", " <")).replace("\u00a0", " ")).strip()


def visible(body: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", plain_text(body)))


# --- readers, with invented documents ---------------------------------------------------------------------------------

def doc(body: str) -> str:
    return f"<documento><metadatos><titulo>Partido Popular: 9,99</titulo></metadatos><texto>{body}</texto></documento>"


def tr(*cells: str) -> str:
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


class Notices(unittest.TestCase):
    def test_table_with_its_printed_total(self) -> None:
        rows, printed = L.notice(doc("<table>" + tr("Partido", "Euros") + tr("<p>Partido&nbsp;Popular</p>", "1.234,50") + tr("Vox.", "765,50") + tr("VOX", "0,10") + tr("Total:", "2.000,10") + "</table>"))
        self.assertEqual(rows, [("pp", 1234.5), ("vox", 765.5), ("vox", 0.1)])     # one line per coalition: the same party can appear twice
        self.assertEqual(printed, 2000.1)

    def test_paragraphs_instead_of_a_table(self) -> None:
        rows, printed = L.notice(doc("<p>Se publica lo siguiente:</p><p>Partido Popular: 1.234,56.</p><p>Más Madrid-de enero a junio: 10,00</p>"))
        self.assertEqual((rows, printed), ([("pp", 1234.56), ("masmadrid", 10.0)], None))     # the heading of the file is not a payment

    def test_an_unknown_party_stops_the_reader(self) -> None:
        with self.assertRaises(KeyError):
            L.notice(doc("<table>" + tr("Partido Inventado", "1,00") + "</table>"))


@unittest.skipUnless(READY, "needs lxml and requests")
class Results(unittest.TestCase):
    def test_lists_with_and_without_a_seat(self) -> None:
        body = ("<table>" + tr("Circunscripción", "Total escaños", "PARTIDO POPULAR (PP)", "VOX (VOX)") + tr("Villa", "3", "1.000", "2", "500", "1") + tr("Total", "350", "6.001", "3", "2.500", "") + "</table>"
                "<table>" + tr("Circunscripción", "LISTA INVENTADA (LIN).", "OTRA LISTA (OL)") + tr("Total", "1.200", "34") + "</table>")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "resultado.xml"
            path.write_text(doc(body), encoding="utf-8")
            self.assertEqual(L.seats(path), [("pp", "PP", 6001, 3), ("vox", "Vox", 2500, 0)])
            self.assertEqual(L.no_seats(path), [("LISTA INVENTADA (LIN)", 1200), ("OTRA LISTA (OL)", 34)])

    def test_the_law_has_to_give_what_was_paid(self) -> None:
        votes = {"2023": {"listas": [{"id": "pp", "lista": "PP", "votos": 6000, "escanos": 200}, {"id": "psoe", "lista": "PSOE", "votos": 3000, "escanos": 150}]}}
        got = B.formula({"ano": {"pp": {"2025o": 2222222.22}, "psoe": {"2025o": 1277777.78}}}, votes)
        self.assertEqual((got["dotacion"], got["escano"], got["voto"]), (3500000.0, 3333.33, 259.2593))      # a third by seats, two thirds by votes
        self.assertAlmostEqual(got["listas"][0]["por_escanos"] + got["listas"][0]["por_votos"], 2222222.22, places=1)
        with self.assertRaises(SystemExit):
            B.formula({"ano": {"pp": {"2025o": 2222212.22}, "psoe": {"2025o": 1277787.78}}}, votes)

    def test_what_the_money_is_for(self) -> None:
        why = lambda level, call: B.purpose({"nivel1": level, "convocatoria": call})  # noqa: E731
        self.assertEqual([why("ESTADO", "Subvención para la financiación ordinaria"), why("ESTADO", "Gastos de seguridad"), why("ESTADO", "Otra cosa")], ["funcionamiento", "seguridad", "otros"])
        self.assertEqual(why("AUTONOMICA", "Subvenciones electorales, elecciones al Parlamento, grupos parlamentarios"), "elecciones")      # it also names the parliament: the vote goes first
        self.assertEqual(why("AUTONOMICA", "Asignación a los grupos parlamentarios"), "grupos")
        self.assertEqual(why("AUTONOMICA", "Gastos de funcionamiento de los partidos"), "funcionamiento")
        self.assertEqual(why("AUTONOMICA", "Funcionamiento de asociaciones juveniles"), "otros")
        self.assertEqual(why("LOCAL", "Funcionamiento del grupo municipal"), "grupos")


class Beneficiaries(unittest.TestCase):
    def kind(self, nif: str, name: str, registered: bool = False) -> tuple[str, str]:
        return M.classify(nif, name, registered)[:2]

    def test_tax_number_first_and_name_second(self) -> None:
        self.assertEqual(self.kind("G28477727", "NOMBRE QUE NO DICE NADA"), ("partido", "psoe"))
        self.assertEqual(self.kind("V00000001", "GRUPO MUNICIPAL P.S.O.E. VILLAINVENTADA"), ("partido", "psoe"))
        self.assertEqual(self.kind("V00000002", "GRUP MUNICIPAL PARTIT DELS SOCIALISTES DE CATALUNYA VILLAINVENTADA"), ("partido", "psc"))
        self.assertEqual(self.kind("V00000003", "GRUPO POLITICO IZQUIERDA UNIDA VILLAINVENTADA"), ("partido", "iu"))

    def test_coalitions_are_not_split(self) -> None:
        self.assertEqual(self.kind("V00000004", "GRUPO MUNICIPAL PODEMOS-IZQUIERDA UNIDA VILLAINVENTADA"), ("coalicion", ""))
        self.assertEqual(self.kind("V00000005", "UNIDAS PODEMOS VILLAINVENTADA"), ("coalicion", ""))

    def test_bodies_that_are_not_parties(self) -> None:
        for name in ("FUNDACION INVENTADA PARA EL ESTUDIO", "SINDICATO INVENTADO", "ONG INVENTADA"):
            self.assertEqual(self.kind("G00000006", name)[0], "no_partido", name)

    def test_unknown_is_a_valid_answer(self) -> None:
        self.assertEqual(self.kind("G00000007", "VILLAINVENTADA AVANZA"), ("sin_identificar", ""))
        self.assertEqual(self.kind("G00000007", "VILLAINVENTADA AVANZA", registered=True), ("otro", ""))

    def test_natural_persons_are_recognised(self) -> None:
        self.assertTrue(all(M.person(n) for n in ("12345678Z", "X1234567L", "***4567**", "K1234567A")))
        self.assertFalse(any(M.person(n) for n in ("G28477727", "V00000001", "A00000000")))


class Opinions(unittest.TestCase):
    FAIR = "la imagen fiel del patrimonio y de la situación financiera a 31 de diciembre de 2020, así como de los resultados de sus operaciones"

    def read(self, sentence: str) -> tuple[str, int]:
        text = ["portada", "II.1. PARTIDO POPULAR\nA. RENDICIÓN DE LAS CUENTAS", f"El partido las entregó. {sentence} Otra frase.", *[""] * 20]
        got = L.opinions(text, 1573)
        self.assertEqual([(r["partido"], r["ejercicio"]) for r in got], [("pp", 2020)])
        return got[0]["opinion"], got[0]["pagina"]

    def test_the_four_opinions_and_their_page(self) -> None:
        self.assertEqual(self.read(f"En opinión del Tribunal, las cuentas anuales presentan fielmente, en todos los aspectos significativos, {self.FAIR}."), ("favorable", 3))
        self.assertEqual(self.read(f"En opinión del Tribunal, las cuentas anuales presentan fielmente, excepto por los efectos de lo descrito, {self.FAIR}."), ("con salvedades", 3))
        self.assertEqual(self.read(f"En opinión del Tribunal, las cuentas anuales no presentan fielmente {self.FAIR}."), ("desfavorable", 3))
        self.assertEqual(self.read("Por lo anterior, el Tribunal no puede emitir una opinión sobre las cuentas anuales."), ("sin opinión", 3))

    def test_the_index_of_the_report_is_not_a_section(self) -> None:
        text = ["II.1. PARTIDO POPULAR ........ 12\nII.2. VOX 15", "II.1. PARTIDO POPULAR", *[""] * 20]
        self.assertEqual([(a, name) for a, _, name in L.sections(text, 1573)], [(2, "PARTIDO POPULAR")])


class Accounts(unittest.TestCase):
    SHEET = """
        {}
                         PARTIDO POPULAR
                      BALANCE DE SITUACIÓN
                          (en euros)
      ACTIVO                                               2022          2021
      A) ACTIVO NO CORRIENTE                              10,00         20,00
      TOTAL ACTIVO                                     1.100,00        200,00
      A) PATRIMONIO NETO                                  -5,00          7,00
      1. Deudas a largo plazo con entidades de crédito 1.000,50      2.000,00
      1. Deudas a corto plazo con entidades de crédito     0,50         10,00
      2. Otras deudas a corto plazo                      999,00        999,00
    """

    def test_bank_debt_adds_long_and_short_term(self) -> None:
        got = L.balances(["", self.SHEET.format("ANEXO I.1")])
        self.assertEqual([(r["partido"], r["ejercicio"], r["bancos"], r["patrimonio"], r["activo"], r["pagina"]) for r in got], [("pp", 2022, 1001.0, -5.0, 1100.0, 2), ("pp", 2021, 2010.0, 7.0, 200.0, 2)])

    def test_the_balance_of_a_member_of_a_federation_is_not_the_party(self) -> None:
        self.assertEqual(L.balances([self.SHEET.format("ANEXO III")]), [])

    def test_a_table_that_does_not_add_up_is_reported(self) -> None:
        rows = [("pp", {"estado": 1.0, "locales": 2.0, "total": 3.0}), ("vox", {"estado": 1.0, "locales": 1.0, "total": 2.5})]
        self.assertEqual(L.table_faults(rows, {"estado": 2.0, "locales": 3.0, "total": 5.5}), ["fila vox: columnas 2.00, total impreso 2.50"])
        self.assertEqual(L.table_faults(rows[:1], {"estado": 1.0, "locales": 2.5, "total": 3.0}), ["columna locales: filas 2.00, total impreso 2.50"])

    def test_day_of_approval(self) -> None:
        for text, day in (("aprobado por el Pleno en su sesión de 27 de junio de 2024", "2024-06-27"), ("en sesión celebrada el\n 2 de  diciembre de 2026, el Pleno", "2026-12-02")):
            self.assertEqual(L.approved(["portada", text]), day)


class Quotes(unittest.TestCase):
    TEXT = {1711: ["", "", "", "", "Primera página. El partido ha", "recibido 10 euros en\n   dos   pagos y ha devuelto 4 euros después."]}

    def faults(self, quote: str, page: int = 1) -> int:
        with mock.patch.multiple(H, INFRINGEMENTS=(), FINDINGS=(("pp", page, "2021", "origen", quote),), GENERAL={}, UNPAID=(), COUNTS=()):
            return len(H.check(self.TEXT, L.STAMP))

    def test_literal_even_across_two_pages(self) -> None:
        self.assertEqual(self.faults("El partido ha recibido 10 euros en dos pagos"), 0)
        self.assertEqual(self.faults("El partido ha recibido 10 euros […] y ha devuelto 4 euros"), 0)

    def test_a_changed_word_or_order_is_caught(self) -> None:
        self.assertEqual(self.faults("El partido ha recibido 11 euros en dos pagos"), 1)
        self.assertEqual(self.faults("ha devuelto 4 euros […] El partido ha recibido"), 1)

    def test_the_page_is_the_one_where_the_quote_starts(self) -> None:
        self.assertEqual(self.faults("ha devuelto 4 euros después", 1), 1)
        self.assertEqual(self.faults("ha devuelto 4 euros después", 2), 0)


class CompleteList(unittest.TestCase):
    """What the pages quote about each party is everything the rule catches: the build stops when a statement is neither quoted nor set aside."""
    TEXT = ["portada", "II.1. PARTIDO POPULAR\nEn opinión del Tribunal, las cuentas anuales no presentan fielmente su situación, por estos motivos: 1. El pasivo está infravalorado en 10 euros. 2. Los ingresos están sobrevalorados en 20 euros.\nB.2. Balance",
            "El partido tiene una sede en Madrid. Se han cobrado 30 euros en una cuenta de otro uso, lo que incumple lo dispuesto en el artículo 8 de la LOFPP. Las cuentas se entregaron el lunes.", *[""] * 20]
    QUOTES = (("pp", 1, "2021", "opinion", "El pasivo está infravalorado en 10 euros"), ("pp", 1, "2021", "opinion", "Los ingresos están sobrevalorados en 20 euros"), ("pp", 1, "2021", "ley", "Se han cobrado 30 euros en una cuenta de otro uso, lo que incumple lo dispuesto en el artículo 8 de la LOFPP."))

    def gaps(self, quotes: tuple, apart: tuple = ()) -> list[str]:
        with mock.patch.multiple(H, FINDINGS=quotes, APART=apart):
            return H.missing(L.reproaches(self.TEXT))

    def test_reasons_of_the_opinion_and_breaches_of_the_law(self) -> None:
        self.assertEqual([(who, page, kind) for who, page, kind, _ in L.reproaches(self.TEXT)], [("pp", 2, "opinion"), ("pp", 2, "opinion"), ("pp", 3, "ley")])

    def test_a_statement_left_out_is_reported(self) -> None:
        self.assertEqual(self.gaps(self.QUOTES), [])
        self.assertEqual([g[:16] for g in self.gaps(self.QUOTES[:2])], ["pp PDF p. 3 (ley"])
        self.assertEqual(len(self.gaps((("vox", *self.QUOTES[2][1:]), *self.QUOTES[:2]))), 1)              # quoted, but under another party
        self.assertEqual(self.gaps(self.QUOTES[:2], (("pp", "en una cuenta de otro uso", "example"),)), [])


class Sanctions(unittest.TestCase):
    HEAD = ["ORIGEN", "PARTIDO", "NIF", "FECHA", "INFRACCIÓN", "ACUERDO", "IMPORTE", "RECURSO", "RESOLUCIÓN"]

    def read(self, *rows: list[str]) -> list[dict]:
        with mock.patch.object(L, "ruled", return_value=[(4, [self.HEAD, *rows], "")]):
            return L.sanctions(Path("lista.pdf"))

    def test_fine_no_fine_and_not_opened(self) -> None:
        got = self.read(["CONTABILIDAD ANUAL 2020", "VILLA UNIDA (*)", "G 00000001", "Pleno 3/4/2025", "Artículo 14. Seis", "art. 17.Dos", "1.234, 50", "Si", "ESTIMADO, anulada sanción 03/06/2026"],
                        ["CONTABILIDAD ANUAL 2020", "OTRA VILLA", "G00000002", "12/11/2024", "Artículo 14. Seis", "No sancionar", "", "", ""],
                        ["CONTABILIDAD ANUAL 2020", "TERCERA VILLA", "G00000003", "12/11/2024", "Artículo 14. Seis", "No iniciar procedimiento", "", "", ""])
        self.assertEqual([r["resultado"] for r in got], ["multa", "sin sanción", "no iniciado"])
        self.assertEqual((got[0]["partido"], got[0]["nif"], got[0]["fecha"], got[0]["importes"], got[0]["pagina"]), ("VILLA UNIDA", "G00000001", "2025-04-03", [1234.5], 4))

    def test_a_revised_fine_keeps_both_amounts(self) -> None:
        row = ["LOCALES 2019", "VILLA UNIDA", "G00000001", "01/02/2021", "Límite de gasto", "columna de más", "art. 17", "50.000,00 5.000,00", "Si", "ESTIMADO parcialmente"]
        self.assertEqual(self.read(row)[0]["importes"], [50000.0, 5000.0])         # one list has a tenth column, and the first amount is not the one in force

    def test_a_row_with_missing_cells_stops_the_reader(self) -> None:
        with self.assertRaises(ValueError):
            self.read(["LOCALES 2019", "VILLA UNIDA", "G00000001"])


@unittest.skipUnless(READY, "needs lxml and requests")
class Platform(unittest.TestCase):
    def test_status_by_year(self) -> None:
        page = ('<table id="otra"><tr><td>x</td></tr></table><table id="observatorio_rendicions"><tr><th>N.</th><th>Formación</th><th>Ejercicio 2024</th><th>Ejercicio 2025</th></tr>'
                "<tr><td>1</td><td>Villa  Unida</td><td>En plazo</td><td>No rendido</td></tr></table>")
        self.assertEqual(status(page.encode()), [{"nombre": "Villa Unida", "estado": {"2024": "En plazo", "2025": "No rendido"}}])

    def test_one_name_matches_one_row(self) -> None:
        row = lambda name, kind="partido", year=2024: {"formacion": name, "tipo": kind, "ejercicio": year, "estado": "en plazo"}  # noqa: E731
        with mock.patch.object(B, "FILERS", {"pp": ("partido", "PARTIDO POPULAR")}):
            self.assertEqual(B.filed_by([row("PARTIDO POPULAR"), row("PARTIDO POPULAR DE VILLA"), row("PARTIDO POPULAR", "coalición"), row("PARTIDO POPULAR", year=2019)]), {"pp": {"2024": "en plazo"}})
            for rows in ([row("OTRO")], [row("PARTIDO POPULAR DE VILLA"), row("PARTIDO POPULAR DE OTRA")]):
                with self.assertRaises(SystemExit):
                    B.filed_by(rows)


class Europe(unittest.TestCase):
    @staticmethod
    def word(text: str, x: float, y: float, size: float = 10) -> dict:
        return {"text": text, "x0": x, "bottom": y, "size": size}

    def test_figures_go_to_their_column(self) -> None:
        w = self.word
        words = [w("The", 77, 100), w("Netherlands", 95, 100), w("0.96", 437, 102), w("18", 458, 98, 6.5), w("Estonia", 77, 130), w("79%", 169, 130), w("56%", 347, 132), w("4.15", 437, 132), w("Slovenia", 77, 160), w("Note:", 77, 190)]
        got = [r for ws in L.peer_lines(words) if (r := L.peer_row(ws))]
        self.assertEqual([tuple(r.values()) for r in got], [("Países Bajos", None, None, None, 0.96), ("Estonia", 79, None, 56, 4.15), ("Eslovenia", None, None, None, None)])

    def test_zero_is_not_the_same_as_empty(self) -> None:
        w = self.word
        self.assertEqual(L.peer_row([w("Italy", 77, 100), w("0%", 169, 100), w("0", 437, 100)]), {"pais": "Italia", "ordinario": 0, "electoral": None, "ambos": None, "por_habitante": 0.0})


# --- published tables -------------------------------------------------------------------------------------------------

class State(unittest.TestCase):
    def test_payments_by_party_and_year(self) -> None:
        by: dict = defaultdict(float)
        for r in table("estado-pagos"):
            by[r["partido_id"], r["ejercicio"] + r["concepto"][0]] += float(r["importe"])
        flat = {(p, k): v for p, years in DATA["estado"]["ano"].items() for k, v in years.items()}
        self.assertEqual(set(by), set(flat))
        self.assertTrue(all(abs(by[k] - flat[k]) < 0.01 for k in by))

    def test_the_split_adds_up_to_the_yearly_grant(self) -> None:
        g = DATA["formula"]
        self.assertAlmostEqual(g["dotacion"], total((r for r in table("estado-pagos") if r["ejercicio"] == "2025" and r["concepto"] == "ordinaria"), "importe"), places=2)
        self.assertAlmostEqual(sum(x["total"] for x in g["listas"]), g["dotacion"], places=2)
        self.assertEqual(sum(x["escanos"] for x in g["listas"]), 350)
        self.assertAlmostEqual(sum(x["por_escanos"] for x in g["listas"]) * 3, g["dotacion"], delta=0.2)
        for x in g["listas"]:
            self.assertLess(abs(x["por_escanos"] + x["por_votos"] - x["total"]), 1, x["lista"])      # «menos de 1 euro de diferencia»
        votes = {(r["lista"], int(r["votos"]), int(r["escanos"])) for r in table("votos-y-escanos") if r["eleccion"] == "2023"}
        self.assertEqual(votes, {(x["lista"], x["votos"], x["escanos"]) for x in g["listas"]})

    def test_the_old_split_was_paid_until_the_day_of_the_vote(self) -> None:
        """«En 2023 el reparto viejo se pagó hasta el 23 de julio, el día en que se votó, y el nuevo desde el 24»: 23 days of a quarter counted as 93."""
        paid: dict = defaultdict(float)
        for r in table("estado-pagos"):
            if r["partido_id"] == "pp" and r["concepto"] == "ordinaria":
                paid[r["periodo"]] += float(r["importe"])
        self.assertAlmostEqual(paid["2023T3"], paid["2023T2"] * 23 / 93, places=1)
        self.assertAlmostEqual(paid["2023T4"], paid["2025T1"] * (1 + 70 / 93), places=1)

    def test_same_grant_every_year(self) -> None:
        by = {y: total((r for r in table("estado-pagos") if r["ejercicio"] == y and r["concepto"] == "ordinaria"), "importe") for y in ("2022", "2023", "2024", "2025")}
        self.assertLess(max(by.values()) - min(by.values()), 60_000)                                   # «la cantidad es la misma desde finales de 2021»
        self.assertAlmostEqual(by["2025"] * 3 / 4, total((r for r in table("estado-pagos") if r["ejercicio"] == "2026" and r["concepto"] == "ordinaria"), "importe"), delta=1)   # three of the four payments of 2026

    def test_one_notice_pays_two_quarters(self) -> None:
        self.assertEqual(len(DATA["estado"]["trimestres"]), len({r["periodo"] for r in table("estado-pagos")}))
        self.assertNotIn("2024T1", {r["periodo"] for r in table("estado-pagos")})


class Register(unittest.TestCase):
    def test_every_grant_has_its_beneficiary(self) -> None:
        rows, who = table("registro-subvenciones"), {r["nif"]: r for r in table("beneficiarios-y-partidos")}
        self.assertEqual(len(who), len(table("beneficiarios-y-partidos")))
        count, money = Counter(r["nif"] for r in rows), defaultdict(float)
        for r in rows:
            money[r["nif"]] += float(r["importe"])
            self.assertEqual((r["clase"], r["partido_id"]), (who[r["nif"]]["clase"], who[r["nif"]]["partido_id"]))
        self.assertEqual(count, Counter({n: int(r["concesiones"]) for n, r in who.items()}))
        self.assertTrue(all(abs(money[n] - float(r["importe"])) < 0.02 for n, r in who.items()))
        self.assertTrue(all(r["regla"] for r in who.values()))

    def test_classes_add_up(self) -> None:
        reg = DATA["registro"]
        self.assertEqual((sum(c["concesiones"] for c in reg["clases"]), sum(c["nif"] for c in reg["clases"])), (reg["concesiones"], reg["nif"]))
        self.assertAlmostEqual(sum(c["importe"] for c in reg["clases"]), reg["importe"], places=1)
        self.assertAlmostEqual(total(table("registro-subvenciones"), "importe"), reg["importe"], places=1)

    def test_no_natural_person(self) -> None:
        for name in ("registro-subvenciones", "beneficiarios-y-partidos", "sanciones"):
            self.assertFalse([r["nif"] for r in table(name) if r["nif"] and M.person(r["nif"])], name)

    def test_only_parties_get_a_party(self) -> None:
        for r in table("beneficiarios-y-partidos"):
            self.assertEqual(bool(r["partido_id"]), r["clase"] == "partido", r["beneficiario"])


class Court(unittest.TestCase):
    def test_income_adds_up_by_row_and_by_year(self) -> None:
        public, private = ("estado", "autonomicos", "cortes", "asambleas", "locales", "otras", "electoral"), ("cuotas", "cargos", "donaciones", "electorales_privados", "otros")
        by: dict = defaultdict(lambda: [0, 0.0, 0.0])
        for r in table("tribunal-ingresos"):
            self.assertAlmostEqual(sum(float(r[c]) for c in public), float(r["publico"]), delta=0.02, msg=r["partido"])
            self.assertAlmostEqual(sum(float(r[c]) for c in private), float(r["privado"]), delta=0.02, msg=r["partido"])
            self.assertAlmostEqual(float(r["publico"]) + float(r["privado"]), float(r["ingresos"]), delta=0.02)
            if r["pct_publico"]:
                self.assertAlmostEqual(100 * float(r["publico"]) / float(r["ingresos"]), float(r["pct_publico"]), delta=0.051)
            for i, v in enumerate((1, float(r["publico"]), float(r["privado"]))):
                by[r["ejercicio"]][i] += v
        for r in table("tribunal-totales"):
            n, pub, pri = by[r["ejercicio"]]
            self.assertEqual(n, int(r["partidos"]), r["ejercicio"])
            self.assertLess(abs(pub - float(r["publico"])), 0.2, r["ejercicio"])
            self.assertLess(abs(pri - float(r["privado"])), 0.2, r["ejercicio"])
            self.assertAlmostEqual(float(r["publico_ordinario"]) + float(r["electoral"]), float(r["publico"]), places=2)

    def test_constant_euros_and_people(self) -> None:
        for r in table("tribunal-totales"):
            y = r["ejercicio"]
            self.assertAlmostEqual(float(r["publico_euros_2025"]), float(r["publico"]) * 100 / DATA["ine"]["ipc"][y], delta=300)
            self.assertAlmostEqual(float(r["publico_por_habitante"]), float(r["publico"]) / DATA["ine"]["poblacion"][y], delta=0.0051)

    def test_debt(self) -> None:
        by: dict = defaultdict(float)
        for r in table("tribunal-deuda"):
            self.assertAlmostEqual(float(r["bancos"]) + float(r["terceros"] or 0), float(r["total"]), places=2)
            self.assertEqual(r["terceros"] == "", r["fuente"] == "balance")                            # the balance sheets only give bank debt
            by[r["ejercicio"]] += float(r["total"])
        self.assertEqual(set(DATA["deuda"]["total"]), {"2016", "2017", "2019", "2020", "2022"})
        for y, v in DATA["deuda"]["total"].items():
            self.assertAlmostEqual(by[y], v, delta=501 if y == "2016" else 0.2, msg=y)            # 500,78 euros that the 2016 report prints and does not add up

    def test_opinions(self) -> None:
        rows = table("tribunal-opiniones")
        self.assertEqual(len({(r["partido_id"], r["ejercicio"]) for r in rows}), len(rows))
        self.assertEqual(Counter(r["opinion"] for r in rows), {"favorable": 37, "con salvedades": 138, "desfavorable": 64, "sin opinión": 11})
        accounts = {(r["partido_id"], r["ejercicio"]) for r in table("tribunal-ingresos")}
        self.assertEqual({(r["partido_id"], r["ejercicio"]) for r in rows} ^ accounts, {("nc", "2018"), ("nc", "2019")})           # filed years late: with an opinion and without a line in the annexes

    def test_quotes_are_the_published_ones(self) -> None:
        quotes = {html.unescape(r["cita"]) for r in table("tribunal-citas")}
        self.assertEqual(quotes, {q["cita"] for q in DATA["hallazgos"] + DATA["infracciones"] + DATA["impagos"]})
        self.assertEqual(len(table("tribunal-citas")), len(H.FINDINGS) + len(H.INFRINGEMENTS) + len(H.UNPAID))
        for q in quotes:
            self.assertIsNone(re.search(r"\b(?:D\.ª?|Dña\.|don|doña|Sra?\.)\s+[A-ZÁÉÍÓÚÑ]", q), q)     # no names of people

    def test_in_how_many_parties(self) -> None:
        """The number of parties is in the quote, with digits, in words or by name, and «all of them» is a zero."""
        words = {w: n for n, w in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte".split())}
        named = {("web", "2018-2019"): (1, "con excepción de Anova"), ("web", "2021"): (1, "excepto Catalunya en Comú"), ("normas", "2022"): (2, "Con las excepciones de la Agrupación Electoral Teruel Existe y Sobiranistes")}
        audited: dict = defaultdict(set)
        for r in table("tribunal-opiniones"):
            audited[r["ejercicio"]].add(r["partido_id"])
        audited["2018-2019"] = audited["2018"] | audited["2019"]
        for r in DATA["recuento"]:
            key, quote = (r["clave"], r["ejercicio"]), r["cita"]
            if key in named:
                self.assertEqual(r["partidos"], named[key][0], key)
                self.assertIn(named[key][1], quote)
            elif not r["partidos"]:
                self.assertRegex(quote.lower(), "^tod[oa]s l[oa]s (?:formaciones|partidos) polític[oa]s", key)
            else:
                self.assertIn(r["partidos"], {words[w] for w in re.findall(r"\w+", quote.lower()) if w in words} | {int(n) for n in re.findall(r"(?<![\d.,/])\d{1,2}(?![\d.,/]*\d)", quote)}, key)
            self.assertEqual(r["revisados"], len(audited[r["ejercicio"]]), key)
            self.assertLessEqual(r["partidos"], r["revisados"], key)
            self.assertTrue(r["enlace"].endswith(f"I{r['informe']}.pdf#page={r['pagina'] + H.OFFSET[r['informe']]}"), key)
        self.assertEqual(sorted((r["asunto"], r["ejercicio"], r["partidos"]) for r in DATA["recuento"]), sorted((r["asunto"], r["ejercicio"], int(r["partidos"])) for r in table("tribunal-recuento")))
        self.assertEqual(len({(r["clave"], r["ejercicio"]) for r in DATA["recuento"]}), len(DATA["recuento"]))

    def test_sanctions(self) -> None:
        names = {"cuentas anuales": "ordinaria", "elecciones locales de 2015": "electoral-2015", "elecciones locales de 2019": "electoral-2019", "elecciones locales de 2023": "electoral-2023"}
        for name, key in names.items():
            got = Counter(r["resultado"] for r in table("sanciones") if r["lista"] == name)
            want = DATA["sanciones"][key]
            self.assertEqual((got["multa"], got["sin sanción"], got["no iniciado"], sum(got.values())), (want["multas"], want["sin_sancion"], want["no_iniciados"], want["expedientes"]), name)
        fines = [(sum(map(L.number, L.MONEY.findall(r["importe_impreso"]))), r["anulada"] == "si") for r in table("sanciones") if r["lista"] == "cuentas anuales" and r["resultado"] == "multa"]
        self.assertAlmostEqual(sum(v for v, _ in fines), DATA["sanciones"]["importe"]["impuesto"], places=2)
        self.assertAlmostEqual(sum(v for v, void in fines if void), DATA["sanciones"]["importe"]["anulado"], places=2)

    def test_who_filed(self) -> None:
        by: dict = defaultdict(Counter)
        for r in table("cuentas-presentadas"):
            if r["tipo"] == "partido":
                by[r["ejercicio"]][r["estado"]] += 1
        self.assertEqual({y: dict(v) for y, v in by.items()}, DATA["presentadas"]["partidos"])
        for p, years in DATA["presentadas"]["por_partido"].items():
            self.assertNotIn("no presentadas", years.values(), p)                                      # «Los 15 que más dinero público reciben han presentado todas las suyas»

    def test_election_of_2023(self) -> None:
        for column, value in DATA["elecciones2023"]["total"].items():
            self.assertAlmostEqual(total(table("elecciones-2023-gastos"), column), value, places=2)

    def test_europe(self) -> None:
        rows = {r["pais"]: r for r in table("pares-europeos")}
        self.assertEqual(len(rows), 27)
        money = {c: float(r["euros_por_habitante"]) for c, r in rows.items() if r["euros_por_habitante"]}
        share = {c: int(r["pct_conjunto"] or r["pct_ordinario"]) for c, r in rows.items() if r["pct_conjunto"] or r["pct_ordinario"]}
        self.assertEqual((money["España"], share["España"]), (1.13, 80))
        self.assertEqual((sum(v > 1.13 for v in money.values()), len(money) - 1), (14, 19))
        self.assertEqual((sum(v < 80 for v in share.values()), len(share) - 1), (14, 20))
        self.assertEqual({c for c, v in share.items() if v > 80}, {"Chipre", "Finlandia", "Irlanda", "Letonia"})
        self.assertAlmostEqual(DATA["formula"]["dotacion"] / DATA["ine"]["poblacion"]["2020"], 1.13, delta=0.03)       # the study counts the yearly State grant and nothing else


class Files(unittest.TestCase):
    def test_rows_columns_and_sizes(self) -> None:
        self.assertEqual({f.name for f in CSV.glob("*.csv")}, set(DATA["csv"]))
        for name, rows in DATA["csv"].items():
            self.assertEqual(len(table(name[:-4])), rows, name)
            self.assertEqual(list(table(name[:-4])[0]), list(C.FILES[name][1]), name)
            self.assertLess((CSV / name).stat().st_size, 8e6)
        self.assertLess((RADAR / "data/partidos.json").stat().st_size, 2e6)

    def test_every_row_leads_to_an_official_document(self) -> None:
        official = re.compile(r"https://(?:www\.boe\.es|www\.infosubvenciones\.es|www\.tcu\.es|www\.europarl\.europa\.eu|www\.cuentaspartidospoliticos\.es|servicios\.ine\.es)/")
        for name in DATA["csv"]:
            for r in table(name[:-4]):
                url = r.get("enlace", r.get("url"))
                if url is not None:
                    self.assertRegex(url, official, name)

    def test_sources_with_day_and_fingerprint(self) -> None:
        rows = table("fuentes")
        self.assertEqual(len({r["archivo"] for r in rows}), len(rows))
        for r in rows:
            self.assertRegex(r["sha256"], r"^[0-9a-f]{64}$")
            self.assertLessEqual(dt.date.fromisoformat(r["descargado"]), dt.date.fromisoformat(DATA["consulta"]))
            self.assertGreater(int(r["bytes"]), 0)

    def test_nothing_private(self) -> None:
        bad = re.compile(r"/Users/|/home/|file://|[\w.+-]+@[\w-]+\.[a-z]{2,}|(?<![A-Za-z0-9])(?:\d{8}[A-Z]|[XYZ]\d{7}[A-Z])(?![A-Za-z0-9])")
        code = [*(ROOT / "etl/integridad_es").glob("partidos_*.py"), RADAR / "pages/partidos.py"]
        for f in [*CSV.glob("*.csv"), RADAR / "data/partidos.json", RADAR / "data/partidos-catalogo.json", *code, *([NOTE] if NOTE.is_file() else [])]:
            self.assertIsNone(bad.search(f.read_text(encoding="utf-8")), f.name)


# --- pages ------------------------------------------------------------------------------------------------------------

class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pages = P.pages(Ctx())
        cls.by = {p.path: p for p in cls.pages}
        cls.text = {p.path: visible(" ".join((p.h1, P.kit.md(p.dek), p.body))) for p in cls.pages}
        cls.hub, cls.court = cls.text[P.BASE], cls.text[P.BASE + "tribunal-de-cuentas/"]

    def has(self, text: str, *pieces: str) -> None:
        for piece in pieces:
            self.assertIn(piece, text)

    def test_paths_titles_descriptions(self) -> None:
        self.assertEqual(len(self.pages), 2 + 15)
        for what in ("path", "title", "description", "h1"):
            values = [getattr(p, what) for p in self.pages]
            self.assertEqual(len(set(values)), len(values), f"repeated {what}")
        for p in self.pages:
            self.assertRegex(p.path, r"^financiacion-partidos/(?:[a-z0-9-]+/)?$")
            self.assertRegex(p.h1, r"\d", p.path)                                                       # the figure goes in the heading
            self.assertLessEqual(len(p.title), 70, p.path)
            self.assertLessEqual(len(p.description), 230, p.path)

    def test_links_and_anchors_exist(self) -> None:
        for p in self.pages:
            ids = re.findall(r'\bid="([^"]+)"', p.body)
            self.assertEqual(len(ids), len(set(ids)), p.path)
            for h in re.findall(r'href="([^"]*)"', p.body) + [u for _, u in p.links]:
                if h.startswith("#"):
                    self.assertIn(h[1:], ids, p.path)
                elif h.startswith("/datos/"):
                    self.assertTrue((CSV / h.rsplit("/", 1)[1]).is_file(), h)
                elif h.startswith("/"):
                    path, _, anchor = h[1:].partition("#")
                    self.assertIn(path, self.by, f"{p.path} -> {h}")
                    self.assertTrue(not anchor or f'id="{anchor}"' in self.by[path].body, h)
                else:
                    self.assertRegex(h, r"^https://")

    def test_every_chart_has_a_table_a_source_and_a_day(self) -> None:
        for p in self.pages:
            for fig in re.findall(r"<figure\b.*?</figure>", p.body, re.S):
                self.assertIn("<table", fig, p.path)
                self.assertRegex(visible(fig), r"Fuente: .+\. Consulta: 23 de diciembre de 2026\.", p.path)
                self.assertIn('href="https://', fig, p.path)

    def test_every_page_says_what_it_cannot_say(self) -> None:
        for path, text in self.text.items():
            self.has(text, "Lo que estos datos no pueden decir", "Fuentes", "Descargar los datos")
            self.assertTrue("mínimo" in text or "tribunal" in path, path)

    def test_words_the_site_does_not_use(self) -> None:
        banned = re.compile(r"\b(?:gracias a|por culpa de|a cambio de|apenas|chiringuito|insights?|ranking|dataset|undefined|None|nan|hemos revisado|revisión humana|(?:de|a) el (?:PP|PSOE|PSC|PNV|BNG)|y (?:Iz|in|ig)\w+)\b")
        for path, text in self.text.items():
            for quote in DATA["hallazgos"] + DATA["infracciones"] + DATA["impagos"] + DATA["recuento"] + list(DATA["citas"].values()):
                text = text.replace(quote["cita"].rstrip("."), "")
            self.assertIsNone(banned.search(text), f"{path}: {banned.search(text)}")
            slip = re.search(r".{0,40}(?:(?<![.…])\.\.(?!\.)|\*\*|\]\(|[‘’“”]| ,| \.(?=\s)).{0,20}", text)
            self.assertIsNone(slip, f"{path}: {slip and slip.group()}")

    def test_quotes_on_the_pages_are_literal(self) -> None:
        known = [q["cita"] for q in DATA["hallazgos"] + DATA["infracciones"]]
        for path, p in self.by.items():
            for q in re.findall(r"<li>«(.*?)»<small>", p.body, re.S):
                self.assertTrue(any(k.rstrip(".") == html.unescape(q) for k in known), f"{path}: {q[:80]}")
        counted = {r["cita"].rstrip(".") for r in DATA["recuento"]}
        cells = re.findall(r"<td[^>]*>«(.*?)»</td>", self.by[P.BASE + "tribunal-de-cuentas/"].body, re.S)
        self.assertEqual(len(cells), sum(r["ejercicio"] == "2022" and r["partidos"] > 0 for r in DATA["recuento"]))
        self.assertLessEqual({html.unescape(c) for c in cells}, counted)
        for x in DATA["citas"].values():
            self.assertRegex(x["enlace"], r"I1711\.pdf#page=" + str(x["pagina"] + 4) + "$")
        for x in DATA["impagos"]:
            self.assertTrue(x["enlace"].endswith(f"I{x['informe']}.pdf#page={x['pagina'] + H.OFFSET[x['informe']]}"))

    # The figures of the texts, computed again from the open tables.
    def test_figures_of_the_hub(self) -> None:
        y = {r["ejercicio"]: r for r in table("tribunal-totales")}
        last, inc = y["2022"], [r for r in table("tribunal-ingresos") if r["ejercicio"] == "2022"]
        pub, everything = float(last["publico"]), float(last["publico"]) + float(last["privado"])
        self.has(self.hub, f"El {num(100 * pub / everything)} % de lo que ingresan los partidos es dinero público", f"{len(inc)} partidos ingresaron {num(everything / 1e6)} millones de euros: {num(pub / 1e6)} públicos",
                 f"{num(total(inc, 'cargos') / 1e6)} de sus cargos, {num(total(inc, 'cuotas') / 1e6)} de cuotas y {num1(total(inc, 'donaciones') / 1e6)} de donaciones", f"{num(pub / DATA['ine']['poblacion']['2022'], 2)} euros públicos por habitante")
        share = {r["partido"]: 100 * float(r["publico"]) / float(r["ingresos"]) for r in inc if float(r["ingresos"]) >= 2e6}
        self.assertEqual(len(share), 14)
        self.has(self.hub, f"Entre {num(min(share.values()))} y {num(max(share.values()))} de cada 100 euros que ingresan los partidos grandes son públicos")
        low = [r["partido"] for r in inc if float(r["pct_publico"]) <= 50]
        self.assertEqual(low, ["Verdes Equo"])
        self.has(self.hub, f"{len(inc) - 1} de los {len(inc)} partidos revisados en 2022 sacaron de las administraciones más de la mitad")
        giver = {k: total(inc, k) for k in ("estado", "asambleas", "locales")}
        self.has(self.hub, f"El Estado pone {num(giver['estado'] / 1e6)} de los {num(pub / 1e6)} millones públicos, y los grupos de los parlamentos autonómicos, {num(giver['asambleas'] / 1e6)}", f"Los grupos locales pasaron {m1(giver['locales'])} millones a sus partidos")
        self.has(self.hub, f"{num(float(y['2019']['publico_euros_2025']) / 1e6)} millones públicos en 2019, con dos elecciones generales, y {num(float(last['publico_euros_2025']) / 1e6)} en 2022")
        self.assertEqual(max(y, key=lambda a: float(y[a]["publico_euros_2025"])), "2019")
        mine = {r["partido_id"]: r for r in inc}
        self.has(self.hub, f"El PSOE incluye {m1(float(mine['psoe']['locales']))} millones de sus grupos en ayuntamientos y diputaciones; el PP, {m1(float(mine['pp']['locales']))}")
        fee, gift = (max((r for r in inc if float(r["ingresos"]) >= 2e6), key=lambda r: float(r[c]) / float(r["ingresos"])) for c in ("cuotas", "donaciones"))
        self.has(self.hub, f"De los 14, Vox es el que más saca de ellas: {num(100 * float(fee['cuotas']) / float(fee['ingresos']))} de cada 100", f"La excepción es el BNG, con {num(100 * float(gift['donaciones']) / float(gift['ingresos']))} de cada 100")
        self.assertEqual((fee["partido"], gift["partido"]), ("Vox", "BNG"))
        self.assertLess(total(inc, "donaciones") / everything, 0.01)                                   # «menos de 1 euro de cada 100»

    def test_figures_of_the_state(self) -> None:
        paid: dict = defaultdict(float)
        for r in table("estado-pagos"):
            paid[r["partido_id"], r["ejercicio"], r["concepto"]] += float(r["importe"])
        year = lambda a, c="ordinaria": sum(v for (_, y, k), v in paid.items() if (y, k) == (a, c))  # noqa: E731
        votes = [r for r in table("votos-y-escanos") if r["eleccion"] == "2023"]
        self.has(self.hub, f"{num1(year('2025') / 1e6)} millones €", f"Otros {num1(year('2025', 'seguridad') / 1e6)} millones son para seguridad", f"{num(year('2025') / 3 / 350)} €", f"{num(year('2025') * 2 / 3 / total(votes, 'votos'), 2)} € por cada voto")
        pp, psoe, vox = (paid[p, "2025", "ordinaria"] for p in ("pp", "psoe", "vox"))
        self.has(self.hub, f"El PP cobra {m1(pp)} millones al año del Estado; el PSOE, {m1(psoe)}, y Vox, {m1(vox)}")
        self.has(self.hub, f"el PP cobra {num1((paid['pp', '2024', 'ordinaria'] - paid['pp', '2022', 'ordinaria']) / 1e6)} millones más al año, y Ciudadanos, {num1(paid['cs', '2022', 'ordinaria'] / 1e6)} menos")
        self.assertEqual(paid["cs", "2024", "ordinaria"], 0)
        worth = {x["lista"]: x["por_voto"] for x in DATA["formula"]["listas"]}
        self.has(self.hub, f"de {num(min(worth.values()), 2)} euros al año en el BNG a {num(max(worth.values()), 2)} en UPN", "Un tercio se reparte por escaños y dos tercios por votos", "606.450 votos a listas sin diputado", "el PACMA, con 169.237")
        self.assertEqual((min(worth, key=worth.get), max(worth, key=worth.get)), ("BNG", "UPN"))
        ipc = DATA["ine"]["ipc"]
        self.has(self.hub, f"compra un {num(100 - 100 * ipc['2022'] / ipc['2026'])} % menos que en 2022")

    def test_figures_of_debt_and_register(self) -> None:
        owed = defaultdict(dict)
        for r in table("tribunal-deuda"):
            owed[r["ejercicio"]][r["partido_id"]] = (float(r["bancos"]), float(r["total"]))
        now, before = (sum(t for _, t in owed[y].values()) for y in ("2022", "2016"))
        five = sorted(owed["2022"], key=lambda p: -owed["2022"][p][1])[:5]
        self.assertEqual(set(five), {"pp", "psoe", "iu", "pnv", "psc"})
        self.has(self.hub, f"La deuda de los partidos baja de {m1(before)} millones en 2016 a {m1(now)} en 2022", f"deben el {num(100 * sum(owed['2022'][p][1] for p in five) / now)} %",
                 f"El PSOE y el PP debían a los bancos {m1(owed['2015']['psoe'][0] + owed['2015']['pp'][0])} millones en 2015 y {m1(owed['2022']['psoe'][0] + owed['2022']['pp'][0])} en 2022")
        reg = table("registro-subvenciones")
        local = total((r for r in reg if r["fecha"][:4] == "2022" and r["nivel"] == "local" and r["partido_id"]), "importe")
        state = total((r for r in reg if r["fecha"][:4] == "2023" and r["nivel"] == "estatal" and r["finalidad"] == "funcionamiento"), "importe")
        councils = {(r["administracion"], r["organo"]) for r in reg if r["fecha"][:4] == "2022" and r["nivel"] == "local" and r["clase"] != "no_partido"}
        self.has(self.hub, f"{num(len(reg))} ayudas y {num(total(reg, 'importe') / 1e6)} millones de euros desde 2022", f"el registro público de ayudas recoge {m1(local)}", f"en 2023 figuran {m1(state)} millones de ayuda estatal para funcionamiento, y el Estado pagó 52,7",
                 f"registraron alguna ayuda a grupos políticos {len(councils)} ayuntamientos y diputaciones", f"De los {len(table('beneficiarios-y-partidos'))} beneficiarios del registro, {sum(r['clase'] == 'no_partido' for r in table('beneficiarios-y-partidos'))} no son partidos")

    def test_unpaid_bank_debt_in_plain_words(self) -> None:
        """Every amount of the plain text is in the Court's quotes of that party, rounded."""
        said = defaultdict(str)
        for q in DATA["impagos"]:
            said[q["partido"]] += " " + q["cita"]
        self.assertEqual(set(said), set(P.UNPAID))
        for p, text in P.UNPAID.items():
            exact = [float(v.replace(".", "").replace(",", ".")) * (1e6 if m else 1) for v, m in re.findall(r"(\d{1,3}(?:\.\d{3})*(?:,\d+)?)( millones)? (?:de )?euros", said[p])]
            for v, m in re.findall(r"(\d{1,3}(?:\.\d{3})+|\d+,\d+)( millones)?", text):
                amount, step = L.number(v) * (1e6 if m else 1), 10 ** (6 - len(v.partition(",")[2])) if m else 1
                self.assertTrue(any(abs(x - amount) <= step / 2 for x in exact), f"{p}: {v}{m} {exact}")
            self.assertEqual(text.count("{"), sum(q["partido"] == p for q in DATA["impagos"]), p)
        self.has(said["ea"], "considera prescritas tres de dichas operaciones", "el 5 de febrero de 2021")
        self.has(said["unio"], "Nunca antes")
        self.has(self.text[P.BASE + "pp/"], "71.503 euros de créditos")
        self.has(self.text[P.BASE + "izquierda-unida/"], "589.192 euros de intereses de demora")
        self.has(self.text[P.BASE + "eh-bildu/"], "Eusko Alkartasuna. Dejó de pagar")

    def test_the_court_says_seventy(self) -> None:
        """The report gives 70 % for 2021 and 2022: the same accounts without the election subsidies."""
        for r in table("tribunal-totales"):
            if r["ejercicio"] in ("2021", "2022"):
                self.assertEqual(num(100 * float(r["publico_ordinario"]) / (float(r["publico_ordinario"]) + float(r["privado"]))), "70")
        self.has(DATA["citas"]["equilibrar"]["cita"], "ha sido del 70 %", "en cada uno de los años", "equilibrar el peso")
        self.has(self.hub, "El Tribunal de Cuentas habla de un 70 % en 2021 y en 2022")

    def test_dates_of_the_law(self) -> None:
        """LOREG: accounts between 100 and 125 days after the vote (art. 133.1); the Court has 200 days (art. 134.2)."""
        vote = dt.date(2026, 11, 29)
        self.assertEqual([vote + dt.timedelta(d) for d in (100, 125, 200)], [dt.date(2027, 3, 9), dt.date(2027, 4, 3), dt.date(2027, 6, 17)])
        self.has(self.hub, "del 9 de marzo al 3 de abril de 2027", "hasta el 17 de junio para revisarlas", "21.167,64 euros por diputado o senador, 0,81 euros por voto al Congreso y 0,32 por voto al Senado")
        self.assertEqual(DATA["norma"]["orden2026"], {"escano": 21167.64, "voto_congreso": 0.81, "voto_senado": 0.32, "boe": "BOE-A-2026-20962"})

    def test_figures_of_the_court(self) -> None:
        op = Counter(r["opinion"] for r in table("tribunal-opiniones"))
        self.has(self.court, f"{op['favorable']} de {sum(op.values())} cuentas de partidos pasaron sin reparos", "Los seis informes sobre las cuentas anuales", "22 a tiempo y 3 tarde", "Los 25 partidos entregaron sus cuentas", "aprobado el 2 de diciembre de 2026", "El informe tiene 977 páginas")
        nine = defaultdict(list)
        for r in table("tribunal-opiniones"):
            nine[r["partido"]].append(r["opinion"])
        self.assertEqual([p for p, v in nine.items() if v == ["desfavorable"] * 9], ["IU"])
        self.assertEqual({p for p, v in nine.items() if v == ["con salvedades"] * 9}, {"PNV", "PSC", "PSOE"})
        self.has(self.court, "Izquierda Unida suma nueve opiniones desfavorables seguidas; el PNV, el PSC y el PSOE, nueve con reparos")
        who = Counter(p for q in DATA["infracciones"] for p in q["partidos"])
        self.assertEqual((len(DATA["infracciones"]), who.most_common(1)[0]), (29, ("vox", 7)))
        self.assertFalse({"psoe", "psc", "erc", "podemos"} & set(who))
        self.has(self.court, "Aquí están los 29, completos. Vox aparece en 7; el PSOE, el PSC, ERC y Podemos no aparecen en ninguno")
        amounts = [L.number(m) for q in DATA["hallazgos"] for m in re.findall(r"(\d{1,3}(?:\.\d{3})*(?:,\d+)?) euros", q["cita"])]
        self.assertIn(100, amounts)
        self.assertGreater(max(amounts), 2e6)                                                          # «unas hablan de 100 euros y otras, de millones»

    def test_what_repeats_and_what_improves(self) -> None:
        n = {(r["clave"], r["ejercicio"]): (r["partidos"], r["revisados"]) for r in DATA["recuento"]}
        reports = {k: {r["informe"] for r in DATA["recuento"] if r["clave"] == k} for k, _ in n}
        self.assertEqual({k for k, v in reports.items() if len(v) >= 5}, {k for k, _ in P.AGAIN})             # «los incumplimientos que cuentan al menos cinco de los seis informes»
        pc = lambda *key: num(100 * n[key][0] / n[key][1])  # noqa: E731
        of = lambda *key: f"{n[key][0]} de {n[key][1]}"  # noqa: E731
        fees = [100 * a / b for (k, _), (a, b) in n.items() if k == "cuotas"]
        self.assertEqual((n["web", "2022"][0], n["informe_control", "2022"][0]), (0, 0))
        self.has(self.hub, f"entre el {num(min(fees))} % y el {num(max(fees))} % de los partidos ha metido cada año cuotas", f"en 2014 no lo hacía bien el {pc('web', '2014')} %, y en 2022 lo hicieron todos", f"A {n['memoria', '2022'][0]} de los 25 partidos les falta información obligatoria en las cuentas de 2022, y {n['web_donaciones', '2022'][0]} no decían")
        self.has(self.court, f"En 2022 todos publicaron sus cuentas en su web, pero {of('cuotas', '2022')} metieron cuotas", f"el {pc('web', '2014')} % no tenía sus cuentas completas en la web y el {pc('informe_control', '2014')} % no entregó el informe de control interno",
                 f"Sin normas para contratar, o sin publicarlas, estaban {of('normas', '2016')} partidos en 2016 y {of('normas', '2022')} en 2022", f"pasan del {pc('cuotas', '2014')} % de los partidos al {pc('cuotas', '2022')} %", f"el dinero de los grupos locales, del {pc('locales', '2014')} % al {pc('locales', '2022')} %",
                 f"en {of('memoria', '2020')} partidos en 2020 y en {of('memoria', '2022')} en 2022", f"en {of('control', '2022')} no dice qué resultado dio la revisión; en 2017 eran {of('control', '2017')}")
        for r in DATA["recuento"]:                                                                             # the wider rule for the notes to the accounts starts in 2020
            if r["clave"] == "memoria":
                self.assertEqual("PCAFP" in r["cita"], r["ejercicio"] >= "2020", r["ejercicio"])

    def test_figures_of_the_last_report(self) -> None:
        """Sentences written around the conclusions of report 1.711: the figures have to be in the quote."""
        said = {k: q["cita"] for k, q in DATA["citas"].items()}
        self.has(said["contratos"], "19 partidos", "22 millones", "10 las")
        self.has(said["muestra"], "213", "1.077", "35 %")
        self.has(self.court, "19 partidos dijeron que habían firmado contratos de más de 5.000 euros, por 22 millones en total. Diez no anunciaron ninguno. El Tribunal miró 213 contratos de 1.077: en el 35 %", "Tienen que devolver 103.235 euros de 2021 y 117.648 de 2022", "hacía 15 recomendaciones al Gobierno")
        self.has(said["seguridad"], "103.235,32", "117.647,62")
        self.has(said["recomendaciones"], "15 iban dirigidas al Gobierno", "no han sido cumplidas")
        self.has(said["voto"], "una información diferente entre formaciones políticas")
        self.has(said["grupos"], "12 de los 25 partidos políticos fiscalizados en 2021", "y 11 en 2022")
        self.has(self.hub, "11 de los 25 partidos metieron en sus cuentas las de algunos o de todos sus grupos políticos", "14 de los 25 partidos no metieron en sus cuentas")
        self.has(said["parlamentarios"], "60,05 millones en 2022", "61 %")
        self.has(self.hub, "60,05 millones en 2022: el 61 % de lo que recibieron")

    def test_figures_of_fines_and_filing(self) -> None:
        rows = [r for r in table("sanciones") if r["lista"] == "cuentas anuales"]
        late = [r for r in rows if re.match(r"(?i)art[íi]culo 14\. ?seis", r["infraccion"])]
        fined = [r for r in rows if r["resultado"] == "multa"]
        self.assertLessEqual(max([r["fecha"] for r in rows] + [L.iso(r["resolucion_recurso"]) for r in rows]), "2026-06-30")       # «la lista de junio de 2026»
        self.has(self.court, f"El Tribunal publica {len(rows)} decisiones sobre las cuentas anuales. En {len(fined)} puso una multa", f"El Tribunal abrió {len(late)} expedientes, casi todos por esos años, y {sum(r['resultado'] != 'multa' for r in late)} acabaron sin multa")
        years = [[int(y) for y in re.findall(r"20\d\d", r["origen"])] for r in late]
        self.assertGreater(sum(all(2016 <= y <= 2020 for y in v) for v in years) / len(late), 0.9)
        self.assertEqual({r["partido"] for r in late if r["resultado"] == "multa"}, {"NUEVA CANARIAS"})
        filed: dict = defaultdict(Counter)
        for r in table("cuentas-presentadas"):
            if r["tipo"] == "partido":
                filed[int(r["ejercicio"])][r["estado"]] += 1
        self.has(self.court, f"{filed[2025]['no presentadas']} de los {num(sum(filed[2025].values()))} partidos inscritos no han presentado las cuentas de 2025", "no presentaron las cuentas más de 340 partidos inscritos cada año")
        self.assertGreater(min(filed[y]["no presentadas"] for y in range(2016, 2021)), 340)
        self.assertEqual(dt.date(2024, 6, 30).strftime("%w"), "0")                                    # «El último día para entregarlas, el 30 de junio de 2024, fue domingo»
        rows19 = [r for r in table("sanciones") if r["lista"] == "elecciones locales de 2019" and r["anulada"] == "si"]
        self.assertEqual((len(rows19), sum("EN PARTE" in r["resolucion_recurso"] for r in rows19)), (16, 1))
        self.has(self.court, "el Tribunal Supremo ha anulado 16 de las multas de 2019, una de ellas en parte")

    def test_figures_of_the_election(self) -> None:
        rows = table("elecciones-2023-gastos")
        top = max(rows, key=lambda r: float(r["reduccion"]))
        self.has(self.court, f"El Tribunal dio por justificados {num1(total(rows, 'ordinarios') / 1e6)} millones de euros de gasto de campaña y {num1(total(rows, 'envios') / 1e6)} de envío de propaganda",
                 f"{top['nombre']} acumula {num(float(top['reduccion']))} de los {num(total(rows, 'reduccion'))} euros de recorte")

    def test_how_long_the_court_takes(self) -> None:
        for r in DATA["informes"].values():
            if r["aprobado"]:
                for y in r["anos"]:
                    months = (dt.date.fromisoformat(r["aprobado"]) - dt.date(y + 1, 6, 30)).days / 30.4375
                    self.has(self.court, f"Cuentas de {y} {num(months)} meses")
        self.has(self.court, "La ley le da seis meses; con las cuentas de 2022 tardó 41")

    def test_party_pages(self) -> None:
        """«Ha recibido al menos N millones»: State payments since 2022 plus what regions and councils registered, never rounded up."""
        got: dict = defaultdict(float)
        for r in table("estado-pagos"):
            if int(r["ejercicio"]) >= 2022:
                got[r["partido_id"]] += float(r["importe"])
        for r in table("registro-subvenciones"):
            if r["partido_id"] and r["nivel"] != "estatal":
                got[r["partido_id"]] += float(r["importe"])
        cards = sorted(got, key=lambda p: -got[p])[:15]
        self.assertEqual(cards, [p for p, _ in DATA["fichas"]])
        for p in cards:
            page = next(q for q in self.pages if q.path == P.Data(Ctx()).page(p).lstrip("/"))
            said = re.search(r"ha recibido al menos ([\d.,]+) millones de euros públicos desde 2022", page.h1)
            value = L.number(said[1]) * 1e6
            self.assertTrue(0 <= got[p] - value < 1e5, f"{p}: {got[p]} and {page.h1}")
            text = self.text[page.path]
            self.has(text, "Lo que le paga el Estado", "Qué dice el Tribunal de Cuentas", "Otros partidos")
            self.assertEqual("De qué vive" in text, p not in ("sumar", "junts"), p)                    # not audited yet

    def test_tables_in_constant_euros(self) -> None:
        """Every table of a party page that compares years has a column with 2025 prices."""
        ipc = DATA["ine"]["ipc"]
        for p, _ in DATA["fichas"]:
            body = self.by[P.Data(Ctx()).page(p).lstrip("/")].body
            for figure in ("pago-anual", "ingresos-por-ano", "deuda-por-ano"):
                part = re.search(rf'<figure[^>]*id="{figure}".*?</figure>', body, re.S)
                self.assertTrue(part or figure != "pago-anual", p)
                if part:
                    self.assertRegex(visible(part[0]), "euros de 2025", f"{p}: {figure}")
        paid = sum(float(r["importe"]) for r in table("estado-pagos") if (r["partido_id"], r["ejercicio"], r["concepto"]) == ("pp", "2022", "ordinaria"))
        self.has(self.text[P.BASE + "pp/"], f"2022 {num(paid, 2)} {num(paid * 100 / ipc['2022'])} ")

    def test_the_same_blocks_for_every_audited_party(self) -> None:
        for p, _ in DATA["fichas"]:
            page = self.by[P.Data(Ctx()).page(p).lstrip("/")]
            quoted = re.findall(r"<li>«", page.body)
            want = sum(q["partido"] == p for q in DATA["hallazgos"]) + sum(p in q["partidos"] for q in DATA["infracciones"])
            self.assertEqual(len(quoted), want, p)                                                     # all the sentences of that party, none left out
            shown = [int(n) for n in re.findall(r"</summary><ul class=\"said\">|p\.\u00a0(\d+)</a></small></li>", page.body.partition("Lo que señala en las cuentas")[2].partition("<h3>")[0]) if n]
            mine = [q for q in DATA["hallazgos"] if q["partido"] == p]
            self.assertEqual(shown, sorted(q["pagina"] for q in mine if q["tema"] != "opinion") + sorted(q["pagina"] for q in mine if q["tema"] == "opinion"), p)       # breaches first, then reasons, both by page

    def test_front_page_items(self) -> None:
        items = P.highlight(Ctx())
        self.assertGreaterEqual(len(items), 3)
        for i in items:
            path, _, anchor = i["href"].lstrip("/").partition("#")
            self.assertTrue(i["big"] and i["text"] and (not anchor or f'id="{anchor}"' in self.by[path].body))
        self.assertEqual(items[0]["big"], "71 %")

    def test_notes_about_years_without_deputies(self) -> None:
        """Hand-written notes under the matrix of public money."""
        inc = {(r["partido_id"], r["ejercicio"]): r for r in table("tribunal-ingresos")}
        r = inc["bildu", "2014"]
        self.assertEqual((float(r["ingresos"]), float(r["donaciones"])), (100000.56, 100000))
        self.assertLess(float(inc["podemos", "2014"]["pct_publico"]), 20)
        self.assertLess(float(inc["vox", "2018"]["pct_publico"]), 30)


@unittest.skipUnless(NOTE.is_file(), "method note not written")
class MethodNote(unittest.TestCase):
    def test_figures(self) -> None:
        note = NOTE.read_text(encoding="utf-8")
        y = {r["ejercicio"]: r for r in table("tribunal-totales")}
        last = y["2022"]
        pub, everything = float(last["publico"]), float(last["publico"]) + float(last["privado"])
        reg = DATA["registro"]
        wanted = [
            f"{num(100 * pub / everything, 1)} % ({m2(pub)} de {m2(everything)} millones)", f"{num(DATA['formula']['dotacion'], 2)} euros", f"{num(DATA['formula']['escano'], 2)} euros", f"{num(DATA['formula']['voto'], 4)} euros",
            f"{num(reg['concesiones'])} ayudas, {m2(reg['importe'])} millones, {reg['nif']} números fiscales", f"{m2(DATA['deuda']['total']['2022'])} millones", f"{m2(DATA['deuda']['total']['2016'])} millones",
            f"{len(table('tribunal-opiniones'))} cuentas", f"{num(DATA['sanciones']['importe']['impuesto'], 2)} euros", f"{num(DATA['sanciones']['importe']['anulado'], 2)} euros",
            *[f"| {c['clase']} | {c['nif']} | {num(c['concesiones'])} | {m2(c['importe'])} |" for c in reg["clases"]],
            *[f"| {name} | {rows} |" for name, rows in DATA["csv"].items()],
        ]
        for piece in wanted:
            self.assertIn(piece, note)
        for heading in ("Where we are", "Where we are going", "What is next"):
            self.assertIn(heading, note)


@unittest.skipUnless((RAW / "manifest.json").is_file(), "downloaded files not on disk")
class Downloads(unittest.TestCase):
    def test_the_manifest_describes_what_is_on_disk(self) -> None:
        manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
        disk = {str(f.relative_to(RAW)) for f in RAW.rglob("*") if f.is_file() and f.name not in ("manifest.json", ".DS_Store")}
        self.assertEqual(set(manifest), disk)
        self.assertEqual({r["archivo"]: r["sha256"] for r in table("fuentes")}, {k: v["sha256"] for k, v in manifest.items()})
        for name, v in manifest.items():
            size = (RAW / name).stat().st_size
            self.assertEqual(size, v["bytes"], name)
            if size < 3e6:                                                                             # the long reports are compared by size
                self.assertEqual(hashlib.sha256((RAW / name).read_bytes()).hexdigest(), v["sha256"], name)


if __name__ == "__main__":
    unittest.main()
