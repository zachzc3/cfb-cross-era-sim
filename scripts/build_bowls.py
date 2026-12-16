"""Every bowl game since 1936, for the Bowls tab.
Usage: python build_bowls.py <history.json> <elo.json> <pollweeks.json> <out bowls.json>

Which bowl a game was: CollegeFootballData names bowls only from about 2002 (the notes field), so older games are
placed by stadium city and date (Pasadena around New Year's is the Rose Bowl, New Orleans the Sugar Bowl, and so
on). BCS title games from 2006 to 2013 were separate games played a week after the host bowl. Conference title
games, which the data flags as postseason from 1992 to 2000, are left out. Playoff games keep the name of the
bowl that hosted them and are marked as playoff games.

For each game: both teams' Elo going in (lower-division teams count at the Elo's fixed 1250), their rank in the
last AP poll before the bowls and in the final AP poll (which came after the bowls from 1968, and in 1965), and
whether the final AP #1 played in it.

Writes {teams: {id: [name, color]}, games: [[season, date, bowl, playoff round, winner, loser, winner pts,
loser pts, winner Elo, loser Elo, winner AP before, loser AP before, winner AP final, loser AP final,
final poll after the bowls, AP champion (1 the winner, 2 the loser, 0 neither), stadium (index into venues, -1 when
the data has no stadium or no coordinates)], ...], venues: [[stadium, city, state, latitude, longitude], ...]}. Ties list the home team first.
"""
import bisect, datetime, json, re, sys

hp, ep, pp, outp = sys.argv[1:5]
H = json.load(open(hp, encoding='utf8')); E = json.load(open(ep, encoding='utf8')); PW = json.load(open(pp, encoding='utf8'))
base = datetime.date.fromisoformat(H['d0']); ebase = datetime.date.fromisoformat(E['d0'])
V = H['venues']
EH = E['h']; ED = {t: [e[0] for e in h] for t, h in EH.items()}
def pre(t, date):
    h = EH.get(t)
    if not h: return 1250
    i = bisect.bisect_left(ED[t], (date - ebase).days) - 1
    return h[i][1] if i >= 0 else 1500

AP = PW['polls']['ap']
def ap(y):
    S = AP.get(str(y))
    if not S: return {}, False
    w = S['w']; fin = len(w) - 1
    postbowl = (y >= 1968 or y == 1965) and w[-1] == 'Final'
    b = fin - 1 if postbowl else fin
    return {t: (r[b] or 0, r[fin] or 0) for t, r in S['t'].items()}, postbowl

NAMED = [('Rose', 'ROSE BOWL'), ('Sugar', 'SUGAR'), ('Orange', 'ORANGE BOWL'), ('Cotton', 'COTTON BOWL'), ('Fiesta', 'FIESTA'),
         ('Peach', 'PEACH'), ('Gator', 'GATOR'), ('Citrus', r'CITRUS|CAPITAL ONE BOWL|^TANGERINE'), ('Sun', 'SUN BOWL'),
         ('Liberty', 'LIBERTY'), ('Alamo', 'ALAMO'), ('Holiday', 'HOLIDAY BOWL'), ('Independence', 'INDEPENDENCE'),
         ('Outback', r'OUTBACK|HALL OF FAME|RELIAQUEST'), ('Music City', 'MUSIC CITY'), ('Las Vegas', 'LAS VEGAS'),
         ('Pinstripe', 'PINSTRIPE'), ('Holiday', 'HOLIDAY')]
