# Deberes incumplidos (`/deberes-incumplidos/`)

**Where we were:** `/visualizaciones/democracia/` listed overdue budgets and appointments once (snapshot of 11 November
2026); nothing measured the other duties or compared regions.
**Where we are:** 29 pages (hub, 9 articles, 19 dependency pages by territory), 22 open CSV files, 231 official files
with their hash, offline tests that recompute the headline figures. Data retrieved on 2026-12-23.
**What is next:** see "Next steps" and "For a person to settle".

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/deberes_fetch.py             # what is missing; --only igae,funds; --refresh downloads again
.venv-integridad/bin/python -W ignore etl/integridad_es/deberes_build.py   # raw -> ui/site/radar/data/deberes*.json + ui/site/public/datos/deberes/*.csv (20 s of CPU)
python3 -m unittest tests.test_integridad_deberes                          # 3 s, system python
DEBERES_REBUILD=1 python3 -m unittest tests.test_integridad_deberes.Rebuild  # raw files on disk give the same tables, byte by byte
python3 ui/site/radar/build.py --out /tmp/radar-deberes --only deberes
```

The build stops when a total does not add up, a legal text changes its wording or an amount typed in the code is no longer in
its document. `deberes_catalog.py` describes every CSV column. `fuentes.csv` is the public copy of the manifest.

## Duties, sources and latest values

| Duty | Norm | Official source | Latest value |
|---|---|---|---|
| Dependency: answer in time | Ley 39/2006, art. 28 and final provision 1 | IMSERSO, monthly workbooks 2012-2026 and deaths files | 268 days on average (30 Nov 2026), 71 (Ceuta) to 526 (Murcia); 10 of 19 territories over 180 |
| Operate within 180 days (5 procedures) | RD 1039/2011, annex | Ministry of Health, waiting lists by region | 6.9 % of patients over six months (June 2026); 6.2 % a year before |
| Obey EU law in time | TFEU 258 and 260 | Commission, infringement search (one query per country) | 121 open cases, the most of the 27 (mean 71.7); 32 are five years old or more |
| Pay suppliers in 30 days | LO 2/2012 art. 4, RD 635/2014 | Ministry of Finance, monthly series since April 2018 | 7 of 17 regions over 30 days (Oct 2026); central government 24.9; Social Security 8.7 |
| Budgets on time | Constitution art. 134, LO 8/1980 art. 21 | Gazette: State laws since 1983, index of regional laws since 2008 | State on the 2023 budget; 8 of 17 regions started 2026 without theirs |
| Report State investment by region | Ley 47/2003 art. 135 | IGAE, workbooks 2015-2022 and catalogue of publications 2026 | Nothing after June 2022 |
| Answer information requests and obey the Council | Ley 19/2013 | Council of Transparency, rulings and follow-up workbooks | 906 rulings since 2023 without proof of compliance; 41 % of 2026 State complaints were for silence |
| Spending rule | LO 2/2012 art. 12 | Ministry of Finance, 2025 report | 16 of 17 regions over 3.2 % |
| Fewer temporary public jobs | Ley 20/2021 art. 2 | INE, Labour Force Survey, table 65330 | 27.3 % (2026 Q3); 32.0 % in 2021 Q3 |
| Renew State bodies when their term ends | Constitution arts. 122 and 159, LO 3/1981, LO 2/1982, Ley 17/2006 | Gazette appointments; summaries read up to 2026-12-23 | 28 of 28 renewals since 2000 late, median 205 days; two pending |

Cost, where an official figure exists: 25,096 people died from January to November 2026 before being assessed or getting
the benefit; EUR 154.7 M in Court fines that official documents prove; EUR 824.6 M of recovery money cut for good.

## Choices that change the reading

- **Dependency limit.** The matrix uses 180 days: six months was the rule for almost all the period behind the average.
  Ley 4/2026 wrote three months in article 28 (in force 23 Oct 2026) and left six in final provision 1; RDL 36/2026
  corrected it from 12 Nov 2026 and calls the mismatch a technical error. No transitional rule was found.
- **Compare regions by days, not by people waiting.** IMSERSO warns that not every region reports its files in progress.
  A flow estimate (assessments in a year x mean days / 365) gives about 217,600 people waiting for assessment against
  72,229 official, 27,900 against 113 in Madrid. The page labels it as ours.
- **The two steps do not add up to the total days**: they are averages over different people.
- **A day late is late.** Bodies count from the end of the term, budgets from 1 January, drafts from 30 September.
  The late figures say how many were long: 11 of 28 renewals took over a year.
- **Drafts and acting governments.** Four of the twelve late or missing drafts since 2012 (2012, 2017, 2020, 2024) had their
  deadline with the Cortes dissolved or an acting government; the table says so, with the decree.
- **RTVE** (board elected in 2006): the delay stops at the provisional administrator of July 2018; the full council
  came in March 2021. 20 of 28 renewals need three fifths of a chamber; the Government and CGPJ turns and RTVE do not.
- **Changes** of a day or less (dependency) and of half a day (payments) count as no change.
- **Temporary staff** measures all contracts, the 8 % target covers structural posts. The page shows three official
  measures: the survey (27.3 %), the figure Spain sent to the Commission (32.78 %, January 2026) and the ministry's split
  (40 % in regions, 4.7 % in central government, June 2026 note).
- **Investment** uses 2015-2018 and 2021, the years with a plan by region. High-speed rail (Adif Alta Velocidad) was 30 %
  of the plan and 67 % of the gap; the País Vasco is lowest with it (43 %) and without it (54 %). The State entrusted the
  Gipuzkoa stretch to the Basque Government (BOE-A-2018-1053) and no report says how those works are counted.
- **Recovery money is not a fine.** Two definitive cuts: C(2026) 8813 (EUR 626,615,891, abuse of temporary contracts) and
  C(2026) 5646 (EUR 197,971,828, tax reform). Held back without a final decision: EUR 537,135,759 of the sixth payment and
  EUR 1,518,634,979 of the last one (C(2026) 9555; Spain has two months from 11 Dec 2026 to answer). "More than five
  times" compares with the documented fines: the waste-water penalty after September 2022 has no official total.

## Traps

- IMSERSO: sheet `25solaltabaja` has a percentage column next to the count; Ceuta and Melilla share a row until March 2026;
  the 2018 page is called `informes-publicados-2028`; a 31 February; death files named `evo_` and `evol_`, with hidden
  leading numbers.
- Payment series: month labels change format in July 2019 and tables headed "miles EUR" hold euros.
- Transparency: the follow-up workbooks name the region only since 2024, and hold a few rows fewer than the web tables.
- Gazette index of regional laws: needs year, month and day pages; it skips Ley 4/2017 of Cataluña (added separately from the
  DOGC) and shows no 2026 laws at all for Aragón and Castilla y León.
- **Cataluña 2018 and 2019** count as years without a budget law: Decreto-ley 3/2018 and 8/2018, 1/2019, 14/2019 and 2/2020
  (BOE-A-2020-3784: "la situación de prórroga presupuestaria, en concreto de la Ley 4/2017") cite the extension.
- Ruling texts write thousands in three ways ("10 950 000", "15000000", "50.000").
- INE table 2853 (population) ends in 2021: later years come from the dependency workbooks.

## Hosts that failed (for the public blockers log)

User agent in every case: `Mozilla/5.0 (compatible; open-data-research)`.

| Host | Command | Result | UTC |
|---|---|---|---|
| congreso.es | `curl -s -A "$UA" https://www.congreso.es/entradap/l14p/e18/e_0186138_n_000.pdf` | HTTP 403 "Access Denied", 434 bytes; same for `/l12p/e11/e_0111926_n_000.pdf` and `/l15p/e10/e_0103274_n_000.pdf` | 2026-12-23 08:47 and 10:14 |
| eur-lex.europa.eu | `curl -s -A "$UA" 'https://eur-lex.europa.eu/legal-content/ES/TXT/?uri=CELEX:62017CJ0205'` | HTTP 202 with an empty body; publications.europa.eu used instead | 2026-12-23 10:14 |
| sanidad.gob.es | `curl -s -A "$UA" https://www.sanidad.gob.es/estadEstudios/estadisticas/inforRecopilaciones/listaEspera.htm` (and `listaEsperaInfAnt.htm`) | HTTP 404 on the index pages; the PDF files answer | 2026-12-23 10:14 |

