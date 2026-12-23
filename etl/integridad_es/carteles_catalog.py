"""The cases of /contratos-publicos/carteles/: decisions of the competition authority that fined companies for agreeing on
public tenders. Read by hand; carteles_build.py checks each quote, date and amount against the text of the decision.

Rule of inclusion, all four at once:
  1. a decision of the Council of the CNC (until October 2013) or the CNMC, dated 2010-01-01 or later and listed in the case
     search of cnmc.es (conduct cases, and regional cases decided by the same Council);
  2. it declares an infringement of article 1 of the Competition Act by agreement between competitors;
  3. it imposes a fine on at least one of them (a fine of 0 euros for all would not count);
  4. its own text says that the tenders or contracts agreed on were, all of them or as a stated part of the agreement, of public
     administrations or public companies. `scope` tells the two apart: "publicos" or "publicos y privados".

`start` and `end` are the dates the decision gives to the infringement as a whole. Each company may have joined later.
"""
from __future__ import annotations

BOE = "https://www.boe.es/buscar/act.php?id="
LINKS = {
    "lcsp.html": BOE + "BOE-A-2017-12902",
    "ldc.html": BOE + "BOE-A-2007-12946",
    "comunicacion-1-2023.html": "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2023-15272",
    "hacienda-prohibiciones.html": "https://www.hacienda.gob.es/es-ES/Areas%20Tematicas/Contratacion/Junta%20Consultiva%20de%20Contratacion%20Administrativa/Paginas/prohibicion.aspx",
    "tacrc-1014-2026.pdf": "https://www.hacienda.gob.es/tacrc/resoluciones/a%C3%B1o%202026/recurso%200218-2026%20(res%201014)%2011-06-2026.%20corregida.pdf",
    "anuario-cnmc-prohibicion.pdf": "https://anuariocompetencia.cnmc.es/files/original/97174f79b29d1fa06544afb1312878406007144c.pdf",
    "andalucia-prohibiciones.pdf": "https://www.juntadeandalucia.es/sites/default/files/inline-files/2026/11/Listado_Prohibiciones_Contratar_2026-11-12.pdf",
    "aragon-prohibiciones.html": "https://aplicaciones.aragon.es/rlicfp/prohibicion",
    "blog-cnmc-suspension.html": "https://blog.cnmc.es/2022/12/29/la-audiencia-nacional-esta-anulando-las-multas-de-la-cnmc-a-las-grandes-constructoras/",
}

LINKS["alemania-registro.html"] = "https://www.gesetze-im-internet.de/englisch_wregg/englisch_wregg.html"
LINKS["directiva-2014-24.html"] = "https://www.boe.es/buscar/doc.php?id=DOUE-L-2014-80598"
# The list behind the page of Aragon is a query of its own application, sent as POST with an empty body.
POSTS = {"aragon-prohibiciones.json": "https://aplicaciones.aragon.es/rlicbk/public/prohibiciones?page=0&pageSize=200&orderBy=nombre&order=true"}

