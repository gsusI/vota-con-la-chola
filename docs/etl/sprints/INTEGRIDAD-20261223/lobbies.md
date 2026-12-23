# Lobbies (`/lobbies/`)

**Where we are:** 305 pages (hub, Cataluña, Bruselas, registro estatal, index and 300 organisations), 13 open CSV files,
offline tests. **What is next:** see "Open questions". Data retrieved on 2026-12-23.

## Rerun

```bash
.venv-integridad/bin/python etl/integridad_es/lobby_fetch.py            # downloads what is missing; --force again, --check compares with the manifest
.venv-integridad/bin/python etl/integridad_es/lobby_build.py            # raw -> ui/site/radar/data/lobbies*.json + ui/site/public/datos/lobbies/*.csv (about 45 s)
python3 -m unittest tests.test_integridad_lobbies
python3 ui/site/radar/build.py --out /tmp/radar-lobbies --only lobbies
```

`lobby_build.py --muestra 100` prints a random sample of meetings with their topics, to repeat the check by hand (the
subjects may name private people: never publish them).

| File | What it does |
|---|---|
| `lobby_fetch.py` | Downloads, drops contact columns before writing, records url, sha256, rows and date in `manifest.json` |
| `lobby_alias.py` | Who is who: name or code of an agenda entry -> one organisation; its type; natural persons |
| `lobby_temas.py` | Topics, what is asked for, subjects that say nothing |
| `lobby_nif.py` | Name -> tax number; other companies of the same group |
| `lobby_catalunya.py`, `lobby_europa.py`, `lobby_mapa.py` | The three blocks of data |
| `lobby_build.py` | Runs everything, writes JSON and CSV, stops on size limits and missing pieces |

## Sources

