# Bid rigging (`/contratos-publicos/carteles/`)

**Where we are:** 28 pages (hub, the ban on contracting, 26 cases), 5 open CSV files, one data file of 334 kB and 45
offline tests. Every decision of the competition authority since 2010 that fined companies for agreeing on public tenders
(33), what the courts did with each fine (364) and the public money the same companies won since January 2024. **What is
next:** rerun when the CNMC publishes a decision or a ruling (three cases are open), follow the ban on contracting (if the
three years count from the final rulings, the one of the railway electrification case can only be started until April 2027),
and add the regional authorities if they ever publish comparable lists. Data retrieved on 2026-12-23; contracts awarded up to 30 November 2026.

## Rerun

```bash
py=.venv-integridad/bin/python
$py etl/integridad_es/carteles_fetch.py                      # search pages, case pages and the links of the catalogue
$py etl/integridad_es/carteles_cases.py                      # which documents are needed
$py etl/integridad_es/carteles_fetch.py --group documentos   # decisions and rulings (only what is missing)
$py etl/integridad_es/carteles_cases.py --screen             # text of the documents; decisions nobody has read yet
$py etl/integridad_es/carteles_build.py                      # checks every quote, date and fine; writes JSON and CSV
$py -m unittest tests.test_integridad_carteles
python3 ui/site/radar/build.py --out /tmp/radar-carteles --only carteles
```

It needs `etl/data/derived/integridad/contratos.duckdb` (see `contratos.md`). Raw files: 2,012 in the manifest, 0.5 GB.
With everything on disk the first command downloads nothing and the build takes 12 seconds. `--force` downloads again:
needed to see new rulings on a page already read.

| File | What it does |
|---|---|
| `carteles_fetch.py` | Downloads and writes the manifest. The CNMC search answers 429 when asked faster than one page every few seconds |
| `carteles_pages.py` | Reads a case page: dates, companies, rulings. Drops people under investigation, who are listed among the companies |
| `carteles_catalog.py` | The 33 cases, the ones left out and why, the bans fixed so far. Read one by one |
| `carteles_fines.py` | One line per company and case: fine, state, tax number, rulings. Read one by one |
| `carteles_cases.py` | Chooses documents, turns them into text, looks for decisions nobody has read |
| `carteles_money.py` | Money won afterwards |
| `carteles_build.py`, `carteles_columns.py` | Checks, JSON, CSV and their column dictionary |

## Sources

| Source | What we take |
|---|---|
| CNMC case search and pages (`cnmc.es/expedientes/…`) | 1,258 cases of conduct, regional and follow-up; 663 documents of the chosen ones |
| Decisions and rulings hosted by the CNMC (PDF, RTF) | Quotes, dates of the agreement, fine per company, outcome, final or not |
| State contracts platform, through `contratos.duckdb` | Awards since January 2024 |
| BOE: Ley 9/2017 arts. 71 to 73, Ley 15/2007 arts. 1, 62, 63 and 72, Comunicación 1/2023 | The ban and who fixes it |
| Treasury page on banned companies; lists of five regions, through `vetos.json` (see `vetos.md`) | What is published about bans |
| Central contract appeals tribunal, resolution 1014/2026 | What happened to the only ban fixed |

No dataset of sanctions exists: `data.cnmc.es` was checked. The judiciary's search (`poderjudicial.es`) and the German
cartel office answer 403 to scripts and `obcp.es` fails its certificate; none of them was needed, the CNMC hosts the rulings.

## Which decisions are in

All four at once: (1) decision of the Council of the CNC or the CNMC since 2010; (2) it declares an agreement between
competitors against art. 1 of the Competition Act; (3) it imposes a fine; (4) its own text says that all or a stated part of
the tenders were of public administrations or public companies. From 174 decisions with a fine for prohibited agreements, 33 stay.

- **How completeness is checked.** `--screen` counts names of public bodies next to a word of tendering and mentions of public
  tenders in the 174 texts, and lists what is neither in the catalogue nor among its exclusions. Searching only for «licitación
  pública» had missed one case (Prosegur and Loomis: metro, rail, post and airports), so names of bodies count too. The best
  score left is 2 names. A test repeats it.
- **Left out on purpose:** 6 explained on the page and 13 near misses with their reason in `LOOKED` (private clients, mostly).
- **24 of the 33 call it a cartel.** The word is used for those only. The 2022 decision on the large builders says it is not
  one, so the page writes it as the name people give it.

## State of each fine

The case page and its follow-up page list rulings by company. Final word on 23 December 2026:

