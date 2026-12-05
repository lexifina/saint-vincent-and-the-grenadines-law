# Structure

The law of Saint Vincent and the Grenadines, laid out by type and year. No folder holds more than 1,000 entries.

```
constitution/                         The Constitution (Schedule 1 to the Saint Vincent Constitution Order 1979,
                                      S.I. 1979/916), one file per section
transitional/                         Schedule 2 to that Order (transitional provisions), one file per paragraph
order/                                The Order's own articles 1 to 3
laws/cap-<n>-<slug>/                  A chapter of the Laws of Saint Vincent and the Grenadines, Revised Edition 2009
                                      (Cap. 1 to Cap. 4xx), one file per section
laws/cap-<n>-<slug>/subsidiary/<slug>/
                                      Subsidiary legislation printed under that chapter in the Revised Edition,
                                      where the publisher gives it as a separate document
acts/<year>/<NNN>-<slug>/             An Act of Parliament (or a pre-1969 Ordinance) as passed: Act No. NNN of <year>
statutory-rules-and-orders/<year>/<NNN>-<slug>/
                                      A statutory rule or order (regulations, orders, rules) as made: S.R.O. NNN of <year>
```

`constitution/`, `transitional/` and `order/` keep the paths of the first build (October 2026), which global-law and the
tags already use; they are the three parts of one instrument, S.I. 1979/916.

Files in each `laws/`, `acts/` and `statutory-rules-and-orders/` folder: `front-matter.md` (the chapter's list of
amending laws and arrangement of sections, or an Act's title, long title and enacting words), `section-NNN.md` (one per
section, `section-033a.md` for section 33A), `schedule-NN.md` (one per schedule, in order) and, for a Revised Edition
chapter, `subsidiary-legislation.md` (the subsidiary legislation printed under the chapter, in one file). Where the text
layer has no section numbering to split on, the whole text is in `text.md`.

## Commits

One commit per version, dated noon America/St_Vincent (UTC-04:00) on the day the version took effect. Every commit
carries:

- `In-force:` the day (YYYY-MM-DD) and `In-force-basis:` how it was found;
- `Text-source:` `PDF text layer`: the publisher's own text layer (Word-generated for the Revised Edition chapters),
  or `OCR of the scanned pages (Tesseract 5.4, eng, 300 dpi), not corrected` where the PDF is page scans only
  (from December 2026); texts that cannot be read or dated are held back and listed in `data/held.json`;
- `Source:` the PDF's address and `Source-sha256:` its hash; `Source-page:` the catalogue page where the PDF is a WIPO
  Lex copy, or the Internet Archive capture the PDF was taken from where the publisher no longer serves it.

The author of each commit is the law that made the version: `Act No. N of YYYY`, `S.R.O. N of YYYY`, or, for a Revised
Edition chapter, `Laws of Saint Vincent and the Grenadines, Revised Edition 2009`; the committer is Lexifina.

### Revised Edition dates

The Revised Edition 2009 states the laws in operation on 1 January 2009. A chapter whose list of amending laws ends
in 2009 or earlier is dated 1 January 2009. A chapter that lists a later amending Act is dated on that Act's day of
proclamation, or else of publication, in the House of Assembly's list of Acts for its year; if that day is not
known, the chapter is held back. `Commenced:` gives the original Act's date of commencement printed under its title.

### Acts and S.R.O.s

An Act is dated on its day of proclamation in the House of Assembly's yearly list of Acts, or else its day of
publication (an Act comes into operation on publication unless it provides otherwise), or else its day of publication in
the Gazette (the Gazette notice on legal.gov.vc that lists it, when the Act does not leave its commencement to a
proclamation or order), or else a commencement day stated in its text. An S.R.O. is dated on a commencement day
stated in it, or the day it was made, or else its day of publication in the Gazette (the Gazette notice that lists it).
