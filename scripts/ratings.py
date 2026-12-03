"""Build team-season ratings from game results (one <year>.json per season, from build_cfbd.py).
Usage: python ratings.py <games_dir> <out_json> [first_year]
Two models:
  power  - per-season ridge fit of points scored/allowed: pts = mu + O_team + D_opp (+/- HFA/2)
           -> offense, defense, net (points better than an average FBS team on a neutral field)
  elo    - margin-aware Elo carried across seasons (each team starts at 1500 when it first appears, 1/3 regression each offseason)
"""
import json, sys, math, os
import numpy as np

gdir, out = sys.argv[1], sys.argv[2]
teams = json.load(open(os.path.join(gdir, 'teams.json')))
YEARS = [y for y in range(int(sys.argv[3]) if len(sys.argv) > 3 else 2005, 2027) if os.path.exists(os.path.join(gdir, f'{y}.json'))]
CAP = 38           # blowout cap used when fitting (limits running up the score vs cupcakes)
LAM = 2.0          # ridge strength
HFA_ELO = 55
K = 25
FCS = 'FCS'

def load(y):
    return json.load(open(os.path.join(gdir, f'{y}.json')))

rows = []
elo = {}
pairs = []         # (pre-game elo diff incl hfa, margin) for calibration
resid_all = []
hfas = []
hist = {}
import datetime as _dt
D0 = _dt.date(2005, 1, 1)
day = lambda ds: (_dt.date.fromisoformat(ds) - D0).days
lastd = ''
for y in YEARS:
    G = sorted(load(y), key=lambda g: g['d'])
    cnt = {}
    for g in G:
        for t in (g['h'], g['a']):
            cnt[t] = cnt.get(t, 0) + 1
    fbs = {t for t, c in cnt.items() if c >= 7}
    if G and 'hf' in G[0]:   # classification from CollegeFootballData
        fbs = {g['h'] for g in G if g['hf']} | {g['a'] for g in G if g['af']}
    elif y == 2020:
        def base(yy):
            cc = {}
            for g in load(yy):
                for t in (g['h'], g['a']): cc[t] = cc.get(t, 0) + 1
            return {t for t, c in cc.items() if c >= 7}
        fbs = {t for t in cnt if t in base(2019) | base(2021)}
    tid = lambda t: t if t in fbs else FCS
    idx = {t: i for i, t in enumerate(sorted(fbs) + [FCS])}
    n = len(idx)
    # ----- power model: unknowns mu, hfa, O[n], D[n]
    A, b = [], []
    for g in G:
        h, a = idx[tid(g['h'])], idx[tid(g['a'])]
        if h == a: continue
        hf = 0 if g['n'] else 0.5
        m = g['hs'] - g['as_']
        # shrink blowouts symmetrically around the game's total
        tot = g['hs'] + g['as_']
        mc = max(-CAP, min(CAP, m))
        hs, as_ = (tot + mc) / 2, (tot - mc) / 2
        for sc, off, dfn, s in ((hs, h, a, hf), (as_, a, h, -hf)):
            r = np.zeros(2 + 2 * n); r[0] = 1; r[1] = s; r[2 + off] = 1; r[2 + n + dfn] = 1
            A.append(r); b.append(sc)
    A = np.array(A); b = np.array(b)
    reg = np.sqrt(LAM) * np.eye(2 + 2 * n); reg[0, 0] = reg[1, 1] = 0
    # FCS pool: no shrink (it is a real, weak bucket)
    reg[2 + idx[FCS], 2 + idx[FCS]] = reg[2 + n + idx[FCS], 2 + n + idx[FCS]] = 0.1
    x = np.linalg.lstsq(np.vstack([A, reg]), np.concatenate([b, np.zeros(2 + 2 * n)]), rcond=None)[0]
    mu, hfa = x[0], x[1]
    hfas.append(float(hfa)); lastd = max(lastd, max(g['d'] for g in G))
    O, D = x[2:2 + n], x[2 + n:]
    # centre on FBS average (FCS excluded)
    fi = [idx[t] for t in fbs]
    oo, dd = O[fi].mean(), D[fi].mean()
    O, D = O - oo, D - dd; mu = mu + oo + dd
    for g in G:
        h, a = idx[tid(g['h'])], idx[tid(g['a'])]
        if h == a: continue
        hf = 0 if g['n'] else hfa
        pred = (O[h] + D[a]) - (O[a] + D[h]) + hf
        if y >= 1950: resid_all.append((g['hs'] - g['as_']) - pred)
    # ----- elo
    for t in list(elo):
        if t != FCS: elo[t] = 1500 + (elo[t] - 1500) * 2 / 3
    elo.setdefault(FCS, 1250)
    peak = {}
    rec = {t: [0, 0, 0] for t in fbs}
    pf = {t: [0, 0, 0] for t in fbs}
    first = day(G[0]['d']) - 4
    for t in fbs:
        hist.setdefault(t, []).append([first, round(elo.get(t, 1500))])
    for g in G:
        h, a = tid(g['h']), tid(g['a'])
        if h == a: continue
        for t in (h, a):
            elo.setdefault(t, 1500 if t in fbs else 1250)
        d = elo[h] - elo[a] + (0 if g['n'] else HFA_ELO)
        m = g['hs'] - g['as_']
        if y >= 1950: pairs.append((d, m))
        ph = 1 / (1 + 10 ** (-d / 400))
        sh = 1 if m > 0 else 0 if m < 0 else 0.5
        wd = d if m > 0 else -d
        mult = math.log(abs(m) + 1) * 2.2 / (wd * 0.001 + 2.2)
        ch = K * mult * (sh - ph)
        if h != FCS: elo[h] += ch
        if a != FCS: elo[a] -= ch
        loc = 'n' if g['n'] else None
        for t, o, s_, o_, l in ((h, g['a'], g['hs'], g['as_'], loc or 'h'), (a, g['h'], g['as_'], g['hs'], loc or 'a')):
            if t != FCS: hist[t].append([day(g['d']), round(elo[t]), o, s_, o_, l])
        for t, s, o in ((h, g['hs'], g['as_']), (a, g['as_'], g['hs'])):
            if t == FCS: continue
            peak[t] = max(peak.get(t, 0), elo[t])
            rec[t][0 if s > o else 1 if s < o else 2] += 1
            pf[t][0] += s; pf[t][1] += o; pf[t][2] += 1
    net = {t: O[idx[t]] - D[idx[t]] for t in fbs}
    order = sorted(fbs, key=lambda t: -net[t])
    for rk, t in enumerate(order, 1):
        tm = teams.get(t, {})
        rows.append(dict(id=t, y=y, n=tm.get('name', t), c=tm.get('color') or '666666', a2=tm.get('alt') or '',
                         w=rec[t][0], l=rec[t][1], t=rec[t][2], ppg=round(pf[t][0] / pf[t][2], 1), papg=round(pf[t][1] / pf[t][2], 1),
                         o=round(float(O[idx[t]]), 1), d=round(float(-D[idx[t]]), 1), net=round(float(net[t]), 1),
                         rk=rk, of=len(fbs), e=round(elo[t]), ep=round(peak[t]), mu=round(float(mu), 1)))
    print(y, 'teams', len(fbs), 'games', len(G), 'mu', round(mu, 1), 'hfa', round(hfa, 1), file=sys.stderr)

