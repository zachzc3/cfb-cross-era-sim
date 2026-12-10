"""Download CollegeFootballData's recruiting data: every high-school recruit of each class, and each team's class rank.
Usage: python -I fetch_recruiting.py <cfbd.key> <out_dir> [first_year] [last_year]
Writes <out_dir>/players_<year>.json and <out_dir>/teams_<year>.json, one request at a time. The ratings are the
247Sports Composite as CollegeFootballData serves it. Keep the raw files local; build_recruiting.py makes the site file."""
import json, os, sys, time, urllib.request, urllib.error
keyp, out = sys.argv[1:3]
y0 = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
y1 = int(sys.argv[4]) if len(sys.argv) > 4 else 2027
key = open(keyp, encoding='utf8').read().strip()
os.makedirs(out, exist_ok=True)

def get(path):
    err = None
    for a in range(5):
        try:
            r = urllib.request.Request('https://api.collegefootballdata.com' + path, headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
            with urllib.request.urlopen(r, timeout=90) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): raise
            err = e; time.sleep(2 * (a + 1))
        except Exception as e:
            err = e; time.sleep(2 * (a + 1))
    raise err

for y in range(y0, y1 + 1):
    for kind, path in (('players', f'/recruiting/players?year={y}&classification=HighSchool'), ('teams', f'/recruiting/teams?year={y}')):
        op = os.path.join(out, f'{kind}_{y}.json')
        if os.path.exists(op): continue
        try: d = get(path)
        except Exception as e: print(y, kind, 'failed:', e, file=sys.stderr); continue
        json.dump(d, open(op, 'w', encoding='utf8'))
        print(y, kind, len(d), file=sys.stderr)
        time.sleep(0.5)
