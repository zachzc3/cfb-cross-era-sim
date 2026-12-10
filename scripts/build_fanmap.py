"""A modeled map of college football fan bases, county by county (an estimate, not a survey).
Usage: python build_fanmap.py <site_dir> <counties-10m.json> <co-est2024-alldata.csv> <wiki_views.json> <catholic.json> <county_births.json> [teams.json] [lds.json]
- teams.json (optional): CollegeFootballData's teams, for stadium capacities (a full stadium's crowd counts up to FULL more).
- counties-10m.json: us-atlas 3 (https://github.com/topojson/us-atlas, ISC; Census cartographic boundaries), unprojected.
- co-est2024-alldata.csv: Census Bureau county population estimates, July 2024 (public domain).
- wiki_views.json: fetch_wiki_views.py's monthly English Wikipedia pageviews of each program's football article.
- catholic.json: {county FIPS: Catholic Church adherents as a share of population}, from the 2020 U.S. Religion Census
  (ASARB; 2020_USRC_Group_Detail.xlsx, sheet "2020 Group by County"). Not redistributed here; only the fan estimates are.
- lds.json: {county FIPS: Church of Jesus Christ of Latter-day Saints adherents as a share of population}, from the same
  Religion Census sheet (group 151). Not redistributed either.
- county_births.json: build_county_births.py's share of each county's residents born in each state or abroad (2024 ACS
  public use microdata by PUMA, split to counties by 2020 tract populations; Census Bureau, public domain).
SIZE: every current FBS school (ratings.json's latest season) gets a popularity index, a weighted geometric mean of four
signals, each against the average school: Wikipedia pageviews of its football article (2016-2025, counted double), its
adjusted regular-season TV draw (every season, tv.json; see tv_draw), its median home crowd (last ten seasons, history.json; counted double) and
its weeks in the AP poll since 1936 (plus 30; counted half), since fandom is passed down; a school that moved up to the top division
recently counts at its weekly rate per top-division season, up to WKUP times its weeks. Its share of fans is that index to the power G,
normalized, G set so the 16 biggest hold about half of all fans. For the 16 schools in TJ Altimore's 2022 estimate (as
reported by Sports Illustrated), the share is the geometric mean of the index's and his.
SPREAD: a school's fans split between a national following and a local base. The local base spreads by population times
    1 / (1 + (miles / D')^K)   (distance counted as at least FLOOR miles, so a metro area isn't decided by who is nearest;
    D' = D x (fan share / 1%)^SB, never under D: a big program's local base is statewide)
plus a home core (HC of the local base, by 1 / (1 + (miles / DH)^3) around campus, thinning by sqrt(HP / people) in a
campus county of more than HP people), times OUT outside the school's state (private schools get PRIV of the in-state edge, service academies none). The national
following spreads by population times 1 / (1 + (miles / d2)^K2), where d2 runs from D2 to D2 * R2 miles the more national
the school; for Catholic universities (Notre Dame, Boston College) it is instead weighted by each county's Catholic share ^ CB,
with half strength at CD2 miles, and makes up at least LAMC of their fans; their local base leans the same way
((Catholic share / mean) ^ CBL) and reaches only as far as their local fans alone would (northern Indiana, not all of it).
PRIVATE schools' alumni scatter: at least PN of their fans are national (Syracuse aside, upstate New York's own team).
BYU's national following is weighted by each county's Latter-day Saints share ^ LB.
How national: Wikipedia interest beyond what its home crowds predict (least-squares residual of log views on log crowd);
the national part is 0.30 + 0.35 x that, between LAM0 and LAM1, at most G5LAM for a school with no AP-poll history, rising to
LAM1 at NATWK poll weeks (Notre Dame and the service academies aside). IN STATE: at least INSTATE of a school's local
base lives in its own state (a big city across the line, like Cincinnati for Kentucky, does not outweigh home). TRANSPLANTS: KEEP of a county's residents born in another
state still root for that state's teams: they bring its fan mix (its counties' mix, by population); people born abroad
take up the local mix, and ADOPT of the transplants who drop their old team take up the local mix's in-state schools only
(squared, so mostly its leading one: Mohave County's Californians go to Arizona State, not USC). METRO: within
MR miles of a county of MPOP+ people across a state line, a county gets MEDGE of that state's home edge, and all of it for
a school in that big county itself, which counts those suburbs as home (Northern Kentucky is Cincinnati's suburbs: Ohio
State is second there, and Cincinnati about even with Louisville). NEAR CAMPUS: within NEAR[0] miles of campus a state line costs a
school nothing, fading to the full OUT by NEAR[1] miles (West Virginia in southwestern Pennsylvania, Ole Miss in Memphis). IN-STATE MOVERS: INM x min(1, people / PM) of a county's residents born in its own state bring the
rest of the state's mix (cities draw from every corner of their state). Every school then keeps its
size. Each county's fans split in proportion to every school's fans living there. Writes fanmap.json:
  {"teams": [[id, name, color, popularity index x100, fan share %, counties led, people in counties led, national %,
              Wikipedia pageviews a year], ...],
   "c": {fips: [population, [[team index, share %], ... top 4]]}, "meta": {...}}
and counties.json, the county map trimmed to what the page draws.
"""
import csv, datetime, json, math, os, sys, statistics

