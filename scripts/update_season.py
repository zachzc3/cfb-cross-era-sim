"""Bring the current season up to date without rebuilding the older ones.
Usage: python scripts/update_season.py <key_file> <site_dir> <raw_dir> [year]        (year: 2026)
       python scripts/update_season.py --offline <site_dir> <raw_dir> [year]         (reuse what is already in raw_dir)

Run it whenever more games have been played. A full rebuild needs downloads that take hours and the corrections made
on top of them (Wikipedia stadiums and ranks, fix_venues.py); this only touches the one season:
  1. downloads the season's games, polls and FPI from CollegeFootballData, and reads the attendance of new games from
     the teams' Wikipedia season articles (the same field build_wiki.py uses; no figure there, none here);
  2. adds finished games history.json lacks, and stops if a game it already has no longer matches the source;
     ranks at kickoff follow the season articles: the AP poll, then the playoff committee's ranking once it is out;
  3. rebuilds pollweeks.json, polls.json and seasonref.json for the season;
  4. reruns ratings.py on every game and keeps its result for this season (older seasons keep their numbers, except
     each rating's all-time percentile, which moves with the new games);
  5. reruns the builds that read those files: gprob, sos, bowls, playoff, rivalries, schedules, stadiums.
Coaches, recruiting, the draft, the fan map and TV audiences have their own scripts. After a season's last game,
build_coachtree.py and build_coaching_trees.py bring coaches' records up to date too (see the README).
"""
import datetime as dt, json, os, re, subprocess, sys, time, urllib.parse, urllib.request

keyf, site, raw = sys.argv[1:4]; Y = int(sys.argv[4]) if len(sys.argv) > 4 else 2026
here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(raw, exist_ok=True)
P = lambda f: os.path.join(site, f)
load = lambda p: json.load(open(p, encoding='utf8'))
def save(o, p, **k): json.dump(o, open(p, 'w', encoding='utf8'), separators=(',', ':'), **k)
def get(url, hd):
    for a in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=hd), timeout=60))
        except Exception as e: err = e; time.sleep(3 * (a + 1))
    sys.exit(f'could not download {url.split("?")[0]}: {err}')

# ---- 1. downloads
if keyf != '--offline':
    key = open(keyf).read().strip()
    for n, p in (('teams', '/teams'), ('venues', '/venues'), (f'g{Y}', f'/games?year={Y}&seasonType=both'), ('rank_reg', f'/rankings?year={Y}&seasonType=regular'),
                 ('rank_post', f'/rankings?year={Y}&seasonType=postseason'), ('fpi', f'/ratings/fpi?year={Y}')):
        save(get('https://api.collegefootballdata.com' + p, {'Authorization': 'Bearer ' + key, 'Accept': 'application/json'}), os.path.join(raw, n + '.json')); time.sleep(1)
R = lambda n: load(os.path.join(raw, n + '.json'))
teams = {t['id']: t for t in R('teams')}; byname = {t['school']: str(t['id']) for t in R('teams')}
cfbdv = {v['id']: v for v in R('venues')}; SRC = R(f'g{Y}')

# ---- 2. games
H = load(P('history.json')); D0 = dt.date.fromisoformat(H['d0']); V, T = H['venues'], H['teams']
def nth_sunday(y, m, n):
    d = dt.date(y, m, 1); d += dt.timedelta((6 - d.weekday()) % 7); return d + dt.timedelta(7 * (n - 1))
def game_date(g):                                   # the day in Eastern time, as in build_cfbd.py
    u = dt.datetime.fromisoformat(g['startDate'][:19])
    if g.get('startTimeTBD'): return u.date()
    a, b = nth_sunday(u.year, 3, 2), nth_sunday(u.year, 11, 1)
    dst = dt.datetime(a.year, a.month, a.day, 7) <= u < dt.datetime(b.year, b.month, b.day, 6)
    return (u - dt.timedelta(hours=4 if dst else 5)).date()
