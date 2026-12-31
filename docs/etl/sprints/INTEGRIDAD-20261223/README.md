# INTEGRIDAD-20261223 · Radar de integridad

**Where we were:** the site explained votes and public finances, but nothing systematic about who controls public money,
who lobbies, what the courts found or which duties public bodies skip. 1,150 thin auto-generated dossier pages made up
74 % of the sitemap.

**Where we are going:** one section of light, indexable pages built from official data, each figure with its source, its
retrieval date and a downloadable table. **Where we are now:** the sections below are built (`ui/site/radar/nav.json`
switches them on). **What is next:** each note says what to refresh and when.

| Slice | Pages | Question it answers |
|---|---|---|
| Ayuntamientos | `/municipios/…` (one per town) | Who governs, what they earn, what they owe, do they pay on time and file their accounts? |
| Galapagar | `/municipios/madrid/galapagar/…` | What is being decided in one town, who votes what, where the money goes, which irregularities are on record and how does it compare with towns of its size? |
| Contratos | `/contratos-publicos/…` | Who wins public contracts, with how much competition, and which bodies depart from what others buying the same do? |
| Cárteles | `/contratos-publicos/carteles/…` | Which companies were fined for agreeing on public tenders, what did the courts say and what have they won since? |
| Empresas vetadas | `/contratos-publicos/vetadas/…` | Which companies are banned from public contracts, where, why, and what do they win meanwhile? |
| Préstamos para armamento | `/contratos-publicos/defensa/` | Which companies does the State lend to at 0 % to build weapons, when is it paid back and what is not published? |
| Empresas | `/empresas/…` | What stands in every register about each group of companies, and do the ones that lobby win with less competition? |
| Subvenciones | `/subvenciones/…` | Who receives public grants, could others apply, and how late does the public register know? |
| Lobbies | `/lobbies/…` | Who meets whom, how often, and where is there no register at all? |
| Corrupción | `/corrupcion/…` | What have the courts found, how long does it take, who was pardoned? |
| Puertas giratorias | `/puertas-giratorias/…` | Which former senior officials got a permit to work in the private sector, and where? |
| Sueldos | `/sueldos-politicos/…` | What do politicians earn, who is paid more than the president and what do they declare? |
| Partidos | `/financiacion-partidos/…` | How much public money do parties get and what does the Court of Auditors find in their accounts? |
| Deberes incumplidos | `/deberes-incumplidos/…` | Which legal duties do the State and the regions skip? |
| Doble vara | `/doble-vara/…` | Where did the same party vote opposite ways depending on whom it affected? |

## Contracts

- ETL code: `etl/integridad_es/<slice>_*.py`. Raw files in `etl/data/raw/integridad/<slice>/` (not versioned) with a
  `manifest.json` (url, sha256, bytes, retrieved). Derived working files in `etl/data/derived/integridad/<slice>/`.
- What the site build reads: `ui/site/radar/data/<slice>*.json` (small, committed, <= 2 MB each) and the open data
  people download: `ui/site/public/datos/<slice>/*.csv` (committed, <= 8 MB each, UTF-8, comma, header row, ISO dates).
  Contracts are the exception (see `contratos.md`, Size).
- Pages: `ui/site/radar/pages/<slice>.py` with `pages(ctx)`. Read `ui/site/radar/kit.py` (blocks and charts) and preview
  with `python3 ui/site/radar/build.py --out /tmp/radar-<slice> --only <slice>`. Standard library only in `ui/site/radar`.
- Tests: `tests/test_integridad_<slice>.py` (unittest, offline, small fixtures): parsing traps, totals that must add up,
  and the figures quoted in the copy.
- Method note: `docs/etl/sprints/INTEGRIDAD-20261223/<slice>.md`: sources, traps, numbers checked, what the data cannot say.

## Rules for every number and every sentence

1. Primary official source, linked, with retrieval date. If the official host blocks scripts, say so and log it in
   `docs/etl/name-and-shame-access-blockers.md`.
2. A signal is not a finding. Only a final judgment or a decision by the competent body is written as a fact about
   conduct. Never name private individuals; public officials only for what the official source says about their office.
3. Denominator first (per person, per 100 contracts, share of total). Axes start at zero. One axis per chart.
4. Compare with peers or over time before writing "high" or "low", and publish what contradicts the thesis.
5. No causal verbs for things that only happen together. No "solo"/"apenas" next to a larger gap on the same page.
6. Say what is missing: bodies that do not report, regions with their own portal, years not covered.
7. Copy in plain Spanish from Spain, for a reader with no background: short sentences, the number in the title, no jargon
   without an explanation, no English words, no engagement bait, no AI mentions.
8. Amounts that look like typing errors are flagged and left out of totals, and the page says how many.
