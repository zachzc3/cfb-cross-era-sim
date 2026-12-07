"""Every comment on a Reddit post, through Reddit's official Data API (read-only, no Reddit login needed).
Usage: python fetch_reddit_comments.py <reddit.key> <post URL or id> <out dir> [--sort top|best|new|old|controversial|qa]

Setup, once:
1. Signed in to Reddit, open https://www.reddit.com/prefs/apps, choose "create another app...", pick "script", give it any
   name, and put http://localhost:8080 as the redirect URI (it isn't used).
2. Save its ID (the string under the app's name) and its secret in a local file, e.g. reddit.key (*.key is git-ignored;
   never commit or share it):
       {"client_id": "...", "client_secret": "...", "user_agent": "script:cfb-fan-research:v1.0 (by /u/YOUR_REDDIT_NAME)"}
   Reddit asks every script to send a User-Agent naming it and its maker; the default below works but is generic.

Reddit's Data API terms allow non-commercial use like this; it limits a client to about 100 requests a minute, and the
script waits when Reddit says it is near that. A big thread loads its first ~500 comments in one request, then the rest
("load more comments" and "continue this thread") 100 at a time.

Writes <out dir>/<post id>.json (the post and every comment, as Reddit gives them, trimmed to the fields below) and
<out dir>/<post id>.csv (one row a comment: id, parent id, depth, author, flair, score, time UTC, body). Author flair is
often a team's name on r/CFB, which is what makes these useful for fan-base checks.
"""
import argparse, base64, csv, datetime, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('key'); ap.add_argument('post'); ap.add_argument('out')
ap.add_argument('--sort', default='top', choices=['top', 'best', 'new', 'old', 'controversial', 'qa'])
A = ap.parse_args(); keyp, post, out, sort = A.key, A.post, A.out, A.sort
K = json.load(open(keyp, encoding='utf8'))
UA = K.get('user_agent') or 'script:cfb-sim-comment-fetcher:v1.0'

m = re.search(r'/comments/([a-z0-9]+)', post) or re.fullmatch(r'(?:t3_)?([a-z0-9]+)', post.strip())
if not m: sys.exit('Could not find a post id in ' + post)
PID = m.group(1)

def token():
    req = urllib.request.Request('https://www.reddit.com/api/v1/access_token', data=b'grant_type=client_credentials',
                                 headers={'User-Agent': UA, 'Authorization': 'Basic ' + base64.b64encode(
                                     f"{K['client_id']}:{K['client_secret']}".encode()).decode()})
    d = json.load(urllib.request.urlopen(req, timeout=60))
    if 'access_token' not in d: sys.exit('Reddit refused the app credentials: ' + json.dumps(d))
    return d['access_token'], time.time() + d.get('expires_in', 3600) - 60
TOK, EXP = token()

def get(path, **q):
    global TOK, EXP
    if time.time() > EXP: TOK, EXP = token()
    url = 'https://oauth.reddit.com' + path + '?' + urllib.parse.urlencode({**q, 'raw_json': 1})
    for attempt in range(5):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Authorization': 'bearer ' + TOK}), timeout=60)
            left, reset = float(r.headers.get('x-ratelimit-remaining') or 100), float(r.headers.get('x-ratelimit-reset') or 0)
            d = json.load(r)
            if left < 5: time.sleep(reset + 1)          # near the limit: wait for the window to reset
            else: time.sleep(0.7)
            return d
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504): print('retry', e.code); time.sleep(10 * (attempt + 1)); continue
            raise
    sys.exit('Reddit kept failing on ' + path)

comments, seen = [], set()
def walk(things, depth_base=0):
    """Collect comments from a listing; return the "more" stubs still to load."""
    more = []
    for t in things:
        if t['kind'] == 't1':
            d = t['data']
            if d['id'] not in seen:
                seen.add(d['id'])
                comments.append(dict(id=d['id'], parent=d['parent_id'], depth=d.get('depth', 0) + depth_base, author=d.get('author'),
                                     flair=d.get('author_flair_text') or '', score=d.get('score'), created=d.get('created_utc'),
                                     body=d.get('body', '')))
            rep = d.get('replies')
            if isinstance(rep, dict): more += walk(rep['data']['children'], depth_base)
        elif t['kind'] == 'more':
            more.append(t['data'])
    return more

post_l, top = get(f'/comments/{PID}', sort=sort, limit=500, depth=10)
P = post_l['data']['children'][0]['data']
print(f"{P['title']} (r/{P['subreddit']}): {P['num_comments']} comments by Reddit's count")
queue = walk(top['data']['children'])
while queue:
    m_ = queue.pop(0)
    kids = m_.get('children') or []
    if not kids:                                         # "continue this thread": load that comment's own page
        pid = m_['parent_id'].split('_', 1)[1]
        _, sub = get(f'/comments/{PID}', comment=pid, sort=sort, limit=500, depth=10)
        base = next((c['depth'] for c in comments if c['id'] == pid), 0)
        queue += walk(sub['data']['children'], base)
        continue
    for i in range(0, len(kids), 100):
        d = get('/api/morechildren', link_id='t3_' + PID, children=','.join(kids[i:i + 100]), sort=sort, api_type='json')
        queue += walk(d['json']['data']['things'])
    print(len(comments), 'comments so far')

os.makedirs(out, exist_ok=True)
json.dump(dict(post=dict(id=PID, title=P['title'], subreddit=P['subreddit'], author=P.get('author'), score=P.get('score'),
                         created=P.get('created_utc'), url='https://www.reddit.com' + P['permalink'], selftext=P.get('selftext', '')),
               comments=comments), open(os.path.join(out, PID + '.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
with open(os.path.join(out, PID + '.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f); w.writerow(['id', 'parent', 'depth', 'author', 'flair', 'score', 'time_utc', 'body'])
    for c in comments:
        w.writerow([c['id'], c['parent'], c['depth'], c['author'], c['flair'], c['score'],
                    datetime.datetime.fromtimestamp(c['created'] or 0, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M'), c['body']])
print(f'{len(comments)} comments written to {out}')
