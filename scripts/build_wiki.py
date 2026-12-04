"""Add what the Wikipedia team-season articles know to history.json (run after build_cfbd.py).
Usage: python build_wiki.py <site_dir> <wiki pages.jsonl> <census_dir>
Fills, for games the CollegeFootballData set has no exact stadium or attendance for:
  - the stadium and city (geocoded from U.S. Census places), replacing the "home team's current stadium" guess
  - attendance
and adds for every matched game each team's AP rank going in. Writes <site_dir>/coaches.json (head coach per team-season).
Each game row gains [13] regulation score if it went to overtime (or -1), [14] home AP rank, [15] away AP rank (0 = unranked);
trailing empty fields are left off. Scores are never changed: CollegeFootballData stays the source of results.
"""
import json, sys, os, re, html, collections, datetime as dt

site, pagesp, cdir = sys.argv[1:4]
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
D0 = dt.date.fromisoformat(H['d0'])
venues, G = H['venues'], H['games']

ST = {'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE',
      'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS', 'Kentucky': 'KY',
      'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
      'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY',
      'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI',
      'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA',
      'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY', 'District of Columbia': 'DC', 'D.C.': 'DC', 'Puerto Rico': 'PR'}
ABBR = set(ST.values())
OLDAB = {'Ala.': 'AL', 'Ariz.': 'AZ', 'Ark.': 'AR', 'Calif.': 'CA', 'Cal.': 'CA', 'Colo.': 'CO', 'Conn.': 'CT', 'Del.': 'DE', 'Fla.': 'FL', 'Ga.': 'GA',
         'Ill.': 'IL', 'Ind.': 'IN', 'Kan.': 'KS', 'Kans.': 'KS', 'Ky.': 'KY', 'La.': 'LA', 'Md.': 'MD', 'Mass.': 'MA', 'Mich.': 'MI', 'Minn.': 'MN',
         'Miss.': 'MS', 'Mo.': 'MO', 'Mont.': 'MT', 'Neb.': 'NE', 'Nebr.': 'NE', 'Nev.': 'NV', 'N.H.': 'NH', 'N.J.': 'NJ', 'N.M.': 'NM', 'N.Y.': 'NY',
         'N.C.': 'NC', 'N.D.': 'ND', 'Okla.': 'OK', 'Ore.': 'OR', 'Pa.': 'PA', 'Penn.': 'PA', 'R.I.': 'RI', 'S.C.': 'SC', 'S.D.': 'SD', 'Tenn.': 'TN',
         'Tex.': 'TX', 'Va.': 'VA', 'Vt.': 'VT', 'Wash.': 'WA', 'W.Va.': 'WV', 'W. Va.': 'WV', 'Wis.': 'WI', 'Wyo.': 'WY'}
FOREIGN = {'dublin': (53.335, -6.228, 'IE'), 'sydney': (-33.847, 151.063, 'AU'), 'mexico city': (19.303, -99.150, 'MX'), 'monterrey': (25.669, -100.244, 'MX'),
           'nassau': (25.048, -77.355, 'BS'), 'toronto': (43.641, -79.389, 'CA'), 'berlin': (52.515, 13.239, 'DE'), 'tokyo': (35.706, 139.752, 'JP'),
           'havana': (23.113, -82.366, 'CU'), 'osaka': (34.68, 135.52, 'JP'), 'yokohama': (35.51, 139.61, 'JP'), 'london': (51.556, -0.280, 'GB'),
           'montreal': (45.559, -73.552, 'CA'), 'vancouver': (49.277, -123.112, 'CA'), 'melbourne': (-37.820, 144.983, 'AU'), 'frankfurt': (50.069, 8.646, 'DE')}

# ---- U.S. Census places for geocoding "City, ST"
place = {}
with open(os.path.join(cdir, '2023_Gaz_place_national.txt'), encoding='latin-1') as f:
    next(f)
    for ln in f:
        p = ln.split('\t')
        nm = re.sub(r'\s*\(balance\)$', '', p[3].strip())
        nm = re.sub(r'\s+(city|town|village|CDP|borough|municipality|consolidated government.*|unified government.*|metropolitan government.*|urban county)$', '', nm, flags=re.I).lower()
        land = float(p[6])
        for key in {(p[0].strip(), nm), (p[0].strip(), nm.split('-')[0])}:
            if key not in place or land > place[key][2]: place[key] = (float(p[10]), float(p[11]), land)
