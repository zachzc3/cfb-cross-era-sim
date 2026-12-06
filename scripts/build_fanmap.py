"""A modeled map of college football fan bases, county by county (an estimate, not a survey).
Usage: python build_fanmap.py <site_dir> <counties-10m.json> <co-est2024-alldata.csv> <wiki_views.json>
- counties-10m.json: us-atlas 3 (https://github.com/topojson/us-atlas, ISC; Census cartographic boundaries), unprojected.
- co-est2024-alldata.csv: Census Bureau county population estimates, July 2024 (public domain).
- wiki_views.json: fetch_wiki_views.py's monthly English Wikipedia pageviews of each program's football article.
Two parts. SIZE: every current FBS school (ratings.json's latest season) gets a popularity index, the geometric mean of
four signals over recent seasons: Wikipedia pageviews of its football article (2016-2025), the median TV audience of its
games (last ten seasons, tv.json), its median home crowd (last ten seasons, history.json) and its weeks in the AP poll
(last 30 seasons, plus 15). Its share of the country's fans is that index to the power G, normalized; G is set so the
16 biggest hold about half of all fans, as TJ Altimore's 2022 study found. SPREAD: a school's fans are split between a
national following, spread by population everywhere, and a local base around campus, spread by population times
    1 / (1 + (miles / D)^K)   (distance counted as at least FLOOR miles, so a metro area isn't decided by who is nearest)
times OUT outside the school's state (private schools get PRIV of the in-state edge, service academies none). The national
part runs from 12% to 55% of a school's fans, by how national its interest is: Wikipedia and TV audiences high for its
home crowds (Notre Dame) means national; big crowds, modest audiences (a regional power) means local. Each county's fans
split in proportion to every school's fans living there. Writes fanmap.json:
  {"teams": [[id, name, color, popularity index, fan share %, counties led, people in counties led, national %, Wikipedia pageviews a year], ...],
   "c": {fips: [population, [[team index, share %], ... top 4]]}, "meta": {...}}
and counties.json, the county map trimmed to what the page draws.
"""
import csv, json, math, os, sys, statistics

site, topo_p, pop_p, wiki_p = sys.argv[1:5]
D, K, OUT, FLOOR = 85.0, 2.4, 0.25, 70.0   # distance scale (miles), distance falloff, out-of-state factor, distance floor (miles)
D2, K2 = 700.0, 1.5                         # the national following still thins with distance, far more slowly
WV = json.load(open(wiki_p, encoding='utf8'))

R = json.load(open(os.path.join(site, 'ratings.json'), encoding='utf8'))['rows']
Y = max(r['y'] for r in R)
fbs = {r['id']: r for r in R if r['y'] == Y}
loc = json.load(open(os.path.join(site, 'teamloc.json'), encoding='utf8'))
tv = json.load(open(os.path.join(site, 'tv.json'), encoding='utf8'))['rows']
ty = max(r[0] for r in tv)
aud = {}
for r in tv:
    if r[0] <= ty - 10 or r[4] is None: continue
    for t in (r[2], r[3]): aud.setdefault(t, []).append(r[4])
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))['games']
att = {}
for g in H:                                           # home attendance (not neutral sites), last ten seasons
    if g[0] > Y - 10 and not g[6] and g[10] and g[10] > 0: att.setdefault(g[2], []).append(g[10])
AP = json.load(open(os.path.join(site, 'polls.json'), encoding='utf8'))
def wk(tid): return sum(v[0] for y, v in AP.get(tid, {}).items() if int(y) > Y - 30)   # weeks in the AP poll, last 30 seasons
teams = []
for tid, r in fbs.items():
    if tid not in loc: print('no location for', r['n']); continue
    v = aud.get(tid, [])
    tvm = statistics.median(v) if len(v) >= 5 else 350.0          # thousands of viewers; few games on record: a small school
    am = statistics.median(att[tid]) if len(att.get(tid, [])) >= 5 else 20000.0
    wiki = sum(WV[tid]['m'].values()) / max(1, len(WV[tid]['m'])) * 12 if tid in WV else 20000.0   # pageviews a year
    teams.append({'id': tid, 'n': r['n'], 'c': r['c'], 'lat': loc[tid][0], 'lon': loc[tid][1], 'st': loc[tid][3], 'tv': max(tvm, 250.0), 'att': am, 'wk': wk(tid), 'wiki': wiki})
