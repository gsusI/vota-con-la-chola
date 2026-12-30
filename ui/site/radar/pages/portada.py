"""/ : the home page. What the data says first, then the voting aid, the charts and the full directory.

Each section module defines highlight(ctx) -> [{"big", "text", "href"}], strongest first. The home shows the first of every live
section, in ORDER, and fills up to FINDINGS with their next ones.
"""
from __future__ import annotations

import html
import importlib
import itertools
import re

import kit
from kit import Page, esc, link, num

ORDER = ("contratos", "corrupcion", "subvenciones", "empresas", "sueldos", "lobbies", "puertas", "partidos", "municipios", "carteles", "doble_vara", "deberes", "defensa", "vetos")
# What each live section adds to the page's promise: the words for the title and for the opening sentence.
TOPICS = {"corrupcion": ("corrupción", "sentencias por corrupción"), "contratos": ("contratos", "contratos públicos"), "subvenciones": ("subvenciones", "subvenciones"), "lobbies": ("lobbies", "lobbies"),
          "sueldos": ("sueldos", "sueldos de los políticos"), "puertas": ("puertas giratorias", "puertas giratorias"), "partidos": ("partidos", "dinero de los partidos"),
          "municipios": ("ayuntamientos", "cuentas de tu ayuntamiento")}
FINDINGS = 12
CHARTS = (("carga-fiscal", "Impuestos"), ("vivienda", "Vivienda"), ("empleo", "Empleo"), ("sanidad", "Sanidad"), ("educacion", "Educación"), ("democracia", "Controles democráticos"), ("decisiones", "Decisiones del Congreso"), ("sistema", "Simulador de las cuentas públicas"))
DIRECTORY = (
    ("Para votar", (
        ("/citizen/vota/", "¿A quién votar?", "Compara tus opiniones con votos reales del Congreso."),
        ("/citizen/vota/partidos/", "Qué ha votado cada partido", "Sus votos en cada tema."),
        ("/citizen/vota/diputados/", "Diputados", "Qué votó cada uno."),
        ("/citizen/vota/temas/", "Votaciones por tema", "Busca por asunto."),
        ("/citizen/", "Comparar partidos por tema", "Con la prueba de cada postura."),
        ("/citizen/?mode=audit", "Modo auditoría", "La misma comparación, con todo el detalle."),
        ("/citizen/leaderboards/", "Clasificaciones", "Partidos ordenados según tus prioridades."),
        ("/calendario-electoral/", "Próximas elecciones", "Qué se vota, cuándo y qué plazos hay."),
    )),
    ("Para seguir el dinero", (
        ("/spending/", "Buscador de adjudicaciones", "Quién ganó cada contrato y por cuánto."),
        ("/visualizaciones/", "España en gráficos", "Impuestos, empleo, vivienda, sanidad y educación."),
        ("/indicators/", "PIB por habitante", "Por territorio y año, con las revisiones de Eurostat."),
        ("/policy-outcomes/", "Resultados de las políticas", "Qué se sabe de sus efectos y qué no."),
        ("/municipios/madrid/galapagar/", "Galapagar, al detalle", "Un ayuntamiento visto de cerca: plenos, obras, contratos y sueldos."),
    )),
    ("Para comprobar lo que dicen", (
        ("/promises/", "Promesas electorales", "Cada promesa con su página del programa."),
        ("/comparisons/", "Dicho frente a hecho", "Promesas y votos, uno al lado del otro."),
        ("/vote-explainer/", "Votaciones explicadas", "Qué se votó, quién y con qué resultado."),
        ("/explorer-votaciones/", "Todas las votaciones", "Por fecha, grupo y resultado."),
        ("/explorer-temas/", "Explorador de temas", "Qué se dijo y qué se votó."),
        ("/political-positions/", "Posturas de cada partido", "Con la prueba de cada una."),
        ("/initiative-lifecycle/", "El camino de una ley", "De la propuesta al BOE."),
        ("/parliamentary-accountability/", "Disciplina y asistencia", "Quién falta y quién vota distinto a su grupo."),
    )),
    ("Para saber quién decide", (
        ("/people/", "Cargos públicos", "Trayectoria y votos de cada uno."),
        ("/explorer-politico/", "Cargos por territorio", "Quién gobierna en cada sitio."),
        ("/actor-graph/", "Red de relaciones", "Personas, partidos e instituciones."),
        ("/agreements/", "Consejo de Ministros", "Muestra de acuerdos con su texto oficial."),
        ("/geopolitics/", "Política exterior", "Muestra de tratados y su estado jurídico."),
        ("/responsibility-explainer/", "Casos públicos", "Quién debía hacer qué, y qué hizo."),
        ("/accountability-dossiers/", "Registro de responsabilidades", "Actos oficiales por persona y asunto."),
        ("/elecciones/andalucia-2026/", "El recibo del agua de Andalucía", "Tres compromisos de investidura, estado verificable y fuentes oficiales."),
    )),
    ("Para comprobarnos a nosotros", (
        ("/datos/", "Datos abiertos", "Todas las tablas, gratis."),
        ("/metodologia-integridad/", "Cómo se hace", "Fuentes, reglas y límites."),
        ("/obstruction-tracker/", "Quién bloquea los datos públicos", "Webs oficiales que impiden la descarga."),
        ("/explorer-sources/", "Estado de las fuentes", "Qué cubrimos y qué falta."),
        ("/transparency/", "Transparencia del proyecto", "Frescura y cambios de cada cifra."),
        ("/explorer/", "Índice de datos", "Todas las tablas de la base."),
    )),
)


