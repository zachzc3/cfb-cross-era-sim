"""Merge the names a stadium has had into one venue, so the maps show one dot per stadium.
Usage: python build_venue_alias.py <history.json> <venue_renames.json> <out venuealias.json>
venue_renames.json lists renames checked by hand as the same stadium: [city, state, old name, new name, (the new name's state, where the data gives it another)]
(Shields-Watkins Field became Neyland Stadium; a different field in the same city, like Waite Field, is not listed).
Venues with the same name, city and state are merged too (the data has some stadiums under two ids; all such pairs
sit at the same place). Each venue goes to the id the stadium's latest games use.
Writes {old venue index: new venue index}; the page applies it when it loads history.json.
"""
import json, sys
from collections import defaultdict
H = json.load(open(sys.argv[1], encoding='utf8')); V = H['venues']; R = json.load(open(sys.argv[2], encoding='utf8'))
last = defaultdict(int); n = defaultdict(int)
for g in H['games']: last[g[8]] = max(last[g[8]], g[0]); n[g[8]] += 1
for t in H['teams'].values():
    if t[3] is not None and t[3] >= 0: n[t[3]] += 1
ids = defaultdict(list)                                    # (name, city, state) -> venue ids in use
for i, v in enumerate(V):
    if v[0] and n[i]: ids[(v[0], v[1], v[2])].append(i)
par = {}
def find(i):
    while i in par: i = par[i]
    return i
def best(c): return max(c, key=lambda i: (last[i], n[i]))
def join(a, b):                                            # a's stadium is b's
    a, b = find(a), find(b)
    if a != b: par[a] = b
for k, c in ids.items():
    b = best(c)
    for i in c: join(i, b)
miss = []
for city, st, old, new, *st2 in R:
    a, b = ids.get((old, city, st)), ids.get((new, city, st2[0] if st2 else st))
    if not a or not b: miss.append((city, st, old, new)); continue
    join(a[0], b[0])
# each stadium goes to the id with the latest games
grp = defaultdict(list)
for i in {i for c in ids.values() for i in c}: grp[find(i)].append(i)
out = {}
for c in grp.values():
    b = best(c)
    for i in c:
        if i != b: out[str(i)] = b
json.dump(out, open(sys.argv[3], 'w', encoding='utf8'), separators=(',', ':'), sort_keys=True)
print(len(out), 'venues merged into', len({v for v in out.values()}), 'stadiums')
for m in miss: print('  not found:', *m)
