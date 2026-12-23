"""Which company belongs to which group, for /empresas/.

A tax number belongs to a company, not to a group: the parent goes to the meeting, one subsidiary signs the contract and another
gets the grant. No open register says who owns whom in Spain, so three official or public proofs are used, in this order:

  accounts  the group is listed and names the company among its subsidiaries in the consolidated accounts it files with the
            stock market regulator (empresas_cuentas.py), or in the list of companies it publishes (LISTS);
  registry  the company itself declares its parent in the LEI registry (empresas_fetch.py). A lapsed record is a company that stopped
            renewing it, so it may be out of date: it only counts with the brand in the name or in Group.own;
  brand     its official name carries the brand of the group and it declares no other parent. A company may keep the name after
            being sold: the pages say so, and MOVED corrects the sales that are known.

A joint venture (UTE) with a tax number of its own belongs to a group only if every partner in its name does.

Only whole ownership chains are followed: joint ventures, associates and companies controlled together with others stay out.
GROUPS lists the groups with a name of their own. Any other company goes with the top parent it declares in the registry, or alone.
"""
from __future__ import annotations

import csv
import gzip
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from etl.integridad_es.lobby_alias import norm, tight
from etl.integridad_es.lobby_nif import LEGAL_NIF

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "etl/data/raw/integridad/empresas"


@dataclass(frozen=True)
class Group:
    name: str                                   # as the pages write it
    roots: tuple[str, ...] = ()                 # LEI codes of its parents in the registry
    accounts: str = ""                          # tax number of the listed parent, or the key of LISTS
    brand: str = ""                             # words of the official names, as norm() leaves them
    also: str = ""                              # what the reader may know it by
    skip: tuple[str, ...] = ()                  # tax numbers with the brand, or with an old record in the registry, that belong to others
    own: tuple[str, ...] = ()                   # its companies whose record in the registry has lapsed, checked elsewhere
    signs: str = ""                             # other words that name it in a joint venture and are too short to tell a company by them


