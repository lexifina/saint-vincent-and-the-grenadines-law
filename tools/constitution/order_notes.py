"""Corrections to Schedule 2 of the Saint Vincent Constitution Order 1979 and the constitution status notes.

Run from the repository root, with standard-library Python only:

    python tools/constitution/order_notes.py --fix      # correct the transcription slip in transitional/
    python tools/constitution/order_notes.py --notes    # write constitution/notes.json and its README line
    python tools/constitution/order_notes.py --check    # report whether both are applied

What it does:

1. --fix: transitional/transitional-04.md (Schedule 2, paragraph 4) read "hold office a8 Prime Minister"; the
   King's Printer scan of S.I. 1979/916 (https://www.legislation.gov.uk/uksi/1979/916/pdfs/uksi_19790916_en.pdf,
   page 73) prints "hold office as Prime Minister". The Order's own articles 1 to 3 (order/articles.md) and the other
   twelve paragraphs of Schedule 2 agree word for word with two OCR readings of the scan, apart from page headers,
   marginal notes and footnote markers.
2. --notes: constitution/notes.json records paragraph 1 of Schedule 2 (the Governor of Saint Vincent discharges
   the functions of Governor-General until a Governor-General appointed under section 19 of the Constitution has
   assumed office) as spent: its own terms end it on that event, and the Government of Saint Vincent and the
   Grenadines records that Sir Sydney Gun-Munro, Governor from 1977, was appointed Governor-General in 1979
   (https://www.gov.vc/index.php/past-governor-generals/1135-sir-sydney-gun-munro). No other provision is
   recorded: the rest of Schedule 2 either continues indefinitely or ends on an event with no official record found.
"""
import json, os, sys

TP4 = "transitional/transitional-04.md"
OLD, NEW = "hold office a8 Prime Minister", "hold office as Prime Minister"
NOTES = "constitution/notes.json"
README = "constitution/README.md"
LINE = ("Status notes (provisions of the Saint Vincent Constitution Order 1979 that are spent) are in "
        "[notes.json](notes.json).")
DATA = {
    "status": [{
        "provision": "Saint Vincent Constitution Order 1979 (S.I. 1979/916), Schedule 2, paragraph 1 "
                     "(discharge of Governor-General's functions)",
        "state": "spent",
        "by": "appointment of the Governor-General under section 19 of the Constitution",
        "date": "1979",
        "basis": "own terms; event confirmed by the Government of Saint Vincent and the Grenadines "
                 "(Sir Sydney Gun-Munro appointed Governor-General in 1979; the day is not given there)",
        "provision_source": "https://www.legislation.gov.uk/uksi/1979/916/made",
        "source": "https://www.gov.vc/index.php/past-governor-generals/1135-sir-sydney-gun-munro",
    }],
    "notes": [],
}


def rd(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


def wr(p, s):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def fix():
    s = rd(TP4)
    if OLD in s:
        wr(TP4, s.replace(OLD, NEW))


def notes():
    wr(NOTES, json.dumps(DATA, ensure_ascii=False, indent=2) + "\n")
    s = rd(README)
    if LINE not in s:
        wr(README, s.rstrip("\n") + "\n\n" + LINE + "\n")


def check():
    ok = NEW in rd(TP4) and OLD not in rd(TP4)
    ok2 = os.path.exists(NOTES) and json.loads(rd(NOTES)) == DATA and LINE in rd(README)
    print("fix", "applied" if ok else "missing", "| notes", "applied" if ok2 else "missing")
    return ok and ok2


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--fix" in a:
        fix()
    if "--notes" in a:
        notes()
    if "--check" in a or not a:
        sys.exit(0 if check() else 1)
