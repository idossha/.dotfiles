#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24", "numpy>=1.26"]
# ///
"""Find papers in the shared academic library, and file new ones into it.

find WORDS...         search the index, file names and full text (title, author, year, topic or DOI)
audit                 what library.bib misses, lists twice or lists that is gone (exit 1 if so); also leads to check
link KEY KEY          mark two entries as versions of one work (preprint and published)
scan [PATH...]        identify inbox files and compare each with the library (read-only, JSON)
compare A B           duplicate verdict for two files (read-only, JSON)
apply PLAN [--write]  move, trash duplicates and index, as PLAN says (dry run without --write)

library.bib at the library's root is the one index, with an entry per citable version: one DOI, one entry.
Paths are relative to the root. `file` is the best copy, `manuscript` its accepted or author manuscript,
`supplement` its supplements and `copy` any other file of the same version. A preprint has its own DOI, so
its own entry; `related` links it with the published one and `pubstate` says which is which. `published` is
the published version's DOI when the registry knows one. A folder with its own NAME.bib and NAME.local.json
gets those rewritten from library.bib, for the projects that read them; never edit them by hand.

Duplicates are judged on content, never on bytes or size: highlighting a PDF rewrites it.
Two files are the same document only if every character, every region of the pages drawn without
annotations, and the version (preprint date, accepted, author manuscript) all agree. Publisher
download stamps are ignored. Files with too little text to prove this go to a person.
"""
from __future__ import annotations

import argparse
import html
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
BACKUPS = Path.home() / ".local" / "state" / "librarian" / "index-backups"
INBOX = "sort"
MASTER = "library.bib"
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
    doi = re.sub(r"(\.full|\.pdf|/full|/pdf)+$", "", doi)
    doi = re.sub(r"^(10\.(?:1101|64898)/\d[\d.]*)v\d+.*$", r"\1", doi)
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
    out: list[str] = []
    for ch in unicodedata.normalize("NFC", " ".join(text.replace("&amp;", "&").split())):
        parts = unicodedata.normalize("NFD", ch)
        if ch in SPECIAL:
            out.append(SPECIAL[ch])
        elif len(parts) == 2 and parts[1] in ACCENT:
            mark = ACCENT[parts[1]]
            out.append("{\\" + mark + (f"{{{parts[0]}}}" if mark.isalpha() else parts[0]) + "}")
        else:
            out.append(ch)
    return "".join(out)


# Preprint servers by DOI prefix. A preprint and its published paper have different DOIs.
SERVERS = {"10.1101": "bioRxiv", "10.64898": "bioRxiv", "10.48550": "arXiv", "10.21203": "Research Square",
           "10.2139": "SSRN", "10.31234": "PsyArXiv", "10.31219": "OSF Preprints", "10.36227": "TechRxiv",
           "10.20944": "Preprints.org"}


def server(doi: str) -> str:
    """The preprint server a DOI belongs to. Cold Spring Harbor's journals share 10.1101 (10.1101/lm.1)."""
    prefix, _, rest = doi.partition("/")
    return "" if prefix == "10.1101" and not rest[:1].isdigit() else SERVERS.get(prefix, "")


def untagged(text: str) -> str:
    """Registry titles carry HTML: 5-HT <sub>2A</sub> is 5-HT2A."""
    text = re.sub(r"\s*<(sub|sup)>\s*(.*?)\s*</\1>", r"\2", html.unescape(text), flags=re.S)
    return " ".join(re.sub(r"</?[A-Za-z][\w:]*(\s[^<>]*)?>", "", text).split())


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
    journal = journal or server(doi)
    authors = [f"{a['family']}, {a['given']}" if a.get("given") else a.get("family") or a.get("literal", "")
               for a in rec.get("author", [])]
    fields = {"author": " and ".join(authors), "title": untagged(rec.get("title") or ""), "journal": untagged(journal),
              "year": str(rec["issued"]["date-parts"][0][0]),
              "volume": re.sub(r"^volume\s+", "", str(rec.get("volume") or ""), flags=re.I),
              "number": rec.get("issue"), "pages": re.sub(r"(?<=\d)-(?=\d)", "--", str(rec.get("page") or rec.get("article-number") or ""))}
    later = [x["id"].lower() for x in (rec.get("relation") or {}).get("is-preprint-of", []) if x.get("id-type") == "doi"]
    return {k: str(v) for k, v in (fields | {"published": later[0] if later else ""}).items() if v}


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


