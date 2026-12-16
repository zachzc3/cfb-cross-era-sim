"""Every week of the AP poll (1936-) and the Coaches Poll (1950-), for the AP poll tab.
Usage: python build_pollweeks.py <site_dir> <rank_dir> <wiki_rankings_pages.json> <wiki_team_pages.jsonl> [<bcs_dir>]
  rank_dir         rank<year>.json from fetch_rankings.py (CollegeFootballData /rankings): every AP poll, Coaches Polls from 2001
                   and the College Football Playoff committee rankings from 2014
  wiki pages.json  {year: [title, wikitext]} of Wikipedia's "<year> ... football rankings" articles: Coaches Polls 1950-2000
                   (every week where the article has the weekly table, otherwise only the final poll)
  bcs_dir          <year>.json from fetch_bcs.py: the weekly BCS standings, 1998-2013, and the Harris Interactive Poll, 2005-2013
  pages.jsonl      the team-season articles from fetch_wiki.py, used to turn "1985 Iowa Hawkeyes football team" links into team ids
Writes <site_dir>/pollweeks.json: {"teams": {id: [name, color]},
  "polls": {"ap"|"coaches"|"bcs"|"cfp"|"harris"|an EXTRA key: {season: {"w": [week labels], "t": {id: [rank each week, 0 = unranked]}}}}}
"""
import json, os, re, sys, html

site, rdir, wpages, tpages = sys.argv[1:5]
bdir = sys.argv[5] if len(sys.argv) > 5 else None
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
NAME = {}
for k, v in H['teams'].items():
    if v[4] or v[0] not in NAME: NAME[v[0]] = k
ALIAS = {'Miami (FL)': 'Miami', 'Miami (Fla.)': 'Miami', 'Southern California': 'USC', 'Mississippi': 'Ole Miss', 'Louisiana State': 'LSU',
         'Brigham Young': 'BYU', 'Texas Christian': 'TCU', 'Southern Methodist': 'SMU', 'Pittsburgh': 'Pittsburgh', 'Pitt': 'Pittsburgh',
         'Hawaii': "Hawai'i", 'San Jose State': 'San José State', 'Penn': 'Pennsylvania', 'North Carolina State': 'NC State',
         'Southern Miss': 'Southern Miss', 'Southern Mississippi': 'Southern Miss', 'Central Florida': 'UCF', 'Connecticut': 'UConn',
         'Miami (OH)': 'Miami (OH)', 'Ohio': 'Ohio', 'Texas Tech': 'Texas Tech', 'Army': 'Army', 'Navy': 'Navy',
         'Holy Cross': 'Holy Cross', 'Detroit': 'Detroit Mercy', 'College of the Pacific': 'Pacific', 'Pacific': 'Pacific',
         'Texas Western': 'UTEP', 'Arizona State': 'Arizona State', 'Mississippi Southern': 'Southern Miss', 'VPI': 'Virginia Tech',
         'Virginia Tech': 'Virginia Tech', 'Wake Forest': 'Wake Forest', 'Florida St.': 'Florida State', 'Ohio St.': 'Ohio State',
         'Northern Illinois': 'Northern Illinois', 'Louisiana Tech': 'Louisiana Tech', 'Fresno State': 'Fresno State',
         'Memphis State': 'Memphis', 'Oklahoma A&M': 'Oklahoma State', 'Wichita': 'Wichita State', 'Colorado A&M': 'Colorado State',
         'Citadel': 'The Citadel', 'Murray': 'Murray State', 'Washington & Lee': 'Washington and Lee', 'Loyola-Los Angeles': 'Loyola Marymount',
         'Sul Ross': 'Sul Ross State'}
TITLE = {}                                   # "1985 Iowa Hawkeyes football team" -> team id
for ln in open(tpages, encoding='utf8'):
    m = re.match(r'\{"title": "((?:[^"\\]|\\.)*)", "y": (\d+), "id": "(\d+)"', ln)
    if m: TITLE[json.loads('"' + m.group(1) + '"')] = m.group(3)
