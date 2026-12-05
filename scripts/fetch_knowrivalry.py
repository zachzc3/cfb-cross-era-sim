"""Fan-rated rivalry intensity from KnowRivalry (knowrivalry.com, Tyler & Cobbs' survey of over 70,000 fans; data CC BY-SA).
Usage: python fetch_knowrivalry.py <site_dir> <raw_dir>        fetch the pages (one at a time, a few seconds apart), then parse
       python fetch_knowrivalry.py <site_dir> <raw_dir> --parse just parse what's saved
Each team page lists that team's rivals with "rivalry points": how many of 100 points its fans give the rival, how many the
rival's fans give back, and the sum (max 200). For each of rivalries.json's rivalries the script reads team A's page and, if
B isn't listed there, B's. Writes knowrivalry.json: {"src": url, "r": {rivalry index: [A's fans' points for B,
B's fans' points for A, sum, the KR page used]}}; rivalries neither page lists are left out.
"""
import json, os, re, sys, time, html, urllib.request

site, raw = sys.argv[1:3]
PARSE_ONLY = '--parse' in sys.argv
BASE = 'https://knowrivalry.com'
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
os.makedirs(raw, exist_ok=True)

def get(path, name):
    p = os.path.join(raw, name)
    if os.path.exists(p): return open(p, encoding='utf8').read()
    if PARSE_ONLY: return ''
    time.sleep(4)
    req = urllib.request.Request(BASE + path, headers={'User-Agent': UA})
    try:
        s = urllib.request.urlopen(req, timeout=30).read().decode('utf8', 'replace')
    except Exception as e:
        print('failed', path, e); return ''
    open(p, 'w', encoding='utf8').write(s); return s

RV = json.load(open(os.path.join(site, 'rivalries.json'), encoding='utf8'))
# our team id -> KR's short name as its league pages show it (KR's names differ from ours for a few)
KRNAME = {'Arizona State': 'Arizona St', 'California': 'Cal', 'Florida State': 'Florida St', 'Iowa State': 'Iowa St',
          'Kansas State': 'Kansas St', 'Michigan State': 'Michigan St', 'Mississippi State': 'Mississippi St',
          'North Carolina': 'UNC', 'Ohio State': 'Ohio St', 'Oklahoma State': 'Oklahoma St', 'Oregon State': 'Oregon St',
          'Penn State': 'Penn St', 'Pittsburgh': 'Pitt', 'Utah State': 'Utah St', 'Virginia': 'UVA',
          'Washington State': 'Washington St', 'Miami (OH)': 'Miami (OH)'}
names = {}                                                    # KR's short name (its team list) -> team path
for lg in ('fbs-football', 'fcs-football'):
    s0 = get(f'/league/{lg}/', f'league_{lg}.html')
    for path, nm in re.findall(r'<a class="list-group-item" href="(?:https://knowrivalry\.com)?(/team/[a-z0-9-]+/)"[^>]*>.*?<div>([^<]+)</div></a>', s0, re.S):
        nm = html.unescape(nm).strip()
        if nm == 'Miami' and 'redhawks' in path: nm = 'Miami (OH)'
        names.setdefault(nm, path)
def kr_path(tid):
    nm = RV['teams'][tid][0]
    return names.get(KRNAME.get(nm, nm))

def rivals(path):
    s = get(path, path.strip('/').replace('/', '_') + '.html')
    out = {}
    for blk in s.split('rivalry-meter rivalry-meter-aggregate')[1:]:
        m = re.search(r'href="(/team/[a-z0-9-]+/)rival/([a-z0-9-]+/)"', blk)
        nums = [re.search(rf'class="{c}">\s*([\d.]+)', blk) for c in ('team-a-pts', 'total-pts', 'team-b-pts')]
        if m and all(nums): out.setdefault('/team/' + m.group(2), [float(x.group(1)) for x in nums])
    return out

R, miss = {}, []
for i, (nm, a, b) in enumerate(RV['rivalries']):
    pa, pb = kr_path(a), kr_path(b)
    if not pa or not pb: miss.append(f'{nm} (no KR page for {RV["teams"][a][0] if not pa else RV["teams"][b][0]})'); continue
    x = rivals(pa).get(pb)
    if x: R[i] = [x[0], x[2], x[1], pa]; continue          # A's points, B's points back, aggregate
    y = rivals(pb).get(pa)
    if y: R[i] = [y[2], y[0], y[1], pb]; continue
    miss.append(f'{nm} (neither team lists the other)')
json.dump({'src': BASE, 'r': R}, open(os.path.join(site, 'knowrivalry.json'), 'w', encoding='utf8'), separators=(',', ':'))
print(len(R), 'of', len(RV['rivalries']), 'rivalries rated'); print('missing:', '; '.join(miss))
