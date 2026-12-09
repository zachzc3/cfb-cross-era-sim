"""Build coachtree.json: who coached under (or played for) whom, among the site's head coaches.
Usage: python -I build_coachtree.py <history.json> <coaches.json> <coachwiki/seasons.json> <coachwiki/coaches.jsonl> <wiki/pages.jsonl> <out.json>

Each head coach's Wikipedia infobox lists their career: playing years and teams, then each coaching stop with its years
and the job in brackets ("Ohio State (assistant)", or a line "Defensive coordinator" under the stop). A stop with no job,
or a head-coach job, is a head-coaching stop. For every season of an assistant or playing stop at a school the site
covers, the school's head coach that season (from the team-season articles) is the mentor. A link is kept when the two
are different people, both are head coaches on the site, and the season came before the protégé's own first
head-coaching season on the site (so a former head coach's later assistant or analyst job is not a link).

Output: {"c": [[name, wiki title, first season, last season, wins, losses, ties, [[team id, first season, last season] per head-coaching stop, in order], NCAA-recognized national titles]],
         "e": [[mentor index, protege index, kind ("a" assistant, "p" player), team id, first year, last year, role]]}"""
import json, sys, re, html, os
from collections import defaultdict
histp, coachp, seasp, cwp, pagesp, outp = sys.argv[1:7]
H = json.load(open(histp, encoding='utf8')); CO = json.load(open(coachp, encoding='utf8'))
SE = json.load(open(seasp, encoding='utf8'))

# school names -> team id: program article titles from the team-season article titles, and the site's names
prog, short = {}, defaultdict(set)
for l in open(pagesp, encoding='utf8'):
    p = json.loads(l)
    stem = re.sub(r'^\d{4}(–\d{2})? ', '', p['title']).replace(' football team', '').replace(' team', '')
    prog.setdefault(stem.lower(), p['id']); prog.setdefault((stem + ' football').lower(), p['id'])
    for t, d in re.findall(r'\[\[([^\]|#]+)\|([^\]]+)\]\]', p['text'][:4000]):
        pass
for i, t in H['teams'].items():
    short[t[0].lower()].add(i)
def team_id(link, disp):
    if link:
        k = link.strip().lower()
        if k in prog: return prog[k]
        k2 = re.sub(r' football$', '', k)
        if k2 in prog: return prog[k2]
    d = (disp or '').strip().lower()
    if len(short.get(d, ())) == 1: return next(iter(short[d]))
    return None

# coach article title -> site coach name, and the head coach of each team-season
title_of, head = {}, {}
for y, m in CO.items():
    for tid, nm in m.items():
        t = SE.get(f'{y}|{tid}')
        if t: title_of.setdefault(t, nm)
        head[(int(y), tid)] = nm
first = {}
for (y, tid), nm in head.items(): first[nm] = min(first.get(nm, 9999), y)
names = sorted(set(head.values()))
span_first = lambda n: first.get(n, 9999)
idx = {n: i for i, n in enumerate(names)}

def years(s):
    s = re.sub(r'\{\{(?:nfly|NFL Year|nfl year|cfb link|CFB Year)[^}]*?\|(\d{4})[^}]*\}\}', r'\1', s)
    s = s.replace('—', '–').replace('-', '–').replace('&ndash;', '–')
    m = re.search(r'(\d{4})\s*–\s*(\d{4}|\d{2}|present)', s)
    if m:
        a = int(m.group(1)); b = m.group(2)
        b = 2026 if b == 'present' else int(b) if len(b) == 4 else a // 100 * 100 + int(b)
        return a, max(a, b)
    m = re.search(r'(\d{4})', s)
    return (int(m.group(1)), int(m.group(1))) if m else None

def links(s):
    """first [[link|display]] in s, plus the text outside brackets"""
    m = re.search(r'\[\[([^\]|#]+)(?:\|([^\]]+))?\]\]', s)
    rest = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]+)\]\]', r'\1', s)
    return (m.group(1), m.group(2) or m.group(1)) if m else (None, None), rest

