"""Sports Media Watch's lists of a whole bowl season, with each game's rating and viewers:
  sportsmediawatch.com/2010/01/2009-10-bowl-numbers-game/  Date | Bowl | Winner | Net | Rating | Viewers (000), the loser
                                                           starting the next row ("Fresno St. 28 (2OT) | St. Petersburg | ...")
  sportsmediawatch.com/2011/01/2010-11-bowl-numbers-game/  Date | "Bowl: #10 BOISE 26, #19 UT 3" | Net | Rating | +/- | Viewers | +/-
A date cell starts each day and holds for the games after it. Used by extract_smw.py (viewers) and extract_ratings.py (ratings).
bowl_season(path, season) -> [{'y', 'd': 'MM-DD', 't': the teams, 'rt': rating or None, 'v': viewers (thousands) or None, 'net'}]
"""
import re
from html.parser import HTMLParser

NETS = {'ESPN', 'ESPN2', 'ESPNU', 'ABC', 'CBS', 'FOX', 'NBC', 'NFLN'}
DATE = re.compile(r'[A-Z][a-z]{2}\.?, (\d{1,2})/(\d{1,2})/(\d{2})')

class _Cells(HTMLParser):
    def __init__(s): super().__init__(); s.cells = []; s.cell = None
    def handle_starttag(s, t, a):
        if t in ('td', 'th'): s.cell = []
    def handle_endtag(s, t):
        if t in ('td', 'th') and s.cell is not None: s.cells.append(re.sub(r'\s+', ' ', ''.join(s.cell)).strip()); s.cell = None
    def handle_data(s, x):
        if s.cell is not None: s.cell.append(x)

def _teams(s):
    s = re.sub(r'\(\d? ?OT\)|#\d+|\b\d+\b', ' ', s)
    return re.sub(r'\s+', ' ', re.sub(r'[(),]', ' ', s)).strip()

def _num(s):
    s = s.replace(',', '').strip()
    return float(s) if re.fullmatch(r'\d+(\.\d+)?', s) else None

def bowl_season(path, season):
    p = _Cells(); p.feed(open(path, encoding='utf8', errors='replace').read()); C = p.cells
    out, date = [], None
    for j, c in enumerate(C):
        m = DATE.fullmatch(c)
        if m: date = f'{int(m.group(1)):02d}-{int(m.group(2)):02d}'; continue
        if c not in NETS or not date or j < 1: continue
        if ':' in C[j - 1]:                                    # 2010-11: "Bowl: A 52, B 24" | Net | Rating | +/- | Viewers
            t, rt, v = C[j - 1].split(':', 1)[1], C[j + 1], C[j + 3]
        else:                                                   # 2009-10: Bowl | Winner | Net | Rating | Viewers | Loser
            t, rt, v = C[j - 1] + ' ' + C[j + 3], C[j + 1], C[j + 2]
        out.append({'y': season, 'd': date, 't': _teams(t), 'rt': _num(rt), 'v': _num(v), 'net': c})
    return out