miss = {}
def team(name, y, links):
    n = html.unescape(re.sub(r"\[\[[^\]|]*\|", '[[', name))             # keep a link's text, not its target
    n = re.sub(r"\(\d+\W+\d+(?:\W+\d+)?\)", '', n)                  # the (7-0) record after a name
    n = n if n.strip() in ALIAS else re.sub(r"\(.*?\)", '', n)
    n = re.sub(r"''|\[\[|\]\]|<.*?>|\{\{.*?\}\}|\(\s*\d+\s*\)", '', n)
    n = re.sub(r"(?:,?\s+-?\s*\d+\s*points?|\s+-\s+[\d.]+|\s+\d[\d,.]*)+\s*$", '', n.strip())   # trailing votes, points or rating
    n = re.sub(r"[^A-Za-z0-9À-ÿ&.'() -]", '', n).strip().strip('*').strip()
    if not n: return None
    t = links.get(n) or NAME.get(ALIAS.get(n, n))
    if not t: miss[n] = miss.get(n, 0) + 1
    return t

polls = {'ap': {}, 'coaches': {}, 'bcs': {}, 'cfp': {}, 'harris': {}}
CFP_POST = {2020}   # the selection-day ranking is filed as postseason only in 2020; other postseason lists repeat or garble the last one
LIVE = 2027         # a season whose selection day hasn't come: its last committee ranking is not the final one yet
# ---- CollegeFootballData: AP every week; Coaches Poll from 2001
for y in range(1936, 2027):
    p = os.path.join(rdir, f'rank{y}.json')
    if not os.path.exists(p): continue
    W = sorted(json.load(open(p)), key=lambda w: (w['seasonType'] == 'postseason', w['week']))
    for key, name in (('ap', 'AP Top 25'), ('coaches', 'Coaches Poll'), ('cfp', 'Playoff Committee Rankings')):
        weeks = [(w, next((q for q in w['polls'] if q['poll'] == name and q['ranks']), None)) for w in W]
        weeks = [(w, q) for w, q in weeks if q]
        if key == 'cfp': weeks = [(w, q) for w, q in weeks if w['seasonType'] == 'regular' or y in CFP_POST]
        if not weeks or (key == 'coaches' and y < 2001): continue
        lab = ['Final' if w['seasonType'] == 'postseason' else ('Preseason' if i == 0 and w['week'] == 1 else f"Week {w['week']}") for i, (w, q) in enumerate(weeks)]
        if key == 'cfp' and y < LIVE: lab[-1] = 'Final'
        T = {}
        for i, (w, q) in enumerate(weeks):
            for r in q['ranks']:
                T.setdefault(str(r['teamId']), [0] * len(weeks))[i] = r['rank']
        polls[key][str(y)] = {'w': lab, 't': T}
def section(text, pat, skip=None):
    hs = [m for m in re.finditer(r'^==([^=\n]+)==\s*$', text, re.M)]
    for i, m in enumerate(hs):
        if re.search(pat, m.group(1), re.I) and not (skip and re.search(skip, m.group(1))):
            sec = text[m.end(): hs[i + 1].start() if i + 1 < len(hs) else len(text)]
            return re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', sec, flags=re.S)

def cell_team(v, y, links):
    m = re.search(r'\[\[(\d{4} [^\]|]+? football team)(?:\|[^\]]*)?\]\]', v)
    t = TITLE.get(m.group(1)) if m else None
    return t or (team(v, y, links) if v.strip() else None)

def week_label(l, i, n):
    return 'Final' if 'Final' in l or i == n else ('Preseason' if i == 1 and l.strip() in ('0', 'Pre', 'Preseason') else f'Week {re.sub(r"[^0-9]", "", l) or i}')