GROUPS: dict[str, Group] = {
    "airbus": Group("Airbus", ("MINO79WLOO247M1IL051",), brand="airbus", skip=("B81650954",)),
    "indra": Group("Indra", ("95980020140005308793",), "A28599033", "indra|minsait", skip=("B60096435",)),
    "fcc": Group("FCC", ("959800M1H5YG8KUFPT85",), "A28037224", "fcc|aqualia", "Aqualia", skip=("A81787889", "A31000268", "B64486657", "A39000450"), own=("A96157011",), signs="fccco|matinsa"),  # Realia and the cement works left with Inmocemento in 2024
    "telefonica": Group("Telefónica", ("549300EEJH4FEPDBBR25",), "A28015865", "telefonica", "Movistar", signs="tsol|tde|tme|tis"),
    "iberdrola": Group("Iberdrola", ("5QK37QC7NWOJ8D7WVQ45",), "A48010615", "iberdrola|curenergia|energyworks"),
    "acs": Group("ACS", ("95980020140005558665",), "A28004885", "clece|vias y construcciones", "Dragados y Clece", skip=("A79408886",), signs="dragados|drace|tecsa|atende"),
    "acciona": Group("Acciona", ("54930002KP75TLLLNO21",), "A08001851", "acciona"),
    "adeslas": Group("Adeslas y Mutua Madrileña", ("95980020140005325671",), brand="adeslas|mutua madrilena"),
    "asisa": Group("Asisa", ("959800B52SNAAPL8J116",), brand="asisa|grupo hla"),
    "siemens": Group("Siemens", ("W38RGI023J3WT1HWRP32",), brand="siemens(?! gamesa| energy)", signs="tecosa"),
    "endesa": Group("Endesa", ("WOCMU6HCI0OJWNPRZS33",), "", "endesa|enel green", "Enel"),
    "caf": Group("CAF", ("95980020140005275134",), "", "^caf|construcciones y auxiliar de ferrocarriles|solaris bus", skip=("B01598515",), signs="caf|cafmagtel"),
    "serveo": Group("Serveo", ("959800R5RXPBH7CM5A86",), brand="serveo"),
    "vinci": Group("Vinci", ("213800WFQ334R8UXUG83",), "vinci", also="Cobra, Imesapi y Etra", signs="cobra|imesapi|etra|etralux|syneox|enyse|cymi|api movilidad"),
    "johnson-johnson": Group("Johnson & Johnson", ("549300G0CFPGEF6X2043",), brand="janssen|johnson johnson", also="Janssen"),
    "valoriza": Group("Valoriza", ("254900DHZRMLEWAXZ184",), brand="valoriza"),
    "urbaser": Group("Urbaser", ("95980020140005462150",), brand="urbaser|sertego"),
    "ohla": Group("OHLA", ("95980020140005395317",), "A48010573", "ohl|ohla|obrascon", "OHL e Ingesan", signs="ingesan|elsan"),
    "prezero": Group("PreZero", ("529900M4TMAXX5RZUI43",), brand="prezero", also="grupo Schwarz"),
    "simetria": Group("Simetría", ("959800U1EQ1FRL05K281",), brand="becsa|simetria", also="Becsa", own=("A96488887", "A12284220", "A46076873")),
    "elecnor": Group("Elecnor", ("959800FUK9ECEWY7KK91",), "A48027056", "elecnor", skip=("B12698767",)),
    "inetum": Group("Inetum", ("95980020140005326738", "9598004MFJUY69LHEJ24"), brand="inetum"),
    "veolia": Group("Veolia y Agbar", ("969500LENY69X51OOT31",), brand="veolia|agbar|aquona|aquatec|aquambiente|hidrogea|hidraqua|labaqua"),
    "tusgsal": Group("TUSGSAL", ("959800RSCM8SJDKKLE52",), brand="tusgsal|tubsal|direxis"),
    "repsol": Group("Repsol", ("BSYCX13Y0NOTV14V9N85",), "A78374725", "repsol|solred", skip=("B10793719",)),
    "sorigue": Group("Sorigué", ("95980020140005185409", "959800UXVV56MXMAX922"), brand="sorigue|acsa obras"),
    "naturgy": Group("Naturgy", ("TL2N6M87CW970S5SV098",), "A08015497", "naturgy|gas natural (comercializadora|fenosa|redes|s u r)", "Gas Natural"),
    "sacyr": Group("Sacyr", ("959800XKAB9VNAVN9425",), "A28013811", "sacyr"),
    "comsa": Group("Comsa", ("95980020140005207428",), brand="comsa", skip=("A60462926",)),
    "san-jose": Group("Grupo San José", ("9598002SMUBZZBE58976",), "A36046993", "constructora san jose"),
    "ntt-data": Group("NTT Data", ("353800VHQU5VIXVUA841",), brand="ntt|everis", also="Everis"),
    "orange": Group("Orange", ("969500MCOONR8990S771",), brand="orange (espagne|espana|spain)|masmovil|xfera|euskaltel|jazz telecom", also="MasOrange y Euskaltel"),
    "ibm": Group("IBM", ("VGRQXHF3J8VDLUA7XE92",), brand="ibm|international business machines?|viewnext", also="Viewnext"),
    "pavasal": Group("Pavasal", ("959800G1QA2PZ0XWU810",), brand="pavasal"),
    "ilunion": Group("Ilunion", ("894500K64TWULHPT9T77",), brand="ilunion", also="grupo social ONCE"),
    "abbott": Group("Abbott", ("HQD377W2YR662HK5JX27",), brand="abbott"),
    "ge-healthcare": Group("GE HealthCare", brand="ge healthcare|general electric healthcare"),
    "roche": Group("Roche", brand="roche (farma|diagnostics|diabetes)"),
    "bbva": Group("BBVA", ("K8MS7FD7N5Z2WQ51AZ71",), "", "bbva"),
    "vallalba": Group("CHM y Padelsa", ("959800NS31VG8SQZX155",), brand="chm obras", also="Grupo Vallalba", signs="chm|padelsa"),
    "copasa": Group("Copasa", ("95980020140005956559",), brand="copasa"),
    "eiffage": Group("Eiffage", ("969500OQXKE5WDM9M994", "959800DSAH3VMBLRST05"), brand="eiffage"),
    "aceinsa": Group("Aceinsa", ("959800FANS9TVR12V852",), brand="aceinsa"),
    "rover": Group("Rover", ("959800NRZ6ZNAYM6KP13",), brand="rover (infraestructuras|rail|maritime|grupo|alcisa)", signs="rover"),
    "alstom": Group("Alstom", ("96950032TUYMW11FB530", "549300QGBCHEXTFF0296"), brand="alstom|bombardier", also="Bombardier"),
    "altia": Group("Altia", ("9598005JJZQ1J6ZAZR79",), brand="altia consultores|bilbomatica|ednon", also="Bilbomática"),
    "engie": Group("Engie", ("LAXUQCHT4FH58LRZDY46",), brand="engie|cofely"),
    "air-liquide": Group("Air Liquide", ("969500MMPQVHK671GT54",), brand="air liquide"),
    "avanza": Group("Avanza", ("95980020140005562448",), brand="avanza (movilidad|zaragoza|spain|lineas interurbanas)"),
    "el-corte-ingles": Group("El Corte Inglés", ("95980020140005374753",), brand="corte ingles"),
    "oesia": Group("Oesía", ("894500AKRT9TQ8KKMR17",), brand="oesia|tecnobit|cipherbit", also="Tecnobit"),
    "quironsalud": Group("Quirónsalud", ("959800XJ962KWC9W1163",), brand="idcq|quironsalud|quiron prevencion", also="Helios y Fresenius"),
    "copisa": Group("Copisa", brand="copisa"),
    "bayer": Group("Bayer", ("549300J4U55H3WP1XT59",), brand="bayer (hispania|cropscience)"),
    "nunsys": Group("Nunsys", ("959800D83ZZATMXC1N77",), brand="nunsys|sothis", also="Sothis"),
    "becton-dickinson": Group("Becton Dickinson", ("ICE2EP6D98PQUILVRZ91",), brand="becton dickinson"),
    "santander": Group("Banco Santander", ("5493006QMFDDMYWIAM13",), ""),
    "irizar": Group("Irizar", ("95980020140005720558",), brand="irizar"),
    "barcelo": Group("Barceló", ("959800J83DKNLV2C3R02",), brand="avoris|barcelo (corporacion|arrendamientos|explotaciones)", also="Ávoris"),
    "moeve": Group("Moeve", ("549300E1NH9FOTLIFI22",), brand="moeve|cepsa", also="Cepsa", own=("A83491019",)),
    "sabadell": Group("Banco Sabadell", ("SI5RG2M0WQQLZCXKRM20",), ""),
    "caixabank": Group("CaixaBank", ("7CUNS533WID6K7DGFI87",), "", "caixabank"),
    "deloitte": Group("Deloitte", ("5299003SZYEOA2YQK189",), brand="deloitte"),
    "kpmg": Group("KPMG", ("959800EWKDE1DYN7JF65",), brand="kpmg"),
    "pwc": Group("PwC", ("95980046L9CKZR23NZ14",), brand="pricewaterhousecoopers|pwc"),
    "ey": Group("EY", brand="ernst young|ey (transforma|abogados|servicios)"),
    "guissona": Group("bonÀrea", ("95980020140005743256",), brand="corporacion alimentaria guissona|agropecuaria guissona|agropecuaria de guissona|bonarea", also="Corporación Alimentaria Guissona"),
    "fraikin": Group("Fraikin", ("9695004EH8GWMI1U8I24",), brand="fraikin"),
    "dentsu": Group("Dentsu", ("5299007PBBE83ZLJZG91",), brand="dentsu|carat espana", also="Carat"),
    "atos": Group("Atos", ("549300I5VPSI8FXVMX29", "5493001EZOOA66PTBR68"), brand="atos (it|spain|holding|consulting)"),
    "gmv": Group("GMV", ("5299001FL7MJK8NRS925", "529900CP9HDYHBJTPL49"), brand="gmv"),
    "prosegur": Group("Prosegur", ("959800NWCJU1MX7M1X60", "959800XYT96Y5L151957"), "", "prosegur", skip=("B87222006",)),
    "grifols": Group("Grifols", ("959800HSSNXWRKBK4N60",), "", "grifols"),
    "eulen": Group("Eulen", ("95980020140005552457",), brand="eulen", skip=("B82755505",)),
    "securitas": Group("Securitas", brand="securitas", skip=("A26106013",)),
    "ferrovial": Group("Ferrovial", ("95980020140005215188", "72450022R2ZFL41Y6I04"), "ferrovial", "ferrovial"),
    "mapfre": Group("Mapfre", ("959800DRZJLFQ1CGAG88",), "", "mapfre"),
    "cellnex": Group("Cellnex", (), "A64907306", "cellnex"),
    "fresenius-medical-care": Group("Fresenius Medical Care", brand="fresenius medical care"),
    "seidor": Group("Seidor", ("529900YBZ4ZLQQI90Y08",), brand="seidor"),
    "ortiz": Group("Ortiz", ("9598006PBUWAGH1R1K56",), brand="ortiz construcciones", own=("A28376812",)),
    "htg": Group("HTG", ("959800C7TXY0PAEE5Y53",), brand="health transportation|ambuiberica", also="ambulancias"),
    "mediterranea": Group("Mediterránea de Catering", ("959800BDPMBQFRXAY271",), brand="mediterranea de catering"),
    "paprec": Group("Paprec", ("959800RP3X66E8NJSU14",), brand="paprec"),
    "ricoh": Group("Ricoh", brand="ricoh"),
    "bechtle": Group("Bechtle", ("529900HA2QT774RUXW59", "959800JQPC3HBNMQ5V10"), brand="bechtle"),
    "ausolan": Group("Ausolan", ("959800Q2SYC34EQAPG59",), brand="ausolan|auzo lagun"),
    "disa": Group("DISA", ("5493001OM62IXTTJTG04",), brand="^disa"),
    "global-omnium": Group("Global Omnium", ("95980020140005595040",), brand="global omnium|aguas de valencia", also="Aguas de Valencia"),
    "talgo": Group("Talgo", ("95980037JECHVQDJDT59",), "", "talgo"),
    "accenture": Group("Accenture", brand="accenture"),
    "redeia": Group("Redeia", (), "A78003662", "redeia|red electrica|reintel", "Red Eléctrica"),
    "enagas": Group("Enagás", (), "A28294726", "enagas"),
    "stellantis": Group("Stellantis", ("549300XW25V3TZKGD676",), brand="stellantis|peugeot citroen|opel espana", also="Peugeot, Citroën y Opel"),
    "volkswagen": Group("Volkswagen y Seat", ("529900NNUPAGGOMPXZ31",), brand="^seat|volkswagen"),
    "schneider": Group("Schneider Electric", ("969500A1YF1XUYYXS284",), brand="schneider electric"),
    "tpf": Group("TPF", ("549300Q9L2ULWWLYGC39",), brand="tpf"),
    "tr-construya": Group("TR Construya", ("95980020140005840256",), brand="tr construya"),
}
# Companies that changed hands: tax number -> (group they belong to now, day, document). The name on old contracts is the former one.
MOVED: dict[str, tuple[str, str, str]] = {
    "A83709873": ("serveo", "2023-12-01", "https://sacyr.com/-/venta-sacyr-facilities-serveo"),
    "B85621159": ("serveo", "2023-12-01", "https://sacyr.com/-/venta-sacyr-facilities-serveo"),
    "A85621159": ("serveo", "2023-12-01", "https://sacyr.com/-/venta-sacyr-facilities-serveo"),
    "A78913431": ("vinci", "2021-12-31", "https://www.vinci.com/sites/default/files/medias/file/2026/06/vinci-full-list-controlled-companies-2026-en.pdf"),
    **{nif: ("indra", "2025-12-30", "https://www.indragroup.com/cms-content/2025/12/251230-NP-Indra-Group-Cierre-Adquisicion-Hispasat.pdf") for nif in ("A79201075", "B35641315", "A83048363")},
}
# Parents whose list of controlled companies is a document of their own, not an XHTML of the Spanish regulator.
LISTS = {
    "vinci": {"url": "https://www.vinci.com/sites/default/files/medias/file/2026/06/vinci-full-list-controlled-companies-2026-en.pdf", "file": "vinci-sociedades.pdf", "row": r"^\s*(\S.*?)\s{2,}Spain\s+(\d+)[,.]\d+\s+Full consolidation"},
    "ferrovial": {"url": "https://static-iai.ferrovial.com/wp-content/uploads/sites/14/2026/05/14093919/estados-financieros-consolidados.pdf", "file": "ferrovial-cuentas.pdf", "row": r"^\s*(\S.*?(?:S\.?A\.?U?|S\.?L\.?U?)\.?)\s*(?:\([a-z]\))?\s*\*?\s{2,}(?:P\s+)?\S.*?\s(\d+)[,.]\d+%$"},
}


