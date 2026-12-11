"""Download CollegeFootballData's NFL Draft picks for the years before nflverse's file starts (1967-1979; rounds 1-7).
Usage: python -I fetch_draft_cfbd.py <cfbd.key> <out_dir> [first_year] [last_year]
Writes <out_dir>/draft_<year>.json. Keep the raw files local; build_draft.py adds them to draft.json."""
import json, os, sys, time, urllib.request
keyp, out = sys.argv[1:3]
y0 = int(sys.argv[3]) if len(sys.argv) > 3 else 1967
y1 = int(sys.argv[4]) if len(sys.argv) > 4 else 1979
key = open(keyp, encoding='utf8').read().strip()
os.makedirs(out, exist_ok=True)
for y in range(y0, y1 + 1):
    op = os.path.join(out, f'draft_{y}.json')
    if os.path.exists(op): continue
    r = urllib.request.Request(f'https://api.collegefootballdata.com/draft/picks?year={y}', headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
    d = json.load(urllib.request.urlopen(r, timeout=90))
    json.dump(d, open(op, 'w', encoding='utf8'))
    print(y, len(d), file=sys.stderr)
    time.sleep(0.5)
