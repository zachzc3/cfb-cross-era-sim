"""Every game of 72 famous rivalries, for the Rivalries tab.
Usage: python build_rivalries.py <history.json> <elo.json> <pollweeks.json> <out rivalries.json>

The game data doesn't say which games are rivalries, so the list below is hand-picked. Every meeting of the two
programs in our game data counts, bowl rematches included (they're marked). For each game: both teams' Elo going in
(lower-division teams count at the Elo's fixed 1250), their AP rank at kickoff (CollegeFootballData and each
season's Wikipedia article; the AP poll began in 1936), whether either team was unbeaten going in, and whether
either finished the season as the final AP #1.

Writes {rivalries: [[name, team A, team B], ...], teams: {id: [name, color]}, games: [[season, date, rivalry,
winner, loser, winner pts, loser pts, winner Elo, loser Elo, winner AP at kickoff, loser AP at kickoff, flags], ...]}
with flags: 1 the winner finished as the AP champion, 2 the loser did, 4 the loser was unbeaten going in (3+ games),
8 the winner was, 16 a bowl or playoff game. Ties list the home team first.
"""
import bisect, datetime, json, sys
from collections import defaultdict

RIV = [('The Game', 'Michigan', 'Ohio State'), ('Iron Bowl', 'Alabama', 'Auburn'), ('Red River Rivalry', 'Texas', 'Oklahoma'),
       ('Army–Navy', 'Army', 'Navy'), ('Notre Dame–USC', 'Notre Dame', 'USC'), ('The Game (Harvard–Yale)', 'Harvard', 'Yale'),
       ('Florida–Georgia', 'Florida', 'Georgia'), ('Florida–Florida State', 'Florida', 'Florida State'), ('Palmetto Bowl', 'Clemson', 'South Carolina'),
       ('Clean, Old-Fashioned Hate', 'Georgia', 'Georgia Tech'), ('Deep South’s Oldest Rivalry', 'Auburn', 'Georgia'),
       ('Third Saturday in October', 'Alabama', 'Tennessee'), ('Alabama–LSU', 'Alabama', 'LSU'), ('Egg Bowl', 'Ole Miss', 'Mississippi State'),
       ('Magnolia Bowl', 'LSU', 'Ole Miss'), ('Florida–Tennessee', 'Florida', 'Tennessee'), ('Miami–Florida State', 'Miami', 'Florida State'),
       ('Civil War / Platypus Trophy', 'Oregon', 'Oregon State'), ('Apple Cup', 'Washington', 'Washington State'), ('USC–UCLA', 'USC', 'UCLA'),
       ('Big Game', 'Stanford', 'California'), ('Territorial Cup', 'Arizona', 'Arizona State'), ('Holy War', 'Utah', 'BYU'),
       ('Paul Bunyan Trophy', 'Michigan', 'Michigan State'), ('Michigan–Notre Dame', 'Michigan', 'Notre Dame'), ('Little Brown Jug', 'Michigan', 'Minnesota'),
       ('Paul Bunyan’s Axe', 'Minnesota', 'Wisconsin'), ('Floyd of Rosedale', 'Iowa', 'Minnesota'), ('Old Oaken Bucket', 'Indiana', 'Purdue'),
       ('Cy-Hawk Trophy', 'Iowa', 'Iowa State'), ('Nebraska–Oklahoma', 'Nebraska', 'Oklahoma'), ('Bedlam', 'Oklahoma', 'Oklahoma State'),
       ('Lone Star Showdown', 'Texas', 'Texas A&M'), ('Border War', 'Kansas', 'Missouri'), ('Sunflower Showdown', 'Kansas', 'Kansas State'),
       ('Pitt–Penn State', 'Pittsburgh', 'Penn State'), ('Backyard Brawl', 'Pittsburgh', 'West Virginia'), ('Commonwealth Cup', 'Virginia', 'Virginia Tech'),
       ('Victory Bell (Duke–UNC)', 'Duke', 'North Carolina'), ('Governor’s Cup (Kentucky–Louisville)', 'Kentucky', 'Louisville'),
       ('Navy–Notre Dame', 'Navy', 'Notre Dame'), ('Army–Notre Dame', 'Army', 'Notre Dame'),
       # added later: new ones go at the end so the page's saved picks (by position) stay right
       ('The Rivalry (Lafayette–Lehigh)', 'Lafayette', 'Lehigh'), ('Ohio State–Penn State', 'Ohio State', 'Penn State'),
       ('Princeton–Yale', 'Princeton', 'Yale'), ('Harvard–Princeton', 'Harvard', 'Princeton'), ('Trustees’ Cup (Cornell–Penn)', 'Cornell', 'Pennsylvania'),
       ('Megaphone Trophy (Michigan State–Notre Dame)', 'Michigan State', 'Notre Dame'), ('Shillelagh Trophy (Purdue–Notre Dame)', 'Purdue', 'Notre Dame'),
       ('Beer Barrel (Kentucky–Tennessee)', 'Kentucky', 'Tennessee'), ('Tennessee–Vanderbilt', 'Tennessee', 'Vanderbilt'),
       ('Golden Boot (Arkansas–LSU)', 'Arkansas', 'LSU'), ('Texas–Arkansas', 'Texas', 'Arkansas'), ('Miami–Florida', 'Miami', 'Florida'),
       ('Catholics vs. Convicts (Miami–Notre Dame)', 'Miami', 'Notre Dame'), ('Oregon–Washington', 'Oregon', 'Washington'),
       ('Colorado–Nebraska', 'Colorado', 'Nebraska'), ('Battle of the Brothers (Utah–Utah State)', 'Utah', 'Utah State'),
       ('Heartland Trophy (Iowa–Wisconsin)', 'Iowa', 'Wisconsin'), ('Land of Lincoln Trophy (Illinois–Northwestern)', 'Illinois', 'Northwestern'),
       ('Alabama–Georgia', 'Alabama', 'Georgia'), ('Iron Skillet (TCU–SMU)', 'TCU', 'SMU'), ('Revivalry (Baylor–TCU)', 'Baylor', 'TCU'),
       ('Keg of Nails (Cincinnati–Louisville)', 'Cincinnati', 'Louisville'), ('Victory Bell (Cincinnati–Miami OH)', 'Cincinnati', 'Miami (OH)'),
       ('Army–Air Force', 'Army', 'Air Force'), ('Navy–Air Force', 'Navy', 'Air Force'), ('South’s Oldest Rivalry (Virginia–UNC)', 'Virginia', 'North Carolina'),
       ('NC State–North Carolina', 'NC State', 'North Carolina'), ('Georgia–South Carolina', 'Georgia', 'South Carolina'),
       ('Clemson–Georgia Tech', 'Clemson', 'Georgia Tech'), ('Illibuck (Illinois–Ohio State)', 'Illinois', 'Ohio State')]

