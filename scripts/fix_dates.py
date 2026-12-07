"""Put night games on the day they were played, in Eastern time, in data files already built.
Usage: python fix_dates.py <cfbd_dir> <site_dir>
CollegeFootballData gives each game's start in UTC, and build_cfbd.py used to take the date straight from it, so a game
kicking off at 8 p.m. Eastern or later (7 p.m. in winter) landed on the next day. build_cfbd.py now converts to Eastern
time; this script makes the same change in files built before that, without rebuilding them (later steps such as
fix_venues.py and apply_wiki_records.py patch history.json in place). It finds every game whose Eastern date is a day
before its UTC date and moves it in history.json (re-sorted, with gprob.json, which follows its order, reordered to
match), elo.json, tv.json, bowls.json and rivalries.json. Seasons before start times were recorded (every game at
midnight UTC) and games whose time was never set (startTimeTBD) keep their date. Running it twice changes nothing.
"""
import json, os, sys, datetime as dt

cdir, site = sys.argv[1:3]
D0, E0 = dt.date(1869, 1, 1), dt.date(2005, 1, 1)

def nth_sunday(y, m, n):                                   # n-th Sunday of a month (n = -1: the last)
    if n > 0:
        d = dt.date(y, m, 1); d += dt.timedelta((6 - d.weekday()) % 7); return d + dt.timedelta(7 * (n - 1))
    d = dt.date(y, m + 1, 1) - dt.timedelta(1); return d - dt.timedelta((d.weekday() + 1) % 7)
def eastern(u):                                            # UTC datetime -> Eastern date (US daylight saving rules)
    y = u.year
    a, b = (nth_sunday(y, 3, 2), nth_sunday(y, 11, 1)) if y >= 2007 else (nth_sunday(y, 4, 1), nth_sunday(y, 10, -1))
    dst = dt.datetime(a.year, a.month, a.day, 7) <= u < dt.datetime(b.year, b.month, b.day, 6)
    return (u - dt.timedelta(hours=4 if dst else 5)).date()

shift = {}                                                 # (season, home, away, UTC day from 1869) -> Eastern day
for f in sorted(os.listdir(cdir)):
    if not (f.startswith('g') and f.endswith('.json') and f[1:5].isdigit()): continue
    G = json.load(open(os.path.join(cdir, f), encoding='utf8'))
    if not any(g['startDate'][11:19] != '00:00:00' for g in G): continue   # no start times recorded that season
    for g in G:
        if g.get('startTimeTBD'): continue
        u = dt.datetime.fromisoformat(g['startDate'][:19])
        e = eastern(u)
        if e != u.date(): shift[(g['season'], str(g['homeId']), str(g['awayId']), (u.date() - D0).days)] = (e - D0).days
print(len(shift), 'games start after midnight UTC on their Eastern date')
by_pair = {}                                               # (season, {teams}, UTC day) -> Eastern day, for files without home/away
for (s, h, a, d), e in shift.items(): by_pair[(s, frozenset((h, a)), d)] = e
iso = lambda d: (D0 + dt.timedelta(d)).isoformat()

def load(n): return json.load(open(os.path.join(site, n), encoding='utf8'))
def save(n, x): json.dump(x, open(os.path.join(site, n), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)

H = load('history.json'); gp = load('gprob.json'); n = 0
for g in H['games']:
    e = shift.get((g[0], g[2], g[3], g[1]))
    if e is not None: g[1] = e; n += 1
order = sorted(range(len(H['games'])), key=lambda i: (H['games'][i][1], H['games'][i][2]))
H['games'] = [H['games'][i] for i in order]
if len(gp) == len(order): gp = [gp[i] for i in order]
save('history.json', H); save('gprob.json', gp); print('history.json', n)

E = load('elo.json'); n = 0                                # entries [day from 2005, elo, opponent, us, them, h/a/n]
off = (E0 - D0).days
for tid, L in E['h'].items():
    for x in L:
        if len(x) < 3 or not x[2]: continue
        for s in (D0 + dt.timedelta(x[0] + off)).year, (D0 + dt.timedelta(x[0] + off)).year - 1:
            e = by_pair.get((s, frozenset((tid, str(x[2]))), x[0] + off))
            if e is not None: x[0] = e - off; n += 1; break
save('elo.json', E); print('elo.json', n)

T = load('tv.json'); n = 0                                 # rows [season, day from 1869, team, team, ...]
for k in ('rows', 'rat'):
    for r in T.get(k, []):
        e = by_pair.get((r[0], frozenset((r[2], r[3])), r[1]))
        if e is not None: r[1] = e; n += 1
save('tv.json', T); print('tv.json', n)

B = load('bowls.json'); n = 0                              # games [season, 'YYYY-MM-DD', bowl, round, team, team, ...]
for r in B['games']:
    e = by_pair.get((r[0], frozenset((r[4], r[5])), (dt.date.fromisoformat(r[1]) - D0).days))
    if e is not None: r[1] = iso(e); n += 1
save('bowls.json', B); print('bowls.json', n)

R = load('rivalries.json'); n = 0                          # games [season, 'YYYY-MM-DD', rivalry, winner, loser, ...]
for r in R['games']:
    e = by_pair.get((r[0], frozenset((r[3], r[4])), (dt.date.fromisoformat(r[1]) - D0).days))
    if e is not None: r[1] = iso(e); n += 1
save('rivalries.json', R); print('rivalries.json', n)
