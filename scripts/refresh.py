"""Weekly refresh of the current season: results, polls, FPI, ratings, Elo and everything built from them.
Works from a fresh clone, without an API key.

python3 -I scripts/refresh.py              # check, then update the site files
python3 -I scripts/refresh.py --dry-run    # check and report, change nothing

Needs numpy (for ratings.py). Everything is built in a copy of the site (raw_refresh/, git-ignored) and checked there;
the site files are only written if every check passes. The season is the last one in history.json.

- Results, crowds, polls, playoff rankings and FPI: ESPN's public API, saved in the form update_season.py reads.
  CollegeFootballData uses the same game, team and poll figures and ESPN's team ids, so nothing else has to change.
- update_season.py --offline then does the work, and build_coaching_trees.py brings coaches' records up to date.
- Stadiums: an ESPN stadium id is matched to the site's own stadium through the games both already have.

Exit code 0: updated, or nothing new (the last line says which). Anything else: nothing was changed.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(ROOT, 'raw_refresh')
SITE = os.path.join(WORK, 'site')
RAW = os.path.join(WORK, 'raw')
API = 'https://site.api.espn.com/apis/site/v2/sports/football/college-football/'
CORE = 'https://sports.core.api.espn.com/v2/sports/football/leagues/college-football/seasons/'
FPI = 'https://site.web.api.espn.com/apis/fitt/v3/sports/football/college-football/powerindex?region=us&lang=en&limit=200'
DATA = ['history.json', 'pollweeks.json', 'polls.json', 'seasonref.json', 'ratings.json', 'elo.json', 'gprob.json', 'sos.json',
        'bowls.json', 'playoff.json', 'rivalries.json', 'schedules.json', 'stadiums.json', 'coaching_trees.json']
POLLS = {'ap': (1, 'AP Top 25'), 'coaches': (2, 'Coaches Poll'), 'cfp': (21, 'Playoff Committee Rankings')}
MAX_CHANGED = 10            # published results that may be corrected in one run


def fail(msg):
    raise SystemExit(f'STOPPED, nothing changed: {msg}')


def load(folder, f):
    return json.load(open(os.path.join(folder, f), encoding='utf8'))


def save(folder, f, o):
    json.dump(o, open(os.path.join(folder, f), 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))


def get(url, missing_ok=False):
    for k in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'sports-history-data-builder/1.0'})
            return json.loads(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:
            if missing_ok and getattr(e, 'code', 0) == 404:
                return None
            err = e
            time.sleep(2 * (k + 1))
    fail(f'could not read {url.split("&")[0]}: {err}')


def nth_sunday(y, m, n):
    d = dt.date(y, m, 1)
    return d + dt.timedelta((6 - d.weekday()) % 7 + 7 * (n - 1))


def eastern(start, timed):
    """The game's day in Eastern time, as in update_season.py."""
    u = dt.datetime.fromisoformat(start[:16])
    if not timed:
        return u.date()
    a, b = nth_sunday(u.year, 3, 2), nth_sunday(u.year, 11, 1)
    summer = dt.datetime(a.year, a.month, a.day, 7) <= u < dt.datetime(b.year, b.month, b.day, 6)
    return (u - dt.timedelta(hours=4 if summer else 5)).date()


def scoreboard(season):
    """Every game with an FBS team from late August to today (or the end of January): {ESPN id: event}."""
    last = min(dt.date.today(), dt.date(season + 1, 1, 31))
    days = [dt.date(season, 8, 20) + dt.timedelta(n) for n in range((last - dt.date(season, 8, 20)).days + 1)]
    with ThreadPoolExecutor(6) as ex:
        pages = list(ex.map(lambda d: get(f'{API}scoreboard?dates={d:%Y%m%d}&groups=80&limit=300'), days))
    return {e['id']: e for p in pages for e in p['events']}


def finished(event):
    c = event['competitions'][0]
    s = c['status']['type']
    return s['completed'] and s['name'].startswith('STATUS_FINAL')


def sides(event):
    t = {x['homeAway']: x for x in event['competitions'][0]['competitors']}
    return t['home'], t['away']


def key(event, d0):
    h, a = sides(event)
    day = eastern(event['date'], event['competitions'][0].get('timeValid', True))
    return h['team']['id'], a['team']['id'], (day - d0).days


