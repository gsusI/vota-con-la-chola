"""Readable posts for /puertas-giratorias/: the Transparency Portal writes them in capitals, abbreviated and without accents.

`post()` gives the text shown on the site and `origin()` the group used in the charts. Both read only the official text,
so a new row is covered without editing anything unless it brings a new abbreviation; the build prints the posts that
still carry one.
"""
from __future__ import annotations

import re

SMALL = set("DE DEL LA LAS LOS EL Y E EN PARA POR CON A AL ANTE CONTRA FRENTE".split())
KEEP = set("ADIF AENA AEAT CDTI CESCE CESEDEN CNI CNMC CNMV COFIDES CSD EFE ENISA ENRESA EOI FECYT FIIAPP ICAA ICEX ICO III IMSERSO INTA ISCIII MERCASA MNCARS OCDE OTAN PERTE RTVE SAREB SEGITUR SEPES SEPI SIEPSA SIMA TRAGSA".split())
ACCENTS = {w.translate(str.maketrans("ÁÉÍÓÚ", "AEIOU")): w for w in """
AÉREO AÉREA ALMERÍA COMPAÑÍA AMÉRICA ANÁLISIS ANDALUCÍA ÁRABE ÁRABES AUTÓNOMO AUTÓNOMAS AUTONÓMICA BÁSICA BÉLGICA CANADÁ CASTELLÓN CINEMATOGRAFÍA COMITÉ COMÚN
CRÉDITO DEMOCRÁTICA DEMOGRÁFICO ECOLÓGICA ECONOMÍA ECONÓMICA ECONÓMICAS ECONÓMICO ECONÓMICOS EJÉRCITO ENERGÍA ESCÉNICAS ESTADÍSTICA ESTRATÉGICO
HIDRÓGENO HIPÓDROMO IBEROAMÉRICA INGENIERÍA JURÍDICO LEÓN LOGÍSTICO MACROECONÓMICO MENÉNDEZ MÚSICA PAÍS PAQUETERÍA PERIFÉRICA POLÍTICA POLÍTICAS
PÚBLICA PÚBLICAS PÚBLICO REPÚBLICA SOFÍA TÉCNICA TÉCNICO TECNOLOGÍA TECNOLÓGICO TELÉGRAFOS TRÁFICO""".split()}
TYPOS = [(r"\bAUTORIDA\b", "AUTORIDAD"), (r"\bPORTURIA\b", "PORTUARIA"), (r"DEL PUESTO DE SANTANDER", "DEL PUERTO DE SANTANDER"), (r"\bJUSTICA\b", "JUSTICIA"),
         (r"\bNAVARRRA\b", "NAVARRA"), (r"\bTENCNOLOGICO\b", "TECNOLOGICO"), (r"\bCOMUNNICACI[OÓ]N\b", "COMUNICACION"), (r"\bMECIACION\b", "MEDIACION"),
         (r"MERCADO DE CALORES", "MERCADO DE VALORES"), (r"^PRESIDENTEY\b", "PRESIDENTE Y"), (r"\bREPRESENTANTA\b", "REPRESENTANTE"), (r"^PRESIDENTE Y CONSEJERO DE\b", "PRESIDENTE DE"),
         (r"\bENTIDAD PUBL\.", "ENTIDAD PUBLICA"), (r"^PRESIDENTE ENTIDAD\b", "PRESIDENTE DE LA ENTIDAD"), (r"AUTORIDAD PUBLICA EMPRESARIAL", "ENTIDAD PUBLICA EMPRESARIAL"),
         (r"^PRESIDENTE EJECUTIVO SAREB$", "PRESIDENTE EJECUTIVO DE SAREB"), (r"^PRESIDENTE[- ]CONSEJERO DELEGADO (?:DE )?AENA", "PRESIDENTE Y CONSEJERO DELEGADO DE AENA"),
         (r"^(D\. ?GRAL\.) INSTITUTO", r"\1 DEL INSTITUTO"), (r"^DIRECTOR FUNDACI[OÓ]N", "DIRECTOR DE LA FUNDACION"), (r"ADMINISTRACION DE JUSTICIA$", "LA ADMINISTRACION DE JUSTICIA"),
         (r"\bC\.A\. VALENCIANA", "COMUNITAT VALENCIANA"), (r"^PRESIDENTE DEL CSD$", "PRESIDENTE DEL CONSEJO SUPERIOR DE DEPORTES")]
