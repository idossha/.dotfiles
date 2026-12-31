#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24", "numpy>=1.26"]
# ///
"""File papers into the shared academic library.

scan [PATH...]        identify inbox files and compare each with the library (read-only, JSON)
compare A B           duplicate verdict for two files (read-only, JSON)
apply PLAN [--write]  move, trash duplicates and index, as PLAN says (dry run without --write)

Duplicates are judged on content, never on bytes or size: highlighting a PDF rewrites it.
Two files are the same document only if every character, every region of the pages drawn without
annotations, and the version (preprint date, accepted, author manuscript) all agree. Publisher
download stamps are ignored. Files with too little text to prove this go to a person.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import warnings
from functools import lru_cache
from pathlib import Path

import numpy as np
import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)
warnings.filterwarnings("ignore", message="Annot.rect")

LIBRARY = Path.home() / "homelab" / "academic_library"
INBOX = "sort"
SUFFIXES = {".pdf", ".docx"}
TEXT_SAME = 0.97  # share of 5-word runs in common
PAGE_SAME = 2.0  # mean colour difference (0-255) on the worst page; only finds candidates
BLOCK_SAME = 3.0  # the same for the worst BLOCK x BLOCK pixels, which a page mean would hide
BLOCK = 8  # pixels at 40 dpi, about one line of text
MIN_WORDS = 150  # below this the text layer proves nothing (scans)
# Lines a publisher stamps per download; they differ between two copies of one article.
STAMP = re.compile(r"downloaded (from|by|on|\d)|terms and conditions|ip address|, downloaded ", re.I)
DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>,;{}]+", re.I)
NOT_MARKUP = {"Link", "Widget", "Popup"}


# ---------- reading ----------
def clean_doi(raw: str) -> str:
    doi = re.split(r"[?\u2014]", raw.lower())[0].rstrip(".)]:")
    doi = re.sub(r"(\.full|\.pdf|/full|/pdf|v\d+\.full)+$", "", doi)
    # OUP appends its article id to the DOI in its download stamp.
    return re.sub(r"^(10\.1093/[^/]+/[^/]+)/\d+$", r"\1", doi)


def page_text(page: pymupdf.Page) -> str:
    """Printed text only: get_text() would include typed notes. The file itself is not changed."""
    annot = page.first_annot
    while annot:
        annot = page.delete_annot(annot)
    return page.get_text()


@lru_cache(maxsize=None)
def read(path: Path) -> dict:
    """Everything the comparison needs, except pixels."""
    if path.suffix.lower() == ".docx":
        text = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(path)],
                              capture_output=True, text=True, errors="replace").stdout
        return {"pages": 0, "text": text, "head": text[:3000], "title": "", "dois": [],
                "version": "", "annots": frozenset(), "words": words(text)}
    with pymupdf.open(path) as doc:
        annots = frozenset(
            (p.number, a.type[1], tuple(round(v) for v in a.rect), a.info.get("content", ""))
            for p in doc for a in p.annots() if a.type[1] not in NOT_MARKUP)
        meta = doc.metadata or {}
        pages = [page_text(p) for p in doc]
    head = "\n".join(pages[:2])
    fields = " ".join(str(meta.get(k) or "") for k in ("subject", "title", "keywords"))
    dois = list(dict.fromkeys(clean_doi(d) for d in DOI.findall(fields + "\n" + head)))
    text = "\n".join(pages)
    return {"pages": len(pages), "text": text, "head": head, "title": meta.get("title") or "",
            "dois": dois, "version": version(head), "annots": annots, "words": words(text)}


def version(head: str) -> str:
    low = " ".join(head.lower().split())
    if m := re.search(r"this version posted ([a-z]+ \d+, \d{4})", low):
        return f"preprint {m[1]}"
    if m := re.search(r"10\.21203/rs\.3\.rs-\d+/(v\d+)", low):
        return f"preprint {m[1]}"
    if m := re.search(r"arxiv:\d{4}\.\d+(v\d+)", low):
        return f"preprint {m[1]}"
    if "hhs public access" in low or "author manuscript" in low:
        return "author manuscript"
    if re.search(r"accepted manuscript|article in press|this is the author.s version", low):
        return "accepted manuscript"
    return "published or unmarked"


def unstamped(text: str) -> str:
    return " ".join(line for line in text.splitlines() if not STAMP.search(line))


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", unstamped(text)).lower())


def characters(text: str) -> str:
    """Every printed character, so a changed sign, operator or Greek letter counts."""
    return "".join(unstamped(text).split())


def runs(tokens: list[str]) -> set[int]:
    return {hash(tuple(tokens[i:i + 5])) for i in range(len(tokens) - 4)}


def overlap(a: list[str], b: list[str]) -> float:
    x, y = runs(a), runs(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def stamp_areas(page: pymupdf.Page) -> list[pymupdf.Rect]:
    blocks = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
    return [pymupdf.Rect(line["bbox"]) * page.rotation_matrix for b in blocks for line in b["lines"]
            if STAMP.search("".join(span["text"] for span in line["spans"]))]


def pixel_difference(a: Path, b: Path) -> tuple[float, float]:
    """Worst page and worst block difference, annotations and stamps hidden; inf if pages cannot correspond."""
    worst_page = worst_block = 0.0
    with pymupdf.open(a) as da, pymupdf.open(b) as db:
        if len(da) != len(db):
            return float("inf"), float("inf")
        for pa, pb in zip(da, db):
            ia, ib = (np.frombuffer(p.samples, np.uint8).reshape(p.h, p.w, 3).astype(float)
                      for p in (q.get_pixmap(dpi=40, colorspace=pymupdf.csRGB, annots=False)
                                for q in (pa, pb)))
            if ia.shape != ib.shape:
                return float("inf"), float("inf")
            diff = np.abs(ia - ib).max(axis=2)  # pale yellow shows in one channel only
            for area in stamp_areas(pa) + stamp_areas(pb):
                x0, y0, x1, y1 = (area * (40 / 72) + (-1, -1, 1, 1)).irect
                diff[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)] = 0
            worst_page = max(worst_page, float(diff.mean()))
            h, w = diff.shape
            blocks = np.pad(diff, ((0, -h % BLOCK), (0, -w % BLOCK))).reshape(-(-h // BLOCK), BLOCK, -1, BLOCK)
            worst_block = max(worst_block, float(blocks.mean(axis=(1, 3)).max()))
    return worst_page, worst_block


# ---------- verdict ----------
def compare(new: Path, old: Path) -> dict:
    """Verdict for `new` against the library's `old`: duplicate, other-version, review or different."""
    if new.read_bytes() == old.read_bytes():
        return {"verdict": "duplicate", "why": "identical bytes", "keep": "library"}
    a, b = read(new), read(old)
    text = overlap(a["words"], b["words"])
    shared = sorted(set(a["dois"][:1]) & set(b["dois"][:1]))
    out = {"text": round(text, 3), "pages": [a["pages"], b["pages"]],
           "versions": [a["version"], b["version"]], "shared_doi": shared}
    if new.suffix.lower() != ".pdf" or old.suffix.lower() != ".pdf":
        return out | {"verdict": "review" if text >= 0.9 else "different"}
    sparse = min(len(a["words"]), len(b["words"])) < MIN_WORDS
    if text < TEXT_SAME and not sparse:
        close = shared or text >= 0.5
        return out | {"verdict": "other-version" if close else "different"}
    page, block = pixel_difference(new, old)
    out["pixels"] = None if page == float("inf") else {"page": round(page, 2), "block": round(block, 2)}
    if sparse:
        if shared or text >= 0.5 or page <= PAGE_SAME:
            return out | {"verdict": "review", "why": "too little text to prove they are the same"}
        return out | {"verdict": "different"}
    if a["version"] != b["version"]:
        return out | {"verdict": "other-version"}
    if characters(a["text"]) != characters(b["text"]):
        return out | {"verdict": "review", "why": "nearly the same text, but some characters differ"}
    if block > BLOCK_SAME:
        return out | {"verdict": "review", "why": "same text but part of a page looks different"}
    mine, theirs = a["annots"], b["annots"]
    out["annotations"] = {"new_only": len(mine - theirs), "library_only": len(theirs - mine)}
    if mine <= theirs:
        keep = "library"
    elif theirs <= mine:
        keep = "new"  # the inbox copy holds every library annotation and more
    else:
        return out | {"verdict": "review", "why": "both copies carry annotations the other lacks"}
    return out | {"verdict": "duplicate", "keep": keep}


