"""Share images (og:image): what WhatsApp, X or Telegram show when someone pastes a link.

One per hub and per finding page, with the figure the page already states; every other page uses the image of its section.
`build.py --cards` writes the list and ui/site/app/og/[file]/route.js draws them during `next build`.
"""
from __future__ import annotations

import importlib
import re
from pathlib import Path

import kit

FILE = Path(__file__).resolve().parents[1] / "app" / "og" / "cards.json"
LEAD = re.compile(r"^(\d[\d.,]*(?: mil millones| millones| mil)?(?: €| %| años| días)?) (\D.+)$")
MANY = ("lobbies/organizaciones/", "accountability-dossiers/")   # one page per name: they share the image of their section


def name(path: str) -> str:
    return path.strip("/").replace("/", "-") or "portada"


def findings(ctx) -> dict[str, dict]:
    """Figures the sections offer the home page, by the page they point to: the first one of each page."""
    out: dict[str, dict] = {}
    for s in kit.SECTIONS:
        for m in (s.get("module"), *s.get("also", ())):
            make = getattr(importlib.import_module(f"pages.{m}"), "highlight", None) if m and s["live"] else None
            for h in make(ctx) if make else ():
                out.setdefault(h["href"].split("#")[0].strip("/") + "/", h)
    return out


def plain(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text).replace("**", "").replace("\u00a0", " ")


def sentence(card: dict) -> str:
    """The card in one line: figure and text, with a full stop."""
    line = f"{card['big']}{':' if card['text'][0].isupper() else ''} {card['text']}" if card["big"] else card["text"]
    return line if line[-1] in ".?!" else line + "."


def build(ctx, pages: list[kit.Page]) -> list[dict]:
    """[{file, path, eyebrow, big, text}]; the home page also carries three findings of different sections."""
    by_page, out = findings(ctx), []
    hubs = {s["href"].strip("/") + "/": s["label"] for s in kit.SECTIONS} | {"": kit.BRAND}
    for p in pages:
        if p.path not in {*hubs, *by_page} and (p.kind != "article" or p.path.startswith(MANY) and p.path not in MANY):
            continue
        lead, f = LEAD.match(plain(p.h1)), by_page.get(p.path)
        card = {"file": f"{name(p.path)}.png", "path": f"/{p.path}", "eyebrow": (plain(p.eyebrow) or hubs.get(p.path.split("/")[0] + "/", "")) if p.path else "Datos oficiales de España", "big": "", "text": plain(p.h1)}
        if p.card:
            card |= {"big": p.card[0], "text": p.card[1]}
        elif lead:
            card |= {"big": lead[1], "text": lead[2]}
        elif f:
            card |= {"big": f["big"], "text": plain(f["text"])}
        if not p.path:
            one = {h["href"].split("/")[1]: h for h in reversed(by_page.values())}
            card["items"] = [{"big": one[k]["big"], "text": plain(one[k]["text"])} for k in ("municipios", "contratos-publicos", "corrupcion") if k in one]
        out.append(card)
    return sorted(out, key=lambda c: c["file"])


def assign(pages: list[kit.Page], cards: list[dict]) -> None:
    """Each page takes its own image or the one of its closest section."""
    have = {c["path"].strip("/"): c for c in cards}
    for p in pages:
        key = p.path.strip("/")
        while key and key not in have:
            key = key.rpartition("/")[0]
        c = have.get(key)
        if c and (key or not p.path):
            p.image, p.image_alt = f"/og/{c['file']}", sentence(c)
        for d in p.ld:
            if d.get("@type") == "Article":
                d["image"] = kit.SITE + p.image