site, topo_p, pop_p, wiki_p, cath_p, births_p = sys.argv[1:7]
teams_p = sys.argv[7] if len(sys.argv) > 7 else None   # CollegeFootballData teams.json, for stadium capacities
lds_p = sys.argv[8] if len(sys.argv) > 8 else None     # {county FIPS: Latter-day Saints adherents / population}
D, K, OUT, FLOOR = 85.0, 2.4, 0.4, 25.0    # distance scale (miles), distance falloff, out-of-state factor, distance floor (miles)
HC, DH = 0.15, 10.0                         # home core: share of the local base packed around campus (students, staff, alumni), its scale (miles)
D2, R2, K2 = 400.0, 6.0, 1.5                # the national following thins with distance far more slowly: half strength at
                                            # 400 miles for the most local school, 2,400 for the most national
LAM0, LAM1, LAMC = 0.12, 0.55, 0.88        # national part of a school's fans, least to most national; Catholic universities
WV = json.load(open(wiki_p, encoding='utf8'))
CATH = json.load(open(cath_p, encoding='utf8'))   # {county FIPS: Catholic adherents / population}, 2020 U.S. Religion Census
CATHOLIC, CB, CD2 = {'Notre Dame', 'Boston College'}, 0.6, 700.0    # Catholic universities: national following by Catholic
                                    # share ^ CB, half strength at CD2 miles (the Catholic Northeast and Midwest, not every Catholic county)
ACAD = {'Army', 'Navy', 'Air Force'}                   # service academies draw nationally, with no home-state edge
PRIVATE = {'Notre Dame', 'USC', 'Stanford', 'Northwestern', 'Vanderbilt', 'Duke', 'Wake Forest', 'Boston College', 'Syracuse',
           'Miami', 'TCU', 'SMU', 'Baylor', 'Rice', 'Tulane', 'Tulsa', 'BYU', 'Liberty'}
HP = 350000.0                       # metro campuses: the core thins in a campus county of more people than this
SB = 0.2                            # a big program's local base reaches further: D x (fan share / 1%) ^ SB, never under D
INM, PM = 0.3, 1e6                  # in-state movers: share INM x min(1, county people / PM) of residents born in the
                                    # state carry the whole state's fan mix (cities draw people from every corner of their state)
G5LAM, NATWK = 0.2, 600.0           # how national a school can be: G5LAM, rising to LAM1 at NATWK weeks in the AP poll
ADOPT = 0.5                         # newcomers who drop their old team: this share take up the local mix's in-state schools
NEAR = (40.0, 100.0)                # within NEAR[0] miles of campus a state line costs a school nothing, fading by NEAR[1]
MPOP, MR, MEDGE = 500000, (20.0, 45.0), 0.3   # within MR[0] miles of a county of MPOP+ people across a state line, a
                                    # county gets MEDGE of that state's home edge too, fading out by MR[1] miles
