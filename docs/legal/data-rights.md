# Política de derechos de código, datos y fuentes

Este documento separa explícitamente el régimen legal del **código del proyecto**
del régimen legal de los **datos** y define un mapa operativo por `source_id`.

## 1) Ámbito legal por tipo de artefacto

- **Código y configuración del repositorio**
  - Cobertura: scripts ETL, UI, consultas SQL, documentación técnica y automatizaciones.
  - Régimen: `LICENSE` del repositorio (MIT).
  - Permite uso, copia, modificación y redistribución del código fuente con atribución.

- **Snapshots y artefactos publicados**
  - Cobertura: `etl/data/published`, `etl/data/published/snapshots/<fecha>/` y archivos
    derivados en el empaquetado (incluye parquet/JSON/checksums).
  - Régimen: **mixto** por fuente, no uniforme.
  - El metadato de licencia a nivel HF se expresa como `license: other`, y el detalle por
    fuente está en `sources/<source_id>.json` de cada snapshot.

- **Datos compilados/derivados en el proyecto**
  - Cobertura: tablas normalizadas, índices, etiquetas, agregaciones y material derivado.
  - Régimen: permitido según licencia/aviso de cada fuente con obligación de atribución y de indicar transformaciones cuando proceda.

- **Material fuente original**
  - Cobertura: contenidos que no pasan a formar parte de una capa derivada o que reproducen estructura original.
  - Régimen: conserva condiciones del portal/organismo de origen.
  - Nunca se publica en condiciones más permisivas que lo declarado por la fuente.

## 2) Matriz de derechos por `source_id` (v2)

Estado de revisión:

- `verificado`: evidencia documental disponible y aplicable.
- `parcial`: evidencia inicial fuerte pero con matices pendientes de cierre.
- `pendiente`: sin evidencia documental consolidada en snapshot.
- `no verificado`: falta revisión de licencia para reutilización comercial.

| source_id | Estado | Base legal / licencia | terms_url | Observación breve |
|---|---|---|---|---|
| `congreso_diputados` | verificado | Aviso legal del Congreso (reutilización autorizada con condiciones) | https://www.congreso.es/es/avisoLegal | Citar origen y condiciones de uso |
| `congreso_iniciativas` | verificado | Aviso legal del Congreso (reutilización autorizada con condiciones) | https://www.congreso.es/es/avisoLegal | Igual que por diputados |
| `congreso_intervenciones` | verificado | Aviso legal del Congreso (reutilización autorizada con condiciones) | https://www.congreso.es/es/avisoLegal | Igual que por diputados |
| `congreso_votaciones` | verificado | Aviso legal del Congreso (reutilización autorizada con condiciones) | https://www.congreso.es/es/avisoLegal | Igual que por diputados |
| `senado_iniciativas` | verificado | CC BY 4.0 (datos abiertos del Senado) | https://www.senado.es/web/relacionesciudadanos/datosabiertos/catalogodatos/index.html | Mantener atribución CC BY |
| `senado_senadores` | verificado | CC BY 4.0 (datos abiertos del Senado) | https://www.senado.es/web/relacionesciudadanos/datosabiertos/catalogodatos/index.html | Mantener atribución CC BY |
| `senado_votaciones` | verificado | CC BY 4.0 (datos abiertos del Senado) | https://www.senado.es/web/relacionesciudadanos/datosabiertos/catalogodatos/index.html | Mantener atribución CC BY |
| `boe_api_legal` | verificado | Aviso legal BOE (autorizada con condiciones y excepciones de terceros) | https://www.boe.es | Excluir/segregar materiales restringidos |
| `moncloa_referencias` | verificado | Aviso legal La Moncloa (reproducción, modificación y distribución autorizadas) | https://www.lamoncloa.gob.es/Paginas/avisolegal.aspx | Atribución explícita |
| `moncloa_rss_referencias` | verificado | Aviso legal La Moncloa (reproducción, modificación y distribución autorizadas) | https://www.lamoncloa.gob.es/Paginas/avisolegal.aspx | Atribución explícita |
| `bdns_api_subvenciones` | verificado | Aviso legal tipo AGE/Hacienda (reutilización abierta con condiciones) | https://datos.gob.es/es/aviso-legal | Conservar beneficiario e identificador exactamente como los publique BDNS |
| `bdns_autonomico` | verificado | Aviso legal tipo AGE/Hacienda (reutilización abierta con condiciones) | https://datos.gob.es/es/aviso-legal | Conservar beneficiario e identificador exactamente como los publique BDNS |
| `placsp_sindicacion` | verificado | Reproducción autorizada con cita de origen; vinculada a datos abiertos de Hacienda | https://datos.gob.es/es/aviso-legal | Mezcla con datos de Hacienda, aplicar ambas condiciones |
| `placsp_autonomico` | verificado | Reproducción autorizada con cita de origen; vinculada a datos abiertos de Hacienda | https://datos.gob.es/es/aviso-legal | Mezcla con datos de Hacienda, aplicar ambas condiciones |
| `asamblea_madrid_ocupaciones` | verificado | CC BY 3.0 ES (salvo indicación en contrario) | https://www.asambleamadrid.es/datos-abiertos | Atribución explícita |
| `aemet_opendata_series` | verificado | CC BY 4.0 (catalogo datos.gob.es/AEMET) | https://datos.gob.es/es/aviso-legal | Series agregadas; citar origen |
| `bde_series_api` | verificado | Términos de uso estadísticos del BDE | https://www.bde.es | Mantener integridad y atribución |
| `eurostat_sdmx` | parcial | Política de reutilización de Eurostat | https://ec.europa.eu/eurostat/about/policies/copyright/ | Revisar excepciones de terceros |
| `infoelectoral_descargas` | parcial | Perfil de reutilización AGE por inferencia de catálogo | https://datos.gob.es/es/aviso-legal | Confirmación pendiente en revisión legal posterior |
| `infoelectoral_procesos` | parcial | Perfil de reutilización AGE por inferencia de catálogo | https://datos.gob.es/es/aviso-legal | Confirmación pendiente en revisión legal posterior |
| `europarl_meps` | no verificado | Falta revisión de licencia específica del recurso XML | https://www.europarl.europa.eu/legal-notice/es/ | Revisión legal completa requerida |

