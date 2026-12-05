"""Match Sports Media Watch's TV audiences (extract_smw.py's rows) to our games and write tv.json.
Usage: python build_tv.py <site_dir> <smw rows.json> [--ratings <extract_ratings.py rows.json>] [--dry]
The pages name teams loosely ("ALA / UF", "Ga. Tech Boston College", "MIA-FSU", OCR's "Texas ABM"), so a row is matched
against the games played that day (then a day either side, since our dates are UTC and the pages' are Eastern; rows
with no date against the whole season, when only one game fits): a game fits when both its teams' names can be found
in the row's text, word by word, where a word may be shortened ("WASH ST", "Ga.", "OKLA") or be the school's initials
("FSU", "UCF", "UGA", "ND"), plus a few nicknames below. The game whose names cover the most of the text wins; a tie
between games is skipped. A game listed twice keeps the larger figure, and a weekly chart's row over a season top-25 chart's.
Writes tv.json: {"rows": [[season, day, home id, away id, viewers in thousands, network, hour ET or null, usual, 1 if a bowl or playoff game], ...]}, where
usual is the median audience of that season's games between other teams on the same network in the same window (below), or null.
With --ratings, also "rat": [[season, day, home id, away id, rating, network, hour ET or null, 1 if an overnight, households
(thousands) or null, 1 if a bowl or playoff game], ...]: Nielsen ratings from before viewer counts were published, matched the same way
(a final rating over an overnight; a row whose date may be off is tried against the whole season, when only one game fits).
"""
import json, os, re, sys, unicodedata, datetime as dt
from collections import defaultdict

site, rowsp = sys.argv[1:3]
DRY = '--dry' in sys.argv
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
T, G = H['teams'], H['games']; D0 = dt.date.fromisoformat(H['d0'])
R = json.load(open(rowsp, encoding='utf8'))
RATP = sys.argv[sys.argv.index('--ratings') + 1] if '--ratings' in sys.argv else None

