#!/usr/bin/env python3
"""Who is who in the party grants: tax number first, name rules second, and what is left out.

The national subsidies database files under «partidos políticos» the parties, their council groups, their youth branches and
also bodies that are not parties at all. classify() turns one beneficiary (tax number and name) into:

    partido          one party of PARTIES (by tax number, or by the party's name inside the group's name)
    coalicion        two or more parties together: never split
    otro             a local or regional party, or a voters' group, outside PARTIES
    no_partido       a body that is not a party (union, NGO, foundation, youth branch...)
    sin_identificar  the name does not say it

Order of the rules: tax number of a party, tax number of a group or body listed below with the reason (GROUP_NIF, NOT_PARTY_NIF), coalition,
name of a party, and last whether the Court of Auditors' platform has that tax number as a registered party.
Only bodies are handled here. A row whose tax number is that of a natural person never leaves the build (see person()).
"""
from __future__ import annotations

import re
import unicodedata

# id: (name shown, short name, tax numbers, pattern on the plain upper-case name)
PARTIES = {
    "pp": ("Partido Popular", "PP", ("G28570927", "G28570935"), r"\bPP\b|\bP\.? ?P\b|PARTIDO POPULAR|PARTIT POPULAR|\bPPCV\b|\bPPC\b|\bPPDEG\b|GRUPO (?:MUNICIPAL |POLITICO |PROVINCIAL )?(?:DEL )?POPULAR\b|GRUP (?:MUNICIPAL )?(?:DEL )?POPULARS?\b|MUNICIPAL POPULAR\b"),
    "psoe": ("Partido Socialista Obrero Español", "PSOE", ("G28477727",), r"PSOE|P\.S\.O\.E|SOCIALISTA OBRERO|PARTIDO SOCIALISTA|PARTIT SOCIALISTA|PARTIDO DOS SOCIALISTAS|SOCIALISTAS? (?:DE (?:ANDALUCIA|GALICIA|EUSKADI)|VASCOS)|\bPSPV\b|\bPSIB\b|\bPSDEG\b|\bPSE-EE\b|\bPSE\b|\bPSN\b|GRUPO (?:MUNICIPAL |POLITICO |PROVINCIAL )?SOCIALISTA|GRUP (?:POLITIC )?(?:MUNICIPAL )?SOCIALISTA"),
    "psc": ("Partit dels Socialistes de Catalunya", "PSC", ("G08564379",), r"PARTIT DELS SOCIALISTES|SOCIALISTES DE CATALUNYA|\bPSC\b|\bP\.S\.C\b"),
    "vox": ("Vox", "Vox", ("G86867108",), r"\bVOX\b"),
    "sumar": ("Movimiento Sumar", "Sumar", ("G13855663",), r"MOVIMIENTO SUMAR|\bSUMAR\b"),
    "podemos": ("Podemos", "Podemos", ("G86976941",), r"\bPODEMOS\b|\bPODEM\b"),
    "iu": ("Izquierda Unida", "IU", ("G78269206",), r"IZQUIERDA UNIDA|\bIZQ\.? UNIDA|\bI\.?U\.?\b|\bIULV|IZQUIERDA XUNIDA|ESQUERRA UNIDA|EZKER ANITZA|EZKER BATUA|\bEUPV\b"),
    "erc": ("Esquerra Republicana de Catalunya", "ERC", ("G08678120",), r"ESQUERRA REPUBLICANA|\bERC\b|\bE\.R\.C\b"),
    "junts": ("Junts per Catalunya", "Junts", ("V13942677",), r"JUNTS PER CATALUNYA|\bJUNTS\b(?! PEL)|\bJXCAT"),
    "bildu": ("Euskal Herria Bildu", "EH Bildu", ("G71206700", "G75073635"), r"\bEH ?-?BILDU\b|EUSKAL HERRIA BILDU|\bE\.?H\.? BILDU"),
    "pnv": ("Partido Nacionalista Vasco (EAJ-PNV)", "PNV", ("G48103956",), r"\bEAJ\b|\bPNV\b|NACIONALISTA VASCO|EUZKO ALDERDI|EUSKO ALDERDI|EUZKO ABERTZALE|EUZKO ALBERTZALE|EUSKO ABERTZALE"),
    "bng": ("Bloque Nacionalista Galego", "BNG", ("G32014003",), r"\bBNG\b|BLOQUE NACIONALISTA GALEGO|\bB\.N\.G\b"),
    "cc": ("Coalición Canaria", "Coalición Canaria", ("G38319562", "V38319562"), r"COALICION CANARIA|\bCCA?-PNC\b|\bCC-PNC\b"),
    "upn": ("Unión del Pueblo Navarro", "UPN", ("G31096274",), r"UNION DEL PUEBLO NAVARRO|\bUPN\b"),
    "cs": ("Ciudadanos", "Ciudadanos", ("G64283310",), r"\bCIUDADANOS\b(?! (?:DE |POR|LIBRES|UNIDOS|INDEP))|\bCIUTADANS\b|PARTIDO DE LA CIUDADANIA|\bC'S\b|\bCS\b"),
    "masmadrid": ("Más Madrid", "Más Madrid", ("G88309315",), r"MAS MADRID"),
    "comuns": ("Catalunya en Comú", "Comuns", ("G67072074",), r"CATALUNYA EN COMU|\bCOMUNS\b"),
    "compromis": ("Compromís", "Compromís", ("V98725781", "G98282213"), r"\bCOMPROMIS\b(?! PER| AMB| MUNICIPAL)|BLOC-(?:COALICIO )?COMPROMIS"),
    "cup": ("Candidatura d'Unitat Popular", "CUP", ("G59736926",), r"CANDIDATURA (?:D.?)?UNITAT POPULAR|\bCUP\b|\bC\.U\.P\b"),
    "pdecat": ("Partit Demòcrata Europeu Català", "PDeCAT", ("G66848755",), r"PDECAT|PARTIT DEMOCRATA|DEMOCRATA EUROPEU"),
    "prc": ("Partido Regionalista de Cantabria", "PRC", ("G39036579",), r"REGIONALISTA DE CANTABRIA|\bPRC\b"),
    "foro": ("Foro Asturias", "Foro", ("G74297664",), r"FORO ASTURIAS|FORO DE CIUDADANOS"),
    "nc": ("Nueva Canarias", "Nueva Canarias", ("G35846971",), r"NUEVA CANARIAS"),
    "equo": ("Verdes Equo", "Verdes Equo", ("G86273414",), r"VERDES EQUO|\bEQUO\b"),
    "alianzaverde": ("Alianza Verde", "Alianza Verde", ("G67833186",), r"ALIANZA VERDE"),
    "drago": ("Drago Canarias", "Drago", ("G44677813",), r"\bDRAGO\b"),
    "mesmallorca": ("Més per Mallorca", "Més per Mallorca", ("G57910457",), r"MES PER MALLORCA"),
    "cha": ("Chunta Aragonesista", "CHA", ("G50163146",), r"CHUNTA ARAGONESISTA|\bCHA\b"),
    "par": ("Partido Aragonés", "PAR", ("G50045384",), r"PARTIDO ARAGONES"),
    "elpi": ("El Pi", "El Pi", ("G57787202",), r"\bEL PI\b|PROPOSTA PER LES ILLES"),
    "geroabai": ("Geroa Bai", "Geroa Bai", (), r"GEROA ?BAI"),
    "teruelexiste": ("Teruel Existe", "Teruel Existe", (), r"TERUEL EXISTE"),
    "upl": ("Unión del Pueblo Leonés", "UPL", ("G24064180",), r"UNION DEL PUEBLO LEONES|\bUPL\b"),
}
NIF = {n: k for k, v in PARTIES.items() for n in v[2]}
RULES = [(k, re.compile(v[3])) for k, v in PARTIES.items()]

