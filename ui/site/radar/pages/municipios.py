"""/municipios/: one page per town hall, one per province, and national rankings, from the committed open data."""
from __future__ import annotations

import csv
import statistics as st
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date

import elections
import kit
from kit import Page, bars, big_eur, columns, dataset_ld, dumbbell, esc, eur, fecha, figure, link, md, num, num1, pct, people, prose, section, slug, sources, stats, table

from . import contratos, subvenciones

BASE = "municipios/"
BANDS = ((0, 100, "hasta 100"), (101, 500, "de 101 a 500"), (501, 1000, "de 501 a 1.000"), (1001, 2000, "de 1.001 a 2.000"),
         (2001, 5000, "de 2.001 a 5.000"), (5001, 10000, "de 5.001 a 10.000"), (10001, 20000, "de 10.001 a 20.000"),
         (20001, 50000, "de 20.001 a 50.000"), (50001, 100000, "de 50.001 a 100.000"), (100001, 500000, "de 100.001 a 500.000"),
         (500001, 10**9, "más de 500.000"))
YEARS = [str(y) for y in range(2013, 2026)]
NEXT_VOTE = elections.local_vote(max(date.today(), elections.day(elections.CHECKED))).isoformat()
FAMILY_COLOR = {"PP": "#2a78d6", "PSOE": "#d8412f", "Vox": "#3a9d3a", "Junts": "#13b3ad", "ERC y Acord Municipal": "#eda100", "EH Bildu": "#8bbf2f",
                "PNV": "#2f7d3b", "IU, Podemos y confluencias": "#7a3b8f", "Ciudadanos": "#eb6834", "Compromís": "#e07b27", "BNG": "#7fb2e5"}
OTHER = "#8a8f98"
IN_DEPTH = {"28061": "galapagar"}   # towns with pages of their own, by module: the standard page is not written for them
SRC = {
    "deuda": "https://www.hacienda.gob.es/es-ES/CDI/Paginas/SistemasFinanciacionDeuda/InformacionEELLs/DeudaViva.aspx",
    "pmp": "https://www.hacienda.gob.es/es-ES/CDI/Paginas/PeriodoMedioPago/PeriodoMedioPago.aspx",
    "ispa": "https://digital.gob.es/funcion-publica/dgfp/espacio-ispa/estadisticas",
    "cuentas": "https://www.rendiciondecuentas.es/es/observatorioderendicion/",
    "cargos": "https://concejales.redsara.es/consulta/",
    "ine": "https://www.ine.es/dyngs/INEbase/operacion.htm?c=Estadistica_C&cid=1254736177011&menu=resultados&idp=1254734710990",
}


def f(v):
    return float(v) if v not in ("", None) else None


def i(v):
    return int(float(v)) if v not in ("", None) else None


