"""Queue Internet Archive fetches of law-like PDFs from every CDX listing in ia/cdx/*-pdf.txt (gov.vc hosts and the
agency sites): names that look like an Act, chapter, regulations, order, rules or code, not Gazettes, Bills, drafts,
flyers, press releases, order papers or the House of Assembly's yearly lists. Re-runnable (iaq.py skips queued ids).
    python -X utf8 vc_iaqueue.py"""
import glob, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
LAW = re.compile(r"(?i)(\bact|_act|-act|%20act|regulation|order|rules|cap%20\d|cap_?\d|codes?\b|statutory|ordinance|"
                 r"constitution|\bsro|_sro|sr0)[^/]*\.pdf$")
BAD = re.compile(r"(?i)flyer|order%20pa|order_?pa|orderpaper|order%20paer|newsletter|press|bill|draft|tender|award|budget|"
                 r"leadership|news_|fact|speech|brochure|retraction|guide|summary|rubric|notice_pub|public_con|appendix|form\b|"
                 r"form_|form%20|statement|covid-19_for|world_|report|presentation|minutes|_to_|-to-")


def main():
    for f in sorted(glob.glob(os.path.join(W, "ia", "cdx", "*-pdf.txt"))):
        name = os.path.basename(f)[:-4]
        rows = []
        for line in open(f, encoding="utf8", errors="replace"):
            p = line.split(" ")
            if len(p) < 4 or p[2] != "200":
                continue
            u = p[0]
            base = u.rsplit("/", 1)[-1]
            if "/Acts/" in u and re.fullmatch(r"(?i)(acts?[%20_ -]*)?(\d{4})?[%20_ -]*(acts?)?[_-]*\d{0,4}\.pdf", base):
                continue
            if re.search(r"(?i)gazette", base):
                continue
            if LAW.search(base) and not BAD.search(base):
                rows.append(line)
        out = os.path.join(W, "ia", "cdx", name + "-law.txt")
        open(out, "w", encoding="utf8").write("".join(rows))
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(HERE, "iaq.py"), name + "-law", ".", "2"],
                           capture_output=True, text=True)
        print(name, len(rows), r.stdout.strip())


if __name__ == "__main__":
    main()
