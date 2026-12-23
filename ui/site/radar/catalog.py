"""Data dictionary of the open files under /datos/: what each one is, every column, its sources and its limits.

One place feeds three outputs: the /datos/ page, the method page and /datos/datapackage.json (Frictionless Data
Package). tests/test_integridad_datos.py fails when a published CSV or one of its columns is not described here.
A slice whose dictionary lives with its ETL writes the same entry to data/<slice>-catalogo.json and it is added below.
Column names may end in * to cover a family (deuda_* = deuda_2013 ... deuda_2025). Types: string, integer, number,
date, boolean (written si/no).
"""
from __future__ import annotations

import json
from pathlib import Path

import kit

TOWN = {
    "ine": ("string", "Código INE del municipio, 5 cifras (los ceros de la izquierda cuentan)"),
    "municipio": ("string", "Nombre oficial del municipio"),
    "provincia": ("string", "Provincia o ciudad autónoma"),
}
BUYER = {"nif_organismo": ("string", "NIF del organismo que contrata; vacío si su plataforma autonómica no lo envía"), "organismo": ("string", "Nombre del organismo que contrata")}
FIRM = {"nif_empresa": ("string", "NIF de la empresa; vacío si ganaron varias o si es un particular"), "empresa": ("string", "Nombre de la empresa")}
FILE_LINK = ("string", "Enlace al expediente en la Plataforma de Contratación del Sector Público")
AIDED = {"nif": ("string", "NIF de la entidad que recibe la ayuda"), "beneficiario": ("string", "Nombre de la entidad")}
KIND_OF = ("string", "Empresa privada, asociación o fundación, comunidad de propietarios, entidad local, otra administración, entidad del sector público o entidad extranjera")
WAY_OF = ("string", "Con comparación de solicitudes; abierta, sin comparar; sin convocatoria, a varios o a uno solo; o sin consultar")
GIVER = ("string", "Organismo que concede la ayuda")
LEVEL_OF = {"nivel": ("string", "Estado, Autonómica, Local u Otros"), "administracion": ("string", "Ministerio, comunidad, ayuntamiento u otra administración"), "organo": GIVER}
CALL = {"convocatoria": ("string", "Número de la convocatoria en la base nacional"), "titulo": ("string", "Título de la convocatoria, recortado si es largo"), "enlace": ("string", "Enlace a su ficha oficial")}
VOTE_WORDS = "a favor, en contra o abstención, según la mayoría de sus diputados; vacío si no consta"

