"""Download the Wikipedia article of every head coach named in the team-season articles.
Usage: python -I fetch_coach_pages.py <wiki/pages.jsonl> <out_dir>
Writes <out_dir>/coaches.jsonl ({"q": title asked, "title": resolved title, "text"}) and <out_dir>/seasons.json
({"year|teamid": coach article title}). Batches of 25 titles, one request at a time, per Wikipedia's API etiquette."""
import json, sys, os, re, time, gzip, urllib.request, urllib.parse
pages, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
seasons, titles = {}, set()
for l in open(pages, encoding='utf8'):
    p = json.loads(l)
    m = re.search(r'\|\s*head_coach\s*=\s*([^\n]*)', p['text'])
    if not m: continue
    t = re.findall(r'\[\[([^\]|#]+)', m.group(1))
    if not t: continue
    t = t[0].strip(); t = t[0].upper() + t[1:]
    seasons[f"{p['y']}|{p['id']}"] = t; titles.add(t)
json.dump(seasons, open(os.path.join(out, 'seasons.json'), 'w', encoding='utf8'))
done = set()
op = os.path.join(out, 'coaches.jsonl')
if os.path.exists(op):
    for l in open(op, encoding='utf8'): done.add(json.loads(l)['q'])
todo = sorted(titles - done)
print(len(titles), 'titles,', len(todo), 'to fetch', file=sys.stderr)
def api(ts):
    q = urllib.parse.urlencode(dict(action='query', prop='revisions', rvprop='content', rvslots='main', redirects=1,
                                    titles='|'.join(ts), format='json', formatversion=2, maxlag=5))
    for attempt in range(8):
        try:
            req = urllib.request.Request('https://en.wikipedia.org/w/api.php?' + q, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
            resp = urllib.request.urlopen(req, timeout=90); raw = resp.read()
            if resp.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)
            r = json.loads(raw)
            if 'error' in r and r['error'].get('code') == 'maxlag': time.sleep(10 * (attempt + 1)); continue
            return r
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(5 * (attempt + 1))
    return None
with open(op, 'a', encoding='utf8') as f:
    for i in range(0, len(todo), 25):
        B = todo[i:i + 25]; r = api(B)
        if not r: continue
        q = r['query']; back = {}
        for n in q.get('normalized', []): back[n['to']] = n['from']
        for n in q.get('redirects', []): back[n['to']] = back.get(n['from'], n['from'])
        for p in q['pages']:
            if p.get('missing') or not p.get('revisions'): continue
            f.write(json.dumps({'q': back.get(p['title'], p['title']), 'title': p['title'], 'text': p['revisions'][0]['slots']['main']['content']}, ensure_ascii=False) + '\n')
        f.flush(); time.sleep(1)
        if i % 500 == 0: print(i, file=sys.stderr)
print('done', file=sys.stderr)