# popularity index: geometric mean of the four signals, each over its average across schools
SIG = ('wiki', 'tv', 'att', 'wk')
lg = {k: [math.log(t[k] + (15 if k == 'wk' else 0)) for t in teams] for k in SIG}
mu = {k: sum(v) / len(v) for k, v in lg.items()}; sd = {k: statistics.pstdev(v) for k, v in lg.items()}
for i, t in enumerate(teams):
    t['pop_ix'] = math.exp(sum(lg[k][i] - mu[k] for k in SIG) / 4)
    t['natz'] = ((lg['wiki'][i] - mu['wiki']) / sd['wiki'] + (lg['tv'][i] - mu['tv']) / sd['tv']) / 2 - (lg['att'][i] - mu['att']) / sd['att']
order = sorted(range(len(teams)), key=lambda i: teams[i]['natz'])
for r_, i in enumerate(order): teams[i]['lam'] = 0.12 + 0.43 * r_ / (len(teams) - 1)   # national part of its fans, by rank
def shares(G):
    w = [t['pop_ix'] ** G for t in teams]; s_ = sum(w); return [x / s_ for x in w]
lo, hi = 0.1, 20.0
for _ in range(60):                                  # bisect G so the top 16 hold half the fans
    G = (lo + hi) / 2
    if sum(sorted(shares(G), reverse=True)[:16]) < 0.5: lo = G
    else: hi = G
for t, sh in zip(teams, shares(G)): t['size'] = sh
print(len(teams), 'FBS teams in', Y)

# county centers from the topology (mean of each county's outline points)
T = json.load(open(topo_p, encoding='utf8'))
sc, tr = T['transform']['scale'], T['transform']['translate']
arcs = []
for a in T['arcs']:
    x = y = 0; pts = []
    for dx, dy in a: x += dx; y += dy; pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
    arcs.append(pts)
def ring_pts(ring):
    out = []
    for i in ring: out += arcs[i] if i >= 0 else arcs[~i][::-1]
    return out
STFIPS = {}
for g in T['objects']['states']['geometries']: STFIPS[g['id']] = g['properties']['name']
ABBR = {'Alabama':'AL','Alaska':'AK','Arizona':'AZ','Arkansas':'AR','California':'CA','Colorado':'CO','Connecticut':'CT','Delaware':'DE','District of Columbia':'DC','Florida':'FL','Georgia':'GA','Hawaii':'HI','Idaho':'ID','Illinois':'IL','Indiana':'IN','Iowa':'IA','Kansas':'KS','Kentucky':'KY','Louisiana':'LA','Maine':'ME','Maryland':'MD','Massachusetts':'MA','Michigan':'MI','Minnesota':'MN','Mississippi':'MS','Missouri':'MO','Montana':'MT','Nebraska':'NE','Nevada':'NV','New Hampshire':'NH','New Jersey':'NJ','New Mexico':'NM','New York':'NY','North Carolina':'NC','North Dakota':'ND','Ohio':'OH','Oklahoma':'OK','Oregon':'OR','Pennsylvania':'PA','Rhode Island':'RI','South Carolina':'SC','South Dakota':'SD','Tennessee':'TN','Texas':'TX','Utah':'UT','Vermont':'VT','Virginia':'VA','Washington':'WA','West Virginia':'WV','Wisconsin':'WI','Wyoming':'WY','Puerto Rico':'PR'}
pops = {}
with open(pop_p, encoding='latin-1') as f:
    for row in csv.DictReader(f):
        if row['SUMLEV'] == '050': pops[row['STATE'] + row['COUNTY']] = int(row['POPESTIMATE2024'])
counties = []
for g in T['objects']['counties']['geometries']:
    rings = g['arcs'] if g['type'] == 'Polygon' else [r for p in g['arcs'] for r in p]
    pts = ring_pts(rings[0]) if g['type'] == 'Polygon' else [q for r in rings for q in ring_pts(r)]
    lon = sum(p[0] for p in pts) / len(pts); lat = sum(p[1] for p in pts) / len(pts)
    st = ABBR.get(STFIPS.get(g['id'][:2], ''), '')
    counties.append({'f': g['id'], 'lat': lat, 'lon': lon, 'st': st, 'pop': pops.get(g['id'])})
