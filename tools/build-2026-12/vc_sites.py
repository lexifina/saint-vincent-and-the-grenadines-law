"""vcfleet agency and regional sites: a shallow crawl (legislation pages only, up to 60 pages a host) of the statutory
bodies and regional regulators that publish Saint Vincent and the Grenadines legislation, then a fetch of every PDF
whose name or link text looks like an Act, chapter, regulations, order or rules (for regional sites, only those naming
Saint Vincent). One request in flight, 1.5 s apart (acquire.get: backoff on 429/5xx; a host answering 403 or a
challenge is dropped). Writes leg/catalogue-sites.json and leg/fetched-sites.json. STOP file ends it.
    python -X utf8 vc_sites.py"""
import hashlib, json, os, re, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acquire as A
A_replace = A.replace_retry
import pymupdf

A.delay = 1.5
W = A.ROOT
HOSTS = {  # start page: True = regional (keep only PDFs naming Saint Vincent)
    "https://www.ntrc.vc/": False, "https://www.nissvg.org/": False, "https://cipo.gov.vc/": False,
    "https://vinlec.com/": False, "https://www.svgfsa.com/": False, "https://www.svgfiu.com/": False,
    "https://www.ectel.int/": True, "https://www.ecsrc.com/": True, "https://www.eccb-centralbank.org/": True,
    "https://agriculture.gov.vc/": False, "https://health.gov.vc/health/": False, "https://finance.gov.vc/finance/": False,
    "https://security.gov.vc/security/": False, "https://transport.gov.vc/transport/": False,
    "https://tourism.gov.vc/tourism/": False, "https://education.gov.vc/education/": False, "https://psc.gov.vc/psc/": False,
    "https://pmoffice.gov.vc/pmoffice/": False, "https://ird.gov.vc/": False, "https://customs.gov.vc/": False,
    "https://www.gov.vc/": False, "https://assembly.gov.vc/assembly/": False,
}
PAGE_HINT = re.compile(r"(?i)legislat|\blaws?\b|/laws?\b|acts?\b|regulation|statut|legal|publication|document|resource|"
                       r"download|library|framework|policies|rules")
PDF_HINT = re.compile(r"(?i)\bact\b|_act|-act|act[_ -]?\d|\bcap\.?\s*\d|cap[_-]?\d|chapter|regulations?|\border\b|_order|"
                      r"rules\b|_rules|s\.?r\.?\s?(&|and)?\s?o|\bcode\b|_code|ordinance|constitution|statutory")
NOT_LAW = re.compile(r"(?i)gazette|budget|estimates|report|newsletter|speech|address|\bform\b|application|vacanc|minutes|"
                     r"guideline|policy|plan\b|strategy|brochure|press|tender|\bbid\b|questionnaire|\bbill\b|draft|"
                     r"consultation|flyer|order paper|presentation|annual|statement|notice of|award|procurement|"
                     r"invitation|expression|faq|handbook|manual|template|checklist|circular|newsletter|bulletin")
SVG = re.compile(r"(?i)vincent|\bsvg\b|_svg|svg_|-svg|svg-|\bst\.?\s?v\b|\bvc\b|_vc_")


def crawl():
    cat, seen = [], set()
    for h, regional in HOSTS.items():
        if os.path.exists(os.path.join(W, "STOP")):
            break
        host = urllib.parse.urlparse(h).netloc
        queue, visited, n = [h], set(), 0
        while queue and n < 60:
            u = queue.pop(0)
            if u in visited:
                continue
            visited.add(u); n += 1
            st, b = A.get(u)
            if st == 403:
                A.log(f"sites: {host} refused (403/challenge); dropped"); break
            if st != 200 or b[:4] == b"%PDF":
                continue
            for v, t in A.links(b, u):
                v = v.split("#")[0]
                pv = urllib.parse.urlparse(v)
                if pv.scheme not in ("http", "https"):
                    continue
                if v.lower().split("?")[0].endswith(".pdf"):
                    name = urllib.parse.unquote(v.rsplit("/", 1)[-1])
                    both = name + " " + t
                    if PDF_HINT.search(both) and not NOT_LAW.search(both) and (not regional or SVG.search(both + " " + u)):
                        k = v.split("?")[0].lower()
                        if k not in seen:
                            seen.add(k); cat.append(dict(url=v, title=t or name, source=host, kind="text", page=u))
                elif pv.netloc == host and PAGE_HINT.search(v + " " + t) and v not in visited and len(queue) < 300 \
                        and not re.search(r"(?i)format=feed|print=1|tmpl=component|/news|option=com_mail|\.(jpe?g|png|docx?|xlsx?|zip)$", v):
                    queue.append(v)
        A.log(f"sites {host}: {n} pages, catalogue now {len(cat)}")
    return cat


def main():
    cp = os.path.join(A.L, "catalogue-sites.json")
    if os.path.exists(cp):
        cat = json.load(open(cp, encoding="utf8"))
    else:
        cat = crawl(); json.dump(cat, open(cp, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    fp = os.path.join(A.L, "fetched-sites.json")
    got = json.load(open(fp, encoding="utf8")) if os.path.exists(fp) else {}
    have = set()
    lp = os.path.join(A.L, "fetched.json")
    if os.path.exists(lp):
        have = {k for k in json.load(open(lp, encoding="utf8"))}
    for i, c in enumerate(cat):
        if os.path.exists(os.path.join(W, "STOP")):
            break
        key = c["url"].split("?")[0]
        if key in got or key in have:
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
        A.log(f"site-pdf {i + 1}/{len(cat)} {st} {rec.get('pages')}p {rec.get('chars')}ch {c['title'][:60]}")
    A.log("DONE sites")


if __name__ == "__main__":
    main()
