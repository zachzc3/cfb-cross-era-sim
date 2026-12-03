"""Download all games 1869-2026 plus teams and venues from CollegeFootballData.
Usage: fetch_cfbd.py <key_file> <out_dir>   (key stays in a local file, never in the repo)"""
import json, sys, os, time, urllib.request, concurrent.futures as cf
key = open(sys.argv[1]).read().strip(); out = sys.argv[2]
def get(path):
    for a in range(5):
        try:
            r = urllib.request.Request('https://api.collegefootballdata.com' + path, headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception as e:
            err = e; time.sleep(2 * (a + 1))
    print('FAIL', path, err, flush=True); return None
json.dump(get('/teams'), open(os.path.join(out, 'teams.json'), 'w'))
json.dump(get('/venues'), open(os.path.join(out, 'venues.json'), 'w'))
def yr(y):
    d = get(f'/games?year={y}&seasonType=both')
    if d is not None: json.dump(d, open(os.path.join(out, f'g{y}.json'), 'w'))
    return y, None if d is None else len(d)
with cf.ThreadPoolExecutor(4) as ex:
    res = list(ex.map(yr, range(1869, 2027)))
print('years', len(res), 'failed', [y for y, n in res if n is None], 'games', sum(n or 0 for y, n in res))
