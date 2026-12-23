"""/subvenciones/: names and privacy, what counts and what is kept apart, totals that must add up, and the figures the pages quote.

Offline: invented names for the rules, and the published files (ui/site/radar/data and ui/site/public/datos) for the rest.
The rules of the loading and building steps need duckdb and are skipped without it.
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
RADAR = ROOT / "ui" / "site" / "radar"
OPEN = ROOT / "ui" / "site" / "public" / "datos" / "subvenciones"
RAW = ROOT / "etl" / "data" / "raw" / "integridad" / "subvenciones"
sys.path[:0] = [str(RADAR), str(ROOT)]

import kit  # noqa: E402
from etl.integridad_es import subvenciones_grupos as G, tildes as T  # noqa: E402
from pages import subvenciones as P  # noqa: E402

READY = bool(find_spec("duckdb") and find_spec("pyarrow") and find_spec("requests"))
CONTROL_LETTER = "TRWAGMYFPDXBNJZSQVHLCKE"


class Ctx:
    def __init__(self) -> None:
        self.cache, self.written = {}, {}

    def data(self, name: str):
        if name not in self.cache:
            self.cache[name] = json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))
        return self.cache[name]

    def public(self, rel: str) -> Path:
        return ROOT / "ui" / "site" / "public" / rel

    def write(self, rel: str, text: str) -> None:
        self.written[rel] = text


def rows(name: str) -> list[dict]:
    with (OPEN / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def plain(body: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)))


CTX = Ctx()
D = P.Data(CTX)
N = D.n
PAGES = {p.path: p for p in P.pages(CTX)}
MAIN = [p for p in PAGES if p.count("/") == 1 or p in (f"subvenciones/{x}/" for x in ("sin-convocatoria", "empresas", "asociaciones-y-fundaciones", "sindicatos-y-patronales", "registro-tarde", "ayuntamientos-sin-convocatorias", "control", "comunidades", "ministerios"))]


class Words(unittest.TestCase):
    def test_short_and_legal_forms(self) -> None:
        for raw, good in (("Asoc. Inventada SL", "Asociación Inventada, S.L."), ("Fund. Privada Prueba", "Fundación Prueba"), ("Prueba Sociedad Limitada Unipersonal", "Prueba, S.L.U."), ("Ejemplo S A", "Ejemplo S A"), ("Ejemplo SA", "Ejemplo, S.A."),
                          ("Asociación Vecinal", "Asociación Vecinal"), ("Fundación para el Desarrollo de", "Fundación para el Desarrollo de…"), ("Unión Ugt Prueba", "Unión UGT Prueba"), ("Garantías Prueba Sgr", "Garantías Prueba, S.G.R.")):
            self.assertEqual(T.tidy(raw), good)

    def test_accents_follow_the_language_of_the_name(self) -> None:
        self.assertEqual(T.accents("Asociacion Tecnica de Energia"), "Asociación Técnica de Energía")
        self.assertEqual(T.accents("Associacio Tecnica per a la Musica"), "Associació Tècnica per a la Música")
        self.assertEqual(T.accents("Montajes Electricos de Espana"), "Montajes Eléctricos de España")
        self.assertEqual(T.accents("Trabajadores del Mar"), "Trabajadores del Mar")

    def test_each_followed_body_belongs_to_one_family(self) -> None:
        self.assertEqual(len(G.FOLLOWED), 222)
        self.assertEqual(set(G.FOLLOWED.values()), set(G.FAMILIES))
        for nif in G.FOLLOWED:
            self.assertTrue(re.fullmatch(r"[ABFGJNQRUVW]\d{7}[0-9A-J]", nif), nif)

    def test_money_in_words_and_in_charts(self) -> None:
        self.assertEqual((P.mill(18_883_685), P.mill(933_156), P.mill(1_000_000)), ("18,9 millones de euros", "933.156 euros", "1 millón de euros"))
        self.assertEqual((P.me(5_892_000_000), P.me(18_900_000), P.me(44_000), P.me(2_500), P.me(0)), ("5.892 M€", "18,9 M€", "0,04 M€", "2.500 €", "0"))
        self.assertEqual((P.part(99.5), P.part(45.7), P.part(0.1), P.part(100)), ("99,5 %", "46 %", "0,1 %", "100 %"))
        self.assertEqual((P.when("2024-07-17", "2024-07-17"), P.when("2024-01-02", "2024-07-17"), P.when("2022-01-02", "2026-07-17")), ("17/07/2024", "2024", "2022-2026"))


@unittest.skipUnless(READY, "needs the environment of the integrity slices")
class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from etl.integridad_es import subvenciones_build as B, subvenciones_fetch as F, subvenciones_load as L
        cls.B, cls.F, cls.L = B, F, L

    def test_a_person_leaves_neither_name_nor_id(self) -> None:
        self.assertEqual(self.L.split("12345678Z PERSONA INVENTADA PRUEBA"), ("", ""))
        self.assertEqual(self.L.split("***4567** PERSONA INVENTADA PRUEBA"), ("", ""))
        self.assertEqual(self.L.split("P2807900B AYUNTAMIENTO DE MADRID"), ("P2807900B", "AYUNTAMIENTO DE MADRID"))

    def test_kinds_of_beneficiary(self) -> None:
        kind = lambda n: self.L.kind(n, {"A00000001"})  # noqa: E731
        self.assertEqual([kind(n) for n in ("A00000001", "B00000002", "G00000003", "P0000000A", "Q0000000A", "H00000004", "N0000000A", "A0000000D")],
                         ["publicas", "empresas", "sociedad", "locales", "administraciones", "otras", "extranjeras", "extranjeras"])

    def test_titles_lose_the_names_and_ids_of_people(self) -> None:
        self.assertEqual(self.B.subject("Premio a D. Nombre Inventado Apellido por su obra"), "Premio a D. [nombre] por su obra")
        self.assertEqual(self.B.subject("Beca de Dª Nombre Segundo Apellido Inventado"), "Beca de Dª [nombre]")
        self.assertEqual(self.B.subject("Ayuda al titular 12345678Z de la licencia"), "Ayuda al titular [DNI] de la licencia")
        self.assertEqual(self.B.subject("Ayuda al Ayuntamiento de Don Benito para obras"), "Ayuda al Ayuntamiento de Don Benito para obras")
        self.assertEqual(self.B.subject("Expediente 12345678A del año"), "Expediente 12345678A del año")           # not the letter of a tax id

    def test_titles_in_capitals_keep_their_proper_names(self) -> None:
        self.B.CASE = {"CRUZ": "Cruz", "ROJA": "Roja", "FEAFES": "FEAFES", "CARITAS": "Cáritas", "CONSELLERIA": "Conselleria"}
        self.B.PLACES = self.B.places({})
        self.assertEqual(self.B.subject("CONVENIO CON LA CRUZ ROJA DE MURCIA PARA LA ATENCION SOCIAL"), "Convenio con la Cruz Roja de Murcia para la atención social")
        self.assertEqual(self.B.subject("AYUDA DE LA CONSELLERÍA A CARITAS Y A FEAFES EN GALICIA"), "Ayuda de la Consellería a Cáritas y a FEAFES en Galicia")

    def test_long_titles_are_cut_at_a_word(self) -> None:
        t = self.B.subject("Ayudas " + "palabra " * 40)
        self.assertTrue(len(t) <= 170 and t.endswith("palabra…"), t)

    def test_addresses(self) -> None:
        self.assertEqual(self.B.address("Fundación Prueba, S.A."), "fundacion-prueba-s-a")
        long = self.B.address("Asociación de Familiares, Amigos y Vecinos de las Personas con Enfermedad Inventada (Afaevi)")
        self.assertTrue(len(long) <= 64 and long.endswith("-afaevi") and "-de-afaevi" not in long, long)

    def test_calls_looked_up_are_the_largest_grants_and_the_largest_sums(self) -> None:
        g = lambda i, call, eur, tool="SUBVENCIÓN", title="Ayudas": {"id": i, "numeroConvocatoria": call, "ayudaEquivalente": eur, "instrumento": tool, "convocatoria": title}  # noqa: E731
        many = [g(i, "small", 10) for i in range(500)] + [g(1000 + i, f"c{i}", 100 - i) for i in range(20)]
        found = self.F.largest(many)
        self.assertEqual(found, {"small"} | {f"c{i}" for i in range(15)})
        apart = [g(1, "tax", 5, "VENTAJA FISCAL"), g(2, "green", 4, title="Retribución específica de 2024")] + [g(10 + i, f"c{i}", 100 - i) for i in range(20)]
        self.assertFalse({"tax", "green"} & self.F.largest(apart))

    @unittest.skipUnless((RAW / "textos/ley-38-2003.xml").is_file(), "raw files not on disk")
    def test_quotes_are_in_their_documents(self) -> None:
        self.B.check_texts()


class Totals(unittest.TestCase):
    def test_kinds_and_levels_add_up_to_the_whole(self) -> None:
        kinds = N["all"]["kinds"]
        self.assertAlmostEqual(sum(map(sum, kinds.values())), N["all"]["eur"], delta=50)
        self.assertEqual(set(kinds), {*P.PRIVATE, *P.PUBLIC, P.ABROAD})
        self.assertEqual(sum(v["n"] for v in N["levels"].values()), N["all"]["n"])
        self.assertAlmostEqual(sum(v["eur"] for v in N["levels"].values()), N["all"]["eur"], delta=5)
        self.assertEqual(sum(v["late"][1] for v in N["levels"].values()), N["all"]["late"][1])
        self.assertEqual(sum(w[1] for w in N["wait"]), N["all"]["n"])
        self.assertEqual(sum(w[1] for w in N["wait"] if w[0]), N["all"]["late"][1])

    def test_open_tables_give_the_same_totals(self) -> None:
        forms, bodies = rows("formas-2024.csv"), rows("registro-por-organismo.csv")
        self.assertEqual(sum(int(r["concesiones"]) for r in forms), N["all"]["n"])
        self.assertAlmostEqual(sum(int(r["ayuda"]) for r in forms), N["all"]["eur"], delta=100)
        self.assertEqual(sum(int(r["concesiones"]) for r in bodies), N["all"]["n"])
        self.assertEqual(sum(int(r["tarde"]) for r in bodies), N["all"]["late"][1])
        for r in bodies:
            self.assertTrue(int(r["mas_de_un_ano"]) <= int(r["tarde"]) <= int(r["concesiones"]), r)
        self.assertEqual({r["nivel"] for r in bodies}, {"Estado", "Autonómica", "Local", "Otros"})

    def test_one_beneficiary_table_is_the_figure_of_the_page(self) -> None:
        """The few without a name (communities of owners and civil partnerships) are in the figure and not in the table."""
        table = rows("un-solo-beneficiario-2024.csv")
        named = sum(float(r["ayuda_equivalente"]) for r in table if not r["tipo"].startswith("Entidades extranjeras"))
        self.assertTrue(0.99 * D.private[3] <= named <= D.private[3] + 5, (named, D.private[3]))
        self.assertTrue(all(r["fecha"][:4] == "2024" for r in table))
        self.assertTrue(all(float(a["ayuda_equivalente"]) >= float(b["ayuda_equivalente"]) for a, b in zip(table, table[1:])))

    def test_renewables_and_tax_breaks_are_apart(self) -> None:
        self.assertTrue(N["apart"]["renovables"][1] > 4e9)
        self.assertFalse([r for r in rows("un-solo-beneficiario-2024.csv") if r["convocatoria"] == "919691"])
        self.assertFalse([t for t in N["tools"] if t["tool"] == "VENTAJA"])
        for o in D.orgs:
            self.assertFalse([r for r in o["big"] if r[8] == "ventaja"], o["name"])

    def test_organisations(self) -> None:
        self.assertEqual(len({o["nif"] for o in D.orgs}), len(D.orgs))
        self.assertEqual(len({o["slug"] for o in D.orgs}), len(D.orgs))
        for o in D.orgs:
            self.assertEqual(sum(o["years"].values()), o["total"], o["name"])
            self.assertGreaterEqual(o["total"], 10_000_000, o["name"])
            self.assertTrue(o["kind"] in P.PRIVATE, o["name"])
            self.assertEqual(o["big"], sorted(o["big"], key=lambda r: -r[5]), o["name"])
            self.assertEqual(len({r[7] for r in o["big"]}), len(o["big"]), o["name"])             # one row per call
            self.assertTrue(len(o["big"]) == min(15, o["calls"]) and o["calls"] <= o["n"], o["name"])
            self.assertLessEqual(sum(r[5] for r in o["big"]), o["total"] + 20, o["name"])
            for a, b, *_ in o["big"]:
                self.assertTrue("2022-01-01" <= a <= b <= N["read"], (o["name"], a, b))

    def test_families_are_the_sum_of_their_bodies(self) -> None:
        table = defaultdict(int)
        for r in rows("sindicatos-y-patronales.csv"):
            table[r["organizacion"]] += int(r["ayuda"])
        bodies = [b[0] for f in D.families for b in f["bodies"]]
        self.assertEqual(len(bodies), len(set(bodies)))
        self.assertTrue(set(bodies) <= set(G.FOLLOWED))
        for f in D.families:
            self.assertEqual(sum(b[2] for b in f["bodies"]), f["total"], f["short"])
            self.assertEqual(sum(f["years"].values()), f["total"], f["short"])
            self.assertEqual(table[f["full"]], f["total"], f["short"])

    def test_repeated_grants_really_repeat(self) -> None:
        for nif, _, years, calls, eur in N["repeated"]:
            self.assertTrue(len(set(years)) >= 4 and calls >= 1 and eur > 0, nif)

    def test_town_halls_without_calls(self) -> None:
        table = rows("ayuntamientos.csv")
        self.assertEqual(len({r["ine"] for r in table}), len(table))
        spend = [r for r in table if r["gasto_ayudas_2024"] and int(r["gasto_ayudas_2024"]) >= 50_000]
        silent = [r for r in spend if r["convocatorias_desde_2022"] == "0"]
        step = P.silent(D)
        self.assertEqual((len(spend), len(silent), sum(1 for r in silent if r["convocatorias_en_total"] == "0")), (step[1], step[2], step[4]))
        self.assertAlmostEqual(sum(int(r["gasto_ayudas_2024"]) for r in silent), step[3], delta=len(silent))
        for r in table:
            self.assertEqual(r["convocatorias_en_total"] == "0", r["ultima_convocatoria"] == "", r["municipio"])
            self.assertEqual(r["concesiones_localizadas_2024"] == "0", r["dias_mediana_registro"] == "", r["municipio"])          # no zero where there is no figure
            if r["convocatorias_desde_2022"] == "0":
                self.assertLess(r["ultima_convocatoria"], "2022-01-01", r["municipio"])

    def test_control_table(self) -> None:
        self.assertEqual([r[0] for r in N["control"]], list(range(2013, 2026)))
        self.assertTrue(all(r[2] <= r[1] for r in N["control"]))


class Privacy(unittest.TestCase):
    """Real Decreto 130/2019 and the rule of the site: only organisations are named."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.files = [*OPEN.glob("*.csv"), *(RADAR / "data/subvenciones").glob("*.json")]

    def test_only_tax_ids_of_organisations(self) -> None:
        for f in OPEN.glob("*.csv"):
            for r in rows(f.name):
                if "nif" in r:
                    self.assertTrue(re.fullmatch(r"[ABCDFGNPQRSUVW]\d{7}[0-9A-J]", r["nif"]), (f.name, r["nif"]))

    def test_no_id_of_a_person_anywhere(self) -> None:
        for f in self.files:
            for m in re.finditer(r"\b(\d{8}|[XYZ]\d{7})[- ]?([A-Z])\b", f.read_text(encoding="utf-8")):
                number = int(m[1].translate(str.maketrans("XYZ", "012")))
                self.assertNotEqual(CONTROL_LETTER[number % 23], m[2], (f.name, m[0]))

    def test_no_form_of_address_followed_by_a_full_name(self) -> None:
        """In the title of a call. An organisation may carry a name of its own: 'Fundación Doña Nombre Apellido'."""
        name = re.compile(r"(?<![A-Z]\.)(?<![A-Z]\. )\b(?:D\.|D\.ª|Dª|Dña\.?|Don|Doña) (?!Benito|Bosco|Quijote)(?:[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+ ){2}[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+")
        titles = [r["titulo"] for f in OPEN.glob("*.csv") for r in rows(f.name) if "titulo" in r]
        places = [N["all"], *D.regions.values(), *D.ministries.values()]
        titles += [r[2] for o in [*D.orgs, *D.families] for r in o["big"]] + [r[2] for p in places for r in p["alone"]] + [r[1] for p in places for r in p["calls"]]
        self.assertGreater(len(titles), 40_000)
        self.assertEqual([m[0] for t in titles for m in name.finditer(t)], [])
        self.assertEqual([r["beneficiario"] for r in rows("beneficiarios.csv") if (m := name.match(r["beneficiario"])) and m.end() == len(r["beneficiario"])], [])


