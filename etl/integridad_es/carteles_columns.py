"""Column dictionary of the open tables of /contratos-publicos/carteles/, written to data/carteles-catalogo.json by carteles_build.py.

Same shape as the entries of ui/site/radar/catalog.py, which reads it from there."""
from __future__ import annotations

S, I, N, D, B = "string", "integer", "number", "date", "boolean"
MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
CNMC = "https://www.cnmc.es/buscador?t=licitaciones&f%5B0%5D=type%3Aexpediente"
CASE = {"expediente": (S, "Número del expediente en la CNMC"), "caso": (S, "Nombre corto que damos al caso")}
DECIDED = {"fecha_decision": (D, "Día de la decisión que puso la multa")}
MOMENT = "año, mes (AAAA-MM) o día, con el detalle que da la decisión"
WON = "por las empresas con multa en pie, en euros sin IVA"

FILES = {
    "decisiones.csv": ("Las decisiones con multa por pactar contratos públicos: qué se pactó, qué dijeron los tribunales y qué han ganado después las empresas", {
        **CASE, **DECIDED,
        "desde": (S, f"Cuándo empezó el pacto según la decisión: {MOMENT}"), "hasta": (S, f"Cuándo acabó el pacto según la decisión: {MOMENT}"),
        "anos_duracion": (N, "Años entre las dos fechas; 0 si la decisión da un solo año"),
        "contratos": (S, "Si lo pactado eran contratos publicos, o publicos y privados"), "la_decision_lo_llama_cartel": (B, "Si la decisión usa la palabra «cártel» para lo que castiga"),
        "que_se_pacto": (S, "Resumen de lo que declara la decisión"), "organismos": (S, "Organismos públicos afectados que nombra la decisión"),
        "empresas_multadas": (I, "Empresas y asociaciones con multa en la decisión, con las exentas por delatar"), "multa_impuesta_eur": (N, "Suma de las multas de la decisión, en euros, también las anuladas después"),
        "confirmadas": (I, "Multas que un tribunal ha mantenido"), "rebajadas": (I, "Multas que siguen en pie con menos dinero"), "anuladas": (I, "Multas que un tribunal ha dejado sin efecto"),
        "devueltas": (I, "Multas cuya anulación revocó el Supremo; la Audiencia Nacional tiene que volver a decidir"), "sin_sentencia": (I, "Multas sin ninguna sentencia en la página del expediente, que no dice si hay recurso"),
        "no_se_puede_saber": (I, "Multas con sentencias en la página que no se pueden asignar a una empresa"), "exentas": (I, "Empresas que no pagan por haber delatado el pacto"),
        "ultima_sentencia": (D, "Día de la última sentencia sobre las multas; vacío si no hay"),
        "prohibicion_de_contratar": (S, "Qué hace la decisión con ella: fijada (dice alcance y duración), remitida (la deja en manos de Hacienda), mencionada o no consta"),
        "ganado_desde": (D, "Primer día que se cuenta: 1 de enero de 2024, o el de la decisión si es posterior"),
        "ganado_solas_eur": (N, f"Contratos de todo tipo ganados sin socios {WON}"), "ganado_solas_adjudicaciones": (I, "Número de esos contratos"),
        "ganado_en_ute_eur": (N, "Contratos de las uniones temporales cuyo nombre dice que están dentro, en euros; el importe entero de la unión"),
        "misma_actividad": (S, "Actividad con la que se compara, según el código de contrato (CPV) o el título"), "misma_actividad_eur": (N, f"Ganado sin socios en esa actividad {WON}"),
        "misma_actividad_ute_eur": (N, "Ganado en esa actividad por sus uniones temporales, en euros"), "total_actividad_eur": (N, "Todo lo que las administraciones adjudicaron en esa actividad en el mismo tiempo, en euros"),
        "ganadores_actividad": (I, "Empresas y uniones temporales distintas que ganaron algo en esa actividad"),
        "organismos_comparados": (S, "Organismos del pacto en los que se busca; vacío si la decisión no nombra unos pocos"), "organismos_eur": (N, "Contratos de todo tipo que esos organismos adjudicaron a las empresas sin socios, en euros"),
        "organismos_actividad_eur": (N, "De ellos, los de la misma actividad, en euros"), "organismos_actividad_ute_eur": (N, "Lo que esos organismos adjudicaron en la misma actividad a sus uniones temporales, en euros"),
        "organismos_total_actividad_eur": (N, "Todo lo que esos organismos adjudicaron en la misma actividad, en euros"),
        "enlace_expediente": (S, "Página del expediente en la CNMC"), "enlace_decision": (S, "Texto de la decisión")}),
    "multas.csv": ("Cada empresa multada en cada decisión, con su multa y lo que han dicho los tribunales", {
        **CASE, **DECIDED, "empresa": (S, "Nombre de la empresa o asociación en la decisión"),
        "nif": (S, "NIF con el que aparece en los contratos públicos; vacío si no aparece desde 2024, si no es seguro que sea la misma empresa o si la multa está anulada"),
        "multa_eur": (N, "Multa en euros, antes de descontar la rebaja por colaborar con la investigación"), "multa_a_pagar_eur": (N, "Multa que la decisión le mandó pagar, en euros"),
        "resultado": (S, "confirmada, rebajada, anulada, devuelta a la Audiencia Nacional, sin sentencia en la página, no se puede saber o exenta de pagar por delatar"),
        "multa_hoy_eur": (N, "Multa después de las sentencias, en euros; vacío si hay que volver a calcularla y no se ha publicado la cifra. En las devueltas, la que puso la decisión"),
        "ultima_sentencia": (D, "Día de la última sentencia sobre esa multa; vacío si no hay"), "firme": (S, "Si la página da por firme esa sentencia: si, no o no consta; vacío si no hay sentencia"),
        "recursos": (S, "Números de los recursos, separados por espacios"), "nota": (S, "Otros nombres de la empresa, o en qué no coinciden la página y la sentencia"),
        "enlace_expediente": (S, "Página de la CNMC con las sentencias del caso")}),
    "sentencias.csv": ("Cada sentencia sobre cada multa", {
        **CASE, "empresa": (S, "Empresa o asociación multada"), "fecha": (D, "Día de la sentencia"), "tribunal": (S, "Audiencia Nacional o Tribunal Supremo"),
        "fallo": (S, "Resultado del recurso con las palabras de la página de la CNMC. Ante el Supremo puede haber recurrido el Estado"), "recurso": (S, "Número del recurso"), "enlace": (S, "Texto de la sentencia; vacío si la página no lo publica")}),
    "contratos-despues.csv": ("Contratos públicos ganados desde 2024 por cada empresa con una multa en pie", {
        "nif": (S, "NIF de la empresa"), "empresa": (S, "Nombre de la empresa en la última decisión que la multó"), "desde": (D, "Primer día que se cuenta: 1 de enero de 2024, o el de su primera multa en pie si es posterior"),
        "adjudicaciones": (I, "Contratos ganados sin socios"), "importe_eur": (N, "Su importe, en euros sin IVA"), "adjudicaciones_en_ute": (I, "Contratos de uniones temporales cuyo nombre dice que la empresa está dentro"),
        "importe_ute_eur": (N, "Su importe entero, en euros sin IVA; no se publica la parte de cada socia"), "ultima_adjudicacion": (D, "Día de la última, sola o en unión temporal; vacío si no hay ninguna")}),
    "prohibiciones-fijadas.csv": ("Decisiones de la CNMC que fijan el alcance y la duración de una prohibición de contratar", {
        "expediente": CASE["expediente"], "fecha": (D, "Día de la decisión"), "empresas": (S, "Empresas a las que se aplica"), "meses": (S, "Duración en meses; dos cifras si no es la misma para todas"),
        "conducta": (S, "Qué castiga la decisión"), "concursos_publicos": (B, "Si castiga un pacto en concursos públicos"), "enlace": (S, "Página del expediente en la CNMC")}),
}


