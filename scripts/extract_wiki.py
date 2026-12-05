"""Nielsen ratings and viewers from Wikipedia's college football game infoboxes, for build_tv.py.
Usage: python extract_wiki.py <wikitext.json> <out_ratings.json> <out_viewers.json>
<wikitext.json> is {title: wikitext} for every article using {{Infobox college football game}} or {{Infobox NCAA football
yearly game}} (or its old name, NCAAFootballYearlyGameHeader) (fetched through the MediaWiki API, 50 pages a request). The infobox's "ratings" field is free text:
"11.5", "21.7 (35.6 million viewers)", "8.69 million viewers", "2.0 / 2.99M", "2.39 Million". A number followed by
"million" or "M" is viewers; otherwise the first number is a household rating. A bare number with two decimals
("3.14") could be either. Checked against our other sources, uncited fields were wrong about a quarter of the time
(seven Fiesta Bowls from 1983 to 1994 all "7.9", the 1995 Orange Bowl 18.9 for 11.4), cited ones mostly agree (or run a few
tenths high, overnights for finals). So a row is used only when the field cites a source, it isn't a two-decimal number
with no "million", and a rating with viewers fits them (1.3 to 2.3 million viewers a point); "why" says why not.
Used rows only fill games no other source has (rk 3 for ratings, supp 2 for viewers).
"""
import json, os, re, sys

wtp, outr, outv = sys.argv[1:4]
W = json.load(open(wtp, encoding='utf8'))
MONTHS = {m: i + 1 for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
                                          'september', 'october', 'november', 'december'])}

def field(box, k):
    m = re.search(r'\n\s*\|\s*' + k + r'\s*=([^\n]*)', box)
    return m.group(1).strip() if m else ''

def plain(s):
    s = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>|<ref[^>]*>.*$', '', s)
    s = re.sub(r'\{\{(?:efn|refn|sfn|cn|citation needed)[^{}]*\}\}', '', s, flags=re.I)
    s = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'<[^>]+>|\'\'+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

# the template, its older name (a redirect still on some bowl pages) and the per-bowl one
BOXES = ('infobox college football game', 'ncaafootballyearlygameheader', 'infobox ncaa football yearly game')
R, V = [], []
for title, w in W.items():
    lw = w.lower()
    i = next((k for k in (lw.find('{{' + n) for n in BOXES) if k >= 0), -1)
    if i < 0: continue
    box = w[i:i + 12000]
    raw = field(box, 'ratings')
    if not raw: continue
    cited = bool(re.search(r'<ref|\{\{\s*cite', raw, re.I))
    txt = plain(raw)
    if not re.search(r'\d', txt): continue
    vis, home = plain(field(box, 'visitor_name_short')), plain(field(box, 'home_name_short'))
    season = re.search(r'\d{4}', plain(field(box, 'football_season')))
    d = plain(field(box, 'date_game_played')) or plain(field(box, 'date'))
    yr = re.search(r'\d{4}', plain(field(box, 'year_game_played')) or d)
    m = re.search(r'([A-Z][a-z]+)\.? (\d{1,2})', d)
    if not (vis and home and m and (season or yr)) or m.group(1).lower() not in MONTHS: continue
    mo = MONTHS[m.group(1).lower()]
    sy = int(season.group(0)) if season else int(yr.group(0)) - (1 if mo < 7 else 0)
    net = plain(field(box, 'us_network')).split(' ')[0] if field(box, 'us_network') else ''
    row = {'y': sy, 'd': f'{mo:02d}-{int(m.group(2)):02d}', 't': f'{vis} {home}', 'net': net, 'h': None,
           'cited': cited, 'wiki': title, 'raw': txt[:80]}
    vm = re.search(r'(\d+(?:\.\d+)?)\s*(?:million|mil\b|M\b)', txt, re.I)
    v = round(float(vm.group(1)) * 1000) if vm else None
    if not vm:                                                         # "12,693,000 viewers"
        vm = re.search(r'(?<![\d,])(\d{1,3}(?:,\d{3}){2})(?![\d,])', txt)
        v = round(int(vm.group(1).replace(',', '')) / 1000) if vm else None
    rest = txt[:vm.start()] if vm else txt
    rm = re.search(r'(?<![\d.,])(\d{1,2}\.\d{1,2}|\d{1,2})(?![\d.,])(?!\s*(?:million|M\b|%))', rest, re.I)
    rt = float(rm.group(1)) if rm and 0 < float(rm.group(1)) <= 60 else None
    amb = bool(rt and not vm and re.fullmatch(r'\d{1,2}\.\d\d', rm.group(1)))
    why = ('uncited' if not cited else 'two decimals: a rating or millions of viewers?' if amb else
           f'{rt} rating and {v / 1000:g}M viewers do not fit' if rt and v and not 1.3 <= v / 1000 / rt <= 2.3 else '')
    if v: V.append(dict(row, v=v, src='wikipedia', why=why))
    if rt: R.append(dict(row, rt=rt, ov=0, hh=None, src='wikipedia', rk=3, why=why))
json.dump(R, open(outr, 'w', encoding='utf8'), indent=0, ensure_ascii=False)
json.dump(V, open(outv, 'w', encoding='utf8'), indent=0, ensure_ascii=False)
print(len(R), 'ratings;', len(V), 'viewers;', sum(not r['why'] for r in R), 'ratings and', sum(not r['why'] for r in V), 'viewers kept')
# with --keep: the rows to use, for extract_ratings.py (scripts/tv_ratings_wiki.json) and extract_smw.py (scripts/tv_viewers_wiki.json)
if '--keep' in sys.argv:
    d = os.path.dirname(os.path.abspath(__file__))
    for L, f, extra in ((R, 'tv_ratings_wiki.json', {}), (V, 'tv_viewers_wiki.json', {'supp': 2})):
        K = [{k: r[k] for k in r if k not in ('why', 'raw', 'cited')} | extra for r in L if not r['why']]
        json.dump(K, open(os.path.join(d, f), 'w', encoding='utf8'), indent=0, ensure_ascii=False)
