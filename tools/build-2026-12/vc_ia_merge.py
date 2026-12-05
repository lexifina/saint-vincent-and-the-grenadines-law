"""Merge Internet Archive captures (ia/files/index.jsonl, fetched by ia_worker.py) into leg/fetched-ia.json in the
leg/fetched.json record format, so vc_build.py and vc_ocr.py see them. PDFs only; each is copied to
leg/pdf/<sha16>.pdf. Title: the catalogue title where the CDX listing came from a catalogued page, else left for
vc_build.py to take from the text ('title_from_text'). Re-runnable.
    python -X utf8 vc_ia_merge.py"""
import hashlib, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf
from acquire import replace_retry as A_replace

W = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
OUT = os.path.join(W, "leg", "fetched-ia.json")


def main():
    got = json.load(open(OUT, encoding="utf8")) if os.path.exists(OUT) else {}
    live = json.load(open(os.path.join(W, "leg", "fetched.json"), encoding="utf8"))
    live_sha = {r.get("sha256") for r in live.values() if r.get("sha256")}
    titles = {}
    tp = os.path.join(W, "ia", "titles.json")   # url -> link text, from captured listing pages (vc_ia_pages.py)
    if os.path.exists(tp):
        titles = json.load(open(tp, encoding="utf8"))
    n = 0
    for line in open(os.path.join(W, "ia", "files", "index.jsonl"), encoding="utf8"):
        x = json.loads(line)
        url = x["url"]
        key = re.sub(r"^https?://(www\.)?|:80(?=/)", "", url.split("?")[0]).lower()
        fn = os.path.join(W, x["file"])
        if key in got or not os.path.exists(fn):
            continue
        b = open(fn, "rb").read()
        if b[:4] != b"%PDF":
            continue
        h = hashlib.sha256(b).hexdigest()
        if h in live_sha:
            continue   # the same file was fetched live
        dst = os.path.join(W, "leg", "pdf", h[:16] + ".pdf")
        if not os.path.exists(dst):
            shutil.copyfile(fn, dst)
        host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0].split(":")[0].lower()
        rec = dict(url=url, title=titles.get(url, ""), source=host, kind="text", status=200,
                   ia=f"https://web.archive.org/web/{x['ts']}/{url}", ia_ts=x["ts"],
                   file="leg/pdf/" + h[:16] + ".pdf", sha256=h)
        if not rec["title"]:
            rec["title"] = urllib_unquote(url.rsplit("/", 1)[-1])
            rec["title_from_text"] = True
        try:
            d = pymupdf.open(dst)
            rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d), producer=d.metadata.get("producer"))
        except Exception:
            rec.update(pages=0, chars=-1)
        got[key] = rec
        n += 1
    json.dump(got, open(OUT + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0)
    A_replace(OUT + ".tmp", OUT)
    print(f"merged {n}; total {len(got)}")


def urllib_unquote(s):
    import urllib.parse
    return re.sub(r"\.pdf$", "", urllib.parse.unquote(s), flags=re.I).replace("_", " ")


if __name__ == "__main__":
    main()
