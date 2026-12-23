# Public contracts (`/contratos-publicos/`)

**Where we are:** 2,810 pages (hub, seven checks and rankings, 1,300 contracting bodies, 1,502 companies), a block on every
town hall page with contracts, 8 open CSV files and offline tests for every trap below. **What is next:** add each month when its archive is
out (`Integridad PLACSP` workflow), and follow up companies that win under several tax numbers of one group. Data retrieved
on 2026-12-23; contracts awarded up to 30 November 2026.

## Rerun

```bash
gh workflow run integridad-placsp.yml -f targets="main:202612 aggregated:202612 minor:202612"   # the portal is slow: 2-3 h per month
just integridad-placsp-pull <run id>       # Parquet into etl/data/derived/integridad/placsp (not versioned)
just integridad-contratos                  # contratos.duckdb, open CSV, radar/data/contratos, tests (about 1 min)
just integridad-cruces                     # cartels and revolving doors read contratos.duckdb: rebuild them after it
python3 ui/site/radar/build.py --out /tmp/radar --only contratos
```

## Sources

| Family | Official archive | Period read |
|---|---|---|
| `main` | Tenders on the State platform (PLACSP), without minor contracts | January 2023 to November 2026 |
| `aggregated` | Tenders the regional platforms send to PLACSP | January 2024 to November 2026 |
| `minor` | Minor contracts published on PLACSP | 2018 to November 2026 |

865,795 tenders, 1,044,104 awarded lots and 3,642,939 minor contracts after keeping the newest version of each file. The
main window of the pages is January 2024 to November 2026 (753,462 awards, 232.9 bn EUR without tax); minor contracts run
from 2018, and the checks per body from 2023.

## The five checks

A body is compared with the country buying the same: expected value = national rate of its cell (contract type × CPV division
× size band), or of the contract type when the cell is small. It «se sale de lo normal» with at least the ratio below **and**
three standard deviations over the expected number.

| Check | Ratio | Minimum data | Bodies that stand out |
|---|---|---|---|
| One bidder in open competition | 1.2 | 30 lots | 148 of 1,235 (12 %) |
| Negotiated without a call | 2 | 30 lots | 130 of 1,285 (10 %) |
| Minor contracts in the last tenth under the legal limit | 1.5 | 50 contracts of 5,000 EUR or more | 81 of 697 (12 %) |
| Same company, three or more of those in one year | 2, and 3 cases | 50 contracts of 5,000 EUR or more | 50 of 697 (7 %) |
| Published more than a quarter late | 25 % of them | 30 contracts of 5,000 EUR or more | 94 of 739 (13 %) |

Of the 683 bodies with four checks or more, 394 have none, 224 one, 54 two and 11 three or more. The first thresholds
flagged one body in four, which is not «out of the ordinary»: they were raised until each check pointed at about one in ten.

## Rises that stop at a legal ceiling

Works contracts with one lot and published amendments that add up (first price + changes = final price), by how much the
price went up, in steps of one point: 4,904 contracts, 34 % of them in the four steps that end at a ceiling of Ley 9/2017.

| Up to | Ceiling | Step before | At the ceiling | Step after |
|---|---|---|---|---|
| 10 % | measured units over the project, no amendment needed (art. 242.4) | 168 | 300 | 132 |
| 15 % | over it, a change to works counts as substantial (art. 205.2) | 155 | 389 | 104 |
| 20 % | changes the tender documents already allowed (art. 204) | 143 | 528 | 45 |
| 50 % | additional works or unforeseen circumstances (art. 205.2) | 57 | 452 | 2 |

Tragsa, a State company, has 337 of the 452 (46 % of its 734 rises; 3 % in all other bodies); 249 are machinery rentals.
Without it the step is still there: 33, 115 and 2. One of its amendment notices was read in the official portal
(TSA0082382, 29 June 2026) and matches the archive. Read as a fact, not as a finding: a ceiling also stops contracts that
needed more. Services and supplies are left out of the chart because a year of extension over two also gives exactly 50 %.

## Checked against the official report

OIReScon, *Informe Anual de Supervisión 2026*, module I, year 2025, counted its way (framework set-ups out, one bidder over
everything not negotiated without a call):

| 2025 | Ours | Official |
|---|---|---|
| Awarded lots | 241,583 | 250,226 |
| Money | 98.74 bn EUR | 112.33 bn EUR |
| Without a call, lots | 9.5 % | 9.8 % |
| Without a call, money | 27.4 % | 26.5 % |
| One bidder | 41.9 % | 41.9 % |

Most of the money gap is explained: 3.86 bn EUR are awards the platform carries twice (below) and the rest of what we drop
are impossible amounts. With both left in and by date of the award notice, our files give 244,893 lots and 107.31 bn EUR
(−2 % and −4 %). The report says it does not modify the data of the platform except for obvious errors. The remaining 4 % is
unexplained. With our stricter definition (only lots any company could win) the 2025 figure for one bidder is 35.0 %.
EU Single Market Scoreboard 2024: 33 % in Spain, 28 % in the median country.

