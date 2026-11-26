"""Every 15 minutes: append new instruments (vc_build.py), refresh docs (vc_docs.py), commit, push fast-forward only,
and check the push with ls-remote. Exits after a pass with nothing new once every acquirer has logged DONE.
Stop early: create state/ship.stop.

python -I tools/ship.py <repo>"""
import os, sys, time, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "progress.log")
repo = sys.argv[1]
PY = [sys.executable, "-I"]
ENV = dict(os.environ, GIT_AUTHOR_NAME="Lexifina", GIT_AUTHOR_EMAIL="saint-vincent-and-the-grenadines-law@lexifina.com",
           GIT_COMMITTER_NAME="Lexifina", GIT_COMMITTER_EMAIL="saint-vincent-and-the-grenadines-law@lexifina.com",
           PYTHONIOENCODING="utf-8")


def log(m):
    with open(LOG, "a", encoding="utf8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "ship " + m + "\n")


def git(*a):
    return subprocess.run(["git", "-C", repo] + list(a), capture_output=True, text=True, env=ENV)


def one_pass():
    before = git("rev-parse", "main").stdout.strip()
    b = subprocess.run(PY + [os.path.join(ROOT, "tools", "vc_build.py"), repo], capture_output=True, text=True, env=ENV)
    log("build: " + (b.stdout.strip() or b.stderr.strip()[-300:]))
    if git("rev-parse", "main").stdout.strip() == before:
        return False
    git("reset", "-q", "--hard", "main")
    d = subprocess.run(PY + [os.path.join(ROOT, "tools", "vc_docs.py"), repo], capture_output=True, text=True, env=ENV)
    log("docs: " + (d.stdout.strip() or d.stderr.strip()[-300:]))
    git("add", "-A")
    git("commit", "-q", "-m", "README, REPRODUCE.md and data/held.json: brought up to date with the new instruments")
    remote = git("ls-remote", "origin", "refs/heads/main").stdout.split()
    if remote and git("merge-base", "--is-ancestor", remote[0], "main").returncode != 0:
        log("STOP: remote main is not an ancestor of local main; not pushing"); sys.exit(3)
    p = git("push", "-q", "origin", "main")
    head = git("rev-parse", "main").stdout.strip()
    got = git("ls-remote", "origin", "refs/heads/main").stdout.split()
    log(f"push {'OK' if got and got[0] == head else 'FAILED'} {head[:10]} {p.stderr.strip()[-200:]}")
    return True


while True:
    if os.path.exists(os.path.join(ROOT, "state", "ship.stop")):
        log("stopped by state/ship.stop"); break
    all_done = all(f"DONE {k}\n" in open(LOG, encoding="utf8").read() for k in ("acquire", "acquire2", "acquire3", "acquire4"))
    changed = one_pass()
    if all_done and not changed:
        log("DONE ship"); break
    time.sleep(900)
