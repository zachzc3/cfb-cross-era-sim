"""Build coaching_trees.json:
1. Curated iconic CFB coaching trees (Saban, Bear Bryant, Hayden Fry, Bill Walsh, Urban Meyer,
   Bobby Bowden, Woody Hayes, Bo Schembechler, Hal Mumme/Air Raid, LaVell Edwards) enriched with
   career records, national titles, best Elo, and exact mentor-vs-disciple head-to-head records
   computed directly from coaches.json + history.json + ratings.json + titles.json.
2. 'Did the Coach Make the Program?' (Before / During / After): for every FBS coach tenure of
   4+ seasons, computes average program Elo & win% 5 years before arrival, during tenure, and
   5 years after departure.
"""
import json, os
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Curated CFB Coaching Trees (patriarch -> notable FBS head-coach disciples & their role under mentor)
TREES = [
    {
        'id': 'saban', 'name': 'Nick Saban', 'era': '1990–2023', 'tag': 'The Modern Dynasty Factory',
        'note': 'Former Saban assistants and analysts have won national titles, dominated the SEC, and faced him dozens of times on opposite sidelines.',
        'disciples': [
            ('Kirby Smart', 'DC at Alabama (2008–15), LSU/Dolphins'),
            ('Jimbo Fisher', 'OC at LSU (2000–04)'),
            ('Lane Kiffin', 'OC at Alabama (2014–16)'),
            ('Steve Sarkisian', 'OC at Alabama (2019–20)'),
            ('Mark Dantonio', 'DB coach at Michigan State (1995–99)'),
            ('Will Muschamp', 'DC at LSU (2001–04)'),
            ('Mario Cristobal', 'OL/AHC at Alabama (2013–16)'),
            ('Billy Napier', 'WR coach at Alabama (2013–16)'),
            ('Jeremy Pruitt', 'DC at Alabama (2016–17)'),
            ('Jim McElwain', 'OC at Alabama (2008–11)'),
            ('Mel Tucker', 'DB coach at Alabama (2015)'),
            ('Curt Cignetti', 'WR/Recruiting at Alabama (2007–10)'),
            ('Dan Lanning', 'GA at Alabama (2015) / Smart DC'),
            ('Mike Locksley', 'OC at Alabama (2018)'),
            ('Derek Dooley', 'TE/RC at LSU (2000–04)'),
            ('Bobby Williams', 'RB coach at Michigan State (1995–99)'),
            ('Bill O\'Brien', 'OC at Alabama (2021–22)'),
            ('Butch Jones', 'Analyst at Alabama (2018–20)'),
            ('Charles Huff', 'RB coach at Alabama (2019–20)'),
            ('Major Applewhite', 'OC at Alabama (2007)'),
        ]
    },
    {
        'id': 'bryant', 'name': 'Bear Bryant', 'era': '1945–1982', 'tag': 'The Godfather of Southern Football',
        'note': 'Bryant’s players and assistants shaped college football across four decades, winning multiple national championships at rival schools.',
        'disciples': [
            ('Gene Stallings', 'Player & assistant at Texas A&M / Alabama'),
            ('Howard Schnellenberger', 'OC at Alabama (1961–65)'),
            ('Pat Dye', 'LB coach at Alabama (1965–73)'),
            ('Danny Ford', 'Player & assistant at Alabama (1969–73)'),
            ('Jerry Claiborne', 'Assistant at Kentucky / Texas A&M / Alabama'),
            ('Jackie Sherrill', 'Player & GA at Alabama (1962–66)'),
            ('Charley Pell', 'Player & assistant at Alabama (1961–68)'),
            ('Ray Perkins', 'Player at Alabama (1964–66)'),
            ('Steve Sloan', 'Player & assistant at Alabama (1963–70)'),
            ('Bum Phillips', 'Assistant at Texas A&M (1957)'),
            ('Jack Pardee', 'Player at Texas A&M (1954–56)'),
            ('Mal Moore', 'Player & OC at Alabama (1964–82)'),
            ('Curley Hallman', 'Player at Texas A&M (1966–68)'),
            ('Sylvester Croom', 'Player & assistant at Alabama (1971–82)'),
            ('Ken Donahue', 'DC at Alabama (1964–84)'),
        ]
    },
    {
        'id': 'fry', 'name': 'Hayden Fry', 'era': '1962–1998', 'tag': 'The Greatest Coaching Tree in CFB History',
        'note': 'Fry’s 1983 Iowa staff alone produced Bill Snyder, Bob Stoops, Barry Alvarez, Kirk Ferentz, and Dan McCarney — a staggering lineage of Hall of Famers.',
        'disciples': [
            ('Bob Stoops', 'Player & DB coach at Iowa (1979–87)'),
            ('Bill Snyder', 'OC at Iowa (1979–88)'),
            ('Barry Alvarez', 'LB coach at Iowa (1979–86)'),
            ('Kirk Ferentz', 'OL coach at Iowa (1981–89)'),
            ('Bret Bielema', 'Player & LB coach at Iowa (1989–98)'),
            ('Dan McCarney', 'DL coach at Iowa (1977–89)'),
            ('Chuck Long', 'Player & QB coach at Iowa (1981–98)'),
            ('Mike Stoops', 'Player & assistant at Iowa (1981–91)'),
            ('Jim Leavitt', 'GA at Iowa (1989)'),
            ('Bo Pelini', 'GA at Iowa (1991)'),
            ('Jay Norvell', 'Player & GA at Iowa (1982–87)'),
            ('Mark Stoops', 'Player & GA at Iowa (1986–91)'),
        ]
    },
    {
        'id': 'meyer', 'name': 'Urban Meyer', 'era': '2001–2018', 'tag': 'The Spread-Option Powerhouse',
        'note': 'Meyer’s coordinators from Bowling Green, Utah, Florida, and Ohio State went on to lead Ohio State, Texas, Utah, Mississippi State, and Cincinnati.',
        'disciples': [
            ('Kyle Whittingham', 'DC at Utah (2003–04)'),
            ('Ryan Day', 'OC at Ohio State (2017–18)'),
            ('Dan Mullen', 'OC at BG / Utah / Florida (2001–08)'),
            ('Tom Herman', 'OC at Ohio State (2012–14)'),
            ('Luke Fickell', 'Co-DC at Ohio State (2012–16)'),
            ('Charlie Strong', 'DC at Florida (2005–09)'),
            ('Steve Addazio', 'OL/OC at Florida (2005–10)'),
            ('Chris Ash', 'Co-DC at Ohio State (2014–15)'),
            ('Doc Holliday', 'Associate HC at Florida (2005–07)'),
            ('Gary Andersen', 'DL coach at Utah (2004)'),
            ('Greg Schiano', 'DC at Ohio State (2016–18)'),
            ('Alex Grinch', 'Co-DC at Ohio State (2018)'),
            ('Marcus Freeman', 'Fickell DC / Ohio State lineage'),
        ]
    },
    {
        'id': 'bowden', 'name': 'Bobby Bowden', 'era': '1970–2009', 'tag': 'The Seminole Dynasty Tree',
        'note': 'Bowden’s long run in Tallahassee launched SEC, ACC, and Big 12 powerhouses — including his own sons Terry and Tommy.',
        'disciples': [
            ('Mark Richt', 'OC at Florida State (1990–2000)'),
            ('Jimbo Fisher', 'OC at Florida State (2007–09)'),
            ('Chuck Amato', 'AHC at Florida State (1982–99)'),
            ('Terry Bowden', 'GA at Florida State (1982)'),
            ('Tommy Bowden', 'Assistant at Florida State (1980–81)'),
            ('Brad Scott', 'OC at Florida State (1983–93)'),
            ('Jeff Bowden', 'OC at Florida State (1994–2006)'),
            ('Billy Sexton', 'RB coach at Florida State (1977–2006)'),
            ('Rick Trickett', 'OL coach at FSU / WVU'),
            ('Mack Brown', 'WR coach at FSU (1974–75) / Southern Miss'),
        ]
    },
    {
        'id': 'hayes', 'name': 'Woody Hayes', 'era': '1949–1978', 'tag': 'Three Yards & a Cloud of Dust',
        'note': 'Woody’s tree includes his greatest rival Bo Schembechler, plus Lou Holtz, Earle Bruce, Ara Parseghian, and the entire Meyer/Tressel lineage.',
        'disciples': [
            ('Bo Schembechler', 'Assistant at Ohio State (1958–62)'),
            ('Lou Holtz', 'DB coach at Ohio State (1968)'),
            ('Earle Bruce', 'Assistant at Ohio State (1966–71)'),
            ('Ara Parseghian', 'Assistant at Miami OH (1950)'),
            ('Bill Mallory', 'Assistant at Ohio State (1966–68)'),
            ('George Chaump', 'OC at Ohio State (1968–78)'),
            ('Glen Mason', 'Assistant at Ohio State (1978)'),
            ('Jim Tressel', 'Bruce/Hayes Ohio State lineage'),
            ('Gary Moeller', 'Player at Ohio State (1960–62)'),
        ]
    },
    {
        'id': 'schembechler', 'name': 'Bo Schembechler', 'era': '1963–1989', 'tag': 'Those Who Stay Will Be Champions',
        'note': 'Bo’s assistants and players carried Michigan’s physical brand across the Big Ten, Pac-10, and NFL for half a century.',
        'disciples': [
            ('Lloyd Carr', 'DC at Michigan (1980–89)'),
            ('Les Miles', 'Player & OL coach at Michigan (1974–89)'),
            ('Jim Harbaugh', 'Player at Michigan (1983–86)'),
            ('Gary Moeller', 'DC/OC at Michigan (1969–89)'),
            ('Dennis Fitzgerald', 'Assistant at Michigan'),
            ('Larry Smith', 'Assistant at Miami OH / Michigan (1967–72)'),
            ('Jack Harbaugh', 'DB coach at Michigan (1973–79)'),
            ('Bill McCartney', 'DC at Michigan (1974–81)'),
            ('Cam Cameron', 'WR coach at Michigan (1986–89)'),
            ('Chuck Heater', 'Player at Michigan (1972–74)'),
        ]
    },
    {
        'id': 'mumme', 'name': 'Hal Mumme', 'era': '1997–2008', 'tag': 'The Air Raid Revolution',
        'note': 'Mumme and Mike Leach rewrote modern college offense forever — spawning Lincoln Riley, Kliff Kingsbury, Sonny Dykes, Dana Holgorsen, and Josh Heupel.',
        'disciples': [
            ('Mike Leach', 'OC under Mumme at Valdosta St & Kentucky (1992–98)'),
            ('Lincoln Riley', 'Player & WR coach under Leach at Texas Tech (2003–09)'),
            ('Sonny Dykes', 'WR coach at Kentucky & Texas Tech (1997–2006)'),
            ('Dana Holgorsen', 'OC under Leach at Texas Tech (2000–07)'),
            ('Kliff Kingsbury', 'QB under Leach at Texas Tech (1999–2002)'),
            ('Art Briles', 'RB coach under Leach at Texas Tech (2000–02)'),
            ('Neal Brown', 'WR coach at Kentucky/Texas Tech'),
            ('Tony Franklin', 'RB coach at Kentucky (1997–2000)'),
            ('Guy Morriss', 'OL coach at Kentucky (1997–2000)'),
            ('Seth Littrell', 'RB coach under Leach at Texas Tech (2005–08)'),
            ('Graham Harrell', 'QB under Leach at Texas Tech (2005–08)'),
        ]
    },
    {
        'id': 'edwards', 'name': 'LaVell Edwards', 'era': '1972–2000', 'tag': 'The Passing-Game Pioneers',
        'note': 'Edwards’s BYU passing attack produced Super Bowl coaches and a huge Western CFB tree.',
        'disciples': [
            ('Andy Reid', 'Player & GA at BYU (1978–82)'),
            ('Kyle Whittingham', 'Player & GA at BYU (1978–86)'),
            ('Steve Sarkisian', 'QB at BYU (1995–96)'),
            ('Mike Holmgren', 'QB coach at BYU (1982–85)'),
            ('Brian Billick', 'Player & GA at BYU (1974–78)'),
            ('Ted Tollner', 'OC at BYU (1981)'),
            ('Norm Chow', 'OC at BYU (1973–99)'),
            ('Gary Crowton', 'GA at BYU (1982)'),
            ('Bronco Mendenhall', 'BYU successor / Edwards lineage'),
            ('Kalani Sitake', 'Player at BYU (1994–2000)'),
            ('Ken Niumatalolo', 'Edwards West Coast / Hawaii lineage'),
        ]
    },
    {
        'id': 'walsh', 'name': 'Bill Walsh', 'era': '1977–1994', 'tag': 'The West Coast Offense in CFB',
        'note': 'Walsh’s Stanford stints and NFL staffs seeded a generation of college innovators.',
        'disciples': [
            ('Dennis Green', 'Assistant at Stanford (1977–78)'),
            ('Tyrone Willingham', 'RB coach at Stanford (1992–94)'),
            ('Jim Fassel', 'OC at Stanford (1979–83)'),
            ('Bruce Coslet', 'West Coast lineage'),
            ('Mike White', 'Walsh Stanford / Cal coaching circle'),
            ('Paul Hackett', 'QB coach under Walsh (1983–85)'),
            ('Brian Kelly', 'West Coast spread descendant'),
            ('David Shaw', 'Player under Walsh at Stanford (1992–94)'),
            ('Pete Carroll', '49ers DC in Walsh organization'),
        ]
    },
]

