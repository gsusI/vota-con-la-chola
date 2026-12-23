"""Puts back the accents that official registers leave out of the names of organisations: 'Telefonica Moviles' -> 'Telefónica Móviles'.

Only words with one possible reading are touched. Words that are written differently in Catalan change with the language of the
name, told by its other words; brands, surnames and anything doubtful stay as the register has them.
"""
from __future__ import annotations

import re

# Same word in any name
ALWAYS = """acústica agrícola agrícolas álava albéniz almería andalucía aragón armonía atlántica autónomos automóvil automóviles ávila aviación badajoz biomédica biotecnológica cáceres cádiz cántabra cántabro cárnica cárnicas cítricos cía
ciudadanía clínico cofradías comisión comité compañía compañías común córdoba corazón crédito ceutí destilerías día diálogo díaz diócesis doméstico economía educación enérgetica energética eólica eólicas eólico
estación exclusión extrusión fábrica fábricas factoría farmacéutica farmacéuticos fernández física fotografía fundición fusión galerías ganadería ganadería garantía garcía gastronómica geología gijón gómez gonzález hidroeléctrica
hidrógeno hernández hortofrutícola hostelería huérfanos ibérica ibérico ibéricos ibáñez inclusión informática informático ingeniería inversión inversiones jaén jiménez jóvenes jurídica león lingüística lingüístico litografía lácteos
logística lópez málaga marítima marítimas marítimo marítimos martínez mecánico mediterráneo mercancías mérida metalmecánica metalmecánico metalúrgica metalúrgico metálicas metálicos méndez minería minusválido
minusválidos misión mondragón móvil móviles munición músics náutica náutico náuticos núcleos núñez orgánico panadería parapléjicos párkinson pastelería península pensión peluquería petróleo petróleos petrolíferos
pérez plástico plásticos policía político políticos portuaria prevención psicología psíquica psíquicos pública públicas público públicos quesería queserías química químicas químico químicos recíproca región religión ríos
rodríguez sánchez señalización siderometalúrgica siderúrgica siderúrgicas síndrome subnormales suárez técnicas teléfono telefónica televisión termosolar tecnología tecnologías tecnológicas tecnológicos tecnolóxico tráfico tranvía tranvías
trabajadores turística turísticas turístico turísticos últimos unión utópica vázquez vehículos velázquez vídeo violín vitivinícola álvarez áreas árboles época atención gestión fisioterapia cáncer lavanderías
fundació associació federació confederació formació promoció investigació cooperació coalició ocupació organització agrupació corporació administració unió acció inserció integració rehabilitació prevenció producció distribució
contemporáneo contemporánea contemporáneos marroquí islámica islámico paralímpico interautonómica mecatrónica abadía iberoamérica montjuïc doméstica domésticas crítica críticos supresión artísticas alcohólicos geriátrico geriátrica gerontológico gerontología neurológica
ecológicos biológicos genética oncológica oncología pediátrica psiquiátrica psiquiátricos enológica ornitología ornitológica patrón patrones náuticas aeronáutica aeronáutico aéreo galáctica olímpicas gráfico cerámica cerámicas cerámico cerámicos
atlàntida autònoms cultúra energías artístico artística autonómica biológico científica científico científicos cinematográfica cinematográficas cinematográfico clínica clínicas construcción cooperación cuádruple dietético dirección
eléctricas eléctricos esclerosis filarmónica filarmónico hípica hípico jardinería joyería librería línea líneas maquinaria matemática metrópoli óleo olímpico olímpicos olímpica pediatría periodística
pesquería pirámide próxima récord sintética sinfónica sinfónico sociología teología térmico trámite único única válvulas veterinaria zoológico cartografía audífonos sóller compromís"""
# Spanish form | Catalan form
BY_LANGUAGE = """eléctrica elèctrica | técnica tècnica | técnico tècnic | cáritas càritas | fútbol futbol | energía energia | cámara cambra | mediterránea mediterrània | ópera òpera | américa amèrica | áfrica àfrica | música música
| económica econòmica | médica mèdica | histórica històrica | católica catòlica | tecnológica tecnològica | ecológica ecològica | gráfica gràfica | electrónica electrònica | mecánica mecànica | óptica òptica | autónoma autònoma | orgánica orgànica | térmica tèrmica | biológica biològica | política política
| josé josé | ramón ramon | tomás tomàs | nicolás nicolau | agustín agustí | joaquín joaquim | jesús jesús | maría maria | martín martí"""
KEEP = {"trabajadores", "maquinaria", "inversiones", "badajoz", "portuaria", "termosolar", "fisioterapia", "subnormales", "esclerosis", "veterinaria", "cultúra", "enérgetica"}
PLAIN = str.maketrans("áéíóúàèòüï", "aeiouaeoui")
WORDS = {w.translate(PLAIN): w for w in ALWAYS.split() if w not in KEEP}
SPANISH = {a.translate(PLAIN): a for a, _ in (p.split() for p in BY_LANGUAGE.split("|"))}
CATALAN = {b.translate(PLAIN): b for _, b in (p.split() for p in BY_LANGUAGE.split("|"))}
IS_CATALAN = re.compile(r"(?i)\b(i|per|dels|als|amb|fundaci[oó]|associaci[oó]|federaci[oó]|catalunya|catal[aà]|catalans?|centre|empreses|treballadors|serveis|servei|universitat|patronat|promoci[oó]|formaci[oó]|consell|ajuntament|institut|recerca|valenci[aà]|escola|barcelona|girona|lleida)\b|\b[ld]['’]")
# Words the registers write without ñ, cut or misspelt
OTHER = {"espana": "España", "espanol": "Español", "espanola": "Española", "espanoles": "Españoles", "espanolas": "Españolas", "coruna": "Coruña", "logrono": "Logroño", "nino": "Niño", "ninos": "Niños", "nina": "Niña", "ninas": "Niñas", "compania": "Compañía",
         "desarollo": "Desarrollo", "artistic": "Artístic", "cataluna": "Cataluña", "montana": "Montaña", "ano": "Año", "anos": "Años", "vinas": "Viñas", "vinedos": "Viñedos", "senora": "Señora", "senor": "Señor", "pequena": "Pequeña", "pequenas": "Pequeñas"}
