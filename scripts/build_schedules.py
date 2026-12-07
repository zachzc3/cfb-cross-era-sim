"""Who plays anyone, anywhere: travel and scheduling numbers for every top-division team-season, for the Schedules tab.
Usage: python build_schedules.py <history.json> <elo.json> <confs.json> <teamloc.json> <pollweeks.json> <out schedules.json>

Home: each team-season's home is the stadium where it played the most home games that season (a team that moved,
or played some home games in a bigger city, is placed where most of them were); with no stadium coordinates that
season, the team's current home (teamloc.json).
True road games: a game the data lists as a home game counts as neutral when it was more than 60 miles from the
host's home and in another state (the 1987 Kickoff Classic, Iowa "at" Tennessee in Giants Stadium, for one).
Miles: as the crow flies, from home to every road and neutral game and back; away games no more than 4 days apart\nchain into one trip (the old road tours), so the trip runs home, first game, second game, ..., home.
Time zones: each stadium's zone from its state (split states by longitude); a game away from home in another zone
counts, and so does how many zones apart it was.
Non-conference: games against teams outside the team's conference that season (every game, for an independent).
Opponent Elo is the opponent's Elo going in; lower-division opponents count at the Elo's fixed 1250.
Major conference: the host's conference at the time, grouped by lineage: SEC; Big Ten (with the Western Conference
before 1953); Big 12 (with the Big 8, Big 7 and Big 6); Pac-12 (with the Pac-10, Pac-8, AAWU and Pacific Coast);
ACC; the Southwest Conference (to 1995); the Big East (1991-2012); and Notre Dame. A "major" opponent is one in
any of them that season.

Writes {groups: [names], teams: {id: [name, color]}, now: {id: conference in the last season}, last: that season, rows: [[season, team, conference, regular-season games, home,
road, neutral, round-trip miles, longest one-way trip, games in another time zone, time zones crossed, non-conference
games, of them home, road, neutral, sum of their opponents' Elo, lower-division opponents, major-conference opponents,
non-conference miles, postseason games, postseason miles, [[group, regular-season road games, neutral, postseason road,
postseason neutral], ...] for every game the team played away from home, regular-season games against Power 6 teams
(SEC, Big Ten, Big 12, Pac-12 through 2023, ACC lineages and Notre Dame), postseason games against them, buy games
(non-conference home games never returned within 4 seasons), of them against lower-division teams, home-and-home
games (home or road), one-way road games (it went and never hosted the return), home games too recent to judge, the
top-division teams it bought, regular-season true road games at teams ranked in the AP poll at kickoff, of them
non-conference, won, tied, at top-10 teams, best of those wins ([rank, opponent, points, opponent points] or 0), the sites (indices into sites) of its
non-conference neutral-site games, how many of them were in its home state, its wins in them (ties count half) and
the sum of those opponents' Elo, regular-season true road games at Power 6 teams, won, tied, every opponent (indices
into opps as one string of ow-character base-36 codes, postseason included), the states (2-letter codes, or a country's)
of its games away from home as one string, postseason included]], ow: code width, opps: [team id, ...], sites: ['City, ST', ...],
brands: the 40 programs with the most AP poll standing since 1936 (26 minus the rank, every week ranked),
met: {team with 10+ top-division seasons since 1936: [[regular-season games, postseason games] against each brand]}}.
"""
import bisect, datetime, json, math, sys
from collections import Counter, defaultdict

hp, ep, cp, lp, pp, outp = sys.argv[1:7]
H = json.load(open(hp, encoding='utf8')); E = json.load(open(ep, encoding='utf8'))
CF = json.load(open(cp, encoding='utf8')); LOC = json.load(open(lp, encoding='utf8'))
V, T = H['venues'], H['teams']
SHIFT = (datetime.date.fromisoformat(E['d0']) - datetime.date.fromisoformat(H['d0'])).days
EH = E['h']; ED = {t: [e[0] for e in h] for t, h in EH.items()}
def elo(t, day):
    h = EH.get(t)
    if not h: return 1250
    i = bisect.bisect_left(ED[t], day - SHIFT) - 1
    return h[i][1] if i >= 0 else 1500

