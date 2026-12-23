"""What each meeting of the Catalan agenda was about, from the subject the department wrote (free text in Catalan).

Three readings of the same field, all by keyword so anybody can repeat them:
- `topics`: policy areas (an entry can have several: «ajuts a regadius per la sequera» is countryside, water and money);
- `asks`: what is on the table (rules, money, permits);
- `says_nothing`: once generic words and the name of the group are taken out, no word is left («reunió de treball»,
  «presentació de l'entitat», «temes d'interès»).

Text is compared after `norm` (lower case, no accents or punctuation). Raw subjects are never published: some name
private people. `lobby_build.py --muestra` prints a random sample to check the rules by hand; the results of that
check are in docs/etl/sprints/INTEGRIDAD-20261223/lobbies.md.
"""
from __future__ import annotations

import re

from etl.integridad_es.lobby_alias import norm

TOPICS: list[tuple[str, str, str]] = [
    ("campo", "Campo, ganadería y pesca",
     r"agrari\w*|agricol\w*|agricultur\w*|agricultors?|agroaliment\w*|agro\w*|ramade\w*|pages\w*|porci\w*|ppa|pesta|dnc|dermatosi\w*|avicol\w*|aviar|cunicol\w*|cunicult\w*|ovi|cabrum|"
     r"vacu\w*|bovi\w*|llet|lletera?|lactic\w*|lacti\w*|fruit\w*|hortalis\w*|horta(?! guinardo)|vinya|vinyes|vitivinicol\w*|vinicol\w*|viticult\w*|vins|(del|de|el|sector|i el|i) vi|vi (i|de|catala|novell)|cava|celler\w*|verema|denominacio d origen|denominacions d origen|"
     r"do (cava|catalunya|emporda|priorat|montsant|penedes|terra alta|tarragona|costers|pla de bages|conca|alella|vins?)|d o|oli|oliver\w*|cereal\w*|arros\w*|regadiu\w*|regants|pesca|pesquer\w*|pescador\w*|confraries|confraria|caca|cacador\w*|cineget\w*|senglar\w*|pac|pdr|purins|dejeccions|escorxador\w*|"
     r"carn|carni\w*|carniss\w*|sanitat (animal|vegetal)|fitosanitar\w*|plagues?|incavi|prodeca|mon rural|desenvolupament rural|adv|adf|pienso|pinsos|granj\w*|apicult\w*|apicol\w*|flor i planta|"
     r"salut animal|benestar animal|veterinar\w*|alimentari\w*|alimentacio|tubercul\w*|llengua blava|leader|contracte global|cadavers|animals morts|subproductes|mort sobtada|dessec\w*|mercosur|material vegetal|musclo\w*|marisqu\w*|ostr\w+|aquicultura|avellan\w*|ametll\w*|garrofa|safra|tofon\w*|trufa|bolets|conreus?|collites?|gra|farratges|alfals|blat|panis|gelades|calamarsa|adob\w*|sardinals?|aviaria|xylella|halyomorpha|conills?|cargol poma|porc|peix|peixater\w*|agenda rural|ruraldata|rurals?|cogestio maritima"),
    ("agua", "Agua y sequía",
     r"aigua|aigues|sequera|regadiu\w*|regants|reg|hidric\w*|hidraulic\w*|hidrolog\w*|dessal\w*|abastament|embassament\w*|inundac\w*|aquifer\w*|canal (d )?(urgell|segarra|principal|de la dreta|xerta)|segarra garrigues|"
     r"xerta senia|conca (del|de l) (ebre|ter|llobregat)|depuradora\w*|cicle de l aigua|aca|desembassament"),
    ("energia", "Energía",
     r"energ\w*|renovables?|eolic\w*|fotovolt\w*|solar|(plaques|parcs?|plantes) solars|electri\w*|gas|gasos|gasista|nuclears?|hidrogen|bateri\w*|autoconsum|biogas|biometa\w*|biomassa|icaen|combustib\w*|carburant\w*|benzineres|petrol\w*|repotenciacio|hibrid\w*|"
     r"punts de recarrega|linia (d )?(alta tensio|mat)|mat"),
    ("ambiente", "Medio ambiente, clima y residuos",
     r"medi ambient\w*|mediambient\w*|ambientals?|canvi climatic|clima\w*|residus?|recicla\w*|economia circular|circular|contamina\w*|emissions|biodivers\w*|medi natural|espais? naturals?|patrimoni natural|"
     r"conservacio de la natura|natura|parcs? naturals?|parc nacional|biosfera|fauna|llop|os bru|forestals?|boscos?|incendis?|litoral|platges?|delta|envasos|abocador\w*|ecolog\w*|aiguamolls|custodia del territori|petjada|descarbonitz\w*|qualitat de l aire|proteccio (dels )?animals|animals de companyia|protectores"),
    ("vivienda", "Vivienda, urbanismo y construcción",
     r"habitatges?|habitacional\w*|lloguers?|llogater\w*|hipotec\w*|desnon\w*|urbanis\w*|urbanitz\w*|planejament|pdu|poum|promotors|barris|rehabilitacio|immobiliar\w*|edifici\w*|edifica\w*|arquitect\w*|"
     r"(sector|gremi|empreses|industria|materials|patronal|cluster)[a-z ]{0,14} construccio|construccio (d habitatge|de pisos|industrialitzada|sostenible)\w*|constructors?|constructora|incasol|sol industrial|solars (municipals|edificables)|cohousing|cohabitatge|masover\w*|hotelers? social"),
    ("transporte", "Transporte e infraestructuras",
     r"transports?|mobilitat|carretera|carreteres|autopist\w*|autovia|peatges?|ferrocarr\w*|ferroviar\w*|rodalies|tren|trens|metro|bus|busos|autobus\w*|autocar\w*|taxis?|vtc|ports?|portuari\w*|aeroport\w*|aeri\w*|"
     r"logisti\w*|mercaderies|transit|camio\w*|autoescol\w*|autoescuel\w*|vols|companyies? aeri\w*|vies verdes|cami\w* (escolar|rural)\w*|l9|linia 9|tramvia|trambesos|trambaix|fgc|adif|renfe|tarifaria|t mobilitat|zona franca|bicicle\w*|infraestructur\w*(?! (connectivitat|digital|tecnolog|cloud|it|tic|de telecom))|obra publica|afir|ronda (del|de|litoral|nord|sud|d)|variant|c 32|c 31|c 25|ap 7|n 340|nii|n ii|corredor mediterrani|seguretat (viaria|vial)|"
     r"accident\w* de transit|aparcament\w*|cedinsa|vehicle electric"),
    ("sanidad", "Sanidad",
     r"salut|sanitat|sanitar\w*|hospital\w*|farmac\w*|medic|medics|medica|mediques|medicament\w*|medicina|metges?|infermer\w*|malalt\w*|pacients?|cancer|oncolog\w*|clinic\w*|vacun\w*|catsalut|ics|"
     r"odontolog\w*|dentist\w*|psicolog\w*|fisioterap\w*|addicc\w*|drogo\w*|tabac|tabaqu\w*|vih|sida|diabet\w*|transplant\w*|donacio de sang|alzheimer|parkinson|ictus|assistencial\w*|sociosanitari\w*|terapi\w*|biomed\w*|protesi\w*"),
    ("social", "Servicios sociales, discapacidad e infancia",
     r"serveis socials|servei social|drets socials|accio social|tercer sector|discapaci\w*|diversitat funcional|dependen\w*|gent gran|persones grans|residenci\w*|infancia|infants?|infantil|adolescen\w*|joves tutelats|"
     r"extutelat\w*|menors|acolliment|acollid\w*|dgaia|dgppia|pobresa|exclusio|insercio|inclusi\w*|voluntar\w*|immigra\w*|migra\w*|migrant\w*|refugi\w*|asil|autism\w*|autista|sindrome|paralisi|sords?|sordes|"
     r"sordcegu\w*|cecs|vulnera\w*|familia|families|sense llar|sensellar\w*|sensesostre|centres? especials? de treball|cets?|entitats socials|treball social|atencio domiciliaria|sad|cures|"
     r"cuidador\w*|renda garantida|rgc|imv|ingres minim|persones estrangeres|soledat|atencio precoc|atencio a les persones|sector social|mesa social|llengua de signes|llenguatge de signes|accessibilitat|autonomia personal|vida independent|assistent personal|persones amb|suport a les persones|banc dels? aliments|projectes socials|emancipacio|acolliments|adopci\w*|joventut|juvenil\w*|joves(?! (agricultors|pagesos|empresaris))"),
    ("educacion", "Educación",
     r"educa\w*|escol\w*|alumn\w*|ensenyament\w*|mestres?|professorat|docents?|docencia|llars? d infants|llar d infants|bressol|fp|formacio professional|fpcat|pedagog\w*|curricul\w*|lleure|colonies|batxillerat|"
     r"ampa|ampes|afa|afes|concert educatiu|concerts de grau|menjador\w* escolar\w*|extraescolar\w*|centres (privats|concertats)|inici de curs|curs 20\d\d( 20\d\d)?|formacio i qualificacio"),
    ("ciencia", "Universidad y ciencia",
     r"universi\w*|recerca|investigacio|investigador\w*|cientif\w*|ciencia|ciencies|doctora\w*|academi[ac]s?|supercomput\w*|r d i|r d|rdi|i d i|biotecnolog\w*|laboratori\w*|transferencia de coneixement|centres? tecnologics?"),
    ("cultura", "Cultura, lengua y medios",
     r"cultur\w*|teatr\w*|escenic\w*|music\w*|cinema\w*|cinematogr\w*|audiovisual\w*|museu\w*|llibres?|llibreter\w*|llibreria|llibreries|editorials?|editors?|edicions|literat\w*|literari\w*|poesia|dansa|circ|patrimoni cultural|"
     r"patrimoni|festivals?|concerts?(?! (de grau|educatiu|social|economic))|llengua|llengues|linguistic\w*|catala a|us del catala|normalitzacio|mitjans|premsa|televisi\w*|radio|radios|periodis\w*|diari|revistes?|arts?|artist\w*|artesan\w*|sardan\w*|"
     r"castells|castell\w*|ateneus?(?! cooperat)|exposicions|(l|una|de l|nova) exposicio|exposicio (d art|temporal|permanent|fotografica|itinerant|universal)|pianista|revista|opera|liceu|palau de la musica|sant jordi|lectura|escriptor\w*|traductor\w*|arxiu\w*|arqueolog\w*|festes? (major|popular)\w*|cultura popular|carnaval|memoria historica|memoria democratica|comics?|manga|tdt|media|publicitat|pel catala|en catala|llengua catalana|fotograf\w*|disseny|podcast|serie|series|documental|tv3|3cat|ccma|cultura tradicional|festes tradicionals|gegants|pessebr\w*|colles"),
    ("deporte", "Deporte",
     r"esport\w*|sport|futbol\w*|basquet\w*|tennis|padel|jocs olimpics|olimpi\w*|paralimp\w*|ciclis\w*|volta (ciclista )?a catalunya|marato|cursa|curses|copa (de|del|america|davis|catalunya|barcelona)|america s cup|campiona\w*|"
     r"mundial de|motogp|gran premi|circuit|regata|vela|ryder|golf|natacio|atletisme|hoquei|handbol|rugbi|rugby|voleibol|escacs|muntanya|muntanyis\w*|excursionis\w*|esqui|ral li|rally|motociclis\w*|gimnas\w*|"
     r"pla d actuacio de la temporada|equipament esportiu|dopatge|hivern|temporada"),
    ("empresa", "Industria, comercio y empresa",
     r"industri\w*|reindustrial\w*|comerc\w*|botigu\w*|pimes?|autonoms|emprene\w*|startups?|start ups?|scaleup\w*|inversi\w*|inversors?|internacionalitz\w*|exporta\w*|competitivitat|clusters?|poligons?|fabrica|fabriques|"
     r"factoria|planta de|automocio|automobil|nissan|mercats? municipal\w*|consum|consumidor\w*|teixit (productiu|empresarial)|empresariat|empresaris|empresarials?|economia social|cooperativisme|comunalitats|ateneus? cooperatiu\w*|cooperativa\w*|ess|economia social i solidaria|economia productiva|economia catalana|activitat economica|"
     r"cambres?|franquici\w*|supermercat\w*|horaris comercials|grans superficies|textil|moda|quimic\w*|petroquimic\w*|siderurg\w*|metal\w*|aeroespacial|farmaindustria|pla industrial|plans industrials|tancament|deslocalitz\w*"),
    ("turismo", "Turismo y hostelería",
     r"turis\w*|hotel\w*|hostaler\w*|hostals?|hosteler\w*|restaurador\w*|restauracio|gastronom\w*|campings?|apartaments?|agencies de viatges|oci nocturn|creuers|congressos i|estacio nautica|estacions nautiques|cases rurals|hard rock|bcn world|"
     r"port aventura|portaventura|allotjament\w*|convention bureau|ghetaway"),
    ("trabajo", "Trabajo y empleo",
     r"laborals?|ocupacio|ocupacional\w*|desocupa\w*|atur|aturats|convenis? collecti\w*|vaga|sindica\w*|salari\w*|precari\w*|treballador\w*|sinistralitat|ertos?|eres?|acomiadament\w*|plantilla|negociacio collectiva|"
     r"empleats publics|funcionari\w*|oposicions|estabilitzacio|dialeg social|autoocupacio|soc|politiques actives|reforma horaria|usos? del temps|temps de treball|time use|teletreball|jornada laboral|jubilaci\w*|funcio publica|qualificacions professionals|"
     r"concertacio territorial|foc|formacio (ocupacional|continua|per a l ocupacio)|intrusisme"),
    ("tecnologia", "Tecnología y telecomunicaciones",
     r"digital\w*|tecnolog\w*|telecom\w*|telefoni\w*|5g|4g|fibra|ciber\w*|intelligencia artificial|ia|big data|open data|dades obertes|economia de la dada|(centres?|proteccio|espais?|gestio|governan\w*) de (les )?dades|data centers?|cloud|nuvol|software|informati[cq]\w*|bretxa digital|mobile|mwc\w*|ctti|aoc|blockchain|"
     r"videojocs?|satellit\w*|nanosatellit\w*|new space|newspace|quantic\w*|robotic\w*|tic|smart|iot|antenes|cobertura mobil|connectivitat|administracio electronica|semiconductor\w*|xips?|plataforma tecnologica|talent arena|crm|realitat virtual|aerospace|aeroespacial|vot electronic|bots?|chatbot\w*|algoritm\w*|innovacio|espai ulterior|drons?|identitat digital|sap|gsit|epicsa"),
    ("justicia", "Justicia, seguridad y emergencias",
     r"justici\w*|jutges?|jutjat\w*|judicial\w*|advoca\w*|procurador\w*|notari\w*|registradors?|penitenciar\w*|presons?|preses|presos|seguretat (ciutadana|privada|publica|i emergencies)|temes de seguretat|policia\w*|mossos|bombers|"
     r"emergenci\w*|accidents greus|proteccio civil|delict\w*|victim\w*|mediacio|mediador\w*|drets humans|socorris\w*|salvament|torn d ofici|dret civil|dret catala|fundacions i associacions|protectorat|llei de fundacions|llei d associacions"),
    ("igualdad", "Igualdad, diversidad y religiones",
     r"igualtat|genere|feminis\w*|masclis\w*|lgtb\w*|lgbt\w*|dones|dona|raci\w*|antirac\w*|gitan\w*|antigitan\w*|diversitat (sexual|cultural|religiosa|de)|religi\w*|islam\w*|musulman\w*|jueu\w*|esglesia|bisbat|confessions|trans|"
     r"violencia\w*|agressions|odi|discriminacio|afers religiosos|interreligi\w*|equitat menstrual|discriminat\w*|abusos sexuals|assetjament"),
    ("exterior", "Unión Europea y acción exterior",
     r"unio europea|europe\w*|europa|ue|next generation|ngeu|pertes?|mrr|feder|fse|eurore\w*|pirineus mediterrania|accio exterior|exteriors|consols?|consolats?|consular\w*|ambaix\w*|cooperacio (al|internacional|per al|catalana)|desenvolupament sostenible|agenda 2030|"
     r"ajuda humanitaria|humanitari\w*|ucrain\w*|marroc|palesti\w*|gaza|israel\w*|catalunya internacional|diplocat|casals catalans|africa|orient mitja|mercosur|brexit|comunitats catalanes|catalans a l exterior|relacions bilaterals|cooperants?"),
    ("hacienda", "Impuestos, banca y finanzas",
     r"impost\w*|fiscals?|fiscalitat|tribut\w*|pressupostos (de la )?generalitat|banca|bancs?|bancari\w*|financers?|financera|financeres|credit\w*|asseguran\w*|mutu\w*|hisenda|icf|avals?|inclusio financera|irpf|iva|deute|"
     r"infrafinancament|consorci tributari|agencia tributaria|economistes|auditor\w*|joc|jocs d atzar|bingos?|casinos?|apostes|loteri\w*"),
    ("covid", "Covid-19", r"covid\w*|coronavirus|pandemi\w*|sars cov\w*|confinament|desescalada|procicat"),
]
ASKS: list[tuple[str, str, str]] = [
    ("normas", "Leyes, decretos y planes",
     r"llei|lleis|decrets?|decret llei|normativ\w*|norma|normes|reglament\w*|regulacio|avantprojecte|projecte de llei|proposicio de llei|esmen\w*|directiva|ordenan\w*|moratori\w*|legislaci\w*|legislatiu|"
     r"modificacio (de la|del)|desplegament|pla (director|territorial|estrategic|nacional|sectorial|de (govern|xoc|accio)|integral)|estrategia|al legacions|allegacions|pacte nacional"),
    ("dinero", "Dinero público: ayudas, contratos, convenios y tarifas",
     r"subvenci\w*|ajuts?|ajudes|financ\w*|finanzam\w*|convenis?(?! collecti)|contracte\w*|contracta\w*|licita\w*|concurs public|concursos publics|plecs?|tarif\w*|pressupost\w*|indemnitz\w*|compensaci\w*|deute|pagaments?|"
     r"concessions?|concerts? (social|educatiu|economic)|concertacio (social|de places)|preus? publics?|convocatories?|convocatoria|fons (europeus|next|feder|de)|bestreta|justificacio|retards? en el pagament|contracte programa"),
    ("permisos", "Permisos, licencias y expedientes",
     r"autoritzaci\w*|llicenci\w*|permisos?|tramitaci\w*|tramits?|expedients?|impacte ambiental|homologaci\w*|acreditaci\w*|habilitacio|habilitacions|inspecci\w*|registre|recurs|sanci\w*|reconeixement (de|com)|declaracio (d interes|de bic|d utilitat)"),
]
_T = [(k, re.compile(rf"\b(?:{p})\b")) for k, _, p in TOPICS]
_A = [(k, re.compile(rf"\b(?:{p})\b")) for k, _, p in ASKS]
LABEL = {k: n for k, n, _ in TOPICS} | {k: n for k, n, _ in ASKS}
# «pesta», «sanitària»... in an animal health crisis are countryside, not health care.
ANIMAL = re.compile(r"\b(ppa|pesta porcina|dnc|dermatosi|animals?|ramade\w*|porci\w*|avia\w*|aviar|vegetal|fitosanit\w*|bovi\w*|veterinar\w*)\b")
CLIMATE_TABLE = re.compile(r"taula social (del|pel|de) canvi climatic")

