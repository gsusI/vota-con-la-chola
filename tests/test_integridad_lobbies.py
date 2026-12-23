"""/lobbies/: reading traps of the official files, totals that must add up, and the figures quoted in the pages.

Offline: small fixtures for the parsing, and the published files (ui/site/radar/data and ui/site/public/datos) for the rest.
The few checks that need the raw files are skipped when these are not on disk.
"""
from __future__ import annotations

import ast
import csv
import datetime as dt
import html
import json
import re
import sys
import unittest
from collections import Counter, defaultdict
from importlib.util import find_spec
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
CSV = ROOT / "ui" / "site" / "public" / "datos" / "lobbies"
RAW = ROOT / "etl" / "data" / "raw" / "integridad" / "lobby"
for p in (ROOT, RADAR):
    sys.path.insert(0, str(p))

import kit  # noqa: E402
from etl.integridad_es import lobby_alias, lobby_catalunya, lobby_europa, lobby_mapa, lobby_nif, lobby_temas  # noqa: E402
from pages import lobbies as L  # noqa: E402

YEARS = [str(y) for y in range(2016, 2027)]


def table(name: str) -> list[dict]:
    with (CSV / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


class Ctx:
    """The two things the page module asks for: its data and a place for the finder index."""

    def __init__(self) -> None:
        self.files: dict[str, str] = {}

    def data(self, name: str):
        return json.loads((RADAR / "data" / name).read_text(encoding="utf-8"))

    def write(self, rel: str, text: str) -> None:
        self.files[rel] = text


DATA = Ctx().data("lobbies.json")
CARDS = Ctx().data("lobbies_fichas.json")
CAT, EU, MAP = DATA["cat"], DATA["ue"], DATA["mapa"]


# --- reading traps ----------------------------------------------------------------------------------------------------

def entry(i: str, day: str, group: str, code: str, who: str, activity: str = "Reunió", subject: str = "Reunió de treball", status: str = "Inscrit") -> dict:
    return {"id": i, "departament": "Departament de Salut", "unitat_org_nica": "Gabinet", "data": f"{day}T00:00:00.000", "grup_d_inter_s": group, "nom_registre_grup_inter_s": group, "inscripci_al_rgi": status,
            "n_mero_de_rgi": code, "activitat": activity, "tema": subject, "nom_i_cognoms": who, "c_rrec": "director", "tipologia": ""}


def group(code: str, name: str, category: str = "Categoria III. Organitzacions no governamentals", sub: str = "", kind: str = "Jurídica") -> dict:
    return {"identificador": code, "nom": name, "categoria_registre": category, "subcategoria_registre": sub, "tipus_grup": kind}


class Agenda(unittest.TestCase):
    """Eight rows with the traps of the real file."""

    @classmethod
    def setUpClass(cls) -> None:
        agenda = [
            entry("racc-1-10", "2025-03-04", "Fundació Exemple", "10", "Joan Pérez i Gil"),
            entry("racc-1-11", "2025-03-04", "Indústries Exemple, SA", "11", "Joan Pérez i Gil"),      # the same act, another group
            entry("racc-2-10", "2025-03-04", "FUNDACIO EXEMPLE", "", "Joan Pérez Gil"),                  # no code, and the official written in another way
            entry("racc-3-0", "0201-05-10", "Fundació Exemple", "10", "Joan Pérez Gil"),                 # the year with a slip of the finger
            entry("racc-4", "2025-04-01", "", "", "Joan Pérez Gil", "Sense activitats d'influència en el darrer trimestre", ""),
            entry("racc-5-0", "2025-05-01", "Ajuntament de Girona", "", "Joan Pérez Gil"),
            entry("racc-6-12", "2025-06-01", "Persona Inventada", "12", "Joan Pérez Gil"),
            entry("racc-7-10", "2025-07-01", "Fundació Exemple", "10", "Joan Pérez Gil", "Acte"),
        ]
        register = [group("10", "Fundació Exemple"), group("11", "Indústries Exemple, SA", "Categoria II. Sector empresarial", "Empreses i grups"), group("12", "Persona Inventada", kind="Física")]
        with mock.patch.object(lobby_catalunya, "rows", lambda name: [dict(r) for r in (agenda if name == "gencat_agenda.csv" else register)]):
            cls.a = lobby_catalunya.Agenda()

    def test_rows_with_an_impossible_year_are_left_out_and_counted(self) -> None:
        self.assertEqual((self.a.total, len(self.a.rows), dict(self.a.early)), (8, 7, {"0201": 1}))

    def test_one_official_whatever_the_spelling(self) -> None:
        self.assertEqual(len({r["who"] for r in self.a.rows}), 1)

    def test_two_groups_in_one_act_are_one_appointment(self) -> None:
        met = [r for r in self.a.rows if r["group"] and r["meeting"]]
        self.assertEqual((len(met), len({lobby_catalunya.act_id(r["id"]) for r in met})), (4, 3))

    def test_the_same_group_with_and_without_code(self) -> None:
        self.assertEqual([r["key"] for r in self.a.rows[:3]], ["10", "11", "10"])

    def test_public_bodies_and_empty_entries_are_not_interest_groups(self) -> None:
        how = {r["id"]: (r["how"], r["group"]) for r in self.a.rows}
        self.assertEqual(how["racc-5-0"], ("public", False))
        self.assertEqual(how["racc-4"], ("nobody", False))

    def test_natural_persons_are_recognised(self) -> None:
        self.assertTrue(self.a.private_person("12"))
        self.assertFalse(self.a.private_person("10"))
        self.assertFalse(lobby_alias.is_person("Física", "Exemple Serveis SL"))  # a company that ticked the wrong box


class Parsing(unittest.TestCase):
    def test_register_status(self) -> None:
        expected = {"Inscrit": "si", "Alta manual": "si", "En procés d'inscripció": "tramite", "Declaració responsable": "tramite", "No inscrit": "no", "Baixa": "no", "": "nd"}
        self.assertEqual({k: lobby_catalunya.status(k) for k in expected}, expected)

    def test_departments_that_changed_name(self) -> None:
        for name, area in {"Departament d'Agricultura, Ramaderia, Pesca i Alimentació": "agricultura", "Departament d'Acció Climàtica, Alimentació i Agenda Rural": "agricultura", "Departament de Salut": "salud", "Departament d'Educació i Formació Professional": "educacion"}.items():
            self.assertEqual(lobby_catalunya.area(name), area, name)

    def test_topics(self) -> None:
        topics = lambda s: set(lobby_temas.topics(lobby_alias.norm(s)))  # noqa: E731
        self.assertIn("campo", topics("Pesta porcina africana: mesures als escorxadors"))
        self.assertNotIn("sanidad", topics("Sanitat animal i pesta porcina"))
        self.assertIn("sanidad", topics("Hospital comarcal: pla de salut mental"))
        self.assertNotIn("campo", topics("PUOSC 2025-2029"))                    # the plan for town works, not a crop
        self.assertIn("vivienda", topics("Decret llei d'habitatge i lloguer social"))

    def test_what_is_asked(self) -> None:
        asks = lambda s: set(lobby_temas.asks(lobby_alias.norm(s)))  # noqa: E731
        self.assertIn("dinero", asks("Subvencions per a l'any 2025"))
        self.assertIn("normas", asks("Avantprojecte de llei de comerç"))
        self.assertIn("permisos", asks("Llicència ambiental de la planta"))

    def test_subjects_that_say_nothing(self) -> None:
        empty = lambda s, g: lobby_temas.says_nothing(lobby_alias.norm(s), g)  # noqa: E731
        self.assertTrue(empty("Reunió de treball", "Endesa"))
        self.assertTrue(empty("Reunió amb Endesa", "Endesa, SA"))
        self.assertTrue(empty("", "Endesa"))
        self.assertFalse(empty("Reunió sobre el parc eòlic", "Endesa"))

    def test_posts_with_a_new_holder_keep_their_key(self) -> None:
        self.assertEqual(lobby_catalunya.unit_key("Institut d'Estudis de l'Autogovern (IEA)"), lobby_catalunya.unit_key("Institut d'Estudis de l'Autogovern"))
        self.assertEqual(lobby_catalunya.post_key("Directora artística del Teatre Nacional"), lobby_catalunya.post_key("Director artística del Teatre Nacional"))
        self.assertEqual(lobby_catalunya.post_key("Director general"), "")       # it could be any department

    def test_european_spending_bands(self) -> None:
        self.assertEqual([lobby_europa.cost_range(x) for x in ("10 000 - 24 999", "<10 000", "< 10,000", ">= 10 000 000", "", "nan")], [(10000, 24999), (0, 9999), (0, 9999), (10000000, 10000000), None, None])
        self.assertEqual([L.cost(x) for x in ([0, 9999], [100000, 199999], None)], ["Menos de 10.000 €", "100.000 a 199.999 €", "No lo declara"])

    def test_european_names(self) -> None:
        for raw, clean in {"BANCO BILBAO VIZCAYA ARGENTARIA": "Banco Bilbao Vizcaya Argentaria", "Telefonica, S.A.": "Telefónica, S.A.", "Ecologistas en Accion": "Ecologistas en Acción", "ASOCIACION ESPANOLA DE BANCA": "Asociación Española de Banca",
                           "CEOE": "CEOE", "Location Services": "Location Services"}.items():
            self.assertEqual(lobby_europa.tidy(raw), clean)

    def test_the_field_with_a_comma_inside(self) -> None:
        self.assertEqual(lobby_europa.fields("Energy, Economy, finance and the euro, Trade"), ["Energy", "Economy, finance and the euro", "Trade"])

    def test_tax_numbers_of_legal_persons_only(self) -> None:
        self.assertTrue(all(lobby_nif.LEGAL_NIF.match(x) for x in ("A28023430", "G08546665", "Q0875009C")))
        self.assertFalse(any(lobby_nif.LEGAL_NIF.match(x) for x in ("12345678Z", "X1234567L", "K1234567A", "A2802343")))
        rows = [("B00000001", "Exemple SL", 9), ("B00000002", "Exemple SL", 1), ("B00000003", "Dubte SL", 5), ("B00000004", "Dubte SL", 5), ("12345678Z", "Persona Inventada", 9)]
        out = lobby_nif.bridge(rows)
        self.assertEqual(sorted(out.values()), ["B00000001"])                  # 90 % one number: linked; half and half, or a person: not linked

    def test_statistics(self) -> None:
        self.assertEqual(lobby_catalunya.top_share([50, 30, 10, 10], .25), (1, 50.0))
        self.assertEqual(lobby_catalunya.half([50, 30, 10, 10]), 1)
        self.assertAlmostEqual(lobby_catalunya.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(lobby_catalunya.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)

    def test_addresses_are_unique_and_readable(self) -> None:
        out = lobby_catalunya.slug_table([("1", "Col·legi d'Arquitectes, S.A."), ("2", "Collegi d'Arquitectes"), ("3", "Federació de Municipis de Catalunya i de la resta de territoris amb un nom que no s'acaba mai")])
        self.assertEqual(len(set(out.values())), 3)
        self.assertTrue(all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", s) and len(s) <= 67 for s in out.values()))
        self.assertEqual(out["1"], "collegi-d-arquitectes")

    def test_csv_headers_are_plain(self) -> None:
        self.assertEqual(lobby_mapa.column("Coalición Canaria"), "coalicion_canaria")
        for f in CSV.glob("*.csv"):
            head = f.read_text(encoding="utf-8").split("\n", 1)[0].strip().split(",")
            self.assertTrue(all(re.fullmatch(r"[a-z0-9_]+", h) for h in head), f.name)
            self.assertEqual(len(head), len(set(head)), f.name)


# --- totals that must add up ------------------------------------------------------------------------------------------

class Catalonia(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.orgs, cls.t = table("organizaciones-cataluna.csv"), CAT["total"]

    def test_the_rows_are_split_without_remainder(self) -> None:
        t = self.t
        self.assertEqual(t["filas"], t["apuntes"] + t["fuera"])
        self.assertEqual(t["apuntes"], t["con_grupos"] + t["publicos"] + t["sin_grupo"])
        self.assertEqual(t["reuniones_grupos"], t["reuniones_identificadas"] + t["reuniones_sin_identificar"])
        self.assertEqual(sum(t["how"].values()), t["apuntes"])

    def test_organisations_add_up(self) -> None:
        t = self.t
        self.assertEqual(len(self.orgs), t["identificadas"] - t["personas"])
        self.assertEqual(sum(int(r["reuniones"]) for r in self.orgs), t["reuniones_identificadas"] - t["reuniones_personas"])
        for r in self.orgs:
            self.assertEqual(int(r["reuniones"]), sum(int(r[f"reuniones_{y}"]) for y in YEARS), r["organizacion"])
            self.assertLessEqual(int(r["cargos_distintos"]), int(r["reuniones"]))

    def test_years_departments_and_topics_add_up(self) -> None:
        by_year = {y["y"]: y for y in CAT["years"]}
        self.assertEqual(sum(y["reuniones_grupos"] for y in CAT["years"]), self.t["reuniones_grupos"])
        depts = table("departamentos-cataluna.csv")
        for y in YEARS:
            rows = [r for r in depts if r["ano"] == y]
            self.assertEqual(sum(int(r["reuniones_con_grupos"]) for r in rows), by_year[y]["reuniones_grupos"])
            self.assertEqual(sum(int(r["apuntes"]) for r in rows), by_year[y]["apuntes"])
            self.assertEqual(sum(by_year[y]["estado"].values()), by_year[y]["con_grupos"])
        topics = Counter()
        for r in table("temas-cataluna.csv"):
            topics[r["tema"]] += int(r["reuniones"])
        self.assertEqual(topics, Counter({x["tema"]: x["reuniones"] for x in CAT["temas"]["temas"]}))
        tp = CAT["temas"]
        self.assertEqual(tp["con_tema"] + tp["vacias"] + tp["sin_tema"], tp["reuniones"])

    def test_concentration_is_recomputed_from_the_open_file(self) -> None:
        counts = sorted((int(r["reuniones"]) for r in self.orgs), reverse=True)
        k = CAT["concentracion"]
        # The page counts natural persons in the total; the open file does not list them, so the shares differ in tenths.
        self.assertAlmostEqual(100 * sum(counts[:k["n1"]]) / sum(counts), k["s1"], delta=.5)
        self.assertAlmostEqual(100 * sum(counts[:k["n10"]]) / sum(counts), k["s10"], delta=1)

    def test_posts(self) -> None:
        rows = table("cargos-cataluna.csv")
        senior = Counter(r["situacion"] for r in rows if r["tipo"] == "alto cargo")
        self.assertEqual(sum(senior.values()), sum(CAT["cargos"]["alto cargo"].values()))
        self.assertEqual(sum(a["cargos"]["nunca"] for a in CAT["areas"]), CAT["cargos"]["alto cargo"]["nunca"])
        self.assertTrue(all((r["ultimo_apunte"] == "") == (r["situacion"] == "ningún apunte") for r in rows))
        # Named in the page: three bodies without a single entry, and what most of the Health posts are.
        never = [r for r in rows if r["tipo"] == "alto cargo" and r["situacion"] == "ningún apunte"]
        for unit in ("Institut Català de la Salut", "Agència de Residus de Catalunya", "Autoritat del Transport Metropolità"):
            self.assertTrue(any(r["unidad"].startswith(unit) for r in never), unit)
        health = [r for r in never if r["departamento"] == "Departament de Salut"]
        self.assertEqual(len(health), next(a["cargos"]["nunca"] for a in CAT["areas"] if a["id"] == "salud"))
        self.assertGreater(sum(bool(re.search(r"gerent|director", r["cargo"], re.I)) for r in health), .9 * len(health))
        text = (CSV / "cargos-cataluna.csv").read_text(encoding="utf-8").split("\n", 1)[0]
        self.assertNotIn("nombre", text)                                        # posts, not names

    def test_cards_match_the_open_file(self) -> None:
        by = {r["ficha"].strip("/").split("/")[-1]: r for r in self.orgs if r["ficha"]}
        self.assertEqual(len(CARDS), self.t["paginas"])
        self.assertEqual(set(by), {x["slug"] for x in CARDS})
        self.assertEqual([x["reu"] for x in CARDS], sorted((x["reu"] for x in CARDS), reverse=True))
        for x in CARDS:
            r = by[x["slug"]]
            self.assertEqual((int(r["reuniones"]), int(r["cargos_distintos"]), sum(x["y"])), (x["reu"], x["car"], x["reu"]), x["n"])
            self.assertEqual(sum(x["st"]), x["reu"] + x["act"], x["n"])         # register status of every entry, meetings and acts
            self.assertLessEqual(sum(n for _, n in x["a"]), x["reu"])
            self.assertGreaterEqual(x["reu"], 25)
            if x["eur"]:
                self.assertAlmostEqual(sum(a for a, _, _ in x["eur"]), float(r["subvenciones_2023_2025_eur"] or 0), delta=2)
                self.assertAlmostEqual(sum(b for _, b, _ in x["eur"]), float(r["contratos_2023_2025_eur"] or 0), delta=2)
                self.assertTrue(x["nif"])

    def test_money_never_without_a_tax_number(self) -> None:
        for r in self.orgs:
            has = any(r[k] not in ("", "0", "0.0") for k in ("subvenciones_2023_2025_eur", "contratos_2023_2025_eur"))
            self.assertFalse(has and not r["nif"], r["organizacion"])


class Groups(unittest.TestCase):
    """The companies of one group have a tax number each: the parent goes to the meeting and a subsidiary signs the contract."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.big = [r for r in table("organizaciones-cataluna.csv") if int(r["reuniones"]) >= 25 and r["nif"]]
        cls.rows = table("empresas-del-mismo-grupo.csv")

    def test_the_reviewed_lists_agree(self) -> None:
        self.assertFalse(set(lobby_nif.BRANDS) & set(lobby_nif.TWINS))
        self.assertLessEqual(set(lobby_nif.TWINS.values()), set(lobby_nif.BRANDS))
        for n in (*lobby_nif.INNER, *lobby_nif.NICE):
            self.assertRegex(n, lobby_nif.LEGAL_NIF)
        ventures = {r["nif"]: r["union_de_empresas"] for r in self.rows}
        self.assertEqual({ventures[n] for n in lobby_nif.INNER if n in ventures}, {"no"})

    def test_brands_and_joint_ventures(self) -> None:
        names = {"A81948077": "endesa energia s a u", "B00000000": "talleres endesana sl", "U44909547": "ute ibm global services espana s a viewnext s a ley 18 1982", "A28010791": "ibm s a"}
        self.assertEqual(lobby_nif.group("705", names, set()), ["A81948077"])
        self.assertEqual(lobby_nif.group("540", names, {"A28010791"}), ["U44909547"])      # its own number does not count twice
        self.assertEqual(lobby_nif.group("unknown", names, set()), [])
        self.assertTrue(lobby_nif.joint("U44909547", ""))
        self.assertTrue(lobby_nif.joint("A04975934", "ute kyndryl espana sa seidor solutions sl"))
        self.assertFalse(lobby_nif.joint("A81948077", "endesa energia s a u"))

    def test_each_tax_number_counts_once(self) -> None:
        alone = [r["nif"] for r in self.rows if r["union_de_empresas"] == "no"]
        self.assertEqual(len(alone), len(set(alone)))
        self.assertFalse({n for r in self.big for n in r["nif"].split()} & {r["nif"] for r in self.rows})

    def test_sums(self) -> None:
        rest, joint = defaultdict(float), defaultdict(float)
        for r in self.rows:
            (joint if r["union_de_empresas"] == "si" else rest)[r["organizacion"]] += float(r["subvenciones_2023_2025_eur"]) + float(r["contratos_2023_2025_eur"])
        for r in self.big:
            self.assertAlmostEqual(float(r["otras_empresas_del_grupo_2023_2025_eur"] or 0), rest[r["organizacion"]], delta=.5, msg=r["organizacion"])
        for x in CARDS:
            g = x["gr"] or {"y": [0], "ute": 0}
            self.assertAlmostEqual(sum(g["y"]), rest[x["n"]], delta=2, msg=x["n"])
            self.assertAlmostEqual(g["ute"], joint[x["n"]], delta=2, msg=x["n"])

    def test_correlations_are_recomputed_from_the_open_file(self) -> None:
        m = CAT["dinero"]
        met = lambda rs: [sum(int(r[f"reuniones_{y}"]) for y in lobby_catalunya.WINDOW) for r in rs]  # noqa: E731
        own = lambda rs: [float(r["subvenciones_2023_2025_eur"]) + float(r["contratos_2023_2025_eur"]) for r in rs]  # noqa: E731
        whole = lambda rs: [a + float(r["otras_empresas_del_grupo_2023_2025_eur"] or 0) for a, r in zip(own(rs), rs)]  # noqa: E731
        self.assertEqual(len(self.big), m["organizaciones"])
        for rs, x in ((self.big, m), *(([r for r in self.big if r["tipo"] == lobby_alias.TYPES[t]], v) for t, v in m["por_tipo"].items())):
            self.assertAlmostEqual(lobby_catalunya.spearman(met(rs), own(rs)), x["rho_nif"], delta=.006)
            self.assertAlmostEqual(lobby_catalunya.spearman(met(rs), whole(rs)), x["rho"], delta=.006)
        # «débil» for all of them, «fuerte» among the consultancies, and what adding the group changes among companies
        self.assertLess(m["rho"], .35)
        self.assertLess(m["rho_cargos"], .35)
        self.assertGreater(m["por_tipo"]["consultora"]["rho"], .6)
        self.assertGreater(m["por_tipo"]["empresa"]["rho"], 1.5 * m["por_tipo"]["empresa"]["rho_nif"])

    def test_nobody_is_said_to_get_nothing_when_its_group_does(self) -> None:
        by = {r["organizacion"]: r for r in self.big}
        joint = {r["organizacion"] for r in self.rows}
        for name, n, got, _ in CAT["dinero"]["muchas_sin_dinero"]:
            self.assertLess(got, 1000)
            self.assertFalse(name in joint and float(by[name]["otras_empresas_del_grupo_2023_2025_eur"] or 0) >= 1000, name)
        self.assertNotIn("Endesa, S.A.", [x[0] for x in CAT["dinero"]["muchas_sin_dinero"]])


class Brussels(unittest.TestCase):
    def test_countries_and_people(self) -> None:
        countries, orgs = table("paises-en-bruselas.csv"), table("espanolas-en-bruselas.csv")
        self.assertEqual((len(countries), len(orgs)), (27, EU["es"]))
        spain = next(r for r in countries if r["codigo"] == "ES")
        self.assertEqual(int(spain["organizaciones"]), EU["es"])
        for r in countries:
            self.assertAlmostEqual(int(r["organizaciones"]) / int(r["poblacion_2025"]) * 1e6, float(r["organizaciones_por_millon"]), delta=.06, msg=r["pais"])
            self.assertAlmostEqual(int(r["reuniones_comision"]) / int(r["organizaciones"]), float(r["reuniones_por_organizacion"]), delta=.06, msg=r["pais"])
        self.assertEqual(sum(int(r["personas_acreditadas_parlamento"]) for r in orgs), EU["acreditadas"]["personas"])
        self.assertEqual(sum(int(r["reuniones_comision"]) for r in orgs), EU["reuniones"]["pares"])
        named = [r["identificador"] for r in orgs if r["identificador"]]
        self.assertEqual(len(set(named)), len(named))

    def test_types_and_bands(self) -> None:
        self.assertEqual(sum(x["es"] for x in EU["categorias"]), EU["es"])
        self.assertEqual(sum(x["reuniones"] for x in EU["categorias"]), EU["reuniones"]["pares"])
        cost = EU["coste"]
        self.assertEqual(sum(n for *_, n in cost["tramos"]), cost["declaran"])
        self.assertEqual(sum(n for low, high, n in cost["tramos"] if high and high < 50_000), cost["menos_de_50000"])
        self.assertLess(cost["min"], cost["max"])

    def test_freelancers_are_not_named(self) -> None:
        own = [r for r in table("espanolas-en-bruselas.csv") if "cuenta propia" in r["tipo"].lower()]
        self.assertTrue(own)
        self.assertEqual({(r["organizacion"], r["identificador"]) for r in own}, {(lobby_europa.HIDDEN, "")})


class OpacityMap(unittest.TestCase):
    def test_every_administration_once_with_its_proof(self) -> None:
        rows = MAP["administraciones"]
        self.assertEqual(len(rows), 20)
        self.assertEqual(len({a["id"] for a in rows}), 20)
        for a in rows + MAP["otras"]:
            self.assertIn(a["reg"], ("si", "ley", "no"))
            self.assertIn(a["ag"], ("datos", "web", "parcial", "vieja", "no"))
            if a["reg"] != "no":
                self.assertTrue(a["reg_ley"], a["n"])
            for link in [x[1] for x in (a["reg_ley"], a["ag_ley"]) if x] + [a["ag_web"]] + ([a["reg_web"]] if a["reg_web"] else []):
                self.assertTrue(link.startswith("https://"), f"{a['n']}: {link}")
        dt.date.fromisoformat(MAP["revisado"])

    def test_the_summary_is_recounted(self) -> None:
        rows, s = MAP["administraciones"], MAP["resumen"]
        self.assertEqual(dict(Counter(a["reg"] for a in rows)), s["registro"])
        self.assertEqual(dict(Counter(a["ag"] for a in rows)), s["agenda"])
        self.assertEqual(sum(bool(a["ag_ley"]) for a in rows), s["agenda_ley"])
        named = [a for a in rows if a["grupos"] == "si"]
        self.assertEqual([a["n"] for a in named], s["grupos"])
        self.assertEqual(sum(a["pob"] for a in named), s["pob_grupos"])
        self.assertEqual(sum(a["pob"] or 0 for a in rows), s["pob"])

    def test_rates(self) -> None:
        for r in MAP["por_100000"]:
            self.assertAlmostEqual(r["reuniones"] / r["poblacion"] * 1e5, r["tasa"], delta=.06)

    def test_every_tile_has_its_row(self) -> None:
        ids = {a["id"] for a in MAP["administraciones"] + MAP["otras"]}
        self.assertTrue(set(L.TILES) <= ids)
        self.assertTrue({a["id"] for a in MAP["administraciones"]} <= set(L.TILES))
        cells = [(c + i, r) for c, r, w, _ in L.TILES.values() for i in range(w)]
        self.assertEqual(len(cells), len(set(cells)), "two tiles on the same spot")


class StateRegister(unittest.TestCase):
    def test_the_vote_deputy_by_deputy(self) -> None:
        s = MAP["estado"]
        last = s["votos"][-1]
        self.assertEqual([sum(x[i] for x in s["diputados"]) for i in (1, 2, 3)], [last["si"], last["no"], last["abs"]])
        self.assertEqual((last["fecha"], last["si"], last["no"], last["abs"]), ("2026-09-16", 155, 179, 12))
        self.assertTrue(all(sum((v["si"], v["no"], v["abs"])) <= 350 for v in s["votos"]))
        rows = table("votacion-registro-estatal.csv")
        self.assertEqual([(r["fecha"], int(r["a_favor"]), int(r["en_contra"]), int(r["abstenciones"])) for r in rows], [(v["fecha"], v["si"], v["no"], v["abs"]) for v in s["votos"]])

    def test_parties_named_in_the_copy(self) -> None:
        by = {n: v for n, *v in MAP["estado"]["diputados"]}
        known = {n: v for n, v in by.items() if n != "Sin partido asignado"}
        self.assertEqual({n for n, v in known.items() if v[1] == sum(v)}, {"PP", "VOX", "Junts", "UPN"})
        self.assertEqual({n for n, v in known.items() if v[2] == sum(v)}, {"PNV", "Podemos"})
        self.assertEqual(by["Sumar"], [19, 1, 3])
        self.assertEqual(by["Sin partido asignado"], [1, 1, 0])
        # «En dos de ellas se votaba una propuesta de Vox»
        self.assertEqual(sum("Vox" in v["que"] for v in MAP["estado"]["votos"]), 2)

    def test_three_weeks(self) -> None:
        self.assertEqual((dt.date(2026, 9, 18) - dt.date(2026, 8, 27)).days, 22)


# --- pages ------------------------------------------------------------------------------------------------------------

class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ctx = Ctx()
        cls.pages = list(L.pages(cls.ctx))
        cls.by = {p.path: p for p in cls.pages}
        cls.text = {p.path: html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(svg|style|script)\b.*?</\1>", " ", p.body, flags=re.S))) for p in cls.pages}

    def test_paths_titles_descriptions(self) -> None:
        self.assertEqual(len(self.pages), 5 + len(CARDS))
        for what in ("path", "title", "description", "h1"):
            values = [getattr(p, what) for p in self.pages]
            self.assertEqual(len(values), len(set(values)), f"repeated {what}")
            self.assertTrue(all(values))
        for p in self.pages:
            self.assertRegex(p.path, r"^lobbies/([a-z0-9-]+/)*$")
            self.assertLessEqual(len(p.description), 230, p.path)
            self.assertNotIn("sin dato", (p.title + p.description).lower())

    def test_links_and_anchors_exist(self) -> None:
        for p in self.pages:
            ids = set(re.findall(r'\bid="([^"]+)"', p.body))
            for h in re.findall(r'href="([^"]*)"', p.body) + [u for _, u in p.links]:
                if h.startswith("#"):
                    self.assertIn(h[1:], ids, p.path)
                elif h.startswith("/lobbies/enmiendas-calcadas/"):
                    continue        # written by pages/enmiendas.py; build.py checks the link
                elif h.startswith("/lobbies/"):
                    path, _, anchor = h[1:].partition("#")
                    self.assertIn(path, self.by, f"{p.path} -> {h}")
                    if anchor:
                        self.assertIn(f'id="{anchor}"', self.by[path].body, f"{p.path} -> {h}")
                elif h.startswith("/datos/lobbies/"):
                    self.assertTrue((CSV / h.rsplit("/", 1)[1]).is_file(), h)

    def test_words_the_site_does_not_use(self) -> None:
        banned = re.compile(r"\b(gracias a|por culpa de|a cambio de|insights?|ranking|dataset|open data|lobbying|undefined|None|nan)\b")
        for path, text in self.text.items():
            self.assertIsNone(banned.search(text), f"{path}: {banned.search(text)}")
            self.assertNotIn("unión Europea", text, path)
            slip = re.search(r".{0,40}(?:(?<!\.)\.\.(?!\.)|\*\*|\]\(|[‘’“”]).{0,20}", text)
            self.assertIsNone(slip, f"{path}: {slip and slip.group()}")

    def test_every_page_says_what_it_cannot_say_and_links_its_source(self) -> None:
        for p in self.pages:
            if p.path != "lobbies/organizaciones/":
                self.assertIn("Lo que estos datos no pueden decir", self.text[p.path], p.path)
            self.assertIn("https://", p.body)
            self.assertIn("Fuentes", self.text[p.path])

    def test_finder_index(self) -> None:
        index = json.loads(self.ctx.files["lobbies/indice.json"])
        self.assertEqual([x[2] for x in index], [x["slug"] for x in CARDS])

    def test_front_page_items_lead_somewhere(self) -> None:
        items = L.highlight(self.ctx)
        self.assertGreaterEqual(len(items), 3)
        self.assertTrue(all(i["big"] and i["text"] and i["href"].strip("/") + "/" in self.by for i in items))

    def test_figures_written_by_hand(self) -> None:
        """Numbers and proportions in words that the module does not compute."""
        by = {p["codigo"]: p for p in EU["paises"]}
        es, near = by["ES"], (by["FR"], by["DE"])
        hub, cat, eu, state = (self.text[f"lobbies/{x}"] for x in ("", "cataluna/", "bruselas/", "registro-estatal/"))
        # «casi tantas como las francesas o las alemanas, con menos de la mitad de personas con pase y cerca de la mitad de reuniones»
        self.assertTrue(all(.85 < es["por_millon"] / p["por_millon"] < 1 for p in near))
        self.assertTrue(all(es["acreditadas_millon"] < .5 * p["acreditadas_millon"] for p in near))
        self.assertTrue(all(.45 < es["reuniones_por_org"] / p["reuniones_por_org"] < .56 for p in near))
        # «entre 127 y 237 organizaciones por millón» in the three countries left out of the chart
        away = [by[c]["por_millon"] for c in ("BE", "LU", "MT")]
        self.assertEqual((int(min(away)), int(max(away))), (127, 237))
        self.assertIn("entre 127 y 237", eu)
        # «el reparto es casi idéntico»
        k, r = CAT["concentracion"], EU["reuniones"]
        self.assertLess(abs(k["s1"] - r["uno_pct"][1]), 2)
        self.assertLess(abs(k["s10"] - r["diez_pct"][1]), 2)
        # «Empresas y patronales son la mitad de las españolas»
        share = sum(x["es_pct"] for x in EU["categorias"] if x["tipo"] in ("Empresas", "Patronales y asociaciones de empresas"))
        self.assertTrue(47 < share < 53)
        # «una de cada cinco no dice nada útil»
        self.assertTrue(.18 < CAT["temas"]["vacias"] / CAT["temas"]["reuniones"] < .22)
        # «93 de cada 100 etiquetas eran correctas... se nos escapaba uno de cada seis»
        rev = lobby_temas.REVIEW
        self.assertEqual(round(100 * (1 - rev["wrong"] / rev["labels"])), 93)
        self.assertEqual(round((rev["found"] + rev["missed"]) / rev["missed"]), 6)
        self.assertIn("93 de cada 100 etiquetas", cat)
        # «doce empresas con mucho dinero y ninguna reunión publicada»
        self.assertEqual(len(CAT["dinero"]["dinero_sin_reuniones"]), 12)
        self.assertIn("doce empresas", cat)
        # the relation between meetings and money, for all and by type, is one measure: meetings
        m = CAT["dinero"]
        self.assertIn(f"entre reuniones y dinero es débil: {kit.num(m['rho'], 2)}, donde 0 es ninguna y 1, perfecta; con cargos distintos, {kit.num(m['rho_cargos'], 2)}. Cambia por tipos: {kit.num(m['por_tipo']['consultora']['rho'], 2)} entre consultoras", cat)
        self.assertIn(f"{m['sin_dinero']} de las {m['organizaciones']} organizaciones con NIF conocido recibieron menos de 1.000 €", cat)
        # «suele ser el esperable. Hay excepciones: en Interior es el transporte y en Presidencia, la tecnología»
        first = {a["id"]: a["temas"][0][0] for a in CAT["areas"] if a["temas"]}
        self.assertEqual((first["interior"], first["presidencia"], first["salud"], first["educacion"], first["territorio"]), ("transporte", "tecnologia", "sanidad", "educacion", "vivienda"))
        self.assertEqual(set(L.TOPIC), {t["id"] for t in CAT["temas"]["temas"]})
        # the first three are farming groups; Endesa is the first large company
        self.assertEqual([x["slug"].split("-")[0] for x in CARDS[:3]], ["unio", "federacio", "jarc"])
        self.assertEqual(next(x["slug"] for x in CARDS if x["t"] == "empresa"), "endesa")
        # four registers running, four stopped, two regions that name the groups
        self.assertEqual((MAP["resumen"]["registro"]["si"], MAP["resumen"]["registro"]["ley"], len(MAP["resumen"]["grupos"])), (4, 4, 2))
        self.assertEqual({a["n"] for a in MAP["administraciones"] if a["reg"] == "ley"}, {"Navarra", "Asturias", "Aragón", "País Vasco"})
        self.assertIn("2 de 17", hub)
        # 2025: the jump of the Spanish groups is like that of every country
        years, every = {y: a for y, a, _ in r["por_ano"]}, {y: a for y, a, *_ in r["todas_por_ano"]}
        self.assertLess(abs(years["2025"] / every["2025"] - years["2024"] / every["2024"]), .005)
        self.assertIn("179 votos contra 155", hub)
        self.assertIn("15 de los 27", state)
        for x in ("40.000 €", "5.000", "2.000"):
            self.assertIn(x, state)

    def test_money_of_a_group_is_told_apart_from_its_own(self) -> None:
        endesa, x = self.text["lobbies/organizaciones/endesa/"], next(x for x in CARDS if x["slug"] == "endesa")
        self.assertEqual(L.own(x), 0)
        self.assertGreater(L.money(x), 100e6)
        self.assertIn("a su NIF, 0 €", endesa)
        self.assertIn("No constan subvenciones ni contratos nuevos de la Generalitat a su NIF", endesa)
        self.assertIn("Endesa Energía (158,6 millones €)", endesa)
        for p in self.pages:                                   # the sentence about its own number never carries the money of the group
            if (c := next((x for x in CARDS if p.path == f"lobbies/organizaciones/{x['slug']}/"), None)) and L.own(c):
                self.assertIn(f"constan {kit.big_eur(L.own(c))} en subvenciones y contratos de la Generalitat a su NIF", self.text[p.path])
        self.assertEqual((L.short("IBM (International Business Machines, S.A.)"), L.short("PIMEC, Micro, petita i mitjana empresa de Catalunya")), ("IBM", "PIMEC"))
        self.assertEqual([x["n"] for x in CARDS if L.short(x["n"]).count("(") != L.short(x["n"]).count(")")], [])

    def test_short_ranges_of_spending(self) -> None:
        self.assertEqual([L.band(x) for x in ([2000000, 2249999], [900000, 999999], [500000, 599999], [100000, 199999], [10000, 24999])], ["2 a 2,25 M€", "0,9 a 1 M€", "0,5 a 0,6 M€", "100 a 200 mil €", "10 a 25 mil €"])
        self.assertEqual((L.band([10000000, None]), L.band([0, 9999]), L.band(None)), ("10.000.000 € o más", "Menos de 10.000 €", "No lo declara"))

    def test_one_row_per_office(self) -> None:
        for x in CARDS:
            names = [(u.lower(), a) for u, a, _ in x["u"]]
            self.assertEqual(len(names), len(set(names)), x["n"])

    def test_first_organisation_page(self) -> None:
        x = CARDS[0]
        page = self.by[f"lobbies/organizaciones/{x['slug']}/"]
        self.assertIn(kit.num(x["reu"]), page.h1)
        self.assertNotIn("1.ª", page.dek)
        self.assertIn("NIF", self.text[page.path])


class MethodNote(unittest.TestCase):
    NOTE = ROOT / "docs" / "etl" / "sprints" / "INTEGRIDAD-20261223" / "lobbies.md"

    def test_catalogue_entry(self) -> None:
        """The entry proposed for ui/site/radar/catalog.py describes every file and every column, and nothing else."""
        block = re.search(r"```python\n(.*?)```", self.NOTE.read_text(encoding="utf-8"), re.S).group(1)
        entry = ast.literal_eval("[" + block + "]")[0]
        self.assertEqual({f.rsplit("/", 1)[1] for f in entry["files"]}, set(DATA["meta"]["csv"]))
        for path, (_, fields) in entry["files"].items():
            head = (ROOT / "ui" / "site" / "public" / path).read_text(encoding="utf-8").split("\n", 1)[0].strip().split(",")
            families = [k[:-1] for k in fields if k.endswith("*")]
            self.assertEqual([h for h in head if h not in fields and not any(h.startswith(f) for f in families)], [], path)
            self.assertEqual([k for k in fields if not k.endswith("*") and k not in head], [], path)
            # the same rules as tests/test_integridad_datos.py, so the entry can be pasted as it is
            kinds = {h: next(v[0] for k, v in fields.items() if k == h or (k.endswith("*") and h.startswith(k[:-1]))) for h in head}
            fits = {"integer": r"-?\d+", "number": r"-?\d+(\.\d+)?([eE][-+]?\d+)?", "date": r"\d{4}-\d{2}-\d{2}", "boolean": "si|no"}
            for r in table(path.rsplit("/", 1)[1]):
                self.assertEqual([(h, v) for h, v in r.items() if v and kinds[h] in fits and not re.fullmatch(fits[kinds[h]], v)], [], path)

    def test_figures_of_the_note(self) -> None:
        text, t, m = re.sub(r"\s+", " ", self.NOTE.read_text(encoding="utf-8")), CAT["total"], CAT["dinero"]
        how = t["how"]
        for n in (t["filas"], t["registro"], t["reuniones_grupos"], t["citas_grupos"], t["publicos"], how["code"], how["alias"], how["register name"], how["not found"] + how["media"], EU["total"], EU["reuniones"]["filas"],
                  MAP["valenciana"]["actividades"], MAP["madrid_ciudad"]["actos"], m["omitido"]["annulled"], m["omitido"]["framework"], m["omitido"]["several"], m["omitido"]["repeated"], sum(CAT["months"]["2026"][8:11]), sum(CAT["months"]["2025"][8:11])):
            self.assertIn(f"{n:,}", text)
        self.assertIn(f"{m['organizaciones']} of the {t['con_25']}", text)
        self.assertIn(f"rank correlation {m['rho']}", text)
        for t in ("empresa", "consultora"):
            self.assertIn(f"{m['por_tipo'][t]['rho_nif']} to {m['por_tipo'][t]['rho']}", text)
        self.assertIn(f"{round(100 * m['ute']['eur'] / m['ute']['todo'])} % of the contract money", text)
        self.assertIn(f"{CAT['cargos']['alto cargo']['nunca']} senior posts", text)


# --- privacy and size -------------------------------------------------------------------------------------------------

class Hygiene(unittest.TestCase):
    FILES = [*CSV.glob("*.csv"), RADAR / "data" / "lobbies.json", RADAR / "data" / "lobbies_fichas.json"]

    def test_no_contact_data_nor_local_paths(self) -> None:
        bad = {"e-mail": re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}"), "phone": re.compile(r"(?<![\d.,/-])(?:\+34 ?)?[679]\d{2}[ .]?\d{3}[ .]?\d{3}(?![\d.,])"), "local path": re.compile(r"/Users/|/home/|file://"),
               "personal tax number": re.compile(r"(?<![A-Za-z0-9])(\d{8}[A-Z]|[XYZ]\d{7}[A-Z])(?![A-Za-z0-9])")}
        for f in self.FILES:
            if f.name in ("paises-en-bruselas.csv", "reuniones-por-administracion.csv"):
                continue                                                         # populations of nine figures
            text = re.sub(r"\d+\.\d+", "", re.sub(r"https?://[^\s\"',]+", "", f.read_text(encoding="utf-8")))
            for what, pattern in bad.items():
                if what == "phone" and f.suffix == ".json":
                    continue                                                     # amounts in euros look like telephone numbers
                found = pattern.search(text)
                if what == "phone" and found:
                    found = next((m for m in pattern.finditer(text) if not self.amount(text, m)), None)
                self.assertIsNone(found, f"{f.name}: {what}: {found}")

    @staticmethod
    def amount(text: str, m: re.Match) -> bool:
        """A nine-digit cell of its own is an amount in euros or a number of the register, not a telephone."""
        return re.fullmatch(r"\d{9}", m.group()) is not None

    def test_tax_numbers_in_the_open_files(self) -> None:
        for name in ("organizaciones-cataluna.csv", "empresas-del-mismo-grupo.csv", "comunidad-valenciana-organizaciones.csv", "madrid-ciudad-organizaciones.csv"):
            for r in table(name):
                for nif in re.split(r"[;, ]+", r["nif"].strip()):
                    if nif:
                        self.assertRegex(nif, lobby_nif.LEGAL_NIF, f"{name}: {r['organizacion']}")

    def test_sizes(self) -> None:
        for f in self.FILES:
            self.assertLess(f.stat().st_size, (8 if f.suffix == ".csv" else 2) * 1_000_000, f.name)
        for name, (rows, size) in DATA["meta"]["csv"].items():
            self.assertEqual((len(table(name)), (CSV / name).stat().st_size), (rows, size), name)
        self.assertEqual(set(DATA["meta"]["csv"]), {f.name for f in CSV.glob("*.csv")})

    def test_dates(self) -> None:
        seen = defaultdict(int)
        for name in DATA["meta"]["csv"]:
            for r in table(name):
                for k, v in r.items():
                    if v and k in ("primer_apunte", "ultimo_apunte", "fecha_alta", "ultima_reunion", "fecha", "revisado"):
                        dt.date.fromisoformat(v)
                        seen[k] += 1
        self.assertGreater(min(seen.values()), 0)


@unittest.skipUnless((RAW / "manifest.json").exists() and (RAW / "gencat_agenda.csv").exists(), "raw files not on disk")
class Raw(unittest.TestCase):
    def test_quarters_declared_without_contacts(self) -> None:
        with (RAW / "gencat_agenda.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), CAT["total"]["filas"])
        self.assertEqual(sum(r["activitat"].startswith("Sense activitats") and r["data"][:4] >= "2016" for r in rows), CAT["total"]["declaran_nada"])
        self.assertFalse(any(re.search(r"correu|telefon|adre", k) for k in rows[0]))

    def test_the_decree(self) -> None:
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", (RAW / "boe_rdl_21_2026.xml").read_text(encoding="utf-8"))))
        for phrase in ("40.000 euros", "5.000 euros", "tres días hábiles", "dos años"):
            self.assertIn(phrase, text)

    @unittest.skipUnless(find_spec("pypdf"), "pypdf is in .venv-integridad only")
    def test_the_official_collection(self) -> None:
        self.assertEqual(lobby_mapa.official_index(), MAP["codigo_boe"])


if __name__ == "__main__":
    unittest.main()
