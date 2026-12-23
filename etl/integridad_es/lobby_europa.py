"""Brussels: Spanish organisations in the EU Transparency Register, next to every other country of the Union.

Input: the raw files of lobby_fetch.py (register, accredited people, meetings of the Commission since December 2014).
Output of `build()`: one dict for the pages, the rows of two open tables and a lookup of names.

What each number is:
- country: where the organisation says its head office is, never its Brussels office;
- people: persons with a valid pass for the European Parliament, counted per organisation. Their names are in the
  source and are never read into the output;
- cost: a range the organisation declares for its last closed year. Only those that defend their own interests declare
  it; the ones that say they represent no commercial interest declare their WHOLE budget, and consultancies the fees
  of each client. The three are never mixed;
- meetings: pairs of one organisation and one meeting. The country of an organisation comes from today's register, so
  those that have left it count in no country (`fuera`).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

RAW = Path("etl/data/raw/integridad/lobby")
# Country name in the register -> (Eurostat code, Spanish name).
EU27 = {
    "BELGIUM": ("BE", "Bélgica"), "BULGARIA": ("BG", "Bulgaria"), "CZECH REPUBLIC": ("CZ", "Chequia"), "DENMARK": ("DK", "Dinamarca"), "GERMANY": ("DE", "Alemania"),
    "ESTONIA": ("EE", "Estonia"), "IRELAND": ("IE", "Irlanda"), "GREECE": ("EL", "Grecia"), "SPAIN": ("ES", "España"), "FRANCE": ("FR", "Francia"), "CROATIA": ("HR", "Croacia"),
    "ITALY": ("IT", "Italia"), "CYPRUS": ("CY", "Chipre"), "LATVIA": ("LV", "Letonia"), "LITHUANIA": ("LT", "Lituania"), "LUXEMBOURG": ("LU", "Luxemburgo"), "HUNGARY": ("HU", "Hungría"),
    "MALTA": ("MT", "Malta"), "NETHERLANDS": ("NL", "Países Bajos"), "AUSTRIA": ("AT", "Austria"), "POLAND": ("PL", "Polonia"), "PORTUGAL": ("PT", "Portugal"), "ROMANIA": ("RO", "Rumanía"),
    "SLOVENIA": ("SI", "Eslovenia"), "SLOVAKIA": ("SK", "Eslovaquia"), "FINLAND": ("FI", "Finlandia"), "SWEDEN": ("SE", "Suecia")}
CATEGORY = {
    "Companies & groups": "Empresas", "Non-governmental organisations, platforms and networks and similar": "ONG y redes", "Trade and business associations": "Patronales y asociaciones de empresas",
    "Other organisations, public or mixed entities": "Entidades públicas o mixtas", "Trade unions and professional associations": "Sindicatos y asociaciones profesionales", "Professional consultancies": "Consultoras",
    "Think tanks and research institutions": "Centros de estudios e investigación", "Academic institutions": "Universidades y centros docentes", "Associations and networks of public authorities": "Redes de administraciones",
    "Law firms": "Bufetes", "Self-employed individuals": "Profesionales por cuenta propia", "Organisations representing churches and religious communities": "Entidades religiosas",
    "Entities, offices or networks established by third countries": "Oficinas de terceros países"}
OWN, NONE, CLIENTS = "Promotes their own interests or the collective interests of their members", "Does not represent commercial interests", "Advances interests of their clients"
FIELD = {
    "Environment": "Medio ambiente", "Research and innovation": "Investigación e innovación", "Business and industry": "Empresa e industria", "Climate action": "Clima", "Energy": "Energía",
    "Digital economy and society": "Economía digital", "Education and training": "Educación", "Single market": "Mercado único", "Trade": "Comercio exterior", "Public health": "Salud pública", "Competition": "Competencia",
    "Transport": "Transporte", "International co-operation and development": "Cooperación internacional", "Agriculture and rural development": "Agricultura", "Employment and social affairs": "Empleo y asuntos sociales",
    "Consumers": "Consumo", "Economy, finance and the euro": "Economía y euro", "Institutional affairs": "Asuntos institucionales", "Food safety": "Seguridad alimentaria", "Taxation": "Impuestos",
    "Banking and financial services": "Banca y servicios financieros", "Maritime affairs and fisheries": "Pesca y mar", "Migration and asylum": "Migración y asilo", "Justice and fundamental rights": "Justicia y derechos"}
FILES = {"ue_reuniones_1419.xlsx": "comisarios", "ue_reuniones_1924.xlsx": "comisarios", "ue_reuniones_2429.xlsx": "comisarios", "ue_reuniones_directivos.xlsx": "directivos"}
HIDDEN = "Profesional por cuenta propia (nombre no publicado aquí)"
# Key of the Catalan agenda -> id in the EU register: same organisation, compared one by one on 23-12-2026 (name and
# city). Subsidiaries are not linked to their parent (Telefónica Soluciones is not Telefónica, S.A.).
SAME = {
    "56": "137768850921-45", "13": "750892217854-01", "pimec": "344851833626-92", "705": "47504237466-74", "1740": "7956088102535-83", "204": "233570428373-49", "160": "100570852691-36", "1271": "644159123154-39",
    "1725": "660012445324-07", "foment": "188439935936-53", "214": "709170021493-26", "196": "412366615831-33", "866": "974134437992-44", "177": "1291657103017-43", "2681": "904141796321-95", "1297": "591491296344-20",
    "961": "953427147980-05", "489": "893936110764-91", "1705": "4509230101495-40", "4305": "911025216553-30", "1213": "090350412968-04", "4028": "929105420022-86", "3453": "812671994485-45", "3650": "67833029261-54",
    "3877": "2647185105106-30", "PRE_2025_EXP_REGI_GINTER006844": "465669226708-69", "5982": "055017716307-39", "737": "451979836829-29", "470": "932962847760-35", "provacuno": "732003939513-12", "3782": "574396814111-25",
    "695": "208351410839-33", "294": "769898722182-72", "3189": "4983061100417-91", "742": "735762730933-66", "PRE_2025_EXP_REGI_GINTER006697": "066035452247-67", "1360": "707229945607-44"}
# A range that looks like the whole budget and not the cost of lobbying: 900,000 euros or more, and yet nobody with a
# pass for the Parliament and no meeting with the Commission. Left out of the sums and of the ranking, and counted.
DOUBTFUL = 900_000


KEEP_CAPS = {"SA", "SL", "SAU", "SLU", "CEOE", "ONCE", "BBVA", "ISMS", "SEOPAN", "RENFE", "IDOM", "CSIC", "IT", "S.A.", "S.L.", "S.A.U.", "S.L.U.", "GMV", "UTE", "EMAS", "ADIF", "ASAJA", "COAG", "UPA", "CEPYME", "AECOC", "FIAB",
             "ACS", "FCC", "OHLA", "EIT", "ISMAEL", "II", "TIC", "ICT", "AEB", "CECA", "UNESPA", "AEDAS", "PROVACUNO", "SEO", "WWF", "CERMI", "CV", "NTT", "FAMMA-COCEMFE", "AERTE"}


def accents(name: str) -> str:
    """The register drops many Spanish accents. Only endings and words that no other language in it shares."""
    name = re.sub(r"(?<=[a-z])cion\b", "ción", name)
    name = re.sub(r"\b(E|e)span(a|ol|ola|oles|olas)\b", r"\1spañ\2", name)
    return re.sub(r"\bTelefonica\b", "Telefónica", name)


def tidy(name: str) -> str:
    """'BANCO BILBAO VIZCAYA ARGENTARIA' -> 'Banco Bilbao Vizcaya Argentaria': names written all in capitals are hard to read."""
    letters = [c for c in name if c.isalpha()]
    if not letters or sum(c.isupper() for c in letters) < .8 * len(letters) or len(letters) <= 6:
        return accents(name)
    small = {"DE", "DEL", "LA", "LAS", "LOS", "EL", "Y", "E", "EN", "PARA", "POR", "A", "AL", "CON", "I", "DELS", "LES", "PER", "D", "L"}
    out = []
    for i, w in enumerate(name.split()):
        bare = w.strip("(),.;-«»\"")
        if re.match(r"[DL]['’]\w", w):
            out.append((w[:2].lower() if i else w[:2]) + w[2] + w[3:].lower())
            continue
        out.append(w if w.strip("(),;") in KEEP_CAPS or bare in KEEP_CAPS or re.fullmatch(r"[IVX]{2,}", bare) else w.lower() if i and bare in small else w[0] + w[1:].lower() if w[0].isalpha() else w[:2] + w[2:].lower())
    return accents(" ".join(out))


def cost_range(text: str) -> tuple[int, int] | None:
    """'10 000 - 24 999' -> (10000, 24999); '<10 000' -> (0, 9999); '>= 10 000 000' -> (10000000, 10000000)."""
    n = [int(re.sub(r"\D", "", p)) for p in str(text).split("-") if re.search(r"\d", p)]
    if not n:
        return None
    if "<" in str(text):
        return 0, n[0] - 1
    return n[0], n[-1]


def fields(text: str) -> list[str]:
    """The list comes separated by commas, and one of the names has a comma inside."""
    t = re.sub(r"Economy,\s*finance and the euro", "Economy; finance and the euro", text or "")
    return [f.strip().replace(";", ",") for f in t.split(",") if f.strip()]


def register(path: Path = RAW / "ue_registro.xls") -> list[dict]:
    """Organisation-level columns only: addresses and phones are not read."""
    import xlrd
    s = xlrd.open_workbook(str(path), on_demand=True).sheet_by_index(0)
    head = [str(v).strip() for v in s.row_values(0)]
    want = {"id": "Identification Number", "alta": "Registration date", "cat": "Category of registration", "name": "Name", "acronym": "Acronym", "city": "Head office city", "country": "Head office country",
            "eu_country": "EU office country", "fte": "Members FTE", "fields": "Field of interest", "interest": "Interests represented", "new": "Newly formed entity",
            "cost": "Annual cost for register activity or total budget", "year": "Closed year end"}
    col = {k: head.index(v) for k, v in want.items()}
    out = []
    for i in range(1, s.nrows):
        r = {k: str(s.cell_value(i, c)).strip() for k, c in col.items()}
        d, m, y = r["alta"].split("/")
        out.append({**r, "name": re.sub(r"\s+", " ", r["name"]), "alta": f"{y}-{m}-{d}", "fields": fields(r["fields"])})
    return out


def accredited(path: Path = RAW / "ue_acreditados.xml") -> Counter:
    """People with a pass per organisation. The names in the file are skipped."""
    n: Counter = Counter()
    for _, el in ET.iterparse(path):
        if el.tag.rsplit("}", 1)[-1] == "accreditedPerson":
            n[next(c.text.strip() for c in el.iter() if c.tag.rsplit("}", 1)[-1] == "orgIdentificationCode")] += 1
            el.clear()
    return n


def iso(v) -> str:
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    m = re.match(r"(\d{2})[/-](\d{2})[/-](\d{4})", str(v)) or None
    return f"{m[3]}-{m[2]}-{m[1]}" if m else str(v)[:10]


def meetings() -> list[tuple[str, str, list[str]]]:
    """(day, comisarios|directivos, [register ids]) of every published meeting."""
    import openpyxl
    out = []
    for f, who in FILES.items():
        ws = openpyxl.load_workbook(RAW / f, read_only=True).active
        rows = ws.iter_rows(values_only=True)
        head = next(r for r in rows if r and any("register ID" in str(c) for c in r))
        ci, di = next(i for i, c in enumerate(head) if "register ID" in str(c)), next(i for i, c in enumerate(head) if "Date of meeting" in str(c))
        for r in rows:
            if r[ci]:
                out.append((iso(r[di]), who, sorted(set(re.findall(r"\d{5,}-\d{2}", str(r[ci]))))))
    return out


def population() -> dict[str, int]:
    d = json.loads((RAW / "eurostat_paises.json").read_text(encoding="utf-8"))
    ix = d["dimension"]["geo"]["category"]["index"]
    return {g: d["value"][str(i)] for g, i in ix.items() if str(i) in d["value"]}


def build() -> tuple[dict, dict[str, tuple[list[str], list[list]]], dict[str, dict]]:
    """(data for the pages, tables, {key of the Catalan agenda: its row in Brussels})."""
    reg, acc, meet, pop = register(), accredited(), meetings(), population()
    where = {r["id"]: r["country"] for r in reg}
    pairs: Counter = Counter()
    per_org: Counter = Counter()
    seen: dict[str, list[str]] = defaultdict(list)
    es_year: dict[str, Counter] = defaultdict(Counter)
    all_year: dict[str, Counter] = defaultdict(Counter)     # every country, and the ones no longer in the register
    es_meet = 0
    for day, who, ids in meet:
        for i in ids:
            pairs[where.get(i, "")] += 1
            per_org[i] += 1
            seen[i].append(day)
            all_year[day[:4]][who] += 1
            all_year[day[:4]][who + "_fuera"] += i not in where
            if where.get(i) == "SPAIN":
                es_year[day[:4]][who] += 1
        es_meet += any(where.get(i) == "SPAIN" for i in ids)
    by_country = defaultdict(list)
    for r in reg:
        by_country[r["country"]].append(r)

    def own_cost(rs: list[dict]) -> tuple[list[tuple[dict, tuple[int, int]]], list[dict]]:
        """(organisations with a credible cost, those left out)."""
        good, odd = [], []
        for r in rs:
            c = cost_range(r["cost"]) if r["interest"] == OWN else None
            if c and c[0] >= DOUBTFUL and not acc[r["id"]] and not per_org[r["id"]]:
                odd.append(r)
            elif c:
                good.append((r, c))
        return good, odd

    countries = []
    for c, (code, label) in EU27.items():
        rs = by_country[c]
        own = [x for _, x in own_cost(rs)[0]]
        countries.append({"pais": label, "codigo": code, "poblacion": pop[code], "organizaciones": len(rs), "por_millon": round(len(rs) / pop[code] * 1e6, 1), "acreditadas": sum(acc[r["id"]] for r in rs),
                          "acreditadas_millon": round(sum(acc[r["id"]] for r in rs) / pop[code] * 1e6, 1), "reuniones": pairs[c], "reuniones_por_org": round(pairs[c] / len(rs), 1),
                          "con_coste": len(own), "coste_min": sum(a for a, _ in own), "coste_max": sum(b for _, b in own)})
    countries.sort(key=lambda x: -x["por_millon"])
    eu_pop, eu_org = sum(c["poblacion"] for c in countries), sum(c["organizaciones"] for c in countries)

    es = by_country["SPAIN"]
    show = lambda r: HIDDEN if r["cat"] == "Self-employed individuals" else r["name"]  # noqa: E731
    cats = []
    for k in dict.fromkeys([*CATEGORY, *{r["cat"] for r in reg}]):
        a, b = [r for r in es if r["cat"] == k], [r for r in reg if r["cat"] == k]
        if a:
            cats.append({"tipo": CATEGORY.get(k, k), "es": len(a), "es_pct": round(100 * len(a) / len(es), 1), "todas_pct": round(100 * len(b) / len(reg), 1), "acreditadas": sum(acc[r["id"]] for r in a), "reuniones": sum(per_org[r["id"]] for r in a)})
    cats.sort(key=lambda x: -x["es"])
    good, odd = own_cost(es)
    own = [c for _, c in good]
    steps = [(0, 9999), (10000, 24999), (25000, 49999), (50000, 99999), (100000, 199999), (200000, 499999), (500000, 999999), (1000000, 10 ** 9)]
    bands = [[a, b if b < 10 ** 9 else None, sum(a <= c[0] <= b for c in own)] for a, b in steps]
    fld_es, fld_all = Counter(f for r in es for f in r["fields"]), Counter(f for r in reg for f in r["fields"])
    interests = [{"tema": FIELD.get(f, f), "es_pct": round(100 * n / len(es), 1), "todas_pct": round(100 * fld_all[f] / len(reg), 1)} for f, n in fld_es.most_common(16)]

    doubtful = {r["id"] for r in odd}

    def row(r: dict) -> dict:
        c = cost_range(r["cost"]) if r["interest"] == OWN else None
        return {"id": r["id"], "n": tidy(show(r)), "dudoso": r["id"] in doubtful, "tipo": CATEGORY.get(r["cat"], r["cat"]), "ciudad": r["city"].title() if r["city"].isupper() else r["city"], "alta": r["alta"], "coste": list(c) if c else None, "acr": acc[r["id"]],
                "reu": per_org[r["id"]], "ultima": max(seen[r["id"]]) if seen[r["id"]] else None}

    listed = sorted((row(r) for r in es), key=lambda x: (-x["reu"], -x["acr"], -(x["coste"] or [0])[0], x["n"]))
    since = Counter(r["alta"][:4] for r in es)
    data = {
        "total": len(reg), "es": len(es), "ue27": eu_org, "paises": countries, "ue27_por_millon": round(eu_org / eu_pop * 1e6, 1), "sin_be_por_millon": round((eu_org - len(by_country["BELGIUM"])) / (eu_pop - pop["BE"]) * 1e6, 1),
        "categorias": cats, "coste": {"declaran": len(own), "propias": sum(r["interest"] == OWN for r in es), "dudosas": len(odd), "sin_dato": sum(r["interest"] == OWN and not cost_range(r["cost"]) for r in es), "tramos": bands,
                                      "min": sum(c[0] for c in own), "max": sum(c[1] for c in own), "menos_de_50000": sum(c[1] < 50000 for c in own),
                                      "sin_interes_comercial": sum(r["interest"] == NONE for r in es), "clientes": sum(r["interest"] == CLIENTS for r in es)},
        "temas": interests, "acreditadas": {"personas": sum(acc[r["id"]] for r in es), "organizaciones": sum(acc[r["id"]] > 0 for r in es), "total": sum(acc.values())},
        "reuniones": {"filas": len(meet), "pares": pairs["SPAIN"], "con_espanolas": es_meet, "organizaciones": sum(per_org[r["id"]] > 0 for r in es), "por_ano": [[y, es_year[y]["comisarios"], es_year[y]["directivos"]] for y in sorted(es_year)],
                      "todas_por_ano": [[y, *(all_year[y][k] for k in ("comisarios", "comisarios_fuera", "directivos", "directivos_fuera"))] for y in sorted(all_year)],
                      "fuera": pairs[""], "total_pares": sum(pairs.values()), "desde": min(m[0] for m in meet), "hasta": max(m[0] for m in meet)},
        "ciudades": [[c, n] for c, n in Counter(r["ciudad"].strip().title() for r in listed).most_common(6)], "altas": [[y, since[y]] for y in sorted(since)], "oficina_bruselas": sum(r["eu_country"] == "BELGIUM" for r in es),
        "mas_gasto": sorted((r for r in listed if r["coste"] and not r["dudoso"]), key=lambda x: (-x["coste"][0], -x["reu"]))[:15], "mas_reuniones": listed[:25], "mas_acreditadas": sorted(listed, key=lambda x: (-x["acr"], -x["reu"]))[:15]}
    top = sorted((per_org[r["id"]] for r in es), reverse=True)
    data["reuniones"]["diez_primeras_pct"] = round(100 * sum(top[:10]) / sum(top), 1)
    met = [n for n in top if n]      # same measure as in Catalonia: share held by the most frequent 1 and 10 %
    for key, share in (("uno_pct", .01), ("diez_pct", .10)):
        n = max(1, round(len(met) * share))
        data["reuniones"][key] = [n, round(100 * sum(met[:n]) / sum(met), 1)]
    tables = {
        "espanolas-en-bruselas.csv": (
            ["identificador", "organizacion", "tipo", "ciudad", "fecha_alta", "coste_declarado_min_eur", "coste_declarado_max_eur", "coste_dudoso", "personas_acreditadas_parlamento", "reuniones_comision", "ultima_reunion"],
            [["" if r["n"] == HIDDEN else r["id"], r["n"], r["tipo"], r["ciudad"], r["alta"], *(r["coste"] or ["", ""]), "si" if r["dudoso"] else "", r["acr"], r["reu"], r["ultima"] or ""] for r in listed]),
        "paises-en-bruselas.csv": (
            ["pais", "codigo", "poblacion_2025", "organizaciones", "organizaciones_por_millon", "personas_acreditadas", "acreditadas_por_millon", "reuniones_comision", "reuniones_por_organizacion", "organizaciones_con_coste", "coste_min_eur", "coste_max_eur"],
            [list(c.values()) for c in countries])}
    by_id = {r["id"]: r for r in listed}
    gone = [k for k, i in SAME.items() if i not in by_id]
    if gone:
        raise SystemExit(f"no longer in the EU register: {gone}")
    return data, tables, {k: by_id[i] for k, i in SAME.items()}
