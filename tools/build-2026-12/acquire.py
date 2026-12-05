"""List and fetch Saint Vincent and the Grenadines legislation PDFs (text layer only; no OCR).

python -I tools/acquire.py
Sources: Inland Revenue Department (ird.gov.vc) legislation page; Financial Intelligence Unit (svgfiu.com) laws and
regulations pages; WIPO Lex profile VC (texts supplied to WIPO); House of Assembly yearly lists of Acts (assembly.gov.vc,
metadata only: titles, numbers, assent, publication and proclamation dates).
One request in flight, 1 s apart; back off on 429/5xx; stop on 403 or a challenge page.
Writes leg/catalogue.json, leg/pdf/<sha16>.pdf, leg/fetched.json; appends to progress.log. Re-runnable (cached)."""
import os, sys, re, json, time, hashlib, html as H, urllib.request, urllib.error, urllib.parse

ROOT = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
L = os.path.join(ROOT, "leg"); PD = os.path.join(L, "pdf"); os.makedirs(PD, exist_ok=True)
LOG = os.path.join(ROOT, "progress.log")
UA = "Mozilla/5.0 (compatible; lexifina-law-archive)"
delay = 1.0


def replace_retry(a, b):
    """os.replace with retries: a reader holding the file open on Windows makes it fail for a moment."""
    for i in range(30):
        try:
            return os.replace(a, b)
        except PermissionError:
            time.sleep(1 + i)
    return os.replace(a, b)


def log(m):
    with open(LOG, "a", encoding="utf8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "leg " + m + "\n")


def get(url):
    global delay
    q = urllib.parse.quote(url, safe=":/%?=&~+")
    for attempt in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(q, headers={"User-Agent": UA}), timeout=180)
            b = r.read(); st = r.status
        except urllib.error.HTTPError as e:
            st, b = e.code, b""
        except Exception as e:
            st, b = -1, str(e).encode()
        head = b[:3000].lower()
        if st == 403 or b"just a moment" in head or b"captcha" in head or b"cf-challenge" in head:
            log(f"STOP host: HTTP {st} or challenge at {url}")
            return 403, b""
        if st == 429 or st >= 500 or st == -1:
            delay = min(120, delay * 2); log(f"backoff {delay:.0f}s: HTTP {st} {url}"); time.sleep(delay); continue
        time.sleep(delay)
        delay = max(1.0, delay * 0.8)
        return st, b
    log(f"give up {url}"); return st, b


def links(b, base):
    out = []
    for href, txt in re.findall(r'href="([^"]+)"[^>]*>(.*?)</a>', b.decode("utf8", "replace"), re.S):
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", txt))).strip()
        out.append((urllib.parse.urljoin(base, H.unescape(href)), t))
    return out


def catalogue():
    cat = []
    seen = set()

    def add(url, title, source, kind="text"):
        key = url.split("?")[0]
        if key in seen:
            return
        seen.add(key); cat.append(dict(url=url, title=title, source=source, kind=kind))
    st, b = get("https://ird.gov.vc/index.php/legislation")
    for u, t in links(b, "https://ird.gov.vc/index.php/legislation"):
        if u.lower().endswith(".pdf") and t and "tax-table" not in u.lower():
            add(u, t, "ird.gov.vc")
    pages = ["https://www.svgfiu.com/index.php/resources/law-regulations"] + \
            [f"https://www.svgfiu.com/index.php/legislation2?start={n}" for n in range(0, 60, 10)]
    for pg in pages:
        st, b = get(pg)
        if st != 200:
            break
        for u, t in links(b, pg):
            if u.lower().endswith(".pdf") and t:
                add(u, t, "svgfiu.com")
            elif re.search(r"/legislation2/\d+-", u) and "about-us" not in u:
                st2, b2 = get(u)
                for u2, t2 in links(b2, u):
                    if u2.lower().split("?")[0].endswith(".pdf"):
                        add(u2, t, "svgfiu.com")
    st, b = get("https://www.wipo.int/wipolex/en/members/profile/VC")
    for u, t in links(b, "https://www.wipo.int/"):
        if "/wipolex/en/legislation/details/" in u:
            st2, b2 = get(u)
            for u2, t2 in links(b2, u):
                if "edocs/lexdocs/laws/en/vc/" in u2:
                    add(u2, t, "WIPO Lex " + u); break
    st, b = get("https://assembly.gov.vc/assembly/index.php/acts-sp-1308988606")
    for u, t in links(b, "https://assembly.gov.vc/assembly/index.php/"):
        if u.lower().endswith(".pdf") and re.fullmatch(r"\d{4}", t):
            add(u, "Acts " + t, "assembly.gov.vc", kind="acts-list")
    json.dump(cat, open(os.path.join(L, "catalogue.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    log(f"catalogue {len(cat)} items")
    return cat


def main():
    cp = os.path.join(L, "catalogue.json")
    cat = json.load(open(cp, encoding="utf8")) if os.path.exists(cp) else catalogue()
    fp = os.path.join(L, "fetched.json")
    got = json.load(open(fp, encoding="utf8")) if os.path.exists(fp) else {}
    import pymupdf
    for i, c in enumerate(cat):
        key = c["url"].split("?")[0]
        if key in got:
            continue
        st, b = get(c["url"])
        rec = dict(c, status=st)
        if st == 200 and b[:4] == b"%PDF":
            h = hashlib.sha256(b).hexdigest(); fn = os.path.join(PD, h[:16] + ".pdf")
            open(fn, "wb").write(b)
            try:
                d = pymupdf.open(fn); rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d),
                                                 producer=d.metadata.get("producer"))
            except Exception:
                rec.update(pages=0, chars=-1)
            rec.update(file="leg/pdf/" + h[:16] + ".pdf", sha256=h)
        got[key] = rec
        json.dump(got, open(fp + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); replace_retry(fp + ".tmp", fp)
        log(f"pdf {i + 1}/{len(cat)} {st} {rec.get('pages')}p {rec.get('chars')}ch {c['title'][:60]}")
    log("DONE acquire")


if __name__ == "__main__":
    main()
