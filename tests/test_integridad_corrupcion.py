"""Corruption section: the traps of each official source, the published files and every figure a reader is likely to quote.

    python3 -m unittest tests.test_integridad_corrupcion

Nothing goes online and nothing needs the raw downloads. The sources are small made-up pieces with the shape of the real ones
(every personal name is invented), and the copy is compared with numbers recomputed here from the CSV files people download,
apart from the page's own code.
"""
from __future__ import annotations

import ast
import csv
import html
import importlib
import importlib.util
import json
import re
import sys
import tempfile
import types
import unittest
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
OPEN = ROOT / "ui" / "site" / "public" / "datos" / "corrupcion"
sys.path[:0] = [str(RADAR), str(ROOT / "etl" / "integridad_es")]

import justicia_build as B  # noqa: E402
import justicia_europa as E  # noqa: E402
import kit  # noqa: E402
from pages import corrupcion as P  # noqa: E402

# The ledger imports the downloader, which needs `requests`; the system Python may not have it and no test goes online.
with mock.patch.dict(sys.modules, {} if importlib.util.find_spec("requests") else {"requests": types.ModuleType("requests")}):
    L = importlib.import_module("justicia_sentencias")

YEARS = [str(y) for y in range(2016, 2026)]
SITE = {n: json.loads((RADAR / "data" / f"{n}.json").read_text(encoding="utf-8")) for n in
        ("corrupcion", "corrupcion_comunidades", "corrupcion_indultos", "corrupcion_sentencias", "corrupcion_europa")}
WORDS = "cero uno dos tres cuatro cinco seis siete ocho nueve diez".split()


def rows(name: str) -> list[dict]:
    with (OPEN / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def es(v: float, d: int = 0) -> str:
    """1234.5 -> '1.234,5', written apart from kit.num on purpose. Halves go up, as in school."""
    v = int(abs(v) * 10 ** d + 0.5 + 1e-9) / 10 ** d
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def visible(page: str) -> str:
    """What a reader sees in the article: no scripts, styles or drawings, one space between blocks."""
    page = re.search(r"<main.*?</main>", page, re.S)[0]
    page = re.sub(r"<(script|style|svg)\b[\s\S]*?</\1>", " ", page)
    page = re.sub(r"</?(a|strong|em|i|abbr)\b[^>]*>", "", page)
    return re.sub(r" (?=[.,;:)»])", "", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))).strip()


def grid(cls: str, *lines: list) -> str:
    """An HTML table with the shape of the CGPJ ones."""
    return f'<table class="tablaDatos tablaDatos1 datosTramo {cls}">' + "".join("<tr>" + "".join(f'<td class="x">\n {c}&nbsp;</td>' for c in r) + "</tr>" for r in lines) + "</table>"


def quiet(name: str, ok: bool, detail: str = "") -> None:
    if not ok:
        raise AssertionError(f"{name}: {detail}")


# --- Reading the sources ------------------------------------------------------------------------------------------------

class Courts(unittest.TestCase):
    """CGPJ tables, criminal records register and the prosecutor's waiting times."""

    def test_integer(self):
        self.assertEqual([B.integer(x) for x in ("1.328", " 7 ", "0", "", "-", "n.d.")], [1328, 7, 0, None, None, None])

    def test_national_summary(self):
        outcomes = ("Conformidad", "Sin conformidad", "Parcial", "Absolutorias", "Otras")
        page = (grid("tablaI1", ["", "Hombres", "Mujeres"], ["", "Españoles"], ["Tribunal Supremo", *"00000000"], ["Audiencia Nacional", 5, 1, 0, 2, 0, 0, 3, 1],
                     ["CC.AA.", 10, 0, 1, 4, 0, 0, 0, 6], ["Total", 15, 1, 1, 6, 0, 0, 3, 7])
                + grid("tablaP1", ["", "Penal", "Audiencia"], ["Total", 2, 3])
                + grid("", ["Audiencia Nacional", *outcomes], ["Sala de lo Penal", 1, 0, 0, 0, 0], ["Total", 2, 1, 1, 1, 4])
                + grid("", ["Total", *outcomes], ["Total", 3, 1, 1, 2, 4]))
        got = B.add_people(B.cgpj_national(page)["Audiencia Nacional"])
        self.assertEqual((got["personas_fisicas"], got["mujeres"], got["juridicas"], got["abiertos"]), (8, 2, 3, 1), "companies are not people")
        self.assertEqual((got["condenatorias"], got["absolucion"], got["sentencias"], got["resoluciones"]), (4, 1, 5, 9), "other endings are not rulings on guilt")
        self.assertEqual(B.cgpj_national(page)["Total"]["remitidos"], 5)

    def test_regions_are_read_by_header_and_the_jury_table_is_ignored(self):
        page = (grid("tablaI1", ["", *"abcdefgh"], ["Aragón", 1, 0, 0, 1, 0, 0, 0, 1], ["España", 1, 0, 0, 1, 0, 0, 0, 1])
                + grid("tablaP1", ["", "Pendientes", "Ingresados", "Resueltos"], ["Aragón", 9, 4, 3], ["España", 9, 4, 3])
                + grid("tablaAP1_4", ["", "Ingresados", "Reabiertos", "Resueltos", "Pendientes"], ["Aragón", 1, 0, 2, 5])
                + grid("tablaAP2_4", ["", *"abcde"], ["Aragón", 1, 0, 0, 1, 0], ["Navarra", *"-----"])
                + grid("tablaAP2_1", ["", *"abcde"], ["Aragón", 7, 7, 7, 7, 7]))                    # jury trials: loses outcomes
        got = B.cgpj_regions(page)
        self.assertEqual((got["Aragón"]["penal_pendientes"], got["Aragón"]["penal_ingresados"], got["Aragón"]["penal_resueltos"]), (9, 4, 3))
        self.assertEqual((got["Aragón"]["audiencia_condena_conformidad"], got["Aragón"]["audiencia_absolucion"], got["Aragón"]["audiencia_pendientes"]), (1, 1, 5))
        self.assertNotIn("Navarra", got)
        self.assertEqual(B.flows(got["Aragón"]), {"ingresados": 5, "resueltos": 5, "pendientes": 14})

    def test_register_total_is_the_row_the_source_calls_total(self):
        self.assertEqual(B.firmes("COHECHO      10    12\nSuma Total      1.097      1.171\n"), (1097, 1171))
        for text in ("COHECHO 10 12", "Suma Total 1 2\nSuma Total 3 4"):
            with self.assertRaises(ValueError):
                B.firmes(text)

    @staticmethod
    def _waits(*lines: list) -> str:
        head = ["Procedimiento", "Juzgado", "Fecha calificación", "Fecha celebración juicio oral", "Tiempo", "Pendiente señalamiento juicio oral"]
        return grid("", head, *lines) + grid("", head, ["PA 9/9", "JI 6", "01/01/2024", "01/01/2025", "1 año 0 meses 0 días", ""])

    def test_waiting_times(self):
        got = B.waits(self._waits(["DP 1/1", "JCI 1", "04/04/2019", "07/04/2026", "7 años 0 meses 3 días", "Pendiente"], ["DP 2/2", "JCI 2", "07/04/2024", "07/04/2026", "2 años 0 meses 0 días", ""],
                                  ["DP 3/3", "JCI 3", "07/04/2025", "07/10/2026", "1 año 6 meses 0 días", ""], ["DP 4/4", "JCI 4", "27/05/2016", "20/01/2017", "0 años 7 meses 24 días", ""]))
        self.assertEqual([r["estado"] for r in got], ["sin fecha", "sin fecha", "con fecha", "empezado", "empezado"], "the day of the table means no date yet, even without the word")
        self.assertEqual([round(r["anos"], 1) for r in got], [7.0, 2.0, 1.5, 0.7, 1.0])
        self.assertEqual({r["tribunal"] for r in got[:4]}, {"Audiencia Nacional"})

    def test_waiting_time_that_does_not_fit_its_dates_stops_the_build(self):
        with self.assertRaises(ValueError):
            B.waits(self._waits(["DP 1/1", "JCI 1", "04/04/2019", "07/04/2026", "2 años 0 meses 3 días", "Pendiente"]))