def library_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.suffix.lower() in SUFFIXES
                  and not any(x.startswith(".") for x in p.relative_to(root).parts)
                  and p.relative_to(root).parts[0] != INBOX)


def safe_read(path: Path) -> dict | None:
    try:
        return read(path)
    except Exception as exc:  # one corrupt PDF must not hide the rest; it is reported
        print(f"unreadable: {path}: {exc}", file=sys.stderr)
        return None


def scan(root: Path, paths: list[Path]) -> list[dict]:
    found = paths or [root / INBOX]
    files = [f for p in found for f in (sorted(p.iterdir()) if p.is_dir() else [p])
             if f.is_file() and f.suffix.lower() in SUFFIXES]
    library = [(p, r, runs(r["words"])) for p in library_files(root) if (r := safe_read(p))]
    out, seen = [], []
    for f in files:
        r = safe_read(f)
        if r is None:
            out.append({"src": str(f), "error": "unreadable"})
            continue
        mine = runs(r["words"])
        matches = []
        for p, other, theirs in library + seen:
            # Cheap screen, then the full comparison.
            near = mine and theirs and len(mine & theirs) / min(len(mine), len(theirs)) > 0.4
            sparse = min(len(r["words"]), len(other["words"])) < MIN_WORDS and r["pages"] == other["pages"]
            if (near or sparse or set(r["dois"][:1]) & set(other["dois"][:1])) and not f.samefile(p):
                verdict = compare(f, p)
                if verdict["verdict"] != "different":
                    name = p.relative_to(root) if p.is_relative_to(root) else p
                    matches.append({"file": str(name)} | verdict)
        seen.append((f, r, mine))  # two inbox files can duplicate each other
        out.append({"src": str(f), "title": r["title"], "dois": r["dois"][:4], "version": r["version"],
                    "pages": r["pages"], "annotations": len(r["annots"]), "matches": matches,
                    "head": " ".join(r["head"].split())[:900]})
    return out


