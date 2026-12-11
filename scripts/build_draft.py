"""Build draft.json from nflverse draft_picks.csv (1980-2026) + ratings.json + history.json, plus (optional arguments)
CollegeFootballData's 1967-1979 picks (rounds 1-7; fetch_draft_cfbd.py) and the Pro Football Hall of Fame list (build_hof.py):
Usage: python -I build_draft.py [cfbd_draft_dir] [hof.json]
Pro Bowls, All-Pros and Approximate Value come from nflverse and so count only picks from 1980 on.
- School totals & era splits (1980-2026, 1980s, 1990s, 2000s, 2010s, 2020s)
- Draft U by position group (QB, RB, WR, TE, OL, DL, LB, DB)
- Wins per Draft Pick / Talent Overachievers & Underachievers
- Most NFL 1st-Rounders & Pro Bowlers on the Field in One Game (top star-studded CFB games)
"""
import csv, json, os, re, sys, glob, unicodedata
from collections import defaultdict

def strip_acc(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = r'C:\Users\zachc\.gemini\antigravity\brain\4efe812c-962f-4f23-8ec6-d2c2b1b06413\scratch\draft_picks.csv'

# Explicit PFR college -> ratings.json team name mapping
ALIASES = {
    'miami (fl)': 'Miami',
    'miami': 'Miami',
    'miami (oh)': 'Miami (OH)',
    'mississippi': 'Ole Miss',
    'ole miss': 'Ole Miss',
    'mississippi st.': 'Mississippi State',
    'lsu': 'LSU',
    'louisiana st.': 'LSU',
    'usc': 'USC',
    'southern california': 'USC',
    'ucla': 'UCLA',
    'tcu': 'TCU',
    'texas christian': 'TCU',
    'smu': 'SMU',
    'southern methodist': 'SMU',
    'byu': 'BYU',
    'brigham young': 'BYU',
    'ucf': 'UCF',
    'central florida': 'UCF',
    'unlv': 'UNLV',
    'nevada-las vegas': 'UNLV',
    'utep': 'UTEP',
    'texas-el paso': 'UTEP',
    'utsa': 'UTSA',
    'texas-san antonio': 'UTSA',
    'uab': 'UAB',
    'alabama-birmingham': 'UAB',
    'usf': 'South Florida',
    'south florida': 'South Florida',
    'north carolina st.': 'NC State',
    'n.c. state': 'NC State',
    'nc state': 'NC State',
    'boston col.': 'Boston College',
    'pitt': 'Pittsburgh',
    'pittsburgh': 'Pittsburgh',
    'hawaii': "Hawai'i",
    'san jose st.': 'San José State',
    'louisiana-lafayette': 'Louisiana',
    'louisiana': 'Louisiana',
    'la-lafayette': 'Louisiana',
    'louisiana-monroe': 'UL Monroe',
    'la-monroe': 'UL Monroe',
    'n.e. louisiana': 'UL Monroe',
    'southern miss': 'Southern Miss',
    'southern mississippi': 'Southern Miss',
    'appalachian st.': 'App State',
    'central michigan': 'Central Michigan',
    'eastern michigan': 'Eastern Michigan',
    'western michigan': 'Western Michigan',
    'northern illinois': 'Northern Illinois',
    'middle tennessee st.': 'Middle Tennessee',
    'middle tenn. st.': 'Middle Tennessee',
    'middle tennessee': 'Middle Tennessee',
    'san jose st.': 'San José State',
    'sjsu': 'San José State',
    'cal state-fullerton': 'Cal State Fullerton',
    'pacific': 'Pacific',
    'utah state': 'Utah State',
    'florida atlantic': 'Florida Atlantic',
    'florida international': 'Florida International',
    'fiu': 'Florida International',
    'georgia southern': 'Georgia Southern',
    'georgia st.': 'Georgia State',
    'coastal carolina': 'Coastal Carolina',
    'old dominion': 'Old Dominion',
    'massachusetts': 'Massachusetts',
    'umass': 'Massachusetts',
    'connecticut': 'UConn',
    'uconn': 'UConn',
    'texas st.': 'Texas State',
    'sam houston st.': 'Sam Houston',
    'james madison': 'James Madison',
    'jacksonville st.': 'Jacksonville State',
    'kennesaw st.': 'Kennesaw State',
    'charlotte': 'Charlotte',
    'unc charlotte': 'Charlotte',
    'western kentucky': 'Western Kentucky',
    'west virginia': 'West Virginia',
    'virginia tech': 'Virginia Tech',
    'georgia tech': 'Georgia Tech',
    'texas tech': 'Texas Tech',
    'louisiana tech': 'Louisiana Tech',
    'texas a&m': 'Texas A&M',
    'new mexico st.': 'New Mexico State',
    'cal': 'California',
    'california': 'California',
    'penn st.': 'Penn State',
    'ohio st.': 'Ohio State',
    'florida st.': 'Florida State',
    'michigan st.': 'Michigan State',
    'oklahoma st.': 'Oklahoma State',
    'kansas st.': 'Kansas State',
    'iowa st.': 'Iowa State',
    'oregon st.': 'Oregon State',
    'washington st.': 'Washington State',
    'arizona st.': 'Arizona State',
    'colorado st.': 'Colorado State',
    'fresno st.': 'Fresno State',
    'boise st.': 'Boise State',
    'san diego st.': 'San Diego State',
    'utah st.': 'Utah State',
    'arkansas st.': 'Arkansas State',
    'ball st.': 'Ball State',
    'kent st.': 'Kent State',
    'bowling green': 'Bowling Green',
    'troy': 'Troy',
    'troy st.': 'Troy',
    'south alabama': 'South Alabama',
    'east carolina': 'East Carolina',
    'wake forest': 'Wake Forest',
    'north texas': 'North Texas',
    'memphis': 'Memphis',
    'memphis st.': 'Memphis',
    'tulsa': 'Tulsa',
    'tulane': 'Tulane',
    'rice': 'Rice',
    'army': 'Army',
    'navy': 'Navy',
    'air force': 'Air Force',
    'notre dame': 'Notre Dame',
    'liberty': 'Liberty',
    'buffalo': 'Buffalo',
    'akron': 'Akron',
    'toledo': 'Toledo',
    'ohio': 'Ohio',
    'temple': 'Temple',
    'marshall': 'Marshall',
    'nevada': 'Nevada',
    'wyoming': 'Wyoming',
    'new mexico': 'New Mexico',
    'idaho': 'Idaho',
    'northwestern': 'Northwestern',
}

NFLT = {'ARI': 'Arizona', 'ATL': 'Atlanta', 'BAL': 'Baltimore', 'BUF': 'Buffalo', 'CAR': 'Carolina', 'CHI': 'Chicago', 'CIN': 'Cincinnati',
        'CLE': 'Cleveland', 'DAL': 'Dallas', 'DEN': 'Denver', 'DET': 'Detroit', 'GNB': 'Green Bay', 'HOU': 'Houston', 'IND': 'Indianapolis',
        'JAX': 'Jacksonville', 'KAN': 'Kansas City', 'LAC': 'Los Angeles Chargers', 'LAR': 'Los Angeles Rams', 'LVR': 'Las Vegas', 'MIA': 'Miami',
        'MIN': 'Minnesota', 'NOR': 'New Orleans', 'NWE': 'New England', 'NYG': 'New York Giants', 'NYJ': 'New York Jets', 'OAK': 'Oakland',
        'PHI': 'Philadelphia', 'PHO': 'Phoenix', 'PIT': 'Pittsburgh', 'RAI': 'Los Angeles Raiders', 'RAM': 'Los Angeles Rams', 'SDG': 'San Diego',
        'SEA': 'Seattle', 'SFO': 'San Francisco', 'STL': 'St. Louis', 'TAM': 'Tampa Bay', 'TEN': 'Tennessee', 'WAS': 'Washington'}
def pos_group(cat, pos):
    c = (cat or '').upper().strip()
    p = (pos or '').upper().strip()
    if c in ('QB', 'RB', 'WR', 'TE', 'OL', 'DL', 'LB', 'DB'):
        return c
    if p == 'QB': return 'QB'
    if p in ('RB', 'FB', 'HB'): return 'RB'
    if p in ('WR', 'SE', 'FL'): return 'WR'
    if p == 'TE': return 'TE'
    if p in ('OT', 'OG', 'C', 'G', 'T', 'OL'): return 'OL'
    if p in ('DE', 'DT', 'NT', 'DL', 'EDGE'): return 'DL'
    if p in ('LB', 'ILB', 'OLB', 'MLB'): return 'LB'
    if p in ('CB', 'S', 'FS', 'SS', 'DB', 'SAF'): return 'DB'
    LONG = {'QUARTERBACK': 'QB', 'RUNNING BACK': 'RB', 'FULLBACK': 'RB', 'WIDE RECEIVER': 'WR', 'TIGHT END': 'TE', 'OFFENSIVE TACKLE': 'OL',
            'OFFENSIVE GUARD': 'OL', 'CENTER': 'OL', 'DEFENSIVE END': 'DL', 'DEFENSIVE TACKLE': 'DL', 'LINEBACKER': 'LB',
            'DEFENSIVE BACK': 'DB', 'CORNERBACK': 'DB', 'SAFETY': 'DB'}
    if p in LONG: return LONG[p]
    return 'ST'

def main():
    rt = json.load(open(os.path.join(BASE, 'ratings.json'), encoding='utf-8'))
    hi = json.load(open(os.path.join(BASE, 'history.json'), encoding='utf-8'))

    name_to_id = {}
    id_to_name = {}
    r_map = {}
    fbs_wins = defaultdict(lambda: [0, 0, 0, 0])  # w, l, t, seasons (1980-2025)
    for r in rt['rows']:
        id_to_name[r['id']] = r['n']
        name_to_id[r['n'].lower()] = r['id']
        name_to_id[strip_acc(r['n']).lower()] = r['id']
        r_map[(r['id'], r['y'])] = r
        if 1980 <= r['y'] <= 2025:
            fbs_wins[r['id']][0] += r['w']
            fbs_wins[r['id']][1] += r['l']
            fbs_wins[r['id']][2] += (r.get('t') or 0)
            fbs_wins[r['id']][3] += 1

    def resolve_college(col):
        c = (col or '').strip()
        if not c:
            return None
        cl = c.lower()
        if cl == 'san jose st.':
            return '23'
        if cl in ALIASES:
            nm = strip_acc(ALIASES[cl]).lower()
            if nm in name_to_id:
                return name_to_id[nm]
        if cl in name_to_id:
            return name_to_id[cl]
        # Replace trailing " St." with " State"
        if cl.endswith(' st.'):
            alt = cl[:-4] + ' state'
            if alt in name_to_id:
                return name_to_id[alt]
        return None

    # Parse CSV
    # Per-school-per-era aggregates: era keys 'all', '1980', '1990', '2000', '2010', '2020'
    def new_agg():
        return {
            'p': 0, 'r1': 0, 't10': 0, 'n1': 0,
            'pb': 0, 'pbs': 0, 'ap': 0, 'hof': 0, 'av': 0,
            'pos': defaultdict(lambda: [0, 0, 0, 0])  # [picks, r1, probowlers, av]
        }

    ERAS = ['all', '1970', '1980', '1990', '2000', '2010', '2020']
    cfbd_dir = sys.argv[1] if len(sys.argv) > 1 else None
    hof_p = sys.argv[2] if len(sys.argv) > 2 else None
    HOF = json.load(open(hof_p, encoding='utf-8')) if hof_p else []
    def nkey(nm): return re.sub(r'[^a-z]', '', strip_acc(re.sub(r'\b(jr|sr|ii|iii|iv)\.?$', '', nm.lower())))
    hof_keys = {nkey(h[0]) for h in HOF if h[3] == 'P'}
    drafted = {}  # name key -> (year, round, pick, team id, NFL team)
    school_agg = {ek: defaultdict(new_agg) for ek in ERAS}
    # For game-talent cross-reference: draft_by_team_yr[(tid, draft_yr)] = list of players
    draft_by_ty = defaultdict(list)
    unmatched = defaultdict(int)
    matched_cnt = 0
    total_cnt = 0

    def add(tid, yr, rd, pk, pb, ap, hof, av, pg):
        dec = '1970' if yr < 1980 else str((yr // 10) * 10)
        for ek in ('all', dec):
            a = school_agg[ek][tid]
            a['p'] += 1
            if rd == 1: a['r1'] += 1
            if pk <= 10: a['t10'] += 1
            if pk == 1: a['n1'] += 1
            if pb >= 1: a['pb'] += 1
            a['pbs'] += pb
            if ap >= 1: a['ap'] += 1
            if hof: a['hof'] += 1
            a['av'] += max(0, av)
            if pg != 'ST':
                ps = a['pos'][pg]
                ps[0] += 1
                if rd == 1: ps[1] += 1
                if pb >= 1: ps[2] += 1
                ps[3] += max(0, av)
    early = 0
    if cfbd_dir:
        for fp in sorted(glob.glob(os.path.join(cfbd_dir, 'draft_*.json'))):
            for p in json.load(open(fp, encoding='utf-8')):
                yr = p['year']
                if yr >= 1980: continue
                total_cnt += 1
                tid = str(p.get('collegeId') or '')
                if tid not in id_to_name: tid = resolve_college(p.get('collegeTeam', ''))
                k = nkey(p.get('name') or '')
                if k and k not in drafted: drafted[k] = (yr, p['round'], p['overall'], tid or '', p.get('nflTeam') or '')
                if not tid:
                    unmatched[p.get('collegeTeam', '')] += 1
                    continue
                matched_cnt += 1; early += 1
                add(tid, yr, p['round'], p['overall'], 0, 0, k in hof_keys, 0, pos_group('', (p.get('position') or '').upper()))
        print(f"1967-1979 picks from CollegeFootballData matched: {early:,}")

    with open(CSV_PATH, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            total_cnt += 1
            yr = int(row['season'])
            rd = int(row['round']) if row['round'].isdigit() else 99
            pk = int(row['pick']) if row['pick'].isdigit() else 999
            pb = int(row['probowls']) if row['probowls'].isdigit() else 0
            ap = int(row['allpro']) if row['allpro'].isdigit() else 0
            hof = str(row['hof']).upper() == 'TRUE'
            av = int(float(row['w_av'])) if row['w_av'] not in ('', 'NA', None) else 0
            pg = pos_group(row.get('category'), row.get('position'))
            nm = row.get('pfr_player_name', '').strip()
            tid = resolve_college(row.get('college', ''))
            k = nkey(nm)
            if k and k not in drafted: drafted[k] = (yr, rd, pk, tid or '', NFLT.get(row.get('team'), row.get('team') or ''))
            if not tid:
                unmatched[row.get('college', '')] += 1
                continue
            matched_cnt += 1
            add(tid, yr, rd, pk, pb, ap, hof, av, pg)

            draft_by_ty[(tid, yr)].append((nm, rd, pk, pb, ap, hof, pg, av))

    print(f"Draft picks matched to FBS IDs: {matched_cnt:,} / {total_cnt:,} ({matched_cnt/total_cnt*100:.1f}%)")
    print("Top unmatched colleges (mostly FCS/D2):", sorted(unmatched.items(), key=lambda x: -x[1])[:12])

    # Serialize schools per era
    POS_LIST = ['QB', 'RB', 'WR', 'TE', 'OL', 'DL', 'LB', 'DB']
    eras_out = {}
    for ek in ERAS:
        rows = []
        for tid, a in school_agg[ek].items():
            if a['p'] < (5 if ek == 'all' else 1):
                continue
            pos_d = {}
            for pg in POS_LIST:
                if pg in a['pos']:
                    pos_d[pg] = a['pos'][pg]
            rows.append({
                'id': tid, 'n': id_to_name.get(tid, tid),
                'p': a['p'], 'r1': a['r1'], 't10': a['t10'], 'n1': a['n1'],
                'pb': a['pb'], 'pbs': a['pbs'], 'ap': a['ap'], 'hof': a['hof'],
                'av': a['av'], 'pos': pos_d
            })
        rows.sort(key=lambda x: (-x['r1'], -x['p']))
        eras_out[ek] = rows

    # Wins per Draft Pick & Wins Over Talent (1980-2025, min 20 FBS seasons)
    wpt_raw = []
    for tid, (w, l, t, seas) in fbs_wins.items():
        if seas < 20:
            continue
        # 1980 on only, to match the seasons counted
        A = [school_agg[d][tid] for d in ('1980', '1990', '2000', '2010', '2020') if tid in school_agg[d]]
        picks = sum(x['p'] for x in A); r1 = sum(x['r1'] for x in A); pb = sum(x['pb'] for x in A)
        # Normalize to wins per season and picks per season
        wps = (w + 0.5*t) / seas
        pps = picks / seas
        wpt_raw.append({
            'id': tid, 'n': id_to_name.get(tid, tid),
            's': seas, 'w': w, 'l': l, 't': t,
            'p': picks, 'r1': r1, 'pb': pb,
            'wps': wps, 'pps': pps,
            'wpp': round(w / max(1, picks), 2) if picks >= 5 else None
        })
    # Simple OLS: expected_wps = alpha + beta * pps
    mx = sum(x['pps'] for x in wpt_raw) / len(wpt_raw)
    my = sum(x['wps'] for x in wpt_raw) / len(wpt_raw)
    cov = sum((x['pps'] - mx) * (x['wps'] - my) for x in wpt_raw)
    var = sum((x['pps'] - mx) ** 2 for x in wpt_raw) or 1.0
    beta = cov / var
    alpha = my - beta * mx
    for x in wpt_raw:
        exp_wps = alpha + beta * x['pps']
        x['ewps'] = round(exp_wps, 2)
        x['wps'] = round(x['wps'], 2)
        x['pps'] = round(x['pps'], 2)
        x['over'] = round(x['wps'] - exp_wps, 2)  # wins/season over draft talent expectation
        x['ovtot'] = round((x['wps'] - exp_wps) * x['s'], 1)
    wpt_raw.sort(key=lambda x: -x['over'])

    # Star-studded games: Most future NFL 1st-rounders & Pro Bowlers on the field in one game!
    # Active college players for team T in fall season S are drafted in April of S+1, S+2, S+3, S+4
    # (covering seniors, juniors/early-entrants, sophomores, and freshmen on that roster).
    roster_cache = {}
    def team_roster_draft(tid, season):
        key = (tid, season)
        if key in roster_cache:
            return roster_cache[key]
        pl = []
        for dy in (season + 1, season + 2, season + 3, season + 4):
            if dy <= 2026:
                pl.extend(draft_by_ty.get((tid, dy), []))
        r1 = [p for p in pl if p[1] == 1]
        pb = [p for p in pl if p[3] >= 1]
        hof = [p for p in pl if p[5]]
        roster_cache[key] = (len(pl), r1, pb, hof)
        return roster_cache[key]

    game_candidates = []
    for g in hi['games']:
        y, d, h, a, hs, as_, neu, post, vid = g[:9]
        if hs is None or as_ is None or y < 1979 or y > 2023:
            continue
        if (h, y) not in r_map or (a, y) not in r_map:
            continue
        hp, hr1, hpb, hhof = team_roster_draft(h, y)
        ap, ar1, apb, ahof = team_roster_draft(a, y)
        tot_r1 = len(hr1) + len(ar1)
        tot_pb = len(hpb) + len(apb)
        tot_p = hp + ap
        if tot_r1 < 12 and tot_pb < 12 and tot_p < 42:
            continue
        note = g[11] if len(g) > 11 and g[11] else ''
        hrk = g[14] if len(g) > 14 and g[14] else 0
        ark = g[15] if len(g) > 15 and g[15] else 0
        game_candidates.append({
            'y': y, 'h': h, 'hn': id_to_name.get(h, h), 'hrk': hrk,
            'a': a, 'an': id_to_name.get(a, a), 'ark': ark,
            'hs': hs, 'as': as_, 'n': 1 if neu else 0, 'po': 1 if post else 0, 'nt': note,
            'r1': tot_r1, 'hr1': len(hr1), 'ar1': len(ar1),
            'pb': tot_pb, 'hpb': len(hpb), 'apb': len(apb),
            'hof': len(hhof) + len(ahof),
            'p': tot_p, 'hp': hp, 'ap': ap,
            # Top notable names (sort by HOF, probowls, round 1 pick)
            'hstars': [p[0] + ('★' if p[5] else f' ({p[3]}PB)' if p[3] >= 2 else '') for p in sorted(set(hr1 + hpb), key=lambda x: (-int(x[5]), -x[3], x[1], x[2]))[:8]],
            'astars': [p[0] + ('★' if p[5] else f' ({p[3]}PB)' if p[3] >= 2 else '') for p in sorted(set(ar1 + apb), key=lambda x: (-int(x[5]), -x[3], x[1], x[2]))[:8]],
        })

    # Keep union of top 50 by r1, top 50 by pb, top 50 by total picks
    top_ids = set()
    selected_games = []
    for key_fn in (lambda x: (-x['r1'], -x['pb'], -x['p']),
                   lambda x: (-x['pb'], -x['r1'], -x['p']),
                   lambda x: (-x['p'], -x['r1'], -x['pb'])):
        for gm in sorted(game_candidates, key=key_fn)[:55]:
            gid = (gm['y'], gm['h'], gm['a'], gm['hs'], gm['as'])
            if gid not in top_ids:
                top_ids.add(gid)
                selected_games.append(gm)
    selected_games.sort(key=lambda x: (-x['r1'], -x['pb'], -x['p']))

    out = {
        'meta': {'from': 1967 if early else 1980, 'to': 2026, 'total': matched_cnt, 'early': early, 'pbFrom': 1980, 'alpha': round(alpha, 3), 'beta': round(beta, 3)},
        # Hall of Famers: [name, class, position, role P/C/X, team id or '', college as listed, [draft year, round, overall pick, NFL team] or 0]
        'hof': [h[:6] + [list(drafted[nkey(h[0])][:3]) + [drafted[nkey(h[0])][4]] if nkey(h[0]) in drafted and h[1] > drafted[nkey(h[0])][0] and (not h[4] or not drafted[nkey(h[0])][3] or drafted[nkey(h[0])][3] == h[4]) else 0] for h in HOF],
        'eras': eras_out,
        'wpt': wpt_raw,
        'games': selected_games,
    }
    out_path = os.path.join(BASE, 'draft.json')
    json.dump(out, open(out_path, 'w', encoding='utf-8'), separators=(',', ':'))
    print(f"Wrote {out_path} ({os.path.getsize(out_path):,} bytes)")
    print(f"Top 8 Schools by 1st-Rounders ({out['meta']['from']}-2026):", [(x['n'], x['r1'], x['p'], x['pb']) for x in eras_out['all'][:8]])
    print("Top 8 Games by Combined Future 1st-Rounders:")
    for gm in selected_games[:8]:
        print(f"  {gm['y']} {gm['hn']} {gm['hs']}-{gm['as']} {gm['an']}: {gm['r1']} 1st-rd ({gm['hr1']}+{gm['ar1']}), {gm['pb']} Pro Bowlers, {gm['p']} total picks")
    print("Top 5 Games by Combined Future Pro Bowlers:")
    for gm in sorted(selected_games, key=lambda x: -x['pb'])[:5]:
        print(f"  {gm['y']} {gm['hn']} {gm['hs']}-{gm['as']} {gm['an']}: {gm['pb']} Pro Bowlers ({gm['hpb']}+{gm['apb']}), {gm['r1']} 1st-rd")

if __name__ == '__main__':
    main()
