"""vcfleet shipper: every 20 minutes merge the Internet Archive captures (vc_ia_merge.py), re-index the Gazettes
(vc_gazette.py), append new instruments (vc_build.py), refresh the docs (vc_docs2.py), commit, push main fast-forward
only and check the push with ls-remote; then re-measure (remeasure_vc.py). Exits after two passes with nothing new once
the acquirers have logged DONE and the IA and OCR queues are empty. STOP or STOP-SHIP in the work dir ends it.
    python -X utf8 vc_ship.py"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.expanduser("~"), "Documents", "vcfleet")
REPO = os.path.join(W, "repo")
PY = [sys.executable, "-X", "utf8"]
EMAIL = "saint-vincent-and-the-grenadines-law@lexifina.com"
ENV = dict(os.environ, GIT_AUTHOR_NAME="Lexifina", GIT_AUTHOR_EMAIL=EMAIL, GIT_COMMITTER_NAME="Lexifina",
           GIT_COMMITTER_EMAIL=EMAIL, PYTHONIOENCODING="utf-8",
           GIT_SSH_COMMAND="C:/Windows/System32/OpenSSH/ssh.exe -o BatchMode=yes -o ConnectTimeout=30")
LOG = os.path.join(W, "progress.log")


def log(m):
    with open(LOG, "a", encoding="utf8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "ship " + m + "\n")


def git(*a, timeout=600):
    try:
        return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, env=ENV, timeout=timeout)
    except subprocess.TimeoutExpired:
        log(f"git {a[0]} timed out"); return subprocess.CompletedProcess(a, 1, "", "timeout")


def run(script, *args):
    r = subprocess.run(PY + [os.path.join(HERE, script), *args], capture_output=True, text=True, env=ENV, cwd=W, timeout=3600)
    return (r.stdout.strip() or r.stderr.strip()[-400:]).replace("\n", " | ")[:400]


def one_pass():
    log("iaqueue: " + run("vc_iaqueue.py"))
    log("ia_merge: " + run("vc_ia_merge.py"))
    log("gazette: " + run("vc_gazette.py"))
    before = git("rev-parse", "main").stdout.strip()
    log("build: " + run("vc_build.py", REPO))
    if git("rev-parse", "main").stdout.strip() == before:
        return False
    git("reset", "-q", "--hard", "main")
    log("docs: " + run("vc_docs2.py", REPO))
    git("add", "-A")
    git("commit", "-q", "-m", "README, REPRODUCE.md and data/held.json: brought up to date with the new instruments")
    remote = git("ls-remote", "origin", "refs/heads/main").stdout.split()
    if remote and git("merge-base", "--is-ancestor", remote[0], "main").returncode != 0:
        log("STOP: remote main is not an ancestor of local main; not pushing"); sys.exit(3)
    p = git("push", "-q", "origin", "main")
    head = git("rev-parse", "main").stdout.strip()
    got = git("ls-remote", "origin", "refs/heads/main").stdout.split()
    log(f"push {'OK' if got and got[0] == head else 'FAILED'} {head[:10]} {p.stderr.strip()[-160:]}")
    if got and got[0] == head:
        log("remeasure: " + run("remeasure_vc.py"))
    return True


def queues_empty():
    done = set(open(os.path.join(W, "ia", "done.txt"), encoding="utf8").read().split()) if os.path.exists(os.path.join(W, "ia", "done.txt")) else set()
    jobs = [json.loads(l)["id"] for l in open(os.path.join(W, "ia", "jobs.jsonl"), encoding="utf8") if l.strip()]
    ocr_log = open(os.path.join(W, "logs", "ocr-progress.log"), encoding="utf8").read() if os.path.exists(os.path.join(W, "logs", "ocr-progress.log")) else ""
    text = open(LOG, encoding="utf8").read()
    return all(j in done for j in jobs) and "DONE acquire2" in text and "DONE sites" in text and "ocr exit" in ocr_log


idle = 0
while True:
    if any(os.path.exists(os.path.join(W, s)) for s in ("STOP", "STOP-SHIP")):
        log("stopped by STOP file"); break
    try:
        changed = one_pass()
    except Exception as e:  # noqa: BLE001
        log(f"pass error {type(e).__name__}: {str(e)[:200]}"); changed = False
    idle = 0 if changed else idle + 1
    if idle >= 2 and queues_empty():
        log("DONE ship"); break
    time.sleep(1200)