# ---------- index ----------
ACCENT = {"\u0300": "`", "\u0301": "'", "\u0302": "^", "\u0303": "~", "\u0308": '"', "\u030c": "v",
          "\u0327": "c", "\u0306": "u", "\u0304": "=", "\u030a": "r", "\u0328": "k", "\u030b": "H"}
SPECIAL = {"ø": r"{\o}", "Ø": r"{\O}", "ß": r"{\ss}", "ł": r"{\l}", "Ł": r"{\L}", "æ": r"{\ae}",
           "ı": r"{\i}", "&": r"\&", "%": r"\%", "\u2010": "-", "\u2011": "-", "\u2013": "--",
           "\u2014": "---", "\u2018": "`", "\u2019": "'", "\u201c": "``", "\u201d": "''"}


def latex(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text.replace("&amp;", "&"))
    out: list[str] = []
    for ch in unicodedata.normalize("NFC", " ".join(text.split())):
        parts = unicodedata.normalize("NFD", ch)
        if ch in SPECIAL:
            out.append(SPECIAL[ch])
        elif len(parts) == 2 and parts[1] in ACCENT:
            mark = ACCENT[parts[1]]
            out.append("{\\" + mark + (f"{{{parts[0]}}}" if mark.isalpha() else parts[0]) + "}")
        else:
            out.append(ch)
    return "".join(out)