# calibrate elo -> points
P = np.array(pairs)
slope = float((P[:, 0] @ P[:, 1]) / (P[:, 0] @ P[:, 0]))
sd = float(np.std(resid_all))
# all-time percentile of net
nets = sorted(r['net'] for r in rows)
for r in rows:
    r['pct'] = round(100 * np.searchsorted(nets, r['net'], side='right') / len(nets), 1)
import datetime as dt
ld = dt.date.fromisoformat(lastd)
meta = dict(hfa=round(sum(hfas)/len(hfas),1), thru=f'Data runs through games of {ld:%B} {ld.day}, {ld.year}; 2026 ratings will move with conference title games and the playoff.', eloPts=round(slope, 4), sd=round(sd, 2), hfaElo=HFA_ELO, years=[min(YEARS), max(YEARS)])
json.dump(dict(meta=meta, rows=rows), open(out, 'w'), separators=(',', ':'))
ids = set(hist) | {e[2] for v in hist.values() for e in v if len(e) > 2}
tm = {i: [teams.get(i, {}).get('name', i), teams.get(i, {}).get('color') or '666666', teams.get(i, {}).get('alt') or ''] for i in ids}
json.dump(dict(d0=str(D0), teams=tm, fbs=sorted(hist), h=hist), open(os.path.join(os.path.dirname(out) or '.', 'elo.json'), 'w'), separators=(',', ':'))
print('slope pts/elo', slope, 'resid sd', sd, 'rows', len(rows), file=sys.stderr)
