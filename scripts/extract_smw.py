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

def viewers(s):
    """'7.863M' -> 7863, '515K' -> 515, '(4.1M)' -> 4100; OCR's '498M' (a lost decimal point) -> 4980."""
    m = re.fullmatch(r'\(?\s*([0-9OoIl]{1,4}(?:[.,][0-9OoIl]{1,3})?)\s*([MK])\*?\s*\)?\*?', s.strip())
    if not m: return None
    n = m.group(1).replace('O', '0').replace('o', '0').replace('I', '1').replace('l', '1').replace(',', '.')
    try: v = float(n)
    except ValueError: return None
    if m.group(2) == 'M':
        if '.' not in n and v >= 100: v /= 100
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
    pitch = median(b[0] - a[0] for a, b in zip(V, V[1:]) if b[0] - a[0] > 10) if len(V) > 2 else 60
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
        out.append({'y': y, 'd': d, 't': t, 'v': viewers(vs[0][2]), 'net': ' '.join(net), 'h': h, 'src': f})

json.dump(out, open(outp, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
from collections import Counter
print(len(out), 'rows;', dict(sorted(Counter(r['y'] for r in out).items())), '; no date:', sum(1 for r in out if not r['d']))
