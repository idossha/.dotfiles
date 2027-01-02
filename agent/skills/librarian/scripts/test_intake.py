#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pymupdf>=1.24", "numpy>=1.26"]
# ///
"""Checks for intake.py on synthetic PDFs in a temporary library; no network, nothing trashed."""
import contextlib
import io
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
        backups = tempfile.TemporaryDirectory()
        self.addCleanup(backups.cleanup)
        self.addCleanup(setattr, intake, "BACKUPS", intake.BACKUPS)
        intake.BACKUPS = Path(backups.name) / "index-backups"
        self.trashed = []
        real = intake.trash
        self.addCleanup(setattr, intake, "trash", real)
        intake.trash = lambda p: (self.trashed.append(p.name), p.unlink())

    def registry(self, **fields):
        self.addCleanup(setattr, intake, "fetch", intake.fetch)
        intake.fetch = lambda doi: fields

    def entries(self):
        return intake.split((self.root / "library.bib").read_text())[1]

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
                self.item("b.pdf", dest="TI/Doe_2020_X_Accepted-Manuscript.pdf", doi="10.1000/x")]
        dry = intake.apply(self.root, plan, write=False)
        self.assertIn("manuscript of Doe_2020_X", dry[1]["index"])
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
        self.assertIn("file = {TI/Doe_2026_Some-Title_Preprint.pdf}", (self.root / "library.bib").read_text())
        bib = (self.ti / "TI.bib").read_text()
        self.assertIn("file = {Doe_2026_Some-Title_Preprint.pdf}", bib)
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

    def test_folder_without_its_own_bib_is_indexed(self):
        (self.root / "Sleep").mkdir()
        intake.apply(self.root, [self.item(dest="Sleep/Doe_2026_Nap.pdf")], write=True)
        self.assertIn("file = {Sleep/Doe_2026_Nap.pdf}", (self.root / "library.bib").read_text())
        self.assertNotIn("Nap", (self.ti / "TI.bib").read_text())

    def test_supplement_is_listed_under_its_paper_or_refused(self):
        intake.apply(self.root, [self.item()], write=True)
        src = str(pdf(self.root / "sort/s.pdf", seed="s"))
        self.assert_refused([{"src": src, "dest": "TI/Doe_2026_Other_SI.pdf"}])
        intake.apply(self.root, [{"src": src, "dest": "TI/Doe_2026_Some-Title_SI.pdf"}], write=True)
        again = str(pdf(self.root / "sort/t.pdf", seed="t"))
        intake.apply(self.root, [{"src": again, "dest": "TI/Doe_2026_Tables_SI.pdf",
                                  "part_of": "Doe_2026_Some_Title_preprint"}], write=True)
        self.assertIn("supplement = {TI/Doe_2026_Some-Title_SI.pdf; TI/Doe_2026_Tables_SI.pdf}",
                      (self.root / "library.bib").read_text())
        self.assertNotIn("supplement", (self.ti / "TI.bib").read_text())
        report = intake.audit(self.root)
        self.assertEqual([report[k] for k in ("not_indexed", "file_gone", "listed_twice", "stale_copies")], [[]] * 4)

    def test_published_pdf_takes_the_manuscripts_place(self):
        real = intake.fetch
        self.addCleanup(setattr, intake, "fetch", real)
        intake.fetch = lambda doi: {"journal": "J"}
        intake.apply(self.root, [self.item(dest="TI/Doe_2020_X_Accepted-Manuscript.pdf", doi="10.1000/x")], write=True)
        intake.apply(self.root, [self.item("b.pdf", dest="TI/Doe_2020_X.pdf", doi="10.1000/x")], write=True)
        entry = intake.split((self.root / "library.bib").read_text())[1][0]
        self.assertEqual([intake.value(entry, k) for k in ("file", "manuscript", "pubstate", "note")],
                         ["TI/Doe_2020_X.pdf", "TI/Doe_2020_X_Accepted-Manuscript.pdf", "published", ""])

    def test_supplement_goes_to_the_version_its_name_says(self):
        intake.apply(self.root, [self.item(dest="TI/Doe_2020_X.pdf"),
                                 self.item("b.pdf", dest="TI/Doe_2020_X_Preprint.pdf", related="Doe_2020_X")], write=True)
        src = str(pdf(self.root / "sort/s.pdf", seed="s"))
        done = intake.apply(self.root, [{"src": src, "dest": "TI/Doe_2020_X_Preprint_SI.pdf"}], write=True)
        self.assertEqual(done[0]["index"], "supplement of Doe_2020_X_preprint")
        one, two = intake.split((self.root / "library.bib").read_text())[1]
        self.assertEqual([intake.value(one, "related"), intake.value(two, "related")], ["Doe_2020_X_preprint", "Doe_2020_X"])

    def test_preprint_needs_its_own_doi(self):
        self.assert_refused([self.item(dest="TI/Doe_2020_X_Preprint.pdf", doi="10.1000/x")])
        real = intake.fetch
        self.addCleanup(setattr, intake, "fetch", real)
        intake.fetch = lambda doi: {"journal": "bioRxiv"}
        intake.apply(self.root, [self.item(dest="TI/Doe_2020_X_Preprint.pdf", doi="10.1101/2020.1")], write=True)
        self.assertIn("pubstate = {preprint}", (self.root / "library.bib").read_text())

    def test_preprint_and_published_find_each_other_by_doi(self):
        real = intake.fetch
        self.addCleanup(setattr, intake, "fetch", real)
        intake.fetch = lambda doi: {"journal": "J"} | ({"published": "10.1000/x"} if "1101" in doi else {})
        pre = {"dest": "TI/Doe_2020_X_Preprint.pdf", "doi": "10.1101/2020.1"}
        pub = {"dest": "TI/Doe_2021_X.pdf", "doi": "10.1000/x"}
        for first, second in ((pre, pub), (pub, pre)):
            text = ""
            for item in (first, second):
                text, _ = intake.index(self.root, self.root / item["dest"], item | {"bib": {"author": "Doe, J", "title": "T", "year": "2020"}}, text)
            self.assertEqual(sorted(intake.value(e, "related") for e in intake.split(text)[1]),
                             ["Doe_2020_X_preprint", "Doe_2021_X"])

    def test_supplement_of_a_paper_we_lack(self):
        real = intake.fetch
        self.addCleanup(setattr, intake, "fetch", real)
        intake.fetch = lambda doi: {"journal": "J"}
        intake.apply(self.root, [self.item(dest="TI/Doe_2020_X_Supplement-1.pdf", doi="10.1000/x"),
                                 self.item("b.pdf", dest="TI/Doe_2020_X_Supplement-2.pdf", doi="10.1000/x")], write=True)
        [entry] = intake.split((self.root / "library.bib").read_text())[1]
        self.assertEqual((intake.key_of(entry), intake.value(entry, "file"), len(intake.many(entry, "supplement"))),
                         ("Doe_2020_X", "", 2))

    def test_registry_html_leaves_titles(self):
        self.assertEqual(intake.untagged("5-HT\n <sub>2A</sub> and <i>CA1</i> (&lt; 1 Hz) R&amp;D"), "5-HT2A and CA1 (< 1 Hz) R&D")

    def test_notes_in_a_folder_index_survive(self):
        intake.apply(self.root, [self.item()], write=True)
        path = self.ti / "TI.local.json"
        data = json.loads(path.read_text())
        data["entries"]["Doe_2026_Some_Title_preprint"]["note"] = "mine"
        path.write_text(json.dumps(data))
        intake.apply(self.root, [self.item("b.pdf", dest="TI/Roe_2026_B.pdf")], write=True)
        self.assertEqual(json.loads(path.read_text())["entries"]["Doe_2026_Some_Title_preprint"]["note"], "mine")

    def test_field_added_after_an_unterminated_file_line_is_separated(self):
        (self.root / "library.bib").write_text("".join(
            f"@misc{{{key},\n  title = {{T}},\n  file = {{TI/{key}.pdf}}\n}}\n\n" for key in ("One", "Two")))
        intake.save(self.root, intake.link(intake.load(self.root), "One", "Two"))
        for entry, other in zip(self.entries(), ("Two", "One")):
            self.assertEqual(intake.value(entry, "related"), other)
            fields = [line for line in entry.splitlines() if line.startswith("  ")]
            self.assertTrue(all(line.endswith("},") for line in fields[:-1]), entry)

    def test_cold_spring_harbor_journal_is_not_a_preprint(self):
        self.registry(journal="Learning & Memory")
        intake.apply(self.root, [self.item(dest="TI/Doe_2020_X.pdf", doi="10.1101/lm.1")], write=True)
        self.assertEqual(intake.value(self.entries()[0], "pubstate"), "published")
        self.assert_refused([self.item("b.pdf", dest="TI/Doe_2020_Y_Preprint.pdf", doi="10.1101/lm.2")])

    def test_supplement_only_note_goes_when_the_paper_arrives(self):
        self.registry(journal="J")
        for n, (mark, note) in enumerate({"": "", "_Accepted-Manuscript": "Local PDF: accepted manuscript"}.items()):
            stem, doi = f"Doe_202{n}_X", f"10.1000/{n}"
            intake.apply(self.root, [self.item(dest=f"TI/{stem}_SI.pdf", doi=doi)], write=True)
            self.assertIn("Only the supplement", intake.value(self.entries()[n], "note"))
            intake.apply(self.root, [self.item(dest=f"TI/{stem}{mark}.pdf", doi=doi)], write=True)
            self.assertEqual([intake.value(self.entries()[n], k) for k in ("file", "note")], [f"TI/{stem}{mark}.pdf", note])

    def test_broken_folder_index_stops_the_plan_before_any_move(self):
        plan = [self.item()]
        for broken in ("{", "{}"):
            (self.ti / "TI.local.json").write_text(broken)
            for write in (False, True):
                with self.assertRaises((ValueError, KeyError)):
                    intake.apply(self.root, plan, write=write)
                self.assertTrue((self.root / "sort/a.pdf").exists())
                self.assertFalse((self.root / "library.bib").exists())

    def test_published_doi_in_a_plan_links_in_any_case(self):
        self.registry(journal="J")
        intake.apply(self.root, [self.item(dest="TI/Doe_2021_X.pdf", doi="10.1109/TNSRE.1"),
                                 self.item("b.pdf", dest="TI/Doe_2020_X_Preprint.pdf", doi="10.1101/2020.1",
                                           published="10.1109/TNSRE.1")], write=True)
        self.assertEqual([intake.value(e, "related") for e in self.entries()], ["Doe_2020_X_preprint", "Doe_2021_X"])
        self.assertEqual(intake.audit(self.root)["published_version_missing"], [])

    def test_less_than_and_greater_than_stay_in_titles(self):
        title = "Activity < 1 Hz and > 4 Hz"
        self.registry(title=title, journal="J")
        bib = {"author": "Doe, J", "year": "2020"}
        intake.apply(self.root, [
            self.item(dest="TI/Doe_2020_X.pdf", doi="10.1000/x", bib=bib),
            self.item("b.pdf", dest="TI/Doe_2020_Y.pdf", bib=bib | {"title": "<i>Activity</i> &lt; 1 Hz and &gt; 4 Hz"})], write=True)
        self.assertEqual([intake.value(e, "title") for e in self.entries()], [title, title])

    def test_backups_are_kept_outside_the_library(self):
        intake.apply(self.root, [self.item()], write=True)
        self.assertEqual((intake.BACKUPS / f"TI.bib.{intake.RUN}").read_text(), "% head\n")
        self.assertFalse((self.root / ".data").exists())

    def test_audit_reports_what_is_missing_and_what_is_gone(self):
        intake.apply(self.root, [self.item()], write=True)
        (self.ti / "Doe_2026_Some-Title_Preprint.pdf").unlink()
        pdf(self.ti / "Roe_2020_New.pdf")
        report = intake.audit(self.root)
        self.assertEqual(report["not_indexed"], ["TI/Roe_2020_New.pdf"])
        self.assertEqual(report["file_gone"], ["Doe_2026_Some_Title_preprint: TI/Doe_2026_Some-Title_Preprint.pdf"])