# id of the page is also its address: /contratos-publicos/carteles/<id>/
CASES = [
    dict(
        id="agencias-viaje", number="S/0001/23", page="s000123", follow="", doc="6507902", date="2025-12-10",
        name="Agencias de viaje", start="2021-10", end="2022-10", scope="publicos", cartel=True,
        what="Cuatro agencias acordaron no presentarse a un concurso del Banco de España para que quedara desierto y volviera a salir con mejores condiciones para ellas, y se repartieron los viajes de la Universidad Complutense de Madrid.",
        buyers="Banco de España y Universidad Complutense de Madrid", buyer_nifs=["Q2802472G", "Q2818014I"],
        activity="servicios de agencia de viajes", cpv=["63500", "6351"],
        quotes=[("lo que declara", "para la no presentación de oferta al concurso para la prestación del servicio de agencia de viajes convocado por el BE el 10 de octubre (expediente 21/04609) con el objetivo de provocar que esta licitación quedara desierta y se volviera a convocar de nuevo con mejores condiciones"),
                ("la prohibición", "la prohibición de contratar prevista en el artículo 71.1.b) de la LCSP, en todo el territorio nacional")],
        dates="entre el 21 y el 25 de octubre de 2021", ban="fijada"),
    dict(
        id="obras-pedanias-murcia", number="SAMUR/01/24", page="samur0124", follow="", doc="5458847", date="2024-07-29",
        name="Obras en las pedanías de Murcia", start="2019", end="2019", scope="publicos", cartel=True,
        what="Cuatro constructoras coordinaron sus ofertas para las obras en pedanías que sacó a concurso el Ayuntamiento de Murcia.",
        buyers="Ayuntamiento de Murcia", buyer_nifs=["P3003000A"], activity="obras", cpv=["45"],
        quotes=[("lo que declara", "constitutiva de cártel, por coordinar sus ofertas a la hora de licitar")],
        dates="expediente 0163/2019", ban="remitida"),
    dict(
        id="alimentos-prisiones", number="S/0016/21", page="s001621", follow="", doc="5422524", date="2024-07-10",
        name="Alimentos para cárceles y centros públicos", start="2015-11", end="2022-03", scope="publicos y privados", cartel=True,
        what="Distribuidores de alimentos se repartieron concursos para abastecer a colectividades, y las zonas del suministro a las cárceles.",
        buyers="Trabajo Penitenciario (cárceles), Ministerio de Defensa y otros organismos", buyer_nifs=["Q2813006J"], same="Trabajo Penitenciario",
        activity="alimentos", cpv=["15", "03"],
        quotes=[("lo que declara", "el reparto de licitaciones para el suministro de alimentos a colectividades dependientes de organismos públicos y privados desde noviembre de 2015 hasta agosto de 2021"),
                ("las cárceles", "consistente en el reparto geográfico de licitaciones del TPFE para el suministro de alimentos a distintos centros penitenciarios desde febrero a marzo de 2022")],
        dates="desde noviembre de 2015 hasta agosto de 2021", ban="remitida"),
    dict(
        id="material-militar", number="S/0008/21", page="s000821", follow="vs000821", doc="4819415_0", date="2023-07-19",
        name="Vehículos y contenedores del Ejército", start="2016-01", end="2021-11", scope="publicos", cartel=True,
        what="Cuatro empresas se repartieron contratos del Ministerio de Defensa para mantener y modernizar vehículos militares y para comprar contenedores de carga.",
        buyers="Ministerio de Defensa", buyer_rx="defensa|ejercito|armada", buyer_nifs=[],
        activity="vehículos, repuestos y material militar", cpv=["341", "343", "344", "35", "501", "506"],
        quotes=[("lo que declara", "un acuerdo para el reparto de licitaciones convocadas por el MINDEF para el suministro, mantenimiento y modernización de vehículos militares en España entre enero de 2016 y junio de 2021")],
        dates="entre enero de 2016 y junio de 2021", ban="remitida"),
    dict(
        id="constructoras", number="S/0021/20", page="s002120", follow="vs002120", doc="4204380_0", date="2022-07-05",
        name="Constructoras (obra civil)", start="1992", end="2017", scope="publicos", cartel=False,
        what="Las constructoras se reunían cada semana y decidían en qué concursos encargaban juntas los trabajos técnicos de sus ofertas, sin decirlo a la Administración ni al resto de aspirantes.",
        buyers="Ministerio de Fomento, ADIF, AENA, autoridades portuarias, comunidades autónomas y otras administraciones", buyer_nifs=[],
        activity="obras", cpv=["45"],
        quotes=[("la rutina", "Desde ese año, un grupo de empresas constructoras se reunían semanalmente para analizar licitaciones de obras que se habían publicado en diferentes plataformas"),
                ("por qué no lo llama cártel", "la práctica no se ha calificado de cártel por no tratarse de una colusión de las típicamente sancionadas hasta el momento por las autoridades de competencia (como las fijaciones de precio o los repartos de mercado)"),
                ("lo oculto", "El ocultamiento de los acuerdos a la Administración y al resto de licitadores también es un elemento de la conducta")],
        dates="cometida durante los años 1992 a 2017", ban="remitida",
        extra=["La decisión habla de miles de concursos: Acciona contó 3.250 licitaciones con trabajos compartidos entre 2008 y 2016.",
               "Un expediente anterior por los mismos hechos (S/DC/0611/17) caducó en julio de 2020 y hubo que abrir otro.",
               "La única sentencia que muestran las páginas del caso, de junio de 2024, no es sobre la multa: la Audiencia Nacional no admitió el recurso de Acciona contra la apertura del expediente. Una página de la CNMC la da por firme y la otra dice que está pendiente del Supremo."],
        extra_quotes=["para el periodo 2008-2016, un total de 3.250 licitaciones",
                      ("6287427", "Declaramos la inadmisibilidad del recurso contencioso-administrativo seguido por Acciona Construcción, S.A. contra la resolución de 21 de julio de 2020")]),
    dict(
        id="seguridad-ferroviaria", number="S/DC/0614/17", page="sdc061417", follow="", doc="3716808_1", date="2021-09-29",
        name="Señales y seguridad del tren", start="2002-07", end="2017-12", scope="publicos", cartel=True,
        what="Ocho fabricantes e instaladores se repartieron los contratos de señalización, comunicaciones y seguridad de las líneas de tren de ADIF.",
        buyers="ADIF y ADIF Alta Velocidad", buyer_nifs=["Q2801660H", "Q2802152E"],
        activity="señalización, control y seguridad ferroviaria", cpv=["45234115", "50225", "34632"],
        quotes=[("lo que declara", "consistente en el reparto de las licitaciones convocadas para la construcción, ejecución de obras, suministro, instalación, puesta en servicio y mantenimiento de las instalaciones de seguridad ferroviaria")],
        dates="desde julio de 2002 hasta diciembre de 2017", ban="remitida"),
    dict(
        id="archivos-bibliotecas", number="S/0025/19", page="s002519", follow="", doc="3718240_1", date="2021-09-14",
        name="Archivos y bibliotecas", start="2016-02", end="2019-06", scope="publicos", cartel=True, autonomos=1,
        what="Empresas de gestión de archivos y bibliotecas presentaban ofertas de relleno para que ganara el contrato público la que habían acordado.",
        buyers="Organismos públicos con archivos y bibliotecas", buyer_nifs=[], activity="archivos y bibliotecas", cpv=["925", "79995"],
        quotes=[("lo que declara", "consistente en la manipulación de licitaciones públicas en el mercado de los servicios de biblioteca, gestión de archivos y documentos en España, desde febrero de 2016 hasta junio de 2019")],
        dates="desde febrero de 2016 hasta junio de 2019", ban="remitida"),
    dict(
        id="conservacion-carreteras", number="S/0013/19", page="s001319-0", follow="", doc="3660083_0", date="2021-08-17",
        name="Conservación de carreteras", start="2014-02", end="2018-12", scope="publicos", cartel=True,
        what="Doce empresas coordinaron las rebajas de sus ofertas en los concursos para conservar las autovías y carreteras del Estado: una bolsa de puntos limitaba cuántas ofertas baratas podía hacer cada una.",
        buyers="Dirección General de Carreteras (Ministerio de Transportes, entonces Fomento)", buyer_nifs=["S2817015G"], same="Dirección General de Carreteras",
        activity="conservación de carreteras", cpv=["50230", "4523314", "45233141", "45233142"],
        quotes=[("lo que declara", "la adopción de criterios de coordinación de las ofertas económicas a presentar a la licitaciones convocadas por la Dirección General de Carreteras del Ministerio de Fomento"),
                ("la bolsa de puntos", "las empresas acordaron una “bolsa” de 220 puntos, con un promedio en cuanto a la baja a presentar del 23%"),
                ("el resultado", "de 71 de las 101 licitaciones convocadas por el Ministerio de Fomento (un 70%), por un importe de adjudicación de 530.848.848€")],
        dates="desde febrero de 2014 hasta diciembre de 2018", ban="remitida"),
    dict(
        id="transporte-escolar-cantabria", number="S/0011/19", page="s001119", follow="", doc="3587358_1", date="2021-06-16",
        name="Autobuses escolares de Cantabria", start="2011", end="2019", scope="publicos", cartel=True,
        what="Empresas de autobuses se repartieron las rutas escolares que saca a concurso el Gobierno de Cantabria.",
        buyers="Consejería de Educación del Gobierno de Cantabria", buyer_nifs=["S3933002B"], activity="transporte escolar", cpv=["60"], title_rx="escolar",
        quotes=[("lo que declara", "consistente en el reparto de rutas de transporte escolar licitadas en la Comunidad Autonóma de Cantábria durante los cursos escolares 2011/2012 a 2018/2019")],
        dates="durante los cursos escolares 2011/2012 a 2018/2019", ban="remitida",
        extra=["La misma decisión multa a dos de estas empresas por repartirse viajes privados y a una asociación por recomendar precios. Aquí contamos la parte de los contratos públicos."]),
    dict(
        id="consultoras", number="S/DC/0627/18", page="sdc062718", follow="vsdc062718", doc="4537382_0", date="2021-05-11",
        name="Consultoras", start="2009-03", end="2018-03", scope="publicos y privados", cartel=True,
        what="Consultoras invitadas al mismo contrato se pedían unas a otras ofertas de cobertura: propuestas ficticias para que ganara la que ya estaba acordada. La mayoría eran contratos pequeños, sin anuncio público.",
        buyers="Administraciones del norte de España y de todo el país", buyer_nifs=[], activity="consultoría de gestión", cpv=["794", "732", "733"],
        quotes=[("el método", "presentan ofertas ficticias (o renuncias) en las citadas licitaciones públicas"),
                ("lo que declara", "consistente en la coordinación de estrategias competitivas entre competidores en el mercado de prestación de servicios de consultoría adjudicados mediante el procedimiento negociado sin publicidad y de contratos menores, y en menor medida licitaciones privadas")],
        dates="al menos desde marzo de 2009 hasta marzo de 2018", ban="remitida"),
    dict(
        id="radiofarmacos", number="S/0644/18", page="s064418", follow="", doc="3349611_1", date="2021-02-04",
        name="Radiofármacos para hospitales", start="2014-06", end="2018-11", scope="publicos y privados", cartel=True,
        what="Los dos fabricantes del radiofármaco que se usa en las pruebas PET de cáncer se repartieron los hospitales por zonas.",
        buyers="Servicios de salud y hospitales de varias comunidades", buyer_nifs=[], activity="radiofármacos", cpv=[], title_rx="radiof[aá]rmac|\\bfdg\\b|fludes?oxi|fluorodes?oxi|radioisotop|is[oó]topos",
        quotes=[("lo que declara", "consistente en el reparto de clientes públicos y privados entre AAA y CURIUM en el mercado español de fabricación y distribución de los radiofármacos PET 18-FDG")],
        dates="desde junio del año 2014 hasta al menos, el mes de noviembre de 2018", ban="remitida"),
    dict(
        id="transporte-escolar-navarra", number="SANAV/02/19", page="sanav0219", follow="", doc="3440387_1", date="2020-09-09",
        name="Autobuses escolares de Navarra", start="2013-12", end="2018-12", scope="publicos", cartel=True,
        what="Empresas de autobuses y su asociación se repartieron las rutas escolares del Gobierno de Navarra.",
        buyers="Departamento de Educación del Gobierno de Navarra", buyer_nifs=["nav:gobierno-de-navarra"], activity="transporte escolar", cpv=["60"], title_rx="escolar",
        quotes=[("lo que declara", "consistente en el reparto de las licitaciones del servicio de transporte escolar convocadas por el Departamento de Educación del Gobierno de Navarra, desde el 1 de diciembre de 2013 hasta el 1 de diciembre de 2018")],
        dates="desde el 1 de diciembre de 2013 hasta el 1 de diciembre de 2018", ban="remitida",
        why=("6412569", "la caducidad del procedimiento, determinante de la nulidad de la resolución sancionadora"),
        why_plain="La Audiencia Nacional anuló las multas por un plazo: la CNMC corrigió la decisión en abril de 2021 y el tribunal entendió que ese fue su verdadero final, fuera del plazo legal. No entró a decir si hubo reparto.",
        extra=["La decisión declara responsables a otras dos empresas con una multa de 0 €, Autocares Ibargoiti, S.L. y Autocares Oyarzun Oroz, S.L. No las contamos entre las multadas."],
        extra_quotes=["AUTOCARES IBARGOITI, S.L., 0 euros", "AUTOCARES OYARZUN OROZ, S.L., 0 euros"]),
    dict(
        id="radares-meteorologicos", number="S/0626/18", page="s062618", follow="vs062618", doc="2871509_1", date="2020-02-13",
        name="Radares meteorológicos", start="2014-12", end="2018-12", scope="publicos", cartel=True,
        what="Tres empresas pactaron cómo presentarse a los contratos para mantener la red de observación y los radares de la Agencia Estatal de Meteorología.",
        buyers="Agencia Estatal de Meteorología (AEMET)", buyer_nifs=["Q2801668A"], activity="equipos y servicios de meteorología", cpv=[], title_rx="meteorol|radar(es)?\\b",
        quotes=[("lo que declara", "Declarar acreditada una infracción única y continuada muy grave del artículo 1 de la Ley 15/2007, y del artículo 101 del TFUE, constitutiva de cártel")],
        dates="entre diciembre de 2014 y diciembre de 2018", ban="remitida"),
    dict(
        id="transporte-escolar-murcia", number="SAMUR/02/18", page="samur0218", follow="", doc="2811227_1", date="2019-06-20",
        name="Autobuses escolares de Murcia", start="2009", end="2018-06", scope="publicos", cartel=True, autonomos=2,
        what="Empresas de autobuses y sus asociaciones se repartieron las rutas escolares de la Región de Murcia.",
        buyers="Consejería de Educación de la Región de Murcia", buyer_nifs=["S3011001I"], activity="transporte escolar", cpv=["60"], title_rx="escolar",
        quotes=[("lo que declara", "consistente en el reparto de las licitaciones del servicio de transporte escolar en la región de Murcia convocadas por la Consejería competente en materia de Educación de la Región de Murcia desde el año 2009")],
        dates="hasta el final de la ejecución del último contrato licitado en el procedimiento SG/CA/14/2016, en junio de 2018", ban="remitida",
        why_plain="En las que anuló, la Audiencia Nacional entendió que no se había probado que la empresa participara en una infracción única y continuada."),
    dict(
        id="electrificacion-ferroviaria", number="S/DC/0598/16", page="sdc059816", follow="vs059816", doc="2380080_1", date="2019-03-14",
        name="Electrificación del tren", start="2002-05", end="2016-11", scope="publicos", cartel=True,
        what="Quince empresas se repartieron los contratos de Renfe y de ADIF para instalar y mantener la electrificación de las líneas de alta velocidad y de las convencionales.",
        buyers="Renfe, ADIF y ADIF Alta Velocidad", buyer_nifs=["Q2801660H", "Q2802152E"], same="ADIF y ADIF Alta Velocidad",
        activity="obras e instalaciones ferroviarias", cpv=["45234", "50225", "34632"],
        quotes=[("lo que declara", "consistente en la adopción de acuerdos de reparto de contratos en el mercado para la construcción, suministro, instalación y mantenimiento de sistemas de electrificación de líneas ferroviarias de alta velocidad"),
                ("en la alta velocidad", "desde abril de 2008 hasta marzo de 2016 de al menos 24 licitaciones, con un presupuesto total de licitación de 1.108.946.332 euros"),
                ("en las líneas convencionales", "al menos, 239 licitaciones, de las que 173 resultaron finalmente adjudicadas y ganadas por empresas del cártel, con un importe total repartido entre las empresas de 134.892.642 euros")],
        dates="20 de mayo de 2002", ban="remitida"),
    dict(
        id="residuos-hospitales-baleares", number="S/0415/12", page="s041512", follow="vs041512", doc="2164467_1", date="2018-09-27",
        name="Residuos de hospitales en Baleares", start="2003", end="2012-06", scope="publicos y privados", cartel=False,
        what="Dos empresas de residuos sanitarios se repartieron clientes, públicos y privados, en Baleares.",
        buyers="Hospitales públicos y privados de Baleares", buyer_nifs=[], activity="residuos sanitarios", cpv=["9052"],
        quotes=[("lo que declara", "para repartirse actividades y clientes públicos y privados, concertar precios y compartir recursos e información comercial sensible")],
        dates="desde al menos 2003 hasta la realización de las inspecciones", ban="mencionada",
        why_plain="La Audiencia Nacional anuló las dos multas porque el procedimiento superó el plazo máximo que marca la ley."),
    dict(
        id="informatica", number="S/DC/0565/15", page="sdc056515", follow="vs056515", doc="2122881_2", date="2018-07-26",
        name="Informática de Hacienda, el SEPE y la Seguridad Social", start="2005", end="2015", scope="publicos", cartel=True,
        what="Once tecnológicas se repartieron los contratos de desarrollo y mantenimiento informático de Hacienda, el servicio de empleo y la Seguridad Social.",
        buyers="Agencia Tributaria, SEPE, Gerencia de Informática de la Seguridad Social y otras administraciones", buyer_nifs=["Q2826000H", "Q2819009H", "Q2802407C"],
        same="Agencia Tributaria, SEPE y Gerencia de Informática de la Seguridad Social",
        activity="informática", cpv=["72", "48"],
        quotes=[("lo que declara", "consistente en el diseño -o participación en la misma- de una estrategia común de reparto de licitaciones de varias administraciones españolas en el sector de los servicios tecnológicos"),
                ("cómo", "la infracción ha consistido en el reparto de los contratos públicos a través de la instrumentalización de figuras contractuales como son las UTE y la subcontratación")],
        dates="prácticamente cada año, desde 2005 hasta 2015", ban="no consta"),
    dict(
        id="publicidad-institucional", number="S/DC/0584/16", page="sdc058416", follow="vs058416", doc="2005028_2", date="2018-05-03",
        name="Campañas de publicidad del Gobierno", start="2014-12", end="2016-05", scope="publicos", cartel=True,
        what="Las agencias que compiten por las campañas de publicidad de la Administración del Estado compartieron información para repartirse los contratos.",
        buyers="Ministerios y organismos del Estado, a través del Acuerdo Marco 50/2014", buyer_nifs=[], activity="publicidad", cpv=["7934"],
        quotes=[("lo que declara", "consistente en el intercambio de información tendente al reparto de licitaciones convocadas en ejecución del Acuerdo Marco"),
                ("qué contratos", "para la materialización de las campañas de publicidad institucional de la Administración General del Estado")],
        dates="desde al menos el 26 de diciembre del año 2014 hasta el 25 de mayo del año 2016", ban="no consta",
        extra=["La decisión declaró responsable a otra agencia, Media by Design Spain, S.A., con una multa de 0 €, y la Audiencia Nacional anuló esa declaración. No la contamos entre las multadas."],
        extra_quotes=["MEDIA BY DESIGN SPAIN, S.A.: 0 euros", ("5054371", "Anular la referida resolución en cuanto declaró responsable de la referida infracción a la entidad actora")]),
    dict(
        id="transporte-escolar-baleares", number="S/DC/0512/14", page="sdc051214", follow="vs051214", doc="1569240_2", date="2017-03-09",
        name="Autobuses escolares de Baleares", start="2004-10", end="2017-03", scope="publicos", cartel=True, autonomos=1,
        what="Las empresas de autobuses y su federación fijaron precios mínimos y se repartieron las rutas escolares que sacó a concurso el Gobierno balear en 2005 y 2013.",
        buyers="Gobierno de las Illes Balears", buyer_nifs=["S0711001H"], activity="transporte escolar", cpv=["60"], title_rx="escolar",
        quotes=[("lo que declara", "por los acuerdos de fijación de precios mínimos y reparto de las rutas escolares de las licitaciones públicas convocadas en 2005 y 2013 por el Gobierno Balear")],
        dates="desde octubre de 2004 hasta la actualidad", ban="no consta",
        why_plain="La Audiencia Nacional anuló casi todas las multas en 2022 por cómo se había delimitado el mercado. Desde diciembre de 2023 el Supremo ha revocado esas anulaciones y ha devuelto los casos para que la Audiencia vuelva a decidir.",
        extra=["La misma decisión sanciona otras dos infracciones, sobre tarifas y sobre transporte privado. Aquí contamos la de los concursos de rutas escolares."]),
    dict(
        id="transporte-fondos", number="S/DC/0555/15", page="sdc055515", follow="vs055515", doc="1026369_2", date="2016-11-10",
        name="Transporte de dinero en furgones blindados", start="2008", end="2015-02", scope="publicos y privados", cartel=False,
        what="Prosegur y Loomis se repartieron los contratos de recogida y transporte de dinero de empresas públicas, como el metro de Madrid, y de bancos y comercios.",
        buyers="Metro de Madrid, Transports Metropolitans de Barcelona, Renfe Operadora, Correos, Aena y Euskotren, además de bancos y comercios", buyer_nifs=[], activity="transporte y recuento de dinero", cpv=["79713"],
        quotes=[("lo que declara", "para el reparto del mercado de servicios de transporte y manipulación de fondos en España"),
                ("en qué contratos", "Este tipo de reparto se ha llevado a cabo, principalmente, en los contratos con entidades públicas y privadas que prefieren, por norma general, diversificar el contrato para que sus servicios sean prestados por dos empresas"),
                ("cómo", "la coordinación de ofertas entre LOOMIS y PROSEGUR en los procedimientos de licitación")],
        dates="se ha llevado a cabo desde, al menos, desde el año 2008 y hasta, al menos, febrero del año 2015", ban="no consta",
        why_plain="La Audiencia Nacional anuló las dos multas en junio de 2022: no vio probado que las dos empresas siguieran un plan común y admitió otras explicaciones, como las normas laborales del sector.",
        why=("4287108_0", "esta Sala concluye que la CNMC no ha acreditado que las conductas imputadas se hayan realizado en ejecución de un plan común y concertado")),
    dict(
        id="mudanzas", number="S/DC/0544/14", page="sdc054414", follow="vs054414", doc="963712_0", date="2016-09-06",
        name="Mudanzas internacionales", start="1997-01", end="2014-11", scope="publicos y privados", cartel=True,
        what="Las empresas de mudanzas internacionales pactaban quién ganaba cada traslado y las demás presentaban presupuestos más caros de acompañamiento. La mayoría de los clientes eran administraciones.",
        buyers="Sobre todo administraciones públicas, como los ministerios de Defensa y Exteriores", buyer_nifs=[], activity="mudanzas", cpv=["98392", "6312", "6310"],
        quotes=[("a quién perjudicó", "siendo sumamente perjudicial para las entidades convocantes de dichas licitaciones, mayoritariamente Administraciones Públicas, repercutiendo por tanto el perjuicio realizado a los contribuyentes")],
        dates="entre enero de 1997 y hasta noviembre de 2014", ban="mencionada"),
    dict(
        id="desvios-ferroviarios", number="S/DC/0519/14", page="sdc051914", follow="vs051914", doc="958189_0", date="2016-06-30",
        name="Desvíos de tren", start="1999-07", end="2014-10", scope="publicos", cartel=False,
        what="Los cuatro fabricantes de desvíos ferroviarios se presentaban juntos, en una unión temporal, a los concursos de ADIF.",
        buyers="ADIF (antes GIF)", buyer_nifs=["Q2801660H", "Q2802152E"], activity="desvíos ferroviarios", cpv=["3494", "4523411"],
        quotes=[("lo que declara", "en relación con el suministro de desvíos ferroviarios en los procedimientos de contratación convocados por GIF/ADIF")],
        dates="desde el 1 de julio de 1999 y hasta al menos el 7 de octubre de 2014", ban="no consta",
        why_plain="La Audiencia Nacional anuló las cuatro multas: entendió probado que las empresas necesitaban presentarse juntas para poder atender los pedidos.",
        extra=["Según la decisión, la unión temporal de las cuatro se llevó 37 de los 50 contratos que adjudicó ADIF entre 1999 y 2014."],
        extra_quotes=["De los 50 contratos adjudicados por GIF/ADIF en el periodo investigado (1999 a 2014), 37 (el 74%) de ellos han sido adjudicados a la UTE"]),
    dict(
        id="construcciones-modulares", number="S/0481/13", page="s048113", follow="vs048113", doc="777058_1", date="2015-12-03",
        name="Aulas y casetas prefabricadas", start="2008", end="2013-05", scope="publicos y privados", cartel=True,
        what="Fabricantes de módulos prefabricados, como los de los colegios en barracones, se repartieron concursos y clientes y fijaron precios.",
        buyers="Organismos públicos, sobre todo de educación, y clientes privados", buyer_nifs=[], activity="edificios prefabricados", cpv=["4421"],
        quotes=[("lo que declara", "reparto de las licitaciones convocadas por operadores públicos y privados")],
        dates="desde 2008 hasta abril de 2013, con efectos hasta junio de 2014", ban="mencionada",
        extra=["La decisión multa también a Arlan, S.A., pero no le atribuye el reparto de concursos sino el de clientes; por eso no la contamos."]),
    dict(
        id="residuos", number="S/0429/12", page="s042912", follow="vs042912", doc="561162_0", date="2015-01-08",
        name="Gestión de residuos", start="1999", end="2013", scope="publicos y privados", cartel=False,
        what="La CNMC multó a las grandes empresas de residuos y a tres asociaciones por repartirse clientes, públicos y privados.",
        buyers="Ayuntamientos y otros organismos, y clientes privados", buyer_nifs=[], activity="recogida y tratamiento de residuos", cpv=["905", "906"],
        quotes=[("lo que declara", "acuerdos de reparto de clientes públicos y privados")],
        dates="Conductas desarrolladas en Cataluña entre los años 1999 y 2013", ban="no consta",
        fines_doc="2917115_0",
        why=("1985331_0", "no se ha acreditado, en definitiva, que las entidades sancionadas hayan cometido la infracción única y continuada que se les imputa"),
        why_plain="La Audiencia Nacional anuló las 43 multas: la CNMC no había probado que todas las empresas formaran parte de un mismo plan."),
    dict(
        id="rodamientos-renfe", number="S/0453/12", page="s045312", follow="vs045312", doc="541790_1", date="2014-12-04",
        name="Rodamientos de los trenes de Renfe", start="2004", end="2011", scope="publicos", cartel=True,
        what="Los fabricantes de rodamientos se repartieron los suministros a Renfe y fijaron los precios.",
        buyers="Renfe", buyer_nifs=["Q2801659J", "A86868189", "A86868239", "A86868114"], activity="rodamientos y piezas de tren", cpv=["4444", "34631"],
        quotes=[("lo que declara", "consistente en la fijación de precios y reparto de mercado desde 2004 hasta 2011"),
                ("qué concursos", "las licitaciones para el suministro de rodamientos para vehículos ferroviarios")],
        dates="desde 2004 hasta 2011", ban="no consta"),
    dict(
        id="material-campamento", number="S/0423/12", page="s042312", follow="vs042312", doc="400071_1", date="2013-12-26",
        name="Material de campamento del Ejército", start="2011", end="2011", scope="publicos", cartel=False,
        what="Dos empresas coordinaron sus ofertas en un concurso del Ejército de Tierra para comprar calentadores de tiendas de campaña.",
        buyers="Ejército de Tierra", buyer_nifs=["S2800811H"], activity="calefacción y material de campamento", cpv=["3952", "4442", "3971", "397", "425"],
        quotes=[("qué concurso", "“adquisición de diverso material de campamento”")],
        dates="2 0911 2011 0173 00", ban="no consta"),
    dict(
        id="asfaltado-burgos", number="S/0385/11", page="s038511", follow="vs038511", doc="324111_1", date="2013-04-30",
        name="Asfaltado de una carretera de Burgos", start="2009", end="2009", scope="publicos", cartel=False,
        what="Una constructora fue multada por pactar en secreto quién ganaba el arreglo de una carretera de Burgos.",
        buyers="Provilsa, empresa pública de la Junta de Castilla y León", buyer_nifs=[], activity="obras en carreteras", cpv=["45233"],
        quotes=[("lo que declara", "consistente en acordar de forma secreta el vencedor y la modificación de las ofertas económicas a presentar en licitaciones públicas")],
        dates="convocada el 5 de marzo de 2009", ban="no consta"),
    dict(
        id="sobres-electorales", number="S/0316/10", page="s031610", follow="vs031610", doc="315637_1", date="2013-03-25",
        name="Sobres electorales", start="1977", end="2010", scope="publicos y privados", cartel=True,
        what="Los fabricantes de sobres se repartieron los concursos de los sobres para votar desde las primeras elecciones de la democracia, además de clientes privados y precios.",
        buyers="Ministerio del Interior y comunidades autónomas, en las elecciones", buyer_nifs=[], activity="sobres", cpv=["30199230"],
        quotes=[("lo que declara", "por su participación en el acuerdo de reparto de las licitaciones de sobres electorales, desde 1977 hasta junio de 2009")],
        dates="desde 1977 hasta 2010", ban="no consta"),
    dict(
        id="asfaltos-cantabria", number="S/0329/11", page="s032911", follow="vs032911", doc="311270_1", date="2013-03-08",
        name="Asfaltos de Cantabria", start="1998", end="2011-04", scope="publicos", cartel=True,
        what="Once empresas se repartieron durante trece años los concursos de asfaltado de carreteras y calles de Cantabria.",
        buyers="Gobierno de Cantabria, ayuntamientos y otros organismos de la región", buyer_nifs=["S3933002B"], same="Gobierno de Cantabria", activity="obras en carreteras", cpv=["45233"],
        quotes=[("lo que declara", "una infracción del artículo 1 de la LDC, desde 1998 a 2011"), ("a quién afectó", "una incidencia directa sobre los presupuestos públicos y por tanto sobre los contribuyentes")],
        dates="desde el año 1998 hasta abril de 2011", ban="no consta"),
    dict(
        id="transporte-las-palmas", number="SACAN/0012/11", page="sacan001211", follow="", doc="232482_0", date="2012-10-25",
        name="Autobuses para el Ayuntamiento de Las Palmas", start="2010", end="2010", scope="publicos", cartel=False, autonomos=1,
        what="Tres transportistas presentaron ofertas idénticas a un concurso del Ayuntamiento de Las Palmas de Gran Canaria.",
        buyers="Ayuntamiento de Las Palmas de Gran Canaria", buyer_nifs=["P3501700C"], activity="transporte por carretera", cpv=["60"],
        quotes=[("qué ocurrió", "sobre la presentación de tres ofertas idénticas con precios muy inferiores a los de licitación")],
        dates="expediente de contratación 449/10", ban="no consta"),
    dict(
        id="asfaltos", number="S/0192/09", page="s019209", follow="vs019209", doc="97074_1", date="2011-10-26",
        name="Asfaltos de León, Burgos y País Vasco", start="2007-02", end="2009-10", scope="publicos y privados", cartel=True,
        what="Doce empresas se repartieron el mercado del asfalto en León, Burgos y el País Vasco.",
        buyers="Administraciones y clientes privados de León, Burgos y País Vasco", buyer_nifs=[], activity="obras en carreteras", cpv=["45233"],
        quotes=[("lo que declara", "consistente en haber acordado y ejecutado el reparto del mercado de las Mezclas Bituminosas en Caliente (MBC)"),
                ("para quién", "obras de clientes particulares y Administraciones Públicas")],
        dates="desde febrero de 2007 hasta, al menos, octubre de 2009", ban="no consta"),
    dict(
        id="licitaciones-carreteras", number="S/0226/10", page="s022610", follow="vs022610", doc="99378_1", date="2011-10-19",
        name="Concursos de asfaltado de 2009", start="2008-12", end="2009-06", scope="publicos", cartel=True,
        what="Cuarenta y seis empresas pactaron en reuniones las rebajas que ofrecerían en concursos para asfaltar carreteras del Estado y de comunidades.",
        buyers="Ministerio de Fomento, comunidades y otros organismos", buyer_nifs=["S2817015G"], same="Dirección General de Carreteras, entonces en Fomento", activity="obras en carreteras", cpv=["45233", "50230"],
        quotes=[("lo que declara", "la coordinación de sus comportamientos competitivos para alterar el resultado de las licitaciones públicas de conservación, mejora, refuerzo, renovación, rehabilitación de firmes y plataformas y, en particular, el importe de las bajas presentadas a dichas licitaciones")],
        dates="16 de diciembre de 2008", ban="no consta"),
    dict(
        id="residuos-sanitarios", number="S/0014/07", page="s001407", follow="vs001407", doc="33669_1", date="2010-01-18",
        name="Residuos de hospitales", start="1997", end="2007", scope="publicos", cartel=False,
        what="Cuatro empresas se repartieron los hospitales públicos a los que recogían los residuos sanitarios.",
        buyers="Servicios de salud y hospitales públicos", buyer_nifs=[], activity="residuos sanitarios", cpv=["9052"],
        quotes=[("lo que declara", "consistente en un acuerdo para repartirse los clientes públicos del mercado de gestión de residuos sanitarios")],
        dates="se extiende desde, al menos, el año 1997", ban="no consta"),
]

