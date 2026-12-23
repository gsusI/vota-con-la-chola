# Vota Con La Chola

**Comprueba qué hacen con tu dinero y con tu voto.** Contratos públicos, subvenciones, cárteles, sentencias por corrupción, lobbies, puertas giratorias, sueldos, dinero de los partidos, cuentas de los 8.132 ayuntamientos, plazos legales incumplidos y votos del Congreso, con el documento oficial de cada cifra y todas las tablas abiertas.

**[votaconlachola.org](https://votaconlachola.org/) · [Datos abiertos](https://votaconlachola.org/datos/) · [Cómo se hace](https://votaconlachola.org/metodologia-integridad/) · [Avisar de un error](https://github.com/gsusI/vota-con-la-chola/issues/new/choose) · [In English](#in-english)**

![Licencia MIT](https://img.shields.io/badge/c%C3%B3digo-MIT-blue.svg)
[![Datos](https://img.shields.io/badge/datos-CSV%20y%20Parquet-blue)](https://votaconlachola.org/datos/)
[![Hugging Face](https://img.shields.io/badge/Hugging%20Face-dataset-blue)](https://huggingface.co/datasets/JesusIC/vota-con-la-chola-data)

[![Portada de votaconlachola.org: mapa de los ayuntamientos que no han presentado sus cuentas y los datos principales de cada sección](docs/screenshots/portada-20261223.png)](https://votaconlachola.org/)

## Qué puedes comprobar

Cifras a 23 de diciembre de 2026.

| Pregunta | Lo que dicen los registros oficiales | Tablas |
|---|---|---|
| **[¿Presenta mi ayuntamiento sus cuentas y paga a tiempo?](https://votaconlachola.org/municipios/)** También deuda y sueldo de la alcaldía | 964 ayuntamientos no han presentado las cuentas de 2024; 490 deben tres años seguidos | [municipios](https://votaconlachola.org/datos/#municipios) |
| **[¿Quién gana los contratos públicos y contra cuántos rivales?](https://votaconlachola.org/contratos-publicos/)** Organismo a organismo y empresa a empresa | En 35 de cada 100 licitaciones se presenta una sola empresa; 117.575 contratos menores se quedan a 500 € o menos del límite legal y 452 contratos de obra suben justo hasta el tope del 50 % | [contratos](https://votaconlachola.org/datos/#contratos) |
| **[¿Qué consta de cada gran empresa?](https://votaconlachola.org/empresas/)** 85 grupos: contratos, reuniones con cargos públicos, ayudas, multas y permisos a ex altos cargos | 71 de los 100 grupos que más contratos ganan están en un registro de lobbies; [en compras iguales](https://votaconlachola.org/empresas/lobby-y-contratos/), la diferencia de competencia solo se ve en la sanidad | [empresas](https://votaconlachola.org/datos/#empresas) |
| **[¿Qué empresas pactaron concursos públicos y cuánto ganan hoy?](https://votaconlachola.org/contratos-publicos/carteles/)** Con lo que dijeron los tribunales | 364 multas de la CNMC, 110 anuladas; 13.207 millones € en contratos desde 2024 para las empresas multadas | [cárteles](https://votaconlachola.org/datos/#carteles) |
| **[¿Qué empresas tienen prohibido contratar y qué ganan mientras tanto?](https://votaconlachola.org/contratos-publicos/vetadas/)** Las listas de cinco comunidades y la del Banco Mundial | 120 prohibiciones en vigor; 21 empresas ganaron después 34,8 millones € de organismos a los que el veto no alcanza | [empresas vetadas](https://votaconlachola.org/datos/#vetadas) |
| **[¿A quién presta el Estado sin intereses para fabricar armamento?](https://votaconlachola.org/contratos-publicos/defensa/)** Préstamo a préstamo, con su decreto, su orden y su contrato | 51 préstamos por 29.605 millones € desde 2019; ninguna de las 42 fichas de la base de subvenciones enseña la concesión | [préstamos](https://votaconlachola.org/datos/#defensa) |
| **[¿Quién recibe subvenciones y cuáles se dan sin convocatoria?](https://votaconlachola.org/subvenciones/)** 903 empresas, asociaciones y fundaciones, sindicatos, patronales, comunidades y ministerios | 1.502 millones € fueron en 2024 a un solo beneficiario privado sin convocatoria; el 46 % de las subvenciones se registró fuera del plazo legal y 420 ayuntamientos que gastan más de 50.000 € en ayudas no han registrado ninguna desde 2022 | [subvenciones](https://votaconlachola.org/datos/#subvenciones) |
| **[¿Cuánta corrupción llega a sentencia y cuánto tarda?](https://votaconlachola.org/corrupcion/)** También indultos y comparación europea | 3,3 años de mediana entre la acusación de Anticorrupción y el juicio; 0 de 19 recomendaciones del Consejo de Europa aplicadas del todo | [corrupción](https://votaconlachola.org/datos/#corrupcion) |
| **[¿Qué lobbies se reúnen con quién?](https://votaconlachola.org/lobbies/)** Con los contratos y las ayudas que recibe cada uno | Solo 2 de 17 comunidades publican con quién se reúne cada alto cargo; el Gobierno central, no | [lobbies](https://votaconlachola.org/datos/#lobbies) |
| **[¿Qué ex altos cargos tienen permiso para trabajar en empresas?](https://votaconlachola.org/puertas-giratorias/)** Ministros, defensa y consultoras | 340 personas con 644 permisos para trabajar en lo privado desde 2014, con su cargo y su destino | [puertas giratorias](https://votaconlachola.org/datos/#puertas) |
| **[¿Cuánto cobran los políticos?](https://votaconlachola.org/sueldos-politicos/)** También pluses, indemnizaciones y patrimonio declarado | 396 altos cargos cobraron en 2025 más que el presidente del Gobierno, que cobró 95.944 € | [sueldos](https://votaconlachola.org/datos/#sueldos) |
| **[¿De qué viven los partidos?](https://votaconlachola.org/financiacion-partidos/)** Partido a partido, con su deuda y sus multas | El 71 % de lo que ingresaron en 2022 era dinero público; 37 de 250 cuentas anuales pasaron sin reparos el examen del Tribunal de Cuentas | [partidos](https://votaconlachola.org/datos/#partidos) |
| **[¿Quién escribe las enmiendas?](https://votaconlachola.org/lobbies/enmiendas-calcadas/)** | 599 textos iguales firmados por partidos distintos | [enmiendas](https://votaconlachola.org/datos/#enmiendas) |
| **[¿Qué obligaciones legales se incumplen?](https://votaconlachola.org/deberes-incumplidos/)** Dependencia, listas de espera, presupuestos, normas europeas | 108.583 personas llevan seis meses o más esperando la ayuda a la dependencia | [deberes](https://votaconlachola.org/datos/#deberes) |
| **[¿Vota cada partido lo mismo si cambia quién firma?](https://votaconlachola.org/doble-vara/)** | 17 veces no; cuando un partido encuentra su propio texto firmado por otro, vota a favor 43 veces de 57 | [doble vara](https://votaconlachola.org/datos/#doble-vara) |
| **[¿A quién votar?](https://votaconlachola.org/citizen/vota/)** Test con votaciones reales del Congreso | 3.910 votaciones, partido a partido | [votaciones por tema](https://votaconlachola.org/citizen/vota/temas/) |
| **[¿A quién se adjudicó y cuánto?](https://votaconlachola.org/spending/)** | Buscador de adjudicaciones de la Plataforma de Contratación | [reproducción](docs/examples/placsp-launch/README.md) |

## Usa los datos en un minuto

Sin clave ni registro. Cada fichero lleva su [diccionario de columnas](https://votaconlachola.org/datos/) y todos están descritos en un [datapackage.json](https://votaconlachola.org/datos/datapackage.json).

```python
import pandas as pd

url = "https://votaconlachola.org/datos/municipios/municipios.csv"
m = pd.read_csv(url, dtype={"ine": str}, storage_options={"User-Agent": "pandas"})
sin_cuentas = m[m.cuenta_2024 == "no"]
print(sin_cuentas.nlargest(10, "habitantes_2026")[["municipio", "provincia", "habitantes_2026", "deuda_2025"]])
```

```sql
-- DuckDB: ayuntamientos con las cuentas de 2024 sin presentar, por comunidad
SELECT comunidad,
       count(*) FILTER (cuenta_2024 = 'no') AS sin_presentar,
       round(100.0 * count(*) FILTER (cuenta_2024 = 'no') / count(*), 1) AS pct
FROM 'https://votaconlachola.org/datos/municipios/municipios.csv'
WHERE cuenta_2024 IS NOT NULL
GROUP BY 1 ORDER BY pct DESC;
```

Las mismas tablas están en Parquet, con tipos y descripción de cada columna, en [Hugging Face](https://huggingface.co/datasets/JesusIC/vota-con-la-chola-data), junto con la base completa del proyecto (representantes, votaciones, iniciativas, contratos, subvenciones):

```python
from datasets import load_dataset
load_dataset("JesusIC/vota-con-la-chola-data", "municipios")
```

## Reglas

1. **Fuente oficial en cada cifra**, con su fecha de consulta. Si una web pública bloquea la descarga, queda en el [registro de bloqueos](docs/etl/name-and-shame-access-blockers.md).
2. **Un dato raro no es un delito.** Corrupción es lo que dice una sentencia firme. Lo demás se publica como lo que es: un hecho que conviene explicar ([política](docs/method/integrity-signal-policy.md)).
3. **La misma regla para todos los partidos.** Si una diferencia desaparece al comparar ayuntamientos del mismo tamaño y comunidad, la página lo dice.
4. **Lo que contradice la tesis también se publica**, y lo que no se sabe se dice.
5. **Nunca se publican nombres ni documentos de particulares.** De los cargos públicos, solo lo que la fuente oficial dice de su cargo.

## Cómo está hecho

| Capa | Dónde |
|---|---|
| Descarga con url, fecha y sha256 de cada fichero | `etl/integridad_es/*_fetch.py`, `scripts/ingestar_*.py` |
| Cruces y cálculos | `etl/integridad_es/*_build.py`, `etl/load/sqlite_schema.sql` |
| Tablas abiertas | `ui/site/public/datos/` |
| Páginas de datos, un fichero HTML por página | `ui/site/radar/` |
| Aplicación y gráficos | `ui/site/app/` |
| Pruebas: totales, diccionario, privacidad y cifras citadas en el texto | `tests/test_integridad_*.py` |

Fuentes, trampas de cada fichero y órdenes para repetirlo todo: [`docs/etl/sprints/INTEGRIDAD-20261223/`](docs/etl/sprints/INTEGRIDAD-20261223/README.md).

```bash
# Solo lo necesario para las páginas de datos y sus tablas: 90 MB en vez de 1,9 GB
git clone --depth 1 --filter=blob:none --sparse https://github.com/gsusI/vota-con-la-chola && cd vota-con-la-chola
git sparse-checkout set ui/site/radar ui/site/public/datos ui/site/public/accountability-dossiers/data etl/integridad_es tests
python3 -m unittest tests.test_integridad_datos        # comprueba las tablas abiertas
python3 ui/site/radar/build.py --out /tmp/radar        # construye las 13.500 páginas en unos segundos
python3 -m http.server -d /tmp/radar
```

El resto del proyecto (SQLite, Docker y `just`): [arranque rápido](docs/dev/quickstart.md) y [guía del ETL](docs/etl/README.md). Antes de tocar el código, [`AGENTS.md`](AGENTS.md).

## Colabora

- **¿Ves un error en tu pueblo, tu comunidad o una votación?** [Dinos cuál y con qué documento](https://github.com/gsusI/vota-con-la-chola/issues/new/choose).
- **¿Sabes programar?** [Fuentes que faltan](docs/community/contributor-challenges-v1.md) y [guía de contribución](CONTRIBUTING.md).
- **¿Eres periodista o investigas?** Usa las tablas y cita el [proyecto](CITATION.cff) y la fuente oficial de cada fila.

Hacia dónde va: [`ROADMAP.md`](ROADMAP.md). En qué punto está cada fuente: [tracker](docs/etl/e2e-scrape-load-tracker.md). Normas: [gobernanza](GOVERNANCE.md), [conducta](CODE_OF_CONDUCT.md), [seguridad](SECURITY.md).

## In English

Vota Con La Chola is an open source watchdog of Spanish public life built only on official records: public contracts, grants, bid rigging, corruption rulings and pardons, lobbying, revolving doors, pay and party finance, the accounts of all 8,132 town halls, legal duties that public bodies miss, and every roll-call vote of the Congreso. Each figure links to the document it comes from.

- **Open tables** (CSV, one dictionary, [Frictionless Data Package](https://votaconlachola.org/datos/datapackage.json)): <https://votaconlachola.org/datos/>
- **The same tables and the full database in Parquet:** [Hugging Face](https://huggingface.co/datasets/JesusIC/vota-con-la-chola-data)
- **Method, limits and how to rerun it:** [`docs/etl/sprints/INTEGRIDAD-20261223/`](docs/etl/sprints/INTEGRIDAD-20261223/README.md) (in English)
- **Ground rules:** an unusual figure is not an offence; the same rule applies to every party; evidence against the thesis is published too; private individuals are never named.

Column names and pages are in Spanish. To cite it, see [`CITATION.cff`](CITATION.cff).

## Licencia

Código: [MIT](LICENSE). Tablas de `/datos/`: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es), citando también la fuente oficial de cada una; las que salen del Tribunal de Cuentas, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.es), porque solo autoriza el uso no comercial. Qué permite cada fuente: [política de derechos de datos](docs/legal/data-rights.md). El conjunto de Hugging Face reúne fuentes con condiciones distintas, descritas en cada `sources/<source_id>.json`.
