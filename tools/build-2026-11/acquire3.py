"""Third wave: FAOLEX records for Saint Vincent and the Grenadines (faolex.fao.org documents sitemap, entries ending
-vct-<year>), each record page and its PDF. Merged into leg/fetched.json like tools/acquire.py.

python -I tools/acquire3.py probe/faolex_vct.txt
One request in flight, 1 s apart; backoff on 429/5xx; stops the host on 403 or a challenge."""
import os, sys, re, json, hashlib, html as H

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acquire as A


def main():
    import time
    recs = [x.strip() for x in open(sys.argv[1], encoding="utf8") if x.strip()]
    while "DONE acquire2" not in open(A.LOG, encoding="utf8").read():  # one writer of fetched.json at a time
        time.sleep(15)
    fp = os.path.join(A.L, "fetched.json")
    got = json.load(open(fp, encoding="utf8"))
    done_pages = {v.get("record") for v in got.values() if v.get("record")}
    import pymupdf
    for i, rec_url in enumerate(recs):
        if rec_url in done_pages:
            continue
        st, b = A.get(rec_url)
        if st == 403:
            A.log("faolex: 403/challenge; stopping"); break
        s = b.decode("utf8", "replace")
        t = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S) or re.search(r"<title>(.*?)</title>", s, re.S)
        title = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t.group(1)))).strip() if t else rec_url.rsplit("/", 1)[-1]
        pdfs = sorted(set(re.findall(r'https?://faolex\.fao\.org/docs/pdf/[A-Za-z0-9_]+\.pdf', s)) |
                      {"https://faolex.fao.org/docs/pdf/" + x for x in re.findall(r'"([A-Za-z]{2,4}\d+[A-Za-z0-9_]*\.pdf)"', s)})
        if not pdfs:
            got["faolex-record:" + rec_url] = dict(url=rec_url, title=title, source="faolex.fao.org", kind="text", record=rec_url, status=st)
            A.log(f"faolex {i + 1}/{len(recs)} no pdf {title[:60]}")
        for pu in pdfs[:2]:
            st2, b2 = A.get(pu)
            rec = dict(url=pu, title=title, source="faolex.fao.org", kind="text", record=rec_url, status=st2)
            if st2 == 200 and b2[:4] == b"%PDF":
                h = hashlib.sha256(b2).hexdigest(); fn = os.path.join(A.PD, h[:16] + ".pdf")
                open(fn, "wb").write(b2)
                try:
                    d = pymupdf.open(fn); rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d),
                                                     producer=d.metadata.get("producer"))
                except Exception:
                    rec.update(pages=0, chars=-1)
                rec.update(file="leg/pdf/" + h[:16] + ".pdf", sha256=h)
            got[pu] = rec
            A.log(f"faolex {i + 1}/{len(recs)} {st2} {rec.get('pages')}p {rec.get('chars')}ch {title[:60]}")
        json.dump(got, open(fp + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); os.replace(fp + ".tmp", fp)
    A.log("DONE acquire3")


if __name__ == "__main__":
    main()
