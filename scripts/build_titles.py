"""National championships for the trophy icons.
Usage: python build_titles.py <site_dir> <ncaa.json> <claims.json>
  ncaa.json   [[season, [champion, ...]], ...] from https://www.ncaa.com/history/football/fbs
  claims.json [[school, wiki article, [seasons]], ...] from the "Claims by school" table of Wikipedia's
              "College football national championships in NCAA Division I FBS"
Writes <site_dir>/titles.json: {team id: {"n": [NCAA-listed seasons], "c": [seasons only the school claims]}}
"""
import json, sys, os

site, ncaa_p, claims_p = sys.argv[1:4]
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
ID = {v[0]: k for k, v in H['teams'].items() if v[4]}          # ever-top-division schools by name
ALIAS = {'Southern California': 'USC', 'Miami (Fla.)': 'Miami', 'Miami (FL)': 'Miami', 'Brigham Young': 'BYU',
         'Texas Christian': 'TCU', 'Mississippi': 'Ole Miss', 'Penn St.': 'Penn State', 'Florida St.': 'Florida State',
         'Ohio St.': 'Ohio State', 'Michigan St.': 'Michigan State', 'Georgia Tech.': 'Georgia Tech',
         'Penn': 'Pennsylvania', 'Detroit': 'Detroit Mercy'}
def tid(n):
    n = ALIAS.get(n, n)
    if n not in ID: raise SystemExit(f'no team for {n!r}')
    return ID[n]

out = {}
for y, champs in json.load(open(ncaa_p, encoding='utf8')):
    for c in champs:
        if c != 'None selected': out.setdefault(tid(c), {'n': [], 'c': []})['n'].append(y)
for school, _, years in json.load(open(claims_p, encoding='utf8')):
    t = out.setdefault(tid(school), {'n': [], 'c': []})
    t['c'] += [y for y in years if y not in t['n']]
for t in out.values(): t['n'].sort(); t['c'].sort()
json.dump(out, open(os.path.join(site, 'titles.json'), 'w'), separators=(',', ':'))
print(len(out), 'teams', sum(len(t['n']) for t in out.values()), 'NCAA-listed', sum(len(t['c']) for t in out.values()), 'claimed only', file=sys.stderr)
for k in ('333', '87', '30', '2390', '2116'):
    if k in out: print(H['teams'][k][0], out[k], file=sys.stderr)