def decree(title: str = "Real Decreto 41/1998, de 16 de enero, por el que se indulta a doña Fulana Inventada Prueba.", text: str = "", **kw) -> dict:
    body = text or ("Visto el expediente de indulto de doña Fulana Inventada Prueba, condenada por la Audiencia Provincial de Sevilla, en sentencia de 3 de marzo de 1995, como autora de un delito de "
                    "malversación de caudales públicos, a la pena de cuatro años de prisión, por hechos cometidos en los años 1989 y 1990, a propuesta de la Ministra de Justicia, "
                    "Vengo en conmutar a doña Fulana Inventada Prueba la pena privativa de libertad impuesta por otra de dos años, a condición de que no vuelva a delinquir. Dado en Madrid")
    return {"id": "BOE-A-1998-0", "titulo": title, "texto": body, "publicado": "1998-02-10", "departamento": "Ministerio de Justicia"} | kw


class Pardons(unittest.TestCase):
    """Decrees: 10,827 titles typed by hand since 1996, with their slips."""

    def test_one_decree(self):
        got = B.pardon(decree())
        self.assertEqual((got["fecha"], got["gobierno"], got["delitos"], got["alcance"]), ("1998-01-16", "José María Aznar", ["Malversación"], "Cambia la pena por otra más leve"))
        self.assertEqual((got["hechos"], got["sentencia"], got["comunidad"], got["ministerio"]), ([1989, 1990], "1995-03-03", "andalucia", "Justicia"))
        self.assertEqual(got["condena"], "como autora de un delito de malversación de caudales públicos, a la pena de cuatro años de prisión")
        self.assertEqual(got["indulto"], "Vengo en conmutar a la persona condenada la pena privativa de libertad impuesta por otra de dos años", "no name and no conditions")

    def test_typing_slips_in_titles(self):
        for title, day in {"Real Decreto D41/1998, de 16 de enero, por el que se indulta a don X.": "1998-01-16", "Real Decreto 1148 /2005, de 26 de septiembre, por el que se indulta a don X.": "2005-09-26",
                           "Real Decreto 2209/12004, de 12 de noviembre, por el que se indulta a don X.": "2004-11-12", "Real Decreto 1.234/2002, de 5 julio, por la que se indulta a don X.": "2002-07-05",
                           "Real Decreto 9/2006 de 13 de setiembre, por el que se concede el indulto a don X.": "2006-09-13"}.items():
            with self.subTest(title):
                self.assertEqual(B.pardon(decree(title))["fecha"], day)

    def test_impossible_year_is_the_year_of_publication(self):
        self.assertEqual(B.pardon(decree("Real Decreto 1343/1977, de 1 de agosto, por el que se indulta a don X.", publicado="1997-09-18"))["fecha"], "1997-08-01")

    def test_what_is_not_a_pardon(self):
        for title in ("Corrección de errores del Real Decreto 41/1998, de 16 de enero, por el que se indulta a don X.", "Sentencia de 20 de febrero de 2013 por la que se anula el Real Decreto 1668/2011",
                      "Real Decreto 5/1999, de 8 de enero, por el que se nombra a don X."):
            with self.subTest(title):
                self.assertIsNone(B.pardon(decree(title, departamento=None)))

    def test_facts_dated_after_the_ruling_are_a_slip_of_the_decree(self):
        self.assertEqual(B.pardon(decree(text=decree()["texto"].replace("1989 y 1990", "1997")))["hechos"], [])

    def test_names_never_survive(self):
        title = "Real Decreto 41/1998, de 16 de enero, por el que se indulta a don Mengano de la Prueba y Ficticio."
        text = B.anonymous("Vengo en indultar a don Mengano de la Prueba y Ficticio, y a doña Otra Persona Inventada, la pena.", title)
        self.assertNotRegex(text, r"Mengano|Prueba|Ficticio|Otra|Inventada")
        self.assertEqual(B.leaks(text, title), [])
        self.assertEqual(B.leaks("la pena del señor Ficticio", title), ["Ficticio"], "a surname without «don» must be caught")

    def test_judges_and_private_people_are_not_on_the_list(self):
        base = decree()["texto"]
        judge = base.replace("malversación de caudales públicos", "prevaricación").replace("condenada por", "miembro de la Carrera Judicial, condenada por")
        self.assertEqual(B.pardon(decree(text=judge))["delitos"], [])
        self.assertEqual(B.pardon(decree(text=base.replace("malversación de caudales públicos", "revelación de secretos de empresa")))["delitos"], [])
        self.assertEqual(B.pardon(decree(text=base.replace("malversación de caudales públicos", "revelación de secretos cometido por funcionario")))["delitos"], ["Revelación de secretos por funcionario"])
        self.assertEqual(B.pardon(decree(text=base.replace("malversación de caudales públicos", "cohecho y otro de infidelidad en la custodia de documentos")))["delitos"],
                         ["Cohecho", "Infidelidad en la custodia de documentos"])

    def test_scope(self):
        change, part, rest = "Cambia la pena por otra más leve", "Perdona una parte de la pena", "Perdona lo que quedaba por cumplir"
        for text, want in {
            "Vengo en conmutar la pena impuesta por otra de dos años de prisión": change, "Vengo en indultar la pena de prisión a otra de dos años": change,
            "Vengo en indultar la mitad de la pena privativa de libertad": part, "Vengo en indultar dos terceras partes, un tercio, de la pena": part, "Vengo en indultar un año y seis meses de la pena impuesta": part,
            "Vengo en indultar la pena privativa de libertad pendiente de cumplimiento": rest, "Vengo en indultar las penas de inhabilitación pendientes de cumplimiento": rest,
        }.items():
            with self.subTest(text):
                self.assertEqual(B.scope(text), want)

    def test_government_in_office_on_the_day_of_the_decree(self):
        for day, name in {"1996-05-04": "Felipe González", "1996-05-05": "José María Aznar", "2004-04-16": "José María Aznar", "2004-04-17": "José Luis Rodríguez Zapatero", "2011-12-20": "José Luis Rodríguez Zapatero",
                          "2011-12-21": "Mariano Rajoy", "2018-06-01": "Mariano Rajoy", "2018-06-02": "Pedro Sánchez"}.items():
            self.assertEqual(B.government(day), name, day)


