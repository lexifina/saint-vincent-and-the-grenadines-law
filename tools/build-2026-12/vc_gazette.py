"""Index the legal.gov.vc Gazettes (leg/fetched.json kind 'gazette'): every 'Act No. N of YYYY: Title' and
'S. R. & O. No. N of YYYY: Title' line in a Gazette's LEGISLATION(S) notice, with the Gazette's date (the day the
Act or S.R.O. was published in it). Writes leg/gazette_index.json:
  {"act": {"2023": {"31": {"title": ..., "published": "2023-12-29", "gazette": url}}}, "sro": {...}}
Scanned Gazettes are read from the OCR cache (ocr/<sha16>.txt) when present.
    python -X utf8 vc_gazette.py"""
import datetime, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf

W = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
MON = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
HEAD = re.compile(r"\[Vol\.?\s*\d+\]\s*Saint Vincent and the Grenadines,?\s*(?:[A-Za-z]+day,?\s*)?(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]+),?\s*(\d{4})", re.I)
ITEM = re.compile(r"(Act|S\.?\s*R\.?\s*(?:&|and)\s*O\.?)\s*No\.?\s*(\d{1,3})\s+of\s+((?:19|20)\d\d)\s*[:;\-–—]+\s*(.{3,250}?(?:(?:19|20)\d\d)?)\.?(?=\s+(?:Act\s+No|S\.?\s*R\.?\s*(?:&|and)|_{3,}|BY COMMAND|The following|Printed by)|\s*$)", re.I)


def text_of(r):
    t = ""
    try:
        t = "\n".join(p.get_text() for p in pymupdf.open(os.path.join(W, r["file"])))
    except Exception:
        pass
    if len(t.strip()) < 200:
        o = os.path.join(W, "ocr", r["sha256"][:16] + ".txt")
        if os.path.exists(o):
            t = open(o, encoding="utf8").read()
    return t


def main():
    got = json.load(open(os.path.join(W, "leg", "fetched.json"), encoding="utf8"))
    idx = {"act": {}, "sro": {}}
    n = 0
    for url, r in got.items():
        if r.get("kind") != "gazette" or not r.get("file"):
            continue
        t = text_of(r)
        h = HEAD.search(t)
        if not h:
            continue
        try:
            d = datetime.date(int(h.group(3)), MON[h.group(2).lower()], int(h.group(1)))
        except (KeyError, ValueError):
            continue
        n += 1
        flat = re.sub(r"\s+", " ", t)
        for m in ITEM.finditer(flat):
            kind = "act" if m.group(1).lower().startswith("act") else "sro"
            y, no = m.group(3), str(int(m.group(2)))
            if abs(int(y) - d.year) > 1:
                continue
            title = re.sub(r"\s+", " ", m.group(4))
            title = re.split(r"\.?\s+\d{1,2}\s*(?:st|nd|rd|th)\s+[A-Z][a-z]+,?\s+(?:19|20)\d\d\b|\s+No\.\s*\d+\s+[A-Z]{4,}", title)[0].strip(" .")
            row = idx[kind].setdefault(y, {}).get(no)
            if row is None or d.isoformat() < row["published"]:
                idx[kind][y][no] = dict(title=title, published=d.isoformat(), gazette=url)
    json.dump(idx, open(os.path.join(W, "leg", "gazette_index.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
    print(f"gazettes read {n}; acts {sum(len(v) for v in idx['act'].values())}; sros {sum(len(v) for v in idx['sro'].values())}")
    for k in ("act", "sro"):
        print(k, {y: max(map(int, v)) for y, v in sorted(idx[k].items())})


if __name__ == "__main__":
    main()