INSTATE = 0.6                       # at least this share of a school's local base lives in its own state
FULL = 0.25                         # a stadium that is full every week turns fans away: its crowd counts up to FULL more
WKUP = 3.0                          # most a recent arrival's AP weeks are scaled up
KEEP = 0.6                          # transplants: share of people born in another state who still root for that state's teams
PN = 0.55                           # private schools (not the Catholic ones): at least this national part, their alumni scattered
CBL = 1.5                           # a Catholic university's local base leans toward Catholic counties too: (Catholic share / mean) ^ CBL
LB = 1.0                            # BYU's national following leans toward Latter-day Saints counties: weight (LDS share + 0.01) ^ LB
for _k in ('HC', 'DH', 'D', 'K', 'OUT', 'FLOOR', 'D2', 'R2', 'K2', 'LAM0', 'LAM1', 'LAMC', 'CB', 'CD2', 'KEEP', 'HP', 'SB', 'INM', 'PM', 'WKUP', 'G5LAM', 'NATWK', 'FULL', 'INSTATE', 'ADOPT', 'MEDGE', 'LB', 'PN', 'CBL'):   # FM_<name>=value overrides, for tuning
# Settings were checked against Google Trends' 2004-2026 search interest by TV market for eight big programs (a private
# check, not an input: Notre Dame's following is spread wider and leans less on Catholic share, the most national
# programs reach further).
    if os.environ.get('FM_' + _k): globals()[_k] = float(os.environ['FM_' + _k])
LDS = json.load(open(lds_p, encoding='utf8')) if lds_p else {}
LDSU = {'BYU'}
BIRTHS = json.load(open(births_p))  # {county FIPS: [[birthplace (state index, 52 abroad), share of residents], ...]}

R = json.load(open(os.path.join(site, 'ratings.json'), encoding='utf8'))['rows']
Y = max(r['y'] for r in R)
fbs = {r['id']: r for r in R if r['y'] == Y}
loc = json.load(open(os.path.join(site, 'teamloc.json'), encoding='utf8'))
tv = json.load(open(os.path.join(site, 'tv.json'), encoding='utf8'))['rows']
ty = max(r[0] for r in tv)
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))['games']
def tv_draw(rows, H):
    """Adjusted TV draw, the model the page's Fanbase tab fits (tvAdjFit): log audience = both teams' draws + network and
    time slot + season + how highly ranked both teams were (AP, going in) + conference title game + weekday, least squares
    with each team's draw pulled toward average (ridge 2). Regular season, every season and network on record. Returns
    {team: (draw, games)}, the draw a log against the average team."""
    G = {(g[1], g[2], g[3]): g for g in H}
    D0 = datetime.date(1869, 1, 1)
    ix = {}
    def i_(k): return ix.setdefault(k, len(ix))
    rk = lambda x: (26 - x) / 25 if 1 <= x <= 25 else 0
    slot = lambda h: '?' if h is None else 'n' if h < 14 else 'a' if h < 18 else 'p' if h < 21 else 'l'
    F, y = [], []
    for r in rows:
        if not r[4] or r[8]: continue
        g = G.get((r[1], r[2], r[3])); fa = rk(g[14] if g and len(g) > 14 else 0); fb = rk(g[15] if g and len(g) > 15 else 0)
        d = D0 + datetime.timedelta(r[1]); an = {r[2], r[3]} == {'349', '2426'}          # Army-Navy is not a title game
        c = [(i_('t' + r[2]), 1), (i_('t' + r[3]), 1), (i_('c' + (r[5] or '?') + slot(r[6])), 1), (i_('s%d' % r[0]), 1), (i_('xr'), fa + fb), (i_('xb'), min(fa, fb))]
        if g and ('championship' in (g[11] or '').lower() or (g[6] and not an and d.month == 12)): c.append((i_('kccg'), 1))
        if d.weekday() != 5: c.append((i_('xw'), 1))
        F.append(c); y.append(math.log(r[4]))
    p = len(ix); A = [[0.0] * p for _ in range(p)]; v = [0.0] * p
    for c, yy in zip(F, y):
        for i, a in c:
            v[i] += a * yy
            for k, b in c: A[i][k] += a * b
    for k, i in ix.items(): A[i][i] += 2 if k[0] == 't' else 0.01
    for j in range(p):                                  # Cholesky
        d = math.sqrt(max(A[j][j] - sum(A[j][k] ** 2 for k in range(j)), 1e-9)); A[j][j] = d
        for i in range(j + 1, p): A[i][j] = (A[i][j] - sum(A[i][k] * A[j][k] for k in range(j))) / d
    for i in range(p): v[i] = (v[i] - sum(A[i][k] * v[k] for k in range(i))) / A[i][i]
    for i in reversed(range(p)): v[i] = (v[i] - sum(A[k][i] * v[k] for k in range(i + 1, p))) / A[i][i]
    n = {}
    for c in F:
        for i, _ in c[:2]: n[i] = n.get(i, 0) + 1
    return {k[1:]: (v[i], n.get(i, 0)) for k, i in ix.items() if k[0] == 't'}
