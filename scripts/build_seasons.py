"""Add the games our data lacks to each program's season records, so all-time wins count them.
Usage: python build_seasons.py <seasons.jsonl from fetch_seasons.py> <ratings.json> <out seasonsx.json> [winsi.json from fetch_winsipedia.py] [vacated.json]

Season records come from Winsipedia where it has the program, and from its Wikipedia seasons list otherwise
(programs Winsipedia doesn't cover, mostly ones that no longer play top-level football).

CollegeFootballData only has games involving a top-division team, so it lacks a program's seasons outside the
top division and, in early seasons, its games against small colleges. This reads the overall record of every
season in each program's Wikipedia seasons list ({{CFB Yearly Record Entry}} or a plain table). A source is used only if it agrees
with our records in at least 85% of the seasons since 1950 that we both have (all shared seasons if none).
Added, for seasons up to the program's last top-division season (so the Ivy League stops after 1981):
  - seasons we lack: the whole record, but only before 1956. From 1956 the NCAA split its members into divisions
    (University and College Division, then Division I, II and III from 1973, then I-A, today's FBS, and I-AA,
    today's FCS, from 1978), and a program counts only in seasons it was in the top division, which are the seasons
    we have; so years spent in a lower division before moving up (Boise State before 1996, say) are left out;
  - seasons where the source's record holds ours plus more games: the difference; from 1956 only when we already have
    at least half the season's games, since a lower-division program shows up in our data only in the odd game
    against a top-division team.
Winsipedia gives the NCAA's official records (vacated wins taken off, forfeits flipped), so it is compared with
ours after vacated.json is applied, and what it adds is measured the same way.
Seasons after 2025 are left alone, and where the source shows fewer wins (vacated or forfeited ones, say) ours stand,
so these stay records as played; vacated.json turns them into the NCAA's official ones.
Writes {team id: {season: [wins, losses, ties] to add}}.
"""
import json, re, sys

src, ratp, outp = sys.argv[1:4]
winp = sys.argv[4] if len(sys.argv) > 4 else None
vac = json.load(open(sys.argv[5], encoding='utf8')) if len(sys.argv) > 5 else {}
have = {}
for r in json.load(open(ratp, encoding='utf8'))['rows']:
    have.setdefault(r['id'], {})[r['y']] = (r['w'], r['l'], r['t'])
ENTRY = re.compile(r'\{\{\s*CFB Yearly Record Entry(.*?)\n\s*\}\}', re.S | re.I)
REC = re.compile(r'(\d+)\s*[\u2013\u2014-]\s*(\d+)(?:\s*[\u2013\u2014-]\s*(\d+))?')
def clean(v):
    v = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', v, flags=re.S)
    v = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', v)
    return re.sub(r'\{\{[^{}]*\}\}', '', v)
def split_cell(c):
    """'attrs | text' -> (attrs, text), ignoring pipes inside [[links]] and {{templates}}."""
    d = 0
    for i, ch in enumerate(c):
        if c.startswith(('[[', '{{'), i): d += 1
        elif c.startswith((']]', '}}'), i): d -= 1
        elif ch == '|' and d == 0 and not c.startswith('||', i): return c[:i], c[i + 1:]
    return '', c
def span(attrs, k):
    m = re.search(k + r'\s*=\s*"?(\d+)', attrs, re.I); return int(m.group(1)) if m else 1
