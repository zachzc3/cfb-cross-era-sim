"""Find Wikipedia season articles for the seasons fetch_wiki_games.py found no link to (its nolink.json) by guessing
their titles: "<year> <stem> football team", where the stems are the program's own season-article titles from other
years (from fetch_wiki_games.py's articles.jsonl), its school name and mascot from CFBD's teams.json, and the older
names below. Titles are checked 50 at a time; a guess counts only if it is an article (or redirects to one) titled
with the same year and ending in "football team". The articles found are then downloaded 20 at a time.
Usage: python guess_wiki_seasons.py <history.json> <cfbd teams.json> <nolink.json> <articles.jsonl> <out_dir>
Writes <out_dir>/articles.jsonl (the same shape as fetch_wiki_games.py's) and <out_dir>/found.json.
Requests are sent one after another.
"""
import json, sys, os, re, time, gzip, unicodedata, urllib.request, urllib.error, urllib.parse
from collections import defaultdict

hist, teamsp, nolp, artp, out = sys.argv[1:6]
os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
H = json.load(open(hist, encoding='utf8')); NL = json.load(open(nolp, encoding='utf8'))
CF = {str(t['id']): t for t in json.load(open(teamsp, encoding='utf8'))}
# names programs played under before their current one (Wikipedia titles each season by the name of that season)
OLD = {
    'Illinois State': ['Illinois State Normal Redbirds', 'Illinois State Normal', 'Illinois State Normal Cardinals', 'Illinois State Redbirds'],
    'Butler': ['Butler Christians', 'Butler Bulldogs'], 'Richmond': ['Richmond Spiders', 'Richmond Colts', 'Richmond College Spiders'],
    'Southern Illinois': ['Southern Illinois Maroons', 'Southern Illinois Normal Maroons', 'Southern Illinois Salukis'],
    'Indiana State': ['Indiana State Sycamores', 'Indiana State Normal Sycamores', 'Indiana State Teachers Sycamores', 'Indiana State Normal'],
    'Holy Cross': ['Holy Cross Crusaders', 'Holy Cross Purple'], 'Southern': ['Southern Jaguars', 'Southern Jaguar Cats'],
    'Alcorn State': ['Alcorn A&M Braves', 'Alcorn Braves', 'Alcorn State Braves'], 'Furman': ['Furman Purple Hurricane', 'Furman Paladins', 'Furman Hornets'],
    'Jackson State': ['Jackson State Tigers', 'Jackson College Tigers'], 'Grambling': ['Grambling Tigers', 'Grambling State Tigers', 'Louisiana Negro Normal Tigers'],
    'Colgate': ['Colgate Red Raiders', 'Colgate Raiders', 'Colgate Maroon'], 'Texas Southern': ['Texas Southern Tigers'],
    'McNeese': ['McNeese State Cowboys', 'McNeese Cowboys', 'Lake Charles Cowboys'], 'Texas State': ['Southwest Texas State Bobcats', 'Southwest Texas State Normal Bobcats'],
    'San José State': ['San Jose State Spartans', 'San Jose State Golden Raiders', 'San Jose State Teachers Spartans', 'San Jose Normal'],
    'Southern Miss': ['Mississippi Southern Southerners', 'Southern Miss Southerners', 'Mississippi State Teachers Yellow Jackets', 'Mississippi Normal'],
    'Lamar': ['Lamar Cardinals', 'Lamar Tech Cardinals', 'South Park Junior College'], 'Akron': ['Buchtel', 'Akron Zippers', 'Akron Zips', 'Buchtel College'],
    'Western Michigan': ['Western State Hilltoppers', 'Western Michigan Hilltoppers', 'Western State Normal Hilltoppers', 'Western State Normal'],
    'San Diego State': ['San Diego State Aztecs', 'San Diego State Teachers Aztecs', 'San Diego Normal'], 'Fordham': ['Fordham Maroon', 'Fordham Rams', 'St. John\'s (NY)'],
    'Western Carolina': ['Western Carolina Teachers Catamounts', 'Western Carolina Catamounts', 'Cullowhee Normal'], 'Dayton': ['Dayton Flyers', 'St. Mary\'s (OH)', 'Dayton'],
    'Iowa State': ['Iowa Agricultural Cardinals', 'Iowa Agricultural', 'Iowa State Cardinals', 'Iowa State Cyclones'],
    'Missouri State': ['Southwest Missouri State Bears', 'Springfield Bears', 'Springfield Normal'],
}

