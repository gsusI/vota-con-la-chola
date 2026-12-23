"""Who is who in the Catalan agendas: names written by hand, resolved to one organisation each.

Six in ten entries carry the code of the register of interest groups. The rest only carry a name typed by the
department («PIMEC», «Sindicat UGT», «Taula Tercer Sector»...). `resolve` turns each name into one key:

1. ALIAS: a short list of reviewed patterns for the names that appear most, checked one by one against the register;
2. the exact name in the register, once case, accents, punctuation and legal form are removed;
3. the same name used elsewhere in the agendas next to a register code (at least 9 in 10 times the same code);
4. one of the parts of the name («PORCAT - Associació catalana de productors...») when it is long enough and only one
   organisation of the register is called that.

What is left stays «not found in the register», never guessed: neither names nor meetings are dropped.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict

LEGAL_FORMS = re.compile(r"\b(s ?a ?u|s ?l ?u|s ?l ?p ?u|s ?a|s ?l|s ?l ?p|s ?c ?c ?l|scp|s coop|aie|sll|sal|sociedad limitada|sociedad anonima|"
                         r"societat limitada|societat anonima|(sociedad |societat )?unipersonal)\b")


def norm(s: str) -> str:
    """Lower case, no accents, no punctuation, no legal form."""
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("·", "").replace("ŀ", "l"))
    s = re.sub(r"[^a-z0-9]+", " ", "".join(ch for ch in s if not unicodedata.combining(ch))).strip()
    return re.sub(r"\s+", " ", LEGAL_FORMS.sub(" ", s)).strip()


def tight(s: str) -> str:
    """`norm` without articles, prepositions or spaces: the key two spellings of one name share."""
    return re.sub(r"\b(de|del|dels|la|el|els|les|l|d|i|y|e|en|per|para|a|al|las|los)\b", " ", norm(s)).replace(" ", "")


# Names that are not a group at all.
NOBODY = re.compile(r"^$|^cap grup|^sense |sense obligacio d estar inscrit|^acte (organitzat|propi|intern)|^no (aplica|procedeix)|^n ?a$|^altres$|^diversos")
# Administrations, public universities, consortia and other public bodies: they have no duty to register.
PUBLIC = re.compile(
    r"^(l )?(ajuntaments?|aj|alcald\w+|regidor\w*|diputacio|diputacion|consells? comarcals?|departament|departamento|generalitat|govern|gobierno|ministeri|"
    r"ministerio|conselleria|consejeria|conselh|mancomunitat|consorci|consorcio|parlament|parlamento|congreso|congres dels|senat|senado|delegacio|delegacion|"
    r"subdelegacio|ambaixad\w+|embajad\w+|consolat|consulado|consol|consul|comissio europea|comision europea|unio europea|mossos|policia|guardia|"
    r"sindic de greuges|sindicatura|area metropolitana|amb|port de (barcelona|tarragona)|ports de|autoritat|agencia (catalana|tributaria|de|d|per)|"
    r"institut catala|institut (ramon llull|nacional|municipal|cartografic|geologic|obert|d estudis)|servei (catala|d ocupacio|meteorologic|public)|secretaria|"
    r"direccio general|direccion general|patronat|parc (natural|nacional)|comitat|xunta|junta de (andalucia|castilla|extremadura)|incasol|infraestructures|"
    r"ferrocarrils|transports metropolitans|tmb|aca|irta|idescat|icaen|incavi|accio|ccma|3cat|corporacio catalana|televisio de catalunya|tv3|"
    r"catalunya radio|rtve|corporacion rtve|radio televisio espanyola|escola d administracio|biblioteca|memorial|teatre nacional|museu|consejo superior de deportes|"
    r"csic|tribunal|audiencia|fiscalia|jutjat|consell (nacional|audiovisual|de garanties|escolar|social|insular|de treball|interuniversitari|de la cultura)|"
    r"nacions unides|onu|unesco|ocde|banc central|banco de espana|cos consular|circuit de barcelona|circuit de catalunya|fira (de )?barcelona|fira de lleida|"
    r"ivalua|biocat|barcelona activa|mercabarna|localret|la xarxa|la xarxa de comunicacio|"
    r"universitat (de barcelona|autonoma de barcelona|politecnica|pompeu|de girona|de lleida|rovira|publica)|upc|uab|upf|udg|udl|urv|ub|urv campus|"
    r"universidad (de|complutense|autonoma|politecnica)|institut [a-z]+|escola [a-z]+|ceip|hospital (clinic|del mar|de |universitari|general|vall))\b")
# Newspapers, radio and television: most entries are interviews and visits.
MEDIA = re.compile(r"^(diari|diario|el (periodico|punt|pais|mundo|mon|temps|triangle|nacional)|la (vanguardia|mira|razon|republica)|revista|setmanari|radio|cadena|"
                   r"onda cero|rac ?1|rac ?105|ser catalunya|televisio|tele ?\w+|canal|beteve|8tv|atresmedia|mediaset|mundo deportivo|sport$|europa press|efe|agencia efe|acn|"
                   r"prisa|prensa iberica|grupo? godo|el 9 nou|grup el 9 nou|publico|time out|abc$|naciodigital|nacio digital|vilaweb|catalunya press)\b")

# pattern on norm(name) -> key: a register code, or a key of ENTITIES for organisations the register does not list.
ALIAS: list[tuple[str, str]] = [(p, k) for k, ps in {
    "pimec": [r"^(la |patronal )*pimec( (catalunya|micro|petita|barcelona|girona|lleida|tarragona|terres|valles|maresme|osona|comerc|autonoms|joves)\b.*)?$",
              r"^micro petita i mitjana empresa.*"],
    "foment": [r"^foment (del|de) treball( nacional)?( (de catalunya|fomento.*|ftn))?$"],
    "ccoo": [r"^(la |sindicat |confederacio sindical |conc |cs )*(ccoo|comissions? obreres|comisiones obreras)\b.*"],
    "345": [r"^(la |sindicat )*ugt\b.*", r"^(la |sindicat )*unio general de treballador.*", r"^fesmc ugt.*"],
    "149": [r"^(sindicat )?usoc\b.*", r"^unio sindical obrera.*"],
    "cecot": [r"^(la )?(patronal |confederacio empresarial )?cecot$", r"^cecot (comerc|joves|autonoms|formacio)$"],
    "822": [r"^cambra (oficial )?(de )?comerc( industria.*)? de barcelona$", r"^cambra (de )?(comerc )?barcelona$", r"^cambra de barcelona$"],
    "468": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? girona$"],
    "264": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? tarragona$"],
    "791": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? reus$"],
    "1180": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? terrassa$"],
    "6500": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? tortosa$"],
    "744": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? valls$"],
    "cambra-lleida": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? lleida$"],
    "cambra-sabadell": [r"^cambra (oficial )?(de )?comerc( industria.*)?( de)? sabadell$"],
    "61": [r"^consell (general )?(de )?(les )?cambres( oficials)?( de comerc.*)?( de catalunya)?$"],
    "294": [r"^(associacio )?plataforma (per|x) la llengua.*"],
    "3431": [r"^icab$", r"^il ?lustre col ?legi (de l |d )?(advocacia|advocats) de barcelona( icab)?$", r"^col ?legi (de l |d )?(advocacia|advocats) de barcelona( icab)?$"],
    "3589": [r"^cicac$", r"^consell de l advocacia( catalana.*| de catalunya.*)?$", r"^(consell|col ?legi) d.*il ?lustres? col ?legis?.*(advocacia|advocats) de catalunya( cicac)?$"],
    "gsma": [r"^global system mobile association.*", r"^gsma?( .*)?$", r"^gsm association$"],
    "asaja": [r"^(sindicat )?asaja( catalunya| nacional)?$"],
    "101": [r"^jarc\b.*", r"^joves agricultors i ramaders.*"],
    "56": [r"^(sindicat )?unio de pagesos( de catalunya.*)?$"],
    "5980": [r"^gremi (de la )?pagesia.*"],
    "961": [r"^once( (a )?catalunya)?$", r"^organitzacio nacional de cecs.*"],
    "153": [r"^associacio catalana de municipis\b.*", r"^acm$"],
    "154": [r"^federacio (catalana )?(de )?municipis( de catalunya)?( fmc)?$", r"^fmc$"],
    "17": [r"^taula (d entitats )?(del )?tercer sector.*"],
    "PRE_2025_EXP_REGI_GINTER006697": [r"^(fundacio (bancaria )?|obra social )?la caixa$"],
    "204": [r"^(fundacio )?eurecat\b.*"],
    "1116": [r"^(fundacio )?esade( barcelona| business.*)?$"],
    "1807": [r"^(associacio )?cercle d ?economia$"],
    "815": [r"^(creu roja|cruz roja)\b(?!.*andorr).*"],
    "408": [r"^la unio( uch)?$", r"^unio catalana d hospitals.*", r"^uch$", r"^la unio (associacio )?(d )?entitats sanitaries.*"],
    "pincat": [r"^pincat\b.*", r"^plataforma d infancia de catalunya.*"],
    "90": [r"^fundesplai$", r"^fundacio (catalana de l )?esplai$"],
    "13": [r"^federacio (de )?cooperatives agraries.*", r"^fcac$", r"^federacio catalana d associacions de catalunya fcac$"],
    "3373": [r"^comunitat (general )?de regants (dels )?canals? d urgell$"],
    "agbar": [r"^(grup )?agbar$"],
    "provacuno": [r"^provacuno$"],
    "1226": [r"^fundacio (jaume )?bofill$"],
    "3309": [r"^associacio (de )?dones del mon rural.*"],
    "110": [r"^fedaia$"],
    "1295": [r"^amic$", r"^associacio de mitjans d informacio i comunicacio( amic)?$"],
    "1769": [r"^asfac$", r"^associacio catalana de fabricants de pinsos( asfac)?$"],
    "2784": [r"^(gremi )?fegicat$"],
    "808": [r"^adifolk\b.*"],
    "6216": [r"^open ?cosmos.*"],
    "repsol": [r"^repsol\b.*"],
    "iberdrola": [r"^iberdrola$"],
    "705": [r"^endesa$"],
    "3650": [r"^naturgy$", r"^gas natural( fenosa)?$"],
    "1210": [r"^(fundacio |fundacion )?pau costa( foundation)?$"],
    "297": [r"^ntt data( spain| espana)?$"],
    "214": [r"^ufec$", r"^unio de federacions esportives de catalunya( ufec)?$"],
    "833": [r"^(fundacio )?intress$"],
    "1360": [r"^(grup )?vall ?companys$"],
    "3196": [r"^(grup )?mediapro$"],
    "166": [r"^(cooperativa )?suara( cooperativa)?$"],
    "3453": [r"^(associacio )?iridia$"],
    "1986": [r"^boscat\b.*"],
    "2611": [r"^comertia$"],
    "1013": [r"^fagic\b.*"],
    "3040": [r"^cisco( espanya| espana| systems.*)?$"],
    "3405": [r"^huawei\b.*"],
    "4569": [r"^salesforce$"],
    "964": [r"^google( espanya| spain| espana)?$"],
    "1274": [r"^microsoft( iberica| espanya)?$"],
    "607": [r"^(grup |casa )?ametller( origen)?$"],
    "2772": [r"^feca$", r"^federacio catalana d autisme( feca)?$"],
    "1606": [r"^(sindicat )?(de )?metges de catalunya$"],
    "3189": [r"^(associacio sindical|sindicat) de llogater.*"],
    "5951": [r"^epic\b.*", r"^escoles privades independents.*"],
    "2592": [r"^(fc|f c|futbol club) barcelona$", r"^barca$"],
    "2562": [r"^fundacio (fc )?(barca|futbol club barcelona)$"],
    "2655": [r"^(consell regulador|crdo|crdop|do|dop|denominacio d origen)\b.*\bcava$"],
    "819": [r"^col ?legi( oficial)? (d )?enginyers industrials de catalunya$"],
    "1217": [r"^coac$", r"^col ?legi (oficial )?d arquitectes de catalunya( coac)?$"],
    "160": [r"^consorci de salut i (d atencio )?social de catalunya.*"],
    "2925": [r"^(associacio )?barcelona tech city$", r"^tech barcelona$"],
    "5291": [r"^(fundacion? )?(barcelona )?mobile world capital( barcelona)?( foundation)?$"],
    "167": [r"^(fundacio )?pere tarres$"],
    "963": [r"^(fundacio (privada )?)?banc d(els)? aliments( de barcelona)?$"],
    "PRE_2026_EXP_REGI_GINTER000341": [r"^col ?legi (de notaris|notarial) de catalunya$"],
    "sabadell": [r"^(banc|banco)( de)? sabadell$"],
    "30": [r"^la confederacio( patronal.*)?$"],
    "118": [r"^dincat$"],
    "197": [r"^fecic$"],
    "866": [r"^omnium( cultural)?$"],
    "1510": [r"^assemblea nacional catalana( anc)?$", r"^anc$"],
    "1034": [r"^apce$", r"^apcebcn$"],
    "arquebisbat-barcelona": [r"^arquebisbat de barcelona$"],
}.items() for p in ps]
_ALIAS = [(re.compile(p), k) for p, k in ALIAS]

# Organisations that are not in the register under their own name: display name and type (see TYPES).
ENTITIES: dict[str, tuple[str, str]] = {
    "pimec": ("PIMEC, Micro, petita i mitjana empresa de Catalunya", "patronal"),
    "foment": ("Foment del Treball Nacional", "patronal"),
    "ccoo": ("CCOO de Catalunya", "sindicato"),
    "cecot": ("Cecot, confederació empresarial", "patronal"),
    "cambra-lleida": ("Cambra Oficial de Comerç, Indústria i Serveis de Lleida", "corporacion"),
    "cambra-sabadell": ("Cambra Oficial de Comerç i Indústria de Sabadell", "corporacion"),
    "gsma": ("GSMA, asociación mundial de operadoras de telefonía móvil", "patronal"),
    "asaja": ("ASAJA (sin precisar la provincia)", "patronal"),
    "pincat": ("PINCAT, Plataforma d'Infància de Catalunya", "ong"),
    "agbar": ("Agbar", "empresa"),
    "provacuno": ("Provacuno, interprofesional del vacuno", "patronal"),
    "repsol": ("Repsol", "empresa"),
    "iberdrola": ("Iberdrola", "empresa"),
    "sabadell": ("Banc Sabadell", "empresa"),
    "arquebisbat-barcelona": ("Arquebisbat de Barcelona", "religiosa"),
}
# Codes that are the same organisation as a key above.
SAME = {"PRE_2026_EXP_REGI_GINTER000308": "ccoo"}
# Register names that are unreadable, misspelt, put a person's name first or hide the initials everybody uses.
DISPLAY = {
    "3": "ACEDE, Associació Catalana d'Executius, Directius i Empresaris", "13": "Federació de Cooperatives Agràries de Catalunya",
    "17": "Taula d'Entitats del Tercer Sector Social de Catalunya", "21": "Xarxa per a la Conservació de la Natura", "30": "La Confederació, patronal del Tercer Sector Social de Catalunya",
    "42": "FATEC, Federació d'Associacions de Gent Gran de Catalunya", "51": "FECOC, Federació d'Entitats Catalanes Ramaderes d'Oví i Cabrum",
    "60": "ACRA, Associació Catalana de Recursos Assistencials", "67": "Acellec, Associació Catalana d'Empreses del Lleure, l'Educació i la Cultura",
    "101": "JARC, Joves Agricultors i Ramaders de Catalunya", "110": "Fedaia, Federació d'Entitats d'Atenció a la Infància i a l'Adolescència",
    "134": "Fundación Instituto de Reinserción Social", "147": "Institut Ildefons Cerdà", "153": "ACM, Associació Catalana de Municipis i Comarques",
    "160": "Consorci de Salut i d'Atenció Social de Catalunya", "166": "Suara Serveis, SCCL", "177": "AEQT, Associació Empresarial Química de Tarragona",
    "196": "Cellnex Telecom, S.A.", "197": "FECIC, Federació Catalana d'Indústries de la Carn", "201": "Innova & Smart Consulting, S.L.", "212": "Federació ECOM",
    "216": "In2 Ingeniería de la Información, S.L.", "225": "Arrels Fundació", "259": "Seat, S.A.", "267": "Save the Children",
    "274": "ITeC, Institut de Tecnologia de la Construcció de Catalunya", "285": "Cocarmi, Comitè Català de Representants de Persones amb Discapacitat",
    "286": "ACES, Associació Catalana d'Entitats de Salut", "294": "Plataforma per la Llengua", "297": "NTT Data Spain, S.L.U.", "312": "Porcsa - GSP Lleida, grup de sanejament porcí",
    "345": "UGT de Catalunya", "353": "Grup Enderrock Edicions, S.L.", "394": "GEDI, Gestió i Disseny, SCCL", "423": "Subproductos Cárnicos Echevarría, S.L.",
    "449": "Associació de Micropobles de Catalunya", "451": "KPMG Asesores, S.L.", "463": "Cat Desenvolupament de Concessions Catalanes, S.L.", "470": "Hipra, S.A.",
    "483": "AstraZeneca Farmacéutica Spain, S.A.", "493": "UCCAP, Unió Catalana de Centres de Desenvolupament Infantil i Atenció Precoç", "496": "OUA, Gestió del Territori i Urbanisme, S.L.",
    "503": "Bon Preu, S.A.U.", "514": "FEPCCAT, Federació de la Paràlisi Cerebral i Pluridiscapacitat de Catalunya", "535": "Sorigué, S.A.U.",
    "540": "IBM (International Business Machines, S.A.)", "546": "UNICEF Comité Español", "569": "Federació Catalana de Caça", "581": "WC Advisory Services Worldwide, S.L.",
    "598": "Col·legi d'Enginyers de Camins, Canals i Ports de Catalunya", "607": "Casa Ametller, S.L.", "619": "APPEC, Associació de Publicacions Periòdiques en Català",
    "620": "Lafede.cat, Federació d'Organitzacions per a la Justícia Global", "623": "Nae Comunicacions, S.L.", "694": "Seidor, S.A.", "705": "Endesa, S.A.", "711": "T-Systems ITC Iberia, S.A.U.",
    "715": "Col·legi de Graduats Socials de Barcelona", "718": "Deganat Autonòmic dels Registradors de la Propietat de Catalunya", "728": "Accenture, S.L.", "730": "Edicions del País Valencià, S.A.",
    "742": "Barcelona Supercomputing Center (BSC-CNS)", "778": "PricewaterhouseCoopers Auditores, S.L.", "787": "NTT Europe Ltd., sucursal en España",
    "805": "Cedinsa Ter, concessionària de la Generalitat", "815": "Creu Roja a Catalunya", "833": "Intress, Institut de Treball Social i de Serveis Socials",
    "848": "Afrucat, Associació Catalana d'Empreses de Fruita i Hortalisses", "887": "Promotora Mediterránea de Informaciones y Comunicaciones, S.A.",
    "896": "FESOCA, Federació de Persones Sordes de Catalunya", "918": "Associació de Centres d'Atenció a la Dependència de Catalunya", "961": "ONCE", "963": "Fundació Banc dels Aliments",
    "971": "Constcat, Associació Catalana de Constructors d'Obra Pública", "974": "Associació Vinícola Catalana", "992": "Telefónica Soluciones de Informática y Comunicaciones de España, S.A.",
    "1021": "CEDAC, Consell d'Empreses d'Alimentació de Catalunya", "1034": "APCE, Associació de Promotors i Constructors d'Edificis de Catalunya", "1042": "Inetum España, S.A.",
    "1102": "Gremi de Restauració de Barcelona", "1105": "Consell de Col·legis Farmacèutics de Catalunya", "1155": "Oracle Iberia, S.L.U.",
    "1170": "PROA, Productors Audiovisuals Federats", "1183": "Gartner España, S.L.", "1203": "Acatcor, Associació Catalana de Comunitats de Regants",
    "1271": "Anprogapor, Asociación Nacional de Productores de Ganado Porcino", "1274": "Microsoft Ibérica, S.R.L.", "1295": "AMIC, Associació de Mitjans d'Informació i Comunicació",
    "1297": "Vodafone España, S.A.U.", "1333": "Consell Regulador de la DOQ Priorat", "1353": "Iberpotash, S.A.", "1360": "Vall Companys, S.A.U.", "1406": "Càritas Catalunya",
    "1445": "RACC, Reial Automòbil Club de Catalunya", "1456": "Consell Regulador de la Denominació d'Origen Montsant", "1464": "Federació Catalana de Basquetbol",
    "1500": "Comunitat General de Regants del Canal Segarra-Garrigues", "1524": "Amazon Spain Services, S.L.", "1539": "FEICAT, Empreses d'Inserció de Catalunya",
    "1540": "Catenara, Associació d'Empreses de Serveis d'Enginyeria i Arquitectura", "1561": "CTecno, Fundació Cercle Tecnològic de Catalunya",
    "1575": "aFFaC, Associacions Federades de Famílies d'Alumnes de Catalunya", "1627": "Aigües de Barcelona", "1667": "FECAV, Federación Empresarial Catalana de Autotransporte de Viajeros",
    "1705": "Fundació i2CAT", "1717": "Fujitsu Technology Solutions, S.A.", "1730": "Obertament, associació contra l'estigma en salut mental",
    "1740": "ARCA, Associació d'Iniciatives Rurals de Catalunya", "1769": "Asfac, Associació Catalana de Fabricants de Pinsos", "1775": "FAPEL, Federació d'Associacions de Pares d'Escoles Lliures",
    "1831": "Acadèmia Catalana de la Música", "1890": "Consell Regulador de la Denominació d'Origen Tarragona", "1892": "CATESCO, Catalonia for Education, Science and Culture Organization",
    "1894": "FECETC, Federació de Centres Especials de Treball de Catalunya", "1912": "Consell Regulador de la DO Catalunya", "1950": "Federació Catalana d'Esports d'Hivern",
    "2054": "El Periódico de Catalunya", "2066": "Moventia", "2172": "Capgemini España, S.L.", "2238": "Celsa Group (Barna Steel, S.A.)", "2269": "Secanim Bio-Industries, S.A.U.",
    "2319": "COCEMFE Barcelona, Federació Francesc Layret", "2321": "Consell Regulador de la Denominació d'Origen Costers del Segre", "2349": "Fapaes, Federació d'Associacions de Mares i Pares d'Alumnes",
    "2373": "Federació ACAPPS", "2609": "Volta Ciclista a Catalunya", "2611": "Comertia, Associació Catalana de l'Empresa Familiar del Retail",
    "2612": "Consell Regulador de la Denominació d'Origen Empordà", "2655": "Consell Regulador de la Denominació d'Origen Protegida Cava", "2681": "Abacus, SCCL", "2784": "Fegicat",
    "2798": "Federació de Cooperatives d'Habitatges de Catalunya", "2842": "PAH, Plataforma d'Afectats per la Hipoteca", "2899": "Orange Espagne, S.A.U.", "3010": "Parlem Telecom, S.L.",
    "3025": "ADS Bovicat", "3040": "Cisco International Limited", "3128": "Inmo CriteriaCaixa, S.A.U.", "3153": "Federació d'Ecologistes en Acció", "3178": "Minuartia Estudis Ambientals, S.L.",
    "3189": "Sindicat de Llogateres i Llogaters", "3196": "Mediapro (Mediaproducción, S.L.U.)", "3216": "Fundació PIMEC Acció Social", "3264": "EolicCat, Associació Eòlica de Catalunya",
    "3309": "Associació de Dones del Món Rural, Pageses i Ramaderes de Catalunya", "3405": "Huawei Technologies España, S.L.", "3453": "Irídia, Centre per la Defensa dels Drets Humans",
    "3472": "Deloitte Consulting, S.L.U.", "3589": "Consell de l'Advocacia Catalana", "3650": "Naturgy Energy Group, S.A.", "3754": "Cohabitac, Coordinadora de Fundacions d'Habitatge Social",
    "3844": "Fundació Cecot Innovació", "3877": "Sostre Cívic, SCCL", "4033": "Agrupació de Societats de Caçadors i Pescadors de Catalunya", "4161": "Kyndryl España, S.A.",
    "4305": "Tandem Social, SCCL", "4569": "Salesforce Spain, S.L.", "4824": "Haya Real Estate, S.A.U.", "4941": "Secretariat de Federacions i ADF de Catalunya", "5270": "Unefcat",
    "PRE_2025_EXP_REGI_GINTER006697": "Fundació \"la Caixa\"", "PRE_2025_EXP_REGI_GINTER006844": "Interporc, Asociación Interprofesional del Porcino de Capa Blanca",
    "PRE_2026_EXP_REGI_GINTER000262": "GSP Girona, Grup de Sanejament Porcí"}

TYPES = {"empresa": "Empresas", "patronal": "Patronales, gremios y organizaciones agrarias", "sindicato": "Sindicatos",
         "corporacion": "Colegios profesionales, cámaras y consejos reguladores", "ong": "Asociaciones, fundaciones y ONG", "deporte": "Clubes y federaciones deportivas",
         "consultora": "Consultoras y despachos", "academia": "Centros de investigación y estudio", "religiosa": "Entidades religiosas", "eventos": "Medios y organizadores de actos"}
# Rules by name, tried in order before the category the group chose in the register (some chose the wrong box: a
# sailing federation says «company», a wine council «company» and another «events»).
KIND_BY_NAME = [(re.compile(p), t) for p, t in (
    (r"^(consell regulador|crdo|crdop|do |denominacio d origen)|consell regulador", "corporacion"),
    (r"\b(ccoo|comissions obreres|ugt|cgt|usoc|csif|ustec\w*|satse|metges de catalunya$|unio general de treballadors|unio sindical|intersindical|sindical independiente|adn sindical)\b", "sindicato"),
    (r"^(federacio (catalana |territorial catalana )?(de |d )?(futbol|basquet\w*|tennis|natacio|vela|golf|esports?|ciclisme|atletisme|handbol|hoquei|voleibol|rugb[iy]|patinatge|"
     r"gimnastica|padel|karate|judo|triatl\w+|motociclisme|automobilisme|escacs|hipica|caca|pesca|tir|rem|piraguisme|halterofilia|petanca|esqui|surf|taekwondo|boxa|lluita|squash|"
     r"activitats subaquatiques|entitats excursionistes|bitlles|billar|aeria))|federacions? esportiv|consells? esportiu|\bfutbol club|club (natacio|tennis|esportiu|de futbol|atletic|"
     r"basquet|joventut|nautic|esqui|hoquei|handbol|voleibol|ciclista|muntanyenc|excursionista)|\bclub de (tennis|golf|polo|futbol)|volta ciclista|girona futbol|esportiu espanyol|"
     r"\brugby|marato|esports d hivern", "deporte"),
    (r"^(la )?(patronal|gremis?|federacio empresarial|federacion empresarial|confederacio empresarial|associacio empresarial|asociacion empresarial|associacio d empres\w+|"
     r"cluster|associacio cluster|associacio catalana d empres\w+|federacio d organi?t?i?zacions empresarials|consell de gremis|unio de botiguers|foment del treball)\b", "patronal"),
    (r"^(el periodico|diari|grupo? godo|edicions del pais valencia|promotora mediterranea de informaciones|canal (terres|taronja|reus|blau)|prensa iberica|la vanguardia|el punt|mediaproduccion|"
     r"grup enderrock|corporacio catalana de mitjans|radio|televisio|ediciones primera plana|hermes comunicacions)", "eventos"))]
# Reviewed one by one: organisations with their own page whose box in the register does not match what they are.
KIND_FIX = {"3": "patronal", "51": "patronal", "312": "patronal", "894": "ong", "1271": "patronal", "2020": "patronal", "2314": "religiosa", "2611": "patronal", "3589": "corporacion",
            "4824": "empresa", "5706": "patronal"}
FARM = re.compile(r"\b(unio de pagesos|asaja|jarc|joves agricultors|revolta pagesa|gremi de la pagesia|regants)\b")


def kind(category: str, subcategory: str, name: str, code: str = "") -> str:
    """Type of a registered organisation: a rule by name for clear cases, or else the category it chose in the register."""
    n, sub = norm(name), norm(subcategory)
    if code in KIND_FIX:
        return KIND_FIX[code]
    for pattern, t in KIND_BY_NAME:
        if pattern.search(n):
            return t
    if "sindicat" in n and not FARM.search(n) and "llogater" not in n and category.startswith("Categoria II."):
        return "sindicato"
    if category.startswith("Categoria I."):
        return "consultora"
    if category.startswith("Categoria IV"):
        return "academia"
    if category.startswith("Categoria V"):
        return "religiosa"
    if category.startswith("Categoria III"):
        return "ong"
    if sub.startswith("empreses"):
        return "empresa"
    if sub.startswith("corporacions"):
        return "corporacion"
    if sub.startswith("associacions professionals"):
        return "patronal"
    return "eventos"


ORG_WORDS = re.compile(r"\b(sa|sl|slu|sau|slp|sccl|scp|associacio|asociacion|fundacio|fundacion|federacio|federacion|sindicat|plataforma|consell|consejo|col ?legi|colegio|"
                       r"gremi|club|ccoo|endesa|telefonica|iberica|group|grupo?|cooperativa|xarxa|coordinadora|confraria|comite|institut|cambra|unio|centre|espana|spain|360|jubilats|afectats)\b")


def is_person(kind_of_group: str, name: str) -> bool:
    """Natural persons in the register. A few companies chose that box by mistake: their name gives them away."""
    if kind_of_group not in ("Física", "Empresari individual"):
        return False
    plain = re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", name.lower()).encode("ascii", "ignore").decode())
    return not ORG_WORDS.search(re.sub(r"\bs ([al])( u)?\b", r"s\1", plain))


def parts(name: str) -> list[str]:
    """Pieces of a name that could be a name by themselves: «PORCAT - Associació catalana...» gives two."""
    return [t for t in (tight(p) for p in re.split(r"\(|\)|\s[-–—/|]\s|[;:\"«»“”]|\s-|-\s", re.sub(r"\s+", " ", name or ""))) if t]


class Resolver:
    """name + code of an agenda entry -> (key, how). Built once from the register and the agendas themselves."""

    def __init__(self, register: list[dict], agenda: list[dict]):
        self.codes = {g["identificador"]: g for g in register}
        full = defaultdict(set)
        for code, g in self.codes.items():
            full[tight(g["nom"])].add(code)
        # Two entries of the register with the same name are the same organisation: the oldest code stands for both.
        self.canon = {}
        for codes in full.values():
            first = min(codes, key=lambda c: (c.startswith("PRE"), c.zfill(40)))
            for c in codes:
                self.canon[c] = SAME.get(c, first)
        self.full = {t: self.canon[next(iter(c))] for t, c in full.items() if t}
        pieces = defaultdict(set)
        for code, g in self.codes.items():
            for p in parts(g["nom"]):
                pieces[p].add(self.canon[code])
        self.pieces = {p: next(iter(c)) for p, c in pieces.items() if len(c) == 1}
        used = defaultdict(Counter)
        for a in agenda:
            code = a["n_mero_de_rgi"].strip()
            if code in self.canon:
                used[tight(a["grup_d_inter_s"])][self.canon[code]] += 1
        self.used = {t: c.most_common(1)[0][0] for t, c in used.items() if t and c.most_common(1)[0][1] >= .9 * sum(c.values())}

    def __call__(self, name: str, code: str) -> tuple[str, str]:
        if code in self.canon:
            return self.canon[code], "code"
        n = norm(name)
        if NOBODY.search(n):
            return "", "nobody"
        for pattern, key in _ALIAS:
            if pattern.search(n):
                return key, "alias"
        t = tight(name)
        if t in self.full:
            return self.full[t], "register name"
        if PUBLIC.search(n):
            return "~" + n, "public"
        if t in self.used:
            return self.used[t], "name used with a code"
        if len(t) >= 4 and t in self.pieces:
            return self.pieces[t], "part of the name"
        hits = {self.full.get(p) or self.pieces.get(p) for p in parts(name) if len(p) >= 14} - {None}
        if len(hits) == 1:
            return hits.pop(), "part of the name"
        return "~" + n, "media" if MEDIA.search(n) else "not found"
