"""Recreate the amendments of constitution/ (the Constitution of Saint Vincent and the Grenadines) in force today.

Run from the repository root, with standard-library Python only:

    python tools/constitution/append.py                # write the amended files into constitution/
    python tools/constitution/append.py --check        # compare constitution/ with what this script gives
    python tools/constitution/append.py --commit       # write them and commit them on HEAD
    python tools/constitution/append.py --check --fetch DIR   # also download the source PDF and check its sha256
                                                              # (and, if pdftotext is on PATH, its wording)

What it does:

1. Reads sections 33 and 93 as main first held them (commit BASE: the Constitution as enacted, Schedule 1 to the
   Saint Vincent Constitution Order 1979, S.I. 1979/916, in force 1979-10-27). They are read from git, so the
   working tree may be a sparse checkout.
2. Applies the two amendments that the Laws of Saint Vincent and the Grenadines, Revised Edition 1990, Chapter 2,
   prints and lists ("amended by Act 21 of 1986, Act 15 of 1988"; its table of sections marks s. 33 "a 21/86" and
   s. 93 "a 15/88"), leaving every other word as held:
   - Act 21 of 1986 (Saint Vincent Constitution Order (Amendment) Act, 1986): section 33(1), "fifteen
     constituencies" for "thirteen constituencies";
   - Act 15 of 1988: section 93(2), its proviso ("Provided that if it is so provided by Parliament an application
     for registration ... be refused ...") is no longer printed, and paragraph (d) ends with a full stop.
   The Revised Edition also writes "Saint Vincent and the Grenadines" for "Saint Vincent" throughout and drops the
   definition of "Saint Vincent" in section 105(1); those are the revisers' editorial changes, not amendments, and
   are not applied (the files keep the Constitution's own words, as the rest of the repository does).
3. --commit: commits the two files on HEAD in one commit. Author "Laws of Saint Vincent and the Grenadines, Revised
   Edition 1990", dated noon in Saint Vincent (16:00Z) on 14 April 1989: by section 33(7) an Act altering the number
   of constituencies comes into effect with the Constituency Boundaries Commission order consequential on it, and the
   Revised Edition gives that order (Booklet 1 under Chapter 2, "Division into fifteen constituencies") as
   "Commencement: 14th April 1989". Act 15 of 1988 is in the same commit because its own commencement day was not
   found; the Revised Edition prints it in force. Committer Lexifina, dated now (never before HEAD's committer date).
   constitution/README.md and this file are committed separately.
4. Not applied: Act 6 of 2010 (Constitution of Saint Vincent and the Grenadines (Amendment) Act; assented
   10 March 2010, published 12 March 2010) raises the number in section 33(1) from fifteen to seventeen, but by
   section 33(7) it comes into effect only with a Commission order consequential on it; none has come into effect
   (the general elections of 2010, 2015, 2020 and 2025 were held in fifteen constituencies). The House of
   Assembly's yearly lists of Acts (1993 to 2025; 1991 and 1992 not checked) name no other Act amending the Constitution, the 2026 Gazettes
   (to No. 58) none, and the Constitution of Saint Vincent and the Grenadines (Amendment) Bill 2026 has not been
   passed (deferred on 2 July 2026). The Saint Vincent and the Grenadines Constitution Bill 2009 was rejected at the
   referendum of 25 November 2009.
"""
import argparse, hashlib, os, re, shutil, subprocess, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "constitution"
BASE = "dc173eb003f77ae27d76032860f7c494e7471d41"   # S.I. 1979/916 as enacted (In-force 1979-10-27)
SOURCE = "https://web.archive.org/web/20130203204304id_/http://www.oas.org/juridico/spanish/vct_res17.pdf"
SOURCE_ORIGINAL = "http://www.oas.org/juridico/spanish/vct_res17.pdf"
SOURCE_SHA = "53ad16477b9a1265545c104f3415cc89a48bfe83edfdc5c4cca72828784e98bc"
IN_FORCE = "1989-04-14"
AUTHOR = ("Laws of Saint Vincent and the Grenadines, Revised Edition 1990", "revised-edition-1990@gov.vc.invalid")
COMMITTER = ("Lexifina", "saint-vincent-and-the-grenadines-law@lexifina.com")
UA = {"User-Agent": "Mozilla/5.0 (compatible; lexifina-law-archive; +https://github.com/lexifina)"}

