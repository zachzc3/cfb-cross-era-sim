"""Build teamloc.json: each program's home city and coordinates, from its home stadium in history.json.

    python scripts/build_teamloc.py history.json teamloc.json
"""
import json, sys

h = json.load(open(sys.argv[1], encoding='utf8'))
# programs with no home stadium on file: use the stadium of most of their non-neutral home games
home = {}
for g in h['games']:
    if g[8] is not None and g[8] >= 0 and not g[6]:
        c = home.setdefault(g[2], {})
        c[g[8]] = c.get(g[8], 0) + 1
out = {}
for tid, t in h['teams'].items():
    v = t[3]
    if v is None and tid in home:
        v = max(home[tid].items(), key=lambda kv: kv[1])[0]
    if v is None:
        continue
    name, city, st, lat, lon, country = h['venues'][v]
    if lat is None or lon is None:
        continue
    out[tid] = [round(lat, 3), round(lon, 3), city or '', st or '']
json.dump(out, open(sys.argv[2], 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print(len(out), 'programs')
