"""Add the games from Winsipedia's season schedules (fetch_winsi_games.py) to extragames.json, for the seasons whose record
still has games with no details. Run after build_wiki_games.py, which writes extragames.json fresh.
Usage: python build_winsi_games.py <history.json> <ratings.json> <seasonsx.json> <wikiadj.json> <extragames.json> <pages dir>
A game Winsipedia lists is new if no game we have for that team-season is within 3 days of it or has the same score
(a game on Winsipedia's stand-in date for an unknown day, Nov 15 or Nov 30, matches by score or by opponent instead of by date,
unless that leaves more new games than the record lacks; then it matches by date too).
Winsipedia sometimes lists a game twice under two names, so new games with the same score within 3 days are kept once
(unless one has Winsipedia's stand-in date for an unknown day, Nov 15 or Nov 30, and the opponents differ),
and the copy comes off the season record (wikiadj.json), which counted it twice (Rutgers 1884: a pickup eleven, 16-14).
Winsipedia's season records count the games it marks as exhibitions, so they are kept. Two games listed on the same day with
the same score are one game listed twice under two names (Nebraska 1906: Hastings and Grand Island College, 56-0); so is
a game listed again, same opponent and score, on a stand-in date. The copy comes off the season record, which counted both. A season's new games are added only if, result by result, they are no more than the games its record lacks; otherwise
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
def like(a, b):                                           # the same opponent, or one name inside the other (Jefferson (LA))
    a, b = norm(a), norm(b)
    return a == b or min(len(a), len(b)) >= 4 and (a in b or b in a)
GENERIC = {'college', 'state', 'university', 'school', 'academy', 'institute', 'athletic', 'club', 'normal', 'military', 'indian',
           'teachers', 'christian', 'southern', 'northern', 'eastern', 'western', 'central', 'north', 'south', 'east', 'west'}
def words(n): return {x for x in re.findall(r'[a-z]+', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()) if len(x) >= 5 and x not in GENERIC}
TWICE = {('107', 1907)}                                   # Holy Cross did lose to Fordham 35-0 twice in 1907 (Wikipedia)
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
        out.append(dict(r=r, ex='exhibition' in rest.lower(), ph=(mo, d) in (('Nov', '15'), ('Nov', '30')), day=(datetime.date(int(yy), MON[mo], int(d)) - D0).days, opp=opp.strip(), us=int(us), them=int(them),
                        neut=neut, place='' if place == '-' else place, home=bool(city) and place.startswith(city + ',')))
    return city, out

def tname(k): return T[k][0] if k in T else XG['teams'].get(k, k)
have = defaultdict(list)                                  # (id, season) -> [(day, us, them, opponent)]
for g in H['games']:
    for a, b, u, v in ((g[2], g[3], g[4], g[5]), (g[3], g[2], g[5], g[4])): have[(str(a), g[0])].append((g[1], u, v, norm(tname(str(b)))))
for g in XG['games']:
    if g[13]: continue
    i = str(g[12]); o = str(g[3]) if str(g[2]) == i else str(g[2])
    u, v = (g[4], g[5]) if str(g[2]) == i else (g[5], g[4]); have[(i, g[0])].append((g[1], u, v, norm(tname(o))))

added, filled, skipped, part, empty, dups = [], defaultdict(list), [], 0, 0, []
A = json.load(open(adjp, encoding='utf8'))
for i, y, s, _ in need:
    f = os.path.join(pages, f'{i}_{y}.html')
    if not os.path.exists(f): continue
    city, W = parse(open(f, encoding='utf8').read())
    if not W: empty += 1; continue
    m = M.get((i, y))
    if not m: continue
    H0 = have[(i, y)]
    # Winsipedia often lists one game twice under two names on the same day (Hastings and Grand Island College, Nebraska
    # 1906; Ellington AFB and Ellington Field, Texas A&M 1945) and counts both: keep one, preferring a real game with a real date
    # or lists one game twice against the same opponent on two dates (Louisiana Tech 16-0, Nov 23 and Dec 7, Arkansas 1901)
    def same(x, w):
        if (x['us'], x['them']) != (w['us'], w['them']): return False
        if like(x['opp'], w['opp']): return (i, y) not in TWICE
        if x['place'] and w['place'] and x['place'] != w['place']: return False
        if abs(x['day'] - w['day']) <= 7 and words(x['opp']) & words(w['opp']): return True   # Tarleton State, John Tarleton College
        return x['day'] == w['day'] and (not (x['ph'] or w['ph']) or bool(x['place']) and x['place'] == w['place'])
    twin = defaultdict(int); keep = []
    for w in sorted(W, key=lambda w: (w['ex'], w['ph'])):
        if any(same(x, w) for x in keep): twin[w['r']] += 1
        else: keep.append(w)
    W = keep
    def pick(strict):                                     # strict: a stand-in date matches by score or opponent, not by date
        U = []; dup = defaultdict(int); used = set()
        def match(w):
            for k, (d, u, v, o) in enumerate(H0):
                if (u, v) == (w['us'], w['them']) or (abs(d - w['day']) <= 3 if not (strict and w['ph']) else o == norm(w['opp']) and k not in used):
                    used.add(k); return True
            return False
        for w in sorted(W, key=lambda w: w['ph']):        # games with real dates claim their match first
            if match(w): continue
            if any((x['us'], x['them']) == (w['us'], w['them']) and (
                    abs(x['day'] - w['day']) <= 3 and (norm(x['opp']) == norm(w['opp']) or not (x['ph'] or w['ph']))
                    or (x['ph'] or w['ph']) and norm(x['opp']) == norm(w['opp'])) for x in U):
                dup[w['r']] += 1; continue
            U.append(w)
        return U, [sum(1 for w in U if w['r'] == k) for k in 'WLT'], [dup[k] for k in 'WLT']
    U, c, dd = pick(True)
    if any(c[k] > m[k] for k in range(3)): U, c, dd = pick(False)   # the strict reading doesn't fit the record: match stand-in dates by date too
    if any(c[k] > m[k] for k in range(3)): skipped.append((T[i][0], y, c, m)); continue
    dd = [min(dd[k] + twin[r], m[k] - c[k]) for k, r in enumerate('WLT')]   # a copy the record has room for is one it counted
    if sum(dd):                                           # the season records counted Winsipedia's duplicate too
        a = A.setdefault(i, {}).setdefault(str(y), [0, 0, 0])
        for k in range(3): a[k] -= dd[k]
        dups.append((T[i][0], y, dd))
    if not U: continue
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
