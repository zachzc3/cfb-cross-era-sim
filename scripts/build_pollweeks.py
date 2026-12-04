"""Every week of the AP poll (1936-) and the Coaches Poll (1950-), for the AP poll tab.
Usage: python build_pollweeks.py <site_dir> <rank_dir> <wiki_rankings_pages.json> <wiki_team_pages.jsonl>
  rank_dir         rank<year>.json from fetch_rankings.py (CollegeFootballData /rankings): every AP poll, and Coaches Polls from 2001
  wiki pages.json  {year: [title, wikitext]} of Wikipedia's "<year> ... football rankings" articles: Coaches Polls 1950-2000
                   (every week where the article has the weekly table, otherwise only the final poll)
  pages.jsonl      the team-season articles from fetch_wiki.py, used to turn "1985 Iowa Hawkeyes football team" links into team ids
Writes <site_dir>/pollweeks.json: {"teams": {id: [name, color]},
  "polls": {"ap"|"coaches": {season: {"w": [week labels], "t": {id: [rank each week, 0 = unranked]}}}}}
"""
import json, os, re, sys, html

site, rdir, wpages, tpages = sys.argv[1:5]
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
         'Northern Illinois': 'Northern Illinois', 'Louisiana Tech': 'Louisiana Tech', 'Fresno State': 'Fresno State'}
TITLE = {}                                   # "1985 Iowa Hawkeyes football team" -> team id
for ln in open(tpages, encoding='utf8'):
    m = re.match(r'\{"title": "((?:[^"\\]|\\.)*)", "y": (\d+), "id": "(\d+)"', ln)
    if m: TITLE[json.loads('"' + m.group(1) + '"')] = m.group(3)
miss = {}
def team(name, y, links):
    n = html.unescape(re.sub(r"\(.*?\)|''|\[\[|\]\]|<.*?>|\{\{.*?\}\}", '', name))
    n = re.sub(r"[^A-Za-z0-9À-ÿ&.'() -]", '', n).strip().strip('*').strip()
    if not n: return None
    t = links.get(n) or NAME.get(ALIAS.get(n, n))
    if not t: miss[n] = miss.get(n, 0) + 1
    return t

polls = {'ap': {}, 'coaches': {}}
# ---- CollegeFootballData: AP every week; Coaches Poll from 2001
for y in range(1936, 2027):
    p = os.path.join(rdir, f'rank{y}.json')
    if not os.path.exists(p): continue
    W = sorted(json.load(open(p)), key=lambda w: (w['seasonType'] == 'postseason', w['week']))
    for key, name in (('ap', 'AP Top 25'), ('coaches', 'Coaches Poll')):
        weeks = [(w, next((q for q in w['polls'] if q['poll'] == name and q['ranks']), None)) for w in W]
        weeks = [(w, q) for w, q in weeks if q]
        if not weeks or (key == 'coaches' and y < 2001): continue
        lab = ['Final' if w['seasonType'] == 'postseason' else ('Preseason' if i == 0 and w['week'] == 1 else f"Week {w['week']}") for i, (w, q) in enumerate(weeks)]
        T = {}
        for i, (w, q) in enumerate(weeks):
            for r in q['ranks']:
                T.setdefault(str(r['teamId']), [0] * len(weeks))[i] = r['rank']
        polls[key][str(y)] = {'w': lab, 't': T}
# ---- Wikipedia: Coaches Poll 1950-2000
pages = json.load(open(wpages, encoding='utf8'))
for ys, (title, text) in sorted(pages.items()):
    y = int(ys)
    if y > 2000: continue
    hs = [m for m in re.finditer(r'^==([^=\n]+)==\s*$', text, re.M)]
    sec = None
    for i, m in enumerate(hs):
        h = m.group(1)
        if re.search(r'Coaches|United Press|UPI', h, re.I) and not re.search(r'USA', h):
            sec = text[m.end(): hs[i + 1].start() if i + 1 < len(hs) else len(text)]; break
    if not sec: continue
    sec = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', sec, flags=re.S)
    links = {}
    for t, txt in re.findall(r'\[\[(\d{4} [^\]|]+? football team)\|([^\]]+)\]\]', sec):
        if t in TITLE: links[html.unescape(re.sub(r"''|\(.*?\)", '', txt)).strip()] = TITLE[t]
    T = {}
    if '{{ColPollTable' in sec or '{{colpolltable' in sec.lower():
        labels = dict((int(a), b.strip()) for a, b in re.findall(r'^\|[ \t]*Week(\d+)[ \t]*=[ \t]*([^\n]*)$', sec, re.M))
        n = max(labels) if labels else 0
        cells = re.findall(r'^\|[ \t]*Week(\d+)-(\d+)[ \t]*=[ \t]*([^\n]*)$', sec, re.M)
        if not cells: continue
        n = max(n, max(int(a) for a, _, _ in cells))
        for a, b, v in cells:
            m = re.search(r'\[\[(\d{4} [^\]|]+? football team)(?:\|[^\]]*)?\]\]', v)
            t = TITLE.get(m.group(1)) if m else None
            t = t or (team(v, y, links) if v.strip() else None)
            if t: T.setdefault(t, [0] * n)[int(a) - 1] = int(b)
        lab = []
        for i in range(1, n + 1):
            l = labels.get(i, '')
            lab.append('Final' if 'Final' in l or i == n else ('Preseason' if i == 1 and l.strip() in ('0', 'Pre', 'Preseason') else f'Week {re.sub(r"[^0-9]", "", l) or i}'))
    else:                                    # only the final poll: a table or a numbered list
        rows = re.findall(r'(?m)^(?:\|\s*)?(?:T-?)?(\d{1,2})\.?\s*(?:\n\|\s*)?(?:\{\{[^}]*\}\}\s*)?\[\[(\d{4} [^\]|]+? football team)', sec)
        for rk, t in rows:
            if t in TITLE and TITLE[t] not in T: T[TITLE[t]] = [int(rk)]
        lab = ['Final']
    if T: polls['coaches'][str(y)] = {'w': lab, 't': T}

ids = {t for P in polls.values() for S in P.values() for t in S['t']}
teams = {t: [H['teams'][t][0], H['teams'][t][1]] for t in ids if t in H['teams']}
for P in polls.values():
    for S in P.values(): S['t'] = {t: v for t, v in S['t'].items() if t in teams}
json.dump({'teams': teams, 'polls': polls}, open(os.path.join(site, 'pollweeks.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
for k, P in polls.items():
    wk = sum(len(S['w']) for S in P.values()); fo = [y for y, S in P.items() if len(S['w']) == 1]
    print(k, len(P), 'seasons', wk, 'polls; final poll only:', fo, file=sys.stderr)
print('unmatched names:', sorted(miss.items(), key=lambda x: -x[1])[:30], file=sys.stderr)
