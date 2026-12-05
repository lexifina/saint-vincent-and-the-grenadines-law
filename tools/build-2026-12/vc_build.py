"""Append Saint Vincent and the Grenadines legislation to the saint-vincent-and-the-grenadines-law repository
as git fast-import commits on main.

python -I tools/vc_build.py <repo> [--dry]
Input: leg/fetched.json + leg/pdf/ (tools/acquire.py). Only PDFs with a publisher text layer are used; no OCR.
Layout: laws/cap-<n>-<slug>/ (Revised Laws 2009 chapters), acts/<year>/<number>-<slug>/ (Acts as passed),
statutory-rules-and-orders/<year>/<number>-<slug>/ (S.R.O.s as made); one file per section.
One commit per instrument, noon America/St_Vincent on its in-force day, with In-force and In-force-basis trailers.
Instruments whose Source trailer is already on main are skipped."""
import json, os, re, subprocess, sys, datetime, unicodedata, collections

ROOT = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
TODAY = datetime.date.today()
EDITION = datetime.date(2009, 1, 1)
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
HELD = []


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"^the\s+", "", s.strip())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:70].strip("-") or "untitled"


def numkey(n):
    m = re.match(r"(\d+)([A-Z]*)", n)
    return (int(m.group(1)), m.group(2))


def mkdate(dd, mm, yy):
    mm = mm.lower().rstrip(".")
    if mm not in MONTHS:   # the House of Assembly lists abbreviate: "Feb", "Sept", "Nov"
        full = [m for m in MONTHS if len(mm) >= 3 and m.startswith(mm[:3]) and (len(mm) <= 4 or m.startswith(mm))]
        if len(full) != 1:
            return None
        mm = full[0]
    try:
        return datetime.date(int(yy), MONTHS[mm], int(dd))
    except ValueError:
        return None


DAY = r"(\d{1,2})\s*(?:st|nd|rd|th)?\s*(?:day\s+)?(?:of\s+)?([A-Za-z]+)\.?,?\s+(\d{4})"


# ---------- House of Assembly yearly lists: Act number -> dates ----------
def acts_lists(idx):
    import pymupdf
    table = {}
    for url, r in idx.items():
        if r.get("kind") != "acts-list" or not r.get("file"):
            continue
        year = int(re.search(r"(\d{4})$", r["title"]).group(1))
        d = pymupdf.open(os.path.join(ROOT, r["file"]))
        t = re.sub(r"\s+", " ", " ".join(p.get_text() for p in d))
        rx = re.compile(r"(?:No\.?\s*)?(\d{1,3})\s+of\s+" + str(year) + r"\b")
        prev = 0
        for m in rx.finditer(t):
            chunk = t[prev:m.start()]
            prev = m.end()
            dates = []
            chunk = re.sub(r"\b(\d{1,2})\s*/\s*(\d{1,2})(?=\s*[./]\s*\d{1,2}\s*[./])", r"\2", chunk)  # "26/27. 06. 03": the later day
            chunk = re.sub(r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]{3,})\.?,?\s+(\d{2})\b(?!\d)",
                           lambda m: f"{m.group(1)} {m.group(2)} {('19' if int(m.group(3)) > 50 else '20') + m.group(3)}", chunk)
            for dm in re.finditer(DAY + r"|(\d{1,2})\s*[./]\s*(\d{1,2})\s*[./]\s*(\d{2,4})", chunk):
                g = dm.groups()
                if g[0]:
                    dd = mkdate(g[0], g[1], g[2])
                else:
                    y = int(g[5]); y = y + (1900 if y > 50 else 2000) if y < 100 else y
                    try:
                        dd = datetime.date(y, int(g[4]), int(g[3]))
                    except ValueError:
                        dd = None
                if dd and abs(dd.year - year) <= 2:
                    dates.append(dd)
            n = int(m.group(1))
            if n in table.get(year, {}) or not dates:
                continue
            table.setdefault(year, {})[n] = dict(dates=[x.isoformat() for x in dates], src=url)
    return table


def act_day(table, n, y):
    row = table.get(y, {}).get(n)
    if not row:
        return None, None
    ds = [datetime.date.fromisoformat(x) for x in row["dates"]]
    if len(ds) >= 5:
        return ds[4], f"day of proclamation in the House of Assembly's list of Acts of {y} ({row['src']})"
    if len(ds) >= 4:
        return ds[3], f"day of publication in the House of Assembly's list of Acts of {y} ({row['src']}); an Act comes into operation on publication unless it provides otherwise"
    return None, None


# ---------- text ----------
OCR_LABEL = "OCR of the scanned pages (Tesseract 5.4, eng, 300 dpi), not corrected"
GAZ = {}


def ocr_text(r):
    """The vcfleet OCR of a scanned PDF (ocr/<sha16>.txt, pages split by form feeds), or None."""
    o = os.path.join(ROOT, "ocr", r["sha256"][:16] + ".txt")
    if not os.path.exists(o):
        return None
    pages = open(o, encoding="utf-8").read().split("\f")
    words = re.findall(r"[A-Za-z]{2,}", " ".join(pages))
    if len(words) < 40 * len(pages) * 0.5:
        return None
    return pages


PROCL_RX = re.compile(r"(?i)\[\s*By\s+Proclamation\s*\]|(?:come|comes)\s+into\s+(?:operation|force)\s+on\s+(?:such\s+)?(?:a\s+)?"
                      r"(?:day|date)s?\s+(?:to\s+be\s+)?(?:as\s+)?(?:appointed\s+)?(?:by\s+)?(?:the\s+)?(?:Governor|Minister)")


