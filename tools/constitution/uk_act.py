"""Writes a United Kingdom Act, as legislation.gov.uk publishes it (CLML XML), into a law repository as a reference
text under foreign/united-kingdom/<year>-<name>/, and optionally commits it.

    python -X utf8 tools/constitution/uk_act.py --act ukpga/1978/30 --version enacted --name interpretation-act
        --title "Interpretation Act 1978" --in-force 1979-01-01 --named-by "section 127(16)" [--year YYYY] [--src DIR]
        [--commit SLUG]

What it does
1. Reads https://www.legislation.gov.uk/<act>/<version>/data.xml (or DIR/<act with _>_<version>.xml).
2. Writes one file per section (section-NNN.md, "# <number>. <heading>" then the text, one paragraph per
   <Text>, with the subsection and paragraph numbers as printed: "(1)", "(a)") and one per schedule
   (schedule-NN.md), plus README.md naming the Act, the version, the source and the constitutional provision that
   names it. Margin notes (citation notes) are not copied.
3. Checks, for every file, that its letters and digits equal those of the XML element it came from, once the
   numbers this script prints for list items are taken out ("N/N match"), and that every section of the XML body
   has a file.
4. --commit SLUG: one commit, Kind: reference. Author: the Parliament of the United Kingdom, dated noon UTC on the
   in-force day (clamped to 1970-01-01 if earlier, true date in the trailer); committer Lexifina
   <SLUG-law@lexifina.com>, dated now.
"""
from __future__ import annotations

import argparse
import collections
import os
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NS = '{http://www.legislation.gov.uk/namespaces/legislation}'


def tag(el) -> str:
    return el.tag.split('}')[-1]


def inline(el) -> str:
    parts = []

    def walk(e):
        if tag(e) in ('MarginNoteRef', 'FootnoteRef', 'CommentaryRef'):
            if e.tail:
                parts.append(e.tail)
            return
        if e.text:
            parts.append(e.text)
        for c in e:
            walk(c)
        if e is not el and e.tail:
            parts.append(e.tail)

    walk(el)
    return re.sub(r'\s+', ' ', ''.join(parts)).strip()


def roman(n: int) -> str:
    out = ''
    for v, s in ((10, 'x'), (9, 'ix'), (5, 'v'), (4, 'iv'), (1, 'i')):
        while n >= v:
            out, n = out + s, n - v
    return out


def label(kind: str, deco: str, n: int) -> str:
    v = {'alpha': chr(96 + n), 'alphaupper': chr(64 + n), 'roman': roman(n), 'romanupper': roman(n).upper()}.get(
        kind, str(n))
    return {'parens': f'({v})', 'parenRight': f'{v})', 'period': f'{v}.'}.get(deco, f'({v})')


class Renderer:
    def __init__(self):
        self.blocks: list[str] = []
        self.added: list[str] = []
        self.prefix = ''

    def text(self, s: str):
        if s:
            self.blocks.append(self.prefix + s)
            self.prefix = ''

    def walk(self, el):
        t = tag(el)
        if t in ('Text',):
            self.text(inline(el))
            return
        if t in ('MarginNotes', 'Footnotes', 'Commentaries', 'Metadata'):
            return
        if t == 'Title' or t == 'Number' or t == 'Reference':
            self.blocks.append('## ' + inline(el))
            return
        if t == 'Pnumber':
            self.prefix += f'({inline(el)}) '
            return
        if t == 'Tabular':
            for row in (e for e in el.iter() if tag(e) == 'tr'):
                self.blocks.append(' | '.join(inline(c) for c in row if tag(c) in ('td', 'th')))
            return
        if t in ('OrderedList',):
            kind, deco = el.get('Type', 'arabic'), el.get('Decoration', 'parens')
            for k, item in enumerate([c for c in el if tag(c) == 'ListItem'], start=1):
                lab = label(kind, deco, k)
                self.added.append(lab)
                self.prefix = lab + ' '
                for c in item:
                    self.walk(c)
            return
        for c in el:
            self.walk(c)


def render_section(group) -> tuple[str, str, list[str], list[str]]:
    title = inline(group.find(NS + 'Title')) if group.find(NS + 'Title') is not None else ''
    p1 = group.find(NS + 'P1')
    num = inline(p1.find(NS + 'Pnumber'))
    r = Renderer()
    for c in p1:
        if tag(c) != 'Pnumber':
            r.walk(c)
    return num, f'# {num}. {title}'.rstrip(), r.blocks, r.added


def alnum(s: str) -> collections.Counter:
    return collections.Counter(re.sub(r'[^\w]', '', s, flags=re.UNICODE).replace('_', ''))


