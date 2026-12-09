"""Build stadiums.json: true home-field advantage (vs Elo expectation), toughest stadiums
for ranked visitors, altitude & travel edge, and attendance leaders from history.json +
gprob.json + ratings.json + teamloc.json.
"""
import json, math, os
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Accurate stadium/campus elevations (feet above sea level) for high-altitude & notable FBS venues
ELEVATIONS = {
    '2751': ('War Memorial Stadium', 7220),       # Wyoming
    '2005': ('Falcon Stadium', 6621),             # Air Force
    '38':   ('Folsom Field', 5360),               # Colorado
    '167':  ('University Stadium', 5100),         # New Mexico
    '36':   ('Canvas Stadium', 5003),             # Colorado State
    '328':  ('Maverik Stadium', 4775),            # Utah State
    '254':  ('Rice-Eccles Stadium', 4650),        # Utah
    '252':  ('LaVell Edwards Stadium', 4630),     # BYU
    '2440': ('Mackay Stadium', 4610),             # Nevada
    '2638': ('Sun Bowl', 3900),                   # UTEP
    '166':  ('Aggie Memorial Stadium', 3898),     # New Mexico State
    '2641': ('Jones AT&T Stadium', 3202),         # Texas Tech
    '2026': ('Kidd Brewer Stadium', 3333),        # Appalachian State
    '68':   ('Albertsons Stadium', 2704),         # Boise State
    '265':  ('Martin Stadium', 2536),             # Washington State
    '12':   ('Arizona Stadium', 2430),            # Arizona
    '259':  ('Lane Stadium', 2057),               # Virginia Tech
    '2439': ('Allegiant Stadium', 2001),          # UNLV
    '277':  ('Milan Puskar Stadium', 1050),       # West Virginia
    '213':  ('Beaver Stadium', 1155),             # Penn State
    '59':   ('Bobby Dodd Stadium', 950),          # Georgia Tech
    '228':  ('Memorial Stadium (Death Valley)', 825), # Clemson
    '99':   ('Tiger Stadium (Death Valley)', 43), # LSU
    '333':  ('Bryant-Denny Stadium', 223),        # Alabama
    '61':   ('Sanford Stadium', 650),             # Georgia
    '130':  ('Michigan Stadium', 845),            # Michigan
    '194':  ('Ohio Stadium', 738),                # Ohio State
    '2633': ('Neyland Stadium', 850),             # Tennessee
    '2483': ('Autzen Stadium', 426),              # Oregon
    '264':  ('Husky Stadium', 30),                # Washington
    '245':  ('Kyle Field', 345),                  # Texas A&M
    '251':  ('DKR-Texas Memorial Stadium', 530),  # Texas
    '201':  ('Gaylord Family Oklahoma Memorial Stadium', 1170), # Oklahoma
    '158':  ('Memorial Stadium', 1176),           # Nebraska
    '57':   ('Ben Hill Griffin Stadium (The Swamp)', 180), # Florida
    '2':    ('Jordan-Hare Stadium', 705),         # Auburn
    '2294': ('Kinnick Stadium', 670),             # Iowa
    '275':  ('Camp Randall Stadium', 875),        # Wisconsin
    '87':   ('Notre Dame Stadium', 735),          # Notre Dame
    '2579': ('Williams-Brice Stadium', 195),      # South Carolina
}

def haversine(lat1, lon1, lat2, lon2):
    R = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(min(1.0, math.sqrt(a)))