`igae.pap.hacienda.gob.es` rejected one request in the morning ("Página Rechazada" with HTTP 200) and answered later: not
a block. **Publication stopped, worth an entry of its own:** the IGAE catalogues of 2025 and 2026 say of the investment
report by region "A partir de 2023 esta publicación ha dejado de elaborarse", while article 135 still requires the data
every six months and the pages of 2023, 2024 and 2025 still cite that duty with no files.

## Dropped, and why

- Deficit targets by region: the 2025 report does not say who met theirs. The spending rule stays in the hub, with one year.
- Transparency in the 17 regions: most have their own council and there is no common statistic.
- First consultations and tests: no national maximum.
- CNMC, CNMV and Nuclear Safety Council terms: series not gathered.
- Cost of late payments and of extended budgets: no official figure found. The IGAE's quarterly report on payment terms
  (fourth quarter of 2025) covers the State only and gives what is overdue (EUR 9.7 M), not the interest paid. A web search
  for an estimate of the extended budgets by AIReF, the Banco de España or the Court of Auditors found none.

## Next steps

1. Coordinator: `live` for the module in `nav.json`. `catalog.py` already reads `deberes-catalogo.json`, and `/datos/` lists the 22 tables once the module is live.
2. Monthly rerun: IMSERSO, payments and infringements change every month; surgery in spring and autumn.
3. February 2027: final decision on the EUR 1,518.6 M; add cuts to other countries to compare.
4. Spending rule before 2025, and terms of the CNMC, CNMV and CSN.

## For a person to settle

- Whether applications filed before 12 November 2026 keep the six-month term (no transitional rule found).
- Publishing our estimate of people waiting for assessment next to the official count.
- How the Basque high-speed works enter the investment figures: ask the IGAE.
- Whether Aragón and Castilla y León passed any 2026 law that the gazette index has not listed yet. The register of the
  Ministry of Finance also shows both on extended budgets.
- `/visualizaciones/democracia/` is out of date: elections of 29 November, the Ombudsman vacancy (BOE-A-2026-24124) and conflict
  7378-2026 (BOE-A-2026-26019).
- The label "acting" for the Government once a new prime minister is appointed: rerun `acts` and `boe`.
