"""Download every team's AP poll summary from College Poll Archive (collegepollarchive.com).
Usage: python fetch_polls.py <out_dir>
Writes <out_dir>/teams/<teamid>.html. One request at a time, 10 seconds apart, as the site's robots.txt asks.
Pages already downloaded are skipped, so the script can be re-run to resume.
"""
import os, re, sys, time, urllib.request

out = sys.argv[1]
os.makedirs(os.path.join(out, 'teams'), exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
BASE = 'https://www.collegepollarchive.com'

def get(path):
    for attempt in range(5):
        try:
            req = urllib.request.Request(BASE + path, headers={'User-Agent': UA})
            return urllib.request.urlopen(req, timeout=60).read().decode('utf8', 'replace')
        except Exception as e:
            print('retry', attempt, path, e, file=sys.stderr, flush=True); time.sleep(30 * (attempt + 1))
    raise SystemExit('kept failing: ' + path)

idx = get('/football/ap/teams/index.cfm?filter=All')
open(os.path.join(out, 'index.html'), 'w', encoding='utf8').write(idx)
ids = sorted(set(re.findall(r'summary\.cfm\?teamid=(\d+)', idx)), key=int)
print(len(ids), 'teams', file=sys.stderr, flush=True)
for k, t in enumerate(ids):
    p = os.path.join(out, 'teams', f'{t}.html')
    if os.path.exists(p): continue
    time.sleep(10)
    open(p, 'w', encoding='utf8').write(get(f'/football/ap/teams/summary.cfm?teamid={t}'))
    if k % 20 == 0: print(f'{k + 1}/{len(ids)}', file=sys.stderr, flush=True)
print('done', file=sys.stderr)