# nicknames and short forms the word rules below can't reach, by our team name
NICK = {
    'Ole Miss': ['MISS', 'MISSISSIPPI', 'OLE MISS', 'MISS.'], 'Louisiana': ['UL LAFAYETTE', 'ULL', 'UL', 'LA LAFAYETTE', 'LOUISIANA LAFAYETTE'],
    'UL Monroe': ['ULM', 'LA MONROE', 'LOUISIANA MONROE'], 'Southern Miss': ['USM', 'SO MISS', 'SOUTHERN MISSISSIPPI'],
    'Texas A&M': ['TAMU', 'TEXAS AM', 'TEX AM', 'T AM', 'TA M', 'AM'], 'Massachusetts': ['UMASS'], 'Missouri': ['MIZZOU', 'MIZZ', 'MIZ'],
    'Syracuse': ['CUSE'], 'Arizona': ['ZONA'], 'Alabama': ['BAMA'], 'NC State': ['NCSU', 'NC ST', 'NCST', 'N C STATE', 'NORTH CAROLINA STATE'],
    'Middle Tennessee': ['MTSU', 'MT', 'MIDDLE TENN', 'MID TENN'], 'Kansas State': ['K STATE', 'KSTATE', 'KSU', 'KST'], 'Pittsburgh': ['PITT'],
    'Miami': ['MIA', 'MIAMI FL', 'THE U'], 'Miami (OH)': ['MIAMI OH', 'MIAMI OHIO', 'M OH', 'MIA OH', 'MOH'], 'Southern Methodist': ['SMU'],
    'USC': ['SOUTHERN CAL', 'SO CAL', 'SOUTHERN CALIFORNIA', 'USC'], 'California': ['CAL', 'CALIFORNIA'], 'Connecticut': ['UCONN'],
    'UConn': ['UCONN', 'CONN', 'CONNECTICUT', 'CT'], 'Hawai\'i': ['HAWAII', 'HAW', 'HI', 'UH'], 'Brigham Young': ['BYU'], 'Texas Christian': ['TCU'],
    'Louisiana State': ['LSU'], 'LSU': ['LSU', 'LOUISIANA STATE'], 'TCU': ['TCU', 'TEXAS CHRISTIAN'], 'BYU': ['BYU', 'BRIGHAM YOUNG'], 'SMU': ['SMU', 'SOUTHERN METHODIST'],
    'UCF': ['UCF', 'CENTRAL FLORIDA', 'C FLORIDA', 'CENT FLA'], 'UTEP': ['UTEP', 'TEXAS EL PASO'], 'UTSA': ['UTSA', 'TEXAS SAN ANTONIO'],
    'UNLV': ['UNLV', 'NEVADA LAS VEGAS'], 'UAB': ['UAB', 'ALABAMA BIRMINGHAM'], 'App State': ['APP ST', 'APPALACHIAN STATE', 'APPALACHIAN ST', 'APP', 'APPST', 'ASU'],
    'Florida International': ['FIU'], 'Florida Atlantic': ['FAU'], 'Georgia Southern': ['GA SOUTHERN', 'GSU', 'GASO'], 'Georgia State': ['GA STATE', 'GSU'],
    'Western Kentucky': ['WKU'], 'Northern Illinois': ['NIU', 'N ILLINOIS', 'NORTHEN ILLINOIS'], 'Bowling Green': ['BGSU', 'BG'], 'Wake Forest': ['WAKE', 'WF'],
    'Virginia Tech': ['VT', 'VA TECH', 'VPI'], 'Georgia Tech': ['GT', 'GA TECH'], 'Texas Tech': ['TTU', 'TT', 'TEX TECH'], 'Louisiana Tech': ['LA TECH', 'LT'],
    'Penn State': ['PSU', 'PENN ST'], 'Oklahoma State': ['OKST', 'OSU', 'OK ST', 'OKLA ST'], 'Ohio State': ['OSU', 'OHIO ST', 'OHST', 'TOSU'],
    'Oregon State': ['OSU', 'ORST', 'ORE ST'], 'Washington State': ['WSU', 'WASH ST', 'WAZZU', 'WASHNGTON STATE'], 'Michigan State': ['MSU', 'MICH ST'],
    'Mississippi State': ['MSU', 'MISS ST', 'MSST', 'MISS STATE'], 'Florida State': ['FSU', 'FLA ST', 'FLORIDA ST'], 'Arizona State': ['ASU', 'ARIZ ST', 'AZ ST'],
    'Iowa State': ['ISU', 'IA ST', 'IOWA ST'], 'Boise State': ['BSU', 'BOISE', 'BOISE ST'], 'San Diego State': ['SDSU', 'SD ST', 'SAN DIEGO ST'],
    'San José State': ['SJSU', 'SAN JOSE STATE', 'SAN JOSE ST', 'SJ ST'], 'Fresno State': ['FRESNO', 'FRES ST', 'FRESNO ST'], 'Colorado State': ['CSU', 'COLO ST'],
    'Utah State': ['USU', 'UT ST', 'UTAH ST'], 'Kent State': ['KENT', 'KENT ST'], 'Ball State': ['BALL', 'BALL ST'], 'Notre Dame': ['ND', 'NOTRE DAME'],
    'North Carolina': ['UNC', 'N CAROLINA', 'NC'], 'South Carolina': ['SC', 'SCAR', 'S CAROLINA', 'SO CAROLINA', 'USC'], 'Georgia': ['UGA', 'GA', 'GEO'],
    'Florida': ['UF', 'FLA'], 'Kentucky': ['UK', 'KY'], 'Tennessee': ['TENN', 'UT', 'TN'], 'Texas': ['UT', 'TEX', 'TX'], 'Virginia': ['UVA', 'VA'], 'Maryland': ['UMD', 'MD'],
    'Northwestern': ['NW', 'NU', 'NWU', 'NWSTRN'], 'Nebraska': ['NEB', 'NU'], 'Wisconsin': ['WIS', 'WISC', 'UW', 'WI'], 'Washington': ['UW', 'WASH', 'UDUB'],
    'Oklahoma': ['OU', 'OKLA', 'OK'], 'Illinois': ['ILL', 'ILLINI'], 'Indiana': ['IND', 'IU'], 'Minnesota': ['MINN', 'UMN'], 'Michigan': ['MICH', 'UM', 'UMICH'],
    'Rutgers': ['RUT', 'RUTG'], 'Purdue': ['PUR', 'PURD'], 'Iowa': ['IA'], 'Arkansas': ['ARK'], 'Auburn': ['AUB'], 'Vanderbilt': ['VANDY', 'VAN', 'VU'],
    'Clemson': ['CLEM'], 'Louisville': ['LOU', 'LVILLE', 'UL'], 'Boston College': ['BC'], 'Duke': ['DUKE'], 'Colorado': ['COLO', 'CU'], 'Oregon': ['ORE', 'UO'],
    'Utah': ['UTA', 'UTAH', 'UU'], 'UCLA': ['UCLA'], 'Stanford': ['STAN'], 'Houston': ['HOU', 'UH'], 'Cincinnati': ['CIN', 'CINCY', 'UC'], 'Memphis': ['MEM'],
    'South Florida': ['USF'], 'Temple': ['TEM', 'TEMP'], 'Tulane': ['TUL', 'TULN'], 'Tulsa': ['TLSA', 'TU'], 'East Carolina': ['ECU'], 'Navy': ['NAVY'],
    'Army': ['ARMY'], 'Air Force': ['AF', 'AFA'], 'Coastal Carolina': ['CCU', 'COASTAL'], 'James Madison': ['JMU'], 'Old Dominion': ['ODU'],
    'Western Michigan': ['WMU'], 'Central Michigan': ['CMU'], 'Eastern Michigan': ['EMU'], 'North Texas': ['UNT'], 'Marshall': ['MARSH'],
    'West Virginia': ['WVU', 'W VIRGINIA'], 'Baylor': ['BAY', 'BU'], 'Kansas': ['KU', 'KAN'], 'Charlotte': ['CLT'], 'Sam Houston': ['SHSU', 'SAM HOUSTON STATE'],
    'Kennesaw State': ['KSU', 'KENNESAW'], 'Jacksonville State': ['JSU', 'JAX STATE', 'JAX ST'], 'Liberty': ['LIB'], 'New Mexico State': ['NMSU'],
    'Florida A&M': ['FAMU'], 'Arkansas State': ['ARK ST', 'ARK STATE', 'ASTATE', 'A STATE'], 'Troy': ['TROY'], 'Toledo': ['TOL'], 'Buffalo': ['BUFF', 'UB'],
    'Akron': ['AKR'], 'Ohio': ['OHIO', 'OU'], 'Nevada': ['NEV', 'UNR'], 'Wyoming': ['WYO'], 'New Mexico': ['UNM', 'NM'], 'Rice': ['RICE'],
    'Delaware': ['DEL', 'UD'], 'Youngstown State': ['YSU', 'YOUNGSTWN ST'], 'North Carolina A&T': ['NCAT', 'NC A T', 'NCA T'], 'Jackson State': ['JSU', 'JACKSON ST'],
}