BAN = {
    "fijada": "La fija la propia decisión",
    "remitida": "La remite a la Junta Consultiva",
    "mencionada": "La menciona, sin aplicarla",
    "no consta": "No habla de ella",
}
# Infringements that ended before this day are outside the ban (Communication 1/2023 of the CNMC, BOE-A-2023-15272).
BAN_FROM = "2015-10-22"

# Decisions left out that a reader may expect to find here, with the case page and the point of the rule they do not meet.
EXCLUDED = [
    ("S/DC/0612/17", "sdc061217", "Montaje y mantenimiento industrial", "2019-10-01", "Los contratos repartidos eran de empresas privadas."),
    ("S/DC/0504/14", "sdc050414", "Pañales para adultos", "2016-05-26", "El acuerdo fijó el precio que la sanidad pública pagaba en las farmacias. No repartió concursos: buscaba que no los hubiera."),
    ("S/0404/12", "s040412", "Alquiler de coches en aeropuertos", "2014-01-02", "Las empresas compartieron información. No se repartieron contratos públicos."),
    ("S/0383/11", "s038311", "Ambulancias de Cuenca", "2013-07-23", "El mercado que se repartieron era el de los clientes privados."),
    ("S/0356/11", "s035611", "Tarifas de ingeniería", "2013-06-04", "Fue una recomendación de precios de un colegio y una asociación, no un acuerdo entre competidores en un concurso."),
    ("SAMAD/01/2011", "samad012011", "Arquitectos y vivienda municipal de Madrid", "2012-07-16", "Fue una recomendación de un colegio profesional, no un acuerdo entre competidores en un concurso."),
]

