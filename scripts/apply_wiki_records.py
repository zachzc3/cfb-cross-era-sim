"""Where a season's record still counts games we have no details for, but the season's Wikipedia article gives a record
that is exactly the games we have, the extra games are ones the season records counted twice or by mistake: take them off.
Run last, after build_winsi_games.py.
Usage: python apply_wiki_records.py <history.json> <ratings.json> <seasonsx.json> <wikiadj.json> <extragames.json> <articles.jsonl>
The articles are fetch_wiki_games.py's and guess_wiki_seasons.py's ({"id", "y", "title", "text"} per line); the record is
the infobox's "| record = 7–2–1". Rewrites wikiadj.json and prints each season changed.
"""
import json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

hist, ratp, sxp, adjp, xgp, artp = sys.argv[1:7]
sys.argv = sys.argv[:1] + [hist, ratp, sxp, adjp, xgp, '.']
from fetch_winsi_games import missing  # noqa: E402

H = json.load(open(hist, encoding='utf8')); T = H['teams']; XG = json.load(open(xgp, encoding='utf8'))
M = missing(H, ratp, sxp, adjp, xgp)
q = defaultdict(lambda: [0, 0, 0])                         # games we have details for, as the page counts them
def put(i, y, u, v):
    if u is None or v is None: return
    q[(i, y)][0 if u > v else 1 if u < v else 2] += 1
for g in H['games']: put(str(g[2]), g[0], g[4], g[5]); put(str(g[3]), g[0], g[5], g[4])
for g in XG['games']:
    if g[13]: continue
    i = str(g[12]); put(i, g[0], *((g[4], g[5]) if str(g[2]) == i else (g[5], g[4])))

def record(text):
    m = re.search(r'\|\s*record\s*=\s*([^\n|]*)', text)
    if not m: return None
    n = re.findall(r'\d+', re.sub(r'<ref.*?(</ref>|/>)|\{\{.*?\}\}|\[\[|\]\]', '', m.group(1)))
    return [int(x) for x in n[:3]] + [0] * (3 - len(n[:3])) if len(n) >= 2 else None

A = json.load(open(adjp, encoding='utf8')); done = []
for line in open(artp, encoding='utf8'):
    a = json.loads(line); k = (str(a['id']), int(a['y']))
    if k not in M or k[0] not in T: continue
    if record(a['text']) != q[k]: continue
    x = A.setdefault(k[0], {}).setdefault(str(k[1]), [0, 0, 0])
    for j in range(3): x[j] -= M[k][j]
    done.append((T[k[0]][0], k[1], M[k])); del M[k]
json.dump(A, open(adjp, 'w', encoding='utf8'), separators=(',', ':'))
print(len(done), 'seasons where the Wikipedia record is the games we have; taken off:', [sum(d[2][j] for d in done) for j in range(3)], 'W/L/T')
for d in sorted(done): print('  ', *d)