DATASETS: list[dict] = [
    {
        "id": "municipios", "page": "/municipios/", "title": "Ayuntamientos: gobierno, sueldos, deuda, pagos y cuentas",
        "summary": "Los 8.132 municipios de España en una fila cada uno, con seis registros oficiales unidos por código INE.",
        "temporal": "2013/2026", "updated": "2026-12-23",
        "keywords": ["ayuntamientos", "alcaldes", "sueldos públicos", "deuda municipal", "periodo medio de pago", "cuenta general"],
        "files": {
            "datos/municipios/municipios.csv": ("Una fila por municipio con todos los datos", {
                **TOWN, "comunidad": ("string", "Comunidad o ciudad autónoma"), "ruta": ("string", "Ruta de su ficha en esta web, detrás de /municipios/"),
                "latitud": ("number", "Latitud del municipio (Wikidata, CC0), para situarlo en el mapa"), "longitud": ("number", "Longitud del municipio"),
                "habitantes_2026": ("integer", "Población a 1 de enero de 2026 (INE)"),
                "alcaldia": ("string", "Quién ocupa la alcaldía según el registro oficial a 12-02-2026"),
                "partido": ("string", "Lista por la que fue elegido, tal como figura en el registro"),
                "familia_partido": ("string", "Partido al que se asocia esa lista; «Otros e independientes» si no es de ámbito mayor"),
                "cargo": ("string", "Alcalde, o presidencia de gestora si no hay corporación"),
                "en_el_cargo_desde": ("date", "Fecha de toma de posesión"), "concejales": ("integer", "Puestos del pleno, con la alcaldía"),
                "sueldo_alcaldia_2024": ("number", "Euros brutos percibidos por la alcaldía en 2024, con dietas por asistencia"),
                "dedicacion_alcaldia": ("string", "Exclusiva, Parcial o Sin dedicación"),
                "tope_legal_2024": ("number", "Máximo general para su población; vacío donde fijan otro las diputaciones forales"),
                "supera_tope_2024": ("boolean", "Si el sueldo declarado pasa del tope (puede deberse a la antigüedad, que no cuenta)"),
                "retribucion_concejales_2024": ("number", "Euros brutos del resto del pleno en 2024"),
                "concejales_con_dedicacion": ("integer", "Concejales con dedicación exclusiva o parcial en 2024"),
                "informo_sueldos_2024": ("boolean", "Si el ayuntamiento facilitó sus sueldos de 2024 al Ministerio"),
                "dias_pago": ("number", "Periodo medio de pago a proveedores del último trimestre, en días"),
                "trimestres_con_dato": ("integer", "Trimestres con dato desde junio de 2023 (de 14)"),
                "trimestres_mas_30_dias": ("integer", "Trimestres por encima del límite legal de 30 días"),
                "cuenta_*": ("boolean", "Si consta presentada la cuenta general de ese año; vacío en Navarra y País Vasco"),
                "deuda_*": ("number", "Deuda financiera a 31 de diciembre, en euros"),
            }),
            "datos/municipios/pago-a-proveedores.csv": ("Periodo medio de pago de cada ayuntamiento, trimestre a trimestre", {
                **TOWN, "trimestre": ("string", "Año y último mes del trimestre (AAAA-MM)"), "dias_pago": ("number", "Periodo medio de pago, en días"),
                "pagado_eur": ("number", "Pagos realizados en el trimestre, en euros"), "pendiente_eur": ("number", "Pagos pendientes al cierre, en euros"),
            }),
            "datos/municipios/composicion-plenos.csv": ("Concejales de cada lista en cada ayuntamiento", {
                **TOWN, "partido": ("string", "Lista"), "familia_partido": ("string", "Partido al que se asocia la lista"), "concejales": ("integer", "Puestos en el pleno"),
            }),
        },
        "sources": [
            ("Deuda viva de las entidades locales, Ministerio de Hacienda", "https://www.hacienda.gob.es/es-ES/CDI/Paginas/SistemasFinanciacionDeuda/InformacionEELLs/DeudaViva.aspx"),
            ("Periodo medio de pago, Ministerio de Hacienda", "https://www.hacienda.gob.es/es-ES/CDI/Paginas/PeriodoMedioPago/PeriodoMedioPago.aspx"),
            ("Retribuciones de cargos electos (ISPA), Función Pública", "https://digital.gob.es/funcion-publica/dgfp/espacio-ispa/estadisticas"),
            ("Cuentas no presentadas, Tribunal de Cuentas", "https://www.rendiciondecuentas.es/es/observatorioderendicion/"),
            ("Registro de alcaldes y concejales", "https://concejales.redsara.es/consulta/"),
            ("Cifras de población, INE", "https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736177011"),
        ],
        "method": [
            "Cada registro oficial usa sus propios nombres y códigos. Todos se han unido al **código INE** de cada municipio y se comprueba que no quede ninguno suelto.",
            "**Los libros de pago a proveedores tienen los códigos descolocados** en algunos trimestres (septiembre de 2023 y desde diciembre de 2025). En esos casos el cruce se hace por provincia y nombre.",
            "**La mediana de su tamaño** compara cada ayuntamiento con los de población parecida, en once tramos.",
            "**El tope de sueldo** es el general por población de los Presupuestos de 2023, con la subida del 2,5 % de 2024. No se aplica al País Vasco, donde lo fijan las diputaciones forales.",
            "**La comparación entre partidos** descuenta dónde gobierna cada uno: a cada ayuntamiento se le asigna el porcentaje de su comunidad y su tramo de población, y se mira si los de un partido quedan por encima o por debajo.",
        ],
        "limits": [
            "Alcaldías y concejales: situación a 12 de febrero de 2026. El registro oficial está en mantenimiento y no permite actualizarla.",
            "Los sueldos son los que declara cada ayuntamiento; el Ministerio no los verifica.",
            "Que falte una cuenta en el registro no prueba que falte dinero.",
        ],
    },
    {
        "id": "contratos", "page": "/contratos-publicos/", "title": "Contratos públicos: competencia, contratos menores y sobrecostes",
        "summary": "Qué adjudica cada organismo y qué gana cada empresa, con cuántos rivales, los contratos menores pegados al límite legal y los que acabaron costando más de lo anunciado.",
        "temporal": "2018/2026", "updated": "2026-12-23",
        "keywords": ["contratos públicos", "contratos menores", "licitaciones", "adjudicaciones", "sobrecostes", "PLACSP"],
        "files": {
            "datos/contratos/organismos.csv": ("Una fila por organismo que contrata", {
                "nif": ("string", "NIF del organismo; vacío si su plataforma autonómica no lo envía"), "organismo": ("string", "Nombre del organismo"),
                "administracion": ("string", "Estatal, autonómica, local, universidad u otra"), "comunidad": ("string", "Comunidad autónoma, si se puede saber"), "municipio_ine": ("string", "Código INE si es un ayuntamiento"),
                "adjudicaciones": ("integer", "Lotes adjudicados desde enero de 2024"), "importe_eur": ("number", "Suma de lo adjudicado, sin impuestos y sin importes imposibles"), "empresas_distintas": ("integer", "Empresas que han ganado algo"),
                "lotes_con_concurrencia_posible": ("integer", "Lotes a los que cualquiera podía presentarse y con número de ofertas publicado"), "lotes_un_solo_licitador": ("integer", "De ellos, los que recibieron una sola oferta"),
                "un_solo_licitador_esperados": ("number", "Los que tendría si fuera como la media de España comprando lo mismo (tipo de contrato, sector y tamaño)"), "rebaja_mediana": ("number", "Rebaja mediana sobre el presupuesto, de 0 a 1; desde 20 lotes"),
                "negociado_sin_publicidad": ("integer", "Lotes adjudicados sin anuncio previo"), "negociado_sin_publicidad_esperados": ("number", "Los que tendría si fuera como la media de España comprando lo mismo"), "negociado_sin_publicidad_eur": ("number", "Euros adjudicados sin anuncio previo"),
                "contratos_menores": ("integer", "Contratos menores de 2023 a 2026 dentro del límite legal"), "contratos_menores_eur": ("number", "Suma de esos contratos, sin impuestos"),
                "menores_desde_5000_eur": ("integer", "De ellos, los de 5.000 € o más: la base para medir los que se quedan al límite"),
                "menores_al_limite": ("integer", "Los que se quedan en el último 10 % antes del máximo legal"), "menores_al_limite_esperados": ("number", "Los que tendría si fuera como la media de España comprando lo mismo (tipo de contrato y sector)"),
                "menores_publicados_tarde": ("number", "Parte, de 0 a 1, publicada más de un trimestre después de acabar el suyo; contratos de 5.000 € o más"),
            }),
            "datos/contratos/empresas.csv": ("Una fila por empresa que gana contratos", {
                "nif": ("string", "NIF de la empresa"), "empresa": ("string", "Nombre de la empresa"), "adjudicaciones": ("integer", "Lotes ganados en solitario desde enero de 2024"), "importe_eur": ("number", "Suma de lo ganado, sin impuestos"),
                "organismos": ("integer", "Organismos distintos que le han adjudicado"), "lotes_con_concurrencia_posible": ("integer", "Lotes ganados a los que cualquiera podía presentarse"), "lotes_un_solo_licitador": ("integer", "De ellos, los que ganó sin ningún rival"),
                "un_solo_licitador_esperados": ("number", "Los que tendría si fuera como la media de España en contratos parecidos"), "negociado_sin_publicidad": ("integer", "Lotes ganados sin anuncio previo"), "negociado_sin_publicidad_eur": ("number", "Euros ganados sin anuncio previo"),
                "contratos_menores": ("integer", "Contratos menores de 2023 a 2026"), "contratos_menores_eur": ("number", "Suma de esos contratos"), "menores_al_limite": ("integer", "Los que se quedan en el último 10 % antes del máximo legal"),
                "adjudicaciones_en_ute": ("integer", "Lotes de uniones temporales que el organismo publicó con el NIF de esta empresa. No están en las columnas anteriores"), "importe_ute_eur": ("number", "Lo que ganó la unión entera en esos lotes, sin impuestos"),
            }),
            "datos/contratos/menores-repetidos.csv": ("Empresa que recibe en un año tres o más contratos menores justo bajo el límite del mismo organismo", {
                **BUYER, "organo": ("string", "Órgano de contratación concreto"), **FIRM, "ejercicio": ("integer", "Año de adjudicación"), "tipo": ("string", "Obras, o servicios y suministros"), "limite": ("number", "Máximo legal de cada contrato, en euros sin impuestos"),
                "contratos": ("integer", "Contratos menores de ese año con esa empresa"), "al_limite": ("integer", "Los del último 10 % antes del máximo"), "importe": ("number", "Suma de todos"), "importe_al_limite": ("number", "Suma de los que están al límite"), "fechas": ("integer", "Días de adjudicación distintos"),
            }),
            "datos/contratos/menores-mismo-dia.csv": ("Varios contratos menores a la misma empresa el mismo día que juntos pasan del límite", {
                **BUYER, "organo": ("string", "Órgano de contratación concreto"), **FIRM, "fecha": ("date", "Día de adjudicación"), "tipo": ("string", "Obras, o servicios y suministros"), "limite": ("number", "Máximo legal de cada contrato"),
                "contratos": ("integer", "Contratos de ese día"), "al_limite": ("integer", "Los del último 10 % antes del máximo"), "importe": ("number", "Suma de todos"), "enlace": FILE_LINK,
            }),
            "datos/contratos/sobrecostes.csv": ("Contratos con cambios publicados: precio adjudicado, precio final y máximo anunciado", {
                **BUYER, "nivel": ("string", "Administración"), "titulo": ("string", "Objeto del contrato"), "tipo": ("string", "Obras, servicios, suministros…"), **FIRM, "adjudicado": ("date", "Fecha de adjudicación"), "ofertas": ("integer", "Ofertas recibidas"),
                "importe": ("number", "Precio de adjudicación, sin impuestos"), "valor_estimado": ("number", "Máximo anunciado al convocarlo, con prórrogas y cambios previstos"), "final": ("number", "Precio tras el último cambio publicado"), "cambios": ("integer", "Modificaciones publicadas"),
                "sube_pct": ("number", "Subida sobre el precio de adjudicación (0,5 = 50 %); vacío si lo adjudicado es un precio por unidad"), "sobre_estimado": ("number", "Euros por encima del máximo anunciado; negativo si queda por debajo"), "enlace": FILE_LINK,
            }),
            "datos/contratos/sin-publicidad.csv": ("Los mayores contratos adjudicados sin anuncio previo", {
                **BUYER, "nivel": ("string", "Administración"), "titulo": ("string", "Objeto del contrato"), **FIRM, "importe": ("number", "Precio de adjudicación, sin impuestos"), "fecha": ("date", "Fecha de adjudicación"), "cpv": ("string", "Sector: dos primeras cifras del código CPV"), "enlace": FILE_LINK,
            }),
            "datos/contratos/importes-menores.csv": ("Cuántos contratos menores hay en cada tramo de precio", {
                "tipo": ("string", "Servicios o obras"), "periodo": ("string", "Antes o después del cambio de límite del 9 de marzo de 2018"), "hasta_eur": ("integer", "Final del tramo, en euros sin impuestos"), "contratos": ("integer", "Contratos en ese tramo"),
            }),
            "datos/contratos/competencia-por-sector.csv": ("Parte de lotes con un solo candidato, por sector", {
                "cpv": ("string", "Dos primeras cifras del código CPV"), "sector": ("string", "Nombre corto del sector"), "lotes": ("integer", "Lotes a los que cualquiera podía presentarse"), "un_solo_licitador": ("number", "Parte con una sola oferta, de 0 a 1"), "importe_eur": ("number", "Suma de lo adjudicado"),
            }),
        },
        "sources": [
            ("Licitaciones de la Plataforma de Contratación del Sector Público, Ministerio de Hacienda", "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/LicitacionesContratante.aspx"),
            ("Licitaciones de las plataformas autonómicas agregadas", "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/LicitacionesAgregacion.aspx"),
            ("Contratos menores", "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/ContratosMenores.aspx"),
            ("Ley 9/2017, de Contratos del Sector Público, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902"),
        ],
        "method": [
            "Se leen los archivos mensuales oficiales y se queda la última versión de cada expediente. Un expediente puede tener varios lotes; cada lote adjudicado cuenta uno.",
            "**Cada adjudicación, una sola vez.** Cuando gana una unión de empresas, muchos organismos la publican dos veces: al adjudicar, con un número provisional, y al firmar, con su NIF. Otras veces repiten el importe del lote con cada empresa que lo comparte. Si las filas de un lote suman más que su presupuesto, cuenta una; si detrás hay varias empresas, no se apunta a ninguna.",
            "**Un solo candidato:** lotes en procedimientos abiertos a cualquiera (abierto, simplificado, restringido y con negociación) que recibieron una oferta. Los negociados sin publicidad no cuentan aquí.",
            "**Lo normal** es lo que saldría si ese organismo fuera como la media de España comprando lo mismo: mismo tipo de contrato, mismo sector y tamaño parecido.",
            "**Se sale de lo normal** cuando supera con claridad lo esperado: un 20 % más en un solo candidato, un 50 % más en menores al límite, el doble en sin publicidad y en contratos repetidos. Además, la diferencia no puede explicarse por azar: tres desviaciones típicas o más. Hacen falta 30 lotes, o 50 contratos menores de 5.000 € o más. Con estas reglas, cada comprobación señala a cerca de uno de cada diez organismos de los que se pueden comparar.",
            "**Publicar tarde:** un organismo se sale de lo normal si un 25 % o más de sus contratos menores de 5.000 € o más aparece más de un trimestre después de acabar el suyo.",
            "**Contrato menor al límite:** el que se queda en el último 10 % antes del máximo legal: de 13.500 a 15.000 € en servicios y compras, y de 36.000 a 40.000 € en obras. Hasta el 8 de marzo de 2018 los máximos eran 18.000 y 50.000 €. El porcentaje se calcula sobre los contratos de 5.000 € o más: por debajo, la ley permite no publicar los que se pagan con la caja fija (artículo 63.4) y quien los publica todos parecería mejor.",
            "**Contratos repetidos:** tres o más contratos al límite del mismo órgano de contratación a la misma empresa en un año. Para comparar organismos se mira cuántos casos tienen por cada mil contratos menores de 5.000 € o más.",
            "**Contraste con la cifra oficial:** con la definición de la oficina que supervisa la contratación (OIReScon), nuestra cuenta de 2025 da casi los mismos porcentajes que su informe y menos dinero, porque no contamos dos veces la misma adjudicación. [La comparación](/contratos-publicos/sin-competencia/#contraste).",
            "**Sobrecoste:** precio tras el último cambio publicado frente al valor estimado, que es el máximo anunciado con prórrogas y cambios previstos. Si el final supera diez veces ese máximo, se toma por un error al teclear y no cuenta.",
            "**Subidas hasta el tope:** obras cuyo precio final queda entre un 49 y un 50 % por encima del de adjudicación.",
            "**Los particulares** que ganan contratos se cuentan, pero su nombre y su NIF no se publican. De las empresas se publica el NIF si es válido.",
        ],
        "limits": [
            "Cataluña, País Vasco, Andalucía, Madrid, Galicia, Navarra y La Rioja envían al archivo estatal sus licitaciones, sin NIF del organismo ni modificaciones, y no envían los contratos menores.",
            "Los acuerdos marco y sistemas dinámicos no se suman: su importe es un techo, no un gasto. También se apartan los que se llaman «acuerdo marco» en el título aunque la ficha oficial no lo marque.",
            "Los organismos de investigación tienen un máximo de 50.000 € para algunas compras, y aquí se les aplica el general.",
            "Salirse de lo normal no prueba una ilegalidad: puede haber un único proveedor posible, una urgencia o un error al publicar.",
        ],
    },
    {
        "id": "subvenciones", "page": "/subvenciones/", "title": "Subvenciones: quién las recibe, cómo se dan y cuándo se registran",
        "summary": "Las subvenciones de todas las administraciones a empresas, asociaciones y otras entidades: quién recibe más, cuáles se dieron sin convocatoria, qué organismos las registran fuera de plazo y qué ayuntamientos no registran ninguna.",
        "temporal": "2022/2026", "updated": "2026-12-23",
        "keywords": ["subvenciones", "ayudas públicas", "concesión directa", "BDNS", "sindicatos", "patronales", "ayuntamientos"],
        "files": {
            "datos/subvenciones/beneficiarios.csv": ("Entidades que han recibido 100.000 € o más en un año, con lo de cada año", {
                **AIDED, "tipo": KIND_OF, **{str(y): ("integer", f"Ayuda concedida en {y}, en euros; vacío si no llegó a 100.000 €" + (". Año sin acabar" if y == 2026 else "")) for y in range(2022, 2027)},
                "total": ("integer", "Suma de esos años. Incluye el pago anual a las renovables y las ventajas fiscales, que en las páginas van aparte"), "ficha": ("string", "Ruta de su página en esta web, si la tiene"),
            }),
            "datos/subvenciones/concesiones-mayores-beneficiarios.csv": ("Cada ayuda de 100.000 € o más, desde 2022, a las entidades que más reciben y a las de sindicatos y patronales", {
                **AIDED, "fecha": ("date", "Día de la concesión"), "quien_la_da": ("string", "Ministerio, comunidad autónoma, ayuntamiento u otro organismo"), "organo": GIVER, **CALL,
                "importe": ("number", "Importe concedido, en euros. En un préstamo o un aval, la cantidad prestada o avalada"), "ayuda_equivalente": ("number", "Lo que vale la ayuda para quien la recibe, según la base. En una subvención es el mismo importe"),
                "instrumento": ("string", "Subvención, préstamo, garantía, ventaja fiscal u otro"), "forma": WAY_OF, "registrada": ("date", "Día en que se registró en la base nacional"),
            }),
            "datos/subvenciones/un-solo-beneficiario-2024.csv": ("Subvenciones de 2024 sin convocatoria y a un solo beneficiario, privado o extranjero", {
                **AIDED, "tipo": KIND_OF, "fecha": ("date", "Día de la concesión"), **LEVEL_OF, **CALL, "importe": ("number", "Importe concedido, en euros"), "ayuda_equivalente": ("number", "Lo que vale la ayuda para quien la recibe, según la base"),
                "registrada": ("date", "Día en que se registró en la base nacional"),
            }),
            "datos/subvenciones/convocatorias-2024.csv": ("Las convocatorias de las subvenciones de 2024 cuya forma se ha consultado", {
                **CALL, **LEVEL_OF, "registrada": ("date", "Día en que se registró la convocatoria"), "forma": WAY_OF, "presupuesto": ("integer", "Presupuesto de la convocatoria, en euros; 0 si no consta"),
                "concedido_2024": ("integer", "Ayuda concedida a entidades en 2024, en euros"), "concesiones_2024": ("integer", "Subvenciones a entidades en 2024"), "entidades_2024": ("integer", "Entidades distintas que recibieron alguna"),
                "fondos_mrr": ("boolean", "Si la pagan los fondos europeos de recuperación"), "finalidad": ("string", "Política de gasto que declara la convocatoria"),
                "motivo_consulta": ("string", "Por qué está en la tabla: es de las de mayor importe, o salió en la muestra al azar de las pequeñas"),
            }),
            "datos/subvenciones/formas-2024.csv": ("Cuánto dinero se dio de cada forma en 2024, por administración y tipo de beneficiario", {
                "nivel": LEVEL_OF["nivel"], "tipo_beneficiario": KIND_OF, "forma": WAY_OF, "ayuda": ("integer", "Ayuda equivalente, en euros"), "importe": ("integer", "Importe concedido, en euros; en préstamos y avales, la cantidad prestada o avalada"),
                "concesiones": ("integer", "Subvenciones"), "entidades": ("integer", "Entidades distintas"),
            }),
            "datos/subvenciones/registro-por-organismo.csv": ("Cuánto tarda cada organismo en registrar sus subvenciones de 2024", {
                **LEVEL_OF, "concesiones": ("integer", "Subvenciones a entidades concedidas en 2024"), "tarde": ("integer", "De ellas, las registradas fuera del plazo legal"), "porcentaje_tarde": ("number", "Porcentaje fuera de plazo"),
                "ayuda": ("integer", "Ayuda concedida, en euros"), "ayuda_tarde": ("integer", "Ayuda registrada fuera de plazo, en euros"), "dias_mediana": ("integer", "Días entre la concesión y el registro: la mitad tardó más"), "mas_de_un_ano": ("integer", "Subvenciones que tardaron más de 365 días"),
            }),
            "datos/subvenciones/ayuntamientos.csv": ("Lo que gasta en ayudas cada ayuntamiento y lo que registra", {
                **TOWN, "habitantes_2024": ("integer", "Población a 1 de enero de 2024 (INE)"), "gasto_ayudas_2024": ("integer", "Obligaciones de 2024 en transferencias a familias y entidades sin ánimo de lucro (artículos 48 y 78), en euros; vacío si no entregó sus cuentas"),
                "gasto_ayudas_empresas_2024": ("integer", "Obligaciones de 2024 en transferencias a empresas privadas (artículos 47 y 77), en euros"), "gasto_total_2024": ("integer", "Todo el gasto de 2024, en euros"),
                "convocatorias_desde_2022": ("integer", "Convocatorias registradas por el ayuntamiento y sus organismos desde el 1 de enero de 2022"), "convocatorias_en_total": ("integer", "Las registradas desde que existe la base"), "ultima_convocatoria": ("date", "Día en que registró la última"),
                "concesiones_localizadas_2024": ("integer", "Subvenciones a entidades en 2024 cuya convocatoria se ha podido unir al ayuntamiento"), "ayuda_concedida_2024": ("integer", "Lo que suman, en euros"), "concesiones_tarde_2024": ("integer", "De ellas, las registradas fuera de plazo"),
                "dias_mediana_registro": ("integer", "Días entre la concesión y el registro: la mitad tardó más"), "ayudas_recibidas_2024": ("integer", "Subvenciones que recibió el ayuntamiento"), "importe_recibido_2024": ("integer", "Lo que suman, en euros"),
            }),
            "datos/subvenciones/sindicatos-y-patronales.csv": ("Subvenciones a cada entidad de los sindicatos, las patronales y las organizaciones de autónomos y agrarias", {
                "organizacion": ("string", "Organización a la que pertenece la entidad"), "nif": ("string", "NIF de la entidad"), "entidad": ("string", "Nombre de la entidad"), "ano": ("integer", "Año de la concesión"), "ayuda": ("integer", "Ayuda concedida ese año, en euros"),
                "por_que_se_suma": ("string", "Si lleva el nombre de la organización o está en la lista de miembros que ella publica"),
            }),
            "datos/subvenciones/control-igae.csv": ("Controles de subvenciones que termina cada año la Intervención del Estado", {
                "ano": ("integer", "Año de la memoria"), "controles_terminados": ("integer", "Controles terminados"), "piden_reintegro": ("integer", "De ellos, los que proponen que se devuelva dinero"),
                "porcentaje_de_la_ayuda_controlada": ("number", "Parte de la ayuda controlada que se propone devolver, en %"),
            }),
        },
        "sources": [
            ("Base de Datos Nacional de Subvenciones, Intervención General de la Administración del Estado", "https://www.infosubvenciones.es/bdnstrans/GE/es/concesiones/consulta"),
            ("Inventario de entes del sector público, Ministerio de Hacienda", "https://www.pap.hacienda.gob.es/invente2/pagMenuPrincipalV2.aspx"),
            ("Liquidaciones de presupuestos de las entidades locales, Ministerio de Hacienda", "https://serviciostelematicosext.hacienda.gob.es/SGFAL/CONPREL"),
            ("Memorias anuales de la Intervención General de la Administración del Estado", "https://www.igae.pap.hacienda.gob.es/sitios/igae/es-ES/Paginas/Memorias.aspx"),
            ("Ley 38/2003, General de Subvenciones, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2003-20977"),
            ("Real Decreto 130/2019, de la Base de Datos Nacional de Subvenciones, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2019-4671"),
        ],
        "method": [
            "**Qué entra.** Todas las subvenciones a entidades concedidas en 2024 y, de las que tienen página propia, todas las concedidas desde 2022. Las ayudas a personas no están: la base retira sus nombres y aquí no se publica ninguno.",
            "**Público o privado.** Lo decide la letra del NIF y, en sociedades, fundaciones y consorcios, el inventario oficial de entes públicos. Los organismos internacionales y las entidades extranjeras forman un grupo propio.",
            "**Cómo se dio.** Lo declara cada convocatoria: comparando solicitudes («concurrencia competitiva»), abierta a quien cumpla los requisitos («concesión directa canónica») o sin convocatoria («concesión directa instrumental»). Se han consultado, una a una, las de más dinero y una muestra al azar de las pequeñas.",
            "**A un solo beneficiario.** En 2024, cuando solo una entidad recibió dinero con ese registro. En los demás años, cuando a ella le fue al menos el 90 % de su presupuesto.",
            "**Fuera de plazo.** Cuando se registra después del último día del mes siguiente al de la concesión, que es el límite del Real Decreto 130/2019.",
            "**Préstamos y avales.** Cuentan por la ayuda que suponen, que calcula la propia base, y no por el dinero prestado.",
            "**Dos cosas van aparte:** el pago anual a las plantas de energía renovable, que fija la ley, y las ventajas fiscales, que tienen su propio plazo de once meses.",
            "**Sindicatos, patronales y organizaciones agrarias.** Se suman las entidades que llevan su nombre y las que cada una incluye en la lista de miembros que publica. La tabla dice por qué está cada una.",
            "**Ayuntamientos.** Se unen por código INE lo que cada uno declara que gasta en ayudas y las convocatorias que constan a su nombre y al de sus organismos.",
            "**Personas.** Si el título de una convocatoria nombra a alguien, su nombre se sustituye por «[nombre]». Las comunidades de propietarios o de bienes y las sociedades civiles se cuentan, pero no se nombran: suelen llevar el nombre de sus dueños.",
        ],
        "limits": [
            "Es dinero concedido, no pagado. Una parte se devuelve o no llega a cobrarse.",
            "Que haya un solo beneficiario no prueba que se eligiera sin motivo: a veces la ley obliga a pagarle, o ganó antes otro concurso.",
            "El País Vasco no envía aún todos sus datos a la base nacional: sus cifras son un mínimo.",
            "Los grupos de empresas no se suman: cada NIF va por separado.",
            "Parte de lo que un ayuntamiento gasta en ayudas no son subvenciones que haya que registrar, y puede concederlas a través de otra entidad.",
            "La Intervención del Estado no ha revisado estos cálculos ni los respalda.",
        ],
    },
    {
        "id": "enmiendas", "page": "/lobbies/enmiendas-calcadas/", "title": "Enmiendas del Congreso y textos que firman partidos distintos",
        "summary": "Las enmiendas a las leyes que llegaron al Pleno desde octubre de 2022, con quién las firma, y las que llevan la misma explicación palabra por palabra que la de otro partido.",
        "temporal": "2022/2026", "updated": "2026-12-23",
        "keywords": ["enmiendas", "Congreso de los Diputados", "BOCG", "lobbies", "huella legislativa"],
        "files": {
            "datos/enmiendas/enmiendas.csv": ("Una fila por enmienda", {
                "ley": ("string", "Nombre corto de la ley"), "titulo_oficial": ("string", "Título en el boletín"), "legislatura": ("string", "14 o 15"), "boletin": ("string", "Número del BOCG: legislatura, serie y número"),
                "enmienda": ("integer", "Número de la enmienda en ese boletín"), "url": ("string", "Enlace a la página del boletín"), "firma": ("string", "Partido o partidos que la firman; vacío si el boletín solo dice Grupo Mixto o Plural"),
                "tipo": ("string", "adicion, modificacion, supresion o sustitucion, si consta"), "palabras_justificacion": ("integer", "Palabras de la explicación"), "texto_repetido": ("string", "Identificador del texto que comparte con otro partido; vacío si no comparte"),
                "votacion": ("string", "Identificador de la votación, si el Pleno la votó sola"),
            }),
            "datos/enmiendas/textos-repetidos.csv": ("Un texto por fila, con todas las enmiendas que lo llevan", {
                "texto": ("string", "Identificador del texto"), "ley": ("string", "Ley o leyes"), "partidos": ("string", "Partidos que lo firman"), "numero_de_partidos": ("integer", "Cuántos son"), "enmiendas": ("string", "Boletín, número y firma de cada enmienda"),
                "palabras": ("integer", "Palabras de la versión más larga"), "coincidencia_minima": ("number", "Parte de palabras iguales y en el mismo orden, de 0,9 a 1"), "misma_propuesta": ("boolean", "Si también coincide el cambio que se propone en la ley"),
                "justificacion": ("string", "Explicación tal como la publica el boletín, recortada a 220 palabras"), "url_primera": ("string", "Enlace a la primera enmienda"),
            }),
        },
        "sources": [("Boletín Oficial de las Cortes Generales, Congreso de los Diputados", "https://www.congreso.es/es/indice-de-publicaciones"), ("Votaciones del Pleno, datos abiertos del Congreso", "https://www.congreso.es/es/opendata/votaciones")],
        "method": [
            "Se lee el texto de cada boletín de enmiendas y se separan número, firma, cambio propuesto y explicación («justificación»).",
            "**Texto repetido:** dos explicaciones de partidos distintos con al menos el 90 % de las palabras iguales y en el mismo orden, y 15 palabras o más.",
            "Las enmiendas del Grupo Mixto y del Plural se asignan al partido del diputado que firma. Si no se lee el nombre, quedan sin partido y no cuentan como copia.",
            "**El autor a la vista** se buscó en todas las explicaciones y se leyó una a una; solo se publica la cita literal.",
        ],
        "limits": [
            "Están las leyes con enmiendas votadas en el Pleno desde octubre de 2022. Las que se cerraron en comisión no están.",
            "El texto tachado del boletín se pierde al leer el PDF, y algunas propuestas mezclan la redacción vieja y la nueva.",
            "Que dos partidos compartan un texto no dice quién lo escribió.",
        ],
    },
    {
        "id": "doble-vara", "page": "/doble-vara/", "title": "Mismo texto, distinto voto, y apoyo según quién firma",
        "summary": "Enmiendas idénticas que un partido no votó igual según quién las firmaba, y cuántas propuestas de cada partido apoya cada uno de los demás.",
        "temporal": "2022/2026", "updated": "2026-12-23",
        "keywords": ["votaciones", "Congreso de los Diputados", "partidos políticos", "coherencia de voto"],
        "files": {
            "datos/doble-vara/mismo-texto-distinto-voto.csv": ("Una fila por enmienda de cada caso", {
                "caso": ("string", "Identificador del caso"), "asunto": ("string", "De qué trata"), "ley": ("string", "Título de la ley"), "boletin": ("string", "Número del BOCG"), "enmienda": ("integer", "Número de la enmienda"), "url_enmienda": ("string", "Enlace a la página del boletín"),
                "firman": ("string", "Partidos que la firman"), "fecha_votacion": ("date", "Día de la votación en el Pleno"), "votacion": ("string", "Identificador de la votación"), "url_votacion": ("string", "Fichero oficial con el voto de cada diputado"),
                "resultado": ("string", "aprobada, rechazada o no se votó sola"), "si": ("integer", "Votos a favor"), "no": ("integer", "Votos en contra"), "abstenciones": ("integer", "Abstenciones"), "voto_*": ("string", f"Voto del partido: {VOTE_WORDS}"),
                "partidos_que_cambian": ("string", "Partidos que no votaron igual el mismo texto, o no apoyaron el que habían firmado"),
            }),
            "datos/doble-vara/apoyo-segun-quien-firma.csv": ("Votos de cada partido a las propuestas de los demás", {
                "partido_que_vota": ("string", "Partido que vota"), "partido_que_firma": ("string", "Partido que presenta la propuesta"),
                "propuestas": ("string", "todas, o en la dirección del partido que vota (clasificación automática, sin revisión humana)"), "votaciones": ("integer", "Votaciones con voto conocido"),
                "a_favor": ("integer", "Votaciones a favor"), "en_contra": ("integer", "Votaciones en contra"), "abstencion": ("integer", "Abstenciones"), "pct_a_favor": ("number", "Porcentaje a favor"),
            }),
            "datos/doble-vara/casos-descartados.csv": ("Parejas de textos casi iguales que no se publican como caso", {
                "enmiendas": ("string", "Boletín y número de cada una"), "motivo": ("string", "cambia, ya_estaba o sin_comprobar"), "explicacion": ("string", "Qué se vio al leerlas"),
            }),
        },
        "sources": [("Votaciones del Pleno, datos abiertos del Congreso", "https://www.congreso.es/es/opendata/votaciones"), ("Boletín Oficial de las Cortes Generales", "https://www.congreso.es/es/indice-de-publicaciones")],
        "method": [
            "**Mismo texto:** enmiendas de partidos distintos con el 97 % de las palabras iguales, sin contar la frase que las presenta, y al menos una votada sola en el Pleno.",
            "Cada pareja con votos distintos se lee en el boletín, incluido lo tachado. Se descarta si cambia algo que importa o si el texto ya estaba en el dictamen que se votaba.",
            "**Apoyo según quién firma:** mociones, proposiciones no de ley y admisiones a trámite con un solo partido firmante. Cada punto votado por separado cuenta uno.",
            "**En la dirección del partido:** se mide hacia dónde vota ese partido en cada asunto sin contar las propuestas de quien firma, y se dejan las que empujan hacia ahí. El asunto de cada votación lo puso una clasificación automática.",
        ],
        "limits": [
            "El Congreso no publica el motivo de un voto.", "La mayoría de las enmiendas se vota en bloque y no se puede comparar.",
            "Hasta mayo de 2023 no consta el voto propio de los partidos que compartían el Grupo Plural y el Mixto, ni el de Unidas Podemos.",
        ],
    },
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
]


def field_for(name: str, fields: dict) -> tuple[str, str] | None:
    if name in fields:
        return fields[name]
    return next((v for k, v in fields.items() if k.endswith("*") and name.startswith(k[:-1])), None)


def extra() -> list[dict]:
    """Entries that an ETL step writes itself, in the same shape."""
    found = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).parent / "data").glob("*-catalogo.json"))]
    return [{**d, "files": {k if k.startswith("datos/") else f"datos/{d['id']}/{k}": (v[0], v[1]) for k, v in d["files"].items()}} for d in found]


def published(ctx) -> list[dict]:
    """Datasets whose section is live and whose files are all on disk."""
    live = {s["href"].strip("/") for s in kit.SECTIONS if s["live"]}
    return [d for d in DATASETS + extra() if d["page"].strip("/").split("/")[0] in live and all(ctx.exists(f) for f in d["files"])]
