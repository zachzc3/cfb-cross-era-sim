"""Turn CollegeFootballData downloads into the site's data files.
Usage: python build_cfbd.py <cfbd_dir> <site_dir> <ratings_games_dir>
Writes:
  <site_dir>/history.json   every game with at least one FBS (top-division) team, 1869-2026
                            (an overtime game has a 14th field: the tied score after regulation; known 2001 on)
  <site_dir>/confs.json     each season's conferences and their top-division members
                            row: season, day, home, away, home pts, away pts, neutral, postseason, venue, venue estimated, attendance, note, division flags (1 home top-div, 2 away)
  <ratings_games_dir>/<year>.json + teams.json   1869-2026 input for ratings.py
"""
import json, sys, os, datetime as dt

cdir, site, rdir = sys.argv[1:4]
teams_raw = json.load(open(os.path.join(cdir, 'teams.json'), encoding='utf8'))
venues_raw = json.load(open(os.path.join(cdir, 'venues.json'), encoding='utf8'))
D0 = dt.date(1869, 1, 1)

vidx, venues = {}, []
def add_venue(key, name, city, state, lat, lon, country):
    if key in vidx: return vidx[key]
    vidx[key] = len(venues)
    venues.append([name or '', city or '', state or '', round(lat, 4) if lat is not None else None, round(lon, 4) if lon is not None else None, country or ''])
    return vidx[key]

def nth_sunday(y, m, n):                     # n-th Sunday of a month (n = -1: the last)
    if n > 0:
        d = dt.date(y, m, 1); d += dt.timedelta((6 - d.weekday()) % 7); return d + dt.timedelta(7 * (n - 1))
    d = dt.date(y, m + 1, 1) - dt.timedelta(1); return d - dt.timedelta((d.weekday() + 1) % 7)
def game_date(g, timed):                     # the day a game was played, in Eastern time. startDate is UTC; in seasons
    u = dt.datetime.fromisoformat(g['startDate'][:19])   # with no start times (all midnight), or with startTimeTBD,
    if not timed or g.get('startTimeTBD'): return u.date()   # it holds only the date
    y = u.year
    a, b = (nth_sunday(y, 3, 2), nth_sunday(y, 11, 1)) if y >= 2007 else (nth_sunday(y, 4, 1), nth_sunday(y, 10, -1))
    dst = dt.datetime(a.year, a.month, a.day, 7) <= u < dt.datetime(b.year, b.month, b.day, 6)
    return (u - dt.timedelta(hours=4 if dst else 5)).date()

for v in venues_raw:
    add_venue(v['id'], v.get('name'), v.get('city'), v.get('state'), v.get('latitude'), v.get('longitude'), v.get('countryCode'))

T = {}
for t in teams_raw:
    loc = t.get('location') or {}
    hv = None
    if loc.get('venueId') in vidx: hv = vidx[loc['venueId']]
    elif loc.get('latitude') is not None:
        hv = add_venue(('team', t['id']), loc.get('name'), loc.get('city'), loc.get('state'), loc.get('latitude'), loc.get('longitude'), loc.get('countryCode'))
    T[t['id']] = dict(name=t['school'], color=(t.get('color') or '#666666').lstrip('#'), alt=(t.get('alternateColor') or '').lstrip('#'), hv=hv)

logos = set(f[:-4] for f in os.listdir(os.path.join(site, 'logos')))
games, everfbs, seen_names = [], set(), {}
by_year = {}
confs = {}   # season -> conference -> FBS team ids
for y in range(1869, 2027):
    p = os.path.join(cdir, f'g{y}.json')
    if not os.path.exists(p): print('missing', y, file=sys.stderr); continue
    G = json.load(open(p, encoding='utf8'))
    timed = any(g['startDate'][11:19] != '00:00:00' for g in G)
    for g in G:
        if g.get('homePoints') is None or g.get('awayPoints') is None: continue
        hf, af = g.get('homeClassification') == 'fbs', g.get('awayClassification') == 'fbs'
        if not (hf or af): continue
        h, a = g['homeId'], g['awayId']
        for f, i, c in ((hf, h, g.get('homeConference')), (af, a, g.get('awayConference'))):
            if f and c and c != 'FBS Independents': confs.setdefault(g['season'], {}).setdefault(c, set()).add(str(i))
        if hf: everfbs.add(h)
        if af: everfbs.add(a)
        for i, n in ((h, g['homeTeam']), (a, g['awayTeam'])):
            seen_names.setdefault(i, n)
        d = game_date(g, timed)
        v, est = -1, 0
        if g.get('venueId') in vidx: v = vidx[g['venueId']]
        elif not g.get('neutralSite') and T.get(h, {}).get('hv') is not None: v, est = T[h]['hv'], 1
        note = (g.get('notes') or '').strip()
        post = 1 if g.get('seasonType') == 'postseason' else 0
        games.append([g['season'], (d - D0).days, str(h), str(a), g['homePoints'], g['awayPoints'], 1 if g.get('neutralSite') else 0, post, v, est, g.get('attendance') or 0, note, (1 if hf else 0) | (2 if af else 0)])
        hl, al = g.get('homeLineScores') or [], g.get('awayLineScores') or []
        if len(hl) > 4 and len(al) > 4 and sum(hl[:4]) == sum(al[:4]) and sum(hl) == g['homePoints'] and sum(al) == g['awayPoints']:
            games[-1].append(sum(hl[:4]))   # went to overtime: tied score at the end of regulation
        by_year.setdefault(g['season'], []).append(dict(d=d.isoformat(), h=str(h), a=str(a), hs=g['homePoints'], as_=g['awayPoints'], n=bool(g.get('neutralSite')), st=3 if post else 2, hf=hf, af=af))

games.sort(key=lambda r: (r[1], r[2]))
teams = {}
for i in set(int(g[2]) for g in games) | set(int(g[3]) for g in games):
    t = T.get(i, {})
    teams[str(i)] = [t.get('name') or seen_names.get(i, str(i)), t.get('color') or '666666', t.get('alt') or '', t.get('hv'), 1 if i in everfbs else 0, 1 if str(i) in logos else 0]
first = {}
for g in games:
    for t in (g[2], g[3]): first.setdefault(t, g[0])
json.dump(dict(d0=str(D0), venues=venues, teams=teams, games=games), open(os.path.join(site, 'history.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
json.dump({y: {c: sorted(v) for c, v in sorted(cc.items())} for y, cc in sorted(confs.items())}, open(os.path.join(site, 'confs.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)

os.makedirs(rdir, exist_ok=True)
for y, G in by_year.items(): json.dump(G, open(os.path.join(rdir, f'{y}.json'), 'w'))
json.dump({k: {'name': v[0], 'full': v[0], 'abbr': '', 'color': v[1], 'alt': v[2]} for k, v in teams.items()}, open(os.path.join(rdir, 'teams.json'), 'w', encoding='utf8'), ensure_ascii=False)

fb = [k for k, v in teams.items() if v[4]]
print('games', len(games), 'teams', len(teams), 'ever-FBS', len(fb), 'venues', len(venues),
      'games with venue', sum(1 for g in games if g[8] >= 0), 'estimated', sum(g[9] for g in games),
      'ever-FBS without home location', sum(1 for k in fb if teams[k][3] is None), file=sys.stderr)
for y in (1925, 1970, 2005, 2006, 2019, 2026): print(y, len([g for g in games if g[0] == y]), file=sys.stderr)
