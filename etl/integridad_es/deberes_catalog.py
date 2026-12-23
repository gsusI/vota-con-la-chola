"""What every open file under /datos/deberes/ and each of its columns means.

deberes_build.py takes the header of each CSV from here, so a column cannot be published without its description, and
writes the whole entry to ui/site/radar/data/deberes-catalogo.json in the shape of catalog.DATASETS (ui/site/radar).
Types: string, integer, number, date, boolean (written si/no).
"""
from __future__ import annotations

REGION = ("string", "Comunidad o ciudad autónoma; «España» es el total y «Ceuta y Melilla» aparecen juntas cuando la fuente las une")
MONTH = ("string", "Mes del dato (AAAA-MM)")

FILES: dict[str, tuple[str, dict[str, tuple[str, str]]]] = {
    "comunidades-por-deber.csv": ("Seis límites legales y el último dato de cada comunidad", {
        "comunidad": REGION, "deber": ("string", "dependencia, operaciones, facturas, presupuesto, gasto o temporalidad"),
        "valor": ("number", "Último dato oficial, en la unidad que dice que_mide"), "que_mide": ("string", "Qué mide el valor"),
        "limite": ("number", "Máximo legal en la misma unidad; el de dependencia es el de 180 días, vigente hasta el 11 de noviembre de 2026"),
        "fecha": ("string", "Mes, trimestre, año o día del dato")}),
    "dependencia-comunidades.csv": ("Dependencia: situación de cada comunidad en el último mes publicado", {
        "comunidad": REGION, "fecha": MONTH, "solicitudes": ("integer", "Solicitudes registradas y vivas"),
        "con_derecho": ("integer", "Personas con derecho reconocido a una prestación"), "con_prestacion": ("integer", "Personas con la prestación asignada"),
        "pendientes_de_grado": ("integer", "Personas sin valorar, según el IMSERSO (no todas las comunidades informan de todo)"),
        "pendientes_de_grado_6_meses_o_mas": ("integer", "De ellas, las que llevan seis meses o más por causas de la administración"),
        "pendientes_de_prestacion": ("integer", "Personas con derecho y sin prestación asignada"),
        "pendientes_de_prestacion_6_meses_o_mas": ("integer", "De ellas, las que llevan seis meses o más por causas de la administración"),
        "reconocida_sin_cobrar": ("integer", "Personas con la prestación asignada que todavía no la reciben"),
        "dias_hasta_el_grado": ("number", "Días de media de la solicitud a la valoración, en los doce meses anteriores"),
        "dias_del_grado_a_la_prestacion": ("number", "Días de media de la valoración a la prestación, en los doce meses anteriores"),
        "dias_hasta_la_prestacion": ("number", "Días de media de la solicitud a la prestación; no es la suma de los dos anteriores porque cada media cuenta a personas distintas"),
        "poblacion": ("integer", "Habitantes"), "poblacion_65_o_mas": ("integer", "Habitantes de 65 años o más"),
        "solicitudes_nuevas_del_mes": ("integer", "Altas de solicitudes respecto al mes anterior")}),
    "dependencia-pendientes.csv": ("Dependencia: personas en espera desde 2012, por trimestre", {
        "fecha": MONTH, "comunidad": REGION, "pendientes_de_grado": ("integer", "Personas sin valorar"),
        "pendientes_de_prestacion": ("integer", "Personas con derecho y sin prestación asignada"), "solicitudes": ("integer", "Solicitudes registradas y vivas")}),
    "dependencia-dias.csv": ("Dependencia: días de espera desde junio de 2023", {
        "fecha": MONTH, "comunidad": REGION, "dias_hasta_el_grado": ("number", "Días de media de la solicitud a la valoración"),
        "dias_del_grado_a_la_prestacion": ("number", "Días de media de la valoración a la prestación"), "dias_hasta_la_prestacion": ("number", "Días de media de la solicitud a la prestación"),
        "prestaciones_resueltas_en_12_meses": ("integer", "Primeras prestaciones resueltas en los doce meses anteriores")}),
    "dependencia-fallecidos.csv": ("Dependencia: personas que murieron mientras esperaban", {
        "comunidad": REGION, "anio": ("integer", "Año"), "hasta_mes": ("integer", "Último mes incluido (12 = año completo)"),
        "fallecidos_sin_valorar": ("integer", "Murieron antes de la valoración"), "fallecidos_con_derecho_sin_prestacion": ("integer", "Murieron con derecho reconocido y sin prestación asignada")}),
    "infracciones-espana.csv": ("Expedientes de infracción abiertos por la Comisión Europea contra España", {
        "expediente": ("string", "Número del procedimiento"), "asunto": ("string", "Título oficial, en inglés o francés: la Comisión no lo traduce"), "politica": ("string", "Área de la norma europea"),
        "tipo": ("string", "Motivo del expediente"), "fase": ("string", "Paso más avanzado al que ha llegado"), "abierto": ("date", "Primera decisión de la Comisión"),
        "ultimo_paso": ("date", "Última decisión"), "decision": ("string", "Última decisión, con su nombre oficial en inglés")}),
    "infracciones-paises.csv": ("Expedientes de infracción abiertos en los 27 países de la Unión", {
        "pais": ("string", "País"), "expedientes_abiertos": ("integer", "Expedientes activos"), "directivas_sin_transponer_a_tiempo": ("integer", "Los abiertos por no comunicar la ley que adapta una directiva"),
        "abiertos_hace_5_anios_o_mas": ("integer", "Expedientes con cinco años o más"), "ante_el_tribunal_o_con_sentencia": ("integer", "Los que han llegado al Tribunal de Justicia"),
        "sentencia_sin_cumplir": ("integer", "Los que están en el segundo procedimiento (artículo 260 del Tratado)"), "edad_media_en_anios": ("number", "Años de media desde la primera decisión"),
        "casos_con_multa_del_tribunal": ("integer", "Expedientes, abiertos o cerrados, con sanción económica del Tribunal")}),
    "infracciones-por-anio.csv": ("Expedientes de infracción por país y año desde 2005", {
        "anio": ("integer", "Año; el último llega hasta el día de la descarga"), "pais": ("string", "País"), "abiertos_a_fin_de_anio": ("integer", "Expedientes abiertos el 31 de diciembre"),
        "nuevos_en_el_anio": ("integer", "Expedientes abiertos durante el año")}),
    "multas-ue.csv": ("Multas del Tribunal de Justicia de la Unión Europea a España", {
        "asunto": ("string", "Número del asunto"), "motivo": ("string", "Qué se incumplió"), "sentencia": ("date", "Fecha de la sentencia que impone la multa"),
        "suma_a_tanto_alzado_eur": ("integer", "Suma fija, en euros"), "multa_periodica": ("string", "Multa por cada día o semestre de retraso"),
        "pagado_segun_documento_oficial_eur": ("number", "Total pagado que consta en un documento oficial; vacío si no lo hemos encontrado"), "nota": ("string", "Qué incluye lo pagado"),
        "fuente_sentencia": ("string", "Enlace a la sentencia o a su nota de prensa"), "fuente_pago": ("string", "Enlace al documento del pago")}),
    "fondos-europeos.csv": ("Fondos de recuperación que la Comisión Europea ha retenido o recortado a España", {
        "compromiso": ("string", "Qué no se cumplió, según la Comisión"), "numero_en_el_plan": ("string", "Hito u objetivo del plan de recuperación"), "pago": ("integer", "Solicitud de pago a la que corresponde"),
        "retenido_el": ("date", "Fecha en que se retuvo el dinero"), "retenido_eur": ("integer", "Cantidad retenida, en euros"), "resuelto_el": ("date", "Fecha de la decisión final; vacío si está pendiente"),
        "recortado_eur": ("integer", "Cantidad perdida de forma definitiva"), "liberado_eur": ("integer", "Cantidad que se acabó pagando"), "situacion": ("string", "recortado, recortado en parte, liberado o pendiente"),
        "enlace_retencion": ("string", "Decisión que retiene el dinero"), "enlace_resolucion": ("string", "Decisión que lo recorta o lo libera")}),
    "pago-a-proveedores.csv": ("Periodo medio de pago de cada administración, mes a mes desde abril de 2018", {
        "mes": MONTH, "administracion": ("string", "Administración central, Estado, Seguridad Social, conjunto de comunidades o cada comunidad"), "dias_de_pago": ("number", "Periodo medio de pago a proveedores, en días")}),
    "presupuestos-comunidades.csv": ("Ley de presupuestos de cada comunidad y año desde 2008", {
        "comunidad": REGION, "ejercicio": ("integer", "Año del presupuesto"), "dias_sin_presupuesto_nuevo": ("integer", "Días del año sin ley de presupuestos propia; el año en curso, hasta el día de la descarga"),
        "fecha_de_la_ley": ("date", "Fecha de la ley; vacío si no la hubo"), "ley": ("string", "Título de la ley"), "enlace": ("string", "Texto oficial")}),
    "presupuestos-estado.csv": ("Presupuestos Generales del Estado desde 1983", {
        "ejercicio": ("integer", "Año del presupuesto"), "situacion": ("string", "a_tiempo, tarde (aprobado con el año empezado) o prorrogado (todo el año)"),
        "dias_prorrogado": ("integer", "Días del año con los presupuestos anteriores"), "ley": ("string", "Ley de presupuestos"), "publicada": ("date", "Fecha de publicación"), "enlace": ("string", "Texto oficial")}),
    "presupuestos-proyectos.csv": ("Proyectos de presupuestos del Estado presentados fuera de plazo o nunca, desde 2012", {
        "ejercicio": ("integer", "Año del presupuesto"), "fecha_limite": ("date", "Último día para llevarlo al Congreso"), "presentado": ("date", "Fecha en que se presentó; vacío si no se presentó"), "dias_tarde": ("integer", "Días de retraso"),
        "situacion_en_la_fecha_limite": ("string", "Cortes disueltas o Gobierno en funciones ese día; vacío si no era el caso"), "resultado": ("string", "Qué pasó con el proyecto"), "enlace": ("string", "Documento oficial")}),
    "inversion-estatal.csv": ("Inversión del Estado y sus empresas prevista y ejecutada en cada comunidad", {
        "periodo": ("string", "Año; 2022-s1 es el primer semestre de 2022"), "comunidad": REGION,
        "inversion_inicial_eur": ("integer", "Inversión prevista en el presupuesto inicial; vacío en los años con presupuesto prorrogado, sin reparto por comunidad"),
        "inversion_ejecutada_eur": ("integer", "Inversión realizada"), "alta_velocidad_inicial_eur": ("integer", "Parte de la inversión inicial que correspondía a Adif Alta Velocidad"),
        "alta_velocidad_ejecutada_eur": ("integer", "Parte de la inversión realizada por Adif Alta Velocidad"), "poblacion": ("integer", "Habitantes a 1 de enero")}),
    "transparencia-cumplimiento.csv": ("Cumplimiento de las resoluciones del Consejo de Transparencia", {
        "ambito": ("string", "estatal, o autonómico y local"), "organismo": ("string", "total, ministerio o territorio (el territorio consta desde 2024)"), "anio_de_la_resolucion": ("integer", "Año de la resolución"),
        "cumplida": ("integer", "Resoluciones cumplidas"), "no_consta_cumplimiento": ("integer", "Resoluciones sin prueba de que se entregara la información"), "en_los_tribunales": ("integer", "Resoluciones recurridas ante un juez")}),
    "transparencia-silencio.csv": ("Reclamaciones de transparencia por falta de respuesta", {
        "ambito": ("string", "estatal, o autonómico y local"), "anio": ("integer", "Año de la resolución"), "reclamaciones_por_silencio": ("integer", "Reclamaciones porque la administración no contestó"),
        "reclamaciones_con_motivo_anotado": ("integer", "Reclamaciones en las que consta el motivo (denominador del porcentaje)"), "resoluciones": ("integer", "Todas las resoluciones del año"),
        "resueltas_a_favor_total_o_en_parte": ("integer", "Las que dieron la razón a quien reclamaba, del todo o en parte")}),
    "operaciones-180-dias.csv": ("Pacientes en espera de las cinco operaciones con plazo máximo", {
        "fecha": MONTH, "comunidad": REGION, "operacion": ("string", "cataratas, prótesis de cadera, prótesis de rodilla, válvulas del corazón o bypass coronario"),
        "pacientes_en_espera": ("integer", "Pacientes en lista de espera"), "porcentaje_mas_de_seis_meses": ("number", "Porcentaje que lleva más de seis meses")}),
    "temporalidad-empleo-publico.csv": ("Empleados públicos temporales, por trimestre desde 2002", {
        "trimestre": ("string", "Año y trimestre (AAAATn)"), "comunidad": REGION, "porcentaje_temporales": ("number", "Porcentaje de asalariados del sector público con contrato temporal")}),
    "organos-renovacion.csv": ("Mandatos y relevos de cinco órganos del Estado", {
        "organo": ("string", "Órgano, o la parte que elige cada institución"), "inicio": ("date", "Inicio del mandato"), "fin_del_mandato": ("date", "Día en que vencía"),
        "renovado": ("date", "Día del relevo; vacío si no lo ha habido"), "dias_de_retraso": ("integer", "Días entre el vencimiento y el relevo, o hasta el día de la descarga"),
        "sigue_caducado": ("boolean", "Si hoy sigue vencido y sin relevo"), "enlace": ("string", "Nombramiento o resolución en el Boletín Oficial del Estado")}),
    "regla-de-gasto-2025.csv": ("Regla de gasto de 2025, por comunidad", {
        "comunidad": REGION, "gasto_computable_2024_millones": ("integer", "Gasto que cuenta para la regla en 2024, en millones de euros"),
        "gasto_computable_2025_millones": ("integer", "Gasto que cuenta para la regla en 2025, en millones de euros"), "aumento_porcentaje": ("number", "Aumento, en porcentaje"),
        "limite_porcentaje": ("number", "Aumento máximo permitido en 2025")}),
    "fuentes.csv": ("Los archivos oficiales de los que sale todo, con su huella", {
        "archivo": ("string", "Nombre con el que lo guardamos"), "direccion": ("string", "Dirección oficial de descarga"), "sha256": ("string", "Huella digital del archivo"),
        "bytes": ("integer", "Tamaño"), "descargado": ("string", "Día y hora de la descarga (UTC)")}),
}