# Decisions that speak a lot of tenders and are not about public ones. Read in the text of each decision; carteles_cases.py --screen
# leaves them out, so that whatever it lists has not been read yet. page -> whose contracts they were, or what the conduct was.
LOOKED = {
    "sdc056215": "medium-voltage cables: projects of power companies and other private clients", "sdc054515": "ready-mix concrete in Asturias: clients are builders",
    "s047313": "concrete poles: tenders of telephone and power companies", "s025110": "fruit boxes: tenders of farming cooperatives", "sdc052514": "cement and concrete: clients are builders",
    "sdc057816": "business couriers: «licitaciones convocadas por empresas privadas»", "s000121": "auction site of the court agents: prices set by their professional council",
    "sdc051114": "agreement between Renfe and Deutsche Bahn on rail freight, no tender", "sdc059416": "school books: code of conduct of the publishers' association", "s028710": "post-tensioning: clients are builders",
    "s001321": "sales conditions between Amazon and Apple", "sdc050514": "car dealers: discounts to private buyers", "s010308": "standard clauses of the fairground association for the towns, no tender shared out",
}

# Case files opened and not decided on the retrieval date. No finding yet: companies are not named.
OPEN = [
    ("S/0004/25", "s000425", "Concursos de obras en Cantabria", "2026-03-13"),
    ("S/0015/25", "s001525", "Concursos de servicios de ingeniería", "2026-01-29"),
    ("S/0017/25", "s001725", "Transporte de viajeros en Castilla-La Mancha", "2026-10-01"),
]

