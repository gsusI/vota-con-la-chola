"""Column dictionary of the open tables of party money (ui/site/public/datos/partidos/), written to data/partidos-catalogo.json by partidos_build.py."""
from __future__ import annotations

S, I, N, D, B = "string", "integer", "number", "date", "boolean"
PARTY = {"partido_id": (S, "Identificador corto del partido en estas tablas (pp, psoe, vox…); vacío si no se ha podido asignar"), "partido": (S, "Nombre corto del partido")}
LINK = (S, "Dirección del documento oficial")
PDF = {"informe": (I, "Número del informe del Tribunal de Cuentas"), "pagina_pdf": (I, "Página del PDF"), "enlace": (S, "Dirección del informe, abierta por esa página")}

FILES = {
    "estado-pagos.csv": ("Lo que paga el Ministerio del Interior a cada partido cada trimestre, para funcionamiento y para seguridad", {
        "periodo": (S, "Trimestre: 2026T3 es de julio a septiembre de 2026"), "ejercicio": (I, "Año al que corresponde el pago"), **PARTY, "concepto": (S, "ordinaria (gastos de funcionamiento) o seguridad"),
        "importe": (N, "Euros pagados"), "boe": (S, "Identificador del anuncio en el BOE"), "enlace": LINK}),
    "registro-subvenciones.csv": ("Cada ayuda de la categoría «partidos políticos» de la Base de Datos Nacional de Subvenciones, desde 2022", {
        "fecha": (D, "Fecha de concesión"), "nivel": (S, "estatal, autonómico, local u otros"), "administracion": (S, "Administración que la concede"), "organo": (S, "Órgano que la concede"), "beneficiario": (S, "Nombre que figura en el registro"),
        "nif": (S, "Número fiscal de la entidad"), "clase": (S, "partido, coalicion, otro (partido sin ficha en estas tablas), no_partido o sin_identificar"), **PARTY, "finalidad": (S, "funcionamiento, seguridad, elecciones, grupos u otros, según el título de la convocatoria"),
        "importe": (N, "Euros"), "convocatoria": (S, "Título de la convocatoria"), "numero_convocatoria": (S, "Número de la convocatoria en el registro"), "enlace": LINK}),
    "beneficiarios-y-partidos.csv": ("A qué partido corresponde cada beneficiario del registro y por qué regla", {
        "nif": (S, "Número fiscal de la entidad"), "beneficiario": (S, "Nombre más usado en el registro"), "clase": (S, "partido, coalicion, otro (partido sin ficha en estas tablas), no_partido o sin_identificar"), **PARTY,
        "regla": (S, "Por qué se asigna: número fiscal, nombre o clase de entidad"), "concesiones": (I, "Ayudas registradas"), "importe": (N, "Suma en euros")}),
    "votos-y-escanos.csv": ("Votos y diputados de las listas que sacaron escaño en el Congreso en noviembre de 2019 y julio de 2023", {
        "eleccion": (I, "Año de la elección"), "lista": (S, "Partido o coalición que se presentó"), "votos": (I, "Votos en toda España"), "escanos": (I, "Diputados"), "enlace": LINK}),
    "tribunal-ingresos.csv": ("Ingresos de cada partido y año según los informes del Tribunal de Cuentas, en euros", {
        **PARTY, "ejercicio": (I, "Año de las cuentas"), "estado": (N, "Ayudas del Estado para funcionamiento y seguridad"), "autonomicos": (N, "Ayudas de gobiernos autonómicos"), "cortes": (N, "Aportado por los grupos del Congreso y el Senado"),
        "asambleas": (N, "Aportado por los grupos de los parlamentos autonómicos"), "locales": (N, "Aportado por los grupos de ayuntamientos y diputaciones"), "otras": (N, "Otras ayudas públicas"), "electoral": (N, "Ayudas públicas por elecciones"),
        "publico": (N, "Suma del dinero público"), "cuotas": (N, "Cuotas de afiliados"), "cargos": (N, "Aportaciones de cargos públicos"), "donaciones": (N, "Donaciones"), "electorales_privados": (N, "Dinero privado para campañas"),
        "otros": (N, "Otros ingresos privados"), "privado": (N, "Suma del dinero privado"), "ingresos": (N, "Suma de todo"), "pct_publico": (N, "Dinero público de cada 100 euros de ingresos; vacío si no hubo ingresos"),
        "informe": (I, "Número del informe del Tribunal de Cuentas"), "enlace": LINK}),
    "tribunal-totales.csv": ("Suma de todos los partidos revisados cada año, en euros", {
        "ejercicio": (I, "Año de las cuentas"), "partidos": (I, "Partidos revisados ese año"), "publico_ordinario": (N, "Dinero público para funcionar"), "electoral": (N, "Ayudas públicas por elecciones"), "publico": (N, "Suma del dinero público"),
        "privado": (N, "Suma del dinero privado"), "publico_euros_2025": (N, "Dinero público en euros de 2025, con la inflación media anual del INE"), "publico_por_habitante": (N, "Euros públicos de ese año por habitante")}),
    "tribunal-deuda.csv": ("Lo que debía cada partido al acabar el año, en euros", {
        **PARTY, "ejercicio": (I, "Año de las cuentas"), "bancos": (N, "Deuda con entidades de crédito"), "terceros": (N, "Deuda con otros prestamistas; vacío si el informe no la da"), "total": (N, "Suma de lo que se conoce"),
        "pct_balance": (N, "Deuda de cada 100 euros del balance, según el informe"), "fuente": (S, "anexo (cuadro de deuda del informe) o balance (cuentas del partido, deuda bancaria)"), **PDF}),
    "tribunal-opiniones.csv": ("Opinión del Tribunal de Cuentas sobre las cuentas de cada partido y año", {
        **PARTY, "ejercicio": (I, "Año de las cuentas"), "opinion": (S, "favorable, con salvedades, desfavorable o sin opinión"), **PDF}),
    "tribunal-citas.csv": ("Frases literales del Tribunal de Cuentas con su informe y su página", {
        "lista": (S, "posibles infracciones de los informes de 2014 a 2022, resultados por partido del informe 1.711, o deudas con bancos sin pagar"), "partido": (S, "Partido o partidos a los que se refiere"), "ejercicios": (S, "Años de las cuentas"), "asunto": (S, "Artículo de la ley o tema"),
        "cita": (S, "Texto literal; […] marca lo que se ha quitado"), "informe": (I, "Número del informe"), "pagina_impresa": (I, "Página impresa en el informe"), "enlace": (S, "Dirección del informe, abierta por esa página")}),
    "tribunal-recuento.csv": ("En cuántos partidos vio el Tribunal de Cuentas cada incumplimiento, según las conclusiones de sus informes", {
        "asunto": (S, "Incumplimiento, en palabras sencillas"), "ejercicio": (S, "Año de las cuentas; 2018-2019 cuando el informe da un solo número para los dos"), "partidos": (I, "Partidos en los que lo vio"), "partidos_revisados": (I, "Partidos que revisó ese año"),
        "cita": (S, "Texto literal; […] marca lo que se ha quitado"), "informe": (I, "Número del informe"), "pagina_impresa": (I, "Página impresa en el informe"), "enlace": (S, "Dirección del informe, abierta por esa página")}),
    "sanciones.csv": ("Expedientes del Tribunal de Cuentas a partidos y candidaturas, por las cuentas anuales y por elecciones locales", {
        "lista": (S, "Lista oficial de la que sale"), "origen": (S, "Cuentas o elección que lo originó, como lo escribe la lista"), "partido": (S, "Partido o candidatura, como lo escribe la lista"), "nif": (S, "Número fiscal de la entidad, si la lista lo da"),
        "fecha": (D, "Fecha del acuerdo del Tribunal"), "infraccion": (S, "Infracción, como la escribe la lista"), "resultado": (S, "multa, sin sanción o no iniciado"), "norma": (S, "Artículos en que se basa la multa"),
        "importe_impreso": (S, "Importe tal como está impreso; puede haber varios"), "recurso": (S, "Si hubo recurso, como lo escribe la lista"), "resolucion_recurso": (S, "Resultado del recurso, como lo escribe la lista"),
        "anulada": (B, "si, cuando la lista dice que el recurso anuló la multa"), "pagina": (I, "Página del PDF"), "enlace": LINK}),
    "cuentas-presentadas.csv": ("Si cada partido inscrito ha presentado sus cuentas anuales, año a año, según la plataforma del Tribunal de Cuentas", {
        "formacion": (S, "Nombre en la plataforma"), "tipo": (S, "partido, coalición o federación"), "ejercicio": (I, "Año de las cuentas"), "estado": (S, "en plazo, fuera de plazo o no presentadas")}),
    "elecciones-2023-gastos.csv": ("Gastos de las elecciones generales de julio de 2023 que el Tribunal da por justificados y recorte que propone", {
        "nombre": (S, "Partido o coalición"), "ordinarios": (N, "Gasto ordinario de campaña justificado, en euros"), "envios": (N, "Gasto justificado de envío de propaganda, en euros"), "reduccion": (N, "Recorte de la ayuda que propone, en euros"), "enlace": LINK}),
    "pares-europeos.csv": ("Peso del dinero público en los partidos de cada país de la Unión Europea, según un estudio del Parlamento Europeo de 2021", {
        "pais": (S, "País"), "pct_ordinario": (I, "Dinero público de cada 100 euros de ingresos para funcionar; vacío si el estudio no lo da"), "pct_electoral": (I, "Dinero público de cada 100 euros de ingresos de campaña; vacío si el estudio no lo da"),
        "pct_conjunto": (I, "Dinero público de cada 100 euros de ingresos de las dos clases juntas; vacío si el estudio no lo da"), "euros_por_habitante": (N, "Ayuda pública al año por habitante, en euros; estimación del estudio"), "pagina_pdf": (I, "Página del PDF"), "enlace": LINK}),
    "fuentes.csv": ("Los archivos originales con los que se han hecho estas tablas", {
        "archivo": (S, "Nombre con el que se guarda"), "url": (S, "Dirección de la que se descargó"), "sha256": (S, "Huella del archivo, para comprobar que es el mismo"), "bytes": (I, "Tamaño"), "descargado": (D, "Día de la descarga")}),
}