class Data:
    def __init__(self, ctx):
        self.ctx, self.live = ctx, {x.get("module") for x in kit.SECTIONS if x["live"]}
        self.info = ctx.data("municipios.json")
        self.rows = []
        with ctx.public("datos/municipios/municipios.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["pop"] = i(r["habitantes_2026"]) or 0
                r["at"] = (float(r["latitud"]), float(r["longitud"]))
                r["pay"] = f(r["sueldo_alcaldia_2024"])
                r["days"] = f(r["dias_pago"])
                r["debt"] = f(r["deuda_2025"])
                r["dph"] = r["debt"] / r["pop"] if r["pop"] and r["debt"] is not None else None
                r["n30"], r["nq"] = i(r["trimestres_mas_30_dias"]), i(r["trimestres_con_dato"])
                r["band"] = next(k for k, (a, b, _) in enumerate(BANDS) if a <= r["pop"] <= b)
                r["missing"] = [y for y in ("2022", "2023", "2024") if r[f"cuenta_{y}"] == "no"]
                r["scope"] = r["cuenta_2024"] != ""
                r["url"] = f"/{BASE}{r['ruta']}/"
                self.rows.append(r)
        self.pmp = defaultdict(dict)
        with ctx.public("datos/municipios/pago-a-proveedores.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                self.pmp[r["ine"]][r["trimestre"]] = f(r["dias_pago"])
        self.seats = defaultdict(list)
        with ctx.public("datos/municipios/composicion-plenos.csv").open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                self.seats[r["ine"]].append((r["partido"], r["familia_partido"], int(r["concejales"])))
        self.names = Counter(r["municipio"] for r in self.rows)
        self.quarters = self.info["quarters"]
        self.last = self.info["last_quarter"]
        self.band = defaultdict(list)
        self.prov = defaultdict(list)
        for r in self.rows:
            self.band[r["band"]].append(r)
            self.prov[r["provincia"]].append(r)
        self.med, self.sorted_dph = {}, {}
        for b, rs in self.band.items():
            pays = [r["pay"] for r in rs if r["pay"] is not None]
            days = [r["days"] for r in rs if r["days"] is not None]
            dph = sorted(r["dph"] for r in rs if r["dph"] is not None)
            self.med[b] = {"pay": st.median(pays), "days": st.median(days), "dph": st.median(dph), "n": len(rs)}
            self.sorted_dph[b] = dph
        for rs in self.prov.values():
            rs.sort(key=lambda r: -r["pop"])

    def full(self, r):
        """Name, with the province when another town has the same one."""
        return f"{r['municipio']} ({r['provincia']})" if self.names[r["municipio"]] > 1 else r["municipio"]


def qname(q: str) -> str:
    y, m = q.split("-")
    return f"{ {'03': 'marzo', '06': 'junio', '09': 'septiembre', '12': 'diciembre'}[m] } de {y}"


def years_text(ys: list[str]) -> str:
    return ys[0] if len(ys) == 1 else ", ".join(ys[:-1]) + " ni " + ys[-1]


def since_text(iso: str) -> str:
    return "" if not iso else f" desde {fecha(iso[:7])}"


def duties(d: Data, r: dict) -> list[str]:
    """The checklist of legal duties, one list item each; also used by the page of Galapagar."""
    out = []

    def duty(state, title, text):
        tag = {"no": ("no", "No cumple"), "si": ("si", "Cumple"), "nd": ("nd", "Sin dato"), "ni": ("no", "No informó")}[state]
        out.append(f'<li><span class="tag {tag[0]}">{tag[1]}</span><b>{esc(title)}</b><p>{md(text)}</p></li>')

    if not r["scope"]:
        where = "la Cámara de Comptos de Navarra" if r["comunidad"] == "Navarra" else "el Tribunal Vasco de Cuentas Públicas"
        duty("nd", "Presentar sus cuentas cada año", f"Este ayuntamiento rinde ante {where}; no aparece en el registro del Tribunal de Cuentas.")
    elif r["missing"]:
        duty("no", "Presentar sus cuentas cada año", f"No consta la cuenta general de {years_text(r['missing'])}. El plazo de cada ejercicio acaba el 15 de octubre del año siguiente.")
    else:
        duty("si", "Presentar sus cuentas cada año", "Constan las cuentas generales de 2022, 2023 y 2024.")
    if r["days"] is None:
        duty("ni", "Decir cuánto tarda en pagar", f"No hay dato de {qname(d.last)}. En los últimos {len(d.quarters)} trimestres informó en {r['nq']}.")
    else:
        extra = f" Superó el límite en {r['n30']} de los {r['nq']} trimestres con dato desde junio de 2023." if r["n30"] else " No ha superado el límite en ningún trimestre desde junio de 2023."
        duty("no" if r["days"] > 30 else "si", "Pagar a proveedores en 30 días", f"Tardó {num1(r['days'])} días de media en {qname(d.last)}.{extra}")
    if r["informo_sueldos_2024"] == "no":
        duty("ni", "Informar de los sueldos de sus cargos", "No facilitó al Ministerio cuánto cobraron sus cargos electos en 2024.")
    elif r["informo_sueldos_2024"] == "si":
        duty("si", "Informar de los sueldos de sus cargos", "Comunicó lo que cobraron sus cargos electos en 2024.")
    return out


def town(d: Data, r: dict) -> Page:
    name, prov, band = d.full(r), r["provincia"], BANDS[r["band"]][2]
    med = d.med[r["band"]]
    gov = r["partido"] if r["familia_partido"] == "Otros e independientes" else r["familia_partido"].replace(" y Acord Municipal", "")
    debt0 = (r["debt"] or 0) < 500
    # --- summary
    bits = [f"**{num(r['pop'])} habitantes**; gobierna {gov}{since_text(r['en_el_cargo_desde'])}."]
    bits.append("No tiene deuda con bancos." if debt0 else f"Debe **{eur(r['dph'])} por habitante**.")
    if r["days"] is None:
        bits.append(f"No comunicó cuánto tarda en pagar en {qname(d.last)}.")
    else:
        bits.append(f"Tarda **{num(r['days'])} días** en pagar a sus proveedores" + (", más de los 30 que permite la ley." if r["days"] > 30 else ", dentro del límite de 30."))
    if r["missing"]:
        bits.append(f"No ha presentado las cuentas de **{years_text(r['missing'])}**.")
    elif r["scope"]:
        bits.append("Ha presentado las cuentas de 2022, 2023 y 2024.")
    tiles = [
        ("Deuda por habitante", "0 €" if debt0 else eur(r["dph"]), f"a 31-12-2025; mediana de su tamaño: {eur(med['dph'])}"),
        ("Días que tarda en pagar", num(r["days"]) if r["days"] is not None else "sin dato", f"{qname(d.last)}; el límite legal es 30"),
        ("Sueldo de la alcaldía", eur(r["pay"]) if r["pay"] is not None else "sin dato", f"bruto anual en 2024; mediana de su tamaño: {eur(med['pay'])}"),
        ("Cuentas sin presentar", f"{len(r['missing'])} de 3" if r["scope"] else "otro registro", "ejercicios 2022, 2023 y 2024"),
    ]
    body = [stats(tiles), section(f"¿Cumple el Ayuntamiento de {r['municipio']} con sus obligaciones?", f'<ul class="checks">{"".join(duties(d, r))}</ul>', id="obligaciones")]
    # --- government
    seats = d.seats[r["ine"]]
    total = sum(n for _, _, n in seats)
    own = next((n for p, _, n in seats if p == r["partido"]), 0)
    maj = f"Su lista tiene {own} de los {total} puestos del pleno" + (", mayoría absoluta." if own * 2 > total else ", sin mayoría absoluta.") if own else ""
    who = f"{r['alcaldia']} ({r['partido']}) ocupa la alcaldía{since_text(r['en_el_cargo_desde'])}." if r["cargo"].startswith("Alcalde") else f"Está al frente una gestora, presidida por {r['alcaldia']}{since_text(r['en_el_cargo_desde'])}."
    top = seats[:8]
    rest = sum(n for _, _, n in seats[8:])
    rows = [(p.title() if len(p) > 24 else p, n, None, FAMILY_COLOR.get(fam, OTHER)) for p, fam, n in top] + ([("Otros", rest, None, OTHER)] if rest else [])
    body.append(section(f"¿Quién gobierna en {r['municipio']}?", prose(f"{who} {maj} Las próximas elecciones municipales son el [{fecha(NEXT_VOTE)}](/calendario-electoral/)."), bars(rows, lambda v: num(v)),
                        f'<p class="note">Concejales por lista. Registro de cargos electos del Gobierno a {fecha(d.info["council_snapshot"])}: los relevos posteriores aún no figuran.</p>', id="gobierno"))
    # --- pay
    h = f"¿Cuánto cobra el alcalde o la alcaldesa de {r['municipio']}?"
    if r["pay"] is None:
        body.append(section(h, prose(f"No se sabe: el ayuntamiento no facilitó el dato de 2024 al Ministerio, como otros 1.194. En municipios {band} habitantes, la mediana es de {eur(med['pay'])} brutos al año."), id="sueldo"))
    else:
        ded = {"Exclusiva": "con dedicación exclusiva", "Parcial": "con dedicación parcial", "Sin dedicación": "sin dedicación: solo percibe dietas por asistir a reuniones"}[r["dedicacion_alcaldia"]]
        diff = r["pay"] - med["pay"]
        cmp_ = f"La mediana en municipios {band} habitantes es de {eur(med['pay'])}" + (f": {eur(abs(diff))} {'más' if diff > 0 else 'menos'}." if abs(diff) > 1 and med["pay"] else ".")
        cc = i(r["concejales_con_dedicacion"]) or 0
        paras = [f"**{eur(r['pay'])} brutos en 2024**, {ded}. {cmp_}",
                 f"El resto del pleno cobró {eur(f(r['retribucion_concejales_2024']))} en total; {cc} {'concejal tuvo' if cc == 1 else 'concejales tuvieron'} dedicación exclusiva o parcial."]
        if r["supera_tope_2024"] == "si":
            paras.append(f"Está por encima del tope general para su población ({eur(f(r['tope_legal_2024']))} en 2024). La ley no cuenta en ese tope la antigüedad de los funcionarios, que el dato oficial no separa: puede tener explicación.")
        body.append(section(h, prose(*paras), id="sueldo"))
    # --- debt
    series = [(y, f(r[f"deuda_{y}"])) for y in YEARS]
    first = next((v for _, v in series if v is not None), None)
    if debt0 and max(v or 0 for _, v in series) < 500:
        body.append(section(f"¿Cuánto debe el Ayuntamiento de {r['municipio']}?", prose("Nada a los bancos: no ha tenido deuda financiera a cierre de año desde 2013."), id="deuda"))
    else:
        rank = 100 * bisect_left(d.sorted_dph[r["band"]], r["dph"] or 0) / len(d.sorted_dph[r["band"]])
        change = "" if not first or first < 500 else (f" En 2013 debía {big_eur(first)}: " + (f"ha bajado un {num(100 * (1 - r['debt'] / first))} %." if r["debt"] < first else f"ha subido un {num(100 * (r['debt'] / first - 1))} %."))
        pos = f" Por habitante debe más que el {num(rank)} % de los municipios {band} habitantes." if rank >= 1 and not debt0 else ""
        body.append(section(f"¿Cuánto debe el Ayuntamiento de {r['municipio']}?", prose(f"**{big_eur(r['debt'])}** al cerrar 2025.{change}{pos}"),
                            columns([(y, v) for y, v in series], big_eur, every=3), '<p class="note">Deuda financiera a 31 de diciembre. No incluye facturas pendientes con proveedores.</p>', id="deuda"))
    # --- payment
    pm = d.pmp[r["ine"]]
    if r["nq"]:
        body.append(section(f"¿Paga a tiempo el Ayuntamiento de {r['municipio']}?", columns([(q[5:] + "/" + q[2:4], pm.get(q)) for q in d.quarters], lambda v: f"{num1(v)} días", ref=("30 días", 30), hot=lambda v: v > 30, every=3),
                            '<p class="note">Periodo medio de pago del ayuntamiento y sus entidades, por trimestre. Rayado: no informó.</p>', id="pagos"))
    if "contratos" in d.live:
        body.append(contratos.town_block(d.ctx, r))
    if "subvenciones" in d.live:
        body.append(subvenciones.town_block(d.ctx, r))
    # --- neighbours
    near = [x for x in sorted(d.prov[prov], key=lambda x: abs(x["pop"] - r["pop"])) if x is not r][:8]
    if near:
        body.append(section(f"Otros ayuntamientos de {prov} de tamaño parecido", '<ul class="links">' + "".join(f"<li>{link(x['url'], x['municipio'])}</li>" for x in near) + "</ul>",
                            prose(f"[Todos los de {prov}](/{BASE}{slug(prov)}/) · [Buscar otro](/{BASE})"), id="cerca"))
    body.append(section("De dónde salen los datos", prose(
        f"[Deuda]({SRC['deuda']}) y [periodo medio de pago]({SRC['pmp']}): Ministerio de Hacienda. [Sueldos]({SRC['ispa']}): Función Pública (ISPA), con lo que declara cada ayuntamiento. "
        f"[Cuentas]({SRC['cuentas']}): Tribunal de Cuentas, a {fecha(d.info['accounts_updated'])}. [Cargos]({SRC['cargos']}): registro de alcaldes y concejales. Población: [INE]({SRC['ine']}), 1 de enero de 2026. "
        f"[Descarga la tabla completa](/datos/municipios/municipios.csv) o [mira cómo se hace](/metodologia-integridad/#municipios)."), id="fuentes"))
    title = f"Ayuntamiento de {name}: alcaldía, sueldo, deuda y cuentas"
    pay_txt = f"la alcaldía cobró {eur(r['pay'])} en 2024" if r["pay"] is not None else "no informó del sueldo de la alcaldía"
    desc = f"Gobierna {gov}, {pay_txt}, debe {eur(0 if debt0 else r['dph'])} por habitante y {'tarda ' + num(r['days']) + ' días en pagar' if r['days'] is not None else 'no dice cuánto tarda en pagar'}. {name}, con datos oficiales."
    org = {"@type": "WebPage", "@id": f"{kit.SITE}{r['url']}#page", "url": kit.SITE + r["url"], "name": title, "inLanguage": "es-ES", "dateModified": d.info["retrieved"], "isPartOf": {"@id": f"{kit.SITE}/#website"},
           "about": {"@type": "GovernmentOrganization", "name": f"Ayuntamiento de {r['municipio']}", "areaServed": {"@type": "AdministrativeArea", "name": f"{r['municipio']}, {prov}"}}}
    return Page(path=r["url"][1:], title=title, description=desc, h1=f"Ayuntamiento de {name}", crumb=r["municipio"], eyebrow=f"Ayuntamientos · {prov}" + ("" if r["comunidad"] in (prov, "Comunidad de " + prov, "Región de " + prov) else f" ({r['comunidad']})"),
                dek=" ".join(bits), crumbs=[("Ayuntamientos", f"/{BASE}"), (prov, f"/{BASE}{slug(prov)}/")], body="".join(body), ld=[org], brand=False, cls="perfil")


def share(rs, test):
    return 100 * sum(1 for r in rs if test(r)) / len(rs) if rs else 0.0


def province(d: Data, prov: str, nat: dict) -> Page:
    rs = d.prov[prov]
    pop = sum(r["pop"] for r in rs)
    scope = [r for r in rs if r["scope"]]
    noacc = [r for r in scope if "2024" in r["missing"]]
    known = [r for r in rs if r["days"] is not None]
    late = [r for r in known if r["days"] > 30]
    debt = sum(r["debt"] or 0 for r in rs)
    pays = sorted([r for r in rs if r["pay"] is not None], key=lambda r: -r["pay"])
    parties = Counter(r["familia_partido"] for r in rs).most_common()
    lead = parties[0]
    single = len(rs) == 1
    tiles = [
        ("Ayuntamientos", num(len(rs)), f"{num(pop)} habitantes"),
        ("Sin las cuentas de 2024", f"{len(noacc)}" if scope else "otro registro", f"{pct(share(scope, lambda r: '2024' in r['missing']), 0)}; en España, {pct(nat['noacc'], 0)}" if scope else "rinden ante el órgano de cuentas de su comunidad"),
        ("Pagan fuera de plazo", f"{len(late)}", f"{pct(share(known, lambda r: r['days'] > 30), 0)} de los {len(known)} que informan; en España, {pct(nat['late'], 0)}"),
        ("Deuda por habitante", eur(debt / pop), f"en España, {eur(nat['dph'])}"),
    ]
    rows = []
    for r in rs:
        rows.append([link(r["url"], r["municipio"]), (num(r["pop"]), r["pop"]), r["partido"] if len(r["partido"]) < 26 else r["partido"][:24] + "…",
                     (eur(r["pay"]) if r["pay"] is not None else "no informó", r["pay"] if r["pay"] is not None else -1),
                     (eur(r["dph"]) if (r["debt"] or 0) >= 500 else "0 €", round(r["dph"] or 0)),
                     (num(r["days"]) if r["days"] is not None else "no informó", r["days"] if r["days"] is not None else -1),
                     (", ".join(r["missing"]) or ("al día" if r["scope"] else "·"), len(r["missing"]))])
    t = table(["Ayuntamiento", ("Habitantes", "n"), "Gobierna", ("Sueldo alcaldía 2024", "n"), ("Deuda por hab.", "n"), ("Días en pagar", "n"), "Cuentas sin presentar"], rows,
              filter_label="Filtrar por nombre o partido", raw=(0,))
    findings = []
    if noacc:
        big = sorted(noacc, key=lambda r: -r["pop"])[:3]
        findings.append(f"**{len(noacc)} {'ayuntamiento no ha' if len(noacc) == 1 else 'ayuntamientos no han'} presentado las cuentas de 2024.** " + ("El mayor es" if len(noacc) == 1 else "Los mayores son") + " " + ", ".join(f"[{r['municipio']}]({r['url']})" for r in big) + ".")
    elif scope:
        findings.append("**Todos han presentado las cuentas de 2024** ante el Tribunal de Cuentas.")
    if late:
        w = max(late, key=lambda r: r["days"])
        findings.append(f"**{len(late)} {'paga' if len(late) == 1 else 'pagan'} a sus proveedores fuera de plazo.** El que más tarda es [{w['municipio']}]({w['url']}), {num(w['days'])} días; la ley permite 30.")
    if len(known) < len(rs):
        findings.append(f"**{len(rs) - len(known)} no comunicaron cuánto tardan en pagar** en {qname(d.last)}.")
    if pays:
        findings.append(f"**La alcaldía mejor pagada en 2024 fue la de [{pays[0]['municipio']}]({pays[0]['url']})**, con {eur(pays[0]['pay'])} brutos. {sum(r['pay'] == 0 for r in pays)} no cobraron nada.")
    ind = max((r for r in rs if r["pop"] >= 1000), key=lambda r: r["dph"] or 0, default=None)
    if ind and (ind["dph"] or 0) > 50 and not single:
        findings.append(f"**El más endeudado de más de 1.000 habitantes es [{ind['municipio']}]({ind['url']})**, con {eur(ind['dph'])} por habitante.")
    for r in rs:
        if r["ine"] in IN_DEPTH:
            findings.append(f"**{r['municipio']}, al detalle:** [qué vota su pleno, qué obras hay, en qué se gasta el dinero y cuánto cuesta vivir allí]({r['url']}).")
    body = stats(tiles) + section("Lo más destacado", kit.bullets(findings), id="resumen")
    if not single:
        body += section(f"Los {num(len(rs))} ayuntamientos de {prov}, uno a uno", prose("Pulsa en una columna para ordenar. El nombre lleva a su ficha."), t, id="tabla")
        body += section("Qué partidos gobiernan", bars([(p, n, None, FAMILY_COLOR.get(p, OTHER)) for p, n in parties[:8]], num), id="partidos")
    else:
        body += section("Ficha", prose(f"[Ver la ficha completa de {rs[0]['municipio']}]({rs[0]['url']})"), id="tabla")
    body += section("Otras provincias", '<ul class="links">' + "".join(f"<li>{link(f'/{BASE}{slug(p)}/', p)}</li>" for p in sorted(d.prov, key=slug) if p != prov) + "</ul>", id="provincias")
    title = f"Ayuntamientos de {prov}: alcaldes, sueldos y deuda" if not single else f"{prov}: gobierno, sueldos, deuda y pagos de la ciudad"
    lead_txt = f"{lead[0]} gobierna en {lead[1]}" if lead[0] != "Otros e independientes" else f"las listas locales e independientes gobiernan en {lead[1]}"
    dek = f"{num(len(rs))} ayuntamientos y {num(pop)} habitantes. {lead_txt[0].upper() + lead_txt[1:]}." if not single else f"{num(pop)} habitantes."
    return Page(path=f"{BASE}{slug(prov)}/", title=title, h1=f"Los ayuntamientos de {prov}: quién gobierna, cuánto cobran y qué deben" if not single else f"{prov}: quién gobierna, cuánto cobra y qué debe",
                description=f"Los {num(len(rs))} ayuntamientos de {prov} en una tabla: partido, sueldo de la alcaldía, deuda por habitante, días que tardan en pagar y cuentas sin presentar." if not single else f"Quién gobierna {prov}, cuánto cobra su presidencia, cuánto debe por habitante y si paga a tiempo a sus proveedores, con datos oficiales.",
                crumb=prov, eyebrow="Ayuntamientos por provincia", dek=dek, crumbs=[("Ayuntamientos", f"/{BASE}")], body=body, modified=d.info["retrieved"])


def short_source(d: Data, *keys: str) -> str:
    names = {"deuda": "Ministerio de Hacienda, deuda viva de las entidades locales a 31-12-2025", "pmp": f"Ministerio de Hacienda, periodo medio de pago, {qname(d.last)}",
             "ispa": "Función Pública, ISPA 2025 (retribuciones de 2024)", "cuentas": f"Tribunal de Cuentas y órganos autonómicos, rendición de cuentas a {fecha(d.info['accounts_updated'])}",
             "cargos": f"registro de alcaldes y concejales a {fecha(d.info['council_snapshot'])}", "ine": "INE, población a 1-1-2026"}
    return "; ".join(f"[{names[k]}]({SRC[k]})" for k in keys) + f". Descargado el {fecha(d.info['retrieved'])}."


MIN_EXPECTED = 25   # with fewer expected cases the adjusted share swings with one or two towns


def expected(d: Data, rs: list[dict], test) -> dict[str, tuple[int, float, float]]:
    """Raw share per party family and the share it would show with the national mix of regions and sizes.

    Indirect standardisation: each town is given the share of its own region and size band; raw / expected x national."""
    cells = defaultdict(list)
    for r in rs:
        cells[(r["comunidad"], r["band"])].append(test(r))
    mean = {k: sum(v) / len(v) for k, v in cells.items()}
    nat = sum(test(r) for r in rs) / len(rs)
    out = {}
    for fam in {r["familia_partido"] for r in rs}:
        g = [r for r in rs if r["familia_partido"] == fam]
        obs, exp = sum(test(r) for r in g) / len(g), sum(mean[(r["comunidad"], r["band"])] for r in g) / len(g)
        out[fam] = (len(g), 100 * obs, 100 * nat * obs / exp if exp * len(g) >= MIN_EXPECTED else None)
    return out


def highlight(ctx) -> list[dict]:
    """Findings for the home page, strongest first."""
    d = Data(ctx)
    late = [r for r in d.rows if r["pop"] > 50000 and (r["days"] or 0) > 30]
    worst = max(late, key=lambda r: r["days"])
    pays = [r["pay"] for r in d.rows if r["pay"] is not None]
    debt = sorted((r["debt"] or 0 for r in d.rows), reverse=True)
    half, run = 0, 0.0
    while run < sum(debt) / 2:
        run += debt[half]
        half += 1
    return [
        {"big": num(sum(len(r["missing"]) == 3 for r in d.rows)), "text": "ayuntamientos deben tres años seguidos de cuentas. Mira el tuyo.", "href": "/municipios/cuentas-sin-presentar/"},
        {"big": num(len(late)), "text": f"ciudades de más de 50.000 habitantes pagan tarde a sus proveedores. {worst['municipio']} tarda {num(worst['days'])} días.", "href": "/municipios/pago-a-proveedores/"},
        {"big": num(sum(p == 0 for p in pays)), "text": f"alcaldes no cobran nada. El sueldo más alto es de {eur(max(pays))}.", "href": "/municipios/sueldos-alcaldes/"},
        {"big": num(half), "text": "ayuntamientos suman la mitad de toda la deuda municipal.", "href": "/municipios/deuda/"},
    ]


def accounts_map(d: Data, legend: bool = True) -> str:
    miss = [r for r in d.rows if "2024" in r["missing"]]
    return kit.town_map([("Las ha presentado", "#b4c0cc", [r["at"] for r in d.rows if r["scope"] and "2024" not in r["missing"]]),
                         ("Rinde ante otro órgano (Navarra y País Vasco)", "#e3e7ea", [r["at"] for r in d.rows if not r["scope"]]),
                         ("No las ha presentado", "#d84a32", [r["at"] for r in miss])], f"Mapa de los {num(len(d.rows))} ayuntamientos: en rojo, los {num(len(miss))} que no han presentado las cuentas de 2024", legend_=legend)


def hub(d: Data, nat: dict) -> Page:
    rs = d.rows
    scope = [r for r in rs if r["scope"]]
    noacc = [r for r in scope if "2024" in r["missing"]]
    three = [r for r in scope if len(r["missing"]) == 3]
    known = [r for r in rs if r["days"] is not None]
    late = [r for r in known if r["days"] > 30]
    always = [r for r in rs if r["nq"] == len(d.quarters) and r["n30"] == len(d.quarters)]
    nopay = [r for r in rs if r["informo_sueldos_2024"] == "no"]
    nopmp = [r for r in rs if r["days"] is None]
    triple = [r for r in rs if "2024" in r["missing"] and r["days"] is None and r["informo_sueldos_2024"] == "no"]
    live = sum(r["pop"] for r in noacc)
    tiles = [
        ("Sin presentar las cuentas de 2024", num(len(noacc)), f"el {pct(nat['noacc'], 1)} de los ayuntamientos; ahí viven {num(live / 1e6, 1)} millones de personas"),
        ("Pagan fuera de plazo", num(len(late)), f"el {pct(nat['late'], 1)} de los que informan ({qname(d.last)})"),
        ("No dicen cuánto cobra su alcaldía", num(len(nopay)), "no facilitaron al Ministerio los sueldos de 2024"),
        ("No dicen cuánto tardan en pagar", num(len(nopmp)), f"sin dato de {qname(d.last)}"),
    ]
    finder = ('<form class="finder" data-index="/municipios/indice.json" data-base="/municipios/" role="search"><label for="pueblo">Busca tu ayuntamiento</label>'
              '<input id="pueblo" type="search" autocomplete="off" placeholder="Por ejemplo: Jaén"><ul></ul></form>')
    # consolidated figure: towns over 50,000 people
    big = [r for r in rs if r["pop"] > 50000 and r["days"] is not None]
    lab = {r["ine"]: 1 for r in sorted(big, key=lambda r: -(r["dph"] or 0))[:16] + sorted(big, key=lambda r: -r["days"])[:16]}
    lab |= {r["ine"]: 2 for r in big if r["missing"] and r["days"] > 30}
    lab |= {r["ine"]: 3 for r in sorted(big, key=lambda r: -r["days"])[:7] + sorted(big, key=lambda r: -(r["dph"] or 0))[:4] + sorted(big, key=lambda r: -r["pop"])[:2]}
    pts = [{"x": r["dph"] or 0, "y": r["days"], "name": r["municipio"], "size": 3.5 + (r["pop"] / 1e5) ** 0.5 * 3.2, "color": "#d84a32" if r["missing"] else "#2a78d6", "label": lab.get(r["ine"])} for r in big]
    bad = [r for r in big if r["missing"] and r["days"] > 30]
    worst = max((r for r in bad if len(r["missing"]) == 3), key=lambda r: r["dph"])
    scat = kit.scatter(pts, xlabel="Deuda por habitante (€), 31-12-2025", ylabel=f"Días que tarda en pagar, {qname(d.last)}", yref=("Límite legal: 30 días", 30),
                       classes=[("Ha presentado todas sus cuentas de 2022 a 2024", "#2a78d6"), ("Le falta al menos una", "#d84a32")])
    big_rows = sorted(big, key=lambda r: -r["days"])
    fig1 = figure("mapa-de-deberes", f"{worst['municipio']} junta los tres problemas: debe {eur(worst['dph'])} por vecino, tarda {num(worst['days'])} días en pagar y no ha presentado tres cuentas",
                  scat, dek=f"Las {len(big)} ciudades de más de 50.000 habitantes; {len(bad)} juntan pagos fuera de plazo y alguna cuenta sin presentar. El tamaño del círculo indica su población. Arriba, las que más tardan en pagar; a la derecha, las que más deben; en rojo, las que no han presentado alguna cuenta. Así no se puede elegir solo el dato que conviene.",
                  source=short_source(d, "deuda", "pmp", "cuentas"),
                  table_html=table(["Ciudad", ("Días en pagar", "n"), ("Deuda por hab.", "n"), "Cuentas sin presentar", "Gobierna"], [[link(r["url"], r["municipio"]), (num(r["days"], 1), r["days"]), (eur(r["dph"]), round(r["dph"] or 0)), ", ".join(r["missing"]) or "ninguna", r["familia_partido"]] for r in big_rows], raw=(0,)))
    # by region
    cc = defaultdict(list)
    for r in rs:
        cc[r["comunidad"]].append(r)
    acc = sorted(((c, share([r for r in x if r["scope"]], lambda r: "2024" in r["missing"]), len(x)) for c, x in cc.items() if x[0]["scope"] and len(x) > 1), key=lambda t: -t[1])
    zero = [c for c, v, _ in acc if v < 1]
    fig2 = figure("por-comunidad", f"En {acc[0][0]} y {acc[1][0]}, más de un tercio no ha presentado las cuentas de 2024; en {len(zero)} comunidades, casi ninguno falla",
                  bars([(c, v, None, None, f"{num(n)} ayuntamientos") for c, v, n in acc], lambda v: pct(v, 1)),
                  dek="Porcentaje de ayuntamientos que no han presentado la cuenta general de 2024. La misma ley obliga a todos. Navarra y País Vasco rinden ante sus propios órganos.",
                  source=short_source(d, "cuentas"))
    # by party
    e = expected(d, scope, lambda r: "2024" in r["missing"])
    fams = [k for k, v in sorted(e.items(), key=lambda kv: -kv[1][0]) if v[2] is not None]
    fig3 = figure("por-partido", f"Por partidos la diferencia casi desaparece al comparar pueblos parecidos: PP {pct(e['PP'][2], 1)}, PSOE {pct(e['PSOE'][2], 1)}",
                  dumbbell([(f"{k} ({num(e[k][0])})", e[k][1], e[k][2]) for k in fams], "Dato bruto", "A igualdad de comunidad y tamaño", lambda v: pct(v, 1), top=30),
                  dek=f"Ayuntamientos sin las cuentas de 2024 según el partido de su alcaldía. En bruto, {pct(e['PP'][1], 1)} con PP y {pct(e['PSOE'][1], 1)} con PSOE. Buena parte de esa distancia viene de dónde gobierna cada uno: por eso el segundo punto compara cada pueblo con los de su comunidad y su tamaño.",
                  source=short_source(d, "cuentas", "cargos"), notes="Entre paréntesis, ayuntamientos de cada familia política. No se dibujan las demás: gobiernan sobre todo donde casi nadie falla y uno o dos casos cambiarían el resultado. El partido es el de la alcaldía actual, que puede no ser el que debía presentar la cuenta.")
    ranks = [("/municipios/cuentas-sin-presentar/", "Los que no presentan sus cuentas", f"Lista completa: {num(sum(1 for r in scope if r['missing']))} ayuntamientos con alguna cuenta pendiente."),
             ("/municipios/sueldos-alcaldes/", "Sueldos de alcaldes", "Ranking de 2024, medianas por tamaño y quién supera el tope general."),
             ("/municipios/deuda/", "Los más endeudados", "Deuda por habitante a cierre de 2025 y evolución desde 2013."),
             ("/municipios/pago-a-proveedores/", "Los que más tardan en pagar", f"{num(len(always))} llevan {len(d.quarters)} trimestres seguidos fuera de plazo."),
             ("/municipios/partidos/", "Por partido", "Cuántas alcaldías tiene cada uno y si cumplen más o menos que los demás."),
             ("/municipios/sin-transparencia/", "Los que no informan", f"{num(len(triple))} no dan ni cuentas, ni sueldos, ni plazos de pago.")]
    cards = '<ul class="cards">' + "".join(f"<li>{link(u, t)}<p>{esc(x)}</p></li>" for u, t, x in ranks) + "</ul>"
    provs = '<ul class="links">' + "".join(f"<li>{link(f'/{BASE}{slug(p)}/', p)}</li>" for p in sorted(d.prov, key=slug)) + "</ul>"
    q, fld = kit.faq([
        ("¿Qué pasa si un ayuntamiento no presenta sus cuentas?", "La ley obliga a enviarlas al Tribunal de Cuentas antes del 15 de octubre del año siguiente. Si no lo hace, el Estado **puede** retenerle dinero de su parte de los impuestos, pero no está obligado ([artículo 36 de la Ley de Economía Sostenible](https://www.boe.es/buscar/act.php?id=BOE-A-2011-4117#a36)). El propio Tribunal ha pedido que esa retención sea obligatoria."),
        ("¿Cuánto cobra un alcalde en España?", f"Depende del tamaño. En 2024 la mediana fue de {eur(d.med[4]['pay'])} brutos en municipios de 2.001 a 5.000 habitantes y de {eur(d.med[9]['pay'])} en ciudades de 100.001 a 500.000. {num(sum(1 for r in rs if r['pay'] == 0))} no cobraron nada."),
        ("¿En cuánto tiempo tiene que pagar un ayuntamiento?", "En 30 días. Hacienda publica cada trimestre el periodo medio de pago de cada uno."),
        ("¿De qué fecha es el nombre del alcalde o alcaldesa?", f"Del registro oficial a {fecha(d.info['council_snapshot'])}. Los relevos posteriores no figuran todavía."),
    ])
    south = [r for r in noacc if r["comunidad"] in ("Andalucía", "Castilla-La Mancha")]
    fig0 = figure("mapa", f"{num(100 * len(south) / len(noacc))} de cada 100 están en Andalucía y Castilla-La Mancha", accounts_map(d), dek=f"Cada punto es un ayuntamiento; en rojo, los {num(len(noacc))} que no han presentado las cuentas de 2024. Pulsa en uno para ver su ficha.", source=short_source(d, "cuentas"))
    body = (finder + stats(tiles) + fig0 + prose(f"**{num(len(three))} ayuntamientos no han presentado ninguna de las tres últimas cuentas** y {num(len(always))} llevan {len(d.quarters)} trimestres seguidos pagando fuera de plazo. Todo sale de registros oficiales, ayuntamiento a ayuntamiento.")
            + fig1 + fig2 + fig3 + section("Listas y clasificaciones", cards, id="listas") + section("Por provincia", provs, id="provincias")
            + "".join(section(f"{r['municipio']}, al detalle", prose(f"En {r['municipio']} ({r['provincia']}) hemos ido más allá: [cada votación del pleno, sueldos, obras, contratos, impuestos, vivienda y barrios]({r['url']}), con el documento oficial o el minuto del vídeo."), id="al-detalle") for r in rs if r["ine"] in IN_DEPTH)
            + section("Qué no dicen estos datos", kit.bullets([
                "No presentar las cuentas no prueba que falte dinero. Impide que vecinos y órganos de control lo comprueben.",
                "La deuda es la financiera, con bancos y otras administraciones. Las facturas sin pagar no están incluidas.",
                "Los sueldos son los que declara cada ayuntamiento; Función Pública no los verifica.",
                "Un pueblo de 80 vecinos y una ciudad no tienen los mismos medios: compara siempre con los de su tamaño."]), id="limites") + q)
    ds = dataset_ld(BASE, "Radar de ayuntamientos de España", "Alcaldía, partido, sueldo, deuda 2013-2025, periodo medio de pago y rendición de cuentas de los 8.132 municipios de España, unidos por código INE.",
                    [("/datos/municipios/municipios.csv", "text/csv"), ("/datos/municipios/pago-a-proveedores.csv", "text/csv"), ("/datos/municipios/composicion-plenos.csv", "text/csv")],
                    [("Deuda viva de las entidades locales", SRC["deuda"]), ("Periodo medio de pago", SRC["pmp"]), ("ISPA", SRC["ispa"]), ("Rendición de cuentas", SRC["cuentas"]), ("Registro de alcaldes y concejales", SRC["cargos"])],
                    temporal="2013/2026", modified=d.info["retrieved"], keywords=["ayuntamientos", "alcaldes", "sueldos", "deuda municipal", "periodo medio de pago", "cuenta general"])
    p = Page(path=BASE, title="Tu ayuntamiento: sueldo del alcalde, deuda y cuentas", h1=f"{num(len(noacc))} ayuntamientos no han presentado las cuentas de 2024. ¿Y el tuyo?", crumb="Ayuntamientos",
             description=f"Busca tu municipio y mira quién gobierna, cuánto cobra la alcaldía, cuánto debe, si paga a tiempo y si presenta sus cuentas. Los {num(len(rs))} ayuntamientos, con datos oficiales.",
             eyebrow="Ayuntamientos · datos oficiales", dek=f"Quién gobierna, cuánto cobra, cuánto debe y si cumple con lo que la ley exige: los {num(len(rs))} ayuntamientos de España, con la fuente oficial de cada dato.",
             links=[("Descargar la tabla (CSV)", "/datos/municipios/municipios.csv"), ("Cómo se hace", "/metodologia-integridad/#municipios")], body=body, kind="article", published="2026-12-23", modified=d.info["retrieved"])
    p.ld = [kit.article_ld(p), ds, fld]
    return p


def rankings(d: Data, nat: dict):
    rs = d.rows
    crumbs = [("Ayuntamientos", f"/{BASE}")]
    pub = {"kind": "article", "published": "2026-12-23", "modified": d.info["retrieved"], "crumbs": crumbs, "eyebrow": "Ayuntamientos · clasificaciones"}

    def done(p: Page) -> Page:
        p.ld = [kit.article_ld(p)]
        return p

    # 1. accounts
    scope = [r for r in rs if r["scope"]]
    miss = sorted([r for r in scope if r["missing"]], key=lambda r: (-len(r["missing"]), -r["pop"]))
    three = [r for r in miss if len(r["missing"]) == 3]
    provs = sorted(((p, share(x, lambda r: "2024" in r["missing"]), len(x)) for p, x in d.prov.items() if x[0]["scope"] and len(x) > 1), key=lambda t: -t[1])[:15]
    big = sorted(three, key=lambda r: -r["pop"])
    t = table(["Ayuntamiento", "Provincia", ("Habitantes", "n"), "Gobierna", "Cuentas que faltan"], [[link(r["url"], r["municipio"]), r["provincia"], (num(r["pop"]), r["pop"]), r["familia_partido"], (", ".join(r["missing"]), len(r["missing"]))] for r in miss], raw=(0,), filter_label="Filtrar por municipio, provincia o partido")
    yield done(Page(path=f"{BASE}cuentas-sin-presentar/", title=f"Los {num(len(miss))} ayuntamientos que no presentan sus cuentas", h1=f"{num(len(three))} ayuntamientos deben tres años de cuentas",
                    description=f"Lista completa de los {num(len(miss))} ayuntamientos con alguna cuenta general de 2022 a 2024 sin presentar al Tribunal de Cuentas, por provincia, tamaño y partido.",
                    crumb="Cuentas sin presentar", dek=f"La cuenta general dice en qué se gastó el dinero de un municipio. A {fecha(d.info['accounts_updated'])}, {num(len(miss))} ayuntamientos deben al menos una de las tres últimas. El mayor que las debe todas es {big[0]['municipio']}, con {num(big[0]['pop'])} habitantes.",
                    body=stats([("Con alguna cuenta pendiente", num(len(miss)), "ejercicios 2022, 2023 y 2024"), ("Deben las tres", num(len(three)), f"{num(sum(r['pop'] for r in three))} vecinos sin cuentas que mirar"), ("Sin la de 2024", num(sum("2024" in r["missing"] for r in miss)), f"el {pct(nat['noacc'], 1)} de los obligados")])
                    + figure("provincias", f"En {provs[0][0]} falta la cuenta de 2024 de {num(provs[0][1])} de cada 100 ayuntamientos", bars([(p, v, f"/{BASE}{slug(p)}/", None, f"{num(n)} ayuntamientos") for p, v, n in provs], lambda v: pct(v, 1)), dek="Las quince provincias con mayor porcentaje.", source=short_source(d, "cuentas"))
                    + section("Qué dice la ley", prose("El alcalde o alcaldesa rinde la cuenta, el pleno la vota y debe llegar al Tribunal de Cuentas **antes del 15 de octubre** del año siguiente ([artículo 223 de la Ley de Haciendas Locales](https://www.boe.es/buscar/act.php?id=BOE-A-2004-4214#a223)). Si no llega, el Estado puede retener parte de sus ingresos, pero no está obligado a hacerlo ([artículo 36 de la Ley 2/2011](https://www.boe.es/buscar/act.php?id=BOE-A-2011-4117#a36))."), id="ley")
                    + section("Lista completa", prose("Faltan aquí Navarra y País Vasco, que rinden ante sus propios órganos de control. Si tu ayuntamiento las ha enviado después de la fecha del listado, consta en el [portal oficial](https://www.rendiciondecuentas.es/es/consultadeentidadesycuentas/buscarEntidades/)."), t, id="lista")
                    + section("Fuente", prose(short_source(d, "cuentas", "cargos", "ine")), id="fuente"), **pub))

    # 2. pay
    pay = sorted([r for r in rs if r["pay"] is not None], key=lambda r: -r["pay"])
    over = sorted([r for r in pay if r["supera_tope_2024"] == "si"], key=lambda r: -(r["pay"] / f(r["tope_legal_2024"])))
    zero = sum(r["pay"] == 0 for r in pay)
    top = pay[:300]
    per = sorted([r for r in pay if r["pop"] >= 1000], key=lambda r: -(r["pay"] / r["pop"]))[:10]
    fams = Counter()
    med = [(BANDS[b][2], d.med[b]["pay"], None, None, f"{num(sum(1 for r in d.band[b] if r['pay'] is not None))} con dato") for b in range(len(BANDS))]
    t = table([("Puesto", "n"), "Ayuntamiento", "Provincia", ("Habitantes", "n"), "Gobierna (2026)", ("Sueldo bruto 2024", "n"), "Dedicación"], [[(str(k), k), link(r["url"], r["municipio"]), r["provincia"], (num(r["pop"]), r["pop"]), r["familia_partido"], (eur(r["pay"]), r["pay"]), r["dedicacion_alcaldia"]] for k, r in enumerate(top, 1)], raw=(1,), filter_label="Filtrar por municipio, provincia o partido")
    t2 = table(["Ayuntamiento", "Provincia", ("Habitantes", "n"), ("Sueldo 2024", "n"), ("Tope general 2024", "n"), ("Diferencia", "n")], [[link(r["url"], r["municipio"]), r["provincia"], (num(r["pop"]), r["pop"]), (eur(r["pay"]), r["pay"]), (eur(f(r["tope_legal_2024"])), f(r["tope_legal_2024"])), (pct(100 * (r["pay"] / f(r["tope_legal_2024"]) - 1), 0), round(r["pay"] / f(r["tope_legal_2024"]), 3))] for r in over], raw=(0,))
    yield done(Page(path=f"{BASE}sueldos-alcaldes/", title="Sueldos de los alcaldes de España: ranking de 2024", h1=f"Cuánto cobran los alcaldes: {eur(pay[0]['pay'])} en {pay[0]['municipio']}, nada en {num(zero)} pueblos",
                    description=f"Ranking de sueldos de alcaldes y alcaldesas en 2024: los 300 mejor pagados, la mediana por tamaño de municipio y los {len(over)} que superan el tope general.",
                    crumb="Sueldos de alcaldes", dek=f"Datos de {num(len(pay))} ayuntamientos que informaron al Ministerio; otros {num(sum(r['informo_sueldos_2024'] == 'no' for r in rs))} no lo hicieron. Son importes brutos anuales e incluyen lo cobrado por asistir a plenos y comisiones.",
                    body=stats([("El sueldo más alto", eur(pay[0]["pay"]), pay[0]["municipio"]), ("Mediana, 5.001 a 10.000 hab.", eur(d.med[5]["pay"]), "la mitad cobra más y la mitad menos"), ("No cobraron nada", num(zero), f"el {pct(100 * zero / len(pay), 0)} de los que informan"), ("Por encima del tope general", num(len(over)), "puede deberse a la antigüedad; ver abajo")])
                    + figure("mediana", f"La mediana pasa de {eur(d.med[2]['pay'])} en pueblos de 501 a 1.000 habitantes a {eur(d.med[9]['pay'])} en ciudades de más de 100.000", bars(med, eur), dek="Sueldo bruto anual mediano de la alcaldía en 2024, según el número de habitantes.", source=short_source(d, "ispa", "ine"))
                    + section("Los 300 sueldos más altos", t, id="ranking")
                    + section(f"{len(over)} alcaldías por encima del tope general", prose("La ley fija un máximo según la población ([Presupuestos de 2023](https://www.boe.es/buscar/act.php?id=BOE-A-2022-22128), actualizados un 2,5 % en 2024). **Superarlo en esta tabla no prueba una irregularidad**: el tope no cuenta la antigüedad de los funcionarios y el dato oficial no la separa; también puede haber atrasos. Es un dato que cada ayuntamiento puede aclarar. El País Vasco no está porque [sus diputaciones forales fijan sus propios topes](https://www.boe.es/buscar/act.php?id=BOE-A-1985-5392#dasegunda)."), t2, id="tope")
                    + section("Cuánto cuesta por vecino", prose("En pueblos de más de 1.000 habitantes, el sueldo de la alcaldía repartido entre los vecinos llega a:"), bars([(r["municipio"], r["pay"] / r["pop"], r["url"], None, r["provincia"]) for r in per], lambda v: eur(v, 1)), id="por-vecino")
                    + section("Fuente", prose(short_source(d, "ispa", "cargos", "ine"), "Función Pública advierte de que publica lo que declara cada ayuntamiento y no responde de su exactitud."), id="fuente"), **pub))

    # 3. debt
    tot = [(int(y), sum(f(r[f"deuda_{y}"]) or 0 for r in rs) / 1e9) for y in YEARS]
    big = sorted([r for r in rs if r["pop"] >= 5000], key=lambda r: -(r["dph"] or 0))
    zero = sum((r["debt"] or 0) < 500 for r in rs)
    half = sorted(rs, key=lambda r: -(r["debt"] or 0))
    acc, k = 0.0, 0
    while acc < sum(r["debt"] or 0 for r in rs) / 2:
        acc += half[k]["debt"] or 0
        k += 1
    t = table([("Puesto", "n"), "Ayuntamiento", "Provincia", ("Habitantes", "n"), "Gobierna", ("Deuda por hab.", "n"), ("Deuda total", "n"), ("Desde 2013", "n")],
              [[(str(j), j), link(r["url"], r["municipio"]), r["provincia"], (num(r["pop"]), r["pop"]), r["familia_partido"], (eur(r["dph"]), round(r["dph"])), (big_eur(r["debt"]), r["debt"]),
                ((("+" if r["debt"] > f(r["deuda_2013"]) else "") + num(100 * (r["debt"] / f(r["deuda_2013"]) - 1)) + " %", round(r["debt"] / f(r["deuda_2013"]), 3)) if f(r["deuda_2013"]) else ("sin deuda entonces", 99))] for j, r in enumerate(big[:300], 1)], raw=(1,), filter_label="Filtrar por municipio, provincia o partido")
    yield done(Page(path=f"{BASE}deuda/", title="Ayuntamientos más endeudados de España, por habitante", h1=f"{big[0]['municipio']}, {big[1]['municipio']} y {big[2]['municipio']}: los que más deben por habitante",
                    description=f"Los 300 ayuntamientos de más de 5.000 habitantes con más deuda por vecino a cierre de 2025, cuánto ha cambiado desde 2013 y los {num(zero)} que no deben nada.",
                    crumb="Deuda", dek=f"{big[0]['municipio']} debe {eur(big[0]['dph'])} por habitante; la media de España es de {eur(nat['dph'])}. La deuda de los ayuntamientos ha bajado de {num(tot[0][1], 1)} a {num(tot[-1][1], 1)} miles de millones desde 2013, y {num(k)} de ellos concentran la mitad.",
                    body=stats([("Deuda total", f"{num(tot[-1][1] * 1000)} millones €", "todos los ayuntamientos, 31-12-2025"), ("Media por habitante", eur(nat["dph"]), "en 2025"), ("No deben nada", num(zero), f"el {pct(100 * zero / len(rs), 0)} de los ayuntamientos"), ("Concentración", num(k), "ayuntamientos suman la mitad de la deuda")])
                    + figure("evolucion", f"La deuda de los ayuntamientos ha bajado un {num(100 * (1 - tot[-1][1] / tot[0][1]))} % desde 2013, con un repunte en 2022 y 2023", kit.lines([{"name": "Deuda", "color": kit.SERIES[0], "points": tot}], lambda v: num(v, 0 if float(v).is_integer() else 1), label_ends=False), dek="Miles de millones de euros a 31 de diciembre, sin descontar la inflación.", source=short_source(d, "deuda"),
                             table_html=table(["Año", ("Miles de millones €", "n")], [[str(y), num(v, 2)] for y, v in tot]))
                    + section("Los 300 más endeudados por habitante", prose("Municipios de más de 5.000 habitantes. En pueblos muy pequeños, una sola obra dispara la cifra: están en la tabla descargable."), t, id="ranking")
                    + section("Fuente", prose(short_source(d, "deuda", "ine", "cargos"), "Es deuda financiera viva. No incluye lo que se debe a proveedores."), id="fuente"), **pub))

    # 4. payment
    known = [r for r in rs if r["days"] is not None]
    late = sorted([r for r in known if r["days"] > 30], key=lambda r: -r["days"])
    always = [r for r in rs if r["nq"] == len(d.quarters) and r["n30"] == len(d.quarters)]
    ser = []
    for q in d.quarters:
        v = [d.pmp[r["ine"]].get(q) for r in rs]
        v = [x for x in v if x is not None]
        ser.append((q[5:] + "/" + q[2:4], 100 * sum(x > 30 for x in v) / len(v)))
    cities = sorted([r for r in late if r["pop"] > 50000], key=lambda r: -r["days"])
    t = table([("Puesto", "n"), "Ayuntamiento", "Provincia", ("Habitantes", "n"), "Gobierna", ("Días en pagar", "n"), (f"Trimestres fuera de plazo (de {len(d.quarters)})", "n")],
              [[(str(j), j), link(r["url"], r["municipio"]), r["provincia"], (num(r["pop"]), r["pop"]), r["familia_partido"], (num(r["days"], 1), r["days"]), (str(r["n30"]), r["n30"])] for j, r in enumerate(late[:400], 1)], raw=(1,), filter_label="Filtrar por municipio, provincia o partido")
    yield done(Page(path=f"{BASE}pago-a-proveedores/", title="Ayuntamientos que más tardan en pagar a proveedores", h1=f"{num(len(late))} ayuntamientos pagan fuera de plazo; {num(len(always))} no han cumplido ni un trimestre desde 2023",
                    description=f"Periodo medio de pago de cada ayuntamiento en {qname(d.last)}: los 400 que más tardan, las ciudades fuera de plazo y los que llevan {len(d.quarters)} trimestres incumpliendo.",
                    crumb="Pago a proveedores", dek=f"La ley da 30 días. Entre las ciudades de más de 50.000 habitantes, {cities[0]['municipio']} tarda {num(cities[0]['days'])} días y {cities[1]['municipio']}, {num(cities[1]['days'])}. Detrás de cada factura hay una empresa o un autónomo que adelanta el dinero.",
                    body=stats([("Fuera de plazo", num(len(late)), f"el {pct(nat['late'], 1)} de los {num(len(known))} que informan"), ("Nunca han cumplido", num(len(always)), f"{len(d.quarters)} trimestres seguidos por encima de 30 días"), ("No informan", num(len(rs) - len(known)), f"sin dato de {qname(d.last)}")])
                    + figure("evolucion", f"El porcentaje que paga fuera de plazo empeora cada marzo y no ha bajado del {num(int(min(v for _, v in ser)))} %", columns(ser, lambda v: pct(v, 1), every=2), dek="Ayuntamientos que superan los 30 días, sobre los que informan cada trimestre.", source=short_source(d, "pmp"), table_html=table(["Trimestre", ("Fuera de plazo", "n")], [[a, pct(b, 1)] for a, b in ser]))
                    + figure("ciudades", f"{len(cities)} ciudades de más de 50.000 habitantes pagan fuera de plazo", bars([(r["municipio"], r["days"], r["url"], None, f"{r['n30']} de {len(d.quarters)} trimestres fuera de plazo") for r in cities], lambda v: f"{num1(v)} días"), dek=f"Periodo medio de pago en {qname(d.last)}.", source=short_source(d, "pmp", "ine"))
                    + section("Los 400 que más tardan", t, id="ranking") + section("Fuente", prose(short_source(d, "pmp", "cargos", "ine"), "El dato es el del ayuntamiento con sus organismos y empresas. En los libros de 2025-12 en adelante la columna de códigos del Ministerio está descolocada: el cruce se ha hecho por provincia y nombre."), id="fuente"), **pub))

    # 5. silent
    silent = sorted([r for r in rs if "2024" in r["missing"] and r["days"] is None and r["informo_sueldos_2024"] == "no"], key=lambda r: -r["pop"])
    nopay = sorted([r for r in rs if r["informo_sueldos_2024"] == "no"], key=lambda r: -r["pop"])
    never = [r for r in rs if r["nq"] == 0]
    row = lambda r: [link(r["url"], r["municipio"]), r["provincia"], (num(r["pop"]), r["pop"]), r["familia_partido"]]  # noqa: E731
    yield done(Page(path=f"{BASE}sin-transparencia/", title=f"Ayuntamientos opacos: {num(len(silent))} no dan cuentas, sueldos ni pagos", h1=f"{num(len(silent))} ayuntamientos no dan ni sus cuentas, ni sus sueldos, ni lo que tardan en pagar",
                    description=f"Los {num(len(silent))} ayuntamientos que no han presentado las cuentas de 2024 ni informan de sueldos ni de plazos de pago, y los {num(len(nopay))} que no dicen cuánto cobra su alcaldía.",
                    crumb="Los que no informan", dek=f"Son tres datos que ya existen en cualquier ayuntamiento y que el Estado pide cada año. El mayor de los que no dan ninguno es {silent[0]['municipio']} ({silent[0]['provincia']}), con {num(silent[0]['pop'])} habitantes.",
                    body=stats([("No dan ninguno de los tres", num(len(silent)), "cuentas de 2024, sueldos y plazo de pago"), ("No informan de sueldos", num(len(nopay)), "retribuciones de 2024"), ("Nunca han dicho cuánto tardan en pagar", num(len(never)), f"en {len(d.quarters)} trimestres, desde junio de 2023")])
                    + section("Los que no dan ninguno de los tres datos", table(["Ayuntamiento", "Provincia", ("Habitantes", "n"), "Gobierna"], [row(r) for r in silent], raw=(0,), filter_label="Filtrar por municipio, provincia o partido"), id="lista")
                    + section("Los 300 mayores que no dicen cuánto cobra su alcaldía", table(["Ayuntamiento", "Provincia", ("Habitantes", "n"), "Gobierna"], [row(r) for r in nopay[:300]], raw=(0,)), id="sueldos")
                    + section("Fuente", prose(short_source(d, "cuentas", "ispa", "pmp"), "Que falte un dato en el registro estatal no significa que el ayuntamiento no lo publique en su propia web."), id="fuente"), **pub))

    # 6. parties
    fam = Counter(r["familia_partido"] for r in rs)
    popf = Counter()
    for r in rs:
        popf[r["familia_partido"]] += r["pop"]
    e1 = expected(d, scope, lambda r: "2024" in r["missing"])
    e2 = expected(d, known, lambda r: r["days"] > 30)
    e3 = expected(d, [r for r in rs if r["informo_sueldos_2024"]], lambda r: r["informo_sueldos_2024"] == "no")
    fmt = lambda v: pct(v, 1)  # noqa: E731
    big_parties = [k for k, _ in fam.most_common()]
    t = table(["Familia política", ("Alcaldías", "n"), ("Habitantes gobernados", "n"), ("Sin cuentas de 2024", "n"), ("Ajustado", "n"), ("Pagan fuera de plazo", "n"), ("Ajustado", "n"), ("No informan de sueldos", "n"), ("Ajustado", "n")],
              [[k, (num(fam[k]), fam[k]), (num(popf[k]), popf[k])] + [c for e in (e1, e2, e3) for c in ((fmt(e[k][1]), e[k][1]) if k in e else ("·", -1), (fmt(e[k][2]), e[k][2]) if k in e and e[k][2] is not None else ("·", -1))] for k in big_parties])
    yield done(Page(path=f"{BASE}partidos/", title="Qué partidos gobiernan los ayuntamientos y cuáles cumplen", h1="Los ayuntamientos del PP y del PSOE incumplen casi igual cuando se comparan pueblos parecidos",
                    description=f"Cuántas alcaldías tiene cada partido y qué porcentaje no presenta cuentas o paga tarde, en bruto y a igualdad de comunidad y tamaño. {num(fam['PP'])} del PP, {num(fam['PSOE'])} del PSOE.",
                    crumb="Por partido", dek=f"En bruto, no han presentado las cuentas de 2024 el {fmt(e1['PSOE'][1])} de los ayuntamientos del PSOE y el {fmt(e1['PP'][1])} de los del PP. Comparados con pueblos de su misma comunidad y tamaño, {fmt(e1['PSOE'][2])} y {fmt(e1['PP'][2])}.",
                    body=figure("alcaldias", f"El PP tiene {num(fam['PP'])} alcaldías y el PSOE {num(fam['PSOE'])}: entre los dos, {num(100 * (fam['PP'] + fam['PSOE']) / len(rs))} de cada 100", bars([(k, n, None, FAMILY_COLOR.get(k, OTHER), people(popf[k])) for k, n in fam.most_common()], num), source=short_source(d, "cargos", "ine"))
                    + figure("cuentas", "Cuentas de 2024 sin presentar", dumbbell([(k, e1[k][1], e1[k][2]) for k in big_parties if k in e1 and e1[k][2] is not None], "Dato bruto", "A igualdad de comunidad y tamaño", fmt, top=30), source=short_source(d, "cuentas", "cargos"))
                    + figure("pagos", "Pagan a sus proveedores fuera de plazo", dumbbell([(k, e2[k][1], e2[k][2]) for k in big_parties if k in e2 and e2[k][2] is not None], "Dato bruto", "A igualdad de comunidad y tamaño", fmt, top=30), source=short_source(d, "pmp", "cargos"))
                    + figure("sueldos", "No informan de los sueldos de 2024", dumbbell([(k, e3[k][1], e3[k][2]) for k in big_parties if k in e3 and e3[k][2] is not None], "Dato bruto", "A igualdad de comunidad y tamaño", fmt, top=30), source=short_source(d, "ispa", "cargos"))
                    + section("Cómo se hace la comparación justa", prose("Un partido que gobierna muchos pueblos pequeños de Andalucía parte de un porcentaje de incumplimiento más alto que otro que gobierna en Cataluña, haga lo que haga. Para descontarlo, a cada ayuntamiento se le asigna el porcentaje de su comunidad y su tramo de población; después se mira si los de ese partido quedan por encima o por debajo.",
                                                                          "Aun así, no es una prueba de gestión: el partido es el que gobierna hoy, y la cuenta de 2022 o 2023 pudo corresponder a otro equipo. Cuando a un partido le corresponderían menos de 25 casos, uno o dos ayuntamientos cambian el resultado: no se dibuja y en la tabla sale un punto."), id="metodo")
                    + section("Todos los datos", t, id="tabla"), **pub))


def pages(ctx):
    import json
    from pathlib import Path
    d = Data(ctx)
    scope = [r for r in d.rows if r["scope"]]
    known = [r for r in d.rows if r["days"] is not None]
    nat = {"noacc": share(scope, lambda r: "2024" in r["missing"]), "late": share(known, lambda r: r["days"] > 30), "dph": sum(r["debt"] or 0 for r in d.rows) / sum(r["pop"] for r in d.rows)}
    yield hub(d, nat)
    yield from rankings(d, nat)
    for prov in d.prov:
        yield province(d, prov, nat)
    for r in d.rows:
        if r["ine"] not in IN_DEPTH:
            yield town(d, r)
    ctx.write("municipios/indice.json", json.dumps([[r["municipio"], r["provincia"], r["ruta"], r["pop"], *kit.project(*r["at"])] for r in d.rows], ensure_ascii=False, separators=(",", ":")))