@lru_cache(maxsize=None)
def fetch(doi: str) -> dict:
    """Citation fields from the DOI's registry record."""
    req = urllib.request.Request("https://doi.org/" + urllib.parse.quote(doi, safe="/()"),
                                 headers={"Accept": "application/vnd.citationstyles.csl+json"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        rec = json.load(resp)
    journal = rec.get("container-title") or next((i["name"] for i in rec.get("institution") or []), "")
    if isinstance(journal, list):
        journal = journal[0] if journal else ""
    if not journal and doi.startswith(("10.64898/", "10.1101/")):
        journal = "bioRxiv"
    if not journal and doi.startswith("10.21203/"):
        journal = "Research Square"
    authors = [f"{a['family']}, {a['given']}" if a.get("given") else a.get("family") or a.get("literal", "")
               for a in rec.get("author", [])]
    fields = {"author": " and ".join(authors), "title": rec.get("title", ""), "journal": journal,
              "year": str(rec["issued"]["date-parts"][0][0]),
              "volume": re.sub(r"^volume\s+", "", str(rec.get("volume") or ""), flags=re.I),
              "number": rec.get("issue"), "pages": re.sub(r"(?<=\d)-(?=\d)", "--", str(rec.get("page") or rec.get("article-number") or ""))}
    return {k: str(v) for k, v in fields.items() if v}


def local_note(stem: str) -> str:
    for mark, note in {"_Preprint": "Preprint", "_Accepted-Manuscript": "Local PDF: accepted manuscript",
                       "_Author-Manuscript": "Local PDF: author manuscript",
                       "_Abstract": "Conference abstract", "_Poster": "Conference poster"}.items():
        if mark in stem:
            return note
    return ""


def citekey(stem: str) -> str:
    stem = re.sub(r"_(Accepted|Author)-Manuscript$", "", stem)
    return re.sub(r"[^A-Za-z0-9_]", "_", re.sub(r"_Preprint.*$", "_preprint", stem))


def replace_file(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def index(root: Path, dest: Path, item: dict, write: bool, drafts: dict[Path, tuple[str, dict]]) -> str:
    """Add the work to the folder's .bib and .local.json, if the folder keeps them.

    `drafts` holds each index as the plan's earlier items leave it, written or not.
    """
    bibs = [b for b in dest.parent.glob("*.bib") if b.with_suffix(".local.json").exists()]
    if len(bibs) != 1:
        return "folder keeps no index"
    bib, pointers = bibs[0], bibs[0].with_suffix(".local.json")
    if re.search(r"_(SI|Supplement)([-_]|$)", dest.stem):
        return "supplement: the parent work's entry covers it"
    if bib not in drafts:
        drafts[bib] = bib.read_text(encoding="utf-8"), json.loads(pointers.read_text())
    text, data = drafts[bib]
    rel, doi = str(dest.relative_to(root)), (item.get("doi") or "").lower()
    for key, entry in data["entries"].items():
        if entry.get("pdf") == rel:
            return f"already indexed as {key}"
        if doi and (entry.get("doi") or "").lower() == doi:
            return f"DOI already indexed as {key} (another version of the same work)"
    if doi and re.search(r"doi\s*=\s*\{" + re.escape(doi) + r"\}", text, re.I):
        return "DOI already in the .bib"
    key = item.get("key") or citekey(dest.stem)
    if key in data["entries"] or re.search(r"\{" + re.escape(key) + r"\s*,", text):
        raise SystemExit(f"citation key {key} is taken; give another as \"key\" in the plan")
    fields = (fetch(doi) if doi else {}) | item.get("bib", {})
    if missing := [k for k in ("author", "title", "year") if not fields.get(k)]:
        raise SystemExit(f"{dest.name}: no {', '.join(missing)}; add them under \"bib\" in the plan")
    fields.setdefault("note", local_note(dest.stem))
    kind = "article" if fields.get("journal") else "misc"
    lines = [f"  file = {{{dest.name}}}"]
    lines += [f"  {k} = {{{latex(fields[k])}}}" for k in
              ("author", "title", "journal", "howpublished", "year", "volume", "number", "pages") if fields.get(k)]
    lines += [f"  doi = {{{item['doi']}}}"] if doi else []
    lines += [f"  {k} = {{{fields[k]}}}" for k in ("url", "note") if fields.get(k)]
    text = text.rstrip("\n") + f"\n\n@{kind}{{{key},\n" + ",\n".join(lines) + "\n}\n"
    data["entries"][key] = {"pdf": rel} | ({"doi": doi} if doi else {})
    drafts[bib] = text, data
    if write:
        keep = root / ".data" / "index-backups"
        keep.mkdir(parents=True, exist_ok=True)
        for f in (bib, pointers):  # the library is not under version control
            if not (saved := keep / f"{f.name}.{RUN}").exists():
                shutil.copy2(f, saved)
        replace_file(bib, text)
        replace_file(pointers, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return f"indexed as {key}"


RUN = time.strftime("%Y%m%dT%H%M%S")


# ---------- apply ----------
def trash(path: Path) -> None:
    subprocess.run(["/usr/bin/trash", str(path)], check=True)


def check_name(dest: Path) -> None:
    if not re.fullmatch(r"[A-Za-z0-9-]+_(\d{4}|Undated)_[A-Za-z0-9_-]+", dest.stem):
        raise SystemExit(f"{dest.name}: not FirstAuthor_Year_Short-Title in ASCII")


def fold(path: Path) -> Path:
    """One spelling per file: macOS ignores case and Unicode form in names."""
    return Path(unicodedata.normalize("NFC", str(path.resolve())).casefold())


def is_filed(root: Path, path: Path) -> bool:
    path, root = fold(path), fold(root)
    return path.is_relative_to(root) and path.relative_to(root).parts[:1] != (INBOX,)


def apply(root: Path, items: list[dict], write: bool) -> list[dict]:
    # Check the whole plan before touching anything, so a bad line cannot leave it half done.
    for field, base in (("src", Path()), ("dest", root), ("duplicate_of", root)):
        used = [fold(base / i[field]) for i in items if i.get(field)]
        if len(used) != len(set(used)):
            raise SystemExit(f"two plan items share a {field}; apply them in separate runs")
    verdicts, drafts = {}, {}
    for item in items:
        if item.get("src"):
            if not Path(item["src"]).is_file():
                raise SystemExit(f"missing: {item['src']}")
            if is_filed(root, Path(item["src"])):
                raise SystemExit(f"already filed in the library: {item['src']}")
        if "duplicate_of" in item:
            old = root / item["duplicate_of"]
            if not old.is_file() or not is_filed(root, old):
                raise SystemExit(f"not a filed library file: {item['duplicate_of']}")
            verdict = verdicts[item["src"]] = compare(Path(item["src"]), old)
            if verdict["verdict"] != "duplicate":
                raise SystemExit(f"refusing to trash {item['src']}: {json.dumps(verdict)}")
            continue
        dest = (root / item["dest"]).resolve()
        if not is_filed(root, dest) or not dest.parent.is_dir():
            raise SystemExit(f"no such library folder: {item['dest']}")
        if item.get("src"):
            check_name(dest)
            if dest.exists():
                raise SystemExit(f"name taken: {item['dest']}")
        elif not dest.is_file():
            raise SystemExit(f"not in the library: {item['dest']}")
        index(root, dest, item, False, drafts)  # looks the DOI up now, so a failure changes nothing
    done, drafts = [], {}
    for item in items:
        if "duplicate_of" in item:
            src, old = Path(item["src"]), root / item["duplicate_of"]
            keep = verdicts[item["src"]]["keep"]
            if write:
                if keep == "new":
                    trash(old)
                    shutil.move(src, old)  # same path, so every pointer still resolves
                else:
                    trash(src)
            done.append({"src": src.name, "duplicate_of": item["duplicate_of"], "kept": keep})
            continue
        dest = (root / item["dest"]).resolve()
        note = index(root, dest, item, write, drafts)
        if item.get("src") and write:
            shutil.move(item["src"], dest)
        done.append({"src": Path(item.get("src", "")).name, "dest": item["dest"], "index": note})
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--library", type=Path, default=LIBRARY)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("scan").add_argument("paths", nargs="*", type=Path)
    pair = sub.add_parser("compare")
    pair.add_argument("new", type=Path)
    pair.add_argument("old", type=Path)
    run = sub.add_parser("apply")
    run.add_argument("plan", type=Path)
    run.add_argument("--write", action="store_true")
    args = parser.parse_args()
    root = args.library.resolve()
    if args.command == "scan":
        result = scan(root, [p.resolve() for p in args.paths])
    elif args.command == "compare":
        result = compare(args.new, args.old)
    else:
        result = apply(root, json.loads(args.plan.read_text()), args.write)
        if not args.write:
            print("DRY RUN: nothing changed; add --write", file=sys.stderr)
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