def procl_day(short):
    """The day a Gazette-listed proclamation (an S.R.O.) appoints for this Act to come into operation, or None."""
    want = words_key(slug(short))
    for y, rows in GAZ.get("sro", {}).items():
        for n, g in rows.items():
            m = re.search(r"(?i)proclaim\w*\s+(?:the\s+)?(\d{1,2})\s*(?:st|nd|rd|th)?\s+day\s+of\s+([A-Za-z]+),?\s+((?:19|20)\d\d)\s+as\s+"
                          r"the\s+day\s+(?:on|in)\s+which\s+(?:the\s+)?(.+?)\s+(?:comes?|shall\s+come)\s+into\s+(?:operation|force)", g["title"])
            if m and words_key(slug(m.group(4))) == want:
                d = mkdate(m.group(1), m.group(2), m.group(3))
                if d:
                    return d, (f"day appointed by proclamation, S.R.O. No. {n} of {y}, as listed in the Gazette notice "
                               f"({g['gazette']})")
    return None


def words_key(folder_name):
    """The significant words of a folder name, for spotting one instrument under two spellings."""
    w = re.sub(r"^\d{3}-", "", folder_name).split("-")
    return frozenset(x for x in w if x not in ("and", "the", "of", "act", "no", "svg", "aml", "cft", "tf") and not x.isdigit()) or None


def title_of(text):
    """A title from the text itself: its short-title section ("may be cited as ..."), with marginal notes that the text
    layer or OCR wove into it ("Short title", "Citation and commencement") removed."""
    flat = re.sub(r"\s+", " ", text[:20000])
    flat = re.sub(r"\b(?:[Ss]hort [Tt]itle|Citation)(?: and(?: (?:commencement|application|duration))?)?\b[.]? ?", "", flat)
    c = re.search(r"(?:may be cited as|shall be cited as)\s+(?:the\s+)?[\"'“]?(.{6,150}?,?\s*(?:19|20)\d\d)\b", flat)
    if c and re.search(r"\.\s+\d\.|\bIn these\b|\bIn this\b|\(\d\)|\b[Ss]ection\b", c.group(1)):
        c = None
    if not c:
        c = re.search(r"(?:may be cited as|shall be cited as)\s+(?:the\s+)?[\"'“]?(.{6,160}?(?:Act|Regulations?|Order|Rules|Notice|By-?Laws|Code)(?:,?\s*(?:19|20)\d\d)?)", flat)
    if not c:
        return None
    t = re.sub(r"\s+", " ", c.group(1)).strip(" ,.\"'”")
    t = re.sub(r"(?i)\s*[—–-]?\s*\b(?:Short title|Citation)(?: and(?: (?:commencement|application|duration))?)?\b ?", "", t).strip()
    t = re.sub(r"\s+,\s+(?=[A-Z])", " ", t).strip(" —–-")   # "Money , Laundering"; a trailing dash
    t = re.sub(r"(?<=[a-z])\](?=\s)", "l", t)                  # OCR "Virtua]" for "Virtual"
    t = re.sub(r"\s+[—–-]\s+(?=Act\b|\()", " ", t)     # a stray dash (a removed marginal note's) before "Act" or "("
    # OCR splits inside a word ("Bene fits", "Regula tions"): join two pieces when the joined word occurs in the text
    words = set(re.findall(r"[A-Za-z]{4,}", flat))
    t = re.sub(r"\b([A-Za-z]{2,})\s([a-z]{2,})\b", lambda m: m.group(1) + m.group(2)
               if (m.group(1) + m.group(2)) in words and not (m.group(1) in words and m.group(2) in words) else m.group(0), t)
    t = re.sub(r" commencement(?= )", "", t)
    no = re.search(r"\b(?:ACT|Act)\s*(?:NO|No)\.?\s*(\d{1,3})\s+(?:OF|of|0F)\s+((?:19|20)\d\d)", text[:40000])
    sro = re.search(r"(?i)S\.?\s?R\.?\s?(?:&|and)\s?O\.?\s*(?:No\.?\s*)?(\d{1,3})\s+of\s+((?:19|20)\d\d)", text[:3000])
    if no and re.search(r"\bAct\b", t):
        t += f" (Act No. {no.group(1)} of {no.group(2)})"
    elif sro and not re.search(r"\bAct\b", t):
        t += f" (S.R.O. No. {sro.group(1)} of {sro.group(2)})"
    return t


def page_lines(fn, pages_text=None):
    import pymupdf
    if pages_text is None:
        pages_text = [p.get_text() for p in pymupdf.open(fn)]
    pages = [[ln.rstrip() for ln in p.replace("\r", "").replace("\u00a0", " ").split("\n")] for p in pages_text]
    # running headers/footers: short lines repeated on many pages
    cnt = collections.Counter(s.strip() for pg in pages for s in set(pg[:4] + pg[-3:]) if s.strip())
    run = {s for s, c in cnt.items() if c >= max(3, 0.4 * len(pages)) and len(s) < 120}
    out = []
    for pg in pages:
        keep = [ln for ln in pg if ln.strip() not in run and not re.fullmatch(r"\s*\d{1,4}\s*", ln)]
        out.append("\n".join(keep))
    t = "\n".join(out)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip() + "\n", len(pages_text)


SEC = re.compile(r"^(\d{1,3}[A-Z]{0,2})\.[ \t]{2,}(?=\S)", re.M)          # Revised Laws body: "12.   Heading"
SEC2 = re.compile(r"^(\d{1,3}[A-Z]{0,2})\.[ \t]*(?=[(A-Z\"'“])", re.M)  # as-passed Acts: "12. (1) The ..."
SCHED = re.compile(r"^\s*(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|ELEVENTH|TWELFTH)\s+)?SCHEDULE(?:\s+[0-9IVX]+[A-Z]?)?\s*$", re.M | re.I)


def run_of(ms):
    starts = [i for i, m in enumerate(ms) if m.group(1) == "1"][:40]  # bound the work on long texts
    best = []
    for s in starts:
        seq, last = [ms[s]], numkey("1")
        for m in ms[s + 1:]:
            k = numkey(m.group(1))
            if k > last and k[0] <= last[0] + 3:
                seq.append(m); last = k
        if len(seq) > len(best) or (len(seq) == len(best) and seq[-1].start() - seq[0].start() > best[-1].start() - best[0].start()):
            best = seq
    return best


