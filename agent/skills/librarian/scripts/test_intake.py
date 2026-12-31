#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24", "numpy>=1.26"]
# ///
"""Checks for intake.py on synthetic PDFs in a temporary library; no network, nothing trashed."""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
import intake


def pdf(path, seed=1, stamp="", head="", box=False, pages=3):
    rng = random.Random(seed)
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page()
        body = " ".join("".join(rng.choices("abcdefghij", k=6)) for _ in range(250))
        page.insert_textbox((50, 80, 550, 700), (head + "\n" if n == 0 else "") + body, fontsize=9)
        page.insert_text((50, 780), stamp, fontsize=6)
        if box:
            page.draw_rect((50, 500, 550, 750), fill=(0, 0, 0))
    doc.save(path)
    return path


def highlight(src, dest, page=0):
    with pymupdf.open(src) as doc:
        p = doc[page]
        p.add_highlight_annot([w[:4] for w in p.get_text("words")[:40]])
        doc.save(dest)
    return dest


def edited(src, dest, edit):
    with pymupdf.open(src) as doc:
        edit(doc[0])
        doc.save(dest)
    return dest


def short(path, seed, words=60):
    rng = random.Random(seed)
    doc = pymupdf.open()
    text = " ".join("".join(rng.choices("abcdefghij", k=6)) for _ in range(words))
    doc.new_page().insert_textbox((50, 80, 550, 700), text, fontsize=9)
    doc.save(path)
    return path


def scanned(src, dest, ocr=False):
    with pymupdf.open(src) as doc, pymupdf.open() as out:
        for page in doc:
            new = out.new_page()
            new.insert_image(page.rect, pixmap=page.get_pixmap(dpi=100))
            if ocr:
                new.insert_textbox((50, 80, 550, 700), page.get_text(), fontsize=6, render_mode=3)
        out.save(dest)
    return dest


