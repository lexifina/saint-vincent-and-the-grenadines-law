"""Refresh the docs of the saint-vincent-and-the-grenadines-law checkout in place (worktree must match main), for the
December 2026 build (vcfleet):
- README.md: the "What is in it now" line (short), the sentence on OCR, and the stale "rest of Vincentian law" bullet;
- STRUCTURE.md: the Text-source bullet (OCR now run, and labelled) and the Gazette publication day as a dating basis;
- data/held.json: the earlier list, less what is now on main, merged with this build's held list (vcfleet leg/held.json);
- tools/build-2026-12/: copies of the vcfleet build scripts;
- REPRODUCE.md: a "Build of December 2026" section (replaced on each run).
    python -X utf8 vc_docs2.py <repo>"""
import collections, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
repo = sys.argv[1]


def git(*a):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, encoding="utf-8").stdout


files = git("ls-tree", "-r", "--name-only", "main").split()
caps = sorted({f.split("/")[1] for f in files if f.startswith("laws/") and "/subsidiary/" not in f})
subs = sorted({"/".join(f.split("/")[:4]) for f in files if f.startswith("laws/") and "/subsidiary/" in f})
acts = sorted({"/".join(f.split("/")[:3]) for f in files if f.startswith("acts/")})
sros = sorted({"/".join(f.split("/")[:3]) for f in files if f.startswith("statutory-rules-and-orders/")})
on_main = {x.strip() for x in git("log", "--format=%(trailers:key=Source,valueonly,separator=%x0A)", "main").split("\n") if x.strip()}
ocr_n = sum(1 for x in git("log", "--format=%(trailers:key=Text-source,valueonly)", "main").split("\n") if x.startswith("OCR of the scanned"))
newest = max(x for x in git("log", "--format=%(trailers:key=In-force,valueonly,separator=)", "main").split() if re.fullmatch(r"\d{4}-\d\d-\d\d", x))

# held: earlier list (less what is now on main) + this build's
old = json.load(open(os.path.join(repo, "data", "held.json"), encoding="utf8"))
new = json.load(open(os.path.join(W, "leg", "held.json"), encoding="utf8"))
held = {}
for h in old:
    if h["source"] not in on_main:
        held[h["source"]] = h
for u, t, w in new:
    if u not in on_main:
        held[u] = dict(source=u, title=t, reason=w)
held = list(held.values())
json.dump(held, open(os.path.join(repo, "data", "held.json"), "w", encoding="utf8", newline="\n"), ensure_ascii=False, indent=1)

# README, in place
rp = os.path.join(repo, "README.md")
rd = open(rp, encoding="utf8").read()
para = (f"**What is in it now:** the Saint Vincent Constitution Order 1979 (S.I. 1979/916) as made; {len(caps)} chapters of the "
        f"Laws of Saint Vincent and the Grenadines, Revised Edition 2009, under `laws/`; {len(acts)} Acts as passed under "
        f"`acts/` and {len(sros)} statutory rules and orders under `statutory-rules-and-orders/`. The newest version took "
        f"effect on {newest}. [STRUCTURE.md](STRUCTURE.md) gives the layout and the dating rules; "
        f"[`data/held.json`](data/held.json) lists the {len(held)} texts found but not taken, with the reason for each.")
rd = re.sub(r"^\*\*What is in it now:\*\*.*$", lambda m: para, rd, count=1, flags=re.M)
ocr_sentence = (f"Everything else is the publisher's own PDF text layer, except {ocr_n} texts published only as page scans, "
                "which were read by Tesseract OCR and say so in their commit's `Text-source:` trailer; they are not "
                "proof-read, and the original governs.")
rd = re.sub(r"(?: ?Everything else is the publisher's own PDF text layer[^.]*\.(?: [^.]*?the original governs\.)?)+",
            " " + ocr_sentence, rd, count=1)
rd = re.sub(r"(?: Everything else is the publisher's own PDF text layer; no OCR was run for it\.)+", "", rd)
rd = re.sub(r"^- \*\*The rest of Vincentian law\.\*\*.*$",
            "- **The rest of Vincentian law.** Only the chapters, Acts and statutory rules and orders listed above; no case "
            "law (that is in the separate case-law repository).", rd, count=1, flags=re.M)
open(rp, "w", encoding="utf8", newline="\n").write(rd)

# STRUCTURE.md, in place
sp = os.path.join(repo, "STRUCTURE.md")
st = open(sp, encoding="utf8").read()
st = re.sub(r"- `Text-source:` `PDF text layer`.*?`data/held\.json`;\n",
            "- `Text-source:` `PDF text layer`: the publisher's own text layer (Word-generated for the Revised Edition chapters),\n"
            "  or `OCR of the scanned pages (Tesseract 5.4, eng, 300 dpi), not corrected` where the PDF is page scans only\n"
            "  (from December 2026); texts that cannot be read or dated are held back and listed in `data/held.json`;\n",
            st, count=1, flags=re.S)
if "Internet Archive" not in st:
    st = st.replace("- `Source:` the PDF's address and `Source-sha256:` its hash; `Source-page:` the catalogue page where the PDF is a WIPO\n  Lex copy.",
                    "- `Source:` the PDF's address and `Source-sha256:` its hash; `Source-page:` the catalogue page where the PDF is a WIPO\n"
                    "  Lex copy, or the Internet Archive capture the PDF was taken from where the publisher no longer serves it.")
if "Gazette notice" not in st:
    st = st.replace("or else a commencement day\nstated in its text. An S.R.O. is dated on a commencement day stated in it, or the day it was made.",
                    "or else its day of publication in\nthe Gazette (the Gazette notice on legal.gov.vc that lists it, when the Act does not leave its commencement to a\n"
                    "proclamation or order), or else a commencement day stated in its text. An S.R.O. is dated on a commencement day\n"
                    "stated in it, or the day it was made, or else its day of publication in the Gazette (the Gazette notice that lists it).")
open(sp, "w", encoding="utf8", newline="\n").write(st)

# tools
td = os.path.join(repo, "tools", "build-2026-12")
os.makedirs(td, exist_ok=True)
for f in ("vc_acquire.py", "acquire.py", "acquire2.py", "pymupdf.py", "ia_worker.py", "iaq.py", "vc_ia_merge.py",
          "vc_gazette.py", "vc_ocr.py", "vc_build.py", "vc_docs2.py", "launch.py", "remeasure_vc.py",
          "vc_sites.py", "vc_extra.py", "vc_iaqueue.py", "vc_ship.py"):
    if os.path.exists(os.path.join(HERE, f)):
        shutil.copy(os.path.join(HERE, f), os.path.join(td, f))

# REPRODUCE.md
rp2 = os.path.join(repo, "REPRODUCE.md")
r = open(rp2, encoding="utf8").read()
r = r.split("\n## Build of December 2026")[0].rstrip() + "\n"
reasons = collections.Counter(re.sub(r" ?\(.*", "", h["reason"])[:70] for h in held).most_common(8)
r += f"""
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

State at this build: {len(caps)} Revised Edition chapters, {len(subs)} subsidiary instruments under them, {len(acts)} Acts,
{len(sros)} statutory rules and orders; {ocr_n} texts read by OCR. {len(held)} texts held back
({"; ".join(f"{n} {k}" for k, n in reasons)}).
"""
open(rp2, "w", encoding="utf8", newline="\n").write(r)
print(len(caps), len(subs), len(acts), len(sros), len(held), ocr_n, newest)
