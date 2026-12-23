# Companies banned from public contracts (`/contratos-publicos/vetadas/`)

**Where we are:** 2 pages (the regional lists; the World Bank's list), 3 open CSV files and 24 offline tests. 120 bans in
force of 109 companies and bodies, read on 2026-12-23 in the lists of five regions, with what each one won afterwards. **Where
we are going:** anybody can look up whether a company is banned, by whom, why and until when. **What is next:** (1) read the
lists again every month, because bans start and end every week; (2) the State list, if the Ministry publishes it (asked for in
`nso-2026-12-prohibiciones-contratar`); (3) the bans of companies named in rulings of the central tribunal.

## Rerun

```bash
just integridad-vetos                                                      # the steps below, with the tests
.venv-integridad/bin/python etl/integridad_es/vetos_fetch.py --refresh     # the lists again (31 files, 55 MB)
.venv-integridad/bin/python etl/integridad_es/vetos_build.py               # checks every quote and date; JSON, CSV and dictionary
```

It needs `contratos.duckdb` (see `contratos.md`), the open table of large grant recipients and the LEI registry
(`empresas_fetch.py`). The World Bank fills its table with a script, so a headless browser opens that page.

## Sources

| Source | Bans of companies | People, only counted | How it comes |
|---|---|---|---|
| Catalonia, register of bidders | 77 | 26 | CSV, name without tax number |
| Aragon, register of bidders | 17 | 2 | the call its page makes, with tax number; the reason, company by company |
| Andalusia, Ministry of Finance | 14 | 9 | scanned PDF of 12 November 2026, typed in `vetos_andalucia.csv` |
| Valencian Community | 11 | 1 | PDF table of 7 October 2026, with tax number |
| Basque Country | 1 | 0 | page of notices and the decree of Barakaldo |
| World Bank, ineligible firms | 9 with address in Spain | 7 | its public table (1,517 rows) |
| Inter-American Development Bank, open data (CC BY 4.0) | reason, country and dates of those nine | | API |
| Catalan competition authority | 7 decisions that set a ban, 3 Supreme Court rulings | | PDF |
| Supervisor of public contracts (OIReScon), report of 2026, module VII | bans registered per year, cases of the State board | | PDF |
| Central tribunal (TACRC), rulings 1059/2023 and 1801/2025; State advisory board, report 54/24 | what the State register said of two companies; a banned person bidding through a company | | PDF |

The Andalusian list has no text layer. The build stops if its checksum changes: read the pages again, fix the CSV and update
`SCAN_OF` and `SCAN_PEOPLE`.

## Which company is it

Catalonia and Andalusia give a name without tax number. `Names` accepts a name when it is the usual one of a single company
in the contracts, the grants and the LEI registry, or when at least 8 of 10 contracts written with it belong to the same
company. Everything else stays blank: 30 companies. «Wakeful, SL» is two companies and stays blank.

## Numbers checked

- 120 bans: 55 cover one body, 46 the whole public sector (2 of them only for aeroplanes), 16 one region, 3 several bodies.
- 21 companies won 259 contracts, 34.8 M EUR, after their first ban, always from bodies outside its scope. 0 contracts inside.
  3 in doubt: helicopter maintenance for the Army by a company banned «en el sector d'avions».
- 12 companies that used to win have won nothing since; 5 of them have been banned for less than six months. 37 have won
  nothing since 2024.
- The seven decisions of the Catalan authority: between 5.8 and 6.2 years from the fine to the day the ban starts, in the four
  companies that are on today's list. Courts had suspended them.
- State register, from the supervisor's report: 156 bans registered in 2025; 115 of the 120 cases of the State board came from
  labour offences and 5 from cartels; 43 ended without a ban because the company paid and took measures.
- World Bank: 9 companies, 7 of them for corruption (6 in Panama). Three won 376 contracts and 74.4 M EUR in Spain.

## Rules

- Winning contracts outside the scope of a ban is legal, and every page says it next to the figure.
- Only companies and bodies. People on the lists are counted, never named, also in the CSV; a test looks for their ids.
- A ban leaves the page the day after it ends, even if the site is not built again (`data-ends` in `radar.js`).
- What a company won in a joint venture is not counted: the venture has its own tax number.
- The bank's list is its own. We add no company of the same owners.

## What the data cannot say

- The bans nobody publishes. Eight regions send the reader to the State register, which answers for one company at a time and
  asks for an electronic certificate. Whether Catalonia lists all the State bans is not said.
- The reason behind «final sanction» (71.1.b), the most frequent one: the lists give the article, not the case.
- Whether a contract awarded after a ban came from an offer made before it. The law looks at the last day for offers and at the
  day of signature.
- How the lawsuits of Eulen Seguridad, Prosegur and Viajes El Corte Inglés against their bans ended.

## Found on the way

- The supervisor writes that nobody appealed any of the 120 cases of 2025. Ruling 1801/2025 of the central tribunal describes
  an appeal against a ban signed on 8 September 2025 and suspended by the National Court on 3 October. The page says both.
- Until 2026-12-23 the cartel pages said that only one ban had been fixed in the 33 cases. The Catalan list has another:
  Instalaciones Inabensa, fined by the CNMC in S/DC/0598/16, banned everywhere from 20 November 2025 to 19 May 2028. The
  Catalan authority had also fixed seven of its own. Corrected in `/contratos-publicos/carteles/` the same day.