# Decisions in which the CNMC itself fixed the scope and length of a ban, whatever the conduct.
BANS_FIXED = [
    dict(number="S/0011/23", page="s001123", doc="6102006", date="2025-07-30", who="Eólica del Alfoz, S.L.", months="6", tenders=False,
         about="abuso de posición de dominio en la conexión de parques eólicos",
         quote="para contratos de obras, suministros y servicios relativos a la consultoría, construcción, operación, explotación y mantenimiento de parques eólicos y sus equipos con una duración de 6 meses"),
    dict(number="S/0015/23", page="s001523", doc="6308796", date="2025-12-03", who="I.C.O.N. Europe, S.L.", months="5", tenders=False,
         about="precios de reventa de productos de peluquería",
         quote="imponer la prohibición de contratar por un periodo de 5 meses"),
    dict(number="S/0001/23", page="s000123", doc="6507902", date="2025-12-10", who="Viajes El Corte Inglés, Nautalia y Ávoris Retail (6 meses) e IAG7 (3 meses)", months="6 y 3", tenders=True,
         about="reparto de concursos de viajes del Banco de España y la Universidad Complutense",
         quote="durante un plazo de 6 meses para NAUTALIA, VECI y ÁVORIS RETAIL, y durante un plazo de 3 meses para IAG7"),
    dict(number="S/0006/23", page="s000623", doc="6329405", date="2025-12-11", who="UFD Distribución Electricidad, S.A.", months="4", tenders=False,
         about="abuso de posición de dominio con los contadores eléctricos",
         quote="se considera apropiado fijar un alcance temporal de 4 meses"),
    dict(number="S/0011/22", page="s001122", doc="6522375", date="2026-01-28", who="Tres sociedades de Repsol", months="6", tenders=False,
         about="abuso de posición de dominio con los precios de carburantes",
         quote="en las licitaciones para el suministro de combustibles para automoción Gasóleo A por un periodo de seis (6) meses"),
]

