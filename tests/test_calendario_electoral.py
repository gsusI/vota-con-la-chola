"""Election dates come from two rules of the electoral act: they must give the past votes exactly, and the page must follow."""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ui" / "site" / "radar")]
import elections as E  # noqa: E402
from pages import calendario  # noqa: E402
from scripts import generar_proximas_elecciones_espana as cli  # noqa: E402

TODAY = date(2026, 12, 23)


class Rules(unittest.TestCase):
    def test_the_fixed_rule_gives_the_last_five_local_votes(self):
        for issued, vote, _ in E.PAST_LOCAL:
            self.assertEqual(E.fourth_sunday_of_may(int(vote[:4])).isoformat(), vote)
            self.assertEqual((E.day(vote) - E.day(issued)).days, 55)

    def test_the_term_rule_gives_the_day_castilla_y_leon_voted(self):
        for _, before, issued, vote, _ in E.PAST_TERM:
            t = E.at_term(E.day(before))
            self.assertEqual((t["issued"].isoformat(), t["vote"].isoformat()), (issued, vote))

    def test_every_registered_vote_was_held_54_days_after_its_call(self):
        for r in [*E.REGIONS, E.LOCAL, E.GENERAL, E.EUROPE]:
            self.assertEqual((E.day(r["last"]) - E.day(r["called"])).days, 54, r["id"])

    def test_a_term_that_runs_out_ends_in_a_vote_on_the_same_weekday(self):
        for r in E.REGIONS:
            if r["rule"] == "at_term" and r["id"] != "cataluna":
                self.assertEqual(E.latest(r).weekday(), E.day(r["last"]).weekday(), r["id"])


class Calendar(unittest.TestCase):
    def setUp(self):
        self.snap = E.snapshot(TODAY)
        self.ev = {e["event_id"]: e for e in self.snap["events"]}

    def test_dates_for_the_2027_round(self):
        same_day = {k for k, e in self.ev.items() if e["date"] == "2027-05-23" and e["date_precision"] == "day"}
        self.assertEqual(same_day, {"municipales", "entidades-menores", "ceuta-melilla", "cabildos", "consejos-insulares", "juntas-generales"}
                         | {f"autonomicas-{r}" for r in ("asturias", "cantabria", "castilla-la-mancha", "la-rioja", "madrid", "murcia", "navarra")})
        for r in ("canarias", "comunitat-valenciana", "illes-balears"):  # in May only if their president dissolves the chamber
            self.assertEqual((self.ev[f"autonomicas-{r}"]["date"], self.ev[f"autonomicas-{r}"]["date_precision"]), ("2027-06-27", "latest"))
        self.assertEqual(self.ev["generales"]["date"], "2030-12-29")
        self.assertEqual(len([k for k in self.ev if k.startswith("autonomicas-")]), 17)

    def test_every_row_links_its_law_and_its_last_call(self):
        for e in self.snap["events"]:
            self.assertTrue(e["law"] and e["source_url"].startswith("https://") and e["last_call"] and e["last_source_url"].startswith("https://"), e["event_id"])
            self.assertLess(e["last_date"], TODAY.isoformat())
            if e["can_be_earlier"]:
                self.assertTrue(e["early_law"] and e["early_source_url"].startswith("https://"), e["event_id"])

    def test_deadlines_run_in_order_from_the_call(self):
        steps = {s["id"]: s for s in self.snap["local_election_calendar"]}
        self.assertEqual({k: steps[k]["start"] for k in ("europeos", "censo", "convocatoria", "correo", "votacion", "constitucion")},
                         {"europeos": "2026-12-30", "censo": "2027-01-01", "convocatoria": "2027-03-30", "correo": "2027-05-13", "votacion": "2027-05-23", "constitucion": "2027-06-12"})
        starts = [s["start"] for s in self.snap["local_election_calendar"]]
        self.assertEqual(starts, sorted(starts))
        self.assertTrue(all(s["start"] <= s["end"] for s in steps.values()))

    def test_after_the_vote_the_calendar_moves_on_and_asks_for_the_update(self):
        after = date(2027, 5, 24)
        ev = {e["event_id"]: e for e in E.snapshot(after)["events"]}
        self.assertEqual(ev["municipales"]["date"], "2031-05-25")
        self.assertNotIn("europeos", {s["id"] for s in E.snapshot(after)["local_election_calendar"]})
        self.assertEqual(E.outdated(TODAY), [])
        self.assertEqual(set(E.outdated(after)), {"Municipales", "Asturias", "Cantabria", "Castilla-La Mancha", "La Rioja", "Comunidad de Madrid", "Región de Murcia", "Navarra"})
        self.assertIn("Canarias", E.outdated(date(2027, 6, 28)))

    def test_files_to_download(self):
        rows = list(csv.DictReader(io.StringIO(E.to_csv(self.snap))))
        self.assertEqual([r["event_id"] for r in rows], [e["event_id"] for e in self.snap["events"]])
        ics = E.to_ics(self.snap)
        self.assertEqual(ics, E.to_ics(E.snapshot(TODAY)))
        self.assertNotIn("\n", ics.replace("\r\n", ""))
        self.assertTrue(all(len(x.encode()) <= 75 for x in ics.split("\r\n")))
        text = ics.replace("\r\n ", "")
        uids = re.findall(r"^UID:(.+)$", text.replace("\r", ""), re.M)
        self.assertEqual((len(uids), len(set(uids))), (text.count("BEGIN:VEVENT"), text.count("END:VEVENT")))
        self.assertIn("SUMMARY:Elecciones generales (como muy tarde)", text)
        for a, b in re.findall(r"DTSTART;VALUE=DATE:(\d{8})\s+DTEND;VALUE=DATE:(\d{8})", text):
            self.assertLess(a, b)