# Council groups whose name does not match any pattern: tax number -> (party, why).
GROUP_NIF = {
    "G44186054": ("pp", "«Grup Pop» de la Diputación de Teruel"), "V66514423": ("psc", "«Candidatura de Progrés» es la marca municipal del PSC"),
    "V99456980": ("cs", "«Cuidadanos» por Ciudadanos (errata del registro)"), "V39880612": ("cs", "grupo municipal de Ciudadanos en Santander"),
    "V44526721": ("cs", "grupo municipal de Ciudadanos en la Vall d'Uixó"), "G54872213": ("cs", "grupo municipal de Ciudadanos en Ibi"),
    "V67299669": ("erc", "«Esquerra - AM»: Acord Municipal es la marca municipal de ERC"), "V55358089": ("erc", "«ERC-Junts per Banyoles-Acord Municipal»: marca municipal de ERC"),
    "V67546499": ("erc", "«ERC-Junts per Torelló-AM»: marca municipal de ERC"),
    "G22284236": ("par", "«Part. Arag.» de Jaca, nombre abreviado"), "G44200798": ("cha", "«Chunta Aragn.» de Teruel, nombre abreviado"),
    **{n: ("compromis", "«Compromís per» un municipio valenciano") for n in ("V12954673", "V98755390", "V98747678", "V98757081", "V54874011", "V54882279", "V54883889", "V98790900")},
}
COALITION_NIF = {"V13650932": "Más Madrid-Verdes Equo", "V13661590": "Podemos-Izquierda Unida-Alianza Verde"}
COALITION = re.compile(r"UNID[AE]S PODEM|ELKARREKIN|SI PODEMOS|COALICIO PODEMOS|EN COMU PODEM|CONVOCATORIA (?:POR )?ASTUR")
LINKED = re.compile(r"FUNDACI|\bFUND\b|JOVENTUT|JUVENTUD|JOVES|NUEVAS GENERACIONES|ASOCIACI|ASSOCIACI")
# Bodies that are not parties and whose name does not say it: tax number -> what they are.
NOT_PARTY_NIF = {
    "G48090096": "sindicato ELA", "G59050336": "sindicato CATAC", "G50550722": "ONG Arapaz", "G60427523": "Actua Vallès, salud", "G45862935": "Mesa del Tercer Sector de Castilla-La Mancha",
    "G80176845": "Asamblea de Cooperación por la Paz", "V24054678": "sociedad agraria SAT Payuelo en Marcha", "G13592845": "Castilla-La Mancha Activa", "G66701103": "Plataforma d'Artistes",
    "V58330689": "entidad cultural Centre Democràtic i Progressista", "G50708353": "asociación Movida", "G08917635": "Foment Martinenc", "G45567658": "Afannes",
    "G16208357": "Alcer Cuenca, salud", "G19023605": "Alcer Guadalajara, salud", "V83101097": "Fedaes, salud", "G45013497": "Apace, discapacidad", "G45009024": "Asprodiq, discapacidad",
    "G45857000": "Adhara, salud", "G13559059": "Pokhara", "G09610452": "Apanhem Talavera, salud", "G45224888": "Cocemfe Talavera, discapacidad", "G13339825": "Fundación contra las toxicomanías de Ciudad Real",
    "G63544647": "Fundació Neus Català", "G18413708": "AMM Almara, asociación de mujeres", "G18504217": "Fórum de Política Feminista", "G14787808": "Fórum de Políticas Feministas",
    "G33868456": "Fórum de Política Feminista de Asturias", "G53441275": "Ecologistes en Acció del País Valencià", "G11488731": "Ecologistas en Acción Cádiz", "G08850976": "Front d'Alliberament Gai de Catalunya",
    "G61750048": "Raval en Acció", "G55501399": "Esplai de Gent de la Plana", "G67369553": "Assemblea de Joves de Roda de Ter", "G64365646": "Assemblea Jove de Vic", "G25665100": "Assemblea de Joves de Bellmunt",
    "G66802935": "Assemblea de Joves de Llinars", "G66479700": "Assemblea d'Aturats i Aturades 9 Barris", "G81881336": "Organización Social de Mayores de Izquierdas", "G01972348": "Somos Acogida",
    "G65506677": "Associació Intercultural Llatins per Catalunya", "G17941832": "asociación cultural L'Alternativa Empordanesa"}