HEADRE = re.compile(r'^\s*(head coach|hc|interim head coach|interim hc|co-head coach|interim)\s*$', re.I)
def stops(text):
    """[(kind, link, display, (y1, y2), role)] from either infobox style"""
    out = []; seen = {}
    t = html.unescape(re.sub(r'<!--.*?-->', '', text, flags=re.S))
    f = {}
    for m in re.finditer(r'^\s*\|\s*([A-Za-z_]+\d*)\s*=\s*(.*)$', t[:20000], re.M): f.setdefault(m.group(1).lower(), m.group(2))
    def rec(kind, team, yrs, role=None):
        (lk, disp), rest = links(team)
        if lk: seen[disp.strip().lower()] = lk
        if role is None:
            r = re.search(r'\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*$', re.sub(r'<.*?>', '', rest).strip())
            role = r.group(1).strip() if r else ''
            name = re.sub(r'\s*\([^()]*\)\s*$', '', re.sub(r'<.*?>', '', rest)).strip()
        else: name = re.sub(r'\s*\(.*$', '', re.sub(r'<.*?>', '', rest)).strip()
        if not lk: lk = seen.get(name.lower()); disp = name
        y = years(yrs)
        if y: out.append((kind, lk, disp, y, role))
    for n in range(1, 40):
        ty = f.get(f'coach_years{n}') or f.get(f'coachyears{n}'); tt = f.get(f'coach_team{n}') or f.get(f'coachteams{n}')
        if ty and tt: rec('c', tt, ty)
        py = f.get(f'player_years{n}') or f.get(f'playeryears{n}'); pt = f.get(f'player_team{n}') or f.get(f'playerteams{n}') or f.get(f'playingteam{n}')
        if py and pt: rec('p', pt, py, '')
    if 'past_coaching' in f or 'pastcoaching' in t.lower():
        m = re.search(r'\|\s*past_coaching\s*=(.*?)(?=\n\s*\|\s*[a-z_]+\s*=)', t, re.S | re.I)
        if m:
            for line in re.findall(r'^\*\s*(.+)$', m.group(1), re.M):
                parts = re.split(r'<br\s*/?>', line, 1)
                team = parts[0]; role = re.sub(r'<.*?>|\[\[(?:[^\]|]*\|)?([^\]]+)\]\]', lambda q: q.group(1) or '', parts[1]).strip() if len(parts) > 1 else ''
                ym = re.search(r'\(([^()]*\d{4}[^()]*)\)', re.sub(r'\{\{[^}]*?(\d{4})[^}]*\}\}', r'\1', team))
                if not ym: continue
                rec('c', team[:team.find('(')] if '(' in team else team, ym.group(1), role or 'Head coach')
        m = re.search(r'\|\s*college\s*=\s*(.*)', t)
        if m and not any(o[0] == 'p' for o in out):
            ym = re.search(r'\(([^()]*\d{4}[^()]*)\)', m.group(1))
            if ym: rec('p', m.group(1)[:m.group(1).find('(')], ym.group(1), '')
    return out

E = {}; stat = defaultdict(int)
for l in open(cwp, encoding='utf8'):
    p = json.loads(l)
    me = title_of.get(p['q']) or title_of.get(p['title'])
    if not me: stat['no site name'] += 1; continue
    S = stops(p['text'])
    if not S: stat['no career'] += 1; continue
    stat['parsed'] += 1
    for kind, lk, disp, (a, b), role in S:
        if kind == 'c' and (not role or HEADRE.match(role)): continue
        tid = team_id(lk, disp)
        if not tid: stat['team unmatched'] += 1; continue
        for y in range(a, min(b, 2026, first[me] - 1) + 1):   # only what he did before his first head job on the site
            h = head.get((y, tid))
            if not h or h == me: continue
            k = (h, me, kind if kind == 'p' else 'a', tid)
            e = E.setdefault(k, [y, y, role]); e[0] = min(e[0], y); e[1] = max(e[1], y)
            if kind != 'p' and role and len(role) < len(e[2] or 'x' * 99): pass

# Second source: head-coaching stops the site doesn't cover (small colleges, the NFL, seasons before the site's records),
# from each site coach's own career list. An assistant or player on that team in those seasons learned under him.
norm = lambda lk, disp: re.sub(r'\s+football$', '', (lk or disp or '').strip().lower()).replace('_', ' ')
HS = defaultdict(list); CAR = {}
for l in open(cwp, encoding='utf8'):
    p = json.loads(l)
    me = title_of.get(p['q']) or title_of.get(p['title'])
    if not me: continue
    S = stops(p['text']); CAR[me] = S
    for kind, lk, disp, (a, b), role in S:
        if kind == 'c' and (not role or HEADRE.match(role)) and norm(lk, disp): HS[norm(lk, disp)].append((me, a, b))
