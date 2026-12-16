"""The field for a retro playoff in every season, for the Playoff tab.
Usage: python build_playoff.py <history.json> <elo.json> <pollweeks.json> <titles.json> <bowls.json> <out playoff.json>

Each season is frozen the day before its first postseason game (bowls and playoff games; conference title games count
as regular season). For every team in the top 25 of that season's rankings at that point, and every team in the top
25 by Elo, it keeps:
  - Elo going into the postseason (the site's Elo, last entry before the cutoff),
  - record before the postseason,
  - rank in the last AP poll before the bowls (1936 on; the final AP poll came after the bowls from 1968, and in 1965,
    so the week before it is used then),
  - rank in the selection ranking of the day: the BCS standings (1998-2013) or the CFP committee's last ranking
    (2014 on); the AP poll before that.
Plus what really happened: the AP champion (final poll), the NCAA-recognized champions (titles.json) and, from 1998,
the winner of the BCS or playoff title game (before 2006, the bowl where BCS #1 met #2).

Writes {teams: {id: [name, color]}, seasons: {year: {cut: 'YYYY-MM-DD', src: 'ap'|'bcs'|'cfp'|'elo', prov: 0|1,
t: [[id, elo, w, l, t, ap rank, sel rank], ...] (sorted by Elo, ranks 0 when unranked), ap: AP champion id or '',
n: [NCAA-recognized champion ids], g: title-game winner id or ''}}}
"""
import bisect, datetime, json, sys
from collections import defaultdict

hp, ep, pp, tp, bp, outp = sys.argv[1:7]
H = json.load(open(hp, encoding='utf8')); E = json.load(open(ep, encoding='utf8'))
PW = json.load(open(pp, encoding='utf8'))['polls']; TT = json.load(open(tp, encoding='utf8'))
B = json.load(open(bp, encoding='utf8'))
base = datetime.date.fromisoformat(H['d0']); ebase = datetime.date.fromisoformat(E['d0'])
EH = E['h']; ED = {t: [e[0] for e in h] for t, h in EH.items()}

def elo_before(t, date):
    h = EH.get(t)
    if not h: return None
    i = bisect.bisect_left(ED[t], (date - ebase).days) - 1
    return h[i][1] if i >= 0 else None

# season -> first postseason date (conference title games, flagged postseason 1992-2000, don't count)
cut = {}
for g in H['games']:
    if not g[7]: continue
    d = base + datetime.timedelta(days=g[1])
    if g[0] >= 1992 and d.month == 12 and d.day < 10: continue
    if g[0] not in cut or d < cut[g[0]]: cut[g[0]] = d
rec = defaultdict(lambda: [0, 0, 0]); last = {}
for g in H['games']:
    if g[4] is None or g[5] is None: continue
    y = g[0]; d = base + datetime.timedelta(days=g[1])
    last[y] = max(last.get(y, d), d)
    if y in cut and d >= cut[y]: continue
    for t, a, b in ((g[2], g[4], g[5]), (g[3], g[5], g[4])):
        r = rec[(y, t)]; r[0 if a > b else 1 if a < b else 2] += 1

def ranks(poll, y, prebowl_only):
    S = PW.get(poll, {}).get(str(y))
    if not S: return {}
    w = S['w']; i = len(w) - 1
    if prebowl_only and (y >= 1968 or y == 1965) and w[-1] == 'Final': i -= 1
    return {t: r[i] for t, r in S['t'].items() if r[i]}

def ap_final(y):
    S = PW['ap'].get(str(y))
    if not S or S['w'][-1] != 'Final': return ''
    return next((t for t, r in S['t'].items() if r[-1] == 1), '')

ncaa = defaultdict(list)
for t, v in TT.items():
    for y in v.get('n', []): ncaa[y].append(t)
tgame = {g[0]: g[4] for g in B['games'] if g[3] == 'Final' and g[6] > g[7]}

seasons, used = {}, set()
for y in range(1869, 2027):
    if y not in last: continue
    c = cut.get(y) or last[y] + datetime.timedelta(days=1)
    prov = 1 if y not in cut or (y == max(last) and not ap_final(y)) else 0   # 1: still going, no champion yet (bowls may have begun)
    ap = ranks('ap', y, True) if y >= 1936 else {}
    if y >= 2014: sel, src = ranks('cfp', y, False), 'cfp'
    elif y >= 1998: sel, src = ranks('bcs', y, False), 'bcs'
    elif ap: sel, src = ap, 'ap'
    else: sel, src = {}, 'elo'
    teams = [t for (yy, t) in rec if yy == y]
    el = {t: elo_before(t, c) for t in teams}
    el = {t: e for t, e in el.items() if e is not None}
    top = set(sorted(el, key=lambda t: -el[t])[:25]) | {t for t in list(ap) + list(sel) if t in el}
    rows = sorted(([t, el[t], *rec[(y, t)], ap.get(t, 0), sel.get(t, 0)] for t in top), key=lambda r: -r[1])
    if len(rows) < 4: continue
    used |= {r[0] for r in rows}
    g = tgame.get(y, '')
    if not g and src == 'bcs':  # 1998-2005: the BCS title game was a host bowl, the one where BCS #1 played #2
        top2 = {t for t, r in sel.items() if r in (1, 2)}
        g = next((b[4] for b in B['games'] if b[0] == y and {b[4], b[5]} == top2 and b[6] > b[7]), '')
    seasons[y] = dict(cut=c.isoformat(), src=src, prov=prov, t=rows, ap=ap_final(y), n=sorted(ncaa.get(y, [])), g=g)
teams = {t: [H['teams'][t][0], H['teams'][t][1]] for t in used if t in H['teams']}
json.dump(dict(teams=teams, seasons=seasons), open(outp, 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print(len(seasons), 'seasons', min(seasons), max(seasons), len(teams), 'teams')
