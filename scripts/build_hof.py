"""Build the Pro Football Hall of Fame list with each inductee's college, for the NFL Draft tab.
Usage: python -I build_hof.py <ratings.json> <list.json> <pages.json> <out.json>
list.json: [{title, name, y (class), pos}] parsed from Wikipedia's "List of Pro Football Hall of Fame inductees";
pages.json: {title: {w: article wikitext, qid}} for those articles (fetch_hof.py downloads both).
Each inductee's college is the last school in his infobox's college field that is a school on the site (where he
finished), else the last school listed. Text from Wikipedia, CC BY-SA 4.0.
Writes [[name, class, position, role, team id or "", college as listed]]; role is P (player), C (coach) or X (contributor)."""
import json, re, sys, unicodedata
rp, lp, pp, op = sys.argv[1:5]
R = json.load(open(rp, encoding='utf8'))
def norm(s): return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c)).lower().replace('–', '-').strip()
NM = {}
for r in R['rows']: NM.setdefault(norm(r['n']), r['id'])
ALIAS = {'southern california': 'USC', 'penn': 'Pennsylvania', 'pitt': 'Pittsburgh', 'ole miss': 'Ole Miss', 'mississippi': 'Ole Miss',
         'miami (fl)': 'Miami', 'miami (florida)': 'Miami', 'lsu': 'LSU', 'louisiana state': 'LSU', 'tcu': 'TCU', 'texas christian': 'TCU',
         'smu': 'SMU', 'southern methodist': 'SMU', 'byu': 'BYU', 'brigham young': 'BYU', 'ucla': 'UCLA', 'usc': 'USC', 'cal': 'California',
         'hawaii': "Hawai'i", 'san jose state': 'San José State', 'army': 'Army', 'navy': 'Navy', 'uconn': 'UConn', 'connecticut': 'UConn',
         'utep': 'UTEP', 'texas western': 'UTEP', 'texas-el paso': 'UTEP', 'nc state': 'NC State', 'north carolina state': 'NC State',
         'georgia tech': 'Georgia Tech', 'virginia tech': 'Virginia Tech', 'vpi': 'Virginia Tech', 'ucf': 'UCF', 'unlv': 'UNLV', 'uab': 'UAB',
         'southern miss': 'Southern Miss', 'southern mississippi': 'Southern Miss', 'louisiana-lafayette': 'Louisiana', 'southwestern louisiana': 'Louisiana',
         'northeast louisiana': 'UL Monroe', 'louisiana-monroe': 'UL Monroe', 'west texas state': 'West Texas A&M', 'appalachian state': 'App State',
         'college of the pacific': 'Pacific', 'pacific': 'Pacific', 'texas a&i': 'Texas A&M-Kingsville', 'carlisle': 'Carlisle',
         'washington & jefferson': 'Washington & Jefferson', 'st. mary\'s': "Saint Mary's", 'saint mary\'s': "Saint Mary's", 'fordham': 'Fordham'}
QUAL = {'state', 'a&t', 'a&m', 'a&i', 'college', 'university', 'tech', 'wesleyan', 'christian', 'baptist', 'southern', 'northern',
        'eastern', 'western', 'central', 'teachers', 'normal', 'institute', 'mines', 'poly', 'polytechnic'}
def team(label, target):
    for c in (label, target):
        if not c: continue
        c = norm(re.sub(r'\s*\(\d{4}.*$', '', c))
        c = re.sub(r'\s+(football|university|college)$', '', c); c = re.sub(r'^(the )?(university|college) of ', '', c)
        for k in (c, c.replace(' university', ''), re.sub(r' (state )?university$', lambda m: ' state' if m.group(1) else '', c)):
            if k in ALIAS and norm(ALIAS[k]) in NM: return NM[norm(ALIAS[k])]
            if k in NM: return NM[k]
    if target:  # "Michigan State Spartans football" -> the longest site name it starts with
        t = norm(target); best = None
        for n, i in NM.items():
            rest = t[len(n) + 1:].split(' ')[0] if t.startswith(n + ' ') else None
            if rest is not None and rest not in QUAL and (best is None or len(n) > len(best[0])): best = (n, i)
        if best and not (best[0] == 'miami' and 'redhawks' in t): return best[1]
        if 'redhawks' in t or 'miami (oh)' in t: return NM.get('miami (oh)')
    return None
def role(pos):
    p = pos.lower()
    if 'coach' in p: return 'C'
    if any(k in p for k in ('owner', 'administrator', 'commissioner', 'contributor', 'founder', 'executive', 'president', 'general manager', 'film', 'scout', 'official', 'publicist')): return 'X'
    return 'P'
out, miss = [], []
pages = json.load(open(pp, encoding='utf8'))
for o in json.load(open(lp, encoding='utf8')):
    w = (pages.get(o['title']) or {}).get('w') or ''
    m = re.search(r'^\s*\|\s*college\s*=(.*?)(?=^\s*\||^\}\})', w, re.M | re.S)
    raw = m.group(1) if m else ''
    raw = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', raw)
    links = re.findall(r'\[\[([^\]|]+)(?:\|([^\]]+))?\]\]', raw)
    plain = [s.strip() for s in re.split(r'<br\s*/?>|\|', re.sub(r'\[\[[^\]]+\]\]|\{\{[^|}]+\||\}\}', '|', raw)) if s.strip() and not re.fullmatch(r'[\W\d]+', s.strip())]
    tid, shown = '', ''
    links = [(t, l) for t, l in links if not re.search(r'high school|academy|\bprep\b', (t + ' ' + (l or '')).lower())]
    for tgt, lab in links:
        i = team(lab, tgt)
        lab2 = re.sub(r'\s*\(.*$', '', lab or re.sub(r' football$', '', tgt)).strip()
        if i: tid, shown = i, lab2
        elif not tid: shown = lab2
    if not links and plain: shown = plain[-1]
    if '=' in shown: shown = ''
    name = re.sub(r'\s*\(.*\)$', '', o['title']).strip()
    out.append([name, o['y'], re.sub(r'\s*Pre-Modern Era.*$', '', o['pos']).strip(), role(o['pos']), tid, shown])
    if not tid: miss.append((name, shown))
json.dump(out, open(op, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'inductees;', sum(1 for x in out if x[4]), 'at a school on the site', file=sys.stderr)
print('not matched:', miss, file=sys.stderr)
