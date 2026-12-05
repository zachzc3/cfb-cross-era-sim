"""Nielsen ratings (share of TV homes watching) for games from before viewer counts were published, for build_tv.py.
Usage: python extract_ratings.py <ratings_dir> <out.json>
<ratings_dir> holds pages saved one at a time:
  smw_2006.html        sportsmediawatch.com/2007/08/2006-college-football-numbers-game/ (most national games of 2006)
  smw_2007.html        sportsmediawatch.com/2007/12/college-football-numbers-game/ (most national games of 2007)
  sbj_2005_12_02.html  sportsbusinessjournal.com/Daily/Issues/2005/12/02/Sports-Media/Final-Nielsen-Ratings-For-Weekend-Sports-Events/
  sbj_2005_12_09.html  the same table a week later (ESPN's games, with households in thousands)
plus scripts/tv_ratings_extra.json, entered by hand: Notre Dame's 2004 network games (its Jan. 2005 release) and the
opening-weekend overnights in SMW's chart and its 2016 Notre Dame-Texas post.
A row is {y: season, d: 'MM-DD', t: text naming the teams, rt: rating, ov: 1 if an overnight, hh: households (thousands)
or None, net, h: hour ET or None, src, loose: 1 if the date may be off (then the whole season is searched)}.
Cable ratings are national ratings (the share of all TV homes), not the larger coverage-area ones; regional windows are left out.
"""
import json, os, re, sys, html as H
from html.parser import HTMLParser

rdir, outp = sys.argv[1:3]
MONTHS = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
out = []

def text(p):
    s = open(p, encoding='utf8', errors='replace').read()
    s = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', s, flags=re.S)
    k = s.find('entry-content'); s = s[k:] if k >= 0 else s
    s = s.split('Previous Post')[0]
    s = re.sub(r'</(p|tr|div|li|h\d)>|<br\s*/?>', '\n', s)
    s = H.unescape(re.sub(r'<[^>]+>', '', s))
    return [re.sub(r'\s+', ' ', x).strip() for x in s.split('\n') if x.strip()]

def hour(s):
    m = re.search(r'(\d{1,2})(?::(\d\d))?\s*PM', s)
    return None if not m else (int(m.group(1)) % 12 + 12) + int(m.group(2) or 0) / 60

def teams(s):
    s = s.split(':', 1)[1] if ':' in s else s.rsplit(',', 1)[-1]          # "Rose Bowl, USC/Michigan", "Motor City Bowl: MTSU-CMU"
    return re.sub(r'\s+', ' ', re.sub(r'[/-]', ' ', s)).strip()

# SMW's season lists: a date line ("Saturday, September 2") then "8.2: Ohio State/Texas (8:00 PM, ABC)";
# 2007 adds the cable coverage-area rating, "2.0 (2.3): LSU/Mississippi State (8 PM, ESPN)"; * marks an overnight
for f, yr in (('smw_2006.html', 2006), ('smw_2007.html', 2007)):
    p = os.path.join(rdir, f)
    if not os.path.exists(p): continue
    d = None
    for ln in text(p):
        m = re.fullmatch(r'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), ([A-Z][a-z]+) (\d{1,2})', ln)
        if m: d = f'{MONTHS[m.group(1)[:3].lower()]:02d}-{int(m.group(2)):02d}'; continue
        m = re.fullmatch(r'(N/A|\d+\.\d)(\*)?(?: \(([^)]*)\))?: (.+?) \(([^)]*)\)', ln)
        if not m or not d or m.group(1) == 'N/A': continue
        name, par = m.group(4), m.group(5)
        if re.search(r'regional|heisman', name, re.I): continue
        out.append({'y': yr, 'd': d, 't': teams(name), 'rt': float(m.group(1)), 'ov': 1 if m.group(2) else 0, 'hh': None,
                    'net': re.split(r'[ ,]+', par.strip())[-1], 'h': hour(par), 'src': f[:-5], 'loose': 1})

# SBJ's weekly tables: SHOW | DATE | NET | U.S. AREA (rating) | COV AREA | SHR | 000s (households); the table appears twice
class P(HTMLParser):
    def __init__(s): super().__init__(); s.rows = []; s.row = None; s.cell = None
    def handle_starttag(s, t, a):
        if t == 'tr': s.row = []
        elif t in ('td', 'th') and s.row is not None: s.cell = []
    def handle_endtag(s, t):
        if t in ('td', 'th') and s.cell is not None: s.row.append(re.sub(r'\s+', ' ', ''.join(s.cell)).strip()); s.cell = None
        elif t == 'tr' and s.row is not None: s.rows.append(s.row); s.row = None
    def handle_data(s, x):
        if s.cell is not None: s.cell.append(x)
seen = set()
for f in sorted(os.listdir(rdir)):
    if not f.startswith('sbj_'): continue
    yr = int(f[4:8]); pr = P(); pr.feed(open(os.path.join(rdir, f), encoding='utf8', errors='replace').read())
    for r in pr.rows:
        if len(r) < 7 or not re.match(r'(Primetime )?College Football:', r[0]): continue
        m = re.fullmatch(r'(\d{1,2})/(\d{1,2})', r[1])
        if not m or (r[0], r[1]) in seen: continue
        seen.add((r[0], r[1]))
        out.append({'y': yr, 'd': f'{int(m.group(1)):02d}-{int(m.group(2)):02d}', 't': teams(r[0]), 'rt': float(r[3]), 'ov': 0,
                    'hh': int(r[6].replace(',', '')), 'net': r[2], 'h': 20 if r[0].startswith('Primetime') else None, 'src': 'sbj'})

for r in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tv_ratings_extra.json'), encoding='utf8')):
    out.append(r)
json.dump(out, open(outp, 'w', encoding='utf8'), indent=0)
from collections import Counter
print(len(out), 'rating rows;', dict(sorted(Counter(r['y'] for r in out).items())))
