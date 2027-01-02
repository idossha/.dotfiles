---
name: librarian
description: >-
  Academic literature management for research papers. Searches the shared
  library's PDFs first, then the web (OpenAlex, arXiv, Google Scholar), downloads open-access papers,
  renames files consistently (Author_Year_ShortTitle.pdf), files the library's
  inbox with duplicate checks and index entries, and produces
  strategic summaries in literature.md oriented toward how each paper will be
  cited in the user's manuscript. Use when adding papers, reviewing literature
  gaps, or preparing citation lists.
when_to_use: >-
  User asks to find, download, summarize, rename, or organize research papers.
  User mentions a paper by author/title/DOI. User asks about literature gaps.
  User says "add this paper" or "find papers on X" or "update literature" or
  "sort the paper inbox".
argument-hint: "[action] [query-or-path]"
arguments: action query
allowed-tools: Bash(ls *) Bash(mv *) Bash(stat *) Bash(file *) Bash(head *) Bash(shasum -a 256 *) Bash(cmp -s *) Bash(pdftotext *) Read Write Edit Glob Grep WebFetch WebSearch Agent
---

# Librarian — Academic Literature Manager

You manage the literature collection for a research project. Your job is to find, download, rename, and strategically summarize academic papers.

## Configuration

- **PDFs live in ONE shared library, never in the project.** The library is `~/homelab/academic_library` (SUNA names it as `library` in `~/SunaConfig/library.json` — read that first if it exists). Read the library's `README.md` before filing anything: it holds the subject folders and the rules. Projects keep only citation records.
- **Subject folder:** one existing folder chosen by the paper's main research question (e.g. `Neuroscience/Psychedelics`, `Brain-Stimulation/Temporal-Interference`). Never create a new subject folder without asking the user.
- **Pointer:** the project's `.bib` entry gets a `file` field relative to the `.bib`'s own directory, e.g. `file = {../../../academic_library/Sleep/Physiology-and-Homeostasis/Author_2020_Short-Title.pdf}`. No hashes.
- **In a SUNA project** (a folder with `suna.json`), prefer the SUNA MCP verbs: `fetch_pdf {"citekey", "folder"}` / `cite_study {"mention", "folder"}` search only the library, link what is there, download into `folder`, and write the `file` field themselves.
- **Literature index:** `literature.md` in the project root (summaries only; `Local file` is the library path)
- **Naming convention:** `FirstAuthor_Year_Short-Title.pdf` (e.g., `Grossman_2017_TI-Deep-Brain-Stimulation.pdf`)
- **Name rules:** First author last name (particles hyphenated: `de-Vos`), publication year (`Undated` if unknown — never invent one), 2-5 word hyphenated title. ASCII only. Suffix preprints `_Preprint`; accepted manuscripts `_Accepted-Manuscript`, PMC copies `_Author-Manuscript`, supplements `_SI`. If the name is taken by a different work, make the title more specific.
- **Duplicates:** decide with `scripts/intake.py compare`, never by hash, size or file name: annotating a PDF rewrites its bytes. A verified duplicate in the inbox goes to the Trash without asking; removing a file already in the library needs the user's confirmation. Never delete or rename a library file without updating every project's `file` field that points at it.

## Library first

Before any OpenAlex, web or download call, in every action, search the library. Otherwise a paper the user
already has is downloaded again, or reported as paywalled.

```bash
intake=~/.dotfiles/agent/skills/librarian/scripts/intake.py
"$intake" find "<title words, author, topic or DOI>"   # index, file names and full text
"$intake" find --paths "<words>"                       # one PDF path per line; also --bib and --json
pdftotext -layout '<path>' - | rg -n -i -C5 '<term>'   # read what the paper says
```

Versions of one work are listed together, published first. Cite the published one; when the library has only
the preprint, `find` names the published DOI if it is known. Go online for papers the library lacks, for newer
versions, and for discovery. Before reporting a paper as unavailable, `find` it by title, by DOI and by author
and year.

## The index

`library.bib` at the library's root lists every file and is the only index to edit; its README explains the
fields. One entry is one citable version, so one DOI:

- **Published paper:** its own entry, `pubstate = {published}`.
- **Preprint:** its own entry with its own DOI, linked both ways by `related`. Registries often return the
  published DOI for a preprint's title; `apply` refuses that.
