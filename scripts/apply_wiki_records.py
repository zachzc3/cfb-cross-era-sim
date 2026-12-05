"""Make each season's record the one in its Wikipedia article, which follows the school's record book (the NCAA's
official totals add up from these). Run last, after build_winsi_games.py.
Usage: python apply_wiki_records.py <history.json> <ratings.json> <seasonsx.json> <wikiadj.json> <extragames.json> <articles.jsonl>
The articles are fetch_wiki_games.py's and guess_wiki_seasons.py's ({"id", "y", "title", "text"} per line); the record is
the infobox's "| record = 7–2–1". An article is used only if its title is the program's own ("1925 Akron Zippers football
team", by a name the program's articles use three times or that holds its name), not a multi-season page, another
school's season or a wartime Student Army Training Corps team, and only where its record is plain (no vacated or
forfeited games, which vacated.json handles) and the season is over.
- Where the record is at least the games we have, result by result, the season records move to it (wikiadj.json); the
  difference is games with no details, or ones the season records counted that never happened (Winsipedia lists a game
  twice).
- Where we have more games of a result than the record counts, the games we added from Wikipedia or Winsipedia whose
  score the article doesn't give are the ones the school doesn't count (an alumni game, a scrimmage, Notre Dame's 60-0
  win over Saint Viator in 1896): they are shown but marked not counted (extragames.json), the latest when there are
  more of them than the surplus (marked as a guess). A season where that doesn't cover the surplus is left as it is.
Rewrites wikiadj.json and extragames.json and prints what changed.
"""
import json, os, re, sys, unicodedata
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

hist, ratp, sxp, adjp, xgp, artp = sys.argv[1:7]
sys.argv = sys.argv[:1] + [hist, ratp, sxp, adjp, xgp, '.']
from fetch_winsi_games import missing  # noqa: E402

H = json.load(open(hist, encoding='utf8')); T = H['teams']; XG = json.load(open(xgp, encoding='utf8'))
A = json.load(open(adjp, encoding='utf8'))
VAC = json.load(open(os.path.join(os.path.dirname(os.path.abspath(hist)), 'vacated.json'), encoding='utf8'))
RT = {(str(x['id']), x['y']): [x['w'], x['l'], x['t']] for x in json.load(open(ratp, encoding='utf8'))['rows']}
LAST = max(y for _, y in RT); SX = json.load(open(sxp, encoding='utf8'))
def rec(i, y):                                            # the season record the page uses
    r = RT.get((i, y), [0, 0, 0]); x = SX.get(i, {}).get(str(y), [0, 0, 0]); a = A.get(i, {}).get(str(y), [0, 0, 0])
    return [r[j] + x[j] + a[j] for j in range(3)]
M = missing(H, ratp, sxp, adjp, xgp)
res = lambda u, v: 0 if u > v else 1 if u < v else 2
q = defaultdict(lambda: [0, 0, 0])                         # games we have details for, as the page counts them
mine = defaultdict(list)                                   # (id, season) -> the extra games credited to that team
for g in H['games']:
    for a, u, v in ((str(g[2]), g[4], g[5]), (str(g[3]), g[5], g[4])):
        if u is not None and v is not None: q[(a, g[0])][res(u, v)] += 1
for g in XG['games']:
    i = str(g[12]); u, v = (g[4], g[5]) if str(g[2]) == i else (g[5], g[4])
    mine[(i, g[0])].append(g)
    if not g[13]: q[(i, g[0])][res(u, v)] += 1

norm = lambda s: re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
arts = [json.loads(l) for l in open(artp, encoding='utf8')]
STEM = re.compile(r'^\d{4} (.+) football team$')
stems = defaultdict(Counter)
for a in arts:
    m = STEM.match(a['title'])
    if m: stems[str(a['id'])][m.group(1)] += 1
def own(i, title):
    m = STEM.match(title)
    if not m or re.search(r'SATC|Student Army|freshman|junior varsity', title, re.I): return False
    return stems[i][m.group(1)] >= 3 or norm(T[i][0]) in norm(m.group(1))
def record(text):
    m = re.search(r'\|\s*record\s*=\s*([^\n|]*)', text)
    if not m or re.search(r'vacat|forfeit|unofficial|on.field|\(', m.group(1), re.I): return None
    n = re.findall(r'\d+', re.sub(r'<ref.*?(</ref>|/>)|\{\{.*?\}\}|\[\[|\]\]', '', m.group(1)))
    return [int(x) for x in n[:3]] + [0] * (3 - len(n[:3])) if 2 <= len(n) <= 3 else None
def listed(text, u, v):                                   # does the article give this score?
    return re.search(rf'(?<!\d)({u}\s*[-–—−]\s*{v}|{v}\s*[-–—−]\s*{u})(?!\d)', text) is not None

moved, uncounted, left, seen = [], [], [], set()
for a in arts:
    i, y = str(a['id']), int(a['y'])
    if (i, y) in seen or i not in T or str(y) in VAC.get(i, {}) or y >= LAST: continue
    seen.add((i, y))
    w = record(a['text'])
    if w is None or not own(i, a['title']): continue
    d = q[(i, y)]; m0 = M.get((i, y), [0, 0, 0])
    if [d[j] + m0[j] for j in range(3)] == w: continue
    over = [max(0, d[j] - w[j]) for j in range(3)]
    if sum(over):
        marks = []
        for k in range(3):
            if not over[k]: continue
            c = sorted((g for g in mine[(i, y)] if not g[13] and res(*((g[4], g[5]) if str(g[2]) == i else (g[5], g[4]))) == k
                        and not listed(a['text'], g[4], g[5])), key=lambda g: g[1])
            if len(c) < over[k]: marks = None; break
            marks += [(g, 1 if len(c) == over[k] else 3) for g in c[-over[k]:]]
        if marks is None: left.append((T[i][0], y, d, w)); continue
        for g, f in marks: g[13] = f; d[res(*((g[4], g[5]) if str(g[2]) == i else (g[5], g[4])))] -= 1
        uncounted.append((T[i][0], y, len(marks)))
    r0 = rec(i, y); x = A.setdefault(i, {}).setdefault(str(y), [0, 0, 0])
    for j in range(3): x[j] += w[j] - r0[j]
    moved.append((T[i][0], y, w))

json.dump(A, open(adjp, 'w', encoding='utf8'), separators=(',', ':'))
json.dump(XG, open(xgp, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
print(len(moved), 'seasons now have their Wikipedia record;', sum(u[2] for u in uncounted), 'games in', len(uncounted),
      'seasons marked not counted;', len(left), 'seasons left as they were (games the article does not list are not ours to drop)')
for x in sorted(left)[:60]: print('   left', *x)
