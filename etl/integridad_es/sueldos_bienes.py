"""What members of the Government said they owned and owed, from the yearly notices of the gazette since 2009.

`government()` returns one row per published declaration of a president, vice-president or minister. Three layouts:

- 2009 to 2014: a paragraph per line, with property, everything else, the total and debts.
- 2018: the same tables printed as pictures of pages. sueldos_gobierno_2018.csv holds the figures of the members of the
  Government, read from the picture whose number it gives and compared with two automatic readings of it.
- 2019 on: one table per person with six kinds of assets and debts.

The notices have no dates: they only say who took office and who left in the period. The date here is that of the
cabinet of La Moncloa where the person comes in, changes post or goes out, matched by the name of the post.
`gaps()` lists arrivals and departures without a published declaration.
"""
from __future__ import annotations

import csv
import html
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/sueldos"
CHECKED = Path(__file__).with_name("sueldos_gobierno_2018.csv")
ASSETS = ("inmuebles", "cuentas", "negociadas", "no_negociadas", "seguros", "otros")
OLD = ("BOE-A-2009-16468", "BOE-A-2010-14925", "BOE-A-2011-15351", "BOE-A-2012-11543", "BOE-A-2013-9449", "BOE-A-2014-9682")
SCANNED = "BOE-A-2018-13218"
NEW = ("BOE-A-2019-4130", "BOE-A-2020-4191", "BOE-A-2021-4751", "BOE-A-2022-5049", "BOE-A-2023-8164", "BOE-A-2024-6410", "BOE-A-2025-5822", "BOE-A-2026-7339")
# Arrivals and departures each notice covers, as each notice says
PERIOD = {"BOE-A-2009-16468": ("2008-04-01", "2009-06-30"), "BOE-A-2010-14925": ("2009-07-01", "2010-06-30"), "BOE-A-2011-15351": ("2010-07-01", "2011-06-30"),
          "BOE-A-2012-11543": ("2011-07-01", "2012-06-30"), "BOE-A-2013-9449": ("2012-07-01", "2013-06-30"), "BOE-A-2014-9682": ("2013-07-01", "2014-06-30"),
          SCANNED: ("2014-07-01", "2018-06-30"), "BOE-A-2019-4130": ("2018-07-01", "2018-12-31")} | {i: (f"{i[6:10] and int(i[6:10]) - 1}-01-01", f"{int(i[6:10]) - 1}-12-31") for i in NEW[1:]}
INVESTITURES = ("2016-11-04", "2020-01", "2023-11-21")       # first cabinet of each Government formed by a president already in office
CABINETS = ("ixlegislatura", "xlegislatura", "xi-legislatura", "xii-legislatura", "xiiilegislatura", "xiv_legislatura", "xv_legislatura")
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
UNREADABLE = {("BOE-A-2025-5822", "550.0000")}      # 550 or 550,000: the person is left out of every total
SMALL = {"DE", "DEL", "LA", "LAS", "LOS", "I", "Y", "E", "EL", "PARA", "CON", "EN"}
# The same person written differently in the gazette and in the pages of La Moncloa
NAMES = {"Elena Espinosa Mangada": "Elena Espinosa Mangana", "Trinidad Jiménez García- Herrera": "Trinidad Jiménez García-Herrera", "Carmen María Chacón Piqueras": "Carme Chacón Piqueras",
         "BORRELL FONTELLES, JOSÉ": "Josep Borrell Fontelles", "DUQUE DUQUE, PEDRO FCO": "Pedro Francisco Duque Duque", "GONZÁLEZ LAYA, MARÍA ARÁNZAZU": "Arancha González Laya"}


def words(text: str) -> set[str]:
    t = unicodedata.normalize("NFKD", text.upper().replace("M.ª", "MARIA")).encode("ascii", "ignore").decode()
    return {w for w in re.sub(r"[^A-Z ]", " ", t).split() if w not in SMALL}


def same(a: set[str], b: set[str]) -> bool:
    return a <= b or b <= a