def entry(day: str, sources: list[tuple[str, str]]) -> dict:
    return {
        "id": "partidos", "page": "/financiacion-partidos/", "title": "Dinero de los partidos políticos: ayudas, ingresos, deuda y Tribunal de Cuentas",
        "summary": "Pagos del Estado por trimestre, ayudas registradas, ingresos y deuda por partido y año, opinión del Tribunal de Cuentas, frases de sus informes, multas y cuentas presentadas.",
        "keywords": ["partidos políticos", "subvenciones", "Tribunal de Cuentas", "deuda", "financiación de partidos"], "sources": [list(s) for s in sources],
        "method": ["Los pagos del Estado salen de los anuncios trimestrales del BOE. **Aplicar la fórmula de la ley a los votos y los escaños de 2023 da lo mismo**, lista por lista, con menos de 1 euro de diferencia.",
                   "Cada beneficiario del registro se asigna a un partido por su número fiscal y, si no basta, por su nombre. **Lo que no está claro queda como sin_identificar**, y las coaliciones no se reparten.",
                   "Los ingresos y la deuda se leen de los cuadros de los informes del Tribunal de Cuentas y **tienen que sumar los totales que imprime el propio informe**.",
                   "Las frases se comprueban letra por letra contra el PDF cada vez que se rehacen los datos."],
        "limits": ["El registro de ayudas es un mínimo: la mayoría de ayuntamientos y parlamentos no registra lo que da a los grupos políticos.", "En 2023 el registro cuenta entera la ayuda estatal de antes y de después de las elecciones. Para el Estado hay que usar estado-pagos.csv.",
                   "Las últimas cuentas revisadas por el Tribunal son las de 2022.", "Cada partido decide qué dinero de sus grupos políticos integra en sus cuentas, y por eso los totales de dos partidos no son del todo comparables.",
                   "Un reparo o una posible infracción no es una condena: es lo que el Tribunal escribe en su informe.",
                   "La comparación europea son estimaciones de años distintos y deja fuera el dinero de los grupos políticos, así que no se puede poner al lado de los ingresos que publica el Tribunal de Cuentas."],
        "temporal": f"2014/{day}", "updated": day, "files": {f"datos/partidos/{f}": [text, {c: list(v) for c, v in cols.items()}] for f, (text, cols) in FILES.items()}}