hp, ep, pp, outp = sys.argv[1:5]
H = json.load(open(hp, encoding='utf8')); E = json.load(open(ep, encoding='utf8')); PW = json.load(open(pp, encoding='utf8'))
base = datetime.date.fromisoformat(H['d0']); ebase = datetime.date.fromisoformat(E['d0'])
ID = {}
for k, v in H['teams'].items(): ID.setdefault(v[0], k)
EH = E['h']; ED = {t: [e[0] for e in h] for t, h in EH.items()}
def pre(t, date):
    h = EH.get(t)
    if not h: return 1250
    i = bisect.bisect_left(ED[t], (date - ebase).days) - 1
    return h[i][1] if i >= 0 else 1500
champ = {}
for y, S in PW['polls']['ap'].items():
    if S['w'][-1] != 'Final': continue               # a season still being played has no champion yet
    for t, r in S['t'].items():
        if r[-1] == 1: champ[int(y)] = t

# each team's record going into every game of the season
G = sorted((g for g in H['games'] if g[4] is not None and g[5] is not None), key=lambda g: g[1])
rec = defaultdict(lambda: [0, 0]); before = {}
for i, g in enumerate(G):
    for t in (g[2], g[3]):
        before[(i, t)] = tuple(rec[(t, g[0])])
    if g[4] != g[5]:
        w, l = (g[2], g[3]) if g[4] > g[5] else (g[3], g[2])
        rec[(w, g[0])][0] += 1; rec[(l, g[0])][1] += 1

pair = {}
for i, (n, a, b) in enumerate(RIV):
    pair[frozenset((ID[a], ID[b]))] = i
games, used = [], set()
for i, g in enumerate(G):
    r = pair.get(frozenset((g[2], g[3])))
    if r is None: continue
    date = base + datetime.timedelta(days=g[1])
    hr = g[14] if len(g) > 14 and g[14] else 0; ar = g[15] if len(g) > 15 and g[15] else 0
    if g[4] >= g[5]: w, l, ws, ls, rw, rl = g[2], g[3], g[4], g[5], hr, ar
    else: w, l, ws, ls, rw, rl = g[3], g[2], g[5], g[4], ar, hr
    f = 0
    if ws > ls and champ.get(g[0]) == w: f |= 1
    if champ.get(g[0]) == l: f |= 2
    bw, bl = before[(i, w)], before[(i, l)]
    if bl[1] == 0 and bl[0] >= 3: f |= 4
    if bw[1] == 0 and bw[0] >= 3: f |= 8
    if g[7]: f |= 16
    games.append([g[0], date.isoformat(), r, w, l, ws, ls, pre(w, date), pre(l, date), rw, rl, f])
    used |= {w, l}
teams = {t: [H['teams'][t][0], H['teams'][t][1]] for t in used}
json.dump(dict(rivalries=[[n, ID[a], ID[b]] for n, a, b in RIV], teams=teams, games=games),
          open(outp, 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
from collections import Counter
c = Counter(x[2] for x in games)
print(len(games), 'games;', ', '.join(f'{RIV[k][0]} {v}' for k, v in sorted(c.items(), key=lambda kv: -kv[1])))
