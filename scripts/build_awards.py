"""Individual honors for the trophy case, from the NCAA's Football Award Winners book.
Usage: python build_awards.py <site_dir> <awards.txt>
<awards.txt> is `pdftotext` (no -layout) of s3.amazonaws.com/fs.ncaa.org/Docs/stats/football_records/Awards.pdf, which has:
  Consensus All-America Selections, year by year from 1889 ("E--Amos Alonzo Stagg, Yale; ..." early on, "WR--*Name, School,
  6-4, 205, Jr., WR--..." later; * a unanimous pick, from 1924), and the same players by school, "ALABAMA (87)", whose totals
  are checked against ours;
  the Heisman voting since 1935 ("1935 *Jay Berwanger, Chicago, HB ... 2nd--Monk Meyer, Army"), its top four each year;
  the national awards ("MAXWELL AWARD ... 1937 Clint Frank, Yale, HB 1938 ..."), those for top-division players.
Writes awards.json: {"rows": [[season, team id, award, player, position, 1 if unanimous (All-Americans) or the Heisman
finish (1-4)], ...], "awards": {code: name}}.
"""
import json, os, re, sys
from collections import Counter

site, txtp = sys.argv[1:3]
T = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))['teams']
X = open(txtp, encoding='utf8', errors='replace').read().replace('–', '-').replace('’', "'")

# the book's school names, as ours
ABBR = [('St.', 'State'), ('Fla.', 'Florida'), ('Ky.', 'Kentucky'), ('Mich.', 'Michigan'), ('Ill.', 'Illinois'), ('Ga.', 'Georgia'),
        ('Ark.', 'Arkansas'), ('Miss.', 'Mississippi'), ('Tenn.', 'Tennessee'), ('La.', 'Louisiana'), ('Va.', 'Virginia'),
        ('Ala.', 'Alabama'), ('Ind.', 'Indiana'), ('Wash.', 'Washington'), ('Ariz.', 'Arizona'), ('Tex.', 'Texas'),
        ('Okla.', 'Oklahoma'), ('Colo.', 'Colorado'), ('Utah', 'Utah'), ('Caro.', 'Carolina'), ('Conn.', 'Connecticut')]
SAME = {'Southern California': 'USC', 'Miami (FL)': 'Miami', 'Miami (Fla.)': 'Miami', 'Penn': 'Pennsylvania', 'Pitt': 'Pittsburgh',
        'Hawaii': "Hawai'i", 'Connecticut': 'UConn', 'Mississippi': 'Ole Miss', 'Brigham Young': 'BYU', 'Southern Methodist': 'SMU',
        'Texas Christian': 'TCU', 'Louisiana State': 'LSU', 'Central Florida': 'UCF', 'North Carolina State': 'NC State',
        'Nevada-Las Vegas': 'UNLV', 'UNLV': 'UNLV', 'Navy': 'Navy', 'Army': 'Army', 'Louisiana-Lafayette': 'Louisiana',
        'Louisiana-Monroe': 'UL Monroe', 'Middle Tennessee': 'Middle Tennessee', 'Texas-El Paso': 'UTEP', 'Texas-San Antonio': 'UTSA',
        'Alabama-Birmingham': 'UAB', 'Massachusetts': 'Massachusetts', 'Florida International': 'Florida International',
        'Florida Intl': 'Florida International', 'FIU': 'Florida International', 'Carlisle': 'Carlisle', 'Detroit': 'Detroit Mercy',
        'Washington-St. Louis': 'Washington St. Louis', 'Centre': 'Centre', 'Sewanee': 'Sewanee', 'Lafayette': 'Lafayette',
        'Lehigh': 'Lehigh', 'Bowling Green': 'Bowling Green', 'Western Michigan': 'Western Michigan', 'San Jose State': 'San José State',
        'San Jose St.': 'San José State', 'South Florida': 'South Florida', 'Southern Mississippi': 'Southern Miss', 'Southern Miss.': 'Southern Miss',
        'Penn State': 'Penn State', 'Minnesota': 'Minnesota', 'Northern Illinois': 'Northern Illinois', 'App State': 'App State',
        'Appalachian State': 'App State', 'Wash. & Jeff.': 'Washington & Jefferson', 'Wash. & Jeff': 'Washington & Jefferson',
        "St. Mary's (CA)": "Saint Mary's (CA)", "St. Mary's (Ca)": "Saint Mary's (CA)", 'NYU': 'New York University', 'Nyu': 'New York University',
        'Army West Point': 'Army', 'Cinncinnati': 'Cincinnati', 'Masachusetts': 'Massachusetts', 'Niu': 'Northern Illinois',
        'Uchicago': 'Chicago', 'WashU': 'Washington St. Louis', 'Washing�ton': 'Washington', 'Louisiana Tech': 'Louisiana Tech', 'Fresno State': 'Fresno State'}
