"""Builds the deep page of one town, Galapagar (Madrid): official series, its 13 census areas, accounts, votes and contracts.

    .venv-integridad/bin/python etl/integridad_es/galapagar_build.py            # writes everything, in seconds
    .venv-integridad/bin/python etl/integridad_es/galapagar_build.py --report   # only prints the main figures

Reads etl/data/raw/integridad/galapagar/ (galapagar_fetch.py), the contracts and grants databases of their own slices, the
open municipal table and the hand-checked lists next to this file (galapagar_*.csv, each row with its official link).
Writes ui/site/radar/data/galapagar.json, ui/site/radar/data/galapagar-catalogo.json and ui/site/public/datos/galapagar/*.csv.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import statistics as st
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/galapagar"
DERIVED = ROOT / "etl/data/derived/integridad"
OPEN = ROOT / "ui/site/public/datos"
OUT = ROOT / "ui/site/radar/data/galapagar.json"
HERE = Path(__file__).resolve().parent
INE, CM, NAME, NIF = "28061", "0611", "Galapagar", "P2806100J"
RETRIEVED, UPDATED = "2026-12-30", "2026-12-31"                                  # last download; last change of the open files
con = duckdb.connect()


def rows(sql: str, *args) -> list[tuple]:
    return con.execute(sql, list(args)).fetchall()


def cm(dataset: str, sql: str, *args) -> list[tuple]:
    """Query over one regional dataset, seen as `v`; every column is text and values use a decimal point."""
    con.execute(f"create or replace view v as select * from read_csv('{RAW}/cm/{dataset}.csv', delim=';', header=true, all_varchar=true, ignore_errors=true)")
    return rows(sql, *args)


def value(text: str | None) -> float | int | None:
    """'1550.0' -> 1550; '18.101' never reaches here (INE files go through `spanish`)."""
    if text is None or text.strip() in ("", "-", ".", ".."):
        return None
    v = float(text)
    return int(v) if v.is_integer() else v


def spanish(text: str | None) -> float | None:
    """INE number: '18.101' -> 18101, '59,9' -> 59.9."""
    if text is None or text.strip() in ("", ".", ".."):
        return None
    v = float(text.replace(".", "").replace(",", "."))
    return int(v) if v.is_integer() else v


def seq(dataset: str, column: str, label: str, code: str = CM, extra: str = "") -> list[list]:
    """[[year, value]] of one measure of the town."""
    got = cm(dataset, f"select cast(\"Año\" as int), Valor from v where \"Código territorio\"=? and trim(\"{column}\")=? {extra} order by 1", code, label)
    return [[y, value(v)] for y, v in got if value(v) is not None]


# ------------------------------------------------------------------------------------------------------------- series

def series() -> dict:
    out = {}
    pop = cm("padron_por_sexo", 'select cast("Año" as int), sum(cast(Valor as double)) from v where "Código territorio"=? and Sexo in (\'Hombres\',\'Mujeres\') group by 1 order by 1', CM)
    out["poblacion"] = [[y, int(v)] for y, v in pop]
    out["afiliados_residentes"] = seq("afiliados_por_residencia_y_rama", "Rama de actividad", "Total")
    out["empleos"] = seq("afiliados_por_ubicacion_y_rama", "Rama de actividad", "Total")
    got = cm("paro_registrado_sexo_municipio", "select cast(\"Año\" as int), Periodo, Valor from v where Municipio=? and Sexo='Total' and Indicador='Serie' order by 1,2", NAME)
    out["paro_mes"] = [[f"{y}-{p[1:]}", int(float(v))] for y, p, v in got]
    out["paro_noviembre"] = [[int(k[:4]), v] for k, v in out["paro_mes"] if k.endswith("-11")]
    out["precio_m2"] = [[f"{y}-{p}", float(v)] for y, p, v in cm("valor_tasado_vivienda_municipio_antiguedad", "select \"Año\", Periodo, Valor from v where Territorio=? and \"Antigüedad\"='Más de 5 años' and Indicador='Serie' order by 1,2", NAME)]
    out["ipv"] = [[f"{y}-{p}", float(v)] for y, p, v in cm("ipvcm_base_2025_municipio", "select \"Año\", Periodo, Valor from v where Territorio=? and Indicador='Serie' and Periodo is not null and Periodo<>'' order by 1,2", NAME)]
    kinds = cm("transacciones_vivienda_nueva_usada_municipio", "select \"Año\", Periodo, Tipo, Valor from v where Territorio=? and Indicador='Serie' and Periodo like 'T%' order by 1,2,3", NAME)
    out["compraventas"] = [[f"{y}-{p}", k, int(float(v))] for y, p, k, v in kinds]
    out["compraventas_total"] = [[f"{y}-{p}", int(float(v))] for y, p, v in cm("transacciones_inmobiliarias_municipio", "select \"Año\", Periodo, Valor from v where Territorio=? and \"Tipología\"='Vivienda libre' and Indicador='Serie' and Periodo like 'T%' order by 1,2", NAME)]
    out["alquiler_mes"] = seq("alquiler_medio_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000", "Tipo de vivienda", "Viviendas habituales")
    out["alquiler_m2"] = seq("alquiler_metro_cuadrado_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000", "Tipo de vivienda", "Viviendas habituales")
    out["ibi_tipo_region"] = seq("ibi", "Medida", "Tipo gravamen (porcentaje)", extra="and Naturaleza='Urbana'")
    out["vehiculos"] = seq("parque_vehiculos_por_tipo", "Tipo", "Total")
    out["agua_habitante"] = [r for r in seq("volumen_agua_facturado", "Medida", "Per cápita") if r[1]]           # a zero is a year without data
    out["renta_irpf"] = [[y, round(1000 * v)] for y, v in seq("irpf_base_imponible_total", "Medida", "Por declaración")]   # published in thousand euros
    general = "and \"Régimen\"='Régimen general'"                                                                   # a school year is named by the year it ends
    for key, kind in (("alumnos", "Total"), ("alumnos_publica", "Público"), ("alumnos_privada", "Privado")):
        out[key] = seq("alumnos_no_universitarios_por_tipo_y_regimen", "Tipo", kind, extra=general)
    out["alumnos_clase"], out["alumnos_profesor"] = seq("501127", "Territorio", NAME), seq("501125", "Territorio", NAME)
    out["biblioteca_visitas"], out["biblioteca_prestamos"] = seq("1928360", "Territorio", NAME), [r for r in seq("bibliotecas_publicas_prestamos_por_tipo", "Tipo", "Total") if r[1]]
    out["saldo_migratorio"] = [[y, d, int(float(v))] for y, d, v in cm("saldo_migratorio_por_destino_y_sexo", "select cast(\"Año\" as int), Destino, Valor from v where \"Código territorio\"=? and Sexo='Total' order by 1,2", CM)]
    return out


# ------------------------------------------------------------------------------------------------- towns of its size

def peers() -> list[dict]:
    """The towns of the region between 20,001 and 50,000 people (2026), with what every one of them publishes the same way."""
    with (OPEN / "municipios/municipios.csv").open(encoding="utf-8") as fh:
        found = [r for r in csv.DictReader(fh) if r["provincia"] == "Madrid" and 20001 <= int(float(r["habitantes_2026"] or 0)) <= 50000]
    region = {n: (c, int(v)) for c, n, v in cm("padron_por_sexo", "select \"Código territorio\", Territorio, sum(cast(Valor as double)) from v where \"Año\"='2025' and Sexo in ('Hombres','Mujeres') and \"Tipo territorio\"='Municipios' group by 1,2")}
    out = []
    for r in sorted(found, key=lambda r: -int(float(r["habitantes_2026"]))):
        code, pop25 = region[r["municipio"]]
        out.append({"ine": r["ine"], "cm": code, "municipio": r["municipio"], "url": "/municipios/" + r["ruta"] + "/", "pop": int(float(r["habitantes_2026"])), "pop25": pop25, "partido": r["partido"],
                    "deuda": float(r["deuda_2025"]), "dias": float(r["dias_pago"]) if r["dias_pago"] else None, "sueldo24": float(r["sueldo_alcaldia_2024"]) if r["sueldo_alcaldia_2024"] else None})
    return out


CRIME = {"total": "Total hechos conocidos de infracciones penales", "ciber": "Hechos conocidos de cibercriminalidad (infracciones penales cometidas en/por medio ciber)",
         "casas": "Hechos conocidos de robos con fuerza en domicilios de tipología penal", "violencia": "Hechos conocidos de robos con violencia e intimidación de tipología penal",
         "hurtos": "Hechos conocidos de hurtos de tipología penal", "vehiculos": "Hechos conocidos de sustracción de vehículos de tipología penal", "drogas": "Hechos conocidos de tráfico de drogas de tipología penal",
         "sexual": "Hechos conocidos de delitos contra la libertad e indemnidad sexual de tipología penal", "lesiones": "Hechos conocidos de delitos graves y menos graves de lesiones y riña tumultaria de tipología penal",
         "homicidios": "Hechos conocidos de homicidios dolosos y asesinatos consumados de tipología penal"}


def crime() -> dict:
    """Offences known to the police: the town since the first year, and every regional town above 20,000 people as a yearly mean per 1,000 inhabitants of the last three years."""
    got = cm("hechos_conocidos_penales_por_tipologia_municipios_mayores_20000_por_municipio", "select cast(\"Año\" as int), Concepto, Municipio, Valor from v")
    by = defaultdict(dict)
    for y, c, m, v in got:
        for k, label in CRIME.items():
            if c == f"{label} en {m}":
                by[(m, k)][y] = int(float(v)) if v not in (None, "", "-") else None
    pop = {(n, y): int(v) for n, y, v in cm("padron_por_sexo", "select Territorio, cast(\"Año\" as int), sum(cast(Valor as double)) from v where Sexo in ('Hombres','Mujeres') and \"Tipo territorio\"='Municipios' group by 1,2")}
    pop |= {("Rozas de Madrid", y): v for (n, y), v in pop.items() if n.startswith("Rozas de Madrid")}
    town = {k: sorted(by[(NAME, k)].items()) for k in CRIME}
    last = max(by[(NAME, "total")])
    span = range(last - 2, last + 1)
    table = []
    for m in sorted({m for m, _ in by}):
        row = {"municipio": "Las Rozas de Madrid" if m == "Rozas de Madrid" else m, "pop": pop.get((m, last))}   # the table drops the article
        for k in CRIME:
            years = [y for y in span if by[(NAME, k)].get(y) is not None]                  # computer crime is counted apart since 2024
            n = [by[(m, k)].get(y) for y in years]
            row[k] = round(1000 * sum(n) / sum(pop[(m, y)] for y in years), 2) if None not in n and all((m, y) in pop for y in years) else None
        table.append(row)
    rank = {}
    for k in CRIME:
        full = sorted((r[k] for r in table if r[k] is not None), reverse=True)
        mine = next(r[k] for r in table if r["municipio"] == NAME)
        rank[k] = {"media": mine, "puesto": 1 + sum(v > mine for v in full), "de": len(full), "mediana": round(st.median(full), 2)}
    return {"year": last, "desde": last - 2, "town": town, "pop": [[y, pop[(NAME, y)]] for y, _ in town["total"]], "towns": table, "puesto": rank}


# ------------------------------------------------------------------------------------------------------ its 13 areas

AREAS = {"01": ("El Pocillo y Bellavista", "norte del casco"), "02": ("Centro: plaza de la Constitución", "La Tenería y José Tomás"), "03": ("El Pinar, Fuente de la Teja y El Reno", "Monte Agua, Monte Inés, Monte Susana y El Tomillar"),
         "04": ("Centro: el Caño y las Procesiones", "calles de Colmenarejo, El Escorial y La Palomera"), "05": ("El Encinar, San Alberto y Vista Nevada", "Quinta del Praderón y El Congosto"), "06": ("La Navata: Las Columnas", "Cercado del Arroyo y calles de Goya y Aconcagua"),
         "07": ("La Navata: el Molino y Riomonte", "calles del Alcotán, El Greco y Las Luces"), "08": ("Parquelagos", "y Monte Peregrinos"), "09": ("Colonia España y El Guijo", ""), "10": ("Navatornera, Navasola y El Chaparral", "Navamonjas y el este de Fuente de la Teja"),
         "11": ("Centro: Alfonso X, Cantos y Concejo", "calles de Colón y del Monasterio"), "12": ("Roncesvalles, Los Ranchos y Las Cuestas", "Navaespino, Jacinto Benavente y parte de la Dehesa Nueva"), "13": ("Navalonguilla, Montemarra y Peña Grande", "El Gasco, El Chopo y parte de la Dehesa Nueva")}
ADRH = {"31097": {"renta_persona": "Renta neta media por persona", "renta_hogar": "Renta neta media por hogar", "mediana_uc": "Mediana de la renta por unidad de consumo"},
        "31105": {"edad": "Edad media de la población", "menores": "Porcentaje de población menor de 18 años", "mayores": "Porcentaje de población de 65 y más años", "hogar": "Tamaño medio del hogar",
                  "solos": "Porcentaje de hogares unipersonales", "habitantes": "Población", "espanoles": "Porcentaje de población española"},
        "31098": {"salarios": "Fuente de ingreso: salario", "pensiones": "Fuente de ingreso: pensiones", "paro": "Fuente de ingreso: prestaciones por desempleo", "otras_prestaciones": "Fuente de ingreso: otras prestaciones", "otros": "Fuente de ingreso: otros ingresos"},
        "37727": {"gini": "Índice de Gini", "p80p20": "Distribución de la renta P80/P20"}}


def adrh() -> tuple[dict, dict]:
    """INE income atlas: {area: {measure: value of the last year}}, {measure: [[year, value]] of the whole town}."""
    areas, town, last = defaultdict(dict), defaultdict(list), 0
    for table, names in ADRH.items():
        label = {v: k for k, v in names.items()}
        with (RAW / f"ine/adrh_{table}.csv").open(encoding="utf-8-sig") as fh:
            for r in csv.reader(fh, delimiter=";"):
                if not r[0].startswith(INE) or r[3].strip() not in label:
                    continue
                key, y, v = label[r[3].strip()], int(r[4]), spanish(r[5])
                last = max(last, y)
                if r[2].strip():
                    areas[r[2].split()[0][-3:].lstrip("0").zfill(2)].setdefault(key, {})[y] = v
                elif not r[1].strip():
                    town[key].append([y, v])
    return {a: {k: v.get(last) for k, v in m.items()} | {"antes": m["renta_hogar"].get(2015)} for a, m in areas.items()}, {k: sorted(v) for k, v in town.items()} | {"year": last}


def shapes() -> dict[str, list[list[tuple[float, float]]]]:
    """Outline of each census area of the town (INE map, ETRS89 UTM 30N, metres), read without a GIS library."""
    folder = next((RAW / "ine/secc").glob("*/SECC_CE_*.shp")).parent
    base = next(folder.glob("SECC_CE_*.shp")).with_suffix("")
    dbf = base.with_suffix(".dbf").read_bytes()
    n, head, size = struct.unpack("<IHH", dbf[4:12])
    want = {i: dbf[head + i * size + 11:head + i * size + 21].decode()[-2:] for i in range(n) if dbf[head + i * size + 1:head + i * size + 11].startswith(INE.encode())}
    want = {i: dbf[head + i * size + 1:head + i * size + 11].decode()[-2:] for i in want}
    shx, out = base.with_suffix(".shx").read_bytes(), {}
    with base.with_suffix(".shp").open("rb") as fh:
        for i, code in want.items():
            offset, length = struct.unpack(">ii", shx[100 + 8 * i:108 + 8 * i])
            fh.seek(offset * 2 + 8)
            rec = fh.read(length * 2)
            parts, points = struct.unpack("<ii", rec[36:44])
            starts = [*struct.unpack(f"<{parts}i", rec[44:44 + 4 * parts]), points]
            at = 44 + 4 * parts
            xy = [struct.unpack("<dd", rec[at + 16 * k:at + 16 * k + 16]) for k in range(points)]
            out[code] = [xy[a:b] for a, b in zip(starts, starts[1:])]
    return out


def thin(line: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas-Peucker: keeps the shape within `tol` metres."""
    if len(line) < 3:
        return line
    (x1, y1), (x2, y2) = line[0], line[-1]
    d = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    far, k = 0.0, 0
    for i, (x, y) in enumerate(line[1:-1], 1):
        off = abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / d if d else ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
        if off > far:
            far, k = off, i
    return thin(line[:k + 1], tol)[:-1] + thin(line[k:], tol) if far > tol else [line[0], line[-1]]