# Days in which the ban of S/0001/23 was registered for Viajes El Corte Inglés, according to the ruling 1014/2026 quoted below.
BAN_WINDOW = ("2025-12-15", "2026-06-14")

# What happened to that ban, day by day: day, words for the page, document and literal words that prove them.
TACRC = "tacrc-1014-2026.pdf"
BAN_STORY = [
    ("2025-12-10", "La CNMC multa a las cuatro agencias y fija la prohibición: seis meses para Viajes El Corte Inglés, Nautalia y Ávoris; tres para IAG7.", "6507902",
     "durante un plazo de 6 meses para NAUTALIA, VECI y ÁVORIS RETAIL, y durante un plazo de 3 meses para IAG7"),
    ("2025-12-15", "Empieza a contar la de Viajes El Corte Inglés en el registro oficial. Tenía que acabar el 14 de junio de 2026.", TACRC, "con fecha de inicio el 15 de diciembre de 2025 y vencimiento el 14 de junio de 2026"),
    ("2026-01-12", "El Consejo General del Poder Judicial la excluye por ese motivo de su concurso de viajes. Era la única empresa que se había presentado.", TACRC,
     "La única empresa que presentó proposición fue VIAJES EL CORTE INGLÉS, S.A. El 12 de enero de 2026, la Mesa de Contratación del Consejo General del Poder Judicial procedió a la apertura"),
    ("2026-01-14", "El registro anota que la prohibición queda suspendida de forma cautelar, con efecto desde el primer día.", TACRC,
     "El 14 de enero de 2026, la Subdirección General de Clasificación de Contratistas y Registro de Contratos procedió a inscribir en el ROLECE la suspensión cautelar"),
    ("2026-01-21", "El Consejo declara desierto el concurso.", TACRC, "El 21 de enero de 2026, el Órgano de Contratación del Consejo General del Poder Judicial dictó resolución por la que declaró desierto el procedimiento"),
    ("2026-06-11", "El Tribunal Administrativo Central de Recursos Contractuales da la razón a la empresa.", TACRC, "Único. Estimar el recurso interpuesto por"),
]