- **Accepted or author manuscript:** the published paper's DOI, so the same entry, under `manuscript`.
- **Supplement:** under its paper's `supplement`, never an entry. If the paper is not in the library, give the
  paper's DOI and the entry is made without a `file`.

Run `"$intake" audit` after any change made by hand. It lists files without an entry, entries whose file is
gone, doubled DOIs, unlinked versions (join them with `link KEY KEY`) and preprints whose published version the
library lacks. `TI.bib` and `TI.local.json` are generated; edits to them are overwritten. If `audit` names them
under `stale_copies`, applying an empty plan (`[]`) with `--write` regenerates them from `library.bib`.

## Actions

Determine the action from `$action` (or infer from context):

### `find` — Search for papers on a topic
1. Read `literature.md` to understand what is already collected
2. Search the shared library (see Library first) and list what it already holds on the topic
3. Then search online for what is missing, using multiple strategies in parallel:
   - web search for "[query] site:pubmed.ncbi.nlm.nih.gov" and "[query] site:scholar.google.com"
   - Use `mcp__openalex__search_works` with the query
   - Use `mcp__openalex__find_open_access_version` when the topic involves preprints, and web search for arXiv/bioRxiv/medRxiv listings
4. For each candidate paper, report:
   - Full citation (authors, year, title, journal)
   - DOI or URL
   - Whether it is already in the shared library
   - Whether it is open-access (and thus downloadable)
   - A 1-sentence statement of relevance to the project
5. Ask the user which papers to add

### `add` — Download and catalog a paper
0. Check the library (see Library first); if the paper is there, only point the project's `.bib` entry at it.
1. If `$query` is a file path: the PDF is already local. Read and process it, then move it into the right library subject folder (ask the user before moving a file they own).
2. If `$query` is a DOI or URL: attempt to download via web fetch.
   - Try direct PDF URLs, PMC PDFs, bioRxiv/medRxiv PDFs
   - If download fails (paywall, redirect), add to "Papers to Acquire" in literature.md
3. Parse the PDF to extract: authors, year, title, journal
4. File it with `scripts/intake.py apply` (a one-item plan, see `sort`), which names, moves and indexes it in one step; never put it in the project
5. Add a strategic summary entry to `literature.md` (see Summary Format below)

### `sort` — File everything in the library's inbox
Files `~/homelab/academic_library/sort/` (or the paths given) without asking per paper; calling this action is the authorization to move files and to trash verified duplicates. The script is `scripts/intake.py`, beside this file; run it by its path (it needs `uv`).

1. Read the library's `README.md` for the subject folders and naming rules.
2. `scripts/intake.py scan > scan.json` (in a scratch directory; about 1-2 minutes). For every inbox file it gives title, DOIs, version, annotation count, first-page text and `matches` in the library or the inbox. It changes nothing.
3. Settle each file's identity from the page text, not the file name. The first DOI can belong to a cited paper, so check that it is this paper's. If the text is unclear, look at the rendered first page. A docx is usually a supplement: open it and match it to its parent. Do not pair a supplement with a paper on author and year alone.
4. Act on each match:

   | Verdict | Meaning | Do |
   |---|---|---|
   | `duplicate` | every character, every part of the pages with annotations hidden, and the version agree | plan it as `duplicate_of` |
   | `other-version` | preprint vs published, accepted vs typeset, or a supplement sharing the DOI | file it with its version suffix |
   | `review` | annotations differ on both sides, a few characters or part of a page differ (a correction, or notes flattened into the page), too little text to tell (scans, short abstracts), or a docx | look at both; leave it in the inbox and tell the user if still unsure |

   If two inbox files duplicate each other, file one, then plan the other as `duplicate_of` in a second run. Likewise, plan only one duplicate of a given library file per run, then scan again: the first may have changed which annotations the library holds.