class Outside(unittest.TestCase):
    """The index workbook and the survey's annex tables."""

    def test_workbook_in_strict_open_xml(self):
        main, rel = "http://purl.oclc.org/ooxml/spreadsheetml/main", "http://purl.oclc.org/ooxml/officeDocument/relationships"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.xlsx"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="Hoja" sheetId="1" r:id="rId1"/></sheets></workbook>')
                z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
                z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{main}"><si><t>País</t></si><si><r><t>Es</t></r><r><t>paña</t></r></si></sst>')
                z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{main}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="inlineStr"><is><t>nota</t></is></c></row>'
                           '<row r="2"><c r="A2" t="s"><v>1</v></c><c r="B2"/><c r="C2"><v>55</v></c></row></sheetData></worksheet>')
            self.assertEqual(E.workbook(path), {"Hoja": [{"A": "País", "C": "nota"}, {"A": "España", "C": 55.0}]})

    @staticmethod
    def _page(es: str) -> str:
        return ("QA5 How widespread do you think the problem of\n corruption is in (OUR COUNTRY)?\n EU28   1 0 1 0 1 0 1 0 1 0 1 0 1 0\n EU27   30 1 41 1 20 = 3 0 2 1 71 2 23 -1\n"
                + f" ES   {es}\n PT   40 1 50 1 5 0 1 0 1 1 90 2 6 -1\n IT   30 1 50 1 15 0 2 0 1 1 80 2 17 -1\n FR   20 1 50 1 20 0 5 0 1 1 70 2 25 -1\n DE   10 1 40 1 35 0 9 0 1 1 50 2 44 -1\n")

    def test_survey_rows(self):
        page = self._page("50 2 42 1 5 -1 1 0 1 -2 92 3 6 -1")
        self.assertEqual(E.country_rows(page)["UE"][:6], [30, 1, 41, 1, 20, 0], "the current EU, with «=» read as no change")
        self.assertEqual(E.widespread("x\f" + page, 2026), {"UE": 71, "ES": 92, "PT": 90, "IT": 80, "FR": 70, "DE": 50})

    def test_survey_total_that_does_not_fit_stops_the_build(self):
        with self.assertRaises(ValueError):
            E.widespread(self._page("50 2 42 1 5 -1 1 0 1 -2 80 3 6 -1"), 2026)

    def test_tables_read_by_eye_add_up(self):
        for year, table in E.BY_EYE.items():
            for country, (very, fairly, total) in table.items():
                self.assertLessEqual(abs(very + fairly - total), 1, (year, country))


class Ledger(unittest.TestCase):
    """The hand-written list of final rulings."""

    @staticmethod
    def _reader(cases: list[dict]):
        """A stand-in for the downloads: every document holds the quotes and references it should."""
        texts = defaultdict(str)
        for c in cases:
            texts[c["cita_doc"]] += " " + L.flat(c["cita"])
            for d in c["docs"]:
                texts[d] += " " + c["ecli"]
        return texts

    def _problems(self, cases: list[dict], texts: dict) -> list[str]:
        with mock.patch.object(L, "CASES", cases), mock.patch.object(L, "REGION", {}):
            return L.problems({d: t for d, t in texts.items() if d.startswith("BOE-")}, read=lambda d: texts[d])

    def test_checks_of_the_ledger(self):
        self.assertEqual(self._problems(L.CASES, self._reader(L.CASES)), [])
        case = next(c for c in L.CASES if c["ecli"] and not c["cita_doc"].startswith("BOE-"))
        good = self._reader([case])
        for change, message in (({"cita": "una frase que no está"}, "the quote is not in"), ({"cita": "palabra " * 26}, "quote of 26 words"), ({"ecli": "ECLI:ES:TS:1900:1"}, "is in none of its notes"),
                                ({"partido": ["Partido Inventado"]}, "unknown party")):
            with self.subTest(message):
                self.assertTrue(any(message in p for p in self._problems([case | change], good)))
        self.assertTrue(any("repeated" in p for p in self._problems([case, case], good)))

    def test_years_until_the_final_ruling(self):
        self.assertEqual(L.years_to_final({"hechos": "1987-1990", "fecha": "1997-10-28"}), 7)
        self.assertIsNone(L.years_to_final({"hechos": "", "fecha": "2004-10-18"}))
        self.assertIsNone(L.years_to_final({"hechos": "desde 2004", "fecha": "2014-10-18"}), "no last year, no length")

    def test_same_fields_for_every_case_and_party(self):
        self.assertEqual({tuple(sorted(c)) for c in L.CASES}, {tuple(sorted(L.CASES[0]))})
        for c in L.CASES:
            with self.subTest(c["id"]):
                self.assertTrue(all(c[k] for k in ("nombre", "tribunal", "fecha", "administracion", "cargos", "partido", "delitos", "resumen", "cita", "prueba", "leido", "docs")))
                date.fromisoformat(c["fecha"])
                self.assertLessEqual(len(c["cita"].split()), 25)
                self.assertTrue(set(c["partido"]) <= L.PARTIES.keys())
        self.assertTrue(all(c["motivo"] and c["docs"] for c in L.LEFT_OUT))
        self.assertFalse({c["nombre"] for c in L.LEFT_OUT} & {c["nombre"] for c in L.CASES})


# --- What is published --------------------------------------------------------------------------------------------------