def words(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().upper()
    s = re.sub(r"[’'`]", '', s); s = re.sub(r'\bA\s*[&8BS]\s*M\b', 'AM', s); s = re.sub(r'\bST\.', 'ST ', s)
    s = re.sub(r'IJ\b', 'U', s); s = re.sub(r'\b(LJ|I-J|L-J)', 'U', s)       # OCR's "BYIJ", "LJK"
    s = re.sub(r'(?<=[A-Z])0|0(?=[A-Z])', 'O', s)            # OCR's "0K ST"
    return re.findall(r'[A-Z0-9]+', s)

def sub(w, n):                                         # "WASH" for WASHINGTON, "GA" for GEORGIA, "ST" for STATE
    if w == n: return True
    if len(w) == 1 and n[0] == w and n in DIRS: return True     # "W. Kentucky", "N. Illinois"
    if len(w) < 2 or w[0] != n[0] or len(w) > len(n): return False
    it = iter(n); return all(ch in it for ch in w)

DIRS = {'WESTERN', 'EASTERN', 'NORTHERN', 'SOUTHERN', 'CENTRAL', 'NORTH', 'SOUTH', 'EAST', 'WEST', 'MIDDLE'}
ALIAS = {}
def aliases(i):
    if i in ALIAS: return ALIAS[i]
    nm = T[i][0]; base = words(nm); A = [(base, 1)]
    if len(base) > 1 and base[-1] == 'STATE': A.append((base[:-1] + ['ST'], 1))
    ini = ''.join(w[0] for w in base if w not in ('OF', 'THE'))
    exact = set()
    if len(ini) >= 2: exact |= {ini, ini + 'U', 'U' + ini}
    if len(base) == 1: exact.add('U' + base[0][:2]); exact.add('U' + base[0][0])
    for n in NICK.get(nm, []): A.append((words(n), 2))
    ALIAS[i] = (A, exact); return ALIAS[i]

def spans(i, W):
    """every (start, end, weight) where team i's name sits in the word list W"""
    A, exact = aliases(i); out = []
    for k, w in enumerate(W):
        if w in exact: out.append((k, k + 1, 1.5))
    for al, kind in A:
        n = len(al)
        for k in range(len(W) - n + 1):
            if all((W[k + j] == al[j]) if kind == 2 and n == 1 else sub(W[k + j], al[j]) for j in range(n)):
                out.append((k, k + n, n + (0.5 if kind == 1 and n == len(words(T[i][0])) else 0.3)))
    return out

def score(g, W):
    a, b = spans(str(g[2]), W), spans(str(g[3]), W)
    best = None
    for x in a:
        for y in b:
            if x[1] <= y[0] or y[1] <= x[0]:
                s = x[2] + y[2] - 0.01 * (len(W) - (x[1] - x[0]) - (y[1] - y[0]))
                if best is None or s > best: best = s
    return best

byday, byseason = defaultdict(list), defaultdict(list)
for gi, g in enumerate(G):
    if g[0] < 1975: continue
    byday[(D0 + dt.timedelta(days=g[1]))].append(gi); byseason[g[0]].append(gi)

def match(R, pri):
  found, miss, amb = {}, [], []
  for r in R:
    W = words(r['t'])
    if len(W) < 2: continue
    tries = []
    if r['d']:
        mo, da = map(int, r['d'].split('-')); yy = r['y'] + (1 if mo < 7 else 0)
        try: d = dt.date(yy, mo, da)
        except ValueError: d = None
        if d: tries = [byday[d], byday[d - dt.timedelta(1)] + byday[d + dt.timedelta(1)]]
    tries.append([gi for gi in byseason[r['y']] if not r['d'] or r.get('loose')] or [])
    got = None
    for pool in tries:
        sc = sorted(((score(G[gi], W), gi) for gi in pool), key=lambda x: -(x[0] or -99))
        sc = [x for x in sc if x[0] is not None]
        if not sc: continue
        if len(sc) > 1 and sc[1][0] >= sc[0][0] - 1e-9 and G[sc[1][1]][2:4] != G[sc[0][1]][2:4]:
            amb.append((r, [G[x[1]][2:4] for x in sc[:2]])); got = -1; break
        if len(sc) > 1 and sc[1][0] >= sc[0][0] - 1e-9:     # the same pair twice in the season (no date): unsure
            amb.append((r, 'rematch')); got = -1; break
        got = sc[0][1]; break
    if got is None: miss.append(r); continue
    if got < 0: continue
    if got not in found or pri(found[got]) > pri(r): found[got] = r
  return found, miss, amb
# a game in both a weekly chart and a season top-25 chart: the weekly one (its network and time are on the row)
top = lambda x: 'top' in x['src']
# and a season page's row over a hand-entered or CFP-table one (which may count streaming differently)
found, miss, amb = match(R, lambda x: (x.get('supp', 0), top(x), -x['v']))

def netname(s):
    s = re.sub(r'\s+', ' ', s.replace('FSI', 'FS1').replace('FSl', 'FS1').replace('ESPU', 'ESPNU')).strip(' ,&')
    if re.search(r'mega', s, re.I): return 'ESPN'
    m = re.match(r'(ESPN2|ESPNU|ESPN|ABC|CBS|NBC|FOX|FS1|FS2|BTN|CW|TNT|TBS|TRUTV|PEACOCK|PRIME)', s.upper())
    return m.group(1) if m else s[:8]

rows = sorted([G[gi][0], G[gi][1], G[gi][2], G[gi][3], r['v'], netname(r['net']), round(r['h'], 2) if r['h'] is not None else None, gi]
              for gi, r in found.items())
# the usual audience for the game's slot: the median of that season's other games on the same network in the same window
# (Saturday noon / afternoon / night, a weeknight, or the postseason), with 5+ games; else the network's season median.
# "Other" means involving neither team: otherwise a team that fills its network's slot (Notre Dame on NBC, where every
# regular-season game before 2023 is its own) is measured against itself, and lands near 1x whatever it draws.
def slot(x):
    g = G[x[7]]
    if g[7]: return 'post'
    wd = (D0 + dt.timedelta(days=x[1])).weekday()
    h = x[6]
    if h is not None and h < 6: h += 24
    if wd != 5 and not (wd == 6 and h is not None and h >= 24): return 'wk'
    return 'unk' if h is None else 'noon' if h < 14.5 else 'aft' if h < 18.5 else 'night'
from statistics import median
pool = defaultdict(list)
for x in rows:
    x.append(1 if G[x[7]][7] else 0); x[7] = slot(x); e = (x[4], x[2], x[3]); pool[(x[0], x[5], x[7])].append(e); pool[(x[0], x[5])].append(e)
for x in rows:
    oth = lambda k: [v for v, h, a in pool[k] if not {h, a} & {x[2], x[3]}]
    p = oth((x[0], x[5], x[7]))
    if len(p) < 5 or x[7] == 'unk': p = oth((x[0], x[5]))
    x[7] = round(median(p)) if len(p) >= 5 else None
from collections import Counter
print(len(R), 'rows;', len(found), 'games matched;', len(miss), 'no game found;', len(amb), 'ambiguous (skipped)')
print('by season', dict(sorted(Counter(x[0] for x in rows).items())))
for r in miss[:int(os.environ.get('SHOWMISS', '0'))]: print('  miss', r['y'], r['d'], r['v'], '|', r['t'], '|', r['src'])
for r, w in amb[:int(os.environ.get('SHOWAMB', '0'))]: print('  amb', r['y'], r['d'], r['t'], w)
out = {'rows': rows}
if RATP:
    RR = json.load(open(RATP, encoding='utf8'))
    rf, rmiss, ramb = match(RR, lambda x: (x['ov'], x.get('rk', 1), x['hh'] is None, x['src'] != 'sbj'))
    out['rat'] = sorted([G[gi][0], G[gi][1], G[gi][2], G[gi][3], r['rt'], netname(r['net']), round(r['h'], 2) if r['h'] is not None else None,
                         r['ov'], r['hh'], 1 if G[gi][7] else 0] for gi, r in rf.items())
    print(len(RR), 'rating rows;', len(rf), 'games matched;', len(rmiss), 'no game found;', len(ramb), 'ambiguous')
    for r in rmiss: print('  rating miss', r['y'], r['d'], r['rt'], '|', r['t'], '|', r['src'])
    for r, w in ramb: print('  rating amb', r['y'], r['d'], r['t'], w)
if not DRY:
    json.dump(out, open(os.path.join(site, 'tv.json'), 'w', encoding='utf8'), separators=(',', ':'))