def ring_area(r: list[tuple[float, float]]) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2


def middle(r: list[tuple[float, float]]) -> tuple[float, float]:
    """Point inside the area for its number: the middle of the widest horizontal cut, among cuts near the centre of mass."""
    ys = sorted(y for _, y in r)
    lo, hi = ys[0], ys[-1]
    best = (0.0, r[0])
    for k in range(20, 81, 4):
        y = lo + (hi - lo) * k / 100
        xs = sorted(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(r, r[1:] + r[:1]) if (a[1] > y) != (b[1] > y))
        for a, b in zip(xs[::2], xs[1::2]):
            w = (b - a) * (1 - abs(k - 50) / 120)
            if w > best[0]:
                best = (w, ((a + b) / 2, y))
    return best[1]


def areas() -> tuple[list[dict], dict, dict]:
    data, town = adrh()
    geo = shapes()
    every = [p for rings in geo.values() for r in rings for p in r]
    x0, x1, y0, y1 = min(p[0] for p in every), max(p[0] for p in every), min(p[1] for p in every), max(p[1] for p in every)
    k = 1000 / (x1 - x0)
    to = lambda p: (round((p[0] - x0) * k, 1), round((y1 - p[1]) * k, 1))  # noqa: E731
    out = []
    for code, (name, detail) in AREAS.items():
        rings = [thin(r, 9.0) for r in geo[code]]
        big = max(geo[code], key=lambda r: abs(ring_area(r)))
        path = "".join("M" + "L".join(f"{x:g} {y:g}" for x, y in map(to, r)) + "Z" for r in rings if len(r) > 3)
        cx, cy = to(middle(big))
        out.append({"id": code, "nombre": name, "detalle": detail, "km2": round(sum(abs(ring_area(r)) for r in geo[code]) / 1e6, 2), "path": path, "cx": cx, "cy": cy, **data[code]})
    return out, town, {"w": 1000, "h": round((y1 - y0) * k, 1), "km": round(k * 1000, 1)}


# ----------------------------------------------------------------------------------------------------------- accounts

POLICIES = {"social": ("23", "Servicios sociales"), "cultura": ("33", "Cultura"), "deporte": ("34", "Deporte"), "educacion": ("32", "Educación"), "policia": ("132", "Policía local"), "basuras": ("162", "Recogida y tratamiento de basuras"),
            "limpieza": ("163", "Limpieza viaria"), "parques": ("171", "Parques y jardines"), "gobierno": ("912", "Órganos de gobierno"), "administracion": ("920", "Administración general"), "fiestas": ("338", "Fiestas populares"),
            "vias": ("153", "Vías públicas"), "alumbrado": ("165", "Alumbrado público"), "deuda": ("0", "Deuda pública")}
CHAPTERS_OUT = {"1": "Personal", "2": "Compras y servicios", "3": "Intereses", "4": "Ayudas y transferencias", "5": "Contingencia", "6": "Inversiones", "7": "Transferencias de capital", "8": "Activos financieros", "9": "Devolución de deuda"}
CHAPTERS_IN = {"1": "Impuestos directos", "2": "Impuestos indirectos", "3": "Tasas y otros ingresos", "4": "Transferencias corrientes", "5": "Ingresos patrimoniales", "6": "Venta de inversiones", "7": "Transferencias de capital", "8": "Activos financieros", "9": "Préstamos"}