class Published(unittest.TestCase):
    """Files for the pages and for download."""

    FILES = {"procesos_cgpj.csv", "condenas_firmes_ine.csv", "condenas_firmes_ine_comunidades.csv", "condenas_firmes_registro.csv", "fiscalia_anticorrupcion.csv", "indultos.csv", "indultos_todos.csv",
             "percepcion.csv", "recomendaciones_europa.csv", "sentencias_firmes.csv"}

    def test_files_sizes_and_format(self):
        self.assertEqual({p.name for p in OPEN.iterdir()}, self.FILES)
        for p in OPEN.iterdir():
            self.assertLessEqual(p.stat().st_size, 8 << 20, p.name)
            text = p.read_text(encoding="utf-8")
            self.assertFalse(text.startswith("\ufeff") or "\r" in text, p.name)
            table = rows(p.name)
            self.assertTrue(table and all(None not in r and None not in r.values() for r in table), f"{p.name}: uneven rows")
            for r in table:
                for k, v in r.items():
                    if k.startswith(("fecha", "publicado")) and v:
                        self.assertRegex(v, r"^\d{4}-\d\d-\d\d$", f"{p.name} {k}")
        for name in SITE:
            self.assertLessEqual((RADAR / "data" / f"{name}.json").stat().st_size, 2 << 20, name)

    def test_no_names_and_no_local_paths(self):
        for p in (*OPEN.iterdir(), *(RADAR / "data").glob("corrupcion*.json")):
            text = p.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"/Users/|/home/|file://|/tmp/", p.name)
            self.assertNotRegex(text, r"\b(?:[Dd]on|[Dd]oña|D\.ª|Dña\.|D\.)\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]", p.name)

    def test_court_series_adds_up(self):
        table = rows("procesos_cgpj.csv")
        fields = ("personas", "mujeres", "juridicas", "procedimientos", "sentencias", "condenatorias", "conformidad", "sin_conformidad", "parcial", "absolutorias", "otras")
        self.assertEqual((len(table), len({(r["trimestre"], r["ambito"]) for r in table})), (45 * 20, 45 * 20))
        years: dict = defaultdict(Counter)
        for r in table:
            n = {k: int(r[k]) for k in fields}
            self.assertEqual(n["condenatorias"], n["conformidad"] + n["sin_conformidad"] + n["parcial"])
            self.assertEqual(n["sentencias"], n["condenatorias"] + n["absolutorias"])
            years[r["trimestre"][:4], r["ambito"]].update(n)
        areas = {r["ambito"] for r in table} - {"España"}
        for y in YEARS:
            for k in fields:
                self.assertEqual(years[y, "España"][k], SITE["corrupcion"]["anos"][y][k], (y, k))
                apart = {("2016", "personas"): 14, ("2016", "procedimientos"): 2}.get((y, k), 0)        # not placed in any region by the source
                if k == "mujeres" and y == "2016":
                    continue
                self.assertEqual(years[y, "España"][k] - sum(years[y, a][k] for a in areas), apart, (y, k))
        for r in SITE["corrupcion_comunidades"]["comunidades"]:
            for y in YEARS:
                self.assertEqual({k: years[y, r["nombre"]][k] for k in fields}, {k: r["anos"][y][k] for k in fields}, (r["slug"], y))

    def test_final_convictions(self):
        ine = {(int(r["ano"]), r["codigo"]): int(r["delitos_con_condena_firme"]) for r in rows("condenas_firmes_ine.csv")}
        regions = Counter()
        for r in rows("condenas_firmes_ine_comunidades.csv"):
            regions[int(r["ano"])] += int(r["delitos_contra_la_administracion_sin_desobediencia"])
        for y in range(2013, 2026):
            self.assertEqual(sum(ine[y, f"19.{i}"] for i in range(1, 10)), ine[y, "19"], y)
            self.assertEqual(sum(ine[y, k] for k in B.INE_CORE), SITE["corrupcion"]["ine"]["nucleo"][str(y)])
            self.assertEqual(regions[y], ine[y, "19"] - ine[y, "19.3"], y)
        register = rows("condenas_firmes_registro.csv")
        self.assertEqual((len(register), register[0]["trimestre"], register[-1]["trimestre"]), (38, "2015T3", "2024T4"))

    def test_pardons(self):
        every, listed, site = rows("indultos_todos.csv"), rows("indultos.csv"), SITE["corrupcion_indultos"]
        self.assertEqual({r["boe"] for r in every if r["delito_de_la_lista"] == "sí"}, {r["boe"] for r in listed})
        self.assertEqual(len({r["boe"] for r in every}), len(every))
        self.assertTrue(all(re.fullmatch(r"BOE-A-\d{4}-\d+", r["boe"]) for r in every))
        for r in every:
            self.assertEqual(r["gobierno"], B.government(r["fecha"]))
            self.assertLessEqual(r["fecha"], r["publicado"], r["boe"])
        for r in listed:
            self.assertTrue(r["condena"] and r["indulto"] and r["delitos_de_la_lista"], r["boe"])
            self.assertLess(r["fecha_sentencia"], r["fecha"], r["boe"])
            self.assertTrue(all(int(y) <= int(r["fecha_sentencia"][:4]) for y in r["anos_de_los_hechos"].split("; ") if y), r["boe"])
        self.assertEqual({y: [sum(r["fecha"][:4] == y for r in every), sum(r["fecha"][:4] == y for r in listed)] for y in site["anos"]}, site["anos"])
        self.assertEqual([(g["nombre"], g["decretos"], g["lista"]) for g in site["gobiernos"]],
                         [(g["nombre"], sum(r["gobierno"] == g["nombre"] for r in every), sum(r["gobierno"] == g["nombre"] for r in listed)) for g in site["gobiernos"]])
        self.assertEqual(dict(Counter(r["alcance"] for r in listed)), site["alcance"])
        self.assertEqual(dict(Counter(o for r in listed for o in r["delitos_de_la_lista"].split("; "))), site["delitos"])

    def test_ledger_file(self):
        table, site = rows("sentencias_firmes.csv"), SITE["corrupcion_sentencias"]
        self.assertEqual([r["nombre"] for r in table], [c["nombre"] for c in site["casos"]])
        self.assertEqual({c["id"] for c in site["casos"]}, {c["id"] for c in L.CASES}, "the published ledger is the current one")
        self.assertEqual([c["nombre"] for c in site["fuera"]], [c["nombre"] for c in L.LEFT_OUT])
        self.assertEqual(site["partidos"], L.PARTIES)
        for r in table:
            self.assertRegex(r["cita_url"], r"^https://(www\.)?(poderjudicial|boe|tribunalconstitucional)\.es/|^https://hj\.tribunalconstitucional\.es/", r["nombre"])
        self.assertFalse(any("total" in k for k in site), "no totals by party")

    def test_europe(self):
        table = rows("recomendaciones_europa.csv")
        greco = Counter(r["estado"] for r in table if r["organismo"].startswith("GRECO"))
        self.assertEqual([greco["Aplicada"], greco["Aplicada en parte"], greco["Sin aplicar"]], SITE["corrupcion_europa"]["greco"]["recuento"])
        for r in table:
            if r["organismo"] == "Comisión Europea":
                self.assertTrue(r["estado"] and r["cita"], r)
        wide = {(r["pais"], r["ano"]): float(r["valor"]) for r in rows("percepcion.csv") if "extendida" in r["indicador"]}
        self.assertEqual(len(wide), 6 * 8)
        self.assertTrue(all(40 <= v <= 100 for v in wide.values()))


class Note(unittest.TestCase):
    """The method note next to the sprint: it must not drift from the data."""

    TEXT = (ROOT / "docs/etl/sprints/INTEGRIDAD-20261223/corrupcion.md").read_text(encoding="utf-8")

    def test_catalogue_entry(self):
        """The entry proposed for ui/site/radar/catalog.py describes every file and every column, in order, and nothing else."""
        entry = ast.literal_eval("[" + re.search(r"```python\n(.*?)```", self.TEXT, re.S)[1] + "]")[0]
        self.assertEqual({f.rsplit("/", 1)[1] for f in entry["files"]}, Published.FILES)
        for path, (_, fields) in entry["files"].items():
            with (ROOT / "ui/site/public" / path).open(encoding="utf-8", newline="") as fh:
                self.assertEqual(list(fields), next(csv.reader(fh)), path)

    def test_figures(self):
        every, listed = len(rows("indultos_todos.csv")), len(rows("indultos.csv"))
        w = SITE["corrupcion"]["fiscalia"]["esperas"]
        for phrase in (f"{every:,} royal decrees", f"{listed} of {every:,}", f"{w['total']} waits to trial (median {w['mediana']} years)", f"Ledger: {len(L.CASES)} cases", f"{len(L.LEFT_OUT)} cases left out",
                       f"{SITE['corrupcion']['espera_sentencias']['casos']} cases of the ledger (median {SITE['corrupcion']['espera_sentencias']['mediana']} years)"):
            self.assertIn(phrase, self.TEXT)
        self.assertNotRegex(self.TEXT, r"/Users/|/home/|file://")
        named = set(re.findall(r"`([a-z]+(?:-[a-z]+)+|ere|mascarillas|invercaria|malaya|palau)`", self.TEXT.split("## For a person to settle")[1].split("## Entry")[0]))
        self.assertTrue(named and named <= {c["id"] for c in L.CASES}, named - {c["id"] for c in L.CASES})


