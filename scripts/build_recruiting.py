"""Build the Recruiting tab's files from fetch_recruiting.py's raw downloads.
Usage: python -I build_recruiting.py <history.json> <raw_dir> <out_dir>
Writes <out_dir>/<year>.json for each class: only recruits who signed with a school on the site, and only the fields the
tab shows: [name, position, stars, 247 Composite rating x 10000, national rank, hometown lat, lon, city, state, team id].
And <out_dir>/teams.json: {team id: {year: [class rank, points, signees, 4- and 5-star signees, estimated]}}. Signee counts
are null before 2002, when the data lists only the top recruits. A class CollegeFootballData hasn't ranked yet (an open
class right after signing day) gets a rank and points estimated from its signees' ratings with the 247Sports formula's
shape, sum of (rating - 70) * exp(-((n - 1) / 11.5)^2) over the class's signees from best to worst, scaled by 1.092 (fitted
to the 2026 points; it puts 2022-2026 top-25 classes within one place of the official rank on average), and estimated = 1. Ratings are the 247Sports Composite via
CollegeFootballData.com, per its terms: shown as part of the site, not offered as a standalone dataset."""
import json, os, sys, glob, re, math
histp, raw, out = sys.argv[1:4]
H = json.load(open(histp, encoding='utf8'))
ids = {}
for i, t in H['teams'].items(): ids.setdefault(t[0], i)
os.makedirs(out, exist_ok=True)
T, CNT, RAT, stat = {}, {}, {}, {'kept': 0, 'other school': 0, 'no school': 0, 'no place': 0}
for f in sorted(glob.glob(os.path.join(raw, 'players_*.json'))):
    y = int(re.search(r'(\d{4})', os.path.basename(f)).group(1))
    rows = []
    for p in json.load(open(f, encoding='utf8')):
        sch = p.get('committedTo')
        if not sch: stat['no school'] += 1; continue
        tid = ids.get(sch)
        if not tid: stat['other school'] += 1; continue
        h = p.get('hometownInfo') or {}
        la, lo = h.get('latitude'), h.get('longitude')
        if la is None or lo is None: stat['no place'] += 1; la = lo = None
        rows.append([p.get('name') or '', p.get('position') or '', p.get('stars') or 0, round((p.get('rating') or 0) * 10000),
                     p.get('ranking') or 0, None if la is None else round(la, 2), None if lo is None else round(lo, 2),
                     p.get('city') or '', p.get('stateProvince') or '', tid])
        stat['kept'] += 1
        c = CNT.setdefault(tid, {}).setdefault(y, [0, 0]); c[0] += 1; c[1] += (p.get('stars') or 0) >= 4
        if p.get('rating'): RAT.setdefault(y, {}).setdefault(tid, []).append(p['rating'])
    rows.sort(key=lambda r: (-r[3], r[0]))
    json.dump(rows, open(os.path.join(out, f'{y}.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
for f in sorted(glob.glob(os.path.join(raw, 'teams_*.json'))):
    y = re.search(r'(\d{4})', os.path.basename(f)).group(1)
    L = json.load(open(f, encoding='utf8'))
    for t in L:
        tid = ids.get(t.get('team'))
        if tid and t.get('rank'): T.setdefault(tid, {})[y] = [t['rank'], round(t.get('points') or 0, 1)]
    if not L and RAT.get(int(y)):  # not ranked yet: estimate
        est = {tid: 1.092 * sum((r * 100 - 70) * math.exp(-(i / 11.5) ** 2) for i, r in enumerate(sorted(R, reverse=True)))
               for tid, R in RAT[int(y)].items()}
        for k, (tid, pt) in enumerate(sorted(est.items(), key=lambda e: -e[1])):
            T.setdefault(tid, {})[y] = [k + 1, round(pt, 1), None, None, 1]
        print(y, 'class ranks estimated for', len(est), 'schools', file=sys.stderr)
for tid, m in T.items():
    for y, row in m.items():
        c = CNT.get(tid, {}).get(int(y))
        n, bc = (c if c and int(y) >= 2002 else (None, None))
        row[2:4] = [n, bc]
        while row and row[-1] is None: row.pop()
json.dump(T, open(os.path.join(out, 'teams.json'), 'w', encoding='utf8'), separators=(',', ':'))
print(stat, 'teams', len(T), file=sys.stderr)
