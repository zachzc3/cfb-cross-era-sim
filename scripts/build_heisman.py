"""Heisman voting for the Heisman tab, from the NCAA's Football Award Winners book.
Usage: python build_heisman.py <site_dir> <Awards.pdf>
<Awards.pdf> is s3.amazonaws.com/fs.ncaa.org/Docs/stats/football_records/Awards.pdf (the same book build_awards.py reads
as text). Its Heisman pages list the top four each year since 1935 with their points, in two columns per page, so the
PDF is read with each line's position (PyMuPDF): a line's points are the number on the same baseline to its right, in
its own column, and its year the year printed to its left. The latest season is a separate voting table (1st, 2nd and
3rd-place votes and total points).
Writes heisman.json (and puts the same top four into awards.json, replacing build_awards.py's Heisman rows): {"rows": [[season, place 1-4, player, position, team id or "", school as printed, points,
class mark of a winner ("*" junior, "**" sophomore, "f" freshman, "" senior)]], "teams": {id: [name, color]},
"rec": {"season-team": [wins, losses, ties, final AP rank or 0, conference]}, "other": [[season, award code, player,
team id], ...] (the Maxwell, Walter Camp and AP Player of the Year winners, from awards.json), "awards": {code: name}}.
"""
import json, os, re, sys
from collections import defaultdict
import pymupdf

site, pdfp = sys.argv[1:3]
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
A = json.load(open(os.path.join(site, 'awards.json'), encoding='utf8'))
CF = json.load(open(os.path.join(site, 'confs.json'), encoding='utf8'))
AP = json.load(open(os.path.join(site, 'pollweeks.json'), encoding='utf8'))['polls']['ap']
T = H['teams']

DASH = re.compile('[–—�]')
ENT = re.compile(r'^(?:(?:19|20)\d\d )?(?:(?:2nd|3rd|4th)-{1,2})?[^A-Za-z\d ]{0,3}[A-Z][^,]{2,40}, [A-Z][^,\d]{1,30}(?:, [A-Z/]{1,7})?$')
seq, latest = [], []
on = False
for p in pymupdf.open(pdfp):
    t = p.get_text()
    if 'HEISMAN MEMORIAL TROPHY' in t: on = True
    if not on: continue
    L = []
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            tx = DASH.sub('-', ''.join(sp['text'] for sp in l['spans']).strip())
            if tx: L.append((l['bbox'][0], (l['bbox'][1] + l['bbox'][3]) / 2, tx))
    nums = [x for x in L if re.fullmatch(r'[\d,]+', x[2]) and not re.fullmatch(r'(19|20)\d\d', x[2])]
    yrs = [x for x in L if re.fullmatch(r'(19|20)\d\d', x[2])]
    vt = next((x for x in L if 'Heisman Voting' in x[2]), None)
    out = []
    for x, y, tx in L:
        if vt and y > vt[1] and x >= vt[0] - 2:                    # the latest season's voting table
            m = re.match(r'^([1-4])\. ([^A-Za-z]*)([A-Z][^,]{2,40}), ([A-Z][^,\d]{1,30}), ([A-Z/]{1,7})$', tx)
            if m:
                c = sorted((q for q in nums if abs(q[1] - y) < 4 and q[0] > x), key=lambda q: q[0])
                latest.append((int(m.group(1)), m.group(2), m.group(3), m.group(4), m.group(5), int(c[-1][2].replace(',', ''))))
            continue
        if not ENT.match(tx): continue
        m = re.match(r'^((?:19|20)\d\d) (.*)', tx)
        yr = int(m.group(1)) if m else None
        if m: tx = m.group(2)
        if yr is None:
            c = [q for q in yrs if abs(q[1] - y) < 4 and x - 45 < q[0] < x]
            if c: yr = int(max(c)[2])
        c = [q for q in nums if abs(q[1] - y) < 4 and q[0] > x]
        out.append((round(x / 40), y, yr, tx, int(min(c)[2].replace(',', '')) if c else None))
    seq += sorted(out)
    if vt: break

rows, yr, place = [], None, 0
def mark(s):
    s = s.strip()
    return '**' if s.startswith('**') else '*' if s.startswith('*') else 'f' if s and s not in '#^' else ''
for _, _, y, tx, pts in seq:
    m = re.match(r'^(2nd|3rd|4th)-{1,2}(.*)', tx)
    if y: yr, place = y, 1
    elif m: place, tx = {'2nd': 2, '3rd': 3, '4th': 4}[m.group(1)], m.group(2)
    else: place += 1
    if not yr or place > 4: continue
    mk = re.match(r'^([^A-Za-z]*)(.*)$', tx)
    parts = [s.strip() for s in mk.group(2).split(',')]
    rows.append([yr, place, parts[0], parts[2] if len(parts) > 2 else '', '', parts[1], pts, mark(mk.group(1)) if place == 1 else ''])