class PageAndExport(unittest.TestCase):
    def test_the_page_answers_with_the_date_and_drops_what_has_passed(self):
        p, _ = calendario.page(TODAY)
        self.assertIn("23 de mayo de 2027", p.title)
        self.assertTrue(70 <= len(p.description) <= 165, len(p.description))
        for text in ("30 de diciembre de 2026", "27 de junio de 2027", "29 de diciembre de 2030", 'data-until="2027-05-23"'):
            self.assertTrue(text in p.body, text)
        self.assertFalse(re.search(r"\bNone\b|\bnan\b|@@|\{[a-z_]+\}", p.body), "unfilled value")
        later, _ = calendario.page(date(2027, 1, 20))
        self.assertFalse("¿Vives en España y eres de otro país" in later.body, "the notice outlives its deadline")
        for day in (date(2027, 5, 23), date(2027, 5, 24), date(2028, 7, 1), date(2031, 1, 1)):
            body = calendario.page(day)[0].body
            self.assertFalse(re.search(r"\bNone\b|\bnan\b|@@", body), day)

    def test_the_build_writes_the_three_files(self):
        out = {}
        ctx = mock.Mock(write=lambda rel, text: out.update({rel: text}))
        pages = list(calendario.pages(ctx, today=TODAY))
        self.assertEqual([p.path for p in pages], ["calendario-electoral/"])
        self.assertEqual(set(out), {f"calendario-electoral/{f}" for f in ("data/election-calendar.json", "elecciones.csv", "elecciones.ics")})
        self.assertEqual(json.loads(out["calendario-electoral/data/election-calendar.json"])["schema_version"], E.SCHEMA)

    def test_the_command_writes_the_copies_of_the_open_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = ["x", "--today", "2020-01-01", "--json-out", f"{tmp}/a.json", "--md-out", f"{tmp}/a.md"]
            with mock.patch.object(sys, "argv", args), mock.patch("builtins.print"):
                self.assertEqual(cli.main(), 0)
            snap = json.loads(Path(tmp, "a.json").read_text(encoding="utf-8"))
            self.assertEqual(snap["reference_date"], E.CHECKED)  # never earlier than the registry
            self.assertEqual(len(snap["scraped_sources"][0]["content_sha256"]), 64)
            self.assertEqual(Path(tmp, "a.md").read_text(encoding="utf-8").count("](https://"), 2 * len(snap["events"]) + len(snap["local_election_calendar"]))

    def test_the_committed_copies_match_the_registry(self):
        snap = json.loads(cli.JSON_OUT.read_text(encoding="utf-8"))
        self.assertEqual(snap["checked"], E.CHECKED, "run `just etl-elecciones` after changing elections.py")
        self.assertEqual(snap["events"], E.snapshot(E.day(snap["reference_date"]))["events"], "run `just etl-elecciones` after changing elections.py")


if __name__ == "__main__":
    unittest.main()