BYNAME = {v[0].lower(): k for k, v in T.items()}
miss = Counter()
def team(s):
    s = re.sub(r'\s+', ' ', s).strip().strip('.')
    for c in (s, s + '.'):
        if c in SAME and SAME[c].lower() in BYNAME: return BYNAME[SAME[c].lower()]
    e = s + ('.' if re.search(r'\b(St|Fla|Ky|Mich|Ill|Ga|Ark|Miss|Tenn|La|Va|Ala|Ind|Wash|Ariz|Tex|Okla|Colo|Caro|Conn)$', s) else '')
    for a, b in ABBR: e = re.sub(r'(?<![\w])' + re.escape(a) + r'(?!\w)', b, e)
    for c in (s, e, SAME.get(e, '')):
        if c and c.lower() in BYNAME: return BYNAME[c.lower()]
    miss[s] += 1
    return None

rows = []
# consensus All-Americans, year by year: the section between its heading and the by-school lists
a = X.index('ALL-AMERICA\nSELECTIONS'); b = X.index('CONSENSUS ALL-AMERICANS BY SCHOOL')
sec = X[a:b]
yrs = list(re.finditer(r'^(18[89]\d|19\d\d|20[0-2]\d)\s*$', sec, re.M))
for i, m in enumerate(yrs):
    yr = int(m.group(1)); body = sec[m.end(): yrs[i + 1].start() if i + 1 < len(yrs) else len(sec)]
    body = re.sub(r'\n\s*Consensus All-America Selections\s*\n\s*\d+\s*\n', ' ', body)
    body = re.sub(r'^[#^].*$', '', body, flags=re.M)                   # footnotes
    body = re.sub(r'\b(Offense|Defense)\b', ' ', re.sub(r'\s+', ' ', body))
    # each position mark ("E--", "OL--", "Returner/All-Purpose--") starts a list of players split by ";"
    parts = re.split(r'(?:(?<=^)|(?<=[;,.\s]))\s*(?:\(tie\)\s*)?([A-Z][A-Za-z/ -]{0,24}?)--\s*', body)
    for k in range(1, len(parts) - 1, 2):
        pos = parts[k].strip()
        for ent in parts[k + 1].split(';'):
            ent = re.sub(r'^\s*\(tie\)\s*', '', ent).strip(' ,.')
            f = [x.strip() for x in ent.split(',')]
            if len(f) < 2 or not f[0]: continue
            una = f[0].startswith('*'); name = f[0].lstrip('*#^ ')
            sch = f[1]
            if len(f) > 2 and re.fullmatch(r'(Jr|Sr|II|III|IV)\.?', f[1]): name += ', ' + f[1]; sch = f[2]
            tid = team(sch)
            if tid: rows.append([yr, tid, 'AA', name, pos, 1 if una else 0])

# check: the by-school section's totals, "ALABAMA (87)"
byschool = {}
for m in re.finditer(r'^([A-Z][A-Z.&\'() -]+?) \((\d+)\)\s*$', X[b:X.index('HEISMAN MEMORIAL TROPHY')], re.M):
    byschool[m.group(1)] = int(m.group(2))
ours = Counter(r[1] for r in rows if r[2] == 'AA')
off = []
for s, n in byschool.items():
    tid = team(s.title().replace("'S", "'s").replace('(Fl)', '(FL)').replace('(Oh)', '(OH)').replace('Ucla', 'UCLA').replace('Lsu', 'LSU')
              .replace('Smu', 'SMU').replace('Tcu', 'TCU').replace('Byu', 'BYU').replace('Ucf', 'UCF').replace('Unlv', 'UNLV').replace('Usc', 'USC'))
    if tid and ours[tid] != n: off.append((s, n, ours[tid]))
print(len(rows), 'All-America selections;', len(byschool), 'schools in the by-school list;', len(off), 'totals differ:', off[:30])