def accounts(year: int, codes: list[str]) -> dict:
    """What the town spent and collected in one year, by chapter, and spending per head by policy next to towns of its size (Hacienda, CONPREL)."""
    r = f"{RAW}/conprel/x{year}/"
    con.execute(f"create or replace table inv as select trim(codente) cod, trim(nombreente) n, try_cast(rtrim(poblacion,'.') as int) pop, id from read_csv('{r}tb_inventario.csv', all_varchar=true) where trim(codente) like '%AA000'")
    con.execute(f"create or replace table fn as select id, trim(cdcta) cta, trim(cdfgr) f, sum(try_cast(importe as double)) v from read_csv('{r}tb_funcional_cons.csv', all_varchar=true) group by 1,2,3")
    con.execute(f"create or replace table ec as select id, trim(tipreig) side, trim(cdcta) cta, try_cast(imported as double) plan, try_cast(importer as double) done, try_cast(importel as double) cash from read_csv('{r}tb_economica_cons.csv', all_varchar=true)")
    me = rows("select id from inv where cod=?", f"{INE}AA000")[0][0]
    chapters = {side: {c: [round(a or 0, 2), round(b or 0, 2), round(d or 0, 2)] for c, a, b, d in rows("select cta, sum(plan), sum(done), sum(cash) from ec where id=? and side=? and length(cta)=1 group by 1 order by 1", me, side)} for side in ("G", "I")}
    detail = {c: round(v or 0, 2) for c, v in rows("select cta, sum(done) from ec where id=? and side='I' and length(cta)=2 group by 1 order by 1", me)}
    band = rows("select count(*) from inv where pop between 20001 and 50000 and id in (select id from fn)")[0][0]
    policy = {}
    for key, (code, _) in POLICIES.items():
        got = {c: pc for c, pc in rows("select cod, coalesce(sum(v) filter (where f=? and length(cta)=1), 0) / pop from inv join fn using (id) where pop between 20001 and 50000 group by cod, pop", code)}
        mine = got[f"{INE}AA000"]
        near = {c[:5]: round(v, 1) for c, v in got.items() if c[:5] in codes}
        policy[key] = {"hab": round(mine, 1), "mediana": round(st.median(got.values()), 1), "puesto": 1 + sum(v < mine for v in got.values()), "cerca": near}
    chapters_near = {}
    for key, side, wanted in (("tributos", "I", ("1", "2", "3")), ("inversion", "G", ("6",)), ("gasto", "G", tuple("123456789"))):
        got = rows(f"select cod, sum(done) / pop from inv join ec using (id) where side=? and cta in ({','.join('?' * len(wanted))}) and pop between 20001 and 50000 group by cod, pop", side, *wanted)
        chapters_near[key] = {c[:5]: round(v, 1) for c, v in got if c[:5] in codes}
    rem = rows(f"select * exclude (id) from read_csv('{r}tb_remanente.csv', all_varchar=true) where id=?", me)
    late = {c: (v, 100 * v / total) for c, v, total in rows(f"""with m as (select id, coalesce(sum(try_cast(importe as double)) filter (where trim(cdrmte)='04'), 0) v from read_csv('{r}tb_remanente.csv', all_varchar=true) group by id),
        g as (select id, sum(done) total from ec where side='G' and length(cta)=1 and cta between '1' and '7' group by id) select cod, v, total from inv join m using (id) join g using (id) where pop between 20001 and 50000 and total > 0""")}
    mine = late[f"{INE}AA000"]
    unbooked = {"euros": round(mine[0], 2), "pct": round(mine[1], 2), "mediana": round(st.median(p for _, p in late.values()), 2), "puesto": 1 + sum(p > mine[1] for _, p in late.values()), "municipios": len(late)}
    return {"year": year, "pop": rows("select pop from inv where id=?", me)[0][0], "gastos": chapters["G"], "ingresos": chapters["I"], "ingresos_detalle": detail, "politicas": policy, "cerca": chapters_near, "municipios": band, "remanente": [str(x) for x in rem[0]] if rem else None, "sin_apuntar": unbooked}


def history() -> dict:
    """Spending and income settled each year, in thousand euros (regional statistics institute, from Hacienda)."""
    out = {}
    for side, dataset in (("gastos", "presu_liq_gastos"), ("ingresos", "presu_liq_ingresos")):
        found = defaultdict(dict)
        for y, k, v in cm(dataset, 'select cast("Año" as int), Tipo, Valor from v where "Código territorio"=? order by 1', CM):
            found[k][y] = value(v)
        out[side] = {k: sorted(v.items()) for k, v in found.items()}
    return out


