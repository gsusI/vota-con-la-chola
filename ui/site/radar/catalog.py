"""Data dictionary of the open files under /datos/: what each one is, every column, its sources and its limits.

One place feeds three outputs: the /datos/ page, the method page and /datos/datapackage.json (Frictionless Data
Package). tests/test_integridad_datos.py fails when a published CSV or one of its columns is not described here.
Column names may end in * to cover a family (deuda_* = deuda_2013 ... deuda_2025). Types: string, integer, number,
date, boolean (written si/no).
"""
from __future__ import annotations

LICENSE = {"name": "CC-BY-4.0", "path": "https://creativecommons.org/licenses/by/4.0/deed.es", "title": "Creative Commons Reconocimiento 4.0"}

TOWN = {
    "ine": ("string", "Código INE del municipio, 5 cifras (los ceros de la izquierda cuentan)"),
    "municipio": ("string", "Nombre oficial del municipio"),
    "provincia": ("string", "Provincia o ciudad autónoma"),
}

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
]


def field_for(name: str, fields: dict) -> tuple[str, str] | None:
    if name in fields:
        return fields[name]
    return next((v for k, v in fields.items() if k.endswith("*") and name.startswith(k[:-1])), None)


def published(ctx) -> list[dict]:
    """Datasets whose files are all on disk: a slice enters the catalogue when its data does."""
    return [d for d in DATASETS if all(ctx.exists(f) for f in d["files"])]
