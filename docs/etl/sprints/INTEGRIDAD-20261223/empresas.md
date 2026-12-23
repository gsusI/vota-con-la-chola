# One company across every register (`/empresas/`)

**Where we are:** 87 pages (the hub, one article and 85 groups), 5 open CSV files and 30 offline tests. Contracts, grants, lobby
registers, permits of former high officials, cartel fines, bans and State loans, put together by group of companies. **Where we
are going:** every page of this site that names a company leads to its group. **What is next:** (1) the same link from the pages
of lobbies, grants, cartels and permits (`empresas-consta.json` already carries it; today only the pages of contracts use it);
(2) the shares in joint ventures that other listed groups print in their accounts.

## Rerun

```bash
just integridad-empresas                                                   # the last step, with the tests
.venv-integridad/bin/python etl/integridad_es/empresas_fetch.py --refresh  # LEI registry (500 MB read, 41 MB kept), Vinci, Ferrovial, SEPI
.venv-integridad/bin/python etl/integridad_es/empresas_cuentas.py          # accounts of 25 listed groups (CNMV)
.venv-integridad/bin/python -m etl.integridad_es.empresas_build            # 80 seconds; JSON, CSV and dictionary
```

Build the other sections first: it reads `contratos.duckdb` and the open tables of grants, lobbies, permits, cartels and bans.
`defensa_build.py` reads the stakes of SEPI from here.

## Which company is of which group

No open register says it in Spain. Three proofs, in this order, for the 85 groups written by name in `empresas_grupos.py`:

| Proof | Companies with a page | What it is |
|---|---|---|
| `cuentas` | 330 | the audited accounts of the group name the company among the ones it controls |
| `matriz` | 249 | the company declares that parent in the LEI registry |
| `marca` | 204 | its official name carries the brand and it declares no other parent |
| `ute` | 106 | a joint venture whose partners are all of the group |
| a date | 7 | bought on a day that is known (`MOVED`) |

Any other company goes with the last parent it declares in the LEI registry, or alone: 66,869 groups and companies in all.
Associates, companies held at 50 % and what the group sold stay out. Two companies with the same name are never told apart by
the accounts. A group has a page (`with_page`) when it has two companies or more and stands in three registers with 10 M EUR of
public money, or in four with 1 M EUR.

## Joint ventures (UTE)

12,843 awards and 44,132 M EUR went to 6,737 joint ventures of different companies, and nobody publishes the split. They are
**never added to a group**. At least one of the 85 groups is known to be inside 1,261 of them (58 % of that money), by the tax
number they were published with, by their name or by the accounts of the group, which in five groups also give its share.

## Does lobbying go with winning more?

`compare()`: awards of a registered group against awards of the rest in the same cell (same body, type of contract, CPV class of
four digits and band of amount), weighted by the awards of the registered groups. The margin draws whole groups 400 times.

| Registered in a lobby register / the rest | All | Without medicines and medical devices | Medicines and medical devices |
|---|---|---|---|
| Single candidate in open tenders | 39.6 / 37.6 (+2.0, 0.6 to 3.7) | 32.1 / 31.2 (+1.0, -0.2 to 2.7) | 57.9 / 53.2 (+4.6, 1.1 to 8.2) |
| Awarded without notice | 15.1 / 11.6 (+3.5, 1.9 to 5.9) | 8.5 / 8.7 (-0.3, -1.0 to 0.5) | 26.3 / 16.4 (+9.9, 5.3 to 15.0) |
| Discount on the highest price | 13.2 / 13.8 (-0.6, -1.2 to -0.3) | 14.3 / 14.4 (-0.1, -0.6 to 0.4) | 8.3 / 11.1 (-2.9, -4.1 to -2.1) |

Groups fined for a cartel and groups with permits of former officials show no difference beyond chance. The build of the page
stops if the difference is no longer only in health, because its title says so.

`catalonia()`: 319,721 awards of the Generalitat (January 2024 to November 2025, 7,285 M EUR, joint ventures apart). 24.5 % of the
money went to groups that had met that department in the year before and 28.1 % to groups that met it in the year after. First
meetings after two years without any: 1,718 pairs of group and department, 117 with a contract of 15,000 EUR or more within a
year of the meeting; 92 had won before it and 93 won after it. Awards go from 720 to 781 (x1.08, 0.96 to 1.25); against the same
groups in other departments, x1.18 (1.01 to 1.39). The page gives both.

## Numbers checked

- 71 of the first 100 groups are in a lobby register; from place 1,001 on, 1.9 of every 100. The 1,541 registered groups that win
  contracts hold 47.4 % of the money; the first 100 groups, 44 %.
- The companies of each group add up to its page, its years and its grants (`test_groups_add_up_their_companies`).
- Three Catalan federations give two tax numbers in one cell: the one the other registers know is used.

## Rules

- Standing in two registers proves nothing about either. No score, no count of registers, and every list goes by public money.
- Groups are the ones of today: what a company won, or the fine it got, with another owner counts in its present group.
- Permits show the office, the ministry and the dates, never the person, and never next to a contract.
- People inside the name of a joint venture become «un particular». Fines the courts annulled are not counted.
- The lists of companies of Vinci and Ferrovial are not republished: only the fact that a company of our tables belongs to them.
