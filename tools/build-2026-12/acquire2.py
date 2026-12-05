"""Second wave: crawl the Government of Saint Vincent and the Grenadines' ministry and agency sites (shallow, legislation
pages only) for PDFs of Acts, chapters, regulations, orders and rules; then fetch them into leg/ like tools/acquire.py.

python -I tools/acquire2.py
One request in flight per run, 1 s apart; backoff on 429/5xx; a host that answers 403 or a challenge is dropped.
Writes leg/catalogue2.json; merges into leg/fetched.json once tools/acquire.py has finished."""
import os, sys, re, json, time, hashlib, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acquire as A
A_replace = A.replace_retry

HOSTS = ["https://agriculture.gov.vc/", "http://education.gov.vc/education/", "http://foreign.gov.vc/foreign/",
         "http://health.gov.vc/health/", "http://mobilization.gov.vc/", "https://security.gov.vc/security/",
         "https://transport.gov.vc/transport/", "https://tourism.gov.vc/tourism/", "http://audit.gov.vc/",
         "https://psc.gov.vc/psc/", "http://judiciary.gov.vc/", "http://cipo.gov.vc/", "https://nemo.gov.vc/nemo/",
         "http://pmoffice.gov.vc/pmoffice/", "https://finance.gov.vc/finance/", "https://legal.gov.vc/legal/",
         "https://dtp.gov.vc/", "https://www.gov.vc/", "https://www.svgfsa.com/", "https://ird.gov.vc/"]
PAGE_HINT = re.compile(r"(?i)legislat|\blaws?\b|/laws?|acts?\b|regulation|statut|publication|document|resource|policies|downloads?")
PDF_HINT = re.compile(r"(?i)\bact\b|_act|-act|act[_ -]?\d|\bcap\.?\s*\d|cap[_-]?\d|chapter|regulations?|\border\b|_order|rules\b|_rules|s\.?r\.?o|\bcode\b|_code|bill\b|ordinance|constitution")
NOT_LAW = re.compile(r"(?i)gazette|budget|estimates|report|newsletter|speech|address|form\b|application|vacanc|minutes|"
                     r"guideline|policy|plan\b|strategy|brochure|press|notice|tender|bid|questionnaire|bill\b")


def main():
    cp = os.path.join(A.L, "catalogue2.json")
    if os.path.exists(cp):
        cat = json.load(open(cp, encoding="utf8"))
    else:
        cat, seen = [], set()
        for h in HOSTS:
            host = urllib.parse.urlparse(h).netloc
            queue, visited, n = [h], set(), 0
            while queue and n < 30:
                u = queue.pop(0)
                if u in visited:
                    continue
                visited.add(u); n += 1
                st, b = A.get(u)
                if st == 403:
                    A.log(f"crawl: {host} refused (403/challenge); dropped"); break
                if st != 200 or b[:4] == b"%PDF":
                    continue
                for v, t in A.links(b, u):
                    v = v.split("#")[0]
                    pv = urllib.parse.urlparse(v)
                    if pv.scheme not in ("http", "https"):
                        continue
                    if v.lower().split("?")[0].endswith(".pdf"):
                        name = urllib.parse.unquote(v.rsplit("/", 1)[-1])
                        if (PDF_HINT.search(name) or PDF_HINT.search(t)) and not NOT_LAW.search(name + " " + t):
                            k = v.split("?")[0].lower()
                            if k not in seen:
                                seen.add(k); cat.append(dict(url=v, title=t or name, source=host, kind="text"))
                    elif pv.netloc == host and PAGE_HINT.search(v + " " + t) and v not in visited and len(queue) < 200 \
                            and not re.search(r"(?i)format=feed|print=1|tmpl=component|/news|option=com_mail", v):
                        queue.append(v)
            A.log(f"crawl {host}: {n} pages, catalogue now {len(cat)}")
        json.dump(cat, open(cp, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    while "DONE acquire" not in open(A.LOG, encoding="utf8").read():
        time.sleep(20)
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
        json.dump(got, open(fp + ".tmp", "w", encoding="utf8"), ensure_ascii=False, indent=0); A_replace(fp + ".tmp", fp)
        A.log(f"pdf2 {i + 1}/{len(cat)} {st} {rec.get('pages')}p {rec.get('chars')}ch {c['title'][:60]}")
    A.log("DONE acquire2")


if __name__ == "__main__":
    main()
