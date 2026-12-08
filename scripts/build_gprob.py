"""Each game's pregame win chance from Elo, for the upset lists, the conference wheel and Team history.
Usage: python build_gprob.py <site_dir> [--fit]
Reads history.json (the games) and elo.json (each team's Elo after every game, h[team] = [[day, elo, opp, us, them, h/a/n], ...],
with entries with no opponent for the offseason pull toward 1500). A team's Elo going into a game is its last entry before it.
The chance is 1/(1+10^(-(gap + home field)/S)): S by decade (ELO_S) and HFA Elo of home field, both fitted by maximum
likelihood to every game between two top-division teams (ratings.json's team-seasons). The textbook S = 400 and 55 of home
field made underdogs look too likely: they won 27.0% of those games while 400/55 expected 32.2%; this table expects 27.4%.
Elo also called games more surely in the early years (S about 200 before 1910, 300 since 1950). index.html has the same
table (ELO_S, ELO_HFA): keep them in step. With --fit it refits S by decade and home field, prints them and stops.
Writes gprob.json: a list aligned with history.json's games, the home team's chance in percent (0-100, to one decimal), or -1 when either
team has no Elo for that game. A school with no Elo series (a lower-division team) is taken at 1250, as elsewhere on the site.
"""
import json, math, os, sys, datetime as dt
ELO_S = {1890: 200, 1900: 210, 1910: 230, 1920: 250, 1930: 260, 1940: 270, 1950: 310, 1960: 310, 1970: 300, 1980: 300,
         1990: 280, 2000: 290, 2010: 290, 2020: 330}
HFA = 50; LOW = 1250
def scale(y): return ELO_S[max(1890, min(2020, y // 10 * 10))]

site = sys.argv[1]; fit = '--fit' in sys.argv
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
E = json.load(open(os.path.join(site, 'elo.json'), encoding='utf8'))
off = (dt.date.fromisoformat(H['d0']) - dt.date.fromisoformat(E['d0'])).days    # history day + off = elo day
pre = {}                                                                      # (team, elo day, opp) -> Elo going in
for t, L in E['h'].items():
    last = None
    for e in L:
        if len(e) > 2: pre[(t, e[0], e[2])] = last
        last = e[1]
def elos(g):
    d = g[1] + off
    a = next((pre[(g[2], d + k, g[3])] for k in (0, -1, 1) if (g[2], d + k, g[3]) in pre), None)
    b = next((pre[(g[3], d + k, g[2])] for k in (0, -1, 1) if (g[3], d + k, g[2]) in pre), None)
    return a, b

if fit:
    R = json.load(open(os.path.join(site, 'ratings.json'), encoding='utf8'))['rows']; TOP = {(r['y'], r['id']) for r in R}
    G = []
    for g in H['games']:
        if g[4] is None or g[5] is None or (g[0], g[2]) not in TOP or (g[0], g[3]) not in TOP: continue
        a, b = elos(g)
        if a is None or b is None: continue
        G.append((g[0], a - b, 0 if g[6] else 1, 1 if g[4] > g[5] else 0 if g[4] < g[5] else .5))
    def ll(S, h, L):
        s = 0
        for y, d, home, w in L:
            p = min(max(1 / (1 + 10 ** (-(d + h * home) / S)), 1e-9), 1 - 1e-9); s += w * math.log(p) + (1 - w) * math.log(1 - p)
        return s
    h = max(range(30, 110, 5), key=lambda h: ll(290, h, G))
    out = {}
    for dec in range(1860, 2030, 10):
        L = [x for x in G if dec <= x[0] < dec + 10]
        if len(L) >= 200: out[dec] = max(range(150, 460, 10), key=lambda S: ll(S, h, L))
    print('home field', h); print('ELO_S', out); sys.exit()

out, n = [], 0
for g in H['games']:
    a, b = elos(g)
    # a team with no Elo series at all (lower-division schools) is taken at 1250, as the site does elsewhere
    if a is None and g[2] not in E['h']: a = LOW
    if b is None and g[3] not in E['h']: b = LOW
    if a is None or b is None: out.append(-1); continue
    v = round(100 / (1 + 10 ** (-(a - b + (0 if g[6] else HFA)) / scale(g[0]))), 1)
    out.append(int(v) if v == int(v) else v); n += 1
json.dump(out, open(os.path.join(site, 'gprob.json'), 'w'), separators=(',', ':'))
print(len(out), 'games;', n, 'with both Elos; home field', HFA)