def api(params):
    q = urllib.parse.urlencode(dict(params, format='json', formatversion=2, maxlag=5))
    for attempt in range(8):
        try:
            req = urllib.request.Request('https://en.wikipedia.org/w/api.php?' + q, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
            resp = urllib.request.urlopen(req, timeout=90); raw = resp.read()
            if resp.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)
            r = json.loads(raw)
            if 'error' in r and r['error'].get('code') == 'maxlag': time.sleep(10 * (attempt + 1)); continue
            return r
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) or min(600, 30 * 2 ** attempt)
            print('retry', attempt, e, 'waiting', wait, 's', file=sys.stderr, flush=True); time.sleep(wait)
        except Exception as e:
            print('retry', attempt, e, file=sys.stderr, flush=True); time.sleep(30 * (attempt + 1))
    raise SystemExit('Wikipedia API kept failing')

ascii_ = lambda s: unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
stems = defaultdict(set)
for l in open(artp, encoding='utf8'):
    a = json.loads(l); m = re.match(r'^(?:18|19|20)\d\d (.+) football team$', a['title'])
    if m: stems[a['id']].add(m.group(1))
need = defaultdict(set)
for i, y, _ in NL: need[i].add(int(y))
guess = {}                                   # title -> (id, year)
for i, ys in need.items():
    name = H['teams'][i][0]; S = set(stems[i]) | set(OLD.get(name, [])) | {name, ascii_(name)}
    t = CF.get(i)
    if t and t.get('mascot'): S |= {f"{name} {t['mascot']}", f"{ascii_(name)} {t['mascot']}", f"{t['school']} {t['mascot']}"}
    for y in ys:
        for s in S: guess.setdefault(f'{y} {s} football team', (i, y))
print(len(guess), 'titles to try for', sum(len(v) for v in need.values()), 'seasons', flush=True)
found = {}                                   # resolved title -> (id, year)
G = sorted(guess)
for k in range(0, len(G), 50):
    r = api(dict(action='query', prop='info', redirects=1, titles='|'.join(G[k:k + 50])))['query']
    back = {}
    for m in r.get('normalized', []) + r.get('redirects', []): back[m['to']] = back.get(m['from'], m['from'])
    for p in r['pages']:
        if p.get('missing') or p.get('invalid'): continue
        src = p['title']
        while src in back and src not in guess: src = back[src]
        if src not in guess: continue
        i, y = guess[src]
        if re.match(rf'^{y} .+ football team$', p['title']) and (i, y) not in found.values(): found[p['title']] = (i, y)
    if k // 50 % 10 == 9: print(min(k + 50, len(G)), 'tried,', len(found), 'found', flush=True)
    time.sleep(1)
print(len(found), 'season articles found', flush=True)
json.dump(found, open(os.path.join(out, 'found.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=0)
T, n = sorted(found), 0
with open(os.path.join(out, 'articles.jsonl'), 'w', encoding='utf8') as f:
    for k in range(0, len(T), 20):
        r = api(dict(action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(T[k:k + 20])))['query']
        for p in r['pages']:
            if p.get('missing') or 'revisions' not in p or p['title'] not in found: continue
            i, y = found[p['title']]
            f.write(json.dumps({'id': i, 'y': y, 'title': p['title'], 'text': p['revisions'][0]['slots']['main']['content']}, ensure_ascii=False) + '\n'); n += 1
        time.sleep(1)
print(n, 'of', len(T), 'articles downloaded')
