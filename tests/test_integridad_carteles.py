"""/contratos-publicos/carteles/: reading traps of the case pages and decisions, how the money is counted, and every figure the pages quote.

Offline. Invented fixtures for the parsing and the counting; the published files (ui/site/radar/data, ui/site/public/datos/carteles)
for the rest. The checks against the official texts and the contracts database run when these are on disk.
"""
from __future__ import annotations

import csv
import html
import json
import re
import statistics
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter, defaultdict
from importlib.util import find_spec
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui/site/radar"
OPEN = ROOT / "ui/site/public/datos/carteles"
sys.path[:0] = [str(ROOT), str(RADAR)]

import catalog  # noqa: E402
from etl.integridad_es import carteles_cases as C, carteles_catalog as K, carteles_fines as F, carteles_pages as H  # noqa: E402
from pages import carteles as P  # noqa: E402

FULL = bool(find_spec("duckdb"))
if FULL:
    import duckdb
    from etl.integridad_es import carteles_build as B, carteles_money as M
TEXTS = C.TEXT.is_dir() and any(C.TEXT.glob("*.txt"))


class Ctx:
    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))


def rows(name: str) -> list[dict]:
    with (OPEN / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def flat(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def visible(body: str) -> str:
    """What a reader sees: links and bold do not cut a sentence, any other tag does."""
    inline = re.sub(r"</?(?:a|b|strong|em)\b[^>]*>", "", re.sub(r"<style.*?</style>", " ", body, flags=re.S))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", inline))).strip()


def es(v: float, d: int = 0) -> str:
    """1234567.8 -> '1.234.568', the way the pages write numbers."""
    whole, _, dec = f"{v:,.{d}f}".partition(".")
    dec = dec.rstrip("0")
    return whole.replace(",", ".") + ("," + dec if dec else "")


DATA = Ctx().data("carteles.json")
CASES = {c["id"]: c for c in DATA["cases"]}
FINES, DECISIONS, RULINGS, WON = rows("multas.csv"), rows("decisiones.csv"), rows("sentencias.csv"), rows("contratos-despues.csv")
PAGES = {p.path: p for p in P.pages(Ctx())}
HUB, BAN = PAGES[P.BASE], PAGES[P.BAN]
TEXT = {path: visible(f"{p.title} . {p.description} . {p.h1} . {p.dek} . {p.body}").replace("**", "") for path, p in PAGES.items()}
OUT = [*sorted(OPEN.glob("*.csv")), RADAR / "data/carteles.json", RADAR / "data/carteles-catalogo.json"]
CODE = [*sorted((ROOT / "etl/integridad_es").glob("carteles_*.py")), RADAR / "pages/carteles.py", Path(__file__)]
NOTE = ROOT / "docs/etl/sprints/INTEGRIDAD-20261223/carteles.md"
STANDS = {"confirmada", "rebajada", "sin sentencia en la página"}


def case_text(i: str) -> str:
    return TEXT[f"{P.BASE}{i}/"]


# --- reading ------------------------------------------------------------------------------------------------------------

EVENT = """<div class="suceso-fecha-item-wrapper faq-answer"> <div class="suceso-fecha"> {day} </div> <div class="suceso-item">
<span class="suceso-item-title question"> {title} <div class="icon icon-plus"></div></span> <div class="suceso-item-toggle answer">
<div class="suceso-item-insidetext-wrapper" > {fields} </div> <div class="suceso-ficheros">{files}</div></div></div></div>"""
FILE = '<div class="answer-files"><a href="{url}">{name}</a></div>'
CASE_PAGE = """<main id="content"><h1>PAPELERÍAS DE PRUEBA</h1><div><p>Nº Expediente</p> <span>S/0099/99</span></div><div><p>Estado</p> <span>Finalizado</span></div>
<div><p>Último resultado</p> <span>Existencia de práctica prohibida</span></div><h2>Sujetos</h2><div class="sujeto-item"><span>Incoado</span>
<p>PAPELERIA INVENTADA, S.L.</p> <p>ASOCIACIÓN DE PAPELERÍAS DE PRUEBA</p> <p>FULANA INVENTADA PRUEBA</p> <p>F.I.P.</p></div><h2>Cronología</h2>""" + EVENT.format(
    day="29 Jun 2026", title="Sentencia - Audiencia Nacional", files=FILE.format(url="/sites/default/files/111_1.rtf", name="Sentencia"),
    fields="<p>Órgano jurisdiccional: Audiencia Nacional</p><p>Fallo sentencia: Desestimación/Inadmisión</p><p>Nº Recurso: 6/004/2099 DD.FF.</p><p>Tipo de sentencia: Firme</p>") + EVENT.format(
    day="5 Dic 2020", title="Resolución del Consejo - Existencia de práctica prohibida",
    files=FILE.format(url="/a/nota.pdf", name="Nota de prensa") + FILE.format(url="/a/res_en.pdf", name="Resolución (English)") + FILE.format(url="https://www.cnmc.es/a/res.pdf", name="Resolución"),
    fields="<p>Contenido Resolución: Existencia de práctica prohibida</p><p>Contenido Resolución: Multa</p><p>Calificación: art. 1 Ley 15/07</p>")


class Reading(unittest.TestCase):
    def test_case_page(self) -> None:
        d = H.parse(CASE_PAGE)
        self.assertEqual((d["title"], d["number"], d["status"], d["last"]), ("PAPELERÍAS DE PRUEBA", "S/0099/99", "Finalizado", "Existencia de práctica prohibida"))
        ruling, decision = d["events"]
        self.assertEqual((ruling["date"], ruling["kind"], ruling["fields"]["Nº Recurso"], ruling["docs"][0][0]), ("2026-06-29", "Sentencia", ["6/004/2099 DD.FF."], "https://www.cnmc.es/sites/default/files/111_1.rtf"))
        self.assertEqual((decision["date"], decision["fields"]["Contenido Resolución"]), ("2020-12-05", ["Existencia de práctica prohibida", "Multa"]))
        self.assertEqual(C.main_document(decision["docs"]), "https://www.cnmc.es/a/res.pdf", "not the press note nor the translation")

    def test_people_on_a_case_page_are_left_out(self) -> None:
        self.assertEqual(H.firms(H.parse(CASE_PAGE)["subjects"]["Incoado"]), ["PAPELERIA INVENTADA, S.L.", "ASOCIACIÓN DE PAPELERÍAS DE PRUEBA"])

    def test_text_of_a_ruling_in_rtf(self) -> None:
        raw = r"{\rtf1\ansi{\fonttbl{\f0 Arial;}}\uc1 Recurso n\'famero \u8364?5 {\*\generator X;}desestimado\par segunda l\'ednea}"
        self.assertEqual(C.rtf_text(raw), "Recurso número €5 desestimado\nsegunda línea")

    def test_a_quote_is_found_across_lines_ligatures_and_soft_hyphens(self) -> None:
        C._cache["prueba"] = C.plain("la con\u00adducta fue de\ufb01nida  por\n el   “Consejo”")
        try:
            self.assertTrue(C.says("prueba", 'conducta fue definida por el "Consejo"'))
            self.assertFalse(C.says("prueba", "conducta definida"))
            self.assertFalse(C.says("prueba", ""), "an empty quote proves nothing")
        finally:
            C._cache.pop("prueba"), C._squashed.pop("prueba", None)

    @unittest.skipUnless(find_spec("requests"), "needs requests")
    def test_search_page_and_files_already_on_disk(self) -> None:
        from etl.integridad_es import carteles_fetch as W
        n, found = W.results('<b>1.258</b> <span>resultado(s)</span><div class="row m-bott-20 views-row"><a href="/expedientes/s009999">PAPELERÍAS <b>DE</b> PRUEBA</a><time datetime="2020-12-05T00:00">x</time><p class="gey-3 hidden-xs">Conductas</p></div>')
        self.assertEqual((n, found[0]["id"], found[0]["name"], found[0]["date"], found[0]["kind"]), (1258, "s009999", "PAPELERÍAS DE PRUEBA", "2020-12-05", "Conductas"))
        raw, get = W.RAW, W.get
        with tempfile.TemporaryDirectory() as tmp:
            try:
                W.RAW, W.get = Path(tmp), lambda url: self.fail("a file on disk is not downloaded again")
                (W.RAW / "documentos").mkdir()
                (W.RAW / "documentos/uno.pdf").write_bytes(b"uno")
                man = W.Manifest()
                self.assertEqual(man.fetch("documentos/uno.pdf", "https://ejemplo.es/uno.pdf"), b"uno")
                man.save()
                self.assertEqual(json.loads((W.RAW / "manifest.json").read_text())["documentos/uno.pdf"]["bytes"], 3)
            finally:
                W.RAW, W.get = raw, get

    @unittest.skipUnless(FULL, "needs duckdb")
    def test_amounts_and_names_as_printed(self) -> None:
        text = "PAPELERIA INVENTADA, S.L., 23.32381 EUROS OTRA EMPRESA DE PRUEBA, S.A., 1.500,50 EUROS"
        self.assertFalse(B.paired(text, "Papelería Inventada, S.L.", 23323), "81 is a footnote glued to the amount: it needs its own proof")
        self.assertTrue(B.paired(text, "Otra Empresa de Prueba, S.A.", 1500.5))
        self.assertFalse(B.paired(text, "Tercera Inventada, S.A.", 1500.5))
        self.assertEqual(B.spanish(2824316.0), ["2.824.316"])
        self.assertEqual(B.appeal("6/004/2099 DD.FF."), "6/004/2099")
        self.assertEqual((B.span("2014-02", "2018-12"), B.span("2009", "2009")), (4.83, 0.0))
        self.assertEqual([B.firm(h) for h in ([], [{"final": "Firme"}], [{"final": "Pendiente de STS"}], [{"final": ""}])], ["", "si", "no", "no consta"])


# --- counting the money ---------------------------------------------------------------------------------------------------

UNO, DOS, TRES = "A00000001", "B00000002", "A00000003"


@unittest.skipUnless(FULL, "needs duckdb")
class Money(unittest.TestCase):
    CASE = {"id": "prueba", "date": "2024-06-01", "cpv": ["3012"], "buyer_nifs": ["S0000001A"]}
    ROWS = [{"nif": UNO, "name": "Uno Inventada, S.A.", "status": "confirmada", "today": 10.0}, {"nif": DOS, "name": "Dos de Prueba, S.L.", "status": "sin_sentencia", "today": 5.0},
            {"nif": TRES, "name": "Tres Inventada, S.A.", "status": "anulada", "today": 0.0}]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        db = Path(cls.tmp.name) / "mini.duckdb"
        con = duckdb.connect(str(db))
        con.execute("create table buyers (nif varchar, name varchar)")
        con.execute("create table tenders (entry_id varchar, title varchar)")
        con.execute("create table lots (entry_id varchar, result_n int, lot_id varchar, bnif varchar, wnif varchar, winner varchar, cpv varchar, money double, awarded date, link varchar, offers int, sys varchar)")
        con.executemany("insert into buyers values (?,?)", [("S0000001A", "Ministerio de Prueba"), ("P0000002B", "Ayuntamiento de Prueba"), (M.CENTRAL, "Central de compras")])
        lots = [("1", 1, "S0000001A", UNO, "Uno Inventada, S.A.", "30120000", 100.0, "2024-02-01", "0"),                        # before the decision
                ("2", 1, "S0000001A", UNO, "UNO INVENTADA SA", "30120000", 200.0, "2024-07-01", "0"),
                ("3", 1, M.CENTRAL, UNO, "Uno Inventada, S.A.", "30120000", 200.0, "2024-07-01", "0"),                          # the same purchase, published again
                ("4", 1, M.CENTRAL, UNO, "Uno Inventada, S.A.", "30120000", 50.0, "2024-08-01", "0"),                           # published once
                ("5", 1, "P0000002B", "U00000009", "UTE UNO INVENTADA - DOS DE PRUEBA", "30120000", 1000.0, "2025-01-01", "0"),  # two fined members, one contract
                ("6", 1, "S0000001A", UNO, "Uno Inventada, S.A.", "30120000", 9000.0, "2025-01-01", "1"),                       # framework: a ceiling
                ("7", 1, "S0000001A", DOS, "Dos de Prueba, S.L.", "45000000", 40.0, "2025-02-01", "0"),                         # another activity
                ("8", 1, "S0000001A", TRES, "Tres Inventada, S.A.", "30120000", 700.0, "2025-02-01", "0"),                      # its fine was annulled
                ("9", 1, "S0000001A", UNO, "Uno Inventada, S.A.", "30120000", 60.0, "2025-03-01", "0"), ("9", 2, "S0000001A", UNO, "Uno Inventada, S.A.", "30120000", 60.0, "2025-03-01", "0"),
                ("10", 1, "S0000001A", UNO, "Uno Inventada, S.A.", "30120000", 33.0, "2025-07-01", "0")]                        # after the last archive
        con.executemany("insert into lots values (?,?,null,?,?,?,?,?,?,'https://ejemplo.es',3,?)", lots)
        con.executemany("insert into tenders values (?, 'Contrato de prueba')", [(str(i),) for i in range(1, 11)])
        con.close()
        cls.con = duckdb.connect()
        cls.copies = M.load(cls.con, db, "2025-06-30")
        M.who(cls.con, {r["nif"]: r["name"] for r in cls.ROWS if M.standing(r)})
        cls.out = M.per_case(cls.con, cls.CASE, cls.ROWS)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.con.close()
        cls.tmp.cleanup()

    def test_which_fines_stand(self) -> None:
        self.assertEqual([M.standing({"status": s, "today": t}) for s, t in (("confirmada", 1.0), ("rebajada", None), ("rebajada", 0.0), ("sin_sentencia", 1.0), ("anulada", 0.0), ("devuelta", 1.0), ("exenta", 0.0), ("desconocida", 1.0))],
                         [True, True, False, True, False, False, False, False])

    def test_a_purchase_published_twice_counts_once(self) -> None:
        self.assertEqual(self.copies, {"n": 1, "money": 200.0})
        self.assertEqual(self.con.execute("select sum(money) from s where bnif = ?", [M.CENTRAL]).fetchone()[0], 50.0, "what only the central office publishes stays")

    def test_after_the_decision_and_only_of_companies_whose_fine_stands(self) -> None:
        self.assertEqual((self.out["since"], self.out["nifs"]), ("2024-06-01", 2))
        self.assertEqual(self.out["all"]["alone"], {"n": 5, "money": 410.0}, "200 + 50 + 40 + two lots of 60; not the framework, the day after the last archive or the annulled one")
        self.assertEqual(self.out["act"]["alone"], {"n": 4, "money": 370.0})
        self.assertEqual(self.out["both"]["alone"], {"n": 3, "money": 320.0})

    def test_a_joint_venture_counts_once_and_apart(self) -> None:
        self.assertEqual(self.out["all"]["joint"], {"n": 1, "money": 1000.0}, "two fined members, one contract")
        self.assertEqual({n: v["joint"]["n"] for n, v in M.per_company(self.con, {UNO: "2024-06-01", DOS: "2024-06-01"}).items()}, {UNO: 1, DOS: 1})

    def test_denominators_hold_every_winner(self) -> None:
        self.assertEqual((self.out["activity"]["n"], self.out["activity"]["money"]), (6, 2070.0), "the company with the annulled fine is part of the market")

    def test_joint_ventures_are_told_from_long_names(self) -> None:
        for name in ("UTE UNO-DOS", "Uno, S.A. - Dos, S.L.U.", "UNO INVENTADA SA DOS CONSTRUCOES LDA", "U.T.E. Prueba", "Unión Temporal de Empresas Prueba", "Uno Inventada S.L. y Dos GmbH"):
            self.assertTrue(M.joint(name), name)
        for name in ("Sociedad Inventada de Montajes, S.A.", "Uno Inventada, S.A. Unipersonal", "Uno Inventada (antes Dos, S.L.), S.A.", "Salute Prueba, S.L."):
            self.assertFalse(M.joint(name), name)


# --- the published data ---------------------------------------------------------------------------------------------------

class Totals(unittest.TestCase):
    def test_one_row_per_fine_and_the_sums_agree(self) -> None:
        firms = [f for c in DATA["cases"] for f in c["firms"]]
        self.assertEqual(len(FINES), len(firms))
        self.assertEqual((len(FINES), len(DECISIONS)), (DATA["fines"], len(CASES)))
        self.assertAlmostEqual(sum(float(r["multa_a_pagar_eur"]) for r in FINES), DATA["imposed"], 1)
        self.assertAlmostEqual(sum(float(r["multa_impuesta_eur"]) for r in DECISIONS), DATA["imposed"], 1)
        said = Counter(r["resultado"] for r in FINES)
        self.assertEqual(sorted(said.values()), sorted(v[0] for v in DATA["status"].values()))
        for r in DECISIONS:
            kinds = [int(r[k]) for k in ("confirmadas", "rebajadas", "anuladas", "devueltas", "sin_sentencia", "no_se_puede_saber", "exentas")]
            self.assertEqual(sum(kinds), int(r["empresas_multadas"]), r["caso"])

    def test_no_company_is_in_the_list_without_a_fine(self) -> None:
        for r in FINES:
            self.assertGreater(float(r["multa_eur"]), 0, r["empresa"])
            self.assertEqual(float(r["multa_a_pagar_eur"]) == 0, r["resultado"].startswith("exenta"), r["empresa"])

    def test_an_annulled_fine_never_counts(self) -> None:
        up = {(c["id"], f["name"]) for c in DATA["cases"] for f in c["firms"] if f["stands"]}
        for c in DATA["cases"]:
            for f in c["firms"]:
                self.assertEqual(f["stands"], f["status"] in ("confirmada", "rebajada", "sin_sentencia") and f["today"] != 0, f["name"])
                if f["status"] == "anulada":
                    self.assertEqual((f["nif"], f["today"]), ("", 0), f["name"])
                    self.assertTrue(any(r[2].startswith("Estimaci") for r in f["rulings"]), f"{f['name']}: annulled by which ruling?")
        self.assertEqual(len(up), DATA["stands"])
        nifs = {f["nif"] for c in DATA["cases"] for f in c["firms"] if f["stands"] and f["nif"]}
        self.assertEqual({r["nif"] for r in WON}, nifs)
        for i in DATA["all_annulled"]:
            self.assertEqual((CASES[i]["won"]["nifs"], CASES[i]["won"]["all"]["alone"]["money"]), (0, 0), i)

    def test_companies_and_repeated_cases(self) -> None:
        self.assertEqual(len(DATA["entities"]), DATA["companies"])
        self.assertEqual(sum(len(e[2]) for e in DATA["entities"]), DATA["fines"])
        twice = [e for e in DATA["entities"] if sum(s in ("confirmada", "rebajada", "sin_sentencia") and today != 0 for _, s, _, today in e[2]) > 1]
        self.assertEqual(len(twice), len(DATA["repeat"]))
        self.assertEqual(sum(any(s in ("confirmada", "rebajada", "sin_sentencia") and today != 0 for _, s, _, today in e[2]) for e in DATA["entities"]), DATA["stands_firms"])

    def test_every_ruling_comes_after_the_decision_and_has_its_document(self) -> None:
        self.assertEqual(len(RULINGS), sum(len(f["rulings"]) for c in DATA["cases"] for f in c["firms"]))
        day = {c["number"]: c["date"] for c in DATA["cases"]}
        for r in RULINGS:
            self.assertGreater(r["fecha"], day[r["expediente"]], r["empresa"])
            self.assertIn(r["tribunal"], ("Audiencia Nacional", "Tribunal Supremo"))
            self.assertTrue(not r["enlace"] or r["enlace"].startswith("https://www.cnmc.es/"), r["enlace"])
        self.assertEqual(sum(not r["enlace"] for r in RULINGS), 1, "one ruling is on the page without its text")

    def test_times_are_the_medians_of_the_cases(self) -> None:
        t, med = DATA["time"], statistics.median
        moment = lambda s: int(s[:4]) + ((int(s[5:7]) - 1) / 12 if len(s) > 4 else 0.5) + ((int(s[8:10]) - 1) / 365.25 if len(s) > 7 else 0)  # noqa: E731
        court = [c for c in DATA["cases"] if c["last"]]
        self.assertEqual(t["court_n"], len(court))
        for key, value in (("length", med(moment(c["end"]) - moment(c["start"]) for c in DATA["cases"] if c["start"] != c["end"])), ("lag", med(moment(c["date"]) - moment(c["end"]) for c in DATA["cases"])),
                           ("total", med(moment(c["date"]) - moment(c["start"]) for c in DATA["cases"])), ("court", med(moment(c["last"]) - moment(c["date"]) for c in court)), ("whole", med(moment(c["last"]) - moment(c["start"]) for c in court))):
            self.assertAlmostEqual(t[key], value, delta=0.06, msg=key)

    def test_money_adds_up_and_no_part_passes_its_whole(self) -> None:
        m = DATA["money"]
        self.assertAlmostEqual(sum(float(r["importe_eur"]) for r in WON), m["alone"]["money"], 1)
        self.assertEqual(sum(int(r["adjudicaciones"]) for r in WON), m["alone"]["n"])
        self.assertGreaterEqual(sum(float(r["importe_ute_eur"]) for r in WON), m["joint"]["money"], "a venture with two fined members is in two rows and once in the total")
        self.assertAlmostEqual(m["upheld"]["money"] + m["no_ruling"]["money"], m["alone"]["money"], 1)
        self.assertEqual(m["upheld"]["firms"] + m["no_ruling"]["firms"], m["firms"])
        self.assertLess(m["alone"]["money"] + m["joint"]["money"], m["national"]["money"])
        self.assertEqual((m["national"]["from"], m["national"]["to"]), ("2024-01-01", Ctx().data("contratos/nacional.json")["coverage"]["last"]))
        for c in DATA["cases"]:
            w = c["won"]
            self.assertGreaterEqual(w["since"], max("2024-01-01", c["date"]), c["id"])
            for k in ("alone", "joint"):
                self.assertLessEqual(w["act"][k]["money"], w["all"][k]["money"] + 0.01, c["id"])
                if "buy" in w:
                    self.assertLessEqual(w["both"][k]["money"], min(w["buy"][k]["money"], w["act"][k]["money"]) + 0.01, c["id"])
            self.assertLessEqual(w["act"]["alone"]["money"] + w["act"]["joint"]["money"], w["activity"]["money"] + 0.01, c["id"])
            if "both_total" in w:
                self.assertLessEqual(w["both"]["alone"]["money"] + w["both"]["joint"]["money"], w["both_total"]["money"] + 0.01, c["id"])

    def test_ban_counts(self) -> None:
        b = DATA["ban"]
        self.assertEqual({k: v for k, v in b["counts"].items() if v}, Counter(r["prohibicion_de_contratar"] for r in DECISIONS))
        self.assertEqual(b["open_after"], sum(c["end"] > "2015-10" for c in DATA["cases"]))
        self.assertEqual([c["id"] for c in DATA["cases"] if c["ban"] == "fijada"], ["agencias-viaje"])
        self.assertEqual([x["number"] for x in b["fixed"] if x["tenders"]], [CASES["agencias-viaje"]["number"]], "the only fixed ban about public tenders")
        self.assertEqual(sorted(x["date"] for x in b["fixed"]), [x["date"] for x in b["fixed"]])

    def test_files_within_their_limits(self) -> None:
        for f in OUT:
            self.assertLess(f.stat().st_size, 8e6 if f.suffix == ".csv" else 2e6, f.name)

    def test_every_column_is_described(self) -> None:
        entry = Ctx().data("carteles-catalogo.json")
        self.assertEqual(set(entry["files"]), {f"datos/carteles/{p.name}" for p in OPEN.glob("*.csv")})
        for rel, (about, fields) in entry["files"].items():
            with (ROOT / "ui/site/public" / rel).open(encoding="utf-8", newline="") as f:
                table = list(csv.reader(f))
            self.assertTrue(about)
            self.assertEqual(set(table[0]), set(fields), rel)
            for i, name in enumerate(table[0]):
                kind, text = catalog.field_for(name, fields)
                self.assertGreater(len(text), 10, name)
                rx = {"integer": r"\d+", "number": r"\d+(\.\d+)?", "date": r"\d{4}-\d\d-\d\d", "boolean": "si|no", "string": r"(?s).*"}[kind]
                self.assertEqual([r[i] for r in table[1:] if r[i] and not re.fullmatch(rx, r[i])][:3], [], f"{rel}: {name} is not {kind}")


# --- people ---------------------------------------------------------------------------------------------------------------

class Privacy(unittest.TestCase):
    PERSON = re.compile(r"(?<![A-Z0-9])(?:\d{8}[A-HJ-NP-TV-Z]|[XYZ]\d{7}[A-Z]|[KLM]\d{7}[A-Z0-9])(?![A-Z0-9])")
    NAMED = re.compile(r"\b(?:D\.ª?|Dña\.?|Don|Doña|Sra?\.)\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+")

    def test_no_person_no_path_no_address(self) -> None:
        for f in [*OUT, *CODE, *([NOTE] if NOTE.is_file() else [])]:
            text = f.read_text(encoding="utf-8")
            if f != Path(__file__):
                self.assertEqual(self.PERSON.findall(text), [], f.name)
                self.assertEqual(self.NAMED.findall(text), [], f.name)
            self.assertEqual(re.findall(r"/(?:Users|home)/\w+|file://" + r"/|[\w.+-]+@[\w-]+\.\w{2,}", text), [], f.name)

    def test_everyone_with_a_fine_is_a_legal_person(self) -> None:
        for r in FINES:
            self.assertTrue(H.legal_person(r["empresa"]) or re.search(r"\b(S\.[AL]|S\. ?Coop|Associació)", r["empresa"]), r["empresa"])
            self.assertTrue(not r["nif"] or re.fullmatch(r"[ABFGJNRSVW]\d{7}[\dA-J]", r["nif"]), f"{r['empresa']}: {r['nif']}")

    @unittest.skipUnless((C.RAW / "expedientes").is_dir(), "raw pages not on disk")
    def test_people_of_the_case_pages_are_nowhere(self) -> None:
        """Reads the names from the pages and looks for them in what is published. Nothing is printed but a count."""
        squeeze = lambda s: " ".join(re.sub(r"[^a-z]+", " ", flat(s).lower()).split())  # noqa: E731
        people = set()
        for c in K.CASES:
            for p in filter(None, (c["page"], c["follow"])):
                for who in C.page(p)["subjects"].values():
                    people |= {squeeze(n) for n in who if not H.legal_person(n) and not re.search(r"S, ?L|Associaci", n, re.I)}
        text = [squeeze(f.read_text(encoding="utf-8")) for f in [*OUT, *CODE]]
        self.assertEqual(sum(any(n in t for t in text) for n in people if len(n.split()) >= 3), 0)


# --- the words of the pages -------------------------------------------------------------------------------------------------

# Companies each page names in its headings, by the words of their legal name when they are known by another.
ALIAS = {"OHL": "Obrascón", "PwC": "Pricewaterhouse", "SEMI": "Sociedad Española de Montajes", "IBM": "International Business", "Matinsa": "Mantenimiento de Infraestructuras, S.A.", "Remsa": "Renta de Maquinaria", "Alquibarsa": "Alquileres Barceló"}
NAMED = {
    "agencias-viaje": "Viajes El Corte Inglés|Nautalia|Ávoris|IAG7", "alimentos-prisiones": "Femar|Acacio|Serviline", "material-militar": "Cohemo|Star Defence|JPG|Casli",
    "constructoras": "Acciona|Dragados|FCC|Ferrovial|OHL|Sacyr", "seguridad-ferroviaria": "Alstom|Siemens|Thales|Cobra|Nokia|CAF|Bombardier", "conservacion-carreteras": "API Movilidad|Matinsa|Alvac|Copasa|Ferroser|Sacyr",
    "consultoras": "Deloitte|PwC|Idom|KPMG", "radiofarmacos": "Advanced Accelerator Applications|Curium", "electrificacion-ferroviaria": "Cobra|Elecnor|Siemens|SEMI|Inabensa", "informatica": "Indra|Software AG|Atos|IBM|Everis|Accenture",
    "publicidad-institucional": "Carat|Inteligencia y Media|Media Sapiens|Persuade", "construcciones-modulares": "Dragados|Alquibalat|ABC Arquitectura Modular|Remsa|Alquibarsa", "rodamientos-renfe": "Schaeffler|SKF|NSK",
    "sobres-electorales": "Tompla|Antalis", "licitaciones-carreteras": "Pavasal|Becsa|Extraco|Misturas", "residuos-sanitarios": "Consenur|Cespa|Interlun"}
# Named for another reason: they reported the agreement, or the Supreme Court sent their fine back.
APART = {("electrificacion-ferroviaria", "Alstom"): "exenta", ("construcciones-modulares", "Algeco"): "exenta", ("informatica", "Connectis"): "devuelta"}


class Words(unittest.TestCase):
    def test_paths_titles_and_descriptions(self) -> None:
        self.assertLessEqual(len(PAGES), 30)
        for what in ("path", "title", "description", "h1"):
            values = [getattr(p, what) for p in PAGES.values()]
            self.assertEqual(len(values), len(set(values)), what)
        for path, p in PAGES.items():
            self.assertLessEqual(len(p.title), 72, path)
            self.assertTrue(110 <= len(p.description) <= 176, f"{path}: {len(p.description)}")
            self.assertTrue(re.search(r"\d|\b(ninguna|dos|tres|cuatro|siete|ocho|nueve|doce|trece|dieciocho)\b", p.h1.lower()), f"{path}: the heading carries the figure")

    def test_links_inside_the_section_exist(self) -> None:
        names = Ctx().data("contratos/nombres.json")
        known = {f"empresa/{k}/" for _, k in names["s"].values() if k} | {f"organismo/{k}/" for _, k in names["b"].values() if k}
        for path, p in PAGES.items():
            for href in re.findall(r'href="(/[^"]*)"', p.body):
                target, _, anchor = href.partition("#")
                if target.startswith("/datos/"):
                    self.assertTrue((ROOT / "ui/site/public" / target.strip("/")).is_file(), href)
                elif target.startswith(f"/{P.BASE}"):
                    self.assertIn(target.strip("/") + "/", PAGES, path)
                    self.assertTrue(not anchor or f'id="{anchor}"' in PAGES[target.strip("/") + "/"].body, href)
                elif target.startswith("/contratos-publicos/") and target != "/contratos-publicos/":
                    self.assertIn(target.removeprefix("/contratos-publicos/"), known, path)
            for anchor in re.findall(r'href="#([^"]+)"', p.body):
                self.assertIn(f'id="{anchor}"', p.body, path)
            for a, b in p.links or []:
                self.assertTrue(not b.startswith("#") or f'id="{b[1:]}"' in p.body, b)

    def test_cartel_only_where_the_decision_says_it(self) -> None:
        self.assertEqual({r["caso"]: r["la_decision_lo_llama_cartel"] == "si" for r in DECISIONS}, {c["name"]: c["cartel"] for c in DATA["cases"]})
        for c in DATA["cases"]:
            if c["page"] and not c["cartel"]:
                p = PAGES[f"{P.BASE}{c['id']}/"]
                heads = re.sub(r"«[^»]*»|[Ee]l llamado cártel|no lo llama cártel", "", " ".join((p.title, p.h1, p.description, p.dek)))
                self.assertNotRegex(heads.lower(), "c[aá]rtel", c["id"])
        self.assertIn(f"{sum(c['cartel'] for c in DATA['cases'])} de las {len(CASES)} usan esa palabra", TEXT[P.BASE])

    def test_companies_in_the_headings_were_fined_there(self) -> None:
        brands = set().union(*(P.words(e[0]) for e in DATA["entities"])) - {"los", "tres", "seguridad", "madrid"}   # words any sentence may carry
        for c in DATA["cases"]:
            if not c["page"]:
                continue
            p = PAGES[f"{P.BASE}{c['id']}/"]
            heads = " ".join((p.title, p.h1, p.description, p.dek))
            for name in filter(None, NAMED.get(c["id"], "").split("|")):
                self.assertIn(name.replace("Arquitectura ", ""), heads, c["id"])
                hits = [f for f in c["firms"] if ALIAS.get(name, name).lower() in f["name"].lower()]
                self.assertTrue(hits and all(f["stands"] for f in hits), f"{c['id']}: {name}")
            for (i, name), status in APART.items():
                if i == c["id"]:
                    self.assertIn(name, heads)
                    self.assertEqual([f["status"] for f in c["firms"] if name in f["name"]], [status], name)
            own = set().union(*(P.words(f["name"]) for f in c["firms"]))
            self.assertEqual({w.lower() for w in re.findall(r"\b[A-Z][A-Za-z0-9]{2,}\b", flat(heads))} & brands - own, set(), f"{c['id']}: names a company that was not fined there")

    def test_no_verdicts_no_causes_no_jargon(self) -> None:
        banned = re.compile(r"\b(corrupt\w*|mafi\w+|tramp\w+|escándal\w+|vergüenz\w+|impun\w+|culpable\w*|delincuen\w+|reincid\w+|gracias a|por culpa de|apenas|ranking|bid rigging|compliance|dataset|clemencia|incoad\w+|UTEs)\b", re.I)
        for path, p in PAGES.items():
            text = re.sub(r"«[^»]*»", " ", visible(re.sub(r"<table.*?</table>|<blockquote.*?</blockquote>", " ", f"{p.title} {p.description} {p.h1} {p.dek} {p.body}", flags=re.S)))
            self.assertEqual(banned.findall(text), [], path)

    def test_legality_is_said_next_to_the_money(self) -> None:
        self.assertIn("es legal", TEXT[P.BASE].lower())
        for c in DATA["cases"]:
            if c["page"] and c["won"]["nifs"]:
                self.assertRegex(case_text(c["id"]), r"Es legal\.|¿Es legal\?", c["id"])
                self.assertRegex(case_text(c["id"]), r"no prueba que hay(a|an) vuelto a pactar", c["id"])

    def test_a_page_of_annulled_fines_says_so_first(self) -> None:
        for i in DATA["all_annulled"]:
            p = PAGES[f"{P.BASE}{i}/"]
            self.assertRegex(p.title.lower(), "anulada", i)
            self.assertRegex(p.h1.lower(), "anulada", i)
            self.assertIn("no miramos qué contratos han ganado", case_text(i))

    def test_retrieval_date_and_downloads(self) -> None:
        day = re.compile(r"descargadas? el 23 de diciembre de 2026")
        for path in PAGES:
            self.assertRegex(TEXT[path], day, path)
        self.assertEqual(DATA["asof"], "2026-12-23")
        for f in OPEN.glob("*.csv"):
            self.assertIn(f"/datos/carteles/{f.name}", HUB.body)


# --- every figure of the copy, counted again from the open tables -------------------------------------------------------------

class Quoted(unittest.TestCase):
    def says(self, path: str, *phrases: str) -> None:
        for phrase in phrases:
            self.assertIn(phrase, re.sub(r"\s", " ", TEXT[path]), f"/{path}")

    def quotes(self, i: str, *phrases: str) -> None:
        """The literal words of the decision that back what the page says."""
        c = CASES[i]
        text = " ".join([*(q for _, q in c["quotes"]), c["what"], *c["extra"]])
        for phrase in phrases:
            self.assertIn(phrase, text, i)

    def test_hub(self) -> None:
        by = Counter(r["resultado"] for r in FINES)
        eur = defaultdict(float)
        for r in FINES:
            eur[r["resultado"]] += float(r["multa_a_pagar_eur"])
        total, ruled = sum(eur.values()), len(FINES) - by["sin sentencia en la página"] - by["no se puede saber"] - by["exenta de pagar por delatar"]
        won, top = sum(float(r["importe_eur"]) for r in WON), sorted(WON, key=lambda r: -float(r["importe_eur"]))
        got = sum(int(r["adjudicaciones"]) > 0 for r in WON)
        two = [r for r in FINES if r["caso"] in (CASES["residuos"]["name"], CASES["transporte-escolar-navarra"]["name"])]
        out2 = sum(r["resultado"] == "anulada" for r in two)
        blank = eur["sin sentencia en la página"] + eur["no se puede saber"]
        self.says(P.BASE, f"{by['anulada']} de {len(FINES)}", f"{out2} de ellas en dos casos", f"{es(won / 1e6)} millones de euros en contratos desde 2024", f"Los tribunales han anulado {by['anulada']}",
                  f"al menos {got} de las {DATA['stands_firms']} empresas con alguna multa en pie", f"De las {ruled} multas con sentencia, {by['confirmada'] + by['rebajada']} están confirmadas o rebajadas y {by['anulada']} están anuladas",
                  f"Las otras {by['devuelta a la Audiencia Nacional']} se anularon", f"Las anulaciones son el {round(100 * by['anulada'] / ruled)} % de las multas con sentencia", f"El {round(100 * blank / total)} % del dinero de las multas no tiene sentencia conocida",
                  f"los tribunales han anulado {by['anulada'] - out2} de {len(FINES) - len(two)}", f"Son {es(sum(int(r['adjudicaciones']) for r in WON))} adjudicaciones", f"el {es(100 * won / DATA['money']['national']['money'], 1)} % de todo el dinero público adjudicado",
                  f"Las {DATA['companies']} empresas de las {len(DECISIONS)} decisiones", f"hay {by['exenta de pagar por delatar']} empresas exentas",
                  f"Partimos de las {DATA['universe']} decisiones con multa")
        self.assertEqual(top[0]["empresa"], "Indra Sistemas, S.A.")
        self.says(P.BASE, f"el {round(100 * float(top[0]['importe_eur']) / won)} % es de Indra", f"Indra suma {es(float(top[0]['importe_eur']) / 1e6)} de los {es(won / 1e6)} millones; la siguiente, {top[1]['empresa'].split(',')[0]}, {es(float(top[1]['importe_eur']) / 1e6)}")
        self.assertGreater(DATA["indra_defence"]["money"] / float(top[0]["importe_eur"]), 0.85, "«casi todo de Defensa»")
        self.assertEqual({c["id"] for c in DATA["cases"] if {f["status"] for f in c["firms"]} == {"anulada"}}, set(DATA["all_annulled"]))
        self.says(P.BASE, f"En {P.SMALL[len(DATA['all_annulled'])]} casos no queda ninguna")

    def test_the_two_cases_with_most_annulments(self) -> None:
        worst = sorted(DATA["cases"], key=lambda c: -c["by"].get("anulada", [0])[0])[:2]
        self.assertEqual({c["id"] for c in worst}, {"residuos", "transporte-escolar-navarra"})
        self.assertEqual({c["id"] for c in sorted((c for c in DATA["cases"] if set(c["by"]) == {"sin_sentencia"}), key=lambda c: -c["imposed"])[:3]} & {c["id"] for c in sorted(DATA["cases"], key=lambda c: -c["imposed"])[:5]},
                         {"constructoras", "seguridad-ferroviaria", "conservacion-carreteras"}, "«tres de los casos más grandes»")

    def test_the_six_groups(self) -> None:
        a, b = CASES["constructoras"], CASES["conservacion-carreteras"]
        pairs = [(next(f for f in a["firms"] if f["name"] == n), next(f for f in b["firms"] if f["name"] == m)) for _, n, _, m, _ in DATA["groups"]]
        self.assertEqual(len(pairs), 6)
        self.assertEqual({f["status"] for pair in pairs for f in pair}, {"sin_sentencia"}, "«ninguna de esas doce multas tiene sentencia»")
        self.assertTrue("2021-07-05" < b["date"] < a["date"], "«menos de un año antes»")
        self.says(P.BASE, "Los seis grupos multados por la obra civil en 2022", "menos de un año antes", "Ninguna de esas doce multas tiene sentencia")

    def test_shares_of_the_activity(self) -> None:
        share = {r["caso"]: (float(r["misma_actividad_eur"]) + float(r["misma_actividad_ute_eur"])) / float(r["total_actividad_eur"]) for r in DECISIONS if float(r["total_actividad_eur"])}
        top = sum(v >= 0.2 for v in share.values())
        self.assertEqual(top, 4)
        self.says(P.BASE, "En cuatro casos, las empresas multadas ganan más de una quinta parte del dinero público de su actividad", f"en la obra pública, el {round(100 * share[CASES['constructoras']['name']])} %")
        for i, one in (("agencias-viaje", "ganan el {} % del dinero público en viajes"), ("seguridad-ferroviaria", "ganan el {} % de esos contratos"), ("radiofarmacos", "ganan el {} % del dinero público en radiofármacos"),
                       ("residuos-sanitarios", "ganan el {} % de los residuos sanitarios")):
            self.says(f"{P.BASE}{i}/", one.format(round(100 * share[CASES[i]["name"]])))
        same = {r["caso"]: (float(r["organismos_actividad_eur"]) + float(r["organismos_actividad_ute_eur"])) / float(r["organismos_total_actividad_eur"]) for r in DECISIONS if float(r["organismos_total_actividad_eur"] or 0)}
        self.says(f"{P.BASE}conservacion-carreteras/", f"han ganado el {round(100 * same[CASES['conservacion-carreteras']['name']])} % de lo que el mismo organismo paga por conservar carreteras")
        self.says(f"{P.BASE}alimentos-prisiones/", f"el {round(100 * same[CASES['alimentos-prisiones']['name']])} % de lo que adjudica en alimentos")

    def test_before_and_after(self) -> None:
        r = DATA["before_after"]
        a, f = ({k: round(100 * r[i][k]["own"] / r[i][k]["money"]) for k in ("before", "after")} for i in ("agencias-viaje", "alimentos-prisiones"))
        self.says(P.BASE, f"las agencias de viajes pasan del {a['before']} % al {a['after']} % del dinero; las de alimentos, del {f['before']} % al {f['after']} %")

    def test_ban_page(self) -> None:
        b, w = DATA["ban"], DATA["ban"]["waiting"]
        kind = Counter(r["prohibicion_de_contratar"] for r in DECISIONS)
        used = kind["fijada"] + kind["remitida"]
        self.says(P.BAN, f"{used} decisiones invocan la prohibición de contratar por pactar concursos; una la fija", f"Las {kind['remitida']} decisiones que esperan", f"{b['open_after']} tratan de conductas posteriores a octubre de 2015",
                  f"hay {w['fines']} multas que un tribunal ha confirmado o rebajado", f"Las {w['firms']} empresas que hemos podido seguir han ganado {es(w['money'] / 1e6)} millones", f"{es(w['indra'] / 1e6)} son de Indra", f"y {es((w['money'] - w['indra']) / 1e6)} de las otras {w['firms'] - 1}",
                  "Son cinco decisiones desde julio de 2025")
        self.assertEqual((len(b["fixed"]), b["fixed"][0]["date"][:7]), (5, "2025-07"))
        win = DATA["ban_window"]["firms"]
        self.assertEqual(len(win), 4)
        self.says(P.BAN, f"las cuatro agencias ganaron {sum(v['n'] for v in win.values())} contratos públicos por {es(sum(v['money'] for v in win.values()) / 1e6, 1)} millones €")
        electric = [f for f in CASES["electrificacion-ferroviaria"]["firms"] if f["status"] in ("confirmada", "rebajada") and f["final"] == "si" and "Siemens" not in f["name"]]
        self.assertEqual({f["rulings"][-1][0][:7] for f in electric}, {"2024-04"})
        self.says(P.BAN, f"marca como firmes {len(electric)} sentencias de abril de 2024", "antes de que acabe abril de 2027")
        fixed = next(x for x in b["fixed"] if x["tenders"])
        self.assertEqual(fixed["months"], "6 y 3")
        self.says(P.BAN, "seis meses para tres agencias y tres meses para la cuarta")

    def test_highlight(self) -> None:
        h = P.highlight(Ctx())
        self.assertEqual([set(x) for x in h], [{"big", "text", "href"}] * 3)
        self.assertTrue(all(x["href"].strip("/") + "/" in PAGES for x in h))
        self.assertEqual([re.sub(r"\s", " ", x["big"]) for x in h], [f"{es(DATA['money']['alone']['money'] / 1e6)} millones €", f"1 de {len(CASES)}", f"{es(CASES['constructoras']['imposed'] / 1e6, 1)} millones €"])

    def test_fines_in_the_headings(self) -> None:
        eur = defaultdict(float)
        for r in FINES:
            eur[r["caso"]] += float(r["multa_a_pagar_eur"])
        for c in DATA["cases"]:
            self.assertAlmostEqual(eur[c["name"]], c["imposed"], 1, c["id"])
            if c["page"]:
                v = c["imposed"]
                self.says(f"{P.BASE}{c['id']}/", f"{es(v / 1e6, 1)} millones €" if v >= 1e6 else f"{es(v)} €")

    def test_hand_written_figures_against_the_decisions(self) -> None:
        """Numbers typed in COPY: each one has the words of the decision, or the data of the case, behind it."""
        n = lambda i, k: CASES[i]["by"].get(k, [0])[0]  # noqa: E731
        size = lambda i: len(CASES[i]["firms"])  # noqa: E731
        years = lambda i: CASES[i]["length"]  # noqa: E731
        b = P.BASE
        self.says(f"{b}conservacion-carreteras/", "Doce empresas se llevaron 71 de los 101 concursos")
        self.quotes("conservacion-carreteras", "de 71 de las 101 licitaciones", "530.848.848")
        self.assertEqual(size("conservacion-carreteras"), 12)
        self.says(f"{b}electrificacion-ferroviaria/", "Al menos 24 concursos del AVE repartidos, con 1.109 millones de presupuesto", "multó a quince empresas", "En abril de 2024")
        self.quotes("electrificacion-ferroviaria", "al menos 24 licitaciones, con un presupuesto total de licitación de 1.108.946.332 euros", "239 licitaciones, de las que 173 resultaron finalmente adjudicadas")
        self.assertEqual((size("electrificacion-ferroviaria"), CASES["electrificacion-ferroviaria"]["last"][:7]), (15, "2024-04"))
        self.says(f"{b}constructoras/", "desde 1992", "3.250 licitaciones", "caducó en julio de 2020", "seis empresas")
        self.assertEqual((CASES["constructoras"]["start"], size("constructoras")), ("1992", 6))
        self.quotes("constructoras", "la práctica no se ha calificado de cártel", "se reunían semanalmente")
        self.says(b, "se reunían cada semana y compartían en secreto los trabajos técnicos de sus ofertas")
        self.says(f"{b}material-militar/", "durante casi seis años", "cuatro empresas")
        self.assertTrue(5.7 <= years("material-militar") < 6 and size("material-militar") == 4)
        self.says(f"{b}mudanzas/", "Casi dieciocho años")
        self.assertTrue(17.7 <= years("mudanzas") < 18)
        self.quotes("mudanzas", "mayoritariamente Administraciones Públicas")
        self.says(f"{b}sobres-electorales/", "duró 33 años", "desde 1977")
        self.assertEqual((years("sobres-electorales"), CASES["sobres-electorales"]["start"]), (33, "1977"))
        self.says(f"{b}rodamientos-renfe/", "Siete años de reparto", "tres fabricantes", "Dos de las multas siguen igual")
        self.assertEqual((years("rodamientos-renfe"), size("rodamientos-renfe"), n("rodamientos-renfe", "confirmada")), (7, 3, 2))
        self.says(f"{b}asfaltos-cantabria/", "Trece años repartiéndose", "Once empresas multadas")
        self.assertTrue(12.5 <= years("asfaltos-cantabria") <= 13.5 and size("asfaltos-cantabria") == 11)
        self.says(f"{b}asfaltos/", "Doce empresas multadas", "cuatro multas están anuladas, entre ellas las tres mayores".capitalize())
        self.assertEqual({f["status"] for f in sorted(CASES["asfaltos"]["firms"], key=lambda f: -f["imposed"])[:3]}, {"anulada"})
        self.assertEqual((size("asfaltos"), n("asfaltos", "anulada")), (12, 4))
        self.says(f"{b}licitaciones-carreteras/", "marzo de 2025, trece años después")
        self.assertEqual((CASES["licitaciones-carreteras"]["last"][:7], int(CASES["licitaciones-carreteras"]["court_lag"])), ("2025-03", 13))
        self.says(f"{b}transporte-escolar-murcia/", "En noviembre de 2024 la Audiencia Nacional anuló la mitad de las multas")
        self.assertEqual(2 * n("transporte-escolar-murcia", "anulada"), size("transporte-escolar-murcia"))
        self.assertEqual({r[0][:7] for f in CASES["transporte-escolar-murcia"]["firms"] if f["status"] == "anulada" for r in f["rulings"]}, {"2024-11"})
        self.says(f"{b}informatica/", "once tecnológicas", "El Supremo confirmó la mayor, la de Indra, en mayo de 2026", "En junio ordenó volver a juzgar la de Connectis")
        firms = sorted(CASES["informatica"]["firms"], key=lambda f: -f["imposed"])
        self.assertEqual((len(firms), firms[0]["name"], firms[0]["rulings"][-1][:2]), (11, "Indra Sistemas, S.A.", ["2026-05-26", "Tribunal Supremo"]))
        self.assertEqual(next(f["rulings"][-1][:2] for f in firms if "Connectis" in f["name"]), ["2026-06-29", "Tribunal Supremo"])
        self.says(f"{b}residuos-sanitarios/", "cuatro empresas", "durante diez años", "anularon una multa y rebajaron las otras tres")
        self.assertEqual((size("residuos-sanitarios"), years("residuos-sanitarios"), n("residuos-sanitarios", "anulada"), n("residuos-sanitarios", "rebajada")), (4, 10, 1, 3))
        self.says(f"{b}seguridad-ferroviaria/", "entre 2002 y 2017", "Las ocho empresas")
        self.assertEqual((CASES["seguridad-ferroviaria"]["start"][:4], CASES["seguridad-ferroviaria"]["end"][:4], len({f["name"] for f in CASES["seguridad-ferroviaria"]["firms"]})), ("2002", "2017", 8))
        self.says(f"{b}residuos/", "entre 2017 y 2018")
        self.assertEqual({r[0][:4] for f in CASES["residuos"]["firms"] for r in f["rulings"]}, {"2017", "2018"})
        self.assertEqual(max(DATA["cases"], key=lambda c: c["by"].get("anulada", [0])[0])["id"], "residuos", "«la mayor anulación de todas»")
        self.says(f"{b}transporte-escolar-baleares/", "anuló casi todas las multas en 2022")
        back = [f for f in CASES["transporte-escolar-baleares"]["firms"] if f["status"] == "devuelta"]
        self.assertEqual({f["rulings"][0][0][:4] for f in back}, {"2022"})
        self.assertGreater(len(back) / size("transporte-escolar-baleares"), 0.7)
        self.says(f"{b}publicidad-institucional/", "Cuatro agencias")
        self.says(f"{b}desvios-ferroviarios/", "las cuatro multas")
        self.assertEqual((size("publicidad-institucional"), size("desvios-ferroviarios"), size("residuos-hospitales-baleares"), size("radiofarmacos"), size("alimentos-prisiones"), size("agencias-viaje")), (4, 4, 2, 2, 7, 4))

    def test_time_on_the_hub(self) -> None:
        t = DATA["time"]
        self.says(P.BASE, f"Un pacto de estos dura {es(t['length'], 1)} años y la multa llega {es(t['lag'], 1)} después", f"mediana de los {len(CASES)} casos; hasta la última sentencia, {es(t['whole'], 1)} en los {t['court_n']} que tienen alguna",
                  f"De la multa a la última sentencia pasan {es(t['court'], 1)} años de mediana", "El más largo según la decisión es el de los sobres electorales, de 1977 a 2010", "duró 25 años")


# --- against the official texts and the contracts database, when they are on disk ----------------------------------------------

class Official(unittest.TestCase):
    @unittest.skipUnless(FULL and TEXTS, "official texts not on disk")
    def test_quotes_fines_and_outcomes_are_in_the_documents(self) -> None:
        by = defaultdict(list)
        for r in F.rows():
            by[r["case"]].append(r)
        self.assertEqual(B.check(by, {c["id"]: B.rulings(c) for c in K.CASES}), [])

    @unittest.skipUnless(TEXTS, "official texts not on disk")
    def test_no_decision_about_public_tenders_is_left_unread(self) -> None:
        """A decision may never say «licitación pública» and be about the tenders of a metro company: names of public bodies count too."""
        self.assertGreater(C.bodies("METRO DE MADRID adjudica la licitación. La licitación de RENFE quedó desierta."), 1)
        self.assertEqual(C.bodies("según el correo electrónico sobre la licitación de una empresa"), 0)
        self.assertEqual([r[:5] for r in C.screen() if r[0] >= 4 or r[1] >= 8], [])

    @unittest.skipUnless(FULL and M.DB.is_file(), "contracts database not on disk")
    def test_money_can_be_counted_again(self) -> None:
        got = M.run()
        self.assertEqual(got["grand"]["alone"], DATA["money"]["alone"])
        self.assertEqual(got["national"], DATA["money"]["national"])
        for i, c in CASES.items():
            self.assertEqual(got["cases"][i]["act"], c["won"]["act"], i)


if __name__ == "__main__":
    unittest.main()
