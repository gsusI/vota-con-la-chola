#!/usr/bin/env python3
"""The State's interest-free loans for weapons and military satellites, checked against four official sources.

    .venv-integridad/bin/python -m etl.integridad_es.defensa_build

Input: what defensa_fetch.py leaves in etl/data/raw/integridad/defensa/ and contratos.duckdb (contracts_build).
Output: ui/site/radar/data/defensa.json and defensa-catalogo.json, and ui/site/public/datos/defensa/*.csv.

LOANS says which programmes there are, who gets each loan and what it pays for. Everything else is read, and every row is
checked; the build stops if one thing does not match:
  - the amount and the yearly payouts, in the royal decree that grants the loan;
  - the amount and the decree, in the entry of the grants database, and the awards that entry shows;
  - the signed order: its payouts and its repayments each add up to the loan, and its tax number is the one of the beneficiary;
  - the contract with the Ministry of Defence, found once by its file number, with the same company.

Rules: observed facts and what official bodies say, never intent. The cost to the State is an estimate of ours and says so.
Officials who sign the orders are not named.
"""
from __future__ import annotations

import csv
import html
import json
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from etl.integridad_es import contracts_publish as contracts, defensa_columns as columns
from etl.integridad_es.vetos_build import connect

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/defensa"
OPEN = ROOT / "ui/site/public/datos/defensa"
DATA = ROOT / "ui/site/radar/data"
BOE = "https://www.boe.es/diario_boe/txt.php?id="
CALL = "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias/"
DOC = "https://www.infosubvenciones.es/bdnstrans/api/convocatorias/documentos?idDocumento="
BUYER = "Subdirección General de Adquisiciones de Armamento y Material"      # office of the Ministry of Defence that signs these contracts
M = 1_000_000


@dataclass(frozen=True)
class Firm:
    name: str
    nif: str = ""
    groups: tuple[str, ...] = ()        # groups of /empresas/ behind it
    union: bool = False                 # joint venture (UTE) or consortium of several companies
    members: str = ""


FIRMS = {
    "hisdesat": Firm("Hisdesat", "A83048363", ("indra",)),
    "navantia": Firm("Navantia", "A84076397"),
    "airbus-ds": Firm("Airbus Defence and Space", "A28006104", ("airbus",)),
    "airbus-h": Firm("Airbus Helicopters España", "A78648110", ("airbus",)),
    "indra": Firm("Indra Sistemas", "A28599033", ("indra",)),
    "indra-aereos": Firm("Indra Sistemas Aéreos Autónomos", "B19455682", ("indra",)),
    "tess": Firm("TESS Defence", "A01670058", ("indra",)),
    "uro": Firm("Uro, Vehículos Especiales", "A15047863"),
    "santa-barbara": Firm("Santa Bárbara Sistemas", "A28093524"),
    "saes": Firm("SAES", "A79144267"),
    "gmv": Firm("GMV Aerospace and Defence", "A79197356", ("gmv",)),
    "ute-fcas": Firm("UTE Airbus – Indra", "U23927544", ("airbus", "indra"), True, "Airbus Defence and Space e Indra Sistemas"),
    "ute-scapa": Firm("UTE Airbus – Indra", "U24891541", ("airbus", "indra"), True, "Airbus Defence and Space e Indra Sistemas"),
    "ute-cuas": Firm("UTE Indra – EM&E", "U75489047", ("indra",), True, "Indra Sistemas y Escribano Mechanical & Engineering"),
    "ute-vacim": Firm("UTE Indra – EM&E", "U23999956", ("indra",), True, "Indra Sistemas y Escribano Mechanical & Engineering"),
    "ute-ruedas": Firm("UTE Indra – EM&E", "U23991920", ("indra",), True, "Indra Sistemas y Escribano Mechanical & Engineering"),
    "ute-cadenas": Firm("UTE Indra – EM&E", "U23991599", ("indra",), True, "Indra Sistemas y Escribano Mechanical & Engineering"),
    "ute-cuas-nac": Firm("UTE Indra – EM&E", "", ("indra",), True, "Indra Sistemas y Escribano Mechanical & Engineering"),
    "ute-mc3": Firm("UTE Indra – Telefónica", "U23990922", ("indra", "telefonica"), True, "Indra Sistemas, Telefónica Ingeniería de Seguridad y Telefónica Soluciones"),
    "ute-ccmm": Firm("UTE Cipherbit – Epicom", "U22987671", ("oesia",), True, "Cipherbit y Epicom"),
    "ute-pnt": Firm("UTE Indra – GMV – Cipherbit", "", ("indra", "gmv", "oesia"), True, "Indra Espacio, GMV Aerospace and Defence y Cipherbit"),
    "cedief": Firm("CEDIEF (consorcio Eurofighter)", "", ("airbus",), True, "Airbus Defence and Space e ITP Aero, al 50 %"),
}