# Legal-form tags and acronyms that repeat a name already written in full
TAGS = r"\s*\((?:OPE|EPE|OA|S\.?M\.?E\.?)\)|,? ?\bS\.M\.E\.?,? ?S\.A\.|,? S\.A\.,S\.M\.E\.,M\.P\.|,? S\.A\.M\.P\.|,? S\.A\.?,?(?= |$)"
WHOLE = {
    "S.E.- DIRECTOR DEL CENTRO NACIONAL DE INTELIGENCIA (CNI)": "Director del Centro Nacional de Inteligencia (CNI)",
    "D. GRAL. ADJUNTO DEL SERVICIO JURIDICO Y VICESECRETARIO DEL CONSEJO": "Dirección General Adjunta del Servicio Jurídico y Vicesecretaría del Consejo",
    "D. GRAL. DEL SERVICIO JURIDICO Y SECRETARIO DEL CONSEJO DE LA COMISION NACIONAL DEL MERCADO DE VALORES (CNMV)": "Dirección General del Servicio Jurídico y Secretaría del Consejo de la CNMV",
    "PTA. EMPRESA DE TRANSFORMACION AGRARIA (TRAGSA)": "Presidenta de la Empresa de Transformación Agraria (Tragsa)",
    "PTE. SOCIEDAD ESTATAL CORREO Y TELEGRAFOS": "Presidente de la Sociedad Estatal Correos y Telégrafos",
    "JEFE SECRETARIA DE S. M. LA REINA": "Jefe de la Secretaría de la Reina",
    "D.G. INSTITUTO NAL. TÉCNICA AEROESP. ESTEBAN TERRADAS (INTA)": "Dirección General del Instituto Nacional de Técnica Aeroespacial (INTA)",
    "DIRECTOR DE GABINETE DE LA MINISTRA": "Director de Gabinete de la Ministra",
    "REPTE. MILITAR ANTE EL COMITE MILITAR DE LA OTAN Y REPTE. MILITAR ANTE EL COMITE MILITAR DE LA UNION EUROPEA EN BRUSELAS": "Representante Militar ante la OTAN y la Unión Europea",
    "VICEPRESIDENTA PRIMERA DEL GOBIERNO Y MINISTRA DE LA PRESIDENCIA, RELACIONES CON LAS CORTES Y MEMORIA DEMOCRATICA / VICEPRESIDENTA Y MINISTRA DE LA PRESIDENCIA, RELACIONES CON LAS CORTES E IGUALDAD": "Vicepresidenta Primera del Gobierno y Ministra de la Presidencia, Relaciones con las Cortes y Memoria Democrática",
    "D. DEL GABINETE DEL MINISTRO DE INDUSTRIA, COMERCIO Y TURISMO Y DIRECTOR DE LA ESCUELA DE ORGANIZACIÓN INDUSTRIAL": "Dirección del Gabinete del Ministro de Industria, Comercio y Turismo y de la Escuela de Organización Industrial",
    "DIRECTORA GENERAL DE RECURSOS HUMANOS Y SECRETARIA GENERAL DEL CONSEJO DE ADIF": "Directora General de Recursos Humanos y Secretaria General del Consejo de ADIF",
    "DIRECTORA GENERAL DEL CONSEJO GENERAL DE DEPORTES": "Directora General del Consejo Superior de Deportes",
}


def word(w: str) -> str:
    """One capitalised word in normal case with its accent."""
    if w in KEEP:
        return w
    if w in SMALL:
        return w.lower()
    if re.search(r"[CST]ION$", w):
        w = w[:-2] + "ÓN"
    if w == "UNION":
        w = "UNIÓN"
    w = ACCENTS.get(w, w)
    return w[:1] + w[1:].lower()