def registry() -> tuple[dict[str, str], dict[str, dict]]:
    """Tax number -> LEI, and LEI -> what the registry says of that company and of its owners."""
    order = {"ISSUED": 0, "LAPSED": 1}
    read = lambda n: list(csv.DictReader(gzip.open(RAW / n, "rt", encoding="utf-8")))  # noqa: E731
    lei: dict[str, str] = {}
    firms: dict[str, dict] = {}
    for r in sorted(read("espanolas.csv.gz"), key=lambda r: (order.get(r["registro"], 2), r["lei"])):
        firms[r["lei"]] = {"name": r["nombre"], "country": r["pais"], "nif": r["nif"], "up": r["matriz_ultima"] or r["matriz_directa"], "lapsed": r["registro"] != "ISSUED"}
        if r["nif"]:
            lei.setdefault(r["nif"], r["lei"])
    for r in read("matrices.csv.gz"):
        firms.setdefault(r["lei"], {"name": r["nombre"], "country": r["pais"], "nif": "", "up": r["matriz_ultima"] or r["matriz_directa"]})
    return lei, firms


def top(code: str, firms: dict[str, dict]) -> str:
    """The parent at the top of the chain. Two companies that declare each other stop it."""
    seen = {code}
    while (up := firms.get(code, {}).get("up")) and up not in seen and up in firms:
        seen.add(up)
        code = up
    return code