@dataclass(frozen=True)
class Loan:
    id: str
    name: str               # short name, with the acronym the State uses
    what: str               # what it buys, from the annex of the decree
    firm: str
    eur: float
    decree: str
    call: str = ""          # entry in the grants database
    folder: str = ""        # file number of the contract
    row: str = ""           # how the yearly table of the decree calls it, when the decree grants several
    back: str = ""          # decree with the repayments, when they are printed in the BOE
    last: str = ""          # last decree that changed the payouts


LOANS = (
    # 2019-2023
    Loan("spainsat-ng", "Satélites SPAINSAT NG", "Dos satélites de comunicaciones militares; uno se perdió tras el lanzamiento.", "hisdesat", 808e6, "BOE-A-2019-5330", back="BOE-A-2026-24801", last="BOE-A-2026-24801"),
    Loan("euromale", "Dron europeo (Euromale)", "Desarrollo y producción del dron militar europeo de gran tamaño.", "airbus-ds", 1_429_477_284, "BOE-A-2022-20551", back="BOE-A-2022-20551", last="BOE-A-2026-24305"),
    Loan("tigre", "Helicóptero Tigre MkIII", "Modernizar los helicópteros de ataque Tigre, con Francia.", "airbus-h", 707_533_592, "BOE-A-2022-20552", back="BOE-A-2022-20552", last="BOE-A-2026-23664"),
    Loan("halcon", "Eurofighter (Halcón)", "Veinte Eurofighter nuevos, con entregas entre 2026 y 2030.", "cedief", 1_397_664_000, "BOE-A-2023-24207", back="BOE-A-2023-24207"),
    Loan("ef-2000", "Eurofighter (EF-2000)", "Mantener y modernizar los Eurofighter en servicio.", "cedief", 1750e6, "BOE-A-2023-24208", back="BOE-A-2023-24208"),
    # 2025
    Loan("paz-2", "Satélites PAZ 2", "Dos satélites radar para observar la Tierra.", "hisdesat", 1_011_850_000, "BOE-A-2025-17505", "867286"),
    Loan("bac-ii", "Buque de aprovisionamiento (BAC II)", "Un buque que sustituye al «Patiño».", "navantia", 380e6, "BOE-A-2025-18446", "869465", row=r"Buque de Aprovisionamiento"),
    Loan("f-100", "Fragatas F-100", "Alargar hasta 2045 la vida de las cinco fragatas.", "navantia", 1280e6, "BOE-A-2025-18446", "869478", row=r"F-?100"),
    Loan("lpd", "Buques de asalto «Galicia» y «Castilla»", "Alargar la vida de los dos buques anfibios.", "navantia", 240e6, "BOE-A-2025-18446", "869480", row=r"LPD"),
    Loan("bam-agi", "Buque de inteligencia (BAM AGI)", "Un buque que recoge señales, para relevar a otro con más de 40 años.", "navantia", 242e6, "BOE-A-2025-18446", "869468", row=r"BAM AGI"),
    Loan("bho", "Buque hidrográfico (BHO)", "Un buque para cartografiar el mar.", "navantia", 150e6, "BOE-A-2025-18446", "869470", row=r"BHO"),
    Loan("its-c", "Avión de entrenamiento de combate (ITS-C)", "Hasta 45 aviones basados en el Hürjet turco, que sustituyen a los F-5.", "airbus-ds", 1040e6, "BOE-A-2025-18834", "876641", "2025/0244E", row=r"Integrado en Vuelo Avanzado"),
    Loan("its-t", "Avión de entrenamiento de transporte (ITS-T)", "Aviones C295 y simuladores para formar pilotos.", "airbus-ds", 520e6, "BOE-A-2025-18834", "873485", "2025/0232E", row=r"Enseñanza en Movilidad Aérea"),
    Loan("nh-90-3", "Helicóptero NH90, tercera fase", "Más helicópteros de transporte para los ejércitos y la Armada.", "airbus-h", 1000e6, "BOE-A-2025-18834", "871206", "2025/0269E", row=r"Movilidad Aérea de Última"),
    Loan("h-135-2", "Helicóptero H135, segunda fase", "Hasta 13 helicópteros ligeros de enseñanza y apoyo.", "airbus-h", 100e6, "BOE-A-2025-18834", "871214", "2025/0267E", row=r"H-?135"),
    Loan("helipo", "Helicóptero ligero multipropósito (HELIPO)", "Cincuenta helicópteros ligeros.", "airbus-h", 920e6, "BOE-A-2025-18834", "871218", "2025/0214E", row=r"Helicóptero Ligero Multipropósito"),
    Loan("haces", "Helicóptero H175 (HACES)", "Helicópteros que sustituyen a los del Ala 48 del Ejército del Aire.", "airbus-h", 100e6, "BOE-A-2025-18834", "871220", "2025/0229E", row=r"^Helicóptero Multipropósito"),
    Loan("ngws", "Avión de combate futuro: tecnología (CTN NGWS)", "Tecnología española para el futuro sistema de combate aéreo.", "indra", 270e6, "BOE-A-2025-19055", "874953", "2025/0203E", row=r"NGWS"),
    Loan("fcas", "Avión de combate futuro: estudios (FCAS nacional)", "Estudios y demostraciones del combate aéreo futuro.", "ute-fcas", 80e6, "BOE-A-2025-19055", "876655", "2025/0216E", row=r"Futuro Sistema Aéreo de Combate"),
    Loan("radar-fi", "Radar contrabatería (RADAR-FI)", "Un radar que localiza de dónde sale el fuego enemigo.", "indra", 24e6, "BOE-A-2025-20692", "876131", "2025/0268E", row=r"RADAR-FI"),
    Loan("cyber-range", "Simulador de ciberguerra (Cyber Range)", "Un campo de entrenamiento informático aislado.", "indra", 36e6, "BOE-A-2025-20692", "876565", "2025/0296E", row=r"CYBER"),
    Loan("coaaas", "Defensa antiaérea (COAAAS)", "Modernizar 18 sistemas antiaéreos y comprar otro para la Infantería de Marina.", "indra", 820e6, "BOE-A-2025-20692", "876644", "2025/0228E", row=r"COAAAS"),
    Loan("vac", "Vehículo de apoyo de cadenas (VAC)", "Blindados de cadenas que sustituyen a los TOA.", "tess", 788e6, "BOE-A-2025-20693", "876647", row=r"VAC"),
    Loan("vert", "Vehículo de exploración (VERT)", "Vehículos de reconocimiento para la caballería.", "uro", 132e6, "BOE-A-2025-20693", "876139", "2025/0197E", row=r"VERT"),
    Loan("pizarro", "Vehículos Pizarro", "Actualizar 225 blindados Pizarro.", "santa-barbara", 176e6, "BOE-A-2025-20693", "872004", "2025/0183E", row=r"Pizarro"),
    Loan("c-uas", "Sistema antidrones (C-UAS)", "Detectar, seguir y neutralizar drones.", "ute-cuas", 17e6, "BOE-A-2025-20693", "874967", row=r"C-UAS"),
    Loan("uas-i", "Drones tácticos (UAS clase I)", "Desarrollo y compra de 49 sistemas de drones.", "indra-aereos", 178e6, "BOE-A-2025-20693", "877311", "2025/0226E", row=r"UAS-I"),
    Loan("scrt", "Radios tácticas (SCRT)", "Radios nuevas para los tres ejércitos.", "indra", 768e6, "BOE-A-2025-20791", "876567", "2025/0276E", row=r"SCRT"),
    Loan("mc3", "Mando y comunicaciones (MC3)", "Puestos de mando y redes desplegables.", "ute-mc3", 380e6, "BOE-A-2025-20791", "876659", "2025/0275E", row=r"MC3"),
    Loan("ccmm", "Equipos de cifrado (CCMM)", "Cifradores para voz y datos.", "ute-ccmm", 67e6, "BOE-A-2025-20791", "875669", "2025/0231E", row=r"CCMM"),
    Loan("vacim", "Vehículo anfibio (VACIM)", "34 blindados anfibios para la Infantería de Marina.", "ute-vacim", 150e6, "BOE-A-2025-20791", "876133", "2025/0181E", row=r"VACIM"),
    Loan("atp-ruedas", "Obuses sobre ruedas (ATP Ruedas)", "86 obuses autopropulsados y sus vehículos de munición y rescate.", "ute-ruedas", 1181e6, "BOE-A-2025-20791", "874955", "2025/0478E", row=r"ATP RUEDAS"),
    Loan("atp-cadenas", "Obuses sobre cadenas (ATP Cadenas)", "128 obuses autopropulsados y sus vehículos de munición, mando y rescate.", "ute-cadenas", 1821e6, "BOE-A-2025-20791", "874957", "2025/0481E", row=r"ATP CADENAS"),
    Loan("vlpr", "Vehículo lanzapuentes (VLPR)", "32 vehículos que tienden puentes.", "indra", 190e6, "BOE-A-2025-20791", "876135", "2025/0282E", row=r"Lanzapuente"),
    Loan("scomce", "Ciberdefensa (SCOMCE)", "Un sistema para combatir en el ciberespacio.", "indra", 100e6, "BOE-A-2025-20791", "874961", "2025/0224E", row=r"SCOMCE"),
    Loan("pamov", "Carro de combate futuro (PAMOV)", "Tecnología para el carro de combate que venga después.", "indra", 20e6, "BOE-A-2025-20791", "876568", "2025/0441E", row=r"Combate Terrestre Superior"),
    Loan("silaem", "Lanzador de misiles embarcado (SILAEM)", "Dos lanzadores de misiles de corto alcance para buques de la Armada.", "indra", 42e6, "BOE-A-2025-20791", "876569", "2025/0364E", row=r"Lanzador Embarcado"),
    Loan("scapa", "Avión de inteligencia de señales (SCAPA)", "Estudio previo de un avión que capta señales.", "ute-scapa", 5.99e6, "BOE-A-2025-22953", "877313", "2025/0277E", row=r"SCAPA"),
    Loan("ree-ew", "Guerra electrónica (REE-EW)", "Sistemas desplegables de guerra electrónica.", "indra", 182e6, "BOE-A-2025-22953", "876570", "2025/0452E", row=r"REE-EW|Guerra Electr[oó]nica"),
    Loan("sivigac", "Vigilancia acústica (SIVIGAC)", "Primera fase de un sistema de escucha submarina.", "saes", 10e6, "BOE-A-2025-22953", "874680", "2025/0285E", row=r"SIVIGAC"),
    # 2026
    Loan("epc", "Corbetas europeas (EPC)", "Seis corbetas, en un programa con Italia.", "navantia", 1786e6, "BOE-A-2026-22716", "948480", row=r"Corvette"),
    Loan("segura", "Cazaminas clase Segura", "Modernizar los buques cazaminas.", "navantia", 210e6, "BOE-A-2026-22716", "948495", row=r"Segura"),
    Loan("flota", "Unidades de la flota", "Modernizar buques y submarinos en servicio.", "navantia", 200e6, "BOE-A-2026-22716", "948503", row=r"unidades de la flota"),
    Loan("pnt", "Navegación por satélite cifrada (PNT)", "Receptores militares del sistema europeo Galileo.", "ute-pnt", 1082e6, "BOE-A-2026-24304", row=r"PNT"),
    Loan("helicopteros-interior", "Helicópteros H135 y H160", "Dieciocho H135 y cuatro H160 para el Ministerio del Interior.", "airbus-h", 157e6, "BOE-A-2026-24304", "949210", row=r"OBTENCI[OÓ]N DE HELIC"),
    Loan("ume", "Comunicaciones de la UME", "Renovar los sistemas digitales de la Unidad Militar de Emergencias.", "gmv", 8e6, "BOE-A-2026-24304", "949412", row=r"UME"),
    Loan("c-uas-nacional", "Antidrones para todo el territorio", "Desarrollo y producción de sistemas antidrones.", "ute-cuas-nac", 744e6, "BOE-A-2026-24304", row=r"C-UAS"),
    Loan("ef-2000-halcon", "Eurofighter (EF-2000 y Halcón)", "Apoyo logístico y modernización de los Eurofighter.", "cedief", 4080e6, "BOE-A-2026-24304", row=r"EF-2000"),
    Loan("nh-90-evo", "Helicóptero NH90, modernización", "Mantener y actualizar los NH90.", "airbus-h", 200e6, "BOE-A-2026-24304", "949209", row=r"NH-90"),
    Loan("plataformas", "Aviones de transporte y vigilancia", "Mantener y actualizar los aviones fabricados en España.", "airbus-ds", 131e6, "BOE-A-2026-24304", row=r"PLATAFORMAS A[EÉ]REAS"),
    Loan("spainsat-ng-iii", "Satélite SPAINSAT NG III", "Un satélite de comunicaciones militares que repone el que se perdió.", "hisdesat", 492.2e6, "BOE-A-2026-24802", "951161"),
)
# Average cost of the debt the State issued in the year, as the Treasury gives it (checked against its note by checks()).
RATES = {2025: 2.70, 2026: 3.05}


