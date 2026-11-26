"""Fetch the PDFs linked from given pages whose address or link text matches a pattern, into leg/ like tools/acquire.py.

python -I tools/acquire_pages.py <name> <source-label> <link-regex> <wait-for-DONE-name> URL [URL ...]
Waits until progress.log holds "DONE <wait-for>" (one writer of leg/fetched.json at a time); logs "DONE <name>"."""
import os, sys, re, json, time, hashlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acquire as A


def main():
    name, label, pat, wait, pages = sys.argv[1], sys.argv[2], re.compile(sys.argv[3], re.I), sys.argv[4], sys.argv[5:]
    cat, seen = [], set()
    for pg in pages:
        st, b = A.get(pg)
        if st != 200:
            A.log(f"{name}: {pg} HTTP {st}"); continue
        for u, t in A.links(b, pg):
            if u.lower().split("?")[0].endswith(".pdf") and (pat.search(u) or pat.search(t)) and u not in seen:
                seen.add(u); cat.append(dict(url=u, title=t or u.rsplit("/", 1)[-1], source=label, kind="text"))
    A.log(f"{name}: catalogue {len(cat)}")
    while f"DONE {wait}\n" not in open(A.LOG, encoding="utf8").read():
        time.sleep(15)
    fp = os.path.join(A.L, "fetched.json")
    got = json.load(open(fp, encoding="utf8"))
    import pymupdf
    for i, c in enumerate(cat):
        key = c["url"].split("?")[0]
        if key in got:
            continue
        st, b = A.get(c["url"])
        rec = dict(c, status=st)
        if st == 200 and b[:4] == b"%PDF":
            h = hashlib.sha256(b).hexdigest(); fn = os.path.join(A.PD, h[:16] + ".pdf")
            open(fn, "wb").write(b)
            try:
                d = pymupdf.open(fn); rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d),
                                                 producer=d.metadata.get("producer"))
            except Exception:
                rec.update(pages=0, chars=-1)
            rec.update(file="leg/pdf/" + h[:16] + ".pdf", sha256=h)
        got[key] = rec
        json.dump(got, open(fp + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); os.replace(fp + ".tmp", fp)
        A.log(f"{name} {i + 1}/{len(cat)} {st} {rec.get('pages')}p {rec.get('chars')}ch {c['title'][:60]}")
    A.log(f"DONE {name}")


if __name__ == "__main__":
    main()