# Where the list of subsidiaries starts and ends in the accounts of each listed group, read one by one: a line that opens it and a line
# that closes it. Joint ventures, associates and what left the group come after the end. GLOBAL: the list mixes them, and each company
# says how it is consolidated in the lines after its name.
GLOBAL = re.compile(r"^integraci[oó]n( global)?$", re.I), re.compile(r"^m[eé]todo de|proporcional", re.I)
SECTIONS: dict[str, tuple] = {
    "A28004885": (r"^anexo i\b", r"^anexo ii\b"),
    "A08001851": (r"^ANEXO I$", r"^ANEXO II$"),
    "A28037224": (r"^ANEXO I$", r"^ANEXO II$"),
    "A28013811": (r"^ANEXO I: PER[IÍ]METRO DE CONSOLIDACI[OÓ]N DEL EJERCICIO 2025", r"^ANEXO I: PER[IÍ]METRO DE CONSOLIDACI[OÓ]N DEL EJERCICIO 2024", GLOBAL),
    "A48010573": (r"^Entidades dependientes \(que consolidan por integraci[oó]n global\)", r"^Negocios conjuntos y entidades asociadas"),
    "A48027056": (r"^Anexo I: Datos de empresas$", r"^Anexo II: Relaci[oó]n UTEs"),
    "A28015865": (r"^Anexo I: Per[ií]metro de consolidaci[oó]n$", r"^Sociedades registradas por puesta en equivalencia$"),
    "A28599033": (r"^2\.- Dependientes$", r"^3\.- Asociadas$"),
    "A36046993": (r"^Sociedades dependientes incluidas en la consolidaci[oó]n", r"^Anexo II$"),
    "A08015497": (r"^ANEXO I\. Sociedades de Naturgy", r"^2\. Sociedades de negocios conjuntos"),
    "A78003662": (r"^A\) Sociedades Consolidadas por el M[eé]todo de Integraci[oó]n Global", r"^B\) Sociedades consolidadas"),
    "A28294726": (r"^ANEXO I\. Sociedades dependientes", r"^ANEXO II\."),
    "A64907306": (r"^ANEXO I\. ?Sociedades dependientes incluidas en el per[ií]metro", r"^ANEXO (II\b|I\. ?Sociedades dependientes .*2024)"),
    "A48010615": (r"^Anexo I$", r"^Anexo II$", (re.compile(r"^G$"), re.compile(r"^E$"))),
    "A78374725": (r"^Anexo IA: Principales sociedades", r"^Anexo IB:", (re.compile(r"^I\.G\.$"), re.compile(r"^P\.E\.$"))),
}