Fuentes sin ficha en `LEGAL_PROFILE_BY_SOURCE` se tratan como:
- `pendiente` por defecto
- requieren revisión manual antes de cualquier reutilización comercial sensible.

### Tablas abiertas de `/datos/` (radar de integridad)

Condiciones leídas en la página de cada organismo el `2026-12-23`. Las tablas son de elaboración propia: cruzan, resumen y
limpian datos de la fuente, que siempre se cita. Se publican con CC BY 4.0, salvo las que dependen de una fuente que no
permite el uso comercial (`license_of()` en `ui/site/radar/catalog.py`; `tests/test_integridad_datos.py` lo comprueba).

| Fuente | Qué permite | Dónde lo dice | Tablas |
|---|---|---|---|
| INE | CC BY 4.0 | https://www.ine.es/dyngs/AYU/index.htm?cid=125 | municipios, corrupción, sueldos, partidos, subvenciones |
| Ministerio de Hacienda: deuda, periodo medio de pago, presupuestos locales (CONPREL), Plataforma de Contratación, inventario de entes (INVENTE), informes de la OIReScon y de la Junta Consultiva, resoluciones del TACRC | Reutilización con fines comerciales y no comerciales, con cita de la fuente y su fecha y sin desnaturalizar los datos (RD 1495/2011) | https://www.hacienda.gob.es/es-ES/Paginas/Avisolegal.aspx | municipios, contratos, cárteles, empresas vetadas, préstamos para armamento, subvenciones, empresas |
| Base de Datos Nacional de Subvenciones (IGAE) | Reutilización, también comercial, con la cita «Origen de los datos: Intervención General de la Administración del Estado», su fecha, sin desnaturalizarlos ni dar a entender que la IGAE respalda el uso. Los datos personales publicados solo se pueden reutilizar para el control de la actividad pública (RD 130/2019): no se publica ninguno de personas físicas | https://www.infosubvenciones.es/bdnstrans/GE/es/avisolegal | subvenciones, préstamos para armamento, empresas, partidos, lobbies |
| IGAE | Reproducción total o parcial, con cita del origen | https://www.igae.pap.hacienda.gob.es/sitios/igae/es-ES/Ayuda/Paginas/AvisoLegal.aspx | deberes, subvenciones |
| IMSERSO, Consejo de Transparencia, Ministerio de Sanidad, Portal de la Transparencia | Reutilización comercial y no comercial con cita y fecha | https://imserso.es/aviso-legal, https://consejodetransparencia.es/aviso-legal, https://www.sanidad.gob.es/avisoLegal/home.htm, https://transparencia.gob.es/utilidades/aviso-legal/reutilizacion | deberes, puertas, sueldos |
| BOE | Licencia tipo de la Agencia (Resolución de 27 de junio de 2024), con cita | https://www.boe.es/informacion/aviso_legal/index.php | todas |
| Congreso y Senado | Aviso legal del Congreso y CC BY 4.0 del Senado (tabla de arriba) | https://www.congreso.es/es/avisoLegal | enmiendas, doble vara, sueldos |
| Generalitat de Catalunya | Llicència oberta d'ús d'informació - Catalunya: reutilizar y transformar, con cita | https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies, https://web.gencat.cat/ca/avis-legal | lobbies, empresas vetadas (lista del registro de licitadores y decisiones de la autoridad de la competencia) |
| Generalitat Valenciana y Ayuntamiento de Madrid | CC BY (4.0 en Madrid) | https://dadesobertes.gva.es/dataset/sec-regia-actividades, https://datos.madrid.es/pages/condiciones-de-uso | lobbies |
| Gobierno de Aragón | CC BY 4.0 en todo el contenido | https://www.aragon.es/-/aviso-legal | empresas vetadas |
| Junta de Andalucía | CC BY 3.0: copiar, uso comercial y obras derivadas, con cita | https://www.juntadeandalucia.es/informacion/legal.html | empresas vetadas |
| Generalitat Valenciana (Conselleria de Hacienda) y Gobierno Vasco: listas de prohibiciones de contratar | Las páginas de las listas no dan condiciones de reutilización y la vasca reserva los derechos de su web. Son actos oficiales (art. 13 de la Ley de Propiedad Intelectual): se publican los datos de cada prohibición (12 filas), con enlace a la lista | https://hisenda.gva.es/es/web/subsecretaria/contratacion-regcontratistas, https://www.euskadi.eus/informacion-legal/web01-s2oga/es/ | empresas vetadas |
| Banco Interamericano de Desarrollo: empresas y personas sancionadas por cinco bancos de desarrollo | CC BY 4.0 | https://doi.org/10.60966/7pfpgt0f | empresas vetadas (`banco-mundial.csv`) |
| Banco Mundial | Su web solo permite usos no comerciales y sin obras derivadas. No se publica su tabla: los nombres, motivos y países de `banco-mundial.csv` salen del conjunto abierto del BID. De la web se citan recuentos, dos fechas y frases breves, con enlace. Del BERD solo se cita y enlaza una nota de prensa | https://www.worldbank.org/ext/en/legal/terms-conditions | empresas vetadas (citas) |
| Comisión Europea, Registro de Transparencia de la UE, Eurostat | CC BY 4.0 (Decisión de 12 de diciembre de 2011) | https://commission.europa.eu/legal-notice_en | lobbies, deberes, subvenciones, préstamos para armamento, empresas |
| Comisión Nacional del Mercado de Valores (CNMV): cuentas anuales de 25 grupos | Permite reutilizar su contenido con cita de la fuente. De las cuentas se publica un hecho: qué empresa nombra cada grupo entre las suyas y su parte en cada unión temporal, nunca el documento | https://www.cnmv.es/portal/Utilidades/NotaLegal.aspx | empresas |
| Vinci y Ferrovial: lista de sociedades que publica cada grupo | El aviso de Ferrovial se reserva todos los derechos y el de Vinci no dice nada de reutilización. No se publican sus listas: solo que una empresa de nuestras tablas pertenece al grupo | https://www.ferrovial.com/es/aviso-legal/ y https://www.vinci.com/en/legal-notices-0 | empresas |
| Índice global de códigos LEI (GLEIF) | CC0: sin condiciones | https://www.gleif.org/en/meta/lei-data-terms-of-use | empresas (qué grupo consolida las cuentas de cada una) |
| Parlamento Europeo | Reutilización con cita y sin alterar el contenido | https://www.europarl.europa.eu/legal-notice/es/ | partidos |
| Transparencia Internacional | Índice de Percepción de la Corrupción con CC BY 4.0, sin cambiar los datos | https://www.transparency.org/en/copyright-enquiries | corrupción |
| Consejo de Europa (GRECO) | Fuera del uso informativo hace falta permiso; no para extractos de menos de 500 palabras. Se publica un resumen propio en español | https://www.coe.int/en/web/portal/copyright-licensing-permissions | corrupción (`recomendaciones_europa.csv`) |
| Fiscalía General del Estado | Prohíbe reproducir su web, salvo los textos oficiales del art. 13 de la Ley de Propiedad Intelectual. Se publican cifras sueltas de la Memoria, no su contenido | https://www.fiscal.es/aviso-legal | corrupción (`fiscalia_anticorrupcion.csv`) |
| Consejo General del Poder Judicial | Su aviso legal no dice nada de reutilización. Cifras del repositorio de corrupción y enlaces a notas y sentencias | https://www.poderjudicial.es/cgpj/es/Poder-Judicial/Aviso-Legal/ | corrupción, préstamos para armamento (una cita) |
| La Moncloa (nota del Tesoro sobre el coste de la deuda) | Reproducción, modificación y distribución, con cita de la fuente y sin desnaturalizar el contenido | https://www.lamoncloa.gob.es/Paginas/es_AvisoLegal.aspx | préstamos para armamento (dos tipos de interés) |
| SEPI | Reutilización comercial y no comercial, con la cita «Origen de los datos: SEPI», sin desnaturalizarlos ni dar a entender que la SEPI respalda el uso | https://www.sepi.es/es/aviso-legal | préstamos para armamento, empresas (participación del Estado) |
| CNMC | Su web no publica condiciones para los expedientes, que son actos oficiales (art. 13 de la Ley de Propiedad Intelectual). Se publican importes, fechas y citas breves | https://www.cnmc.es/ | cárteles |
| **Tribunal de Cuentas** | **«Solo se autoriza el uso de la información contenida en este sitio web con fines no comerciales»** | https://www.tcu.es/es/informacion-legal/aviso-legal/ | partidos: las tablas del Tribunal llevan **CC BY-NC 4.0** |
| Rendición de cuentas (Tribunal de Cuentas) | Su aviso solo limita las imágenes y el material gráfico | https://www.rendiciondecuentas.es/es/avisolegal/ | municipios (cuentas presentadas) |
| Bolsas y Mercados Españoles | No permite copiar su web. No se publica nada suyo: la composición histórica del Ibex solo sirve para marcar «sí» o «no» | https://www.bolsasymercados.es/es/legal/aviso-legal.html | puertas (columna del Ibex) |