OLD_33 = "be divided into thirteen constituencies"
NEW_33 = "be divided into fifteen constituencies"
PROVISO_93 = "Provided that if it is so provided by Parliament an application for registration as a citizen under this subsection may"

MESSAGE = """Constitution as amended by Act 21 of 1986 (fifteen constituencies) and Act 15 of 1988 (s. 93), in force 1989-04-14

The Constitution of Saint Vincent and the Grenadines (Schedule 1 to the Saint Vincent Constitution Order 1979,
S.I. 1979/916) as printed in the Laws of Saint Vincent and the Grenadines, Revised Edition 1990, Chapter 2
("amended by Act 21 of 1986, Act 15 of 1988"), applied to the text held here:

- section 33(1): "fifteen constituencies" for "thirteen constituencies" (Saint Vincent Constitution Order
  (Amendment) Act, 1986, No. 21 of 1986). By section 33(7) the change came into effect with the Constituency
  Boundaries Commission order consequential on it, which the Revised Edition gives as "Commencement: 14th April
  1989".
- section 93(2): the proviso (refusal of registration in the interests of defence, public safety or public order,
  if Parliament so provides) is no longer printed and paragraph (d) ends with a full stop (Act 15 of 1988). Its own commencement day was not found; it is in
  this commit, dated by the later of the two changes.

Every other word is the text held before. The Revised Edition's editorial changes ("Saint Vincent and the
Grenadines" for "Saint Vincent", the definition of "Saint Vincent" in section 105(1) dropped, "Commissions of
Inquiry Act" for "Commissions of Enquiry Ordinance") are not applied. The text is the official Revised Edition,
read from the copy the Organization of American States published (an OCR of the printed pages).

Not applied: Act 6 of 2010 (fifteen to seventeen constituencies; assented 10 March 2010, published 12 March 2010)
has not come into effect: by section 33(7) it waits for a Commission order consequential on it, and the elections
of 2010, 2015, 2020 and 2025 were held in fifteen constituencies. No other amending Act appears in the House of
Assembly's lists of Acts (1993 to 2025; 1991 and 1992 not checked) or the 2026 Gazettes; the Constitution
(Amendment) Bill 2026 has not been passed. 2 files. Rebuilt by tools/constitution/append.py.

Law: S.I. 1979/916
Act: Constitution
Kind: constitution
In-force: 1989-04-14
In-force-basis: section 33(7): the 1986 change takes effect with the consequential Constituency Boundaries Commission order, printed with "Commencement: 14th April 1989" in the Revised Edition 1990; Act 15 of 1988 is printed in force there, its own day not found
Amended-by: Act No. 21 of 1986; Act No. 15 of 1988
Provisions: 2
Text-source: OCR text layer of the Revised Edition 1990 scan as published by the OAS; s. 33(1) and the order's commencement line read from the page images
Source: https://web.archive.org/web/20130203204304id_/http://www.oas.org/juridico/spanish/vct_res17.pdf
Source-original: http://www.oas.org/juridico/spanish/vct_res17.pdf
Source-sha256: 53ad16477b9a1265545c104f3415cc89a48bfe83edfdc5c4cca72828784e98bc
"""


def git(*args, env=None):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True, env=env).stdout.decode("utf-8")


def base(name):
    return git("show", f"{BASE}:{OUT}/{name}")


