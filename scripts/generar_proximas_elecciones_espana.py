#!/usr/bin/env python3
"""Write the next-elections snapshot that ships with the open dataset: JSON and a Markdown table.

Dates, laws and rules live in ui/site/radar/elections.py, which also builds the public page /calendario-electoral/.
Standard library, no network.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ui" / "site" / "radar"))
import elections as E  # noqa: E402

JSON_OUT = ROOT / "etl/data/published/proximas-elecciones-espana.json"
MD_OUT = ROOT / "docs/proximas-elecciones-espana.md"
# Official PDF kept among the raw files. scripts/audit_document_provenance.py reads where it came from in this snapshot.
CAPTURES = [{
    "source_id": "jec_andalucia_2026_calendario", "name": "Junta Electoral de Andalucía - calendario electoral 2026", "format": "pdf", "content_type": "application/pdf", "status": "ok",
    "url": "https://www.juntaelectoralcentral.es/cs/jec/documentos/Andalucia_2026_calendario.pdf", "raw_path": "etl/data/raw/election_calendar/jec_andalucia_2026_calendario.pdf",
    "content_sha256": "45f6d2c192fd3ec3aee7c399f975bd130f8413beabbda3c2b4c7b661c4642ef3", "bytes": 727586,
}]
WHEN = {"latest": "como muy tarde, {date}", "after": "después del {date}", "window": "{date} a {date_end}, prevista"}


def build(today: date) -> dict:
    """The registry holds the last vote of each chamber as of CHECKED, so an earlier day would list votes already held."""
    return {**E.snapshot(max(today, E.day(E.CHECKED))), "scraped_sources": CAPTURES}


def to_markdown(snap: dict) -> str:
    def when(e: dict) -> str:
        return WHEN.get(e["date_precision"], "{date}").format(**e)

    def early(e: dict) -> str:
        return "no" if not e["can_be_earlier"] else f"sí, desde el {e['earlier_from']}" if e["earlier_from"] else "sí"

    rows = [f"| {when(e)} | {e['election']} | {e['territory']} | {early(e)} | [{e['last_date']}]({e['last_source_url']}) | [{e['law']}]({e['source_url']}) |" for e in snap["events"]]
    steps = [f"| {s['start']}{'' if s['end'] == s['start'] else ' a ' + s['end']} | {s['title']} | [{s['source']}]({s['source_url']}) |" for s in snap["local_election_calendar"]]
    return "\n".join([
        "# Próximas elecciones en España", "",
        f"Fecha de referencia: **{snap['reference_date']}**. Leyes y convocatorias consultadas el {snap['checked']}.", "",
        "Archivo generado por `just etl-elecciones` desde `ui/site/radar/elections.py`. No se edita a mano.",
        f"Página pública, con las reglas de cálculo: <{snap['page']}>.", "",
        "| Próxima fecha | Elección | Territorio | ¿Puede ser antes? | Última vez | Ley que la fija |", "|---|---|---|---|---|---|", *rows, "",
        "## Municipales: fechas y plazos", "", "| Fecha | Qué pasa | Norma |", "|---|---|---|", *steps, ""])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--today", type=date.fromisoformat, default=date.today(), help="reference day (YYYY-MM-DD)")
    ap.add_argument("--json-out", type=Path, default=JSON_OUT)
    ap.add_argument("--md-out", type=Path, default=MD_OUT)
    args = ap.parse_args()
    snap = build(args.today)
    for path, text in ((args.json_out, json.dumps(snap, ensure_ascii=False, indent=2) + "\n"), (args.md_out, to_markdown(snap))):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    late = E.outdated(E.day(snap["reference_date"]))
    if late:
        print(f"update the last vote of {', '.join(late)} in ui/site/radar/elections.py", file=sys.stderr)
    print(f"{len(snap['events'])} elections, next {snap['events'][0]['date']}")
    return 1 if late else 0


if __name__ == "__main__":
    raise SystemExit(main())
