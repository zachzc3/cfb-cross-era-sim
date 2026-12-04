"""Season-by-season records for every top-division program, from Winsipedia's team schedule pages.
Usage: python fetch_winsipedia.py <history.json> <out winsi.json>
Reads https://www.winsipedia.com/<team>/schedules (allowed by its robots.txt), one page at a time, two seconds apart.
Winsipedia gives the NCAA's official records: vacated wins taken off, forfeits counted for the other team.
Writes {team id: {season: [wins, losses, ties]}}.
"""
import json, re, sys, time, unicodedata, urllib.request, urllib.error

hist, outp = sys.argv[1:3]
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
H = json.load(open(hist, encoding='utf8'))
def get(url):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60).read().decode('utf8')
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(20 * (a + 1))
        except Exception: time.sleep(20 * (a + 1))
    return None
sm = get('https://www.winsipedia.com/sitemap/teams.xml')
slugs = {u for u in re.findall(r'<loc>https://www\.winsipedia\.com/([a-z0-9-]+)</loc>', sm)}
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
out, miss = {}, []
for tid, t in H['teams'].items():
    if not t[4]: continue
    s = slug(t[0])
    if s not in slugs: miss.append(t[0]); continue
    page = get(f'https://www.winsipedia.com/{s}/schedules'); time.sleep(2)
    if not page: miss.append(t[0]); continue
    rec = {}
    for y, r in re.findall(r'(\d{4}) season, record (\d+-\d+(?:-\d+)?)', page):
        p = [int(v) for v in r.split('-')] + [0]
        rec.setdefault(y, p[:3])
    if rec: out[tid] = rec
    print(t[0], s, len(rec), flush=True)
json.dump(out, open(outp, 'w', encoding='utf8'), separators=(',', ':'))
print(len(out), 'programs;', 'not on Winsipedia:', sorted(miss))
