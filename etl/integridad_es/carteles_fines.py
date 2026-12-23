"""Companies fined in each case, and what the courts did with each fine. Read by hand from the decisions and rulings;
carteles_build.py checks every line against the text of those documents and stops if one does not match.

One line per company and case:

    name | tax number | fine | after leniency | status | fine today | appeals | note

fine            euros of the decision, one amount per infringement joined by "+"
after leniency  only when a leniency application lowered it (arts. 65 and 66 of the Competition Act)
status          C  a court dismissed the appeal against the fine
                R  a court lowered it: "fine today" is the amount the CNMC set afterwards, or "?" when it is not published
                A  a court annulled it (or the CNMC withdrew it after a ruling)
                D  annulled, and the Supreme Court later quashed that ruling and sent the case back; no new ruling yet
                S  the case page shows no ruling: it does not say whether the company appealed
                U  the case page has rulings without the name of the company, so its result cannot be known
                E  exempt from paying as the first to report the cartel
appeals         numbers of the rulings that decide the status, as written on the case page (oldest first)

Legal persons only. Sole traders fined as companies are counted in carteles_catalog (`autonomos`), never named; executives
fined under art. 63.2 are neither named nor counted.

The tax number is the one under which the same company appears in the contracts database. Empty: no contract under that
name since 2024, or the match is not certain.
"""
from __future__ import annotations