conf = {(int(y), t): c for y, d in CF.items() for c, ids in d.items() for t in ids}
GROUPS = ['SEC', 'Big Ten', 'Big 12', 'Pac-12', 'ACC', 'Southwest', 'Big East', 'Notre Dame']
LINE = {'SEC': 0, 'Big Ten': 1, 'Western': 1, 'Big 12': 2, 'Big 8': 2, 'Big 7': 2, 'Big 6': 2, 'Pac-12': 3, 'Pac-10': 3,
        'Pac-8': 3, 'AAWU': 3, 'Pacific': 3, 'ACC': 4, 'Southwest': 5, 'Big East': 6}
ND = next(k for k, v in T.items() if v[0] == 'Notre Dame')
def group(t, y):
    if t == ND: return 7
    g = LINE.get(conf.get((y, t)))
    if g == 3 and y >= 2024: return None                         # the Pac-12 of 2024-25 was two teams, and its rebuild is not a major
    return g

def miles(a, b):
    r = math.pi / 180; dl = (b[0] - a[0]) * r; dn = (b[1] - a[1]) * r
    h = math.sin(dl / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin(dn / 2) ** 2
    return 7918 * math.asin(math.sqrt(min(1, h)))
TZ = {**{s: -5 for s in 'CT DE DC FL GA IN KY ME MD MA MI NH NJ NY NC OH PA RI SC VT VA WV TN'.split()},
      **{s: -6 for s in 'AL AR IL IA LA MN MS MO OK WI KS NE ND SD TX'.split()},
      **{s: -7 for s in 'AZ CO ID MT NM UT WY'.split()}, **{s: -8 for s in 'CA NV OR WA'.split()}, 'AK': -9, 'HI': -10}
def tz(lat, lon, st):
    z = TZ.get(st)
    if z is None: return round(lon / 15)                         # abroad: by longitude
    if st == 'TN' and lon < -85.3: return -6
    if st == 'KY' and lon < -85.9: return -6
    if st == 'FL' and lon < -85.0: return -6
    if st == 'IN' and lon < -87.0 and (lat < 38.5 or lat > 41.2): return -6
    if st == 'TX' and lon < -104.5: return -7
    if st in ('NE', 'SD', 'KS') and lon < -101: return -7
    if st == 'ID' and lat > 45.5: return -8
    return z

# each team-season's home: the stadium of most of its home games
hc = defaultdict(Counter)
for g in H['games']:
    if not g[6] and g[8] >= 0 and V[g[8]][3] is not None: hc[(g[0], g[2])][g[8]] += 1
def home(t, y):
    c = hc.get((y, t))
    if c:
        v = V[c.most_common(1)[0][0]]; return (v[3], v[4], v[2])
    l = LOC.get(t)
    return (l[0], l[1], l[3]) if l else None

# a game listed as neutral is a home game when it is at the listed home team's own stadium (within 5 miles, or in
# the same city as a stadium it hosted at that season), or in a
# second home city in its state where it was the listed home team against at least 3 different teams within 5 seasons
# (Arkansas in Little Rock, Alabama in Birmingham; not Florida in Jacksonville, where it only ever hosts Georgia, nor
# Colorado in Denver)
hv = defaultdict(list)                                            # (team, city, state) -> [(season, opponent)]
for g in H['games']:
    if not g[7] and g[8] >= 0: hv[(g[2], V[g[8]][1], V[g[8]][2])].append((g[0], g[3]))
def really_home(g):
    y, t, vi = g[0], g[2], g[8]
    if vi < 0 or V[vi][3] is None: return False
    mh = home(t, y)
    if not mh or V[vi][2] != mh[2]: return False
    if miles((V[vi][3], V[vi][4]), mh[:2]) <= 5: return True
    c = hc.get((y, t))
    if c and any(V[v][1] == V[vi][1] for v in c): return True          # the same city as one of its home stadiums that season
    return len({o for z, o in hv.get((t, V[vi][1], V[vi][2]), ()) if abs(z - y) <= 5}) >= 3

# AP rank at kickoff. The poll file lists each season's polls in order without dates, so each season's polls are lined
# up with its calendar weeks (Monday to Sunday, from the week of its first game) by the offset that best fits the
# polls themselves: a ranked team that loses should drop in the next poll and a ranked team that wins should not.
AP = json.load(open(pp, encoding='utf8'))['polls']['ap']
def _align(y, gs):
    S = AP[str(y)]; n = len(S['w']); Tk = S['t']; d0 = min(g[1] for g in gs); d0 -= (d0 + 3) % 7   # 1869-01-01 was a Friday
    nr = lambda t, i: Tk.get(str(t), (0,) * n)[i]
    best = None
    for o in range(-3, 10):
        sc = 0
        for g in gs:
            i = (g[1] - d0) // 7 - o - 1
            if i < 0 or i + 1 >= n or g[4] == g[5]: continue
            w, l = (g[2], g[3]) if g[4] > g[5] else (g[3], g[2])
            if nr(l, i): sc += 1 if not nr(l, i + 1) or nr(l, i + 1) > nr(l, i) else -1
            if nr(w, i) and nr(w, i + 1): sc += 1 if nr(w, i + 1) <= nr(w, i) else -1
        if best is None or sc > best[0]: best = (sc, o)
    return d0, best[1], n - (S['w'][-1] == 'Final'), Tk
_gs = defaultdict(list)
for g in H['games']:
    if len(g) >= 13 and g[12] == 3 and not g[7] and str(g[0]) in AP: _gs[g[0]].append(g)
PA = {y: _align(y, gs) for y, gs in _gs.items()}
def aprank(t, y, day):
    """the team's rank in the last AP poll before the game: 0 unranked, None when no poll was out yet"""
    if y not in PA: return None
    d0, o, n, Tk = PA[y]; i = (day - d0) // 7 - o - 1
    if i < 0 and (i < -1 or o > 0): return None                    # no poll out yet (before 1950 the first came in October)
    return Tk.get(str(t), (0,) * (n + 1))[min(max(i, 0), n - 1)]

R = {}
P6 = {0, 1, 2, 3, 4, 7}                                          # SEC, Big Ten, Big 12, Pac-12, ACC lineages and Notre Dame
def row(y, t):
    k = (y, t)
    if k not in R: R[k] = dict(c=conf.get(k, 'Independent'), G=0, H=0, R=0, N=0, mi=0.0, mx=0.0, tzg=0, tzx=0, nc=0, nh=0, nr=0, nn=0,
                               ne=0.0, nl=0, nm=0, nmi=0.0, pg=0, pmi=0.0, p6=0, p6p=0, v=defaultdict(lambda: [0, 0, 0, 0]),
                               bh=0, bhl=0, hh=0, br=0, pend=0, bo=[], rg=0, rgn=0, rgw=0, rgt=0, rg10=0, rbw=None, ns=[], nst=0, nw=0, ne2=0.0,
                               rp=0, rpw=0, rpt=0, op=set(), st=set())
    return R[k]
SITE = {}                                                         # 'City, ST' -> index, for neutral sites
NCG = []                                                          # non-conference regular-season games on a campus
TRIPS = defaultdict(list)                                         # team -> its games away from home, for chaining trips
met = defaultdict(lambda: defaultdict(lambda: [0, 0]))            # team -> opponent -> [regular-season games, postseason]
for g in H['games']:
    if len(g) < 13 or not g[12]: continue
    if not g[7]:                                                  # a game at the listed visitor's home: the visitor hosted
        sw = [*g[:2], g[3], g[2], g[5], g[4], *g[6:12], ((g[12] & 1) << 1) | ((g[12] & 2) >> 1), *g[13:]]
        if not really_home(g) and really_home(sw): g = sw
    y, day, ht, at = g[0], g[1], g[2], g[3]
    met[ht][at][1 if g[7] else 0] += 1; met[at][ht][1 if g[7] else 0] += 1
    vv = V[g[8]] if g[8] >= 0 and V[g[8]][3] is not None else None
    hh = home(ht, y); neutral = bool(g[6]) and not really_home(g)
    if not neutral and vv and hh and vv[2] != hh[2] and miles((vv[3], vv[4]), hh[:2]) > 60: neutral = True
    for me, op, bit, at_home in ((ht, at, 1, True), (at, ht, 2, False)):
        if not g[12] & bit: continue
        r = row(y, me); mh = home(me, y); away = neutral or not at_home
        r['op'].add(op)
        if away and vv: r['st'].add(vv[2] if vv[2] and len(vv[2]) == 2 else (vv[5] or vv[2] or '')[:2].upper())
        nc = conf.get((y, op)) is None or conf.get((y, op)) != conf.get((y, me))
        TRIPS[me].append([day, y, away, (vv[3], vv[4]) if vv else None, mh, bool(g[7]), nc and not g[7]])
        trip = miles(mh[:2], (vv[3], vv[4])) if away and mh and vv else 0.0
        gi = group(op, y)
        if g[7]:
            r['pg'] += 1
            if gi in P6: r['p6p'] += 1
        else:
            r['G'] += 1; r['mx'] = max(r['mx'], trip)
            if gi in P6: r['p6'] += 1
            if not neutral and not at_home:                 # a true road game: at a ranked team? at a Power 6 team?
                k = aprank(op, y, day); sm = g[5] - g[4]
                if gi in P6: r['rp'] += 1; r['rpw'] += sm > 0; r['rpt'] += sm == 0
                if k:
                    r['rg'] += 1; r['rgn'] += nc; r['rg10'] += k <= 10
                    r['rgw'] += sm > 0; r['rgt'] += sm == 0
                    if sm > 0 and (r['rbw'] is None or k < r['rbw'][0]): r['rbw'] = [k, op, g[5], g[4]]
            kind = 'N' if neutral else 'H' if at_home else 'R'; r[kind] += 1
            if away and mh and vv:
                d = abs(tz(vv[3], vv[4], vv[2]) - tz(mh[0], mh[1], mh[2]))
                if d: r['tzg'] += 1; r['tzx'] += d
            if nc:
                r['nc'] += 1; r['n' + kind.lower()] += 1; r['ne'] += elo(op, day) if g[12] & (3 - bit) else 1250
                if not g[12] & (3 - bit): r['nl'] += 1
                if gi is not None: r['nm'] += 1
                if kind == 'N':                                           # a non-conference neutral-site game
                    r['ne2'] += elo(op, day) if g[12] & (3 - bit) else 1250
                    sm = (g[4] - g[5]) * (1 if at_home else -1); r['nw'] += (sm > 0) + (sm == 0) / 2
                    if vv:
                        r['nst'] += bool(mh and vv[2] and vv[2] == mh[2])
                        c = f"{vv[1]}, {vv[2] or vv[5]}"
                        if c not in SITE: SITE[c] = len(SITE)
                        r['ns'].append(SITE[c])
        if away and gi is not None: r['v'][gi][(2 if g[7] else 0) + (1 if neutral else 0)] += 1
    if not g[7] and not neutral and (conf.get((y, ht)) is None or conf.get((y, ht)) != conf.get((y, at))): NCG.append((y, ht, at, g[12]))

# miles: a road trip runs home -> game -> home, except that away games no more than 4 days apart chain into one trip
# (the old barnstorming tours: home -> first game -> second game -> ... -> home); each leg is charged to the game it
# leads to, and the trip home to the trip's last game
for t, L in TRIPS.items():
    L.sort(key=lambda x: x[0]); pos = last = None
    def charge(x, m):
        r = R[(x[1], t)]
        if x[5]: r['pmi'] += m
        else:
            r['mi'] += m
            if x[6]: r['nmi'] += m
    for x in L:
        day, y, away, v, mh = x[:5]
        if not away or not v or not mh:
            if pos and last: charge(last, miles(pos, last[4][:2]))
            pos = last = None; continue
        if pos and day - last[0] <= 4: charge(x, miles(pos, v))
        else:
            if pos: charge(last, miles(pos, last[4][:2]))
            charge(x, miles(mh[:2], v))
        pos, last = v, x
    if pos and last: charge(last, miles(pos, last[4][:2]))

# buy games: a non-conference home game whose visitor never hosted the home team within 4 seasons either way (no
# return game); a home-and-home has the return. Games in the last 3 seasons not yet returned are pending, since
# the return may still be on the schedule. Lower-division visitors count as buys (they almost never host).
hosted = defaultdict(set)                                         # (host, visitor) -> seasons
for y, h, a, f in NCG: hosted[(h, a)].add(y)
LAST = max(x[0] for x in NCG)
for y, h, a, f in NCG:
    back = any(abs(z - y) <= 4 for z in hosted.get((a, h), ()))
    for me, at_home, bit in ((h, True, 1), (a, False, 2)):
        if not f & bit: continue
        r = R[(y, me)]
        if back: r['hh'] += 1
        elif y > LAST - 3 and f & (3 - bit): r['pend'] += at_home            # pending home games only
        elif at_home:
            r['bh'] += 1
            if not f & 2: r['bhl'] += 1
            else: r['bo'].append(a)
        else: r['br'] += 1

# brands: the 40 programs with the most AP poll standing since 1936 (each week ranked earns 26 minus the rank)
bs = Counter()
for y, S in AP.items():
    for t, rk in S['t'].items(): bs[t] += sum(26 - r for r in rk if r)
BRANDS = [t for t, _ in bs.most_common(40)]

OPX = {}                                                          # opponent id -> index into opps
rows = []
for (y, t), r in sorted(R.items()):
    if not r['G']: continue
    rows.append([y, t, r['c'], r['G'], r['H'], r['R'], r['N'], round(r['mi']), round(r['mx']), r['tzg'], r['tzx'], r['nc'], r['nh'],
                 r['nr'], r['nn'], round(r['ne']), r['nl'], r['nm'], round(r['nmi']), r['pg'], round(r['pmi']),
                 [[k, *x] for k, x in sorted(r['v'].items())], r['p6'], r['p6p'], r['bh'], r['bhl'], r['hh'], r['br'], r['pend'], r['bo'],
                 r['rg'], r['rgn'], r['rgw'], r['rgt'], r['rg10'], r['rbw'] or 0,
                 r['ns'], r['nst'], r['nw'], round(r['ne2']), r['rp'], r['rpw'], r['rpt'],
                 sorted(OPX.setdefault(o, len(OPX)) for o in r['op']), ''.join(sorted(r['st']))])
# opponents as fixed-width base-36 codes in one string per row (half the size of a list of numbers)
OW = 2 if len(OPX) <= 36 ** 2 else 3
b36 = lambda n: ''.join('0123456789abcdefghijklmnopqrstuvwxyz'[n // 36 ** k % 36] for k in range(OW - 1, -1, -1))
for x in rows: x[43] = ''.join(b36(i) for i in x[43])
teams = {t: [T[t][0], T[t][1]] for t in {x[1] for x in rows} | set(BRANDS) if t in T}
last = max(int(y) for y in CF)
now = {t: c for (y, t), c in conf.items() if y == last}
now[ND] = 'Independent'
seasons = Counter(x[1] for x in rows if x[0] >= 1936)
mt = {t: [met[t][b] if b in met[t] else [0, 0] for b in BRANDS] for t, n in seasons.items() if n >= 10}
json.dump(dict(ow=OW, opps=list(OPX), sites=list(SITE),groups=GROUPS, teams=teams, now=now, last=last, brands=BRANDS, met=mt, rows=rows), open(outp, 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print(len(rows), 'team-seasons;', len(mt), 'teams with brand meetings')
