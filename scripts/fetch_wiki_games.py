"""Download the Wikipedia season articles ("1896 Kansas State Aggies football team") for the seasons where a program's
game data is missing games (seasonsx.json), so build_wiki_games.py can read their schedules.
Usage: python fetch_wiki_games.py <history.json> <seasonsx.json> <confs.json> <seasons.jsonl> <out_dir> [all]
  seasons.jsonl is fetch_seasons.py's output: each program's "List of ... football seasons" article, whose year links
  name the season articles. Without "all", only programs in the ACC, Big 12, Big Ten and SEC in 2026, plus Notre Dame.
Writes <out_dir>/articles.jsonl ({"id", "y", "title", "text"}) and <out_dir>/nolink.json (seasons with no article link).
Requests ask for 20 titles at a time and are sent one after another, as Wikipedia's API etiquette asks.
"""
import json, sys, os, re, time, gzip, urllib.request, urllib.error, urllib.parse

hist, sxp, confp, seasp, out = sys.argv[1:6]
ALL = len(sys.argv) > 6 and sys.argv[6] == 'all'
os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
H = json.load(open(hist, encoding='utf8')); SX = json.load(open(sxp, encoding='utf8')); C = json.load(open(confp, encoding='utf8'))['2026']
P4 = {i for k in ('ACC', 'Big 12', 'Big Ten', 'SEC') for i in C.get(k, [])} | {'87'}

def api(titles):
    q = urllib.parse.urlencode(dict(action='query', prop='revisions', rvprop='content', rvslots='main', redirects=1,
                                    titles='|'.join(titles), format='json', formatversion=2, maxlag=5))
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

# the season article each year links to, from the seasons list
links = {}
for line in open(seasp, encoding='utf8'):
    d = json.loads(line)
    for y, t in re.findall(r'\[\[((?:18|19|20)\d\d) ([^\]|#]*?football team)', d['text']):
        links.setdefault((d['id'], int(y)), f'{y} {t}')
want, nolink = {}, []
for i, ys in SX.items():
    if not ALL and i not in P4: continue
    for y, v in ys.items():
        if not sum(v): continue
        t = links.get((i, int(y)))
        if t: want[t] = (i, int(y))
        else: nolink.append([i, int(y), H['teams'].get(i, [i])[0]])
print(len(want), 'season articles to fetch;', len(nolink), 'seasons with no article link', flush=True)
json.dump(nolink, open(os.path.join(out, 'nolink.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=0)
titles, got = sorted(want), 0
with open(os.path.join(out, 'articles.jsonl'), 'w', encoding='utf8') as f:
    for k in range(0, len(titles), 20):
        r = api(titles[k:k + 20])['query']
        back = {}
        for m in r.get('normalized', []) + r.get('redirects', []): back[m['to']] = back.get(m['from'], m['from'])
        for p in r['pages']:
            if p.get('missing') or 'revisions' not in p: continue
            src = p['title']
            while src in back and src not in want: src = back[src]
            if src not in want: continue
            i, y = want[src]
            f.write(json.dumps({'id': i, 'y': y, 'title': p['title'], 'text': p['revisions'][0]['slots']['main']['content']}, ensure_ascii=False) + '\n'); got += 1
        print(min(k + 20, len(titles)), 'asked,', got, 'found', flush=True); time.sleep(1)
print(got, 'of', len(titles), 'articles found')
