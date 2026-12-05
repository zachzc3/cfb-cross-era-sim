"""Each season's conference divisions (SEC East and West, Big Ten Legends and Leaders...) from CollegeFootballData.
Usage: python fetch_divisions.py <key_file> <confs.json> <out divisions.json> [first year]
Asks /teams?year=Y for every season from the first year (default 1930) to the last in confs.json, one request at a
time, a second apart. Keeps teams in confs.json's conferences that season whose CFBD record names a division.
Writes {year: {conference: {division: [team ids]}}}, only for conferences split into two or more divisions.
"""
import json, sys, time, urllib.request
from collections import defaultdict

key = open(sys.argv[1]).read().strip(); C = json.load(open(sys.argv[2], encoding='utf8')); outp = sys.argv[3]
first = int(sys.argv[4]) if len(sys.argv) > 4 else 1930
def get(path):
    for a in range(5):
        try:
            r = urllib.request.Request('https://api.collegefootballdata.com' + path, headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception as e:
            err = e; time.sleep(3 * (a + 1))
    print('FAIL', path, err, flush=True); return None
out = {}
for y in range(first, max(map(int, C)) + 1):
    T = get(f'/teams?year={y}'); time.sleep(1)
    if not T: continue
    mem = {str(i): c for c, ids in C.get(str(y), {}).items() for i in ids}
    d = defaultdict(lambda: defaultdict(list))
    for t in T:
        i = str(t['id'])
        if t.get('division') and i in mem: d[mem[i]][t['division']].append(i)
    d = {c: {k: sorted(v, key=int) for k, v in sorted(dv.items())} for c, dv in d.items() if len(dv) >= 2}
    if d: out[str(y)] = d
    print(y, {c: {k: len(v) for k, v in dv.items()} for c, dv in d.items()}, flush=True)
json.dump(out, open(outp, 'w', encoding='utf8'), separators=(',', ':'))
print(len(out), 'seasons with divisions')