# ---------- library.bib ----------
SUPPLEMENT = re.compile(r"_(SI|Supplement)([-_]|$)")
SUPPLEMENT_ONLY = "Only the supplement is in the library"
VERSION = re.compile(r"_(Preprint|(Accepted|Author)-Manuscript)(?=_|$)")


def value(entry: str, name: str) -> str:
    """A field's text. Braces may nest, so a regex alone would cut titles short."""
    if not (m := re.search(rf"^\s*{name}\s*=\s*", entry, re.M | re.I)):
        return ""
    rest = entry[m.end():]
    if rest[:1] == '"':
        return rest[1:].split('"', 1)[0]
    if rest[:1] != "{":
        return re.split(r"[,\n}]", rest, maxsplit=1)[0].strip()
    depth = 0
    for i, ch in enumerate(rest):
        depth += (ch == "{") - (ch == "}")
        if not depth:
            return rest[1:i]
    raise SystemExit(f"unbalanced braces in {MASTER}: {entry[:60]!r}")


PATHS = ("file", "manuscript", "supplement", "copy")
OURS = (*PATHS[1:], "related", "published", "pubstate")  # not in the folders' own .bib files


def put(entry: str, name: str, new: str) -> str:
    """Set (or, with an empty text, drop) one of our own fields, which hold no braces."""
    entry = re.sub(rf"^  {name} = \{{[^{{}}]*\}}(,?)\n", "", entry, flags=re.M)
    if new:
        lines = entry.split("\n")
        at = next((i for i, line in enumerate(lines) if line.startswith("  file = ")), 0) if name != "file" else 0
        lines[at] = lines[at].rstrip().removesuffix(",") + ","
        lines.insert(at + 1, f"  {name} = {{{new}}},")
        entry = "\n".join(lines)
    return entry


def split(text: str) -> tuple[str, list[str]]:
    head, *entries = re.split(r"(?m)^(?=@)", text)
    return head, entries


def key_of(entry: str) -> str:
    return re.match(r"@\w+\{([^,]+),", entry)[1].strip()


def paths_of(entry: str) -> list[str]:
    return [p for name in PATHS for p in many(entry, name)]


def many(entry: str, name: str) -> list[str]:
    return [p.strip() for p in value(entry, name).split(";") if p.strip()]


def same(a: str, b: str) -> bool:
    return unicodedata.normalize("NFC", a).casefold() == unicodedata.normalize("NFC", b).casefold()


def load(root: Path) -> str:
    path = root / MASTER
    return path.read_text(encoding="utf-8") if path.exists() else (
        "% library.bib - every work in the academic library. Written by the librarian skill's intake.py.\n\n")


def work(stem: str) -> str:
    """The name without its version and supplement marks: what a paper and its supplement share."""
    return VERSION.sub("", SUPPLEMENT.split(stem)[0]).casefold()


def parent_of(entries: list[str], stem: str) -> list[int]:
    """The entry a supplement's name points to: that exact version, else the only version there is."""
    stems = [(i, Path(p).stem) for i, e in enumerate(entries) for p in many(e, "file") + many(e, "manuscript")
             if not SUPPLEMENT.search(Path(p).stem)]
    for name in (lambda x: SUPPLEMENT.split(x)[0].casefold(), work):
        if hits := sorted({i for i, other in stems if name(other) == name(stem)}):
            return hits
    return []