def table_records(text):
    """Seasons lists written as plain tables: lay each table out as a grid (rowspan and colspan included),
    find the "Overall" columns in the header, and read the season and its overall record from every row."""
    found = {}
    for t in re.findall(r'\{\|(.*?)\n\|\}', text, re.S):
        if 'Overall' not in t: continue
        grid, pend = [], {}
        rows = re.split(r'\n\|-[^\n]*', t)
        rows[0] = rows[0].split('\n', 1)[1] if '\n' in rows[0] else ''   # the first row has no |- before it; drop the table's attribute line
        for row in rows:
            cells = []
            for ln in row.split('\n'):
                ln = ln.strip()
                if not ln or ln[0] not in '|!' or ln[:2] in ('|+', '|}'): continue
                hdr = ln[0] == '!'
                for c in re.split(r'!!|\|\|', ln[1:]):
                    a, x = split_cell(c); cells.append((a, clean(x).strip(), hdr))
            out_row, col = {}, 0
            it = iter(cells)
            for a, x, hdr in it:
                while col in pend: out_row[col] = pend[col][1]; pend[col][0] -= 1; pend.pop(col) if not pend[col][0] else None; col += 1
                cs, rs = span(a, 'colspan'), span(a, 'rowspan')
                for k in range(cs):
                    out_row[col + k] = (x, hdr)
                    if rs > 1: pend[col + k] = [rs - 1, (x, hdr)]
                col += cs
            while col in pend: out_row[col] = pend[col][1]; pend[col][0] -= 1; pend.pop(col) if not pend[col][0] else None; col += 1
            grid.append(out_row)
        oc = None
        for r in grid:
            cs = [c for c, (x, h) in sorted(r.items()) if h and x.startswith('Overall')]
            if cs: oc = cs; break
        if not oc: continue
        for r in grid:
            ys = [x for c, (x, h) in sorted(r.items()) if re.fullmatch(r'(18[6-9]\d|19\d\d|20[0-2]\d)', x)]
            if not ys: continue
            v = [r.get(c, ('', 0))[0] for c in oc]
            if len(oc) == 1: m = REC.search(v[0]); rec = m and (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
            else:
                n = [re.sub(r'\D', '', x) for x in v[:3]]
                rec = n[0] != '' and n[1] != '' and (int(n[0]), int(n[1]), int(n[2]) if len(n) > 2 and n[2] else 0)
            # a season record must look like one: no more than 17 wins or losses, 10 ties, and at least one game
            if rec and rec[0] <= 17 and rec[1] <= 17 and rec[2] <= 10 and sum(rec) and int(ys[0]) not in found: found[int(ys[0])] = rec
    return found
sources = {}                                    # team id -> [(where from, {season: (w, l, t)}), ...], best first
for line in open(src, encoding='utf8'):
    p = json.loads(line)
    wiki = {}
    for e in ENTRY.findall(p['text']):
        f = dict((k.strip().lower(), v) for k, v in re.findall(r'\|[ \t]*(\w+)[ \t]*=[ \t]*(.*?)(?=\n\s*\||\Z)', e, re.S))
        y = re.search(r'\b(18[6-9]\d|19\d\d|20[0-2]\d)\b', clean(f.get('year', '')))
        m = REC.search(clean(f.get('overall', '')))
        if y and m and int(y.group(1)) not in wiki:
            wiki[int(y.group(1))] = (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))
    if not wiki: wiki = table_records(p['text'])
    sources.setdefault(p['id'], []).append((p['title'], wiki))
if winp:                                        # Winsipedia, where it has the program, comes first
    for tid, rec in json.load(open(winp, encoding='utf8')).items():
        sources.setdefault(tid, []).insert(0, ('Winsipedia', {int(y): tuple(r) for y, r in rec.items()}))
SPLIT = 1956
out, report = {}, []
def agrees(wiki, mine):
    both = [y for y in wiki if y in mine]; recent = [y for y in both if y >= 1950] or both
    ok = sum(wiki[y] == mine[y] for y in recent)
    return len(recent), ok, bool(wiki) and bool(mine) and not (recent and ok < .85 * len(recent))
def official(tid):
    m = dict(have.get(tid, {}))
    for y, d in vac.get(tid, {}).items():
        if int(y) in m: m[int(y)] = tuple(max(0, a + b) for a, b in zip(m[int(y)], d))
    return m
for tid, cands in sources.items():
    for title, wiki in cands:                   # the first source that agrees with our records since 1950
        mine = official(tid) if title == 'Winsipedia' else have.get(tid, {})
        nr, ok, good = agrees(wiki, mine)
        if good: break
        report.append((title, tid, len(wiki), nr, ok, 'skipped'))
    else: continue
    last, add = max(mine), {}
    for y, r in wiki.items():
        if y > last or y > 2025 or r[0] > 17 or r[1] > 17 or r[2] > 10 or not sum(r): continue
        if y not in mine:
            if y < SPLIT: add[y] = list(r)
        elif (r != mine[y] and all(a >= b for a, b in zip(r, mine[y])) and (y < SPLIT or 2 * sum(mine[y]) >= sum(r))
              and str(y) not in vac.get(tid, {})):  # sources disagree on vacated vs forfeited (Cal 1999): ours stand
            add[y] = [a - b for a, b in zip(r, mine[y])]
    if add: out[tid] = {str(y): r for y, r in sorted(add.items())}
    report.append((title, tid, len(wiki), nr, ok, f'+{sum(r[0] for r in add.values())} wins in {len(add)} seasons'))
json.dump(out, open(outp, 'w', encoding='utf8'), separators=(',', ':'))
for r in sorted(report): print(*r, sep=' | ')
print(len(out), 'programs gained seasons')