def amended():
    s33 = base("sec-033.md")
    assert s33.count(OLD_33) == 1, "section 33(1) wording not found once"
    s33 = s33.replace(OLD_33, NEW_33)
    s93 = base("sec-093.md").split("\n")
    hit = [i for i, line in enumerate(s93) if line.startswith(PROVISO_93)]
    assert len(hit) == 1, "section 93(2) proviso not found once"
    del s93[hit[0]]
    d = hit[0] - 1   # paragraph (d), which led into the proviso: its closing colon becomes a full stop, as printed
    assert s93[d].startswith("(d) ") and s93[d].endswith("of this section:"), "section 93(2)(d) not before the proviso"
    s93[d] = s93[d][:-1] + "."
    return {"sec-033.md": s33, "sec-093.md": "\n".join(s93)}


def write(files):
    for name, text in files.items():
        with open(os.path.join(ROOT, OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def fetch(d):
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "revised-edition-1990-cap-2.pdf")
    if not os.path.exists(path):
        for url in (SOURCE, SOURCE.replace("https://", "http://", 1)):   # some networks refuse the archive over https
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                    data = r.read()
                break
            except OSError as e:
                print(f"{url}: {e}")
        else:
            return False
        with open(path, "wb") as f:
            f.write(data)
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print(f"revised-edition-1990-cap-2.pdf: sha256 {got}" + (" ok" if got == SOURCE_SHA else f" EXPECTED {SOURCE_SHA}"))
    ok = got == SOURCE_SHA
    if shutil.which("pdftotext"):
        txt = subprocess.run(["pdftotext", path, "-"], capture_output=True).stdout.decode("utf-8", "replace")
        flat = re.sub(r"-\n", "", txt)
        flat = re.sub(r"\s+", " ", flat)
        checks = {
            "lists Act 21 of 1986 and Act 15 of 1988": "Act 21 of 1986" in flat and "Act 15 of 1988" in flat,
            "s. 33(1) reads fifteen": "be divided into fifteen constituencies" in flat,
            "s. 93(2) proviso absent": "so provided by Parliament an application for registration" not in flat,
            "boundaries order commencement 14th April 1989": "Commencement: 14th April 1989" in flat,
        }
        for k, v in checks.items():
            print(f"source {k}: {'yes' if v else 'NO'}")
            ok &= v
    return ok


def check(files):
    bad = 0
    for name, text in files.items():
        p = os.path.join(ROOT, OUT, name)
        held = open(p, encoding="utf-8").read() if os.path.exists(p) else None
        if held != text:
            bad += 1
            print("differs:", name)
    print(f"{len(files) - bad}/{len(files)} files equal the amended text")
    return bad == 0


def commit(files):
    write(files)
    git("add", "--", *[f"{OUT}/{n}" for n in files])
    head_ct = int(git("log", "-1", "--format=%ct").strip())
    now = max(int(time.time()), head_ct)
    env = dict(os.environ, GIT_AUTHOR_NAME=AUTHOR[0], GIT_AUTHOR_EMAIL=AUTHOR[1],
               GIT_AUTHOR_DATE=f"{IN_FORCE}T12:00:00-04:00", GIT_COMMITTER_NAME=COMMITTER[0],
               GIT_COMMITTER_EMAIL=COMMITTER[1], GIT_COMMITTER_DATE=f"@{now} +0000")
    subprocess.run(["git", "-c", f"user.name={COMMITTER[0]}", "-c", f"user.email={COMMITTER[1]}", "commit", "-q",
                    "-F", "-"], cwd=ROOT, input=MESSAGE.encode("utf-8"), env=env, check=True)
    print(git("log", "-1", "--format=%H %an <%ae> %ad"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--fetch", metavar="DIR")
    a = ap.parse_args()
    ok = True
    if a.fetch:
        ok = fetch(a.fetch)
    files = amended()
    if a.check:
        sys.exit(0 if (check(files) and ok) else 1)
    if a.commit:
        commit(files)
    else:
        write(files)
        print(f"wrote {len(files)} files under {OUT}/")


if __name__ == "__main__":
    main()