FINES = {
    "residuos-sanitarios": """
Consenur, S.A.|B86208824|4400000||R|2200000|180/2010 228/2013|Hoy SRCL Consenur, S.L.U.
Cespa Gestión de Residuos, S.A.|A59202861|2000000||R|569925.92|204/2010|La Audiencia Nacional anuló además otra multa suya de 600.000 € por un pacto de no competencia, que no era de contratos públicos.
Interlun, S.L.|B10129112|445000||R|56365.83|6/202/2010 3166/2014|
Sistemas Integrales Sanitarios, S.A.||200000||A||197/2010|
""",
    "licitaciones-carreteras": """
Alario Obra Civil, S.L.||100000||C||6/695/2011|
Álvaro Villaescusa, S.A.|A16134629|1163180||A||6/555/2011 650/2013|
Arcebansa, S.A.||1032455||C||836/2013 6/030/2017|El Supremo obligó a recalcular la multa y la CNMC fijó la misma cifra.
Ascan Empresa Constructora y de Gestión, S.A.|A39052824|1218525||C||2793/2013 6/066/2016|El Supremo obligó a recalcular la multa y la CNMC fijó la misma cifra.
Asfaltos de León, S.A.||1102500||U|||
Asfaltos Guerola, S.A.||432110||A||6/584/2011|
Asfaltos Los Santos, S.A.|A06136154|100000||U|||
Asfaltos y Construcciones Elsan, S.A.|A81940371|2353115||R|1204151|6/658/2011 844/2013|
Becsa, S.A.|A46041711|717965||R|?|1306/2013 6/517/2018|La Audiencia Nacional ordenó en 2022 volver a calcular la multa; la página no publica la cifra nueva.
Campezo Asfaltos de Castilla y León, S.L.||100000||C||6/557/2011|Antes Oscal Obras y Servicios, S.L.
Ceyd, S.A.||115245||A||6/666/2011|
Compañía General de Hormigones y Asfaltos, S.A.||95000||C||6/691/2011|
Conalvi, S.L.||209070||C||6/677/2011|
Conrado Jiménez e Hijos, S.A.||138770||U|||
Construcción Integral de Firmes CPA, S.A.||100000||U|||
Construcciones y Obras Llorente, S.A.|A47015409|417280||A||6/642/2011|Collosa.
Constructora Hormigones Martínez, S.A.|A28582013|5055380||R|790975.93|1858/2013|Hoy CHM Obras e Infraestructuras, S.A.
Contratas Iglesias, S.A.|A33048505|232660||A||6/556/2011|
Copisa Constructora Pirenaica, S.A.|A08436107|1131625||C||6/674/2011 1991/2014|
Cyes Infraestructuras, S.A.|B83390070|130395||C||6/643/2011|Antes Construcciones y Estudios, S.A.
Ecoasfalt, S.A.|A81055279|1428945||C||2012/2013 6/363/2020|El Supremo confirmó la multa en 2015. En 2025 la Audiencia Nacional anuló el requerimiento de pago: la multa había prescrito a los cuatro años.
Eiffage Infraestructuras, S.A.|A41441122|890620||C||6/654/2011 2546/2013|
Emilio Bolado, S.L.||287880||U|||
EOC de Obras y Servicios, S.A.|A92060003|742075||C||4422/2012|
Europea de Asfaltos, S.A.||100000||R|87486|2549/2013 6/547/2016|
Excavaciones Saiz, S.A.||127580||C||6/689/2011|
Extraco Construccions e Proxectos, S.A.|A32002644|1084430||C||487/2013|
Gévora Construcciones, S.A.|A06006571|3172395||R|1603475|1036/2013 6/109/2018|La página de la CNMC anota la sentencia del Supremo como desestimada; el texto dice que la estima y anula la cuantía.
Misturas Obras e Proxectos, S.A.|A32118705|1601900||R|964008|1571/2013 6/367/2016 7479/2018|
Obras Hergón, S.A.|A47019310|555960||C||6/641/2011|
Obras, Caminos y Asfaltos, S.A.|A32212375|5551455||C||3854/2013 6/215/2016|La multa se volvió a calcular tras las sentencias y quedó en la misma cifra.
Obrascón Huarte Lain, S.A.|A48010573|276855||C||6/661/2011 1403/2014|
Ovisa Pavimentos y Obras, S.L.|B15016207|100000||C||6/687/2011 3853/2013|El Supremo no admitió su recurso; la estimación que anota la página es para Probisa, que recurrió a la vez.
Padelsa Infraestructuras, S.A.|A28780732|288340||C||6/631/2011|Antes Pavimentos del Sureste, S.A.
PAS Infraestructuras y Servicios, S.L.||2136225||R|1415493|2010/2013|
Pavasal Empresa Constructora, S.A.|A46015129|1859885||R|892698|649/2013|
Pavimentos Asfálticos de Castilla, S.A.|A05010285|946235||R|874955|496/2013|
Pavimentos Barcelona, S.A.|A08348039|787650||C||2549/2013 6/547/2016|El Supremo obligó a recalcular la multa y la CNMC fijó la misma cifra.
Probisa Tecnología y Construcción, S.L.|A28105120|954200||R|910720|3853/2013 6/453/2016|
Rafael Morales, S.A.||1146215||U|||
Servicios y Obras del Norte, S.A.|A39044912|449200||U|||
Sociedad Anónima de Betunes y Firmes||100000||A||6/688/2011|
Sorigué, S.A.|A25007832|1772695||C||720/2013 6/801/2017|El Supremo obligó a recalcular la multa y la CNMC fijó la misma cifra.
Tebycón, S.A.||1118165||C||6/681/2011|
Trabajos Bituminosos, S.L.|B28114957|503100||C||6/687/2011 3853/2013|El Supremo no admitió su recurso; la estimación que anota la página es para Probisa, que recurrió a la vez.
Vías y Construcciones, S.A.|A28017986|105960||C||679/2011|La Audiencia Nacional obligó a recalcular la multa y la CNMC fijó la misma cifra.
""",
    "asfaltos": """
Campezo Asfaltos de Castilla y León, S.L.||866535||R|514282|6/560/2011|Antes Oscal Obras y Servicios, S.L.
Campezo Construcción, S.A.U.||7036341||A||6/560/2011|
Guipasa, S.A.||3660471||A||4324/2011|La CNMC retiró la multa en 2015, después de que el Supremo anulara la inspección en la que se basaba.
Tebycón, S.A.||294117||R|203873|6/680/2011|
Conalvi, S.L.||82476||S|||
Compañía General de Hormigones y Asfaltos, S.A.||524644||C||6/686/2011|La Audiencia Nacional obligó a recalcular la multa y la CNMC fijó la misma cifra.
Asfaltos Vidal Ferrero, S.L.|B24081663|595154||R|208042|6/713/2011 6/479/2014 6/456/2018|
Aglomerados León, S.L.|B24436065|479446||R|155063|6/715/2011 6/371/2014|
Construcciones y Obras Llorente, S.A.|A47015409|238904||R|108178|6/640/2011 6/452/2014 6/421/2018|Collosa.
Tecnología de la Construcción, S.A.||564245||S|||Teconsa.
Excavaciones y Transportes Orsa, S.L.|B31065212|2065590||A||6/714/2011|La CNMC retiró la multa en 2015, después de que el Supremo anulara la inspección en la que se basaba.
Construcciones Públicas Coprisa, S.A.||250465||A||6/559/2011|
""",
    "transporte-las-palmas": """
Autobuses Turísticos Canarios, S.A.||43800||R|?|6/743/2012|La Audiencia Nacional ordenó volver a calcular la multa; la página no publica la cifra nueva.
Transportes Antonio Díaz Hernández, S.L.|B35062926|292600||R|?|6/703/2012|La Audiencia Nacional ordenó volver a calcular la multa; la página no publica la cifra nueva.
""",
    "asfaltos-cantabria": """
Aglomerados de Cantabria, S.A.||307728||S|||
Emilio Bolado, S.L.||2563920||S|||
Arruti Santander, S.A.|A39040191|1459160||R|870697|6/158/2013 2748/2014 6/039/2018|
Ascan Empresa Constructora y de Gestión, S.A.|A39052824|2292240||C||6/198/2013 3259/2014 6/038/2018|La multa se volvió a calcular tras las sentencias y quedó en la misma cifra.
Asfin Cantabria, S.L.|B39523956|595600||S|||
Servicios y Obras del Norte, S.A.|A39044912|4399910||R|768833|6/197/2013 3668/2014|
Cuevas Gestión de Obras, S.L.|B39029798|335030||R|21912|6/195/2013|
Infraestructuras del Norte, S.L.||86080||S|||
Construboc 2002, S.L.||129050||S|||
Hermanos Torres Roiz, S.L.||93460||R|14133|6/146/2013|
Siecsa Construcción y Servicios, S.A.|A39015169|3827310||R|1555420|6/157/2013 3078/2016 6/041/2020|
""",
    "sobres-electorales": """
Andaluza de Papel, S.A.||166779||R|141090|6/211/2013 6/347/2018|
Antalis Envelopes Manufacturing, S.L.||7826650|4695990|R|290928|6/218/2013|
Argansobre, S.A.||329944||R|209064|6/228/2013|
Emilio Domenech Mirabet, S.A.|A08718272|113107||R|46853|6/178/2013|
Envel Europa, S.A.|A25422015|655107||R|181148|6/191/2013|
Tompla Sobre Exprés, S.L.|B79942215|11262752|7883927|R|2011813|6/188/2013|
Hispapel, S.A.||788380|551866|R|0|6/188/2013|La multa nueva es de 0 €: la empresa no tuvo ventas en 2012, el año que sirve de base al cálculo.
Maespa Manipulados, S.L.|B63914352|5096+5192|7201|C||6/188/2013|La segunda multa es la de Rodon Porta, S.L., absorbida por Maespa. Se volvieron a calcular y quedaron igual.
Pacsa Papelera del Carrión, S.L.||33901|23730|C||6/188/2013|La multa se volvió a calcular y quedó en la misma cifra.
Sociedad Anónima de Talleres de Manipulación de Papel||2392580|1674806|R|339567|6/188/2013|
Manipulados Plana, S.A.||356342||R|206678|6/187/2013|
Sobre Industrial, S.L.|B82683616|95665||R|65961|6/209/2013|
Sobres Izalbe, S.A.||51818||R|39721|6/215/2013|
Unipapel Transformación y Distribución, S.A.||20498246|0|E|||
""",
    "asfaltado-burgos": """
Campezo Construcción, S.A.U.||133696||C||6/292/2013|
""",
    "material-campamento": """
Manufacturas Metálicas Madrileñas, S.L.|B82429754|319100||R|246174|6/099/2014|
Munters Spain, S.A.U.|A81093684|319100||R|252460|6/078/2014|
""",
    "rodamientos-renfe": """
Schaeffler Iberia, S.L.|B20019824|1072731||C||6/064/2015|La Audiencia Nacional obligó a recalcular la multa y la CNMC fijó la misma cifra.
SKF Española, S.A.|A28252260|2860852||C||6/062/2015|La Audiencia Nacional obligó a recalcular la multa y la CNMC fijó la misma cifra.
NSK Spain, S.A.||123815||S|||
""",
    "residuos": """
Alba Servicios Verdes, S.L.||483649||A||6/133/2015|
Alianplast Serveis, S.L.||63508||A||6/145/2015|
Ansareo Saneamientos Servicios, S.A.||270826||A||6/067/2015|
Asociación de Empresas de Limpieza Pública||100000||A||6/124/2015|Aselip.
Asociación de la Recuperación y el Reciclado de Madrid||150000||A||6/131/2015|
Associació Catalana d'Empreses de Serveis de Residus||100000||A||6/114/2015|Aceser.
Befesa Gestión de Residuos Industriales, S.L.||3637517||A||6/129/2015|
Betearte, S.A.||190050||A||6/130/2015|
Holmen Paper Madrid, S.L. y Cartón y Papel Reciclado, S.A.||4845822||A||6/135/2015|
Cespa, S.A. y Cespa Gestión de Residuos, S.A.||13616717||A||6/115/2015|
Ecogestión de Residuos, S.L.||28162||A||6/132/2015|
Ecológica Ibérica y Mediterránea, S.A. y Grupo Tradebe Medio Ambiente, S.L.||597111||A||6/147/2015|
Fomento de Construcciones y Contratas, S.A. y otras cinco empresas de su grupo||16880054||A||6/103/2015|FCC Ámbito, FCC Medio Ambiente, Manipulación y Recuperación Marepa, Recuperación de Pedreres y Tratamiento y Recuperaciones Industriales.
Garcés Recuperación, S.L.||29394||A||6/151/2015|
Gestión y Valorización Integral del Centro, S.L.||223215||A||6/136/2015|
Griñó Ecologic, S.A.||848490||A||6/146/2015|
Hera Tratesa, S.A.||1604880||A||6/134/2015|
Hermanos Inglés-Vidal, S.L.||262066||A||6/128/2015|
Hijos de Demetrio Fernández, S.A.||413792||A||6/118/2015|
Irmasol, S.A.||1765170||A||6/117/2015|
LKS Menoska, S.L.||21143||A||6/348/2015|
Logística Ambiental, S.L.||168293||A||6/152/2015|
Magma Mediterráneo, S.L.U. y Magma Tratamientos, S.L.U.||445670||A||6/142/2015|
Marpol Levante, S.L.||208264||A||6/140/2015|
Plastic Omnium Sistemas Urbanos, S.A.||101333||A||6/112/2015|
Reciclajes Elda, S.L.||339132||A||6/127/2015|
Recuperaciones Álvarez Torres, S.L.||39600||A||6/141/2015|
Recuperaciones Antonio Pérez Andreu e Hijos, S.L.||48801||A||6/093/2015|
Recuperaciones de Residuos Petrolíferos, S.L.||189747||A||6/121/2015|
Recuperaciones Lapuerta, S.C.||69816||A||6/144/2015|
Recuperaciones Riojanas, S.A.||1093074||A||6/138/2015|
Recuperacions Marcel Navarro i Fills, S.L.||412983||A||6/143/2015|
Recypilas, S.A.||151317||A||6/107/2015|
Rua Papel Gestión, S.L.||4001||A||6/139/2015|
S. Solís, S.A.||1252740||A||6/123/2015|
Sociedad Anónima Industrias Celulosa Aragonesa y otras tres empresas de su grupo||5370000||A||6/150/2015|Saica Natur, Saica Natur Noreste y Saica Natur Norte.
Santoil, S.L.||23520||A||6/055/2015|
Sebastià Llorens, S.L.||758592||A||6/126/2015|
Urbaser, S.A. y Sertego Servicios Medioambientales, S.L.U.||23289036||A||6/122/2015|
Tecnología Medio Ambiente Grupo F. Sánchez, S.L.||1451445||A||6/149/2015|
Valdemingómez 2000, S.A.||301965||A||6/137/2015|
Valoriza Servicios Medioambientales, S.A.||15295022||A||6/120/2015|
Verinsur, S.A.||1185946||A||6/111/2015|
""",
    "construcciones-modulares": """
ABC Arquitectura Modular, S.L.|B96341193|144241||C||6/091/2016|
Algeco Construcciones Modulares, S.A.|B28871192|1591005|0|E|||
Alquibalat, S.L.|B31585318|461847|323293|C||6/096/2016|
Alquileres Barceló Sáez, S.L.|B73278871|43487||C||6/049/2016|Alquibarsa.
Dragados, S.A.|A15139314|8567403||C||6/058/2016|
Renta de Maquinaria, S.L.|B41117078|340868||C||6/102/2016|Remsa.
""",
    "desvios-ferroviarios": """
Amurrio Ferrocarril y Equipos, S.A.||1235507||A||6/429/2016|
Jez Sistemas Ferroviarios, S.L.||1075969||A||6/432/2016|
Talleres Alegría, S.A.||1796843||A||6/437/2016|
Duro Felguera Rail, S.A.U.||1476614||A||6/441/2016|
""",
    "transporte-fondos": """
Prosegur Compañía de Seguridad, S.A. y Prosegur Servicios de Efectivo España, S.L.||39419776||A||6/021/2017|
Loomis Spain, S.A.||7028640||A||6/550/2016|
""",
    "mudanzas": """
AGS Mudanzas Internacionales, S.L.|B80693468|176284||R|169421|6/523/2016|
Caballero Moving, S.L.||191841||C||6/464/2016|
Euromonde, S.L.||59939||C||6/465/2016|
Gil Stauffer Madrid, S.L.||12747||C||6/499/2016|
Hasenkamp Relocation Services Spain, S.L.|B86062502|146500||C||6/491/2016|
Interdean, S.A.||991293|693905|C||6/530/2016|Hoy Santa Fe Relocation Services.
La Vascongada, S.L.|B28784411|483700||C||6/524/2016|
Mudanzas Flippers Internacional, S.L.|B59437178|308422||C||6/529/2016|
Mudanzas La Toledana, S.L.||116250||C||6/528/2016|
Mudanzas Mundivan, S.L.||83721||C||6/524/2016|
Mudanzas Rumbo, S.A.|A28563849|34307||C||6/531/2016|
Procoex Mudanzas, S.L.|B84744697|33879||A||6/518/2016|
Sancho Ortega Internacional, S.A.|A28597763|52499||C||6/487/2016|
SIT Grupo Empresarial, S.L.|B28139780|1512275||C||6/527/2016|
Transferex, S.A.|A28587707|190733||C||6/498/2016|
""",
    "transporte-escolar-baleares": """
Federación Empresarial Balear de Transporte||20000||D||6/316/2017 9042/2022|
Autobuses San Antonio, S.A.||45600||S|||
Autocares Adrover, S.L.|B07807225|28550||D||6/347/2017 5892/2022|
Autocares Alcas, S.L.||22468|0|E|||
Autocares Arbotour, S.L.|B07565443|50302||D||6/319/2017 5280/2023|
Autocares J. Caldentey, S.L.|B07018765|50375||D||6/324/2017 8106/2022|
Autocares Estelrich, S.L.|B07556160|26792||D||6/364/2017 8103/2022|
Autocares Garfra, S.A.|A07086192|15486||D||6/361/2017 6131/2022|
Autocares Levante, S.L.|A07069388|20000||D||6/317/2017 5978/2022|
Autocares Llull, S.L.||5407||S|||
Autocares Lucas Costa, S.A.|A07063977|23353||D||6/468/2017 2932/2023|
Autocares Mallorca, S.L.||234100||D||6/331/2017 6135/2022|
Autocares Norte, S.A.|B07054349|128194||D||6/343/2017 7673/2022|
Autocares Payá, S.L.|B07030802|46404||D||6/352/2017 5230/2022|
Autocares Puerto Pollensa, S.L.||3144||S|||
Autocares Pujol Palmer, S.A.||36838||D||6/333/2017 7674/2022|
Autocares Rafael Nadal, S.L.|B57692022|34219||A||6/337/2017|
Autocares Roca, S.L.|B07049737|14081||D||6/335/2017 5674/2022|
Autocares Vidal, S.L.|B07642218|56084||D||6/330/2017 5976/2022|
Autos Vicens, S.A.|A07097322|30800||D||6/342/2017 5280/2022|
Bohigas Cars, S.L.||20496||D||6/341/2017 6141/2022|
Bus Nort Balear, S.L.|B07800170|55702||D||6/332/2017 5277/2022|El documento que enlaza la página como sentencia del Supremo es, por error, el de la Audiencia Nacional.
Class Labour, S.L.||1403||S|||
Comercial i Transports Lloret Vistalegre, S.L.||16251||S|||
Herederos de Francisco Vilás, S.A.|A07284375|150822||D||6/275/2017 5665/2022|
Ibizatours & Islandbus, S.L.||176500||D||6/467/2017 5867/2022|
José Cánovas Autocares, S.L.|B57235574|13567||D||6/338/2017 1116/2023|Hoy Autocares Seco Rodríguez, S.L.
M.M. Romerías, S.L.|B24319444|20100||D||6/334/2017 8104/2022|
Roig Bus, S.A.|A07111628|93100||D||6/329/2017 625/2023|
Torres Allés Autocares, S.L.|B07114366|118296||D||6/362/2017 5227/2022|
Transacobo, S.L.|B57213928|582459||D||6/336/2017 8314/2022|
Transunión Mallorca, S.L.|B57179681|513500||D||6/369/2017 3110/2023|
Ultramar Express Transport, S.A.U.|A07960024|150000||D||6/340/2017 5968/2022|
Voramar el Gaucho, S.L.|B07015027|296909||D||6/363/2017 7672/2022|
""",
    "publicidad-institucional": """
Carat España, S.A.U.|A28343358|4000000||C||6/371/2018|
Inteligencia y Media, S.A.||2000000||C||6/370/2018|La página dice que el recurso se desestimó y los argumentos de la sentencia respaldan la multa, pero su fallo dice desestimar «en parte (…) a los solos efectos de anular la sanción».
Media Sapiens Spain, S.L.|B86016060|627890||C||6/364/2018|
Persuade Comunicación, S.A.||495000||C||6/362/2018|
""",
    "informatica": """
Accenture, S.L. y Accenture Outsourcing Services, S.A.|A80949175|300000||C||6/746/2018|
Atos Spain, S.A.|A28240752|5000000||C||6/756/2018|
Babel Sistemas de Información, S.L.|B83603191|633917||C||6/502/2018|
Cibernos Consulting, S.A.|A46354429|616038||C||6/772/2018|
Connectis ICT Services, S.A.|A48263693|1854855||D||6/576/2018 8504/2023|
Everis Spain, S.L.|B82387770|800000||C||6/754/2018|Hoy NTT Data Spain, S.L.U.
Gesein, S.L.|B80595747|320969||C||6/771/2018|
International Business Machines, S.A.|A28010791|940000||C||6/720/2018|IBM España.
Indra Sistemas, S.A.|A28599033|13500000||C||6/575/2018 8302/2023|
Next Computer Services, S.A.||46760||S|||
Software AG España, S.A.|A78093192|6015852||C||6/752/2018|
""",
    "residuos-hospitales-baleares": """
Isma 2000, S.L.||1025006||A||6/933/2018|
SRCL Consenur, S.L.|B86208824|2659180||A||6/929/2018|
""",
    "electrificacion-ferroviaria": """
Alstom Transporte, S.A.U.|A46598363|6600000+1300000+933294|0|E||6/925/2019|Exenta de pagar por haber denunciado el cártel; la Audiencia Nacional desestimó su recurso.
Cobra Instalaciones y Servicios, S.A.|A46146387|21200000+6000000||R|21410000|6/773/2019|La rebaja afecta a la segunda multa, que pasó de 6.000.000 € a 210.000 €.
Control y Montajes Industriales, S.A.|A59920330|2800000+1425057||R|?|6/774/2019|La Audiencia Nacional ordenó volver a calcular la segunda multa; la página no publica la cifra nueva.
Electrén, S.A.|A78931581|2281178+905229||R|2824316|6/913/2019|La rebaja afecta a la segunda multa, que pasó de 905.229 € a 543.138 €.
Sociedad Española de Montajes Industriales, S.A.|A28018083|12195919+4250093||R|12565919|6/896/2019|SEMI. La rebaja afecta a la segunda multa, que pasó de 4.250.093 € a 370.000 €.
Comsa Instalaciones y Sistemas Industriales, S.A.|A64381072|2800000||C||6/931/2019|
Construcciones, Instalación y Tracción, S.A.U.|A82803081|385067||C||6/893/2019|Citracc.
Elecnor, S.A.|A48027056|13300000+7000000+50000||R|20300000|6/928/2019|La rebaja es la anulación de la tercera multa, de 50.000 €.
EYM Instalaciones, S.A.|A08067951|358740+90000||A||6/936/2019|
Isolux Ingeniería, S.A.||4000563||S|||
Instalaciones Inabensa, S.A.|A41694266|8200000+3363359||R|8720000|6/938/2019|La rebaja afecta a la segunda multa, que pasó de 3.363.359 € a 520.000 €.
Neopul Sociedade de Estudos e Construções, S.A.||762362||A||6/907/2019|Hoy Sacyr Neopul, S.A.
Siemens, S.A.|A28006377|16200000+600000|9240000|C||6/916/2019|
Teléfonos, Líneas y Centrales, S.A.|A28337129|600000||C||6/902/2019|Telice.
Indra Sistemas, S.A.|A28599033|870000||C||6/885/2019|
""",
    "transporte-escolar-murcia": """
Antonio Muñoz Baenas, S.L.||159605||A||6/1558/2019|
Autobuses Francisco Sánchez Gil, S.L.|B30486054|10247||C||6/1569/2019|
Autobuses Vidal-Cartagena, S.A.|A30652705|15496||C||6/1512/2019|
Autobuses y Taxis Pitoño, S.L.||4000||A||6/1522/2019|
Autocares Águilas, S.L.||129000||A||6/1537/2019|
Autocares Belmonte Hermanos, S.L.|B30685622|58775||A||6/1571/2019|
Autocares Gómez, S.A.|A30006712|1471||S|||
Autocares Iberocar, S.A.|A30019806|70614||C||6/1536/2019|
Autocares Juan Gómez Sánchez, S.L.||23323||A||6/1412/2019|La resolución publicada dice 23.323 €; la sentencia que la anula cita 25.259 €.
Autocares Klein, S.L.||115431||A||6/1655/2019|
Autocares López Fernández, S.L.|B30559835|46586|27952|C||6/1648/2019|
Autocares Martínez Santaolalla, S.L.||6018||A||6/1387/2019|
Autocares Meroño, S.A.|A30609838|282074||S|||
Autocares Paterna, S.L.||6000|4200|S|||
Autocares Pelotón, S.L.|B02130987|66000||A||6/1560/2019|
Autocares Ríos, S.A.||18857||A||6/2003/2019|
Autocares Ríos Alicante, S.L.|B03341476|275000||S|||
Autocares Sánchez Ortuño, S.L.|B30678718|176863||C||6/1527/2019|
Europa Bus Turismos y Transporte, S.L.||5000||S|||
Asociación regional de empresarios de transportes de viajeros de Murcia||15000||A||6/1599/2019|Fenebus-Murcia.
First Class Bus, S.L.||9000||A||6/1393/2019|
Federación regional de organizaciones empresariales de transporte de Murcia||60000||S|||Froet.
Marcos Hidalgo Cano, S.L.||3356||A||6/1568/2019|
Premier Bus, S.L.||63000||A||6/1653/2019|
Transporte de Viajeros de Murcia, S.L.|B30020713|336000||S|||
Transportes Periféricos Murcianos, S.A.||43063|0|E|||
""",
    "radares-meteorologicos": """
Adasa Sistemas, S.A.U.|A58596206|450000||C||6/665/2020|
Schneider Electric España, S.A.|A08008450|110000||S|||
DTN Services and Systems Spain, S.L.|B87623716|50000||C||6/606/2020|
""",
    "transporte-escolar-navarra": """
Asociación Navarra de Empresarios del Transporte por Carretera y Logística||15000||C||6/1236/2020|Anet.
Alberto Elcarte, S.L.||34119||A||6/1227/2020|
Ativar, S.L.||151772||A||6/1162/2020|
Autocares Albizua, S.L.||54526||A||6/3180/2021|
Autocares Félix Gastón, S.L.||54336||A||6/1188/2020|
Autobuses Gurbindo, S.L.||34024||A||6/1192/2020|
Autocares Gurrea Hermanos, S.L.||35601||A||6/1189/2020|
Autobuses Jiménez, S.L.||223266||A||6/1134/2020|
Autobuses La Estellesa, S.L.|B71250930|158959||A||6/3177/2021|
Autobuses La Pamplonesa, S.A.||109042||A||6/1193/2020|
Autobuses Latasa, S.L.||43189||A||6/1215/2020|
Autobuses M. Litago, S.L.||19856||A||6/1225/2020|
Autobuses Olloqui, S.L.||39215||A||6/1184/2020|
Autobuses Parra, S.L.||91081||A||6/1185/2020|
Autobuses Río Irati, S.A.||75832||A||6/19/2022|
Autobuses Urederra, S.L.||31887||A||6/1187/2020|
Autobuses y Garaje Bariain, S.L.||17472||A||6/1237/2020|
Autocares María José, S.L.||55978||A||6/1211/2020|
Autocares Oroz, S.L.||23557||A||6/1242/2020|
Autocares Peche, S.L.||34971||A||6/1177/2020|
Compañía Navarra de Autobuses, S.A.||647076||A||6/1240/2020|
Eugenio Díez, S.A.||170734||A||6/1080/2020|
Falces Autobuses Sánchez, S.L.||39977||A||6/1191/2020|
Fonseca Bus, S.L.||172114||A||6/1150/2020|
La Baztanesa, S.A.||49333||S|||
La Burundesa, S.A.U.||419411||A||6/1158/2020|
La Muguiroarra, S.L.||19275||A||6/1226/2020|
La Tafallesa, S.A.||114095||A||6/1241/2020|
La Veloz Sangüesina, S.L.||32918||A||6/1243/2020|
Leizarán Mariezcurrena Hermanos, S.L.||85272||A||6/1157/2020|
Riojana de Autocares, S.L.||96000||A||6/1190/2020|
Sociedad Automóviles del Río Alhama, S.A.||154782||A||6/3179/2021|
""",
    "radiofarmacos": """
Advanced Accelerator Applications Ibérica, S.L.U.|B64587116|1523421||S|||
Curium Pharma Spain, S.A.|A84603133|4244584||S|||
""",
    "consultoras": """
Altia Consultores, S.A.|A15456585|30000||C||6/1982/2021|
BMASI Strategy, S.L.||153529||C||6/1960/2021|
Competitividad, Desarrollo e Innovación, S.L.U.|B95621199|14823||S|||
Deloitte Consulting, S.L.U.|B81690471|3990000||C||6/1995/2021|
Gestiona XXI Consulting, S.L.U.|B95172102|3218||S|||
Idom Consulting, Engineering, Architecture, S.A.U.|A48283964|640000||C||6/2014/2021|
Indra Business Consulting, S.L.U.|B82627019|27000||S|||
KPMG Asesores, S.L.|B82498650|50000||C||6/1940/2021|
PricewaterhouseCoopers Asesores de Negocios, S.L.|B78016375|670000||C||6/1984/2021|El documento que enlaza la página como sentencia de PwC es, por error, el de Idom.
Red2Red Consultores, S.L.|B82719774|30000+25000||C||6/1901/2021|
Uliker-3, S.L.|B48752646|11040||C||6/1969/2021|
97S&F, S.L.|B48911028|69667+61926||C||6/1989/2021|
Abay Analistas Económicos, S.L.|B84166362|12499||C||6/2005/2021|
Factor Ideas Integral Services, S.L.|B95308367|20000||C||6/1993/2021|
Gaps Política i Societat, S.L.|B62956784|15000||A||6/1730/2021|
Hidria, Ciencia, Ambiente y Desarrollo, S.L.|B36974988|11979||C||6/1981/2021|
Regio Plus Consulting, S.L.|B85325181|33744||C||6/1979/2021|
""",
    "transporte-escolar-cantabria": """
Anfersa Adaptado, S.L.|B78136553|25913||S|||
Autobuses Benito, S.L.|B39325360|36296||S|||
Autocares Mariano, S.L.|B33640376|20000||S|||
Transportes Terrestres Cántabros, S.A.|A48020440|615391||S|||
Zorrilla e Hijo, S.L.||10465||S|||
""",
    "conservacion-carreteras": """
Acciona Mantenimiento de Infraestructuras, S.A.|A79471926|2339737||S|||
Aceinsa Movilidad, S.A.|A84408954|3211296|1605648|S|||
Alvac, S.A.|A40015851|5863720||S|||
API Movilidad, S.A.|A78015880|11781900||S|||
Audeca, S.L.U.|B33302696|2638824||S|||
Sociedad Anónima de Obras y Servicios Copasa|A32015844|5600000||S|||
Elsamex, S.A.U.|A28504728|4043814||S|||
Asfaltos y Construcciones Elsan, S.A.|A81940371|3022293||S|||
Ferroser Infraestructuras, S.A.|A28423853|5712350||S|||
Innovia Coptalia, S.A.|A63001705|3350371||S|||
Mantenimiento de Infraestructuras, S.A.|A80173115|8541202||S|||Matinsa.
Sacyr Conservación, S.A.U.|A30627947|5172460||S|||
""",
    "archivos-bibliotecas": """
Bibliodoc Servicios Documentales, S.L.|B80996358|65254||S|||
Libnova, S.L.|B85846319|75250||S|||
Pandora Gestión Documental, S.L.|B05234059|20351||S|||
""",
    "seguridad-ferroviaria": """
Alstom Transporte, S.A.U.|A46598363|22000000||S|||
Bombardier European Investments, S.L.|B82894098|3686582||S|||
CAF Signalling, S.A.|B85962900|1731299||S|||
Cobra Instalaciones y Servicios, S.A.|A46146387|30000000||S|||
Nokia Spain, S.A.|A28016921|24000000||S|||
Siemens Rail Automation, S.A.U.|A28512598|18901110|9450555|S|||
Siemens, S.A.|A28006377|10000000|5000000|S|||
Thales España GRP, S.A.U.|A78634979|17029041||S|||
""",
    "constructoras": """
Acciona Construcción, S.A.|A81638108|29400000||S|||La única sentencia de la página, de 2024, rechaza un recurso de la empresa contra la apertura del expediente, no contra la multa.
Dragados, S.A.|A15139314|57100000||S|||
FCC Construcción, S.A.|A28854727|40400000||S|||
Ferrovial Construcción, S.A.|A28019206|38500000||S|||
Obrascón Huarte Lain, S.A.|A48010573|21500000||S|||
Sacyr Construcción, S.A.|A78366382|16700000||S|||
""",
    "material-militar": """
Comercial Hernando Moreno Cohemo, S.L.U.|B80575731|1067944+450000||S|||
Star Defence Logistics & Engineering, S.L.|B85489276|3302912||S|||
Grupo de Ingeniería, Reconstrucción y Recambios JPG, S.A.|A80875495|1304220||S|||
Casli, S.A.|A28002244|100000||S|||
""",
    "alimentos-prisiones": """
Plataforma Femar, S.L.|B91016238|2041000+244000+163000||S|||
Acacio, S.L.|B18075572|346000||S|||
Serviline Foods, S.L.|B50691948|170000||S|||
Asesores Llangon, S.L.||3500||S|||
Leonesa de Patatas, S.L.|B24327058|45000||S|||
Frutícolas Ateca, S.L.|B45374071|65000||S|||
Hermanos Vidal, S.L.|B45023629|60000||S|||
""",
    "obras-pedanias-murcia": """
Retamar Obras y Servicios y Medio Ambiente, S.L.|B30540652|28801||S|||
Espacios Públicos y Medio Ambiente, S.L.||862||S|||
JMP Obras Servicios y Medio Ambiente, S.L.|B73394843|417||S|||
Desarrollos Italven, S.L.||168||S|||
""",
    "agencias-viaje": """
Integración de Agencias de Viaje, S.A. (IAG7)|A84523505|630000||S|||
Nautalia Viajes, S.L.|B86049137|630000+220000||S|||
Viajes El Corte Inglés, S.A.|A28229813|630000+60000||S|||
Ávoris Retail Division, S.L.|B07012107|630000+110000||S|||
""",
}

STATUS = {
    "C": "confirmada", "R": "rebajada", "A": "anulada", "D": "devuelta", "S": "sin_sentencia", "U": "desconocida", "E": "exenta",
}


def amount(s: str) -> float | None:
    return None if s in ("", "?") else sum(float(p) for p in s.split("+"))


def rows() -> list[dict]:
    out = []
    for case, block in FINES.items():
        for line in block.strip().splitlines():
            name, nif, fine, net, status, now, appeals, note = line.split("|")
            parts = [float(p) for p in fine.split("+")]
            gross, paid = sum(parts), amount(net)
            start = gross if paid is None else paid                    # what the decision asked the company to pay
            today = {"A": 0.0, "E": 0.0}.get(status, amount(now) if now else start)
            out.append({"case": case, "name": name, "nif": nif, "parts": parts, "gross": gross, "imposed": start, "status": STATUS[status],
                        "today": None if now == "?" else today, "appeals": appeals.split(), "note": note})
    return out