def venue(i):
    v = cfbdv.get(i)
    if not v: return -1
    k = [v.get('name') or '', v.get('city') or '', v.get('state') or '']
    for j, x in enumerate(V):
        if x[0] == k[0] and x[1] == k[1]: return j
    la, lo = v.get('latitude'), v.get('longitude')
    V.append(k + [round(la, 4) if la is not None else None, round(lo, 4) if lo is not None else None, v.get('countryCode') or '']); return len(V) - 1

weeks = sorted(R('rank_reg'), key=lambda w: w['week']); post = sorted(R('rank_post'), key=lambda w: w['week'])
def poll(w, name): return next((q['ranks'] for q in w['polls'] if q['poll'] == name and q['ranks']), None)
NAMES = (('ap', 'AP Top 25'), ('coaches', 'Coaches Poll'), ('cfp', 'Playoff Committee Rankings'))
def kickoff(g):                                     # {team: rank} going into a game
    W = [w for w in weeks if g['seasonType'] == 'postseason' or w['week'] <= g['week']]
    for n in ('Playoff Committee Rankings', 'AP Top 25'):
        L = [poll(w, n) for w in W if poll(w, n)]
        if L: return {str(r['teamId']): r['rank'] for r in L[-1]}
    return {}

done = [g for g in SRC if g.get('homePoints') is not None and g.get('awayPoints') is not None and g.get('completed', True)
        and 'fbs' in (g.get('homeClassification'), g.get('awayClassification'))]
src = {}
for g in done: src.setdefault((str(g['homeId']), str(g['awayId']), (game_date(g) - D0).days), g)
have = {(g[2], g[3], g[1]): g for g in H['games'] if g[0] == Y}
bad = [(k, g[4:6]) for k, g in have.items() if k not in src or [src[k]['homePoints'], src[k]['awayPoints']] != g[4:6]]
if bad: sys.exit(f'{len(bad)} games we already have no longer match the source (a corrected score or date?); fix these first: {bad[:10]}')
new = []
for k, g in src.items():
    if k in have: continue
    h, a, d = k; hf, af = g.get('homeClassification') == 'fbs', g.get('awayClassification') == 'fbs'
    for t, n in ((h, g['homeTeam']), (a, g['awayTeam'])):
        if t not in T:
            q = teams.get(int(t), {}); T[t] = [q.get('school') or n, (q.get('color') or '#666666').lstrip('#'), (q.get('alternateColor') or '').lstrip('#'), None, 0, 1 if os.path.exists(P(f'logos/{t}.png')) else 0]
    v, est = venue(g.get('venueId')), 0
    if v < 0 and not g.get('neutralSite') and T[h][3] is not None: v, est = T[h][3], 1
    hl, al = g.get('homeLineScores') or [], g.get('awayLineScores') or []
    ot = sum(hl[:4]) if len(hl) > 4 and len(al) > 4 and sum(hl[:4]) == sum(al[:4]) and sum(hl) == g['homePoints'] and sum(al) == g['awayPoints'] else -1
    rk = kickoff(g); ext = [ot, rk.get(h, 0), rk.get(a, 0)]
    while ext and ext[-1] in (0, -1) and (len(ext) > 1 or ext[-1] == -1): ext.pop()
    new.append([Y, d, h, a, g['homePoints'], g['awayPoints'], 1 if g.get('neutralSite') else 0, 1 if g['seasonType'] == 'postseason' else 0, v, est,
                g.get('attendance') or 0, (g.get('notes') or '').strip(), (1 if hf else 0) | (2 if af else 0)] + ext)