def tidy(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    for a, b in TYPOS:
        t = re.sub(a, b, t)
    t = re.sub(r"^D\.(?=[A-Z]{3})", "D. ", re.sub(TAGS, "", t))
    return re.sub(r"\s+", " ", t).replace(" ,", ",").strip(" ,")


def post(text: str) -> str:
    """"D. GRAL. DE POLITICA ECONOMICA" -> "Dirección General de Política Económica"."""
    t = tidy(text)
    if t in WHOLE:
        return WHOLE[t]
    link = lambda rest: rest if re.match(r"(DE|DEL|PARA|ADJUNT[OA])\b", rest) else f"DE {rest}"  # noqa: E731
    for pattern, head in ((r"^(?:D\. ?GRAL\.?|D\.G\.|DRA\. GRAL\.|D\. GENERAL) ?", "DIRECCION GENERAL "), (r"^S\.E\. ?", "SECRETARÍA DE ESTADO "),
                          (r"^SUBSEC\. ?", "SUBSECRETARÍA ")):
        if re.match(pattern, t):
            t = head + link(re.sub(pattern, "", t))
    t = re.sub(r"^SECR\. GRAL\. TECNICO$", "SECRETARÍA GENERAL TECNICA", t)
    if t.startswith("SECR. GRAL. "):
        t = "SECRETARÍA GENERAL " + link(t[12:])
    t = re.sub(r"^D\. (?:DEL |DE LA )?GABINETE (?:DE LA |DEL )?(MINISTR[AO]|VICEPRESIDENTA)", lambda m: f"DIRECCION DEL GABINETE {'DEL' if m[1].endswith('O') else 'DE LA'} {m[1]}", t)
    t = re.sub(r"^D\. DEPARTAMENTO", "DIRECCION DEL DEPARTAMENTO", t)
    t = re.sub(r"^D\. (FUNDACION)", r"DIRECCION DE LA \1", t)
    t = re.sub(r"^D\. (CONSORCIO)", r"DIRECCION DEL \1", t)
    t = re.sub(r"^(?:D|DIR)\. ", "DIRECCION ", t)
    t = t.replace("S. M. EL REY", "SM EL REY").replace("S.M. EL REY", "SM EL REY").replace("CASA DE SM EL REY", "CASA DEL REY").replace("DE LA SECRETARIA GENERAL DE LA CASA", "DE LA SECRETARÍA GENERAL DE LA CASA")
    out = re.sub(r"[A-ZÁÉÍÓÚÜÑ]+", lambda m: word(m[0]), t)
    out = re.sub(r"\bRed\.es\b", "Red.es", out, flags=re.I).replace("en la Rioja", "en La Rioja").replace("de las Palmas", "de Las Palmas")
    return out[:1].upper() + out[1:]


MINISTERS = r"^(?:MINISTR[AO] |VICEPRESIDENT[AE] (?:PRIMER|SEGUND|DEL GOBIERNO))"
REGULATORS = r"\bCNM[VC]\b|MERCADO DE (?:VALORES|CALORES)|MERCADOS Y LA COMPETENCIA|NACIONAL DE LA ENERG|SEGURIDAD NUCLEAR|BANCO DE ESPAÑA|ADJUNTO DEL SERVICIO JURIDICO"
OFFICES = r"GABINETE|^DIRECTORA? DEL DEPARTAMENTO DE (?:COORDINACION|INFORMACION|ANALISIS)|DEPARTAMENTO DIGITAL|DIPLOMACIA PUBLICA|DIPLOMACIA PÚBLICA|S\.E\. DE COMUNICACI|ESTADO DE COMUNICACI|OFICINA ECONOMICA DEL PRESIDENTE|COORDINADORA PARA ASUNTOS|SECR\. GRAL\. DE COORDINACION INSTITUCIONAL|ALTO COMISIONADO|D\. GRAL\. COMUNICACI"
COMPANIES = (r"AUTORIDAD? PORTU|\bAENA\b|RENFE|\bADIF\b|CORREO|RTVE|RADIO Y TELEVISION|AGENCIA EFE|COFIDES|\bCESCE\b|\bSEPI\b|PARTICIPACIONES INDUSTRIALES|PENITENCIARIO|INGENIERÍA Y ECONOMÍA|"
             r"SEGITUR|SAREB|PARADORES|TRAGSA|MERCASA|SIEPSA|ENRESA|HIPODROMO|DEFENSA Y EXPORTACIÓN|CREDITO OFICIAL|PROMOCION INDUSTRIAL|\(SEPES\)|CIUDAD DE LA ENERGIA|CIBERSEGURIDAD|RED\.ES|VALENCIA 2007")


def origin(text: str, ministry: str) -> str:
    t = tidy(text)
    if re.search(MINISTERS, t):
        return "ministros"
    if re.search(REGULATORS, t):
        return "reguladores"
    if ministry.strip().upper() == "DEFENSA":
        return "defensa"
    if re.match(r"EMBAJADOR", t):
        return "embajadas"
    if re.search(COMPANIES, t):
        return "empresas"
    if re.search(OFFICES, t):
        return "gabinetes"
    if re.match(r"S\.E\.|SECRETARI[AO] DE ESTADO|SUBSEC|SECR\. GRAL|SECRETARI[AO] GENERAL|D\. ?GRAL|D\.G\.|D\. GENERAL|DRA\. GRAL|DIRECTORA? GENERAL|DELEGAD[AO] DEL GOBIERNO|D\. DEL DEPARTAMENTO|DIRECTOR DEL DEPARTAMENTO|COMISIONAD", t):
        return "ministerios"
    return "otros"