COMPARE = [("renta", "Renta neta por persona", "€ al año", "2024", "INE, Atlas de distribución de renta"),
           ("empleos", "Empleos dentro del municipio", "por 1.000 habitantes", "2025", "Comunidad de Madrid, afiliados por ubicación"),
           ("paro", "Personas en paro registrado", "por 1.000 habitantes", "nov. 2026", "Comunidad de Madrid, paro registrado"),
           ("alquiler", "Alquiler de la vivienda habitual", "€ por m² al mes", "2024", "Comunidad de Madrid, con datos de la Agencia Tributaria"),
           ("delitos", "Infracciones penales conocidas", "al año por 1.000 habitantes", "2023-2025", "Ministerio del Interior, vía Comunidad de Madrid"),
           ("casas", "Robos con fuerza en casas", "al año por 1.000 habitantes", "2023-2025", "Ministerio del Interior, vía Comunidad de Madrid"),
           ("ibi", "Recibos del IBI urbano", "€ por habitante", "2025", "Comunidad de Madrid, con datos del Catastro"),
           ("tributos", "Impuestos y tasas municipales", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("social", "Gasto en servicios sociales", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("cultura", "Gasto en cultura", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("deporte", "Gasto en deporte", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("policia", "Gasto en policía local", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("limpieza", "Gasto en basuras y limpieza de calles", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("aparato", "Gasto en administración y órganos de gobierno", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("inversion", "Inversión ejecutada", "€ por habitante", "2025", "Ministerio de Hacienda, liquidación del presupuesto"),
           ("clase", "Alumnos por clase en colegios e institutos", "alumnos", "curso 2024-25", "Comunidad de Madrid, Consejería de Educación"),
           ("visitas", "Visitas a la biblioteca pública", "por habitante", "2025", "Comunidad de Madrid, Estadística de Bibliotecas"),
           ("prestamos", "Préstamos de la biblioteca pública", "por habitante", "2025", "Comunidad de Madrid, Estadística de Bibliotecas"),
           ("dias", "Días que tarda en pagar a proveedores", "días", "3.er trimestre de 2026", "Ministerio de Hacienda, periodo medio de pago"),
           ("deuda", "Deuda con bancos", "€ por habitante", "31-12-2025", "Ministerio de Hacienda, deuda viva")]


def compare(towns: list[dict], offences: dict, money: dict) -> list[dict]:
    """The same 20 measures for the 13 towns of the region with 20,001 to 50,000 people: value of each one, median and position."""
    codes = "('" + "','".join(t["cm"] for t in towns) + "')"
    by_cm = lambda dataset, sql: {c: value(v) for c, v in cm(dataset, f'select "Código territorio", Valor from v where "Código territorio" in {codes} and {sql}') if value(v) is not None}  # noqa: E731
    renta = {}
    with (RAW / "ine/adrh_31097.csv").open(encoding="utf-8-sig") as fh:
        for r in csv.reader(fh, delimiter=";"):
            if not r[1].strip() and not r[2].strip() and r[3].strip() == ADRH["31097"]["renta_persona"] and r[4] == "2024":
                renta[r[0][:5]] = spanish(r[5])
    jobs = by_cm("afiliados_por_ubicacion_y_rama", "\"Año\"='2025' and \"Rama de actividad\"='Total'")
    rent = by_cm("alquiler_metro_cuadrado_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000", "\"Año\"='2024' and \"Tipo de vivienda\"='Viviendas habituales'")
    ibi = by_cm("ibi", "\"Año\"='2025' and Naturaleza='Urbana' and Medida like 'Cuota%'")
    pupils, visits, loans = by_cm("501127", "\"Año\"='2025'"), by_cm("1928360", "\"Año\"='2025'"), by_cm("bibliotecas_publicas_prestamos_por_tipo", "\"Año\"='2025' and Tipo='Total'")
    fold = lambda n: re.sub(r"\bdel?\b", "", n.lower()).split()  # noqa: E731 - this dataset writes "Paracuellos del Jarama" and "Mejorada del campo"
    paro = {" ".join(fold(m)): float(v) for m, v in cm("paro_registrado_sexo_municipio", "select Municipio, Valor from v where \"Año\"='2026' and Periodo='M11' and Sexo='Total' and Indicador='Serie'")}
    crime_ = {r["municipio"]: r for r in offences["towns"]}
    spent = lambda key, ine: money["politicas"][key]["cerca"].get(ine)  # noqa: E731
    both = lambda a, b: None if a is None or b is None else round(a + b, 1)  # noqa: E731
    out = []
    for key, label, unit, when, source in COMPARE:
        vals = {}
        for t in towns:
            i, c, n = t["ine"], t["cm"], t["municipio"]
            v = {"renta": lambda: renta.get(i), "empleos": lambda: round(1000 * jobs[c] / t["pop25"], 1), "paro": lambda: round(1000 * paro[" ".join(fold(n))] / t["pop"], 1), "alquiler": lambda: rent.get(c),
                 "delitos": lambda: crime_[n]["total"], "casas": lambda: crime_[n]["casas"], "ibi": lambda: round(ibi[c] / t["pop25"], 1), "tributos": lambda: money["cerca"]["tributos"].get(i), "inversion": lambda: money["cerca"]["inversion"].get(i),
                 "limpieza": lambda: both(spent("basuras", i), spent("limpieza", i)), "aparato": lambda: both(spent("administracion", i), spent("gobierno", i)), "dias": lambda: t["dias"], "clase": lambda: pupils.get(c), "visitas": lambda: round(visits[c] / t["pop25"], 2), "prestamos": lambda: round(loans[c] / t["pop25"], 2), "deuda": lambda: round(t["deuda"] / t["pop"], 1)}.get(key, lambda: spent(key, i))()  # noqa: B023
            if v is not None:
                vals[i] = v
        mine = vals[INE]
        out.append({"id": key, "nombre": label, "unidad": unit, "cuando": when, "fuente": source, "valor": mine, "mediana": round(st.median(vals.values()), 2 if max(vals.values()) < 10 else 1), "puesto": 1 + sum(v > mine for v in vals.values()), "de": len(vals), "valores": vals})
    return out


# ---------------------------------------------------------------------------------------------------------- elections

GENERAL_2026 = {"electores": 26087, "votantes": 21885, "validos": 21735, "blanco": 260,          # provisional count of 29 November 2026
                "votos": {"PP": 8593, "PSOE": 4948, "Vox": 4140, "Frente Amplio": 2676, "Se Acabó la Fiesta": 369, "D21": 227, "Podemos": 220, "PACMA": 93, "FO": 65}}
BLOCS = {"PP": "PP", "PSOE": "PSOE", "Vox": "Vox", "Ciudadanos": "Ciudadanos", "CS": "Ciudadanos", "Ciudadanos (C's)": "Ciudadanos"}
LEFT = ("IU", "PODEMOS", "Podemos", "MÁS PAÍS - EQUO", "Más Madrid", "SUMAR", "Sumar", "Frente Amplio", "Izquierda")


def bloc(name: str) -> str:
    return BLOCS.get(name) or ("Izquierda" if name in LEFT else "Resto")


def elections() -> dict:
    """{kind: [{year, electores, votantes, validos, votos: {bloc: votes}}]}; the local lists come from galapagar_locales.csv, checked against the regional totals."""
    out = {}
    for kind, base in (("generales", "elecciones_congreso"), ("autonomicas", "elecciones_asamblea"), ("europeas", "elecciones_parlamento_europeo"), ("municipales", "elecciones_locales")):
        total = defaultdict(dict)
        for y, k, v in cm(base, 'select cast("Año" as int), Medida, Valor from v where "Código territorio"=?', CM):
            total[y][k] = value(v)
        votes = defaultdict(Counter)
        if kind == "municipales":
            for r in curated("locales"):
                votes[int(r["anio"])][r["familia"] if r["familia"] in ("PP", "PSOE", "Vox", "Ciudadanos", "Izquierda") else "Resto"] += int(r["votos"])
        else:
            for y, k, v in cm(base + "_votos_por_candidaturas", 'select cast("Año" as int), Candidatura, Valor from v where "Código territorio"=?', CM):
                votes[y][bloc(k.removeprefix("Votos ").strip())] += value(v) or 0
        rows_ = []
        for y in sorted(total):
            t = total[y]
            if abs(sum(votes[y].values()) - t["Votos a candidaturas"]) > 0.002 * t["Votos a candidaturas"]:     # the regional table of 2015 is 24 votes off
                raise SystemExit(f"{kind} {y}: {sum(votes[y].values())} votes by list, {t['Votos a candidaturas']} in the official total")
            rows_.append({"year": y, "electores": t["Electores"], "votantes": t["Votantes"], "validos": t["Votos válidos"], "votos": dict(votes[y])})
        out[kind] = rows_
    g = GENERAL_2026
    c = Counter()
    for k, v in g["votos"].items():
        c[bloc(k)] += v
    c["Resto"] += g["validos"] - g["blanco"] - sum(g["votos"].values())
    out["generales"].append({"year": 2026, "electores": g["electores"], "votantes": g["votantes"], "validos": g["validos"], "votos": dict(c), "provisional": True})
    for r in out["generales"]:                                                # the regional table calls 2020 the election of 10 November 2019
        r["label"] = {2019: "abr. 2019", 2020: "nov. 2019"}.get(r["year"], str(r["year"]))
    con.execute(f"create or replace view v as select * from read_csv('{RAW}/cm/asamblea_2023_mesa.csv', delim=';', header=true, all_varchar=true, ignore_errors=true)")
    cols = [c[0] for c in con.execute("describe v").fetchall()]
    names = {"PP": "PP", "PSOE": "PSOE", "VOX": "Vox", "PODEMOS-IU-AV": "Podemos-IU"}
    more = next(c for c in cols if c.startswith("MM"))
    areas_ = defaultdict(Counter)
    for r in con.execute("select * from v where try_cast(cod_muni as int) = 61").fetchall():
        r = dict(zip(cols, r))
        a = areas_[r["Seccion"].strip().zfill(2)]
        for k, n in {**names, more: "Más Madrid"}.items():
            a[n] += int(r[k])
        a["votos"] += int(r["Votos_total"])
        a["censo"] += int(spanish(r["Electores"] or r["Censo"]))
    out["zonas_2023"] = {k: dict(v) for k, v in sorted(areas_.items())}
    return out


# ------------------------------------------------------------------------------------------------ schools and health centre

SCHOOL = {"CP INF-PRI": "Colegio de infantil y primaria", "IES": "Instituto", "EEI": "Escuela infantil", "EIPR": "Escuela infantil", "CEPA": "Educación de personas adultas", "E MUN.MUSICA": "Escuela de música",
          "CPR INF-PRI-SEC": "Colegio de infantil, primaria y secundaria", "CPR PRI": "Colegio de primaria", "CPR EE": "Educación especial", "CPR FPE": "Formación profesional"}
ORDER = list(SCHOOL)
ACCENTS = {"Kairos": "Kairós", "Cascaron": "Cascarón", "Don Pimpon": "Don Pimpón", "Escuela Artaban": "Escuela Artabán", "Tech Fp Parque": "Tech FP Parque", "La Oreja Verde": "La Oreja Verde", "Galapagar": "Escuela municipal de música"}
LEVELS = ("Educación Infantil", "Educación Primaria", "Educación Secundaria Obligatoria (ESO)", "Bachillerato", "Ciclos de formación profesional básica", "Ciclos formativos", "Educación especial")
LEVEL_NAME = {"Educación Secundaria Obligatoria (ESO)": "Educación Secundaria Obligatoria", "Ciclos de formación profesional básica": "Formación Profesional básica", "Ciclos formativos": "Formación Profesional: grado medio y superior"}


def schools() -> tuple[list[dict], list[dict]]:
    """Centres open today in the regional register (their owners are not copied: some are private persons) and pupils by stage in the last year."""
    got = cm("centros_educativos", """select CODIGO, CENTRO, TIPO_ABRV, TITULARIDAD, trim(coalesce(CDTPVIA, '') || ' ' || coalesce(DOMICILIO, '') || ' ' || coalesce(NMVIAL, '')), CDPOSTAL, WEB
                                       from v where MUNICIPIO='Galapagar' and "SITUACIÓN"='ALTA'""")
    out = []
    for code, name, kind, owner, street, post, web in got:
        plain = re.sub(r"\b(De|La|Las|El|Los)\b", lambda m: m[0].lower(), name.title()).strip()
        plain = plain[:1].upper() + plain[1:]
        plain = ACCENTS.get(plain, ACCENTS.get(plain.replace("ó", "o"), plain))
        street = street.replace("CALLE ", "calle ").replace("CTRA de Escorial", "carretera de El Escorial").replace("CTRA de ", "carretera de ")
        out.append({"codigo": code, "nombre": plain, "tipo": SCHOOL[kind], "titularidad": {"PÚBLICO": "público", "PRIVADO": "privado", "PRIVADO CONCERTADO": "concertado"}[owner], "direccion": street, "codigo_postal": post,
                    "web": ("http://" + web if web and not web.startswith("http") else web) or None, "_": (owner != "PÚBLICO", owner == "PRIVADO", ORDER.index(kind), name)})
    out.sort(key=lambda r: r.pop("_"))
    year = cm("alumnos_no_universitarios_general_por_tipo_y_ensenanza", 'select max("Año") from v')[0][0]
    count = {(k.strip(), kind): int(v) for k, kind, v in cm("alumnos_no_universitarios_general_por_tipo_y_ensenanza", "select Enseñanza, Tipo, Valor from v where \"Código territorio\"=? and \"Año\"=?", CM, year) if value(v) is not None}
    whole = int(cm("alumnos_no_universitarios_por_tipo_y_regimen", "select Valor from v where \"Código territorio\"=? and \"Año\"=? and Tipo='Total' and \"Régimen\"='Régimen general'", CM, year)[0][0])
    if (parts := sum(count.get((k, kind), 0) for k in LEVELS for kind in ("Público", "Privado"))) != whole:
        raise SystemExit(f"pupils {year}: the stages add {parts}, the total is {whole}")
    return out, [{"curso": f"{int(year) - 1}-{year[2:]}", "ensenanza": LEVEL_NAME.get(k, k), "publica": count.get((k, "Público"), 0), "privada_o_concertada": count.get((k, "Privado"), 0)} for k in LEVELS]


RESULTS = "https://observatorioresultados.sanidadmadrid.org/AtencionPrimariaResultados.aspx"
HEALTH = {  # key: (name, unit, pattern of the indicator, first year measured the same way)
    "cita": ("Satisfacción con la facilidad para conseguir cita con el médico de familia o pediatra", "% de pacientes encuestados", r"facilidad para conseguir cita", 2014),
    "satisfaccion": ("Satisfacción global con la atención recibida", "% de pacientes encuestados", r"^Satisfacci.n global", 2014),
    "medicina": ("Pacientes al día por profesional de medicina de familia", "personas", r"asistencial ajustada[ /]+Medicina", 2018),
    "enfermeria": ("Pacientes al día por profesional de enfermería", "personas", r"asistencial ajustada[ /]+Enfermer", 2018),
    "pediatria": ("Pacientes al día por profesional de pediatría", "personas", r"asistencial ajustada[ /]+Pediatr", 2018),
    "reclamaciones": ("Índice de reclamaciones", "por 10.000 consultas", r"^.ndice de reclamaciones", 2016)}   # 2015 came without its decimal point
AGES = (r"0\D+2 a", r"3\D+6 a", r"7\D+13 a", r"14\D+64 a", r"65 a")


def health() -> dict:
    """The health centre of the town, which also serves Colmenarejo: each year against the whole region, and its place among all the centres in the last one."""
    def load(y: int) -> list[list[str]]:
        raw = (RAW / f"salud/resultados_ap_{y}.csv").read_bytes()
        if raw[:2] == b"\xff\xfe":
            return list(csv.reader(raw.decode("utf-16").splitlines(), delimiter="\t"))
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        return list(csv.reader(text.splitlines(), delimiter=";"))

    def number(text: str) -> float | None:
        text = re.sub(r"[%*\s€]", "", text)
        return spanish(text) if re.fullmatch(r"[\d.,]+", text) else None

    years = sorted(int(f.stem[-4:]) for f in (RAW / "salud").glob("resultados_ap_*.csv"))
    out = {"year": years[-1], "series": {k: [] for k in HEALTH}, "asignada": [], "puesto": {}}
    for y in years:
        found = [r for r in load(y) if len(r) >= 5]
        mine = [r for r in found if re.search(rf"\b{NAME}\b", r[2])]
        whole = [number(r[3]) for r in mine if re.search(r"asignada total", r[1])]
        parts = [next((number(r[3]) for r in mine if "asignada" in r[1] and re.search(a, r[1]) and "75" not in r[1]), None) for a in AGES]
        if y != 2021 and whole and whole[0] != sum(parts):                              # the 2021 file repeats the figure of 7 to 13 in the 14 to 64 row
            raise SystemExit(f"health centre {y}: ages {sum(parts)}, total {whole[0]}")
        out["asignada"].append([y, int(whole[0] if whole else sum(parts))])
        for k, (_, _, pattern, since) in HEALTH.items():
            rows_ = [r for r in found if re.search(pattern, r[1])]
            own = [r for r in rows_ if r in mine]
            if y >= since and own and number(own[0][3]) is not None:
                out["series"][k].append([y, number(own[0][3]), number(own[0][4])])
            if y == years[-1]:
                every = [v for r in rows_ if (v := number(r[3])) is not None]
                v = number(own[0][3])
                out["puesto"][k] = {"valor": v, "region": number(own[0][4]), "mediana": round(st.median(every), 2), "puesto": 1 + sum(x > v for x in every), "de": len(every)}
        if y == years[-1]:
            size = defaultdict(float)
            for r in found:
                if "asignada" in r[1] and "75" not in r[1] and "total" not in r[1]:
                    size[r[2]] += number(r[3]) or 0
            v = out["asignada"][-1][1]
            out["puesto"]["asignada"] = {"valor": v, "mediana": st.median(size.values()), "puesto": 1 + sum(x > v for x in size.values()), "de": len(size)}
    return out


def curated(name: str) -> list[dict]:
    with (HERE / f"galapagar_{name}.csv").open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------------------------------------------------- contracts

PROCEDURE = {"1": "abierto", "2": "restringido", "3": "negociado sin publicidad", "9": "abierto simplificado", "12": "sistema dinámico"}
PRIVATE = re.compile(r"^(\d{7,8}[A-Z]|[XYZ]\d{7}[A-Z])$")
BIDS = ("1", "2", "4", "5", "9", "13")
KIND = {"1": "suministro", "2": "servicio", "3": "obra", "7": "especial", "8": "privado", "22": "concesión de un servicio", "50": "concesión de un espacio municipal"}


def contracts() -> tuple[list[dict], list[dict], str]:
    """Awarded lots and tenders without a winner yet. Private persons are not named, nor the partners of a joint property.
    The platform gives some amounts wrong (a discount, one year, with VAT): galapagar_importes.csv carries the right one and why."""
    sys.path.insert(0, str(ROOT))
    from etl.integridad_es.contracts_publish import company  # noqa: PLC0415 - same spelling as the rest of the contract pages
    db = duckdb.connect(str(DERIVED / "contratos.duckdb"), read_only=True)
    names, fixes = {r["expediente"]: r for r in curated("contratos")}, {(r["expediente"], r["lote"]): r for r in curated("importes")}
    known = json.loads((ROOT / "ui/site/radar/data/contratos/nombres.json").read_text(encoding="utf-8"))["s"]
    got = db.execute("""select t.folder_id, l.lot_id, t.title, l.winner, l.wnif, l.awarded, l.money, l.offers, l.budget, l.proc, l.sys, t.kind, t.link
                        from tenders t join lots l using (entry_id) where t.bnif = ? order by l.money desc nulls last, 1, 2""", [NIF]).fetchall()
    out = []
    for folder, lot, title, winner, nif, day, money, offers, budget, proc, sys_, kind, url in got:
        if folder not in names:
            raise SystemExit(f"contract without a plain name: {folder} {title}")
        nif = (nif or "").strip().upper()
        if PRIVATE.match(nif):
            who, nif = "un particular", ""
        elif nif.startswith("E") or re.search(r"(?i)\bC\.?\s?B\.?$", winner or ""):
            who, nif = "una comunidad de bienes", ""
        else:
            who = known[nif][0] if nif in known else company(winner)
            nif = nif if re.match(r"^[A-Z]\d{7}[0-9A-Z]$", nif) else ""
        euros, fix = round(float(money or 0), 2), fixes.pop((folder.strip("."), lot or ""), None)
        if fix and euros != float(fix["registrado"] or 0):
            raise SystemExit(f"the platform changed the amount of {folder} {lot or ''}: {euros}; review galapagar_importes.csv")
        if not fix and euros < 100:
            raise SystemExit(f"this amount cannot be right: {folder} {lot or ''} {euros}")
        out.append({"expediente": folder.strip("."), "lote": lot or "", "tipo": KIND[kind], "nombre": names[folder]["nombre"], "tema": names[folder]["tema"], "empresa": who, "nif": nif, "ficha": known[nif][1] if nif in known else None, "fecha": day.isoformat(),
                    "euros": float(fix["euros"]) if fix else euros, "en_la_plataforma": euros or None if fix else None, "nota": fix["nota"] if fix else "", "ofertas": offers, "presupuesto": round(float(budget), 2) if budget else None, "procedimiento": PROCEDURE.get(proc, "otro"), "compite": proc in BIDS and sys_ == "0" and bool(offers),
                    "titulo": re.sub(r"\s+", " ", title).strip(), "enlace": url})
    if fixes:
        raise SystemExit(f"corrected amounts without a contract: {sorted(fixes)}")
    out.sort(key=lambda r: (-r["euros"], r["expediente"], r["lote"]))
    wait = db.execute("""select folder_id, title, est, called, deadline, status, link from tenders where bnif = ? and entry_id not in (select entry_id from lots) and status in ('PUB', 'EV') and called >= '2026-01-01' order by est desc""", [NIF]).fetchall()
    pending = [{"expediente": f, "nombre": names[f]["nombre"], "euros": round(float(e), 2), "convocada": c.isoformat() if c else None, "plazo": str(d)[:10] if d else None, "estado": "plazo abierto o recién cerrado" if s_ == "PUB" else "en evaluación", "enlace": u}
               for f, _, e, c, d, s_, u in wait if f in names]
    return out, pending, db.execute("select max(updated) from tenders").fetchone()[0][:10]


def minor_contracts(towns: list[dict]) -> dict:
    """Minor contracts that each town of the comparison has on the State platform, by the year they were awarded, and every one of this town."""
    db = duckdb.connect(str(DERIVED / "contratos.duckdb"), read_only=True)
    count = {(c, y): n for c, y, n in db.execute("select substr(bnif, 2, 5), year(awarded), count(*) from minors where bnif like 'P28___00_' group by 1, 2").fetchall()}
    years = [2024, 2025, 2026]
    n, last = db.execute("select count(*), max(awarded) from minors where substr(bnif, 2, 5) = ?", [INE]).fetchone()
    return {"years": years, "towns": [[t["municipio"], *(count.get((t["ine"], y), 0) for y in years)] for t in towns], "town": n, "last": last.isoformat()}


# --------------------------------------------------------------------------------------------------- what is on record

MOMENT = re.compile(r"\{(\d{4})-(\d\d)-(\d\d) (\d:\d\d:\d\d)\}")


def cases(book: dict) -> list[dict]:
    """What an official body has recorded about the town hall, or the town hall admits, with its answer. Its share of unbooked expenses comes from the accounts."""
    x, comma = book["sin_apuntar"], lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    fill = {"{pct}": comma(x["pct"]), "{mediana}": comma(x["mediana"]), "{puesto}": str(x["puesto"]), "{de}": str(x["municipios"])}
    found = curated("irregularidades")
    for c in found:
        for k, v in fill.items():
            c["hechos"] = c["hechos"].replace(k, v)
    return found


def plain(text: str) -> str:
    """A cell of the open file: the minute of each sitting in words and every link written out."""
    text = MOMENT.sub(lambda m: f"pleno del {int(m[3])}-{int(m[2])}-{m[1]}, {m[4]}", text)
    return re.sub(r"\[([^\]]+)\]\((/?)([^)]+)\)", lambda m: f"{m[1]} ({'https://votaconlachola.org/' if m[2] else ''}{m[3]})", text).replace("|", " ")


# ------------------------------------------------------------------------------------------------------------ council

GROUPS = {"PP": "PP", "VOX": "Vox", "NA": "No adscrita", "PSOE": "PSOE", "PG": "Por Galapagar", "GET": "GET"}
SESSION = "https://videoactas.galapagar.es/sesion?Pleno=SP_MAD_MAD_P2806100J0.PLENOS."
BAD_TIMES = ("2026052801",)                                                 # its recording repeats points: length and shares are not reliable


def sessions() -> list[dict]:
    """Council sessions with video: day, length, views on the day of the download and share of speaking time by group."""
    out = []
    for x in json.loads((RAW / "plenos/sesiones.json").read_text(encoding="utf-8")):
        i = x["info"]
        code = i["id"].rsplit(".", 1)[1]
        data = json.loads((RAW / f"plenos/{code}.json").read_text(encoding="utf-8"))["data"]
        h, m, sec = i["duration"].split(":")
        talk = {GROUPS[g["id"]]: float(str(g["percent"]).strip("% ").replace(",", ".")) for g in data.get("grupoTiempo") or []}
        ok = code not in BAD_TIMES
        out.append({"id": code, "fecha": i["date"], "tipo": i["type"].lower(), "minutos": round(int(h) * 60 + int(m) + float(sec) / 60) if ok else None, "vistas": int(i["views"]), "tiempo": talk if ok else {}, "enlace": SESSION + code})
    return sorted(out, key=lambda r: r["fecha"])


SEATS = {"pp": 10, "vox": 3, "no_adscrita": 1, "psoe": 4, "por_galapagar": 2, "get": 1}


def votes() -> list[dict]:
    """Votes heard in the official recordings. The groups that said yes (or no, or abstained) must hold at least the votes the chair counted, and nobody is counted twice."""
    found = curated("votaciones")
    if found != sorted(found, key=lambda v: (v["fecha"], [int(x) for x in v["minuto"].split(":")])) or len({(v["fecha"], v["minuto"]) for v in found}) != len(found):
        raise SystemExit("votes out of order or repeated")
    for v in found:
        count = {"si": int(v["a_favor"]), "no": int(v["en_contra"]), "abstencion": int(v["abstenciones"])}
        held = Counter()
        for k, n in SEATS.items():
            held[v[k]] += n
        spare = {k: held[k] - n for k, n in count.items()}                          # seats of those groups without a vote: councillors who were missing
        fine = sum(spare.values()) >= -held["dividido"] if held["dividido"] else min(spare.values()) >= 0
        if not fine or sum(count.values()) < 16 or (count["si"] > count["no"]) != (v["resultado"] == "aprobado"):
            raise SystemExit(f"this vote does not add up: {v['fecha']} {v['asunto']}: {count}, seats {dict(held)}")
    return found


def talk_mean(found: list[dict]) -> dict[str, float]:
    ok = [s["tiempo"] for s in found if s["tiempo"]]
    return {g: round(sum(t.get(g, 0) for t in ok) / len(ok), 1) for g in GROUPS.values()}


# ----------------------------------------------------------------------------------------------------------- open files

REGION = "https://datos.comunidad.madrid/catalogo/dataset/"
IAE = "Comunidad de Madrid, datos abiertos"
SERIES = {  # key: (name, unit, dataset)
    "poblacion": ("Población empadronada a 1 de enero", "habitantes", "padron_por_sexo"), "afiliados_residentes": ("Residentes afiliados a la Seguridad Social, en enero", "personas", "afiliados_por_residencia_y_rama"),
    "empleos": ("Afiliados que trabajan en el municipio", "personas", "afiliados_por_ubicacion_y_rama"), "paro_mes": ("Paro registrado", "personas", "paro_registrado_sexo_municipio"),
    "precio_m2": ("Valor tasado de la vivienda de más de cinco años", "€ por m²", "valor_tasado_vivienda_municipio_antiguedad"), "ipv": ("Índice de precios de la vivienda (2025 = 100)", "índice", "ipvcm_base_2025_municipio"),
    "compraventas_total": ("Compraventas de vivienda libre", "viviendas", "transacciones_inmobiliarias_municipio"),
    "alquiler_mes": ("Alquiler medio de la vivienda habitual", "€ al mes", "alquiler_medio_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000"),
    "alquiler_m2": ("Alquiler medio de la vivienda habitual por metro", "€ por m² al mes", "alquiler_metro_cuadrado_mensual_viviendas_arrendadas_valor_catastral_municipios_mas_20000"),
    "alumnos": ("Alumnos de enseñanza general, por el año en que acaba el curso", "alumnos", "alumnos_no_universitarios_por_tipo_y_regimen"), "alumnos_publica": ("Alumnos de enseñanza general en centros públicos", "alumnos", "alumnos_no_universitarios_por_tipo_y_regimen"),
    "alumnos_privada": ("Alumnos de enseñanza general en centros privados y concertados", "alumnos", "alumnos_no_universitarios_por_tipo_y_regimen"), "alumnos_clase": ("Alumnos por clase", "alumnos", "501127"), "alumnos_profesor": ("Alumnos por profesor", "alumnos", "501125"),
    "biblioteca_visitas": ("Visitas a la biblioteca pública", "visitas", "1928360"), "biblioteca_prestamos": ("Préstamos de la biblioteca pública", "préstamos", "bibliotecas_publicas_prestamos_por_tipo"),
    "vehiculos": ("Vehículos matriculados", "vehículos", "parque_vehiculos_por_tipo"), "agua_habitante": ("Agua facturada por habitante", "m³ al año", "volumen_agua_facturado"),
    "renta_irpf": ("Base imponible media del IRPF", "€ por declaración", "irpf_base_imponible_total")}
CRIME_NAMES = {"total": "Infracciones penales conocidas", "ciber": "Infracciones cometidas por internet", "casas": "Robos con fuerza en casas", "violencia": "Robos con violencia o intimidación", "hurtos": "Hurtos", "vehiculos": "Robos de vehículos",
               "drogas": "Tráfico de drogas", "sexual": "Delitos contra la libertad sexual", "lesiones": "Lesiones y riñas tumultuarias", "homicidios": "Homicidios y asesinatos consumados"}
AREA_COLUMNS = {"id": "seccion", "nombre": "nombre", "detalle": "incluye", "km2": "km2", "habitantes": "habitantes", "renta_persona": "renta_neta_persona", "renta_hogar": "renta_neta_hogar", "antes": "renta_neta_hogar_2015", "mediana_uc": "renta_mediana_unidad_consumo",
                "edad": "edad_media", "menores": "pct_menores_18", "mayores": "pct_65_o_mas", "hogar": "personas_por_hogar", "solos": "pct_hogares_de_una_persona", "espanoles": "pct_nacionalidad_espanola", "salarios": "pct_renta_de_salarios", "pensiones": "pct_renta_de_pensiones",
                "paro": "pct_renta_de_paro", "otras_prestaciones": "pct_renta_de_otras_prestaciones", "otros": "pct_otros_ingresos", "gini": "gini", "p80p20": "p80_p20"}
LISTS_2023 = ("PP", "PSOE", "Vox", "Más Madrid", "Podemos-IU")


def write_csv(name: str, found: list[dict]) -> int:
    """One open file; a missing value stays empty."""
    folder = OPEN / "galapagar"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(found[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: "" if v is None else v for k, v in r.items()} for r in found)
    return len(found)


def tidy(d: dict) -> list[dict]:
    """Every yearly, quarterly or monthly series in one file: indicador, periodo, valor, unidad, fuente, enlace."""
    out = [{"indicador": name, "periodo": k, "valor": v, "unidad": unit, "fuente": IAE, "enlace": REGION + ds} for key, (name, unit, ds) in SERIES.items() for k, v in d["series"][key]]
    out += [{"indicador": f"Saldo migratorio con {where.lower()}", "periodo": y, "valor": v, "unidad": "personas", "fuente": IAE, "enlace": REGION + "saldo_migratorio_por_destino_y_sexo"} for y, where, v in d["series"]["saldo_migratorio"]]
    out += [{"indicador": CRIME_NAMES[k], "periodo": y, "valor": v, "unidad": "hechos conocidos", "fuente": "Ministerio del Interior, vía " + IAE, "enlace": REGION + "hechos_conocidos_penales_por_tipologia_municipios_mayores_20000_por_municipio"} for k, got in d["crime"]["town"].items() for y, v in got if v is not None]
    names = {k: v for t in ADRH.values() for k, v in t.items()}
    out += [{"indicador": names[k], "periodo": y, "valor": v, "unidad": "€" if k.startswith(("renta", "mediana")) else "habitantes" if k == "habitantes" else "años" if k == "edad" else "personas" if k == "hogar" else "ratio" if k == "p80p20" else "índice" if k == "gini" else "%",
             "fuente": "INE, Atlas de distribución de renta de los hogares", "enlace": "https://www.ine.es/dynt3/inebase/index.htm?padre=12385&capsel=11210"} for k, got in d["town"].items() if k != "year" for y, v in got]
    return out


def publish(d: dict) -> dict[str, int]:
    video = {s["fecha"]: s["enlace"] for s in d["sessions"] if s["tipo"].startswith("ordin") or s["fecha"] not in {x["fecha"] for x in d["sessions"] if x["tipo"].startswith("ordin")}}
    n = {"indicadores": write_csv("indicadores", tidy(d))}
    votes = d["elections"]["zonas_2023"]
    n["zonas"] = write_csv("zonas", [{**{c: a.get(k) for k, c in AREA_COLUMNS.items()}, "censo_autonomicas_2023": votes[a["id"]]["censo"], "votantes_autonomicas_2023": votes[a["id"]]["votos"],
                                      **{f"votos_{re.sub('[^a-z]+', '_', x.lower().replace('á', 'a'))}": votes[a["id"]][x] for x in LISTS_2023}} for a in d["areas"]])
    n["comparacion"] = write_csv("comparacion", [{"ine": t["ine"], "municipio": t["municipio"], "indicador": c["nombre"], "periodo": c["cuando"], "valor": c["valores"].get(t["ine"]), "unidad": c["unidad"], "fuente": c["fuente"]} for c in d["compare"] for t in d["towns"]])
    spend = [{"anio": y, "politica": name, "euros_por_habitante": a["politicas"][k]["hab"], "mediana_20001_a_50000": a["politicas"][k]["mediana"], "puesto_desde_el_que_menos": a["politicas"][k]["puesto"], "municipios": a["municipios"]} for y, a in d["accounts"].items() for k, (_, name) in POLICIES.items()]
    n["gasto-por-habitante"] = write_csv("gasto-por-habitante", spend)
    budget = [{**r, "capitulo": (CHAPTERS_OUT if r["lado"] == "gastos" else CHAPTERS_IN)[r["capitulo"]]} for r in d["budget"]]
    source = "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL"
    for y, a in d["accounts"].items():
        for side, names, word in (("gastos", CHAPTERS_OUT, "gastos"), ("ingresos", CHAPTERS_IN, "ingresos")):
            for c, (plan, done, cash) in a[side].items():
                for phase, v in (("previsto al cierre", plan), ("reconocido", done), ("pagado" if side == "gastos" else "cobrado", cash)):
                    budget.append({"anio": y, "fase": phase, "lado": word, "capitulo": names[c], "euros": v, "enlace": source})
    n["presupuesto"] = write_csv("presupuesto", budget)
    n["votaciones"] = write_csv("votaciones", [{**r, "video": video[r["fecha"]]} for r in d["votes"]])
    for name, key in (("mociones", "motions"), ("obras", "works"), ("cronologias", "milestones"), ("concejales", "council"), ("impuestos", "taxes"), ("urbanismo", "planning")):
        n[name] = write_csv(name, d[key])
    n["preguntas"] = write_csv("preguntas", [{**r, "video": video[r["fecha"]]} for r in d["questions"]])
    n["plenos"] = write_csv("plenos", [{"fecha": s["fecha"], "tipo": s["tipo"], "minutos": s["minutos"], "vistas_a_30_12_2026": s["vistas"], **{"pct_tiempo_" + re.sub("[^a-z]+", "_", g.lower()): s["tiempo"].get(g) for g in GROUPS.values()}, "enlace": s["enlace"]} for s in d["sessions"]])
    n["colegios"], n["alumnos"] = write_csv("colegios", d["schools"]), write_csv("alumnos", d["pupils"])
    n["centro-de-salud"] = write_csv("centro-de-salud", [{"indicador": HEALTH[k][0], "anio": y, "centro_de_salud_galapagar": a, "comunidad_de_madrid": b, "unidad": HEALTH[k][1], "enlace": RESULTS} for k, got in d["health"]["series"].items() for y, a, b in got]
                                      + [{"indicador": "Población asignada", "anio": y, "centro_de_salud_galapagar": v, "comunidad_de_madrid": None, "unidad": "personas", "enlace": RESULTS} for y, v in d["health"]["asignada"]])
    n["contratos"] = write_csv("contratos", [{"euros_en_la_plataforma" if k == "en_la_plataforma" else k: v for k, v in r.items() if k not in ("compite", "ficha")} for r in d["contracts"]])
    n["contratos-menores"] = write_csv("contratos-menores", [{"municipio": name, "anio": y, "publicados": v} for name, *got in d["minor"]["towns"] for y, v in zip(d["minor"]["years"], got)])
    n["facturas-sin-contrato"] = write_csv("facturas-sin-contrato", [{**r, "video": video[r["fecha"]]} for r in d["bills"]])
    n["control-del-gasto"] = write_csv("control-del-gasto", d["control"])
    n["irregularidades"] = write_csv("irregularidades", [{**{k: plain(v) for k, v in r.items() if k not in ("id", "parte")}, "consta_por": "un organismo oficial" if r["parte"] == "organismo" else "el propio Ayuntamiento o sus papeles"} for r in d["cases"]])
    n["licitaciones-sin-ganador"] = write_csv("licitaciones-sin-ganador", d["pending"])
    polls = [{"eleccion": kind, "anio": r["year"], "convocatoria": r.get("label", str(r["year"])), "electores": r["electores"], "votantes": r["votantes"], "validos": r["validos"], "opcion": k, "votos": v, "provisional": "si" if r.get("provisional") else "no"}
             for kind, got in d["elections"].items() if isinstance(got, list) for r in got for k, v in r["votos"].items()]
    n["elecciones"] = write_csv("elecciones", polls)
    n["elecciones-municipales"] = write_csv("elecciones-municipales", d["locals"])
    return n


T, I, N, D, B = "string", "integer", "number", "date", "boolean"
GROUP_VOTE = "si, no, abstencion, ausente o dividido"
FILES = {
    "indicadores.csv": ("Series de Galapagar: población, empleo, paro, vivienda, renta, alumnos, biblioteca, agua, vehículos y criminalidad", {"indicador": (T, "Qué se mide"), "periodo": (T, "Año, trimestre (2026-T3) o mes (2026-11)"), "valor": (N, "Valor"), "unidad": (T, "Unidad"), "fuente": (T, "Organismo que lo publica"), "enlace": (T, "Página oficial del dato")}),
    "zonas.csv": ("Las 13 secciones censales, con renta, edad, hogares y voto", {"seccion": (T, "Número de la sección censal dentro del municipio"), "nombre": (T, "Nombre orientativo, puesto por esta web a partir del callejero del INE"), "incluye": (T, "Otras calles o urbanizaciones de la sección"), "km2": (N, "Superficie"), "habitantes": (I, "Población de 2024"),
        "renta_neta_persona": (N, "Renta neta media por persona en 2024, en euros"), "renta_neta_hogar": (N, "Renta neta media por hogar en 2024, en euros"), "renta_neta_hogar_2015": (N, "La misma en 2015"), "renta_mediana_unidad_consumo": (N, "Mediana de la renta por unidad de consumo en 2024, en euros"), "edad_media": (N, "Edad media"), "personas_por_hogar": (N, "Tamaño medio del hogar"),
        "gini": (N, "Índice de Gini de 2024: 0, todos ganan lo mismo; 100, uno lo gana todo"), "p80_p20": (N, "Renta a partir de la cual está el 20 % que más gana, entre la del 20 % que menos"), "censo_autonomicas_2023": (I, "Personas con derecho a voto en la elección autonómica de 2023"), "votantes_autonomicas_2023": (I, "Votos emitidos"),
        "pct_*": (N, "Porcentaje, 2024"), "votos_*": (I, "Votos a esa candidatura en la elección autonómica de 2023")}),
    "comparacion.csv": ("Galapagar y los otros 12 municipios madrileños de 20.001 a 50.000 habitantes, en 20 medidas", {"ine": (T, "Código INE"), "municipio": (T, "Municipio"), "indicador": (T, "Qué se mide"), "periodo": (T, "Fecha del dato"), "valor": (N, "Valor; vacío si el municipio no lo ha comunicado"), "unidad": (T, "Unidad"), "fuente": (T, "Organismo que lo publica")}),
    "gasto-por-habitante.csv": ("Gasto por habitante en cada política, con la mediana de los municipios españoles de su tamaño", {"anio": (I, "Año de la liquidación"), "politica": (T, "Política de gasto"), "euros_por_habitante": (N, "Gasto reconocido por Galapagar entre sus habitantes"), "mediana_20001_a_50000": (N, "Mediana de los municipios de 20.001 a 50.000 habitantes con datos"),
        "puesto_desde_el_que_menos": (I, "Posición de Galapagar: 1 es el que menos gasta"), "municipios": (I, "Municipios comparados")}),
    "presupuesto.csv": ("Presupuestos aprobados de 2026 y 2027 y liquidaciones de 2024 y 2025, por capítulos", {"anio": (I, "Año"), "fase": (T, "presupuesto (el aprobado), previsto al cierre, reconocido, pagado o cobrado"), "lado": (T, "gastos o ingresos"), "capitulo": (T, "Capítulo económico"), "euros": (N, "Euros"), "enlace": (T, "Documento oficial")}),
    "votaciones.csv": ("Votaciones del pleno desde el 27 de noviembre de 2025, contadas una a una en el vídeo", {"fecha": (D, "Fecha del pleno"), "minuto": (T, "Momento del vídeo en que se vota, h:mm:ss"), "tipo": (T, "acuerdo o mocion"), "asunto": (T, "Qué se vota, resumido"), "presenta": (T, "Quién lo lleva al pleno"), "pp": (T, f"Voto del PP: {GROUP_VOTE}"), "vox": (T, "Voto de Vox"),
        "no_adscrita": (T, "Voto de la concejala no adscrita"), "psoe": (T, "Voto del PSOE"), "por_galapagar": (T, "Voto de Por Galapagar"), "get": (T, "Voto de Galapagar Entre Todos"), "a_favor": (I, "Votos a favor"), "en_contra": (I, "Votos en contra"), "abstenciones": (I, "Abstenciones"), "resultado": (T, "aprobado o rechazado"), "nota": (T, "Ausencias y otros detalles"), "video": (T, "Vídeo oficial")}),
    "mociones.csv": ("Mociones presentadas en el pleno desde julio de 2023", {"fecha": (D, "Fecha del pleno"), "presenta": (T, "Grupos que la firman, separados por +"), "asunto": (T, "Asunto resumido"), "resultado": (T, "aprobada, aprobada con cambios, rechazada, retirada o aplazada"), "fuente": (T, "De dónde sale el resultado"), "texto_oficial": (T, "Título en la lista municipal o en el orden del día")}),
    "preguntas.csv": ("Preguntas de la oposición en el pleno y lo que se contestó, desde junio de 2026", {"fecha": (D, "Fecha del pleno"), "minuto": (T, "Momento del vídeo"), "tema": (T, "Tema"), "pregunta": (T, "Pregunta resumida"), "presenta": (T, "Grupo que pregunta"), "respuesta": (T, "Respuesta del gobierno municipal, resumida"), "video": (T, "Vídeo oficial")}),
    "plenos.csv": ("Plenos con vídeo: duración, visitas y reparto del tiempo", {"fecha": (D, "Fecha"), "tipo": (T, "Tipo de sesión"), "minutos": (I, "Duración; vacío si la grabación repite tramos"), "vistas_a_30_12_2026": (I, "Visitas que marcaba la página del vídeo al descargarla"), "enlace": (T, "Vídeo oficial"), "pct_tiempo_*": (N, "Porcentaje del tiempo de palabra de ese grupo")}),
    "concejales.csv": ("Los 21 miembros del pleno, sus áreas y lo que cobran según el portal municipal", {"nombre": (T, "Nombre"), "partido": (T, "Grupo o lista"), "lado": (T, "gobierno u oposición"), "cargo": (T, "Cargo"), "areas": (T, "Áreas que lleva"), "bruto_anual": (N, "Euros brutos al año según el portal de transparencia, 13-7-2026"), "por_pleno": (N, "Euros por asistir a cada pleno, si no tiene sueldo")}),
    "colegios.csv": ("Colegios, institutos y escuelas en alta", {"codigo": (T, "Código del centro en el registro regional"), "nombre": (T, "Nombre"), "tipo": (T, "Tipo de centro"), "titularidad": (T, "público, concertado o privado"), "direccion": (T, "Calle y número"), "codigo_postal": (T, "Código postal"), "web": (T, "Página del centro, según el registro")}),
    "alumnos.csv": ("Alumnos por enseñanza en el último curso con datos", {"curso": (T, "Curso"), "ensenanza": (T, "Enseñanza"), "publica": (I, "Alumnos en centros públicos"), "privada_o_concertada": (I, "Alumnos en centros privados, concertados o no")}),
    "centro-de-salud.csv": ("El centro de salud de Galapagar y la media de la Comunidad de Madrid, año a año", {"indicador": (T, "Qué se mide"), "anio": (I, "Año"), "centro_de_salud_galapagar": (N, "Centro de Salud Galapagar, que atiende también a Colmenarejo"), "comunidad_de_madrid": (N, "Todos los centros de salud públicos de la Comunidad"), "unidad": (T, "Unidad"), "enlace": (T, "Página oficial de descarga")}),
    "obras.csv": ("Obras en marcha, pendientes, terminadas y canceladas", {"obra": (T, "Obra"), "zona": (T, "Zona"), "estado": (T, "aprobada, adjudicada, en obras, pendiente, terminada o cancelada"), "importe": (N, "Euros que anuncia la fuente"), "paga": (T, "Quién la paga"), "inicio": (T, "Inicio"), "fin_previsto": (T, "Fin previsto o real"), "expediente": (T, "Expediente municipal de contratación"), "nota": (T, "Detalle"), "enlace": (T, "Fuente"), "fecha_dato": (D, "Fecha de la fuente")}),
    "urbanismo.csv": ("Expedientes de urbanismo en trámite o resueltos desde 2024", {"ambito": (T, "Ámbito"), "zona": (T, "Zona"), "que_es": (T, "Qué se tramita"), "viviendas": (I, "Viviendas como máximo"), "protegidas": (I, "De ellas, protegidas"), "estado": (T, "Último paso conocido"), "fecha": (D, "Fecha de ese paso"), "nota": (T, "Detalle"), "enlace": (T, "Documento oficial")}),
    "cronologias.csv": ("Paso a paso de Los Altos de La Navata y del centro de servicios sociales", {"fecha": (T, "Fecha, mes o año"), "asunto": (T, "altos o social"), "hecho": (T, "Qué pasó"), "fuente": (T, "Dónde consta"), "enlace": (T, "Enlace")}),
    "contratos.csv": ("Contratos adjudicados por el Ayuntamiento desde 2019", {"expediente": (T, "Expediente municipal"), "lote": (T, "Lote, si lo hay"), "nombre": (T, "Qué se contrata, resumido"), "tema": (T, "Tema"), "tipo": (T, "obra, servicio, suministro, privado, especial o concesión"), "empresa": (T, "Quién lo gana; los particulares no se nombran"), "nif": (T, "NIF de la empresa"), "fecha": (D, "Fecha de adjudicación"),
        "euros": (N, "Importe sin IVA, por toda la duración; en una concesión, el valor del contrato, que se cobra en todo o en parte a los usuarios"), "euros_en_la_plataforma": (N, "Importe que da la plataforma, si lo hemos corregido"), "nota": (T, "Por qué se ha corregido el importe"),
        "ofertas": (I, "Ofertas recibidas"), "presupuesto": (N, "Presupuesto de licitación sin IVA"), "procedimiento": (T, "Procedimiento"), "enlace": (T, "Expediente en la Plataforma de Contratación")} | {"titulo": (T, "Título oficial")}),
    "contratos-menores.csv": ("Contratos menores publicados en la Plataforma de Contratación por los 13 municipios madrileños de 20.001 a 50.000 habitantes, de 2024 a noviembre de 2026", {"municipio": (T, "Municipio"), "anio": (I, "Año de adjudicación"), "publicados": (I, "Contratos menores que constan en la plataforma")}),
    "facturas-sin-contrato.csv": ("Facturas de trabajos sin contrato en vigor que ha aprobado el pleno desde diciembre de 2025", {"fecha": (D, "Fecha del pleno"), "minuto": (T, "Momento del vídeo en que se vota"), "expediente": (T, "Reconocimiento extrajudicial de créditos"), "euros": (N, "Importe aprobado"), "que_pagaban": (T, "Qué se pagaba, según se dijo en el pleno"), "video": (T, "Vídeo oficial")}),
    "control-del-gasto.csv": ("Gasto sin control previo, facturas sin contrato y gasto sin apuntar, año a año", {"anio": (I, "Año"), "euros": (N, "Importe; vacío si nadie lo publica"), "expedientes": (I, "Número de expedientes"), "que_mide": (T, "Qué cuenta el importe: no es lo mismo todos los años"), "gobierno": (T, "Quién gobernaba"), "nota": (T, "Aclaraciones"), "fuente": (T, "Documento y página"), "enlace": (T, "Documento oficial")}),
    "irregularidades.csv": ("Irregularidades del Ayuntamiento que constan en resoluciones e informes oficiales, o que él mismo admite, con su respuesta", {"titulo": (T, "Asunto"), "fecha": (D, "Fecha de la resolución, el informe o el pleno"), "quien": (T, "Quién lo hace constar"), "gobierno": (T, "Quién gobernaba cuando pasó"), "euros": (N, "Importe, si lo hay"), "que_importe": (T, "Qué cuenta ese importe"),
        "hechos": (T, "Qué consta"), "respuesta": (T, "Qué responde el Ayuntamiento"), "documento": (T, "Documento"), "enlace": (T, "Enlace al documento"), "consta_por": (T, "un organismo oficial, o el propio Ayuntamiento o sus papeles")}),
    "licitaciones-sin-ganador.csv": ("Licitaciones de 2026 sin adjudicar a 1 de diciembre", {"expediente": (T, "Expediente"), "nombre": (T, "Qué se contrata"), "euros": (N, "Valor estimado sin IVA, con prórrogas"), "convocada": (D, "Primera publicación"), "plazo": (D, "Fin del plazo de ofertas"), "estado": (T, "Estado"), "enlace": (T, "Expediente")}),
    "elecciones.csv": ("Votos en generales, autonómicas, europeas y municipales desde 1986, por bloques", {"eleccion": (T, "generales, autonomicas, europeas o municipales"), "anio": (I, "Año con el que figura en la fuente"), "convocatoria": (T, "Fecha corta"), "electores": (I, "Censo"), "votantes": (I, "Votantes"), "validos": (I, "Votos válidos"), "opcion": (T, "PP, PSOE, Vox, Ciudadanos, Izquierda (IU, Podemos, Más Madrid, Sumar y sus listas) o Resto"), "votos": (I, "Votos"), "provisional": (B, "Si es recuento provisional")}),
    "elecciones-municipales.csv": ("Cada lista de las elecciones municipales desde 1987", {"anio": (I, "Año"), "candidatura": (T, "Lista"), "familia": (T, "Partido o bloque"), "votos": (I, "Votos"), "concejales": (I, "Concejales")}),
    "impuestos.csv": ("Tipo del IBI desde 2007 y tasa de basuras de 2025 y 2026", {"tributo": (T, "Impuesto o tasa"), "concepto": (T, "A qué se aplica"), "anio": (I, "Año"), "valor": (N, "Valor"), "unidad": (T, "Unidad"), "enlace": (T, "Norma o fuente")}),
}
CATALOGUE = {
    "id": "galapagar", "page": "/municipios/madrid/galapagar/", "title": "Galapagar (Madrid) al detalle",
    "summary": "Un municipio entero en tablas: votaciones y mociones del pleno, sueldos, presupuesto, impuestos, contratos, irregularidades que constan, obras, urbanismo, elecciones, vivienda, empleo, colegios, centro de salud, criminalidad y las 13 zonas censales.",
    "temporal": "1986/2026", "updated": UPDATED, "keywords": ["Galapagar", "La Navata", "ayuntamiento", "pleno municipal", "presupuesto municipal", "urbanismo", "Comunidad de Madrid"],
    "sources": [("Vídeos de los plenos, Ayuntamiento de Galapagar", "https://videoactas.galapagar.es"), ("Portal de transparencia, Ayuntamiento de Galapagar", "https://transparencia.galapagar.es"), ("Web municipal", "https://galapagar.es"), ("Boletín Oficial de la Comunidad de Madrid", "https://www.bocm.es"),
                ("Datos abiertos de la Comunidad de Madrid", "https://datos.comunidad.madrid"), ("INE, Atlas de distribución de renta de los hogares", "https://www.ine.es/dynt3/inebase/index.htm?padre=12385&capsel=11210"),
                ("Ministerio de Hacienda, liquidación de presupuestos locales", "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL"), ("Plataforma de Contratación del Sector Público", "https://contrataciondelestado.es"), ("Cámara de Cuentas de Madrid, informes", "https://www.camaradecuentasmadrid.org"), ("Tribunal Administrativo de Contratación Pública de Madrid", "https://www.comunidad.madrid/tacp/"), ("Observatorio de resultados del Servicio Madrileño de Salud", RESULTS)],
    "method": ["**Votaciones.** Salen del vídeo oficial de cada pleno, con el minuto en que se vota: el Ayuntamiento publica los acuerdos, pero no los votos. De noviembre de 2025 a mayo de 2026 las hemos oído una a una; desde junio salen de la transcripción oficial, completada con el audio donde le faltaban. Cada fila se comprueba: los puestos de los grupos tienen que cuadrar con el recuento. No están las actas ni las votaciones sobre el orden del día.", "**Mociones.** Hasta enero de 2026, el resultado es el de la lista del portal de transparencia; después, el que se oye en el vídeo.",
               "**Zonas.** Son las secciones censales del INE. Los nombres los ponemos nosotros con el callejero oficial: orientan, no son límites de barrio.", "**Comparaciones.** Con los 13 municipios madrileños de 20.001 a 50.000 habitantes y, en gasto, con todos los españoles de ese tamaño que enviaron su liquidación.",
               "**Personas.** Solo se nombra a cargos públicos, por lo que consta de su cargo. No se nombra a particulares que ganan contratos, vecinos ni partes de un pleito."],
    "limits": ["El recuento de las generales de noviembre de 2026 es provisional.", "Cada ayuntamiento decide en qué política apunta un gasto, y algunos prestan servicios con otros municipios.", "La criminalidad de 2025 es provisional y cuenta lo que se denuncia o conoce la policía.",
               "La plataforma de contratación da mal algunos importes. Los siete que hemos corregido llevan una nota; en algún otro, el importe puede ser el de un año y no el de toda la duración.", "Corregido el 31 de diciembre de 2026: esos siete importes y el asunto de la votación del 24 de septiembre de 2026 (0:48:51), que era sobre la red de municipios gastronómicos y no sobre Los Altos de La Navata."],
}


def extras(towns: list[dict]) -> dict:
    """Small tables that only one page uses."""
    codes = "('" + "','".join(t["cm"] for t in towns) + "')"
    stock = [[k, int(v)] for k, v in cm("censo_anual_vivienda_por_antiguedad", 'select "Año de antigüedad", Valor from v where "Código territorio"=? and "Año"=(select max("Año") from v) order by 1', CM)]
    rate = {c: value(v) for c, v in cm("ibi", f"""select "Código territorio", Valor from v where "Código territorio" in {codes} and "Año"='2026' and Naturaleza='Urbana' and Medida like 'Tipo%'""")}
    uses = {k: int(v) for k, v in cm("viviendas_valor_catastral_municipios_mas_20000_habitantes", """select "Tipo de vivienda", Valor from v where "Código territorio"=? and "Año"='2024'""", CM)}
    social = sum(int(n) for (n,) in cm("viviendas_avs", "select NUM_VIVIENDAS from v where MUNICIPIO ilike ?", NAME))
    brackets = {k: int(v) for k, v in cm("irpf_declaraciones_por_tramo", """select Tramo, Valor from v where "Código territorio"=? and "Año"='2024'""", CM)}
    badges = {(int(y), k): int(v) for y, k, v in cm("parque_vehiculos_por_distintivo", """select "Año", Distintivo, Valor from v where "Código territorio"=?""", CM)}
    jobs = {k: int(v) for k, v in cm("afiliados_por_ubicacion_y_rama", """select "Rama de actividad", Valor from v where "Código territorio"=? and "Año"='2025'""", CM) if value(v)}
    return {"stock": stock, "stock_year": int(rows('select max("Año") from read_csv(?, delim=\';\', header=true, all_varchar=true)', f"{RAW}/cm/censo_anual_vivienda_por_antiguedad.csv")[0][0]), "ibi_rates": {t["ine"]: rate[t["cm"]] for t in towns},
            "homes": uses, "social_homes": social, "brackets": brackets, "badges": [[y, k, v] for (y, k), v in sorted(badges.items())], "jobs": jobs}


def collect() -> dict:
    towns = peers()
    codes = [t["ine"] for t in towns]
    offences, books = crime(), {y: accounts(y, codes) for y in (2024, 2025)}
    zones, town, box = areas()
    won, pending, until = contracts()
    centres, pupils = schools()
    found = sessions()
    for r in won:
        r.pop("titulo")
    return {"retrieved": RETRIEVED, "towns": towns, "compare": compare(towns, offences, books[2025]), "areas": zones, "box": box, "town": town, "accounts": books, "history": history(), "crime": offences, "series": series(), "elections": elections(),
            "sessions": found, "talk": talk_mean(found), "contracts": won, "pending": pending, "contracts_until": until, "minor": minor_contracts(towns), "bills": curated("facturas"), "control": curated("control"), "cases": cases(books[2025]),
            "votes": votes(), "motions": curated("mociones"), "questions": curated("preguntas"), "works": curated("obras"), "milestones": curated("hitos"), "council": curated("concejales"), "taxes": curated("impuestos"),
            "locals": curated("locales"), "planning": curated("urbanismo"), "budget": curated("presupuesto"), "schools": centres, "pupils": pupils, "health": health(), **extras(towns)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", action="store_true", help="only print the main figures")
    a = ap.parse_args()
    d = collect()
    if a.report:
        for c in d["compare"]:
            print(f"{c['nombre']}: {c['valor']} {c['unidad']}; median {c['mediana']}; {c['puesto']} of {c['de']}")
        print({k: v["puesto"] for k, v in d["crime"]["puesto"].items()})
        return 0
    n = publish(d)
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    files = {f: (title, columns) for f, (title, columns) in FILES.items()}
    if set(files) != {f"{k}.csv" for k in n}:
        raise SystemExit(f"files without a description: {sorted(set(files) ^ {f'{k}.csv' for k in n})}")
    for f, (_, columns) in files.items():
        with (OPEN / "galapagar" / f).open(encoding="utf-8") as fh:
            head = next(csv.reader(fh))
        lost = [c for c in head if c not in columns and not any(k.endswith("*") and c.startswith(k[:-1]) for k in columns)]
        gone = [k for k in columns if not k.endswith("*") and k not in head]
        for k in gone:
            columns.pop(k)
        if lost:
            raise SystemExit(f"{f}: columns without a description: {lost}")
    (OUT.parent / "galapagar-catalogo.json").write_text(json.dumps({**CATALOGUE, "files": files}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"galapagar: {OUT.stat().st_size / 1e3:.0f} kB; " + ", ".join(f"{k} {v}" for k, v in n.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