## Method and traps

- **The same award twice.** When a joint venture wins, many bodies publish the award with a provisional registry number and
  again with the tax id of the venture; other lots repeat the whole ceiling once per winner. If the rows of a lot add up to
  more than its budget, the lot counts once; with several companies behind, nobody is credited (`contracts_build.once`). In
  2024-2026: 5,058 rows for 2,121 lots, 10.5 bn EUR that would have been counted twice, mostly railway and road works.
- **The central purchasing office publishes again what others award.** The Dirección General de Racionalización y
  Centralización de la Contratación (S2801213F) puts out, under its own name, contracts another body had already awarded
  against its framework agreements: same company, same day, same cent. The copy is dropped and the body that buys keeps the
  contract (`contracts_build.republished`): 853 awards and 287.9 M EUR in 2024-2026. What only the office publishes stays.
- **A joint venture published with the tax number of one partner.** 1,076 awards and 5.9 bn EUR in 2024-2026: the platform
  gives the number of a partner while the name is that of the venture (`contracts_publish.VENTURES`), or an official list
  says so (`OFFICIAL`). The money goes to nobody, because the share of each partner is not published; the page of the
  company says how many there are and for how much. Until 2026-12-23 they were added to that partner: Airbus Defence and
  Space goes from 3,834 to 1,233 M EUR, Acciona Construcción from 671 to 257, Telefónica Soluciones from 2,054 to 1,857.
- **Winners with the buyer's own tax number.** 62 awards and 852 minor contracts name the body itself as the winner, a slip
  when filling in the form. The award counts for the buyer and nobody is credited: one public company looked like a
  supplier with 148 M EUR in contracts from itself.
- **Framework agreements are ceilings.** System codes 1 and 2 never add up as money, and neither do files whose own title
  starts with «acuerdo marco» when the field says «none» (0.6 bn EUR).
- **Rises.** A final price over ten times the announced ceiling is taken as a typing error (5 files). Of the 5,160 contracts
  over their ceiling, 580 end at exactly one and a half, two or more times the award: extensions the body left out of the
  estimate. An award under 5 % of the estimate is a price per unit and gets no percentage.
- **Codes of a web page inside titles** (`&nbsp;`, or half of one where the title was cut) go out; names that end in `&E` or
  `&T` stay whole (`contracts_publish.plain`).
- **People inside company names.** Some bodies write who signs, a tax id or an email in the name of the firm: they are cut
  out, a person in a joint venture becomes «un particular», and a test looks for ids and emails in every published file.
- **Share at the limit over contracts of 5,000 EUR or more.** Below that sum the law lets a body leave out what it pays from
  petty cash (Ley 9/2017 art. 63.4). With every contract as base, the share mostly measured who publishes small purchases
  (correlation 0.88 between bodies).
- **Legal limit of the day:** 18,000 and 50,000 EUR before 9 March 2018, 15,000 and 40,000 since. The pile of contracts
  moved with it, which is the best evidence that the pile is about the limit.
- **Impossible amounts** (zero, over 5,000 M EUR, or more than 1.5 times the budget of the lot) are counted, never added up.
- **Who the buyer is.** The platform has 12,666 bodies under names that change (ministries renamed, boards of the same
  institution). Names come from the platform tree, matched node by node; the tax number decides what is one body, except for
  the regional platforms, which do not send it: those carry a key of ours that never leaves the build.
- **Overruns** compare the price after the last published change with the estimated value, which already includes extensions
  and foreseen changes. Only one-lot files whose initial price, changes and final price add up: 22,396.
- **People** who win contracts are counted, never named; a tax id of a person inside a title is replaced by `[DNI]`.

## Stable addresses and repeatable builds

- `etl/integridad_es/contratos_direcciones.csv` keeps the address of every page ever published, by tax number. A better
  spelling of a name changes the title, never the address. Commit it with each rebuild.
- A page stays while the body or company is within 5 % of the cut (`contracts_publish.SLACK`), so nobody enters and leaves
  the site for a few euros.
- Two builds from the same archives give the same bytes: decimals instead of floats for sums, and a tie-break in every
  ranking. Checked with six full builds.

## What the data cannot say

- Whether a contract was split on purpose: only a control body or a court can say. The list counts contracts.
- Minor contracts of Catalonia, the Basque Country, Andalusia, Madrid, Galicia, Navarre and La Rioja: their platforms do not
  send them to the State archive. Nor do they send contract changes.
- What was paid: these are awards without tax, all in the year of the award.

## Size

`ui/site/radar/data/contratos/` holds 13.6 MB (two files of about 6 MB, one entry per page) and `sobrecostes.csv` is 8.4 MB:
the only exceptions to the limits in the sprint README. Pages: 47 MB of HTML, 2,810 static files.