def chart_title(ctx, slug: str, fallback: str) -> str:
    """The chart page's own headline, read from the exported page so both always say the same."""
    doc = ctx.built(f"visualizaciones/{slug}/index.html")
    m = re.search(r"<h1[^>]*>(.*?)</h1>", doc, re.S) if doc else None
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else fallback


def pages(ctx):
    live = {m for s in kit.SECTIONS if s["live"] for m in (s.get("module"), *s.get("also", ()))}
    found = [importlib.import_module(f"pages.{name}").highlight(ctx) for name in ORDER if name in live]
    picked = [h for row in itertools.zip_longest(*found) for h in row if h]
    picked = picked[:max(FINDINGS, len(found))]
    picked = picked[:len(picked) - len(picked) % 2] if len(picked) > len(found) else picked
    unit = lambda big: re.sub(r"^([\d.,−]+) (millones.*|años)$", r"\1 <small>\2</small>", esc(big))  # noqa: E731  «13.207 millones €»: the figure big, its unit small
    cards = [f'<li><a href="{esc(h["href"])}"><b>{unit(h["big"])}</b><span>{esc(h["text"])}</span></a></li>' for h in picked]
    names = [TOPICS[k] for k in TOPICS if k in live]
    short, full, brief = kit.join([a for a, _ in names][:3] + ["votos"]), kit.join([b for _, b in names] + ["votos del Congreso"]), kit.join([b for _, b in names][:4] + ["votos del Congreso"])
    from pages import municipios as M
    d = M.Data(ctx)
    miss = sum("2024" in r["missing"] for r in d.rows)
    finder = ('<form class="finder" data-index="/municipios/indice.json" data-base="/municipios/" role="search"><label for="pueblo">Empieza por tu ayuntamiento</label>'
              '<input id="pueblo" type="search" autocomplete="off" placeholder="Escribe tu municipio"><ul></ul></form>')
    hero = (f'<header class="cover"><div class="cover-t"><h1>Comprueba qué hacen con tu dinero y con tu voto</h1>'
            f'<p class="dek">{esc(kit.cap(full))}. Cada cifra enlaza el documento oficial del que sale.</p>{finder}'
            f'<p class="cta"><a class="btn" href="/citizen/vota/">¿A quién votar? Haz el test</a></p></div>'
            f'<figure class="cover-m">{M.accounts_map(d, legend=False)}<figcaption>Cada punto es un ayuntamiento. En rojo, los <strong>{num(miss)}</strong> que no han presentado las cuentas de 2024. Pulsa en uno.</figcaption></figure></header>')
    found = f'<section id="hallazgos" class="home"><h2>Lo que dicen los datos oficiales</h2><ul class="found" style="--n:{4 if len(cards) == 4 else 3}">{"".join(cards)}</ul></section>' if cards else ""
    charts = "".join(f"<li>{link(f'/visualizaciones/{s}/', t)}<p>{esc(chart_title(ctx, s, t))}</p></li>" for s, t in CHARTS)
    directory = "".join(f'<div><h3>{esc(g)}</h3><ul>' + "".join(f'<li>{link(u, t)} <span>{esc(n)}</span></li>' for u, t, n in items) + "</ul></div>" for g, items in DIRECTORY)
    body = (found
            + f'<section id="graficos" class="home"><h2>España en gráficos</h2><ul class="cards">{charts}</ul></section>'
            + '<section id="reglas" class="home rules"><h2>Por qué te puedes fiar</h2><ul class="cards">'
              '<li><strong>Solo fuentes oficiales</strong><p>Cada dato enlaza el registro público del que sale, con su fecha.</p></li>'
              '<li><strong>Sin partido</strong><p>Las mismas reglas para todos. Si una diferencia entre partidos se borra al comparar bien, lo decimos.</p></li>'
              '<li><strong>Una señal no es un delito</strong><p>Marcamos lo que merece explicación. Corrupción es lo que dice una sentencia firme.</p></li>'
              f'<li><strong>Todo abierto</strong><p>{link("/datos/", "Descarga los datos")} o {link(kit.REPO, "revisa el código")}. Cualquiera puede repetir las cuentas.</p></li></ul></section>'
            + f'<section id="todo" class="home"><h2>Todo lo que puedes consultar</h2><div class="dir">{directory}</div></section>')
    org = {**kit.ORG, "@type": "Organization", "@id": f"{kit.SITE}/#organization", "url": f"{kit.SITE}/", "logo": f"{kit.SITE}/og/site.png", "sameAs": [kit.REPO, "https://huggingface.co/datasets/JesusIC/vota-con-la-chola-data"],
           "description": "Datos públicos de España con la fuente oficial a un clic: qué se votó, qué se gastó y quién responde."}
    site = {"@type": "WebSite", "@id": f"{kit.SITE}/#website", "name": kit.BRAND, "url": f"{kit.SITE}/", "inLanguage": "es-ES", "publisher": {"@id": f"{kit.SITE}/#organization"}}
    yield Page(path="", title=f"{kit.cap(short)}: los datos oficiales de España", h1="Comprueba qué hacen con tu dinero y con tu voto", hero=hero, body=body, cls="inicio", ld=[org, site],
               description=f"Busca tu ayuntamiento y comprueba con datos oficiales: {brief}.")
