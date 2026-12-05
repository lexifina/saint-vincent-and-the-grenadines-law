"""Re-measure Saint Vincent and the Grenadines (vcfleet, 2026-12-05).

Held: instrument folders on saint-vincent-and-the-grenadines-law main under laws/ (one per Revised Edition chapter,
subsidiary folders not counted) and acts/<year>/ (one per Act as passed). S.R.O.s are counted on neither side.

Universe (a lower bound, from the sources' own numbering):
- chapters of the Laws of Saint Vincent and the Grenadines, Revised Edition 2009: the highest chapter number cited in a
  marginal note ('[Chapter N.]') of a Revised Edition 2009 chapter held, or the highest chapter held (the Revised
  Edition states the law in operation on 1 January 2009, so it consolidates the Acts before 2009);
- Acts since the Revised Edition (2009 onward): for each year, the highest Act number in the House of Assembly's list
  of Acts for that year, the Gazette notices on legal.gov.vc, or the Acts held, whichever is highest;
- plus each Act as passed before 2009 that is held as its own folder (counted on both sides, so that it does not raise
  the share).
Updates world-law-ops .../remeasured/saint-vincent-and-the-grenadines.json in place (keeps other fields).
    python -X utf8 remeasure_vc.py [--dry]"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = Path.home() / 'Documents' / 'vcfleet'
REPO = W / 'repo'
REC = Path('C:/Users/alany/Documents/world-law-ops/tools/readme-charts/generator/remeasured/'
           'saint-vincent-and-the-grenadines.json')
FIRST_POST_EDITION = 2009


def git(*a):
    return subprocess.run(['git', '-C', str(REPO), *a], capture_output=True, text=True, encoding='utf-8',
                          errors='replace').stdout


def list_maxima():
    """Highest 'No. N of YYYY' in each House of Assembly yearly list of Acts."""
    import pymupdf
    got = json.loads((W / 'leg' / 'fetched.json').read_text(encoding='utf-8'))
    out = {}
    for r in got.values():
        if r.get('kind') != 'acts-list' or not r.get('file'):
            continue
        y = int(re.search(r'(\d{4})$', r['title']).group(1))
        t = re.sub(r'\s+', ' ', ' '.join(p.get_text() for p in pymupdf.open(str(W / r['file']))))
        found = re.findall(r'(?<![\d/.])(\d{1,3})\s+of\s+' + str(y) + r'\b', t) + \
            re.findall(r'No\.?\s*(\d{1,3})\s*of\s*' + str(y) + r'\b', t)
        nums = {int(n) for n in found if 0 < int(n) <= 120}
        # the highest number whose run 1..N is at least half present (a stray figure does not count)
        ok = [n for n in nums if sum(1 for k in nums if k <= n) >= 0.5 * n]
        if ok:
            out[y] = max(ok)
    return out


def main():
    sha = git('rev-parse', 'origin/main').strip() or git('rev-parse', 'main').strip()
    dirs = [d for d in git('ls-tree', '-r', '-d', '--name-only', sha, 'laws/', 'acts/').split('\n') if d]
    caps = sorted({int(m.group(1)) for d in dirs if (m := re.fullmatch(r'laws/cap-(\d{1,3})[a-z]?-[^/]+', d))})
    own = {'/'.join(f.split('/')[:2]) for f in git('ls-tree', '-r', '--name-only', sha, 'laws/').split() if '/subsidiary/' not in f}
    cap_dirs = [d for d in dirs if re.fullmatch(r'laws/cap-[^/]+', d) and d in own]   # a chapter's own text, not only its subsidiary
    act_dirs = [d for d in dirs if re.fullmatch(r'acts/\d{4}/[^/]+', d)]
    held = len(cap_dirs) + len(act_dirs)
    notes = git('grep', '-h', '-o', '-E', r'\[(Chapter [0-9]{1,3}[A-Z]?[.,]? ?)+', sha, '--', 'laws/')
    cited = [int(n) for n in re.findall(r'Chapter (\d{1,3})', notes) if int(n) <= 700]
    top_cited = max(cited) if cited else 0
    chapters = max([top_cited] + caps)
    lists = list_maxima()
    gz = {}
    gp = W / 'leg' / 'gazette_index.json'
    if gp.exists():
        for y, v in json.loads(gp.read_text(encoding='utf-8')).get('act', {}).items():
            gz[int(y)] = max(int(n) for n in v)
    heldmax = {}
    for d in act_dirs:
        y, n = int(d.split('/')[1]), int(re.match(r'(\d+)', d.split('/')[2]).group(1))
        heldmax[y] = max(heldmax.get(y, 0), n)
    this_year = dt.date.today().year
    per_year = {y: max(lists.get(y, 0), gz.get(y, 0), heldmax.get(y, 0)) for y in range(FIRST_POST_EDITION, this_year + 1)}
    post_acts = sum(per_year.values())
    pre_held = sum(1 for d in act_dirs if int(d.split('/')[1]) < FIRST_POST_EDITION)
    universe = chapters + post_acts + pre_held
    pct = round(100 * held / universe, 1)
    out = {'main_sha': sha, 'held_acts': held, 'chapters_held': len(cap_dirs), 'acts_held': len(act_dirs),
           'acts_held_post_2009': len(act_dirs) - pre_held, 'acts_held_pre_2009': pre_held,
           'chapters_universe': chapters, 'top_chapter_cited': top_cited, 'acts_universe_2009_on': post_acts,
           'acts_per_year': per_year, 'universe': universe, 'pct': pct,
           'all_years_act_maxima': {y: max(lists.get(y, 0), gz.get(y, 0), heldmax.get(y, 0))
                                    for y in sorted(set(lists) | set(gz) | set(heldmax))}}
    (W / 'remeasure.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    print(json.dumps({k: v for k, v in out.items() if k not in ('acts_per_year', 'all_years_act_maxima')}))
    if '--dry' in sys.argv:
        return
    r = json.loads(REC.read_text(encoding='utf-8'))
    r.update({
        'remeasured_on': dt.date.today().isoformat(),
        'method': f'live fleet measure (vcfleet), git tree count of saint-vincent-and-the-grenadines-law main {sha[:10]}',
        'main_sha': sha,
        'held_acts': held,
        'held_by_type': {'revised_edition_chapters': len(cap_dirs), 'acts_as_passed': len(act_dirs)},
        'official_universe': universe,
        'universe_source': (
            f"Lower bound from Saint Vincent and the Grenadines' own numbering: the Laws of Saint Vincent and the "
            f"Grenadines, Revised Edition 2009, which consolidates the law in operation on 1 January 2009, has at least "
            f"{chapters} chapters (Chapter {top_cited} is cited in the marginal notes of the Revised Edition chapters "
            f"held); Acts passed from 2009 to {this_year}: {post_acts}, the highest Act number of each year in the House "
            f"of Assembly's yearly lists of Acts (assembly.gov.vc), the Gazette notices (legal.gov.vc) or the Acts held; "
            f"plus the {pre_held} pre-2009 Acts held as passed, counted on both sides. S.R.O.s are not counted on either "
            f"side. Replaces the 450 figure. scripts/vcfleet/remeasure_vc.py."),
    })
    r.setdefault('scores', {})['national_primary_pct'] = pct
    r['estimated'] = [e for e in r.get('estimated', []) if e != 'national_primary_pct']
    REC.write_text(json.dumps(r, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
