"""Pay the law gives the Government since 1986, and the bonus that puts the posts right below it above the president.

- Every budget act has an article with the pay of the president, the vice-presidents and the ministers. 1996, 2009 and
  2010 kept the amounts of another year, and a decree cut them from June 2010. There was no act for 2019 and 2020, nor
  has there been one after 2023.
- State secretaries were on that same list until 1997 and undersecretaries until 1991. Since then the act gives them
  base pay, two supplements and "the productivity supplement that the head of the department assigns to them". It prints
  every amount but that one. The Transparency Portal prints the total of each post, so the bonus is what is left after
  taking away the amounts in the act and the seniority periods (trienios).
- Years compared: the ones with an act of their own and a list where the ministers' pay matches it. 2015 and 2016 are
  out (they include the extra month withheld in 2012, paid back then) and so is 2018 (few posts paid the full year).
"""
from __future__ import annotations

import csv
import html
import re
import statistics
from pathlib import Path

RAW = Path(__file__).resolve().parents[2] / "etl/data/raw/integridad/sueldos"
LAWS = {1986: "BOE-A-1985-26831", 1987: "BOE-A-1986-33382", 1988: "BOE-A-1987-28404", 1989: "BOE-A-1988-29563", 1990: "BOE-A-1990-15347", 1991: "BOE-A-1990-31180", 1992: "BOE-A-1991-30903",
        1993: "BOE-A-1992-28826", 1994: "BOE-A-1993-31087", 1995: "BOE-A-1994-28967", 1997: "BOE-A-1996-29116", 1998: "BOE-A-1997-28052", 1999: "BOE-A-1998-30154", 2000: "BOE-A-1999-24785",
        2001: "BOE-A-2000-24265", 2002: "BOE-A-2001-24964", 2003: "BOE-A-2002-25411", 2004: "BOE-A-2003-23935", 2005: "BOE-A-2004-21688", 2006: "BOE-A-2005-21525", 2007: "BOE-A-2006-22865",
        2008: "BOE-A-2007-22295", 2009: "BOE-A-2008-20744", 2010: "BOE-A-2009-20765", 2011: "BOE-A-2010-19703", 2012: "BOE-A-2012-8745", 2013: "BOE-A-2012-15651", 2014: "BOE-A-2013-13616",
        2015: "BOE-A-2014-13612", 2016: "BOE-A-2015-11644", 2017: "BOE-A-2017-7387", 2018: "BOE-A-2018-9268", 2021: "BOE-A-2020-17339", 2022: "BOE-A-2021-21653", 2023: "BOE-A-2022-22128"}
CUT = "BOE-A-2010-8228"
PESETAS = 166.386
COMPARED = (2013, 2014, 2017, 2021, 2022, 2023)
RANKS = {"secretarios": r"SECRETARI[OA](/[OA])? DE ESTADO\b", "subsecretarias": r"SUBSECRETARI[OA]\b", "direcciones": r"DIRECTORA?(/A)? GENERAL\b"}
# Directors general of companies, agencies and institutes, with pay of their own, and the two police forces, whose head has a higher rank
OTHER = re.compile(r"\((ICO|ICEX|INVIED|TURESPANA|RED ?ES)\)|ENTIDAD PUBLICA|FABRICA NACIONAL|DESARROLLO TECNOLOGICO|INTERNACIONALIZACION DE LA EMPRESA|\bPOLICIA\b|GUARDIA CIVIL|INVIED|ESTADISTIC|"
                   r"\bO ?A\b|CIEMAT|MUSEO|AGENCIA|INSTITUTO|ORGANIZACION NACIONAL")
AMOUNT = r"(\d[\d.]*(?:,\d\d)?)"