def split_sections(text):
    seq = run_of(list(SEC.finditer(text)))
    if len(seq) < 2:
        cands = list(SEC2.finditer(text))
        seq = run_of(cands)
        # prefer the body over the arrangement of sections: the later run starting at "1."
        ones = [i for i, m in enumerate(cands) if m.group(1) == "1"]
        if len(ones) > 1:
            alt = run_of(cands[ones[-1]:])
            if len(alt) >= 0.6 * len(seq):
                seq = alt
    if len(seq) < 2:
        return None
    files = []
    head = text[:seq[0].start()].strip()
    if head:
        files.append(("front-matter.md", head))
    sub = re.search(r"^\s*SUBSIDIARY LEGISLATION\s*$", text[seq[-1].start():], re.M)
    end_body = seq[-1].start() + sub.start() if sub else len(text)
    sm = [m for m in SCHED.finditer(text) if seq[-1].start() < m.start() < end_body]
    if sm:
        end_body_s = sm[0].start()
    else:
        end_body_s = end_body
    seen = set()
    for i, m in enumerate(seq):
        e = seq[i + 1].start() if i + 1 < len(seq) else end_body_s
        n = m.group(1)
        name = f"section-{int(re.match(r'[0-9]+', n).group()):03d}{re.sub(r'^[0-9]+', '', n).lower()}.md"
        if name in seen:
            return None
        seen.add(name)
        files.append((name, text[m.start():e].strip()))
    for j, s in enumerate(sm):
        e = sm[j + 1].start() if j + 1 < len(sm) else end_body
        files.append((f"schedule-{j + 1:02d}.md", text[s.start():e].strip()))
    if sub:
        files.append(("subsidiary-legislation.md", text[end_body:].strip()))
    return files


AMEND = re.compile(r"(Act\s+No\.?\s*(\d{1,3})\s+of\s+((?:19|20)\d\d)|SRO\s+(\d{1,3})\s+of\s+((?:19|20)\d\d))")


def done_sources(repo):
    r = subprocess.run(["git", "-C", repo, "log", "--format=%(trailers:key=Source,valueonly,separator=%x0A)", "main"],
                       capture_output=True, text=True, encoding="utf-8")
    return {x.strip() for x in r.stdout.split("\n") if x.strip()}


SUBS = []
NUMS = {}
MAIN_DIRS = set()


def clean_title(t):
    t = re.sub(r"^Cap\.?\s*\d+[A-Z]?\s+", "", t)
    t = re.sub(r"\s*\((?:Chapter|Cap\.)[^)]*\)\.?\s*$", "", t).rstrip(".")
    t = re.sub(r"\s*\((?:S\.?\s?R\.?\s?O\.?|Act|No\.)[^)]*\)\.?", "", t)
    t = re.sub(r",?\s*(?:Chapter|Cap\.?)\s*(?:No\.?\s*)?\d+[A-Z]?\b.*$", "", t)
    t = re.sub(r",?\s*No\.?\s*\d+\s*(?:of\s*(?:(?:19|20)\d\d)?)?\.?\s*$", "", t)
    t = re.sub(r",?\s*Cap\.?\s*\d+[A-Z]?\b.*$", "", t)
    t = re.sub(r"\s*\((?:Act|S\.?R\.?O)[^)]*\)\s*$", "", t)
    t = re.sub(r"\s*\((?:Act|S\.?R\.?O)[^)]*\)\s*$", "", t)
    return t.strip().rstrip(",").strip()


def plan_subs(caps, rows):
    for s in SUBS:
        head = "\n".join(t for _, t in s["files"])[:5000]
        parent = caps.get(s["cap"], {}).get("row", {}).get("folder") or next(
            (f for f in MAIN_DIRS if f.startswith(f"laws/cap-{s['cap']}-") and f.count("/") == 1), None)
        if "2009" not in head + s["title"]:
            HELD.append((s["src"], s["title"], f"subsidiary legislation under Cap. {s['cap'].upper()}: the text does not show "
                                               "that it is the 2009 Revised Edition (1990 chapter numbers differ)")); continue
        if not parent:
            HELD.append((s["src"], s["title"], f"subsidiary legislation under Cap. {s['cap'].upper()}, a chapter not yet in the record")); continue
        base = parent
        folder = f"{base}/subsidiary/{slug(re.sub(r',?\s*(?:19|20)\d\d$', '', s['name']))}"
        y = re.search(r"((?:19|20)\d\d)\s*$", clean_title(s["title"]))
        d, basis = EDITION, "1 January 2009: printed under its chapter in the Revised Edition 2009, which states the laws in operation on that day"
        if y and int(y.group(1)) >= 2009:
            txt = "\n".join(t for _, t in s["files"])
            c = re.search(r"(?:come|comes|came)\s+into\s+(?:operation|force)\s+on\s+(?:the\s+)?" + DAY, txt[:30000], re.I)
            c = mkdate(*c.groups()) if c else None
            mde = re.search(r"MADE\s+(?:by.{0,200}?)?(?:this\s+)?" + DAY, txt, re.I | re.S)
            mde = mkdate(*mde.groups()[-3:]) if mde else None
            if c and c.year >= 2009:
                d, basis = c, "commencement day stated in the text"
            elif mde and mde.year >= 2009:
                d, basis = mde, "day the instrument was made, as printed in it (no commencement day found)"
            else:
                HELD.append((s["src"], s["title"], "made in or after 2009 and no day found in the text")); continue
        rows.append(dict(date=d, folder=folder, files=s["files"], author="Laws of Saint Vincent and the Grenadines, Revised Edition 2009",
                         email="revised-edition-2009@gov.vc.invalid", kind="revised",
                         subject=f"{s['name']} (under Cap. {s['cap'].upper()}): Revised Edition 2009 text",
                         lines=[f"{s['name']}, subsidiary legislation under Chapter {s['cap'].upper()} of the Laws of Saint Vincent and the "
                                f"Grenadines, Revised Edition 2009, as published by {s['source_name']}, {s['npages']} pages.",
                                "The text is the PDF's own text layer; running heads and page numbers are removed.",
                                ("One file: no numbering was found to split on." if s["whole"] else
                                 f"{len(s['files'])} files: the front matter, one per regulation or rule, and schedules.")],
                         trailers=[("In-force", d.isoformat()), ("In-force-basis", basis), ("Text-source", "PDF text layer"),
                                   ("Source", s["src"]), ("Source-sha256", s["sha"])] + ([("Source-page", s["page"])] if s["page"] else [])))


