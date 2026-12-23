# Interest-free State loans for weapons and military satellites (`/contratos-publicos/defensa/`)

**Where we are:** one page, 3 open CSV files and 21 offline tests. 51 loans at 0 % granted by royal decree since March 2019,
29,604.7 M EUR; 46 of them, 23,512 M EUR, since September 2025. Read on 2026-12-23. **Where we are going:** anybody can see
which company the State lends to, how much, when it is paid back and which contract came after. **What is next:** (1) run it
again in February 2027: the seven loans of December 2026 had to have their award in the grants database by 31 January 2027,
and the build stops as soon as one award appears; (2) add the four signed orders still missing; (3) ask the Ministry of
Industry, through the transparency law, why the 35 loans of 2025 show no award.

## Rerun

```bash
just integridad-defensa                                             # the steps below, with the tests
python3 etl/integridad_es/defensa_fetch.py --refresh                # 29 decrees, 42 entries of the grants database (192 files)
.venv-integridad/bin/python -m etl.integridad_es.defensa_build      # checks every loan; JSON, CSV and dictionary
python3 ui/site/radar/build.py --out /tmp/radar --only '^defensa$'
```

It needs `contratos.duckdb` (`contratos.md`) and `pdftotext`. A new decree is one more row in `LOANS` of
`defensa_build.py`: who, how much, what for. Everything else is read.

## What the build checks for each loan

| Against | What has to match |
|---|---|
| Royal decree in the BOE | amount, payouts per year, no interest |
| Entry in the grants database (42 loans) | amount, decree, number of awards shown |
| Signed order attached to that entry (48 files) | tax number, payouts and repayments that each add up to the loan |
| Contract with the Ministry of Defence (27 loans) | one contract with that file number, won by the same company |
| Treasury, Supreme Court, Constitutional Court | the sentences and rates the page uses |

## Numbers checked

- 42 entries in the grants database, 17,475 M EUR, and no award in any of them. The lists of awards of nine of the companies
  (119 awards) do not have these loans either.
- 27 contracts, 20,559 M EUR: all with one offer, all negotiated without notice, awarded between 1 and 29 December 2025, 44 to
  96 days after the decree. The loan order was signed before the award in 25, the same day in 1 and after it in 1.
- Payouts to 2026, 12,885 M EUR; repayments, 445 M EUR, all of one loan (SPAINSAT NG; most of it came from the insurance of
  the satellite that was lost). Most money out in 2025 (5,444 M EUR), most back in 2034 (5,003 M EUR).
- Interest not charged: 2,950 M EUR on the 42 loans with a published calendar, at the average cost of the debt the Treasury
  issued that year (2.70 % in 2025, 3.05 % in 2026), without compounding. An estimate of ours, and the page says so.
- Ministry of Defence, awards without framework agreements: 22,811 M EUR in 2025, 98 % with one offer; 2,582 M EUR in 2024, 80 %.

## The publication gap

- Every decree since 2022 orders the publication in the grants database. RD 130/2019 lets a body keep a grant that harms
  national defence out of it only if the call says so (art. 7.6): none of the 42 entries and 48 files does.
- The term to register an award ends on the last day of the next month, so the loans of 2025 are late and those of December
  2026 are not. The loan of 2019 is no longer shown because awards stay four calendar years (art. 7.8).
- Four loans of 2022 and 2023 (5,285 M EUR) have no entry at all. Four of November 2026 (6,037 M EUR) have no order yet, and
  nobody has published when they are paid back.
- First reading of the slice said the 2025 loans were not in the database. They are: call and order are there, the award is not.

## Traps

- The tables of the decrees come in rows, in columns and cut in two (`calendars`); annexes list several programmes (`yearly`).
- The orders are PDF: `order()` reads them with `pdftotext -layout`, and only `PAZ 2` has a later order that changes amounts.
- The Court of Auditors report is an image in the BOE: its two quotes were read on pages 51814 and 51958.
- A loan to a union or a consortium is shown whole and apart. The documents do not say how much each member gets.
- Hisdesat belongs to Indra since December 2025 and TESS Defence is 51 % Indra: the page says which part came before.

## Rules

- Observed facts and what official bodies say. The page says that the law allows it, that the money is paid back and that the
  Supreme Court refused to suspend the howitzer loans while it studies the appeal.
- Officials who sign the orders are not named. The order of the Supreme Court is cited by its official press note only.

## What the data cannot say

- What has really been paid out and paid back: only the calendars are public.
- Whether the prices are high, or already discount that the company is paid early.
- How other countries do it: there is no European table of loans of this kind.