def text(name: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", (RAW / f"{name}.xml").read_text(encoding="utf-8"))))


def amount(value: str) -> float:
    return float(value.replace(".", "").replace(",", "."))


def printed(t: str, name: str) -> dict:
    """Amounts of the list that starts with the president. 2001 prints pesetas and euros."""
    m = re.search(rf"Presidente del Gobierno\.? {AMOUNT}(?: {AMOUNT})? Vicepresidente del Gobierno\.? {AMOUNT}(?: {AMOUNT})? Ministro (?:del?) Gobierno\.? {AMOUNT}(?: (\d[\d.]*,\d\d))?(?: Secretario del? Estado\.? {AMOUNT})?(?: Subsecretario[ a-z]*\.? {AMOUNT})?", t)
    if not m:
        raise SystemExit(f"{name}: no pay of the president")
    pairs = [(m[1], m[2]), (m[3], m[4]), (m[5], m[6]), (m[7], None), (m[8], None)]
    euros = [None if a is None else amount(b) if b else amount(a) if "," in a else round(amount(a) / PESETAS, 2) for a, b in pairs]
    return dict(zip(("president", "vice", "minister", "secretary", "subsecretary"), euros))


def scale() -> list[dict]:
    rows = {}
    for year, name in LAWS.items():
        t = text(name)
        if year in (2009, 2010):
            if not re.search(rf"Continúan vigentes para {year} las retribuciones de los Altos Cargos del Gobierno de la Nación", t):
                raise SystemExit(f"{name}: it no longer keeps the amounts of 2008")
            rows[year] = rows[2008] | {"note": "Las mismas cuantías que en 2008"}
        else:
            rows[year] = printed(t, name) | {"note": ""}
        rows[year] |= {"year": year, "law": name}
    if "serán las mismas que en el año 1996" not in text(LAWS[1997]):
        raise SystemExit("the act for 1997 no longer says that 1996 had the same amounts")
    rows[1996] = rows[1997] | {"year": 1996, "note": "Presupuesto prorrogado; la ley de 1997 dice que eran las mismas cuantías"}
    cut = printed(text(CUT), CUT)
    for k in ("president", "vice", "minister"):
        rows[2010][k] = round((5 * rows[2008][k] + 7 * cut[k]) / 12, 2)
    rows[2010]["note"] = "Cinco meses con las cuantías de 2008 y siete con la rebaja del Real Decreto-ley 8/2010"
    for y in (2011, 2012, 2013, 2014, 2015):
        assert rows[y]["president"] == cut["president"], y
    return [rows[y] for y in sorted(rows)]


def fixed(year: int) -> tuple[dict[str, float], float]:
    """What the act fixes for each rank with both extra payments, and what one seniority period adds in a year."""
    t = text(LAWS[year])
    three = rf"\.? {AMOUNT} {AMOUNT} {AMOUNT}"
    m = re.search(rf"Secretarios? de Estado y asimilados.{{0,250}}?Sueldo{three} Complemento de destino{three} Complemento específico[^\d]{{0,60}}{AMOUNT} {AMOUNT} {AMOUNT}", t)
    extra = re.search(rf"incluirán, cada una de ellas, además de la cuantía del complemento de destino mensual.{{0,500}}?Sueldo{three}", t[m.end():]) if m else None
    seniority = re.findall(rf"\bA1\.? {AMOUNT} {AMOUNT}", t)
    if not extra or len(seniority) < 2:
        raise SystemExit(f"{LAWS[year]}: pay of State secretaries not found")
    v = [amount(x) for x in m.groups()]
    base = {k: round(v[i] + v[3 + i] + v[6 + i] + 2 * (v[3 + i] / 12 + amount(extra[i + 1])), 2) for i, k in enumerate(RANKS)}
    return base, round(amount(seniority[0][1]) + 2 * amount(seniority[1][1]), 2)


def split(lines: dict[int, list[dict]], capitals) -> tuple[list[dict], dict[int, dict]]:
    """Posts of the three ranks paid the whole year in a department, with their pay in three parts."""
    law = {r["year"]: r for r in scale()}
    posts, amounts = [], {}
    for year in COMPARED:
        base, period = fixed(year)
        ministers = [r["eur"] for r in lines[year] if r["kind"] == "ministros" and not r["part"]]
        raised = statistics.mode(ministers) / law[year]["minister"]       # raises approved during the year, the same for everyone
        if not 1 <= raised < 1.02:
            raise SystemExit(f"{year}: the ministers' pay does not match the act ({raised:.4f})")
        base = {k: round(v * raised, 2) for k, v in base.items()}
        amounts[year] = {"fixed": base, "period": round(period * raised, 2), "raised": round(raised, 5)}
        for r in lines[year]:
            name = capitals(r["text"])
            rank = next((k for k, p in RANKS.items() if re.match(p, name)), None)
            # less than the act fixes cannot be a whole year
            if rank and not r["part"] and not r["body"] and r["kind"] == rank and not OTHER.search(name) and r["eur"] >= base[rank]:
                years = round((r["seniority"] or 0) * amounts[year]["period"], 2)
                posts.append({"year": year, "rank": rank, "post": r["post"], "ministry": r["ministry"], "eur": r["eur"], "fixed": base[rank], "seniority": years, "bonus": round(r["eur"] - base[rank] - years, 2)})
    return posts, amounts


def summary(posts: list[dict], amounts: dict[int, dict]) -> dict:
    out = {}
    for year in COMPARED:
        for rank in RANKS:
            v = sorted(p["bonus"] for p in posts if p["year"] == year and p["rank"] == rank)
            total = statistics.median(p["eur"] for p in posts if p["year"] == year and p["rank"] == rank)
            q = statistics.quantiles(v, n=4, method="inclusive")
            out.setdefault(str(year), {})[rank] = {"n": len(v), "fixed": amounts[year]["fixed"][rank], "total": round(total, 2), "bonus": round(q[1], 2), "p25": round(q[0], 2), "p75": round(q[2], 2), "low": v[0], "high": v[-1]}
        out[str(year)]["period"] = amounts[year]["period"]
    return out


def prices(annual: dict[int, float]) -> dict[int, float]:
    """INE publishes the index since 2002 and its yearly rate, month by month, since 1962: the months before are chained back."""
    def rows(name: str) -> list[list[str]]:
        with (RAW / name).open(encoding="utf-8-sig") as f:
            return [r for r in csv.reader(f, delimiter=";")][1:]
    key = lambda period: (int(period[:4]), int(period[5:]))  # noqa: E731
    value = lambda v: float(v.replace(",", "."))  # noqa: E731
    level = {key(r[2]): value(r[3]) for r in rows("ipc-ine-24077.csv") if r[3]}
    rate = {key(r[2]): value(r[3]) for r in rows("ipc-ine-76134.csv") if r[0] == "Variación anual" and r[1] == "Índice general" and r[3]}
    for y in range(2001, min(LAWS) - 1, -1):
        for m in range(1, 13):
            level[y, m] = level[y + 1, m] / (1 + rate[y + 1, m] / 100)
    mean = lambda y: sum(level[y, m] for m in range(1, 13)) / 12  # noqa: E731
    link = annual[2010] / mean(2010)
    out = {y: round(mean(y) * link, 3) for y in range(min(LAWS), 2006)}
    for y in (2006, 2015, 2024):
        assert abs(mean(y) * link / annual[y] - 1) < 1e-4, y
    return out | annual


def full_time() -> dict[int, float]:
    """Average yearly pay of a full-time job in Spain, current euros (OECD, from national accounts)."""
    with (RAW / "salario-ocde.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return {int(r["TIME_PERIOD"]): round(float(r["OBS_VALUE"]), 2) for r in rows if (r["UNIT_MEASURE"], r["PRICE_BASE"], r["REF_AREA"]) == ("EUR", "V", "ESP")}