PHRASES = [(re.compile(p, re.I), r) for p, r in ((r"\bPais (Vasco|Valenci[aà]n?o?)\b", r"País \1"), (r"\bPaul,? Christine\b", "Paul, Christine"))]


# Short forms at the start or inside a name, and legal forms written in ten ways
FORMS = [(re.compile(p), r) for p, r in (
    (r"^(?:Asoc|ASOC)\b\.? *", "Asociación "), (r"^(?:Fund|FUND)\b\.? *(?:Priv\b\.?|Privada)? *", "Fundación "), (r"^(?:Feder|Federac|Fed|FEDER|FED)\b\.? *", "Federación "), (r"^(?:Confed|CONFED)\b\.? *", "Confederación "),
    (r"\bSdad\b\.?", "Sociedad"), (r"^Soc\b\.?", "Sociedad"), (r"\bHdad\b\.?", "Hermandad"), (r"^Cdad\b\.?", "Comunidad"), (r"\bSubdeleg\.", "Subdelegación"),
    (r"^(?:Sat|SAT|S\.A\.T\.?)(?= |Nº|N)", "S.A.T."), (r"(?i)[ .]num\.? ?(?=\d)", ". nº "), (r"\bN[ºo°] ?(?=\d)", "nº "),
    (r"[ ,]+(?i:s\.? ?coop\.?|scoop)(?= |$|,)", ", S. Coop."), (r"[ ,]+(?i:s\.? ?c\.? ?c\.? ?l\.?)$", ", S.C.C.L."), (r"\bCOOP\b\.?", "Coop."), (r"\bCoop\b(?!\.)", "Coop."),
    (r"[ ,]+(?i:s\.? ?g\.? ?r\.?)$", ", S.G.R."), (r"[ ,]+(?i:a\.? ?i\.? ?e\.?)$", ", A.I.E."), (r"[ ,]+(?i:s\.? ?a\.? ?l\.?)$", ", S.A.L."), (r"[ ,]+(?i:s\.? ?l\.? ?l\.?)$", ", S.L.L."),
    (r"[ ,]+(?i:(?:sl|s\.l\.?|sociedad limitada) unipersonal\.?)$", ", S.L.U."), (r"[ ,]+(?i:(?:sa|s\.a\.?|sociedad an[oó]nima) unipersonal\.?)$", ", S.A.U."),
    (r"[ ,]+(?i:sociedad limitada)\.?$", ", S.L."), (r"[ ,]+(?i:sociedad an[oó]nima)\.?$", ", S.A."), (r"[ ,]+(?:SA|S\.A\.?)$", ", S.A."), (r"[ ,]+(?:SL|S\.L\.?)$", ", S.L."), (r"[ ,]+(?:SAU|S\.A\.U\.?)$", ", S.A.U."),
    (r"[ ,]+(?:SLU|S\.L\.U\.?)$", ", S.L.U."), (r"\bY/([OU])\b", lambda m: "y/" + m[1].lower()), (r"\bOng\b", "ONG"),
    (r"(?<= )(Con|Contra|Per|Sin|Sobre|Da|Do|Amb|Als|Dos|Das|Entre|Als|Desde|Hacia)(?= )", lambda m: m[1].lower()))]