class Pages(unittest.TestCase):
    def test_every_page_says_what_the_data_is_and_links_the_source(self) -> None:
        for path, p in PAGES.items():
            text = plain(p.body)
            self.assertTrue("Lo que estos datos no pueden decir" in text or "Cómo leer estas cifras" in text, path)
            self.assertTrue(P.SRC["bdns"][1] in p.body or P.SRC["sanciones"][1] in p.body, path)
            self.assertTrue(len(p.title) <= 80, f"{path}: {len(p.title)} {p.title}")
            self.assertTrue(80 <= len(p.description) <= 260, f"{path}: {len(p.description)}")

    def test_main_pages_have_titles_that_fit_a_results_page(self) -> None:
        self.assertEqual(len(MAIN), 10)
        for path in MAIN:
            self.assertLessEqual(len(PAGES[path].title), 66, path)

    def test_claims_of_the_hub(self) -> None:
        text = plain(PAGES["subvenciones/"].body)
        p, q = D.private, D.public
        self.assertTrue("Casi tres de cada cuatro euros" in text)
        self.assertTrue(72 <= 100 * (p[0] + p[1]) / sum(p) < 75)
        self.assertTrue(sum(p) > D.all["eur"] / 2)                                                       # «Más de la mitad fue para entidades privadas»
        self.assertTrue(q[2] + q[3] > p[2] + p[3], "most of the public money without a call goes to public bodies")
        self.assertEqual(len(D.ministries), 22)
        self.assertTrue("Los 22 ministerios" in text and "en trece años" in text)
        self.assertEqual(len(N["control"]), 13)
        share = {k: P.of(v)[3] / sum(P.of(v)) for k, v in N["levels"].items() if k != "OTROS"}
        self.assertEqual(max(share, key=share.get), "LOCAL")                                             # «Los ayuntamientos y diputaciones son los que más dan sin convocatoria»
        eu = N["europe"]["values"]
        self.assertTrue(all(eu["ES"][y] < eu["EU27_2020"][y] for y in eu["ES"]))
        self.assertTrue(100 * N["looked"][2] / N["looked"][3] > 95)

    def test_claims_about_town_halls(self) -> None:
        act = {int(k): v for k, v in N["towns"]["active"].items()}
        self.assertTrue(act[max(act)] > 2 * act[2016] and max(act) - 2016 == 10, "«Son más del doble que hace diez años»")
        share = [c / b for _, b, c, *_ in N["towns"]["steps"]]
        self.assertEqual(share, sorted(share, reverse=True), "«Cuanto menos gasta, más frecuente es que no registre nada»")

    def test_the_search_box_leads_to_pages_that_exist(self) -> None:
        index = json.loads(CTX.written["subvenciones/indice.json"])
        self.assertGreater(len(index), 10_000)
        self.assertEqual({f"subvenciones/{r[2]}/" for r in index if r[2]} - set(PAGES), set())
        shown = Counter(r[2] for r in index if r[2])
        self.assertEqual([k for k, n in shown.items() if n > 1], [])

    def test_no_accusing_words(self) -> None:
        """A grant without a call is legal in three cases: the pages may not call it a favour, nor guess why it was given."""
        for path, p in PAGES.items():
            text = re.sub(r"riesgo de fraude", "", plain(p.body if path in MAIN else p.dek + p.h1))
            found = re.findall(r"\b(?:corrupt\w+|sospechos\w+|soborn\w+|fraud\w+|a dedo|digital?zo|favores|enchuf\w+|a cambio de|chiringuit\w+|amiguism\w+|paguita\w*)\b", text, re.I)
            self.assertEqual(found, [], path)

    def test_basque_figures_carry_their_warning(self) -> None:
        self.assertTrue("sus cifras son un mínimo" in plain(PAGES["subvenciones/comunidades/pais-vasco/"].body))

    def test_town_page_block(self) -> None:
        data = CTX.data("subvenciones/ayuntamientos.json")
        names = P.town_names(CTX)
        quiet = next(i for i, v in data.items() if v[3] and v[3] >= 50_000 and not v[0])
        active = next(i for i, v in data.items() if v[0] > 5 and v[7] >= 5)
        for ine, said in ((quiet, "La ley obliga a registrarlas"), (active, "se registró fuera del plazo legal")):
            self.assertTrue(said in plain(P.town_block(CTX, {"ine": ine, "municipio": names[ine][0]})), names[ine][0])
        self.assertEqual(P.town_block(CTX, {"ine": "00000", "municipio": "Pueblo Inventado"}), "")


if __name__ == "__main__":
    unittest.main()