def index(root: Path, dest: Path, item: dict, text: str) -> tuple[str, str]:
    """library.bib with this file in it, and what was done."""
    rel, doi = str(dest.relative_to(root)), (item.get("doi") or "").lower()
    head, entries = split(text)
    for entry in entries:
        if any(same(rel, p) for p in paths_of(entry)):
            return text, f"already indexed as {key_of(entry)}"

    def attach(i: int, name: str) -> tuple[str, str]:
        entry = entries[i]
        entries[i] = put(entry, name, "; ".join([*many(entry, name), rel]))
        return head + "".join(entries), f"{name} of {key_of(entry)}"

    supplement = SUPPLEMENT.search(dest.stem)
    if parent := item.get("part_of"):
        hits = [i for i, e in enumerate(entries) if key_of(e) == parent or any(same(parent, p) for p in paths_of(e))]
        if len(hits) != 1:
            raise SystemExit(f"{dest.name}: no indexed work {parent!r} to put it under")
        return attach(hits[0], "supplement")
    orphan = supplement and doi and not any(value(e, "doi").lower() == doi for e in entries)
    if supplement and not orphan:
        hits = [i for i, e in enumerate(entries) if doi and value(e, "doi").lower() == doi] or parent_of(entries, dest.stem)
        if len(hits) != 1:
            raise SystemExit(f"{dest.name}: which paper is it a supplement of? "
                             "Give that paper's key or library path as \"part_of\", or its \"doi\" if we do not have it")
        return attach(hits[0], "supplement")
    preprint = bool(server(doi))
    if "_Preprint" in dest.stem and doi and not preprint and not supplement and "pubstate" not in item:
        raise SystemExit(f"{dest.name}: {doi} is not a preprint server's DOI, so likely the published version's. Give the "
                         "preprint's own; if it is, set \"pubstate\": \"preprint\"")
    manuscript = bool(re.search(r"_(Accepted|Author)-Manuscript", dest.stem))
    for i, entry in enumerate(entries):
        if doi and value(entry, "doi").lower() == doi:
            old = value(entry, "file")
            if not old:
                if value(entry, "note") == SUPPLEMENT_ONLY:
                    entries[i] = put(entry, "note", local_note(dest.stem))
                return attach(i, "file")
            if manuscript:
                return attach(i, "manuscript")
            if re.search(r"_(Accepted|Author)-Manuscript", Path(old).stem):  # the published PDF takes its place
                entries[i] = put(put(entry, "file", rel), "manuscript", "; ".join([old, *many(entry, "manuscript")]))
                note = local_note(Path(old).stem)
                entries[i] = re.sub(rf"^  note = \{{{re.escape(note)}\}},?\n", "", entries[i], flags=re.M)
                return head + "".join(entries), f"file of {key_of(entry)}; the manuscript moved to `manuscript`"
            return attach(i, "copy")
    key = item.get("key") or citekey(SUPPLEMENT.split(dest.stem)[0] if orphan else dest.stem)
    if key in map(key_of, entries):
        raise SystemExit(f"citation key {key} is taken; give another as \"key\" in the plan")
    given = {k: untagged(v) if k in ("title", "journal") else v for k, v in item.get("bib", {}).items()}
    fields = (fetch(doi) if doi else {}) | given
    if missing := [k for k in ("author", "title", "year") if not fields.get(k)]:
        raise SystemExit(f"{dest.name}: no {', '.join(missing)}; add them under \"bib\" in the plan")
    fields.setdefault("note", SUPPLEMENT_ONLY if orphan else local_note(dest.stem))
    kind = "article" if fields.get("journal") else "misc"
    lines = [f"  {'supplement' if orphan else 'file'} = {{{rel}}}"]
    lines += [f"  {k} = {{{latex(fields[k])}}}" for k in
              ("author", "title", "journal", "howpublished", "year", "volume", "number", "pages") if fields.get(k)]
    lines += [f"  doi = {{{item['doi']}}}"] if doi else []
    lines += [f"  {k} = {{{fields[k]}}}" for k in ("url", "note") if fields.get(k)]
    state = item.get("pubstate") or ("preprint" if preprint or "_Preprint" in dest.stem else "published" if fields.get("journal") or doi else "")
    later = (item.get("published") or fields.get("published", "")).lower()
    entry = put(put(f"@{kind}{{{key},\n" + ",\n".join(lines) + "\n}\n", "pubstate", state), "published", later)
    text, note = text.rstrip("\n") + "\n\n" + entry, f"indexed as {key}"
    # Its other version, when we have it: found by DOI, from whichever side came in second.
    twin = next((key_of(e) for e in entries if later and value(e, "doi").lower() == later
                 or doi and value(e, "published") == doi), "")
    if other := item.get("related") or twin:
        text = link(text, key, other)
        note += f", linked with {other}"
    return text, note


def link(text: str, one: str, two: str) -> str:
    """Point two versions of a work at each other."""
    head, entries = split(text)
    for key, other in ((one, two), (two, one)):
        hits = [i for i, e in enumerate(entries) if key_of(e) == key]
        if len(hits) != 1 or one == two:
            raise SystemExit(f"cannot link {one} and {two}: no single entry {key}")
        have = [k.strip() for k in value(entries[hits[0]], "related").split(",") if k.strip()]
        entries[hits[0]] = put(entries[hits[0]], "related", ",".join(dict.fromkeys([*have, other])))
    return head + "".join(entries)


