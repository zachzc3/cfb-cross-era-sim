"""A modeled map of college football fan bases, county by county (an estimate, not a survey).
Usage: python build_fanmap.py <site_dir> <counties-10m.json> <co-est2024-alldata.csv>
- counties-10m.json: us-atlas 3 (https://github.com/topojson/us-atlas, ISC; Census cartographic boundaries), unprojected.
- co-est2024-alldata.csv: Census Bureau county population estimates, July 2024 (public domain).
Every current FBS school (ratings.json's latest season) gets a pull: the geometric mean of the median TV audience of its
games over the last ten seasons on record (tv.json), its median home crowd over the last ten seasons (history.json) and
its weeks in the AP poll over the last 30 (polls.json, plus 15), so schools that fill big stadiums, draw big audiences and
win pull hardest. Within FLOOR miles of campus distance stops mattering, so a metro area splits by pull, not by who is nearest. A school's draw on a county is
    pull^A * (1 / (1 + (miles / D)^K) * (1 if the county is in the school's state else OUT) + NAT)
where miles is from campus (teamloc.json) to the county's center; NAT is the national following every big brand has far from
home. Each county's fans split in proportion to the draws. Writes fanmap.json:
  {"teams": [[id, name, color, pull, est. fan share %, counties led, people in counties led], ...],
   "c": {fips: [population, [[team index, share %], ... top 4]]}, "meta": {...}}
and counties.json, the county map trimmed to what the page draws.
"""
import csv, json, math, os, sys, statistics

site, topo_p, pop_p = sys.argv[1:4]
A, D, K, OUT, NAT, FLOOR = 1.35, 85.0, 2.4, 0.25, 0.004, 70.0   # pull exponent, distance scale (miles), distance falloff, out-of-state factor, national term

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
    pull = (max(tvm, 250.0) * am / 30 * (wk(tid) + 15) * 4) ** (1 / 3)   # geometric mean of TV audience, home crowds, weeks ranked
    teams.append({'id': tid, 'n': r['n'], 'c': r['c'], 'lat': loc[tid][0], 'lon': loc[tid][1], 'st': loc[tid][3], 'pull': pull, 'tv': tvm, 'att': am, 'wk': wk(tid)})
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
idx = {t['id']: i for i, t in enumerate(teams)}
fan = [0.0] * len(teams); led = [0] * len(teams); ledpop = [0] * len(teams); outc = {}
for c in counties:
    if c['st'] in ('AK', 'HI', 'PR', ''): continue
    w = []
    for t in teams:
        d = max(FLOOR, miles(c['lat'], c['lon'], t['lat'], t['lon']))
        w.append((t['pull'] / 1000) ** A * (1 / (1 + (d / D) ** K) * (OUT if t['n'] in ACAD or t['st'] != c['st'] else PRIV if t['n'] in PRIVATE else 1) + NAT))
    tot = sum(w); sh = sorted(((x / tot, i) for i, x in enumerate(w)), reverse=True)
    for s, i in zip(w, range(len(w))): fan[i] += s / tot * c['pop']
    led[sh[0][1]] += 1; ledpop[sh[0][1]] += c['pop']
    outc[c['f']] = [c['pop'], [[i, round(s * 100, 1)] for s, i in sh[:4]]]
P = sum(c['pop'] for c in counties if c['f'] in outc)
out_t = [[t['id'], t['n'], t['c'], round(t['pull']), round(fan[i] / P * 100, 2), led[i], ledpop[i]] for i, t in enumerate(teams)]
json.dump({'teams': out_t, 'c': outc, 'meta': {'season': Y, 'tv': [ty - 9, ty], 'A': A, 'D': D, 'K': K, 'OUT': OUT, 'NAT': NAT, 'FLOOR': FLOOR}},
          open(os.path.join(site, 'fanmap.json'), 'w', encoding='utf8'), separators=(',', ':'))
# the page draws counties and states only
T['objects'] = {k: T['objects'][k] for k in ('counties', 'states')}
json.dump(T, open(os.path.join(site, 'counties.json'), 'w', encoding='utf8'), separators=(',', ':'))
top = sorted(out_t, key=lambda r: -r[4])[:15]
print('fan share:', ', '.join(f'{r[1]} {r[4]}%' for r in top))
print('counties led:', ', '.join(f'{r[1]} {r[5]}' for r in sorted(out_t, key=lambda r: -r[5])[:15]))
