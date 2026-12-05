"""Correct stadiums and crowds that the Wikipedia season articles show are wrong (run after build_wiki.py).
Usage: python fix_venues.py <site_dir> <wiki pages.jsonl> <census_dir> [--dry]
build_wiki.py only fills stadiums CollegeFootballData lacks or guessed. Some it has are wrong: a "home" game played in a
big-city stadium (Navy vs Notre Dame 2004 at Giants Stadium, filed at Annapolis; Washington State's Seattle games filed
at Pullman), or a stadium matched to the wrong one of the same name (Kansas State's Memorial Stadium filed at Lawrence,
Indiana's at Terre Haute). For every game, the schedule entries in both teams' season articles are read; where every
entry that names a city puts the game more than 25 km from our stadium, and those entries agree with each other, the
game moves to that stadium: an existing one of that name near that city, else a new one at the city's Census location.
Crowds are replaced the same way, where every article gives one figure and it differs from ours by over 20% (and 3,000).
"""
import json, sys, os, re, math, collections, datetime as dt, unicodedata

sys.argv, extra = sys.argv[:4], sys.argv[4:]
sys.argv.append('--lib')
site, pagesp, cdir = sys.argv[1:4]
DRY = '--dry' in extra

# reuse build_wiki.py's parsing and geocoding without running it
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build_wiki.py'), encoding='utf8').read()
lib = src.split('# ---- index our games by (season, team)')[0]
ns = {'__name__': 'build_wiki_lib', 'sys': sys}
exec(compile(lib.replace("H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))", 'H = None')
                .replace("D0 = dt.date.fromisoformat(H['d0'])", '').replace("venues, G = H['venues'], H['games']", ''), 'build_wiki_lib', 'exec'), ns)
geocode, unlink, fields, ENTRY, MON, city_state, FOREIGN = (ns[k] for k in ('geocode', 'unlink', 'fields', 'ENTRY', 'MON', 'city_state', 'FOREIGN'))

H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
D0 = dt.date.fromisoformat(H['d0']); V, G, T = H['venues'], H['games'], H['teams']
def km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0]); dl = math.radians(b[1] - a[1])
    return 6371 * 2 * math.asin(math.sqrt(math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))
norm = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('stadium', '').replace('field', ''))

byteam = collections.defaultdict(list)
for gi, g in enumerate(G):
    d = D0 + dt.timedelta(days=g[1])
    byteam[(g[0], str(g[2]))].append((gi, d)); byteam[(g[0], str(g[3]))].append((gi, d))

seen = collections.defaultdict(list)     # game -> [(team, stadium, city, st, ll, attendance)]
for ln in open(pagesp, encoding='utf8'):
    p = json.loads(ln); y, me = p['y'], str(p['id']); mine = byteam.get((y, me), [])
    if not mine: continue
    for body in ENTRY.findall(p['text']):
        f = fields(body)
        sc = re.findall(r'\d+', unlink(f.get('score', '')))
        if len(sc) < 2: continue
        pair = sorted(map(int, sc[:2]))
        m = re.match(r'([A-Z][a-z]+)\.?\s+(\d{1,2})', unlink(f.get('date', ''))); d = None
        if m and m.group(1) in MON:
            mo = MON[m.group(1)]
            try: d = dt.date(y + (1 if mo < 7 else 0), mo, int(m.group(2)))
            except ValueError: d = None
        cand = [c for c in mine if sorted(G[c[0]][4:6]) == pair and (d is None or abs((c[1] - d).days) <= 3)]
        if len(cand) > 1 and d is not None: cand = [min(cand, key=lambda c: abs((c[1] - d).days))]
        if len(cand) != 1: continue
        gi = cand[0][0]
        cs = city_state(f.get('site_cityst', f.get('cityst', '')))
        ll = None
        if cs:
            if cs[0].lower() in FOREIGN and not cs[1]: ll = FOREIGN[cs[0].lower()][:2]
            else: ll = geocode(cs[0], cs[1])
        a = re.sub(r'[^\d]', '', unlink(f.get('attend', '')).split('(')[0])
        seen[gi].append((me, unlink(f.get('site_stadium', f.get('stadium', ''))), cs[0] if cs else '', cs[1] if cs else '', ll,
                         int(a) if a and 100 <= int(a) <= 200000 else 0))

byname = collections.defaultdict(list)
for i, v in enumerate(V):
    if v[0] and v[3] is not None: byname[norm(v[0])].append(i)
newv, moved, recrowd, out = {}, [], [], []
for gi, L in seen.items():
    g = G[gi]
    # stadium
    W = [x for x in L if x[4]]
    if W and g[8] >= 0 and V[g[8]][3] is not None:
        here = (V[g[8]][3], V[g[8]][4])
        if all(km(here, x[4]) > 25 for x in W) and all(km(W[0][4], x[4]) <= 25 for x in W):
            stad, city, st, ll = next(((x[1], x[2], x[3], x[4]) for x in W if x[1]), W[0][1:5])
            vi = None
            if stad:
                near = [i for i in byname.get(norm(stad), []) if km((V[i][3], V[i][4]), ll) <= 25]
                if not near:   # "Memorial Stadium" vs "Memorial Stadium (Bloomington, IN)"
                    near = [i for i, v in enumerate(V) if v[3] is not None and v[0] and norm(v[0]).startswith(norm(stad)) and km((v[3], v[4]), ll) <= 25]
                if near: vi = near[0]
            if vi is None and stad and norm(stad) == norm(V[g[8]][0]):
                # the same name somewhere else: trust the article only when its city is the home team's own town
                # (Kansas State's Memorial Stadium in Manhattan, not Kansas's in Lawrence; not Bowman Gray at "Wake Forest")
                hv = T[str(g[2])][3]
                if hv is None or hv < 0 or V[hv][3] is None or km((V[hv][3], V[hv][4]), ll) > 25: continue
            if vi is None:
                k = (stad, city, st)
                if k not in newv:
                    cc = FOREIGN[city.lower()][2] if city.lower() in FOREIGN and not st else 'US'
                    newv[k] = len(V); V.append([stad or city, city, st if cc == 'US' else '', round(ll[0], 4), round(ll[1], 4), cc])
                    if stad: byname[norm(stad)].append(newv[k])
                vi = newv[k]
            moved.append((g[0], T[str(g[2])][0], T[str(g[3])][0], f'{V[g[8]][0]} ({V[g[8]][1]})', f'{V[vi][0]} ({V[vi][1]})', round(km(here, ll))))
            g[8] = vi
            if len(g) > 9: g[9] = 0
    # crowd
    A = {x[5] for x in L if x[5]}
    if len(A) == 1 and len(g) > 10 and g[10]:
        a = A.pop()
        if abs(a - g[10]) > max(3000, .2 * a):
            recrowd.append((g[0], T[str(g[2])][0], T[str(g[3])][0], g[10], a)); g[10] = a

print(len(seen), 'games found in the articles;', len(moved), 'moved to another stadium (', len(newv), 'new stadiums );', len(recrowd), 'crowds corrected')
for x in sorted(moved): print('  moved', *x[:3], ':', x[3], '->', x[4], f'({x[5]} km)')
for x in sorted(recrowd): print('  crowd', *x)
if not DRY:
    json.dump(H, open(os.path.join(site, 'history.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