# Public lists of banned companies kept by regions, as read on the retrieval date: region, day of the list, bans in it, bans under
# article 71.1.b, note. The list of Andalusia is a scanned PDF, read page by page.
REGIONS = [
    ("Andalucía", "andalucia-prohibiciones.pdf", "2026-11-12", 25, "Condenas penales, contratos resueltos, ofertas retiradas y declaraciones falsas."),
    ("Aragón", "aragon-prohibiciones.html", "2026-12-23", 19, "Las declararon la Dirección General de Trabajo, la Vicepresidencia del Gobierno de Aragón y un ayuntamiento."),
]

# Texts quoted on the ban page: key -> (file in enlaces/ or document stem, where, literal words). The build checks each one.
LAW = {
    "causa": ("lcsp.html", "Ley 9/2017, art. 71.1.b", "Haber sido sancionadas con carácter firme por infracción grave en materia profesional que ponga en entredicho su integridad, de disciplina de mercado, de falseamiento de la competencia"),
    "directa": ("lcsp.html", "Ley 9/2017, art. 72.2", "se apreciará directamente por los órganos de contratación, cuando la sentencia o la resolución administrativa se hubiera pronunciado expresamente sobre su alcance y duración"),
    "efectos": ("lcsp.html", "Ley 9/2017, art. 73.3", "producirán efectos desde la fecha en que devinieron firmes la sentencia o la resolución administrativa en los casos en que aquella o esta se hubieran pronunciado sobre el alcance y la duración de la prohibición"),
    "quien": ("lcsp.html", "Ley 9/2017, art. 72.3", "corresponderá al Ministro de Hacienda y Función Pública previa propuesta de la Junta Consultiva de Contratación Pública del Estado"),
    "salida": ("lcsp.html", "Ley 9/2017, art. 72.5", "acredite el pago o compromiso de pago de las multas e indemnizaciones fijadas por sentencia o resolución administrativa"),
    "maximo": ("lcsp.html", "Ley 9/2017, art. 72.6", "el plazo de duración no podrá exceder de tres años"),
    "reloj": ("lcsp.html", "Ley 9/2017, art. 72.7", "no podrá iniciarse si hubiesen transcurrido más de tres años contados a partir de las siguientes fechas: a) Desde la firmeza de la resolución sancionadora"),
    "registro": ("lcsp.html", "Ley 9/2017, art. 73.2", "se comunicará sin dilación para su inscripción al Registro Oficial de Licitadores y Empresas Clasificadas del Sector Público"),
    "desde": ("comunicacion-1-2023.html", "Comunicación 1/2023 de la CNMC, apartado 17", "no era aplicable para aquellas infracciones que habían finalizado con anterioridad al 22 de octubre de 2015"),
    "certificado": ("hacienda-prohibiciones.html", "Ministerio de Hacienda, página de prohibiciones de contratar", "pueden ser consultadas en su certificado de inscripción en el ROLECE"),
    "supremo": ("3768649_1", "Tribunal Supremo, 14 de septiembre de 2021, recurso 6372/2020", "siendo necesario un acto administrativo que determine su alcance y duración para que la prohibición despliegue sus efectos"),
    "primero": ("6507902", "Decisión S/0001/23, apartado 518", "el primero en el que la CNMC fija el concreto alcance y duración de la prohibición de contratar"),
    "ninguno": ("anuario-cnmc-prohibicion.pdf", "Artículo de un letrado de la CNMC en el Anuario de la Competencia", "no se conoce que la JCCPE haya dado inicio a ninguno de los procedimientos ad hoc hasta ahora"),
    "alemania": ("alemania-registro.html", "Ley alemana del Registro de Competencia (WRegG), art. 6.1", "in a public procurement procedure involving an estimated order value, excluding value-added tax, of EUR 30,000 or more"),
    "anotadas": ("alemania-registro.html", "Ley alemana del Registro de Competencia (WRegG), art. 2.2", "are entered in the Competition Register if a minimum fine of fifty thousand euros has been imposed"),
    "directiva": ("directiva-2014-24.html", "Directiva 2014/24/UE, art. 57.4.d", "indicios suficientemente plausibles de que el operador económico ha llegado a acuerdos con otros operadores económicos destinados a falsear la competencia"),
    "suspension": ("blog-cnmc-suspension.html", "Blog de la CNMC, 29 de diciembre de 2022", "la adopción de las medidas cautelares que suspenden el pago de una multa no significa que se anule la sanción de la CNMC"),
    "inscrita": ("tacrc-1014-2026.pdf", "Tribunal Administrativo Central de Recursos Contractuales, resolución 1014/2026", "con fecha de inicio el 15 de diciembre de 2025 y vencimiento el 14 de junio de 2026"),
    "suspendida": ("tacrc-1014-2026.pdf", "Tribunal Administrativo Central de Recursos Contractuales, resolución 1014/2026", "procedió a inscribir en el ROLECE la suspensión cautelar de la prohibición de contratar acordada en favor de VIAJES EL CORTE INGLÉS, S.A., con efectos desde la fecha de origen de esta (15 de diciembre de 2025)"),
}


