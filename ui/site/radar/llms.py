"""llms.txt: a plain map of the site for assistants and search engines that read it, written from the pages themselves."""
from __future__ import annotations

import html
import re

import cards as images
import catalog
import kit
from pages import portada

HF = "https://huggingface.co/datasets/JesusIC/vota-con-la-chola-data"


def text(ctx, pages: list[kit.Page], cards: list[dict]) -> str:
    by_path = {f"/{p.path}": p for p in pages}
    item = lambda href, name, note: f"- [{name}]({kit.SITE}{href}): {note}"  # noqa: E731
    out = [f"# {kit.BRAND}", "",
           "> Datos oficiales de España para comprobar qué hacen los partidos, los ayuntamientos y las administraciones: contratos, subvenciones, corrupción en los tribunales, lobbies, plazos legales incumplidos y votos del Congreso. Cada cifra enlaza su fuente.", "",
           "Las páginas describen hechos que constan en registros oficiales. Que un dato se salga de lo normal no prueba ninguna irregularidad. Los datos se actualizan; cada página indica su fecha.", ""]
    for s in kit.SECTIONS:
        found = [c for c in cards if s["live"] and c["path"].startswith(s["href"]) and c["path"].count("/") <= 3 and c["path"] in by_path]
        if found:
            out += [f"## {s['label']}", ""] + [item(c["path"], by_path[c["path"]].title.removesuffix(f" | {kit.BRAND}"), images.sentence(c)) for c in sorted(found, key=lambda c: c["path"])] + [""]
    charts = [(slug, label, re.search(r'<meta name="description" content="([^"]+)"', ctx.built(f"visualizaciones/{slug}/index.html"))) for slug, label in portada.CHARTS]
    out += ["## Gráficos", ""] + [item(f"/visualizaciones/{slug}/", label, html.unescape(m[1]) if m else "gráficos con su fuente oficial y su tabla.") for slug, label, m in charts] + [""]
    for name, links in portada.DIRECTORY:
        out += [f"## {name}", ""] + [item(href, title, note) for href, title, note in links] + [""]
    out += ["## Tablas para descargar (CSV, CC BY 4.0)", ""]
    for d in catalog.published(ctx):
        out.append(item(d["page"], d["title"], f"{d['summary'].split('. ')[0].rstrip('.')}. Archivos: " + ", ".join(f"{kit.SITE}/{f}" for f in d["files"])))
    out += ["", f"- [Descripción de todas las tablas y columnas]({kit.SITE}/datos/datapackage.json): formato Data Package.", f"- [Copia en Parquet]({HF}): estas tablas, y además votaciones, cargos, iniciativas y textos.", f"- [Código]({kit.REPO}): licencia MIT.", "",
            "Para citar: «Vota Con La Chola», con el enlace a la página, y la fuente oficial que figura en ella.", ""]
    return "\n".join(out)
