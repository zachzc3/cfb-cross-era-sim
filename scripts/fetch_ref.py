"""Download real-world reference rankings for the Season tab: final AP poll (1936-),
final College Football Playoff committee ranking (2014-) and ESPN FPI (2005-).
Usage: python fetch_ref.py <key_file> <cfbd_teams.json> <out seasonref.json>"""
import json, sys, time, urllib.request, concurrent.futures as cf
key = open(sys.argv[1]).read().strip()
teams = json.load(open(sys.argv[2], encoding='utf8'))
byname = {t['school']: str(t['id']) for t in teams}
def get(path):
    for a in range(5):
        try:
            r = urllib.request.Request('https://api.collegefootballdata.com' + path, headers={'Authorization': 'Bearer ' + key})
            return json.load(urllib.request.urlopen(r, timeout=60))
        except Exception as e:
            err = e; time.sleep(2 * (a + 1))
    print('FAIL', path, err); return None
def last_poll(weeks, name):
    best = None
    for w in weeks or []:
        for p in w['polls']:
            if p['poll'] == name and p['ranks']:
                k = (1 if w['seasonType'] == 'postseason' else 0, w['week'])
                if best is None or k > best[0]: best = (k, {str(r['teamId']): r['rank'] for r in p['ranks']}, w['seasonType'], w['week'])
    return best
def year(y):
    out = {}
    post = get(f'/rankings?year={y}&seasonType=postseason') or []
    reg = (get(f'/rankings?year={y}&seasonType=regular') or []) if (y >= 2014 or not last_poll(post, 'AP Top 25')) else []
    ap = last_poll(post + reg, 'AP Top 25')
    if ap: out['ap'] = ap[1]; out['apLabel'] = 'final' if ap[2] == 'postseason' else f'week {ap[3]}'
    cfp = last_poll(reg + post, 'Playoff Committee Rankings')
    if cfp: out['cfp'] = cfp[1]
    if y >= 2005:
        f = get(f'/ratings/fpi?year={y}') or []
        out['fpi'] = {byname[r['team']]: [round(r['fpi'], 1), (r.get('resumeRanks') or {}).get('fpi')] for r in f if r['team'] in byname and r.get('fpi') is not None}
    return y, out
with cf.ThreadPoolExecutor(4) as ex:
    res = dict(ex.map(year, range(1936, 2027)))
json.dump({str(y): v for y, v in res.items() if v}, open(sys.argv[3], 'w'), separators=(',', ':'))
print('years', len(res), 'with AP', sum(1 for v in res.values() if 'ap' in v), 'with CFP', sum(1 for v in res.values() if 'cfp' in v), 'with FPI', sum(1 for v in res.values() if v.get('fpi')))
print('2026', {k: (v if k == 'apLabel' else len(v)) for k, v in res[2026].items()})