# The six groups fined over the civil works tenders (S/0021/20) also have a company fined over road maintenance (S/0013/19).
# group, company and words of the first decision, company and words of the second.
SAME_GROUP = [
    ("Acciona", "Acciona Construcción, S.A.", "ACCIONA CONSTRUCCIÓN es una sociedad del grupo ACCIONA", "Acciona Mantenimiento de Infraestructuras, S.A.", "DE INFRAESTRUCTURAS, S.A. y solidariamente a su matriz ACCIONA, S.A."),
    ("ACS", "Dragados, S.A.", "DRAGADOS es una de las compañías cabeceras del grupo empresarial ACS", "API Movilidad, S.A.", "API MOVILIDAD, S.A. y solidariamente a su matriz ACTIVIDADES DE CONSTRUCCIÓN Y SERVICIOS, S.A."),
    ("FCC", "FCC Construcción, S.A.", "FCC CONSTRUCCIÓN es la sociedad cabecera del área de construcción del grupo empresarial FCC", "Mantenimiento de Infraestructuras, S.A.", "MANTENIMIENTO DE INFRAESTRUCTURAS, S.A. y solidariamente a su matriz FOMENTO DE CONSTRUCCIONES Y CONTRATAS, S.A."),
    ("Ferrovial", "Ferrovial Construcción, S.A.", "FERROVIAL es la sociedad del grupo empresarial FERROVIAL, S.A.", "Ferroser Infraestructuras, S.A.", "FERROSER INFRAESTRUCTURAS, S.A. y solidariamente a su matriz FERROVIAL SERVICIOS, S.A."),
    ("OHL", "Obrascón Huarte Lain, S.A.", "OHL es la cabecera de un grupo de empresas", "Asfaltos y Construcciones Elsan, S.A.", "ELSAN y solidariamente a su matriz OBRASCÓN HUARTE LAÍN, S.A."),
    ("Sacyr", "Sacyr Construcción, S.A.", "SACYR CONSTRUCCIÓN es la principal filial del grupo empresarial SACYR", "Sacyr Conservación, S.A.U.", "SACYR CONSERVACIÓN S.A.U. y solidariamente a su matriz SACYR, S.A."),
]


def by_id() -> dict[str, dict]:
    return {c["id"]: c for c in CASES}
