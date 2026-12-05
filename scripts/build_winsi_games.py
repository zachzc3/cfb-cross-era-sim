"""Add the games from Winsipedia's season schedules (fetch_winsi_games.py) to extragames.json, for the seasons whose record
still has games with no details. Run after build_wiki_games.py, which writes extragames.json fresh.
Usage: python build_winsi_games.py <history.json> <ratings.json> <seasonsx.json> <wikiadj.json> <extragames.json> <pages dir>
A game Winsipedia lists is new if no game we have for that team-season is within 3 days of it or has the same score.
Winsipedia sometimes lists a game twice under two names, so new games with the same score within 3 days are kept once
(unless one has Winsipedia's stand-in date for an unknown day, Nov 15 or Nov 30, and the opponents differ),
and the copy comes off the season record (wikiadj.json), which counted it twice (Rutgers 1884: a pickup eleven, 16-14).
Games Winsipedia marks as exhibitions are left out; one that copies another game (same day and score) is a duplicate. A season's new games are added only if, result by result, they are no more than the games its record lacks; otherwise
the season is left to the season records. Each game counts for the team whose page it came from, like the Wikipedia games.
Rewrites extragames.json with the games added, wikiadj.json with any duplicates taken off, and "winsi": {id: [years filled from Winsipedia]}.
"""
import json, os, re, sys, html, datetime, unicodedata
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

hist, ratp, sxp, adjp, xgp, pages = sys.argv[1:7]
sys.argv = sys.argv[:1] + [hist, ratp, sxp, adjp, xgp, pages]
from fetch_winsi_games import missing  # noqa: E402

H = json.load(open(hist, encoding='utf8')); T = H['teams']; XG = json.load(open(xgp, encoding='utf8'))
D0 = datetime.date(1869, 1, 1)
need = json.load(open(os.path.join(pages, 'need.json'), encoding='utf8'))
M = missing(H, ratp, sxp, adjp, xgp)

def norm(n):
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower().replace('&', 'and')
    n = re.sub(r'\bst\b\.?', 'state', n); n = re.sub(r'\bsaint\b', 'state', n)
    return re.sub(r'[^a-z0-9]', '', n)
NAMES = {}
for k, v in XG['teams'].items(): NAMES.setdefault(norm(v), k)
for k, v in T.items(): NAMES[norm(v[0])] = k             # our own teams win over Wikipedia's names
new_teams = {}
def opp_id(name):
    k = norm(name)
    if k in NAMES: return NAMES[k]
    i = 'w' + k; new_teams[i] = name; NAMES[k] = i; return i

MON = {m: i + 1 for i, m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
ROW = re.compile(r'(?:^| )([WLT]) ([A-Z][a-z]{2}) (\d{1,2}), (\d{4}) (.+?) (\d+)-(\d+) (.*?)(?= [WLT] [A-Z][a-z]{2} \d{1,2}, \d{4} |$)')
def parse(page):
    city = re.search(r'"mainEntity":\{"@type":"SportsTeam".*?"location":\{"@type":"Place","name":"([^"]+)"', page)
    city = city.group(1) if city else None
    t = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
    t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))
    i = t.find('Location Notes'); j = t.find('◄', i)
    if i < 0: return city, []
    out = []
    for r, mo, d, yy, opp, us, them, rest in ROW.findall(t[i + 14:j if j > 0 else None].strip()):
        if mo not in MON: continue
        neut = opp.endswith(' (N)'); opp = opp[:-4] if neut else opp
        place = re.match(r'(-|[^,]+, [A-Z]{2}\b|\S+)', rest.strip()); place = place.group(1) if place else ''
        r = 'W' if int(us) > int(them) else 'L' if int(us) < int(them) else 'T'   # by the score, as the page counts
        out.append(dict(r=r, ex='Exhibition' in rest, ph=(mo, d) in (('Nov', '15'), ('Nov', '30')), day=(datetime.date(int(yy), MON[mo], int(d)) - D0).days, opp=opp.strip(), us=int(us), them=int(them),
                        neut=neut, place='' if place == '-' else place, home=bool(city) and place.startswith(city + ',')))
    return city, out

have = defaultdict(list)                                  # (id, season) -> [(day, us, them)]
for g in H['games']:
    for a, b, u, v in ((g[2], g[3], g[4], g[5]), (g[3], g[2], g[5], g[4])): have[(str(a), g[0])].append((g[1], u, v))
for g in XG['games']:
    if g[13]: continue
    i = str(g[12]); u, v = (g[4], g[5]) if str(g[2]) == i else (g[5], g[4]); have[(i, g[0])].append((g[1], u, v))

added, filled, skipped, part, empty, dups = [], defaultdict(list), [], 0, 0, []
A = json.load(open(adjp, encoding='utf8'))
for i, y, s, _ in need:
    f = os.path.join(pages, f'{i}_{y}.html')
    if not os.path.exists(f): continue
    city, W = parse(open(f, encoding='utf8').read())
    if not W: empty += 1; continue
    m = M.get((i, y))
    if not m: continue
    H0 = have[(i, y)]; U = []; dup = defaultdict(int)
    for w in W:
        if w['ex']:                                       # an exhibition, but often a copy of a game listed again
            if any(x is not w and not x['ex'] and x['day'] == w['day'] and (x['us'], x['them']) == (w['us'], w['them']) for x in W): dup[w['r']] += 1
            continue
        if any(abs(d - w['day']) <= 3 or (u, v) == (w['us'], w['them']) for d, u, v in H0): continue
        if any(abs(x['day'] - w['day']) <= 3 and (x['us'], x['them']) == (w['us'], w['them'])
               and (norm(x['opp']) == norm(w['opp']) or not (x['ph'] or w['ph'])) for x in U):
            dup[w['r']] += 1; continue
        U.append(w)
    c = [sum(1 for w in U if w['r'] == k) for k in 'WLT']; dd = [dup[k] for k in 'WLT']
    if not U: continue
    if any(c[k] > m[k] for k in range(3)): skipped.append((T[i][0], y, c, m)); continue
    dd = [min(dd[k], m[k] - c[k]) for k in range(3)]     # a copy the record has room for is one it counted
    if sum(dd):                                           # the season records counted Winsipedia's duplicate too
        a = A.setdefault(i, {}).setdefault(str(y), [0, 0, 0])
        for k in range(3): a[k] -= dd[k]
        dups.append((T[i][0], y, dd))
    part += [c[k] + dd[k] for k in range(3)] != m
    for w in U:
        o = opp_id(w['opp']); home = w['home'] or w['neut'] or not w['place']
        h, a, hs, as_ = (i, o, w['us'], w['them']) if home else (o, i, w['them'], w['us'])
        added.append([y, w['day'], h, a, hs, as_, 1 if w['neut'] else 0, 0, -1, 0, 0, w['place'], i, 0, 2])   # g[14] = 2: from Winsipedia
    filled[i].append(y)

XG['games'] += added
XG['teams'].update(new_teams)
XG['winsi'] = {i: sorted(v) for i, v in filled.items()}
json.dump(XG, open(xgp, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
json.dump(A, open(adjp, 'w', encoding='utf8'), separators=(',', ':'))
print(len(added), 'games added in', sum(len(v) for v in filled.values()), 'seasons (', part, 'of them partly );',
      len(new_teams), 'new opponents;', len(skipped), 'seasons skipped where Winsipedia lists more games than the record lacks;', empty, 'pages with no games')
print(len(dups), 'seasons where Winsipedia lists a game twice and the season records counted both: the copy is taken off (wikiadj.json)')
for s in dups: print('  duplicate', *s)
for s in skipped[:40]: print('  skipped', *s)
