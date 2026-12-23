# Public grants (`/subvenciones/`)

**Where we are:** 969 pages (8 articles, one page per region and ministry, 15 of unions, employers and farm organisations,
903 of the private organisations with 10 million euros or more since 2022), 9 open CSV files and 32 offline tests. Data
retrieved on 2026-12-23. **Where we are going:** anybody can look up an association, a company or a town hall and see what
it was granted, whether others could apply, and how long the public took to know. **What is next:** (1) the grants of 2025,
from January 2028, when the database takes the names of private people out of that year; (2) look up the 77 % of 2024 calls
not yet read (3 % of the money); (3) ask the Basque Country when its data will be complete.

## Rerun

```bash
just integridad-subvenciones                                               # the four steps below
.venv-integridad/bin/python etl/integridad_es/subvenciones_fetch.py        # what is missing, about 250 MB; --only <group>, --check
.venv-integridad/bin/python etl/integridad_es/subvenciones_load.py         # subvenciones.duckdb, 30 s
.venv-integridad/bin/python etl/integridad_es/subvenciones_build.py        # CSV and JSON of the pages, 25 s
.venv-integridad/bin/python -m unittest tests.test_integridad_subvenciones
python3 ui/site/radar/build.py --out /tmp/radar --only subvenciones
```

Two requests at a time at most, with a pause: the database is shared, cuts any query at 60 seconds and says it may restrict
abusive use. A full year of grants is about 120 pages of 10,000 rows and takes about 45 minutes.

`subvenciones_grupos.py` says which bodies belong to each union or employers' organisation and gives a readable name to the
best known beneficiaries. `tildes.py` puts back accents and short forms. `subvenciones_direcciones.csv` fixes the address of
each page: a name may change later, its address does not.

## Sources

| Source | What it gives | Address |
|---|---|---|
| National grants database (BDNS), run by the State auditor (IGAE) | every grant of 2023 and 2024 to an organisation, every grant since 2022 of the followed ones, the form and budget of each call, yearly large beneficiaries, register of final penalties | `infosubvenciones.es`, API |
| State inventory of public bodies (INVENTE) | tells a public company, foundation or consortium from a private one, by tax number | `pap.hacienda.gob.es`, API |
| Settled budgets of town halls, 2024 (CONPREL) | what each one spends on aid to families, non-profits (articles 48 and 78) and firms (47 and 77) | `serviciostelematicosext.hacienda.gob.es`, Access file |
| Yearly reports of the IGAE, 2013 to 2025 | finished checks and how many ask for money back | `igae.pap.hacienda.gob.es`, PDF |
| Ley 38/2003 and Real Decreto 130/2019 | when a grant may go without a call, and the deadline to register it | `boe.es`, API |
| Eurostat `gov_10a_main`, D3PAY, S13 | subsidies of all administrations, % of GDP, by country | `ec.europa.eu`, API |

## Numbers checked

- The 1.150.621 grants of 2023 and the 1.203.470 of 2024 are all there: the count of the database, one by one, is the same.
- 2024 without tax breaks (155 millones, eleven months of deadline) and without the yearly payment to renewable plants
  (4.326 millones, set by law): 1.156.620 grants, 34.387 millones, 345.988 organisations.
- Private organisations got 18.142 millones: 56 % after comparing applications, 18 % in open calls without comparing, 14 %
  without a call to several, 8 % (1.502 millones) without a call to only one, 4 % with a form not looked up.
- Form known for 11.790 of 50.190 calls: 97 % of the money. In a random sample of the small ones most had no
  call: 75 % of those of the regions, 82 % of the State, 87 % of local bodies. The page says so.
- Late: 45,7 % of the grants of 2024 and 38,6 % of the money; 42,7 % of the grants of 2023. Register dates follow the
  sequence of grant numbers in more than 99,9 % of the cases, so they do not look rewritten later.
- Town halls: 1.841 say they spend 50.000 euros or more a year on aid; 420 of them (23 %) have no call of their own since
  2022, 347 none ever. They add up to 72,8 millones. Other bodies of the same town count as the town hall.
- Checks: 1.590 finished from 2013 to 2025, 926 (58 %) ask for money back. The IGAE does not choose them at random.
- Final penalties for very serious infringements in the public register: 4, to 2 companies, by one region, 30.004 euros.

## Rules

- **One beneficiary only**: in 2024, when one organisation alone got money under that record; in other years, when it got at
  least 90 % of its budget. A record with no budget never counts.
- **Loans and guarantees** count by the aid they carry, which the database calculates, never by the money lent.
- **Foreign and international bodies** are a group of their own: neither private nor Spanish public. They hold 572 of the
  2.074 millones given to one non-public body without a call (contributions to UN agencies, mostly).
- **Largest grants of each organisation**: added up by call. The same call repeated 15 times said nothing.
- **People**: grants to private people are never downloaded for years that still name them. People inside the title of a call
  become «[nombre]». Homeowners' associations and civil partnerships are counted, not named.

## Traps

- «Concesión directa - canónica» is open to anybody who meets the conditions; «instrumental» is the one without a call.
- The database pages by month: a query without dates, or of a full year, goes over its 60 seconds.
- The same organisation comes with several names and one tax number, cut at different lengths; the most used one wins.
- A company's tax number ends in a digit. `A3213214D` is a UN agency.
- Titles in capitals lose proper names when lowered: capitals come back from how the same words are written in normal titles.
- «Ayuntamiento de Orotava, la», «EXCMO. Cabildo», «PROV.»: `office()` rewrites them the way people do.
- The database shows town halls under 2.784 tax numbers with calls; the budgets file has 6.859 with accounts.

## What the data cannot say

- Whether the money was paid, or given back.
- Why there was only one beneficiary: often a law or a budget names it, or it had won a tender before.
- The full figures of the Basque Country, which does not send all its data yet, according to the IGAE.
- Whether a town hall without calls gave the money through another body, or gave aid that is not a grant.

## For a person to decide

- The largest grants without a call usually come from a rule that names who gets them (Unión Profesional, 200 millones, Real
  Decreto 876/2024). The page links to the record of the call; somebody may want to add the rule behind each one.
- The 420 town halls can be sent to the IGAE with the list.

## Files in `/datos/subvenciones/`

| file | rows |
|---|---|
| beneficiarios.csv | 62.838 |
| concesiones-mayores-beneficiarios.csv | 23.557 (9,9 MB: over the 8 MB of the other sections) |
| convocatorias-2024.csv | 11.790 |
| ayuntamientos.csv | 7.967 |
| un-solo-beneficiario-2024.csv | 3.198 |
| registro-por-organismo.csv | 2.050 |
| sindicatos-y-patronales.csv | 1.031 |
| formas-2024.csv | 128 |
| control-igae.csv | 13 |
