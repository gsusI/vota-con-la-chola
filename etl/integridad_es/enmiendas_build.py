#!/usr/bin/env python3
"""Amendments to bills in the Congreso: who signs the same text, and how each party votes on it.

Every group files its amendments in writing and the official bulletin (BOCG) prints them with their signatory, the
text they propose and a justification. The justification is free text, so when two parties hand in the same one word
for word, both got it from the same place. This step reads every amendment bulletin of the bills whose amendments
reached a roll-call vote (list and downloads shared with ``scripts/vote_atlas_amendments.py``) and writes:

- ``etl/data/derived/integridad/enmiendas.json``: one row per amendment (law, number, page, signatory, texts);
- ``etl/data/derived/integridad/enmiendas_copias.json``: groups of amendments with the same justification, and pairs
  with the same proposed text, signed by different parties; for the texts that were voted, how much of each one was
  already in the committee text on the table (``in_report``).

Only literal comparison, no classification: two texts are the same when at least 90 % of their words match in order.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.vote_atlas_amendments import AMENDMENT_RE, DEFAULT_CACHE, DEFAULT_DOCS, FURNITURE_RE, fetch_pdf, fold  # noqa: E402
from scripts.voting_aid_motion_texts import pdf_cache_path  # noqa: E402

OUT = ROOT / "etl/data/derived/integridad"
TEXTS = OUT / "bocg"  # text layer of each bulletin, kept so a second run takes seconds
MIN_WORDS = 15  # shorter justifications ("Mejora técnica.") say nothing about who wrote them
SAME = 0.90

# Deputies of the mixed groups sign with their own name: this is the party each one sat for.
DEPUTIES = {
    "nestor rego": "BNG", "ferran bel": "PDeCAT", "genis boadella": "PDeCAT", "concep canadell": "PDeCAT",
    "sergi miquel": "PDeCAT", "miriam nogueras": "Junts", "pilar calvo": "Junts", "mariona illamola": "Junts",
    "josep pages": "Junts", "joan baldovi": "Compromís", "agueda mico": "Compromís", "inigo errejon": "Más País",
    "ines sabanes": "Más País", "ana maria oramas": "Coalición Canaria", "maria fernandez perez": "Coalición Canaria",
    "cristina valido": "Coalición Canaria", "ione belarra": "Podemos", "tomas guitarte": "Teruel Existe",
    "albert botran": "CUP", "mireia vehi": "CUP", "pedro quevedo": "Nueva Canarias", "maria del carmen pita": "Meri Pita",
    "jose maria mazon": "PRC", "sergio sayas": "Sayas y García Adanero", "carlos garcia adanero": "Sayas y García Adanero",
    "isidro manuel martinez oblanca": "Foro Asturias", "alberto catalan": "UPN",
}
GROUPS = (
    ("grupo parlamentario popular", "PP"), ("grupo parlamentario vox", "Vox"), ("grupo parlamentario socialista", "PSOE"),
    ("plurinacional sumar", "Sumar"), ("unidas podemos", "Unidas Podemos"), ("grupo parlamentario republicano", "ERC"),
    ("junts per catalunya", "Junts"), ("grupo parlamentario vasco", "PNV"), ("euskal herria bildu", "EH Bildu"),
    ("grupo parlamentario ciudadanos", "Ciudadanos"),
)
# Short name of each bill, by bulletin (BOCG).
LAWS = {
    "14-A-89-3": "Ley de Vivienda", "14-A-111-2": "Ley de Universidades", "14-A-117-3": "Ley de Bienestar Animal", "14-A-112-4": "Ley de Empleo",
    "14-A-123-3": "Ley de protección de informantes", "14-A-125-4": "Presupuestos de 2023", "14-A-102-3": "Ley de Pesca Sostenible",
    "14-A-107-3": "Ley contra el desperdicio de alimentos", "15-A-4-3": "Ley contra el desperdicio de alimentos", "15-A-16-3": "Ley de eficiencia de la Justicia",
    "14-A-134-5": "Ley de defensa del cliente bancario", "14-A-114-4": "Ley de los Mercados de Valores", "14-A-113-2": "Ley trans y LGTBI",
    "15-A-14-3": "Ley de agentes forestales", "14-A-105-4": "Ley de Cooperación", "14-A-82-3": "Ley del Deporte", "14-A-78-3": "Ley del Sector Ferroviario",
    "14-A-118-2": "Reforma penal del maltrato animal", "15-A-5-3": "Ley de enseñanzas artísticas", "15-A-36-3": "Ley de economía social",
    "15-A-9-4": "Ley de Movilidad Sostenible", "14-A-108-4": "Ley de la PAC", "14-A-81-3": "Ley de empresas emergentes", "15-A-64-5": "Reforma de la ley de discapacidad",
    "15-B-240-4": "Reforma penal sobre terapias de conversión", "15-A-6-2": "Ley del Derecho de Defensa", "14-A-126-2": "Trasposición de directivas de 2023",
    "14-A-104-3": "Ley de atención a la clientela", "15-A-12-3": "Ley de atención a la clientela", "14-B-271-5": "Impuestos a la energía y la banca",
    "15-A-1-2": "Ley de paridad", "15-A-22-2": "Reforma del seguro de vehículos", "15-A-15-3": "Ley de bomberos forestales",
    "14-A-103-4": "Ley de evaluación de políticas públicas", "15-A-23-3": "Impuesto mínimo a multinacionales", "14-A-106-2": "Adaptación a Eurojust",
    "14-A-139-2": "Reforma de la Ley General Tributaria", "14-B-295-4": "Reforma penal de 2022 (sedición)", "14-B-318-4": "Reforma de la ley del «solo sí es sí»",
    "14-A-122-2": "Reforma de la ley del aborto", "14-B-236-4": "Reforma penal sobre la trata", "15-B-97-4": "Reforma penal de la multirreincidencia",
    "15-A-20-2": "Reforma de la navegación aérea", "15-B-162-6": "Paso de mutualistas a autónomos", "15-B-57-4": "Traspaso de la autopista AP-9 a Galicia",
    "15-A-10-3": "Ley de investigación de accidentes de transporte", "15-A-17-2": "Intercambio de antecedentes penales", "15-B-141-5": "Reforma del delito de asociación ilícita",
    "15-B-168-4": "Reforma del régimen fiscal de Canarias", "15-B-102-4": "Reforma de la Ley Penitenciaria", "15-B-84-4": "Nacionalidad para nacidos en el Sáhara",
    "15-A-54-2": "Agencia Estatal de Salud Pública", "15-B-110-4": "Protección de donantes en vivo", "15-B-32-5": "Ley de Amnistía",
}
SIGNER_RE = re.compile("grupo parlamentario|^sumar$|bildu$|per catalunya$|en el congreso$|" + "|".join(DEPUTIES))
TEXT_RE = re.compile(r"Texto (?:que se propone|propuesto|que se modifica|que se suprime|que se a[ñn]ade)\s*:?", re.I)
WHY_RE = re.compile(r"\bJUSTIFICACI[ÓO]N\b\.?")
NEXT_BATCH_RE = re.compile(r"\bA la Mesa de la Comisi[óo]n\b|\bA la Mesa del Congreso\b")
KIND_RE = re.compile(r"^\s*De (adici[óo]n|modificaci[óo]n|supresi[óo]n|sustituci[óo]n)", re.I | re.M)


RUNNING_HEAD_RE = re.compile(r"Serie [A-D] N[úu]m\. [\d-]+ \d+ de \w+ de \d{4} P[áa]g\. \d+", re.I)
# "Se modifica el apartado 3, que queda redactado en los siguientes términos:" is the group's own wrapping, not the text.
INTRO_RE = re.compile(r"^[^«\"“‟]{0,420}?(?:redactad[oa]s?|redacci[óo]n|siguientes? (?:t[ée]rminos|tenor(?: literal)?|contenido)|como sigue)[^«\"“‟:]{0,60}:\s*", re.I)


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", RUNNING_HEAD_RE.sub(" ", re.sub(r"\s+", " ", text))).strip()


def core(text: str) -> str:
    """The legal text an amendment proposes, without the sentence that introduces it."""
    return INTRO_RE.sub("", text, count=1) if len(INTRO_RE.sub("", text, count=1)) > 60 else text


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", fold(text))


def parties(signature: str) -> list[str]:
    s = fold(signature)
    out = [p for key, p in GROUPS if key in s]
    out += [p for key, p in DEPUTIES.items() if key in s]
    return list(dict.fromkeys(out))  # a mixed group without a readable deputy stays unknown: it is not "another party"


def read_pages(pdf: Path) -> tuple[str, list[int]]:
    """Text of the bulletin without running heads, and where each page starts."""
    txt = TEXTS / f"{pdf.stem}.txt"
    if not txt.exists():
        TEXTS.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(txt)], check=True)
    text, starts = "", []
    for page in txt.read_text(encoding="utf-8", errors="replace").split("\f"):
        starts.append(len(text))
        text += "\n".join(line for line in page.split("\n") if not FURNITURE_RE.match(line)) + "\n"
    return text, starts


def parse(text: str, starts: list[int]) -> list[dict]:
    marks = list(AMENDMENT_RE.finditer(text))
    out, seen = [], set()
    for i, m in enumerate(marks):
        if m.group(1) in seen:
            continue
        seen.add(m.group(1))
        block = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        lines = [line.strip() for line in block.split("\n") if line.strip()]
        head: list[str] = []
        start = len(lines)
        for j, line in enumerate(lines):
            if re.match(r"^FIRMANTE:?$", line, re.I):
                continue
            if re.match(r"^(De (adici|modific|supresi|sustituci)|Precepto|A la Mesa|ALTAS|A la secci|Al art|Al cap|Al t[íi]t|A todo|A la[s]? disposici|A la expos|Texto que se propone)", line, re.I):
                start = j
                break
            if len(head) >= 4 and not SIGNER_RE.search(fold(line)):  # joint amendments list up to a dozen lines of signatures
                start = j
                break
            head.append(line)
        body = "\n".join(lines[start:])
        batch = NEXT_BATCH_RE.search(body)
        if batch:
            body = body[: batch.start()]
        kind = KIND_RE.search(body)
        t = TEXT_RE.search(body)
        proposal = body[t.end():] if t else body
        why = WHY_RE.search(proposal)
        out.append({
            "n": int(m.group(1)), "page": bisect_right(starts, m.start(1)), "signature": squash(" ".join(head)),
            "kind": fold(kind.group(1)) if kind else None,
            "text": squash(proposal[: why.start()] if why else proposal),
            "why": squash(proposal[why.end():]) if why else "",
        })
    return out


def load() -> list[dict]:
    bills = json.loads(DEFAULT_DOCS.read_text(encoding="utf-8"))["bills"]
    rows, done = [], set()
    for bill in bills.values():
        for url in (bill.get("doc_urls") or {}).get("enmiendas", []):
            if url in done:
                continue
            done.add(url)
            text, starts = read_pages(fetch_pdf(url, Path(DEFAULT_CACHE), 240))
            for a in parse(text, starts):
                rows.append({"law": squash(bill["title"]), "file": bill.get("expediente"), "leg": bill["legislature"], "url": url,
                             **a, "parties": parties(a["signature"])})
    return rows


def shingles(w: list[str], k: int = 6) -> set[str]:
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


def similar(texts: list[str], rows: list[dict], minimum: int, floor: float) -> list[tuple[int, int, float, int]]:
    """Pairs of amendments of different parties with the same text: (i, j, ratio, words that differ)."""
    w = [words(t) for t in texts]
    sh = [shingles(x) if len(x) >= minimum else set() for x in w]
    where: dict[str, list[int]] = defaultdict(list)
    for i, s in enumerate(sh):
        for g in s:
            where[g].append(i)
    out = []
    for i, s in enumerate(sh):
        common: Counter = Counter()
        for g in s:
            if len(where[g]) <= 80:
                common.update(j for j in where[g] if j > i)
        for j, n in common.items():
            if set(rows[i]["parties"]) & set(rows[j]["parties"]) or not rows[i]["parties"] or not rows[j]["parties"]:
                continue
            if n < 0.45 * min(len(s), len(sh[j])):
                continue
            m = SequenceMatcher(None, w[i], w[j], autojunk=False)
            equal = sum(b.size for b in m.get_matching_blocks())
            ratio = 2 * equal / (len(w[i]) + len(w[j]))
            if ratio >= floor:
                out.append((i, j, round(ratio, 3), len(w[i]) + len(w[j]) - 2 * equal))
    return out


def clusters(pairs: list[tuple[int, int, float, int]]) -> list[list[int]]:
    up: dict[int, int] = {}

    def root(x: int) -> int:
        up.setdefault(x, x)
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x

    for a, b, *_ in pairs:
        up[root(a)] = root(b)
    groups: dict[int, list[int]] = defaultdict(list)
    for x in list(up):
        groups[root(x)].append(x)
    return sorted((sorted(v) for v in groups.values()), key=lambda v: (-len(v), v))


def in_report(rows: list[dict], wanted: set[int]) -> dict[int, float]:
    """Share of each proposed text (sequences of 5 words) already present in the committee text put to the vote."""
    bills = json.loads(DEFAULT_DOCS.read_text(encoding="utf-8"))["bills"]
    reports: dict[str, set[str]] = defaultdict(set)
    for bill in bills.values():
        for doc in bill.get("docs", []):
            if doc["role"] == "dictamen":
                for url in bill["doc_urls"].get("enmiendas", []):
                    reports[url].add(doc["pdf_url"])
    seen: dict[str, set[str]] = {}
    out = {}
    for i in sorted(wanted):
        mine = shingles(words(rows[i]["text"]), 5)
        shares = []
        for url in sorted(reports[rows[i]["url"]]):
            if url not in seen:
                fetch_pdf(url, Path(DEFAULT_CACHE), 240)
                seen[url] = shingles(words(read_pages(pdf_cache_path(url, Path(DEFAULT_CACHE)))[0]), 5)
            shares.append(len(mine & seen[url]) / max(1, len(mine)))
        if shares:
            out[i] = round(max(shares), 2)
    return out


def main() -> int:
    rows = load()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "enmiendas.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(len(rows), "enmiendas de", len({r["url"] for r in rows}), "boletines;", sum(not r["parties"] for r in rows), "sin firmante leído")
    why = similar([r["why"] for r in rows], rows, MIN_WORDS, SAME)
    text = similar([core(r["text"]) for r in rows], rows, 12, SAME)
    groups = clusters(why)
    report = in_report(rows, {i for pair in text for i in pair[:2]})
    (OUT / "enmiendas_copias.json").write_text(json.dumps({"why": why, "text": text, "groups": groups, "in_report": report}), encoding="utf-8")
    print(len(why), "pares con la misma justificación;", len(groups), "textos;", sum(map(len, groups)), "enmiendas;", len(text), "pares con el mismo texto propuesto")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