# The same for the joint ventures (UTE) each group takes part in, with its share.
VENTURES: dict[str, tuple] = {
    "A28004885": (r"^ANEXO II$", r"^ANEXO III$"),
    "A28037224": (r"^ANEXO V$", r"^INFORME DE GESTI[OÓ]N"),
    "A28013811": (r"^ANEXO II: PRINCIPALES UTE.S DEL GRUPO SACYR DEL EJERCICIO 2025", r"^ANEXO III"),
    "A48027056": (r"^Anexo II: Relaci[oó]n UTEs Integradas$", r"^Anexo III: INFORMACI[OÓ]N FISCAL"),
    "A28599033": (r"^Datos de las actividades conjuntas explotadas conjuntamente", r"^31 de diciembre de 2024$"),
    "A36046993": (r"^Anexo III - Uniones Temporales", r"^\(\*\) Datos aportado"),
}


def section(key: str, first: str, last: str) -> list[str]:
    """The lines of the accounts of a listed group between two headings."""
    text = gzip.decompress((RAW / "cuentas" / f"{key}.txt.gz").read_bytes()).decode().split("\n")
    a, b = (re.compile(p, re.I if p.startswith("^anexo") else 0) for p in (first, last))
    for start in (i for i, x in enumerate(text) if a.search(x)):
        end = next((i for i in range(start + 1, len(text)) if b.search(text[i])), len(text))
        if end - start > 60:                                                     # not the table of contents
            return text[start:end]
    raise RuntimeError(f"no {first} in the accounts of {key}")


