"""vcfleet extra live sources with their own link styles:
- Financial Services Authority (fsasvg.com, the site www.svgfsa.com frames): the 'Legislation' page links one page per
  law, each redirecting to the PDF (wp-content/uploads/...); guidance notes and forms are skipped;
- National Insurance Services (nissvg.org/nis-legislation/): 'Download Now!' links (sdm_process_download), titled by
  the row's document name.
One request in flight, 1.5 s apart; stop a host on 403 or a challenge. Writes leg/fetched-extra.json (Source = the PDF's
final address). STOP file ends it.
    python -X utf8 vc_extra.py"""
import hashlib, html, json, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf
from acquire import replace_retry, log

W = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
OUT = os.path.join(W, "leg", "fetched-extra.json")
UA = {"User-Agent": "Mozilla/5.0 (compatible; lexifina-law-archive)"}
STOPPED = set()


def get(u):
    host = u.split("/")[2]
    if host in STOPPED:
        return 0, b"", u
    time.sleep(1.5)
    for a in range(4):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180)
            b = r.read()
            if b[:3000].lower().count(b"captcha") or b"just a moment" in b[:3000].lower():
                STOPPED.add(host); log(f"extra STOP {host}: challenge"); return 403, b"", u
            return r.status, b, r.geturl()
        except urllib.error.HTTPError as e:
            if e.code == 403:
                STOPPED.add(host); log(f"extra STOP {host}: 403"); return 403, b"", u
            if e.code in (404, 410):
                return e.code, b"", u
            time.sleep(30 * (a + 1))
        except Exception:
            time.sleep(30 * (a + 1))
    return 0, b"", u


def catalogue():
    cat = []
    st, b, _ = get("https://fsasvg.com/forms-and-applications/")
    s = b.decode("utf8", "replace")
    for h, t in re.findall(r'<a [^>]*href="(https://fsasvg\.com/[^"#?]+/)"[^>]*>(.*?)</a>', s, re.S):
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()
        if re.search(r"(?i)guidance|guideline|contact|forms-and|wp-content|category|/page/", h):
            continue
        if not re.search(r"(?i)act|regulation|order|rules|cap\d|code|s-r-o", h):
            continue
        if not any(c["url"] == h for c in cat):
            cat.append(dict(url=h, title=t or h.rstrip("/").rsplit("/", 1)[-1].replace("-", " "), source="fsasvg.com", kind="text",
                            page="https://fsasvg.com/forms-and-applications/"))
    st, b, _ = get("https://www.nissvg.org/nis-legislation/")
    s = b.decode("utf8", "replace")
    t = re.sub(r'<a [^>]*href="([^"]*download_id=\d+)"[^>]*>', r" [[\1]] ", s)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    prev = t.find("Document Name")
    for m in re.finditer(r"\[\[([^\]]+)\]\]", t):
        name = re.sub(r"(?i)download now!|document name|file download", "", t[prev:m.start()]).strip(" |")
        prev = m.end()
        cat.append(dict(url=m.group(1), title="National Insurance: " + name, source="nissvg.org", kind="text",
                        page="https://www.nissvg.org/nis-legislation/"))
    return cat


def main():
    got = json.load(open(OUT, encoding="utf8")) if os.path.exists(OUT) else {}
    cat = catalogue()
    log(f"extra catalogue {len(cat)}")
    for i, c in enumerate(cat):
        if os.path.exists(os.path.join(W, "STOP")):
            break
        if any(v.get("listed") == c["url"] for v in got.values()):
            continue
        st, b, final = get(c["url"])
        rec = dict(c, listed=c["url"], url=final, status=st)
        if st == 200 and b[:4] == b"%PDF":
            h = hashlib.sha256(b).hexdigest(); fn = os.path.join(W, "leg", "pdf", h[:16] + ".pdf")
            open(fn, "wb").write(b)
            try:
                d = pymupdf.open(fn)
                rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d), producer=d.metadata.get("producer"))
            except Exception:
                rec.update(pages=0, chars=-1)
            rec.update(file="leg/pdf/" + h[:16] + ".pdf", sha256=h)
        elif st == 200:
            rec["status"] = "not a PDF"
        got[final.split("?")[0] if "download_id" not in final else final] = rec
        json.dump(got, open(OUT + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); replace_retry(OUT + ".tmp", OUT)
        log(f"extra {i + 1}/{len(cat)} {st} {rec.get('pages')}p {rec.get('chars')}ch {c['title'][:60]}")
    log("DONE extra")


if __name__ == "__main__":
    main()