EXTRA = {('IN', 'notre dame'): (41.698, -86.234), ('NY', 'west point'): (41.391, -73.956), ('MD', 'annapolis'): (38.978, -76.492),
         ('CO', 'air force academy'): (39.0, -104.86), ('CO', 'usaf academy'): (39.0, -104.86), ('PA', 'state college'): (40.793, -77.86),
         ('PA', 'university park'): (40.812, -77.856), ('NY', 'new york city'): (40.7128, -74.006), ('VA', 'blacksburg'): (37.229, -80.414),
         ('MS', 'university'): (34.365, -89.538), ('AL', 'tuscaloosa'): (33.21, -87.569), ('GA', 'athens'): (33.951, -83.357), ('IN', 'west lafayette'): (40.426, -86.908),
         ('CA', 'palo alto'): (37.434, -122.161), ('SC', 'calhoun'): (34.679, -82.843), ('HI', 'honolulu'): (21.307, -157.858), ('MA', 'hadley'): (42.342, -72.588), ('CA', 'northridge'): (34.228, -118.536),
         ('CA', 'van nuys'): (34.186, -118.449), ('IL', 'great lakes'): (42.306, -87.851), ('MA', 'foxboro'): (42.065, -71.248), ('MA', 'foxborough'): (42.065, -71.248),
         ('MS', 'lorman'): (31.876, -91.141), ('NY', 'amherst'): (43.000, -78.790), ('NY', 'flushing'): (40.765, -73.832), ('VA', 'camp lee'): (37.237, -77.334), ('NY', 'brooklyn'): (40.650, -73.950), ('NY', 'bronx'): (40.845, -73.865),
         ('NY', 'the bronx'): (40.845, -73.865), ('NY', 'staten island'): (40.580, -74.150), ('NY', 'manhattan'): (40.783, -73.966), ('NY', 'queens'): (40.728, -73.795),
         ('MA', 'amherst'): (42.375, -72.520), ('MA', 'chestnut hill'): (42.335, -71.168), ('NJ', 'orange'): (40.770, -74.233), ('NJ', 'piscataway'): (40.552, -74.461),
         ('PA', 'allegheny city'): (40.452, -80.010), ('PA', 'allegheny'): (40.452, -80.010), ('GA', 'camp gordon'): (33.473, -82.010), ('ID', 'boise'): (43.615, -116.202),
         ('NJ', 'west orange'): (40.789, -74.262), ('PA', 'swarthmore'): (39.902, -75.350), ('NJ', 'east rutherford'): (40.834, -74.097), ('CA', 'stanford'): (37.434, -122.161), ('LA', 'baton rouge'): (30.412, -91.184)}

def geocode(city, st):
    c = re.sub(r'[‐-―]', '-', city.lower()).replace('st.', 'saint').replace('ft.', 'fort').strip()
    if (st, c) in EXTRA: return EXTRA[(st, c)]
    for cand in (c, c.replace('saint', 'st.'), c.replace('mount ', 'mt. '), re.sub(r'\s*\(.*\)$', '', c)):
        if (st, cand) in place: return place[(st, cand)][:2]
    return None

# ---- wikitext helpers
def unlink(s):
    s = re.sub(r'<ref[^>]*/>', '', s); s = re.sub(r'<ref.*?(</ref>|$)', '', s, flags=re.S)
    s = re.sub(r'\{\{\s*(?:nowrap|small|sortname)\s*\|([^{}]*)\}\}', lambda m: m.group(1).split('|')[0], s, flags=re.I)
    s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r"'{2,}", '', s); s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).replace('\xa0', ' ').strip()

def fields(body):
    # [ \t] rather than \s: an empty "| attend =" must not swallow the next line
    return {k.lower(): v.strip() for k, v in re.findall(r'^[ \t]*\|[ \t]*([\w/]+)[ \t]*=[ \t]*(.*?)[ \t]*$', body, re.M)}

ENTRY = re.compile(r'\{\{\s*CFB schedule entry(.*?)\n\s*\}\}', re.S | re.I)
MON = {m: i for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], 1)}
MON.update({m[:3]: i for m, i in list(MON.items())}); MON['Sept'] = 9

def city_state(raw):
    s = unlink(raw).strip('| ')
    s = re.sub(r',\s*,', ',', s)
    s = re.sub(r'\s*\(.*?\)\s*$', '', s).strip()
    if ',' not in s:
        return (s, '') if s.lower() in FOREIGN else None
    city, st = [x.strip() for x in s.rsplit(',', 1)]
    st = ST.get(st, OLDAB.get(st, st))
    if st not in ABBR and city.lower() not in FOREIGN: return None
    return city, st

# ---- index our games by (season, team)
byteam = collections.defaultdict(list)
for gi, g in enumerate(G):
    d = D0 + dt.timedelta(days=g[1])
    byteam[(g[0], g[2])].append((gi, d, True)); byteam[(g[0], g[3])].append((gi, d, False))

vkey = {}
def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower().replace('stadium', '').replace('field', ''))
by_name = collections.defaultdict(list)
for i, v in enumerate(venues):
    if v[0] and v[2]: by_name[(norm(v[0]), v[2])].append(i)