def rankings(season, last_week, published):
    """The weekly polls in CollegeFootballData's form. Weeks ESPN lacks (the preseason poll) come from pollweeks.json."""
    jobs = [(t, w, k) for t, w in [(2, w) for w in range(1, last_week + 1)] + [(3, 1)] for k in POLLS]
    url = lambda t, w, k: f'{CORE}{season}/types/{t}/weeks/{w}/rankings/{POLLS[k][0]}'
    with ThreadPoolExecutor(6) as ex:
        found = dict(zip(jobs, ex.map(lambda j: get(url(*j), missing_ok=True), jobs)))
    weeks = defaultdict(dict)
    for (t, w, k), j in found.items():
        if j and j.get('ranks'):
            weeks[t, w][k] = {re.search(r'/teams/(\d+)', r['team']['$ref']).group(1): r['current'] for r in j['ranks']}
    for k in POLLS:
        old = published[k].get(str(season), {'w': [], 't': {}})
        for n, label in enumerate(old['w']):
            m = re.fullmatch(r'Week (\d+)', label)
            slot = (2, 1) if label == 'Preseason' else (2, int(m.group(1))) if m else None
            ranks = {t: r[n] for t, r in old['t'].items() if r[n]}
            if slot is None:
                continue            # the final poll or ranking: always read again
            if k not in weeks[slot]:
                weeks[slot][k] = ranks
            elif weeks[slot][k] != ranks:
                print(f'Poll changed: {POLLS[k][1]}, {label}')
    form = lambda t: [dict(week=w, polls=[dict(poll=POLLS[k][1], ranks=[dict(teamId=int(i), rank=r) for i, r in sorted(v.items(), key=lambda x: x[1])])
                                          for k, v in p.items()]) for (tt, w), p in sorted(weeks.items()) if tt == t and p]
    return form(2), form(3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(RAW)
    shutil.copytree(ROOT, SITE, ignore=lambda d, names: [n for n in names if os.path.join(d, n) in (WORK, os.path.join(ROOT, '.git'))])

    H = load(ROOT, 'history.json')
    d0 = dt.date.fromisoformat(H['d0'])
    season = H['games'][-1][0]
    if dt.date.today() > dt.date(season + 1, 6, 30):
        fail(f'the {season} season is long over; a new season has to be set up first')
    mine = {(g[2], g[3], g[1]): g for g in H['games'] if g[0] == season}
    before = {(g[2], g[3], g[1]): g for g in H['games'] if g[0] == season - 1}
    fbs = {t for g in mine.values() for t, bit in ((g[2], 1), (g[3], 2)) if g[12] & bit}

    # results, checked against the published ones
    print('Reading ESPN', flush=True)
    events = scoreboard(season)
    done = {key(e, d0): e for e in events.values() if finished(e)}
    done = {k: e for k, e in done.items() if k[0] in fbs or k[1] in fbs}
    points = lambda e: [int(t['score']) for t in sides(e)]
    gone = [k for k in mine if k not in done]
    if gone:
        k = gone[0]
        fail(f"{len(gone)} published games are not on ESPN on that date, e.g. {H['teams'][k[1]][0]} at {H['teams'][k[0]][0]}, {d0 + dt.timedelta(k[2])}")
    show = lambda k, s: f"{d0 + dt.timedelta(k[2])}  {H['teams'].get(k[1], [k[1]])[0]} {s[1]} at {H['teams'].get(k[0], [k[0]])[0]} {s[0]}"
    corrected, crowds = [], 0
    staged = {(g[2], g[3], g[1]): g for g in H['games'] if g[0] == season}
    for k, g in staged.items():
        if g[4:6] != points(done[k]):
            corrected.append(f'{show(k, g[4:6])}  ->  {show(k, points(done[k]))}')
            g[4:6] = points(done[k])
        crowd = done[k]['competitions'][0].get('attendance') or 0
        if not g[10] and crowd:
            g[10] = crowd
            crowds += 1
    if len(corrected) > MAX_CHANGED:
        fail(f'{len(corrected)} published results differ from ESPN, e.g. ' + '; '.join(corrected[:3]))
    added = [k for k in done if k not in mine]
    late = [e['name'] for e in events.values() if not finished(e) and e['competitions'][0]['status']['type']['name'] not in
            ('STATUS_CANCELED', 'STATUS_POSTPONED') and eastern(e['date'], True) < dt.date.today()]

    # stadiums: ESPN id -> the site's stadium, learned from the games of this season and, if needed, the one before
    seen = defaultdict(Counter)
    vid = lambda e: str((e['competitions'][0].get('venue') or {}).get('id', ''))
    for k, g in mine.items():
        if g[8] >= 0:
            seen[vid(done[k])][g[8]] += 1
    if any(vid(done[k]) not in seen for k in added):
        for e in scoreboard(season - 1).values():
            g = before.get(key(e, d0)) if finished(e) else None
            if g and g[8] >= 0:
                seen[vid(e)][g[8]] += 1
    seen.pop('', None)
    venues, unknown = [], []
    for k in added:
        v = (done[k]['competitions'][0].get('venue') or {})
        if vid(done[k]) not in seen:
            same = [i for i, x in enumerate(H['venues']) if x[0] == v.get('fullName') and x[1] == (v.get('address') or {}).get('city')]
            if same:
                seen[vid(done[k])][same[0]] = 1
            else:
                unknown.append(f"{v.get('fullName')} ({show(k, points(done[k]))})")
    for i, c in seen.items():
        name, city, state, lat, lon, *rest = H['venues'][c.most_common(1)[0][0]]
        venues.append(dict(id=i, name=name, city=city, state=state, latitude=lat, longitude=lon, countryCode=(rest or [''])[0]))

    # ESPN calls a title game at the visitors' own stadium a home game; a bowl is only one on the home team's campus
    campus = {(k[0], vid(e)) for k, e in done.items() if e['season']['type'] != 3 and not e['competitions'][0]['neutralSite']}
    neutral = lambda k, e: e['competitions'][0]['neutralSite'] or (e['season']['type'] == 3 and (k[0], vid(e)) not in campus)

    # the files update_season.py expects
    games, people = [], {}
    for k, e in done.items():
        c = e['competitions'][0]
        h, a = sides(e)
        for t in (h, a):
            x = t['team']
            people[x['id']] = dict(id=int(x['id']), school=H['teams'].get(x['id'], [x['location']])[0], mascot=x.get('name'),
                                   color=x.get('color'), alternateColor=x.get('alternateColor'))
        games.append(dict(homeId=int(h['team']['id']), awayId=int(a['team']['id']), homeTeam=h['team']['location'], awayTeam=a['team']['location'],
                          homePoints=points(e)[0], awayPoints=points(e)[1], completed=True, startDate=e['date'][:16] + ':00',
                          startTimeTBD=not c.get('timeValid', True), neutralSite=neutral(k, e), week=e['week']['number'],
                          seasonType='postseason' if e['season']['type'] == 3 else 'regular', venueId=vid(e) or None, attendance=c.get('attendance'),
                          notes=next((n['headline'] for n in c.get('notes') or [] if n.get('headline')), ''),
                          homeClassification='fbs' if h['team']['id'] in fbs else 'fcs', awayClassification='fbs' if a['team']['id'] in fbs else 'fcs',
                          homeLineScores=[int(x['value']) for x in h.get('linescores', [])], awayLineScores=[int(x['value']) for x in a.get('linescores', [])]))
    last_week = max(g['week'] for g in games if g['seasonType'] == 'regular')
    regular, post = rankings(season, last_week + 1, load(ROOT, 'pollweeks.json')['polls'])
    power = get(FPI)
    if power['requestedSeason']['year'] != season:
        fail(f"ESPN's FPI is for {power['requestedSeason']['year']}, not {season}")
    table, fpi, theirs = {t['id']: t for t in people.values()}, [], {}
    names = next(c['names'] for c in power['categories'] if c['name'] == 'fpi')
    for t in power['teams']:
        v = dict(zip(names, next(c['values'] for c in t['categories'] if c['name'] == 'fpi')))
        i = t['team']['id']
        if i in fbs:
            fpi.append(dict(team=people[i]['school'], fpi=v['fpi'], resumeRanks=dict(fpi=int(v['fpirank']))))
            theirs[i] = [int(v['numwins']), int(v['numlosses'])]
    if len(fpi) != len(fbs):
        fail(f'ESPN lists FPI for {len(fpi)} of {len(fbs)} FBS teams')
    if len({t['school'] for t in table.values()}) != len(table):
        fail('two teams of this season share a name')
    rec = defaultdict(lambda: [0, 0])
    for k, e in done.items():
        s = points(e)
        rec[k[0]][s[0] < s[1]] += 1
        rec[k[1]][s[0] > s[1]] += 1
    differ = [f"{people[i]['school']} {rec[i][0]}-{rec[i][1]} here, {w[0]}-{w[1]} there" for i, w in theirs.items() if rec[i] != w]
    playing = {t for k in done if k[2] >= (dt.date.today() - d0).days - 3 for t in k[:2]}
    if [i for i, w in theirs.items() if rec[i] != w and i not in playing]:
        fail('records differ from ESPN\'s FPI table: ' + '; '.join(differ[:4]))
    for n, o in (('teams', list(table.values())), ('venues', venues), (f'g{season}', games), ('rank_reg', regular), ('rank_post', post), ('fpi', fpi)):
        save(RAW, n + '.json', o)
    save(SITE, 'history.json', H)

    # build
    print('Building', flush=True)
    env = dict(os.environ, PYTHONUTF8='1', PYTHONHASHSEED='0', OPENBLAS_NUM_THREADS='1')
    for cmd in (['update_season.py', '--offline', SITE, RAW, str(season)], ['build_coaching_trees.py']):
        r = subprocess.run([sys.executable, os.path.join(SITE, 'scripts', cmd[0]), *cmd[1:]], env=env, capture_output=True, text=True, encoding='utf8', cwd=SITE)
        if r.returncode:
            fail(f'{cmd[0]} failed: {r.stderr.strip()[-600:]}')

    # check
    old, new = load(ROOT, 'history.json'), load(SITE, 'history.json')
    past = lambda h: [g for g in h['games'] if g[0] != season]
    if past(old) != past(new) or new['venues'][:len(old['venues'])] != old['venues']:
        fail('games of earlier seasons would change')
    if len(new['games']) != len(old['games']) + len(added):
        fail(f"{len(new['games']) - len(old['games'])} games were added, not {len(added)}")
    a, b = load(ROOT, 'ratings.json'), load(SITE, 'ratings.json')
    rows = lambda r: {(x['id'], x['y']): {k: v for k, v in x.items() if k != 'pct'} for x in r['rows'] if x['y'] != season}
    if rows(a) != rows(b) or len(a['rows']) != len(b['rows']):
        fail('ratings of earlier seasons would change')
    a, b = load(ROOT, 'elo.json'), load(SITE, 'elo.json')
    first = min(k[2] for k in mine) + (d0 - dt.date.fromisoformat(a['d0'])).days - 4
    early = lambda e: {t: [x for x in L if x[0] < first] for t, L in e['h'].items() if any(x[0] < first for x in L)}
    if a['d0'] != b['d0'] or early(a) != early(b):
        fail('Elo of earlier seasons would change')
    update = [f for f in DATA if load(ROOT, f) != load(SITE, f)]
    through = d0 + dt.timedelta(max(k[2] for k in done))

    print('\n=== Report ===')
    print(f'New games: {len(added)}')
    for g in new['games']:
        k = (g[2], g[3], g[1])
        if g[0] == season and k in added:
            place = new['venues'][g[8]][0] if g[8] >= 0 else 'stadium unknown'
            print(f"  {d0 + dt.timedelta(g[1])}  {new['teams'][g[3]][0]} {g[5]} {'vs' if g[6] else 'at'} {new['teams'][g[2]][0]} {g[4]}  {g[11]}  ({place}, crowd {g[10] or 'unknown'})")
    for x in corrected:
        print('Corrected:', x)
    if crowds:
        print(f'Crowds filled in: {crowds}')
    for x in unknown:
        print('Stadium not on the site yet, left blank:', x)
    for x in late:
        print('Not finished on ESPN, left out:', x)
    print("Records match ESPN's" + (f", except (played in the last days): {'; '.join(differ)}" if differ else ''))
    pw = load(SITE, 'pollweeks.json')['polls']
    print('Polls:', ', '.join(f"{k} {pw[k][str(season)]['w'][-1]}" for k in POLLS if pw[k].get(str(season), {}).get('w')))
    if pw['ap'][str(season)]['w'][-1] == 'Final':
        print('SEASON OVER: the final AP poll is in')
    if not update:
        print(f'\nNOTHING NEW: data already runs through {through}')
        return
    page, readme = (open(os.path.join(ROOT, f), encoding='utf8', newline='').read() for f in ('index.html', 'README.md'))
    was = re.findall(r"DATA_V='(\d{8})([a-z])'", page)
    if len(was) != 1:
        fail('DATA_V was not found once in index.html')
    today = max(f'{dt.date.today():%Y%m%d}', was[0][0])
    v = today + ('a' if today > was[0][0] else chr(ord(was[0][1]) + 1))
    page = page.replace(f"DATA_V='{was[0][0]}{was[0][1]}'", f"DATA_V='{v}'")
    readme, n = re.subn(rf'{season} data runs through games of \w+ \d+, \d+', f'{season} data runs through games of {through:%B} {through.day}, {through.year}', readme)
    if n != 1:
        fail('the "data runs through" date was not found once in README.md')
    if args.dry_run:
        print(f"\nDRY RUN: would update {', '.join(update)} through {through}, DATA_V {v}")
        return
    for f in update:
        shutil.copyfile(os.path.join(SITE, f), os.path.join(ROOT, f))
    for f, t in (('index.html', page), ('README.md', readme)):
        open(os.path.join(ROOT, f), 'w', encoding='utf8', newline='').write(t)
    print(f'\nUPDATED: games through {through}, DATA_V {v}')


if __name__ == '__main__':
    main()
