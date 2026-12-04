"""How the NCAA's official records differ from the games as played: vacated wins and forfeits.
Usage: python build_vacated.py <ratings.json> <out vacated.json>
Vacated wins come from Wikipedia's "List of vacated games in NCAA Division I FBS football" (actual wins minus
adjusted wins in each row); a vacated game is neither a win nor a loss. That list leaves out forfeits, so the
NCAA-ordered forfeits are listed below by hand: the forfeiting team takes a loss, its opponent a win.
Writes {team id: {season: [wins, losses, ties] to add}}.
"""
import json, re, sys, gzip, urllib.request, urllib.parse

ratp, outp = sys.argv[1:3]
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
q = urllib.parse.urlencode(dict(action='query', prop='revisions', rvprop='content', rvslots='main', redirects=1,
                                titles='List of vacated games in NCAA Division I FBS football', format='json', formatversion=2))
raw = urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/api.php?' + q, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'}), timeout=60).read()
try: raw = gzip.decompress(raw)
except OSError: pass
text = json.loads(raw)['query']['pages'][0]['revisions'][0]['slots']['main']['content']

rows = json.load(open(ratp, encoding='utf8'))['rows']
ids = {}
for r in rows: ids.setdefault(r['n'], r['id'])
ALT = {'Southern California': 'USC', 'USC': 'USC', 'Ole Miss': 'Ole Miss', 'Miami (FL)': 'Miami', 'Louisiana': 'Louisiana', 'FIU': 'Florida International'}
def clean(v):
    v = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<small>.*?</small>|<br\s*/?>', ' ', v, flags=re.S)
    v = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', v)
    v = re.sub(r'^\s*(?:rowspan|colspan|style|align)[^|]*\|', '', v.strip())
    return v.strip()
REC = re.compile(r'(\d+)\s*[\u2013-]\s*(\d+)(?:\s*[\u2013-]\s*(\d+))?')
table = text[text.index('{| class="wikitable'):]
table = table[:table.index('\n|}')]
out, school, unknown = {}, None, set()
for row in re.split(r'\n\|-[^\n]*', table)[1:]:
    row = row.strip()
    if not row.startswith('|'): continue
    cells = [clean(c) for c in re.split(r'\|\|', row[1:])]
    j = next((k for k, c in enumerate(cells) if re.fullmatch(r'(19|20)\d\d', c)), None)
    if j is None: continue
    if j == 2: school = cells[0]
    a, b = REC.search(cells[j + 1]), REC.search(cells[j + 2])
    if not a or not b: continue
    n = int(a.group(1)) - int(b.group(1))
    name = ALT.get(school, school)
    tid = ids.get(name)
    if tid is None: unknown.add(school); continue
    if n > 0: out.setdefault(tid, {})[cells[j]] = [-n, 0, 0]
# NCAA-ordered forfeits: (season, forfeiting team, [(opponent, result as played: 'W' or 'T')])
FORFEITS = [(1993, 'Alabama', [('Tulane', 'W'), ('Vanderbilt', 'W'), ('Arkansas', 'W'), ('Louisiana Tech', 'W'), ('South Carolina', 'W'),
                               ('Tennessee', 'T'), ('Ole Miss', 'W'), ('Southern Miss', 'W'), ('Mississippi State', 'W')])]
def add(name, y, d):
    a = out.setdefault(ids[name], {}).setdefault(str(y), [0, 0, 0])
    for k in range(3): a[k] += d[k]
for y, team, games in FORFEITS:
    for opp, res in games:
        add(team, y, [-1, 1, 0] if res == 'W' else [0, 1, -1])
        add(opp, y, [1, -1, 0] if res == 'W' else [1, 0, -1])
json.dump(out, open(outp, 'w', encoding='utf8'), separators=(',', ':'))
print(-sum(r[0] for v in out.values() for r in v.values() if r[0] < 0), 'wins vacated or forfeited across', len(out), 'programs; not matched:', sorted(unknown))