def unlinked(entries: list[str]) -> list[list[str]]:
    """A preprint and another entry that look like one work: nearly the same title, a surname in common."""
    rows = [(key_of(e), set(plain(value(e, "title"))) - NOISE, {plain(a)[0] for a in value(e, "author").split(" and ") if plain(a)},
             value(e, "related"), value(e, "pubstate")) for e in entries]
    return [[k, k2] for k, t, a, linked, state in rows if state == "preprint" and t
            for k2, t2, a2, _, state2 in rows if state2 == "published" and k2 not in linked and a & a2
            and len(t & t2) / len(t | t2) >= 0.6]


def exports(root: Path, text: str) -> dict[Path, str]:
    """Each folder's own NAME.bib and NAME.local.json as library.bib says they should be.

    They hold the works filed in that folder plus the ones they already listed; notes in the JSON stay.
    """
    out = {}
    for pointers in sorted(root.rglob("*.local.json")):
        folder, name = pointers.parent, pointers.name.removesuffix(".local.json")
        bib = folder / f"{name}.bib"
        if not bib.exists() or any(x.startswith(".") for x in pointers.relative_to(root).parts):
            continue
        data, chosen = json.loads(pointers.read_text(encoding="utf-8")), []
        for entry in split(text)[1]:
            key, file = key_of(entry), value(entry, "file")
            if key not in data["entries"] and (not file or (root / file).parent != folder):
                continue
            if file:
                old = data["entries"].get(key) or {}
                new = {"pdf": file} | {k: v for k, v in old.items() if k not in ("pdf", "status", "reason")}
                if doi := value(entry, "doi").lower():
                    new["doi"] = new.get("doi") or doi
                data["entries"][key] = new
                entry = re.sub(r"^  file = \{[^{}]*\}", lambda _: f"  file = {{{os.path.relpath(root / file, folder)}}}",
                               entry, count=1, flags=re.M)
            for name in OURS:
                entry = put(entry, name, "")
            chosen.append(entry)
        head = split(bib.read_text(encoding="utf-8"))[0]
        out[bib] = (head + "".join(e.rstrip("\n") + "\n\n" for e in chosen)).rstrip("\n") + "\n"
        out[pointers] = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    return out


def save(root: Path, text: str) -> None:
    """Write library.bib and the folders' copies, backing up what changes: the library is not in git."""
    for path, new in ({root / MASTER: text} | exports(root, text)).items():
        if path.exists():
            if path.read_text(encoding="utf-8") == new:
                continue
            BACKUPS.mkdir(parents=True, exist_ok=True)
            if not (saved := BACKUPS / f"{path.name}.{RUN}").exists():
                shutil.copy2(path, saved)
        replace_file(path, new)


def audit(root: Path) -> dict:
    text = load(root)
    entries = split(text)[1]
    listed = [(key_of(e), p) for e in entries for p in paths_of(e)]
    known = {fold(root / p) for _, p in listed}
    dois: dict[str, list[str]] = {}
    for e in entries:
        if doi := value(e, "doi").lower():
            dois.setdefault(doi, []).append(key_of(e))
    return {"files": len(library_files(root)), "entries": len(entries),
            "not_indexed": [str(p.relative_to(root)) for p in library_files(root) if fold(p) not in known],
            "file_gone": [f"{k}: {p}" for k, p in listed if not (root / p).is_file()],
            "listed_twice": sorted({p for _, p in listed if sum(same(p, q) for _, q in listed) > 1}),
            "doi_twice": [v for v in dois.values() if len(v) > 1],
            "incomplete": [f"{key_of(e)}: no {k}" for e in entries for k in ("author", "title", "year")
                           if not value(e, k) and value(e, "pubstate") != "supplement"],
            "stale_copies": [str(p.relative_to(root)) for p, new in exports(root, text).items()
                             if p.read_text(encoding="utf-8") != new],
            "broken_links": [f"{key_of(e)}: {k}" for e in entries for k in value(e, "related").split(",")
                             if k and k not in map(key_of, entries)],
            "maybe_same_work": unlinked(entries),
            "published_version_missing": [f"{key_of(e)}: {value(e, 'published')}" for e in entries
                                          if value(e, "published") and value(e, "published") not in dois],
            "no_pdf": [key_of(e) for e in entries if not value(e, "file")]}