def main():
    hi = json.load(open(os.path.join(BASE, 'history.json'), encoding='utf-8'))
    gp = json.load(open(os.path.join(BASE, 'gprob.json'), encoding='utf-8'))
    rt = json.load(open(os.path.join(BASE, 'ratings.json'), encoding='utf-8'))
    loc = json.load(open(os.path.join(BASE, 'teamloc.json'), encoding='utf-8'))
    va = json.load(open(os.path.join(BASE, 'venuealias.json'), encoding='utf-8')) if os.path.exists(os.path.join(BASE, 'venuealias.json')) else {}

    # Build team-season rating lookup (net rating, elo, name)
    r_map = {}
    team_names = {}
    fbs_by_yr = defaultdict(set)
    for r in rt['rows']:
        r_map[(r['id'], r['y'])] = r
        team_names[r['id']] = r['n']
        fbs_by_yr[r['y']].add(r['id'])

    # Map venue alias
    def canon_v(vid):
        if vid is None or vid < 0:
            return -1
        s = str(vid)
        return va.get(s, vid)

    # Identify each team's primary home stadium (most recent / most frequent since 2000)
    home_venue_counts = defaultdict(lambda: defaultdict(int))
    for g in hi['games']:
        y, d, h, a, hs, as_, neu, post, vid = g[:9]
        if neu or post or vid is None or vid < 0:
            continue
        if y >= 2000:
            home_venue_counts[h][canon_v(vid)] += 1

    primary_venue = {}
    for tid, vc in home_venue_counts.items():
        best_v = max(vc.items(), key=lambda x: x[1])[0]
        vinfo = hi['venues'][best_v]
        primary_venue[tid] = vinfo[0] if vinfo else ''

    # Collect per-team home vs away performance vs rating expectation across eras
    # Eras: all (1936-2026), modern (1990-2026), recent (2010-2026)
    ERAS = [('1936', 1936), ('1990', 1990), ('2010', 2010)]

    # Per team per era stats
    stats = {ek: defaultdict(lambda: {
        'hg': 0, 'hw': 0, 'hl': 0, 'ht': 0,
        'h_act_m': 0.0, 'h_exp_m': 0.0, 'h_elo_w': 0.0, 'h_elo_e': 0.0, 'h_elo_n': 0,
        'ag': 0, 'aw': 0, 'al': 0, 'at': 0,
        'a_act_m': 0.0, 'a_exp_m': 0.0,
        'rk_g': 0, 'rk_w': 0, 'rk_l': 0, 'rk_t': 0, 'rk_up': 0, 'rk_exp': 0.0,
        't10_g': 0, 't10_w': 0,
        'att_sum': 0, 'att_n': 0, 'att_max': 0, 'att_max_y': 0, 'att_max_opp': '',
    }) for ek, _ in ERAS}

    # Travel & altitude bucket stats (since 1990, FBS vs FBS non-neutral)
    travel_buckets = {
        '0-250':    {'g': 0, 'hw': 0, 'hm': 0.0, 'em': 0.0},
        '250-750':  {'g': 0, 'hw': 0, 'hm': 0.0, 'em': 0.0},
        '750-1500': {'g': 0, 'hw': 0, 'hm': 0.0, 'em': 0.0},
        '1500+':    {'g': 0, 'hw': 0, 'hm': 0.0, 'em': 0.0},
    }
    alt_stats = defaultdict(lambda: {'g': 0, 'hw': 0, 'hm': 0.0, 'em': 0.0, 'vis_low_g': 0, 'vis_low_hw': 0, 'vis_low_over': 0.0})

    # Top single-game crowds
    top_crowds = []

    games = hi['games']
    probs = gp if isinstance(gp, list) else gp.get('p', [])

    for idx, g in enumerate(games):
        y, d, h, a, hs, as_, neu, post, vid = g[:9]
        att = g[10] if len(g) > 10 and g[10] else 0
        hrk = g[14] if len(g) > 14 and g[14] else 0
        ark = g[15] if len(g) > 15 and g[15] else 0
        if hs is None or as_ is None:
            continue
        if y < 1936:
            continue

        # Record huge crowds (all sites)
        if att >= 100000:
            vinfo = hi['venues'][canon_v(vid)] if vid is not None and vid >= 0 and canon_v(vid) < len(hi['venues']) else None
            top_crowds.append({
                'y': y, 'h': h, 'a': a, 'hs': hs, 'as': as_, 'att': att,
                'v': vinfo[0] if vinfo else '', 'city': f"{vinfo[1]}, {vinfo[2]}" if vinfo and vinfo[1] else '',
                'n': 1 if neu else 0
            })

        if neu or post:
            continue
        # Only count games between two FBS (rated) teams for true HFA
        rh = r_map.get((h, y))
        ra = r_map.get((a, y))
        if not rh or not ra:
            continue

        # Neutral-field expected margin from season-adjusted net ratings (h minus a)
        exp_neutral = rh['net'] - ra['net']
        act_margin = hs - as_
        # Elo probability from gprob.json (which ALREADY includes 50 Elo HFA for home!)
        p_home = probs[idx] / 100.0 if idx < len(probs) and probs[idx] is not None else None

        res_h = 1.0 if hs > as_ else (0.5 if hs == as_ else 0.0)
        res_a = 1.0 - res_h

        for ek, y0 in ERAS:
            if y < y0:
                continue
            sh = stats[ek][h]
            sa = stats[ek][a]
            sh['hg'] += 1
            if hs > as_: sh['hw'] += 1
            elif hs < as_: sh['hl'] += 1
            else: sh['ht'] += 1
            sh['h_act_m'] += act_margin
            sh['h_exp_m'] += exp_neutral
            if p_home is not None:
                sh['h_elo_w'] += res_h
                sh['h_elo_e'] += p_home
                sh['h_elo_n'] += 1

            sa['ag'] += 1
            if as_ > hs: sa['aw'] += 1
            elif as_ < hs: sa['al'] += 1
            else: sa['at'] += 1
            sa['a_act_m'] += (-act_margin)
            sa['a_exp_m'] += (-exp_neutral)

            # Ranked visitor stats (AP ranked visitor at kickoff)
            if ark and ark > 0:
                sh['rk_g'] += 1
                if hs > as_:
                    sh['rk_w'] += 1
                    if not hrk or hrk > ark:
                        sh['rk_up'] += 1
                elif hs < as_:
                    sh['rk_l'] += 1
                else:
                    sh['rk_t'] += 1
                if p_home is not None:
                    sh['rk_exp'] += p_home
                if ark <= 10:
                    sh['t10_g'] += 1
                    if hs > as_:
                        sh['t10_w'] += 1

            if att and att >= 5000:
                sh['att_sum'] += att
                sh['att_n'] += 1
                if att > sh['att_max']:
                    sh['att_max'] = att
                    sh['att_max_y'] = y
                    sh['att_max_opp'] = team_names.get(a, a)

        # Travel distance & altitude since 1990
        if y >= 1990 and h in loc and a in loc:
            dist = haversine(loc[h][0], loc[h][1], loc[a][0], loc[a][1])
            bk = '0-250' if dist < 250 else '250-750' if dist < 750 else '750-1500' if dist < 1500 else '1500+'
            b = travel_buckets[bk]
            b['g'] += 1
            b['hw'] += res_h
            b['hm'] += act_margin
            b['em'] += exp_neutral

            if h in ELEVATIONS and ELEVATIONS[h][1] >= 2400:
                al = alt_stats[h]
                al['g'] += 1
                al['hw'] += res_h
                al['hm'] += act_margin
                al['em'] += exp_neutral
                vis_elev = ELEVATIONS.get(a, ('', 600))[1]
                if vis_elev < 1500:
                    al['vis_low_g'] += 1
                    al['vis_low_hw'] += res_h
                    al['vis_low_over'] += (act_margin - exp_neutral)

    # Assemble compact output
    # Current FBS teams (present in 2024-2026)
    cur_fbs = set()
    for y in (2024, 2025, 2026):
        cur_fbs |= fbs_by_yr[y]

    era_out = {}
    for ek, y0 in ERAS:
        rows = []
        min_g = 25 if ek == '2010' else (60 if ek == '1990' else 100)
        for tid, s in stats[ek].items():
            if tid not in cur_fbs and s['hg'] < min_g:
                continue
            if s['hg'] < min_g or s['ag'] < 15:
                continue
            # True HFA in points:
            # Home performance over neutral expectation = (h_act_m - h_exp_m) / hg
            # Away performance over neutral expectation = (a_act_m - a_exp_m) / ag (usually negative, around -3.5)
            # True single-game HFA = (home_over - away_over) / 2, and raw home_over
            home_over = (s['h_act_m'] - s['h_exp_m']) / s['hg']
            away_over = (s['a_act_m'] - s['a_exp_m']) / s['ag']
            true_hfa = (home_over - away_over) / 2.0
            elo_over = s['h_elo_w'] - s['h_elo_e']  # wins over Elo expectation (which already assumes avg 50 Elo HFA!)
            elo_over_pg = (elo_over / s['h_elo_n'] * 100) if s['h_elo_n'] else 0.0  # win% pts above average HFA
            stad_name = ELEVATIONS[tid][0] if tid in ELEVATIONS else primary_venue.get(tid, '')
            elev = ELEVATIONS[tid][1] if tid in ELEVATIONS else None
            rows.append({
                'id': tid,
                'n': team_names.get(tid, hi['teams'].get(tid, [tid])[0]),
                'st': stad_name,
                'el': elev,
                'hg': s['hg'], 'hw': s['hw'], 'hl': s['hl'], 'ht': s['ht'],
                'hfa': round(true_hfa, 2),
                'ho': round(home_over, 2),
                'eov': round(elo_over, 1),
                'epg': round(elo_over_pg, 1),
                'rkg': s['rk_g'], 'rkw': s['rk_w'], 'rkl': s['rk_l'], 'rkt': s['rk_t'],
                'rkup': s['rk_up'],
                'rkov': round(s['rk_w'] + 0.5*s['rk_t'] - s['rk_exp'], 1) if s['rk_g'] else 0.0,
                't10g': s['t10_g'], 't10w': s['t10_w'],
                'att': round(s['att_sum'] / s['att_n']) if s['att_n'] else 0,
                'attn': s['att_n'],
                'attm': s['att_max'],
                'attmy': s['att_max_y'],
                'attmo': s['att_max_opp'],
            })
        era_out[ek] = rows

    # Travel summary
    travel_out = []
    for k, label in [('0-250', 'Under 250 mi (regional)'), ('250-750', '250–750 mi'), ('750-1500', '750–1,500 mi'), ('1500+', '1,500+ mi (cross-country)')]:
        b = travel_buckets[k]
        g = max(1, b['g'])
        travel_out.append({
            'k': k, 'l': label, 'g': b['g'],
            'wp': round(b['hw'] / g * 100, 1),
            'hfa': round((b['hm'] - b['em']) / g, 2),
        })

    # Altitude summary (venues >= 2400 ft)
    alt_out = []
    for tid, al in alt_stats.items():
        if al['g'] < 25:
            continue
        st_name, elev = ELEVATIONS[tid]
        alt_out.append({
            'id': tid, 'n': team_names.get(tid, tid), 'st': st_name, 'el': elev,
            'g': al['g'],
            'wp': round(al['hw'] / al['g'] * 100, 1),
            'hfa': round((al['hm'] - al['em']) / al['g'], 2),
            'lg': al['vis_low_g'],
            'lwp': round(al['vis_low_hw'] / max(1, al['vis_low_g']) * 100, 1),
            'lhfa': round(al['vis_low_over'] / max(1, al['vis_low_g']), 2),
        })
    alt_out.sort(key=lambda x: -x['el'])

    # Top 40 largest crowds
    top_crowds.sort(key=lambda x: -x['att'])
    # Deduplicate same stadium/year/matchup if any
    top_crowds_out = []
    for c in top_crowds[:50]:
        top_crowds_out.append({
            'y': c['y'], 'h': c['h'], 'hn': team_names.get(c['h'], hi['teams'].get(c['h'], [c['h']])[0]),
            'a': c['a'], 'an': team_names.get(c['a'], hi['teams'].get(c['a'], [c['a']])[0]),
            'sc': f"{c['hs']}–{c['as']}", 'att': c['att'], 'v': c['v'], 'c': c['city'], 'n': c['n']
        })

    out = {
        'eras': era_out,
        'travel': travel_out,
        'altitude': alt_out,
        'crowds': top_crowds_out,
    }
    out_path = os.path.join(BASE, 'stadiums.json')
    json.dump(out, open(out_path, 'w', encoding='utf-8'), separators=(',', ':'))
    print(f"Wrote {out_path} ({os.path.getsize(out_path):,} bytes)")
    print("Top 8 True HFA (1990-2026):", [(x['n'], x['hfa'], f"{x['hw']}-{x['hl']}") for x in sorted(era_out['1990'], key=lambda x: -x['hfa'])[:8]])
    print("Travel buckets:", travel_out)
    print("Altitude top 5:", [(x['n'], x['el'], x['lhfa']) for x in alt_out[:5]])

if __name__ == '__main__':
    main()