| Data | Rows | Official source |
|---|---|---|
| Agenda of senior officials with interest groups, Generalitat de Catalunya | 96,529 | [hd8k-y28e](https://analisi.transparenciacatalunya.cat/d/hd8k-y28e) |
| Register of interest groups, Catalonia | 7,691 | [gwpn-de62](https://analisi.transparenciacatalunya.cat/d/gwpn-de62) |
| Posts obliged to publish their agenda | 1,363 | [37y5-gzur](https://analisi.transparenciacatalunya.cat/d/37y5-gzur) |
| Contracts 2023 on, subsidies | 759,467 / 174,471 groups | [ybgg-dgi6](https://analisi.transparenciacatalunya.cat/d/ybgg-dgi6), [s9xt-n979](https://analisi.transparenciacatalunya.cat/d/s9xt-n979) |
| EU Transparency Register, accredited people, Commission meetings | 18,286 / 9,143 / 69,884 | [register](https://data.europa.eu/data/datasets/transparency-register), [meetings](https://data.europa.eu/data/datasets/european-commission-meetings-with-interest-representatives) |
| Valencian influence activities and register | 2,639 / 2,248 | [activities](https://dadesobertes.gva.es/dataset/sec-regia-actividades), [register](https://dadesobertes.gva.es/dataset/sec-regia-grupos) |
| Madrid city agendas and register | 77,570 / 1,245 | [agendas](https://datos.madrid.es/dataset/300112-0-agendas-institucionales), [register](https://datos.madrid.es/dataset/300297-0-registro-lobbies) |
| Comunidad de Madrid register; CNMC voluntary register | 2,254; 631 | [Madrid](https://www.comunidad.madrid/transparencia/inscritos-registro-transparencia), [CNMC](https://rgi.cnmc.es/) |
| Castilla-La Mancha yearly reports (PDF, totals only) | 5 | [reports](https://transparencia.castillalamancha.es/grupos-de-interes/estadisticas-e-informes/estadisticas) |
| State register, repeal, dissolution, collection of lobbying rules | | BOE-A-2026-18148, BOE-A-2026-19419, BOE-A-2026-20742, [Código de Lobbies](https://www.boe.es/biblioteca_juridica/codigos/pdf/475_Codigo_de_Lobbies.pdf) |
| Votes in Congress | 4 | the site's own vote atlas (`ui/site/public/citizen/data/vote_atlas_v1.json`), built from congreso.es open data |
| Population | | Eurostat `demo_pjan` and `tgs00096`, 1 January 2025 |

## Method

**Unit of count (Catalonia).** One row of the agenda is one official, one group, one act. A *reunión* is a row whose
activity is «Reunió» (66,548 with interest groups, in 54,932 distinct appointments); the rest are acts. Administrations,
public universities and public bodies (7,380 rows) and rows without a group (244) are counted apart: they have no duty to
register. Rates per 100,000 inhabitants use distinct appointments.

**Who is who.** 62,464 rows carry a register code. The others are resolved, in this order, by reviewed patterns (5,567),
exact register name (3,515), part of a name (543) or a name used at least 9 in 10 times with one code (407). The other
16,405 rows stay «not identified»: they are in the totals, never in the lists. Natural persons (222) are counted and never named.

**Types.** The register's own category, corrected by a rule when the name is clear («Gremi de…», «Col·legi de…») and by a
short list of codes reviewed one by one (`KIND_FIX`).

**Topics.** Keywords on the subject, in `lobby_temas.py`. Checked by hand: in 100 meetings with a topic, 9 of 127 labels
were wrong (93 % right); in 100 meetings at random, 59 had a topic and 12 more should have had one (one in six missed).
25 of 25 subjects flagged as empty were empty. The new publishing system (March 2026) asks for longer subjects (144
characters on average instead of 58), so topics cannot be compared between years.

**Money.** Matched by tax number only. The register has no tax numbers: a name gets one when official files pair that exact
name with one number of a legal person (at least 80 % of the rows), or after a manual review (`REVIEWED`). 388 of the 482
organisations with 25 meetings or more have one. Awards and grants without VAT, 2023 to 2025. Left out: 3,059 annulled or
void, 2,187 framework agreements, 1,111 rows with several winners (the file does not split them), 8,840 repeated rows,
contracts where the company pays, and one amount of 670,041,367 € that looks like a typing error (file SA-2023-39, lot 21;
the next lot is 12 million).

**Groups of companies.** The parent goes to the meeting and a subsidiary signs the contract: Endesa, S.A. gets 0 € and
Endesa Energía 158.6 M€; Seidor, S.A. 73,840 € and its group 424 M€. `BRANDS` lists the brand of 45 organisations with 25
meetings or more; every tax number that carries it was read by hand, counts once, and is in `empresas-del-mismo-grupo.csv`.
The pages show the organisation's own number and its group apart; the correlations and the chart use both together. It
matters: between meetings and money the correlation goes from 0.14 to 0.32 among companies and from 0.68 to 0.71 among the
29 consultancies (all 388: from 0.22 to 0.25). Joint ventures (UTE) have their own tax number and win 19 % of the contract money. The
files do not say how much goes to each partner, so they are listed and not added, except the ones formed by one group alone (`INNER`).

**Obliged posts.** A post counts as «never» when no entry exists for its holder's name, its unit or its title. It is a
signal: the post may be vacant, new or published elsewhere.

**Brussels.** Country of the head office. Spending is a declared range; organisations without commercial interests declare
their whole budget and are not added up. Four ranges of 900,000 € or more from organisations with no passes and no
meetings are set aside as doubtful. Meetings of organisations that left the register have no country (25 % in 2015, 3.7 % in 2025).

**Map of what can be known.** Filled in by hand on 2026-12-23: consolidated text of each law in the BOE plus the portal of
each administration. «No» means searched and not found. `official_index()` stops the build when the BOE collection lists
other regions than ours.

**State register.** Articles read in the BOE text. What each party argued comes from two press reports linked in the page,
because the Congress journal cannot be read by script.

## Traps in the official files

- Four agenda rows are dated before 2016 (one of them in the year 0201) and are left out; 7 Valencian activities have an impossible date.
- One 2021 department comes with broken accents (UTF-8 read as Latin-1).
- The code of the register changed format in 2026 and two codes can be the same organisation.
- An official's name is written in several ways («Pérez i Gil», «Pérez Gil»).
- 14 offices are written with two spellings («Direcció General», «Direcció general»): the most common one stands for both.
- «PUOSC» (town works plan) is not about crops; «salut» in animal health is not health care.
- «Administratiu especial» contracts are income, not spending (444 million, mostly the IDIADA test tracks).
- The European XLS has one field with a comma inside its own name, and drops many Spanish accents.
- The BOE note of 17 September 2026 speaks of more than 1,380 groups in the CNMC register. The CNMC's page gives 631 and
  explains that one group can be in several categories; the site uses 631.

## Numbers checked

Row counts equal to the count of each API; yearly totals of Castilla-La Mancha read against the PDF (898, 775, 794, 742,
751); accredited people equal in the XML and the XLS; votes per deputy add up to 155, 179 and 12; the direct download linked
from an organisation page returns the number of entries of its page (Unió de Pagesos, 1,698); totals, shares and every
figure written by hand in the copy are in `tests/test_integridad_lobbies.py`.

## What the data cannot say

- Only what was published exists here. More published meetings do not mean more lobbying.
- A meeting is not influence. Meetings and money side by side prove nothing in either direction (rank correlation 0.25).
- Administrations count different things: never add them up.
- In 2026 the Catalan agenda has fewer entries since the new system (1,743 from September to November, 4,214 a year
  before). We do not know whether there were fewer meetings, delays or unpublished ones.
- Contracts won before 2023, concessions paid by users and agreements with schools, hospitals and care homes are missing.

## Access that failed (no workaround tried)

| Host | What happened on 2026-12-23 | Consequence |
|---|---|---|
| congreso.es | 403 to scripts: vote files, official bulletin and session journal | Votes taken from the repo's own copy; arguments from the press |
| sede.madrid.es, tomadedecisiones.madrid.es | 403 | The open data portal of the city was used instead |
| transparencia.carm.es (Murcia) | Bot check (Radware) on repeated visits | Agenda checked once by hand; no download |
| irekia.euskadi.eus | 429 on some requests | Agenda file checked, not collected |
| eur-lex.europa.eu | 202 with a challenge page | Decision (EU) 2024/3082 linked, not archived |
| actualidad.larioja.org | Answered twice on 23 December 2026 and gave 403 to scripts later that day | Page read before the block |
| ceuta.es, sede.melilla.es, transparencia.cantabria.es | Certificate chain not accepted by Python | Checked with curl |

These belong in `docs/etl/name-and-shame-access-blockers.md` (not edited from this slice).

## Open questions

- Ask the Generalitat why entries fell after March 2026, and about the 62 senior posts without a single entry.
- A person should read `REVIEWED` (name to tax number) and `BRANDS` (groups of companies) in `lobby_nif.py` before relying on
  one organisation's money. Groups were searched by brand: a subsidiary with another name is missing (Rubau Tarrés and
  Sandoz were left out on purpose, HP and Prensa Ibérica as doubtful).
- Ask for the session journal of 16 September 2026 to replace the two press reports.
- Meetings of members of the European Parliament are published apart and are not collected.

## Entry for `ui/site/radar/catalog.py`

Ready to paste in `DATASETS` (columns checked against the files by `test_catalogue_entry`).

```python
    {
        "id": "lobbies", "page": "/lobbies/", "title": "Lobbies: reuniones, registros y dinero público",
        "summary": "Quién se reúne con quién según las agendas y los registros oficiales de Cataluña, la Comunitat Valenciana, Madrid y la Unión Europea, y qué se puede saber en cada comunidad.",
        "temporal": "2014-11-12/2026-12-23", "updated": "2026-12-23",
        "keywords": ["lobbies", "grupos de interés", "registro de lobbies", "agendas públicas", "transparencia"],
        "files": {
            "datos/lobbies/organizaciones-cataluna.csv": ("Una fila por organización que se ha reunido con altos cargos de la Generalitat", {
                "organizacion": ("string", "Nombre de la organización"), "codigo_registro": ("string", "Número en el registro catalán de grupos de interés; vacío si no consta con ese nombre"),
                "tipo": ("string", "Tipo de organización, según el registro y su nombre"), "reuniones": ("integer", "Reuniones publicadas desde 2016; una por cada cargo que asistió"),
                "actos": ("integer", "Otros actos publicados con la organización"), "cargos_distintos": ("integer", "Cargos distintos con los que se reunió"), "dias_distintos": ("integer", "Días distintos con alguna reunión"),
                "reuniones_*": ("integer", "Reuniones de ese año"), "primer_apunte": ("date", "Fecha del primer apunte en la agenda"), "ultimo_apunte": ("date", "Fecha del último apunte en la agenda"),
                "departamento_principal": ("string", "Departamento con el que más se reunió"), "nif": ("string", "NIF de la persona jurídica; vacío si no se pudo comprobar"),
                "subvenciones_2023_2025_eur": ("number", "Subvenciones de la Generalitat a ese NIF, en euros"), "contratos_2023_2025_eur": ("number", "Contratos adjudicados por la Generalitat a ese NIF, sin IVA, en euros"),
                "prestamos_2023_2025_eur": ("number", "Préstamos de la Generalitat a ese NIF, en euros"),
                "otras_empresas_del_grupo_2023_2025_eur": ("number", "Subvenciones y contratos a otras empresas de su grupo, con otro NIF; vacío si no encontramos ninguna"), "ficha": ("string", "Ruta de su ficha en esta web; vacía si no tiene"),
            }),
            "datos/lobbies/departamentos-cataluna.csv": ("Agenda de cada departamento de la Generalitat, año a año", {
                "departamento": ("string", "Departamento, unido aunque cambiara de nombre"), "ano": ("integer", "Año"), "apuntes": ("integer", "Apuntes en la agenda: un cargo, un grupo y un acto"),
                "reuniones_con_grupos": ("integer", "Apuntes que son reuniones con un grupo de interés"), "cargos_con_apuntes": ("integer", "Cargos distintos que publicaron algo"),
                "grupos_inscritos": ("integer", "Encuentros con un grupo inscrito en el registro"), "grupos_en_tramite": ("integer", "Encuentros con un grupo que estaba tramitando la inscripción"),
                "grupos_no_inscritos": ("integer", "Encuentros con un grupo no inscrito, de baja o exento"), "grupos_sin_publicar": ("integer", "Encuentros que no dicen si el grupo está inscrito"),
                "reuniones_sin_asunto_concreto": ("integer", "Reuniones cuyo asunto no dice de qué se habló"),
            }),
            "datos/lobbies/temas-cataluna.csv": ("Reuniones por tema, departamento y año", {
                "tema": ("string", "Tema asignado por palabras del asunto publicado; una reunión puede tener dos"), "departamento": ("string", "Departamento"), "ano": ("integer", "Año"), "reuniones": ("integer", "Reuniones con ese tema"),
            }),
            "datos/lobbies/cargos-cataluna.csv": ("Cargos de la Generalitat obligados a publicar su agenda y su último apunte", {
                "departamento": ("string", "Departamento u organismo"), "unidad": ("string", "Unidad que dirige"), "cargo": ("string", "Cargo, sin el nombre de la persona"), "tipo": ("string", "Alto cargo o subdirección"),
                "apuntes_ultimos_12_meses": ("integer", "Apuntes en los doce meses anteriores a la consulta"), "ultimo_apunte": ("date", "Fecha del último apunte; vacía si no hay ninguno"),
                "situacion": ("string", "Publica, sin apuntes en 12 meses o ningún apunte"),
            }),
            "datos/lobbies/empresas-del-mismo-grupo.csv": ("Otros NIF con los que cobra el grupo de cada organización, buscados por la marca y comprobados uno a uno", {
                "organizacion": ("string", "Organización que sale en las agendas"), "nif": ("string", "NIF de la otra empresa o de la unión de empresas"), "nombre_oficial": ("string", "Nombre en el registro de contratos o de subvenciones"),
                "union_de_empresas": ("string", "«si» cuando es una unión con empresas ajenas al grupo; no se publica cuánto va a cada una"),
                "subvenciones_2023_2025_eur": ("number", "Subvenciones de la Generalitat, en euros"), "contratos_2023_2025_eur": ("number", "Contratos adjudicados, sin IVA, en euros"),
            }),
            "datos/lobbies/perceptores-sin-reuniones.csv": ("Empresas con más contratos entre las que no salen en ninguna agenda catalana", {
                "organizacion": ("string", "Empresa"), "subvenciones_2023_2025_eur": ("number", "Subvenciones de la Generalitat, en euros"), "contratos_2023_2025_eur": ("number", "Contratos adjudicados, sin IVA, en euros"),
                "principal_objeto_de_los_contratos": ("string", "Para qué es la mayor parte del importe"),
            }),
            "datos/lobbies/espanolas-en-bruselas.csv": ("Organizaciones con sede en España en el registro de transparencia de la Unión Europea", {
                "identificador": ("string", "Número en el registro europeo; vacío en los profesionales por cuenta propia"), "organizacion": ("string", "Nombre; no se publica el de los profesionales por cuenta propia"),
                "tipo": ("string", "Categoría del registro europeo"), "ciudad": ("string", "Ciudad de la sede"), "fecha_alta": ("date", "Fecha de inscripción"),
                "coste_declarado_min_eur": ("number", "Extremo inferior del gasto anual declarado, en euros"), "coste_declarado_max_eur": ("number", "Extremo superior del gasto anual declarado, en euros"),
                "coste_dudoso": ("string", "«si» cuando el gasto parece el presupuesto entero y no entra en los totales"), "personas_acreditadas_parlamento": ("integer", "Personas con pase para el Parlamento Europeo"),
                "reuniones_comision": ("integer", "Reuniones publicadas con la Comisión desde noviembre de 2014"), "ultima_reunion": ("date", "Fecha de la última reunión publicada"),
            }),
            "datos/lobbies/paises-en-bruselas.csv": ("Comparación de los 27 países en el registro europeo", {
                "pais": ("string", "País de la sede"), "codigo": ("string", "Código del país"), "poblacion_2025": ("integer", "Población a 1 de enero de 2025 (Eurostat)"), "organizaciones": ("integer", "Organizaciones inscritas"),
                "organizaciones_por_millon": ("number", "Organizaciones por millón de habitantes"), "personas_acreditadas": ("integer", "Personas con pase para el Parlamento Europeo"), "acreditadas_por_millon": ("number", "Personas con pase por millón de habitantes"),
                "reuniones_comision": ("integer", "Reuniones publicadas con la Comisión"), "reuniones_por_organizacion": ("number", "Reuniones por organización inscrita"), "organizaciones_con_coste": ("integer", "Organizaciones que declaran gasto propio"),
                "coste_min_eur": ("number", "Suma de los extremos inferiores del gasto declarado, en euros"), "coste_max_eur": ("number", "Suma de los extremos superiores, en euros"),
            }),
            "datos/lobbies/mapa-opacidad.csv": ("Registro y agenda de cada administración, con la norma y el portal", {
                "administracion": ("string", "Administración"), "registro_obligatorio": ("string", "Si hay registro obligatorio de lobbies y funciona"), "detalle_registro": ("string", "Desde cuándo, o qué falta"),
                "norma_registro": ("string", "Ley y artículos del registro"), "enlace_norma": ("string", "Enlace a la norma"), "enlace_registro": ("string", "Enlace al registro"), "ley_obliga_agenda": ("string", "Si una norma obliga a publicar la agenda"),
                "norma_agenda": ("string", "Norma y artículo"), "agenda_publicada": ("string", "Cómo se publica la agenda"), "enlace_agenda": ("string", "Enlace a la agenda"),
                "nombra_grupos_en_datos_abiertos": ("boolean", "Si los datos descargables dicen con qué grupo fue cada reunión"), "nota": ("string", "Detalle"), "revisado": ("date", "Fecha de la revisión"),
            }),
            "datos/lobbies/reuniones-por-administracion.csv": ("Reuniones publicadas por administración y año; cada una cuenta algo distinto", {
                "administracion": ("string", "Administración"), "ano": ("integer", "Año"), "reuniones": ("integer", "Reuniones publicadas"), "poblacion_2025": ("integer", "Población a 1 de enero de 2025"), "que_se_cuenta": ("string", "Qué cuenta esa administración"),
            }),
            "datos/lobbies/comunidad-valenciana-organizaciones.csv": ("Organizaciones en las actividades de influencia de la Generalitat Valenciana", {
                "organizacion": ("string", "Organización"), "nif": ("string", "NIF de la persona jurídica"), "actividades_de_influencia": ("integer", "Actividades publicadas"), "cargos_distintos": ("integer", "Cargos distintos que asistieron"),
                "reuniones_con_la_generalitat_de_cataluna": ("integer", "Reuniones con la Generalitat de Catalunya con el mismo NIF"),
            }),
            "datos/lobbies/madrid-ciudad-organizaciones.csv": ("Organizaciones en los actos con actividad de lobby del Ayuntamiento de Madrid", {
                "organizacion": ("string", "Organización, como figura en el registro municipal"), "nif": ("string", "NIF de la persona jurídica"), "actos_con_actividad_de_lobby": ("integer", "Actos de la agenda marcados como actividad de lobby"),
            }),
            "datos/lobbies/votacion-registro-estatal.csv": ("Las cuatro votaciones del Congreso sobre el registro de lobbies", {
                "fecha": ("date", "Fecha de la votación"), "que_se_voto": ("string", "Qué se votó"), "a_favor": ("integer", "Votos a favor"), "en_contra": ("integer", "Votos en contra"), "abstenciones": ("integer", "Abstenciones"),
                "resultado": ("string", "Aprobada o rechazada"), "psoe": ("string", "Voto de la mayoría del PSOE"), "pp": ("string", "Voto de la mayoría del PP"), "vox": ("string", "Voto de la mayoría de Vox"), "sumar": ("string", "Voto de la mayoría de Sumar"),
                "podemos": ("string", "Voto de la mayoría de Podemos"), "erc": ("string", "Voto de la mayoría de ERC"), "junts": ("string", "Voto de la mayoría de Junts"), "eh_bildu": ("string", "Voto de la mayoría de EH Bildu"), "pnv": ("string", "Voto de la mayoría del PNV"),
                "bng": ("string", "Voto del BNG"), "coalicion_canaria": ("string", "Voto de Coalición Canaria"), "upn": ("string", "Voto de UPN"), "fuente": ("string", "Fichero oficial de la votación"),
            }),
        },
        "sources": [
            ("Agenda de altos cargos con grupos de interés, Generalitat de Catalunya", "https://analisi.transparenciacatalunya.cat/d/hd8k-y28e"),
            ("Registro de grupos de interés de Cataluña", "https://analisi.transparenciacatalunya.cat/d/gwpn-de62"),
            ("Contratos públicos de Cataluña", "https://analisi.transparenciacatalunya.cat/d/ybgg-dgi6"),
            ("Registro de subvenciones de Cataluña", "https://analisi.transparenciacatalunya.cat/d/s9xt-n979"),
            ("Registro de transparencia de la Unión Europea", "https://data.europa.eu/data/datasets/transparency-register"),
            ("Reuniones de la Comisión Europea con representantes de intereses", "https://data.europa.eu/data/datasets/european-commission-meetings-with-interest-representatives"),
            ("Actividades de influencia, Generalitat Valenciana", "https://dadesobertes.gva.es/dataset/sec-regia-actividades"),
            ("Agendas institucionales, Ayuntamiento de Madrid", "https://datos.madrid.es/dataset/300112-0-agendas-institucionales"),
            ("Código de Lobbies, BOE", "https://www.boe.es/biblioteca_juridica/codigos/pdf/475_Codigo_de_Lobbies.pdf"),
        ],
        "method": [
            "**Una reunión es un cargo, un grupo y una cita.** Si van dos cargos, son dos. Los encuentros con administraciones y universidades públicas se cuentan aparte.",
            "**Las organizaciones se identifican** por su número de registro o por el nombre exacto. Las que no se han podido identificar están en los totales, no en las listas, y las personas físicas no se nombran.",
            "**El tema de cada reunión** se asigna por las palabras del asunto publicado. En una muestra de 100 reuniones, 93 de cada 100 etiquetas eran correctas.",
            "**El dinero se enlaza por NIF.** Son importes concedidos o adjudicados entre 2023 y 2025, sin IVA, no pagos. Lo que cobran otras empresas del mismo grupo va aparte.",
        ],
        "limits": [
            "Solo se ve lo que cada cargo publica. Una reunión no prueba influencia.",
            "Cada administración cuenta algo distinto: sus cifras no se pueden sumar.",
            "Desde marzo de 2026 la agenda catalana tiene menos apuntes tras un cambio de sistema.",
        ],
    },
```