ly = rows[-1][0] + 1                                              # the season after the last one in the columns
for pl, mk, name, school, pos, pts in sorted(latest):
    rows.append([ly, pl, name, pos, '', school, pts, mark(mk) if pl == 1 else ''])
# the book's typos and a missing position
NAME = {'Fernando Mendoze': 'Fernando Mendoza', 'Andrew Williams': 'Andre Williams'}
apos = {(r[0], r[5]): r[4] for r in A['rows'] if r[2] == 'H'}
for r in rows:
    r[2] = re.sub(r"[^\w .'-]", "'", r[2]); r[2] = NAME.get(r[2], r[2])
    if not r[3]: r[3] = apos.get((r[0], r[1]), '') or {'Marqise Lee': 'WR', 'Monk Meyer': 'HB'}.get(r[2], '')

# team ids: the same finish in awards.json (built from the same book), else the school's name as ours
known = {(r[0], r[5]): r[1] for r in A['rows'] if r[2] == 'H'}
FIX = {'Southern California': 'USC', 'Miami (FL)': 'Miami', 'Ole Miss': 'Ole Miss', 'Mississippi': 'Ole Miss', 'Pitt': 'Pittsburgh',
       'Brigham Young': 'BYU', 'Southern Methodist': 'SMU', 'Texas Christian': 'TCU', 'Louisiana St.': 'LSU', 'Penn': 'Pennsylvania', 'Alcorn': 'Alcorn State'}
BYNAME = {v[0].lower(): k for k, v in T.items()}
def team(s):
    s = FIX.get(s, s); s = re.sub(r'\bSt\.$', 'State', s)
    return BYNAME.get(s.lower(), '')
for r in rows:
    r[4] = known.get((r[0], r[1])) or team(r[5])
print('no position:', [(r[0], r[2]) for r in rows if not r[3]])
bad = [r for r in rows if not r[4]]
print(len(rows), 'top-four finishes,', len({r[0] for r in rows}), 'seasons; no team id:', [(r[0], r[2], r[5]) for r in bad])
for y in sorted({r[0] for r in rows}):
    pts = [r[6] for r in rows if r[0] == y]
    if len(pts) != 4 or None in pts or pts != sorted(pts, reverse=True): print('check', y, [(r[2], r[6]) for r in rows if r[0] == y])

# each finisher's team that season: record (postseason included), final AP rank, conference
wl = defaultdict(lambda: [0, 0, 0])
need = {(r[0], r[4]) for r in rows if r[4]}
for g in H['games']:
    for me, a, b in ((g[2], g[4], g[5]), (g[3], g[5], g[4])):
        if (g[0], me) in need:
            wl[(g[0], me)][0 if a > b else 1 if a < b else 2] += 1
conf = {(int(y), t): c for y, cs in CF.items() for c, ts in cs.items() for t in ts}
def final(y, t):
    S = AP.get(str(y))
    return S['t'].get(t, [0])[-1] if S and S['w'][-1] == 'Final' else 0
rec = {f'{y}-{t}': [*wl[(y, t)], final(y, t), conf.get((y, t), 'Independent')] for y, t in need}
OTH = ('MAX', 'WC', 'APP')
other = [[r[0], r[2], r[3], r[1]] for r in A['rows'] if r[2] in OTH]
ids = {r[4] for r in rows if r[4]} | {o[3] for o in other}
json.dump({'rows': rows, 'teams': {t: [T[t][0], T[t][1]] for t in ids if t in T}, 'rec': rec, 'other': other,
           'awards': {k: A['awards'][k] for k in OTH}}, open(os.path.join(site, 'heisman.json'), 'w', encoding='utf8'),
          separators=(',', ':'), ensure_ascii=False)

# the trophy case (Team history, Season, Conferences) reads the Heisman's top four from awards.json; build_awards.py's
# text parser misses the finishers the PDF's layout scrambles (the 2023 and 2024 runners-up, Alcorn State's Steve
# McNair), so replace its Heisman rows with these: [season, team id, "H", player, position, place]
old = sum(1 for r in A['rows'] if r[2] == 'H')
A['rows'] = [r for r in A['rows'] if r[2] != 'H'] + [[r[0], r[4], 'H', r[2], r[3], r[1]] for r in rows if r[4]]
json.dump(A, open(os.path.join(site, 'awards.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print('awards.json Heisman rows:', old, '->', sum(1 for r in A['rows'] if r[2] == 'H'))
