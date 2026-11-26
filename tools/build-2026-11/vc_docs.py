"""Refresh the docs in the saint-vincent-and-the-grenadines-law checkout (worktree must match main):
README "What is in it now" paragraph (in place), STRUCTURE.md, LICENSE, corpus.json, data/held.json, the build tools,
and the 2026-11 section of REPRODUCE.md.
python -I tools/vc_docs.py <repo>"""
import os, sys, re, json, shutil, subprocess, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
repo = sys.argv[1]
files = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", "main"], capture_output=True, text=True).stdout.split()
caps = sorted({f.split("/")[1] for f in files if f.startswith("laws/") and "/subsidiary/" not in f})
subs = sorted({"/".join(f.split("/")[:4]) for f in files if f.startswith("laws/") and "/subsidiary/" in f})
acts = sorted({"/".join(f.split("/")[:3]) for f in files if f.startswith("acts/")})
sros = sorted({"/".join(f.split("/")[:3]) for f in files if f.startswith("statutory-rules-and-orders/")})
held = json.load(open(os.path.join(ROOT, "leg", "held.json"), encoding="utf8"))
log = subprocess.run(["git", "-C", repo, "log", "--format=%(trailers:key=In-force,valueonly,separator=)", "main"],
                     capture_output=True, text=True).stdout.split()
newest = max(x for x in log if re.fullmatch(r"\d{4}-\d\d-\d\d", x))

capnames = ", ".join("Cap. " + c.split("-")[1] for c in caps)
para = (f"**What is in it now:** the Saint Vincent Constitution Order 1979 (S.I. 1979/916) as made, in three parts "
        f"(`constitution/`, `transitional/`, `order/`); {len(caps)} chapters of the Laws of Saint Vincent and the Grenadines, "
        f"Revised Edition 2009, under `laws/` ({capnames}), with {len(subs)} subsidiary instrument(s) printed under them; "
        f"{len(acts)} Acts as passed under `acts/` and {len(sros)} statutory rule(s) and order(s) under `statutory-rules-and-orders/`. "
        f"The newest version took effect on {newest}. [STRUCTURE.md](STRUCTURE.md) gives the layout and the dating rules; "
        f"[`data/held.json`](data/held.json) lists the {len(held)} texts found but not taken (mostly page scans without a text layer, which are not OCRed).")
rd = open(os.path.join(repo, "README.md"), encoding="utf8").read()
rd = re.sub(r"^\*\*What is in it now:\*\*.*$", lambda m: para, rd, count=1, flags=re.M)
rd = rd.replace(" Each part here has one version so far, the text as made in 1979.", "")
rd = rd.replace("The text is in English, as the Order was made. legislation.gov.uk has it only as a scanned PDF, so it was read by Tesseract OCR",
                "The text is in English. The Constitution Order is the text as made; legislation.gov.uk has it only as a scanned PDF, so it was read by Tesseract OCR")
rd = rd.replace("not proof-read word by word; small slips are possible, and the original governs.",
                "not proof-read word by word; small slips are possible, and the original governs. Everything else is the publisher's own PDF text layer; no OCR was run for it.")
open(os.path.join(repo, "README.md"), "w", encoding="utf8", newline="\n").write(rd)
for f in ("STRUCTURE.md", "LICENSE"):
    shutil.copy(os.path.join(ROOT, "docs", f), os.path.join(repo, f))
json.dump({"corpus": "vc/national/acts",
           "name": "Saint Vincent and the Grenadines: the Constitution Order 1979, chapters of the Revised Edition 2009, Acts and statutory rules and orders",
           "label": "Saint Vincent and the Grenadines", "language": "en",
           "folders": ["constitution", "transitional", "order", "laws", "acts", "statutory-rules-and-orders"]},
          open(os.path.join(repo, "corpus.json"), "w", encoding="utf8", newline="\n"), ensure_ascii=False, indent=2)
os.makedirs(os.path.join(repo, "data"), exist_ok=True)
json.dump([dict(source=u, title=t, reason=w) for u, t, w in held], open(os.path.join(repo, "data", "held.json"), "w", encoding="utf8", newline="\n"),
          ensure_ascii=False, indent=1)
os.makedirs(os.path.join(repo, "tools", "build-2026-11"), exist_ok=True)
for f in ("acquire.py", "acquire2.py", "acquire3.py", "acquire_pages.py", "vc_build.py", "vc_docs.py", "launch.py", "ship.py"):
    if os.path.exists(os.path.join(ROOT, "tools", f)):
        shutil.copy(os.path.join(ROOT, "tools", f), os.path.join(repo, "tools", "build-2026-11", f))
rp = os.path.join(repo, "REPRODUCE.md")
r = open(rp, encoding="utf8").read()
r = r.split("\n## Build of November 2026")[0].rstrip() + "\n"
r += f"""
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

State at this build: {len(caps)} Revised Edition chapters, {len(subs)} subsidiary instruments under them, {len(acts)} Acts,
{len(sros)} statutory rules and orders; {len(held)} texts held back ({", ".join(f"{n} {k}" for k, n in collections.Counter(re.sub(r" [(].*", "", w)[:60] for _, _, w in held).most_common(6))}).
"""
open(rp, "w", encoding="utf8", newline="\n").write(r)
print(len(caps), len(subs), len(acts), len(sros), len(held), newest)
