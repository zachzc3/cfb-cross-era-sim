"""Read the schedules in the Wikipedia season articles fetched by fetch_wiki_games.py and keep the games our game data lacks.
Usage: python build_wiki_games.py <history.json> <seasonsx.json> <ratings.json> <articles.jsonl> <out extragames.json> [report.json]
A season's true record is its record in ratings.json plus seasonsx.json (which holds what the ratings lack); the games
missing from history.json are that record minus the games history.json has.
For each program-season, the schedule's games are matched against the games history.json already has (same date within
3 days, or same score against the same opponent); the rest are the missing games. A season whose missing games add up
exactly to the season records is kept as is. Otherwise every game Wikipedia lists still counts, including games against
alumni, clubs, high schools and all-star teams that the season records often leave out: where the schedule has more
games, its record replaces the season records through wikiadj.json (written next to the output, added on top of
seasonsx.json by the page); where it has fewer, the season records supply the rest; where it has as many or fewer but a
result differs, the season records stand and the differing game is marked not counted. A game Wikipedia files in
season y but played early in y+1 is taken out of y+1's records so it isn't counted twice.
Opponents are matched to history.json's teams by name, or added as new teams.
Writes {"teams": {id: name}, "games": [[y, day, home, away, home pts, away pts, neutral, 0, -1, 0, 0, note, source team, not counted (1, or 3 when which game is a guess)]],
"seasons": {id: [years covered]}} with days counted from Jan 1, 1869 like history.json.
"""
import json, sys, os, re, datetime, unicodedata
from collections import defaultdict