def venture(name: str) -> str:
    """The name of a joint venture with no 'UTE' and nothing in brackets: 'UTE VACIM (Indra Sistemas S.A - EM&E)' -> 'vacim'."""
    return re.sub(r"^(ute)+", "", tight(re.sub(r"\(.*?\)", " ", name)))


def shares(key: str) -> dict[str, float]:
    """Share of a group in each joint venture, in %, as its accounts say: the figure closes the line of the name or comes in the next ones."""
    found, out = section(key, *VENTURES[key]), {}
    pct = re.compile(r"(?<![\d.,])(?:(\d{1,3},\d{1,2})(?=\s?%|\s|$)|(\d{1,3})(?=\s?%))")
    for i, x in enumerate(found):
        m = pct.search(x)
        if not m or not 0 < (share := float((m[1] or m[2]).replace(",", "."))) <= 100:
            continue
        before = [x[:m.start()]] if re.search(r"[A-Za-z]{2}", x[:m.start()]) else []
        j = i - 1                                                                # the name may take two lines, or have the address behind it
        while j >= 0 and len(before) < 3 and not pct.search(found[j]):
            before.insert(0, found[j])
            j -= 1
        for name in {*map(venture, before), *(venture(" ".join(before[k:])) for k in range(len(before)))}:
            if len(name) > 3:
                out.setdefault(name, share)
    return out


def lines(key: str) -> list[str]:
    """The lines of a group's list of subsidiaries."""
    if key in LISTS:
        out = subprocess.run(["pdftotext", "-layout", str(RAW / "listas" / LISTS[key]["file"]), "-"], check=True, capture_output=True, text=True).stdout.split("\n")
        row = re.compile(LISTS[key]["row"])
        return [m[1] for x in out if (m := row.match(x)) and int(m[2]) > 50]
    found = section(key, *SECTIONS[key][:2])
    if len(SECTIONS[key]) > 2:
        good, bad = SECTIONS[key][2]
        how = lambda i: next((bool(good.search(x)) for x in found[i + 1:i + 14] if good.search(x) or bad.search(x)), False)      # noqa: E731
        found = [x for i, x in enumerate(found) if how(i)]
    names = [y for x in found for y in re.split(r"\s*(?:\(\d\)|\bn\.a\.)\s+", x)]           # two names in one line, each with the mark of its auditor
    return [m[1] if (m := NAME.match(x)) else x for x in names]


NAME = re.compile(r"(.{3,}?\bS\. ?[AL]\.(?: ?U\.?)?)(?:\s|$)")                 # what follows the legal form is the address or a call to a note


# A line of the accounts is a company if it closes with its legal form, or with a comma when the form falls on the next line.
FORM = re.compile(r"\bS\. ?(A|L|COOP|C)\b|\bS[AL]U?\b|sociedad (an[oó]nima|limitada)|\w+ \w+.*,\s*$", re.I)


# What separates the partners in the name of a joint venture. 'y', 'e' and 'con' may be part of a name, so they come second.
LEGAL = r"\bS\.? ?(?:A|L|C)\.?(?: ?[UL]\.?)?(?=[\s,;.)&/–-]|$)|\bS[AL]U?\b|[,;&/()–_]| - |\bUTE\b|\bU\.T\.E\.?|uni[oó]n temporal(?: de empresas)?"
PARTNERS = re.compile(LEGAL, re.I), re.compile(LEGAL + r"| y | e | con ", re.I)


