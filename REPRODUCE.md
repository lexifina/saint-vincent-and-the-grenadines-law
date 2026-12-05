# How this repository was made (Saint Vincent and the Grenadines)

This file is written by the build on 2026-10-30, the day the source data was retrieved.

## Sources

| Source | Address | Retrieved | Licence |
| --- | --- | --- | --- |
| legislation.gov.uk: The Saint Vincent Constitution Order 1979 (S.I. 1979/916), as made | <https://www.legislation.gov.uk/uksi/1979/916/made> | 2026-10-30 | Open Government Licence v3.0 |

Every word of law in this repository comes from these sources. Lexifina reads them and records each act's dated versions, and the laws that made each change, in one corpus file. This repository is built from that file.

## What is in it

| Act | Title | Versions | Span |
| --- | --- | ---: | --- |
| `constitution` | The Constitution of Saint Vincent and the Grenadines (Schedule 1 to the Saint Vincent Constitution Order 1979) | 1 | 1979-10-27 to 1979-10-27 |
| `transitional` | Transitional provisions (Schedule 2 to the Saint Vincent Constitution Order 1979) | 1 | 1979-10-27 to 1979-10-27 |
| `order` | The Saint Vincent Constitution Order 1979 (the Order itself, articles 1 to 3) | 1 | 1979-10-27 to 1979-10-27 |

The build made 3 commits:

| Commits | Kind |
| ---: | --- |
| 3 | first version of an act |
| 0 | one law on its in-force day |
| 0 | changes no amendment note explains, credited to the publisher |

Other counts:
- 0 commits on the branch `future`: laws not yet in force on 2026-10-30.
- 0 commits dated 1 January 1970: in force before 1970, with the real day in their `In-force` trailer.
- 1 laws in the record.
- 4 tags.

## Dates

Each commit is dated at noon (America/St_Vincent) on the day the change took effect. The other dates, enacted and published, are trailers.

When a law gives no date of its own, the default rule applies: The Order itself (art. 1(2)) came into operation on 27 October 1979, the day the Constitution took effect. https://www.legislation.gov.uk/uksi/1979/916/made

## How the history is built

`tools/build.py` turns the corpus into this history in one pass: one commit per law, on the day it took effect. The same corpus always gives the same commit hashes. `tools/check_repo.py` reads every version back from git and compares it with the corpus. `tools/on.py` shows the law as it stood on any date. The corpus format is described in `tools/SCHEMA.md`.

- Corpus: sha256 `090e3ed62b4a1e4e47ebc1a2756cb05afab5b1c52777fd4b2932103099f5a199` (225470 bytes).
- Builder blob hashes (`git hash-object`): `build.py` `a4faa25af85facb64b956b372f6b528aafdd7ec1`, `check.py` `3e59cb6f05eccb94a9ec14431a7f6781221e83ef`, `on.py` `644a6c0857fbcc72562032b58d57aa113fee0641`.
- Python 3.12.10; git version 2.46.0.windows.1.

## Checks

Not yet run for this build.

No second build of this corpus has been compared yet.

## Decisions made by hand

- The Order (S.I. 1979/916) was made on 26 July 1979 and came into operation on 27 October 1979 (art. 1(2)); every version is dated 1979-10-27, the day the Constitution took effect.
- The as-made Order exists on legislation.gov.uk only as a scanned image PDF (no text layer, no XML body). The text was read by Tesseract 5.4 OCR at 300 dpi (English), page by page, with word positions used to drop running headers and the marginal notes.
- The OCR text was not proof-read word by word; spot-checks against the scan found it faithful but residual errors (for example a stray footnote or a garbled letter) are possible. The original governs.
- Section titles come from the Order's own arrangement of sections; OCR repaired only the paragraph letters (b) misread as (5) or (6) between (a) and (c), line-end hyphenation, and quotation marks (normalised to straight quotes).
- One line the OCR dropped ("13.-(1) In this Schedule-", transitional provision 13) was restored by hand from the scan; a few obvious OCR slips were corrected by hand (No property in s. 6(1), (ii) in s. 44(a)).
- The Constitution has no later versions in this record: amendments (by Acts of Parliament of Saint Vincent and the Grenadines) are not on legislation.gov.uk. The explanatory note and the footnotes of the Order are not included.

## What AI did and did not do

The scripts that read the sources and build this repository were written by Claude Code running Claude Opus 5.5 (`claude-opus-5-5`) under Lexifina's direction.