hist, sxp, ratp, artp, outp = sys.argv[1:6]
repp = sys.argv[6] if len(sys.argv) > 6 else None
H = json.load(open(hist, encoding='utf8')); SX = json.load(open(sxp, encoding='utf8'))
RT = {(r['id'], r['y']): r for r in json.load(open(ratp, encoding='utf8'))['rows']}
D0 = datetime.date(1869, 1, 1)
MON = {m: i + 1 for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december'])}

def key(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(the|university|college|of|a&m|state|st)\b', lambda m: {'a&m': 'am', 'state': 'st', 'st': 'st'}.get(m.group(1), ''), s)
    return re.sub(r'[^a-z0-9]', '', s)
NAMES = defaultdict(list)
for i, t in H['teams'].items(): NAMES[key(t[0])].append(i)
BY = defaultdict(list)
for g in H['games']:
    BY[(g[2], g[0])].append(g); BY[(g[3], g[0])].append(g)

def clean(v):
    v = re.sub(r'<ref[^>]*/>', '', v); v = re.sub(r'<ref[^>]*>.*?</ref>', '', v, flags=re.S); v = re.sub(r'<!--.*?-->', '', v, flags=re.S)
    v = re.sub(r'\{\{\s*(?:cfb link|cfblink|cbb link)\s*\|([^{}]*)\}\}', lambda m: dict(p.split('=', 1) if '=' in p else ('', p) for p in m.group(1).split('|')).get('title') or dict(p.split('=', 1) if '=' in p else ('', p) for p in m.group(1).split('|')).get('team', ''), v, flags=re.I)
    v = re.sub(r'\{\{[^{}]*\}\}', '', v)
    v = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', v)
    v = re.sub(r"'''?|<[^>]+>", '', v)
    return re.sub(r'\s+', ' ', v).strip()

def entries(text):
    """the {{CFB schedule entry ...}} templates, as dicts of their raw parameters"""
    out, low = [], text.lower()
    for m in re.finditer(r'\{\{\s*cfb schedule entry', low):
        i, depth = m.start(), 0
        for j in range(i, len(text) - 1):
            if text[j:j + 2] == '{{': depth += 1
            elif text[j:j + 2] == '}}':
                depth -= 1
                if depth == 0: break
        body = text[m.end():j]
        parts, buf, d2 = [], '', 0
        for k, ch in enumerate(body):
            if body[k:k + 2] in ('{{', '[['): d2 += 1
            if body[k:k + 2] in ('}}', ']]'): d2 -= 1
            if ch == '|' and d2 <= 0: parts.append(buf); buf = ''
            else: buf += ch
        parts.append(buf)
        e = {}
        for p in parts:
            if '=' in p: a, b = p.split('=', 1); e[a.strip().lower()] = b.strip()
        out.append(e)
    return out

def split_top(body):
    """split on | outside nested {{ }} and [[ ]]"""
    parts, buf, d2, k = [], '', 0, 0
    while k < len(body):
        two = body[k:k + 2]
        if two in ('{{', '[['): d2 += 1; buf += two; k += 2; continue
        if two in ('}}', ']]'): d2 -= 1; buf += two; k += 2; continue
        if body[k] == '|' and d2 <= 0: parts.append(buf); buf = ''
        else: buf += body[k]
        k += 1
    parts.append(buf); return parts

MONTHS = r'(?:january|february|march|april|may|june|july|august|september|october|november|december)'
def positional(text):
    """rows of the older {{CFB schedule}} template, one game per line: |date|(time)|at/vs|opponent|...|W 26–0|...
    returned in the same shape as entries(): w/l, score, opponent, away, neutral, date"""
    out, low = [], text.lower()
    for m in re.finditer(r'\{\{\s*cfb schedule\s*\n?\|', low):
        if low[m.start():m.start() + 30].startswith('{{cfb schedule entry'): continue
        i, depth = m.start(), 0
        for j in range(i, len(text) - 1):
            if text[j:j + 2] == '{{': depth += 1
            elif text[j:j + 2] == '}}':
                depth -= 1
                if depth == 0: break
        body = text[m.end() - 1:j]
        body = re.sub(r'<ref[^>]*/>', '', body); body = re.sub(r'<ref[^>]*>.*?</ref>', '', body, flags=re.S); body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
        timecol = bool(re.search(r'\|\s*time\s*=\s*y', body.lower()))
        for line in re.split(r'\n\s*(?=\|)', body):
            f = [x.strip() for x in split_top(line.strip())[1:]]
            if len(f) < 4 or '=' in f[0] or not re.search(MONTHS, f[0].lower()): continue
            res = next((k for k, x in enumerate(f) if re.match(r'^[WLT]\s*\d+\s*(?:[-–—−]|\s)\s*\d+', clean(x))), None)   # "W 26–0", or "W 18 4"
            if res is None: continue
            k = 1
            if timecol: k += 1                                   # time = y adds a time column, often left empty
            mk = clean(f[k]).lower() if k < len(f) else ''
            if mk in ('', 'at', 'vs', 'vs.', 'n', '@', 'neutral', 'away', 'home'): k += 1
            else: mk = ''
            if k >= res: continue
            opp = re.sub(r'(?<=\w)\(.*\)\s*$', '', re.sub(r'<[^>]*>', '', f[k]))   # "Auburn(Agricultural and ...)"
            r0 = re.sub(r'^([WLT])\s*(\d+)\s*(?:[-–—−]|\s)\s*(\d+)', r'\1 \2–\3', clean(f[res]))
            out.append({'w/l': r0[0], 'score': r0[1:], 'opponent': opp, 'date': f[0],
                        'away': 'y' if mk in ('at', '@', 'away') else '', 'neutral': 'y' if mk in ('vs', 'vs.', 'n', 'neutral') else '',
                        'site_cityst': f[res - 1] if res >= 2 else ''})
    return out

def day(y, s):
    m = re.search(r'(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2})', s.lower())
    if not m: return None
    mo, dd = MON[m.group(1)], int(m.group(2))
    yx = re.search(r'\b(18|19|20)\d\d\b', s)
    yy = int(yx.group(0)) if yx else y + 1 if mo <= 2 and y >= 1880 else y
    try: return (datetime.date(yy, mo, dd) - D0).days
    except ValueError: return None

new_teams, games, seasons, report = {}, [], defaultdict(list), []
def opp_id(name, me):
    k = key(name)
    if k in NAMES and len(NAMES[k]) == 1 and NAMES[k][0] != me: return NAMES[k][0]
    nid = 'w' + (k if not (k in NAMES and me in NAMES[k]) else re.sub(r'[^a-z0-9]', '', name.lower()))[:40]   # "Iowa College" is not Iowa
    new_teams.setdefault(nid, name); return nid

ARTS = sorted((json.loads(l) for l in open(artp, encoding='utf8')), key=lambda a: (a['id'], a['y']))
# A seasons list also links opponents' season articles, so a year's first link is sometimes another school's
# ("1930 Appalachian State Mountaineers" on Southern Miss's list). Keep an article only if it is a season article
# and its title, without the year, is used most by this program (ties go to the program with more of them).
stem = lambda a: re.sub(r'^(?:18|19|20)\d\d ', '', a['title'])
ARTS = [a for a in ARTS if a['title'].endswith(' football team')]
_use = defaultdict(lambda: defaultdict(int))
for a in ARTS: _use[stem(a)][a['id']] += 1
_owner = {s: max(c, key=lambda i: (c[i], -int(i) if i.isdigit() else 0)) for s, c in _use.items()}
_drop = [a for a in ARTS if _owner[stem(a)] != a['id']]
ARTS = [a for a in ARTS if _owner[stem(a)] == a['id']]
print(len(_drop), 'articles dropped as another program\'s:', sorted({(H['teams'][a['id']][0], stem(a)) for a in _drop}))
carry, picked, partial, adj = {}, {}, defaultdict(list), {}
def springy(r, y):
    if r['d'] is None: return False
    dt = D0 + datetime.timedelta(r['d']); return dt.year > y and 3 <= dt.month <= 7
def wlt(ex):
    w = sum(1 for r, _ in ex if r['us'] > r['them']); l = sum(1 for r, _ in ex if r['us'] < r['them']); return [w, l, len(ex) - w - l]
for a in ARTS:
    i, y = a['id'], a['y']
    x = SX.get(i, {}).get(str(y)) or [0, 0, 0]; r0 = RT.get((i, y))
    hw = hl = ht = 0
    for g in BY.get((i, y), []):
        u, v = (g[4], g[5]) if g[2] == i else (g[5], g[4]); hw += u > v; hl += u < v; ht += u == v
    want = [(r0['w'] if r0 else 0) + x[0] - hw, (r0['l'] if r0 else 0) + x[1] - hl, (r0['t'] if r0 else 0) + x[2] - ht]
    if min(want) < 0 or not sum(want): want = None
    cin = carry.pop((i, y), [])
    E = entries(a['text']) or positional(a['text'])
    if not E and not cin: report.append([i, y, H['teams'][i][0], 'no schedule template']); continue
    rows = []
    for e in E:
        wlr = clean(e.get('w/l', '')).lower()[:1]
        sc = clean(e.get('score', '')).replace('½', '').replace('–', '-').replace('—', '-').replace('−', '-')
        m = re.search(r'(\d+)\s*-\s*(\d+)', sc)
        if wlr not in ('w', 'l', 't') or not m: continue          # cancelled, forfeited without a score, or not played
        p, q = int(m.group(1)), int(m.group(2)); hi, lo = max(p, q), min(p, q)
        us, them = (hi, lo) if wlr == 'w' else (lo, hi) if wlr == 'l' else (p, q)
        on = clean(e.get('opponent', '')); on = re.sub(r'(?<=\w)\(.*\)\s*$', '', re.sub(r'^(?:#|No\.)\s*\d+\s*', '', on)).strip(' *†‡')
        on = re.sub(r'^(?:at\s+|vs\.?\s*|@\s*)', '', on, flags=re.I)            # "at Dayton Athletic Club", "vs.LSU"
        on = re.sub(r'\s*\((?:rivalry|homecoming)\)\s*$', '', on, flags=re.I)
        if not on: continue
        loc = 'n' if e.get('neutral', '').lower().startswith('y') else 'a' if e.get('away', '').lower().startswith('y') else 'h'
        rows.append(dict(opp=on, us=us, them=them, loc=loc, d=day(y, clean(e.get('date', ''))), site=clean(e.get('site_cityst', '')) or clean(e.get('site_stadium', ''))))
    have = list(BY.get((i, y), []))
    # Match the schedule to the games we have, surest first: the same opponent (same score, or within 10 days), then the
    # same score within 10 days, then any game within 3 days. Taking the nearest date first matched Oklahoma A&M (Nov 16,
    # 1907) to our Texas game (Nov 15) and added Texas again.
    oids = [opp_id(r['opp'], i) for r in rows]; hit = [None] * len(rows)
    def side(g):
        home = g[2] == i; return ((g[4], g[5]) if home else (g[5], g[4])), (g[3] if home else g[2])
    near = lambda r, g, n: r['d'] is not None and abs(g[1] - r['d']) <= n
    tests = [lambda r, o, g: side(g)[1] == o and (side(g)[0] == (r['us'], r['them']) or near(r, g, 10)),
             lambda r, o, g: side(g)[0] == (r['us'], r['them']) and near(r, g, 10),
             lambda r, o, g: near(r, g, 3)]
    for test in tests:
        for n, r in enumerate(rows):
            if hit[n] is not None: continue
            g = next((g for g in have if test(r, oids[n], g)), None)
            if g is not None: hit[n] = g; have.remove(g)
    extra = [(r, oids[n]) for n, r in enumerate(rows) if hit[n] is None]
    own = [x for x in extra if not springy(x[0], y)]; spr = [x for x in extra if springy(x[0], y)]
    opts = [cin + extra, cin + own, extra, own]
    pick = next((o for o in opts if want and wlt(o) == list(want)), None)
    if pick is None:
        w, l, t = wlt(cin + extra)
        report.append([i, y, H['teams'][i][0], f'schedule gives {w}-{l}-{t} missing, season records say {"-".join(map(str, want or [0, 0, 0]))}'])
        # The season records (the standard for every total) disagree with the schedule. Keep the schedule's games anyway:
        # where it has more wins, losses or ties than the records, the surplus is marked "not counted", most likely the
        # games against clubs, high schools and all-star teams the records leave out; where it has fewer, the season
        # records still supply the rest. Counted games never exceed the records, so no total changes.
        if not want or not extra: continue
        # Every game Wikipedia lists counts, including games against alumni, clubs, high schools and all-star teams,
        # which the season records often leave out. Where the schedule has more wins, losses or ties than the records,
        # the surplus is written to the adjustments file so every total (Team history, Blue bloods, the wins race)
        # includes it; where it has fewer, the season records still supply the rest.
        out = [(r, oid, r['d'] if r['d'] is not None else (datetime.date(y, 10, 1) - D0).days + n * 7, 0) for n, (r, oid) in enumerate(extra)]
        got = wlt([(r, oid) for r, oid, _, _ in out]); dif = [got[k] - want[k] for k in range(3)]
        if min(dif) >= 0 or sum(got) > sum(want):
            # at least as many of every result, or more games overall: Wikipedia's record stands, so the adjustment can
            # also take away a result the records have and the schedule doesn't
            if any(dif): adj.setdefault(i, {})[str(y)] = dif
        elif max(dif) > 0:
            # as many games or fewer but a result differs (Kansas State 1898: records 2-0-2, Wikipedia 1-1-2): the records
            # stand, and the schedule's surplus result is shown but not counted, the latest such game being the guess
            res = lambda r: 0 if r['us'] > r['them'] else 1 if r['us'] < r['them'] else 2
            out.sort(key=lambda e: e[2])
            for k in range(3):
                n = dif[k]
                for m in range(len(out) - 1, -1, -1):
                    if n <= 0: break
                    if res(out[m][0]) == k: out[m] = out[m][:3] + (3,); n -= 1
        partial[i].append(y); picked[(i, y)] = out
        continue
    if spr and not any(x in pick for x in spr): carry[(i, y + 1)] = spr
    seasons[i].append(y)
    picked[(i, y)] = [(r, oid, r['d'] if r['d'] is not None else (datetime.date(y, 10, 1) - D0).days + n * 7, 0) for n, (r, oid) in enumerate(pick)]
# Each game carries the team whose article it came from (last field), and counts only for that team and for opponents
# new to our data. Two kept seasons' articles often list the same game with another name for the opponent ("Mississippi
# A&M") or another score; crediting each article's games only to its own team keeps every kept season exactly right.
for (i, y), L in sorted(picked.items()):
    for r, oid, d, nc in L:
        h, aw, hs, as_ = (oid, i, r['them'], r['us']) if r['loc'] == 'a' else (i, oid, r['us'], r['them'])
        games.append([y, d, h, aw, hs, as_, 1 if r['loc'] == 'n' else 0, 0, -1, 0, 0, r['site'] if r['loc'] == 'n' else '', i, nc])
used = {g[2] for g in games} | {g[3] for g in games}
json.dump({'teams': {k: v for k, v in new_teams.items() if k in used}, 'games': sorted(games), 'seasons': {k: sorted(v) for k, v in seasons.items()}, 'partial': {k: sorted(v) for k, v in partial.items()}},
          open(outp, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
# A game Wikipedia files in season y but played in January to July of y+1 (Alabama lost to Auburn on February 22,
# 1893, in its 1892 season) is often in the season records under y+1. When season y's record now includes it and
# y+1's records have a result of that kind our games don't cover, take it out of y+1 so it isn't counted twice.
def rec(i, y):
    r0 = RT.get((i, y)); x = SX.get(i, {}).get(str(y)) or [0, 0, 0]; a = adj.get(i, {}).get(str(y), [0, 0, 0])
    return [(r0[k] if r0 else 0) + x[j] + a[j] for j, k in enumerate('wlt')]
def counted(i, y):
    q = [0, 0, 0]
    for g in BY.get((i, y), []):
        u, v = (g[4], g[5]) if g[2] == i else (g[5], g[4]); q[0 if u > v else 1 if u < v else 2] += 1
    for r, oid, d, nc in picked.get((i, y), []):
        if not nc: q[0 if r['us'] > r['them'] else 1 if r['us'] < r['them'] else 2] += 1
    return q
moved = 0
for i in sorted(adj):
    for ys in sorted(adj[i], key=int):
        y = int(ys)
        for r, oid, d, nc in picked.get((i, y), []):
            k = 0 if r['us'] > r['them'] else 1 if r['us'] < r['them'] else 2
            dt = D0 + datetime.timedelta(d)
            if nc or dt.year != y + 1 or dt.month > 7 or adj[i][ys][k] <= 0: continue
            if rec(i, y + 1)[k] - counted(i, y + 1)[k] > 0:
                a1 = adj.setdefault(i, {}).setdefault(str(y + 1), [0, 0, 0]); a1[k] -= 1; moved += 1
print(moved, 'games played early in the next year taken out of the records for that next season')
# seasons the school's own schedule says never happened, whose games the season records took from the seasons around them.
# USC 1892: Winsipedia's 1892 is the Feb 22, 1892 loss to Loyola (USC's 1891 season) and the Jan 14, 1893 win over the
# Chaw-Sir Club (USC's 1893 season); usctrojans.com has no 1892 season, and both games are already in 1891 and 1893.
NO_SEASON = {('30', 1892)}
# seasons whose extra games in the season records are Winsipedia errors: a game listed twice under two names
# (Monmouth, Jackson St./Jacksonville State, Abeline/Abilene Christian, Pacific (OR)/Pacific (CA), Cal Poly-Pomona/Cal Poly,
# South Dakota/South Dakota State, Saint Joseph's (IN)/(PA)) or games that belong to other schools (Virginia 1976 and 1978). The game data has the season whole.
SEASON_RECORD_ERRORS = {('2168', 1968), ('2226', 2023), ('2229', 2024), ('5', 2021), ('2393', 2021), ('36', 1978), ('36', 2017), ('278', 1975), ('278', 2015), ('258', 1976), ('258', 1978), ('23', 1979), ('2649', 1962), ('328', 1963),
                        ('333', 1931)}   # Winsipedia lists Alabama's Chattanooga game twice (Dec 2 49-0, Dec 5 39-0); Wikipedia 9-1
for i, y in NO_SEASON | SEASON_RECORD_ERRORS:
    x = SX.get(i, {}).get(str(y))
    if x: adj.setdefault(i, {})[str(y)] = [-v for v in x]
adjp = os.path.join(os.path.dirname(os.path.abspath(outp)), 'wikiadj.json')
json.dump(adj, open(adjp, 'w', encoding='utf8'), separators=(',', ':'))
print(sum(len(v) for v in adj.values()), 'seasons where the Wikipedia record replaces the season records; net change', [sum(v[k] for d in adj.values() for v in d.values()) for k in range(3)], 'W/L/T, written to', adjp, ';', sum(1 for g in games if g[13]), 'games not counted where a result differs')
if repp: json.dump(report, open(repp, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
print(sum(len(v) for v in partial.values()), 'seasons where Wikipedia and the season records disagree, kept with every Wikipedia game counted')
print(len(games), 'games in', sum(len(v) for v in seasons.values()), 'seasons kept;', len(report), 'seasons left to the season records;',
      len([k for k in new_teams if k in used]), 'new opponents')
