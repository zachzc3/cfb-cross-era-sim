"""Download the Wikipedia article for every top-division team-season ("1990 Notre Dame Fighting Irish football team").
Usage: python fetch_wiki.py <history.json> <cfbd teams.json> <out_dir>
Writes <out_dir>/pages.jsonl (one {"title", "y", "id", "text"} per article found) and <out_dir>/missing.json.

Titles are first guessed from each school's current name and mascot. Older names ("Stanford Indians",
"Army Cadets") are learned from the schedule links on pages already fetched, and the misses retried.
Requests are batched 25 titles at a time and sent one after another, as Wikipedia's API etiquette asks.
"""
import json, sys, os, re, time, gzip, urllib.request, urllib.error, urllib.parse, datetime as dt

hist, teamsp, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
H = json.load(open(hist, encoding='utf8'))
T = {str(t['id']): t for t in json.load(open(teamsp, encoding='utf8'))}
D0 = dt.date.fromisoformat(H['d0'])

need = set()                       # (season, team id) for every top-division team-season
games = {}                         # (season, team id) -> [(date, opponent id, us, them)]
for g in H['games']:
    y, d, h, a, hs, as_ = g[0], D0 + dt.timedelta(days=g[1]), g[2], g[3], g[4], g[5]
    if g[12] & 1: need.add((y, h))
    if g[12] & 2: need.add((y, a))
    games.setdefault((y, h), []).append((d, a, hs, as_))
    games.setdefault((y, a), []).append((d, h, as_, hs))

stems = {}                         # team id -> {title stem: [years seen]}
for i, t in T.items():
    if t.get('mascot'): stems.setdefault(i, {})[f"{t['school']} {t['mascot']}"] = []

def api(titles):
    q = urllib.parse.urlencode(dict(action='query', prop='revisions', rvprop='content', rvslots='main', redirects=1,
                                    titles='|'.join(titles), format='json', formatversion=2, maxlag=5))
    for attempt in range(12):
        try:
            req = urllib.request.Request('https://en.wikipedia.org/w/api.php?' + q, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
            resp = urllib.request.urlopen(req, timeout=90); raw = resp.read()
            if resp.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)
            r = json.loads(raw)
            if 'error' in r and r['error'].get('code') == 'maxlag': time.sleep(10 * (attempt + 1)); continue
            return r
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) or min(600, 30 * 2 ** attempt)   # back off as long as Wikipedia asks
            print('retry', attempt, e, 'waiting', wait, 's', file=sys.stderr, flush=True); time.sleep(wait)
        except Exception as e:
            print('retry', attempt, e, file=sys.stderr, flush=True); time.sleep(30 * (attempt + 1))
    raise SystemExit('Wikipedia API kept failing')

LINK = re.compile(r'\[\[(\d{4}) ([^\]|#]+?) football team(?:\|[^\]]*)?\]\]')
ENTRY = re.compile(r'\{\{\s*CFB schedule entry(.*?)\n\}\}', re.S | re.I)
MON = {m: i for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], 1)}

def learn(y, tid, text):
    """Match schedule entries to known games to learn what Wikipedia calls each opponent that season."""
    mine = games.get((y, tid), [])
    for e in ENTRY.findall(text):
        f = dict((k.strip().lower(), v.strip()) for k, v in re.findall(r'\|\s*([\w/]+)\s*=\s*([^\n]*)', e))
        m = re.match(r'([A-Z][a-z]+)\s+(\d{1,2})', f.get('date', ''))
        lk = LINK.search(f.get('opponent', ''))
        if not m or not lk or m.group(1) not in MON: continue
        mo, dd = MON[m.group(1)], int(m.group(2))
        try: d = dt.date(y + (1 if mo < 7 else 0), mo, dd)
        except ValueError: continue
        near = [g for g in mine if abs((g[0] - d).days) <= 1]
        if len(near) == 1:
            stems.setdefault(near[0][1], {}).setdefault(lk.group(2), []).append(int(lk.group(1)))

have = {}
pf = os.path.join(out, 'pages.jsonl')
if os.path.exists(pf):
    for ln in open(pf, encoding='utf8'):
        p = json.loads(ln); have[(p['y'], p['id'])] = p['title']; learn(p['y'], p['id'], p['text'])
tried = set()
fo = open(pf, 'a', encoding='utf8')
for rnd in range(6):
    todo = []
    for (y, i) in sorted(need):
        if (y, i) in have: continue
        cand = sorted(stems.get(i, {}).items(), key=lambda kv: min([abs(y - x) for x in kv[1]] or [999]))
        for s, _ in cand:
            t = f'{y} {s} football team'
            if t not in tried: todo.append((t, y, i)); tried.add(t); break
    print(f'round {rnd}: {len(todo)} titles to try, {len(have)} found so far', file=sys.stderr, flush=True)
    if not todo: break
    for k in range(0, len(todo), 25):
        chunk = todo[k:k + 25]
        r = api([t for t, _, _ in chunk])['query']
        norm = {x['from']: x['to'] for x in r.get('normalized', [])}
        redir = {x['from']: x['to'] for x in r.get('redirects', [])}
        pages = {p['title']: p for p in r.get('pages', [])}
        for t, y, i in chunk:
            tt = norm.get(t, t); tt = redir.get(tt, tt); p = pages.get(tt)
            if not p or p.get('missing') or (y, i) in have: continue
            text = p['revisions'][0]['slots']['main']['content']
            have[(y, i)] = tt
            mt = re.match(r'\d{4} (.+) football team$', tt)
            if mt: stems.setdefault(i, {}).setdefault(mt.group(1), []).append(y)
            fo.write(json.dumps(dict(title=tt, y=y, id=i, text=text), ensure_ascii=False) + '\n')
            learn(y, i, text)
        fo.flush()
        if k % 1000 == 0: print(f'  {k + len(chunk)}/{len(todo)} · found {len(have)}', file=sys.stderr, flush=True)
        time.sleep(3)
miss = sorted(need - set(have))
json.dump([[y, i, T.get(i, {}).get('school', i)] for y, i in miss], open(os.path.join(out, 'missing.json'), 'w', encoding='utf8'))
print(f'done: {len(have)} of {len(need)} team-seasons found, {len(miss)} missing', file=sys.stderr)
