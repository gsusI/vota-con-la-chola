"""Unmet-duties section: the published tables, every headline figure recomputed from them, and the pages themselves."""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import json
import os
import re
import statistics as st
import subprocess
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RADAR = ROOT / "ui" / "site" / "radar"
ETL = ROOT / "etl" / "integridad_es"
CSV = ROOT / "ui" / "site" / "public" / "datos" / "deberes"
RAW = ROOT / "etl" / "data" / "raw" / "integridad" / "deberes"
VENV = ROOT / ".venv-integridad" / "bin" / "python"
sys.path[:0] = [str(RADAR), str(ETL)]

import deberes_build as B  # noqa: E402
import deberes_catalog as C  # noqa: E402
import kit  # noqa: E402
from pages import deberes as D  # noqa: E402

DATA = json.loads((RADAR / "data" / "deberes.json").read_text(encoding="utf-8"))
TODAY = dt.date.fromisoformat(DATA["today"])
HUB, DEP, EU, PAY, BUD, INV, TRA, SUR, TEM, BOD = ("", "lista-de-espera-dependencia/", "infracciones-union-europea/", "pago-a-proveedores/", "presupuestos-prorrogados/", "inversion-ejecutada/",
                                                   "transparencia/", "operaciones-mas-de-180-dias/", "temporalidad-empleo-publico/", "organos-con-mandato-caducado/")


def rows(name: str) -> list[dict]:
    with (CSV / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def val(text: str) -> float | None:
    return float(text) if text else None


def es(v: float, d: int = 0) -> str:
    """1234.5 -> '1.234,5', written apart from kit.num on purpose."""
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def visible(page: str) -> str:
    """What a reader sees: no scripts, styles or drawings, one space between blocks."""
    page = re.sub(r"<(script|style|svg)\b[\s\S]*?</\1>", " ", page)
    page = re.sub(r"</?(a|b|strong|em|i|span|abbr)\b[^>]*>", "", page)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page))).strip()