# the Heisman's top four each year
h = X[X.index('HEISMAN MEMORIAL TROPHY'): X.index('2025 Heisman Voting')]
h = re.sub(r'\s+', ' ', h)
yr = None
# a winner's line always has a position; a runner-up's may not ("2nd--Monk Meyer, Army")
for m in re.finditer(r'(?:\b(19[3-9]\d|20[0-2]\d) [*#^]{0,3}(?=[^,]{2,40}, [^,\d]{1,30}, [A-Z])|\b(2nd|3rd|4th)--)([A-Z][^,]{2,40}?), ([A-Z][^,\d]{1,30}?)(?:, ([A-Z]{1,3}(?:/[A-Z]{1,3})?)\b)?(?= \d| (?:2nd|3rd|4th)--| (?:19|20)\d\d |\s*$|(?<=[A-Z]) )', h):
    if m.group(1): yr = int(m.group(1)); place = 1
    else: place = {'2nd': 2, '3rd': 3, '4th': 4}[m.group(2)]
    if yr is None: continue
    tid = team(m.group(4))
    if tid: rows.append([yr, tid, 'H', m.group(3).strip(), m.group(5) or '', place])
# the latest season is in its own voting table: "1. *Fernando Mendoze, Indiana, QB 2. Diego Pavia, ..." (the book's typo)
v = re.sub(r'\s+', ' ', X[X.index('2025 Heisman Voting'):X.index('2025 Heisman Voting') + 1500])
for m in re.finditer(r'\b([1-4])\. [*^#]?([A-Z][^,]{2,40}), ([A-Z][^,\d]{1,30}), ([A-Z]{1,3})\b', v):
    tid = team(m.group(3))
    if tid: rows.append([2025, tid, 'H', m.group(2).replace('Mendoze', 'Mendoza'), m.group(4), int(m.group(1))])
hw = [r for r in rows if r[2] == 'H' and r[5] == 1]
print(len(hw), 'Heisman winners;', len([r for r in rows if r[2] == 'H']), 'top-four finishes')

# the national awards for top-division players: each heading, then "YYYY Name, School, Pos" runs
AW = [('MAXWELL AWARD', 'MAX', 'Maxwell Award'), ('AP PLAYER OF THE', 'APP', 'AP Player of the Year'),
      ('JOHN OUTLAND', 'OUT', 'Outland Trophy'), ('WALTER CAMP\nAWARD', 'WC', 'Walter Camp Award'),
      ('ROTARY AWARD', 'LOM', 'Lombardi Award'), ("DAVEY O'BRIEN NATIONAL", 'OB', "Davey O'Brien Award"),
      ('DICK BUTKUS', 'BUT', 'Butkus Award'), ('JIM THORPE AWARD', 'THO', 'Jim Thorpe Award'),
      ('JOHNNY UNITAS', 'UNI', 'Johnny Unitas Golden Arm'), ('RUNNING BACK AWARD', 'DW', 'Doak Walker Award'),
      ('LOU GROZA COLLEGIATE', 'GRO', 'Lou Groza Award'), ('BRONKO NAGURSKI', 'NAG', 'Bronko Nagurski Trophy'),
      ('FRED BILETNIKOFF', 'BIL', 'Biletnikoff Award'), ('RAY GUY PUNTING', 'GUY', 'Ray Guy Award'),
      ('JOHN MACKEY', 'MAC', 'John Mackey Award'), ('LOTT IMPACT', 'LOT', 'Lott IMPACT Trophy'),
      ('MANNING AWARD', 'MAN', 'Manning Award'), ('WUERFFEL TROPHY', 'WUE', 'Wuerffel Trophy'),
      ('CAMPBELL TROPHY', 'CAM', 'Campbell Trophy'), ('WALTER PAYTON', None, None)]
starts = []
for head, code, nm in AW:
    k = X.find(head, X.index('2025 Heisman Voting'))
    if k < 0: print('no heading', head); continue
    starts.append((k, code))
starts.sort()
for (k, code), (k2, _) in zip(starts, starts[1:]):
    if not code: continue
    s = re.sub(r'\s+', ' ', X[k:k2])
    s = re.sub(r'National Award Winners \d+ ', ' ', s)
    for m in re.finditer(r'\b(19[3-9]\d|20[0-2]\d) [*#^]{0,3}([A-Z][^,]{2,40}?), ([A-Z][^,\d]{1,30}?)(?:, ([A-Z]{1,3}(?:/[A-Z]{1,3})?))?(?= (?:19|20)\d\d\b|\s*$| ?[*^#]| \(|(?<=[A-Z]{2}) )', s):
        tid = team(m.group(3))
        if tid: rows.append([int(m.group(1)), tid, code, m.group(2).strip(), m.group(4) or '', 0])
print(Counter(r[2] for r in rows))
print('unmatched schools:', ascii(miss.most_common(80)))
rows.sort()
json.dump({'rows': rows, 'awards': {c: n for _, c, n in AW if c} | {'AA': 'Consensus All-American', 'H': 'Heisman Trophy'}},
          open(os.path.join(site, 'awards.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
