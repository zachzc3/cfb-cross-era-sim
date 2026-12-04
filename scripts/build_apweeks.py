"""Every AP poll appearance, for the AP poll tab (weeks at each spot).
Usage: python build_apweeks.py <site_dir> [<cpa_dir>]
With <cpa_dir>/polls/<appollid>.html (every weekly poll page from College Poll Archive, see fetch_weekly.py) the
counts are exact. Without it, each team's AP rank going into every game (history.json) stands in for that week's
poll, plus the final poll (seasonref.json).
Writes <site_dir>/apweeks.json: {"src": "cpa"|"games", "teams": {id: [name, color]}, "y": {season: {"n": polls, "t": {id: [ranks]}}}}
"""
import json, sys, os, re, glob, html

site = sys.argv[1]
cpa = sys.argv[2] if len(sys.argv) > 2 else None
H = json.load(open(os.path.join(site, 'history.json'), encoding='utf8'))
out, src = {}, 'games'

pages = sorted(glob.glob(os.path.join(cpa, 'polls', '*.html'))) if cpa else []
if pages:
    src = 'cpa'
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from cpa_names import team_ids, ALIAS        # same name matching as the team summaries
    ID = team_ids(H)
    miss = set()
    for p in pages:
        t = open(p, encoding='utf8').read()
        m = re.search(r'<title>\s*(.*?)\s+AP Football Poll', t, re.S)
        y = re.search(r'(\d{4})', m.group(1)).group(1) if m else None
        sec = t[t.index('Last Week') if 'Last Week' in t else 0:]
        S = out.setdefault(y, {'n': 0, 't': {}}); S['n'] += 1
        for rk, name in re.findall(r'<td[^>]*>\s*(\d+)\s*</td>\s*<td[^>]*>.*?teamid=\d+[^>]*>([^<]+)<', sec, re.S):
            name = html.unescape(name).strip(); tid = ID.get(ALIAS.get(name, name))
            if not tid: miss.add(name); continue
            S['t'].setdefault(tid, []).append(int(rk))
    print('unmatched:', sorted(miss), file=sys.stderr)
else:
    ref = json.load(open(os.path.join(site, 'seasonref.json'), encoding='utf8'))
    wk = {}
    for g in H['games']:
        if g[0] < 1936: continue
        for tid, rk in ((g[2], g[14] if len(g) > 14 else 0), (g[3], g[15] if len(g) > 15 else 0)):
            if rk: wk.setdefault(g[0], {}).setdefault(tid, []).append(rk)
    for y in range(1936, 2027):
        r = ref.get(str(y), {}); S = out.setdefault(str(y), {'n': 0, 't': {}})
        for tid, v in wk.get(y, {}).items(): S['t'][tid] = list(v)
        if r.get('apLabel', 'final') == 'final':
            for tid, rk in (r.get('ap') or {}).items():
                if rk: S['t'].setdefault(tid, []).append(rk)
        S['n'] = max([len(v) for v in S['t'].values()] or [0])
ids = {t for S in out.values() for t in S['t']}
teams = {t: [H['teams'][t][0], H['teams'][t][1]] for t in ids if t in H['teams']}
json.dump({'src': src, 'teams': teams, 'y': out}, open(os.path.join(site, 'apweeks.json'), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
print(src, len(out), 'seasons', len(teams), 'teams', sum(len(v) for S in out.values() for v in S['t'].values()), 'appearances', file=sys.stderr)