n2 = 0
for me, S in CAR.items():
    for kind, lk, disp, (a, b), role in S:
        if kind == 'c' and (not role or HEADRE.match(role)): continue
        k = norm(lk, disp); tid = team_id(lk, disp)
        if not k or k not in HS: continue
        for y in range(a, min(b, 2026, first[me] - 1) + 1):
            if tid and head.get((y, tid)): continue          # the site already knows this season's head coach
            for h, ha, hb in HS[k]:
                if h == me or not ha <= y <= hb: continue
                kk = (h, me, kind if kind == 'p' else 'a', tid or (disp or lk).strip())
                if kk not in E: n2 += 1
                e = E.setdefault(kk, [y, y, role]); e[0] = min(e[0], y); e[1] = max(e[1], y)
stat['links from career lists'] = n2

# Third source: the article text naming his mentor: "played under [[Amos Alonzo Stagg]]", "an assistant under [[Pop Warner]]".
# Kept when the linked article is a site head coach who was coaching before the protégé's first head job.
TI = {t.replace('_', ' ').lower(): n for t, n in title_of.items()}
PROSE = re.compile(r'\bunder\s+(?:head coach\s+|coach\s+|legendary coach\s+)?\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]', re.I)
NOT = re.compile(r'\b(?:lost|defeat|beat|against|succeed|replac|named (?:for|after)|award|trophy|stadium|field|compar|rival|fired|hired by)', re.I)
n3 = 0; has = {k[1] for k in E}
for l in open(cwp, encoding='utf8'):
    p = json.loads(l)
    me = title_of.get(p['q']) or title_of.get(p['title'])
    if not me or me in has: continue
    t = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', p['text'], flags=re.S)
    b = t.find("'''"); t = t[b:] if b >= 0 else t
    t = re.split(r'\n==\s*(?:Head coaching record|References|Notes|External links|See also)', t)[0]
    for sent in re.split(r'(?<=[.!?])\s+|\n', t):
        for m in PROSE.finditer(sent):
            h = TI.get(m.group(1).strip().lower())
            if not h or h == me or span_first(h) >= first[me] or NOT.search(sent): continue
            if not re.search(r'play|assistant|coach|captain|letter|varsity|staff|tackle|\bend\b|back|guard|quarterback|line', sent[:m.start()], re.I): continue
            if any(int(y) >= first[me] for y in re.findall(r'\b(1[89]\d\d|20[0-2]\d)\b', sent)): continue
            kind = 'p' if re.search(r'\bplay|letter|captain|varsity|quarterback|halfback|fullback|tackle|guard|\bend\b', sent[:m.start()], re.I) and not re.search(r'assistant|coach(?:ed|ing)? (?:the )?(?:line|backs|ends)', sent[:m.start()], re.I) else 'a'
            ym = [int(y) for y in re.findall(r'\b(1[89]\d\d|20[0-2]\d)\b', sent) if int(y) < first[me]]
            a0 = min(ym) if ym else 0; b0 = max(ym) if ym else 0   # 0: the article gives no years
            kk = (h, me, kind, '')
            if any(k[0] == h and k[1] == me for k in E): continue
            E[kk] = [a0, b0, 'named in his article']; n3 += 1
stat['links from article text'] = n3

# records from the game list
rec = defaultdict(lambda: [0, 0, 0]); span = {}; teams = defaultdict(list); nt = defaultdict(int)
TT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(histp)), 'titles.json'), encoding='utf8'))
for y in sorted(CO, key=int):
    for tid, nm in CO[y].items():
        s = span.setdefault(nm, [int(y), int(y)]); s[1] = int(y)
        if not teams[nm] or teams[nm][-1][0] != tid or teams[nm][-1][2] < int(y) - 1: teams[nm].append([tid, int(y), int(y)])
        teams[nm][-1][2] = int(y)
        if int(y) in TT.get(tid, {}).get('n', []): nt[nm] += 1
for g in H['games']:
    if g[4] is None or g[5] is None: continue
    for tid, us, them in ((g[2], g[4], g[5]), (g[3], g[5], g[4])):
        nm = CO.get(str(g[0]), {}).get(tid)
        if nm: rec[nm][0 if us > them else 1 if us < them else 2] += 1
C = [[n, next((t for t, v in title_of.items() if v == n), ''), *span[n], *rec[n], teams[n], nt[n]] for n in names]
Eo = [[idx[h], idx[m], k, t, a, b, r] for (h, m, k, t), (a, b, r) in sorted(E.items())]
json.dump({'c': C, 'e': Eo}, open(outp, 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print(dict(stat), 'coaches', len(C), 'links', len(Eo), 'assistant', sum(e[2] == 'a' for e in Eo),
      'with a mentor', len({e[1] for e in Eo}), file=sys.stderr)