NOT_PARTY = re.compile(r"\bONG\b|\bFUNDACI|\bASOC|\bASSOC|\bFEDERACION (?:DE )?(?:ASOC|EMPR|DEPORT)|SINDICA|SINDIKAT|\bCOMISIONES OBRERAS|\bCCOO\b|\bUGT\b|\bUSO\b|"
                       r"COOPERA|SOLIDARI|\bCRUZ ROJA|CARITAS|CLUB|AMPA\b|\bAFA\b|PARROQUIA|HERMANDAD|COFRADIA|COMUNIDAD DE |AYUNTAMIENTO|AJUNTAMENT|UNIVERSI|COLEGIO|"
                       r"CENTRE |CENTRO |CASAL |ATENEU|TERCER SECTOR|CONSELL|CONSEJO|INSTITUT|EMPRES|\bS\.?L\.?U?\b$|\bS\.?A\.?U?\b$|\bUTE\b|JOVENTUT|JUVENTUD|"
                       r"MOVIMENT|LANGILEEN|ESTUDIANT|ALZHEIMER|DISCAPACI|MUJERES|DONES|VECIN(?:AL|OS) DE|VEINS|AGRARI|GANADER|RADIO|CULTURAL|DEPORTIV|ESPORTI|MUSICAL|BANDA ")
