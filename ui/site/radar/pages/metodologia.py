"""/metodologia-integridad/: rules shared by every section, then how each dataset is made and what it cannot say."""
from __future__ import annotations

import kit
from catalog import published
from kit import Page, bullets, link, prose, section


def pages(ctx):
    sets = published(ctx)
    toc = '<ul class="links">' + "".join(f"<li>{link('#' + d['id'], d['title'].split(':')[0])}</li>" for d in sets) + "</ul>"
    rules = section("Las reglas de la casa", bullets([
        "**Solo fuentes oficiales.** Cada cifra enlaza el registro del que sale y la fecha en que se descargó.",
        "**Una señal no es una acusación.** Un contrato con un solo candidato o un pago tardío merecen explicación; no prueban un delito. Hablamos de corrupción solo cuando lo dice una sentencia firme.",
        "**Comparar lo comparable.** Por habitante, por cada cien contratos o entre pueblos del mismo tamaño y comunidad, nunca totales sueltos.",
        "**Publicar también lo que contradice la sospecha.** Si una diferencia entre partidos desaparece al comparar bien, se dice.",
        "**Decir lo que falta.** Si un organismo no informa o bloquea la descarga, consta en la página.",
        "**No señalar a particulares.** Los nombres que aparecen son de cargos públicos y empresas, y solo por lo que dice la fuente oficial de su cargo o de sus contratos."], ), id="reglas")
    parts = [section(d["title"].split(":")[0], bullets(d["method"]), "<h3>Qué no dicen estos datos</h3>", bullets(d["limits"]),
                     prose(f"[Ver el análisis]({d['page']}) · [Descargar](/datos/#{d['id']})"), id=d["id"]) for d in sets]
    fix = section("Si encuentras un error", prose(f"[Escríbenos en GitHub]({kit.REPO}/issues) con el enlace a la fuente oficial. Las correcciones se publican con su fecha. El [código es abierto]({kit.REPO}): cualquiera puede repetir los cálculos."), id="errores")
    yield Page(path="metodologia-integridad/", title="Cómo se hace: fuentes, reglas y límites de los datos", h1="Cómo se hace: de dónde sale cada dato y qué no puede decir", crumb="Cómo se hace", eyebrow="Metodología",
               description="Las fuentes oficiales, los cruces y los límites de los datos sobre ayuntamientos, contratos, lobbies, corrupción y votos, explicados sin jerga.",
               dek="Este proyecto señala dónde mirar. Aquí está cómo se calcula cada cosa, para que puedas repetirlo o discutirlo.", body=section("En esta página", toc, id="indice") + rules + "".join(parts) + fix, modified=max(d["updated"] for d in sets))