def plan(have, idx, table):
    rows, caps = [], {}
    for url, r in idx.items():
        if r.get("kind") in ("acts-list", "gazette"):
            continue
        src = r["url"].split("?")[0] if "wipolex-res" in r["url"] else r["url"]
        title = re.sub(r"\s+", " ", r["title"]).strip()
        title = re.sub(r"\s*\([\d.]+\s*[kKM]B\)\s*$", "", title)
        title = re.sub(r"\bno\.\s*(?=\d)", "No. ", title)
        title = re.sub(r",\s*(No\. \d{1,3} of (?:19|20)\d\d)\.?(?=\s|$)", r" (\1)", title)
        title = re.sub(r"\s*\|\s*(No\. ?\d{1,3})\.? of ((?:19|20)\d\d)\W*$", r" (\1 of \2)", title)  # NTRC: "... | No. 16 of 2002**"
        if src in have or url in have:
            continue
        if re.search(r"(?i)/vct_res\d+\.pdf|quest\d*_svg|mesicic\d_(?:svg|vct)_(?:rep|resp|inf|draft)|_natl_econ|_soc_med_id_pol|_man_guid", src):
            HELD.append((src, title, "not a law: a country report or questionnaire answer filed with the OAS")); continue
        if r.get("source") in ("www.eccb-centralbank.org", "eccb-centralbank.org") and "Cap" not in title:
            HELD.append((src, title, "a copy, posted by the Eastern Caribbean Central Bank, of a text taken from the Financial "
                                     "Intelligence Unit (svgfiu.com)")); continue
        if r.get("status") != 200 or not r.get("file"):
            HELD.append((src, title, f"not fetched (HTTP {r.get('status')})")); continue
        pages = max(1, r.get("pages") or 1)
        ocr = None
        if (r.get("chars") or 0) < 300 * pages:
            ocr = ocr_text(r)
            if ocr is None:
                HELD.append((src, title, f"no usable text layer ({r.get('pages')} pages, {r.get('chars')} characters): page scans, OCR not yet done or unreadable")); continue
        text, npages = page_lines(os.path.join(ROOT, r["file"]), ocr)
        if r.get("title_from_text") or r.get("source") in ("nissvg.org", "fsasvg.com") or re.fullmatch(r"(?i)\s*(download|click here|view|read more|pdf|here|open)?\s*", title or ""):
            orig = title
            title = title_of(text) or title
            fn_no = re.search(r"(?i)\bAct[ _]+(?:No[._ ]*)?(\d{1,3})[ _]+of[ _]+((?:19|20)\d\d)\b", orig)
            if fn_no and title != orig and "(Act No." not in title:   # the publisher's file name gives the number
                title = re.sub(r"\s*\(Act No\. \d+ of \d{4}\)$", "", title) + f" (Act No. {fn_no.group(1)} of {fn_no.group(2)})"
        head = text[:6000]
        if re.search(r"^\s*[A-Z][A-Z ,()&'-]+ BILL,? (?:19|20)\d\d\s*$", head[:1500], re.M):
            HELD.append((src, title, "the PDF is the Bill as printed (Act number left blank), not the Act")); continue
        born = "word" in (r.get("producer") or "").lower()
        tsrc = (OCR_LABEL if ocr else "PDF text layer (born-digital, Word-generated)" if born else
                "PDF text layer supplied by the publisher (the PDF is not Word-generated; the layer may be OCR over page scans; not checked)")
        cm = re.search(r"^\s*CHAPTER\s+(\d{1,3}[A-Z]?)\s*\n\s*(.+?)\s*$", head, re.M)
        files = split_sections(text)
        whole = files is None
        if whole:
            files = [("text.md", text)]
        source_name = ("WIPO Lex (text supplied by the Government of Saint Vincent and the Grenadines)" if r["source"].startswith("WIPO")
                       else {"ird.gov.vc": "Inland Revenue Department, Saint Vincent and the Grenadines (ird.gov.vc)",
                             "svgfiu.com": "Financial Intelligence Unit, Saint Vincent and the Grenadines (svgfiu.com)",
                             "faolex.fao.org": "FAOLEX, the FAO database of national legislation (a copy of the official text)",
                             "eccb-centralbank.org": "the Eastern Caribbean Central Bank (a copy of the official text)",
                             "www.eccb-centralbank.org": "the Eastern Caribbean Central Bank (a copy of the official text)",
                             "fsasvg.com": "the Financial Services Authority, Saint Vincent and the Grenadines (fsasvg.com)",
                             "nissvg.org": "the National Insurance Services, Saint Vincent and the Grenadines (nissvg.org)",
                             "www.ntrc.vc": "the National Telecommunications Regulatory Commission, Saint Vincent and the Grenadines (ntrc.vc)",
                             "www.ecsrc.com": "the Eastern Caribbean Securities Regulatory Commission (a copy of the official text)",
                             "www.svgfiu.com": "Financial Intelligence Unit, Saint Vincent and the Grenadines (svgfiu.com)",
                             "legal.gov.vc": "the Ministry of Legal Affairs, Saint Vincent and the Grenadines (legal.gov.vc)"}
                       .get(r["source"], f"the Government of Saint Vincent and the Grenadines ({r['source']})"))
        if r["source"] == "faolex.fao.org":
            page = r.get("record")
        page = r["source"].split(" ", 2)[2] if r["source"].startswith("WIPO Lex ") else None
        if r.get("ia"):
            ts = r["ia_ts"]
            source_name += f", as captured by the Internet Archive on {ts[:4]}-{ts[4:6]}-{ts[6:8]}"
            page = r["ia"]
        if re.search(r"(?i)\bconstitution\b", title) and re.search(r"(?i)constitution order|THE CONSTITUTION OF", head[:3000]) \
                and not re.search(r"(?i)amendment", title):
            HELD.append((src, title, "a copy of the Constitution, which is already in the record (constitution/)")); continue
        if cm and re.search(r"(?i)REVISED\s+EDITION\s+(?:19\d\d|1[0-9 ]{3})\b", head[:3000]) and not re.search(r"Issue\s*\d+/2009", head):
            HELD.append((src, title, f"Cap. {cm.group(1)} of an earlier Revised Edition (the text says so), not the 2009 edition; "
                                     "its chapter number is not a 2009 chapter number")); continue
        if cm and re.search(r"(?i)Revised|Act\s+No\.|ARRANGEMENT", head):
            cap = cm.group(1)
            name = re.sub(r",?\s*(?:19|20)\d\d$", "", clean_title(title)).strip()
            if name.isupper():
                name = re.sub(r"[A-Za-z]+", lambda w: w.group(0) if w.group(0) in ("and", "of", "the", "for", "in") else w.group(0).capitalize(), name.lower())
            name = re.sub(r"(\w)- (\w)", r"\1\2", name).strip(" -")
            if not name or r.get("title_from_text") or re.fullmatch(r"(?i)acts?|cap|download|view|here|act no\.?.*", name):
                own = cm.group(2)
                nxt = re.search(r"^\s*CHAPTER\s+" + re.escape(cap) + r"\s*\n\s*.+?\s*\n\s*(.+?)\s*$", head, re.M)
                if re.search(r"(?i)[(]$|\band$|\bof$", own.strip()) and nxt:   # a heading broken over two lines
                    own = own.strip() + " " + nxt.group(1)
                if re.match(r"(?i)act\s+no", own):   # Revised Edition cover: the title stands above "CHAPTER N"
                    above = re.search(r"(?m)^\s*([A-Z][A-Z0-9 ,()&'’-]{5,}?)\s*\n\s*CHAPTER\s+" + re.escape(cap) + r"\s*$", head)
                    own = above.group(1) if above else own
                name = re.sub(r"\s+", " ", own).strip().title().replace("And ", "and ").replace("Of ", "of ").replace("The ", "the ")
                name = name[0].upper() + name[1:]
            if re.search(r"Regulations?|Order|Rules\b", name) and not re.search(r"\bAct\b", name):
                capname = re.sub(r"[A-Za-z]+", lambda w: w.group(0).capitalize(), re.sub(r"\s+", " ", cm.group(2)).lower())
                SUBS.append(dict(cap=cap.lower(), name=name, capname=capname, files=files, whole=whole, src=src, sha=r["sha256"], page=page,
                                 npages=npages, source_name=source_name, title=title))
                continue
            amends = [(int(a[1] or a[3]), int(a[2] or a[4]), "act" if a[1] else "sro") for a in AMEND.findall(head[:4000])]
            last = max(amends, key=lambda x: (x[1], x[2] == "act")) if amends else None
            if (last is None or last[1] <= 1990) and "2009" not in head[:5000] + title:
                HELD.append((src, title, f"Cap. {cap}: a chapter text whose edition (1990 or 2009) cannot be told from it")); continue
            d, basis = EDITION, ("1 January 2009: the Revised Edition 2009 states the laws in operation on that day; "
                                 "the chapter lists its amending laws, and its text is the revised text")
            if last and last[1] >= 2009:
                dd, bb = act_day(table, last[0], last[1]) if last[2] == "act" else (None, None)
                if dd and dd > EDITION:
                    d, basis = dd, f"the text is as amended by the last law it lists, Act No. {last[0]} of {last[1]}; {bb}"
                elif last[1] > 2009:
                    HELD.append((src, title, f"Cap. {cap}: consolidated to {('Act No.' if last[2] == 'act' else 'SRO')} {last[0]} of {last[1]}, whose day is not in the House of Assembly lists")); continue
            folder = f"laws/cap-{cap.lower()}-{slug(re.sub(r',?\s*(?:19|20)\d\d$', '', name))}"
            if any(f.startswith(f"laws/cap-{cap.lower()}-") and f.count("/") == 1 for f in MAIN_DIRS):
                HELD.append((src, title, f"another copy of Cap. {cap} is already in the record")); continue
            if cap.lower() in caps:
                # two copies of one chapter: keep the longer
                if len(text) <= caps[cap.lower()]["len"]:
                    HELD.append((src, title, f"duplicate copy of Cap. {cap} (a longer copy is used)")); continue
                old = caps[cap.lower()]
                HELD.append((old["src"], old["title"], f"duplicate copy of Cap. {cap} (a longer copy is used)"))
                rows.remove(old["row"])
            enacted = re.search(r"\[Date of commencement:\s*" + DAY, head)
            tr = [("In-force", d.isoformat()), ("In-force-basis", basis)]
            if enacted:
                e = mkdate(*enacted.groups())
                if e:
                    tr.append(("Commenced", e.isoformat()))
            tr += [("Text-source", tsrc), ("Source", src),
                   ("Source-sha256", r["sha256"])] + ([("Source-page", page)] if page else [])
            row = dict(date=d, folder=folder, files=files, author="Laws of Saint Vincent and the Grenadines, Revised Edition 2009",
                       email="revised-edition-2009@gov.vc.invalid", kind="revised",
                       subject=f"Cap. {cap} {name}: Revised Edition 2009 text" + (f" as amended to Act No. {last[0]} of {last[1]}" if last and d != EDITION else ""),
                       lines=[f"Chapter {cap} of the Laws of Saint Vincent and the Grenadines, Revised Edition 2009, {name}, as published by "
                              f"{source_name}, {npages} pages.",
                              "The text is the PDF's own text layer; running heads and page numbers are removed.",
                              ("One file: no section numbering was found to split on." if whole else
                               f"{len(files)} files: the front matter (amending laws and arrangement), one per section, schedules"
                               " and the chapter's subsidiary legislation in one file.")],
                       trailers=tr)
            caps[cap.lower()] = dict(len=len(text), row=row, src=src, title=title)
            rows.append(row)
            continue
        # an Act or an S.R.O. as passed / made
        ms_ = list(re.finditer(r"\b(?:Act|ACT)\s*(?:No\.?|NO\.?)\s*(\d{1,3})\s+(?:of|OF)\s+((?:19|20)\d\d)", title + "\n" + head[:3000]))
        ty = re.search(r"\b((?:19|20)\d\d)\b", title)
        m = next((x for x in ms_ if ty and x.group(2) == ty.group(1)), None) or (None if ty else (ms_[0] if ms_ else None))
        sm_ = re.search(r"\b(?:S\.\s?R\.\s?(?:&|and)\s?O\.|SRO|S\.R\.O\.)\s*(?:No\.?\s*)?(\d{1,3})\s+of\s+((?:19|20)\d\d)", title + "\n" + head[:3000], re.I)
        is_sro = bool(re.search(r"Regulations?|Order|Rules|Code\b|By-?Laws|Notice|Proclamation", title) or
                      re.search(r"(?i)statutory\s+rules\s+(?:and|&)\s+orders", head[:2000])) and not re.search(r"\bAct\b", title)
        own_no = re.search(r"(?i)STATUTORY\s+RULES\s+(?:AND|&)\s+ORDERS[,\s]+((?:19|20)\d\d)[,\s]+No\.?\s*(\d{1,3})\b", head[:3000])
        if is_sro and own_no:   # the S.R.O.'s own heading ("STATUTORY RULES AND ORDERS 2008 No. 10")
            n, y = int(own_no.group(2)), int(own_no.group(1))
        elif is_sro and sm_:
            n, y = int(sm_.group(1)), int(sm_.group(2))
        elif not is_sro and m:
            n, y = int(m.group(1)), int(m.group(2))
        elif re.search(r"\((?:Act |S\.R\.O\. )?No\.?\s*(\d{1,3})\s+of\s+((?:19|20)\d\d)\)", title):
            g = re.search(r"\((?:Act |S\.R\.O\. )?No\.?\s*(\d{1,3})\s+of\s+((?:19|20)\d\d)\)", title)
            n, y = int(g.group(1)), int(g.group(2))
        elif is_sro and re.search(r"(?i)^statutory rules and orders?\s*(?:no\.?\s*)?(\d{1,3})\b", title) and \
                re.search(r"^\s*((?:19|20)\d\d)\s+NO\.\s*(\d{1,3})\s*$", head[:800], re.M):
            g = re.search(r"^\s*((?:19|20)\d\d)\s+NO\.\s*(\d{1,3})\s*$", head[:800], re.M); n, y = int(g.group(2)), int(g.group(1))
        elif not is_sro and ty and re.search(r"\((?:Act )?No\.?\s*(\d{1,3})\)", title):
            n, y = int(re.search(r"\((?:Act )?No\.?\s*(\d{1,3})\)", title).group(1)), int(ty.group(1))
        elif ty and re.search(r"\bAct No\.?\s*(\d{1,3}) of ((?:19|20)\d\d)", title):
            g = re.search(r"\bAct No\.?\s*(\d{1,3}) of ((?:19|20)\d\d)", title); n, y = int(g.group(1)), int(g.group(2))
        elif is_sro and re.search(r"(?i)^statutory rules and orders?\s*(?:no\.?\s*)?(\d{1,3})\b", title) and \
                re.search(r"^\s*((?:19|20)\d\d)\s+NO\.\s*(\d{1,3})\s*$", head[:800], re.M):
            g = re.search(r"^\s*((?:19|20)\d\d)\s+NO\.\s*(\d{1,3})\s*$", head[:800], re.M); n, y = int(g.group(2)), int(g.group(1))
        elif is_sro and re.search(r"((?:19|20)\d\d)\s*$", title):
            n, y = None, int(re.search(r"((?:19|20)\d\d)\s*$", title).group(1))
        elif not is_sro and re.search(r"(?m)^\s*(?:ACT|Act)\s*(?:NO|No)\.?\s*(\d{1,3})\s+(?:OF|of|0F|Of)\s+((?:19|20)\d\d)\s*$", text[:40000]):
            # the Act's own heading line ("ACT NO. 5 OF 2015"), after its arrangement of sections
            g = re.search(r"(?m)^\s*(?:ACT|Act)\s*(?:NO|No)\.?\s*(\d{1,3})\s+(?:OF|of|0F|Of)\s+((?:19|20)\d\d)\s*$", text[:40000])
            if ty and g.group(2) != ty.group(1):
                HELD.append((src, title, f"the Act number in the text (No. {g.group(1)} of {g.group(2)}) is not of the title's year")); continue
            n, y = int(g.group(1)), int(g.group(2))
        else:
            HELD.append((src, title, "no Act or S.R.O. number found in the title or the text")); continue
        short = re.sub(r"\s*\((?:Act No|S\.\s?R\.\s?O|SRO|No\.|Cap\.|as amended|Revised Edition)[^)]*\)?.*$", "", title).strip().rstrip(".,")
        short = clean_title(short) or short
        if re.match(r"(?i)statutory rules", short):
            own = re.search(r"^\s*([A-Z][A-Z0-9 ()&,.'’-]{8,}?(?:REGULATIONS|ORDER|RULES|NOTICE|PROCLAMATION|BY-LAWS)[ ,]*(?:19|20)\d\d)\s*$",
                            head[:4000], re.M)
            cited = re.search(r"may be cited as (?:the\s+)?(.{8,160}?(?:19|20)\d\d)", re.sub(r"\s+", " ", head[:6000]))
            if cited:
                short = cited.group(1).strip()
            elif own:
                short = re.sub(r"[A-Za-z]+", lambda w: w.group(0) if w.group(0) in ("and", "of", "the", "for", "in", "no")
                               else w.group(0).capitalize(), re.sub(r"\s+", " ", own.group(1)).lower()).replace("(no.", "(No.")
            else:
                short = re.sub(r"(?i)^statutory rules and orders?\s*(?:no\.?\s*)?\d+(?:\s+of\s+\d{4})?[,\s]*", "", short) or short
        short = re.sub(r"(?i)^No\.?\s*\d{1,3}\s+", "", short).strip()
        gz_title = (GAZ.get("sro" if is_sro else "act", {}).get(str(y), {}).get(str(n)) or {}).get("title") if n else None
        if gz_title and (re.match(r"(?i)statutory rules|(?:the\s+)?(?:proclamation|order|regulations?)$", short) or len(short) < 8):
            short = gz_title  # the Gazette notice's own title for this number
        d, basis = (None, None)
        upto = re.search(r"as amended (?:up )?to (?:Act No\.?\s*)?(\d{1,3}) of ((?:19|20)\d\d)", title, re.I) or \
            re.search(r"as amended by Act No\.?\s*(\d{1,3}) of ((?:19|20)\d\d)\)?\s*$", title, re.I)
        consolidated = None
        if upto and not is_sro:
            un, uy = int(upto.group(1)), int(upto.group(2))
            d, bb = act_day(table, un, uy)
            if d is None:
                HELD.append((src, title, f"consolidated to Act No. {un} of {uy}, whose day is not in the House of Assembly lists")); continue
            basis = f"the text is as amended up to Act No. {un} of {uy}; {bb}"
            consolidated = (un, uy)
        by_procl = not is_sro and bool(PROCL_RX.search(text[:40000]))
        if not is_sro and d is None:
            d, basis = act_day(table, n, y)
            if d is not None and by_procl and basis.startswith("day of publication"):
                d, basis = None, None   # commenced by proclamation: the day of publication is not its day
        if not is_sro and d is None and by_procl:
            pd = procl_day(short)
            if pd:
                d, basis = pd
        if not is_sro and d is None and n and GAZ.get("act", {}).get(str(y), {}).get(str(n)):
            g = GAZ["act"][str(y)][str(n)]
            if not by_procl:
                d = datetime.date.fromisoformat(g["published"])
                basis = (f"day of publication in the Gazette ({g['gazette']}: the notice lists Act No. {n} of {y} as published in that issue); "
                         "an Act comes into operation on publication unless it provides otherwise")
        if d is None:
            c = re.search(r"(?:come|comes|came)\s+into\s+(?:operation|force)\s+on\s+(?:the\s+)?" + DAY, text[:30000], re.I)
            c = mkdate(*c.groups()) if c else None
            if c and abs(c.year - y) <= 2:
                d, basis = c, "commencement day stated in the text"
        if d is None:
            cm2 = re.search(r"\[\s*Date of commencement:?\s*" + DAY, text[:20000], re.I)
            cm2 = mkdate(*cm2.groups()) if cm2 else None
            if cm2 and abs(cm2.year - y) <= 3:
                d, basis = cm2, "date of commencement printed under the title"
        if d is None:
            gz = re.search(r"\(\s*Gazetted\s+" + DAY, text[:8000], re.I)
            gz = mkdate(*gz.groups()) if gz else None
            if gz and abs(gz.year - y) <= 1:
                d, basis = gz, "day of publication in the Gazette printed at the head of the text (in operation on publication unless it provides otherwise)"
        if d is None:
            br = re.search(r"\[\s*" + DAY + r"\.?\s*\]", text[:8000])
            br = mkdate(*br.groups()) if br else None
            if br and abs(br.year - y) <= 1:
                d, basis = br, "date printed in brackets under the long title (the day of commencement or publication the Act records)"
        if d is None:
            mde = re.search(r"MADE\s+(?:by.{0,200}?)?(?:this\s+)?" + DAY, text, re.I | re.S)
            mde = mkdate(*mde.groups()[-3:]) if mde else None
            if mde and abs(mde.year - y) <= 1:
                d, basis = mde, "day the instrument was made, as printed in it (no commencement or publication day found)"
        if d is None and is_sro and n and GAZ.get("sro", {}).get(str(y), {}).get(str(n)):
            g = GAZ["sro"][str(y)][str(n)]
            d = datetime.date.fromisoformat(g["published"])
            basis = (f"day of publication in the Gazette ({g['gazette']}: the notice lists S.R.O. No. {n} of {y} as published in that issue); "
                     "no commencement or making day found in the text")
        if d is None or d > TODAY:
            HELD.append((src, title, "no in-force day found" if d is None else f"in force {d} after the build day")); continue
        kind = "sro" if is_sro else "act"
        folder = ((f"statutory-rules-and-orders/{y}/" + (f"{n:03d}-" if n else "") + slug(short)) if is_sro
                  else f"acts/{y}/{n:03d}-{slug(short)}")
        # the same instrument under another title spelling or without its number: same year, same words
        key = words_key(folder.rsplit("/", 1)[1])
        twin = next((f for f in list(MAIN_DIRS) + [x["folder"] for x in rows]
                     if f.count("/") == 2 and f.rsplit("/", 1)[0] == folder.rsplit("/", 1)[0] and words_key(f.rsplit("/", 1)[1]) == key), None)
        if (folder in MAIN_DIRS or any(x["folder"] == folder for x in rows)) and not consolidated:
            HELD.append((src, title, f"another copy of this instrument is already in the record ({folder})")); continue
        if twin and twin != folder and (not n or not re.match(r"\d{3}-", twin.rsplit("/", 1)[1])):
            HELD.append((src, title, f"another copy of this instrument is already taken ({twin})")); continue
        if n and not consolidated:
            prefix = folder.rsplit("/", 1)[0] + f"/{n:03d}-"
            if any(f.startswith(prefix) for f in MAIN_DIRS):
                HELD.append((src, title, "another copy of this instrument is already in the record")); continue
            if prefix in NUMS:
                other = NUMS[prefix]
                if len(text) <= other["len"]:
                    HELD.append((src, title, "another copy of this instrument is used (a longer one)")); continue
                rows.remove(other["row"]); HELD.append((other["src"], other["title"], "another copy of this instrument is used (a longer one)"))
        rows.append(dict(date=d, folder=folder, files=files,
                         author=((f"S.R.O. {n} of {y}" if n else short) if is_sro else
                                 ("Ordinance No." if "Ordinance" in title and not consolidated else "Act No.") +
                                 f" {consolidated[0] if consolidated else n} of {consolidated[1] if consolidated else y}"),
                         email=(f"act-{consolidated[1]}-{consolidated[0]}@gov.vc.invalid" if consolidated else
                                f"{kind}-{y}-{n}@gov.vc.invalid" if n else f"{slug(short)[:50]}@gov.vc.invalid"), kind="enactment",
                         subject=(f"{short}: as amended up to Act No. {consolidated[0]} of {consolidated[1]}, in force {d.isoformat()}"
                                  if consolidated else f"{short}: as {'made' if is_sro else 'passed'}, in force {d.isoformat()}"),
                         replace=bool(consolidated),
                         lines=[f"{title}, as published by {source_name}, {npages} pages.",
                                "The text is the PDF's own text layer; running heads and page numbers are removed.",
                                ("One file: no section numbering was found to split on." if whole else
                                 f"{len(files)} files: the front matter, one per section and each schedule.")],
                         trailers=[("In-force", d.isoformat()), ("In-force-basis", basis), ("Text-source", tsrc),
                                   ("Source", src), ("Source-sha256", r["sha256"])] + ([("Source-page", page)] if page else [])))
        if n and not consolidated:
            NUMS[folder.rsplit("/", 1)[0] + f"/{n:03d}-"] = dict(len=len(text), row=rows[-1], src=src, title=title)
    plan_subs(caps, rows)
    return rows


