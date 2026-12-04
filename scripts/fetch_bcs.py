"""Download Wikipedia's "<year> NCAA Division I-A / FBS football rankings" articles for the BCS years (1998-2013).
Usage: python fetch_bcs.py <out_dir>
Writes <out_dir>/<year>.json ([title, wikitext]) one page at a time; pages already downloaded are skipped.
"""
import json, os, sys, time, urllib.request, urllib.parse, urllib.error

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'

def parse(title):
    u = 'https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(
        {'action': 'parse', 'page': title, 'prop': 'wikitext', 'format': 'json', 'redirects': 1, 'formatversion': 2})
    for a in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(30 * (a + 1))
    raise SystemExit('kept getting 429: ' + title)

for y in range(1998, 2014):
    p = os.path.join(out, f'{y}.json')
    if os.path.exists(p): continue
    for t in (f'{y} NCAA Division I FBS football rankings', f'{y} NCAA Division I-A football rankings'):
        d = parse(t); time.sleep(5)
        if 'parse' in d:
            json.dump([d['parse']['title'], d['parse']['wikitext']], open(p, 'w', encoding='utf8'), ensure_ascii=False)
            print(y, d['parse']['title'], file=sys.stderr, flush=True); break
    else:
        print(y, 'MISSING', file=sys.stderr)