def tidy(name: str) -> str:
    """The same for short and legal forms: 'Asoc. Vecinos SL Unipersonal' -> 'Asociación Vecinos, S.L.U.'."""
    for p, r in FORMS:
        name = p.sub(r, name)
    name = re.sub(r"\s+", " ", name).strip(" ,;-")
    name = re.sub(r"(?<= )(de|del|de la|de los|de las|para|para el|para la|y|e|por|en|la|el|los|las|D)$", lambda m: ("de" if m[0] == "D" else m[0]) + "…", name)         # cut short in the register
    name = re.sub(r"\b(Ugt|Ccoo|Ceoe|Csif|Cig|Coag|Upta|Usocv|Clm|Tic|Once|Rtve|Aepd|Csic|Upm|Uned|Dkv|Ceu|Aedv|Avg|Sgr|Oei|Unhcr|Unicef|Cnse)\b", lambda m: m[0].upper() if m[0] != "Unicef" else m[0], name)
    return re.sub(r"^Fundación (?=.*\b(i|per|dels|als|amb|Catalunya|Barcelona)\b)", "Fundació ", name) if IS_CATALAN.search(name) else name


def accents(name: str) -> str:
    catalan = bool(IS_CATALAN.search(name))

    def fix(m: re.Match) -> str:
        w = m[0]
        low = w.lower()
        new = WORDS.get(low) or (CATALAN if catalan else SPANISH).get(low) or OTHER.get(low, "").lower()
        if not new and re.search(r"[a-zñ]{2}cion$|^(gestion|autogestion|region|religion|union|reunion|inclusion|exclusion|extrusion|inversion|comision|television|conexion|difusion|expansion|prevision|provision|precision|transmision|emision|decision|profesion|dimension)$", low):
            new = low[:-2] + "ón"
        if not new or new == low:
            return w
        return new.upper() if w.isupper() and len(w) > 1 else new[0].upper() + new[1:] if w[0].isupper() else new
    name = re.sub(r"[^\W\d_]+", fix, name)
    for p, r in PHRASES:
        name = p.sub(r, name)
    return name


# Names of public bodies as the registers write them
ARTICLE = re.compile(r"^(Ayuntamiento de |Diputación Provincial de |Cabildo Insular de |Consell Comarcal de |Comarca de |)([^,]+), (a|o|as|os|el|la|los|las|els|les|l')$", re.I)
TOWNS = re.compile(r"(?<=\bde )la (?=(?:Palma|Rioja|Gomera|Laguna|Línea|Almunia)\b)")
BRANDS = {"Santander": "Santander", "Dipsalut": "Dipsalut", "Catsalut": "CatSalut", "Inndea": "InnDEA", "Asem": "ASEM112"}
OFFICE = [(re.compile(p), r) for p, r in (
    (r"^(?:EXCM[OA]|Excm[oa]|ILM[OA]|Ilm[oa])\.? +", ""), (r"\bPROV\.", "Provincial"), (r"\bINS\.", "Insular"), (r"\bAYTO\.", "Ayuntamiento de"), (r"\bDelterritorio\b", "del Territorio"), (r"\bSecretaria (?=Auton|Gener|de Estado)", "Secretaría "),
    (r"\bEp e\b", "E.P.E."), (r"\bE\.P\.E$", "E.P.E."), (r"\bF\.S\.P(\.E)?$", r"F.S.P\1."), (r"\bO\.A$", "O.A."), (r"\bS\.M\.E,", "S.M.E.,"), (r"\bAai$", "A.A.I."), (r"\bLgtbi\+", "LGTBI+"), (r"\bD[’'](?=[a-zà-ú])", "d'"), (r"(?<= )D'(?=[A-Z])", "d'"),
    (r"\bd'eivissa\b", "d'Eivissa"), (r"\bJaume i\b", "Jaume I"), (r"(?<= )Per a\b", "per a"), (r"(?<= )(Con|Contra|Sobre)(?= )", lambda m: m[1].lower()),
    (r"\b(Sepe|Icasst|Eoi|Enesa|Icex|Iass|Cofides|Soib)\b", lambda m: m[1].upper()), (r"\((\w{3,9})\)$", lambda m: f"({BRANDS.get(m[1]) or m[1].upper()})"))]


def office(name: str) -> str:
    """'EXCMO. Cabildo Insular de la Palma' -> 'Cabildo Insular de La Palma'; 'Ayuntamiento de Orotava, la' -> 'Ayuntamiento de La Orotava'."""
    for p, r in OFFICE:
        name = p.sub(r, name)
    if m := ARTICLE.match(name):
        name = f"{m[1]}{m[3][0].upper()}{m[3][1:].lower()}{'' if m[3].endswith(chr(39)) else ' '}{m[2]}"
    return accents(TOWNS.sub("La ", name))