class Tables(unittest.TestCase):
    """The open data: what is published, how big it is and whether it adds up."""

    def test_sizes(self) -> None:
        self.assertLess(sum(p.stat().st_size for p in (RADAR / "data").glob("deberes*.json")), 2_000_000)
        self.assertLess(sum(p.stat().st_size for p in CSV.glob("*")), 8_000_000)

    def test_every_file_and_column_is_explained(self) -> None:
        self.assertEqual({p.name for p in CSV.glob("*")}, set(C.FILES))
        published = json.loads((RADAR / "data" / "deberes-catalogo.json").read_text(encoding="utf-8"))["files"]
        for name, (title, columns) in C.FILES.items():
            with (CSV / name).open(encoding="utf-8", newline="") as fh:
                table = list(csv.reader(fh))
            self.assertEqual(table[0], list(columns), name)
            self.assertEqual({len(r) for r in table}, {len(columns)}, name)
            self.assertEqual(published[f"datos/deberes/{name}"][0], title)

    def test_no_workstation_or_personal_strings(self) -> None:
        files = [*CSV.glob("*"), *(RADAR / "data").glob("deberes*.json"), *ETL.glob("deberes_*.py"), RADAR / "pages" / "deberes.py", ROOT / "docs/etl/sprints/INTEGRIDAD-20261223/deberes.md"]
        for p in files:
            text = p.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"/Users/|/home/|file://|/private/|[\w.]+@[\w-]+\.\w{2,}", text), p.name)

    def test_sources_carry_address_print_and_day(self) -> None:
        src = rows("fuentes.csv")
        self.assertGreater(len(src), 200)
        for r in src:
            self.assertRegex(r["direccion"], r"^https?://\S+$")
            self.assertRegex(r["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(r["descargado"], r"^2026-12-\d\dT")

    @unittest.skipUnless((RAW / "manifest.json").is_file(), "the raw files are not in the repository")
    def test_raw_files_match_their_prints(self) -> None:
        for r in rows("fuentes.csv"):
            self.assertEqual(hashlib.sha256((RAW / r["archivo"]).read_bytes()).hexdigest(), r["sha256"], r["archivo"])

    def test_regions_add_up_to_spain(self) -> None:
        now = {r["comunidad"]: r for r in rows("dependencia-comunidades.csv")}
        spain = now.pop("España")
        self.assertEqual(len(now), 19)
        for k in ("solicitudes", "con_derecho", "con_prestacion", "pendientes_de_grado", "pendientes_de_prestacion", "pendientes_de_grado_6_meses_o_mas", "pendientes_de_prestacion_6_meses_o_mas", "reconocida_sin_cobrar", "poblacion", "solicitudes_nuevas_del_mes"):
            self.assertEqual(sum(int(r[k]) for r in now.values()), int(spain[k]), k)
        waiting, dead = defaultdict(Counter), defaultdict(Counter)
        for r in rows("dependencia-pendientes.csv"):
            for k in ("pendientes_de_grado", "pendientes_de_prestacion"):
                waiting[r["fecha"], k][r["comunidad"] == "España"] += int(r[k])
        for r in rows("dependencia-fallecidos.csv"):
            for k in ("fallecidos_sin_valorar", "fallecidos_con_derecho_sin_prestacion"):
                dead[r["anio"], k][r["comunidad"] == "España"] += int(r[k])
        for t in (waiting, dead):
            self.assertGreater(len(t), 5)
            self.assertEqual([k for k, c in t.items() if c[True] != c[False]], [])

    def test_the_region_table_repeats_each_series(self) -> None:
        cell = defaultdict(dict)
        for r in rows("comunidades-por-deber.csv"):
            cell[r["deber"]][r["comunidad"]] = float(r["valor"])
        self.assertEqual({k: len(v) for k, v in cell.items()}, {"dependencia": 19, "operaciones": 19, "temporalidad": 19, "facturas": 17, "presupuesto": 17, "gasto": 17})
        self.assertEqual(cell["dependencia"], {r["comunidad"]: float(r["dias_hasta_la_prestacion"]) for r in rows("dependencia-comunidades.csv") if r["comunidad"] != "España"})
        self.assertEqual(cell["presupuesto"], {r["comunidad"]: float(r["dias_sin_presupuesto_nuevo"]) for r in rows("presupuestos-comunidades.csv") if r["ejercicio"] == "2026"})
        self.assertEqual(cell["gasto"], {r["comunidad"]: float(r["aumento_porcentaje"]) for r in rows("regla-de-gasto-2025.csv")})
        last = max(r["trimestre"] for r in rows("temporalidad-empleo-publico.csv"))
        self.assertEqual(cell["temporalidad"], {r["comunidad"]: float(r["porcentaje_temporales"]) for r in rows("temporalidad-empleo-publico.csv") if r["trimestre"] == last and r["comunidad"] != "España"})
        pay = defaultdict(list)
        for r in rows("pago-a-proveedores.csv"):
            pay[r["administracion"]].append(val(r["dias_de_pago"]))
        for c, v in cell["facturas"].items():
            self.assertAlmostEqual(v, st.mean(pay[c][-12:]), delta=.051, msg=c)
        for c, v in cell["operaciones"].items():
            self.assertAlmostEqual(v, surgery("2026-06")[c], delta=.051, msg=c)

    def test_delays_are_plain_date_differences(self) -> None:
        day = dt.date.fromisoformat
        for r in rows("organos-renovacion.csv"):
            stop = day(r["renovado"]) if r["renovado"] else TODAY
            self.assertEqual(int(r["dias_de_retraso"]), max(0, (stop - day(r["fin_del_mandato"])).days), r)
            self.assertEqual(r["sigue_caducado"], "si" if not r["renovado"] and int(r["dias_de_retraso"]) else "no", r)
        for r in rows("presupuestos-proyectos.csv"):
            self.assertEqual(r["fecha_limite"], f"{int(r['ejercicio']) - 1}-09-30")
            self.assertEqual(r["dias_tarde"], str((day(r["presentado"]) - day(r["fecha_limite"])).days) if r["presentado"] else "")
        for r in rows("presupuestos-comunidades.csv"):
            start, end = dt.date(int(r["ejercicio"]), 1, 1), min(TODAY, dt.date(int(r["ejercicio"]) + 1, 1, 1))
            want = max(0, (day(r["fecha_de_la_ley"]) - start).days) if r["fecha_de_la_ley"] else (end - start).days
            self.assertLessEqual(abs(int(r["dias_sin_presupuesto_nuevo"]) - want), 1, r)


def surgery(cut: str) -> dict[str, float]:
    """Percentage over six months, weighted by the patients of each operation."""
    w, n = Counter(), Counter()
    for r in rows("operaciones-180-dias.csv"):
        if r["fecha"] == cut:
            for k in (r["comunidad"], "España", r["operacion"]):
                n[k] += int(r["pacientes_en_espera"])
                w[k] += int(r["pacientes_en_espera"]) * (val(r["porcentaje_mas_de_seis_meses"]) or 0) / 100
    return {k: 100 * w[k] / n[k] for k in n} | {"casos": w["España"], "pacientes": n["España"]}


class Copy(unittest.TestCase):
    """Each figure a reader is likely to quote, recomputed from the CSV files and searched for in the built page."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        run = subprocess.run([sys.executable, str(RADAR / "build.py"), "--out", str(cls.out), "--only", "deberes"], capture_output=True, text=True, cwd=ROOT)
        if run.returncode:
            raise AssertionError(run.stdout[-2000:] + run.stderr[-2000:])
        base = cls.out / "deberes-incumplidos"
        cls.html = {("" if p.parent == base else str(p.parent.relative_to(base)) + "/"): p.read_text(encoding="utf-8") for p in base.rglob("index.html")}
        cls.text = {k: visible(v) for k, v in cls.html.items()}
        cls.meta = {k: (html.unescape(re.search(r"<title>(.*?)</title>", v)[1]), html.unescape(re.search(r'<meta name="description" content="([^"]*)"', v)[1])) for k, v in cls.html.items()}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def said(self, page: str, *phrases: str) -> None:
        text = " ".join([*self.meta[page], self.text[page]])
        for p in phrases:
            self.assertIn(p, text, f"/{page}")

    def test_dependency(self) -> None:
        now = {r["comunidad"]: {k: val(v) if k not in ("comunidad", "fecha") else v for k, v in r.items()} for r in rows("dependencia-comunidades.csv")}
        spain = now.pop("España")
        grade, benefit = spain["pendientes_de_grado"], spain["pendientes_de_prestacion"]
        six = spain["pendientes_de_grado_6_meses_o_mas"] + spain["pendientes_de_prestacion_6_meses_o_mas"]
        days = {c: r["dias_hasta_la_prestacion"] for c, r in now.items()}
        order = sorted(days, key=lambda c: -days[c])
        self.assertEqual((order[0], order[1], order[-1]), ("Murcia", "Asturias", "Ceuta"))
        self.said(HUB, es(grade + benefit), f"{es(six)} desde hace seis meses o más")
        self.said(DEP, f"La ayuda a la dependencia tarda {es(spain['dias_hasta_la_prestacion'])} días de media; en Murcia, {es(days['Murcia'])}", f"{es(grade)} sin valorar y {es(benefit)} con derecho y sin prestación asignada",
                  f"De los 19 territorios, {sum(v > 180 for v in days.values())} pasan de 180 días", f"Hay además {es(spain['reconocida_sin_cobrar'])} personas con la prestación ya asignada que todavía no la reciben")
        old = {r["comunidad"]: float(r["dias_hasta_la_prestacion"]) for r in rows("dependencia-dias.csv") if r["fecha"] == "2025-12"}
        self.said(DEP, f"desde diciembre de 2025 la espera ha bajado en {sum(days[c] < old[c] - 1 for c in days)} de 19 territorios", f"en diciembre de 2025 eran {es(old['España'])}")   # a change of a day or less is no change
        dead = {r["anio"]: r for r in rows("dependencia-fallecidos.csv") if r["comunidad"] == "España"}
        a, b = (int(dead["2026"][k]) for k in ("fallecidos_sin_valorar", "fallecidos_con_derecho_sin_prestacion"))
        both = {y: int(r["fallecidos_sin_valorar"]) + int(r["fallecidos_con_derecho_sin_prestacion"]) for y, r in dead.items()}
        self.said(DEP, f"{es(a)} personas sin valorar y {es(b)} con el derecho reconocido", es(a + b), f"En todo 2025 fueron {es(both['2025'])}; en 2024, {es(both['2024'])}")
        line = {r["fecha"]: int(r["pendientes_de_prestacion"]) for r in rows("dependencia-pendientes.csv") if r["comunidad"] == "España"}
        peak = max(line, key=line.get)
        self.assertEqual(peak, "2015-09")
        self.said(DEP, f"frente a {es(line[peak])} en septiembre de 2015", f"la cola pasó de {es(line['2015-06'])} a {es(line[peak])} personas en un trimestre")
        for c, r in now.items():
            page = f"{DEP}{kit.slug(c)}/"
            self.said(page, f"la ayuda a la dependencia tarda {es(days[c])} días de media", f"{es(r['pendientes_de_grado'])} sin valorar y {es(r['pendientes_de_prestacion'])} con derecho y sin prestación")
        # own estimate, said as such: a year of assessments x mean days / 365
        guess = {c: DATA["dependency"]["now"][c]["graded_year"] * DATA["dependency"]["now"][c]["days_grade"] / 365 for c in ("13", "ES")}
        self.said(DEP, *(f"{es(round(v, -2))}" for v in guess.values()), "estimación nuestra")

    def test_european_union(self) -> None:
        states = {r["pais"]: r for r in rows("infracciones-paises.csv")}
        cases = rows("infracciones-espana.csv")
        active = {c: int(r["expedientes_abiertos"]) for c, r in states.items()}
        order = sorted(active, key=lambda c: -active[c])
        self.assertEqual((len(states), order[0], len(cases)), (27, "España", active["España"]))
        old = sum((TODAY - dt.date.fromisoformat(r["abierto"])).days >= 5 * 365.25 for r in cases)
        self.assertEqual(old, int(states["España"]["abiertos_hace_5_anios_o_mas"]))
        self.assertEqual(max(states, key=lambda c: int(states[c]["abiertos_hace_5_anios_o_mas"])), "España")
        late = sum(r["tipo"] == "directiva sin transponer a tiempo" for r in cases)
        self.said(EU, f"España tiene {len(cases)} expedientes abiertos por incumplir normas europeas, más que ningún otro país", f"La media de los 27 es {es(st.mean(active.values()), 1)}", f"el segundo es {order[1]}, con {active[order[1]]}",
                  f"{old} llevan abiertos cinco años o más", f"{late} son directivas que España no ha convertido a tiempo")
        for column in ("fase", "politica", "tipo"):
            self.assertEqual(sum(Counter(r[column] for r in cases).values()), len(cases))
        self.assertEqual(Counter(r["fase"] for r in cases)["sentencia sin cumplir"], int(states["España"]["sentencia_sin_cumplir"]))
        year = {(r["anio"], r["pais"]): int(r["abiertos_a_fin_de_anio"]) for r in rows("infracciones-por-anio.csv")}
        spain = {y: n for (y, c), n in year.items() if c == "España"}
        low = min(spain, key=spain.get)
        self.said(EU, f"España tenía {spain['2005']} expedientes en 2005, bajó a {spain[low]} en {low} y ahora tiene {spain['2026']}")
        mean = {y: st.mean(n for (y2, _), n in year.items() if y2 == y) for y in spain}
        self.assertTrue(all(spain[y] > mean[y] for y in spain))
        self.said(EU, f"la media pasó de {es(mean['2025'], 1)} a {es(mean['2026'], 1)}")

    def test_fines(self) -> None:
        fines = rows("multas-ue.csv")
        lump = sum(int(r["suma_a_tanto_alzado_eur"]) for r in fines)
        proven = sum(val(r["pagado_segun_documento_oficial_eur"]) or int(r["suma_a_tanto_alzado_eur"]) for r in fines)
        self.assertEqual((len(fines), lump, round(proven, 2)), (6, 86_832_000, 154_656_687.35))   # added by hand from the six rulings and the two payment documents
        self.said(EU, "seis sentencias", f"Las sumas fijas son {es(lump / 1e6, 1)} millones", f"{es(proven / 1e6, 1)} millones", "unos 3,1 € por habitante")
        self.assertAlmostEqual(proven / DATA["dependency"]["now"]["ES"]["pop"], 3.1, delta=.05)
        self.said(HUB, f"{sum(1 for r in rows('infracciones-espana.csv'))} expedientes", f"{es(proven / 1e6, 1)} millones de euros en multas")

    def test_recovery_money(self) -> None:
        funds = rows("fondos-europeos.csv")
        for r in funds:
            self.assertEqual(r["situacion"] == "pendiente", not r["resuelto_el"], r)
            if r["resuelto_el"]:
                self.assertEqual(int(r["recortado_eur"]) + int(r["liberado_eur"]), int(r["retenido_eur"]), r)
                self.assertGreater(r["resuelto_el"], r["retenido_el"])
        cut = sum(int(r["recortado_eur"] or 0) for r in funds)
        self.assertEqual((len(funds), cut), (6, 626_615_891 + 197_971_828))
        proven = sum(val(r["pagado_segun_documento_oficial_eur"]) or int(r["suma_a_tanto_alzado_eur"]) for r in rows("multas-ue.csv"))
        self.assertEqual(int(cut / proven), 5)
        text = f"{es(cut / 1e6, 1)} millones"
        self.assertEqual(text, "824,6 millones")
        self.said(EU, f"Fondos europeos: {text} recortados, más de cinco veces las multas documentadas", f"el {es(100 * cut / 79_854_183_024)} % de las ayudas asignadas y unos {es(cut / DATA['dependency']['now']['ES']['pop'])} € por habitante", "No son multas")
        self.said(TEM, "La Comisión Europea ha recortado 626,6 millones de euros a España por esta reforma", "un 40 % de temporales en las comunidades y un 4,7 % en la Administración General del Estado", "el 32,78 % en enero de 2026")
        self.said(HUB, f"{text} de euros de fondos europeos")

    def test_payment(self) -> None:
        pay, months = defaultdict(list), []
        for r in rows("pago-a-proveedores.csv"):
            pay[r["administracion"]].append(val(r["dias_de_pago"]))
            if r["administracion"] == "Seguridad Social":
                months.append(r["mes"])
        regions = {c: v for c, v in pay.items() if c in B.REGIONS.values()}
        self.assertEqual((len(regions), months[0], months[-1], len(months)), (17, "2018-04", "2026-10", 103))
        over = sorted((c for c in regions if regions[c][-1] > 30), key=lambda c: -regions[c][-1])
        late = {c: sum((x or 0) > 30 for x in v) for c, v in regions.items()}
        most, never = max(late, key=late.get), [c for c in late if not late[c]]
        self.assertEqual((len(over), never), (7, ["País Vasco"]))
        self.said(PAY, "Siete comunidades pagan a sus proveedores fuera del plazo legal", f"{over[0]} tarda {es(regions[over[0]][-1])} días", f"{most} ha pagado tarde en {late[most]} de 103 meses; el País Vasco, en ninguno",
                  f"la administración central, en {sum(v > 30 for v in pay['Administración central'])} meses, y las comunidades, en {sum(v > 30 for v in pay['Conjunto de comunidades'])}")
        self.assertFalse(any(v > 30 for v in pay["Seguridad Social"] + pay["Administración central"][-12:]))
        first, now = ({c: st.mean(x for x in v[s] if x is not None) for c, v in regions.items()} for s in (slice(0, 12), slice(-12, None)))
        down, up = (sum(f(now[c] - first[c]) for c in regions) for f in (lambda x: x < -.5, lambda x: x > .5))
        self.assertEqual((down, up), (12, 5))
        self.said(PAY, "Doce comunidades pagan antes que en 2018 y cinco tardan más", f"Castilla y León ha pasado de {es(first['Castilla y León'], 1)} a {es(now['Castilla y León'], 1)} días")

    def test_budgets(self) -> None:
        state = {int(r["ejercicio"]): r for r in rows("presupuestos-estado.csv")}
        whole = [y for y, r in state.items() if r["situacion"] == "prorrogado"]
        self.assertEqual(whole, [1996, 2019, 2020, 2024, 2025, 2026])
        self.said(BUD, "seis años enteros", "1996, 2019, 2020, 2024, 2025 y 2026", "1983, 1990, 2012, 2017 y 2018, entre 178 y 194 días tarde")
        late = [int(r["dias_prorrogado"]) for r in state.values() if r["situacion"] == "tarde"]
        self.assertEqual((len(late), min(late), max(late)), (5, 178, 194))
        drafts = {int(r["ejercicio"]): r for r in rows("presupuestos-proyectos.csv")}
        never = [y for y, r in drafts.items() if not r["presentado"]]
        paused = [y for y, r in drafts.items() if r["situacion_en_la_fecha_limite"]]
        ontime = [y for y in range(2012, 2028) if y not in drafts]
        self.assertEqual((never, paused, ontime), ([2020, 2024, 2025, 2026, 2027], [2012, 2017, 2020, 2024], [2013, 2014, 2015, 2016]))
        self.said(BUD, "De los 16 presupuestos desde 2012, cuatro llegaron a tiempo (2013 a 2016), siete llegaron tarde y cinco no se presentaron: 2020, 2024, 2025, 2026 y 2027", "En cuatro de esos doce casos (2012, 2017, 2020 y 2024) el plazo venció con las Cortes disueltas o con el Gobierno en funciones")
        region = defaultdict(dict)
        for r in rows("presupuestos-comunidades.csv"):
            region[r["comunidad"]][int(r["ejercicio"])] = r
        span = (TODAY - dt.date(2008, 1, 1)).days
        share = {c: 100 * sum(int(r["dias_sin_presupuesto_nuevo"]) for r in t.values()) / span for c, t in region.items()}
        worst, clean = max(share, key=share.get), [c for c in share if not share[c]]
        self.assertEqual((worst, clean), ("Cataluña", ["Canarias"]))
        self.said(BUD, f"Cataluña ha pasado el {es(share[worst])} % de los días desde 2008 con un presupuesto prorrogado; Canarias, ninguno", f"Cataluña no la aprobó en {sum(not r['fecha_de_la_ley'] for r in region[worst].values())} de los 19 años")
        bad = [c for c, t in region.items() if int(t[2026]["dias_sin_presupuesto_nuevo"])]
        still = sorted(c for c in bad if not region[c][2026]["fecha_de_la_ley"])
        self.assertEqual((len(bad), still), (8, ["Aragón", "Castilla y León", "Illes Balears", "Murcia"]))
        self.assertEqual(sum(bool(int(t[2025]["dias_sin_presupuesto_nuevo"])) for t in region.values()), 7)
        self.said(BUD, "ocho comunidades empezaron 2026 sin los suyos", "Aragón, Illes Balears, Castilla y León y Murcia siguen sin aprobarlos")
        self.said(HUB, "8 de 17 empezaron 2026 sin ellos", "Empeora: 7 en 2025")

    def test_investment(self) -> None:
        plan, done, fast, fdone, people = (Counter() for _ in range(5))
        years = {r["periodo"] for r in rows("inversion-estatal.csv") if r["inversion_inicial_eur"] and "s" not in r["periodo"]}
        self.assertEqual(years, {"2015", "2016", "2017", "2018", "2021"})
        for r in rows("inversion-estatal.csv"):
            if r["periodo"] in years:
                for t, k in ((plan, "inversion_inicial_eur"), (done, "inversion_ejecutada_eur"), (fast, "alta_velocidad_inicial_eur"), (fdone, "alta_velocidad_ejecutada_eur"), (people, "poblacion")):
                    t[r["comunidad"]] += int(r[k])
        regions = [c for c in plan if c not in ("Ceuta", "Melilla")]
        rate = {c: 100 * done[c] / plan[c] for c in regions}
        rest = {c: 100 * (done[c] - fdone[c]) / (plan[c] - fast[c]) for c in regions}
        order = sorted(rate, key=lambda c: -rate[c])
        self.assertEqual((order[0], order[-1], min(rest, key=rest.get)), ("Madrid", "País Vasco", "País Vasco"))
        gap, fgap = sum(plan.values()) - sum(done.values()), sum(fast.values()) - sum(fdone.values())
        self.said(INV, f"El Estado invirtió el {es(rate['Madrid'])} % de lo previsto en Madrid y el {es(rate['País Vasco'])} % en el País Vasco", f"De cada 100 € que faltaron por invertir en las comunidades, {es(100 * fgap / gap)} eran de la alta velocidad",
                  f"tenía el {es(100 * sum(fast.values()) / sum(plan.values()))} % de lo previsto y dejó sin invertir {es(fgap / 1e6)} de los {es(gap / 1e6)} millones", f"el dato del País Vasco es el {es(rest['País Vasco'])} %, también el más bajo")
        head = {c: done[c] / people[c] for c in regions}
        self.assertEqual(sorted(head, key=lambda c: -head[c])[:3], ["Castilla y León", "Aragón", "Galicia"])
        self.said(INV, f"En Castilla y León: {es(head['Castilla y León'])} € por habitante y año", f"en Navarra, {es(head['Navarra'])} €")

    def test_transparency(self) -> None:
        t = rows("transparencia-cumplimiento.csv")
        total = {}
        for scope, split in (("estatal", "2023"), ("autonómico y local", "2024")):   # the official files name the region since 2024
            mine = [r for r in t if r["ambito"] == scope and r["anio_de_la_resolucion"] >= "2023"]
            keys = ("cumplida", "no_consta_cumplimiento", "en_los_tribunales")
            whole, joined, parts = ([sum(int(r[k]) for r in mine if (r["organismo"] == "total") == flag and r["anio_de_la_resolucion"] >= y) for k in keys] for flag, y in ((True, "2023"), (True, split), (False, split)))
            self.assertEqual(joined, parts, scope)
            self.assertFalse([r for r in mine if r["organismo"] != "total" and r["anio_de_la_resolucion"] < split], scope)
            total[scope] = (whole[1], sum(whole))
        (a, an), (b, bn) = total.values()
        self.said(TRA, f"No consta que se cumplieran {a + b} resoluciones de transparencia dictadas desde 2023", f"{a} obligaban al Estado y {b}, a comunidades y ayuntamientos", f"El Estado no ha acreditado el {es(100 * a / an)} % de lo que se le ordenó desde 2023; comunidades y ayuntamientos, el {es(100 * b / bn)} %")
        self.said(HUB, str(a + b))
        body = defaultdict(lambda: [0, 0])
        for r in t:
            if r["ambito"] == "estatal" and r["organismo"] not in ("total", "Otros organismos") and r["anio_de_la_resolucion"] >= "2023":
                body[r["organismo"]][0] += int(r["no_consta_cumplimiento"])
                body[r["organismo"]][1] += sum(int(r[k]) for k in ("cumplida", "no_consta_cumplimiento", "en_los_tribunales"))
        top = sorted((m for m, v in body.items() if v[1] >= 40), key=lambda m: -body[m][0] / body[m][1])
        self.said(TRA, f"{top[0]} ({es(100 * body[top[0]][0] / body[top[0]][1])} %) e {top[1]} ({es(100 * body[top[1]][0] / body[top[1]][1])} %) son los ministerios", f"en {body[top[0]][0]} de {body[top[0]][1]} no consta el cumplimiento")
        hush = {r["anio"]: 100 * int(r["reclamaciones_por_silencio"]) / int(r["reclamaciones_con_motivo_anotado"]) for r in rows("transparencia-silencio.csv") if r["ambito"] == "estatal"}
        self.said(TRA, f"El {es(hush['2026'])} % de las reclamaciones contra el Estado resueltas en 2026 fue por no recibir respuesta; en 2015, el {es(hush['2015'])} %")
        self.said(HUB, f"Peor que en 2015 ({es(hush['2015'])} %) y mejor que en 2020 ({es(hush['2020'])} %)")

    def test_surgery(self) -> None:
        now, before = surgery("2026-06"), surgery("2025-06")
        regions = [c for c in now if c in B.REGIONS.values()]
        self.said(SUR, f"Unas {es(round(now['casos'], -2))} personas llevan más de seis meses", f"el {es(now['España'], 1)} % de los pacientes llevaba más de seis meses; un año antes, el {es(before['España'], 1)} %", f"las {es(now['pacientes'])} que esperan",
                  f"el {es(now['prótesis de rodilla'])} % en rodilla y el {es(now['prótesis de cadera'])} % en cadera")
        up, down = (sum(f(round(now[c], 1), round(before[c], 1)) for c in regions) for f in (float.__gt__, float.__lt__))
        self.said(SUR, f"En un año ha subido en {up} territorios y bajado en {down}", f"del {es(min(now[c] for c in regions), 1)} % en Ceuta al {es(max(now[c] for c in regions), 1)} % en Aragón")

    def test_temporary_staff(self) -> None:
        t = defaultdict(dict)
        for r in rows("temporalidad-empleo-publico.csv"):
            t[r["comunidad"]][r["trimestre"]] = float(r["porcentaje_temporales"])
        spain = t.pop("España")
        now, before = ({c: v[q] for c, v in t.items()} for q in ("2026T3", "2021T3"))
        self.said(TEM, f"El {es(spain['2026T3'])} % de los empleados públicos es temporal", f"Desde 2021 ha bajado {es(spain['2021T3'] - spain['2026T3'], 1)} puntos", f"bajó del {es(max(spain.values()))} % en 2022 al {es(spain['2026T3'])} %, pero sigue por encima del {es(min(spain.values()))} % de 2013",
                  f"Ha bajado en {sum(now[c] < before[c] for c in now)} de 19 territorios", f"del {es(min(now.values()), 1)} % en Ceuta al {es(max(now.values()), 1)} % en el País Vasco")
        self.assertEqual((max(spain, key=spain.get)[:4], min(spain, key=spain.get)[:4]), ("2022", "2013"))

    def test_bodies(self) -> None:
        due = [r for r in rows("organos-renovacion.csv") if "2000-01-01" <= r["fin_del_mandato"] <= TODAY.isoformat()]
        days = [int(r["dias_de_retraso"]) for r in due]
        self.assertEqual((len(due), min(days) > 0), (28, True))
        open_ = {r["organo"]: r["dias_de_retraso"] for r in due if r["sigue_caducado"] == "si"}
        self.assertEqual(set(open_), {"Defensor del Pueblo", "Tribunal Constitucional: elegidos por el Senado"})
        self.said(BOD, "Ninguno de los 28 relevos en cinco órganos del Estado desde 2000 llegó a tiempo", f"El del Poder Judicial tardó {es(max(days))} días", f"la mitad tardó {es(st.median(days))} días o más", f"hace {open_['Tribunal Constitucional: elegidos por el Senado']} días", "Once renovaciones han tardado más de un año")
        self.assertEqual(sum(d > 365 for d in days), 11)
        govs = DATA["budgets"]["governments"]
        who = Counter(next(g["president"].split()[-1] for g in govs if g["start"] <= r["fin_del_mandato"] and (not g["end"] or r["fin_del_mandato"] < g["end"])) for r in due)
        self.assertEqual(who, {"Sánchez": 9, "Zapatero": 7, "Aznar": 6, "Rajoy": 6})
        self.said(BOD, "9 acabaron con Sánchez, 7 con Zapatero, 6 con Aznar y 6 con Rajoy en el Gobierno")

    def test_hub(self) -> None:
        past, cells = Counter(), Counter()
        for r in rows("comunidades-por-deber.csv"):
            cells[r["comunidad"]] += 1
            past[r["comunidad"]] += float(r["valor"]) > float(r["limite"])
        full = [c for c in cells if cells[c] == 6]
        self.assertEqual((len(full), sorted(c for c in full if past[c] == 6), min(full, key=lambda c: past[c]), past["La Rioja"]), (17, ["Illes Balears", "Murcia"], "La Rioja", 2))
        self.assertTrue(all(past[c] for c in full))
        self.said(HUB, "Illes Balears y Murcia pasan de los seis límites; ninguna comunidad está dentro de todos", "La Rioja es la que menos supera: dos")
        rule = {r["comunidad"]: float(r["aumento_porcentaje"]) for r in rows("regla-de-gasto-2025.csv")}
        self.assertEqual([c for c, v in rule.items() if v <= 3.2], ["La Rioja"])
        self.said(HUB, "16 de 17 comunidades lo superaron", "La regla de gasto: una de 17 la cumplió en 2025")

    # --- the pages as such ---------------------------------------------------------------------------------------

    def test_every_page_has_its_own_head(self) -> None:
        self.assertEqual(len(self.html), 29)
        titles, descriptions = zip(*self.meta.values())
        heads = [visible(re.search(r"<h1[^>]*>(.*?)</h1>", v, re.S)[1]) for v in self.html.values()]
        for group in (titles, descriptions, heads):
            self.assertEqual(len(set(group)), 29)
        self.assertEqual([t for t in titles if len(t) > 70], [])
        self.assertEqual([d for d in descriptions if not 90 <= len(d) <= 160], [])
        self.assertTrue(all(v.count("<h1") == 1 for v in self.html.values()))

    def test_links_and_anchors_resolve(self) -> None:
        for page, source in self.html.items():
            for href in set(re.findall(r'href="([^"]+)"', source)):
                href = html.unescape(href)
                path, _, anchor = href.partition("#")
                if path.startswith("/datos/deberes/"):
                    self.assertTrue((CSV / path.rsplit("/", 1)[1]).is_file(), f"{page}: {href}")
                elif path.startswith("/deberes-incumplidos/") or (anchor and not path):
                    target = self.html.get(path.removeprefix("/deberes-incumplidos/") if path else page)
                    self.assertIsNotNone(target, f"{page}: {href}")
                    self.assertTrue(not anchor or f'id="{anchor}"' in target, f"{page}: {href}")
                elif path.startswith("/visualizaciones/"):
                    self.assertTrue((ROOT / "ui/site/app" / path.strip("/")).is_dir(), f"{page}: {href}")
                elif path.startswith("http"):
                    self.assertTrue(path.startswith("https://") or "publications.europa.eu" in path, f"{page}: {href}")

    def test_every_gazette_link_was_checked(self) -> None:
        """A law or act the copy links to is either one whose wording the build verifies or a row of the open data."""
        known = set(DATA["laws"]) | set(B.ACTS) | set(re.findall(r"BOE-A-\d+-\d+", "".join(p.read_text(encoding="utf-8") for p in CSV.glob("*.csv"))))
        for page, source in self.html.items():
            self.assertEqual(set(re.findall(r"BOE-A-\d{4}-\d+", source)) - known, set(), page)
        fetched = (ETL / "deberes_fetch.py").read_text(encoding="utf-8")
        self.assertEqual([i for i in [*B.ACTS, *DATA["laws"]] if i not in fetched], [])

    def test_tables_are_rectangular(self) -> None:
        for page, source in self.html.items():
            for tab in re.findall(r"<table.*?</table>", source, re.S):
                widths = {len(re.findall(r"<t[hd][ >]", r)) for r in re.findall(r"<tr>(.*?)</tr>", tab, re.S)}
                self.assertEqual(len(widths), 1, f"{page}: {visible(tab)[:90]}")

    def test_axes_start_at_zero(self) -> None:
        drawn = 0
        for page, source in self.html.items():
            for svg in re.findall(r'<svg class="[wp]".*?</svg>', source, re.S):
                ticks = [t.strip() for t in re.findall(r'<text class="tk"[^>]*text-anchor="end">([^<]*)<', svg)]
                self.assertRegex(ticks[0], r"^0(?:\D|$)", page)
                drawn += 1
        self.assertGreater(drawn, 80)

    def test_plain_spanish(self) -> None:
        """No English words, assistants, leftovers of the code or numbers with a decimal point in what a reader sees."""
        english = r"(?i)\b(?:the|and|with|data|dataset|ranking|gap|score|dashboard|insight|link|update|report|open data)\b"
        machine = r"\b(?:IA|AI|GPT|ChatGPT|Claude|inteligencia artificial|modelo de lenguaje)\b"
        code = r"<\w|</|href=|\bNone\b|\bnan\b|undefined|\{|\}|\*\*|\]\(|TODO|  | [,;.] "
        for page, source in self.html.items():
            text = visible(re.sub(r'<span lang="en">.*?</span>', " ", source))
            for pattern in (english, machine, code, r"(?<![\d.,/])\d+\.\d{1,2}(?![\d.])", r"\b(?:gracias a|por culpa de|se dobló)\b", r"\b(?:de|a) el (?!País)", r"\by [Ii](?!e)"):
                found = re.search(pattern, text)
                self.assertIsNone(found, f"{page}: …{text[max(0, found.start() - 60):found.end() + 40]}…" if found else "")

    def test_home_highlights(self) -> None:
        class Ctx:
            data = staticmethod(lambda name: json.loads((RADAR / "data" / name).read_text(encoding="utf-8")))
            public = staticmethod(lambda rel: ROOT / "ui" / "site" / "public" / rel)
        found = D.highlight(Ctx)
        self.assertGreaterEqual(len(found), 3)
        for h in found:
            self.assertIn(h["href"].removeprefix("/deberes-incumplidos/"), self.html)
            self.assertTrue(h["big"] and h["text"].endswith("."))
            self.assertIn(h["big"], self.text[h["href"].removeprefix("/deberes-incumplidos/")])


class Helpers(unittest.TestCase):
    def test_terms_in_months(self) -> None:
        self.assertEqual(D.legal("2026-12-23", 3), "23 de marzo de 2027")
        self.assertEqual(D.legal("2026-11-30", 3), "28 de febrero de 2027")   # no 30 February
        self.assertEqual(D.legal("2027-12-31", 2), "29 de febrero de 2028")

    def test_text_helpers(self) -> None:
        self.assertEqual(D.readable("devuelto el 13-02-2019, revisado 2026-11-11"), "devuelto el 13 de febrero de 2019, revisado 11 de noviembre de 2026")
        self.assertEqual(D.short("2018-03"), "mar. 2018")
        self.assertEqual((D.signed(10, 12, kit.num), D.signed(12, 10, kit.num), D.signed(10, 10.2, kit.num)), ("+2", "−2", "0"))
        self.assertEqual([D.chart_name(b) for b in ("Tribunal Constitucional: elegidos por el Senado", "Consejo de RTVE: elegidos en 2006", "Consejo de RTVE", "Defensor del Pueblo")],
                         ["Constitucional (Senado)", "RTVE (elegidos en 2006)", "RTVE", "Defensor del Pueblo"])
        self.assertEqual((D.in_("País Vasco"), D.of_("País Vasco"), D.of_("Murcia")), ("el País Vasco", "del País Vasco", "de Murcia"))

    def test_official_spellings(self) -> None:
        for text, code in (("Asturias (Principado de)", "03"), ("PRINCIPADO DE ASTURIAS", "03"), ("Balears, Illes", "04"), ("C. Valenciana", "10"), ("Castilla - La Mancha", "08"), ("CASTILLA Y LEÓN", "07"), ("Euskadi", "16"), ("Ceuta y Melilla", "CM"), ("Total", None)):
            self.assertEqual(B.region(text), code, text)
        self.assertEqual((B.spanish("1.234,5"), B.spanish("-"), B.number(True), B.number(float("nan"))), (1234.5, None, None, None))


@unittest.skipUnless(os.environ.get("DEBERES_REBUILD") and VENV.is_file() and (RAW / "manifest.json").is_file(), "slow (half a minute): DEBERES_REBUILD=1 with the raw files on disk")
class Rebuild(unittest.TestCase):
    def test_same_raw_files_give_the_same_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); import deberes_build as b; t = pathlib.Path(sys.argv[2]); b.ROOT = t; b.OUT = t / 'deberes.json'; b.CSV = t / 'csv'; b.CSV.mkdir(); b.main()")
            run = subprocess.run([str(VENV), "-W", "ignore", "-c", code, str(ETL), tmp], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout[-1500:] + run.stderr[-1500:])
            for p in [*CSV.glob("*.csv"), RADAR / "data" / "deberes.json", RADAR / "data" / "deberes-catalogo.json"]:
                again = Path(tmp) / ("csv" if p.suffix == ".csv" else "") / p.name
                self.assertEqual(again.read_bytes(), p.read_bytes(), p.name)


if __name__ == "__main__":
    unittest.main()