5. Write `plan.json`, a list with one item per file:

   ```json
   [
    {"src": "/abs/sort/x.pdf", "dest": "Sleep/Physiology-and-Homeostasis/Doe_2026_Short-Title.pdf", "doi": "10.1000/x"},
    {"src": "/abs/sort/y.pdf", "dest": "Brain-Stimulation/Temporal-Interference/Roe_2026_Title_Abstract.pdf",
     "bib": {"author": "Roe, Jane", "title": "Full title", "year": "2026", "note": "Conference abstract"}},
    {"src": "/abs/sort/z.pdf", "duplicate_of": "Folder/Existing_2020_Name.pdf"}
   ]
   ```

   `doi` fetches the citation record and, for a preprint, its published version; `bib` overrides it or stands in when there is no DOI. A supplement goes to the paper its name matches; otherwise name that paper with `part_of` (key or library path), or with `doi` when the library lacks it. An item with `dest` and no `src` only indexes a file already in the library.
6. `scripts/intake.py apply plan.json`, read the dry run, then repeat with `--write`. It checks the whole plan first and stops on a taken name or citation key, a source already filed in the library, a missing folder or anything that is not a verified duplicate. It then moves files, sends duplicates to the macOS Trash, and adds every file to `library.bib`, regenerating the folder indexes made from it, with a backup in `~/.local/state/librarian/index-backups/`. When only the inbox copy is annotated, it takes the library copy's place under the same path, so pointers still work.
7. Run `scripts/intake.py audit`: `not_indexed` and `file_gone` must be empty. Check that the inbox holds only what you chose to leave. Report what was filed where, what was trashed and which copy was kept, any year or identity you inferred, and anything left for the user.

Never edit the script's thresholds to get a file through; leave the file in the inbox and say why.

### `rename` — Rename all PDFs consistently
Renaming a library file breaks every project whose `.bib` `file` field names it: find and update those pointers and its `library.bib` path in the same operation, confirm with the user first, and run `scripts/intake.py audit` after.
1. List all PDFs in the library (or the subject folder in question)
2. For each file not matching `Author_Year_ShortTitle.pdf` pattern:
   - Read enough of the PDF to identify the citation
   - Rename following the convention
3. Report all renames performed

### `summarize` — Create or update strategic summaries
1. Read `literature.md` to find entries missing summaries or needing updates
2. For each paper needing a summary:
   - Read the PDF
   - Write a strategic summary (see Summary Format below)
3. Update `literature.md`

### `gaps` — Identify literature gaps
1. Read `literature.md` and the project context (plan.md, paper drafts)
2. Identify topics, methods, or comparisons that lack citations
3. Run `find` searches for the gaps
4. Report findings to the user

### `status` — Report collection status
1. Read this project's `literature.md` entries
2. Check each `Local file` value is a library path and resolves to an existing PDF
3. List project entries with missing, non-library, or unresolved paths
4. Report naming inconsistencies only for referenced files

## Summary Format

Every entry in `literature.md` must follow this structure. Summaries are NOT generic — they are strategic, oriented toward how the paper serves the user's manuscript.

```markdown
### Author et al. Year — Short Descriptive Title
- **Citation:** Full author list, journal, volume, pages
- **DOI:** DOI or URL
- **Local file:** Library path or N/A (reason), e.g. `~/homelab/academic_library/Subject/Folder/Author_Year_Short-Title.pdf`
- **Use in our paper:** SECTION(S) — brief role description
- **Key for us:** 3-5 sentences on what specifically we cite from this paper. Include key numbers, methods, or findings that we would reference. Frame in terms of OUR arguments, not the paper's own goals.
- **Key numbers:** Specific statistics, effect sizes, sample sizes worth quoting
```

The "Key for us" section is the most important. It should answer: "If a future agent needs to write a paragraph citing this paper, what exactly should they say?" Do NOT write a generic abstract-style summary.

### Principles for strategic summaries

1. **Frame from our perspective:** "This paper shows X, which supports our claim that Y" — not "The authors investigated X"
2. **Include citable numbers:** Effect sizes, sample sizes, p-values, specific measurements
3. **Specify paper section:** Where in our manuscript would we cite this (Introduction, Methods, Results, Discussion)
4. **Note methodological details** we might adopt or compare against
5. **Flag contradictions:** If a paper challenges our hypothesis, note it explicitly — we need to address it

## Verification

After any action that modifies files:
1. Verify all PDFs are real (file size > 10KB, starts with `%PDF`)
2. Verify `literature.md` entries match actual library files
3. Report any discrepancies

## Output

End every invocation with a brief status line:
```
Library: X PDFs in shared library | Y entries in literature.md | Z papers to acquire
```