def git_when(d, seq):
    t = int(datetime.datetime(d.year, d.month, d.day, 16, 0, tzinfo=datetime.timezone.utc).timestamp())
    if t < 0:
        t = 16 * 3600 + seq
    return f"{t} -0400"


def main():
    repo = sys.argv[1]
    idx = json.load(open(os.path.join(ROOT, "leg", "fetched.json"), encoding="utf-8"))
    import glob
    # live copies first, so an Internet Archive capture of the same address (or of a twin) never shadows them
    for iap in sorted(glob.glob(os.path.join(ROOT, "leg", "fetched-*.json")), key=lambda p: p.endswith("fetched-ia.json")):
        for k, v in json.load(open(iap, encoding="utf-8")).items():
            idx.setdefault(v["url"], v)
    table = acts_lists(idx)
    gp = os.path.join(ROOT, "leg", "gazette_index.json")
    if os.path.exists(gp):
        GAZ.update(json.load(open(gp, encoding="utf-8")))
    json.dump(table, open(os.path.join(ROOT, "leg", "acts_lists.json"), "w", encoding="utf-8"), indent=0)
    MAIN_DIRS.update(subprocess.run(["git", "-C", repo, "ls-tree", "-r", "-d", "--name-only", "main"],
                                    capture_output=True, text=True).stdout.split())
    rows = plan(done_sources(repo), idx, table)
    for r in rows:
        if ("Text-source", OCR_LABEL) in r["trailers"]:
            r["lines"] = [("The PDF is page scans with no text layer; the text was read by Tesseract OCR (software, not a "
                           "language model) and is not proof-read; running heads and page numbers are removed, and the "
                           "original governs.") if ln.startswith("The text is the PDF's own text layer") else ln for ln in r["lines"]]
    rows.sort(key=lambda r: (r["date"], r["folder"]))
    json.dump(HELD, open(os.path.join(ROOT, "leg", "held.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if "--dry" in sys.argv:
        for r in rows:
            print(r["date"], r["folder"], len(r["files"]), r["subject"][:80])
        print(f"rows {len(rows)} held {len(HELD)}", collections.Counter(h[2][:40] for h in HELD))
        return
    if not rows:
        print(f"nothing new; held {len(HELD)}"); return
    parent = subprocess.run(["git", "-C", repo, "rev-parse", "main"], capture_output=True, text=True).stdout.strip()
    p = subprocess.Popen(["git", "-C", repo, "fast-import", "--quiet", "--done"], stdin=subprocess.PIPE)
    w = p.stdin

    def data(b):
        w.write(f"data {len(b)}\n".encode()); w.write(b); w.write(b"\n")
    for seq, r in enumerate(rows):
        msg = r["subject"] + "\n\n" + "\n".join(r["lines"]) + "\n\n" + f"Kind: {r['kind']}\n" + \
            "".join(f"{k}: {v}\n" for k, v in r["trailers"])
        when = git_when(r["date"], seq)
        w.write(b"commit refs/heads/main\n")
        w.write(f"author {r['author']} <{r['email']}> {when}\ncommitter Lexifina <saint-vincent-and-the-grenadines-law@lexifina.com> {when}\n".encode("utf-8"))
        data(msg.encode("utf-8"))
        if seq == 0:
            w.write(f"from {parent}\n".encode())
        w.write(f"D {r['folder']}\n".encode("utf-8"))  # a later version replaces the folder's files
        for name, txt in r["files"]:
            w.write(f"M 100644 inline {r['folder']}/{name}\n".encode("utf-8")); data((txt.strip() + "\n").encode("utf-8"))
        w.write(b"\n")
    w.write(b"done\n"); w.close(); p.wait()
    print(f"committed {len(rows)}; held {len(HELD)}; fast-import rc {p.returncode}")


if __name__ == "__main__":
    main()
