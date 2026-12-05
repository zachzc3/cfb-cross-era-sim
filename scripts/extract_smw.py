"""Pull every game's TV audience out of Sports Media Watch's season ratings pages (Nielsen figures; step 1 of 2,
build_tv.py matches them to our games).
Usage: python extract_smw.py <html_dir> <ocr_dir> <out.json>
- 2012-2020: the pages are HTML tables, <html_dir>/<season>.html (2012 is the season wrap post; 2013 on are
  sportsmediawatch.com/college-football-tv-ratings/<season>-season/).
- 2021 on: the pages show each week as a chart image. Those images were cleaned up (white text kept, page background
  dropped, enlarged 2x) and read with Windows' built-in OCR, one file per image of "y<TAB>x<TAB>height<TAB>word"
  lines in <ocr_dir>/<season>_<image>.txt. A row is everything within half a row of a viewer figure.
Writes [{"y": season, "d": "MM-DD" or null, "t": game text, "v": viewers in thousands, "net": ..., "h": hour ET, "src": ...}].
Rows naming two games ("KENT / IOWA or DEL / RUT", regional coverage) are dropped: the figure is for both.
"""
import json, os, re, sys
from html.parser import HTMLParser
from statistics import median

hdir, odir, outp = sys.argv[1:4]
MONTHS = {m: i + 1 for i, m in enumerate(['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
NETS = re.compile(r'^(ESPN\w*|ESPNEWS|ESPU|ABC|CBS|NBC|FOX|FS[1Il2]|FSN|BTN|CW|TNT|TBS|TRUTV|TRU|SECN|ACCN|LHN|PAC-?12N?|CBSSN|NBCSN|'
                  r'MEGA(CAST)?|PEACOCK|PRIME|USA|NFLN|ROOT|ESPN2/U|ABC,?|&|ESPN,?)$', re.I)

def viewers(s, dec=2):
    """'7.863M' -> 7863, '515K' -> 515, '(4.1M)' -> 4100. OCR can lose a decimal point: '498M' -> 4.98M, and '1008M'
    -> 1.008M on a chart whose figures have three decimals (dec=3), else 10.08M."""
    m = re.fullmatch(r'\(?\s*([0-9OoIl]{1,4}(?:[.,][0-9OoIl]{1,3})?)\s*([MK])\*?\s*\)?\*?', s.strip())
    if not m: return None
    n = m.group(1).replace('O', '0').replace('o', '0').replace('I', '1').replace('l', '1').replace(',', '.')
    try: v = float(n)
    except ValueError: return None
    if m.group(2) == 'M':
        if '.' not in n and v >= 100: v /= 1000 if dec == 3 and v >= 1000 else 100
        v *= 1000
    if not 5 <= v <= 60000: return None
    return round(v)

def hour(s):
    s = s.lower().replace('o', '0')
    if 'noon' in s: return 12
    m = re.search(r'(\d{1,2})(?::(\d\d))?\s*([ap])', s)
    if not m: return None
    h = int(m.group(1)) % 12 + (12 if m.group(3) == 'p' else 0)
    return h + int(m.group(2) or 0) / 60

def mdate(s):
    m = re.search(r'(?<![\d.])(\d{1,2})\s*/\s*(\d{1,2})(?:/\d{2,4})?(?![\d:])', s)
    if m and 1 <= int(m.group(1)) <= 12 and 1 <= int(m.group(2)) <= 31: return f'{int(m.group(1)):02d}-{int(m.group(2)):02d}'
    m = re.search(r'\b(jan|feb|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})\b', s, re.I)
    if m: return f'{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}'
    return None

out = []
# ---- 2012-2020: HTML tables
class P(HTMLParser):
    def __init__(s): super().__init__(); s.rows = []; s.row = None; s.cell = None
    def handle_starttag(s, t, a):
        if t == 'tr': s.row = []
        if t in ('td', 'th') and s.row is not None: s.cell = []
        if t == 'br' and s.cell is not None: s.cell.append(' ')
    def handle_endtag(s, t):
        if t in ('td', 'th') and s.cell is not None: s.row.append(re.sub(r'\s+', ' ', ''.join(s.cell)).strip()); s.cell = None
        if t == 'tr' and s.row is not None: s.rows.append(s.row); s.row = None
    def handle_data(s, d):
        if s.cell is not None: s.cell.append(d)
CONF = re.compile(r'^(SEC|ACC|B1G|Big Ten|Big 12|B12|Pac-?12|MWC|AAC|C-?USA|MAC|SBC|Sun Belt|FCS|Ind\.?|CFPNC|CFP|Non-?conf\.?|'
                  r'(SEC|ACC|B1G|B12|Pac-12|MWC|AAC|MAC|FCS|Ind\.)( (SEC|ACC|B1G|B12|Pac-12|MWC|AAC|MAC|FCS|Ind\.))*)$', re.I)
for y in range(2012, 2021):
    p = os.path.join(hdir, f'{y}.html')
    if not os.path.exists(p): continue
    pr = P(); pr.feed(open(p, encoding='utf8', errors='replace').read())
    cur = None
    for row in pr.rows:
        if len(row) == 1 or (len(row) <= 2 and not any(viewers(c) or viewers(c.split('(')[-1].join('()')) for c in row)):
            d = mdate(row[0])
            if d and re.search(r'day|\d', row[0], re.I): cur = d
            continue
        v = None; d = None; h = None; txt = []; net = ''
        for i, c in enumerate(row):
            vv = viewers(c)
            if vv is None and '(' in c: vv = viewers('(' + c.split('(', 1)[1])
            if vv is not None and v is None: v = vv; continue
            dd = mdate(c)
            if dd and re.fullmatch(r'[A-Za-z.,]*\s*[\d/]+(/\d+)?,?(\s*[\d:]+\s*[apAP]\.?[mM]?\.?|\s*Noon)?|[A-Za-z]{3}\.? \d{1,2},? .*', c):
                d = dd; h = hour(c) if h is None else h; continue
            if hour(c) is not None and re.fullmatch(r'[\d:]+\s*[apAP]\.?[mM]?\.?( [A-Z]+)?|Noon', c, re.I): h = hour(c); continue
            if re.fullmatch(r'[\d.+\-%n/a�]*|n\.a\.|—|-', c, re.I): continue
            if NETS.match(c) or re.match(r'^(ESPN|ABC|CBS|NBC|FOX|FS1|BTN)\b.*(Mega|ESPN|/)', c) or re.fullmatch(r'(ESPN|ABC|CBS|NBC|FOX|FS1|FS2|BTN|ESPN2|ESPNU)( Mega(cast)?)?', c):
                net = c; continue
            if CONF.match(c): continue
            txt.append(c)
        if d: cur = d                              # a dated row dates the undated ones after it
        if v is None or not txt: continue
        t = ' '.join(txt)
        if re.search(r'\bor\b', t): continue
        out.append({'y': y, 'd': d or cur, 't': t, 'v': v, 'net': net, 'h': h, 'src': f'{y}.html'})

# ---- before 2012: Sports Media Watch's older posts in <html_dir>/old (viewers in thousands, "3,409"; dates "Sat., 9/3/11"):
#   2009.html  sportsmediawatch.com/2009/12/college-football-numbers-game/ (ABC, CBS, NBC, ESPN, ESPN2, Versus)
#   2010_abc.html  /2010/12/ratings-viewership-down-for-college/ (ABC; "% of U.S." splits regional windows)
#   2011_abc.html  /2011/12/college-football-wrap-ratings-even-for-games-on-abc/ (ABC)
#   big12_title.html  /2010/12/big-drop-for-big-12-title-game-on-abc/ (every Big 12 title game, 1996-2010)
#   orange_bowl.html  /2011/01/orange-bowl-numbers-game/ (every Orange Bowl since 1985 with a figure)
# A row shown to under 90% of the country is a regional window: its figure covers several games, so it is dropped.
odir_old = os.path.join(hdir, 'old')
for f in ('2009.html', '2010_abc.html', '2011_abc.html', 'big12_title.html', 'orange_bowl.html'):
    p = os.path.join(odir_old, f)
    if not os.path.exists(p): continue
    pr = P(); pr.feed(open(p, encoding='utf8', errors='replace').read())
    cur = None; rows = pr.rows
    for k, row in enumerate(rows):
        if len(row) < 3: continue
        d = y = None; h = None; v = None; net = ''; txt = []; pct = None
        for c in row:
            m = re.fullmatch(r'[A-Za-z]{3}\.?,? (\d{1,2})/(\d{1,2})/(\d{2})', c)
            if m:
                yy = 2000 + int(m.group(3)) if int(m.group(3)) < 50 else 1900 + int(m.group(3)); mo = int(m.group(1))
                cur = (yy if mo >= 7 else yy - 1, f'{mo:02d}-{int(m.group(2)):02d}'); continue
            if re.fullmatch(r'\d{1,2}(:\d\d)? [AP]M', c): h = hour(c); continue
            if re.fullmatch(r'\d{1,3}(,\d{3})+', c) or re.fullmatch(r'\d{3,5}', c) and not 1990 <= int(c) <= 2030:
                v = int(c.replace(',', '')); continue
            if re.fullmatch(r'\d{1,2}\.\d|\d{4}|\d{1,2}|�', c): continue        # rating, year, week
            m = re.fullmatch(r'(\d{1,3})%', c)
            if m: pct = int(m.group(1)); continue
            if NETS.match(c) or c in ('Versus', 'VS.', 'NBC', 'CBS', 'ABC'): net = c; continue
            txt.append(c)
        if v is None or cur is None or not txt or (pct is not None and pct < 90): continue
        t = ' '.join(txt)
        if t.lower() == 'regional': continue
        if f == 'big12_title.html' and k + 1 < len(rows) and len(rows[k + 1]) == 1: t += ' ' + rows[k + 1][0]
        t = re.sub(r'#\d+\s*|\b\d+\b|\*', ' ', t).replace(',', ' ')
        out.append({'y': cur[0], 'd': cur[1], 't': re.sub(r'\s+', ' ', t).strip(), 'v': v, 'net': net, 'h': h, 'src': 'old/' + f})
# The College Football Playoff's own viewership tables (collegefootballplayoff.com/sports/2021/9/7/tv-viewership-history),
# saved as <html_dir>/more/cfp_viewership.html: every CFP game, through the 2025 season
# SMW's whole-bowl-season lists (smw_bowl_seasons.py), saved as <html_dir>/old/bowls_2009.html and bowls_2010.html:
# 2010 is otherwise only ABC's games
import importlib.util as _iu
_sp = _iu.spec_from_file_location('smw_bowl_seasons', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'smw_bowl_seasons.py'))
SBS = _iu.module_from_spec(_sp); _sp.loader.exec_module(SBS)
for yr in (2009, 2010):
    p = os.path.join(hdir, 'old', f'bowls_{yr}.html')
    if os.path.exists(p):
        out += [dict(r, v=round(r['v']), h=None, src=f'smw_bowls_{yr}') for r in SBS.bowl_season(p, yr) if r['v']]
p = os.path.join(hdir, 'more', 'cfp_viewership.html')
if os.path.exists(p):
    pr = P(); pr.feed(open(p, encoding='utf8', errors='replace').read())
    for row in pr.rows:
        if len(row) < 4 or not re.fullmatch(r'\d{1,3}(,\d{3})+', row[0]): continue
        m = re.fullmatch(r'([A-Z][a-z]+) (\d{1,2}), (\d{4})', row[3])
        if not m: continue
        mo = MONTHS[m.group(1)[:3].lower()]; yy = int(m.group(3))
        t = re.sub(r'No\. \d+|\(\d?OT\)|\d+|,', ' ', row[2])
        out.append({'y': yy if mo >= 7 else yy - 1, 'd': f'{mo:02d}-{int(m.group(2)):02d}', 't': re.sub(r'\s+', ' ', t).strip(),
                    'v': round(int(row[0].replace(',', '')) / 1000), 'net': 'ESPN', 'h': None, 'src': 'cfp_site', 'supp': 1})
# Hand-entered rows (scripts/tv_extra.json): Sports Media Watch's BCS ratings chart (1998-2013, an image), the games NBC's
# Dec. 3, 2026 release and an SMW 2018 Notre Dame ratings post quote. These and the CFP's tables only fill games the
# season pages don't have (marked "supp").
for r in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tv_extra.json'), encoding='utf8')):
    r['supp'] = 1; out.append(r)
# and the cited viewer counts in Wikipedia's game infoboxes (extract_wiki.py; supp 2: only games no other source has)
out += json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tv_viewers_wiki.json'), encoding='utf8'))
# 2007: the National Football Foundation's season review (footballfoundation.org, Jan. 24, 2008) gives two games' audiences
out += [{'y': 2007, 'd': '11-24', 't': 'Missouri Kansas', 'v': 10961, 'net': 'ABC', 'h': 20, 'src': 'nff_2007'},
        {'y': 2007, 'd': '12-01', 't': 'Oklahoma Missouri', 'v': 10842, 'net': 'ABC', 'h': 20, 'src': 'nff_2007'}]

# ---- 2021 on: OCR of the chart images
DAY = re.compile(r'^(mon|tue|wed|thu|thur|fri|sat|sun)[a-z]*\.?,?$', re.I)
for f in sorted(os.listdir(odir)):
    if not f.endswith('.txt'): continue
    y = int(f[:4]); W = []
    for ln in open(os.path.join(odir, f), encoding='utf-8-sig'):
        q = ln.rstrip('\n').split('\t')
        if len(q) == 4: W.append((int(q[0]) + int(q[2]) / 2, int(q[1]), q[3]))
    V = sorted((w for w in W if viewers(w[2]) is not None and w[2][-1] in 'MK*'), key=lambda w: w[0])
    if len(V) < 2: continue
    ds = [len(w[2].split('.')[1].rstrip('M*')) for w in V if '.' in w[2] and w[2][-1] in 'M*']
    dec = 3 if ds and sum(d == 3 for d in ds) > len(ds) / 2 else 2
    pitch = median(b[0] - a[0] for a, b in zip(V, V[1:]) if b[0] - a[0] > 10) if len(V) > 2 else 60
    pend = []
    for c, x, s in V:
        row = sorted((w for w in W if abs(w[0] - c) < pitch * .5), key=lambda w: w[1])
        vs = [w for w in row if viewers(w[2]) is not None and w[2][-1] in 'MK*']
        if vs[0][:2] != (c, x): continue          # a second figure on the row (a comparison column): the first one counts
        line = ' '.join(w[2] for w in row)
        d = mdate(line); h = hour(' '.join(w[2] for w in row if re.search(r'\d:\d|noon', w[2], re.I)))
        txt = []; net = []
        for w in row:
            s2 = w[2]
            if viewers(s2) is not None or DAY.match(s2) or re.fullmatch(r'[\d:Oo]+[ap]?|[\d.,%+\-]+|n/a|\d{1,2}/\d{1,2}|/|\d{1,2}/?', s2, re.I): continue
            if NETS.match(s2): net.append(s2); continue
            txt.append(s2)
        t = ' '.join(txt)
        if re.search(r'\bor\b', t) or not t: continue
        pend.append(({'y': y, 'd': d, 't': t, 'v': None, 'net': ' '.join(net), 'h': h, 'src': f}, vs[0][2]))
    # a figure with no decimal point ("1093M") lost it to OCR, which can also read the point as a 0 ("1.93M" -> "1093M").
    # The charts list games by audience, biggest first, so where they do, pick the reading that fits between its neighbours
    vals = [viewers(tok, dec) if ('.' in tok or tok.rstrip('*')[-1] == 'K' or len(re.sub(r'\D', '', tok)) < 3) else None for _, tok in pend]
    sure = [v for v in vals if v is not None]
    ordered = len(sure) > 4 and sum(a >= b for a, b in zip(sure, sure[1:])) >= .9 * (len(sure) - 1)
    for i, (r, tok) in enumerate(pend):
        v = vals[i]
        if v is None:
            n = re.sub(r'\D', '', tok); cand = [float(n[0] + '.' + n[2:]) * 1000] if n[1] == '0' and len(n) > 2 else []
            cand += [float(n[0] + '.' + n[1:]) * 1000, float(n[:2] + '.' + n[2:]) * 1000]
            if ordered:
                hi = next((vals[j] for j in range(i - 1, -1, -1) if vals[j] is not None), 1e9)
                lo = next((vals[j] for j in range(i + 1, len(vals)) if vals[j] is not None), 0)
                fit = [c for c in cand if lo <= c <= hi]
                v = round(fit[0]) if fit else None
            else: v = viewers(tok, dec)
            vals[i] = v
        if v is None: continue
        r['v'] = v; out.append(r)

json.dump(out, open(outp, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
from collections import Counter
print(len(out), 'rows;', dict(sorted(Counter(r['y'] for r in out).items())), '; no date:', sum(1 for r in out if not r['d']))