ENTRY = {
    "id": "deberes", "page": "/deberes-incumplidos/", "title": "Deberes incumplidos: plazos y límites legales del Estado y las comunidades",
    "summary": "Dependencia, operaciones, pago a proveedores, presupuestos, infracciones europeas, inversión, transparencia, empleo temporal y órganos sin renovar.",
    "keywords": ["dependencia", "infracciones europeas", "presupuestos prorrogados", "periodo medio de pago", "transparencia", "comunidades autónomas"],
    "sources": [
        ("Estadística mensual del sistema de dependencia, IMSERSO", "https://imserso.es/-/2026-3"),
        ("Buscador de infracciones, Comisión Europea", "https://ec.europa.eu/implementing-eu-law/search-infringement-decisions/"),
        ("Periodo medio de pago, Ministerio de Hacienda", "https://www.hacienda.gob.es/es-ES/CDI/Paginas/PeriodoMedioPago/PeriodoMedioPago.aspx"),
        ("Índice de legislación autonómica y leyes del Estado, BOE", "https://www.boe.es/eli/"),
        ("Distribución territorial de la inversión del Estado, IGAE", "https://www.igae.pap.hacienda.gob.es/sitios/igae/es-ES/Contabilidad/ContabilidadPublica/CPE/EjecucionPresupuestaria/Paginas/isdistribucioninversion2021.aspx"),
        ("Resoluciones y su cumplimiento, Consejo de Transparencia y Buen Gobierno", "https://www.consejodetransparencia.es/"),
        ("Listas de espera por comunidades, Ministerio de Sanidad", "https://www.sanidad.gob.es/estadEstudios/estadisticas/inforRecopilaciones/docs/Datos_ccaa_jun2026_.pdf"),
        ("Encuesta de Población Activa, tabla 65330, INE", "https://www.ine.es/jaxiT3/Tabla.htm?t=65330"),
    ],
    "method": [
        "Solo entran deberes con un plazo o un límite escrito en una norma y con un dato oficial que lo mida. **No hay una nota global**: cada límite tiene su unidad.",
        "**Cada archivo oficial se comprueba al leerlo**: las comunidades tienen que sumar el total que publica la fuente y las frases de las leyes que citamos tienen que seguir en el texto vigente.",
        "**Los días de espera de la dependencia** son las medias de doce meses del IMSERSO. Usamos los días para comparar, y no el número de personas en lista, porque no todas las comunidades informan de todo lo que tienen en trámite.",
        "**Los expedientes europeos por año** se han reconstruido con las fechas de apertura y archivo de cada caso.",
        "**Los presupuestos de cada comunidad** se fechan por su ley en el índice del Boletín Oficial del Estado. Que falte una ley se comprueba con los huecos de la numeración.",
    ],
    "limits": [
        "Pasar de un límite es un hecho medible; de quién es la culpa no lo dice ningún archivo.",
        "La temporalidad es la de todos los contratos públicos de la encuesta del INE. La ley mira las plazas estructurales, una medida más estrecha.",
        "En las operaciones, parte de quienes pasan de seis meses puede haber perdido la garantía por rechazar otro centro.",
        "El reparto por comunidades de la inversión del Estado acaba en junio de 2022: después no hay archivos públicos.",
    ],
}
