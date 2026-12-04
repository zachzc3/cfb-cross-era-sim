"""Turn College Poll Archive team summaries (from fetch_polls.py) into polls.json.
Usage: python build_polls.py <site_dir> <cpa_dir>
Teams with no College Poll Archive page downloaded yet are filled in from the site's own data instead: the final AP poll
(seasonref.json) and each team's AP rank going into every game (history.json), which stand in for the weekly polls.
Writes <site_dir>/polls.json: {team id: {season: [weeks ranked, polls that season, preseason, final, high, low, average]}}
Ranks are 0 for "not ranked" (NR) or "no preseason poll" (N/A); final is -1 while the season is still going (TBD).
"""
import json, sys, os, re, html, glob

site, cpa = sys.argv[1:3]
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
ID = {}
for k, v in H['teams'].items():
    if v[4] or v[0] not in ID: ID[v[0]] = k
ALIAS = {'Miami (FL)': 'Miami', 'Miami (OH)': 'Miami (OH)', 'Southern California': 'USC', 'Mississippi': 'Ole Miss',
         'Louisiana State': 'LSU', 'Brigham Young': 'BYU', 'Texas Christian': 'TCU', 'Southern Methodist': 'SMU',
         'Central Florida': 'UCF', 'Pittsburgh': 'Pittsburgh', 'Hawaii': "Hawai'i", 'San Jose State': 'San José State',
         'Penn': 'Pennsylvania', 'Detroit': 'Detroit Mercy', 'Mississippi State': 'Mississippi State',
         'North Carolina State': 'NC State', 'NC State': 'NC State', 'Louisiana-Lafayette': 'Louisiana', 'UL Lafayette': 'Louisiana',
         'Louisiana-Monroe': 'UL Monroe', 'Texas-El Paso': 'UTEP', 'Texas-San Antonio': 'UTSA', 'Nevada-Las Vegas': 'UNLV',
         'Southern Mississippi': 'Southern Miss', 'Connecticut': 'UConn', 'Massachusetts': 'Massachusetts',
         'Alabama-Birmingham': 'UAB', 'Appalachian State': 'App State', 'Bowling Green State': 'Bowling Green',
         'William & Mary': 'William & Mary', 'Virginia Military Institute': 'VMI', 'Holy Cross': 'Holy Cross',
         'Carnegie Tech': 'Carnegie Mellon', 'Saint Mary\'s (CA)': "Saint Mary's", 'St. Mary\'s (CA)': "Saint Mary's",
         'Tulsa': 'Tulsa', 'Washington State': 'Washington State', 'Sam Houston': 'Sam Houston', 'Coastal Carolina': 'Coastal Carolina'}
num = lambda s: 0 if s in ('NR', 'N/A', '') else -1 if s == 'TBD' else int(s)

out, miss = {}, []
for p in glob.glob(os.path.join(cpa, 'teams', '*.html')):
    t = open(p, encoding='utf8').read()
    m = re.search(r'<title>\s*(.*?) AP Football Poll Summary', t, re.S)
    if not m: continue
    name = html.unescape(m.group(1)).strip()
    tid = ID.get(ALIAS.get(name, name))
    if not tid: miss.append(name); continue
    sec = t[t.index('Seasons Ranked'):] if 'Seasons Ranked' in t else ''
    cells = [html.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', sec, re.S)]
    rows = {}
    for i in range(0, len(cells) - 7, 8):
        r = cells[i:i + 8]
        if not re.fullmatch(r'\d{4}', r[0]): continue
        wk, pct = int(r[1]), int(r[2].rstrip('%') or 0)
        rows[r[0]] = [wk, round(wk * 100 / pct) if pct else 0, num(r[3]), num(r[4]), num(r[5]), num(r[6]), num(r[7])]
    out[tid] = rows
# fallback for teams not downloaded yet
ref = json.load(open(os.path.join(site, 'seasonref.json'), encoding='utf8'))
wk = {}
for g in H['games']:
    if g[0] < 1936: continue
    for tid, rk in ((g[2], g[14] if len(g) > 14 else 0), (g[3], g[15] if len(g) > 15 else 0)):
        wk.setdefault((tid, g[0]), []).append(rk or 0)
fill = 0
for (tid, y), ranks in wk.items():
    if tid in out: continue
    r = ref.get(str(y), {}); fin = (r.get('ap') or {}).get(tid, 0)
    if r.get('apLabel', 'final') != 'final': fin = -1 if any(ranks) else 0
    seen = [x for x in ranks if x] + ([fin] if fin > 0 else [])
    if not seen: continue
    pre = ranks[0] if y >= 1950 else 0
    out.setdefault(tid, {})[str(y)] = [len(seen), len(ranks) + (1 if fin >= 0 else 0), pre, fin, min(seen), max(seen), round(sum(seen) / len(seen))]
    fill += 1
print(fill, 'team-seasons filled in from final polls and pregame ranks', file=sys.stderr)
json.dump(out, open(os.path.join(site, 'polls.json'), 'w'), separators=(',', ':'))
print(len(out), 'teams', sum(len(v) for v in out.values()), 'ranked team-seasons; unmatched:', sorted(miss), file=sys.stderr)
for k in ('333', '87'):
    if k in out: print(H['teams'][k][0], {y: out[k][y] for y in list(out[k])[:3]}, file=sys.stderr)