def entry(day: str, contracts: str) -> dict:
    """The whole entry. `day`: when the pages of the CNMC were read. `contracts`: day of the last award counted."""
    return {
        "id": "carteles", "page": "/contratos-publicos/carteles/", "title": "Multas por pactar concursos públicos: decisiones, sentencias y contratos posteriores",
        "summary": "Las decisiones de la autoridad de competencia con multa por pactar contratos públicos desde 2010: cada empresa, su multa, qué dijeron los tribunales, si se fijó la prohibición de contratar y lo que ha ganado en contratos desde 2024.",
        "keywords": ["cárteles", "CNMC", "contratos públicos", "cártel de las constructoras", "multas", "prohibición de contratar", "competencia"],
        "sources": [["Expedientes, decisiones y sentencias, CNMC", CNMC], ["Plataforma de Contratación del Sector Público, datos abiertos", "https://www.hacienda.gob.es/es-ES/GobiernoAbierto/Datos%20Abiertos/Paginas/licitaciones_plataforma_contratacion.aspx"],
                    ["Ley 9/2017 de Contratos del Sector Público, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902"], ["Ley 15/2007 de Defensa de la Competencia, BOE", "https://www.boe.es/buscar/act.php?id=BOE-A-2007-12946"]],
        "method": [
            "**Qué decisiones entran.** Las que dictó el Consejo de la CNMC, o de la CNC, desde enero de 2010, declaran un acuerdo entre competidores contrario al artículo 1 de la Ley de Defensa de la Competencia, imponen una multa y dicen en su propio texto que lo pactado eran concursos o contratos públicos.",
            "**Qué dicen los tribunales.** Se toma, empresa a empresa, de la última sentencia que publica la página del expediente. Cuando la página y la sentencia no coinciden, manda la sentencia y se avisa en la nota.",
            "**Una multa anulada no cuenta.** Solo se buscan los contratos de las empresas con alguna multa que ningún tribunal ha anulado.",
            f"**Los contratos** se unen por NIF y van de enero de 2024 a {MONTHS[int(contracts[5:7]) - 1]} de {contracts[:4]}. No entran los menores ni los acuerdos marco. Lo que la central de compras del Estado publica por segunda vez se cuenta una sola vez.",
            "**Las uniones temporales** tienen su propio NIF. Se cuentan aparte, una vez y por su importe entero, cuando su nombre dice sin duda qué empresa está dentro."],
        "limits": [
            "Ganar contratos después de una multa es legal salvo que haya una prohibición de contratar en vigor. Los datos no dicen que nadie haya vuelto a pactar.",
            "La página de la CNMC no dice si una multa está recurrida: «sin sentencia» quiere decir que no publica ninguna.",
            "La empresa matriz que responde de la multa de su filial no tiene fila propia y sus contratos no se suman, salvo que tenga una multa suya.",
            "Una misma empresa puede tener dos multas: lo que ganan las empresas de cada caso no se puede sumar entre casos.",
            "Faltan los contratos anteriores a 2024 y las decisiones de las autoridades autonómicas de competencia.",
            "Las multas a directivos y a autónomos no están: son particulares."],
        "temporal": f"2010/{day}", "updated": day, "files": {f"datos/carteles/{name}": [about, {k: list(v) for k, v in cols.items()}] for name, (about, cols) in FILES.items()},
    }
