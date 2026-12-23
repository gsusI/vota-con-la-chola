"""Column dictionary of the open tables of /contratos-publicos/vetadas/, written to data/vetos-catalogo.json by vetos_build.py.

Same shape as catalog.DATASETS (ui/site/radar)."""
from __future__ import annotations

FIRM = {"empresa": ("string", "Nombre de la empresa o entidad. Si en los contratos usa el mismo, se escribe como allí"), "nif": ("string", "NIF; vacío si la lista no lo da y el nombre no lleva a una sola empresa")}
WON = {"adjudicaciones": ("integer", "Contratos ganados en concurso con el veto en vigor, desde enero de 2024"), "importe_eur": ("number", "Euros de esos contratos, sin IVA"),
       "menores": ("integer", "Contratos menores en ese tiempo, de los que llegan al archivo estatal"), "importe_menores_eur": ("number", "Euros de esos contratos menores, sin IVA")}


def entry(read: str, until: str, lists: dict[str, str], bank: str, papers: list[tuple[str, str]]) -> dict:
    return {
        "id": "vetadas", "page": "/contratos-publicos/vetadas/", "title": "Empresas con prohibición de contratar con la Administración",
        "summary": "Las prohibiciones de contratar en vigor que publican cinco comunidades autónomas, reunidas en una tabla, con el organismo, el motivo, las fechas y los contratos que ganó después cada empresa. Y las empresas con sede en España de la lista de vetadas del Banco Mundial.",
        "keywords": ["prohibición de contratar", "empresas vetadas", "contratos públicos", "ROLECE", "Banco Mundial", "licitadores"],
        "sources": [*[[f"Prohibiciones de contratar, {k}", u] for k, u in lists.items()], ["Empresas y personas vetadas, Banco Mundial", bank], *[list(p) for p in papers]],
        "method": [
            "**Qué entra.** Las empresas y entidades que estaban en las listas de Cataluña, Andalucía, Aragón, Comunitat Valenciana y País Vasco el día en que se leyeron, con la prohibición en vigor. Las personas solo se cuentan.",
            "**Qué empresa es.** Tres listas dan el NIF. En las de Cataluña y Andalucía se busca por el nombre exacto y solo se acepta si lleva a una única empresa en los contratos, las subvenciones y el registro de identificadores LEI. Si no, el NIF queda vacío.",
            "**Qué ganó después.** Los contratos públicos adjudicados desde el primer día de su primera prohibición en vigor, unidos por NIF. No entran los acuerdos marco ni lo ganado en unión temporal con otras empresas.",
            "**Dentro o fuera.** Un contrato está dentro del ámbito del veto si el organismo que lo adjudica es el que lo puso, o uno de los que la lista incluye. Si el veto es para un tipo de trabajo y no está claro que el contrato lo sea, se marca «dudoso».",
            "**El Banco Mundial.** Las filas de su lista con dirección en España. El motivo, el país y las fechas salen de los datos abiertos del Banco Interamericano de Desarrollo, que reúnen los vetos de cinco bancos de desarrollo. El NIF sale del nombre exacto y solo se pone si esa empresa gana contratos públicos aquí.",
        ],
        "limits": [
            "Contratar con una administración a la que el veto no alcanza es legal. Los vetos del Banco Mundial no tienen efecto en España.",
            "El Estado y doce comunidades no publican su lista. Que una empresa no esté aquí no quiere decir que no tenga prohibido contratar.",
            "Un contrato adjudicado después del veto puede venir de una oferta anterior: la ley mira el último día para presentar ofertas y el día de la firma.",
            f"Los contratos llegan hasta el {until}. Los menores de Cataluña, Andalucía, Madrid, Galicia, País Vasco, Navarra y La Rioja no están en el archivo estatal.",
            "Aragón publica el día de la decisión, no el de la entrada en vigor. Barakaldo no publica desde cuándo cuentan los tres años de la suya.",
        ],
        "temporal": f"2024-01-01/{until}", "updated": read,
        "files": {
            "datos/vetadas/vetadas.csv": ("Una fila por prohibición de contratar en vigor", {
                **FIRM, "nif_por": ("string", "De dónde sale el NIF: «lista» si lo da la propia lista, «nombre» si se ha encontrado por el nombre exacto"),
                "en_la_lista": ("string", "Nombre tal como está escrito en la lista"), "en_contratos": ("string", "Nombre que usa en los contratos públicos, si es distinto"),
                "lista": ("string", "Comunidad que publica la lista"), "organismo": ("string", "Quién la declaró, si la lista lo dice"), "ambito": ("string", "A quién alcanza, con las palabras de la lista"),
                "donde": ("string", "A quién alcanza, en castellano"), "alcance": ("string", "uno (un organismo), varios, comunidad, todo (todo el sector público) o actividad (todo el sector público para un tipo de trabajo)"),
                "causa": ("string", "Letra del artículo 71 de la Ley 9/2017 que cita la lista; vacío si no la dice"), "motivo": ("string", "Qué quiere decir esa letra"),
                "resolucion": ("date", "Día de la decisión, si la lista lo da"), "desde": ("date", "Primer día en vigor"), "hasta": ("date", "Último día en vigor; vacío si no se publica"),
                "adjudicaciones_despues": ("integer", "Contratos ganados en concurso desde su primera prohibición, fuera del ámbito del veto; vacío si no hay NIF"), "importe_despues_eur": ("number", "Euros de esos contratos, sin IVA"),
                "menores_despues": ("integer", "Contratos menores desde entonces, de los que llegan al archivo estatal"), "importe_menores_despues_eur": ("number", "Euros de esos contratos menores, sin IVA"),
                "fuente": ("string", "Dirección de la lista"),
            }),
            "datos/vetadas/contratos-despues.csv": ("Contratos ganados por cada empresa con algún veto en vigor", {
                "registro": ("string", "De qué veto se trata: «listas autonómicas» o «Banco Mundial»"), "nif": ("string", "NIF de la empresa"), "empresa": ("string", "Nombre de la empresa"),
                "veto_desde": ("date", "Primer día de su primer veto en vigor"), "fecha": ("date", "Día de la adjudicación"), "organismo": ("string", "Organismo que contrata"),
                "nif_organismo": ("string", "Su NIF; vacío si su plataforma autonómica no lo envía"), "nivel": ("string", "Estado, Autonómica, Local, Universidades u Otros"), "comunidad": ("string", "Comunidad autónoma del organismo"),
                "objeto": ("string", "Qué se contrata, recortado si es largo"), "importe_eur": ("number", "Importe adjudicado en euros, sin IVA"), "tipo": ("string", "«licitación» o «contrato menor»"),
                "dentro_del_ambito": ("string", "Si el veto alcanzaba a ese organismo: no, si o dudoso. En los del Banco Mundial, siempre no"), "enlace": ("string", "Expediente en la plataforma donde se publicó"),
            }),
            "datos/vetadas/banco-mundial.csv": ("Empresas con dirección en España de la lista del Banco Mundial", {
                **FIRM, "en_datos_bid": ("string", "Nombre en los datos abiertos del Banco Interamericano de Desarrollo; una fila puede nombrar dos empresas"),
                "motivos": ("string", "Práctica prohibida por la que se la vetó, según esos datos"), "pais": ("string", "País del proyecto donde ocurrió"), "decide": ("string", "Banco que puso el veto; los demás lo aplican"),
                "desde": ("date", "Primer día del veto"), "hasta": ("date", "Último día; vacío si no tiene fecha de fin"), **WON,
            }),
        },
    }