TVD = tv_draw(tv, H)
att = {}
for g in H:                                           # home attendance (not neutral sites), last ten seasons
    if g[0] > Y - 10 and not g[6] and g[10] and g[10] > 0: att.setdefault(g[2], []).append(g[10])
AP = json.load(open(os.path.join(site, 'polls.json'), encoding='utf8'))
fbsy = {}                                             # seasons each school played in the top division since 1936
for g in H:
    if g[0] >= 1936 and len(g) > 12:
        if g[12] & 1: fbsy.setdefault(g[2], set()).add(g[0])
        if g[12] & 2: fbsy.setdefault(g[3], set()).add(g[0])
NY = Y - 1935
def wk(tid):                                          # weeks in the AP poll since 1936: fandom is passed down. A school that
    w = sum(v[0] for y, v in AP.get(tid, {}).items()) # moved up recently (App State, JMU) counts at its rate per top-division
    return w * min(WKUP, max(1.0, NY / max(1, len(fbsy.get(tid, ())))))   # season, up to WKUP times its weeks
CAP = {}                                              # home stadium capacity
if teams_p:
    for t_ in json.load(open(teams_p, encoding='utf8')):
        c_ = (t_.get('location') or {}).get('capacity')
        if c_: CAP[str(t_['id'])] = c_