# --- What the pages say -------------------------------------------------------------------------------------------------

class Ctx:
    """What build.py gives to a page module, without writing anything."""
    data = staticmethod(lambda name: SITE[name.removesuffix(".json")])
    public = staticmethod(lambda rel: ROOT / "ui" / "site" / "public" / rel)
    exists = staticmethod(lambda rel: (ROOT / "ui" / "site" / "public" / rel).is_file())
    built = staticmethod(lambda rel: "")
    write = staticmethod(lambda rel, text: None)


class Copy(unittest.TestCase):
    """Every headline figure, recomputed from the CSV files and searched in the text of the page."""

    @classmethod
    def setUpClass(cls):
        cls.pages = {p.path: p for p in P.pages(Ctx())}
        cls.html = {k: kit.render(p, "/a.css", "/a.js", [("Corrupción", "/corrupcion/")]) for k, p in cls.pages.items()}
        cls.text = {k: visible(v) for k, v in cls.html.items()}
        cls.court: dict = defaultdict(Counter)
        for r in rows("procesos_cgpj.csv"):
            for k, v in r.items():
                if v.isdigit():
                    cls.court[r["trimestre"][:4], r["ambito"]][k] += int(v)
                    cls.court[r["trimestre"], r["ambito"]][k] += int(v)
                    if r["trimestre"][:4] in YEARS:
                        cls.court["todo", r["ambito"]][k] += int(v)
        cls.ine = {(r["ano"], r["codigo"]): int(r["delitos_con_condena_firme"]) for r in rows("condenas_firmes_ine.csv")}
        cls.firm = {y: sum(cls.ine[y, k] for k in ("19.1", "19.4", "19.5", "19.6", "19.7", "19.8", "19.9")) for y in map(str, range(2013, 2026))}
        cls.pop, cls.local = Counter(), Counter()
        for r in rows("condenas_firmes_ine_comunidades.csv"):
            if r["ano"] in YEARS:
                name = r["comunidad"].removesuffix(", Ceuta y Melilla")         # added to Andalucía, as the CGPJ does
                cls.pop[name] += int(r["poblacion"])
                cls.local[name] += int(r["delitos_contra_la_administracion_sin_desobediencia"])

    def says(self, page: str, *phrases: str) -> None:
        text = self.text[page]
        for p in phrases:
            with self.subTest(page=page, phrase=p):
                self.assertIn(p, text)

    # --- hub

    def test_hub_people_and_cases(self):
        spain = {y: self.court[y, "España"] for y in YEARS}
        fall = lambda y: es(100 - 100 * spain["2025"]["personas"] / spain[y]["personas"])  # noqa: E731
        now, first, last = spain["2025"], spain["2016"], self.court["2026T3", "España"]
        half = self.court["2015T3", "España"]["personas"] + self.court["2015T4", "España"]["personas"]
        middle = [spain[str(y)]["personas"] for y in range(2018, 2022)]
        people = {y: int(n) for y, n in SITE["corrupcion"]["poblacion"].items()}
        self.assertEqual(max(YEARS, key=lambda y: spain[y]["personas"]), "2016")
        self.says("corrupcion/", f"Corrupción en España: {now['personas']} personas procesadas y {now['condenatorias']} sentencias de condena en 2025",
                  f"Hay un {fall('2017')} % menos de personas procesadas que en 2017", f"bajan un {fall('2016')} % desde 2016, el año completo más alto, y un {fall('2019')} % desde 2019",
                  f"{now['personas']} en {now['procedimientos']} procesos; en 2016 fueron {first['personas']}", f"De {first['personas']} personas procesadas en 2016 a {now['personas']} en 2025",
                  f"cuando empieza la serie, fueron {half}. Entre 2018 y 2021 se movió entre {min(middle)} y {max(middle)}; en 2024 fueron {spain['2024']['personas']}",
                  f"el tercero de 2026, suma {last['personas']} personas en {last['procedimientos']} procesos",
                  f"{es(1e5 * now['personas'] / people['2025'], 2)} personas por cada 100.000 habitantes en 2025 y {es(1e5 * first['personas'] / people['2016'], 2)} en 2016",
                  f"igual con {spain['2017']['personas']} personas procesadas al año que con {now['personas']}")

    def test_hub_outcomes(self):
        t, every = self.court["todo", "España"], SITE["corrupcion"]["contexto"]["todos_los_delitos"]
        self.assertEqual(every["sentencias"], every["condenatorias"] + every["absolutorias"])
        free, free_all = 100 * t["absolutorias"] / t["sentencias"], 100 * every["absolutorias"] / every["sentencias"]
        self.says("corrupcion/", f"Se absuelve en {es(free)} de cada 100 sentencias por corrupción; en el conjunto de los delitos, en {es(free_all)}",
                  f"De {t['sentencias']} sentencias dictadas entre 2016 y 2025, {t['condenatorias']} condenaron a alguien y {t['absolutorias']} absolvieron a todos",
                  f"{es(100 * t['condenatorias'] / t['sentencias'])} % {t['condenatorias']} de {t['sentencias']} entre 2016 y 2025; no todas son firmes",
                  f"El {es(100 * t['conformidad'] / t['condenatorias'])} % de las condenas por corrupción son pactadas", f"En el conjunto de los delitos lo son el {es(100 * every['conformidad'] / every['condenatorias'])} %")

    def test_hub_final_convictions_and_prison(self):
        f, top = self.firm, sum(self.ine["2025", k] for k in ("19.1", "19.7", "19.5"))
        year = [r for r in rows("condenas_firmes_registro.csv") if r["trimestre"][:4] == "2024"]
        people, cases = sum(int(r["condenados"]) for r in year), sum(int(r["causas"]) for r in year)
        prison = SITE["corrupcion"]["prision"]
        self.assertEqual(len(year), 4)
        self.says("corrupcion/", f"{f['2025']} delitos de corrupción con condena firme en 2025; en 2016 fueron {f['2016']}", f"En 2024 fueron {f['2024']} y en 2016, {f['2016']}",
                  f"suman {es(100 * top / f['2025'])} de cada 100 delitos con condena firme", f"En 2025 hubo {es(self.ine['2025', 'A'])} delitos de todo tipo con condena firme. Los de esta lista son {es(1e4 * f['2025'] / self.ine['2025', 'A'])} de cada 10.000",
                  f"«delitos contra la Administración pública» {self.ine['2025', '19']} en 2025. De ellos, {self.ine['2025', '19.3']} son de desobediencia", f"{people} personas con condena firme en {cases} causas en 2024",
                  f"En prisión había {prison['total']} personas", f"{prison['delitos']['Malversación']} por malversación, {prison['delitos']['Cohecho']} por cohecho y {prison['delitos']['Fraude']} por fraude",
                  f"Son el {es(100 * prison['total'] / prison['presos'], 2)} % de los {es(prison['presos'])} presos de España")
        self.assertEqual(sum(prison["delitos"].values()), prison["total"])

    def test_hub_waiting_times(self):
        bands = Counter()
        for r in rows("fiscalia_anticorrupcion.csv"):
            if r["tramo"]:
                bands[r["tramo"]] += int(r["valor"])
        total, three = sum(bands.values()), sum(n for b, n in bands.items() if b not in ("Menos de 1 año", "De 1 a 2 años", "De 2 a 3 años"))
        w = SITE["corrupcion"]["fiscalia"]["esperas"]
        self.assertEqual((w["total"], w["tres_o_mas"]), (total, three))
        facts = [int(r["fecha"][:4]) - max(map(int, re.findall(r"\b(?:19|20)\d\d\b", r["hechos"]))) for r in rows("sentencias_firmes.csv") if r["hechos"] and not r["hechos"].startswith("desde")]
        length = SITE["corrupcion"]["duracion"]
        undated = sum(c["estados"].get("sin fecha", 0) for c in w["tribunales"].values())
        self.assertEqual(sum(v for k, v in length.items() if k != "Total"), length["Total"])
        self.says("corrupcion/", f"{three} de {total} causas de Anticorrupción tardan tres años o más en ir de la acusación al juicio", f"La mitad espera más de {es(w['mediana'], 1)} años",
                  f"pasan {es(median(facts))} años entre el último año de los hechos y la decisión final. Es la mediana de {len(facts)} casos con fechas, que van de {min(facts)} a {max(facts)} años",
                  f"el {es(100 * length['Menos de 1 año'] / length['Total'])} % de las personas condenadas en 2025 tuvo un procedimiento de menos de un año", f"{undated} causas no tenían fecha de juicio")

    def test_hub_other_figures(self):
        news = {r["ano"]: r["valor"] for r in rows("fiscalia_anticorrupcion.csv") if r["dato"] == "Procedimientos nuevos"}
        orga = SITE["corrupcion"]["contexto"]["orga"]
        filled = {r["trimestre"] for r in rows("procesos_cgpj.csv") if r["ambito"] == "Tribunal Supremo" and any(int(v) for k, v in r.items() if k not in ("trimestre", "ambito") and v)}
        self.says("corrupcion/", f"abre menos causas ({news['2017']} en 2017, {news['2025']} en 2025)", f"ingresó {es(orga['ingresos'] / 1e6, 1)} millones de euros en 2025", f"de sus {orga['expedientes']} expedientes nuevos, {orga['cohecho']} eran por cohecho",
                  f"En 45 trimestres, su fila en los datos del CGPJ tiene cifras en {len(filled)}", "«a fecha de hoy no se cuenta con datos estadísticos fiables»", f"una lista de {len(L.CASES)} casos con sentencia firme",
                  "inocente mientras no haya una condena firme")
        self.assertIn("a fecha de hoy no se cuenta con datos estadísticos fiables", SITE["corrupcion"]["contexto"]["sin_datos"])

    # --- regions

    def rates(self) -> dict[str, float]:
        return {k: 1e5 * self.court["todo", k]["personas"] / self.pop[k] for k in self.pop}

    def test_regions_compared(self):
        rate, pooled = self.rates(), 1e5 * sum(self.court["todo", k]["personas"] for k in self.pop) / sum(self.pop.values())
        order = sorted(rate, key=lambda k: -rate[k])
        self.assertEqual(order[:3], ["Illes Balears", "Andalucía", "Comunitat Valenciana"])
        self.assertEqual(max(self.pop, key=lambda k: self.local[k] / self.pop[k]), "Illes Balears", "first in both sources, as the title says")
        above = [k for k in order if rate[k] > pooled]
        self.assertEqual(above, ["Illes Balears", "Andalucía", "Comunitat Valenciana", "Región de Murcia", "Extremadura", "Aragón", "Canarias"])
        few = {k for k in rate if self.court["todo", k]["procedimientos"] < 10}
        self.assertEqual(few, {"Aragón", "Cantabria", "Navarra", "País Vasco", "La Rioja"})
        self.says("corrupcion/comunidades/", "Siete comunidades superan la media: Baleares, Andalucía, la Comunitat Valenciana, Murcia, Extremadura, Aragón y Canarias", "Aragón, Cantabria, Navarra, el País Vasco y La Rioja tienen menos de diez procesos",
                  f"{es(rate['Illes Balears'], 1)} personas procesadas y {es(1e5 * self.local['Illes Balears'] / self.pop['Illes Balears'], 1)} delitos con condena firme al año por cada 100.000 habitantes",
                  f"{self.court['todo', 'Audiencia Nacional']['personas']} personas procesadas en diez años", f"quedaban {sum(self.court['2026T3', k]['pendientes'] for k in rate)} causas pendientes de sentencia en las comunidades, {self.court['2026T3', 'Andalucía']['pendientes']} de ellas en Andalucía")
        for place, region in (("en el País Vasco", "País Vasco"), ("en Murcia", "Región de Murcia"), ("en Aragón", "Aragón")):
            top = max(self.court[f"{y}T{q}", region]["personas"] for y in YEARS for q in "1234")
            self.assertRegex(self.text["corrupcion/comunidades/"], f"(?i){place}, {top} de (?:las )?{self.court['todo', region]['personas']}\\b")
        self.says("corrupcion/", f"Por habitante, Baleares: {es(rate['Illes Balears'], 1)} personas procesadas al año por cada 100.000 habitantes, frente a {es(pooled, 1)} en el conjunto. En número total, Andalucía, con {self.court['todo', 'Andalucía']['personas']} en diez años")

    def test_each_region(self):
        rate = self.rates()
        order = sorted(rate, key=lambda k: -rate[k])
        for r in SITE["corrupcion_comunidades"]["comunidades"]:
            name, page, t = r["nombre"], f"corrupcion/comunidades/{r['slug']}/", self.court["todo", r["nombre"]]
            place = f"puesto {order.index(name) + 1} de 17"
            if name == "Navarra":
                self.assertEqual(t["personas"] + t["procedimientos"] + t["sentencias"], 0)
                self.says(page, f"ningún proceso en los datos del CGPJ y {self.local[name]} delitos con condena firme")
                continue
            convicted = "ninguna sentencia" if not t["sentencias"] else f"{t['condenatorias']} sentencia{'' if t['condenatorias'] == 1 else 's'} de condena"
            self.says(page, f"{t['personas']} personas procesadas y {convicted} en diez años", f"hay {es(rate[name], 2)} personas procesadas al año por cada 100.000 habitantes", f"Es el {place}",
                      f"Delitos con condena firme {self.local[name]} de 2016 a 2025, según el INE")

    def test_two_cities_counted_with_andalucia_are_said_everywhere(self):
        regions = {r["comunidad"] for r in rows("condenas_firmes_ine_comunidades.csv")}
        self.assertEqual((len(regions), [r for r in regions if "Ceuta" in r]), (17, ["Andalucía, Ceuta y Melilla"]))
        people = {y: int(n) for y, n in SITE["corrupcion"]["poblacion"].items()}
        self.assertEqual(sum(self.pop.values()), sum(people[y] for y in YEARS), "nobody is left out of the rates")
        self.assertEqual(sum(self.local.values()), sum(self.ine[y, "19"] - self.ine[y, "19.3"] for y in YEARS))
        self.says("corrupcion/comunidades/", "Andalucía incluye Ceuta y Melilla")
        self.says("corrupcion/comunidades/andalucia/", "Incluyen Ceuta y Melilla, que dependen del Tribunal Superior de Justicia de Andalucía")
        self.assertEqual([k for k, v in self.text.items() if "Ceuta" in v], ["corrupcion/comunidades/", "corrupcion/comunidades/andalucia/"])

    # --- pardons

    def test_pardons_page(self):
        every, listed = rows("indultos_todos.csv"), rows("indultos.csv")
        page, big = "corrupcion/indultos/", "2000-12-01"
        n, k = len(every), len(listed)
        day, year = [sum(r["fecha"] == big for r in t) for t in (every, listed)], sum(r["fecha"][:4] == "2000" for r in listed)
        spans = {"José María Aznar": ("Aznar", "1996-05-05", "2004-04-17"), "José Luis Rodríguez Zapatero": ("Rodríguez Zapatero", "2004-04-17", "2011-12-21"),
                 "Mariano Rajoy": ("Rajoy", "2011-12-21", "2018-06-02"), "Pedro Sánchez": ("Sánchez", "2018-06-02", SITE["corrupcion_indultos"]["consulta"])}
        a_year, share = {}, {}
        for full, (short, start, end) in spans.items():
            years = (date.fromisoformat(end) - date.fromisoformat(start)).days / 365.25
            mine, total = sum(r["gobierno"] == full for r in listed), sum(r["gobierno"] == full for r in every)
            a_year[short], share[short] = mine / years, 100 * mine / total
            self.says(page, f"{mine} en total; el {es(share[short], 1)} % de sus {es(total)} indultos {es(a_year[short], 1)}")
            if short == "Aznar":
                self.says(page, f"{day[1]} de los {mine} de Aznar son de un solo día, el 1 de diciembre de 2000; sin contarlos, su media sería de {es((mine - day[1]) / years, 1)} al año", f"El de José María Aznar: {mine} en ocho años")
                self.assertGreater(mine, k / 2)
        self.assertEqual(max(share, key=share.get), "Sánchez")
        previous = sum(B.government(r["fecha_sentencia"]) != r["gobierno"] for r in listed)
        scope = Counter(r["alcance"] for r in listed)
        prison = sum(r["alcance"] == "Perdona lo que quedaba por cumplir" and re.search(r"privativas? de libertad|prisi[oó]n|reclusi[oó]n|arresto", r["indulto"]) is not None for r in listed)
        wait = median((date.fromisoformat(r["fecha"]) - date.fromisoformat(r["fecha_sentencia"])).days / 365.25 for r in listed)
        trial = median(int(r["fecha_sentencia"][:4]) - max(map(int, r["anos_de_los_hechos"].split("; "))) for r in listed if r["anos_de_los_hechos"])
        offence = Counter(o for r in listed for o in r["delitos_de_la_lista"].split("; "))
        self.says(page, f"{k} indultos por delitos de corrupción desde 1996", f"los {es(n)} reales decretos de indulto publicados en el BOE desde 1996. En {k}, el {es(100 * k / n, 1)} %",
                  f"Los indultos por corrupción bajan de {es(a_year['Aznar'], 1)} al año con Aznar a {es(a_year['Sánchez'], 1)} con Sánchez", f"En {previous} de los {k}, la sentencia se dictó cuando gobernaba otro",
                  f"El año 2000 concentra {year} de los {k}: {day[1]} se firmaron el mismo día", f"aprobó {es(day[0])} indultos de todo tipo", f"{es(100 * offence['Malversación'] / k)} de cada 100 son por malversación",
                  f"En {scope['Cambia la pena por otra más leve']} de los {k} se cambió la pena por otra más leve; en {scope['Perdona lo que quedaba por cumplir']} se perdonó lo que quedaba por cumplir",
                  f"Lo que quedaba por cumplir era prisión en {prison} casos", f"{es(wait, 1)} años de mediana; de los hechos a la condena pasaron otros {es(trial)}")
        self.assertNotIn("Tráfico de influencias", offence)
        latest = sum(r["fecha"][:4] == "2026" for r in listed)
        self.says(page, "No hay ninguno por tráfico de influencias", f"{WORDS[latest].capitalize()} son de 2026")
        self.says("corrupcion/", f"{k} indultos por delitos de corrupción desde 1996; {latest} en 2026", f"{k} por delitos de corrupción, de {es(n)} concedidos", f"En 2000 el Gobierno firmó {es(day[0])} indultos de todo tipo en un solo día")

    def test_pardons_in_plain_words_match_their_decrees(self):
        listed = {r["boe"]: r for r in rows("indultos.csv")}
        self.assertTrue(P.PLAIN.keys() <= listed.keys())
        for key, text in P.PLAIN.items():
            r = {k: re.sub(r" \(\d+\)", "", v) for k, v in listed[key].items()}       # «nueve (9) años»
            body = r["condena"] + " " + r["indulto"]
            with self.subTest(key):
                for length in re.findall(r"\b(?:un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece) (?:años?|meses)\b", text):
                    self.assertIn(length, body)
                self.assertEqual(text.startswith("Perdona"), r["alcance"].startswith("Perdona"))
                if "baja de" in text:
                    old, new = re.search(r"baja de (.+?) a (.+?)\.", text).groups()
                    self.assertIn(old, r["condena"])
                    self.assertIn(new if new.endswith(("años", "meses")) else f"{new} años", r["indulto"])
                if "prisión que quedaba" in text:
                    self.assertRegex(r["indulto"], r"penas? privativas? de libertad pendientes? de cumplimiento")
        self.assertRegex(listed["BOE-A-2026-16521"]["condena"], r"cinco años de prisión.*tres años")

    def test_every_pardon_is_on_the_page_with_its_link(self):
        page = self.html["corrupcion/indultos/"]
        self.assertFalse([r["boe"] for r in rows("indultos.csv") if f"id={r['boe']}" not in page])

    # --- ledger

    def test_ledger_page(self):
        page, table = "corrupcion/sentencias-firmes/", rows("sentencias_firmes.csv")
        n = len(table)
        pays = [r for r in table if re.search(r"part[ií]cipe a título lucrativo|título lucrativo|decomis|subsidiari", r["responsabilidad"], re.I)]
        gain = [r for r in table if "título lucrativo" in r["responsabilidad"]]
        read = sum(c["leido"] in (L.READ_RULING, L.READ_BOTH) or c["leido"].startswith("auto ") for c in L.CASES)
        self.says(page, f"Corrupción y partidos: {n} casos con sentencia firme, documento a documento", f"{sum(r['fecha'] >= '2013' for r in table)} de los {n} casos son de 2013 o después",
                  f"El caso Gürtel da {sum('rtel' in r['nombre'] for r in table)} filas", "Esta lista no está completa y no sirve para saber qué partido es más corrupto", f"En {WORDS[read]} casos hemos leído la propia sentencia o el auto")
        self.assertEqual((WORDS[len(pays)], WORDS[len(gain)]), ("seis", "cuatro"), [r["nombre"] for r in pays])
        self.says(page, f"En {WORDS[len(pays)]} casos la sentencia hace responder al partido con dinero, y en {WORDS[len(gain)]} de ellos es «a título lucrativo»")
        for r in table:
            self.says(page, r["nombre"], f"«{L.flat(r['cita'])}»")
        for c in L.LEFT_OUT:
            self.says(page, c["nombre"])
        self.assertNotRegex(self.text[page], r"\b\d+ casos (?:del|de la|de los) (?:PP|PSOE|CiU|CDC|UDC|PNV|UM|GIL)\b", "no totals by party")

    # --- Europe

    def test_europe_page(self):
        index = {(r["pais"], r["ano"]): float(r["valor"]) for r in rows("percepcion.csv") if r["indicador"].startswith("Índice")}
        wide = {(r["pais"], r["ano"]): float(r["valor"]) for r in rows("percepcion.csv") if "extendida" in r["indicador"]}
        eu, site = "Media de la UE", SITE["corrupcion_europa"]
        i, q = site["indice"], site["encuesta"]["preguntas"]
        rank, countries = i["puesto"]["2025"], i["paises"]
        page = "corrupcion/europa/"
        self.says(page, f"España, puesto {rank} en el índice de percepción de la corrupción", f"{es(index['España', '2025'])} de 100 puesto {rank} de {countries}; era el {i['puesto']['2019']} en 2019",
                  f"La nota de España baja de {es(index['España', '2019'])} a {es(index['España', '2025'])} puntos desde 2019; la media europea, de {es(index[eu, '2019'])} a {es(index[eu, '2025'])}", f"el {i['puesto_ue']} de los 27 de la UE",
                  f"({es(wide['España', '2026'])} % frente a {es(wide[eu, '2026'])} %), pero no dicen haber vivido más casos ({q['vivido']['ES']} % frente a {q['vivido']['UE']} %)",
                  f"El {q['afecta_vida']['ES']} % dice que la corrupción le afecta a diario; el {q['vivido']['ES']} % ha vivido o visto un caso en un año",
                  f"España {es(index['España', '2025'])}, Portugal {es(index['Portugal', '2025'])} e Italia {es(index['Italia', '2025'])}. Italia sube desde 2012 (tenía {es(index['Italia', '2012'])}) y las otras dos bajan",
                  f"la caída desde 2012 ({es(index['España', '2012'])} puntos) sí es estadísticamente significativa", f"de {es(i['margen'][0])} a {es(i['margen'][1])}")
        self.assertTrue(index["Italia", "2025"] > index["Italia", "2012"] and index["Portugal", "2025"] < index["Portugal", "2012"] and index["España", "2025"] < index["España", "2012"])
        self.assertEqual(i["cambio_significativo"], [2012, index["España", "2025"] - index["España", "2012"]], "the source marks this change as significant")
        table = rows("recomendaciones_europa.csv")
        state = Counter(r["estado"] for r in table if r["organismo"].startswith("GRECO"))
        still = sum(r["pendiente"] for r in site["comision"]["recomendaciones"])
        self.assertEqual((state["Aplicada"], sum(state.values()), len(site["comision"]["recomendaciones"]), still), (0, 19, 7, 6))
        self.says(page, f"{state['Aplicada en parte']} recomendaciones están aplicadas en parte y {state['Sin aplicar']}, sin aplicar", "Grecia, Portugal y España son los únicos de 32 países sin ninguna recomendación aplicada del todo",
                  "De las siete peticiones hechas a España, una se dio por cumplida en 2023 y seis siguen abiertas")
        none = {k for k, v in site["greco"]["paises"].items() if not (v[0] if isinstance(v, list) else v.get("aplicadas"))}
        self.assertEqual(len(none), 3, none)
        self.says("corrupcion/", f"En 2026, el {es(wide['España', '2026'])} % de los españoles cree que la corrupción está extendida en su país; en la Unión Europea, el {es(wide[eu, '2026'])} %",
                  f"España tiene {es(index['España', '2025'])} puntos de 100 y el puesto {rank} de {countries}", f"{state['Aplicada en parte']} lo están en parte y {state['Sin aplicar']} siguen sin aplicar", "mantiene abiertos seis asuntos en su informe de 2026")
        self.assertTrue(all(88 <= wide["España", y] <= 95 for y in ("2017", "2025")), "«nueve de cada diez»")

    # --- form

    def test_pages_and_search_texts(self):
        self.assertEqual(self.pages.keys(), {"corrupcion/", "corrupcion/comunidades/", "corrupcion/indultos/", "corrupcion/sentencias-firmes/", "corrupcion/europa/"}
                         | {f"corrupcion/comunidades/{r[0]}/" for r in B.REGIONS})
        for what in ("title", "description", "h1"):
            values = [getattr(p, what) for p in self.pages.values()]
            self.assertEqual(len(set(values)), len(values), what)
        for path, p in self.pages.items():
            title = html.unescape(re.search(r"<title>(.*?)</title>", self.html[path], re.S)[1])
            with self.subTest(path):
                self.assertTrue(35 <= len(title) <= 80 and 110 <= len(p.description) <= 172, (len(title), len(p.description)))
                self.assertRegex(p.h1, r"\d|a la cabeza", "a heading says something specific")
                self.assertEqual(self.html[path].count("<h1"), 1)

    def test_internal_links_and_anchors(self):
        ids = {path: set(re.findall(r'\bid="([^"]+)"', page)) for path, page in self.html.items()}
        for path, page in self.html.items():
            self.assertEqual(len(re.findall(r'\bid="([^"]+)"', page)), len(ids[path]), f"{path}: repeated id")
            for target, anchor in re.findall(r'href="(/corrupcion/[^"#?]*|(?=#))(?:#([^"]+))?"', re.search(r"<main.*?</main>", page, re.S)[0]):
                where = target.lstrip("/") or path
                self.assertIn(where, self.html, f"{path}: dead link {target}")
                if anchor:
                    self.assertIn(anchor, ids[where], f"{path}: dead anchor {target}#{anchor}")
            for f in re.findall(r'href="(/datos/corrupcion/[^"]+)"', page):
                self.assertTrue((ROOT / "ui/site/public" / f.lstrip("/")).is_file(), f)

    def test_words(self):
        for path, text in self.text.items():
            with self.subTest(path):
                self.assertNotIn("sin dato", visible(re.sub(r"<table.*?</table>", "", self.html[path], flags=re.S)), "only a table cell may say so")
                self.assertNotRegex(text, r"\b(?:NaN|None|nan|undefined)\b|\{|\}|\*\*|−0\b")
                self.assertNotRegex(text, r"(?i)\b(?:ranking|dashboard|online|score|compliance|feedback|trial|inteligencia artificial|chatgpt|gracias a|por culpa de)\b")
                self.assertNotRegex(text, r"\b(?:[Dd]on|[Dd]oña|D\.ª|Dña\.)\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]")
        for path in ("corrupcion/", *(f"corrupcion/comunidades/{r[0]}/" for r in B.REGIONS if r[0] != "navarra")):
            self.assertIn("inocente mientras no haya una condena firme", self.text[path], path)

    def test_highlight_for_the_home_page(self):
        spain = {y: self.court[y, "España"]["personas"] for y in YEARS}
        items = P.highlight(Ctx())
        self.assertTrue(items)
        for i in items:
            self.assertEqual(i.keys(), {"big", "text", "href"})
            self.assertIn(i["href"].split("#")[0].lstrip("/"), self.html)
        numbers = " ".join(f"{i['big']} {i['text']}" for i in items)
        self.assertIn(str(spain["2025"]), numbers)


if __name__ == "__main__":
    unittest.main()
