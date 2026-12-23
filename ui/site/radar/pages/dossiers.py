"""/accountability-dossiers/actors|issues/<slug>/: one light page per actor and per topic of the public ledger.

They were Next.js pages (ten files and 325 kB each, 11,500 files for 1,147 pages). Same URLs, one small file each,
kept out of the search index: they are an audit trail, not something people look for.
"""
from __future__ import annotations

import json
import re
import unicodedata

from kit import Page, esc, fecha, link, num, prose, section, stats, table

BASE = "accountability-dossiers/"
ROLE = {"abstained": "Abstención", "appointed": "Nombró", "approved": "Aprobó", "audited": "Auditó", "contracted": "Contrató", "current_owner": "Responsable actual", "delegated": "Delegó",
        "delegated_to": "Delegó", "dismissed": "Cesó", "enforced": "Ejecutó", "funded": "Financió", "implemented": "Implementó", "proposed": "Propuso", "published": "Publicó",
        "responsible": "Responsable", "subsidized": "Subvencionó", "unknown": "Sin señal", "voted_against": "Votó no", "voted_for": "Votó sí"}
KIND = {"person": "Persona", "group": "Grupo parlamentario", "party": "Partido", "institution": "Institución"}


def stable_hash(value: str) -> str:
    """The djb2 variant of dossier-utils.mjs (32-bit XOR), so every old address keeps working."""
    h = 5381
    for ch in value:
        unit = ord(ch) if ord(ch) < 0x10000 else 0xD800 + ((ord(ch) - 0x10000) >> 10)
        h = ((h * 33) ^ unit) & 0xFFFFFFFF
        h = h - 0x100000000 if h & 0x80000000 else h
    h &= 0xFFFFFFFF
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while h:
        h, r = divmod(h, 36)
        out = digits[r] + out
    return out or "0"


def dossier_slug(value: str) -> str:
    raw = str(value or "unknown")
    base = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFKD", raw)).lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:96] or "item"
    return f"{base}-{stable_hash(raw)}"


def actor_url(a: dict) -> str:
    return f"/{BASE}actors/{dossier_slug(a.get('actor_key') or a.get('actor_label') or 'actor')}/"


def issue_url(i: dict) -> str:
    return f"/{BASE}issues/{dossier_slug(i.get('issue_id') or i.get('label') or 'issue')}/"


def title_case(name: str) -> str:
    """Official registers write names in capitals; people read them better in title case."""
    if name.upper() != name:
        return name.replace("Grupo parlamentario GRUPO PARLAMENTARIO", "Grupo Parlamentario").replace("Grupo parlamentario", "Grupo Parlamentario")
    small = {"DE", "DEL", "LA", "LAS", "LOS", "Y", "I", "EL"}
    return " ".join(w.lower() if w in small and k else w.capitalize() for k, w in enumerate(name.split()))


def roles(r: dict) -> str:
    return ", ".join(f"{ROLE.get(k, k)} ({num(v)})" for k, v in sorted((r or {}).items(), key=lambda kv: -kv[1])[:5])


def span(a: str | None, b: str | None) -> str:
    return "sin fecha" if not a else fecha(a) if a == b or not b else f"{fecha(a)} a {fecha(b)}"


def day(e: dict) -> tuple[str, str]:
    iso = e.get("event_date") or e.get("published_date") or ""
    return (fecha(iso) if iso else "sin fecha", iso)


def source(e: dict) -> str:
    u = str(e.get("source_url") or "")
    return f'<a href="{esc(u)}">fuente oficial</a>' if u.startswith(("http://", "https://")) else esc(e.get("source_title") or "")


def pages(ctx):
    d = json.loads(ctx.public(BASE + "data/dossiers.json").read_text(encoding="utf-8"))
    ledger = json.loads(ctx.public(BASE + "data/ledger.json").read_text(encoding="utf-8"))
    samples = {a.get("actor_key"): a.get("sample_entries") or [] for a in ledger.get("actors") or []}
    entries = {i["issue_id"]: i.get("entries") or [] for i in ledger.get("issues") or []}
    crumbs = [("Responsabilidades", f"/{BASE}")]
    note = prose("Una fila por voto o acto oficial. El registro es una muestra: no recoge toda la actividad. [Descarga el registro completo](/accountability-dossiers/data/ledger.json).")
    for a in d["actors"]:
        name, kind = title_case(a.get("actor_label") or a["actor_key"]), KIND.get(a.get("actor_kind"), "Actor")
        rows = [[day(e), e.get("issue_label") or e.get("title") or "", ROLE.get(e.get("accountability_role"), ""), source(e)] for e in samples.get(a["actor_key"], [])[:60]]
        body = stats([("Actos registrados", num(a["entries_total"]), "votos y decisiones"), ("Asuntos distintos", num(a["issues_total"]), ""), ("Periodo", span(a["first_date"], a["last_date"]), "")]) if a.get("first_date") else ""
        body += section("En qué asuntos aparece", table(["Asunto", ("Actos", "n"), "Qué hizo"], [[link(issue_url(i), i.get("issue_label") or i["issue_id"]), (num(i["entries_total"]), i["entries_total"]), roles(i.get("roles"))] for i in a.get("top_issues") or []], raw=(0,)), id="asuntos")
        if rows:
            body += section("Actos con su fuente", note, table(["Fecha", "Asunto", "Qué hizo", "Fuente"], rows, raw=(3,)), id="actos")
        yield Page(path=actor_url(a)[1:], title=f"{name}: votos y decisiones registradas", h1=name, crumb=name, eyebrow=kind, dek=roles(a.get("roles")), crumbs=crumbs, body=body, robots="noindex,follow",
                   description=f"{num(a['entries_total'])} actos oficiales registrados de {name}, con la fuente de cada uno.")
    for i in d["issues"]:
        name = i.get("label") or i["issue_id"]
        rows = [[title_case(e.get("actor_label") or ""), ROLE.get(e.get("accountability_role"), ""), day(e), source(e)] for e in entries.get(i["issue_id"], [])[:80]]
        body = stats([("Actos registrados", num(i["entries_total"]), "votos y decisiones"), ("Participantes", num(i["actors_total"]), "personas, grupos e instituciones"), ("Periodo", span(i["first_date"], i["last_date"]), "")]) if i.get("first_date") else ""
        body += section("Quién participa", table(["Quién", ("Actos", "n"), "Qué hizo"], [[link(actor_url(a), title_case(a.get("actor_label") or a["actor_key"])), (num(a["entries_total"]), a["entries_total"]), roles(a.get("roles"))] for a in i.get("top_actors") or []], raw=(0,)), id="participantes")
        if rows:
            body += section("Actos con su fuente", note, table(["Quién", "Qué hizo", "Fecha", "Fuente"], rows, raw=(3,)), id="actos")
        yield Page(path=issue_url(i)[1:], title=f"{name[:110]}: quién votó qué", h1=name if len(name) < 170 else name[:167] + "…", crumb=name[:60], eyebrow="Asunto", dek=roles(i.get("roles")), crumbs=crumbs, body=body, robots="noindex,follow",
                   description=f"{num(i['actors_total'])} participantes y {num(i['entries_total'])} actos oficiales registrados sobre este asunto, con su fuente.")
