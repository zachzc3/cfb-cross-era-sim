"""Download the Pro Football Hall of Fame list and each inductee's Wikipedia article, for build_hof.py.
Usage: python -I fetch_hof.py <out_dir>
Writes <out_dir>/list.json ([{title, name, y, pos}] from "List of Pro Football Hall of Fame inductees") and
<out_dir>/pages.json ({title: {w: wikitext, qid}}), 15 articles a request with pauses; reruns resume. Wikipedia text is CC BY-SA 4.0."""
import json, os, re, sys, time, html, urllib.request, urllib.parse, urllib.error
D = sys.argv[1]; os.makedirs(D, exist_ok=True)
H = {'User-Agent': 'cfb-site-builder/1.0 (personal research)'}
API = 'https://en.wikipedia.org/w/api.php?'
def get(q):
    for a in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(API + q, headers=H), timeout=90))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(int(e.headers.get('Retry-After') or 10) + 5 * a); continue
            raise
    raise SystemExit('Wikipedia kept refusing; try again later')
lp = os.path.join(D, 'list.json')
if not os.path.exists(lp):
    t = get('action=parse&format=json&prop=text&page=' + urllib.parse.quote('List of Pro Football Hall of Fame inductees'))['parse']['text']['*']
    tb = t[t.index('<table class="wikitable sortable'):]; tb = tb[:tb.index('</table>')]
    out = []
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', tb, re.S):
        tds = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        if len(tds) < 3: continue
        m = re.search(r'<a href="/wiki/([^"#]+)"[^>]*title="([^"]+)"', tds[0]); yr = re.sub(r'<[^>]+>', '', tds[1]).strip()
        if not m or not re.fullmatch(r'\d{4}', yr): continue
        out.append({'title': urllib.parse.unquote(m.group(1)).replace('_', ' '), 'name': html.unescape(re.sub(r'<[^>]+>', '', tds[0])).strip(),
                    'y': int(yr), 'pos': html.unescape(re.sub(r'<[^>]+>', '', tds[2])).strip()})
    json.dump(out, open(lp, 'w', encoding='utf8'), ensure_ascii=False)
L = json.load(open(lp, encoding='utf8'))
pp = os.path.join(D, 'pages.json'); pages = json.load(open(pp, encoding='utf8')) if os.path.exists(pp) else {}
todo = [o['title'] for o in L if o['title'] not in pages]
for i in range(0, len(todo), 15):
    ch = todo[i:i + 15]
    j = get('action=query&format=json&redirects=1&prop=revisions|pageprops&rvprop=content&rvslots=main&ppprop=wikibase_item&titles=' + urllib.parse.quote('|'.join(ch)))['query']
    rd = {r['from']: r['to'] for r in j.get('redirects', [])}; nz = {n['from']: n['to'] for n in j.get('normalized', [])}
    byt = {p['title']: p for p in j['pages'].values()}
    for t in ch:
        t1 = nz.get(t, t); p = byt.get(rd.get(t1, t1))
        pages[t] = None if not p or 'revisions' not in p else {'w': p['revisions'][0]['slots']['main']['*'], 'qid': p.get('pageprops', {}).get('wikibase_item')}
    json.dump(pages, open(pp, 'w', encoding='utf8'), ensure_ascii=False); time.sleep(3)
print(len(L), 'inductees,', sum(1 for v in pages.values() if v), 'articles', file=sys.stderr)