# ---------- find ----------
LETTER = str.maketrans({"ø": "o", "ł": "l", "ı": "i", "ß": "ss", "æ": "ae", "œ": "oe"})
NOISE = {"the", "and", "for", "with", "from", "that", "its", "are", "of", "in", "on", "to", "a", "an", "by", "et", "al"}


def plain(text: str) -> list[str]:
    """Words without accents, case, punctuation or LaTeX, so every spelling of a name is one."""
    text = re.sub(r"\\[`'^\"~=.]", "", text)  # \"u -> u
    text = re.sub(r"\\[vcurkHbd](?=\s*\{|\s+\w)\s*", "", text)  # \v{c} -> {c}
    text = re.sub(r"\\([A-Za-z]+)\s?", r"\1", text)  # \ss -> ss, \o -> o
    text = re.sub(r"[{}'\u2019]", "", text)
    text = unicodedata.normalize("NFKD", text.casefold().translate(LETTER))
    return re.findall(r"[^\W_]+", "".join(c for c in text if not unicodedata.combining(c)))


def spotlight(root: Path, query: str) -> list[str]:
    try:
        run = subprocess.run(["mdfind", "-onlyin", str(root), query], capture_output=True, text=True, timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        print(f"full text not searched: {exc}", file=sys.stderr)
        return []
    found = [Path(p).relative_to(root) for p in run.stdout.splitlines() if Path(p).is_relative_to(root)]
    return [str(p) for p in found if p.suffix.lower() in SUFFIXES and not any(x.startswith(".") for x in p.parts)]


def find(root: Path, query: str) -> dict:
    """Works that match, best first and versions together; then papers whose text has the words."""
    dois = [clean_doi(d) for d in DOI.findall(query)]
    exact = {*dois, *re.findall(r"10\.\d{4,9}/\S+", query.lower())}
    words_asked = plain(query)
    asked = [w for w in words_asked if w not in NOISE]
    if len(asked) < 2:  # "An 2026": the small word is a surname
        asked = words_asked
    entries = split(load(root))[1]
    known = {fold(root / p) for e in entries for p in paths_of(e)}
    rows = []
    for e in entries:
        row = {"key": key_of(e), "title": " ".join(re.sub(r"[{}]", "", value(e, "title")).split())}
        row |= {k: v for k in ("author", "year", "journal", "doi", "pubstate", "published") if (v := value(e, k))}
        row |= {"file": value(e, "file") or None} | {k: many(e, k) for k in PATHS[1:] if many(e, k)}
        row["related"] = [k for k in value(e, "related").split(",") if k]
        row["_"] = plain(" ".join([row.get("author", ""), row["title"], row.get("year", ""),
                                   row["key"].replace("_", " "), *(Path(p).stem for p in paths_of(e))]))
        rows.append(row)
    inbox = [p for p in (root / INBOX).rglob("*") if p.suffix.lower() in SUFFIXES] if (root / INBOX).is_dir() else []
    rows += [{"file": str(p.relative_to(root)), "not_indexed": True, "related": [], "_": plain(p.stem)}
             for p in [*library_files(root), *inbox] if fold(p) not in known]
    for row in rows:
        have = row.pop("_")
        # depression also finds depressive; each word counts once, or short surnames would not matter.
        hit = sum(any(h == w or len(w) > 3 and h.startswith(w if len(w) < 7 else w[:max(6, len(w) - 3)]) for h in have)
                  for w in asked)
        name = set(plain(row.get("title") or " ".join(have)))  # the title alone: long author lists must not cost rank
        row["_close"] = len(set(words_asked) & name) / len(set(words_asked) | name | {""})
        row["match"] = float(any(row.get(k, "").lower() in exact for k in ("doi", "published"))) if dois else round(hit / max(len(asked), 1), 2)
    best = sorted((r for r in rows if r["match"] >= 0.6), key=lambda r: (-r["match"], -r["_close"]))[:40]
    by_key, out, done = {r["key"]: r for r in rows if "key" in r}, [], set()
    for row in best:
        # Versions of one work stand together, the published one first: it is the one to cite.
        group = [row, *(by_key[k] for k in row["related"] if k in by_key)]
        for r in sorted(group, key=lambda r: r.get("pubstate") != "published"):
            if id(r) not in done:
                done.add(id(r))
                out.append(r)
    for row in rows:
        del row["_close"]
    shown = {p for r in out for p in [r["file"], *(q for k in PATHS[1:] for q in r.get(k, []))]}
    text = spotlight(root, dois[0] if dois else query) or ([] if dois else spotlight(root, " ".join(asked)))
    return {"matches": out, "text_mentions": [p for p in text if p not in shown][:40]}


def show(root: Path, found: dict, how: str) -> str:
    """The result as a list for people, or as paths, BibTeX or JSON for the next command."""
    rows = found["matches"]
    if how == "json":
        return json.dumps(found, indent=1, ensure_ascii=False)
    if how in ("paths", "bib") and found["text_mentions"]:
        print(f"{len(found['text_mentions'])} more only in the full text, not listed here", file=sys.stderr)
    if how == "paths":
        return "\n".join(str(root / r["file"]) for r in rows if r["file"])
    if how == "bib":
        entries = {key_of(e): e for e in split(load(root))[1]}
        out = []
        for entry in (entries[r["key"]] for r in rows if "key" in r):
            files = value(entry, "file")
            for name in OURS:
                entry = put(entry, name, "")
            out.append(put(entry, "file", str(root / files) if files else "").rstrip("\n"))
        return "\n\n".join(out)
    lines = []
    for r in rows:
        facts = [r.get("year"), r.get("journal"), r.get("pubstate"), r.get("doi")]
        lines += [f"{r.get('key') or 'NOT INDEXED'}  [{r['match']:.2f}]", *([f"  {r['title']}"] if r.get("title") else []),
                  *(["  " + " | ".join(filter(None, facts))] if any(facts) else []), f"  {r['file'] or 'no PDF in the library'}"]
        lines += [f"  {k}: {p}" for k in PATHS[1:] for p in r.get(k, [])]
        lines += [f"  other version: {k}" for k in r["related"]]
        if r.get("published") and not r["related"]:
            lines.append(f"  cite the published version, which we do not have: {r['published']}")
    if not rows:
        lines.append("No entry or file name matches.")
    if found["text_mentions"]:
        lines += ["", "Also in the full text of:", *(f"  {p}" for p in found["text_mentions"])]
    return "\n".join(lines)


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
    verdicts, draft = {}, load(root)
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
        draft, item["_note"] = index(root, dest, item, draft)  # looks the DOI up now, so a failure changes nothing
    exports(root, draft)
    done = []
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
        if item.get("src") and write:
            shutil.move(item["src"], dest)
        done.append({"src": Path(item.get("src", "")).name, "dest": item["dest"], "index": item.pop("_note")})
    if write:
        save(root, draft)
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--library", type=Path, default=LIBRARY)
    sub = parser.add_subparsers(dest="command", required=True)
    look = sub.add_parser("find")
    look.add_argument("words", nargs="+")
    form = look.add_mutually_exclusive_group()
    for name, text in (("json", "every field"), ("paths", "one PDF path per line"), ("bib", "entries for a manuscript")):
        form.add_argument(f"--{name}", dest="how", action="store_const", const=name, help=text)
    pair = sub.add_parser("link")
    pair.add_argument("one")
    pair.add_argument("two")
    sub.add_parser("audit")
    sub.add_parser("scan").add_argument("paths", nargs="*", type=Path)
    pair = sub.add_parser("compare")
    pair.add_argument("new", type=Path)
    pair.add_argument("old", type=Path)
    run = sub.add_parser("apply")
    run.add_argument("plan", type=Path)
    run.add_argument("--write", action="store_true")
    args = parser.parse_args()
    root = args.library.resolve()
    if args.command == "find":
        found = find(root, " ".join(args.words))
        print(show(root, found, args.how))
        sys.exit(0 if found["matches"] or found["text_mentions"] else 1)
    elif args.command == "link":
        save(root, link(load(root), args.one, args.two))
        result = {"linked": [args.one, args.two]}
    elif args.command == "audit":
        result = audit(root)
    elif args.command == "scan":
        result = scan(root, [p.resolve() for p in args.paths])
    elif args.command == "compare":
        result = compare(args.new, args.old)
    else:
        result = apply(root, json.loads(args.plan.read_text()), args.write)
        if not args.write:
            print("DRY RUN: nothing changed; add --write", file=sys.stderr)
    print(json.dumps(result, indent=1, ensure_ascii=False))
    if args.command == "audit" and any(result[k] for k in
                                       ("not_indexed", "file_gone", "listed_twice", "doi_twice", "incomplete", "broken_links", "stale_copies")):
        sys.exit(1)


if __name__ == "__main__":
    main()
