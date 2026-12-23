"""The ledger of final rulings of /corrupcion/sentencias-firmes/, written by hand from official documents.

    .venv-integridad/bin/python etl/integridad_es/justicia_sentencias.py     # checks every quote against its document

One rule for every party. A case goes in when all of this holds:
  1. the ruling is final and at least one conviction still stands;
  2. it convicts someone who held a public office (elected, member of a government, or a senior post that government
     appointed) for an offence of the CGPJ corruption list, OR it makes the party itself pay, or finds that the party was
     financed illegally;
  3. the party is shown by an official document: the ruling, the court's note, an election result or a parliament's record.

No personal names, not even in the name of a case. `cita` is literal (25 words at most) and `problems()` looks for it in the
document that `cita_doc` names. Documents are keys of NOTES and DOCS in justicia_fetch.py; BOE decrees go by their id.
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from justicia_fetch import DOCS, NOTE, NOTES  # noqa: E402

FOLDER = Path(__file__).resolve().parents[2] / "etl/data/raw/integridad/justicia/sentencias"

PARTIES = {
    "PSOE": "Partido Socialista Obrero Español", "PSC": "Partit dels Socialistes de Catalunya, federado con el PSOE", "PP": "Partido Popular",
    "AP": "Alianza Popular, antecesora del PP", "CDC": "Convergència Democràtica de Catalunya, socia de CiU", "UDC": "Unió Democràtica de Catalunya, socia de CiU",
    "CiU": "Convergència i Unió", "UM": "Unió Mallorquina", "PNV": "Partido Nacionalista Vasco", "CC": "Coalición Canaria", "PAR": "Partido Aragonés",
    "PSA": "Partido Socialista de Andalucía", "GIL": "Grupo Independiente Liberal", "PIL": "Partido de Independientes de Lanzarote",
}

# Community where the facts happened (slug of its page). Cases about the State or a party's headquarters have none.
REGION = {
    "cantabria": "cantabria", "cursos-de-formacion": "cataluna", "palma-arena": "illes-balears", "maquillaje": "illes-balears", "asesores-de-jerez": "andalucia",
    "cooperacion": "comunitat-valenciana", "malaya": "andalucia", "montcada": "cataluna", "can-domenge": "illes-balears", "catalunya-i-territori": "cataluna",
    "gurtel-fitur": "comunitat-valenciana", "noos": "illes-balears", "itv": "cataluna", "las-teresitas": "canarias", "opera-de-palma": "illes-balears",
    "campanas-ppcv": "comunitat-valenciana", "marea": "asturias", "palau": "cataluna", "gurtel-primera-epoca": "madrid", "pretoria": "cataluna", "son-espases": "illes-balears",
    "la-muela": "aragon", "alicante": "comunitat-valenciana", "ere": "andalucia", "arrecife": "canarias", "invercaria": "andalucia", "comisiones-en-alava": "pais-vasco",
    "gurtel-boadilla": "madrid", "lletres-catalanes": "cataluna", "linares": "andalucia", "imelsa-ciegsa": "comunitat-valenciana",
}

SUPREMO, NACIONAL = "Tribunal Supremo", "Audiencia Nacional"
READ_NOTE, READ_RULING, READ_BOTH = "nota oficial del tribunal", "sentencia", "sentencia y nota oficial"

# fecha: the day of the final ruling, or of the court's note when `fecha_de` says so.
CASES: list[dict] = [
    dict(id="filesa", nombre="Filesa", tribunal=SUPREMO, fecha="1997-10-28", fecha_de="sentencia", resolucion="STS 1/1997", ecli="", hechos="1987-1990",
         nivel="Partido", administracion="Ninguna: financiación del partido", cargos="Un senador y un diputado, junto a gestores de las empresas", partido=["PSOE"],
         delitos=["Falsedad", "Asociación ilícita", "Contra la Hacienda Pública"],
         resumen="Un grupo de empresas montado con ese fin financió de forma ilegal al PSOE y tapó parte del gasto de sus campañas electorales de 1989.",
         importes="", responsabilidad="La sentencia declara la financiación ilegal del partido.",
         despues="El Tribunal Constitucional anuló en 2001 una de las dos condenas del senador, la de falsedad, y mantuvo la otra. El Gobierno indultó la mitad de las penas de prisión e inhabilitación a tres condenados en diciembre de 2000.",
         cita="actuaciones encaminadas a la finalidad de, por un lado, financiar ilegalmente al PSOE y, por otro, camuflar los gastos electorales reales", cita_doc="stc_124_2001",
         prueba="La propia sentencia, copiada en la del Tribunal Constitucional.", prueba_doc="stc_124_2001", leido="sentencia del Tribunal Constitucional que la copia",
         docs=["stc_124_2001", "BOE-A-2000-23478", "BOE-A-2000-23958", "BOE-A-2000-23959"]),
    dict(id="cantabria", nombre="Gobierno de Cantabria, 1988-1989", tribunal="Tribunal Superior de Justicia de Cantabria", fecha="2002-12-10", fecha_de="sentencia", resolucion="", ecli="",
         hechos="1988-1989", nivel="Comunidad", administracion="Diputación Regional de Cantabria", cargos="Presidente de la comunidad", partido=["AP"],
         delitos=["Malversación", "Prevaricación"],
         resumen="El presidente de la comunidad fue condenado por malversar dinero público y por dictar decisiones injustas a sabiendas.",
         importes="", responsabilidad="",
         despues="Una primera condena de 1994 fue anulada por el Tribunal Constitucional en 1999, que mandó repetir el juicio. Tras la segunda, el Gobierno le indultó la pena de prisión en enero de 2011.",
         cita="como autor de un delito de malversación de caudales públicos a la pena de tres años de prisión e inhabilitación absoluta", cita_doc="BOE-A-2011-3125",
         prueba="La lista de gobiernos que publica la comunidad da el partido del presidente nombrado en 1987.", prueba_doc="cantabria_gobiernos",
         leido="real decreto de indulto y sentencia del Tribunal Constitucional", docs=["BOE-A-2011-3125", "stc_162_1999", "cantabria_gobiernos"]),
    dict(id="fondos-reservados", nombre="Fondos reservados de Interior", tribunal=SUPREMO, fecha="2004-10-18", fecha_de="sentencia", resolucion="Recurso 717/2002", ecli="", hechos="",
         nivel="Estado", administracion="Ministerio del Interior", cargos="Secretario de Estado para la Seguridad y director general de la Policía", partido=["PSOE"],
         delitos=["Malversación"], resumen="Dos altos cargos se quedaron con dinero de los gastos reservados del ministerio, y uno de ellos lo entregó también a otras personas.",
         importes="847.427 y 534.901 € a devolver por lo que cada uno se quedó, y otros 3,03 millones de los que uno responde por lo que recibieron terceros.", responsabilidad="",
         despues="El Tribunal Constitucional rechazó los dos recursos en julio de 2011.",
         cita="previa sustracción de los fondos asignados a gastos reservados del Ministerio del Interior", cita_doc="stc_111_2011",
         prueba="Los nombró el Gobierno de Felipe González, que figura como electo del PSOE en la relación oficial de diputados.", prueba_doc="electos_1996",
         leido="sentencias del Tribunal Constitucional que la resumen", docs=["stc_111_2011", "stc_126_2011", "electos_1996"]),
    dict(id="cursos-de-formacion", nombre="Cursos de formación para parados en Cataluña", tribunal="Audiencia Provincial de Barcelona", fecha="2013-01-21", fecha_de="sentencia", resolucion="Sentencia de conformidad", ecli="",
         hechos="", nivel="Partido", administracion="Departamento de Trabajo de la Generalitat", cargos="Ningún cargo público en la nota: un exdirigente de UDC y un empresario", partido=["UDC"],
         delitos=["Fraude de subvenciones", "Falsedad"],
         resumen="Unas empresas cobraron subvenciones para cursos de formación, pagados con ayuda del Fondo Social Europeo, y cometieron fraude con ellas. UDC tuvo que responder.",
         importes="La nota no da las cantidades a cargo del partido.", responsabilidad="UDC, responsable civil subsidiaria y a título lucrativo.", despues="",
         cita="fue declarado responsable civil subsidiario y responsable civil a título lucrativo de diferentes cantidades", cita_doc="cursos_formacion",
         prueba="La nota del Tribunal Supremo nombra al partido.", prueba_doc="cursos_formacion", leido="nota oficial del Tribunal Supremo en otra pieza del mismo caso", docs=["cursos_formacion"]),
    dict(id="palma-arena", nombre="Palma Arena, pieza de los discursos", tribunal=SUPREMO, fecha="2013-07-23", fecha_de="nota", resolucion="STS 657/2013", ecli="", hechos="",
         nivel="Comunidad", administracion="Govern de les Illes Balears", cargos="Presidente de la comunidad y director general de Comunicación", partido=["PP"],
         delitos=["Tráfico de influencias", "Prevaricación", "Malversación", "Falsedad"],
         resumen="El Govern pagó con dinero público al periodista que escribía los discursos del presidente, y este influyó para que recibiera además una subvención.",
         importes="200.000 € en contratos y 450.000 € de subvención.", responsabilidad="",
         despues="El Supremo absolvió al presidente de malversación y prevaricación y mantuvo la condena por tráfico de influencias.",
         cita="beneficiar con dinero público al periodista que escribía sus discursos y le asesoraba", cita_doc="palma_arena",
         prueba="Encabeza la lista de electos del PP de 2003 en la memoria del Parlamento balear.", prueba_doc="balears_memoria_vi", leido=READ_NOTE, docs=["palma_arena", "balears_memoria_vi"]),
    dict(id="maquillaje", nombre="Maquillaje", tribunal=SUPREMO, fecha="2013-09-26", fecha_de="sentencia", resolucion="STS 696/2013", ecli="", hechos="",
         nivel="Isla o provincia", administracion="Consell de Mallorca", cargos="Presidenta y vicepresidente del Consell", partido=["UM"],
         delitos=["Malversación", "Prevaricación", "Fraude a la Administración", "Falsedad"],
         resumen="Dieron dos subvenciones a una productora de vídeo de la que habían comprado la mitad por medio de testaferros.", importes="240.000 € en dos subvenciones.", responsabilidad="", despues="",
         cita="El fallo condena a la ex presidenta de UM, el Consell y el Parlamento balear", cita_doc="maquillaje_ap",
         prueba="La nota de la Audiencia la llama presidenta del partido.", prueba_doc="maquillaje_ap", leido=READ_NOTE, docs=["maquillaje", "maquillaje_ap"]),
    dict(id="asesores-de-jerez", nombre="Asesores de Jerez de la Frontera", tribunal=SUPREMO, fecha="2014-09-03", fecha_de="sentencia", resolucion="", ecli="", hechos="desde 2005",
         nivel="Municipio", administracion="Ayuntamiento de Jerez de la Frontera", cargos="Teniente de alcalde, antes alcalde", partido=["PSA"],
         delitos=["Falsedad", "Prevaricación", "Malversación"], resumen="Contrató como asesores de empresas municipales a dos compañeros de partido que no hicieron trabajo alguno a cambio.",
         importes="206.833,66 € en pagos.", responsabilidad="", despues="",
         cita="con la finalidad de conceder una prestación mensual a militantes de su partido, nombró como asesores a los otros dos condenados", cita_doc="jerez",
         prueba="La nota dice que los dos asesores fueron designados «por parte del PSA» y que eran compañeros de partido.", prueba_doc="jerez", leido=READ_NOTE, docs=["jerez"]),
    dict(id="cooperacion", nombre="Cooperación", tribunal=SUPREMO, fecha="2015-06-10", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2022:4500", hechos="2008",
         nivel="Comunidad", administracion="Generalitat Valenciana, Conselleria de Inmigración y Ciudadanía", cargos="Conseller, subsecretario y secretaria general", partido=["PP"],
         delitos=["Malversación", "Prevaricación", "Falsedad"],
         resumen="Las ayudas para llevar agua y alimentos a dos comunidades de Nicaragua acabaron casi todas en inmuebles en Valencia.",
         importes="1,6 millones de euros concedidos, de los que llegaron 47.953 €.", responsabilidad="",
         despues="En diciembre de 2022 el Supremo confirmó otra condena al conseller por el resto de las ayudas (la referencia ECLI es la de esa segunda sentencia).",
         cita="del dinero que la Generalitat Valenciana invirtió en estos dos proyectos (1,6 millones de euros) apenas llegó a su destino la cantidad del 3%", cita_doc="cooperacion",
         prueba="Figura en la lista oficial de electos del PP en las Corts de 2007.", prueba_doc="valencia_electos_2007", leido=READ_NOTE, docs=["cooperacion", "cooperacion_2", "valencia_electos_2007"]),
    dict(id="malaya", nombre="Malaya", tribunal=SUPREMO, fecha="2015-07-27", fecha_de="sentencia", resolucion="", ecli="", hechos="",
         nivel="Municipio", administracion="Ayuntamiento de Marbella", cargos="Alcaldesa, varios concejales y el asesor de urbanismo", partido=["GIL", "PSOE"],
         delitos=["Cohecho", "Blanqueo", "Contra la Hacienda Pública"], resumen="La alcaldesa y varios concejales cobraron sobornos de forma continuada. El Ayuntamiento fue disuelto en 2006.",
         importes="", responsabilidad="", despues="",
         cita="A todos ellos se les aplica un tipo más grave y la condena pasa de dos años a tres años y medio de prisión", cita_doc="malaya",
         prueba="El gobierno municipal salió de una moción de censura del GIL a la que se sumaron la candidata del PSOE, una de las concejalas condenadas, y el Partido Andalucista.", prueba_doc="senado_marbella_2006",
         leido=READ_NOTE, docs=["malaya", "senado_marbella_2006"]),
    dict(id="montcada", nombre="Nombramiento en Montcada i Reixac", tribunal=SUPREMO, fecha="2016-02-22", fecha_de="sentencia", resolucion="", ecli="", hechos="2012",
         nivel="Municipio", administracion="Ayuntamientos de Sabadell y de Montcada i Reixac", cargos="Alcalde, alcaldesa y un miembro del Congreso", partido=["PSC"],
         delitos=["Tráfico de influencias", "Prevaricación"], resumen="Influyeron para que un puesto directivo que salía a concurso fuera para una persona cercana al partido.",
         importes="Multas de 60.000 €.", responsabilidad="", despues="",
         cita="por influir para que se otorgara un puesto directivo por concurso público a una persona políticamente afín", cita_doc="montcada",
         prueba="La nota los presenta como exdirigentes del PSC.", prueba_doc="montcada", leido=READ_BOTH, docs=["montcada"]),
    dict(id="can-domenge", nombre="Can Domenge, pieza del soborno", tribunal=SUPREMO, fecha="2017-12-11", fecha_de="sentencia", resolucion="", ecli="", hechos="2006",
         nivel="Isla o provincia", administracion="Consell de Mallorca", cargos="Presidenta del Consell y otros dos cargos", partido=["UM"], delitos=["Cohecho"],
         resumen="Exigieron dinero a un empresario para adjudicarle unos terrenos públicos y se lo repartieron.", importes="4 millones de euros de soborno.", responsabilidad="",
         despues="", cita="una eventual comisión como condición para la adjudicación, para su beneficio o el de su partido Unión Mallorquina (UM)", cita_doc="can_domenge.pdf",
         prueba="La propia sentencia nombra al partido.", prueba_doc="can_domenge.pdf", leido=READ_BOTH, docs=["can_domenge"]),
    dict(id="catalunya-i-territori", nombre="Fundació Catalunya i Territori", tribunal=SUPREMO, fecha="2018-05-03", fecha_de="sentencia", resolucion="", ecli="", hechos="2004-2007",
         nivel="Partido", administracion="Ninguna: fundación que alquilaba sedes al partido", cargos="Ningún cargo público: dos directivos de la fundación", partido=["UDC"],
         delitos=["Falsedad", "Defraudación"], resumen="Dos directivos sacaron dinero de la fundación con facturas falsas. También pagaron servicios que había recibido UDC.",
         importes="61.448,29 y 116.483,72 € a cargo de UDC; 1,7 millones a cargo de los dos condenados.", responsabilidad="UDC, partícipe a título lucrativo.", despues="",
         cita="Unió Democrática de Catalunya indemnizará, en calidad de partícipe a título lucrativo a la Fundació Catalunya i Territori", cita_doc="catalunya_territori.pdf",
         prueba="La propia sentencia condena al partido a pagar.", prueba_doc="catalunya_territori.pdf", leido=READ_BOTH, docs=["catalunya_territori"]),
    dict(id="gurtel-fitur", nombre="Gürtel, pieza de Fitur", tribunal=SUPREMO, fecha="2018-05-08", fecha_de="sentencia", resolucion="", ecli="", hechos="2005-2009",
         nivel="Comunidad", administracion="Generalitat Valenciana, Conselleria de Turismo", cargos="Consellera, su jefe de gabinete y cargos de la agencia de turismo", partido=["PP"],
         delitos=["Malversación", "Cohecho", "Prevaricación", "Tráfico de influencias", "Asociación ilícita"],
         resumen="Se amañaron durante cinco años los contratos del puesto valenciano en la feria de turismo de Madrid.", importes="271.636 € de indemnización a la Generalitat y multas de 3,9 millones a cada uno de tres empresarios.",
         responsabilidad="", despues="", cita="participación del grupo en anteriores campañas con el partido político que sustentaba el gobierno de la Comunidad autónoma", cita_doc="fitur",
         prueba="Figura en la lista oficial de electos del PP en las Corts de 2007.", prueba_doc="valencia_electos_2007", leido=READ_BOTH, docs=["fitur", "fitur_tsj", "valencia_electos_2007"]),
    dict(id="noos", nombre="Nóos", tribunal=SUPREMO, fecha="2018-06-12", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2018:2056", hechos="2005-2006",
         nivel="Comunidad", administracion="Govern de les Illes Balears", cargos="Presidente de la comunidad y director general de Deportes", partido=["PP"],
         delitos=["Malversación", "Prevaricación", "Fraude a la Administración", "Tráfico de influencias", "Contra la Hacienda Pública"],
         resumen="El Govern pagó a una entidad privada por servicios que no se llegaron a hacer.", importes="445.000 € pagados sin nada a cambio.", responsabilidad="", despues="",
         cita="mantiene la condena de 3 años y 8 meses de prisión al expresidente balear", cita_doc="noos",
         prueba="Encabeza la lista de electos del PP de 2003 en la memoria del Parlamento balear.", prueba_doc="balears_memoria_vi", leido=READ_NOTE, docs=["noos", "balears_memoria_vi"]),
    dict(id="itv", nombre="Comisiones de un diputado del Parlament", tribunal="Audiencia Provincial de Barcelona", fecha="2018-07-25", fecha_de="sentencia", resolucion="Firme el 11-10-2018", ecli="", hechos="",
         nivel="Comunidad", administracion="Parlament y Generalitat de Catalunya", cargos="Diputado y presidente de su grupo en el Parlament", partido=["CDC"],
         delitos=["Tráfico de influencias", "Cohecho", "Falsedad"], resumen="Usó su posición para lograr decisiones administrativas que le favorecían a él y a unos empresarios, y cobró comisiones con facturas de trabajos inexistentes. Es el conocido como caso ITV.",
         importes="", responsabilidad="", despues="", cita="aprovechando su posición de diputado en el Parlamento de Cataluña, concretamente como Presidente de su grupo parlamentario", cita_doc="itv_ocr.txt",
         prueba="El auto que ejecuta la condena lo llama secretario general del partido CDC.", prueba_doc="itv_ocr.txt", leido="auto que ejecuta la sentencia y nota oficial", docs=["itv"]),
    dict(id="las-teresitas", nombre="Las Teresitas", tribunal=SUPREMO, fecha="2019-03-28", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2019:881", hechos="2001",
         nivel="Municipio", administracion="Ayuntamiento de Santa Cruz de Tenerife", cargos="Alcalde y concejal de Urbanismo", partido=["CC"], delitos=["Malversación", "Prevaricación"],
         resumen="El Ayuntamiento compró unos terrenos de playa por un precio muy superior al de su tasación.", importes="52,5 millones de euros pagados; más de 61 millones de indemnización al Ayuntamiento.",
         responsabilidad="", despues="", cita="exalcalde de la capital tinerfeña y exsenador de Coalición Canaria", cita_doc="teresitas_ap",
         prueba="La nota de la Audiencia da el partido.", prueba_doc="teresitas_ap", leido=READ_NOTE, docs=["teresitas", "teresitas_ap"]),
    dict(id="opera-de-palma", nombre="Ópera de Palma", tribunal=SUPREMO, fecha="2019-06-18", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2019:1886", hechos="2007",
         nivel="Comunidad", administracion="Govern de les Illes Balears", cargos="Presidente de la comunidad", partido=["PP"], delitos=["Prevaricación", "Tráfico de influencias"],
         resumen="Encargó de palabra y sin concurso el diseño de un teatro de la ópera, que presentó en público antes de las elecciones autonómicas.", importes="1,2 millones de euros a devolver a la comunidad.",
         responsabilidad="", despues="", cita="una presentación cuyos gastos correrían a cargo de la Administración pública", cita_doc="opera",
         prueba="Encabeza la lista de electos del PP de 2003 en la memoria del Parlamento balear.", prueba_doc="balears_memoria_vi", leido=READ_NOTE, docs=["opera", "balears_memoria_vi"]),
    dict(id="campanas-ppcv", nombre="Gürtel, campañas del PP valenciano", tribunal=NACIONAL, fecha="2019-06-18", fecha_de="nota", resolucion="", ecli="ECLI:ES:AN:2019:2750", hechos="2007-2008",
         nivel="Partido", administracion="Ninguna: financiación del partido", cargos="Ninguno en la nota: secretario general, gerente, exsecretario y tesorera del partido", partido=["PP"],
         delitos=["Delito electoral", "Falsedad", "Contra la Hacienda Pública"],
         resumen="El PP de la Comunitat Valenciana pagó parte de sus campañas de 2007 y 2008 con dinero en metálico y con facturas falsas que abonaban empresarios.", importes="",
         responsabilidad="La sentencia declara la financiación ilegal de las campañas del partido.",
         despues="La nota da por firme la condena del exsecretario general, que no recurrió. No hemos podido comprobar si los demás recurrieron al Supremo.",
         cita="participación en la financiación ilegal de las campañas electorales del Partido Popular de la Comunidad Valenciana", cita_doc="campanas_ppcv",
         prueba="La nota nombra al partido.", prueba_doc="campanas_ppcv", leido=READ_NOTE, docs=["campanas_ppcv"]),
    dict(id="marea", nombre="Marea", tribunal=SUPREMO, fecha="2019-09-12", fecha_de="sentencia", resolucion="", ecli="", hechos="2003-2010",
         nivel="Comunidad", administracion="Principado de Asturias, varias consejerías", cargos="Consejero de Educación, directora general y una funcionaria", partido=["PSOE"],
         delitos=["Malversación", "Cohecho", "Prevaricación", "Falsedad"], resumen="Unos empresarios daban regalos y dinero a cambio de contratos de material y obras, parte de ellos sin entregar.",
         importes="Más de 2 millones de euros en dádivas.", responsabilidad="", despues="",
         cita="quedó sustancialmente corrompido el procedimiento de adjudicación de contratos de suministro y de obras en varias Consejerías del Principado", cita_doc="marea",
         prueba="El Diario de Sesiones de la Junta General lo llama «exconsejero socialista de Educación».", prueba_doc="asturias_diario_2019", leido=READ_NOTE, docs=["marea", "marea_firme", "asturias_diario_2019"]),
    dict(id="palau", nombre="Palau de la Música", tribunal=SUPREMO, fecha="2020-04-30", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2020:813", hechos="",
         nivel="Partido", administracion="Obra pública adjudicada en Cataluña", cargos="Ningún cargo público: responsables del Palau y extesorero de CDC", partido=["CDC"],
         delitos=["Tráfico de influencias", "Malversación", "Blanqueo", "Falsedad"],
         resumen="Una constructora pagaba comisiones por obra pública que llegaban a CDC a través del Palau. Sus responsables, además, se quedaron con dinero de la entidad.",
         importes="6,6 millones de euros decomisados al partido; 23 millones a devolver al Palau.", responsabilidad="CDC, decomiso de lo que recibió. La sentencia aclara que no es una condena ni una responsabilidad civil.",
         despues="El Supremo absolvió al extesorero de tráfico de influencias y mantuvo sus condenas por blanqueo y falsedad.",
         cita="confirma también el comiso de 6,6 millones de euros a la formación política Convergència Democràtica de Catalunya (CDC)", cita_doc="palau",
         prueba="La nota nombra al partido.", prueba_doc="palau", leido=READ_NOTE, docs=["palau"]),
    dict(id="gurtel-primera-epoca", nombre="Gürtel, primera época", tribunal=SUPREMO, fecha="2020-10-14", fecha_de="sentencia", resolucion="STS 507/2020", ecli="ECLI:ES:TS:2020:3191", hechos="1999-2005",
         nivel="Municipio", administracion="Ayuntamientos y comunidades gobernados por el PP, entre ellos Majadahonda y Pozuelo de Alarcón", cargos="Alcaldes, concejales y el tesorero nacional del partido", partido=["PP"],
         delitos=["Cohecho", "Malversación", "Prevaricación", "Fraude a la Administración", "Tráfico de influencias", "Asociación ilícita", "Blanqueo", "Falsedad", "Contra la Hacienda Pública"],
         resumen="Una red de empresas consiguió contratos públicos con sobornos y pagó actos electorales del partido.", importes="245.492,80 € a cargo del PP: 133.628,48 por Majadahonda y 111.864,32 por Pozuelo.",
         responsabilidad="PP, partícipe a título lucrativo. El Supremo aclara que esa figura supone que el partido no participó en el delito ni lo conocía.",
         despues="En octubre de 2024 el Gobierno indultó en parte a uno de los condenados: le cambió una inhabilitación por otra más limitada.",
         cita="El PP, como partícipe a título lucrativo por actos electorales que sufragaron las empresas del grupo", cita_doc="gurtel_1",
         prueba="La nota nombra al partido y habla de municipios gobernados por él.", prueba_doc="gurtel_1", leido=READ_NOTE, docs=["gurtel_1", "BOE-A-2024-22386"]),
    dict(id="pretoria", nombre="Pretoria", tribunal=SUPREMO, fecha="2020-12-18", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2020:4291", hechos="2002-2009",
         nivel="Municipio", administracion="Santa Coloma de Gramenet, Sant Andreu de Llavaneres y Badalona", cargos="Alcalde de Santa Coloma; también un exdiputado y dos exconsellers", partido=["PSC"],
         delitos=["Tráfico de influencias", "Prevaricación", "Cohecho", "Blanqueo"], resumen="Cobraron comisiones por operaciones urbanísticas en tres municipios del área de Barcelona.",
         importes="", responsabilidad="", despues="De los dos exconsellers la nota no dice el partido, así que aquí no se atribuye.",
         cita="mantuvo, según el tribunal, fluidas relaciones personales y de antigua militancia política con diversos cargos públicos", cita_doc="pretoria_an",
         prueba="La nota de la Audiencia Nacional llama al alcalde «de esta formación», por el PSC.", prueba_doc="pretoria_an", leido=READ_NOTE, docs=["pretoria", "pretoria_an"]),
    dict(id="son-espases", nombre="Son Espases", tribunal=SUPREMO, fecha="2021-11-02", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2021:3923", hechos="2003-2007",
         nivel="Comunidad", administracion="Govern de les Illes Balears", cargos="Presidente de la comunidad, consellera de Salud y director general", partido=["PP"],
         delitos=["Tráfico de influencias", "Prevaricación", "Fraude a la Administración"], resumen="Dirigieron la adjudicación de un hospital hacia una constructora elegida de antemano.", importes="", responsabilidad="", despues="",
         cita="aprovechándose de la ascendencia derivada de su posición jerárquica, iba transmitiendo sus directrices", cita_doc="son_espases",
         prueba="Encabeza la lista de electos del PP de 2003 en la memoria del Parlamento balear.", prueba_doc="balears_memoria_vi", leido=READ_NOTE, docs=["son_espases", "balears_memoria_vi"]),
    dict(id="la-muela", nombre="La Muela", tribunal=SUPREMO, fecha="2022-01-13", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2021:4939", hechos="finales de los 90-2009",
         nivel="Municipio", administracion="Ayuntamiento de La Muela (Zaragoza)", cargos="Alcaldesa y un concejal", partido=["PAR"],
         delitos=["Cohecho", "Malversación", "Prevaricación", "Fraude a la Administración", "Blanqueo", "Contra la Hacienda Pública"], resumen="Cobró sobornos y malversó dinero en varias operaciones urbanísticas y adjudicaciones del pueblo.",
         importes="Más de 1,5 millones de euros a devolver al Ayuntamiento.", responsabilidad="", despues="Es la segunda sentencia: el Supremo había ordenado repetir el primer juicio.",
         cita="cargos públicos, por elección o por nombramiento, emplean para el lucro personal, de la clase que sea, las potestades y poderes que se les confieren", cita_doc="la_muela",
         prueba="El boletín de las Cortes de Aragón la llama «la alcaldesa del PAR (1991-2011)».", prueba_doc="aragon_boletin_151", leido=READ_NOTE, docs=["la_muela", "aragon_boletin_151"]),
    dict(id="alicante", nombre="Contratos troceados y un despido en Alicante", tribunal=SUPREMO, fecha="2022-05-11", fecha_de="nota", resolucion="Dos sentencias", ecli="ECLI:ES:TS:2022:1649", hechos="2016",
         nivel="Municipio", administracion="Ayuntamiento de Alicante", cargos="Alcalde y un asesor", partido=["PSOE"], delitos=["Prevaricación"],
         resumen="Troceó 25 contratos para no sacarlos a concurso. En otra causa, despidió a una funcionaria interina por una denuncia que había puesto un familiar suyo de otro partido.",
         importes="189.762,86 € en contratos menores.", responsabilidad="", despues="",
         cita="Fue alcalde de Alicante por el PSOE entre 2015 y 2018", cita_doc="alicante", prueba="La nota da el partido.", prueba_doc="alicante", leido=READ_NOTE, docs=["alicante"]),
    dict(id="ere", nombre="ERE de Andalucía, pieza del procedimiento", tribunal=SUPREMO, fecha="2022-09-13", fecha_de="sentencia", resolucion="STS 749/2022", ecli="ECLI:ES:TS:2022:3258", hechos="2000-2010",
         nivel="Comunidad", administracion="Junta de Andalucía", cargos="Altos cargos de la Junta; sigue en pie, entre otras, la condena de un director general de Trabajo", partido=["PSOE"],
         delitos=["Prevaricación", "Malversación"], resumen="La Junta repartió ayudas a empresas y trabajadores durante unos diez años con un sistema pensado para saltarse los controles.",
         importes="Más de 94 millones de euros dispuso el director general cuya condena sigue en pie.", responsabilidad="",
         despues="Firme solo en parte. En 2024 el Tribunal Constitucional estimó en parte los recursos de unos diez ex altos cargos, entre ellos los dos expresidentes, y mandó dictar otra sentencia para ellos; a un director general de Trabajo se lo rechazó. En julio de 2025 la Audiencia de Sevilla dejó en suspenso esa nueva sentencia y preguntó al Tribunal de Justicia de la Unión Europea.",
         cita="crearon y mantuvieron un sistema de concesión de ayudas sociolaborales para evitar todo control administrativo", cita_doc="ere",
         prueba="El Diario de Sesiones del Parlamento andaluz recoge la mayoría absoluta del PSOE en esos años.", prueba_doc="andalucia_diario_2008", leido="nota oficial del Supremo y sentencias del Tribunal Constitucional",
         docs=["ere", "stc_99_2024", "stc_101_2024", "ere_tjue", "andalucia_diario_2008"]),
    dict(id="arrecife", nombre="Comisiones en Arrecife", tribunal=SUPREMO, fecha="2022-09-28", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2022:3319", hechos="2007-2009",
         nivel="Municipio", administracion="Ayuntamiento de Arrecife (Lanzarote)", cargos="Concejales; también el fundador del partido, sin cargo", partido=["PIL"],
         delitos=["Asociación ilícita", "Malversación", "Cohecho", "Fraude a la Administración", "Prevaricación"], resumen="El fundador del partido daba órdenes a los concejales, que cobraban comisiones a empresarios por obras y facturas.",
         importes="", responsabilidad="La nota dice que hubo beneficios para los acusados y para el partido, pero no condena al partido.", despues="",
         cita="se confabularon para solicitar comisiones a distintos empresarios, a los que se suponía afines al PIL", cita_doc="arrecife", prueba="La nota da el partido.", prueba_doc="arrecife", leido=READ_NOTE, docs=["arrecife"]),
    dict(id="invercaria", nombre="Invercaria, préstamo a una aceitunera", tribunal=SUPREMO, fecha="2022-10-20", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2022:3703", hechos="2009",
         nivel="Comunidad", administracion="Junta de Andalucía, empresa pública Invercaria", cargos="Presidente de la empresa pública", partido=["PSOE"], delitos=["Prevaricación", "Malversación"],
         resumen="Concedió un préstamo a una empresa con problemas sin petición formal, sin análisis y sin papeles.", importes="100.000 € prestados; 108.732,22 € a devolver.", responsabilidad="", despues="",
         cita="la resolución adoptada era, de forma notoria, contraria a Derecho", cita_doc="invercaria",
         prueba="Cargo de una empresa de la Junta, entonces gobernada por el PSOE. La nota no dice si el condenado militaba en el partido.", prueba_doc="andalucia_diario_2008", leido=READ_NOTE, docs=["invercaria", "andalucia_diario_2008"]),
    dict(id="comisiones-en-alava", nombre="Comisiones en Álava", tribunal=SUPREMO, fecha="2023-01-10", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2023:1", hechos="",
         nivel="Comunidad", administracion="Gobierno Vasco, Parque Tecnológico de Álava y varios municipios alaveses", cargos="Un director del Gobierno Vasco, el gerente del Parque Tecnológico y una alcaldesa, junto a tres miembros de la dirección alavesa del partido", partido=["PNV"],
         delitos=["Tráfico de influencias", "Prevaricación", "Cohecho", "Malversación", "Falsedad", "Asociación ilícita", "Blanqueo"], resumen="Usaron su peso en el partido para que organismos públicos dieran contratos a quien les pagaba una comisión.",
         importes="", responsabilidad="", despues="",
         cita="organismos públicos también regidos por miembros del Partido Nacionalista Vasco", cita_doc="alava", prueba="La nota da el partido de los condenados y de quienes dirigían los organismos.", prueba_doc="alava", leido=READ_NOTE, docs=["alava"]),
    dict(id="gurtel-boadilla", nombre="Gürtel, pieza de Boadilla", tribunal=SUPREMO, fecha="2023-11-20", fecha_de="sentencia", resolucion="STS 849/2023", ecli="ECLI:ES:TS:2023:5060", hechos="2001-2009",
         nivel="Municipio", administracion="Ayuntamiento de Boadilla del Monte", cargos="Alcalde y cargos municipales", partido=["PP"], delitos=["Cohecho", "Prevaricación", "Blanqueo"],
         resumen="La red Gürtel pagaba comisiones por obras y contratos del municipio, y parte de ese dinero cubrió gastos del partido.", importes="204.198,64 € a cargo del PP.",
         responsabilidad="PP, responsable a título lucrativo.", despues="", cita="Se condena al Partido Popular como responsable a título lucrativo en la cantidad de 204.198,64 euros", cita_doc="boadilla_an",
         prueba="La nota de la Audiencia Nacional da el partido del alcalde.", prueba_doc="boadilla_an", leido=READ_NOTE, docs=["boadilla", "boadilla_an"]),
    dict(id="sede-del-pp", nombre="Obras de la sede del PP", tribunal=SUPREMO, fecha="2024-11-15", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2024:5577", hechos="2007",
         nivel="Partido", administracion="Ninguna: obras en la sede del partido", cargos="Ningún cargo público en la nota: extesorero del partido y dos empresarios", partido=["PP"], delitos=["Contra la Hacienda Pública"],
         resumen="Parte de la reforma de la sede central se pagó en dinero no declarado, y la empresa defraudó impuestos por ello.", importes="374.000 € de cuota defraudada (870.000 en la primera sentencia).",
         responsabilidad="PP, responsable civil subsidiario: paga su parte si no lo hacen los condenados.", despues="",
         cita="Fueron declarados responsables civiles subsidiarios para abonar la cuota tributaria eludida, si no lo hacen los responsables penales, tanto Unifica S.L, como el Partido Popular", cita_doc="sede_pp",
         prueba="La nota nombra al partido.", prueba_doc="sede_pp", leido=READ_NOTE, docs=["sede_pp"]),
    dict(id="lletres-catalanes", nombre="Institució de les Lletres Catalanes", tribunal=SUPREMO, fecha="2025-02-10", fecha_de="sentencia", resolucion="Confirma la del TSJ de Cataluña", ecli="ECLI:ES:TSJCAT:2023:1777", hechos="2013-2018",
         nivel="Comunidad", administracion="Generalitat de Catalunya", cargos="Directora de la institución", partido=["CiU"], delitos=["Prevaricación", "Falsedad"],
         resumen="Encargó de palabra la web de la institución, sin concurso, y troceó el pago en contratos menores con presupuestos falsos.", importes="", responsabilidad="",
         despues="El propio tribunal pidió un indulto parcial porque la pena de prisión le parecía excesiva. El Gobierno lo concedió en julio de 2026: la prisión pasa de cuatro años y medio a dos. Sigue la inhabilitación.",
         cita="confirmada ya por el Tribunal Supremo y declarada firme", cita_doc="lletres_firme",
         prueba="Cargo de la Generalitat, presidida por CiU cuando empezaron los hechos. La nota no da el partido de la condenada.", prueba_doc="cataluna_investidura_2012", leido=READ_NOTE,
         docs=["lletres", "lletres_firme", "BOE-A-2026-16525", "cataluna_investidura_2012"]),
    dict(id="linares", nombre="Sobresueldos en Linares", tribunal=SUPREMO, fecha="2025-07-03", fecha_de="nota", resolucion="", ecli="ECLI:ES:TS:2025:3043", hechos="2011-2017",
         nivel="Municipio", administracion="Ayuntamiento de Linares (Jaén)", cargos="Alcalde y portavoz de su grupo", partido=["PSOE"], delitos=["Malversación"],
         resumen="Se pagó un sobresueldo mensual con el dinero que el Ayuntamiento da al grupo municipal, sin que el grupo lo supiera.", importes="125.377 €.", responsabilidad="",
         despues="El Gobierno lo indultó en parte en julio de 2026: la prisión pasa de tres años a dos.",
         cita="procedentes de las cuentas del grupo municipal socialista, del que fue portavoz durante seis años", cita_doc="linares", prueba="La nota da el grupo municipal.", prueba_doc="linares", leido=READ_NOTE, docs=["linares", "BOE-A-2026-16524"]),
    dict(id="mascarillas", nombre="Mascarillas", tribunal=SUPREMO, fecha="2026-06-22", fecha_de="sentencia", resolucion="", ecli="ECLI:ES:TS:2026:2553", hechos="",
         nivel="Estado", administracion="Ministerio de Transportes, Puertos del Estado, Adif y otras empresas públicas", cargos="Ministro y un asesor del ministro", partido=["PSOE"],
         delitos=["Organización criminal", "Cohecho", "Malversación", "Tráfico de influencias"], resumen="Cobraron de un empresario a cambio de favorecerlo en la compra de trece millones de mascarillas y en otras gestiones, y colocaron a dos personas en empresas públicas.",
         importes="430.298 € decomisados y 43.950,54 € a devolver a dos empresas públicas.", responsabilidad="", despues="",
         cita="los tres acusados formaron una organización criminal con reparto de funciones que cometió graves delitos de corrupción", cita_doc="mascarillas",
         prueba="Figura como electo del PSOE en la relación oficial de diputados de 2019.", prueba_doc="electos_2019", leido=READ_NOTE, docs=["mascarillas", "mascarillas_ejecucion", "electos_2019"]),
    dict(id="imelsa-ciegsa", nombre="Contrataciones en Imelsa y Ciegsa", tribunal=SUPREMO, fecha="2026-11-18", fecha_de="nota", resolucion="Con un voto particular", ecli="ECLI:ES:TS:2026:4590", hechos="2004-2015",
         nivel="Isla o provincia", administracion="Diputación de Valencia y Generalitat Valenciana", cargos="Presidente de la Diputación y responsables de dos empresas públicas", partido=["PP"],
         delitos=["Malversación", "Prevaricación", "Falsedad"], resumen="Dos empresas públicas contrataron a personas sin selección y, en muchos casos, sin que hicieran falta.",
         importes="Indemnizaciones de hasta 655.310 € a Ciegsa y de más de 100.000 a la heredera de Imelsa.", responsabilidad="", despues="",
         cita="se realizaron en consideración a la relación de los contratados con el Partido Popular, al que pertenecían los principales acusados", cita_doc="imelsa_ap",
         prueba="La nota de la Audiencia da el partido.", prueba_doc="imelsa_ap", leido=READ_BOTH, docs=["imelsa", "imelsa_ap"]),
]

LEFT_OUT: list[dict] = [
    dict(nombre="Procés de Cataluña, malversación", partidos="ERC y PDeCAT", motivo="El Tribunal Constitucional ordenó en octubre de 2026 declarar amnistiada la malversación de una de las personas condenadas. La condena de 2019 ya no puede darse por definitiva.", docs=["stc_67_2026", "proces_amnistia"]),
    dict(nombre="Revelación de secretos del fiscal general del Estado", partidos="Ninguno", motivo="Hay condena del Supremo (STS 1000/2025). No es un cargo de partido ni de una administración que dirija el Gobierno: lo nombra el Gobierno, pero la Fiscalía tiene autonomía. Con esta regla queda fuera.", docs=["sts_1000_2025"]),
    dict(nombre="Erial", partidos="PP", motivo="La sentencia de la Audiencia de Valencia que hemos leído, de octubre de 2024, dice que no es firme.", docs=["erial"]),
    dict(nombre="Invercaria, pieza Servivation", partidos="PSOE", motivo="Sentencia de la Audiencia de Sevilla de julio de 2026 que se puede recurrir.", docs=["servivation"]),
    dict(nombre="Basuras de Calpe (caso Brugal)", partidos="Sin comprobar", motivo="El Supremo anuló la sentencia en marzo de 2026 y ordenó dictar otra.", docs=["calpe"]),
    dict(nombre="Over, en Baleares", partidos="PP", motivo="La nota de la Audiencia de Palma, de junio de 2019, no dice si la sentencia es firme.", docs=["over"]),
    dict(nombre="Emarsa", partidos="Sin comprobar", motivo="Condenas firmes por el desvío de 23,5 millones de euros de una depuradora. No hemos encontrado un documento oficial que diga el partido de los cargos condenados.", docs=["emarsa", "emarsa_firme"]),
    dict(nombre="Majestic, en Casares", partidos="Sin comprobar", motivo="Condena firme de un alcalde. No hemos encontrado un documento oficial con su partido: el registro público de alcaldes está fuera de servicio.", docs=["casares"]),
    dict(nombre="Filtración de la operación Púnica", partidos="PP", motivo="Condena firme de un antiguo consejero madrileño, pero la nota no le atribuye ningún cargo público en la fecha de los hechos.", docs=["filtracion_punica"]),
    dict(nombre="Consorcio de Promoción Turística de Cataluña", partidos="UDC", motivo="Condenas firmes por soborno. La sentencia no condena a ningún cargo público ni hace pagar al partido.", docs=["stc_27_2009"]),
]


def url(doc: str) -> str:
    """Public address of a document."""
    if doc.startswith("BOE-"):
        return f"https://www.boe.es/diario_boe/txt.php?id={doc}"
    key = doc.rsplit(".", 1)[0].removesuffix("_ocr")
    return NOTE.format(NOTES[key]) if key in NOTES else next(u for name, u in DOCS.items() if name.rsplit(".", 1)[0] == key)


LABELS = {"stc_124_2001": "Tribunal Constitucional, sentencia 124/2001", "stc_162_1999": "Tribunal Constitucional, sentencia 162/1999", "stc_111_2011": "Tribunal Constitucional, sentencia 111/2011",
          "stc_126_2011": "Tribunal Constitucional, sentencia 126/2011", "stc_99_2024": "Tribunal Constitucional, sentencia 99/2024", "stc_101_2024": "Tribunal Constitucional, sentencia 101/2024",
          "stc_67_2026": "Tribunal Constitucional, sentencia 67/2026", "stc_27_2009": "Tribunal Constitucional, sentencia 27/2009", "sts_1000_2025": "Tribunal Supremo, sentencia 1000/2025",
          "electos_1996": "BOE, diputados electos en 1996", "electos_2019": "BOE, diputados electos en noviembre de 2019", "senado_marbella_2006": "Senado, Diario de Sesiones, 2006",
          "balears_memoria_vi": "Parlament de les Illes Balears, memoria 2003-2007", "valencia_electos_2007": "Diari Oficial de la Generalitat Valenciana, electos de 2007",
          "andalucia_diario_2008": "Parlamento de Andalucía, Diario de Sesiones, 2008", "aragon_boletin_151": "Cortes de Aragón, boletín 151", "asturias_diario_2019": "Junta General de Asturias, Diario de Sesiones, 2019",
          "cataluna_investidura_2012": "Parlament de Catalunya, investidura de 2012", "cantabria_gobiernos": "Gobierno de Cantabria, lista de gobiernos",
          "cooperacion_2": "Nota del Tribunal Supremo, 2022", "fitur_tsj": "Nota del TSJ de la Comunitat Valenciana", "pretoria_an": "Nota de la Audiencia Nacional", "boadilla_an": "Nota de la Audiencia Nacional",
          "teresitas_ap": "Nota de la Audiencia de Tenerife", "maquillaje_ap": "Nota de la Audiencia de Palma", "imelsa_ap": "Nota de la Audiencia de Valencia", "ere_tjue": "Nota de la Audiencia de Sevilla, 2025",
          "marea_firme": "Nota de la Audiencia de Asturias", "lletres": "Nota del TSJ de Cataluña, 2023", "lletres_firme": "Nota del TSJ de Cataluña, 2025", "mascarillas_ejecucion": "Nota del Tribunal Supremo, ejecución",
          "itv": "Nota y auto de la Audiencia de Barcelona", "campanas_ppcv": "Nota de la Audiencia Nacional", "proces_amnistia": "Nota del Tribunal Supremo, 2024", "erial": "Nota de la Audiencia de Valencia",
          "servivation": "Nota de la Audiencia de Sevilla", "over": "Nota de la Audiencia de Palma", "emarsa": "Nota de la Audiencia de Valencia, 2018", "emarsa_firme": "Nota de la Audiencia de Valencia, 2020"}


def label(doc: str) -> str:
    if doc.startswith("BOE-"):
        return f"Indulto {doc}"
    return LABELS.get(doc.rsplit(".", 1)[0].removesuffix("_ocr"), "Nota del Tribunal Supremo")


def flat(text: str) -> str:
    text = re.sub(r"[“”„]", '"', re.sub(r"[‘’]", "'", text)).replace("\xad", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", re.sub(r"(?<=[a-záéíóúñ])-\s+(?=[a-záéíóúñ])", "", text))


def text_of(doc: str, folder: Path = FOLDER) -> str:
    """Plain text of a downloaded document: page, PDF in reading order, or text read from a scanned page."""
    if doc.endswith(".txt"):
        return flat((folder / doc).read_text(encoding="utf-8"))
    pdf = folder / (doc if doc.endswith(".pdf") else f"{doc}.pdf")
    if doc.endswith(".pdf") or not (folder / f"{doc}.html").exists():
        return flat(subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace"))
    page = re.sub(r"(?is)<(script|style).*?</\1>", " ", (folder / f"{doc}.html").read_text(encoding="utf-8", errors="replace"))
    ecli = " ".join(re.findall(r"ECLI:ES:\w+:\d{4}:\d+\w?", page))      # only in the address of the link to the ruling
    return flat(html.unescape(re.sub(r"<[^>]+>", " ", page)) + " " + ecli)


def problems(boe: dict[str, str], read=text_of) -> list[str]:
    """Everything wrong with the ledger. `boe` is {id: text} of the pardon decrees."""
    out, seen = [], set()
    for c in CASES:
        i = c["id"]
        if i in seen:
            out.append(f"{i}: repeated")
        seen.add(i)
        words = len(c["cita"].split())
        if words > 25:
            out.append(f"{i}: quote of {words} words")
        body = flat(boe.get(c["cita_doc"], "")) if c["cita_doc"].startswith("BOE-") else read(c["cita_doc"])
        if flat(c["cita"]) not in body:
            out.append(f"{i}: the quote is not in {c['cita_doc']}")
        if c["ecli"] and not any(c["ecli"] in read(d) for d in c["docs"] if not d.startswith("BOE-") and d in NOTES):
            out.append(f"{i}: {c['ecli']} is in none of its notes")
        out += [f"{i}: unknown party {p}" for p in c["partido"] if p not in PARTIES]
        out += [f"{i}: decree {d} not downloaded" for d in c["docs"] if d.startswith("BOE-") and d not in boe]
        for d in [*c["docs"], c["prueba_doc"]]:
            url(d)
    for c in LEFT_OUT:
        for d in c["docs"]:
            url(d)
    out += [f"{i}: in REGION but not in CASES" for i in REGION.keys() - seen]
    return out


def years_to_final(case: dict) -> int | None:
    """Whole years between the last year of the facts and the final ruling. None when the documents give no year."""
    facts = [int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", case["hechos"])]
    return int(case["fecha"][:4]) - max(facts) if facts and not case["hechos"].startswith("desde") else None


def export() -> dict:
    """The ledger as the page reads it: every document with its label and public address."""
    links = lambda docs: [{"texto": label(d), "url": url(d)} for d in docs]  # noqa: E731
    cases = [{k: v for k, v in c.items() if k not in ("docs", "cita_doc", "prueba_doc")}
             | {"comunidad": REGION.get(c["id"], ""), "cita_fuente": {"texto": label(c["cita_doc"]), "url": url(c["cita_doc"])},
                "prueba_fuente": {"texto": label(c["prueba_doc"]), "url": url(c["prueba_doc"])}, "documentos": links(c["docs"]), "anos_hasta_firme": years_to_final(c)}
             for c in sorted(CASES, key=lambda c: c["fecha"], reverse=True)]
    return {"partidos": PARTIES, "casos": cases, "fuera": [{k: c[k] for k in ("nombre", "partidos", "motivo")} | {"documentos": links(c["docs"])} for c in LEFT_OUT]}


if __name__ == "__main__":
    import json
    wanted = {d for c in CASES for d in (*c["docs"], c["cita_doc"]) if d.startswith("BOE-")}
    decrees = {}
    for line in (FOLDER.parent / "boe/textos.jsonl").open(encoding="utf-8"):
        if any(w in line[:60] for w in wanted):
            rec = json.loads(line)
            decrees[rec["id"]] = rec["texto"]
    bad = problems(decrees)
    print("\n".join(bad) or f"{len(CASES)} cases, every quote found in its document; {len(LEFT_OUT)} left out with a reason")
    raise SystemExit(bool(bad))