class Find(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "TI").mkdir()
        for name in ("Ye_2026_MDD.pdf", "Roe_2020_Unlisted-Work.pdf"):
            pdf(self.root / "TI" / name)
        (self.root / "library.bib").write_text(
            "@article{Ye_2026_MDD,\n  file = {TI/Ye_2026_MDD.pdf},\n"
            "  author = {M{\\\"u}ller, A and Kov{\\'a}{\\v{c}}, B},\n"
            "  title = {Effects of {A}mygdala--Targeted {TI} Stimulation},\n  year = {2026},\n"
            "  doi = {10.1000/Ab.1}\n}\n")
        real = intake.spotlight
        self.addCleanup(setattr, intake, "spotlight", real)
        intake.spotlight = lambda root, query: []

    def files(self, query):
        return [r["file"] for r in intake.find(self.root, query)["matches"]]

    def test_spelling_does_not_matter(self):
        for query in ("amygdala-targeted ti stimulation", "Amygdala\u2013Targeted TI", "muller amygdala",
                      "M\u00fcller 2026", "Kov\u00e1\u010d", "https://doi.org/10.1000/AB.1"):
            self.assertEqual(self.files(query), ["TI/Ye_2026_MDD.pdf"], query)

    def test_file_outside_the_index_is_found_and_marked(self):
        found = intake.find(self.root, "Roe unlisted work")["matches"]
        self.assertEqual([(r["file"], r["not_indexed"]) for r in found], [("TI/Roe_2020_Unlisted-Work.pdf", True)])

    def test_unknown_paper_and_unknown_doi_find_nothing(self):
        self.assertEqual(self.files("hippocampal theta rodents"), [])
        self.assertEqual(self.files("10.1000/other"), [])

    def test_published_doi_finds_the_preprint_we_have(self):
        path = self.root / "library.bib"
        path.write_text(path.read_text().replace("  year =", "  published = {10.1000/later},\n  year ="))
        self.assertEqual(self.files("10.1000/Later"), ["TI/Ye_2026_MDD.pdf"])

    def test_biorxiv_page_address_finds_the_preprint(self):
        path = self.root / "library.bib"
        text = path.read_text()
        for doi in ("10.1101/2020.04.23.051870", "10.64898/2026.01.02.123456"):
            path.write_text(text.replace("10.1000/Ab.1", doi))
            for end in ("", "v1", "v1.abstract", "v2.full", "v1.full.pdf", "v12.full-text", "v1?rss=1"):
                query = f"https://www.biorxiv.org/content/{doi}{end}"
                self.assertEqual(self.files(query), ["TI/Ye_2026_MDD.pdf"], query)

    def test_version_stays_where_it_is_part_of_the_doi(self):
        path = self.root / "library.bib"
        text = path.read_text()
        for doi in ("10.31234/osf.io/abcde_v1", "10.21203/rs.3.rs-123456/v1"):
            path.write_text(text.replace("10.1000/Ab.1", doi))
            for end in ("", ".pdf", "?rss=1"):
                self.assertEqual(self.files(f"https://doi.org/{doi}{end}"), ["TI/Ye_2026_MDD.pdf"], doi + end)
            self.assertEqual(self.files(doi.replace("v1", "v2")), [])

    def test_old_wiley_doi_is_found_whole(self):
        path, doi = self.root / "library.bib", "10.1002/(SICI)1097-0193(1999)8:4<194::AID-HBM4>3.0.CO;2-C"
        path.write_text(path.read_text().replace("10.1000/Ab.1", doi))
        for query in (doi, doi.lower(), f"https://doi.org/{doi}"):
            self.assertEqual(self.files(query), ["TI/Ye_2026_MDD.pdf"], query)
        self.assertEqual(self.files(doi.replace("194", "208")), [])

    def test_paths_and_bib_say_what_they_leave_out(self):
        intake.spotlight = lambda root, query: ["TI/Other.pdf"]
        found = intake.find(self.root, "hippocampal theta rodents")
        for how in ("paths", "bib"):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(intake.show(self.root, found, how), "")
            self.assertIn("1 more only in the full text", err.getvalue())

    def test_short_surname_and_word_ending(self):
        self.assertEqual(self.files("Ye amygdalar mood"), ["TI/Ye_2026_MDD.pdf"])

    def test_versions_stand_together_published_first(self):
        text = (self.root / "library.bib").read_text() + "\n" + "\n".join(
            f"@article{{{key},\n  file = {{TI/{key}.pdf}},\n  pubstate = {{{state}}},\n  author = {{Poe, A}},\n"
            f"  title = {{{title}}},\n  year = {{2025}},\n  doi = {{10.1000/{key}}}\n}}\n"
            for key, state, title in (("Pre", "preprint", "Theta rhythms in nap sleep"), ("Pub", "published", "Theta in naps")))
        self.assertEqual(intake.unlinked(intake.split(text)[1]), [])
        (self.root / "library.bib").write_text(intake.link(text, "Pre", "Pub"))
        found = intake.find(self.root, "theta rhythms in nap sleep")
        self.assertEqual([r["key"] for r in found["matches"]], ["Pub", "Pre"])
        self.assertEqual(intake.show(self.root, found, "paths").splitlines(),
                         [str(self.root / "TI/Pub.pdf"), str(self.root / "TI/Pre.pdf")])
        bib = intake.show(self.root, found, "bib")
        self.assertIn(f"file = {{{self.root}/TI/Pub.pdf}}", bib)
        self.assertNotIn("related", bib)
        with self.assertRaises(SystemExit):
            intake.link(text, "Pre", "Nobody")


if __name__ == "__main__":
    unittest.main()
