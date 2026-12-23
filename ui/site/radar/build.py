#!/usr/bin/env python3
"""Writes the integrity section (town halls, contracts, lobbies, corruption, votes) into the exported site.

    python3 ui/site/radar/build.py --out ui/site/out                     # inside site-build-frozen, after `next build`
    python3 ui/site/radar/build.py --out /tmp/radar --only municipios    # preview one module; open with any static server
    python3 ui/site/radar/build.py --cards                               # list of share images, before `next build`

Each module in pages/ yields kit.Page objects from the committed data in data/ (or ui/site/public/datos/). The build
fails on: two pages with the same path, a missing title/description/h1, a link to a radar page that does not exist, or a
title or description repeated across pages.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cards  # noqa: E402
import kit  # noqa: E402

PUBLIC = HERE.parent / "public"
OWNED = ("municipios/", "contratos-publicos/", "corrupcion/", "lobbies/", "doble-vara/", "deberes-incumplidos/", "datos/", "metodologia-integridad/", "calendario-electoral/", "puertas-giratorias/", "sueldos-politicos/", "financiacion-partidos/", "subvenciones/", "empresas/",
         "accountability-dossiers/actors/", "accountability-dossiers/issues/")


class Ctx:
    """Data access for page modules: ctx.data("municipios.json"), ctx.public("datos/municipios/municipios.csv")."""

    def __init__(self, out: Path) -> None:
        self._cache: dict[str, object] = {}
        self._out = out

    def write(self, rel: str, text: str) -> None:
        """A small data file next to the pages (for example the town finder index)."""
        path = self._out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def data(self, name: str):
        if name not in self._cache:
            self._cache[name] = json.loads((HERE / "data" / name).read_text(encoding="utf-8"))
        return self._cache[name]

    def built(self, rel: str) -> str:
        """A page Next.js already exported next to ours, or "" in a preview build."""
        path = self._out / rel
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    def exists(self, rel: str) -> bool:
        return (PUBLIC / rel).is_file()

    def public(self, rel: str) -> Path:
        path = PUBLIC / rel
        if not path.is_file():
            raise SystemExit(f"missing public file: {rel}")
        return path


def modules(only: str) -> list[str]:
    names = sorted(p.stem for p in (HERE / "pages").glob("*.py") if p.stem != "__init__")
    waiting = {m for s in kit.SECTIONS if not s["live"] for m in (s.get("module"), *s.get("also", ()))}
    return [n for n in names if (re.search(only, n) if only else n not in waiting)]


HUB_ONLY = ("municipios", "partidos", "carteles", "empresas")     # sections whose next level is one province, party, case or group


def relate(ctx: Ctx, pages: list, owner: dict[str, str]) -> None:
    """Closes the main pages of each section with the first finding of the sections its nav.json entry names in `related`.

    Only the hub and the pages right under it: not those of one town, party, body, company or case."""
    live = {s["module"]: s for s in kit.SECTIONS if s.get("module") and s["live"]}
    found = {}
    for p in pages:
        s = next((s for s in live.values() if owner[p.path] == s["module"] or owner[p.path] in s.get("also", ())), None)
        if not s or not s.get("related") or p.path.count("/") - s["href"].count("/") + 1 > (s["module"] not in HUB_ONLY):
            continue
        for name in s["related"]:
            if name in live and name not in found:
                found[name] = importlib.import_module(f"pages.{name}").highlight(ctx)[0]
        p.body += kit.related([(found[n]["href"], live[n]["label"], found[n]["big"], found[n]["text"]) for n in s["related"] if n in found])


def unlisted(ctx: Ctx) -> list[str]:
    """Open files on disk that no live section describes: Next.js copies them with public/, and they must not ship yet."""
    listed = {f for d in importlib.import_module("catalog").published(ctx) for f in d["files"]}
    return [rel for p in (PUBLIC / "datos").rglob("*") if p.is_file() and (rel := p.relative_to(PUBLIC).as_posix()) not in listed]


def write_cards() -> int:
    """Texts come from the same pages, so an image never says something its page does not."""
    with tempfile.TemporaryDirectory() as tmp:   # modules write their indexes next to the pages; not needed here
        ctx = Ctx(Path(tmp))
        names = [m for m in modules("") if m != "dossiers"]   # built on top of the Next.js export, no image of their own
        found = cards.build(ctx, [p for m in names for p in importlib.import_module(f"pages.{m}").pages(ctx)])
    text = json.dumps(found, ensure_ascii=False, indent=1) + "\n"
    changed = not cards.FILE.is_file() or cards.FILE.read_text(encoding="utf-8") != text
    if changed:
        cards.FILE.write_text(text, encoding="utf-8")
    print(f"radar: {len(found)} share images{', list updated' if changed else ''}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--cards", action="store_true", help="only write the list of share images that `next build` draws")
    ap.add_argument("--only", default="", help="regex over module names; skips the cross-module checks")
    a = ap.parse_args()
    if a.cards:
        return write_cards()
    if not a.out:
        ap.error("--out is required")
    t0 = time.time()
    a.out.mkdir(parents=True, exist_ok=True)
    assets = {}
    for name in ("radar.css", "radar.js"):
        body = (HERE / name).read_bytes()
        rel = f"radar/{Path(name).stem}.{hashlib.sha256(body).hexdigest()[:10]}{Path(name).suffix}"
        (a.out / "radar").mkdir(exist_ok=True)
        (a.out / rel).write_bytes(body)
        assets[name] = "/" + rel
    ctx, seen, titles, descs, errors, hrefs = Ctx(a.out), {}, {}, {}, [], {}
    total, pages = 0, []
    for name in modules(a.only):
        n = len(pages)
        for p in importlib.import_module(f"pages.{name}").pages(ctx):
            if p.path in seen:
                errors.append(f"{p.path}: written by {seen[p.path]} and {name}")
            seen[p.path] = name
            if p.path and not (p.path.endswith("/") and not p.path.startswith("/") and p.path.startswith(OWNED)):
                errors.append(f"{p.path}: not an owned path")
            for what, value in (("title", p.title), ("description", p.description), ("h1", p.h1)):
                if not value or "sin dato" in value and what != "h1":
                    errors.append(f"{p.path}: bad {what}: {value!r}")
            if not (p.robots or "").startswith("noindex"):
                for store, value, what in ((titles, p.title, "title"), (descs, p.description, "description")):
                    if value in store:
                        errors.append(f"{p.path}: same {what} as {store[value]}")
                    store[value] = p.path
            pages.append(p)
        print(f"radar: {name}: {len(pages) - n} pages")
    relate(ctx, pages, seen)
    nav = [(s["label"], s["href"]) for s in kit.SECTIONS if a.only or s["live"]]
    site = (a.out / "og" / "site.png").is_file()   # on top of the exported site, not a preview
    images = json.loads(cards.FILE.read_text(encoding="utf-8"))
    cards.assign(pages, images)
    errors += sorted({f"{p.path}: no share image {p.image}; run build.py --cards before `next build`" for p in pages if site and not (a.out / p.image[1:]).is_file()})
    for p in pages:
        doc = kit.render(p, assets["radar.css"], assets["radar.js"], nav)
        for h in re.findall(r'(?:href|data-index)="/([^"#?]*)', doc):
            hrefs.setdefault(h, p.path)
        path = a.out / p.path / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(doc, encoding="utf-8")
        total += len(doc.encode())
    if not a.only:
        ctx.write("llms.txt", importlib.import_module("llms").text(ctx, pages, images))
        hidden = set(unlisted(ctx))
        for rel in hidden:
            (a.out / rel).unlink(missing_ok=True)
        for h, src in hrefs.items():
            if not h or h in seen or (a.out / h).is_file() or (a.out / h / "index.html").is_file():
                continue
            if site or h in hidden or h.startswith(OWNED) and not (PUBLIC / h).is_file():
                errors.append(f"{src}: broken link to /{h}")
    if errors:
        print("\n".join(errors[:40]), file=sys.stderr)
        raise SystemExit(f"radar: {len(errors)} problems")
    print(f"radar: {len(seen)} pages, {total / 1e6:.1f} MB, {time.time() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