def xml_alnum(el) -> collections.Counter:
    c = collections.Counter()
    skip = set()
    for e in el.iter():
        if tag(e) in ('MarginNotes', 'Footnotes', 'Commentaries'):
            skip.update(id(x) for x in e.iter())
    parts = []

    def walk(e):
        if id(e) in skip:
            return
        if e.text and tag(e) not in ('MarginNoteRef',):
            parts.append(e.text)
        for ch in e:
            walk(ch)
            if ch.tail:
                parts.append(ch.tail)

    walk(el)
    return alnum(' '.join(parts))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--act', required=True)
    ap.add_argument('--version', default='enacted')
    ap.add_argument('--name', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--in-force', required=True)
    ap.add_argument('--named-by', default='')
    ap.add_argument('--year', help='year of the Act, when the citation has none (e.g. ukpga/Geo6/11-12/56: 1948)')
    ap.add_argument('--src', type=Path)
    ap.add_argument('--commit', metavar='SLUG')
    a = ap.parse_args()
    year = a.year or a.act.split('/')[1]
    if not year.isdigit():
        sys.exit('--year is needed for a regnal-year citation')
    url = f'https://www.legislation.gov.uk/{a.act}/{a.version}/data.xml'
    saved = a.src / (a.act.replace('/', '_') + f'_{a.version}.xml') if a.src else None
    if saved and saved.exists():
        data = saved.read_bytes()
    else:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}),
                                    timeout=120) as r:
            data = r.read()
        if saved:
            saved.write_bytes(data)
    root = ET.fromstring(data)
    folder = ROOT / 'foreign' / 'united-kingdom' / f'{year}-{a.name}'
    folder.mkdir(parents=True, exist_ok=True)
    body = root.find(f'.//{NS}Body')
    groups = list(body.iter(NS + 'P1group'))
    ok = total = 0
    files = []
    for g in groups:
        num, head, blocks, added = render_section(g)
        name = f'section-{int(re.match(r"\d+", num).group()):03d}{num.lstrip("0123456789").lower()}.md'
        text = '\n\n'.join([head] + blocks) + '\n'
        (folder / name).write_text(text, encoding='utf-8', newline='\n')
        files.append(name)
        total += 1
        ok += alnum(text) - alnum(' '.join(added)) == xml_alnum(g)
    for k, sch in enumerate(root.iter(NS + 'Schedule'), start=1):
        r = Renderer()
        r.walk(sch)
        blocks = r.blocks
        if blocks and blocks[0].startswith('## '):
            blocks[0] = '# ' + blocks[0][3:]
        text = '\n\n'.join(blocks) + '\n'
        name = f'schedule-{k:02d}.md'
        (folder / name).write_text(text, encoding='utf-8', newline='\n')
        files.append(name)
        total += 1
        ok += alnum(text) - alnum(' '.join(r.added)) == xml_alnum(sch)
    ver = 'as enacted' if a.version == 'enacted' else f'version {a.version}'
    named = f' The constitution names it in {a.named_by}.' if a.named_by else ''
    (folder / 'README.md').write_text(
        f'# {a.title}\n\nReference text named by the constitution: an Act of the Parliament of the United Kingdom, '
        f'not law of this state in its own right.{named} Text {ver}, in force {a.in_force}, from legislation.gov.uk '
        f'(https://www.legislation.gov.uk/{a.act}/{a.version}; data {url}), Crown copyright, Open Government '
        f'Licence v3.0. One file per section and per schedule; margin notes are not copied.\n',
        encoding='utf-8', newline='\n')
    print(f'{a.title}: {ok}/{total} match; sections {len(groups)}')
    if ok != total:
        return 1
    if a.commit:
        date = a.in_force if a.in_force >= '1970-01-01' else '1970-01-01'
        env = dict(os.environ, GIT_AUTHOR_NAME='Parliament of the United Kingdom',
                   GIT_AUTHOR_EMAIL=f'{a.act.replace("/", "-")}@legislation.gov.uk.invalid',
                   GIT_AUTHOR_DATE=f'{date}T12:00:00+0000',
                   GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL=f'{a.commit}-law@lexifina.com')
        env.pop('GIT_COMMITTER_DATE', None)
        clamp = '' if date == a.in_force else '; author date clamped to 1970-01-01'
        msg = (f'{a.title} ({ver}): reference text\n\n'
               f'{a.title}, {ver}, from legislation.gov.uk, under foreign/united-kingdom/ as a reference text\n'
               f'named by the constitution{(" (" + a.named_by + ")") if a.named_by else ""}.\n\n'
               f'In-force: {a.in_force}\n'
               + (f'In-force-basis: commencement of the Act{clamp}\n') +
               f'Source: https://www.legislation.gov.uk/{a.act}/{a.version}\n'
               f'Kind: reference\n')
        rel = folder.relative_to(ROOT).as_posix()
        subprocess.run(['git', '-C', str(ROOT), 'add', '--sparse', '--', rel, 'tools/constitution/uk_act.py'],
                       check=True, env=env)
        subprocess.run(['git', '-C', str(ROOT), '-c', 'user.name=Lexifina', '-c',
                        f'user.email={a.commit}-law@lexifina.com', 'commit', '-q', '-F', '-'],
                       input=msg.encode('utf-8'), check=True, env=env)
    return 0


if __name__ == '__main__':
    sys.exit(main())
