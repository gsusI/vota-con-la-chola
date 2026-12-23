"""Column dictionary of the open tables about defence loans, written to data/defensa-catalogo.json by defensa_build.py.

Same shape as catalog.DATASETS (ui/site/radar)."""
from __future__ import annotations

ID = {"id": ("string", "Identificador del programa en estas tablas"), "programa": ("string", "Nombre corto del programa, con las siglas oficiales")}


def entry(d: dict) -> dict:
    first, last = min(r["decree"][1] for r in d["loans"]), d["read"]
    return {
        "id": "defensa", "page": "/contratos-publicos/defensa/", "title": "Préstamos sin intereses del Estado para programas de armamento y satélites militares",
        "summary": "Cada préstamo al 0 % que el Ministerio de Industria ha concedido desde 2019 a las empresas que fabrican armamento y satélites militares: quién lo recibe, para qué, cuándo se entrega y cuándo se devuelve, el real decreto, la orden firmada y el contrato con Defensa.",
        "keywords": ["préstamos", "defensa", "armamento", "programas especiales de modernización", "Indra", "Navantia", "Airbus", "gasto militar"],
        "sources": [
            ["Boletín Oficial del Estado, reales decretos de concesión directa", "https://www.boe.es/buscar/boe.php"],
            ["Base de Datos Nacional de Subvenciones, convocatorias y órdenes de concesión", "https://www.infosubvenciones.es/bdnstrans/GE/es/convocatorias"],
            ["Datos abiertos de licitaciones y contratos, Ministerio de Hacienda", "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"],
            ["Tesoro Público, coste medio de las nuevas emisiones, nota del 21 de diciembre de 2026", "https://www.lamoncloa.gob.es/serviciosdeprensa/notasprensa/economia-comercio-empresa/Paginas/2026/211226-tesoro-demanda-estrategia.aspx"],
        ],
        "method": [
            "**Qué préstamos hay.** Todos los reales decretos con préstamos o anticipos reembolsables de concesión directa que da el buscador del BOE por su título, menos los de aviones civiles. Se cuentan los concedidos a interés cero desde 2019.",
            "**Comprobaciones.** El importe de cada préstamo coincide en el real decreto y, si la hay, en la ficha de la base de subvenciones. Las entregas y las devoluciones de cada orden firmada suman el préstamo.",
            "**Contrato.** Se busca por su número de expediente en la oficina de compras de armamento del Ministerio de Defensa y tiene que haberlo ganado la misma empresa o unión.",
            "**Calendario.** El de la orden firmada, con su último cambio publicado. En los préstamos anteriores a 2025, el del real decreto.",
            "**Intereses estimados.** Es una estimación propia: los euros prestados, por los años que están fuera, por el coste medio de la deuda que emitió el Estado ese año (2,70 % en 2025 y 3,05 % en 2026), sin interés compuesto.",
        ],
        "limits": [
            "El precio del contrato puede tener ya en cuenta que la empresa cobra por adelantado y sin intereses. Los documentos no lo dicen.",
            "En las uniones de empresas el préstamo va entero a la unión: los documentos no dicen cuánto toca a cada una.",
            f"Hay {d['total']['no_back']} préstamos de 2026 sin calendario de devolución publicado.",
            "Los nuevos calendarios de devolución del dron europeo y del helicóptero Tigre no están publicados: la tabla lleva los de 2022.",
        ],
        "temporal": f"{first}/{last}", "updated": last,
        "files": {
            "datos/defensa/prestamos.csv": ("Una fila por préstamo sin intereses concedido desde 2019", {
                **ID, "para_que": ("string", "Qué paga, según el anexo del real decreto"), "beneficiario": ("string", "Empresa, unión temporal o consorcio que recibe el préstamo"), "nif": ("string", "Su NIF; vacío si aún no se conoce"),
                "union_o_consorcio": ("string", "Si lo recibe una unión temporal o un consorcio de varias empresas: si o no"), "miembros": ("string", "Empresas de la unión o del consorcio"), "importe_eur": ("number", "Euros del préstamo"), "interes_pct": ("integer", "Tipo de interés en porcentaje"),
                "real_decreto": ("string", "Número del real decreto que lo concede"), "fecha_real_decreto": ("date", "Día del real decreto"), "publicado_boe": ("date", "Día en que salió en el BOE"), "fecha_orden": ("date", "Día en que se firmó la orden de concesión; vacío si no está publicada"),
                "primera_entrega": ("integer", "Primer año en que el Estado entrega dinero"), "ultima_entrega": ("integer", "Último año"), "primera_devolucion": ("integer", "Primer año en que la empresa devuelve dinero; vacío si el calendario no está publicado"), "ultima_devolucion": ("integer", "Último año"),
                "anos_medios_prestado": ("number", "Años que pasa prestado cada euro, de media"), "intereses_estimados_eur": ("integer", "Estimación propia de los intereses que paga el Estado por ese dinero; solo los préstamos desde 2025 con calendario"),
                "convocatoria_bdns": ("string", "Código de su ficha en la Base de Datos Nacional de Subvenciones; vacío si no la tiene"), "concesiones_en_bdns": ("integer", "Concesiones que muestra esa ficha el día de la lectura"),
                "expediente_contrato": ("string", "Número de expediente del contrato con el Ministerio de Defensa; vacío si no se ha encontrado"), "importe_contrato_eur": ("number", "Euros adjudicados, sin IVA"), "fecha_adjudicacion": ("date", "Día de la adjudicación"), "ofertas": ("integer", "Ofertas recibidas"),
                "sin_publicidad": ("string", "Si se adjudicó por negociado sin publicidad: si o no"), "enlace_real_decreto": ("string", "Real decreto en el BOE"), "enlace_orden": ("string", "Orden de concesión firmada, en PDF"), "enlace_bdns": ("string", "Ficha en la base de subvenciones"), "enlace_contrato": ("string", "Expediente del contrato"),
            }),
            "datos/defensa/calendario.csv": ("Lo que el Estado entrega y lo que las empresas devuelven, por préstamo y año", {
                **ID, "ano": ("integer", "Año"), "entrega_eur": ("number", "Euros que entrega el Estado"), "devolucion_eur": ("number", "Euros que devuelve la empresa; vacío si el calendario no está publicado"),
            }),
            "datos/defensa/contratos-defensa.csv": ("Contratos adjudicados cada año por el Ministerio de Defensa y sus organismos", {
                "ano": ("integer", "Año de la adjudicación"), "adjudicaciones": ("integer", "Contratos y lotes adjudicados, sin contar acuerdos marco"), "importe_eur": ("integer", "Euros adjudicados, sin IVA"),
                "sin_publicidad_eur": ("integer", "Parte adjudicada por negociado sin publicidad"), "una_sola_oferta_eur": ("integer", "Parte adjudicada con una sola oferta, sea cual sea el procedimiento"),
            }),
        },
    }
