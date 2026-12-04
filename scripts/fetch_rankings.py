"""Download every weekly poll (AP Top 25, Coaches Poll, ...) from CollegeFootballData.
Usage: python fetch_rankings.py <key_file> <out_dir>
Writes <out_dir>/rank<year>.json: the regular-season and postseason /rankings answers for 1936-2026.
"""
import json, os, sys, time, urllib.request

key = open(sys.argv[1]).read().strip()
out = sys.argv[2]; os.makedirs(out, exist_ok=True)

def get(path):
    for a in range(5):
        try:
            r = urllib.request.Request('https://api.collegefootballdata.com' + path, headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception as e:
            err = e; time.sleep(3 * (a + 1))
    print('FAIL', path, err, file=sys.stderr); return []

for y in range(1936, 2027):
    p = os.path.join(out, f'rank{y}.json')
    if os.path.exists(p): continue
    weeks = get(f'/rankings?year={y}&seasonType=regular') + get(f'/rankings?year={y}&seasonType=postseason')
    json.dump(weeks, open(p, 'w'))
    if y % 10 == 0: print(y, len(weeks), 'weeks', file=sys.stderr, flush=True)
    time.sleep(0.5)
print('done', file=sys.stderr)