Es una lectura de los avisos, no un dictamen jurídico. Quien quiera dar un uso comercial a una tabla debe leer además el de su fuente.

## 3) Reglas de cumplimiento aplicables

1. Mantener explícita la atribución de origen en derivados y visualizaciones.
2. Documentar transformaciones (normalización, agregaciones, criterios de deduplicación, filtros).
3. Mantener `published/*` (raw del snapshot) para conservar una capa trazable cuando la fuente lo exija.
4. Exponer metadatos de cumplimiento:
   - tabla `sources/<source_id>.json` por snapshot
   - `ingestion_runs`, `checksums.sha256` y metadatos de calidad asociados.
5. Conservar íntegramente la información personal publicada por una fuente oficial como evidencia de rendición de cuentas. No enriquecerla con datos no públicos ni intentar deshacer el enmascarado aplicado por la fuente.

## 4) Señales de estado y revisión humana

- Marcar en cada `sources/<source_id>.json` el estado de revisión vigente.
- Los estados `parcial`, `pendiente` o `no verificado` requieren
  **revisión legal humana** antes de distribución comercial o usos de alto riesgo.
- Una revisión legal puede bloquear una redistribución completa, pero no autoriza a publicar un registro oficial mutilado como si fuese íntegro. El estado y la razón deben quedar explícitos.

## 5) Cómo mantener esta matriz

Cuando cambie el contrato de una fuente:

1. Actualizar `LEGAL_PROFILE_BY_SOURCE` en `scripts/publicar_hf_snapshot.py`.
2. Actualizar esta matriz con la nueva base legal y evidencia.
3. Regenerar snapshot si aplica y dejar trazabilidad en `docs/etl/sprints/**/evidence`.
