"""Public contracts section: reading the official files, the checks, the open tables and every figure the pages quote.

    .venv-integridad/bin/python -m unittest tests.test_integridad_contratos

Nothing goes online and nothing needs the raw downloads. The files read here are small made-up pieces with the shape of the
real ones (every name of a person is invented). The copy is compared with numbers recomputed from the CSV files people
download. The classes that need duckdb, pyarrow or lxml are skipped with a Python that lacks them.
"""
from __future__ import annotations

import csv
import html
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui/site/radar"
OPEN = ROOT / "ui/site/public/datos/contratos"
sys.path[:0] = [str(ROOT), str(RADAR)]

FULL = all(importlib.util.find_spec(m) for m in ("duckdb", "pyarrow", "lxml"))
if FULL:
    import duckdb
    import pyarrow as pa
    import pyarrow.parquet as pq
    from lxml import etree

    from etl.integridad_es import contracts_build as B
    from etl.integridad_es import contracts_publish as W
    from etl.integridad_es import placsp_extract as X

import build  # noqa: E402
from pages import contratos as P  # noqa: E402

NAT = json.loads((RADAR / "data/contratos/nacional.json").read_text(encoding="utf-8"))


def rows(name: str) -> list[dict]:
    with (OPEN / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def es(v: float, d: int = 0) -> str:
    """1234.5 -> '1.234,5', written apart from kit.num on purpose. Halves go up, as in school."""
    v = int(abs(v) * 10 ** d + 0.5 + 1e-9) / 10 ** d
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def visible(page: str) -> str:
    page = re.sub(r"<(script|style|svg)\b[\s\S]*?</\1>", " ", page)
    page = re.sub(r"</?(a|strong|em|i|abbr|b)\b[^>]*>", "", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


# --- Reading the official files -----------------------------------------------------------------------------------------

ENTRY = """<entry xmlns="http://www.w3.org/2005/Atom" xmlns:c="urn:c" xmlns:a="urn:a">
  <id>https://contrataciondelestado.es/sindicacion/licitacionesPerfilContratante/123</id><link href="https://contrataciondelestado.es/x?id=1"/><updated>2026-05-01T10:00:00+02:00</updated>
  <a:ContractFolderStatus><c:ContractFolderID>EXP 1/2026</c:ContractFolderID><c:ContractFolderStatusCode>RES</c:ContractFolderStatusCode>
    <a:LocatedContractingParty><a:Party><a:PartyIdentification><c:ID schemeName="NIF">P2807900B</c:ID></a:PartyIdentification><a:PartyIdentification><c:ID schemeName="DIR3">L01280796</c:ID></a:PartyIdentification>
      <a:PartyName><c:Name>Junta de  Gobierno del Ayuntamiento de Prueba</c:Name></a:PartyName></a:Party>
      <a:ParentLocatedParty><a:PartyName><c:Name>Prueba</c:Name></a:PartyName><a:ParentLocatedParty><a:PartyName><c:Name>Ayuntamientos</c:Name></a:PartyName></a:ParentLocatedParty></a:ParentLocatedParty></a:LocatedContractingParty>
    <a:ProcurementProject><c:Name>Limpieza</c:Name><c:TypeCode>2</c:TypeCode><a:BudgetAmount><c:EstimatedOverallContractAmount>300</c:EstimatedOverallContractAmount><c:TaxExclusiveAmount>200</c:TaxExclusiveAmount></a:BudgetAmount>
      <a:RequiredCommodityClassification><c:ItemClassificationCode>90910000</c:ItemClassificationCode></a:RequiredCommodityClassification></a:ProcurementProject>
    <a:ProcurementProjectLot><c:ID>1</c:ID><a:ProcurementProject><a:BudgetAmount><c:TaxExclusiveAmount>120</c:TaxExclusiveAmount></a:BudgetAmount></a:ProcurementProject></a:ProcurementProjectLot>
    <a:ProcurementProjectLot><c:ID>2</c:ID><a:ProcurementProject><a:BudgetAmount><c:TaxExclusiveAmount>80</c:TaxExclusiveAmount></a:BudgetAmount></a:ProcurementProject></a:ProcurementProjectLot>
    <a:TenderResult><c:ResultCode>8</c:ResultCode><c:AwardDate>2026-04-20</c:AwardDate><c:ReceivedTenderQuantity>1</c:ReceivedTenderQuantity>
      <a:WinningParty><a:PartyIdentification><c:ID schemeName="NIF">A28017895</c:ID></a:PartyIdentification><a:PartyName><c:Name>EMPRESA DE PRUEBA, S.A.</c:Name></a:PartyName></a:WinningParty>
      <a:AwardedTenderedProject><c:ProcurementProjectLotID>2</c:ProcurementProjectLotID><a:LegalMonetaryTotal><c:TaxExclusiveAmount>79</c:TaxExclusiveAmount></a:LegalMonetaryTotal></a:AwardedTenderedProject></a:TenderResult>
    <a:TenderingProcess><c:ProcedureCode>1</c:ProcedureCode><c:ContractingSystemCode>0</c:ContractingSystemCode></a:TenderingProcess>
    <a:ContractModification><c:ContractID>1</c:ContractID><a:ContractModificationLegalMonetaryTotal><c:TaxExclusiveAmount>11</c:TaxExclusiveAmount></a:ContractModificationLegalMonetaryTotal>
      <a:FinalLegalMonetaryTotal><c:TaxExclusiveAmount>90</c:TaxExclusiveAmount></a:FinalLegalMonetaryTotal></a:ContractModification>
  </a:ContractFolderStatus></entry>"""


@unittest.skipUnless(FULL, "needs duckdb, pyarrow and lxml")
class Extract(unittest.TestCase):
    def test_one_entry(self) -> None:
        folder, awards = X.parse_entry(etree.fromstring(ENTRY))
        self.assertEqual((folder["entry_id"], folder["status"], folder["buyer_nif"], folder["buyer_dir3"]), ("123", "RES", "P2807900B", "L01280796"))
        self.assertEqual(folder["buyer"], "Junta de Gobierno del Ayuntamiento de Prueba", "double spaces go")
        self.assertEqual(folder["buyer_parents"], "Prueba > Ayuntamientos", "from the leaf up")
        self.assertEqual((folder["estimated_eur"], folder["budget_eur"], folder["cpv"], folder["n_lots"], folder["n_mods"]), (300, 200, "90910000", 2, 1))
        self.assertEqual(json.loads(folder["mods"]), [["1", 11, 90]])
        self.assertEqual(len(awards), 1)
        a = awards[0]
        self.assertEqual((a["offers"], a["amount_eur"], a["winner_nif"], a["lot_id"], a["award_date"]), (1, 79, "A28017895", "2", "2026-04-20"))
        self.assertEqual(a["lot_budget_eur"], 80, "the ceiling is the one of its own lot, not of the whole tender")

    def test_something_else_is_not_a_tender(self) -> None:
        self.assertIsNone(X.parse_entry(etree.fromstring('<entry xmlns="http://www.w3.org/2005/Atom"><id>1</id></entry>')))


# --- Who buys -----------------------------------------------------------------------------------------------------------

SP = "Sector Público"
AGE, CCAA, EELL, OTRAS = "ADMINISTRACIÓN GENERAL DEL ESTADO", "COMUNIDADES Y CIUDADES AUTÓNOMAS", "ENTIDADES LOCALES", "OTRAS ENTIDADES DEL SECTOR PÚBLICO"


@unittest.skipUnless(FULL, "needs duckdb, pyarrow and lxml")
class Buyers(unittest.TestCase):
    def test_common_ancestor_names_the_buyer(self) -> None:
        dgt = [SP, AGE, "Ministerio del Interior", "Dirección General de Tráfico"]
        self.assertEqual(B.entity([(dgt + ["Jefatura A"], 60, "2025"), (dgt + ["Jefatura B"], 40, "2026")]), dgt)
        self.assertEqual(B.entity([(dgt + ["Jefatura A"], 85, "2025"), (dgt + ["Jefatura B"], 15, "2026")]), dgt + ["Jefatura A"])
        self.assertEqual(B.entity([]), [])

    def test_a_renamed_ministry_does_not_split_what_hangs_from_it(self) -> None:
        old, new = [SP, OTRAS, "SOCIEDADES", "Ministerio de Fomento", "Adif"], [SP, OTRAS, "SOCIEDADES", "Ministerio de Transportes", "ADIF"]
        self.assertEqual(B.entity([(old, 50, "2020-01-01"), (new, 50, "2026-01-01")]), new, "the latest path wins")
        a, b = [SP, CCAA, "Castilla La Mancha", "Sanidad", "SESCAM", "Toledo"], [SP, CCAA, "Castilla - La Mancha", "Sanidad", "SESCAM", "Cuenca"]
        self.assertEqual(B.entity([(a, 50, "2020"), (b, 50, "2026")])[-1], "SESCAM")

    def test_the_same_board_name_in_two_departments_is_not_one_institution(self) -> None:
        a, b = [SP, CCAA, "Extremadura", "Consejería A", "Secretaría General"], [SP, CCAA, "Extremadura", "Consejería B", "Secretaría General"]
        self.assertEqual(B.entity([(a, 50, "2025"), (b, 50, "2026")]), [SP, CCAA, "Extremadura"])

    def test_province_and_town_with_the_same_name(self) -> None:
        town = [SP, EELL, "Comunidad Valenciana", "Valencia", "Ayuntamientos", "Valencia"]
        self.assertEqual(B.entity([(town[:4], 1, "2020"), (town, 900, "2026")]), town)

    def test_level_comes_from_the_root_of_the_tree(self) -> None:
        cases = [([SP, AGE, "Ministerio de Universidades"], "X", "Estado"), ([SP, CCAA, "Cantabria", "Consejería de Universidades", "Instituto"], "X", "Autonómica"), ([SP, OTRAS, "UNIVERSIDADES", "Castilla y León"], "X", "Universidades"),
                 ([SP, OTRAS, "SOCIEDADES, FUNDACIONES Y CONSORCIOS ENTIDADES LOCALES", "Canarias"], "X", "Local"), ([SP, OTRAS, "MUTUAS DE ACCIDENTES", "FREMAP"], "X", "Estado")]
        for path, name, level in cases:
            self.assertEqual(B.level_of(path, name)[0], level, path)
        inst = [SP, OTRAS, "INSTITUCIONES INDEPENDIENTES"]
        self.assertEqual(B.level_of(inst, "Cámara de Cuentas de Andalucía"), ("Autonómica", "Andalucía"))
        self.assertEqual(B.level_of(inst, "Tribunal de Cuentas"), ("Estado", None))
        self.assertEqual(B.level_of([], "Sección de Asuntos Económicos de la Academia General Militar")[0], "Estado")

    def test_names_a_reader_can_place(self) -> None:
        defence = [SP, AGE, "Ministerio de Defensa", "Ejército de Tierra", "JAE del Mando de Canarias"]
        self.assertEqual(B.in_context("JAE del Mando de Canarias", "Jefatura", defence, "S3830012E", None), "Mando de Canarias (Ejército de Tierra)")
        air = [SP, AGE, "Ministerio de Defensa", "Ejército del Aire y del Espacio", "SEA 27 Base Aérea de Getafe"]
        self.assertEqual(B.in_context("SEA 27 Base Aérea de Getafe", "Jefatura", air, "S2822023D", None), "Base Aérea de Getafe (Ejército del Aire)")
        self.assertEqual(B.in_context("Dirección General del Agua", "x", [SP, AGE, "Ministerio para la Transición Ecológica y el Reto Demográfico", "Dirección General del Agua"], "S2800000X", None),
                         "Dirección General del Agua (Ministerio para la Transición Ecológica)")
        self.assertEqual(B.in_context("Consejería de Salud", "Servicio Murciano de Salud - Gerencia", [SP, CCAA, "Región de Murcia", "Consejería de Salud"], "Q8050008E", "Región de Murcia"), "Servicio Murciano de Salud",
                         "a body with its own legal personality is not the department it hangs from")
        self.assertEqual(B.in_context("Instituto Municipal de Deportes", "x", [SP, EELL, "Cantabria", "Cantabria", "Ayuntamientos", "Santander", "IMD"], "P8907501A", "Cantabria"), "Instituto Municipal de Deportes (Santander)")
        self.assertEqual(B.tidy("Agència Catalana de l''Aigua"), "Agència Catalana de l'Aigua")
        self.assertEqual(B.tidy("Consell Insular d´ Eivissa"), "Consell Insular d'Eivissa")
        self.assertEqual(B.body_name("Rectorado de la Universidad de Murcia"), "Universidad de Murcia")
        self.assertEqual(B.shout("AYUNTAMIENTO DE ESTELLA-LIZARRA"), "Ayuntamiento de Estella-Lizarra")
        self.assertEqual(B.shout("FREMAP"), "FREMAP")

    @unittest.skipUnless(FULL, "needs duckdb, pyarrow and lxml")
    def test_one_company_written_twice_is_not_a_joint_venture(self) -> None:
        for winner, own, want in (("UTE ITS-C", "Fábrica Inventada SA", True), ("Uno Obras, S.A. - Dos Caminos, S.L.", "Uno Obras, S.A.", True), ("Lumbre SL Lumbre SL", "Lumbre, S.L.", False),
                                  ("Mutua Tal SA de Seguros y Reaseguros SA", "Mutua Tal S.A. de Seguros y Reaseguros", False), ("Uno Obras, S.A.", "Uno Obras, S.A.", False), ("UTE Uno Dos", "UTE Uno Dos", False)):
            self.assertIs(W.shared(winner, own), want, winner)

    def test_tax_ids(self) -> None:
        self.assertTrue(B.valid_nif("A28017895"))
        for bad in ("A28017896", "A00000000", "12345678Z", "X1234567L", ""):
            self.assertFalse(B.valid_nif(bad), bad)


# --- A country in miniature ---------------------------------------------------------------------------------------------

def parquet(where: Path, name: str, table: list[dict], schema) -> None:
    schema = schema.append(pa.field("family", pa.string()))   # added by the extractor when it writes the file
    table = [r | {"family": name.split("_")[0]} for r in table]
    pq.write_table(pa.Table.from_pylist([{f: r.get(f) for f in schema.names} for r in table], schema=schema), where / name)


@unittest.skipUnless(FULL, "needs duckdb, pyarrow and lxml")
class Build(unittest.TestCase):
    """The whole build and the checks, over a handful of invented tenders."""

    TOWN = {"buyer": "Alcaldía del Ayuntamiento de Prueba", "buyer_nif": "P2807900B", "buyer_dir3": "L01280796", "buyer_platform_id": "1", "buyer_parents": f"Madrid > Ayuntamientos > Madrid > Comunidad de Madrid > {EELL} > {SP}"}

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        folder = lambda i, **k: {"entry_id": str(i), "updated": "2026-05-01T10:00:00+02:00", "status": "RES", "folder_id": f"E{i}", "title": f"Contrato {i}", "link": f"https://e/{i}", "contract_type": "2", "cpv": "90910000", "procedure": "1", "system": "0", **cls.TOWN, **k}  # noqa: E731
        award = lambda i, **k: {"entry_id": str(i), "updated": "2026-05-01T10:00:00+02:00", "result_n": 1, "result_code": "8", "award_date": "2026-04-01", "offers": 1.0, "n_winners": 1, "winner": "Empresa de Prueba, S.A.", "winner_nif": "A-28017895", "amount_eur": 100.0, "lot_budget_eur": 100.0, **k}  # noqa: E731
        old = {"updated": "2026-03-01T10:00:00+02:00"}
        central = {"buyer": "Central de compras", "buyer_nif": B.CENTRAL, "buyer_platform_id": "2", "procedure": "7", "system": "3", "buyer_parents": f"Central de compras > {AGE} > {SP}"}
        parquet(d, "main_202605_folders.parquet", [folder(1), folder(1, status="PUB", **old), folder(2, system="1"), folder(3), folder(4, procedure="3"), folder(5, status="ANUL"), folder(6, title="Obra de Fulana Inventada 12345678Z"),
                                                      folder(7), folder(8), folder(9), folder(10), folder(11), folder(12, **central), folder(13, **central), folder(14, procedure="3"), folder(15, procedure="3")], X.FOLDER_SCHEMA)
        parquet(d, "main_202605_awards.parquet", [award(1), award(1, offers=9.0, **old), award(2, amount_eur=1e6, lot_budget_eur=1e6), award(3, amount_eur=1e6), award(4), award(5), award(6, winner="Fulana Inventada Prueba", winner_nif="12345678Z"),
                                                     # 7: a joint venture, first with a registry number and then with its tax id
                                                     award(7, winner="UTE UNO-DOS", winner_nif="303283"), award(7, result_n=2, winner="UTE Uno Dos, Ley 18/1982", winner_nif="U70749395"),
                                                     # 8: three firms, each with the whole ceiling. 9: two lots without a number, with the same price
                                                     *[award(8, result_n=n, winner=f"Firma {n}, S.L.", winner_nif=nif) for n, nif in enumerate(("B12345674", "B06982052", "A08099681"), 1)],
                                                     award(9, amount_eur=40.0), award(9, result_n=2, amount_eur=40.0),
                                                     # 10: the same, half price, so both fit in the budget. 11: two firms that share a lot
                                                     award(10, amount_eur=45.0, winner_nif="303284"), award(10, result_n=2, amount_eur=45.0, winner_nif="U22806442"),
                                                     award(11, amount_eur=60.0), award(11, result_n=2, amount_eur=40.0, winner="Firma 2, S.L.", winner_nif="B06982052"),
                                                     # 12: the central purchasing office publishes 11 again. 13: only it publishes this one
                                                     award(12, amount_eur=60.0), award(13, amount_eur=61.0),
                                                     # 14: the tax id of the buyer. 15: a joint venture with the tax id of one member
                                                     award(14, winner="UTE Tres Cuatro", winner_nif="P2807900B"), award(15, winner="UTE EMPRESA DE PRUEBA - OTRA CASA")], X.AWARD_SCHEMA)
        parquet(d, "aggregated_202605_folders.parquet", [folder(20, **{k: None for k in cls.TOWN}, link="https://contractaciopublica.cat/1") | {"buyer": "Ajuntament de Reus", "buyer_parents": "Entitats locals"}], X.FOLDER_SCHEMA)
        parquet(d, "aggregated_202605_awards.parquet", [award(20, offers=3.0, award_date=None)], X.AWARD_SCHEMA)
        small = [(30, "2026-01-10", 14900.0), (31, "2026-02-10", 14800.0), (32, "2026-02-10", 14700.0), (33, "2026-03-01", 100.0), (34, "2018-03-08", 17000.0), (35, "2018-03-09", 17000.0)]
        parquet(d, "minor_202605_folders.parquet", [folder(i, procedure="6", can_date="2026-05-20") for i, _, _ in small], X.FOLDER_SCHEMA)
        parquet(d, "minor_202605_awards.parquet", [award(i, award_date=day, amount_eur=eur) for i, day, eur in small], X.AWARD_SCHEMA)
        cls.real, B.ADDRESSES = B.ADDRESSES, d / "direcciones.csv"
        B.ADDRESSES.write_text("tipo,nif,direccion\nempresa,A28017895,nombre-de-antes\norganismo,P2807900B,ayuntamiento-de-siempre\n", encoding="utf-8")
        cls.con = B.build(d, d / "x.duckdb")
        W.views(cls.con)
        cls.out = object.__new__(W.Out)
        cls.out.con = cls.con

    @classmethod
    def tearDownClass(cls) -> None:
        B.ADDRESSES = cls.real
        cls.con.close()
        cls.tmp.cleanup()

    def one(self, sql: str):
        return self.con.execute(sql).fetchone()

    def test_latest_version_only_and_cancelled_out(self) -> None:
        self.assertEqual(self.con.execute("select entry_id, offers from lots where entry_id in ('1', '5')").fetchall(), [("1", 1)])

    def test_frameworks_and_typing_errors_are_not_money(self) -> None:
        self.assertEqual(self.one("select count(*) from spend where entry_id = '2'")[0], 0, "a framework is a ceiling, not a purchase")
        self.assertEqual(self.one("select amt, money from lots where entry_id = '3'"), (1e6, None), "ten thousand times its own ceiling: counted, never added up")

    def test_an_award_published_twice_counts_once(self) -> None:
        got = {i: self.con.execute("select wnif, n_winners, money from lots where entry_id = ? order by result_n", [i]).fetchall() for i in ("7", "8", "9", "10", "11")}
        self.assertEqual(got["7"], [("U70749395", 1, 100.0)], "the tax id of the joint venture wins over its registry number")
        self.assertEqual(got["8"], [(None, 3, 100.0)], "one ceiling for three firms: counted once, credited to nobody")
        self.assertEqual(got["9"], [("A28017895", 1, 40.0)] * 2, "two lots that fit in the budget are two lots")
        self.assertEqual(got["10"], [("U22806442", 1, 45.0)])
        self.assertEqual(got["11"], [("A28017895", 1, 60.0), ("B06982052", 1, 40.0)], "a lot shared between two firms adds up to its price")
        self.assertEqual(self.one("select lots, rows_before, eur_before, eur_after from once where y = 2026"), (3, 7, 590.0, 245.0))

    def test_the_central_purchasing_office_does_not_count_the_contracts_of_others_again(self) -> None:
        self.assertEqual(self.con.execute("select entry_id, money from lots where bnif = ?", [B.CENTRAL]).fetchall(), [("13", 61.0)], "what only the central office publishes stays")
        self.assertEqual(self.one("select sum(money) from lots where entry_id = '11'")[0], 100.0, "the body that signs keeps its contract")
        self.assertEqual(self.one("select lots, eur from republished where y = 2026"), (1, 60.0))

    def test_a_body_does_not_win_its_own_contract(self) -> None:
        self.assertEqual(self.one("select winner, wnif, money from lots where entry_id = '14'"), ("UTE Tres Cuatro", None, 100.0), "the buyer wrote its own tax number")

    def test_a_joint_venture_with_the_tax_id_of_a_member_is_not_hers(self) -> None:
        self.assertEqual(self.con.execute("select wnif, mate, sname, money::double from aw where entry_id = '15'").fetchone(), (None, "A28017895", None, 100.0))
        firm = next(s for s in W.supplier_table(self.out) if s["wnif"] == "A28017895")
        self.assertEqual((firm["shared_n"], firm["shared_eur"]), (1, 100.0))
        self.assertNotIn("15", {r[0] for r in self.con.execute("select entry_id from spend where sname is not null").fetchall()})

    def test_a_published_address_never_changes(self) -> None:
        self.assertEqual(self.one("select slug from buyers where nif = 'P2807900B'")[0], "ayuntamiento-de-siempre")
        firms = {s["wnif"]: s["slug"] for s in W.supplier_table(self.out)}
        self.assertEqual(firms["A28017895"], "nombre-de-antes", "the name may change, the address does not")
        self.assertEqual(firms["B06982052"], "firma-2-s-l")
        self.assertEqual(W.register("empresa", [{"nif": "A28017895", "slug": "otro"}, {"nif": "B06982052", "slug": "firma-2-s-l"}]), 1)
        self.assertEqual(B.addresses("empresa"), {"A28017895": "nombre-de-antes", "B06982052": "firma-2-s-l"})

    def test_a_page_stays_while_it_is_near_the_cut(self) -> None:
        rows = [{"nif": f"N{i:03}", "w": 300 - i} for i in range(300)]
        got = [r["nif"] for r in W.choose(rows, "nif", lambda r: r["w"], 100, {"N103": "a", "N200": "b"})]
        self.assertEqual((len(got), got[-1]), (101, "N103"), "one of the two old pages is close enough")

    def test_negotiated_contracts_are_not_open_competition(self) -> None:
        self.assertEqual({r[0] for r in self.con.execute("select entry_id from open_lots").fetchall()}, {"1", "3", "6", "7", "8", "9", "10", "11", "20"})

    def test_people_are_counted_but_not_named(self) -> None:
        self.assertEqual(dict(self.con.execute("select nif, name from suppliers").fetchall())["A28017895"], "Empresa de Prueba, S.A.")
        self.assertNotIn("12345678Z", {r[0] for r in self.con.execute("select nif from suppliers").fetchall()})
        self.assertEqual(self.one("select title from tenders where entry_id = '6'")[0], "Obra de Fulana Inventada [DNI]")
        self.assertIsNone(self.one("select sname from aw where entry_id = '6'")[0])

    def test_regional_platforms_get_a_key_that_is_not_a_tax_id(self) -> None:
        nif, name, region, ine = self.one("select nif, name, region, ine from buyers where nif like 'cat:%'")
        self.assertEqual((name, region, ine), ("Ajuntament de Reus", "Cataluña", "43123"))
        self.assertIsNone(W.real(nif))
        self.assertEqual(self.one("select awarded from lots where entry_id = '20'")[0], None, "no award date and no notice: no year, so it stays out of every window")

    def test_the_limit_is_the_one_of_the_day(self) -> None:
        self.assertEqual(dict(self.con.execute("select entry_id, lim from minors where entry_id in ('34', '35')").fetchall()), {"34": 18000, "35": 15000})

    def test_near_the_limit(self) -> None:
        got = dict(self.con.execute("select entry_id, near from mn").fetchall())
        self.assertEqual(got, {"30": True, "31": True, "32": True, "33": False, "34": True, "35": False}, "17,000 EUR was fine on 8 March 2018 and over the limit the day after")
        self.assertEqual(self.one("select count(*) from mscored")[0], 3, "the base leaves out what the law lets a body not publish")

    def test_repeated_and_same_day(self) -> None:
        pairs, days = W.repeated(self.out), W.same_day(self.out)
        self.assertEqual([(p["ejercicio"], p["al_limite"], p["importe_al_limite"]) for p in pairs], [(2026, 3, 44400.0)])
        self.assertEqual([(str(x["fecha"]), x["contratos"], x["importe"]) for x in days], [("2026-02-10", 2, 29500.0)])


@unittest.skipUnless(FULL, "needs duckdb, pyarrow and lxml")
class Publishing(unittest.TestCase):
    def test_company_names(self) -> None:
        for raw, clean in (("ELECNOR SERVICIOS Y PROYECTOS, S.A.U.", "Elecnor Servicios y Proyectos, S.A.U."), ("FCC MEDIO AMBIENTE, S.A.", "FCC Medio Ambiente, S.A."), ("Ferrovial Construcción, S.A.", "Ferrovial Construcción, S.A."),
                           ("diario el pueblo s.l", "Diario el Pueblo S.L."), ("Flexi Valdebebas,s.l.", "Flexi Valdebebas, S.L."), ("Pinus,sa", "Pinus, SA"), ("GE HEALTHCARE BIO-SCIENCES, S.A.U.", "Ge Healthcare Bio-Sciences, S.A.U."),
                           ("CIVIL OBRAS SL", "Civil Obras SL"), ("UTE TDE LOTE XIII", "UTE TDE Lote XIII"), ("abastaments d'aigua del tordera sl", "Abastaments d'Aigua del Tordera SL"),
                           ("DRAGADOS, S.A. Y ACCIONA CONSTRUCCIÓN, S.A., UNIÓN TEMPORAL DE EMPRESAS, abreviadamente UTE SOTERRAMIENTO A-5 LOTE 2", "UTE Dragados, S.A. y Acciona Construcción, S.A."),
                           ("UNION TEMPORAL DE EMPRESAS LEY 18/1982 DE 26 DE MAYO OBRAS UNO Y DOS", "UTE Obras Uno y Dos")):
            self.assertEqual(W.company(raw), clean)

    def test_people_and_ids_written_inside_a_company_name_are_taken_out(self) -> None:
        for raw, clean in (("HUERTA PRUEBA,S.C, representante FULANO INVENTADO PRUEBA, con DNI:00000000T", "Huerta Prueba, S.C"), ("PRUEBA INVENTADA, FULANA 000000000A S.L.N.E.", "Prueba Inventada, Fulana S.L.N.E"),
                           ("UTE formada por Una, S.L. con NIF B-00000000 y Dos, S.A. con NIF A-00000000", "UTE formada por Una, S.L. y Dos, S.A."), ("PRUEBA ESTUDIO SL CIF: B00000000", "Prueba Estudio SL"),
                           ("UTE DON FULANO JOSE INVENTADO PRUEBA Y PRUEBA BUS SL", "UTE un particular y Prueba Bus SL"), ("HOSPITAL REY DON JAIME", "Hospital Rey Don Jaime"),
                           ("UTE LIMPIEZA DON BENITO VILLANUEVA DE LA SERENA", "UTE Limpieza Don Benito Villanueva de la Serena"), ("FRED INDUSTRIAL C.I.F., S.L.", "Fred Industrial C.I.F, S.L.")):
            self.assertEqual(W.company(raw).replace(",S.C", ", S.C"), clean)

    def test_rises_pile_up_by_point(self) -> None:
        def x(kind: str, first: float, final: float, ceiling: float, body: str = "b1", rush: bool = False) -> dict:
            return {"tipo": kind, "importe": first, "final": final, "valor_estimado": ceiling, "sobre_estimado": final - ceiling, "sube_pct": final / first - 1, "bnif": body, "emergencia": rush, "titulo": "Alquiler de grúa" if body == "b1" else "Muro"}
        r = W.rises([x("obras", 100, 150, 120), x("obras", 100, 149.2, 120, "b2"), x("obras", 100, 150.6, 120), x("obras", 100, 100, 120), x("obras", 100, 300, 120, rush=True), x("servicios", 100, 150, 100), x("servicios", 100, 137, 100)])
        self.assertEqual((r["n"], r["points"][49], r["points"][50], r["more"]), (4, 2, 1, 1), "49.2 % and 50 % are the 50th point; no rise, no point")
        self.assertEqual([(w["bnif"], w["n"], w["at50"], w["eur"]) for w in r["top"]], [("b1", 3, 1, 50), ("b2", 1, 1, 49.19999999999999)])
        self.assertEqual((r["first_rent"], r["rest"]), (1, {49: 0, 50: 1, 51: 0}))
        self.assertEqual((r["longer"], r["rush"]), ([1, 50], [1, 180]), "a service that ends at one and a half times its price looks like an extension")

    def test_codes_of_a_web_page_go_and_names_stay_whole(self) -> None:
        for raw, clean in (("Metro de Prueba&nbsp;", "Metro de Prueba"), ("Obras &amp; Servicios", "Obras & Servicios"), ("Compra de material&nbs", "Compra de material"), ("Compra de material&#14", "Compra de material"), ("Compra de material &", "Compra de material"),
                           ("Invento Mechanical, EM&E", "Invento Mechanical, EM&E"), ("AT&T", "AT&T"), ("Proyecto de R&D", "Proyecto de R&D"), ("Dos  espacios", "Dos espacios")):
            self.assertEqual(W.plain(raw), clean)
        self.assertEqual(W.tidy({"a": ["Uno &amp; Dos", 1.23456789, "https://ejemplo.es/?a=1&amp=2"], "b": 123.456}), {"a": ["Uno & Dos", 1.234568, "https://ejemplo.es/?a=1&amp=2"], "b": 123.46})

    def test_only_firms_are_named_without_a_tax_id(self) -> None:
        con = duckdb.connect()
        named = lambda n: con.execute(f"select regexp_matches(upper(?), '{W.FIRM}')", [n]).fetchone()[0]  # noqa: E731
        for firm in ("UTE Puente Nuevo", "Siemens GmbH", "Construcciones Ejemplo, S.L.", "Fundación Ejemplo"):
            self.assertTrue(named(firm), firm)
        for person in ("Fulana Inventada Prueba", "Salvador Sala Inventado", "Utrera Prueba, Mengano"):
            self.assertFalse(named(person), person)

    def test_long_titles_are_cut_at_a_word(self) -> None:
        self.assertEqual(W.cut("Obras del puente nuevo sobre el río", 20), "Obras del puente…")
        self.assertEqual(W.cut("Corto", 20), "Corto")


# --- The published files ------------------------------------------------------------------------------------------------

class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.t = {n: rows(f"{n}.csv") for n in ("organismos", "empresas", "menores-repetidos", "menores-mismo-dia", "sobrecostes", "sin-publicidad", "importes-menores", "competencia-por-sector")}

    def test_repeated_cases_are_what_they_say(self) -> None:
        self.assertEqual(len(self.t["menores-repetidos"]), NAT["pairs"]["n"])
        self.assertEqual(sum(int(r["al_limite"]) for r in self.t["menores-repetidos"]), NAT["pairs"]["contracts"])
        for r in self.t["menores-repetidos"]:
            n, limit, total = int(r["al_limite"]), float(r["limite"]), float(r["importe_al_limite"])
            self.assertTrue(n >= 3 and n <= int(r["contratos"]), r)
            self.assertTrue(0.9 * limit * n - 0.1 <= total <= limit * n + 0.1, r)
            self.assertEqual(limit, 40000 if r["tipo"] == "obras" else 15000, r)
            self.assertGreater(total, limit, "together they pass the limit each one respects")

    def test_same_day_groups_pass_the_limit_together(self) -> None:
        self.assertEqual(len(self.t["menores-mismo-dia"]), NAT["days"]["n"])
        for r in self.t["menores-mismo-dia"]:
            self.assertTrue(int(r["contratos"]) >= 2 and float(r["importe"]) > float(r["limite"]) and r["enlace"].startswith("https://"), r)

    def test_overruns_add_up(self) -> None:
        self.assertEqual((len(self.t["sobrecostes"]), sum(float(r["sobre_estimado"]) > 0 for r in self.t["sobrecostes"])), (NAT["over"]["checked"], NAT["over"]["above"]))
        for r in self.t["sobrecostes"]:
            aw, final, est = (float(r[k]) for k in ("importe", "final", "valor_estimado"))
            self.assertTrue(final >= aw > 0 and final <= 10 * est and abs(final - est - float(r["sobre_estimado"])) < 0.02, r)
            self.assertTrue(abs(final / aw - 1 - float(r["sube_pct"])) < 1e-3 if r["sube_pct"] else aw < 0.05 * est, r)

    def test_the_rises_at_the_ceiling_can_be_recounted(self) -> None:
        up = [r for r in self.t["sobrecostes"] if r["tipo"] == "obras" and r["sube_pct"] and float(r["final"]) > 1.0001 * float(r["importe"])]
        at = [r for r in up if 1.4901 < float(r["final"]) / float(r["importe"]) <= 1.5001]
        rises = NAT["over"]["rises"]
        self.assertEqual((len(up), len(at)), (rises["n"], rises["points"][49]))
        self.assertEqual(sum(rises["points"]) + rises["more"], rises["n"])
        self.assertGreater(rises["points"][49], 5 * max(rises["points"][44:49]), "the pile at the legal ceiling")

    def test_no_personal_id_or_email_goes_out(self) -> None:
        letters = "TRWAGMYFPDXBNJZSQVHLCKE"
        for f in sorted((ROOT / "ui/site/public/datos/contratos").glob("*.csv")) + sorted((RADAR / "data/contratos").glob("*.json")):
            text = re.sub(r"https?://[^\s\",]+", "", f.read_text(encoding="utf-8"))
            ids = [m[0] for m in re.finditer(r"(?<![A-Za-z0-9])(\d{8})[ -]?([A-Z])(?![A-Za-z0-9])", text) if letters[int(m[1]) % 23] == m[2]]
            self.assertEqual((ids, re.findall(r"[\w.+-]+@[\w-]+\.\w+", text)), ([], []), f.name)

    def test_parts_never_pass_their_whole(self) -> None:
        for r in self.t["organismos"]:
            v = {k: float(r[k] or 0) for k in r if k not in ("nif", "organismo", "administracion", "comunidad", "municipio_ine")}
            self.assertTrue(v["lotes_un_solo_licitador"] <= v["lotes_con_concurrencia_posible"] <= 1e9 and v["negociado_sin_publicidad"] <= v["adjudicaciones"], r)
            self.assertTrue(v["menores_al_limite"] <= v["menores_desde_5000_eur"] <= v["contratos_menores"] and v["menores_al_limite_esperados"] <= v["menores_desde_5000_eur"] + 0.01, r)

    def test_expected_adds_up_to_observed(self) -> None:
        """Whatever the sector, the country as a whole behaves exactly as expected: the comparison invents nothing."""
        for got, exp, base in (("lotes_un_solo_licitador", "un_solo_licitador_esperados", "lotes_con_concurrencia_posible"), ("negociado_sin_publicidad", "negociado_sin_publicidad_esperados", "adjudicaciones"), ("menores_al_limite", "menores_al_limite_esperados", "menores_desde_5000_eur")):
            a, b, n = (sum(float(r[k] or 0) for r in self.t["organismos"]) for k in (got, exp, base))
            self.assertLess(abs(a - b) / n, 0.005, (got, a, b, n))

    def test_no_buyer_key_of_ours_goes_out_as_a_tax_id(self) -> None:
        for name, col in (("organismos", "nif"), ("sin-publicidad", "nif_organismo"), ("menores-repetidos", "nif_organismo")):
            self.assertFalse([r[col] for r in self.t[name] if ":" in r[col]], name)

    def test_suppliers_are_legal_persons(self) -> None:
        for name, col in (("empresas", "nif"), ("menores-repetidos", "nif_empresa"), ("menores-mismo-dia", "nif_empresa"), ("sobrecostes", "nif_empresa"), ("sin-publicidad", "nif_empresa")):
            bad = [r[col] for r in self.t[name] if r[col] and not re.fullmatch(r"[A-HJNP-SUVW]\d{7}[0-9A-J]", r[col])]
            self.assertEqual(bad, [], name)

    def test_the_pile_moved_with_the_law(self) -> None:
        pile = defaultdict(dict)
        for r in self.t["importes-menores"]:
            pile[r["tipo"], r["periodo"][:5]][int(r["hasta_eur"])] = int(r["contratos"])
        for kind, step, before, after in (("servicios", 500, 18000, 15000), ("obras", 1000, 50000, 40000)):
            for period, limit in (("hasta", before), ("desde", after)):
                p = pile[kind, period]
                self.assertGreater(p[limit], 3 * p[limit - 5 * step], (kind, period, "a pile just under the limit"))
                self.assertGreater(p[limit], 20 * p.get(limit + step, 0), (kind, period, "and a cliff just over it"))


class Benchmark(unittest.TestCase):
    """The official supervisor's report for 2025 (OIReScon, IAS 2026, module I), counted its way."""

    def test_close_to_the_official_count(self) -> None:
        us, them = NAT["benchmark"]["ours"], NAT["benchmark"]["official"]
        self.assertLess(abs(us["lots"] / them["lots"] - 1), 0.05)
        raw = NAT["benchmark"]["as_published"]
        self.assertLess(abs(raw["lots"] / them["lots"] - 1), 0.03, "as the platform publishes them")
        self.assertLess(abs(raw["eur"] / them["eur"] - 1), 0.05, "as the platform publishes them")
        self.assertLess(us["eur"], raw["eur"], "our total leaves out repeats and typing errors")
        self.assertLess(abs(us["eur"] / them["eur"] - 1), 0.15)
        self.assertLess(abs(us["single"] / us["rest"] - them["single"] / them["rest"]), 0.01, "one bidder")
        self.assertLess(abs(us["direct_n"] / us["lots"] - them["direct_n"] / them["lots"]), 0.01, "without publicity, lots")
        self.assertLess(abs(us["direct_eur"] / us["eur"] - them["direct_eur"] / them["eur"]), 0.02, "without publicity, money")
        self.assertAlmostEqual(them["single"] / them["rest"], 0.4193, 3)


# --- The pages ----------------------------------------------------------------------------------------------------------

class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ctx = build.Ctx(Path(cls.tmp.name))
        cls.d = P.Data(cls.ctx)
        cls.pages = {f.__name__: f(cls.d) for f in (P.hub, P.competition, P.minor, P.splitting, P.direct, P.overruns, P.buyers_index, P.suppliers_index)}
        cls.text = {k: " ".join([p.h1, p.dek or "", p.description, visible(p.body)]) for k, p in cls.pages.items()}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def has(self, page: str, *bits: str) -> None:
        for bit in bits:
            self.assertTrue(bit in self.text[page], f"{page}: falta «{bit}»")

    def test_headlines_against_the_open_tables(self) -> None:
        pairs, days, over = rows("menores-repetidos.csv"), rows("menores-mismo-dia.csv"), rows("sobrecostes.csv")
        self.has("splitting", f"{es(len(pairs))} veces una empresa recibió", es(len({r["nif_empresa"] for r in pairs})), es(len(days)))
        self.has("overruns", f"{es(sum(float(r['sobre_estimado']) > 0 for r in over))} contratos de todo tipo acabaron costando más")
        self.has("overruns", f"{es(NAT['over']['rises']['points'][49])} contratos de obra pública subieron de precio justo hasta el tope legal del 50 %")
        pile = {(r["tipo"], r["periodo"][:5], int(r["hasta_eur"])): int(r["contratos"]) for r in rows("importes-menores.csv")}
        self.has("minor", f"{es(pile['servicios', 'desde', 15000])} contratos sin concurso se quedan a menos de 500 €", es(pile["servicios", "desde", 15500]), es(pile["obras", "desde", 40000]))
        op = NAT["open_all"]
        self.has("competition", f"{es(op['single_n'])} contratos públicos tuvieron un solo candidato", f"{es(100 * op['single_n'] / op['n'], 1)} %")
        self.has("hub", f"En {es(100 * op['single_n'] / op['n'])} de cada 100 licitaciones")

    def test_the_benchmark_is_on_the_page(self) -> None:
        them = NAT["benchmark"]["official"]
        raw = NAT["benchmark"]["as_published"]
        self.has("competition", "¿Cuadra con la cifra oficial?", es(them["lots"]), f"{es(100 * them['single'] / them['rest'], 1)} %", "la plataforma suele publicar la adjudicación dos veces",
                 f"{es(raw['lots'])} lotes", f"un {es(100 * (1 - raw['lots'] / them['lots']))} % y un {es(100 * (1 - raw['eur'] / them['eur']))} % menos que el informe")

    def test_flags_are_rare_enough_to_mean_something(self) -> None:
        """The method says about one in ten."""
        seen, hits = defaultdict(int), defaultdict(int)
        for b in self.d.buyers:
            for state, name, _ in b["flags"]:
                seen[name] += state != "nd"
                hits[name] += state == "no"
        self.assertEqual(len(seen), 5)
        for name in seen:
            self.assertTrue(0.05 <= hits[name] / seen[name] <= 0.15, f"{name}: {hits[name]} de {seen[name]}")

    def test_over_expected(self) -> None:
        self.assertTrue(P.over_expected(60, 30, 100, 1.5))
        self.assertFalse(P.over_expected(40, 30, 100, 1.5), "not enough times")
        self.assertFalse(P.over_expected(4, 2, 30, 1.5), "too few cases: could be chance")
        self.assertFalse(P.over_expected(5, 0, 0, 1.5))

    def test_nothing_is_called_illegal(self) -> None:
        banned = re.compile(r"a dedo|corrupt[oa]s?\b|\bamañ|enchuf|tongo|trampa|chanchull|sospechos|ilegalmente|(?<!si se )fraccionó|fraccionaron|trocearon", re.I)
        sample = [P.buyer(self.d, b) for b in self.d.buyers[::40]] + [P.supplier(self.d, s, {}) for s in self.d.suppliers[::40]]
        for p in [*self.pages.values(), *sample]:
            found = banned.search(" ".join([p.title, p.h1, p.dek or "", p.description, re.sub(r"«[^»]*»", "", visible(p.body))]))
            self.assertIsNone(found, f"{p.path}: {found and found.group(0)}")
        for p in sample[: len(self.d.buyers[::40])]:
            self.assertTrue("no es una falta ni un delito" in visible(p.body), p.path)

    def test_titles_do_not_repeat_and_fit(self) -> None:
        for group, make in ((self.d.buyers, lambda b: P.buyer(self.d, b)), (self.d.suppliers, lambda s: P.supplier(self.d, s, {}))):
            pages = [make(x) for x in group]
            self.assertEqual(len({p.title for p in pages}), len(pages))
            self.assertEqual(len({p.description for p in pages}), len(pages))
            self.assertLessEqual(max(len(p.title) for p in pages), 95)

    def test_town_block(self) -> None:
        towns = json.loads((RADAR / "data/contratos/ayuntamientos.json").read_text(encoding="utf-8"))
        ine, data = next((k, v) for k, v in towns.items() if v[4] > 100 and v[8])
        text = visible(P.town_block(self.ctx, {"ine": ine, "municipio": "Prueba"}))
        self.assertTrue(f"Dio {es(data[4])} contratos menores" in text and f"de los {es(data[6])} de 5.000 € o más, {es(data[7])}" in text, text)
        self.assertEqual(P.town_block(self.ctx, {"ine": "00000", "municipio": "Nada"}), "")


if __name__ == "__main__":
    unittest.main()