def clean(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def number(text: str) -> float | None:
    """"1.234.567,89 €*" -> 1234567.89, "–" -> None. The gazette sometimes prints three decimals or a full stop for the comma ("517.573.90")."""
    sign = -1 if re.match(r"\s*-\d", text) else 1
    t = re.sub(r"[\s€*:–—‒-]|euros?|Sin valor al rescate", "", text).strip(".")
    if not t:
        return None
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+[.,]\d{1,2}", t):
        return sign * float(re.sub(r"[.,](?=\d{3})", "", t).replace(",", "."))
    m = re.fullmatch(r"(\d{1,3}(?:\.\d{3})*|\d+)(?:,(\d{1,3}))?", t)
    if not m:
        raise ValueError(text)
    return sign * float(f"{m[1].replace('.', '')}.{m[2] or 0}")


def body(notice: str) -> str:
    s = (RAW / f"{notice}.xml").read_text(encoding="utf-8")
    return s[s.index("<texto>"):]


def old_layout(notice: str) -> list[dict]:
    out: list[dict] = []
    kinds = {r"1\. Bienes inmuebles[^:]*:(.*)": "inmuebles", r"2\. Valor total de otros bienes[^:]*:(.*)": "resto", r"3\. Total[^:]*:(.*)": "total",
             r"(?i)II\W{0,3}Pasivo[^(\d–]*(?:\([^)]*\))?[\s:.]*(.*)": "pasivo"}
    for m in re.finditer(r"<p[^>]*>(.*?)</p>", body(notice), re.S):
        line = clean(m[1])
        post, name = (re.match(rf"(?i){k}\s*:\s*(.*)", line) for k in ("cargo", "nombre"))
        if post:
            out.append({"notice": notice, "post": post[1].strip(" ."), "v": {}})
        elif out and name:
            out[-1]["name"] = name[1].strip(" .")
        elif out:
            for pattern, kind in kinds.items():
                k = re.match(pattern, line)
                if k:
                    out[-1]["v"][kind] = number(k[1])
            if "herencia" in line:
                out[-1]["inherited"] = True
    for r in out:
        r["left"] = bool(re.match(r"Ex[ -]", r["post"]))
        r["post"] = re.sub(r"^Ex[ -]", "", r["post"])
    return out


def kind_of(label: str) -> str | None:
    """Kind of asset of one line of the tables. "Entidades jurídicas negociadas" is a misprint: the gazette corrected it to "no negociadas" in 2021."""
    t = label.lower()
    for pattern, kind in ((r"inmuebles", "inmuebles"), (r"dep[oó]sitos", "cuentas"), (r"no negociadas|fondos propios", "no_negociadas"), (r"patrimonial|negociadas", "negociadas"),
                          (r"seguros", "seguros"), (r"dem[aá]s bienes", "otros"), (r"pasivo", "pasivo")):
        if re.search(pattern, t):
            return kind
    return None


def new_layout(notice: str) -> list[dict]:
    out: list[dict] = []
    left = False
    for m in re.finditer(r"<table.*?</table>|<p[^>]*>(.*?)</p>", body(notice), re.S):
        if m[0].startswith("<table"):
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", m[0], re.S):
                cells = [clean(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
                kind = kind_of(cells[0]) if len(cells) > 1 and out else None
                if kind and (notice, cells[1]) in UNREADABLE:
                    out[-1]["unreadable"] = True
                elif kind:
                    out[-1]["v"][kind] = number(cells[1])
            continue
        line = clean(m[1])
        heading = re.match(r"ALTOS CARGOS (CESADOS|NOMBRADOS)", line)
        if heading:
            left = heading[1] == "CESADOS"
        elif re.match(r"(?i)apellidos y nombre", line):
            out.append({"notice": notice, "name": re.sub(r"(?i)^apellidos y nombre\s*:?\s*", "", line).strip(" ."), "left": left, "v": {}, "post": ""})
        elif out and re.match(r"(?i)(cese|nombramiento|toma|cargo)\b", line):
            out[-1]["post"] = re.sub(r"(?i)^\w+\s*:?\s*", "", line).strip(" .")
    return out


def checked() -> list[dict]:
    with CHECKED.open(encoding="utf-8") as f:
        return [{"notice": SCANNED, "page": int(r["imagen"]), "name": r["nombre"], "post": r["cargo"], "left": r["seccion"] == "cesados", "date": r["fecha"], "inherited": r["nota"] == "herencia",
                 "v": {k: float(r[k]) if r[k] else None for k in (*ASSETS, "resto", "total", "pasivo")}} for r in csv.DictReader(f)]


def cabinets() -> list[tuple[str, list[tuple[str, str]]]]:
    """Every cabinet since April 2008: (first day, or month when the page gives no day, [(name, post)]), from the pages of La Moncloa."""
    out: list[tuple[str, list[tuple[str, str]]]] = []
    for c in CABINETS:
        page = re.sub(r"<(script|style).*?</\1>", " ", (RAW / f"moncloa-{c}.html").read_text(encoding="utf-8", errors="replace"), flags=re.S)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(?:p|li|h\d|div|td|tr|figcaption)>", "\n", page)))
        for line in re.sub(r"[ \t\xa0\r\u200b]+", " ", text).split("\n"):
            line = line.strip(" •")
            head = re.match(r"(?:Gabinete|Gobierno) (?:desde|del?) (?:el )?(?:(\d{1,2}) de )?(" + "|".join(MONTHS) + r")\b.*?(\d{4})", line)
            if head and len(line) < 120:
                out.append((f"{head[3]}-{MONTHS.index(head[2]) + 1:02d}" + (f"-{int(head[1]):02d}" if head[1] else ""), []))
            elif line == "Gobierno en funciones de la XIII Legislatura":
                out.append(("2019-05-21", []))
            elif out and re.match(r"(?:Vicepresident[ea]|Minist(?:r[oa]|erio)|President[ea] del Gobierno)\b.", line):
                line = re.sub(r" ?El BOE publica.*|\. Asume,? .*| y funciones de portavoz.*", "", line).rstrip(" .*")
                name = re.split(r": |, ", line)[-1]
                # a vacant ministry has no name after it: "Ministro de Industria, Energía y Turismo"
                if re.match(r"(?!Asume|Ministr|Vicepres|President)[A-ZÁÉÍÓÚÑ]\S+ \S+", name) and name.count(" ") < 8 and not re.search(r"Turismo|Igualdad|Sociales|Cultura|Territorial", name):
                    out[-1][1].append((NAMES.get(name, name), line[:-len(name)].strip(" ,:")))
    i = next(i for i, (day, _) in enumerate(out) if day == "2019-05-21")
    out.insert(i + 1, ("2019-11-30", [m for m in out[i][1] if m[0] != "Josep Borrell Fontelles"]))    # footnote of the same page
    for (_, last), (_, now) in zip(out, out[1:]):
        if not any(p.startswith("President") for _, p in now):      # some lists only have the ministers
            now.insert(0, next(m for m in last if m[1].startswith("President")))
    if [d for d, _ in out] != sorted(d for d, _ in out) or any(not 10 < len(m) < 25 or len({n for n, _ in m}) != len(m) for _, m in out):
        raise SystemExit(f"cabinets misread: {[(d, len(m)) for d, m in out]}")
    return out


def careers() -> list[dict]:
    """One entry per person: name, arrivals (`in`) and departures (`out`) as (day, post, whether they were in the Government already or stay in it)."""
    people: list[dict] = []
    before: dict[int, tuple[str, set[str]]] = {}
    for day, members in cabinets():
        now: dict[int, tuple[str, set[str]]] = {}
        for name, post in members:
            k = find(people, name)
            if k is None:
                people.append({"name": name, "words": words(name), "in": [], "out": [], "first": day, "led": "Zapatero" if day < "2011-12" else "Rajoy" if day < "2018-06" else "Sánchez"})
                k = len(people) - 1
            if len(name) > len(people[k]["name"]):
                people[k] |= {"name": name, "words": words(name)}
            now[k] = (post, words(post))
        for k, (post, w) in now.items():
            if k not in before or before[k][1] != w:
                people[k]["in"].append((day, post, k in before))
        for k, (post, w) in before.items():
            if k not in now or now[k][1] != w:
                people[k]["out"].append((day, post, k in now))
        before = now
    for k, p in enumerate(people):
        p["in_office"] = k in before
        p["post"] = before[k][0] if k in before else p["out"][-1][1]
    return people


def find(people: list[dict], name: str) -> int | None:
    w = words(NAMES.get(name, name))
    return next((k for k, p in enumerate(people) if same(p["words"], w)), None)


def total(v: dict) -> float:
    """Declared assets. The six kinds added up, or property plus the rest in the old layout."""
    parts = [v.get(k) or 0 for k in (*ASSETS, "resto")]
    return round(sum(parts), 2)


def within(day: str, r: dict) -> bool:
    """Whether a day (or month) is in the period of the notice. The one of 2018 has a first part with the old layout, until the new form of June 2015."""
    start, end = PERIOD[r["notice"]]
    if r["notice"] == SCANNED:
        start, end = (start, "2015-06") if r["v"]["resto"] is not None else ("2015-06", end)
    return start[:7] <= day[:7] <= end[:7]


def government(people: list[dict] | None = None) -> list[dict]:
    """Published declarations of members of the Government, oldest first."""
    people = people or careers()
    out = []
    for r in [x for n in OLD for x in old_layout(n)] + checked() + [x for n in NEW for x in new_layout(n)]:
        if not re.match(r"(?i)(vicepresident[ea]\b.*(gobierno|ministr)|vicepresident[ea] (primer|segund|tercer|cuart)|ministr[oa] |president[ea] del gobierno$)", r["post"]):
            continue
        who = find(people, r["name"])
        if who is None:
            raise SystemExit(f"{r['notice']}: {r['name']} ({r['post']}) is in no cabinet")
        moves = [m for m in people[who]["out" if r["left"] else "in"] if within(m[0], r)]
        best = max(moves, key=lambda m: (len(words(m[1]) & words(r["post"])), m[0]), default=None)
        # same minister, same ministry, new Government: a declaration on leaving and another on coming back
        day = r.get("date") or (best[0] if best else next(d for d in INVESTITURES if within(d, r)))
        out.append(r | {"who": who, "date": day, "assets": total(r["v"]), "debts": r["v"].get("pasivo") or 0.0})
    return out


def everyone() -> list[dict]:
    """All senior officials in the notices printed as text (2009-2014 and 2019 on), with the corrections printed later. Only for totals: no names leave here."""
    rows = [x for n in OLD for x in old_layout(n)] + [x for n in NEW for x in new_layout(n)]
    fix = {("BOE-A-2019-4130", "BRAVO RIVERA, JUAN"): {"otros": None}, ("BOE-A-2021-4751", "ALLUÉ BUIZA, ÁNGEL"): {"seguros": 116072.95, "otros": 30500.0}, ("BOE-A-2023-8164", "AZNAR CANO, ISMAEL"): {"cuentas": 516091.53}}
    done = set()
    for r in rows:
        k = (r["notice"], r["name"].upper())
        if k in fix:
            r["v"].update(fix[k])
            done.add(k)
    if done != set(fix):
        raise SystemExit(f"corrections without a row: {set(fix) - done}")
    return rows


def gaps(people: list[dict], rows: list[dict]) -> list[tuple[str, str, str]]:
    """Arrivals in the Government and final departures, in the periods the notices cover, without a declaration: (name, day, "in"/"out")."""
    out = []
    last = max(e for _, e in PERIOD.values())
    for k, p in enumerate(people):
        for way, left in (("in", False), ("out", True)):
            for day, _, stays in p[way]:
                if not stays and "2009-07" <= day[:7] <= last[:7] and not any(r["who"] == k and r["left"] is left and within(day, r) for r in rows):
                    out.append((p["name"], day, way))
    return out


if __name__ == "__main__":
    folk = careers()
    found = government(folk)
    print(len(folk), "people,", len(found), "declarations")
    for r in found:
        print(r["notice"][6:], "out" if r["left"] else "in ", r["date"], folk[r["who"]]["name"], "|", r["post"][:50], "|", r["assets"], r["debts"])
    print("without declaration:", *gaps(folk, found), sep="\n  ")