# Connecticut's 2024 estimates use planning regions, not the old counties: spread the state total by the 2020 split
CT20 = {'09001': 957419, '09003': 899498, '09005': 185186, '09007': 164245, '09009': 864835, '09011': 268555, '09013': 149788, '09015': 116418}
ct_tot = sum(v for k, v in pops.items() if k.startswith('09'))
for c in counties:
    if c['pop'] is None and c['f'] in CT20: c['pop'] = round(ct_tot * CT20[c['f']] / sum(CT20.values()))
miss = [c['f'] for c in counties if c['pop'] is None]
if miss: print('no population for', len(miss), 'counties, e.g.', miss[:5])
for c in counties: c['pop'] = c['pop'] or 0

def miles(a1, o1, a2, o2):
    p1, p2 = math.radians(a1), math.radians(a2); dp = p2 - p1; dl = math.radians(o2 - o1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))

ACAD = {'Army', 'Navy', 'Air Force'}                   # service academies draw nationally, with no home-state edge
PRIVATE = {'Notre Dame', 'USC', 'Stanford', 'Northwestern', 'Vanderbilt', 'Duke', 'Wake Forest', 'Boston College', 'Syracuse',
           'Miami', 'TCU', 'SMU', 'Baylor', 'Rice', 'Tulane', 'Tulsa', 'BYU', 'Liberty'}
PRIV = 0.8                                           # state loyalty runs mostly to public universities: private schools get part of the edge
US = [c for c in counties if c['st'] not in ('AK', 'HI', 'PR', '')]
loc_w, nat_w = [], []                                # each school's local and national pull on each county
for t in teams:
    row, row2 = [], []
    for c in US:
        d = max(FLOOR, miles(c['lat'], c['lon'], t['lat'], t['lon']))
        row2.append(1 / (1 + (d / D2) ** K2))
        row.append(1 / (1 + (d / D) ** K) * (OUT if t['n'] in ACAD or t['st'] != c['st'] else PRIV if t['n'] in PRIVATE else 1))
    den = sum(w * c['pop'] for w, c in zip(row, US)) or 1
    loc_w.append([w / den for w in row])
    den2 = sum(w * c['pop'] for w, c in zip(row2, US)); nat_w.append([w / den2 for w in row2])
led = [0] * len(teams); ledpop = [0] * len(teams); outc = {}
for j, c in enumerate(US):
    f = [t['size'] * (t['lam'] * nat_w[i][j] + (1 - t['lam']) * loc_w[i][j]) for i, t in enumerate(teams)]   # fans per resident
    tot = sum(f); sh = sorted(((x / tot, i) for i, x in enumerate(f)), reverse=True)
    led[sh[0][1]] += 1; ledpop[sh[0][1]] += c['pop']
    outc[c['f']] = [c['pop'], [[i, round(x * 100, 1)] for x, i in sh[:4]]]
out_t = [[t['id'], t['n'], t['c'], round(t['pop_ix'] * 100), round(t['size'] * 100, 2), led[i], ledpop[i], round(t['lam'] * 100), round(t['wiki'])] for i, t in enumerate(teams)]
json.dump({'teams': out_t, 'c': outc, 'meta': {'season': Y, 'tv': [ty - 9, ty], 'G': round(G, 2), 'D': D, 'K': K, 'D2': D2, 'K2': K2, 'OUT': OUT, 'PRIV': PRIV, 'FLOOR': FLOOR}},
          open(os.path.join(site, 'fanmap.json'), 'w', encoding='utf8'), separators=(',', ':'))
# the page draws counties and states only
T['objects'] = {k: T['objects'][k] for k in ('counties', 'states')}
json.dump(T, open(os.path.join(site, 'counties.json'), 'w', encoding='utf8'), separators=(',', ':'))
top = sorted(out_t, key=lambda r: -r[4])[:15]
print('G', round(G, 2)); print('fan share:', ', '.join(f'{r[1]} {r[4]}%' for r in top))
print('counties led:', ', '.join(f'{r[1]} {r[5]}' for r in sorted(out_t, key=lambda r: -r[5])[:15]))
