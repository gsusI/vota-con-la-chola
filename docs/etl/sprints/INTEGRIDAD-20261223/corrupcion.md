# Corruption (`/corrupcion/`)

**Where we are:** 22 pages (hub, comparison of regions, 17 regions, pardons, final rulings, Europe), 10 open CSV files, offline
tests. **What is next:** see "For a person to settle". Data retrieved on 2026-12-23.

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/justicia_fetch.py         # downloads what is missing (--group one part, --force again)
.venv-integridad/bin/python etl/integridad_es/justicia_build.py         # raw -> JSON + CSV, 36 checks, about 15 s (--check writes nothing)
.venv-integridad/bin/python etl/integridad_es/justicia_sentencias.py    # every quote of the ledger against its document
python3 -m unittest tests.test_integridad_corrupcion
python3 ui/site/radar/build.py --out /tmp/radar-corrupcion --only corrupcion
```

The build needs `pdftotext` (poppler). It stops, and writes nothing, when one check fails.

| File | What it does |
|---|---|
| `justicia_fetch.py` | Downloads with url, sha256, size and date in `manifest.json`; one request every 5 s to poderjudicial.es, four at a time to boe.es |
| `justicia_build.py` | Reads courts, INE, pardons, prison and prosecutor; checks; writes `corrupcion*.json` and the CSV files |
| `justicia_europa.py` | Perceptions index, EU survey, GRECO, European Commission |
| `justicia_sentencias.py` | The ledger of final rulings, entered one by one, with its rule and its checks |

**New quarter (the CGPJ published the third of 2026 on 17 December 2026):** change `LAST` in `justicia_fetch.py`, fetch the groups `cgpj` and
`cgpj_xlsx`, then `boe` and `boe_days` with `--force`. The checks name the quarter they expect, so they must be updated too. Typed in the code: `PLAIN` (the latest pardons in
plain words; a new one shows the text of its decree until then), the ledger, and once a year the European documents.

## Sources

| Data | Official source |
|---|---|
| People sent to trial, rulings, by quarter, court and region, 2015T3 to 2026T3 | [CGPJ repository of corruption proceedings](https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/) |
| Final convictions (register) 2015T3 to 2024T4; people in prison on 1 January 2025 | Same repository |
| Offences with a final conviction 2013 to 2025, by offence and region; length of proceedings | INE tables [25997](https://www.ine.es/jaxiT3/Tabla.htm?t=25997), [26017](https://www.ine.es/jaxiT3/Tabla.htm?t=26017), [80103](https://www.ine.es/jaxiT3/Tabla.htm?t=80103); population 56940 |
| Pardons, 1 January 1996 to 23 December 2026 | [BOE open data](https://www.boe.es/datosabiertos/): 10,827 royal decrees |
| Anti-Corruption Prosecutor, all offences, lack of data on open cases | [Report of the Attorney General for 2025](https://www.fiscal.es/memorias/memoria2026/FISCALIA_SITE/capitulo_II/cap_II_6_6.html) |
| Seized assets | [ORGA, 2025](https://www.mjusticia.gob.es/documents/d/asset-library-280467/Datos_estadisticos_2025-Gestion_de_activos) |
| Perception | [Transparency International 2025](https://www.transparency.org/en/cpi/2025); Special Eurobarometer 397, 470, 502, 523, 534, 548, 561 and 573 |
| Recommendations | GRECO, addendum of 6 June 2025 and general report of 2026; Commission, chapter on Spain 2022 to 2026 |

## How things are counted

- **Person sent to trial** («acusados o procesados», CGPJ): counted once, in the quarter of the *auto de apertura de juicio oral* or
  *auto de procesamiento*. It is a flow, so quarters add up to the year (checked). The same person in two cases counts twice. Companies are apart
  (only since 2018). Investigations and cases shelved before that order are not there.
- **Ruling** (CGPJ): first or only instance. Appeals never change it, so a conviction here may not be final. Share of acquittals = acquittals / (convictions +
  acquittals); 84 other endings are left out.
- **Pending cases** are a stock: never added up. They do not follow from received minus ended, so the pages do not use them to measure delays.
- **Region** is the one of the court. Audiencia Nacional (307 people) and Supreme Court are in none. Ceuta and Melilla go with Andalucía,
  whose high court covers them; population and INE convictions are added there too. 14 people of 2016 are in the national table and in no region.
- **Final convictions** (INE): offences, not people. Title XIX without disobedience (213 of 544 in 2025). By region, disobedience is the only item that can be taken out.
- **Pardons on the list:** the decree names embezzlement, misuse of power, bribery, custody of documents, secrets revealed by an official, influence peddling or
  illegal exactions. 239 of 10,827. Judges and court representatives convicted of *prevaricación* are other articles of the Code and are out.
- **Government of a pardon:** the one in office on the day of the decree. González has four months of data, so no yearly average.
- **EU average of the index:** ours, plain mean of the 27 members.

## Traps in the official files

- The jury table of the provincial courts loses outcomes; only the tables of totals are read. Columns change between quarterly and annual pages.
- The register of final convictions changes its way of counting in 2022T3 (people per case jump from under 1 to 1.8): the two parts are not compared.
- What the prosecutor calls «en trámite» only goes up: in 7 of 9 years it grows exactly by the new cases. It is not a count of open cases.
- Five of the 141 waiting cases lack the word «Pendiente» but carry the day of the table: they have no trial date either.
- The BOE search by title misses about 2 % of the pardons. Every daily summary since 1996 was read; six days of 1999 and 2000 answer 500 and were read on the web index.
- Titles with typing slips («D41/1998», «2209/12004», a decree of «1977» published in 1997); `BOE-A-2000-24439` dates the facts three years after the ruling (left blank).
- The list includes postal workers and private people who kept seized goods, five decrees of 23 December 1998 for kidnapping and embezzlement, and four of 2021 for sedition and embezzlement.
- 1 December 2000: 1,328 decrees in one day, 68 of the list. Averages are given with and without that day.
- The index workbook is strict Open XML, which common libraries do not open. Two survey annexes (2024, 2025) print the table as an image: read by eye, checked against the next wave.
- The Supreme Court row of the CGPJ has figures in 2 of 45 quarters and lacks the conviction of June 2026. We do not know why.

## Numbers checked

- 36 checks in the build: quarters and years, regions and total, courts and total, INE offences and title, 942 rows of 18 CGPJ spreadsheets equal to its web pages, waits against their dates.
- The CGPJ press note for 2025 gives the same figures.
- 20 pardons at random (seed 20261223) read against the BOE: date, government, offence, date of the ruling and years right in 20; what was pardoned wrong in 1 (fixed, with a test):
  BOE-A-1996-5048, 1996-9696, 1997-23255, 1998-15661, 1998-15812, 1998-17447, 1998-25382, 2000-22518, 2000-24448, 2001-60, 2001-62, 2001-72, 2001-244, 2001-251, 2006-7138, 2006-10851, 2006-12006, 2006-19970, 2007-20243, 2008-19216.
- Ledger: 35 cases, every quote searched in its document on each build; 10 cases left out with the reason, on the page.
- Every figure of the copy is recomputed from the CSV files in `tests/test_integridad_corrupcion.py`.

## The ledger: rule and limits

Same rule for all parties: final ruling with one conviction standing; public office and an offence of the list, or the party made to pay, or illegal financing declared; party shown
by an official document. No personal names. No totals by party: one scandal gives several rows (Gürtel 4), nobody publishes offices held by party and year, and
32 of 35 cases are from 2013 or later because older ones are hard to find. Six were read in the ruling or order itself, the rest in the court's official note or another official document.

## What the data cannot say

- How much corruption there is, or how many investigations are open: the prosecution service itself says it has no reliable figures.
- How long a case takes from the facts to the final ruling. Clues: 141 waits to trial (median 3.3 years) and 25 cases of the ledger (median 11 years).
- Whether fewer people sent to trial means less corruption, fewer investigations or slower ones.
- How much money was lost or recovered. The asset office publishes one figure for all offences.
- How many pardon requests are refused: the BOE publishes only those granted.

## Access that failed (no workaround tried)

| Host | What happened on 2026-12-23 | Consequence |
|---|---|---|
| poderjudicial.es/search (CENDOJ) | 403 to scripts | Rulings read through the courts' official notes |
| coe.int, rm.coe.int | 403 (Cloudflare) | GRECO read in public copies: the Internet Archive (Spain) and a third-party site (general report). Spain's figures match in both |
| juntaelectoralcentral.es | 403 | Party of some office-holders proven with the BOE instead |
| congreso.es/public_oficiales | 403 | Same |
| concejales.redsara.es | «Servicio en mantenimiento» | Mayors' party unproven: one case left out |
| csc.gva.es, tcu.es, mpt.gob.es | 503 or no answer | Not used |

These belong in `docs/etl/name-and-shame-access-blockers.md` (not edited from this slice).

## For a person to settle

- Open the official [GRECO general report](https://rm.coe.int/greco-general-activity-report-2026-eng/48802e253b) in a browser and compare the table of the fifth round: ours comes from a third-party copy.
- Ledger wording: `mascarillas` (recent, party shown by an election list), `ere` (final only in part), `lletres-catalanes` and `invercaria` (party of the government that appointed, not proven membership),
  `malaya` (PSOE for one councillor), `campanas-ppcv` (final for one person only), `palau` (confiscation), `sede-del-pp` (tax offence).
- Ask the CGPJ why its Supreme Court row is almost empty and why Navarra has no case.
- GRECO asked Spain for news by 30 June 2026: look for a new report.

## Entry for `ui/site/radar/catalog.py`

Ready to paste in `DATASETS` (columns checked against the files by `test_catalogue_entry`).

```python
    {
        "id": "corrupcion", "page": "/corrupcion/", "title": "Corrupción: procesos, condenas, indultos y tareas pendientes",
        "summary": "Personas enviadas a juicio, sentencias y condenas firmes por corrupción, los indultos desde 1996, una lista de sentencias firmes con el partido que consta en documentos oficiales y lo que piden el Consejo de Europa y la Comisión Europea.",
        "temporal": "1996-01-01/2026-12-23", "updated": "2026-12-23",
        "keywords": ["corrupción", "condenas por corrupción", "indultos", "malversación", "índice de percepción de la corrupción", "GRECO"],
        "files": {
            "datos/corrupcion/procesos_cgpj.csv": ("Personas procesadas y sentencias por trimestre, tribunal y comunidad", {
                "trimestre": ("string", "Año y trimestre (AAAATn)"), "ambito": ("string", "España, Audiencia Nacional, Tribunal Supremo o la comunidad del tribunal (Andalucía incluye Ceuta y Melilla)"),
                "personas": ("integer", "Personas a las que se abrió juicio o se procesó en el trimestre, sin empresas"), "mujeres": ("integer", "De ellas, mujeres"), "juridicas": ("integer", "Empresas y otras entidades acusadas; desde 2018"),
                "procedimientos": ("integer", "Procesos en los que se dictó esa decisión"), "sentencias": ("integer", "Sentencias del tribunal que juzga: condenas más absoluciones"), "condenatorias": ("integer", "Sentencias que condenan a alguien"),
                "conformidad": ("integer", "Condenas pactadas con la Fiscalía"), "sin_conformidad": ("integer", "Condenas de todos los acusados tras el juicio"), "parcial": ("integer", "Condenas de unos y absolución de otros"),
                "absolutorias": ("integer", "Sentencias que absuelven a todos"), "otras": ("integer", "Procesos terminados de otra forma"), "ingresados": ("integer", "Procesos recibidos por los tribunales que juzgan; solo por comunidades"),
                "resueltos": ("integer", "Procesos terminados; solo por comunidades"), "pendientes": ("integer", "Procesos pendientes al acabar el trimestre; no se suman entre trimestres"),
            }),
            "datos/corrupcion/condenas_firmes_ine.csv": ("Delitos con condena firme de personas adultas, por tipo y año", {
                "ano": ("integer", "Año de la condena firme"), "codigo": ("string", "Código del delito en el INE; A es el total"), "delito": ("string", "Delito"), "delitos_con_condena_firme": ("integer", "Delitos, no personas"),
            }),
            "datos/corrupcion/condenas_firmes_ine_comunidades.csv": ("Delitos contra la Administración con condena firme, por comunidad", {
                "ano": ("integer", "Año"), "comunidad": ("string", "Comunidad del tribunal; Ceuta y Melilla van con Andalucía"), "delitos_contra_la_administracion_sin_desobediencia": ("integer", "Delitos con condena firme, sin la desobediencia"),
                "poblacion": ("integer", "Habitantes a 1 de enero; vacío en 2013"),
            }),
            "datos/corrupcion/condenas_firmes_registro.csv": ("Causas y personas con condena firme según el registro de penados", {
                "trimestre": ("string", "Año y trimestre (AAAATn)"), "causas": ("integer", "Causas con condena firme"), "condenados": ("integer", "Personas; desde el tercer trimestre de 2022 se cuentan de otra forma"),
            }),
            "datos/corrupcion/fiscalia_anticorrupcion.csv": ("Actividad de la Fiscalía Anticorrupción y espera hasta el juicio", {
                "dato": ("string", "Qué se cuenta"), "organo": ("string", "Fiscalía o tribunal"), "ano": ("integer", "Año; vacío en las esperas"), "tramo": ("string", "Tiempo desde la acusación; vacío en el resto"), "valor": ("integer", "Número"),
            }),
            "datos/corrupcion/indultos.csv": ("Indultos cuyo decreto nombra un delito de corrupción, sin nombres", {
                "boe": ("string", "Identificador del decreto en el BOE"), "fecha": ("date", "Fecha del decreto"), "publicado": ("date", "Fecha de publicación"), "gobierno": ("string", "Presidente del Gobierno en esa fecha"),
                "delitos_de_la_lista": ("string", "Delitos de corrupción que nombra, separados por punto y coma"), "condena": ("string", "Condena, según el decreto"), "indulto": ("string", "Qué se perdona, según el decreto"),
                "alcance": ("string", "Resumen: pena más leve, una parte o lo que quedaba"), "anos_de_los_hechos": ("string", "Años de los hechos; vacío si el decreto da uno imposible"), "fecha_sentencia": ("date", "Fecha de la sentencia"),
                "comunidad_del_tribunal": ("string", "Comunidad del tribunal que condenó; vacío si es nacional"),
            }),
            "datos/corrupcion/indultos_todos.csv": ("Todos los indultos publicados en el BOE desde 1996", {
                "boe": ("string", "Identificador del decreto en el BOE"), "fecha": ("date", "Fecha del decreto"), "publicado": ("date", "Fecha de publicación"), "gobierno": ("string", "Presidente del Gobierno en esa fecha"),
                "ministerio": ("string", "Justicia o Defensa"), "delito_de_la_lista": ("string", "«sí» cuando nombra un delito de corrupción"),
            }),
            "datos/corrupcion/percepcion.csv": ("Índice de percepción y encuesta europea, España y cinco referencias", {
                "pais": ("string", "País o media de la UE"), "indicador": ("string", "Índice o encuesta"), "ano": ("integer", "Año"), "valor": ("number", "Puntos del índice (más es mejor) o porcentaje de la encuesta"),
            }),
            "datos/corrupcion/recomendaciones_europa.csv": ("Recomendaciones a España del Consejo de Europa y de la Comisión Europea, con su estado", {
                "organismo": ("string", "Quién la hace"), "recomendacion": ("string", "Número; vacío en la Comisión"), "tema": ("string", "Sobre qué o sobre quién"), "pide": ("string", "Qué pide, en palabras nuestras"),
                "ano": ("integer", "Año del informe que la valora"), "estado": ("string", "Cómo está según ese informe"), "cita": ("string", "Frase literal de la Comisión; vacía en GRECO"),
            }),
            "datos/corrupcion/sentencias_firmes.csv": ("Lista no completa de casos con sentencia firme y el partido que consta en documentos oficiales", {
                "nombre": ("string", "Nombre del caso"), "tribunal": ("string", "Tribunal de la sentencia firme"), "fecha": ("date", "Fecha de la sentencia o de la nota del tribunal"), "resolucion": ("string", "Número o detalle de la resolución"),
                "ecli": ("string", "Identificador europeo de la sentencia"), "hechos": ("string", "Años de los hechos"), "nivel": ("string", "Estado, comunidad, isla o provincia, ayuntamiento o partido"), "administracion": ("string", "Administración afectada"),
                "cargos": ("string", "Cargos de las personas condenadas, sin nombres"), "partido": ("string", "Partido que gobernaba, del cargo o que tuvo que pagar"), "delitos": ("string", "Delitos de la condena"), "resumen": ("string", "Qué pasó, en una frase"),
                "importes": ("string", "Cantidades que da el documento"), "responsabilidad": ("string", "Qué dice la sentencia del propio partido"), "despues": ("string", "Cambios posteriores: Tribunal Constitucional o indultos"),
                "cita": ("string", "Frase literal del documento"), "cita_url": ("string", "Documento de la cita"), "documentos": ("string", "Todos los documentos oficiales usados"),
            }),
        },
        "sources": [
            ("Repositorio de datos sobre procesos por corrupción, CGPJ", "https://www.poderjudicial.es/cgpj/es/Temas/Transparencia/Repositorio-de-datos-sobre-procesos-por-corrupcion/"),
            ("Estadística de condenados, INE", "https://www.ine.es/jaxiT3/Tabla.htm?t=25997"),
            ("Reales decretos de indulto, BOE", "https://www.boe.es/datosabiertos/"),
            ("Memoria de la Fiscalía General del Estado de 2025", "https://www.fiscal.es/memorias/memoria2026/FISCALIA_SITE/capitulo_II/cap_II_6_1.html"),
            ("Índice de Percepción de la Corrupción 2025, Transparencia Internacional", "https://www.transparency.org/en/cpi/2025"),
            ("GRECO, informe sobre España (en inglés)", "https://rm.coe.int/grecorc5-2025-17-final-eng-add-to-2nd-compliance-report-spain-public/1680b6ce89"),
        ],
        "method": [
            "**Una persona procesada se cuenta una vez**, en el trimestre en que un juez le abre juicio o la procesa. Por eso los trimestres se pueden sumar. Quien está en dos causas cuenta dos veces.",
            "**La comunidad es la del tribunal.** Lo que juzgan la Audiencia Nacional y el Tribunal Supremo va aparte.",
            "**Los indultos** salen de leer todos los sumarios del BOE desde 1996. Entran en la lista los decretos que nombran un delito de corrupción cometido desde un cargo o empleo público.",
            "**La lista de sentencias** sigue la misma regla para todos los partidos: condena firme, documento oficial que dice el partido y una frase literal en cada caso.",
        ],
        "limits": [
            "Mide lo que llega a los tribunales, no cuánta corrupción hay.",
            "Las sentencias del CGPJ no son todas firmes: muchas se recurren.",
            "La lista de sentencias firmes no está completa y no sirve para comparar partidos.",
        ],
    },
```