def partners(name: str) -> list[list[str]]:
    """The partners a joint venture names, cut in the two ways: 'TELEFÓNICA SOLUCIONES, S.A. - TELEFÓNICA MÓVILES, S.A. UTE' -> two."""
    cuts = [[x for x in cut.split(name) if x and len(re.sub(r"[^a-záéíóúñçà-ü]", "", x.lower())) > 2 and tight(x)] for cut in PARTNERS]
    return [x for x in cuts if len(x) > 1]


def members(names: dict[str, str]) -> dict[str, tuple[str, str]]:
    """Tax number -> (group, proof) of the companies among `names` (tax number -> official name) that belong to GROUPS.

    Proof is `cuentas` (named in the accounts of the group), `matriz` (declares it as its parent), `marca` (carries its brand and
    declares no other parent), `venta` (changed hands: MOVED) or `ute` (a joint venture of companies of the group). Two companies
    with one name are never told apart by the accounts.
    """
    lei, firms = registry()
    roots = {code: slug for slug, g in GROUPS.items() for code in g.roots}
    same: dict[str, list[str]] = defaultdict(list)
    for nif, name in names.items():
        if LEGAL_NIF.match(nif) and nif[0] != "U":
            same[tight(name)].append(nif)
    out = {nif: (slug, "venta") for nif, (slug, _, _) in MOVED.items() if nif in names}
    for slug, g in GROUPS.items():
        for x in (lines(g.accounts) if g.accounts else ()):
            t = tight(x)
            if len(t) > 4 and FORM.search(x) and len(same.get(t, ())) == 1 and same[t][0] not in g.skip:
                out.setdefault(same[t][0], (slug, "cuentas"))
    brands = [(slug, re.compile(rf"\b(?:{g.brand})\b"), set(g.skip)) for slug, g in GROUPS.items() if g.brand]
    branded = lambda words, nif="": next((s for s, brand, skip in brands if nif not in skip and brand.search(words)), None)     # noqa: E731
    for nif, name in names.items():
        if nif in out or nif[0] not in "ABCDFNW" or not LEGAL_NIF.match(nif):     # companies: not foundations, joint ventures or public bodies
            continue
        code, words = lei.get(nif), norm(name)
        root = top(code, firms) if code else None
        slug = roots.get(root) or (root != code and branded(norm(firms[root]["name"]))) or None      # a parent may be known by its name only
        named = branded(words, nif)
        if slug and nif not in GROUPS[slug].skip and (not firms[code]["lapsed"] or named == slug or nif in GROUPS[slug].own):
            out[nif] = (slug, "matriz")
        elif root == code and named:                                              # no parent declared, or not in the registry
            out[nif] = (named, "marca")
    own = called(out, names)
    for nif, name in names.items():
        if nif[0] == "U" and LEGAL_NIF.match(nif) and (slug := inner(name, own)):
            out[nif] = (slug, "ute")
    return out


COMMON = {"infraestructuras", "construcciones", "servicios", "obras", "instalaciones", "ingenieria", "mantenimiento", "conservacion", "seguridad", "limpieza", "energia"}


def called(member: dict[str, tuple[str, str]], names: dict[str, str]) -> dict[str, set[str]]:
    """Names of the companies of each group, to find them in the name of a joint venture. 'E y A Infraestructuras' leaves a common word: out."""
    own: dict[str, set[str]] = defaultdict(set)
    for nif, (slug, _) in member.items():
        if nif[0] != "U" and tight(names[nif]) not in COMMON:
            own[slug].add(tight(names[nif]))
    return own


WORDS = {slug: re.compile(rf"\b(?:{'|'.join(filter(None, (g.brand, g.signs)))})\b") for slug, g in GROUPS.items() if g.brand or g.signs}


def inner(name: str, own: dict[str, set[str]]) -> str | None:
    """The group every partner of a joint venture belongs to, by the names in its own. `own`: names of the companies of each group."""
    return next((s for cut in partners(name) for s in GROUPS if all(s in WORDS and WORDS[s].search(norm(x)) or tight(x) in own.get(s, ()) for x in cut)), None)