# attendance, from the two teams' season articles
def wiki_att(games):
    t2 = {}
    for g in games:
        for t in g[2:4]:
            q = teams.get(int(t))
            if q: t2[f"{Y} {q['school']} {q.get('mascot') or ''} football team".replace('  ', ' ')] = t
    ALT = {'App State': 'Appalachian State', "Hawai'i": 'Hawaii', 'Miami Hurricanes': 'Miami Hurricanes'}
    tt = {next((k.replace(a, b) for a, b in ALT.items() if a in k), k): t for k, t in t2.items()}; L = list(tt); out = {}
    for i in range(0, len(L), 20):
        j = get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(dict(action='query', prop='revisions', rvprop='content', rvslots='main', redirects=1, format='json', formatversion=2, titles='|'.join(L[i:i + 20]))),
                {'User-Agent': 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'})
        mv = {}
        for m in j['query'].get('normalized', []) + j['query'].get('redirects', []): mv[m['to']] = mv.get(m['from'], m['from'])
        for p in j['query']['pages']:
            t = tt.get(mv.get(p['title'], p['title'])) or tt.get(p['title'])
            if p.get('missing') or not t: print('no season article found:', p['title']); continue
            out[t] = p['revisions'][0]['slots']['main']['content']
        time.sleep(1)
    return out
need = [g for g in H['games'] if g[0] == Y and not g[10]] + [g for g in new if not g[10]]
if need and keyf != '--offline':
    art = wiki_att(need)
    ENTRY = re.compile(r'\{\{\s*CFB schedule entry(.*?)\n\s*\}\}', re.S | re.I)
    for g in need:
        for t in g[2:4]:
            for b in ENTRY.findall(art.get(t, '')):
                f = {k.lower(): v for k, v in re.findall(r'^[ \t]*\|[ \t]*([\w/]+)[ \t]*=[ \t]*(.*?)[ \t]*$', b, re.M)}
                clean = lambda s: re.sub(r'\{\{[^{}]*\}\}|<[^>]+>', '', re.sub(r'<ref[^>]*/>|<ref.*?(</ref>|$)', '', s))
                sc = re.findall(r'\d+', clean(f.get('score', '')))[:2]; m = re.search(r'([A-Z][a-z]+)\.?\s+(\d{1,2})', f.get('date', ''))
                if sorted(map(int, sc)) != sorted(g[4:6]) or not m: continue
                day = D0 + dt.timedelta(g[1])
                if abs(day.day - int(m.group(2))) > 1 or m.group(1)[:3] != day.strftime('%b'): continue
                n = re.sub(r'\D', '', clean(f.get('attend', '')).split('(')[0])
                if n and 100 <= int(n) <= 200000: g[10] = max(g[10], int(n))
H['games'] += new; H['games'].sort(key=lambda r: r[1])          # stable: older games keep their order
save(H, P('history.json'), ensure_ascii=False)
for g in new: print('added', D0 + dt.timedelta(g[1]), T[g[3]][0], g[5], '@' if not g[6] else 'vs', T[g[2]][0], g[4], '|', g[11], '| crowd', g[10] or 'unknown', '| ranks', g[13:])
CF = load(P('confs.json'))
for g in done:
    for s in ('home', 'away'):
        c = g.get(s + 'Conference')
        if g.get(s + 'Classification') == 'fbs' and c and c != 'FBS Independents' and str(g[s + 'Id']) not in CF[str(Y)].get(c, []): print('NOTE: confs.json lacks', g[s + 'Team'], 'in', c)

# ---- 3. polls
PW = load(P('pollweeks.json')); over = bool(post)
bowls_on = any(g['seasonType'] == 'postseason' for g in SRC)    # bowls are set, so the committee's last ranking is its final one
for k, name in NAMES:
    L = [(w, poll(w, name)) for w in weeks + (post if k != 'cfp' else [])]; L = [(w, q) for w, q in L if q]
    lab = ['Final' if w in post else 'Preseason' if i == 0 and w['week'] == 1 else f"Week {w['week']}" for i, (w, q) in enumerate(L)]
    if k == 'cfp' and bowls_on: lab[-1] = 'Final'
    tt = {}
    for i, (w, q) in enumerate(L):
        for r in q: tt.setdefault(str(r['teamId']), [0] * len(L))[i] = r['rank']
    for t in tt: PW['teams'].setdefault(t, [T[t][0], T[t][1]])
    PW['polls'][k][str(Y)] = {'w': lab, 't': tt}; print(k, lab)
save(PW, P('pollweeks.json'), ensure_ascii=False)
po = load(P('polls.json')); S = PW['polls']['ap'][str(Y)]
for t, r in S['t'].items():
    z = [x for x in r if x]; fin = (r[-1] or 0) if S['w'][-1] == 'Final' else -1
    po.setdefault(t, {})[str(Y)] = [len(z), len(r), r[0], fin, min(z), max(z), int(sum(z) / len(z) + .5)]
json.dump(po, open(P('polls.json'), 'w'), separators=(',', ':'))
ref = load(P('seasonref.json')); last = lambda n, W: next((({str(r['teamId']): r['rank'] for r in poll(w, n)}, w) for w in reversed(W) if poll(w, n)), None)
ap, cfp = last('AP Top 25', weeks + post), last('Playoff Committee Rankings', weeks + post)
ref[str(Y)] = dict(ap=ap[0], apLabel='final' if ap[1] in post else f"week {ap[1]['week']}", cfp=cfp[0],
                   fpi={byname[r['team']]: [round(r['fpi'], 1), (r.get('resumeRanks') or {}).get('fpi')] for r in R('fpi') if r['team'] in byname and r.get('fpi') is not None})
json.dump(ref, open(P('seasonref.json'), 'w'), separators=(',', ':'))

# ---- 4. ratings and Elo
gd = os.path.join(raw, 'games'); rd = os.path.join(raw, 'rated'); os.makedirs(gd, exist_ok=True); os.makedirs(rd, exist_ok=True); by = {}
for g in H['games']:
    if g[4] is None or g[5] is None: continue
    by.setdefault(g[0], []).append(dict(d=(D0 + dt.timedelta(g[1])).isoformat(), h=g[2], a=g[3], hs=g[4], as_=g[5], n=bool(g[6]), st=3 if g[7] else 2, hf=bool(g[12] & 1), af=bool(g[12] & 2)))
for y, G in by.items(): json.dump(G, open(os.path.join(gd, f'{y}.json'), 'w'))
json.dump({k: {'name': v[0], 'full': v[0], 'abbr': '', 'color': v[1], 'alt': v[2]} for k, v in T.items()}, open(os.path.join(gd, 'teams.json'), 'w'))   # ASCII: ratings.py reads it in the system encoding
env = dict(os.environ, PYTHONUTF8='1', PYTHONHASHSEED='0')
def run(s, *a):
    r = subprocess.run([sys.executable, os.path.join(here, s), *a], env=env, capture_output=True, text=True, encoding='utf8')
    if r.returncode: sys.exit(f'{s} failed:\n{r.stderr[-2000:]}')
    print(s, '|', ((r.stdout or r.stderr).strip().splitlines() or [''])[-1][:160])
run('ratings.py', gd, os.path.join(rd, 'ratings.json'), '1869')
old, nw = load(P('ratings.json')), load(os.path.join(rd, 'ratings.json')); O = {(r['id'], r['y']): r for r in old['rows']}
nw['rows'] = [r if r['y'] == Y else {**O.get((r['id'], r['y']), r), 'pct': r['pct']} for r in nw['rows']]
save(nw, P('ratings.json'))
oe, ne = load(P('elo.json')), load(os.path.join(rd, 'elo.json'))
start = min(h[0] for L in ne['h'].values() for h in L if len(h) > 2 and h[0] >= (min(dt.date.fromisoformat(g['d']) for g in by[Y]) - dt.date.fromisoformat(ne['d0'])).days) - 4
ne['h'] = {t: ([e for e in oe['h'][t] if e[0] < start] if t in oe['h'] else []) + [e for e in L if e[0] >= start] for t, L in ne['h'].items()}
save(ne, P('elo.json'))

# ---- 5. everything read off those files
run('build_gprob.py', site); run('build_sos.py', P('elo.json'), P('ratings.json'), P('sos.json'))
run('build_bowls.py', P('history.json'), P('elo.json'), P('pollweeks.json'), P('bowls.json'))
run('build_playoff.py', *map(P, ('history.json', 'elo.json', 'pollweeks.json', 'titles.json', 'bowls.json', 'playoff.json')))
run('build_rivalries.py', *map(P, ('history.json', 'elo.json', 'pollweeks.json', 'rivalries.json')))
run('build_schedules.py', *map(P, ('history.json', 'elo.json', 'confs.json', 'teamloc.json', 'pollweeks.json', 'schedules.json')))
run('build_stadiums.py')
print(len(new), 'games added. Now bump DATA_V in index.html.')