GROUP = re.compile(r"^GRUPO? |GRUPO? (?:POLITIC|MUNICIPAL|PROVINCIAL|COMARCAL|METROPOLIT|INDEPEND)|GRUPO? .*(?:MUNICIPAL|AYTO|AYUNTAMIENTO)|\bGM\b|UDAL TALDE|AGRUPACION DE ELECTORES|COALICI|PARTIDO |PARTIT |CANDIDATURA")


def plain(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").upper().replace("´", "'").replace("’", "'").replace("`", "'")
    return re.sub(r"\s+", " ", re.sub(r"[\"“”«»]", " ", s)).strip()


def person(nif: str) -> bool:
    """A tax number of a natural person (digits plus letter, or X, Y, Z, K, L, M first), whole or masked."""
    return not re.match(r"^[ABCDEFGHJNPQRSUVW]\d", nif or "")


def classify(nif: str, name: str, registered: bool = False) -> tuple[str, str, str]:
    """(kind, party id or '', rule that decided it). registered: the Court's platform has this tax number as a party."""
    n = plain(name)
    if nif in NIF:
        return "partido", NIF[nif], "NIF del partido"
    if nif in GROUP_NIF:
        return "partido", GROUP_NIF[nif][0], "grupo identificado por su NIF: " + GROUP_NIF[nif][1]
    if nif in NOT_PARTY_NIF:
        return "no_partido", "", "otra clase de entidad, identificada por su NIF: " + NOT_PARTY_NIF[nif]
    if nif in COALITION_NIF:
        return "coalicion", "", "NIF de coalición"
    hit = [k for k, rx in RULES if rx.search(n)]
    if "psc" in hit and "psoe" in hit:
        hit.remove("psoe" if re.search(r"CATALUNYA|PARTIT DELS SOCIALISTES", n) else "psc")
    if len(hit) > 1 or COALITION.search(n):
        return "coalicion", "", "nombre con varios partidos"
    if len(hit) == 1:
        if LINKED.search(n) and not GROUP.search(n):
            return "no_partido", "", "entidad vinculada a un partido"
        return "partido", hit[0], "nombre del partido"
    if registered:
        return "otro", "", "NIF inscrito como partido en el Tribunal de Cuentas"
    if GROUP.search(n):
        return "otro", "", "nombre de grupo político o candidatura"
    if NOT_PARTY.search(n):
        return "no_partido", "", "nombre de otra clase de entidad"
    return "sin_identificar", "", "el nombre no lo dice"
