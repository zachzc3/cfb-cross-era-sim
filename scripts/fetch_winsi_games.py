"""Download Winsipedia's schedule page for every season where a program's record still has games with no details: games
in the season records (seasonsx.json + wikiadj.json) beyond the games in history.json and extragames.json.
Usage: python fetch_winsi_games.py <history.json> <ratings.json> <seasonsx.json> <wikiadj.json> <extragames.json> <out_dir>
Reads https://www.winsipedia.com/<team>/schedule/<year> (allowed by its robots.txt), one page at a time, two seconds apart.
Lower-division seasons are left out.
Writes <out_dir>/<team id>_<year>.html and <out_dir>/need.json ([[team id, year, slug, [w, l, t] missing]]).
Pages already in out_dir are not fetched again.
"""
import json, os, re, sys, time, unicodedata, urllib.request, urllib.error
from collections import defaultdict

hist, ratp, sxp, adjp, xgp, out = sys.argv[1:7]
os.makedirs(out, exist_ok=True)
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
H = json.load(open(hist, encoding='utf8')); T = H['teams']

# Winsipedia's names for programs, as in fetch_winsipedia.py
ALT = {'Miami': 'miami-fl', 'Miami (OH)': 'miami-oh', 'Texas A&M': 'texas-am', 'UL Monroe': 'louisiana-monroe', 'Louisiana': 'louisiana-lafayette',
       'App State': 'appalachian-state', 'Massachusetts': 'umass', 'UConn': 'connecticut', 'NC State': 'north-carolina-state',
       'Florida International': 'fiu', 'VMI': 'virginia-military-institute', 'The Citadel': 'citadel', 'Georgetown': 'georgetown-dc',
       'Sam Houston': 'sam-houston', 'Sam Houston State': 'sam-houston', 'Southern': 'southern-la', 'Florida A&M': 'florida-am',
       'Prairie View': 'prairie-view-am', 'Texas A&M-Commerce': 'texas-am-commerce', 'UT Martin': 'tennessee-martin',
       'Grambling': 'grambling-st', 'Jackson State': 'jackson-st', 'Tennessee State': 'tennessee-st', 'Portland State': 'portland-st', 'Illinois State': 'illinois-st', 'Indiana State': 'indiana-st',
       'McNeese': 'mcneese-st', 'Sacramento State': 'sacramento-st', 'Texas-Arlington': 'texas-arlington'}
def slug(n):
    if n in ALT: return ALT[n]
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower().replace('&', '').replace("'", '').replace('.', '')
    return re.sub(r'[^a-z0-9]+', '-', n).strip('-')
def missing(H, ratp, sxp, adjp, xgp):
    """{(id, year): [w, l, t]} the page shows as 'from season records' (index.html's hX)"""
    R = {(str(x['id']), x['y']): (x['w'], x['l'], x['t']) for x in json.load(open(ratp, encoding='utf8'))['rows']}
    SX = json.load(open(sxp, encoding='utf8')); A = json.load(open(adjp, encoding='utf8')); XG = json.load(open(xgp, encoding='utf8'))
    q = defaultdict(lambda: [0, 0, 0])
    def put(i, y, u, v):
        if u is None or v is None: return
        q[(i, y)][0 if u > v else 1 if u < v else 2] += 1
    for g in H['games']:
        put(str(g[2]), g[0], g[4], g[5]); put(str(g[3]), g[0], g[5], g[4])
    for g in XG['games']:
        if g[13]: continue
        i = str(g[12]); put(i, g[0], *((g[4], g[5]) if str(g[2]) == i else (g[5], g[4])))
    m = {}
    for i, ys in SX.items():
        for y, x in ys.items():
            a = A.get(i, {}).get(y, [0, 0, 0]); r = R.get((i, int(y)), (0, 0, 0)); c = q[(i, int(y))]
            v = [max(0, r[k] + x[k] + a[k] - c[k]) for k in range(3)]
            if sum(v): m[(i, int(y))] = v
    return m

if __name__ == '__main__':
    def get(url):
        for a in range(4):
            try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60).read().decode('utf8')
            except urllib.error.HTTPError as e:
                if e.code == 404: return None
                time.sleep(20 * (a + 1))
            except Exception: time.sleep(20 * (a + 1))
        return None
    M = missing(H, ratp, sxp, adjp, xgp)
    # lower-division seasons are left out, as on the page (index.html's lowDiv)
    S = defaultdict(set)
    for x in json.load(open(ratp, encoding='utf8'))['rows']: S[str(x['id'])].add(x['y'])
    DEBUT = {'326': 2012, '2534': 2023}
    def low(i, y):
        if S[i] and all(1971 <= v <= 1981 for v in S[i]): return True
        d = DEBUT.get(i, min(S[i]) if S[i] else 9999)
        if d == 9999: return False
        return (d > 1978 and y < d) or (y > 1978 and y > d and y not in S[i])
    need = sorted([i, y, slug(T[i][0]), v] for (i, y), v in M.items() if i in T and T[i][4] and not low(i, y))
    json.dump(need, open(os.path.join(out, 'need.json'), 'w', encoding='utf8'))
    print(len(need), 'seasons to fetch', flush=True)
    n = 0
    for i, y, s, _ in need:
        f = os.path.join(out, f'{i}_{y}.html')
        if os.path.exists(f): continue
        page = get(f'https://www.winsipedia.com/{s}/schedule/{y}'); time.sleep(2)
        open(f, 'w', encoding='utf8').write(page or ''); n += 1
        if n % 50 == 0: print(n, 'fetched', flush=True)
    print('done,', n, 'fetched')