# --- reading the sources -------------------------------------------------------------------------------------------------

def clean(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


@lru_cache(None)
def decree(ref: str) -> dict:
    """A royal decree: number, dates, title, text and tables."""
    raw = (RAW / f"boe/{ref}.xml").read_text(encoding="utf-8")
    body = raw[raw.index("<texto"):]
    get = lambda tag: clean((re.search(rf"(?s)<{tag}>(.*?)</{tag}>", raw) or ["", ""])[1])                       # noqa: E731
    day = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:8]}"                                                                    # noqa: E731
    title = get("titulo")
    tables = [[[clean(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr.*?</tr>", t)] for t in re.findall(r"(?s)<table.*?</table>", body)]
    return {"id": ref, "num": re.match(r"Real Decreto (\d+/\d{4})", title)[1], "title": title, "signed": day(get("fecha_disposicion")), "published": day(get("fecha_publicacion")), "text": clean(body), "tables": tables}


def number(text: str) -> float | None:
    """'1.011.850.000', '5,99' or '47.891.100,00 €' as a number; None when it is something else."""
    text = re.sub(r"[»€\s]|\(\*+\)", "", text)
    return float(text.replace(".", "").replace(",", ".")) if re.fullmatch(r"\d{1,3}(?:\.\d{3})*(?:,\d+)?|\d+(?:,\d+)?", text) else None


def year_of(text: str) -> int | None:
    m = re.fullmatch(r"(20[1-6]\d)\s*(?:\(\*+\)|\*+)?(?:\s*[–-]\s*Euros)?", text.strip())
    return int(m[1]) if m else None


def calendars(tables: list) -> list[dict[int, float]]:
    """The year-by-year tables of a decree, joining the pieces of one that is printed in several rows or tables."""
    out: list[dict[int, float]] = []
    for t in tables:
        now: dict[int, float] = {}
        years: list[int | None] = []
        for row in t:
            ys, ns = [year_of(c) for c in row], [number(c) for c in row]
            if sum(y is not None for y in ys) == 1 and len(row) == 2 and ys[0] and ns[1] is not None:
                now[ys[0]] = ns[1]
            elif sum(y is not None for y in ys) >= 1:
                years = ys
            elif years and any(n is not None for n in ns):
                now |= {y: n for y, n in zip(years[-len(row):] if len(years) > len(row) else years, ns) if y and n is not None}
                years = []
        if now and out and min(now) == max(out[-1]) + 1 and len(out) > 1:                 # the repayments go on in another table
            out[-1] |= now
        elif now:
            out.append(now)
    return out


def yearly(d: dict, row: str) -> dict[int, float]:
    """Payouts of one programme in the annex table of a decree that grants several, in euros."""
    for t in d["tables"]:
        head = next((r for r in t if sum(year_of(c) is not None for c in r) >= 2), None)
        for r in t:
            if head and r is not head and any(re.search(row, c) for c in r) and not re.match(r"(?i)total", r[0] or r[1]):
                cells = dict(zip(reversed([year_of(c) for c in head]), reversed([number(c) for c in r])))
                return {y: round(n * M, 2) for y, n in sorted((y, n) for y, n in cells.items() if y and n)}
    raise SystemExit(f"defensa_build: {d['id']}: no row for {row!r}")


YEAR = re.compile(r"(20[2-6]\d)\*{0,2}$")
SUM = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?$|0$")
WORDS = re.compile(r"(?i)^(año|anualidad|importe|importes|préstamo|devolución|al|tesoro|total|€|\(€\)|\(euros\)|\d{0})$")
STAMP = re.compile(r"20\d\d-\d\d-\d\d \d\d:\d\d:\d\d|Firmado el|Puede comprobar")


def order(text: str) -> dict:
    """The signed order that grants a loan (pdftotext -layout): payouts, repayments, dates and tax number."""
    parts: dict[str, dict[int, float]] = {"out": {}, "back": {}}
    where, years = "out", []
    for line in text.splitlines():
        if STAMP.search(line):
            continue
        if re.search(r"devolución del préstamo al Tesoro", line):
            where, years = "back", []
        if re.match(r"\s*Segundo\.", line):
            break
        words = line.split()
        if not words or not all(YEAR.match(w) or SUM.match(w) or WORDS.match(w) for w in words):
            continue
        ys, ns = [int(YEAR.match(w)[1]) for w in words if YEAR.match(w)], [number(w) for w in words if SUM.match(w)]
        if ys and not ns:
            years = ys
        elif ns and not ys and years and len(ns) - len(years) in (0, 1):
            parts[where] |= dict(zip(years, ns))
            years = []
        elif ys and len(ys) == len(ns):
            parts[where] |= dict(zip(ys, ns))
    flat = re.sub(r"\s+", " ", text)
    signed = re.search(r"- (20\d\d-\d\d-\d\d) \d\d:\d\d:\d\d C|Firmado el (\d\d)/(\d\d)/(20\d\d)", flat)
    asked = re.search(r"solicit[óo],? en fecha (\d{1,2}) de (\w+) de (20\d\d)", flat)
    nif = re.search(r"[NC]IF:\s*(?:NIF:\s*)?([A-Z])-?(\d{7}[0-9A-J])", flat)
    return {**{k: {y: n for y, n in sorted(v.items()) if n} for k, v in parts.items()}, "signed": (signed[1] or f"{signed[4]}-{signed[3]}-{signed[2]}") if signed else None,
            "asked": f"{asked[3]}-{MONTHS.index(asked[2]) + 1:02d}-{int(asked[1]):02d}" if asked else None, "nif": nif[1] + nif[2] if nif else None}


MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def pdf(name: str) -> str:
    return subprocess.run(["pdftotext", "-layout", str(RAW / f"bdns/{name}.pdf"), "-"], capture_output=True, text=True, check=True).stdout


def js(name: str):
    return json.loads((RAW / f"bdns/{name}.json").read_text(encoding="utf-8"))


# --- one loan --------------------------------------------------------------------------------------------------------------

def fail(loan: Loan, what: str):
    raise SystemExit(f"defensa_build: {loan.id}: {what}")


def same(a: float, b: float) -> bool:
    return abs(a - b) < 1


def entry(loan: Loan) -> dict:
    """The entry of the grants database, its signed orders and the awards it shows."""
    d = js(loan.call)
    if not same(d["presupuestoTotal"], loan.eur):
        fail(loan, f"the grants database says {d['presupuestoTotal']}")
    if loan.decree not in (d["urlBasesReguladoras"] or "") and decree(loan.decree)["num"] not in d["descripcionBasesReguladoras"]:
        fail(loan, "the entry of the grants database has another decree")
    docs = sorted(d["documentos"], key=lambda x: (x["datPublicacion"], x["id"]))
    first = order(pdf(f"{loan.call}-{docs[0]['id']}"))
    if first["nif"] != FIRMS[loan.firm].nif:
        fail(loan, f"the order is for {first['nif']}")
    for part in ("out", "back"):
        if not same(sum(first[part].values()), loan.eur):
            fail(loan, f"{part} of the order adds up to {sum(first[part].values()):,.0f}")
    out = first["out"]
    for x in docs[1:]:                                                                 # later orders: only one changes the amounts
        new = order(pdf(f"{loan.call}-{x['id']}"))["out"]
        if new and same(sum(new.values()), loan.eur):
            out = new
    awards = js(f"{loan.call}-concesiones")
    return {"num": loan.call, "url": CALL + loan.call, "received": d["fechaRecepcion"], "awards": awards["totalElements"], "order": first["signed"], "asked": first["asked"], "doc": DOC + str(docs[0]["id"]), "changes": len(docs) - 1, "out": out, "first": first["out"], "back": first["back"]}


def contract(con, loan: Loan) -> dict | None:
    if not loan.folder:
        return None
    rows = con.execute("""select t.title, l.winner, l.wnif, l.offers, l.proc, l.money::double, l.awarded::varchar, t.link from tenders t join lots l using (entry_id)
                          where t.folder_id = ? and t.buyer like ? || '%'""", [loan.folder, BUYER]).fetchall()
    if len(rows) != 1:
        fail(loan, f"{len(rows)} contracts with file number {loan.folder}")
    title, winner, nif, offers, proc, eur, day, link = rows[0]
    if nif != FIRMS[loan.firm].nif:
        fail(loan, f"the contract is of {winner} ({nif})")
    return {"folder": loan.folder, "title": contracts.plain(title), "eur": eur, "date": day, "offers": offers, "direct": proc == "3", "url": link}


def cost(out: dict[int, float], back: dict[int, float], rate: float) -> float:
    """Interest the State pays on what it has lent, at a fixed yearly rate and without compounding: every euro by the years it is out."""
    return rate / 100 * (sum(y * n for y, n in back.items()) - sum(y * n for y, n in out.items()))


def years_out(out: dict[int, float], back: dict[int, float]) -> float:
    return (sum(y * n for y, n in back.items()) - sum(y * n for y, n in out.items())) / sum(out.values())


def loan_row(con, loan: Loan) -> dict:
    d, f = decree(loan.decree), FIRMS[loan.firm]
    call = entry(loan) if loan.call else None
    deal = contract(con, loan)
    if loan.row:
        out = yearly(d, loan.row)
        if not same(sum(out.values()), loan.eur):
            fail(loan, f"the decree adds up to {sum(out.values()):,.0f}")
        if call and {y: round(n) for y, n in call["first"].items()} != {y: round(n) for y, n in out.items()}:
            fail(loan, f"the order and the decree have different payouts: {call['first']} / {out}")
        back = {}
    else:
        shape = f"{loan.eur:,.0f}".replace(",", ".")
        if shape not in decree(loan.last or loan.decree)["text"]:
            fail(loan, f"{shape} is not in the text of the decree")
        out = calendars(decree(loan.last or loan.decree)["tables"])[0]
        back = calendars(decree(loan.back)["tables"])[1] if loan.back else {}
    out, back = {y: n for y, n in (call["out"] if call else out).items() if n}, {y: n for y, n in (call["back"] if call else back).items() if n}
    for name, part in (("payouts", out), ("repayments", back)):
        if part and not same(sum(part.values()), loan.eur):
            fail(loan, f"the {name} add up to {sum(part.values()):,.2f}")
    if not re.search(r"inter[eé]s (?:del?|cero)\s?(?:0\s?%|0 por ciento|cero)?", d["text"]):
        fail(loan, "the decree does not say it is free of interest")
    rate = RATES.get(int(d["signed"][:4]))
    return {"id": loan.id, "name": loan.name, "what": loan.what, "firm": loan.firm, "who": f.name, "members": f.members, "nif": f.nif, "union": f.union, "eur": loan.eur, "decree": [d["num"], d["signed"], d["published"], BOE + d["id"]],
            "out": out, "back": back, "back_from": loan.back and decree(loan.back)["num"], "changed": loan.last and [decree(loan.last)["num"], decree(loan.last)["signed"], BOE + loan.last],
            "call": call and {k: call[k] for k in ("num", "url", "received", "awards", "order", "asked", "doc", "changes")}, "contract": deal, "years": round(years_out(out, back), 2) if back else None, "rate": rate, "cost": round(cost(out, back, rate)) if back and rate else None}


# --- the whole ------------------------------------------------------------------------------------------------------------

def firms(rows: list[dict]) -> list[dict]:
    """What each company or union has been lent, the biggest first. Unions of the same companies go together."""
    out: dict[str, dict] = {}
    for r in rows:
        key = r["who"]
        x = out.setdefault(key, {"name": key, "members": r["members"], "union": r["union"], "nif": r["nif"] if not r["union"] else "", "n": 0, "eur": 0.0, "groups": list(FIRMS[r["firm"]].groups)})
        x["n"] += 1
        x["eur"] += r["eur"]
    return sorted(out.values(), key=lambda x: (-x["eur"], x["name"]))


def groups(rows: list[dict]) -> dict[str, dict]:
    """For the group pages of /empresas/: loans of its companies and loans of unions it takes part in, apart."""
    out: dict[str, dict] = defaultdict(lambda: {"own": [0, 0.0], "union": [0, 0.0], "loans": []})
    for r in rows:
        for g in FIRMS[r["firm"]].groups:
            k = "union" if r["union"] else "own"
            out[g][k][0] += 1
            out[g][k][1] += r["eur"]
            out[g]["loans"].append(r["id"])
    return dict(sorted(out.items()))


def awards(con) -> list[list]:
    """What the Ministry of Defence awards every year since 2023, the first complete one: contracts, euros, without a public notice, with one offer."""
    return [[y, n, round(e), round(d), round(o)] for y, n, e, d, o in con.execute("""select year(l.awarded) y, count(*), sum(l.money)::double, sum(l.money) filter (l.proc = '3')::double, sum(l.money) filter (l.offers = 1)::double
        from lots l join tenders t using (entry_id) where list_contains(t.parents, 'Ministerio de Defensa') and l.sys not in ('1', '2') and l.awarded >= '2023-01-01' group by 1 order by 1""").fetchall()]


def checks() -> dict:
    """What other official bodies say, read again in their own documents."""
    note = clean(re.sub(r"(?s)<(script|style).*?</\1>", " ", (RAW / "notas/tesoro.html").read_text(encoding="utf-8")))
    for year, rate in RATES.items():
        if f"{rate:.2f}".replace(".", ",") not in note:
            raise SystemExit(f"defensa_build: the note of the Treasury does not say {rate} for {year}")
    judges = clean((RAW / "notas/supremo.html").read_text(encoding="utf-8"))
    if "mera alegación carente de prueba" not in judges:
        raise SystemExit("defensa_build: the note of the Supreme Court has changed")
    first = decree("BOE-A-2011-18149")
    if "tipo de interés del 6,19%" not in first["text"]:
        raise SystemExit("defensa_build: the loan of 2011 no longer says 6.19 %")
    if "treinta y cinco nuevos Programas Especiales de Modernización" not in decree("BOE-A-2026-22716")["text"]:
        raise SystemExit("defensa_build: the decree of October 2026 no longer counts 35 programmes")
    promise = [ref for ref in sorted({x.decree for x in LOANS if x.decree > "BOE-A-2022"}) if not re.search(r"será[n]? objeto de publicidad en la Base (de Datos )?Nacional de Subvenciones", decree(ref)["text"])]
    return {"promise_missing": promise}


def gdp() -> dict[int, float]:
    """GDP of Spain in millions of euros, Eurostat."""
    d = json.loads((RAW / "notas/pib.json").read_text(encoding="utf-8"))
    years = {v: int(k) for k, v in d["dimension"]["time"]["category"]["index"].items()}
    return {years[int(i)]: v for i, v in d["value"].items()}


def stakes() -> dict[str, float]:
    """Share of the State in the groups that get these loans, from the page of SEPI."""
    from etl.integridad_es.empresas_build import stakes as shares
    return {k: v for k, v in shares().items() if k in {g for f in FIRMS.values() for g in f.groups}}


def missing(rows: list[dict]) -> dict:
    """Awards of these loans in the grants database: by entry and by company. The build stops if one appears, so the pages never say what is no longer true."""
    shown = [r["id"] for r in rows if r["call"] and r["call"]["awards"]]
    lists = {}
    for f in sorted({FIRMS[x.firm].nif for x in LOANS if not FIRMS[x.firm].union and FIRMS[x.firm].nif}):
        path = RAW / f"bdns/empresa-{f}.json"
        if path.exists():
            d = js(f"empresa-{f}")
            if len(d["content"]) != d["totalElements"]:
                raise SystemExit(f"defensa_build: the list of awards of {f} is not complete")
            lists[f] = [len(d["content"]), sum(bool(re.search(r"(?i)pr[eé]stamo", r["instrumento"] or "")) and "INDUSTRIA" in r["nivel2"] and r["importe"] >= 1e6 for r in d["content"])]
    if shown or any(n for _, n in lists.values()):
        raise SystemExit(f"defensa_build: the grants database now shows awards of these loans: {shown} {lists}. The page has to change")
    return {"companies": len(lists), "awards": sum(n for n, _ in lists.values())}


def write(name: str, rows: list[dict]) -> None:
    OPEN.mkdir(parents=True, exist_ok=True)
    with (OPEN / name).open("w", encoding="utf-8", newline="") as fh:
        t = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        t.writeheader()
        t.writerows({k: "" if x is None else contracts.tidy(x) for k, x in r.items()} for r in rows)
    print(f"defensa_build: {name}: {len(rows):,} rows")


def main() -> None:
    con = connect()
    official = checks()
    rows = [loan_row(con, x) for x in LOANS]
    gap = missing(rows)
    read = max(v["leido"] for v in json.loads((RAW / "manifest.json").read_text(encoding="utf-8")).values())
    sum_ = lambda s: round(sum(r["eur"] for r in s), 2)                                                                              # noqa: E731
    new = [r for r in rows if r["decree"][1] >= "2025"]
    deals = [r for r in rows if r["contract"]]
    known = [r for r in rows if r["back"]]
    est = [r for r in new if r["cost"] is not None]
    flows = [[y, round(sum(r["out"].get(y, 0) for r in rows)), round(sum(r["back"].get(y, 0) for r in known))] for y in range(min(min(r["out"]) for r in rows), max(max(r["back"]) for r in known) + 1)]
    old = decree("BOE-A-2011-18149")
    data = {
        "read": read, "loans": rows, "flows": flows, "firms": firms(rows), "new_firms": firms(new), "groups": groups(rows), "awards": awards(con), "gap": gap, "promise_missing": official["promise_missing"],
        "total": {"n": len(rows), "eur": sum_(rows), "new": len(new), "new_eur": sum_(new), "new_decrees": len({r["decree"][0] for r in new}), "y25": sum(r["decree"][1][:4] == "2025" for r in rows), "y25_eur": sum_([r for r in rows if r["decree"][1][:4] == "2025"]),
                  "calls": sum(bool(r["call"]) for r in rows), "calls_eur": sum_([r for r in rows if r["call"]]), "no_back": len(rows) - len(known), "no_back_eur": sum_([r for r in rows if not r["back"]]),
                  "est": len(est), "est_eur": sum_(est), "cost": sum(r["cost"] for r in est), "est_years": round(sum(r["years"] * r["eur"] for r in est) / sum(r["eur"] for r in est), 2)},
        "deals": {"n": len(deals), "eur": round(sum(r["contract"]["eur"] for r in deals)), "loans": sum_(deals), "one": sum(r["contract"]["offers"] == 1 for r in deals), "direct": sum(r["contract"]["direct"] for r in deals), "first": min(r["contract"]["date"] for r in deals), "last": max(r["contract"]["date"] for r in deals),
                  "before": sum(r["call"]["order"] < r["contract"]["date"] for r in deals), "same": sum(r["call"]["order"] == r["contract"]["date"] for r in deals)},
        "old": {"num": old["num"], "date": old["signed"], "eur": 152_160_000, "rate": 6.19, "url": BOE + old["id"]}, "rates": RATES, "gdp": gdp(), "state": stakes(),
    }
    DATA.joinpath("defensa.json").write_text(json.dumps(contracts.tidy(data), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    DATA.joinpath("defensa-catalogo.json").write_text(json.dumps(columns.entry(data), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    si = lambda v: "si" if v else "no"                                                                                                  # noqa: E731
    deal = lambda r, k: r["contract"][k] if r["contract"] else None                                                                      # noqa: E731
    call = lambda r, k: r["call"][k] if r["call"] else None                                                                              # noqa: E731
    write("prestamos.csv", [{"id": r["id"], "programa": r["name"], "para_que": r["what"], "beneficiario": r["who"], "nif": r["nif"], "union_o_consorcio": si(r["union"]), "miembros": r["members"], "importe_eur": round(r["eur"], 2), "interes_pct": 0,
                             "real_decreto": r["decree"][0], "fecha_real_decreto": r["decree"][1], "publicado_boe": r["decree"][2], "fecha_orden": call(r, "order"), "primera_entrega": min(r["out"]), "ultima_entrega": max(r["out"]), "primera_devolucion": min(r["back"], default=None), "ultima_devolucion": max(r["back"], default=None),
                             "anos_medios_prestado": r["years"], "intereses_estimados_eur": r["cost"], "convocatoria_bdns": call(r, "num"), "concesiones_en_bdns": call(r, "awards"), "expediente_contrato": deal(r, "folder"), "importe_contrato_eur": deal(r, "eur"), "fecha_adjudicacion": deal(r, "date"), "ofertas": deal(r, "offers"),
                             "sin_publicidad": si(deal(r, "direct")) if r["contract"] else None, "enlace_real_decreto": r["decree"][3], "enlace_orden": call(r, "doc"), "enlace_bdns": call(r, "url"), "enlace_contrato": deal(r, "url")} for r in rows])
    write("calendario.csv", [{"id": r["id"], "programa": r["name"], "ano": y, "entrega_eur": r["out"].get(y, 0), "devolucion_eur": r["back"].get(y, 0) if r["back"] else None} for r in rows for y in sorted({*r["out"], *r["back"]})])
    write("contratos-defensa.csv", [{"ano": y, "adjudicaciones": n, "importe_eur": e, "sin_publicidad_eur": d, "una_sola_oferta_eur": o} for y, n, e, d, o in data["awards"]])
    t = data["total"]
    print(f"defensa_build: {t['n']} loans, {t['eur'] / M:,.1f} M; since September 2025 {t['new']}, {t['new_eur'] / M:,.2f} M; {data['deals']['n']} contracts, {data['deals']['eur'] / M:,.0f} M; estimated interest {t['cost'] / M:,.0f} M on {t['est_eur'] / M:,.0f} M")
    print("defensa_build:", {k: v for k, v in data["deals"].items()}, gap, "no repayment calendar", t["no_back"], round(t["no_back_eur"] / M, 1), "promise missing", official["promise_missing"])


if __name__ == "__main__":
    main()
