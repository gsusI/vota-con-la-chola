"""Reads the case pages of the CNMC (www.cnmc.es/expedientes/...) as downloaded by carteles_fetch.

A page carries the case number, its status, the companies under investigation and a dated chronology: decisions of the
Council, court rulings (court, outcome, appeal number, whether it is final and the companies it affects) and their PDFs.

Private people: when executives are under investigation the page lists them among the companies, sometimes by their
initials. `firms` keeps legal persons only, so their names never leave the raw file.
"""
from __future__ import annotations

import html
import re

MONTHS = {m: i + 1 for i, m in enumerate("Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split())}
CNMC = "https://www.cnmc.es"
# Legal forms at the end of a name (S.A., S.L.U., S. COOP., A.I.E., U.T.E....), foreign ones, and names of public bodies.
FORM = re.compile(
    r"\b(s\.?\s?a\.?(\s?[us]\.?)?|s\.?\s?l\.?(\s?[upl]\.?)*|s\.?\s?a\.?\s?u|s\.?\s?a\.?\s?t|s\.?\s?c\.?(\s?[al]\.?)*|s\.?\s?coop\.?.*|a\.?i\.?e|u\.?t\.?e|s\.?a\.?r\.?l|s\.?p\.?a|gmbh|ag|n\.?v|b\.?v|ltd|plc|inc|corp|se|scoop|"
    r"sociedad (an[oó]nima|limitada).*|sociedad cooperativa.*|cooperativa.*)\s*\.?\s*(\(.*\)|,.*)?$", re.I)
BODY = re.compile(r"^(asociaci[oó]n|federaci[oó]n|confederaci[oó]n|colegio|gremio|consejo|c[aá]mara|fundaci[oó]n|uni[oó]n|agrupaci[oó]n|cooperativa|grupo|ayuntamiento|sindicato|instituto|sociedad|consorcio|junta|centro|empresa|ute|autocares|autobuses|transportes|construcciones)\b", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def day(text: str) -> str:
    """'5 Jul 2022' -> '2022-07-05'."""
    d, m, y = text.split()
    return f"{y}-{MONTHS[m[:3].title()]:02d}-{int(d):02d}"


def legal_person(name: str) -> bool:
    return bool(FORM.search(name.strip()) or BODY.match(name.strip()))


def firms(names: list[str]) -> list[str]:
    return [n for n in names if legal_person(n)]


def events(text: str) -> list[dict]:
    """[{date, title, kind, fields: {label: [values]}, docs: [(url, name)]}] in the order of the page (newest first)."""
    out = []
    for block in re.split(r'<div class="suceso-fecha-item-wrapper[^"]*">', text)[1:]:
        when = re.search(r'<div class="suceso-fecha">\s*(.*?)\s*</div>', block, re.S)
        title = re.search(r'<span class="suceso-item-title question">\s*(.*?)\s*<div', block, re.S)
        inside = re.search(r'suceso-item-insidetext-wrapper"\s*>(.*?)<div class="suceso-ficheros', block, re.S)
        fields: dict[str, list[str]] = {}
        for p in re.findall(r"<p>(.*?)</p>", inside[1] if inside else "", re.S):
            k, _, v = clean(p).partition(":")
            if v.strip():
                fields.setdefault(k.strip(), []).append(v.strip())
        docs = [(CNMC + u if u.startswith("/") else u, clean(n)) for u, n in re.findall(r'<div class="answer-files".*?</div>', block, re.S) and re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', "".join(re.findall(r'<div class="answer-files".*?</div>', block, re.S)), re.S)]
        name = clean(title[1]) if title else ""
        out.append({"date": day(clean(when[1])) if when and clean(when[1]) else "", "title": name, "kind": re.split(r"\s+-\s+", name)[0], "fields": fields, "docs": docs})
    return out


def header(text: str) -> dict:
    """Fields above the chronology: number, name, status, last result, sectors and subjects by role."""
    main = text[text.find("<main"):]
    top = main[:main.find("Cronología")]
    top = re.sub(r"<script.*?</script>|<style.*?</style>", "", top, flags=re.S)
    flat = [clean(p) for p in re.sub(r"<[^>]+>", "\x00", top).split("\x00")]
    flat = [p for p in flat if p]
    out: dict = {"title": flat[0] if flat else "", "subjects": {}}
    labels = {"Nº Expediente": "number", "Estado": "status", "Último resultado": "last", "Última actualización": "updated", "Tipo": "origin", "Sector": "procedure", "Ámbito CNMC": "scope"}
    i, role, mode = 1, "", ""
    while i < len(flat):
        p = flat[i]
        if p in labels and i + 1 < len(flat):
            out[labels[p]] = flat[i + 1]
            i, mode = i + 2, ""
            continue
        if p == "Sectores":
            mode = "sectors"
        elif p == "Sujetos":
            mode = "role"
        elif mode == "sectors":
            out.setdefault("sectors", []).append(p)
        elif mode in ("role", "subjects") and p in ("Incoado", "Denunciante", "Interesado", "Notificante", "Solicitante", "Denunciado", "Sancionado", "Parte interesada", "Recurrente", "Otros"):
            role, mode = p, "subjects"
        elif mode == "subjects":
            out["subjects"].setdefault(role, []).append(p)
        i += 1
    return out


def parse(text: str) -> dict:
    return {**header(text), "events": events(text)}
