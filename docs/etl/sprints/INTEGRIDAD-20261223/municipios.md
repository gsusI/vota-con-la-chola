# Town halls (`/municipios/`)

**Where we are:** 8,191 pages (one per town hall, one per province, six rankings, and the hub with the map), 3 open CSV files, 10 offline
tests. **What is next:** refresh the payment periods every quarter, the accounts in the spring, and the mayors when the
official register is back. Data retrieved on 2026-12-23.

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/municipal_fetch.py      # official files + manifest.json (url, sha256, date)
.venv-integridad/bin/python etl/integridad_es/municipal_build.py --report
python3 etl/integridad_es/municipal_publish.py                        # ui/site/public/datos/municipios/*.csv + radar/data/municipios.json
python3 -m unittest tests.test_integridad_municipios
python3 ui/site/radar/build.py --out /tmp/radar-municipios --only municipios
```

## Sources

| Data | Official source | Joined to a town hall |
|---|---|---|
| Population on 1 January 2026, codes | INE (`pobmun.zip`, `diccionario26.xlsx`) | base: 8,132 |
| Mayor, council, party list, date in office | Register of mayors and councillors, snapshot of 2026-02-12 | 66,895 posts |
| Mayors' and councillors' pay in 2024 | ISPA, Ministry of the Civil Service | 6,934 mayors; 1,195 town halls did not send it |
| Average payment period, 14 quarters from June 2023 | Ministry of Finance | 8,132 in the last quarter |
| Debt on 31 December, 2013-2025 | Ministry of Finance | 8,113 (2013) to 8,132 (2025) |
| Yearly accounts not filed (2022-2024) | Observatorio de Rendición, Court of Auditors, updated 2026-12-21 | 1,110 town halls with a year missing |
| Coordinates (map only) | Wikidata, CC0, by INE code | |

The exact file, sha256 and date of each one are in `ui/site/radar/data/municipios.json`.

## Method and traps

- **Join on the INE code, by province and name.** The payment-period workbooks from December 2025 carry a «Código» column that
  is shifted against the entity on its row, so it is never used as a key; in the earlier ones it only confirms the name.
  A name shared by two towns of the same province never matches.
- **Tax number is not a key.** In about 47 % of the town halls the number inside the NIF differs from the INE code.
- **«Sin Datos» is not zero:** the town hall reported nothing that quarter, and the page says so.
- **Accounts:** Navarre and the Basque Country file with their own bodies and are left out (blank, not «no»).
- **Pay cap:** general cap of Law 31/2022 (additional provision 27) with the 2024 rise. The file does not separate years of
  service, which do not count for the cap, so an amount above it «asks for an explanation» and nothing more. The Basque
  provinces set their own caps and are left out.
- **Comparing parties:** the share of town halls with a problem depends on their size and region. The page compares what each
  party has with what its town halls would have at the average of their size band and region.
- **Rankings of debt per head** start at 5,000 inhabitants: one building site distorts a village.

## What the data cannot say

- Why a town hall did not file or pay late, or whether the money was well spent.
- What the current mayor did before taking office: the page gives the date they took it.
- Mayors who changed after 2026-02-12: the official register has been «en mantenimiento» (see the blockers log).

## Checks

Totals add up to the official ones (population, seats); five towns checked against the source files; the figures quoted in
the copy are recomputed by the tests.
