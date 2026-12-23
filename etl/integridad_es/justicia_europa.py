"""What is measured and asked from outside: the perceptions index, the EU survey on corruption, the recommendations of the
Council of Europe (GRECO) and those of the European Commission (rule of law report).

Used by justicia_build.py. Everything written by hand here (translations of the recommendations, the label given to each
progress, two survey tables that are only an image) is checked against the text of the official document on every run.
Standard library only.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

COUNTRIES = {"UE": "Media de la UE", "ES": "España", "PT": "Portugal", "IT": "Italia", "FR": "Francia", "DE": "Alemania"}
EU27 = "AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE".split()
ISO = {"ES": "ESP", "PT": "PRT", "IT": "ITA", "FR": "FRA", "DE": "DEU"}


def flat(s: str) -> str:
    return re.sub(r"\s+", " ", s)


# --- Workbook reader (the index is published as strict Open XML, which common libraries do not open) --------------------

def _name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def workbook(path: Path) -> dict[str, list[dict[str, object]]]:
    """Every sheet as a list of rows {column letter: value}."""
    out: dict[str, list[dict[str, object]]] = {}
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            for item in ET.fromstring(z.read("xl/sharedStrings.xml")):
                shared.append("".join(t.text or "" for t in item.iter() if _name(t.tag) == "t"))
        target = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        for sheet in (e for e in ET.fromstring(z.read("xl/workbook.xml")).iter() if _name(e.tag) == "sheet"):
            rid = next(v for k, v in sheet.attrib.items() if _name(k) == "id")
            rows = []
            for row in (e for e in ET.fromstring(z.read("xl/" + target[rid].lstrip("/").removeprefix("xl/"))).iter() if _name(e.tag) == "row"):
                cells: dict[str, object] = {}
                for c in row:
                    if _name(c.tag) != "c":
                        continue
                    kind, value = c.get("t"), next((x.text for x in c if _name(x.tag) == "v"), None)
                    if kind == "inlineStr":
                        got: object = "".join(x.text or "" for x in c.iter() if _name(x.tag) == "t")
                    elif value is None:
                        continue
                    else:
                        got = shared[int(value)] if kind == "s" else value if kind in ("str", "b", "e") else float(value)
                    cells[re.match(r"[A-Z]+", c.get("r"))[0]] = got
                rows.append(cells)
            out[sheet.get("name")] = rows
    return out


def index(path: Path, check) -> dict:
    """Corruption Perceptions Index: comparable since 2012. The EU average is ours: the plain mean of the 27 members."""
    book = workbook(path)
    rows = book["CPI Timeseries 2012 - 2025"]
    head = next(r for r in rows if r.get("B") == "ISO3")
    score = {int(m[1]): c for c, t in head.items() if (m := re.fullmatch(r"(?:CPI )?score (\d{4})", str(t).strip(), re.I))}
    rank = {int(m[1]): c for c, t in head.items() if (m := re.fullmatch(r"rank (\d{4})", str(t).strip(), re.I))}
    by = {r["B"]: r for r in rows if len(str(r.get("B", ""))) == 3 and r is not head}
    years = sorted(score)
    check("Índice de percepción: 14 años, de 2012 a 2025, y los 27 países de la UE", years == list(range(2012, 2026)) and all(c in by for c in EU27), f"{years[:1]}–{years[-1:]}")
    out = {k: {y: int(by[iso][score[y]]) for y in years} for k, iso in ISO.items()}
    out["UE"] = {y: round(sum(by[c][score[y]] for c in EU27) / 27, 1) for y in years}
    now = next(r for r in book["CPI2025"] if r.get("B") == "ESP")
    world = [r for r in book["CPI2025"] if isinstance(r.get("D"), float)]
    change = next(r for r in book["Significant Changes since 2012 "] if r.get("B") == "ESP")
    check("Índice de percepción: la serie y la hoja de 2025 dan la misma nota de España", out["ES"][2025] == int(now["D"]), str(now["D"]))
    return {
        "nota": out,
        "puesto": {y: int(by["ESP"][rank[y]]) for y in sorted(rank)},
        "paises": len(world),
        "margen": [round(now["H"], 1), round(now["I"], 1)],
        "fuentes": int(now["G"]),
        "puesto_ue": 1 + sum(by[c][score[2025]] > by["ESP"][score[2025]] for c in EU27),
        "cambio_significativo": [int(change["E"]), int(change["H"].split()[0]) if isinstance(change["H"], str) else int(change["G"])],
    }


# --- Eurobarometer ------------------------------------------------------------------------------------------------------

SURVEY_YEARS = (2013, 2017, 2019, 2022, 2023, 2024, 2025, 2026)
WIDESPREAD = r"how widespread do you think the problem of corruption is in"
# (very widespread, fairly widespread, total) read by eye: in these two annexes the table is an image. PDF page 6 and 7.
BY_EYE = {
    2024: {"UE": (23, 45, 68), "ES": (44, 46, 90), "PT": (36, 60, 96), "IT": (22, 56, 78), "FR": (25, 45, 70), "DE": (11, 40, 51)},
    2025: {"UE": (23, 46, 69), "ES": (43, 46, 89), "PT": (34, 57, 91), "IT": (24, 58, 82), "FR": (23, 45, 68), "DE": (11, 41, 52)},
}
QUESTIONS_2026 = {
    # key: (pattern of the question, position of the wanted total counted from the end of the row)
    "afecta_vida": (r"You are personally affected by corruption in your daily life", -4),
    "vivido": (r"In the last 12 months have you experienced or witnessed any case of corruption", -2),
    "conoce": (r"Do you personally know anyone who takes or has taken bribes", 0),
    "condenas_disuaden": (r"There are enough successful prosecutions in \(OUR COUNTRY\)", -4),
    "partidos": (r"There is sufficient transparency and supervision of the financing of political parties", -4),
}


def country_rows(page: str) -> dict[str, list[int]]:
    """Rows of an annex table: {country: numbers}. The last label for the EU wins (EU27 after EU28)."""
    out: dict[str, list[int]] = {}
    for line in page.split("\n"):
        m = re.match(r"\s*(EU ?2[78]|ES|PT|IT|FR|DE)\s+(-?\d.*)$", line)
        if m:
            out["UE" if m[1].startswith("EU") else m[1]] = [int(n) for n in re.findall(r"-?\d+", m[2].replace("=", " 0 "))]
    return out


def widespread(text: str, year: int) -> dict[str, int]:
    """Share that thinks corruption is widespread in the country (very + fairly)."""
    pages = [p for p in text.split("\f") if re.search(WIDESPREAD, flat(p), re.I)]
    if year == 2013:        # two pages: very, fairly, fairly rare, very rare | no corruption, does not know, total, total rare
        parts, totals = [r for p in pages if len(r := country_rows(p)) == 6][-2:]
        got = {k: (parts[k][0] + parts[k][1], totals[k][2]) for k in totals}
    else:                   # every number is followed by its change since the last wave; the total is fourth from the end
        rows = next(r for p in reversed(pages) if len(r := country_rows(p)) == 6 and len(r["ES"]) >= 14)
        got = {k: (r[0] + r[2], r[-4]) for k, r in rows.items()}
    wrong = {k: v for k, v in got.items() if abs(v[0] - v[1]) > 1}       # rounding
    if wrong:
        raise ValueError(f"Eurobarometer {year}: totals do not fit {wrong}")
    return {k: v[1] for k, v in got.items()}


def survey(texts: dict[int, str], check) -> dict:
    series: dict[str, dict[int, int]] = {k: {} for k in COUNTRIES}
    for y in SURVEY_YEARS:
        got = {k: v[2] for k, v in BY_EYE[y].items()} if y in BY_EYE else widespread(texts[y], y)
        for k in COUNTRIES:
            series[k][y] = got[k]
    check("Eurobarómetro: en las tablas leídas a ojo, «muy» y «bastante» extendida suman el total", all(abs(a + b - t) <= 1 for v in BY_EYE.values() for a, b, t in v.values()))
    page = next(p for p in texts[2026].split("\f") if re.search(WIDESPREAD, flat(p), re.I) and len(country_rows(p)) == 6)
    back = {k: r[-4] - r[-3] for k, r in country_rows(page).items()}
    check("Eurobarómetro: 2026 menos el cambio que publica da los valores de 2025", back == {k: series[k][2025] for k in COUNTRIES}, str(back))
    now = {}
    for key, (pattern, pos) in QUESTIONS_2026.items():
        page = next(p for p in texts[2026].split("\f") if re.search(pattern, flat(p), re.I) and len(country_rows(p)) == 6)
        now[key] = {k: r[pos] for k, r in country_rows(page).items()}
    return {"extendida": series, "preguntas": now}


# --- Council of Europe: GRECO, fifth round ------------------------------------------------------------------------------

STATES_ES = {
    "Albania": "Albania", "Austria": "Austria", "Belgium": "Bélgica", "Bosnia and Herzegovina": "Bosnia y Herzegovina", "Bulgaria": "Bulgaria", "Croatia": "Croacia",
    "Cyprus": "Chipre", "Denmark": "Dinamarca", "Estonia": "Estonia", "Finland": "Finlandia", "France": "Francia", "Germany": "Alemania", "Greece": "Grecia",
    "Iceland": "Islandia", "Ireland": "Irlanda", "Latvia": "Letonia", "Lithuania": "Lituania", "Luxembourg": "Luxemburgo", "Malta": "Malta", "Montenegro": "Montenegro",
    "Netherlands": "Países Bajos", "North Macedonia": "Macedonia del Norte", "Norway": "Noruega", "Poland": "Polonia", "Portugal": "Portugal", "Romania": "Rumanía",
    "Serbia": "Serbia", "Slovak Republic": "Eslovaquia", "Slovenia": "Eslovenia", "Spain": "España", "Sweden": "Suecia", "United Kingdom": "Reino Unido",
}
# When a state has no recommendation in one of the three groups the chart prints two numbers; which group is missing is told by the colour.
MISSING = {"Greece": 0, "Portugal": 0, "Spain": 0, "Croatia": 2, "Estonia": 2, "Latvia": 2, "North Macedonia": 2}

GRECO = [
    # number, who it is about, what is asked (short, our words)
    ("i", "Gobierno", "Que los asesores del Gobierno cumplan las mismas reglas de transparencia e integridad que los altos cargos"),
    ("ii", "Gobierno", "Una estrategia de integridad para los altos cargos, con un plan para aplicarla"),
    ("iii", "Gobierno", "Un código de conducta de los altos cargos, público, con guías, consejo confidencial y formación"),
    ("iv", "Gobierno", "Facilitar las solicitudes de información pública y responder en un plazo razonable"),
    ("v", "Gobierno", "Independencia, autoridad y medios para el Consejo de Transparencia"),
    ("vi", "Gobierno", "Reglas para los contactos de los altos cargos con los grupos de presión, y que se publiquen"),
    ("vii", "Gobierno", "Que un órgano independiente revise las reglas sobre las puertas giratorias"),
    ("viii", "Gobierno", "Declaraciones de bienes e intereses más detalladas y publicadas antes"),
    ("ix", "Gobierno", "Reforzar la independencia y los medios de la Oficina de Conflictos de Intereses"),
    ("x", "Gobierno", "Cambiar el aforamiento para que no estorbe a la justicia penal cuando se investiga a miembros del Gobierno"),
    ("xi", "Policía y Guardia Civil", "Estudiar los riesgos de corrupción de los dos cuerpos y hacer una estrategia con ello"),
    ("xii", "Policía y Guardia Civil", "Código de conducta de la Guardia Civil, y guías y control para los dos cuerpos"),
    ("xiii", "Policía y Guardia Civil", "Revisar las plazas reservadas a hijos de guardias civiles"),
    ("xiv", "Policía y Guardia Civil", "Comprobar la idoneidad de los agentes al entrar y a lo largo de la carrera"),
    ("xv", "Policía y Guardia Civil", "Que ascensos y nombramientos discrecionales se motiven y se publiquen"),
    ("xvi", "Policía y Guardia Civil", "Criterios claros y control para complementos, primas y condecoraciones"),
    ("xvii", "Policía y Guardia Civil", "Estudiar los conflictos de intereses durante el servicio y después de dejarlo"),
    ("xviii", "Policía y Guardia Civil", "Revisar los canales de denuncia interna y proteger la identidad de quien avisa"),
    ("xix", "Policía y Guardia Civil", "Revisar el régimen disciplinario: que un superior no decida solo"),
]
STATUS = {"not": "Sin aplicar", "partly": "Aplicada en parte", "satisfactorily": "Aplicada"}


def greco(report: str, general: str, check) -> dict:
    text = flat(report)
    status = {m[1]: STATUS[m[2]] for m in re.finditer(r"concludes that recommendation ([ivx]+) (?:remains|has been|is) (not|partly|satisfactorily) ?implemented", text)}
    check("GRECO: el informe concluye algo sobre cada una de las 19 recomendaciones", sorted(status) == sorted(n for n, *_ in GRECO), str(len(status)))
    rows = [{"numero": n, "sobre": who, "pide": what, "estado": status[n]} for n, who, what in GRECO]
    fifth = general[general.index("5th Evaluation Round – Preventing corruption and promoting integrity in central governments (top executive functions)"):]
    states, names = {}, []
    for line in fifth.split("\n"):
        found = [m[1].strip() for m in re.finditer(r"([A-Z][A-Za-z ]+?)(?: \| [^()]+)? \(20\d\d\)\*?", line)]
        if found and all(f in STATES_ES for f in found):
            names = found
        totals = re.findall(r"Total \(\d+\)((?:\s+[\d.]+%)+)", line)
        if totals and names:
            for name, t in zip(names, totals, strict=True):
                v = [float(x) for x in re.findall(r"[\d.]+", t)]
                if len(v) == 2:
                    v.insert(MISSING[name], 0.0)
                states[STATES_ES[name]] = v
            names = []
    m = re.search(r"Situation at end 2025 \(32 member states\).*?Total\s+([\d.]+)%\s+([\d.]+)%\s+([\d.]+)%", general, re.S)
    average = [float(x) for x in m.groups()]
    check("GRECO: 32 países en la quinta ronda y cada uno suma 100", len(states) == 32 and all(abs(sum(v) - 100) < 0.3 for v in states.values()), str(len(states)))
    count = [sum(r["estado"] == s for r in rows) for s in ("Aplicada", "Aplicada en parte", "Sin aplicar")]
    check("GRECO: el reparto de España en el informe sobre España y en el informe general coincide", [round(100 * c / 19, 1) for c in count] == states["España"], str(count))
    before = re.search(r"concluded that recommendations ([ivx, and]+) had been partly implemented and recommendations ([ivx, and]+) had not been implemented", text)
    before = [0, *(len(re.findall(r"\b[ivx]+\b", g)) for g in before.groups())]
    fourth = flat(general[:general.index("5th Evaluation Round – Preventing corruption and promoting integrity in central governments (top executive functions)")])
    fourth = [round(11 * float(x) / 100) for x in re.search(r"Spain \| Espagne \(2024\).{0,900}?Total \(11\) ([\d.]+)% ([\d.]+)% ([\d.]+)%", fourth).groups()]
    check("GRECO: el informe anterior daba 13 en parte y 6 sin aplicar; en la cuarta ronda, 7 de 11 aplicadas", before == [0, 13, 6] and fourth == [7, 3, 1], f"{before} {fourth}")
    return {"recomendaciones": rows, "paises": states, "media": average, "recuento": count, "antes": before, "cuarta_ronda": fourth}


# --- European Commission: rule of law report ----------------------------------------------------------------------------

NONE, SOME, LARGE, DONE = "Sin avances", "Algún avance", "Avances importantes", "Aplicada del todo"
RULE_OF_LAW = [
    {"tema": "Fiscal general del Estado", "pide": "Reforzar su estatuto, sobre todo que su mandato no coincida con el del Gobierno", "desde": 2022, "pendiente": True, "avances": {
        2023: (NONE, "no ha seguido avanzando en el reforzamiento del estatuto del fiscal general del Estado"),
        2024: (SOME, "Ha registrado ciertos avances en cuanto al refuerzo del estatuto del fiscal general del Estado, pero no en lo que respecta a la disociación en el tiempo"),
        2025: (SOME, "Ha seguido avanzando en cuanto al refuerzo del estatuto del fiscal general del Estado, pero no en lo que respecta a la disociación en el tiempo"),
        2026: (LARGE, "Se han realizado considerables avances en la tarea de reforzar el estatuto del fiscal general del Estado")}},
    {"tema": "Consejo General del Poder Judicial", "pide": "Renovarlo (hecho en 2024) y cambiar la forma de nombrar a los vocales jueces", "desde": 2022, "pendiente": True, "avances": {
        2023: (NONE, "no ha realizado ningún avance en cuanto a la renovación del Consejo General del Poder Judicial"),
        2024: (LARGE, "Ha avanzado significativamente en la renovación, con carácter prioritario, del Consejo General del Poder Judicial"),
        2025: (LARGE, "Ha avanzado significativamente en la renovación del Consejo General del Poder Judicial"),
        2026: (SOME, "Se han registrado nuevos avances en la adaptación del procedimiento de elección de los vocales del Consejo General del Poder Judicial")}},
    {"tema": "Grupos de presión", "pide": "Aprobar una ley con un registro público obligatorio", "desde": 2022, "pendiente": True, "avances": {
        2023: (LARGE, "ha realizado progresos significativos en proseguir los esfuerzos para presentar un proyecto de ley sobre la actividad de los grupos de interés"),
        2024: (NONE, "No ha realizado nuevos avances en la aprobación de la ley sobre la actividad de los grupos de interés"),
        2025: (SOME, "Ha avanzado en la aprobación de la ley sobre la actividad de los grupos de interés"),
        2026: (SOME, "Los progresos en cuanto a la situación de los grupos de interés han sido limitados")}},
    {"tema": "Duración de los grandes casos de corrupción", "pide": "Acortar las investigaciones y los juicios por corrupción de alto nivel", "desde": 2022, "pendiente": True, "avances": {
        2023: (NONE, "no ha realizado ningún avance en relación con la duración de las investigaciones y los enjuiciamientos"),
        2024: (SOME, "Ha intensificado los esfuerzos para solucionar los escollos relativos a la duración de las investigaciones y enjuiciamientos"),
        2025: (SOME, "Ha seguido avanzando para solucionar los escollos relativos a la duración de las investigaciones y enjuiciamientos"),
        2026: (SOME, "Se han registrado ciertos avances hacia el objetivo de reducir la duración de las investigaciones y los enjuiciamientos")}},
    {"tema": "Conflictos de intereses y declaraciones de patrimonio", "pide": "Reglas más fuertes para los altos cargos y un supervisor independiente que pueda sancionar", "desde": 2023, "pendiente": True, "avances": {
        2024: (NONE, "No ha avanzado en la tarea de robustecer las normas sobre conflictos de intereses y declaraciones de patrimonio"),
        2025: (SOME, "Ha avanzado con el refuerzo de las normas sobre conflictos de intereses"),
        2026: (SOME, "Se han registrado avances limitados a la hora de robustecer las normas sobre conflictos de intereses")}},
    {"tema": "Acceso a la información", "pide": "Mejorarlo, sobre todo con una nueva ley de secretos oficiales", "desde": 2022, "pendiente": True, "avances": {
        2023: (SOME, "ha realizado algún progreso en la continuación de los trabajos para mejorar el acceso a la información"),
        2024: (NONE, "Tampoco ha seguido avanzando en la mejora del acceso a la información"),
        2025: (NONE, "No ha seguido avanzando en la mejora del acceso a la información"),
        2026: (LARGE, "Se registraron notables avances en la mejora del acceso a la información")}},
    {"tema": "Regulador audiovisual", "pide": "Medios suficientes para la autoridad que vigila la radio y la televisión", "desde": 2022, "pendiente": False, "avances": {
        2023: (DONE, "ha aplicado plenamente la recomendación de garantizar suficientes recursos para que la autoridad nacional reguladora de los medios audiovisuales")}},
]
FACTS_2026 = {
    # figures of the 2026 chapter quoted on the page, with the literal words that carry them
    "encuesta": "el 92 % de los encuestados considera que la corrupción está extendida en su país (media de la UE del 71 %)",
    "empresas": "el 85 % de ellas considera que la corrupción está extendida (media de la UE del 65 %)",
    "enmiendas": "El plazo de presentación de enmiendas se ha prorrogado veintiuna veces",
    "autorizaciones": "concedió 597 autorizaciones tras el cese en el cargo a 323 antiguos altos funcionarios (1,8 por persona), y denegó tan solo un 3,3 % de esas solicitudes",
    "puesto_ue": "con lo que ocupa el 17.º lugar en la Unión Europea y el 49.º en todo el mundo",
}


def rule_of_law(texts: dict[int, str], check) -> dict:
    clean = {y: flat(t).replace("jueces- miembros", "jueces-miembros") for y, t in texts.items()}
    lost = [(r["tema"], y) for r in RULE_OF_LAW for y, (_, quote) in r["avances"].items() if quote not in clean[y]]
    check("Comisión Europea: cada avance que se cuenta está escrito así en el informe de su año", not lost, str(lost))
    lost = [k for k, q in FACTS_2026.items() if q not in clean[2026]]
    check("Comisión Europea: las cifras citadas del informe de 2026 están en su texto", not lost, str(lost))
    return {"recomendaciones": [r | {"avances": {y: {"nivel": a, "cita": q} for y, (a, q) in r["avances"].items()}} for r in RULE_OF_LAW], "citas": FACTS_2026}


def build(raw: Path, pdf_text, check) -> dict:
    folder = raw / "europa"
    surveys = {y: pdf_text(folder / f"eurobarometro_{y}.pdf") for y in SURVEY_YEARS if y not in BY_EYE}
    chapters = {y: pdf_text(folder / f"estado_derecho_{y}.pdf") for y in range(2022, 2027)}
    return {
        "indice": index(folder / "cpi_2025.xlsx", check),
        "encuesta": survey(surveys, check),
        "greco": greco(pdf_text(folder / "greco_rc5_2025_17.pdf"), pdf_text(folder / "greco_informe_general_2025.pdf"), check),
        "comision": rule_of_law(chapters, check),
    }
