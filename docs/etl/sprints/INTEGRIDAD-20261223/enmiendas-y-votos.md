# Identical amendments (`/lobbies/enmiendas-calcadas/`) and double standard (`/doble-vara/`)

**Where we are:** 26 pages of amendments and 1 of votes, 5 open CSV files, 10 offline tests. **What is next:** the bulletins of
the other bills of the XIV and XV legislatures (1,076 bills listed), when congreso.es answers again (see the blockers log).

## Rerun

```bash
python3 -m etl.integridad_es.enmiendas_build       # bulletins -> derived/integridad/enmiendas{,_copias}.json
python3 -m etl.integridad_es.enmiendas_publish     # page data + ui/site/public/datos/enmiendas/*.csv
python3 -m etl.integridad_es.doble_vara_publish --pending   # candidates without a decision
python3 -m etl.integridad_es.doble_vara_publish    # page data + ui/site/public/datos/doble-vara/*.csv
python3 -m unittest tests.test_integridad_votos
```

## Identical amendments

- **Corpus:** 17,110 amendments to 52 laws in 54 official bulletins (BOCG), voted from 4 October 2022 to 30 September 2026. In 41
  amendments the text could not be read.
- **Rule:** only literal comparison. Two justifications are the same when at least 90 % of their words match in order and they
  have at least 15 words («Mejora técnica» says nothing about who wrote it). Same rule for all parties.
- **Result:** 599 texts signed by two or more parties, in 1,598 amendments (9.3 %).
- **Another organisation speaks in the text:** 9 justifications, found with a search over all of them and read one by one
  («Desde el CERMI, queremos expresar…»). The seed keeps the literal quote and the step fails if it is no longer there.
- **Not proven:** who wrote a text or who passed it to whom. Defending other people's proposals is legal and usual; the page
  says so. What Spain lacks is a duty to publish it.

## Same text, different vote

- **Unit:** the same amendment signed by two parties and voted alone in the plenary (1,027 amendments were voted alone). Every
  candidate pair is compared on the printed page, because the text layer of the PDF loses the strikethrough. Decisions, with the reason of each discard, in `etl/data/seeds/integridad_mismo_texto_v1.json`
  (17 accepted; 35 discarded: 28 change something else, 6 were already in the bill, 1 could not be checked).
- **Contradicting evidence, on the page:** when a party meets its own text signed by another one, it votes yes in 43 of 57 cases.
- **Support by signatory:** 1,169 motions, non-binding proposals and bill admissions with a single signatory; each point voted
  apart counts one. A second table keeps only the proposals that push where the voting party usually pushes.

## What the data cannot say

- The reason for a vote. Two identical texts may be voted in different sessions, or as part of an agreement.
- Votes of the XIV legislature before October 2022 and of amendments voted in a block.