def parse(sec, y):
    """{team id: [rank each week]} and the week labels, from a ColPollTable, a plain weekly wikitable or a final-only list"""
    links = {}
    for t, txt in re.findall(r'\[\[(\d{4} [^\]|]+? football team)\|([^\]]+)\]\]', sec):
        if t in TITLE: links[html.unescape(re.sub(r"''|\(.*?\)", '', txt)).strip()] = TITLE[t]
    T = {}
    if 'colpolltable' in sec.lower():
        labels = dict((int(a), b.strip()) for a, b in re.findall(r'^\|[ \t]*Week(\d+)[ \t]*=[ \t]*([^\n]*)$', sec, re.M))
        cells = re.findall(r'^\|[ \t]*Week(\d+)-(\d+)[ \t]*=[ \t]*([^\n]*)$', sec, re.M)
        if not cells: return None, None
        n = max([int(a) for a, _, _ in cells] + list(labels))
        for a, b, v in cells:
            t = cell_team(v, y, links)
            if t: T.setdefault(t, [0] * n)[int(a) - 1] = int(b)
        return T, [week_label(labels.get(i, ''), i, n) for i in range(1, n + 1)]
    hd = re.search(r'^!\s*(?:!!\s*)?(Week[^\n]*)$', sec, re.M)
    if hd and '{|' in sec:                   # plain table: a "! Week 7 !! Week 8 ..." header, then "!1." rows of "| team" cells
        heads = [re.sub(r'<br\s*/?>.*', '', h).strip() for h in hd.group(1).split('!!') if h.strip()]
        n = len(heads)
        for rk, body in re.findall(r'^!\s*T?-?(\d{1,2})\.?\s*\n(.*?)(?=^!|^\|\}|\Z)', sec[hd.end():], re.M | re.S):
            vals = [re.sub(r'^\|\s*(?:[a-z]+=\s*(?:"[^"]*"|[^\s|]+)\s*)*\|?', '', c).strip() for c in re.findall(r'^\|(?!-|\})[^\n]*', body, re.M)]
            for i, v in enumerate(vals[:n]):
                t = cell_team(v, y, links)
                if t and t not in T or (t and not T[t][i]): T.setdefault(t, [0] * n)[i] = int(rk)
        return T, [week_label(h, i + 1, n) for i, h in enumerate(heads)]
    rows = re.findall(r'(?m)^(?:\|\s*)?(?:T-?)?(\d{1,2})\.?\s*(?:\n\|\s*)?(?:\{\{[^}]*\}\}\s*)?\[\[(\d{4} [^\]|]+? football team)', sec)
    for rk, t in rows:
        if t in TITLE and TITLE[t] not in T: T[TITLE[t]] = [int(rk)]
    if True:                                 # a plain "1. Oklahoma<br />" list, often only partly linked: fill in the rest
        for rk, v in re.findall(r'(?m)^(?:T-?)?(\d{1,3})\.[ \t]*(\S[^\n]*?)\s*(?:<br\s*/?>)?\s*$', sec):
            t = cell_team(v, y, links)
            if t and t not in T: T[t] = [int(rk)]
    return T, ['Final']

# ---- Wikipedia: Coaches Poll 1950-2000
pages = json.load(open(wpages, encoding='utf8'))
for ys, (title, text) in sorted(pages.items()):
    y = int(ys)
    if y > 2000: continue
    sec = section(text, r'Coaches|United Press|UPI', r'USA')
    if not sec: continue
    T, lab = parse(sec, y)
    if T: polls['coaches'][str(y)] = {'w': lab, 't': T}
# ---- Wikipedia: other polls and ratings, final rankings only (top 25 kept)
EXTRA = [('litk', r'Litkenhous'), ('williamson', r'Williamson'), ('fwaa', r'FWAA|Football Writers'), ('ins', r'^\s*INS'),
         ('nff', r'NFF'), ('fnews', r'Football News'), ('tsn', r'Sporting News')]
for k, _ in EXTRA: polls[k] = {}
for ys, (title, text) in sorted(pages.items()):
    for key, pat in EXTRA:
        sec = section(text, pat)
        if not sec: continue
        T, lab = parse(sec, int(ys))
        T = {t: [r if r <= 25 else 0 for r in v] for t, v in (T or {}).items() if any(0 < r <= 25 for r in v)}
        if T: polls[key][ys] = {'w': lab, 't': T}
        else: print('no', key, 'ranks found for', ys, file=sys.stderr)
# ---- Wikipedia: BCS standings 1998-2013
if bdir:
    for y in range(1998, 2014):
        p = os.path.join(bdir, f'{y}.json')
        if not os.path.exists(p): continue
        text = json.load(open(p, encoding='utf8'))[1]
        for key, pat in (('bcs', r'^\s*BCS'), ('harris', r'Harris')):
            sec = section(text, pat)
            T, lab = parse(sec, y) if sec else (None, None)
            if T: polls[key][str(y)] = {'w': lab, 't': T}
            elif key == 'bcs' or y >= 2005: print('no', key, 'found for', y, file=sys.stderr)

ids = {t for P in polls.values() for S in P.values() for t in S['t']}
teams = {t: [H['teams'][t][0], H['teams'][t][1]] for t in ids if t in H['teams']}
for P in polls.values():
    for S in P.values(): S['t'] = {t: v for t, v in S['t'].items() if t in teams}
json.dump({'teams': teams, 'polls': polls}, open(os.path.join(site, 'pollweeks.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
for k, P in polls.items():
    wk = sum(len(S['w']) for S in P.values()); fo = [y for y, S in P.items() if len(S['w']) == 1]
    print(k, len(P), 'seasons', wk, 'polls; final poll only:', fo, file=sys.stderr)
print('unmatched names:', sorted(miss.items(), key=lambda x: -x[1])[:30], file=sys.stderr)