No model wrote, translated or corrected legal text. No model runs at build time. Every word of law in this repository comes from the official sources above.

The commit messages are written by `build.py` from the source data.

Model use at data-build time:
- No model wrote or changed legal text. Tesseract OCR (software, not a language model) produced the text; counts: 78 pages, 105 sections, 13 transitional provisions.

## Build of November 2026

Added on top of the first build, as fast-import commits appended to `main` (no history rewritten). Tools in
[`tools/build-2026-11/`](tools/build-2026-11/):

1. `acquire.py` lists and fetches the PDFs: the Inland Revenue Department's legislation page (ird.gov.vc), the Financial
   Intelligence Unit's laws and regulations pages (svgfiu.com), the WIPO Lex profile for Saint Vincent and the Grenadines,
   and the House of Assembly's yearly lists of Acts 1993 to 2025 (assembly.gov.vc; used only for dates). `acquire2.py`
   crawls the other gov.vc ministry and agency sites (legislation pages only) for more; `acquire3.py` takes the FAOLEX
   records for Saint Vincent and the Grenadines listed in faolex.fao.org's documents sitemap (entries ending `-vct-<year>`);
   `acquire_pages.py` takes the Eastern Caribbean Central Bank's legislation pages. One request in flight, 1 second
   apart, backing off on 429 and 5xx and stopping a host on 403 or a challenge.
2. `vc_build.py <repo>` keeps only PDFs whose text layer has at least 300 characters a page (no OCR), splits each into
   sections and appends one commit per instrument, dated as [STRUCTURE.md](STRUCTURE.md) says. Instruments whose
   `Source:` is already on `main` are skipped, so it can be re-run as more PDFs arrive.
3. `vc_docs.py <repo>` writes this section, `STRUCTURE.md`, `LICENSE`, `corpus.json` and `data/held.json`.

State at this build: 24 Revised Edition chapters, 1 subsidiary instruments under them, 23 Acts,
12 statutory rules and orders; 119 texts held back (37 no Act or S.R.O. number found in the title or the text, 35 no usable text layer, 29 no in-force day found, 3 made in or after 2009 and no day found in the text, 2 the PDF is the Bill as printed, 2 another copy of this instrument is already in the record).

## Build of December 2026

Added on top of the November build, as fast-import commits appended to `main` (no history rewritten; the previous
`main` is kept at `refs/backup/main-20261205`). Tools in [`tools/build-2026-12/`](tools/build-2026-12/):

1. `vc_acquire.py` re-runs the November catalogue (ird.gov.vc, svgfiu.com, WIPO Lex, the House of Assembly's yearly
   lists of Acts) and adds the Ministry of Legal Affairs' Gazette pages for 2016 to 2026 (legal.gov.vc): every Gazette
   issue, and the S.R.O.s published beside them. One request in flight, 1 second apart; a host that answers 403 or a
   challenge is dropped. `pymupdf.py` stands in for PyMuPDF on pypdfium2.
2. `ia_worker.py` (one request every 15 seconds) lists Internet Archive captures (CDX) of the gov.vc hosts and of
   FAOLEX's Saint Vincent and the Grenadines PDFs (faolex.fao.org is now behind a challenge, so only the Archive's copies
   are used) and fetches them; `vc_ia_merge.py` adds them to the catalogue.
3. `vc_gazette.py` reads each Gazette's notice of the Acts and S.R.O.s published in that issue, giving their day of
   publication.
4. `vc_ocr.py` reads PDFs that are page scans with Tesseract 5.4 (eng, 300 dpi) on this machine; no language model.
5. `vc_build.py <repo>` (the November builder, extended) appends one commit per instrument, dated as
   [STRUCTURE.md](STRUCTURE.md) says. `vc_docs2.py <repo>` writes this section and `data/held.json`.

State at this build: 51 Revised Edition chapters, 1 subsidiary instruments under them, 55 Acts,
71 statutory rules and orders; 59 texts read by OCR. 367 texts held back
(156 no Act or S.R.O. number found in the title or the text; 61 no in-force day found; 25 another copy of this instrument is already in the record; 23 not a law: a country report or questionnaire answer filed with the OAS; 17 no usable text layer; 7 a copy of the Constitution, which is already in the record; 7 a copy, posted by the Eastern Caribbean Central Bank, of a text taken ; 5 another copy of this instrument is used).
