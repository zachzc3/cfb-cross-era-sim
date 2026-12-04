"""Download each top-division program's Wikipedia "List of <school> <mascot> football seasons" article.
Usage: python fetch_seasons.py <history.json> <cfbd teams.json> <out_dir>
Writes <out_dir>/seasons.jsonl (one {"id", "title", "text"} per article found) and <out_dir>/missing.json.
Requests are batched 25 titles at a time and sent one after another, as Wikipedia's API etiquette asks.
"""
import json, sys, os, time, gzip, urllib.request, urllib.error, urllib.parse

hist, teamsp, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
H = json.load(open(hist, encoding='utf8'))
T = {str(t['id']): t for t in json.load(open(teamsp, encoding='utf8'))}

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

# schools whose seasons article is not "<school> <mascot>"
ALT = {'Pennsylvania': 'Penn Quakers', 'App State': 'Appalachian State Mountaineers', 'Miami (OH)': 'Miami RedHawks',
       "Hawai'i": 'Hawaii Rainbow Warriors', 'San José State': 'San Jose State Spartans', 'UL Monroe': 'Louisiana–Monroe Warhawks',
       'Massachusetts': 'UMass Minutemen', 'Delaware': "Delaware Fightin' Blue Hens", 'Texas-Arlington': 'UT Arlington Mavericks',
       'Southern': 'Southern Jaguars', 'Long Beach State': 'Long Beach State 49ers', 'Wichita State': 'Wichita State Shockers',
       'Centre': 'Centre Praying Colonels', 'Sewanee': 'Sewanee Tigers', 'Holy Cross': 'Holy Cross Crusaders', 'Colgate': 'Colgate Raiders',
       'Furman': 'Furman Paladins', 'Georgetown': 'Georgetown Hoyas', 'Marquette': 'Marquette Golden Avalanche', 'Detroit Mercy': 'Detroit Titans'}
want = {}                                      # title -> team id
for i, t in H['teams'].items():
    c = T.get(i)
    if t[4] and c and c.get('mascot'):
        want[f"List of {ALT.get(c['school'], c['school'] + ' ' + c['mascot'])} football seasons"] = i
titles, found = list(want), set()
with open(os.path.join(out, 'seasons.jsonl'), 'w', encoding='utf8') as f:
    for k in range(0, len(titles), 25):
        r = api(titles[k:k + 25])['query']
        back = {}
        for m in r.get('normalized', []) + r.get('redirects', []): back[m['to']] = back.get(m['from'], m['from'])
        for p in r['pages']:
            if p.get('missing') or 'revisions' not in p: continue
            src = p['title']
            while src in back and src not in want: src = back[src]
            if src not in want: continue
            f.write(json.dumps({'id': want[src], 'title': p['title'], 'text': p['revisions'][0]['slots']['main']['content']}, ensure_ascii=False) + '\n')
            found.add(src)
        print(k + 25, 'asked,', len(found), 'found', flush=True); time.sleep(1)
json.dump(sorted(set(titles) - found), open(os.path.join(out, 'missing.json'), 'w'), indent=0)
print(len(found), 'of', len(titles), 'found')
