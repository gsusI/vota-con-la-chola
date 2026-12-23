"""Column dictionary of the open tables of /empresas/, written to data/empresas-catalogo.json by empresas_build.py.

Same shape as catalog.DATASETS (ui/site/radar)."""
from __future__ import annotations

PLACSP = "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"
KEY = {"clave": ("string", "Identificador del grupo: el de su página, el código LEI de su matriz o, si la empresa va sola, su NIF")}
WON = {"adjudicaciones": ("integer", "Contratos y lotes adjudicados desde enero de 2024, sin contar acuerdos marco ni uniones temporales con otras empresas"), "importe_adjudicado_eur": ("number", "Euros de esos contratos, sin IVA")}
MINOR = {"contratos_menores": ("integer", "Contratos menores desde 2023, de los que llegan al archivo estatal"), "contratos_menores_eur": ("number", "Euros de esos contratos menores, sin IVA")}
AID = {"subvenciones_eur": ("number", "Euros de las subvenciones concedidas desde 2022, según la Base de Datos Nacional de Subvenciones")}


def entry(d: dict) -> dict:
    day = d["read"]
    return {
        "id": "empresas", "page": "/empresas/", "title": "Grupos de empresas y registros públicos: contratos, subvenciones, lobbies, permisos, multas y vetos",
        "summary": f"Qué consta de cada grupo de empresas en los registros públicos: contratos, subvenciones, reuniones de lobby en Cataluña, la Comunitat Valenciana, la ciudad de Madrid y la Unión Europea, permisos a ex altos cargos, multas por cárteles y prohibiciones de contratar. Con las empresas de cada grupo y sus uniones temporales.",
        "keywords": ["grupos de empresas", "contratos públicos", "lobby", "subvenciones", "UTE", "puertas giratorias", "cárteles", "matriz y filiales"],
        "sources": [
            ["Datos abiertos de licitaciones y contratos, Ministerio de Hacienda", PLACSP],
            ["Registro mundial de identificadores de entidad jurídica (LEI), GLEIF", "https://www.gleif.org/es/lei-data/gleif-golden-copy/download-the-golden-copy"],
            ["Informes financieros anuales, Comisión Nacional del Mercado de Valores", "https://www.cnmv.es/portal/consultas/busqueda?id=25"],
            ["Sociedades controladas por el grupo Vinci (PDF)", "https://www.vinci.com/sites/default/files/medias/file/2026/06/vinci-full-list-controlled-companies-2026-en.pdf"],
            ["Cuentas consolidadas de Ferrovial (PDF)", "https://static-iai.ferrovial.com/wp-content/uploads/sites/14/2026/05/14093919/estados-financieros-consolidados.pdf"],
            ["Registro de transparencia de la Unión Europea", "https://transparency-register.europa.eu/"],
            ["Agenda pública y contratos de la Generalitat de Catalunya", "https://analisi.transparenciacatalunya.cat/"],
            ["Participaciones de la SEPI", "https://www.sepi.es/es/sectores/empresas"],
        ],
        "method": [
            "**Qué empresa es de qué grupo.** Tres pruebas: la nombran las cuentas del grupo, ella misma declara su matriz en el registro mundial de identificadores (LEI) o lleva la marca del grupo en su nombre oficial y no declara otra matriz. En España no hay un registro abierto que diga de quién es cada empresa.",
            "**Las demás.** Una empresa que no está en ningún grupo de la lista va con la matriz última que declara en el registro LEI o, si no declara ninguna, sola.",
            "**Uniones temporales.** Una UTE solo cuenta como del grupo si todas sus empresas lo son. Las demás van aparte, con la parte del grupo cuando sus cuentas la dicen. El dato oficial no publica el reparto.",
            "**Registros de lobby.** Se busca la empresa por su NIF o, si el registro no lo da, por el nombre exacto. En el de la Unión Europea, la ficha es la de la matriz y cuenta para todo el grupo.",
            f"**Comparación de iguales.** Cada contrato de un grupo registrado se compara con los del mismo organismo, tipo, clase de producto (cuatro cifras del CPV) y tramo de importe que ganaron las demás empresas. El margen sale de repetir la cuenta 400 veces sorteando grupos enteros.",
            "**Reuniones y contratos en Cataluña.** Se cruzan la agenda de altos cargos y el registro de contratos de la Generalitat, departamento por departamento, un año antes y un año después de cada adjudicación.",
        ],
        "limits": [
            "Figurar en varios registros no quiere decir que una cosa lleve a la otra.",
            "La Administración del Estado no tiene registro de lobbies y la mayoría de las comunidades tampoco. No estar en uno no quiere decir no haber hecho lobby.",
            "La pertenencia a un grupo es la de hoy. Lo que una empresa ganó o la multa que recibió antes de cambiar de dueño cuenta en el grupo actual.",
            "Una empresa que cambió de dueño puede conservar la marca en su nombre.",
            f"Los contratos llegan hasta el {d['last']}. Los menores de Cataluña, Andalucía, Madrid, Galicia, País Vasco, Navarra y La Rioja no están en el archivo estatal.",
        ],
        "temporal": f"2022-01-01/{d['last']}", "updated": day,
        "files": {
            "datos/empresas/grupos.csv": ("Una fila por grupo o empresa que está en algún registro de lobby, sanción, permiso o veto, o que ha ganado cinco millones de euros o más", {
                **KEY, "grupo_o_empresa": ("string", "Nombre del grupo o de la empresa"), "empresas_con_registros": ("integer", "Empresas del grupo con algún dato en estos registros"), **WON,
                "sin_publicidad_eur": ("number", "Parte de ese importe adjudicada por negociado sin publicidad"),
                "uniones_temporales": ("integer", "Contratos ganados en unión temporal con otras empresas, de las que se sabe que incluyen a este grupo"), "uniones_temporales_eur": ("number", "Euros de esos contratos, enteros: no es lo que cobra el grupo"),
                **MINOR, **AID, "lobby_cataluna": ("string", "Si aparece en el registro o en la agenda de la Generalitat de Catalunya: si o no"), "reuniones_generalitat": ("integer", "Reuniones con altos cargos de la Generalitat en su agenda pública"),
                "lobby_comunitat_valenciana": ("string", "Si aparece en el registro de grupos de interés de la Comunitat Valenciana: si o no"), "lobby_madrid_ciudad": ("string", "Si aparece en el del Ayuntamiento de Madrid: si o no"),
                "lobby_union_europea": ("string", "Si está en el Registro de transparencia de la Unión Europea: si o no"), "reuniones_comision_europea": ("integer", "Reuniones publicadas con comisarios, gabinetes y directores generales de la Comisión Europea"),
                "registro_ue": ("string", "Números de sus fichas en ese registro"), "permisos_a_ex_altos_cargos": ("integer", "Autorizaciones de la Oficina de Conflictos de Intereses para trabajar en el grupo tras dejar el cargo"),
                "multas_cnmc": ("integer", "Multas por cárteles o pactos en contratos públicos puestas a empresas del grupo, sin las anuladas"), "multas_cnmc_eur": ("number", "Suma de esas multas al ponerse; algunas se han rebajado después"),
                "prohibiciones": ("integer", "Prohibiciones de contratar en vigor en cinco comunidades o en la lista del Banco Mundial"), "ficha": ("string", "Página del grupo en este sitio, si la tiene"),
            }),
            "datos/empresas/empresas.csv": ("Qué empresas forman cada grupo y qué ha ganado cada una", {
                "nif": ("string", "NIF de la empresa"), "empresa": ("string", "Nombre de la empresa"), **KEY, "grupo": ("string", "Nombre del grupo"),
                "por_que": ("string", "Por qué se cuenta en el grupo: cuentas (la nombran las cuentas del grupo), matriz (la declara en el registro LEI), marca (la lleva en su nombre), venta (comprada en una fecha conocida) o ute (unión temporal de empresas del grupo)"),
                **WON, **MINOR, **AID,
            }),
            "datos/empresas/uniones.csv": ("Uniones temporales con contratos en las que está cada grupo", {
                **KEY, "grupo": ("string", "Nombre del grupo"), "union": ("string", "Nombre de la unión en el dato oficial"), "nif_union": ("string", "Su NIF; vacío si se publicó con el de una de sus empresas o sin ninguno"),
                "adjudicaciones": ("integer", "Contratos y lotes adjudicados desde enero de 2024"), "importe_adjudicado_eur": ("number", "Euros de esos contratos para toda la unión, sin IVA"),
                "parte_del_grupo_pct": ("number", "Porcentaje del grupo en la unión según sus cuentas de 2025; vacío si no se conoce"), "como_consta": ("string", "Cómo se sabe que el grupo está en la unión"), "otros_grupos": ("string", "Otros grupos de la lista que están en ella"),
                "mayor_contrato": ("string", "Objeto del contrato más caro"), "organismo": ("string", "Organismo que lo adjudicó"), "ultima_adjudicacion": ("date", "Día de la última adjudicación"), "enlace": ("string", "Expediente del contrato más caro"),
            }),
            "datos/empresas/comparacion.csv": ("Contratos de los grupos registrados como lobby, multados o destino de ex altos cargos, comparados con los demás", {
                "empresas": ("string", "Qué empresas se comparan con el resto"), "resultado": ("string", "Qué se mide: un solo candidato, negociado sin publicidad o rebaja sobre el máximo anunciado"), "comparacion": ("string", "Qué tienen igual los contratos que se comparan"),
                "adjudicaciones": ("integer", "Adjudicaciones a esas empresas"), "comparables": ("integer", "Las que tienen otra igual ganada por el resto"), "sin_igualar": ("number", "Media de esas empresas, de 0 a 1"), "resto_sin_igualar": ("number", "Media del resto, de 0 a 1"),
                "igual_compra": ("number", "Media de esas empresas en los contratos comparables"), "resto_igual_compra": ("number", "Media del resto en contratos iguales"), "diferencia": ("number", "La resta de las dos anteriores"),
                "margen_desde": ("number", "Extremo inferior del margen del 95 %"), "margen_hasta": ("number", "Extremo superior del margen del 95 %"),
            }),
            "datos/empresas/reuniones-y-contratos.csv": ("Contratos de cada departamento de la Generalitat y reuniones con las empresas que los ganaron", {
                "departamento": ("string", "Área de gobierno"), "adjudicaciones": ("integer", "Contratos adjudicados entre enero de 2024 y noviembre de 2025"), "importe_eur": ("number", "Euros de esos contratos, sin IVA"),
                "con_reunion_en_el_ano_anterior_eur": ("number", "Euros que fueron a grupos con una reunión en ese departamento durante el año anterior a la adjudicación"), "con_reunion_en_el_ano_siguiente_eur": ("number", "Euros que fueron a grupos con una reunión en el año siguiente"),
                "empresas": ("integer", "Grupos y empresas con contratos"), "empresas_con_reunion_anterior": ("integer", "Los que se habían reunido antes"),
            }),
        },
    }
