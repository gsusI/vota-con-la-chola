# Pay and declared wealth of politicians (`/sueldos-politicos/`)

**Where we are:** 7 pages (summary, president and ministers, members of parliament, regional presidents, posts paid more than the
president, pay after leaving, declared wealth), 7 open CSV files, 22 offline tests. **What is next:** the portal publishes the 2026
list in January 2027 and the gazette the 2026 declarations by 31 March 2027: add the year to `YEARS`, the notice to `NOTICES` and `NEW`.

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/sueldos_fetch.py    # portal, gazette, chambers, regions, six other countries, INE, OECD, Eurostat
.venv-integridad/bin/python etl/integridad_es/sueldos_build.py    # page data + ui/site/public/datos/sueldos/*.csv
.venv-integridad/bin/python -m unittest tests.test_integridad_sueldos
```

Every figure of `sueldos_fuentes.csv` carries the literal text that proves it. If the text is no longer in the document, the build stops.

## What it measures

- **Unit of the main list:** one post and year in the Transparency Portal list (8,931 lines, 2013-2025). The list has no names.
- **Whole years only:** a line with dates, or under 60,000 € outside embassies, is part of a year and stays out of medians and shares.
- **Finding 1:** in 2025, 394 of 428 posts in Spain (92 %) were paid more than the president (95,943.96 €); with embassies, 396 of 530.
  Between 2013 and 2025 the share was 89-96 %. It is not new and it is not one government.
- **Finding 2, why:** the budget act fixes less than the president's pay for the three ranks below a minister, and adds a productivity
  bonus "assigned by the head of the department". The list gives one total, so the bonus is a subtraction: total, minus what the act
  fixes with both extra payments, minus seniority. Only in years with an act of their own (2013, 2014, 2017, 2021, 2022, 2023). In 2023
  the medians were 44,785 € (State secretaries), 44,055 € and 34,598 € (directors general). In 7 of 11 ministries every director
  general got the same within 5 %.
- **Finding 3, long series:** the president earned 5.2 average full-time wages in 1990 and 2.7 in 2025. In real terms −39 % since 1990,
  −24 % since 2009, −3 % since 2013. Three base years on the page, so the choice is visible.
- **Finding 4:** 39 % of what a member of Congress from outside Madrid is paid is untaxed, and on 14 April 2026 the Bureau refused to say
  who waived it (file 2025/111).
- **Finding 5:** no declaration of assets came out in 2015, 2016 or 2017. The 1,487 of four years came out on 29 September 2018 as 715
  page images.
- **Consolidated figure:** one dot per post on a shared scale from zero, by kind of post, with the president and the average wage as
  lines. It settles two stories at once: "whoever is in charge is paid most" and "they are paid like anybody else".

## Rules of the text

- Being paid more than the president is a comparison, not a fault. The page says so.
- Names only for members of the Government, regional presidents and the people the portal itself names in its compensation register.
- A change in declared wealth proves nothing on its own: the page lists the ordinary reasons and says the gazette gives none.
- Homes are declared at cadastral value, which by law cannot exceed the market value, and mortgages in full. That is why some net
  figures are negative, and the chart says so.
- The compensation register is read with the portal's own rule for totals of 0 € and on the day of its last update.

## Traps

- After a change of departments the list repeats some posts under both names: one is kept.
- 2015 and 2016 include the extra month withheld in 2012 and paid back then. In 2018 few posts were paid the whole year.
- The 2018 notice of assets is made of images. The 69 figures of the Government were copied from each image and compared with two
  automatic readings (`sueldos_gobierno_2018.csv`). Nobody else of that notice enters any total.
- One declaration of 2025 prints "550.0000": it could be 550 or 550,000, so that person is left out of the totals.
- INE has the price index since 2002: earlier years are chained with its own monthly yearly rates.

## Looked at and left out

- **Bonus per person:** the list has no names, so none is published.
- **Congress for 12 or 14 payments:** its page gives the monthly amount and not the number. The page shows both and compares with 14, the
  number the Senate states.
- **More countries:** only those whose official document can be checked. The page says they are seven with Spain, not the whole Union.
- **Average embassy pay:** in 2020 and 2021 the list gives them more than twice the other years, without a reason.

## Access problems

- `congreso.es` answers 403 to scripts: its pay page is read from an archive.org copy, and the page says so.
- `larioja.org` shows a challenge page to scripts: same solution.

## For a person to settle

- Óscar Puente's 2025 line is 77,831.44 €, under the base pay of a minister, and the list gives no reason. Ask the portal.
- Four of the five people "being paid" in March 2025 read as "waived" today, because the register has stopped. Ask for the update.