site_info, att, rank_h, rank_a, coaches = {}, {}, {}, {}, {}
stats = collections.Counter()
for ln in open(pagesp, encoding='utf8'):
    p = json.loads(ln); y, me = p['y'], p['id']; text = p['text']
    ib = re.search(r'\{\{\s*Infobox[^|\n]*season[^|\n]*(.*?)\n\s*\}\}', text, re.S | re.I)
    if ib:
        f = fields(ib.group(1)); hc = unlink(f.get('head_coach', ''))
        hc = re.split(r'\s*(?:\(|<br|;|\n| and |, )', hc)[0].strip() if hc else ''
        if hc.startswith('|') or '=' in hc: hc = ''
        if hc.lower().strip('. ') in ('none', 'no coach', 'n/a', 'unknown', 'vacant', 'no head coach'): hc = ''
        if hc and len(hc) < 40: coaches.setdefault(str(y), {})[me] = hc
    mine = byteam.get((y, me), [])
    for body in ENTRY.findall(text):
        f = fields(body); stats['entries'] += 1
        m = re.match(r'([A-Z][a-z]+)\.?\s+(\d{1,2})', unlink(f.get('date', '')))
        sc = re.findall(r'\d+', unlink(f.get('score', '')))
        if len(sc) < 2: continue
        pair = sorted(map(int, sc[:2]))
        d = None
        if m and m.group(1) in MON:
            mo = MON[m.group(1)]
            try: d = dt.date(y + (1 if mo < 7 else 0), mo, int(m.group(2)))
            except ValueError: d = None
        cand = [c for c in mine if sorted(G[c[0]][4:6]) == pair and (d is None or abs((c[1] - d).days) <= 3)]
        if len(cand) > 1 and d is not None: cand = [min(cand, key=lambda c: abs((c[1] - d).days))]
        if len(cand) != 1: stats['unmatched'] += 1; continue
        gi, _, home = cand[0]; stats['matched'] += 1
        rk = re.findall(r'\d+', unlink(f.get('rank', ''))); ork = re.findall(r'\d+', unlink(f.get('opprank', '')))
        mr, orr = (int(rk[0]) if rk else 0), (int(ork[0]) if ork else 0)
        mr, orr = (mr if 1 <= mr <= 25 else 0), (orr if 1 <= orr <= 25 else 0)
        if y < 1936: mr = orr = 0   # the AP poll began in 1936
        if mr: (rank_h if home else rank_a)[gi] = mr
        if orr: (rank_a if home else rank_h).setdefault(gi, orr)
        a = re.sub(r'[^\d]', '', unlink(f.get('attend', '')).split('(')[0])
        if a and 100 <= int(a) <= 200000: att[gi] = max(att.get(gi, 0), int(a))
        if gi not in site_info:
            cs = city_state(f.get('site_cityst', f.get('cityst', '')))
            stad = unlink(f.get('site_stadium', f.get('stadium', '')))
            if cs: site_info[gi] = (stad, cs[0], cs[1])

# ---- apply: stadiums only where CFBD had none or only guessed
newv, filled, geomiss = {}, 0, collections.Counter()
for gi, (stad, city, st) in site_info.items():
    g = G[gi]
    if g[8] >= 0 and not g[9]: continue
    vi = None
    if stad and (norm(stad), st) in by_name: vi = by_name[(norm(stad), st)][0]
    if vi is None:
        k = (stad, city, st)
        if k in newv: vi = newv[k]
        else:
            if city.lower() in FOREIGN and st not in ABBR:
                la, lo, cc = FOREIGN[city.lower()]; ll = (la, lo)
            else:
                ll = geocode(city, st); cc = 'US'
            if not ll: geomiss[f'{city}, {st}'] += 1; continue
            vi = newv[k] = len(venues); venues.append([stad, city, st if cc == 'US' else '', round(ll[0], 4), round(ll[1], 4), cc])
    g[8], g[9] = vi, 0; filled += 1
for gi, a in att.items():
    if not G[gi][10]: G[gi][10] = a; stats['attendance'] += 1
for gi, g in enumerate(G):
    ext = [g[13] if len(g) > 13 else -1, rank_h.get(gi, 0), rank_a.get(gi, 0)]
    while ext and ext[-1] in (0, -1) and (len(ext) > 1 or ext[-1] == -1): ext.pop()
    del g[13:]; g.extend(ext)
json.dump(H, open(os.path.join(site, 'history.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
json.dump(coaches, open(os.path.join(site, 'coaches.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print(dict(stats), 'stadiums filled', filled, 'new venues', len(newv), 'ranked games', len(set(rank_h) | set(rank_a)),
      'coach seasons', sum(len(v) for v in coaches.values()), file=sys.stderr)
print('could not place', sum(geomiss.values()), geomiss.most_common(25), file=sys.stderr)