| State | Fines | EUR | Meaning |
|---|---|---|---|
| Confirmed | 87 | 95,342,414 | A court dismissed the appeal |
| Lowered | 45 | 139,028,396 | Stands, with less money (the sum is the original one) |
| No ruling known | 82 | 404,849,706 | The page shows none. It never says whether there is an appeal |
| Unknown | 7 | 3,324,565 | Rulings exist and the page does not say whose |
| Sent back | 28 | 4,827,665 | The Supreme Court quashed the annulment; no new ruling yet |
| Annulled | 110 | 174,928,642 | Never counted as fined |
| Exempt | 5 | 0 | First to report the agreement |
| **Total** | **364** | **822,301,388** | 347 companies |

73 of the 110 annulments come from two cases (waste, 43 of 43; school buses in Navarre, 30 of 32). Without them, 37 of 289.
A fine **stands** when it is confirmed, lowered (not to zero) or without a known ruling: 213 fines, 202 companies.

## Money won afterwards

- Awards without VAT from January 2024, or from the decision if later, to the last monthly archive. Framework ceilings and
  minor contracts are out. Only fines that stand count.
- 152 of the 202 companies have a tax number we are sure of; 130 of them won something: **13,206,576,263 EUR in 10,573
  awards, 5.7 % of 232.9 bn**. 9.63 bn went to 97 companies with a fine a court has already upheld or lowered, 3.57 bn to 55
  without a known ruling.
- **Indra is 38 % of it** (5.01 bn), and 90 % of that comes from Defence, which has nothing to do with its two fines. Every
  page that shows the sum says so.
- **Joint ventures** have their own tax number: 7.70 bn in 820 awards when the name states a member without doubt. Counted
  once, with the whole contract, always apart.
- **The same contract published twice.** The central purchasing office publishes again what other bodies sign under its
  framework agreements: 853 awards, 287.9 M EUR, dropped here. They are still in the figures of `/contratos-publicos/`.
- «Same activity» is a list of CPV codes per case and is wider than what was rigged. «Same bodies» exist for the cases whose
  decision names one or a few.

## The ban on contracting

One decision fixes it (travel agencies, December 2025), 14 send it to the Treasury's advisory board, 3 mention it and 15 do
not. The CNMC says it cannot reach conduct that ended before 22 October 2015: 17 cases are later, 15 invoke it. Of the 14 sent
to the Treasury, one ban is known: Instalaciones Inabensa (S/DC/0598/16, railway electrification) is on the Catalan list,
banned from all the public sector from 20 November 2025 to 19 May 2028. The Treasury does not publish its list, so there may
be more. In 2025 the State board handled 5 cartel cases, and does not say which.

The Catalan competition authority sets the ban in its own decision: 7 times since December 2019, all for public tenders. Five
regions publish their lists: `vetos.md` has the detail.

**Correction (2026-12-23).** The first version of the pages said that no ban of the 14 cases was known and that only Andalusia
and Aragon published theirs. Both were wrong: the Catalan list had not been read.

## Traps

- Some pages link the wrong file: the ruling of Idom as that of PwC, and the National Court's as the Supreme Court's for Bus
  Nort Balear. A note in the table says it.
- Page and ruling disagree for Gévora (page: dismissed; text: upheld in part), for Inteligencia y Media (the reasons back
  the fine, the operative part annuls «en parte») and for one coach company in Murcia (amount). The text of the ruling wins.
- A decision often gives several fines to one company: they are added, and a ruling may touch only one.
- Many decisions make the parent company answer for the fine too. It is not another fined company and its contracts are not
  added, unless it has a fine of its own.
- Regional governments buy under one tax number for all their departments.
- Companies change name: the table gives both names; the tax number decides. Groups are never added up as one company.
- People: executives fined under art. 63.2 and sole traders are counted at most, never named. No free text is stored next to
  a name in any published file, and a test looks for ids, emails and forms of address, also in this note.

## What the data cannot say

- Agreements nobody has discovered, or whether anybody has agreed again. Winning contracts after a fine is legal.
- Whether a fine without a ruling is appealed, final or paid.
- The share of each member in a joint venture, and what was won before 2024.
- Decisions of the regional authorities (Catalonia, Basque Country, Andalusia, Galicia…): no common list to go through.

## Open doubts

- S/0001/21 says in a footnote that S/DC/0614/17 is final («sentencia firme AN»); the page of that case shows no ruling.
- Campezo Obras y Servicios, S.A. (105.7 M EUR won) is left out: no document ties it to the two fined companies of that group,
  and one notice calls it «Pabisa Campezo», the name of a sister company that was not fined.
- 7 fines of the 2009 road tenders cannot be matched with a ruling.
- The main page of the builders' case and its follow-up page differ on whether it is final.
