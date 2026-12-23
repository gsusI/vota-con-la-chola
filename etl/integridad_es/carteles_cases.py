"""From the CNMC case pages to the documents behind /contratos-publicos/carteles/, and their text.

    .venv-integridad/bin/python etl/integridad_es/carteles_cases.py [--screen]

Writes decisiones.json (the universe) and documentos.json (the list carteles_fetch.py downloads) in etl/data/derived/integridad/carteles/:
  - the main document of every decision since 2010 that declares a prohibited agreement and imposes a fine (`universe`), so that
    the choice of cases can be repeated from the full list;
  - every decision, order and ruling linked from the pages of the cases in carteles_catalog;
  - the decisions in which the CNMC fixed a ban itself.
Then converts what is already on disk to text (texto/<file>.txt): pdftotext for PDF, `rtf_text` for RTF.

--screen lists the decisions of the universe that name public bodies next to a tender, or speak of public tenders, and that
nobody has read yet: they are neither in the catalogue nor among its exclusions (EXCLUDED, LOOKED). Run it after each new
download: a new case shows up there. The names matter: a decision may never say «licitación pública» and be about the
tenders of a metro company.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from etl.integridad_es import carteles_catalog as cat, carteles_pages as pages  # noqa: E402

RAW = ROOT / "etl/data/raw/integridad/carteles"
WORK = ROOT / "etl/data/derived/integridad/carteles"
TEXT = WORK / "texto"
SINCE = "2010-01-01"
FILE = re.compile(r"\.(pdf|rtf|docx?)$", re.I)
NOT_MAIN = re.compile(r"nota|prensa|press|resumen|english|voto|\.en\.|_en|eng|_gb|\.gb", re.I)


def page(stem: str) -> dict:
    return pages.parse((RAW / f"expedientes/{stem}.html").read_text(encoding="utf-8", errors="replace"))


def stem(url: str) -> str:
    return url.split("?")[0].rsplit("/", 1)[1].rsplit(".", 1)[0]


def main_document(docs: list[tuple[str, str]]) -> str:
    """The decision among the files of an event: not the press note, the translation or the dissenting opinion."""
    files = [(u, n) for u, n in docs if FILE.search(u.split("?")[0])]
    named = [u for u, n in files if re.search("resoluci", n, re.I) and not NOT_MAIN.search(n)]
    rest = [u for u, n in files if not NOT_MAIN.search(n)]
    return (named or rest or [u for u, _ in files] or [""])[0]


def universe() -> list[dict]:
    """Every decision since 2010 that declares a prohibited agreement (article 1, or 101 of the Treaty) and imposes a fine."""
    out = []
    for f in sorted((RAW / "expedientes").glob("*.html")):
        if f.stem.startswith("vs"):
            continue
        d = page(f.stem)
        for e in d["events"]:
            what, rule = e["fields"].get("Contenido Resolución", []), " ".join(e["fields"].get("Calificación", []))
            if e["date"] >= SINCE and "Existencia de práctica prohibida" in what and "Multa" in what and (not rule or re.search(r"art\. 1|101 TFUE", rule)):
                out.append({"page": f.stem, "title": d["title"], "date": e["date"], "url": main_document(e["docs"])})
    return out


def documents() -> list[dict]:
    every = universe()
    (WORK / "decisiones.json").write_text(json.dumps(every, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    urls = {d["url"] for d in every if d["url"]}
    for c in cat.CASES:
        for p in filter(None, (c["page"], c["follow"])):
            for e in page(p)["events"]:
                if e["kind"].startswith(("Sentencia", "Resoluci", "Auto")) and e["date"] >= SINCE:
                    urls |= {u for u, _ in e["docs"] if FILE.search(u.split("?")[0])}
    for b in cat.BANS_FIXED:
        urls |= {u for e in page(b["page"])["events"] for u, _ in e["docs"] if stem(u) == b["doc"]}
    return [{"file": "documentos/" + u.split("?")[0].rsplit("/", 1)[1], "url": u} for u in sorted(urls)]


def rtf_text(raw: str) -> str:
    """Plain text of an RTF file: enough for court rulings (no tables, images or fields kept)."""
    out, skip, stack, uc, drop, i = [], False, [], 1, 0, 0
    hidden = {"fonttbl", "colortbl", "stylesheet", "info", "pict", "themedata", "colorschememapping", "datastore", "latentstyles", "listtable", "listoverridetable", "rsidtbl", "generator", "xmlnstbl", "fldinst", "header", "footer", "headerl", "headerr", "headerf", "footerl", "footerr", "footerf", "object", "shppict", "nonshppict", "shpinst"}
    token = re.compile(r"\\([a-z]+)(-?\d+)? ?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|([^\\{}\r\n]+)|[\r\n]+", re.I)
    while i < len(raw):
        m = token.match(raw, i)
        if not m:
            i += 1
            continue
        i = m.end()
        word, arg, hexa, sign, brace, text = m.groups()
        if brace == "{":
            stack.append((skip, uc))
        elif brace == "}":
            skip, uc = stack.pop() if stack else (False, 1)
        elif sign == "*":
            skip = True
        elif word:
            if word in hidden:
                skip = True
            elif word == "uc":
                uc = int(arg or 1)
            elif word == "u" and not skip:
                out.append(chr(int(arg) % 65536))
                drop = uc
            elif word in ("par", "line", "sect", "page", "row") and not skip:
                out.append("\n")
            elif word in ("tab", "cell") and not skip:
                out.append(" ")
            elif word in ("emdash", "endash") and not skip:
                out.append("-")
            elif word in ("lquote", "rquote", "ldblquote", "rdblquote") and not skip:
                out.append("'" if "db" not in word else '"')
        elif skip:
            continue
        elif hexa:
            if drop:
                drop -= 1
            else:
                out.append(bytes([int(hexa, 16)]).decode("cp1252", "replace"))
        elif sign:
            out.append({"~": " ", "_": "-", "-": ""}.get(sign, sign if sign in "\\{}" else ""))
        elif text:
            out.append(text[drop:])
            drop = 0
    return "".join(out)


def to_text(path: Path) -> int:
    out = TEXT / f"{path.stem}.txt"
    if out.is_file() and out.stat().st_size and out.stat().st_mtime >= path.stat().st_mtime:
        return -1
    if path.suffix.lower() == ".pdf":
        subprocess.run(["pdftotext", "-layout", str(path), str(out)], capture_output=True, check=False)
    elif path.suffix.lower() == ".rtf":
        out.write_text(rtf_text(path.read_bytes().decode("cp1252", "replace")), encoding="utf-8")
    return out.stat().st_size if out.is_file() else 0


def texts() -> None:
    TEXT.mkdir(parents=True, exist_ok=True)
    files = [f for folder in ("documentos", "enlaces") for f in sorted((RAW / folder).iterdir()) if f.suffix.lower() in (".pdf", ".rtf")]
    with cf.ThreadPoolExecutor(4) as ex:
        sizes = dict(zip([f.name for f in files], ex.map(to_text, files)))
    new = {k: v for k, v in sizes.items() if v >= 0}
    print(f"{len(files)} documents, {len(new)} converted now; without text: {[k for k, v in new.items() if v < 2000]}")


_cache: dict[str, str] = {}
_squashed: dict[str, str] = {}


def text(name: str) -> str:
    """The text of a document as one line, ligatures and quotes unified."""
    if name not in _cache:
        path = TEXT / f"{name.rsplit('.', 1)[0] if FILE.search(name) else name}.txt"
        if name.endswith(".html"):
            raw = (RAW / "enlaces" / name).read_text(encoding="utf-8", errors="replace")
            raw = pages.clean(re.sub(r"<script.*?</script>|<style.*?</style>", " ", raw, flags=re.S))
        else:
            raw = FOOTER.sub("", path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else ""
        _cache[name] = plain(raw)
    return _cache[name]


FOOTER = re.compile(r"^.*(Comisión Nacional de los Mercados y la Competencia|C/ Alcalá, 47|C/ Barquillo|C/ Bolivia|www\.cnmc\.es|^\s*\d+ de \d+\s*$|Página \d+).*$", re.M)


def plain(s: str) -> str:
    """Ligatures, quotation marks and spaces written one way, so that a quote can be found in the text of a PDF."""
    s = unicodedata.normalize("NFKC", s).replace("\u00ad", "")
    s = re.sub(r"[“”«»„]", '"', re.sub(r"[‘’´]", "'", s))
    return re.sub(r"\s+", " ", s)


def squash(s: str) -> str:
    return re.sub(r"\s+", "", plain(s)).lower()


def says(name: str, quote: str) -> bool:
    """True if the document contains these literal words (spaces, capitals and ligatures aside)."""
    if name not in _squashed:
        _squashed[name] = squash(text(name))
    return bool(quote) and squash(quote) in _squashed[name]


TENDER = re.compile(r"licitaci|concurso|adjudica|subasta|oferta", re.I)
PUBLIC = re.compile(r"licitaci[oó]n(es)? p[uú]blic|concursos? p[uú]blic|contrataci[oó]n p[uú]blica|contratos? p[uú]blic", re.I)
BODIES = re.compile(
    r"\b(METRO (DE )?MADRID|TRANSPORTS METROPOLITANS|RENFE|ADIF|AENA|GRUPO CORREOS|EUSKOTREN|TRAGSA|EMT|Canal de Isabel II|Ayuntamientos?|Cabildos?|Diputaci[oó]n(es)? (Provincial|Foral)\w*|Generalitat|Xunta|Osakidetza|INGESA|"
    r"Ministerio de \w+|Junta de (Andaluc[ií]a|Castilla|Extremadura|Galicia)|Gobierno (Vasco|de Arag[oó]n|de Navarra|de Canarias)|Conse[jl]l?er[ií]a de \w+|Servicio (Andaluz|Madrile[nñ]o|Vasco|Canario|de Salud)|Universidad de \w+|"
    r"Puertos del Estado|hospitales p[uú]blicos|(empresas?|entidad(es)?|organismos?|administraci[oó]n(es)?|sector|titularidad) p[uú]blic[oa]s?)\b")


def bodies(t: str) -> int:
    """How many times a text names a public body within a line or two of a word of tenders."""
    return sum(bool(TENDER.search(t[max(0, m.start() - 160): m.end() + 160])) for m in BODIES.finditer(t))


def screen() -> list[tuple]:
    """(bodies named next to a tender, mentions of public tenders, date, page, title) of the decisions nobody has read yet."""
    read = {c["page"] for c in cat.CASES} | {e[1] for e in cat.EXCLUDED} | set(cat.LOOKED)
    every = json.loads((WORK / "decisiones.json").read_text(encoding="utf-8"))
    out = []
    for d in every:
        if d["page"] not in read:
            t = text(stem(d["url"])) if d["url"] else ""
            out.append((bodies(t), len(PUBLIC.findall(t)), d["date"], d["page"], d["title"], len(t)))
    return sorted(out, reverse=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--screen", action="store_true")
    a = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    docs = documents()
    (WORK / "documentos.json").write_text(json.dumps(docs, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    missing = [d["file"] for d in docs if not (RAW / d["file"]).is_file()]
    print(f"{len(docs)} documents listed, {len(missing)} still to download")
    texts()
    if a.screen:
        rows = screen()
        print(f"{len(rows)} decisions with a fine still to be read, most names of public bodies next to a tender first")
        for n, public, date, page_, title, size in rows[:20]:
            print(f"{n:5} {public:4} {date} {page_:14} {title[:70]}  ({size // 1000}k)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
