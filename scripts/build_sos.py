"""Strength of schedule and wins above average, per program per season, from elo.json.
Usage: python build_sos.py <elo.json> <ratings.json> <out sos.json>

For every game a top-division program played, take the opponent's Elo going into the game and ask how often an
average top-division team of that season would have won it, at the same site, with the site's fitted Elo odds
(1/(1+10^(-gap/S)), S by decade and 50 Elo of home field: the same table as build_gprob.py and index.html). Wins above average is the program's actual wins (ties count half) minus that expected total:
how many more games it won than an average team would have against the same schedule.

Lower-division opponents have no Elo history of their own; scripts/ratings.py rates them as one pool at 1250, and so
does this. The average team is the mean pre-game Elo of every top-division program's games that season, so the yardstick
moves with the era rather than being a fixed 1500.

Writes {team id: {season: [games, average opponent Elo, expected wins for an average team, actual wins]}}.
"""
import bisect, json, sys
from collections import defaultdict

elop, ratp, outp = sys.argv[1:4]
E = json.load(open(elop, encoding='utf8'))
R = json.load(open(ratp, encoding='utf8'))
# the site's fitted Elo odds: keep in step with ELO_S in build_gprob.py and index.html
ELO_S = {1890: 200, 1900: 210, 1910: 230, 1920: 250, 1930: 260, 1940: 270, 1950: 310, 1960: 310, 1970: 300, 1980: 300,
         1990: 280, 2000: 290, 2010: 290, 2020: 330}
HFA = 50
def scale(y): return ELO_S[max(1890, min(2020, y // 10 * 10))]
FCS_ELO = 1250                                          # scripts/ratings.py rates every lower-division team as one pool at 1250
top = defaultdict(set)                                  # season -> top-division programs
for r in R['rows']: top[r['y']].add(r['id'])
d0 = E['d0']
import datetime
base = datetime.date.fromisoformat(d0)

# each program's timeline: days and Elo after each game; the Elo going into a game is the last one before its day
H = E['h']
days = {t: [e[0] for e in h] for t, h in H.items()}
def pre(t, day):
    h = H.get(t)
    if not h: return FCS_ELO                            # lower-division opponents: the Elo's fixed rating for them
    i = bisect.bisect_left(days[t], day) - 1
    return h[i][1] if i >= 0 else 1500

def season(day):                                         # a season's bowl games are played in January
    d = base + datetime.timedelta(days=day)
    return d.year - 1 if d.month <= 7 else d.year

games = []                                               # (team, season, own pre Elo, opp pre Elo, site, result)
for t, h in H.items():
    for k, e in enumerate(h):
        if len(e) < 6: continue
        day, _, opp, us, them, site = e[:6]
        y = season(day)
        if t not in top[y]: continue
        me = h[k - 1][1] if k else 1500
        op = pre(opp, day)
        games.append((t, y, me, op, site, 1 if us > them else .5 if us == them else 0))

avg = defaultdict(list)
for t, y, me, *_ in games: avg[y].append(me)
avg = {y: sum(v) / len(v) for y, v in avg.items()}

out = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0.0]))
for t, y, me, op, site, res in games:
    adv = HFA if site == 'h' else -HFA if site == 'a' else 0
    p = 1 / (1 + 10 ** (-(avg[y] + adv - op) / scale(y)))
    a = out[t][str(y)]
    a[0] += 1; a[1] += op; a[2] += p; a[3] += res
res = {t: {y: [a[0], round(a[1] / a[0]), round(a[2], 2), a[3]] for y, a in sorted(s.items())} for t, s in out.items()}
json.dump(res, open(outp, 'w', encoding='utf8'), separators=(',', ':'))
print(len(res), 'programs,', len(games), 'games; average team Elo ranges',
      round(min(avg.values())), 'to', round(max(avg.values())))