class Verdict(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()

    def verdict(self, a, b):
        v = intake.compare(a, b)
        return v["verdict"], v.get("keep")

    def test_download_stamp_does_not_hide_a_duplicate(self):
        a = pdf(self.d / "a.pdf", stamp="Downloaded from x on [19/11/2026]")
        b = pdf(self.d / "b.pdf", stamp="Downloaded from x on [29/04/2026]")
        self.assertNotEqual(a.read_bytes(), b.read_bytes())
        self.assertEqual(self.verdict(a, b), ("duplicate", "library"))

    def test_annotated_copy_survives_whichever_side_it_is_on(self):
        plain = pdf(self.d / "a.pdf")
        marked = highlight(plain, self.d / "b.pdf")
        self.assertEqual(self.verdict(plain, marked), ("duplicate", "library"))
        self.assertEqual(self.verdict(marked, plain), ("duplicate", "new"))

    def test_different_annotations_on_both_sides_need_a_person(self):
        plain = pdf(self.d / "a.pdf")
        one, two = highlight(plain, self.d / "b.pdf"), highlight(plain, self.d / "c.pdf", page=1)
        self.assertEqual(self.verdict(one, two)[0], "review")

    def test_preprint_revisions_with_the_same_text_are_versions(self):
        a = pdf(self.d / "a.pdf", head="this version posted May 1, 2026")
        b = pdf(self.d / "b.pdf", head="this version posted June 9, 2026")
        self.assertEqual(self.verdict(a, b)[0], "other-version")

    def test_same_text_with_a_changed_figure_is_not_a_duplicate(self):
        self.assertEqual(self.verdict(pdf(self.d / "a.pdf"), pdf(self.d / "b.pdf", box=True))[0], "review")

    def test_highlights_flattened_into_the_page_need_a_person(self):
        plain = pdf(self.d / "a.pdf")
        flat = edited(plain, self.d / "b.pdf", lambda p: p.draw_rect(
            (50, 200, 550, 212), color=None, fill=(1, 1, 0.6), overlay=False))
        self.assertEqual(self.verdict(flat, plain)[0], "review")

    def test_one_changed_word_needs_a_person(self):
        plain = pdf(self.d / "a.pdf")

        def swap(page):
            box = page.get_text("words")[20][:4]
            page.add_redact_annot(box, text="zzzzzz", fontsize=8)
            page.apply_redactions()
        self.assertEqual(self.verdict(edited(plain, self.d / "b.pdf", swap), plain)[0], "review")

    def test_one_changed_symbol_needs_a_person(self):
        a = pdf(self.d / "a.pdf", head="an effect (p < 0.05)")
        b = pdf(self.d / "b.pdf", head="an effect (p > 0.05)")
        self.assertEqual(self.verdict(a, b)[0], "review")

    def test_typed_note_is_an_annotation_not_changed_text(self):
        plain = pdf(self.d / "a.pdf")
        noted = edited(plain, self.d / "b.pdf", lambda p: p.add_freetext_annot((50, 20, 300, 60), "my own note"))
        self.assertEqual(self.verdict(noted, plain), ("duplicate", "new"))

    def test_short_documents_are_never_called_duplicates(self):
        a = short(self.d / "a.pdf", 1)
        for b in (short(self.d / "b.pdf", 2), highlight(a, self.d / "c.pdf")):
            self.assertNotEqual(self.verdict(a, b)[0], "duplicate")

    def test_other_paper_is_different(self):
        self.assertEqual(self.verdict(pdf(self.d / "a.pdf"), pdf(self.d / "b.pdf", seed=2))[0], "different")


class Apply(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "sort").mkdir()
        self.ti = self.root / "TI"
        self.ti.mkdir()
        (self.ti / "TI.bib").write_text("% head\n")
        (self.ti / "TI.local.json").write_text('{"library_root": "..", "entries": {}}\n')
        self.trashed = []
        real = intake.trash
        self.addCleanup(setattr, intake, "trash", real)
        intake.trash = lambda p: (self.trashed.append(p.name), p.unlink())

    def item(self, name="a.pdf", **extra):
        src = pdf(self.root / "sort" / name, seed=name)
        return {"src": str(src), "dest": "TI/Doe_2026_Some-Title_Preprint.pdf",
                "bib": {"author": "Müller, A", "title": "R & D", "year": "2026"}} | extra

    def assert_refused(self, items):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with self.assertRaises(SystemExit):
            intake.apply(self.root, items, write=True)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)

    def test_two_duplicates_of_one_file_are_refused(self):
        old = pdf(self.ti / "old.pdf")
        one = highlight(old, self.root / "sort/one.pdf")
        two = highlight(old, self.root / "sort/two.pdf", page=1)
        self.assert_refused([{"src": str(one), "duplicate_of": "TI/old.pdf"},
                             {"src": str(two), "duplicate_of": "TI/../TI/old.pdf"}])

    def test_filed_source_is_refused(self):
        old, copy = pdf(self.ti / "old.pdf"), pdf(self.ti / "copy.pdf")
        for src in (old, copy):
            self.assert_refused([{"src": str(src), "duplicate_of": "TI/old.pdf"}])
        self.assert_refused([self.item() | {"src": str(copy)}])

    def test_inbox_file_is_not_a_library_copy(self):
        a, b = pdf(self.root / "sort/a.pdf"), pdf(self.root / "sort/b.pdf")
        self.assert_refused([{"src": str(a), "duplicate_of": "sort/b.pdf"}])

    def test_citation_key_clash_inside_the_plan_changes_nothing(self):
        self.assert_refused([self.item(dest="TI/Doe_2020_X.pdf"),
                             self.item("b.pdf", dest="TI/Doe_2020_X_Accepted-Manuscript.pdf")])

    def test_destinations_differing_only_in_case_are_refused(self):
        self.assert_refused([self.item(dest="TI/Doe_2020_Title.pdf", key="one"),
                             self.item("b.pdf", dest="TI/Doe_2020_title.pdf", key="two")])

    def test_dry_run_reports_what_write_does_for_a_shared_doi(self):
        real = intake.fetch
        self.addCleanup(setattr, intake, "fetch", real)
        intake.fetch = lambda doi: {}
        plan = [self.item(dest="TI/Doe_2020_X.pdf", doi="10.1000/x"),
                self.item("b.pdf", dest="TI/Doe_2020_X_Preprint.pdf", doi="10.1000/x")]
        dry = intake.apply(self.root, plan, write=False)
        self.assertIn("DOI already indexed", dry[1]["index"])
        self.assertEqual(intake.apply(self.root, plan, write=True), dry)

    def test_scan_skips_the_file_itself(self):
        old = pdf(self.ti / "old.pdf")
        self.assertEqual(intake.scan(self.root, [old])[0]["matches"], [])

    def test_scan_finds_an_image_only_library_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            paper = pdf(Path(tmp) / "paper.pdf")
            scanned(paper, self.root / "sort/new.pdf", ocr=True)
            scanned(paper, self.ti / "old.pdf")
        found = intake.scan(self.root, [])[0]
        self.assertGreater(len(intake.read(self.root / "sort/new.pdf")["words"]), intake.MIN_WORDS)
        matches = found["matches"]
        self.assertEqual([(m["file"], m["verdict"]) for m in matches], [("TI/old.pdf", "review")])

    def test_dry_run_changes_nothing(self):
        intake.apply(self.root, [self.item()], write=False)
        self.assertTrue((self.root / "sort/a.pdf").exists())
        self.assertEqual((self.ti / "TI.bib").read_text(), "% head\n")

    def test_move_and_index(self):
        intake.apply(self.root, [self.item()], write=True)
        self.assertTrue((self.ti / "Doe_2026_Some-Title_Preprint.pdf").exists())
        entry = json.loads((self.ti / "TI.local.json").read_text())["entries"]["Doe_2026_Some_Title_preprint"]
        self.assertEqual(entry["pdf"], "TI/Doe_2026_Some-Title_Preprint.pdf")
        bib = (self.ti / "TI.bib").read_text()
        self.assertIn(r'M{\"u}ller', bib)
        self.assertIn(r"R \& D", bib)
        again = intake.apply(self.root, [{"dest": entry["pdf"]}], write=True)
        self.assertIn("already indexed", again[0]["index"])

    def test_one_bad_item_stops_the_whole_plan(self):
        with self.assertRaises(SystemExit):
            intake.apply(self.root, [self.item(), self.item("b.pdf", dest="Nowhere/Doe_2026_X.pdf")], write=True)
        self.assertTrue((self.root / "sort/a.pdf").exists())

    def test_non_duplicate_is_never_trashed(self):
        pdf(self.ti / "old.pdf", seed="other")
        with self.assertRaises(SystemExit):
            intake.apply(self.root, [self.item() | {"duplicate_of": "TI/old.pdf"}], write=True)
        self.assertEqual(self.trashed, [])

    def test_annotated_inbox_copy_replaces_the_plain_one_at_the_same_path(self):
        old = pdf(self.ti / "old.pdf")
        new = highlight(old, self.root / "sort/new.pdf")
        marked = new.read_bytes()
        intake.apply(self.root, [{"src": str(new), "duplicate_of": "TI/old.pdf"}], write=True)
        self.assertEqual((old.read_bytes(), self.trashed), (marked, ["old.pdf"]))


if __name__ == "__main__":
    unittest.main()
