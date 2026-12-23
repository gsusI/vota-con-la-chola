# Party money (`/financiacion-partidos/`)

**Where we are:** 17 pages (the main article, one on what the Court of Auditors found and 15 party pages), 15 open CSV files
and 77 offline tests. Data retrieved on 2026-12-23. `nav.json` has the section as not live. **Where we are going:** the same
rule for every party, from official documents, with a page or a link for each figure. **What is next:** (1) read the first
quarterly notice of the State payments after the election of 29 November 2026, and only then compute the new split of money
between parties; (2) add the Court's report on the 2023 and 2024 accounts when it is approved; (3) ask the Ministry of the
Interior for the electoral subsidy of July 2023 by party, which no document found gives.

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/partidos_fetch.py            # 82 files, about 300 MB; --check compares sha256
.venv-integridad/bin/python etl/integridad_es/partidos_build.py            # CSV, data/partidos.json, partidos-catalogo.json (7 s)
.venv-integridad/bin/python -m unittest tests.test_integridad_partidos
python3 ui/site/radar/build.py --out /tmp/radar-partidos --only partidos
```

`partidos_mapa.py` says who is who, `partidos_lectura.py` reads the documents, `partidos_hallazgos.py` holds the quotes of
the Court with their page. The build stops if a sum, a quote or an article of the law does not match its document, if a quote
does not start on the page given, or if the last report states a breach that is neither quoted nor set aside (next section).

## Sources

| Source | What it gives | Address |
|---|---|---|
| Notices of the Ministry of the Interior in the BOE, 19 quarters from 2021T4 to 2026T3 | what the State paid to each party: running costs and security | `boe.es`, `BOE-A-…` in `fuentes.csv` |
| Court of Auditors, reports 1.262, 1.378, 1.468, 1.532, 1.573 and 1.711 | income, debt, opinion and findings, accounts of 2014 to 2022 | `tcu.es`, PDF |
| Court of Auditors, report 1.616 | general election of July 2023: expenses checked and cuts proposed | `tcu.es`, PDF |
| Court of Auditors, four lists of sanctioning procedures (June 2026) | fines, and what the Supreme Court did with them | `tcu.es`, PDF |
| Court of Auditors, filing platform | who filed the accounts of 2016 to 2025, and when | `cuentaspartidospoliticos.es` |
| National subsidies database, category «partidos políticos» | grants registered by any administration since 2022 | `infosubvenciones.es`, API |
| Official results of the general elections of 2019 and 2023; orders and decrees of 2026 | votes, seats, amounts for the election of November 2026 | `boe.es` |
| LO 8/2007, LO 5/1985 (LOREG), LO 3/2015 and Ley 38/2003 | the rules, checked in the consolidated text in force | `boe.es`, API |
| National Statistics Institute | consumer prices and population | `servicios.ine.es`, API |
| European Parliament, study PE 694.836 (2021), table 1 | public share of the income of parties in the 27 countries | `europarl.europa.eu`, PDF |

`congreso.es` was not used for the reports: the copies of `tcu.es` answer to scripts.

## Which source answers what

The State payments (BOE) are complete for the money of the State. The audited accounts (Court) are complete for the parties
with seats or votes that gave them a subsidy, all givers included, but stop at 2022. The subsidies database is the most recent
and the least complete: 6.799 ayudas, 437,92 millones, 717 números fiscales. It is not
used for totals per party.

- It shows 8,92 millones of local money in 2022; the audited accounts of 25 parties have 38,06. Regional: 2,71 against 56,80.
- In 2023 it has 75,43 millones of State running costs; the State paid 52,66. The July change of split was registered again
  without cancelling the first grants.
- It has no State electoral subsidy, and Ley 38/2003 (art. 4) leaves the money of parliament and council groups out of it.

## Who is who in the subsidies database

First the tax number, then the name, in the order written in `partidos_mapa.py`. `beneficiarios-y-partidos.csv` publishes the
decision and the rule for each tax number. Amounts in millions of euros.

| clase | nif | concesiones | importe | what it is |
|---|---|---|---|---|
| partido | 490 | 5.089 | 411,05 | one party of the map, by tax number or by the name of the party inside the name of the group |
| coalicion | 29 | 185 | 2,38 | several parties together: never split |
| otro | 90 | 650 | 3,34 | a local or regional party, or a voters' group, outside the map |
| no_partido | 92 | 801 | 20,82 | a union, NGO, foundation, youth branch or other body that is not a party |
| sin_identificar | 16 | 74 | 0,35 | the name does not say it |

## Numbers checked

- Public money in the income of the parties with audited accounts, 2022: 71,4 % (173,12 de 242,46 millones), 25 parties. The Court writes 70 %
  for 2021 and 2022 (report 1.711, printed p. 451): it is the share without election money (70,31 % and 70,04 %).
  Its 73 % for 2020 does include it (73,12 %).
- The State pays 52.704.140,00 euros a year for running costs. With the results of July 2023, a seat is worth
  50.194,42 euros a year and a vote 1,4713 euros. The formula of art. 3 of LO 8/2007 gives each payment of the BOE
  within one euro, before and after the change of 24 July 2023.
- Debt with banks and other lenders: 183,61 millones in 2016 and 60,62 millones in 2022. There is no
  annex for 2014, 2015, 2018 and 2021: for those years the pages use the balance sheet of each party, bank debt only.
- Opinions of 2014 to 2022: 250 cuentas, 37 favourable without exceptions, 138 with exceptions, 64
  unfavourable and 11 without opinion.
- Sanctions on yearly accounts: 87 procedures, 13 fines for 1.780.723,56 euros. The Supreme Court annulled
  1.260.780,94 euros of them.
- Time to approve a report, from 30 June (last day to file) to approval: between 15 and 53 months; 41 for the accounts of 2022.
  Art. 16 of LO 8/2007 gives six months from the day the accounts are received.

## What is quoted about each party, and why the list is complete

`tribunal-citas.csv` has 162 sentences of report 1.711 about single parties. The rule is the same for all of them: every
reason or limit behind the opinion on the accounts, and every sentence that ties a fact to a breach of LO 8/2007 or of the limit
for cash payments (Ley 7/2012). `reproaches()` finds them in the section of each party (144 statements), and the build stops if
one is not quoted. `APART` lists the five exceptions with their reason (repetitions, words of the party, a point where the
Court states no breach).

- The number of quotes is not a ranking. One member of the Court voted against the report because, among other reasons, it gives
  «una información diferente entre formaciones políticas» (PDF p. 470). The page says so.
- The 161 opinions of 2017 to 2022 were compared with the charts printed by the Court. One differs: Más Madrid, 2020.
- `tribunal-recuento.csv` counts parties per breach, always with the Court's own number. The grid of the page shows the nine
  breaches that at least five of the six reports count, whether they improve or not. For the notes to the accounts the
  measure changes in 2020: from then on the Court also counts what the accounting plan of the parties asks for.
- Bank debt that was not paid (`impagos`): five cases found in the reports. The reports give no list, so there may be more.

## Traps

- The payments of the third and fourth quarters of 2023 mix two splits: the old one until 23 July, the new one from 24 July.
  The notice of 2024T2 pays two quarters.
- The 2016 income annex counts election money inside the State subsidies too: running costs are the total minus the election
  column. The 2016 report prints the names of some parties as images.
- In 2022, 11 of the 25 parties include in their accounts those of some or all of their groups (12 in 2021), and the others only
  what the groups hand over. The Court says that this breaks no rule (report 1.711, printed p. 448). The money that stays outside is
  public too, so the share of public money is a minimum and the size of two parties cannot be compared directly.
- Sumar and Junts are not in the Court's accounts of 2022. Compromís and other coalitions file as a coalition, so the platform
  shows «no presentada» under the tax number of one member: the pages do not count that as not filing.
- 30 June 2024 was a Sunday and the platform gives no day of filing: «fuera de plazo» for the accounts of 2023 is copied as it is.
- The set of audited parties changes every year (25 to 31). Totals say how many there are.
- Five grants of one council had an internal path instead of a title: the CSV says so.
- `tcu.es` rejects the `curl` of macOS; the fetch uses `requests`. The BOE API needs `Accept: application/xml`.

## Official figures that do not match each other

Pages are those of the PDF, except where «printed» is written.

| Where | Difference |
|---|---|
| Report 1.378, p. 659 | the rows add up to 500,78 euros less than the printed total: a negative line of UPyD is not subtracted |
| Report 1.573, p. 422 | the printed total of 2020 is 9 cents lower than its rows |
| Report 1.711 and its summary, published apart | security money to give back for 2021: 103.235,32 euros in the report (p. 464 and 497), 87.519,73 in the summary, which is not in the manifest |
| Report 1.711 | debt of all the parties over their balance sheets at the end of 2022: 14 % in the text (p. 454), 12,44 % in the annex (p. 483) |
| Report 1.711 | election money of 2021: 13,19 millones in the text, 13,10 in the annex |
| Report 1.711 | conclusion 28 (printed p. 457) names two parties without rules for their contracts; the section on Nueva Canarias (printed p. 251) says that it had none either. The page gives the count and says this |
| Report 1.711 | «60,61 millones con entidades de crédito» includes 3,05 millones owed to other lenders |
| Report 1.573 | Más Madrid 2020: its section (p. 205) says that the accounts «no presentan fielmente» its situation; the chart (p. 436) and conclusion 6 give it an opinion with exceptions. The pages use the section and say so |
| List of sanctions | prints the tax number of Nueva Canarias next to Más País |
| List of sanctions and LO 8/2007 | the ruling on the lowest fines for election spending: «Tribunal Constitucional 62/2024» in the list, «Sentencia del TS 69/2024, de 24 de abril» (BOE-A-2024-10947) in the note to art. 17 bis of the consolidated law |
| Annexes of 2016 and 2018 | two lines with zeros in every column are left out: Podemos-Ahora Alto Aragón filed the accounts of 2016 too late to be audited, and Más País did not exist in 2018 |

The pages use the annex when text and annex differ.

## What the data cannot say

- How much public money each party has received since 2023 from regions, councils and parliaments: no audited accounts yet.
- How much each party got for the election of July 2023: the Court proposes cuts, it does not list the subsidies.
- How the split changes after 29 November 2026: the official results were not in the BOE on 23 December 2026.
- Whether a finding is an offence, or who is responsible. Pages quote the Court and name parties, never people.
- Whether Spain gives parties more or less than other countries with the same measure: the European study uses estimates of
  different years and leaves out the money of parliament groups. It is shown apart from our 71 %.
- How much the banks recovered from Unió Democràtica and from Iniciativa per Catalunya Verds.

## For a person to decide

- Report 1.711 has two passages about what one identifiable person did with party money: printed p. 241 (Nueva Canarias) and
  printed p. 327 (PSOE, a local branch). No page or CSV copies them; the Court page says that such passages exist and are left out.
- The differences of the table above can be sent to the Court of Auditors.

## Files in `/datos/partidos/`

| file | rows |
|---|---|
| estado-pagos.csv | 847 |
| registro-subvenciones.csv | 6799 |
| beneficiarios-y-partidos.csv | 717 |
| votos-y-escanos.csv | 33 |
| tribunal-ingresos.csv | 248 |
| tribunal-totales.csv | 9 |
| tribunal-deuda.csv | 248 |
| tribunal-opiniones.csv | 250 |
| tribunal-citas.csv | 199 |
| tribunal-recuento.csv | 83 |
| sanciones.csv | 688 |
| cuentas-presentadas.csv | 9469 |
| elecciones-2023-gastos.csv | 16 |
| pares-europeos.csv | 27 |
| fuentes.csv | 82 |
