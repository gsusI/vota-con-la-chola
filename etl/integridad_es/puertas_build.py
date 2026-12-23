#!/usr/bin/env python3
"""Builds the data of /puertas-giratorias/ from the files puertas_fetch.py downloaded.

    .venv-integridad/bin/python etl/integridad_es/puertas_build.py

Writes ui/site/radar/data/puertas.json (what the pages read) and ui/site/public/datos/puertas/*.csv (open data).

- One row per permit in the Transparency Portal list. The portal gives the destination as free text, so
  puertas_destinos.csv maps each text (by a hash of it) to a readable name, a group and a type. A text without a map
  stops the build and prints its key: classify it there. Private people named inside a text ("with Mr X") are written
  as "un particular"; the original text stays in the raw file only.
- The permit says the Office saw no incompatibility. It does not say the person took the job.
- Contracts: awards since January 2024 from the public procurement platform (contracts_build.py), matched by tax
  number. Awards to joint ventures are left out.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import json
import re
import statistics
import sys
import unicodedata
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import puertas_cargos as cargos  # noqa: E402

RAW = ROOT / "etl/data/raw/integridad/puertas"
DB = ROOT / "etl/data/derived/integridad/contratos.duckdb"
MAP = Path(__file__).with_name("puertas_destinos.csv")
SITE = ROOT / "ui/site/radar/data/puertas.json"
OPEN = ROOT / "ui/site/public/datos/puertas"

TYPES = {"defensa": "Defensa, aviación y espacio", "energia": "Energía y agua", "tecnologia": "Tecnología y telecomunicaciones", "finanzas": "Banca, seguros e inversión",
         "obra": "Construcción, inmobiliarias y transporte", "otras": "Otras empresas", "comunicacion": "Consultoras de comunicación y asuntos públicos",
         "despachos": "Despachos de abogados, auditoras y otras consultoras", "universidad": "Universidades y escuelas", "medios": "Medios y productoras",
         "fundaciones": "Fundaciones, ONG y centros de estudios", "patronales": "Patronales y asociaciones profesionales", "partidos": "Partidos y grupos parlamentarios",
         "publico": "Organismos públicos e internacionales", "propia": "Por cuenta propia"}
ORIGINS = {"ministros": "Ministros y vicepresidentes", "gabinetes": "Gabinetes, Moncloa y comunicación", "ministerios": "Secretarías de Estado y direcciones generales",
           "defensa": "Mandos militares y cargos de Defensa", "reguladores": "Reguladores y Banco de España", "embajadas": "Embajadas", "empresas": "Empresas públicas y puertos",
           "otros": "Casa del Rey, fundaciones, museos y otros"}
# Portal spelling -> name with accents, and the government the minister belonged to. Carmen Montón took office on
# 7 June 2018 and left on 11 September 2018; the portal gives 6 June 2018 as her last day.
MINISTERS = {
    "BAÑEZ GARCIA, FATIMA": ("Fátima Báñez García", "Rajoy"), "CATALA POLO, RAFAEL": ("Rafael Catalá Polo", "Rajoy"), "COSPEDAL GARCIA, DOLORES": ("Dolores de Cospedal García", "Rajoy"),
    "ESCOLANO OLIVARES, ROMAN": ("Román Escolano Olivares", "Rajoy"), "GARCIA TEJERINA, ISABEL": ("Isabel García Tejerina", "Rajoy"),
    "GARCIA-MARGALLO MARFIL, JOSE MANUEL": ("José Manuel García-Margallo Marfil", "Rajoy"), "MATO ADROVER, ANA": ("Ana Mato Adrover", "Rajoy"),
    "MONTORO ROMERO, CRISTOBAL": ("Cristóbal Montoro Romero", "Rajoy"), "RUIZ-GALLARDON JIMENEZ, ALBERTO": ("Alberto Ruiz-Gallardón Jiménez", "Rajoy"),
    "SAENZ DE SANTAMARIA ANTON, SORAYA": ("Soraya Sáenz de Santamaría Antón", "Rajoy"), "SERNA HERNAIZ, IÑIGO DE LA": ("Íñigo de la Serna Hernáiz", "Rajoy"),
    "SORIA LÓPEZ, JOSÉ MANUEL": ("José Manuel Soria López", "Rajoy"),
    "CALVO POYATO, MARIA DEL CARMEN": ("Carmen Calvo Poyato", "Sánchez"), "DUQUE DUQUE, PEDRO": ("Pedro Duque Duque", "Sánchez"), "GARZON ESPINOSA, ALBERTO CARLOS": ("Alberto Garzón Espinosa", "Sánchez"),
    "GONZALEZ LAYA, MARIA ARANZAZU": ("Arancha González Laya", "Sánchez"), "GUIRAO CABRERA, JOSE": ("José Guirao Cabrera", "Sánchez"), "HUERTA HERNANDEZ, MAXIMO": ("Màxim Huerta Hernández", "Sánchez"),
    "IGLESIAS TURRION, PABLO": ("Pablo Iglesias Turrión", "Sánchez"), "MONTERO GIL, IRENE MARÍA": ("Irene Montero Gil", "Sánchez"), "MONTON GIMENEZ, CARMEN": ("Carmen Montón Giménez", "Sánchez"),
    "SUBIRATS HUMET, JOAN": ("Joan Subirats Humet", "Sánchez"),
}
# Tax numbers of the companies in the defence table, checked one by one against the names in the contracts platform
DEFENCE = {
    "Indra": ("A28599033", "B88018098", "B09932898", "B60096435", "B82627019", "B55437891", "B84871607"), "Airbus": ("A28006104", "A78648110", "A28107811", "A85327070"),
    "Oesía": ("B95087482", "A95087482", "B82193210"), "Escribano": ("B81927709",), "Santa Bárbara Sistemas": ("A28093524",), "Telespazio": ("B78317062",),
    "Hisdesat": ("A83048363",), "BESS, Beyond Soluciones y Servicios": ("B86692811",), "Inetum": ("A28855260",), "TRC": ("B79513156",),
    "Integración Tecnológica Empresarial": ("B83385575",), "Everis Aeroespacial y Defensa": ("B86000130",), "SENER Aeroespacial": ("A95291597", "A28376879"),
    "Iberdrola": ("A95758389", "A85957520", "A48010615", "A95758371", "A95758355"), "Global Training Aviation": ("B83398271",), "Oto Melara Ibérica": ("A97401368",),
    "Repsol, dueña de Petronor": ("A80298839", "A28076420", "A80190705", "A28201523"), "GAM": ("B33382433",), "EY": ("B88428404", "B78970506", "B28266526"),
}
COMPANIES = ("defensa", "energia", "tecnologia", "finanzas", "obra", "otras")
# Days each destination was in the Ibex 35 ("" = before 2014, or still in), read from the historical composition BME
# publishes. A subsidiary counts with its parent: Petronor belongs to Repsol. Foundations do not count.
IBEX = {"Indra": ("", ""), "Iberdrola": ("", ""), "Telefónica": ("", ""), "Redeia": ("", ""), "Enagás": ("", ""), "Banco Santander": ("", ""), "BBVA": ("", ""), "Petronor (asesor)": ("", ""),
        "Mapfre Global Risks y Mapfre Asistencia (consejos de administración)": ("", ""), "Acciona": ("2015-07-20", ""), "Técnicas Reunidas": ("", "2019-06-24"), "DIA": ("", "2018-12-24"),
        "Laboratorios Rovi": ("2021-12-20", ""), "Logista (consejo de administración)": ("2022-12-19", ""), "Mediaset España": ("", "2020-06-22"), "Abengoa (consultoría)": ("", "2015-11-27")}
CABINETS = ("xlegislatura", "xi-legislatura", "xii-legislatura", "xiiilegislatura", "xiv_legislatura", "xv_legislatura")
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
# Joint ventures: the platform sometimes gives them the tax number of one partner, so the name decides too
UTE = "(l.winner ilike 'UTE %' or l.winner ilike '% UTE%' or l.winner ilike '%U.T.E%' or l.wnif like 'U%' or coalesce(l.n_winners,1) > 1)"
# One person written in two ways in the portal
ALIASES = {"LASSO DE LA VEGA VALDENEBRO ENRIQUE MARIA": "LASSO DE LA VEGA VALDENEBRO ENRIQUE"}


def key(text: str) -> str:
    """Stable identity of an official free text, without publishing it."""
    n = re.sub(r"\s+", " ", unicodedata.normalize("NFKD", text.upper()).encode("ascii", "ignore").decode()).strip()
    return hashlib.sha256(n.encode()).hexdigest()[:12]


def plain(name: str) -> str:
    """Identity of a person: capitals, no accents, no punctuation."""
    s = re.sub(r"\s+", " ", re.sub(r"[^A-Z ]", " ", unicodedata.normalize("NFKD", name.upper()).encode("ascii", "ignore").decode())).strip()
    return ALIASES.get(s, s)


def iso(d: str) -> str:
    return dt.datetime.strptime(d.strip(), "%d/%m/%Y").date().isoformat()


def person(name: str) -> str:
    """"GARCIA DE LA PEÑA, ANA" -> "Ana Garcia de la Peña" (the portal writes no accents; once it has a full stop for the comma)."""
    last, _, first = re.sub(r"\. (?=\w+$)", ", ", name).partition(",") if "," not in name else name.partition(",")
    low = {"DE", "DEL", "LA", "LAS", "LOS", "Y", "I", "E"}
    words = [w for part in (first, last) for w in part.split()]
    out = " ".join(w.lower() if w in low else "-".join(p[:1] + p[1:].lower() for p in w.split("-")) for w in words)
    return out[:1].upper() + out[1:]


def ministry(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip().upper()
    for a, b in ((r"^GRUPO ?SEPI$", "SEPI"), (r"^MINISTERIO DE ", ""), (r"PRESDIENCIA", "PRESIDENCIA"), (r"ADMINSTRACIONES", "ADMINISTRACIONES"), (r"TERITORIALES", "TERRITORIALES"), (r" / .*", "")):
        t = re.sub(a, b, t)
    if t in ("SEPI",):
        return "Grupo SEPI"
    if t == "GRUPO PATRIMONIO":
        return "Grupo Patrimonio"
    if t.startswith("CASA DE S.M."):
        return "Casa del Rey"
    if t == "ICEX, ICO, ENISA":
        return t
    if t == "FUNDACIÓN SIMA":
        return "Fundación SIMA"
    return re.sub(r"[A-ZÁÉÍÓÚÜÑ]+", lambda m: cargos.word(m[0]), t)


def sheet(path: Path) -> list[dict]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = openpyxl.load_workbook(path, read_only=False).active
    rows = [[("" if c is None else str(c)).strip() for c in r] for r in ws.iter_rows(values_only=True)]
    head = next(i for i, r in enumerate(rows) if "Nombre" in r[0])
    return [dict(zip(rows[head], r)) for r in rows[head + 1:] if r[0]]


def permits() -> list[dict]:
    with MAP.open(encoding="utf-8") as f:
        known = {r["clave"]: r for r in csv.DictReader(f)}
    out, missing = [], []
    for r in sheet(RAW / "autorizaciones.xlsx"):
        name, post, dept, left, text, granted = (r[k] for k in list(r)[:6])
        k = key(text)
        if k not in known:
            missing.append(f"{k},{text}")
            continue
        m, left, granted = known[k], iso(left), iso(granted)
        out.append({"name": MINISTERS[name][0] if name in MINISTERS else person(name), "id": plain(name), "post": cargos.post(post), "ministry": ministry(dept), "origin": cargos.origin(post, dept), "left": left,
                    "to": m["destino"], "group": m["grupo"], "type": m["tipo"], "back": bool(re.search(r"REINGRES|REINCORPORA|ART\. 15\.4", text.upper())), "granted": granted,
                    "days": (dt.date.fromisoformat(granted) - dt.date.fromisoformat(left)).days, "gov": MINISTERS[name][1] if name in MINISTERS and cargos.origin(post, dept) == "ministros" else ""})
    if missing:
        raise SystemExit("Destinations without a class in puertas_destinos.csv:\n" + "\n".join(missing))
    best: dict[str, str] = {}   # the spelling with more accents, when the portal has two for one person
    for p in out:
        best[p["id"]] = max(best.get(p["id"], p["name"]), p["name"], key=lambda n: (sum(ord(c) > 127 for c in n), -len(n)))
    for p in out:
        p["name"] = best[p["id"]]
    unknown = {p["id"] for p in out if p["origin"] == "ministros" and not p["gov"]}
    if unknown:
        raise SystemExit(f"Ministers without a government in MINISTERS: {sorted(unknown)}")
    return sorted(out, key=lambda p: (p["granted"], p["name"], p["to"]), reverse=True)


def notice(path: Path) -> list[dict]:
    """The half-year (or the two periods of 2017-2018) one notice of the gazette reports on."""
    page = path.read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(re.search(r'<div id="textoxslt">(.*)', page, re.S)[1])))
    t = t[t.rfind("lo siguiente"):]
    parts = [m.start() for m in re.finditer(r"[Pp]eriodo comprendido", t)]
    n = lambda pattern, s: (lambda m: int(m[1]) if m else None)(re.search(pattern + r"[^\d]{0,4}?(\d+)", s))  # noqa: E731
    count = lambda s: 0 if re.match(r"[\s:.\)]*Ninguno", s) else int(re.match(r"[\s:.]*(\d+)", s)[1]) if re.match(r"[\s:.]*(\d+)", s) else None  # noqa: E731
    out = []
    for i, a in enumerate(parts):
        s = t[a:parts[i + 1] if i + 1 < len(parts) else len(t)]
        dates = re.findall(r"(\d{1,2})(?:[/-]| de )(\d{1,2}|[a-z]+)(?:[/-]| de |\s)(\d{4})", s[:200])
        opened, _, solved = s[s.index("sancionadores incoados"):].partition("sancionadores resueltos")
        def by_law(chunk: str, law: str) -> int | None:
            m = re.search(rf"Ley {law}.*?(?:buen gobierno|Administración General del Estado)(.*)", chunk)
            return count(m[1]) if m else None
        single = re.match(r"sancionadores incoados(?: al cese\. De cese)?[\s:.]*(\d+)", opened)
        end_year = dates[1][2] if len(dates) > 1 else dates[0][2]
        out.append({"id": path.stem, "text": re.sub(r"\s+", " ", s[:60]), "year": int(end_year),
                    "half": 1 if re.search(r"(?:30[/-]0?6|30 de junio|31-5-|31[/-]0?5)", s[:120]) else 2,
                    "in_office": n(r"en activo a \d{1,2}(?:[/-]\d{1,2}[/-]\d{4}| de [a-z]+ de \d{4})", s), "left_assets": n(r"bienes al cese", s),
                    "left_activities": n(r"actividades al cese(?: de primera actividad)?", s), "changes": n(r"cambio de actividad", s),
                    "opened_office": int(single[1]) if single else by_law(opened, "3/2015"), "opened_transparency": None if single else by_law(opened, "19/2013"),
                    "solved_office": by_law(solved, "3/2015"), "solved_transparency": by_law(solved, "19/2013"),
                    "says_who_failed": bool(re.search(r"han presentado sus declaraciones en los plazos|no han? cumplido|incumplid", s))})
    return out


def in_ibex(p: dict) -> bool:
    since, until = IBEX.get(p["group"] or p["to"], ("9999", ""))
    return p["type"] in (*COMPANIES, "medios") and since <= p["granted"] and (not until or p["granted"] < until)


def ministers(day: str) -> dict[str, int]:
    """Ministers who left the Government from January 2014 to `day`, by prime minister.

    La Moncloa lists every cabinet since December 2011, and nobody left the first one before April 2014. A name can come
    long in one list and short in the next ("Fátima Báñez García", "María Fátima Báñez García"): same person when one
    is contained in the other."""
    cabinets: list[tuple[str, list[set[str]]]] = []
    for c in CABINETS:
        page = re.sub(r"<(script|style).*?</\1>", " ", (RAW / f"moncloa-{c}.html").read_text(encoding="utf-8", errors="replace"), flags=re.S)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(?:p|li|h\d|div|td|tr|figcaption)>", "\n", page)))
        for line in re.sub(r"[ \t\xa0\r\u200b]+", " ", text).split("\n"):
            line = line.strip(" •")
            head = re.match(r"(?:Gabinete|Gobierno) (?:desde|del?) (?:el )?(?:(\d{1,2}) de )?(" + "|".join(MONTHS) + r")\b.*?(\d{4})", line)
            if head and len(line) < 120:
                cabinets.append((f"{head[3]}-{MONTHS.index(head[2]) + 1:02d}-{int(head[1] or 1):02d}", []))
            elif cabinets and re.match(r"(?:Vicepresident[ea]|Ministr[oa])\b.", line):
                name = re.split(r": |, ", re.sub(r" ?El BOE publica.*", "", line).rstrip(" .*"))[-1]
                # a vacant ministry has no name after it: "Ministro de Industria, Energía y Turismo"
                if re.match(r"(?!Asume|Ministr|Vicepres)[A-ZÁÉÍÓÚÑ]\S+ \S+", name) and name.count(" ") < 8 and not re.search(r"Turismo|Igualdad|Sociales|Cultura|Territorial", name):
                    cabinets[-1][1].append({w for w in plain(name).split() if w not in ("DE", "DEL", "LA", "I", "Y", "E")})
    if [d for d, _ in cabinets] != sorted(d for d, _ in cabinets) or any(len(m) < 7 for _, m in cabinets):
        raise SystemExit(f"cabinets misread: {[(d, len(m)) for d, m in cabinets]}")
    cabinets = [c for c in cabinets if c[0] <= day]
    same = lambda a, b: a <= b or b <= a  # noqa: E731
    left: list[tuple[set[str], str]] = []
    for since, members in cabinets:
        for m in members:
            if not any(same(m, x) for x in cabinets[-1][1]) and not any(same(m, x) for x, _ in left):
                left.append((m, "Rajoy" if since < "2018-06-02" else "Sánchez"))
    return dict(Counter(g for _, g in left))


def groups(rows: list[dict]) -> list[dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for p in rows:
        by[p["group"] or p["to"]].append(p)
    out = [{"name": g, "type": Counter(p["type"] for p in ps).most_common(1)[0][0], "permits": len(ps), "people": len({p["id"] for p in ps})} for g, ps in by.items()]
    return sorted(out, key=lambda g: (-g["people"], -g["permits"], g["name"]))


def defence_contracts() -> dict:
    """What the Ministry of Defence awarded since 2024 to the companies its former officials went to. direct_eur: awarded
    by negotiation without a public notice (code 3 of the platform)."""
    con = duckdb.connect(str(DB), read_only=True)
    base = "from lots l join tenders t using (entry_id) where l.y >= 2024 and l.awarded <= current_date and list_contains(t.parents,'Ministerio de Defensa')"
    sums = "count(*), coalesce(sum(l.money),0), coalesce(sum(l.money) filter (l.proc = '3'),0), count(*) filter (l.offers = 1)"
    out = {}
    for name, nifs in DEFENCE.items():
        n, eur, direct, alone = con.execute(f"select {sums} {base} and not {UTE} and l.wnif in ({','.join('?' * len(nifs))})", list(nifs)).fetchone()
        out[name] = {"awards": n, "eur": round(eur), "direct_eur": round(direct), "one_bidder": alone}
    first, last = con.execute(f"select min(l.awarded), max(l.awarded) {base}").fetchone()
    total, eur, direct, alone = con.execute(f"select {sums} {base}").fetchone()
    ute = con.execute(f"select {sums} {base} and {UTE}").fetchone()
    con.close()
    return {"by": out, "from": str(first), "to": str(last), "awards": total, "eur": round(eur), "direct_eur": round(direct), "one_bidder": alone, "ute_awards": ute[0], "ute_eur": round(ute[1])}


def paid(rows: list[dict]) -> dict:
    """Compensation after leaving office against permits: how long the payment goes on after each permit."""
    mine: dict[str, list[dict]] = defaultdict(list)
    for p in rows:
        mine[p["id"]].append(p)
    people, inside = set(), []
    entries = sheet(RAW / "indemnizaciones.xlsx")
    for r in entries:
        v = list(r.values())
        who = plain(v[0])
        dates = [iso(x) for x in v if re.fullmatch(r"\d{2}/\d{2}/\d{4}", x)]
        if who not in mine or len(dates) < 3:
            continue
        people.add(who)
        start, end = dates[1], dates[2]
        inside += [(dt.date.fromisoformat(end) - dt.date.fromisoformat(p["granted"])).days for p in mine[who] if start <= p["granted"] <= end]
    return {"paid": len({plain(list(r.values())[0]) for r in entries}), "both": len(people), "inside": len(inside), "within_60": sum(d <= 60 for d in inside), "days": sorted(inside)}


def write_csv(path: Path, head: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def main() -> int:
    rows = permits()
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    page = html.unescape((RAW / "portal-autorizaciones.html").read_text(encoding="utf-8", errors="replace"))
    said = re.search(r"actualizada a (\d{2}/\d{2}/\d{4}) con información hasta ([a-z]+) de (\d{4})", page)
    halves = sorted((h for f in RAW.glob("BOE-A-*.html") for h in notice(f)), key=lambda h: (h["year"], h["half"]))
    if [(h["year"], h["half"]) for h in halves] != [(y, s) for y in range(2015, halves[-1]["year"] + 1) for s in (1, 2) if (y, s) <= (halves[-1]["year"], halves[-1]["half"])]:
        raise SystemExit(f"half-years out of order: {[(h['year'], h['half']) for h in halves]}")
    people = {p["id"] for p in rows}
    days = [p["days"] for p in rows]
    since = {p["id"] for p in rows if p["left"] >= "2015-01-01" and p["left"] <= f"{halves[-1]['year']}-{'06-30' if halves[-1]['half'] == 1 else '12-31'}"}
    first: dict[str, int] = {}
    for p in rows:
        first[p["id"]] = min(first.get(p["id"], 9999), p["days"])
    for p in rows:
        p["ibex"] = in_ibex(p)
    ibex = [p for p in rows if p["ibex"]]
    tally = lambda field, names: [{"id": k, "name": n, "permits": sum(p[field] == k for p in rows), "people": len({p["id"] for p in rows if p[field] == k})} for k, n in names.items()]  # noqa: E731
    cross = {o: {t: len({p["id"] for p in rows if p["origin"] == o and p["type"] == t}) for t in TYPES} for o in ORIGINS}
    data = {
        "meta": {"updated": iso(said[1]), "through": f"{said[2]} de {said[3]}", "retrieved": manifest["autorizaciones.xlsx"]["retrieved"][:10], "first": rows[-1]["granted"], "last": rows[0]["granted"],
                 "permits": len(rows), "people": len(people), "median_days": statistics.median(days), "before": sum(d < 0 for d in days), "in_30": sum(d <= 30 for d in days),
                 "in_90": sum(d <= 90 for d in days), "after_two_years": sum(d > 730 for d in days), "back": sum(p["back"] for p in rows), "back_people": len({p["id"] for p in rows if p["back"]}),
                 "first_before": sum(d <= 0 for d in first.values()), "first_30": sum(d <= 30 for d in first.values()), "first_90": sum(d <= 90 for d in first.values()),
                 "companies_people": len({p["id"] for p in rows if p["type"] in COMPANIES}), "ibex_people": len({p["id"] for p in ibex}), "ibex_permits": len(ibex),
                 "ministers_left": ministers(rows[0]["granted"]), "since_2015": len(since), "departures": sum(h["left_assets"] for h in halves)},
        "years": sorted(Counter(int(p["granted"][:4]) for p in rows).items()),
        "types": tally("type", TYPES), "origins": tally("origin", ORIGINS), "cross": cross, "groups": [g for g in groups(rows) if g["people"] >= 2],
        "halves": [{k: v for k, v in h.items() if k != "text"} for h in halves], "defence": defence_contracts(), "paid": paid(rows),
        "rows": [{k: p[k] for k in ("name", "post", "ministry", "origin", "left", "to", "group", "type", "back", "granted", "days", "gov", "ibex")} for p in rows],
    }
    SITE.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    write_csv(OPEN / "autorizaciones.csv", ["nombre", "cargo", "ministerio", "origen", "fecha_cese", "destino", "grupo", "tipo_destino", "empresa_del_ibex35", "vuelve_a_su_empleo", "fecha_autorizacion", "dias_desde_el_cese"],
              [[p["name"], p["post"], p["ministry"], ORIGINS[p["origin"]], p["left"], p["to"], p["group"], TYPES[p["type"]], "sí" if p["ibex"] else "no", "sí" if p["back"] else "no", p["granted"], p["days"]] for p in rows])
    write_csv(OPEN / "vigilancia.csv", ["anio", "semestre", "altos_cargos_en_activo", "declaraciones_bienes_al_cese", "declaraciones_actividades_al_cese", "cambios_de_actividad", "expedientes_ley_alto_cargo", "resueltos_ley_alto_cargo",
                                        "expedientes_ley_transparencia", "resueltos_ley_transparencia", "dice_cuantos_incumplieron", "boe"],
              [[h["year"], h["half"], h["in_office"], h["left_assets"], h["left_activities"], h["changes"], h["opened_office"], h["solved_office"], h["opened_transparency"], h["solved_transparency"],
                "sí" if h["says_who_failed"] else "no", f"https://www.boe.es/diario_boe/txt.php?id={h['id']}"] for h in halves])
    print(json.dumps({k: data[k] for k in ("meta", "years", "types", "origins", "paid", "defence")}, ensure_ascii=False, indent=1))
    print(*[f"{h['year']}S{h['half']} {h['id']} {h['in_office']} {h['left_assets']} {h['opened_office']} {h['solved_office']} {h['opened_transparency']} {h['solved_transparency']} {h['says_who_failed']}" for h in halves], sep="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
