"""Each game's pregame win chance from Elo, for Team history's biggest upsets and losses as a favorite.
Usage: python build_gprob.py <site_dir>
Reads history.json (the games) and elo.json (each team's Elo after every game, h[team] = [[day, elo, opp, us, them, h/a/n], ...],
with entries with no opponent for the offseason pull toward 1500). A team's Elo going into a game is its last entry before it;
the home team gets ratings.json's home-field edge (hfaElo). Writes gprob.json: a list aligned with history.json's games, the
home team's chance in percent (0-100), or -1 when either team has no Elo for that game. A school with no Elo series
(a lower-division team) is taken at 1250, as elsewhere on the site.
"""
import json, os, sys, datetime as dt
site = sys.argv[1]
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
E = json.load(open(os.path.join(site, 'elo.json'), encoding='utf8'))
M = json.load(open(os.path.join(site, 'ratings.json'), encoding='utf8')).get('meta', {})
HFA = M.get('hfaElo', 55); LOW = 1250
off = (dt.date.fromisoformat(H['d0']) - dt.date.fromisoformat(E['d0'])).days    # history day + off = elo day
pre = {}                                                                      # (team, elo day, opp) -> Elo going in
for t, L in E['h'].items():
    last = None
    for e in L:
        if len(e) > 2: pre[(t, e[0], e[2])] = last
        last = e[1]
out, n = [], 0
for g in H['games']:
    d = g[1] + off
    a = next((pre[(g[2], d + k, g[3])] for k in (0, -1, 1) if (g[2], d + k, g[3]) in pre), None)
    b = next((pre[(g[3], d + k, g[2])] for k in (0, -1, 1) if (g[3], d + k, g[2]) in pre), None)
    # a team with no Elo series at all (lower-division schools) is taken at 1250, as the site does elsewhere
    if a is None and g[2] not in E['h']: a = LOW
    if b is None and g[3] not in E['h']: b = LOW
    if a is None or b is None: out.append(-1); continue
    out.append(round(100 / (1 + 10 ** (-(a - b + (0 if g[6] else HFA)) / 400)))); n += 1
json.dump(out, open(os.path.join(site, 'gprob.json'), 'w'), separators=(',', ':'))
print(len(out), 'games;', n, 'with both Elos; hfa', HFA)
