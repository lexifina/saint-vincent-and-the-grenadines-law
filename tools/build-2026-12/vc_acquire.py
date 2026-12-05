"""vcfleet live acquirer (2026-12-05): one process, one request in flight, 1 s apart, back off on 429/5xx, stop a host
on 403 or a challenge (acquire.get). Catalogues, in order:
  1. acquire.catalogue(): ird.gov.vc, svgfiu.com, WIPO Lex VC, the House of Assembly's yearly lists of Acts 1993-2025;
  2. legal.gov.vc (Ministry of Legal Affairs) Gazette pages 2016-2026: every Gazette PDF (kind 'gazette', used for
     publication days and the S.R.O./Act lists) and every S.R.O. or Act PDF listed beside them (kind 'text');
  3. acquire2's shallow crawl of the ministry and agency sites (legislation pages only).
Then fetches every catalogued PDF into leg/pdf/<sha16>.pdf and records it in leg/fetched.json (pages, text-layer
characters via pypdfium2, producer). Re-runnable; STOP file in ~/Documents/vcfleet ends it.
    python -X utf8 vc_acquire.py"""
import hashlib, json, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acquire as A
A_replace = A.replace_retry
import acquire2 as A2
import pymupdf

W = A.ROOT
STOP = os.path.join(W, "STOP")
LEGAL = "https://legal.gov.vc/legal/index.php/publications"


def legal_catalogue():
    cat, seen = [], set()
    st, b = A.get(LEGAL)
    years = [(u, t) for u, t in A.links(b, LEGAL) if re.search(r"/publications/\d+-", u)]
    for u, t in years:
        pages, visited = [u, u + "?limit=0"], set()
        while pages:
            pg = pages.pop(0)
            if pg in visited:
                continue
            visited.add(pg)
            st, b = A.get(pg)
            if st != 200:
                continue
            for v, tt in A.links(b, pg):
                if v.lower().split("?")[0].endswith(".pdf"):
                    k = v.split("?")[0].lower()
                    if k in seen:
                        continue
                    seen.add(k)
                    kind = "gazette" if re.match(r"(?i)gazette\b", tt) or re.search(r"(?i)/gazette[_ %20-]*no", v) else "text"
                    cat.append(dict(url=v, title=tt or urllib.parse.unquote(v.rsplit("/", 1)[-1]), source="legal.gov.vc",
                                    kind=kind, page=pg))
                elif re.search(r"[?&](start|limitstart)=\d+", v) and v.split("?")[0] == pg.split("?")[0] and v not in visited:
                    pages.append(v)
        A.log(f"legal.gov.vc {t}: catalogue now {len(cat)}")
    return cat


def fetch_all(cat, got, fp, tag):
    for i, c in enumerate(cat):
        if os.path.exists(STOP):
            A.log("STOP file"); sys.exit(0)
        key = c["url"].split("?")[0]
        if key in got:
            continue
        st, b = A.get(c["url"])
        rec = dict(c, status=st)
        if st == 200 and b[:4] == b"%PDF":
            h = hashlib.sha256(b).hexdigest(); fn = os.path.join(A.PD, h[:16] + ".pdf")
            open(fn, "wb").write(b)
            try:
                d = pymupdf.open(fn)
                rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d), producer=d.metadata.get("producer"))
            except Exception:
                rec.update(pages=0, chars=-1)
            rec.update(file="leg/pdf/" + h[:16] + ".pdf", sha256=h)
        got[key] = rec
        json.dump(got, open(fp + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); A_replace(fp + ".tmp", fp)
        A.log(f"{tag} {i + 1}/{len(cat)} {st} {rec.get('pages')}p {rec.get('chars')}ch {c['title'][:60]}")


def main():
    fp = os.path.join(A.L, "fetched.json")
    got = json.load(open(fp, encoding="utf8")) if os.path.exists(fp) else {}
    c1p = os.path.join(A.L, "catalogue.json")
    c1 = json.load(open(c1p, encoding="utf8")) if os.path.exists(c1p) else A.catalogue()
    c2p = os.path.join(A.L, "catalogue-legal.json")
    if os.path.exists(c2p):
        c2 = json.load(open(c2p, encoding="utf8"))
    else:
        c2 = legal_catalogue(); json.dump(c2, open(c2p, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    # texts first, then the Assembly lists, then the Gazettes
    fetch_all([c for c in c1 if c.get("kind") == "acts-list"], got, fp, "list")
    fetch_all([c for c in c2 if c["kind"] == "text"] + [c for c in c1 if c.get("kind") != "acts-list"], got, fp, "pdf")
    fetch_all([c for c in c2 if c["kind"] == "gazette"], got, fp, "gazette")
    A.log("DONE acquire")
    # ministry crawl: acquire2 waits for 'DONE acquire' and merges into fetched.json itself
    A2.main()


if __name__ == "__main__":
    main()