def name(note, y, date, city):
    n = note.upper()
    if n.startswith('AT '): n = ''
    if n:
        if 'NATIONAL CHAMPIONSHIP' in n: return 'Title game'
        if 'FIRST ROUND' in n: return 'CFP first round'
        for k, pat in NAMED:
            if re.search(pat, n): return k
        return 'Other'
    jan = date.month == 1; late = jan or (date.month == 12 and date.day >= 28)
    if 2006 <= y <= 2013 and jan and date.day >= 5 and city in ('Glendale', 'New Orleans', 'Miami Gardens', 'Pasadena'): return 'Title game'
    if (city == 'Pasadena' and late) or (y == 1941 and city == 'Durham'): return 'Rose'
    if city == 'New Orleans' and late: return 'Sugar'
    if city in ('Miami', 'Miami Gardens') and late: return 'Orange'
    if city in ('Dallas', 'Arlington') and (jan or (date.month == 12 and date.day >= 29)): return 'Cotton'
    # the Fiesta left Tempe for Glendale in 2006; Tempe's late-December games after that were the Insight Bowl
    if (city == 'Glendale' and late) or (city == 'Tempe' and ((late and y <= 2005) or y <= 1980)): return 'Fiesta'
    if city == 'Atlanta' and y >= 1968: return 'Peach'
    if city == 'Jacksonville': return 'Gator'
    if city == 'Orlando' and (y < 2001 or jan): return 'Citrus'
    if city == 'El Paso': return 'Sun'
    if city in ('Memphis', 'Atlantic City') or (city == 'Philadelphia' and 1959 <= y <= 1963): return 'Liberty'
    if city == 'San Antonio' and y >= 1993: return 'Alamo'
    if city == 'San Diego' and y >= 1978: return 'Holiday'
    if city == 'Shreveport' and y >= 1976: return 'Independence'
    if city == 'Tampa' and y >= 1986: return 'Outback'
    return 'Other'
def rnd(note):
    n = note.upper()
    return 'Final' if 'NATIONAL CHAMPIONSHIP' in n else 'Semifinal' if 'SEMIFINAL' in n else 'Quarterfinal' if 'QUARTERFINAL' in n else 'First round' if 'FIRST ROUND' in n else ''

games, used, vix = [], set(), {}
for g in H['games']:
    if not g[7] or g[0] < 1936: continue
    date = base + datetime.timedelta(days=g[1])
    if g[0] >= 1992 and date.month == 12 and date.day < 10: continue
    if g[4] is None or g[5] is None: continue
    city = V[g[8]][1] if g[8] >= 0 else ''
    b = name(g[11] or '', g[0], date, city); r = rnd(g[11] or '')
    if b == 'Title game' and not r and g[0] >= 1998: r = 'Final'
    apr, postbowl = ap(g[0])
    w, l, ws, ls = (g[2], g[3], g[4], g[5]) if g[4] >= g[5] else (g[3], g[2], g[5], g[4])
    champ = next((t for t, q in apr.items() if q[1] == 1), None) if AP.get(str(g[0]), {'w': ['']})['w'][-1] == 'Final' else None   # no champion until the final poll
    rw, rl = apr.get(w, (0, 0)), apr.get(l, (0, 0))
    games.append([g[0], date.isoformat(), b, r, w, l, ws, ls, pre(w, date), pre(l, date), rw[0], rl[0], rw[1], rl[1],
                  1 if postbowl else 0, 1 if champ == w and ws > ls else 2 if champ in (w, l) else 0,
                  vix.setdefault(g[8], len(vix)) if g[8] >= 0 and V[g[8]][3] is not None else -1])
    used |= {w, l}
# four-team playoff seasons whose semifinals carry no note: a bowl whose winner went on to that season's final
fin = {g[0]: (g[4], g[5]) for g in games if g[3] == 'Final'}
for g in games:
    if 2014 <= g[0] <= 2023 and not g[3] and g[1] >= f'{g[0]}-12-28' and g[4] in fin.get(g[0], ()): g[3] = 'Semifinal'
venues = [None] * len(vix)
# the data lists one Independence Stadium row under Florida; games abroad get their country in place of a state
for i, k in vix.items():
    st = 'LA' if V[i][1] == 'Shreveport' else V[i][2] or {'BS': 'Bahamas', 'CA': 'Canada', 'JP': 'Japan', 'IE': 'Ireland'}.get(V[i][5], V[i][5])
    venues[k] = [V[i][0], V[i][1], st, V[i][3], V[i][4]]
teams = {t: [H['teams'][t][0], H['teams'][t][1]] for t in used if t in H['teams']}
json.dump(dict(teams=teams, venues=venues, games=games), open(outp, 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
from collections import Counter
print(len(games), 'bowl games;', Counter(x[2] for x in games).most_common())