_d = sorted(b for b, n in TVD.values() if n >= 3)
TV_LOW = math.exp(_d[len(_d) // 10])        # the 10th percentile of teams with a draw
teams = []
for tid, r in fbs.items():
    if tid not in loc: print('no location for', r['n']); continue
    b, n = TVD.get(tid, (0, 0))
    tvm = math.exp(b) if n >= 3 else TV_LOW                       # adjusted draw; under 3 games: a small school
    am = statistics.median(att[tid]) if len(att.get(tid, [])) >= 5 else 20000.0
    cp = CAP.get(tid)
    if cp: am *= 1 + FULL * min(1.0, max(0.0, (am / cp - 0.85) / 0.15))   # 85% full: as is; 100%: FULL more
    wiki = sum(WV[tid]['m'].values()) / max(1, len(WV[tid]['m'])) * 12 if tid in WV else 20000.0   # pageviews a year
    teams.append({'id': tid, 'n': r['n'], 'c': r['c'], 'lat': loc[tid][0], 'lon': loc[tid][1], 'st': loc[tid][3], 'tv': max(tvm, TV_LOW), 'att': am, 'wk': wk(tid), 'wiki': wiki})
# popularity index: geometric mean of the four signals, each over its average across schools
SIG = ('wiki', 'tv', 'att', 'wk')
WT = {'wiki': 2, 'tv': 1, 'att': 2, 'wk': 0.5}   # Wikipedia and home crowds, the most direct measures of interest and of
                                                 # fans, count double; AP weeks (past success, which can outrun a fan base) half
lg = {k: [math.log(t[k] + (30 if k == 'wk' else 0)) for t in teams] for k in SIG}
mu = {k: sum(v) / len(v) for k, v in lg.items()}; sd = {k: statistics.pstdev(v) for k, v in lg.items()}
for i, t in enumerate(teams):
    t['pop_ix'] = math.exp(sum(WT[k] * (lg[k][i] - mu[k]) for k in SIG) / sum(WT.values()))
# how national: Wikipedia interest beyond what its home crowds predict (least-squares residual of log views on log crowd)
mx = mu['att']; my = mu['wiki']
slope = sum((lg['att'][i] - mx) * (lg['wiki'][i] - my) for i in range(len(teams))) / sum((x - mx) ** 2 for x in lg['att'])
for i, t in enumerate(teams): t['natz'] = lg['wiki'][i] - my - slope * (lg['att'][i] - mx)
for t in teams: t['lam'] = min(LAM1, max(LAM0, 0.30 + 0.35 * t['natz']))   # national part of its fans
for t in teams:                  # a national following takes a long record of national relevance: without one, a big Wikipedia
    if t['n'] not in ('Notre Dame', 'Army', 'Navy', 'Air Force'):   # residual is mostly a small stadium or one famous moment
        t['lam'] = min(t['lam'], G5LAM + (LAM1 - G5LAM) * min(1.0, t['wk'] / NATWK))   # (Marshall's film, Cincinnati's playoff
    # year). Notre Dame and the service academies are national by nature
NAT_CAP = {'California': 0.30}   # its article's views include general "California football" traffic, so its national part
for t in teams:                  # looks far bigger than a school with its crowds and record has: held to a regional level
    if t['n'] in NAT_CAP: t['lam'] = min(t['lam'], NAT_CAP[t['n']])
for t in teams:                                      # a Catholic university's national following is its Catholic one
    if t['n'] in CATHOLIC: t['lam'] = max(t['lam'], LAMC)
for t in teams:
    if t['n'] in PRIVATE and t['n'] not in CATHOLIC | {'Syracuse'}: t['lam'] = max(t['lam'], PN)   # (Syracuse is upstate
    # New York's own team, the region's state school in all but name)
for t in teams: t['d2'] = D2 * R2 ** ((t['lam'] - LAM0) / (LAM1 - LAM0))   # and how far it reaches
def shares(G):
    w = [t['pop_ix'] ** G for t in teams]; s_ = sum(w); return [x / s_ for x in w]
lo, hi = 0.1, 20.0
for _ in range(60):                                  # bisect G so the top 16 hold half the fans
    G = (lo + hi) / 2
    if sum(sorted(shares(G), reverse=True)[:16]) < 0.5: lo = G
    else: hi = G
for t, sh in zip(teams, shares(G)): t['size'] = sh
if os.environ.get('FM_SIG'):
    for t in teams:
        if t['n'] in os.environ['FM_SIG'].split(','): print(t['n'], {k: round(t[k]) for k in SIG}, round(t['pop_ix'], 2), round(t['lam'], 2))
# TJ Altimore's 2022 estimates (millions of fans) for the 16 biggest, from his study as reported by Sports Illustrated:
# each of those schools' share is the geometric mean of the index's and his (his 16 taken as half of all fans), renormalized
ALT = {'Ohio State': 11.26, 'Notre Dame': 8.21, 'Texas': 7.82, 'Penn State': 6.36, 'Michigan': 6.26, 'Florida': 5.89, 'Oregon': 5.45,
       'Alabama': 5.34, 'Wisconsin': 4.57, 'USC': 4.46, 'LSU': 4.02, 'Georgia': 3.99, 'Texas A&M': 3.87, 'Stanford': 3.45,
       'Auburn': 3.27, 'Tennessee': 3.27}
ALT_SKIP = {'Stanford'}   # left out: his count follows its alumni and brand nationwide, not fans near home (Cal outdraws it)
altT = 2 * sum(ALT.values())
for t in teams:
    if t['n'] in ALT and t['n'] not in ALT_SKIP: t['size'] = math.sqrt(t['size'] * ALT[t['n']] / altT)
tot = sum(t['size'] for t in teams)
for t in teams: t['size'] /= tot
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

PRIV = 0.8                                           # state loyalty runs mostly to public universities: private schools get part of the edge
US = [c for c in counties if c['st'] not in ('AK', 'HI', 'PR', '')]
cmean = sum(CATH.get(c['f'], 0) * c['pop'] for c in US) / sum(c['pop'] for c in US)
big = [c for c in US if c['pop'] >= MPOP]          # a big county's suburbs across a state line share its media and its teams
metro = [{} for _ in US]                             # county -> {state: how much of that state's home edge it gets}
for j, c in enumerate(US):
    for b in big:
        if b['st'] == c['st']: continue
        dm = miles(c['lat'], c['lon'], b['lat'], b['lon'])
        if dm < MR[1]:
            f = min(1.0, (MR[1] - dm) / (MR[1] - MR[0]))
            metro[j][b['st']] = max(metro[j].get(b['st'], 0), MEDGE * f); metro[j][b['f']] = f   # the city's own school: all of it
loc_w, nat_w = [], []                                # each school's local and national pull on each county
for t in teams:
    row, row2, rowh = [], [], []
    home = min(US, key=lambda c: miles(c['lat'], c['lon'], t['lat'], t['lon']))   # the campus's county
    dl = D * max(1.0, ((t['size'] * (1 - t['lam']) / 0.007 if t['n'] in CATHOLIC else t['size'] / 0.01)) ** SB)   # a Catholic
    # university's reach goes by its local fans alone: most of its following is national (Notre Dame's local base is northern Indiana's)
    for c in US:
        d = max(FLOOR, miles(c['lat'], c['lon'], t['lat'], t['lon']))
        row2.append(1 / (1 + (d / CD2) ** K2) * (CATH.get(c['f'], 0) / cmean) ** CB if t['n'] in CATHOLIC else 1 / (1 + (d / t['d2']) ** K2))
        st_f = OUT if t['n'] in ACAD or t['st'] != c['st'] else PRIV if t['n'] in PRIVATE else 1
        mf = max(metro[len(row)].get(t['st'], 0), metro[len(row)].get(home['f'], 0)) if t['st'] != c['st'] and t['n'] not in ACAD else 0
        nr = (NEAR[1] - d) / (NEAR[1] - NEAR[0]) if t['st'] != c['st'] and t['n'] not in ACAD else 0   # near campus,
        mf = max(mf, min(1.0, nr))                                                 # a state line matters less (Morgantown and Pittsburgh)
        if mf: st_f = OUT + mf * ((PRIV if t['n'] in PRIVATE else 1) - OUT)   # (Northern Kentucky: Cincinnati's, so Ohio State's)
        lf = (LDS.get(c['f'], 0) + 0.01) ** LB if t['n'] in LDSU and LDS else 1
        if lf != 1: row2[-1] *= lf
        if CBL and t['n'] in CATHOLIC: st_f *= (CATH.get(c['f'], 0) / cmean) ** CBL
        row.append(1 / (1 + (d / dl) ** K) * st_f); rowh.append(1 / (1 + (max(5.0, miles(c['lat'], c['lon'], t['lat'], t['lon'])) / DH) ** 3) * st_f)
    den = sum(w * c['pop'] for w, c in zip(row, US)) or 1; denh = sum(w * c['pop'] for w, c in zip(rowh, US)) or 1
    hc = HC * (0.5 if t['n'] in PRIVATE else 1) * min(1.0, math.sqrt(HP / max(home['pop'], 1)))   # private schools' alumni scatter
    # nationally: half the core. In a big metro the campus community is a small part of the county: the core thins
    lw = [(1 - hc) * w / den + hc * wh / denh for w, wh in zip(row, rowh)]
    home_w = [1.0 if c['st'] == t['st'] else max(metro[j].get(t['st'], 0), metro[j].get(home['f'], 0)) for j, c in enumerate(US)]   # its state, and its big
    ins = sum(w * c['pop'] * h for w, c, h in zip(lw, US, home_w))                 # cities' suburbs over the line: its home base
    if INSTATE and t['n'] not in ACAD and 0 < ins < INSTATE:                        # at least INSTATE: a school's local fans live
        k_in, k_out = INSTATE / ins, (1 - INSTATE) / (1 - ins)                      # mostly in its own state, even beside bigger
        lw = [w * (h * k_in + (1 - h) * k_out) for w, h in zip(lw, home_w)]          # cities across the line (Kentucky, Cincinnati)
    if os.environ.get('FM_SIG') and t['n'] in os.environ['FM_SIG'].split(','): print(t['n'], 'local base in state', round(ins, 2))
    loc_w.append(lw)
    den2 = sum(w * c['pop'] for w, c in zip(row2, US)); nat_w.append([w / den2 for w in row2])
F = [[t['size'] * (t['lam'] * nat_w[i][j] + (1 - t['lam']) * loc_w[i][j]) for i, t in enumerate(teams)] for j in range(len(US))]   # fans per resident
# transplants (where each county's residents were born, ACS microdata by PUMA): people born in another state bring that
# state's fan mix (its counties' mix, weighted by population); people born abroad take up the local one
ABBR2 = ['AL','AK','AZ','AR','CA','CO','CT','DE','DC','FL','GA','HI','ID','IL','IN','IA','KS','KY','LA','ME','MD','MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ','NM','NY','NC','ND','OH','OK','OR','PA','RI','SC','SD','TN','TX','UT','VT','VA','WA','WV','WI','WY']
SI = {a: i for i, a in enumerate(ABBR2)}
stmix = {}
for j, c in enumerate(US):
    s0 = SI.get(c['st'])
    if s0 is None: continue
    m = stmix.setdefault(s0, [0.0] * (len(teams) + 1))
    for i in range(len(teams)): m[i] += F[j][i] * c['pop']
    m[-1] += c['pop']
sttot = stmix                                        # each state's fans by school, and its people (last)
stmix = {k: [x / v[-1] for x in v[:-1]] for k, v in sttot.items() if v[-1]}
F2 = []; tshare = []
for j, c in enumerate(US):
    s0 = SI.get(c['st']); bm = BIRTHS.get(c['f'])
    if not bm or s0 is None: F2.append(F[j]); continue
    other = [(b, w) for b, w in bm if b < 51 and b != s0 and b in stmix]; tb = sum(w for _, w in other); tshare.append(tb)
    mi = INM * min(1.0, c['pop'] / PM) * sum(w for b, w in bm if b == s0)   # in-state movers
    ad = ADOPT * (1 - KEEP) * tb                     # newcomers who drop their old team take up the local mix's in-state
    own = [F[j][i] ** 2 if t['st'] == c['st'] and t['n'] not in ACAD else 0 for i, t in enumerate(teams)]   # schools (Mohave's
    # Californians: ASU, not USC; the service academies draw nationally, not from their state)
    so = sum(own); own = [x * sum(F[j]) / so for x in own] if so else F[j]
    rp = sttot[s0][-1] - c['pop']                    # in-state movers come from the rest of the state: its mix without this county
    rest = [(sttot[s0][i] - F[j][i] * c['pop']) / rp for i in range(len(teams))] if rp > 0 else F[j]
    F2.append([(1 - KEEP * tb - mi - ad) * F[j][i] + KEEP * sum(w * stmix[b][i] for b, w in other) + mi * rest[i]
               + ad * own[i] for i in range(len(teams))])
for i, t in enumerate(teams):                        # each school keeps its size: transplants move its fans, they don't add any
    tot = sum(F2[j][i] * c['pop'] for j, c in enumerate(US)); k = t['size'] / tot if tot else 0
    for j in range(len(US)): F2[j][i] *= k
print(len(tshare), 'counties with birthplaces; median born in another state', round(sorted(tshare)[len(tshare) // 2], 3))
led = [0] * len(teams); ledpop = [0] * len(teams); outc = {}
for j, c in enumerate(US):
    f = F2[j]
    tot = sum(f); sh = sorted(((x / tot, i) for i, x in enumerate(f)), reverse=True)
    led[sh[0][1]] += 1; ledpop[sh[0][1]] += c['pop']
    outc[c['f']] = [c['pop'], [[i, round(x * 100, 1)] for k, (x, i) in enumerate(sh) if k < 4 or x >= 0.006]]   # top 4, then every share of 0.6%+ for the one-team view
out_t = [[t['id'], t['n'], t['c'], round(t['pop_ix'] * 100), round(t['size'] * 100, 2), led[i], ledpop[i], round(t['lam'] * 100), round(t['wiki'])] for i, t in enumerate(teams)]
json.dump({'teams': out_t, 'c': outc, 'meta': {'season': Y, 'tv': [ty - 9, ty], 'G': round(G, 2), 'D': D, 'K': K, 'CB': CB, 'CD2': CD2, 'KEEP': KEEP, 'births': 2024, 'D2': D2, 'R2': R2, 'K2': K2, 'LAM': [LAM0, LAM1], 'LAMC': LAMC, 'WT': WT, 'OUT': OUT, 'HC': HC, 'DH': DH, 'PRIV': PRIV, 'FLOOR': FLOOR, 'HP': HP, 'SB': SB, 'INM': INM, 'PM': PM, 'G5LAM': G5LAM, 'NATWK': NATWK, 'FULL': FULL, 'INSTATE': INSTATE, 'ADOPT': ADOPT, 'MEDGE': MEDGE, 'NEAR': NEAR, 'WKUP': WKUP, 'PN': PN, 'LB': LB, 'CBL': CBL}},
          open(os.path.join(site, 'fanmap.json'), 'w', encoding='utf8'), separators=(',', ':'))
# the page draws counties and states only
T['objects'] = {k: T['objects'][k] for k in ('counties', 'states')}
json.dump(T, open(os.path.join(site, 'counties.json'), 'w', encoding='utf8'), separators=(',', ':'))
top = sorted(out_t, key=lambda r: -r[4])[:15]
print('G', round(G, 2)); print('fan share:', ', '.join(f'{r[1]} {r[4]}%' for r in top))
print('counties led:', ', '.join(f'{r[1]} {r[5]}' for r in sorted(out_t, key=lambda r: -r[5])[:15]))
