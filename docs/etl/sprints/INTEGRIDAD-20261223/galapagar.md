# One town in depth: Galapagar (`/municipios/madrid/galapagar/`)

**Where we are:** 14 pages (the hub and 13 subjects), 21 open CSV files and 19 offline tests. Every vote of the council since
November 2025, the works, the contracts, the budget, taxes, planning, housing, schools, health centre, crime, elections and the 13
census areas of one town of 37,226 people. **Where we are going:** the same depth for any town that publishes its sittings, without
a page nobody can keep up to date. **What is next:** (1) the sittings of 2027, one by one, until the local elections of 23 May 2027;
(2) the first town that is not in Madrid, to see how much of the builder is general.

## Rerun

```bash
just integridad-galapagar                                                   # what is missing, the build and the tests
.venv-integridad/bin/python etl/integridad_es/galapagar_fetch.py web plenos # only the news of the town hall and new sittings
.venv-integridad/bin/python etl/integridad_es/galapagar_build.py            # JSON, CSV and dictionary, in 5 seconds (--report only prints)
```

It reads `contratos.duckdb` and the grants database, so build those sections first. The sheets next to the builder
(`galapagar_*.csv`) are filled in by hand from official documents, and each row says where it comes from: votes, motions, questions, works,
milestones, contracts in short words, councillors, taxes, planning, budget and local elections.

## Votes of the council

The town hall publishes its agreements and the result of each motion (until January 2026), never who voted what. The votes come from
the official recordings:

| Sittings | Where each vote comes from |
|---|---|
| 27 November 2025 to 28 May 2026 (55 votes) | heard: the stretch of every roll call, transcribed on this machine with an open speech model and read against the agenda |
| 25 June to 17 December 2026 (49 votes) | 45 from the transcript that the town's own video page gives; the 4 it leaves out, heard like the others |

- **The official transcript leaves things out.** In June 2026 it has no trace of two motions: the nationality of the Sahrawis born
  under Spanish rule, which passed, and a committee on the new regional planning law, which did not. In November 2026 it misses two
  unanimous agreements. Read alone it would have said that no motion of the opposition had passed since June, which is wrong. So every
  sitting is checked against its agenda, item by item, and the missing votes are heard.
- **Every row has to add up.** `votes()` stops the build when the seats of the groups that said yes, no or abstained cannot hold the
  votes the chair counted, and the tests repeat it on the published table. In one vote (28 May 2026, native trees) the chair said 15
  and the roll call gives 16: the row says so.
- **Not in the table:** the approval of minutes and the votes about the agenda itself (urgency, withdrawing an item). One of those is
  told in the text: on 26 March 2026 the PP and the whole opposition took off the agenda a motion of Vox against halal school menus.
- `minuto` is the moment the vote starts. The recording of 28 May 2026 repeats some stretches, so its length and speaking times are left out.
- Groups: PP 10, Vox 3, no group 1 (elected with Vox), PSOE 4, Por Galapagar 2, GET 1. Two motions of 24 September 2026 were voted
  almost together; the note of the second says so.

## Traps found

| Source | What goes wrong | What is done |
|---|---|---|
| Contracts platform | some winners are private people, or joint properties named after them | shown as "un particular" or "una comunidad de bienes", without a tax number; a contract without a plain name in the sheet stops the build |
| Contracts: waste and cleaning | FCC won 58.0 of the 83.6 M EUR awarded since 2024, and 54 of them are one contract of 12 years | said with its length, next to the number of contracts |
| Crime (Interior) | 2025 is provisional and "homes" includes outbuildings | said in the notes; towns of 20,001 or more only |
| Spending by policy (Hacienda) | each town hall chooses the policy of each expense, and some run services together with others | the median of every Spanish town of the same size, not one neighbour |
| Census areas (INE) | they carry a number, not a name | names made here from the street index, and the page says so |
| Health centre | the one in Galapagar also serves Colmenarejo; the workload changed definition in 2018, and the complaints index of 2015 came without its decimal point | each series starts in the first year measured the same way; the page says who the centre serves |
| Salaries | the transparency portal says 59,000 EUR for the mayor and the 2027 budget carries 66,404 EUR | both, with their source |
| General election of November 2026 | provisional count | said wherever it is used |

## What is not said, and why

- What a councillor says in a sitting is always somebody's words, with the minute; the answer goes next to it. Personal accusations
  between councillors, homes of private people, victims and relatives stay out.
- Press stories without an official document behind are not on the pages.
- Passing a motion is not doing it: nobody publishes which ones were carried out, and in February 2026 the council voted down (12 to 8)
  a motion that asked for that.
- Nothing here says why a price, a crime figure or a waiting time moved.

## Hosts that did not answer

`docs/etl/name-and-shame-access-blockers.md` has the rows of 30 December 2026 (evidence:
`evidence/accesos-20261230.md`): `infoelectoral.interior.gob.es` refuses scripts, and `sede.galapagar.es` and the page to choose a
health centre time out, from here and from other networks. The town's video page works for everybody else: its provider stopped accepting
connections from ours after we had read the 14 sittings in one night. So ask for the new sittings only, one at a time, and never look for
a way around it.