def main():
    coaches = json.load(open(os.path.join(BASE, 'coaches.json'), encoding='utf-8'))
    hi = json.load(open(os.path.join(BASE, 'history.json'), encoding='utf-8'))
    rt = json.load(open(os.path.join(BASE, 'ratings.json'), encoding='utf-8'))
    tt = json.load(open(os.path.join(BASE, 'titles.json'), encoding='utf-8'))

    # Map (team_id, year) -> rating row
    r_map = {(r['id'], r['y']): r for r in rt['rows']}
    team_names = {r['id']: r['n'] for r in rt['rows']}

    # Map coach -> seasons [(year, team_id)]
    coach_seasons = defaultdict(list)
    for y_str, m in coaches.items():
        y = int(y_str)
        for tid, cname in m.items():
            coach_seasons[cname].append((y, tid))

    # Build coach career stats & exact H2H matrix from history.json
    c_wl = defaultdict(lambda: [0, 0, 0])  # w, l, t
    h2h = defaultdict(lambda: [0, 0, 0])   # (c1, c2) -> [w1, l1, t]
    for g in hi['games']:
        y, d, h, a, hs, as_ = g[:6]
        if hs is None or as_ is None:
            continue
        ym = coaches.get(str(y))
        if not ym:
            continue
        ch = ym.get(h)
        ca = ym.get(a)
        if ch:
            if hs > as_: c_wl[ch][0] += 1
            elif hs < as_: c_wl[ch][1] += 1
            else: c_wl[ch][2] += 1
        if ca:
            if as_ > hs: c_wl[ca][0] += 1
            elif as_ < hs: c_wl[ca][1] += 1
            else: c_wl[ca][2] += 1
        if ch and ca and ch != ca:
            if hs > as_:
                h2h[(ch, ca)][0] += 1
                h2h[(ca, ch)][1] += 1
            elif hs < as_:
                h2h[(ch, ca)][1] += 1
                h2h[(ca, ch)][0] += 1
            else:
                h2h[(ch, ca)][2] += 1
                h2h[(ca, ch)][2] += 1

    # Case-insensitive lookup for exact coach name in coaches.json
    all_cnames = {c.lower(): c for c in coach_seasons.keys()}

    def coach_summary(cname):
        exact = all_cnames.get(cname.lower())
        if not exact:
            return None
        seas = sorted(coach_seasons[exact])
        w, l, t = c_wl[exact]
        # Main school
        sc_cnt = defaultdict(int)
        titles = 0
        best_elo = 0
        best_yr = None
        best_tm = None
        for y, tid in seas:
            sc_cnt[tid] += 1
            if tid in tt and y in tt[tid].get('n', []):
                titles += 1
            rr = r_map.get((tid, y))
            if rr and rr['e'] > best_elo:
                best_elo = rr['e']
                best_yr = y
                best_tm = rr['n']
        main_id = max(sc_cnt.items(), key=lambda x: x[1])[0]
        return {
            'n': exact, 'id': main_id, 'sch': team_names.get(main_id, main_id),
            'y0': seas[0][0], 'y1': seas[-1][0], 's': len(seas),
            'w': w, 'l': l, 't': t, 'nt': titles,
            'be': best_elo, 'by': best_yr, 'bt': best_tm
        }

    trees_out = []
    for tr in TREES:
        p = coach_summary(tr['name'])
        if not p:
            continue
        disc_out = []
        tot_w = 0; tot_l = 0; tot_t = 0; tot_nt = 0
        m_vs_d = [0, 0, 0]
        for dname, role in tr['disciples']:
            ds = coach_summary(dname)
            if not ds:
                continue
            hw, hl, ht = h2h[(p['n'], ds['n'])]
            m_vs_d[0] += hw; m_vs_d[1] += hl; m_vs_d[2] += ht
            tot_w += ds['w']; tot_l += ds['l']; tot_t += ds['t']; tot_nt += ds['nt']
            ds['role'] = role
            ds['h2h'] = [hw, hl, ht]  # mentor W-L-T vs disciple
            disc_out.append(ds)
        disc_out.sort(key=lambda x: (-x['nt'], -x['w']))
        trees_out.append({
            'id': tr['id'], 'tag': tr['tag'], 'note': tr['note'],
            'patriarch': p,
            'mvd': m_vs_d,
            'tot_w': tot_w, 'tot_nt': tot_nt,
            'disciples': disc_out
        })

    # Part 2: "Did the Coach Make the Program?" (Before / During / After 5-year Elo & Win%)
    # Group contiguous stints of a coach at a single team
    team_years = defaultdict(dict)  # tid -> {year: r_row}
    for (tid, y), r in r_map.items():
        team_years[tid][y] = r

    # Build stints per (coach, tid)
    stints = []
    by_ct = defaultdict(list)
    for cname, seas in coach_seasons.items():
        for y, tid in seas:
            if (tid, y) in r_map:
                by_ct[(cname, tid)].append(y)

    for (cname, tid), yrs in by_ct.items():
        yrs = sorted(set(yrs))
        # Split into contiguous stints (gap <= 1)
        blocks = []
        for y in yrs:
            if blocks and y - blocks[-1][-1] <= 2:
                blocks[-1].append(y)
            else:
                blocks.append([y])
        for blk in blocks:
            if len(blk) < 4:
                continue
            y0, y1 = blk[0], blk[-1]
            ty = team_years[tid]
            bef = [ty[y] for y in range(y0 - 5, y0) if y in ty]
            dur = [ty[y] for y in blk if y in ty]
            aft = [ty[y] for y in range(y1 + 1, y1 + 6) if y in ty]
            if len(bef) < 3 or len(dur) < 4:
                continue
            def avg_elo(rows): return sum(r['e'] for r in rows) / len(rows)
            def avg_wp(rows):
                w = sum(r['w'] + 0.5*(r.get('t') or 0) for r in rows)
                g = sum(r['w'] + r['l'] + (r.get('t') or 0) for r in rows)
                return (w / g * 100) if g else 0.0
            eb = avg_elo(bef)
            ed = avg_elo(dur)
            ea = avg_elo(aft) if len(aft) >= 2 else None
            wb = avg_wp(bef)
            wd = avg_wp(dur)
            wa = avg_wp(aft) if len(aft) >= 2 else None
            # Series for mini chart: y0-5 .. y1+5
            pts = []
            for y in range(y0 - 5, y1 + 6):
                if y in ty:
                    ph = 0 if y < y0 else (1 if y <= y1 else 2)
                    pts.append([y, ty[y]['e'], ph])
            stints.append({
                'c': cname, 'id': tid, 'n': team_names.get(tid, tid),
                'y0': y0, 'y1': y1, 's': len(dur),
                'eb': round(eb), 'ed': round(ed), 'ea': round(ea) if ea is not None else None,
                'lift': round(ed - eb),
                'drop': round(ea - ed) if ea is not None else None,
                'wb': round(wb, 1), 'wd': round(wd, 1), 'wa': round(wa, 1) if wa is not None else None,
                'pts': pts
            })

    stints.sort(key=lambda x: -x['lift'])
    out = {
        'trees': trees_out,
        'bda': stints,
    }
    out_path = os.path.join(BASE, 'coaching_trees.json')
    json.dump(out, open(out_path, 'w', encoding='utf-8'), separators=(',', ':'))
    print(f"Wrote {out_path} ({os.path.getsize(out_path):,} bytes)")
    print("Trees built:", [(t['patriarch']['n'], len(t['disciples']), t['mvd']) for t in trees_out])
    print("Top 8 Program Elevators (During - Before Elo):", [(x['c'], x['n'], f"{x['y0']}-{x['y1']}", f"+{x['lift']}") for x in stints[:8]])
    print("Biggest Post-Departure Drop-offs:", [(x['c'], x['n'], f"{x['y0']}-{x['y1']}", x['drop']) for x in sorted([s for s in stints if s['drop'] is not None], key=lambda x: x['drop'])[:8]])

if __name__ == '__main__':
    main()