GENERIC = set("""
a al als amb and ara aquest aquesta aquests aquestes be cal com d de del dels des diferents diferent diversos diverses dins durant e el els en ens entre es et etc fer ha han i in l la les li lo los mes molt n nostra
nostre nou nova nous noves o on per pel pels perque pot poden poder propi propis primer primera que qual quals qualsevol qui s se segon segona sense seu seus seva seves si sobre son sota tal tant tot tota tots
totes un una uns unes va van via vers y ja ser esta estan estat hi ho seva una altres altre altra
reunio reunions trobada trobades visita visites presentacio presentacions presentar presenta presentarse present entrevista sessio jornada acte actes assistencia assistir assisteix participacio participar participa
intercanvi intercanviar impressions impressio opinions punts vista parlar tractar tractat tracta comentar compartir explicar exposar exposicio coneixer conèixer coneixement coneixenca donar conèixer informar informacio
seguiment valoracio valorar revisio revisar analisi analitzar estudi estudiar debatre debat concretar plantejar plantejament proposta propostes exposicio introduccio contacte contactes presa primer inicial inici
institucional institucionals cortesia protocollaria protocollari protocol salutacio benvinguda comiat felicitacio agraiment
treball grup comissio comite taula consell junta general ordinaria extraordinaria extraordinari ordinari anual mensual trimestral periodica bilateral tecnica tecnic tecniques tecnics conjunta conjunt
tema temes assumpte assumptes questio questions aspecte aspectes afer afers relatiu relatius relativa relatives relacionat relacionats relacionada relacionades referent referents diversos varis varios punt ordre dia
interes interessos comu comuns mutu mutua ambit ambits sector sectors sectorial subsector materia materies activitat activitats actuacio actuacions accio accions linia linies iniciativa iniciatives tasca tasques funcions
projecte projectes programa programes proposits objectiu objectius objecte necessitat necessitats repte reptes problema problemes problematica problematiques dubtes dubte consulta consultes peticio peticions demanda demandes suggeriments
situacio actual actualitat actualitzacio actualitzar estat evolucio futur futurs futura futures possible possibles possibilitat possibilitats oportunitat oportunitats perspectives previsio previsions planificacio planificar proxim proxims properes propers
collaboracio collaboracions collaborar col laboracio cooperacio coordinacio relacio relacions suport impuls desenvolupament millora millorar resultat resultats marxa funcionament organitzacio organitzat organitzada organitzats
entitat entitats empresa empreses associacio associacions fundacio fundacions federacio federacions organisme organismes institucio institucions companyia organitzacions membres equip direccio director directora directiu directiva
president presidenta presidencia gerent gerencia representant representants responsable responsables secretari secretaria secretaries coordinador coordinadora delegat delegada delegacio delegats conseller consellera cap nomenament nou carrec sr sra senyor senyora
departament departaments generalitat govern administracio administracions direccio general generals servei serveis territorial territorials territori territoris catalunya catala catalana catalans catalanes barcelona girona lleida tarragona
nacional local comarca comarques seu oficina oficines installacions installacio centre centres espai espais
telematica telematicament virtual videoconferencia videotrucada telefonica telefonicament telefon online teams presencial presencialment trucada correu
any anys mes mesos setmana avui dilluns dimarts dimecres dijous divendres gener febrer marc abril maig juny juliol agost setembre octubre novembre desembre edicio
col laboracio laboracions laborar instal lacio lacions reuneix reunir trobar buscar establir recollir coordinar explorar proposar acompanya acompanyat acompanyada motiu motius mhp hc hble dg no te tenen
preparacio preparar part dues dos tres principals gran grans proces discussio executiu solucions solucio sinergies vies via inquietuds novetats pendents pendent proper alt terme cat fa fan t sub subdirectora subdirector
assessor assessora assessoria estrategia estrategic estrategics estrategies model gestio important importants existents concretes especifica especifics marc relacionar mantenir donada peticio sollicitud sol licitud sollicitada
""".split()) | {"2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "1a", "2a", "3a", "1", "2", "3", "4", "5", "15", "20", "21", "22", "23", "24", "25", "26"}


# Read by a person on 23-12-2026 (lobby_build.py --muestra 100 gives a new sample). First sample: meetings with a topic,
# and how many of their labels were wrong. Second: any meeting, and how many recognisable subjects had been missed.
REVIEW = {"meetings": 100, "labels": 127, "wrong": 9, "random": 100, "found": 59, "missed": 12}


def topics(n: str) -> list[str]:
    """Policy areas of a normalised subject."""
    n = CLIMATE_TABLE.sub("canvi climatic", n)
    found = [k for k, p in _T if p.search(n)]
    if "sanidad" in found and ANIMAL.search(n) and not re.search(r"\b(hospital\w*|farmac\w*|pacients?|salut (publica|mental|humana)|catsalut)\b", n):
        found.remove("sanidad")
    return found


def asks(n: str) -> list[str]:
    return [k for k, p in _A if p.search(n)]


def says_nothing(n: str, group: str) -> bool:
    """True when nothing is left of the subject without generic words and the words of the group's own name."""
    own = set(norm(group).split())
    return not any(w not in GENERIC and w not in own and len(w) > 1 for w in n.split())
