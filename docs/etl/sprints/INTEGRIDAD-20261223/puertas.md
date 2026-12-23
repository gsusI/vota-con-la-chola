# Revolving doors (`/puertas-giratorias/`)

**Where we are:** 5 pages (summary, full list, ex-ministers, defence, communication consultancies), 2 open CSV files, 15 offline
tests. **What is next:** refresh when the portal updates its list (it says "updated on 22 May 2026, data to April 2026") and add
the gazette notice of the second half of 2026 to `NOTICES`.

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/puertas_fetch.py --refresh   # portal, gazette, La Moncloa, Ibex 35, rulings
.venv-integridad/bin/python etl/integridad_es/puertas_build.py             # page data + ui/site/public/datos/puertas/*.csv
.venv-integridad/bin/python -m unittest tests.test_integridad_puertas
```

A destination that is not in `puertas_destinos.csv` stops the build and prints its key: give it a readable name, a group and a type.

## What it measures

- **Unit:** one permit of the Office of Conflicts of Interest (article 15 of Ley 3/2015) in the Transparency Portal list: 644
  permits to 340 people, 29 January 2014 to 28 April 2026.
- **Check against an outside count:** up to April 2025 the list gives 597 permits, the number note 110 of the European
  Commission's 2026 Rule of Law report on Spain quotes (it counts 323 people; we count 318 after joining spelling variants).
- **Denominators:** 58 ministers left the Government in that period (La Moncloa cabinet lists): 12 of 24 of Rajoy's and 10 of 34 of
  Sánchez's have a permit. For everybody else, 2,330 declarations of assets on leaving office since 2015 against 321 people with a
  permit; the first number includes people who only changed post, and the page says so.
- **Ibex 35:** the company, or its parent, was in the index on the day of the permit, from the historical composition the stock
  exchange publishes. Foundations do not count.
- **Defence:** awards of the Ministry of Defence since January 2024, by tax number, without joint ventures (562 awards, 10,839 M€,
  not split between partners). "Sin concurso" is code 3 of the platform, negotiated without a public notice.
- **Consolidated figure:** kind of office × kind of destination, in % of people. It settles two stories at once: "they all end in a
  big company" and "they only go back to their old job".

## Rules of the text

- A permit is an official approval. The pages say "asked for" and "has a permit", never that somebody took the job, and never link a
  hire to a contract or a decision.
- Private people named in a destination are written as «un particular»; the original text stays in the raw file.
- The only sanction mentioned links to the gazette and does not name the person.

## Looked at and left out

- **Permits against contracts of the former ministry:** 29 of the 159 permits since 2024 match a supplier, but most matches say
  nothing (electricity, a newspaper subscription). Only the defence table was published.
- **Refusals one by one:** the press has published some; the portal does not, so the page gives the official rate and says what is missing.
- **One 2021 permit** goes to a company in a court case still open. It is a plain row of the list, without comment.

## Watchdog facts

- Proceedings opened under Ley 3/2015: 11 since 2015, none in the ten half-years from July 2021 to June 2026. Under the
  Transparency law, 31.
- Article 22.2 asks the half-yearly notice to give how many officials did not comply. 21 of the 22 notices do not.
- Source of the "no sign of unjustified enrichment" quote: ruling R CTBG 2025-0362, page 2, the Office's own answer.
- France (HATVP, 2025 report, pp. 70-71): 369 opinions, 4.9 % refused, 78.6 % with conditions. It also covers civil servants, so the
  page calls the comparison indicative.

## For a person to settle

- The portal does not say which body one "Dirección General Adjunta del Servicio Jurídico y Vicesecretaría del Consejo" belongs to
  (probably the CNMV). It is shown as «sin precisar».
- The portal gives 6 June 2018 as the last day of a minister who served from 7 June to 11 September 2018. We keep the official
  date and say so.
