"""Nielsen ratings (share of TV homes watching) for games from before viewer counts were published, for build_tv.py.
Usage: python extract_ratings.py <ratings_dir> <out.json>
<ratings_dir> holds pages saved one at a time:
  smw_2006.html        sportsmediawatch.com/2007/08/2006-college-football-numbers-game/ (most national games of 2006)
  smw_2007.html        sportsmediawatch.com/2007/12/college-football-numbers-game/ (most national games of 2007)
  sbj_2005_12_02.html  sportsbusinessjournal.com/Daily/Issues/2005/12/02/Sports-Media/Final-Nielsen-Ratings-For-Weekend-Sports-Events/
  sbj_2005_12_09.html  the same table a week later (ESPN's games, with households in thousands)
  smw_title_games.html sportsmediawatch.com/2011/01/national-championship-game-numbers-game/ (title games since 1985)
  smw_rose.html        sportsmediawatch.com/2011/01/rose-bowl-numbers-game/ (every Rose Bowl since 1985)
  smw_orange.html      sportsmediawatch.com/2011/01/orange-bowl-numbers-game/ (every Orange Bowl since 1985)
  smw_fiesta.html      sportsmediawatch.com/2011/01/fiesta-bowl-numbers-game/ (every Fiesta Bowl since 1985)
  smw_sugar.html       sportsmediawatch.com/2011/01/sugar-bowl-numbers-game/ (every Sugar Bowl since 1985)
  smw_bowls_2009.html, smw_bowls_2010.html  every bowl of those seasons (see smw_bowl_seasons.py)
plus scripts/tv_ratings_extra.json, entered by hand: Notre Dame's 2004 network games (its Jan. 2005 release) and the
opening-weekend overnights in SMW's chart and its 2016 Notre Dame-Texas post, games quoted by ESPN (2012), CBS (2019), the
LA Times (1991), SBJ (2008, 2009) and the NFF's 2009 review, and the Rose, Fiesta, Orange, Sugar and Cotton Bowl ratings for
1985-2005 in Frechette, Roth and Unver's online appendix (Table 7; placed by stadium city, our games having no bowl names then);
and scripts/tv_ratings_wiki.json, the cited ratings in Wikipedia's game infoboxes (see extract_wiki.py).
A row may carry rk, which source wins when two rate the same game (0 first; 1 by default; Frechette 2, Wikipedia 3).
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

# SMW's bowl lists: Season | Date ("Thu., 1/1/04") | [Bowl] | Game ("USC 28, MICH 14") | Net | Rating | Viewers (000)
for f in ('smw_title_games.html', 'smw_rose.html', 'smw_orange.html', 'smw_fiesta.html', 'smw_sugar.html'):
    p = os.path.join(rdir, f)
    if not os.path.exists(p): continue
    pr = P(); pr.feed(open(p, encoding='utf8', errors='replace').read())
    for r in pr.rows:
        dc = next((c for c in r if re.fullmatch(r'[A-Z][a-z]{2}\.?,? (\d{1,2})/(\d{1,2})/(\d{2})', c)), None)
        gc = next((c for c in r if re.fullmatch(r"[A-Z&'. ]+ \d+, [A-Z&'. ]+ \d+\*?", c)), None)
        if not dc or not gc: continue
        k = r.index(gc); rest = r[k + 1:]
        if len(rest) < 2 or not re.fullmatch(r'\d+\.\d', rest[1]): continue
        mo, da, yy = map(int, re.search(r'(\d{1,2})/(\d{1,2})/(\d{2})', dc).groups()); yy += 2000 if yy < 50 else 1900
        # the 1992 season's Orange Bowl (Florida State-Nebraska) is listed at 4.0, from the same paper as the appendix below,
        # under half any other Orange Bowl of the era: most likely a typo, so it's left out
        if f == 'smw_orange.html' and (yy, mo) == (1993, 1) and rest[1] == '4.0': continue
        out.append({'y': yy - 1 if mo < 7 else yy, 'd': f'{mo:02d}-{da:02d}', 't': re.sub(r'\d+|[,*]', ' ', gc).strip(), 'rt': float(rest[1]),
                    'ov': 0, 'hh': None, 'net': rest[0], 'h': None, 'src': f[:-5]})
# SMW's whole-bowl-season lists
import importlib.util as _iu
_sp = _iu.spec_from_file_location('smw_bowl_seasons', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'smw_bowl_seasons.py'))
SBS = _iu.module_from_spec(_sp); _sp.loader.exec_module(SBS)
for yr in (2009, 2010):
    p = os.path.join(rdir, f'smw_bowls_{yr}.html')
    if os.path.exists(p):
        out += [{'y': yr, 'd': r['d'], 't': r['t'], 'rt': r['rt'], 'ov': 0, 'hh': None, 'net': r['net'], 'h': None, 'src': f'smw_bowls_{yr}'}
                for r in SBS.bowl_season(p, yr) if r['rt']]
for f in ('tv_ratings_extra.json', 'tv_ratings_wiki.json'):           # the second from extract_wiki.py (only games no one else rates)
    out += json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), encoding='utf8'))
json.dump(out, open(outp, 'w', encoding='utf8'), indent=0)
from collections import Counter
print(len(out), 'rating rows;', dict(sorted(Counter(r['y'] for r in out).items())))
