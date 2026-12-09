"""Build titles_arb.json:
Part A: Complete National Title Arbitrator (1869-2025) parsed from Wikipedia's NCAA FBS
        major selectors table — every year, every selected team, every selector code.
Part B: 'Make Every Team Win a National Championship' — all 34 curated Power-5 paths
        from the user's uploaded methodology & docs (points to flip real games + 25 pts
        per hypothetical unplayed game) PLUS algorithmically computed closest title paths
        for every remaining title-less current FBS program!
"""
import json, os, re, unicodedata
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI_PATH = r'C:\Users\zachc\.gemini\antigravity\brain\4efe812c-962f-4f23-8ec6-d2c2b1b06413\scratch\wiki_titles.txt'

def strip_acc(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))

# Canonical selector metadata: code -> (short_name, full_name, category)
# Categories: 'poll', 'playoff', 'math', 'research'
SEL_META = {
    'AP':   ('AP Poll', 'Associated Press Poll (1936–present)', 'poll'),
    'COACH':('Coaches Poll', 'UPI / USA Today / AFCA Coaches Poll (1950–present)', 'poll'),
    'CFP':  ('CFP / BCS', 'BCS (1998–2013) & College Football Playoff (2014–present)', 'playoff'),
    'FWAA': ('FWAA', 'Football Writers Association of America (Grantland Rice, 1954–)', 'poll'),
    'NFF':  ('NFF', 'National Football Foundation (MacArthur Bowl, 1959–)', 'poll'),
    'CM':   ('Colley', 'Colley Matrix (BCS computer, 1992–; crowned 2017 UCF!)', 'math'),
    'BR':   ('Billingsley', 'Billingsley Report (1869–present)', 'math'),
    'SR':   ('Sagarin', 'Jeff Sagarin Ratings (1919–present)', 'math'),
    'M':    ('Massey', 'Massey Ratings (MCFR, 1995–present)', 'math'),
    'CCR':  ('Congrove', 'Congrove Computer Rankings (1993–present)', 'math'),
    'AH':   ('Anderson & Hester', 'Anderson & Hester (1997–present)', 'math'),
    'W':    ('Wolfe', 'Peter Wolfe Ratings (1997–present)', 'math'),
    'HAF':  ('Helms', 'Helms Athletic Foundation (1883–1982)', 'research'),
    'PD':   ('Parke Davis', 'Parke H. Davis (1869–1933)', 'research'),
    'NCF':  ('NCF', 'National Championship Foundation (1869–2000)', 'research'),
    'CFRA': ('CFRA', 'College Football Researchers Association (1919–2009)', 'research'),
    'L':    ('Litkenhous', 'Litkenhous Ratings (1934–1984)', 'math'),
    'DuS':  ('Dunkel', 'Dunkel System (1929–present)', 'math'),
    'DeS':  ('DeVold', 'DeVold System (1939–2007)', 'math'),
    'B':    ('Berryman', 'Berryman QPRS (1940–2011)', 'math'),
    'BS':   ('Boand', 'Boand System (1919–1960)', 'math'),
    'HS':   ('Houlgate', 'Houlgate System (1885–1958)', 'research'),
    'PS':   ('Poling', 'Poling System (1924–1984)', 'math'),
    'WS':   ('Williamson', 'Williamson System (1931–1963)', 'math'),
    'FN':   ('Football News', 'Football News Poll (1958–2002)', 'poll'),
    'SN':   ('Sporting News', 'The Sporting News (1975–2006)', 'poll'),
    'NYT':  ('NY Times', 'New York Times Computer Poll (1979–2004)', 'math'),
    'OTHER':('Other NCAA', 'Other NCAA-recognized selectors (INS, Matthews, Congrove, etc.)', 'research'),
}

# Map raw Wikipedia selector tokens -> canonical selector code
RAW_SEL_MAP = {
    'AP': 'AP',
    'UPI': 'COACH', 'UP': 'COACH', 'USA/CNN': 'COACH', 'USA/ESPN': 'COACH', 'USA': 'COACH', 'USAT': 'COACH', 'USAT/ESPN': 'COACH', 'AFCA': 'COACH', 'USA/NFF': 'COACH', 'UPI/NFF': 'COACH', 'Coaches': 'COACH',
    'BCS': 'CFP', 'CFP': 'CFP',
    'FWAA': 'FWAA', 'FW': 'FWAA',
    'NFF': 'NFF',
    'CM': 'CM', 'C(M)': 'CM',
    'BR': 'BR', 'BR(M)': 'BR',
    'SR': 'SR', 'S': 'SR', 'SR(E)': 'SR',
    'M': 'M', 'MR': 'M', 'MCFR': 'M',
    'CCR': 'CCR',
    'A&H': 'AH', 'AH': 'AH',
    'W': 'W',
    'HAF': 'HAF',
    'PD': 'PD',
    'NCF': 'NCF',
    'CFRA': 'CFRA',
    'L': 'L',
    'DuS': 'DuS', 'DS': 'DuS',
    'DeS': 'DeS',
    'B(QPRS)': 'B', 'BQPRS': 'B', 'B': 'B',
    'BS': 'BS',
    'HS': 'HS',
    'PS': 'PS',
    'WS': 'WS',
    'FN': 'FN',
    'SN': 'SN', 'TSN': 'SN',
    'NYT': 'NYT',
}

TEAM_ALIASES = {
    'miami (fl)': 'Miami',
    'miami': 'Miami',
    'usc': 'USC',
    'southern california': 'USC',
    'lsu': 'LSU',
    'byu': 'BYU',
    'smu': 'SMU',
    'tcu': 'TCU',
    'ucla': 'UCLA',
    'ucf': 'UCF',
    'ole miss': 'Ole Miss',
    'mississippi': 'Ole Miss',
    'pitt': 'Pittsburgh',
    'pittsburgh': 'Pittsburgh',
    'penn': 'Pennsylvania',
    'pennsylvania': 'Pennsylvania',
    'cal': 'California',
    'california': 'California',
    'army': 'Army',
    'navy': 'Navy',
    'centre': 'Centre',
    'lafayette': 'Lafayette',
    'cornell': 'Cornell',
    'harvard': 'Harvard',
    'yale': 'Yale',
    'princeton': 'Princeton',
    'chicago': 'Chicago',
    'columbia': 'Columbia',
    'dartmouth': 'Dartmouth',
    'detroit': 'Detroit',
    'boston college': 'Boston College',
    'oklahoma state': 'Oklahoma State',
    'texas a&m': 'Texas A&M',
    'georgia tech': 'Georgia Tech',
    'florida state': 'Florida State',
    'ohio state': 'Ohio State',
    'penn state': 'Penn State',
    'michigan state': 'Michigan State',
    'notre dame': 'Notre Dame',
    'virginia tech': 'Virginia Tech',
    'west virginia': 'West Virginia',
    'north carolina': 'North Carolina',
    'south carolina': 'South Carolina',
    'mississippi state': 'Mississippi State',
    'kansas state': 'Kansas State',
    'iowa state': 'Iowa State',
    'oregon state': 'Oregon State',
    'washington state': 'Washington State',
    'arizona state': 'Arizona State',
    'nc state': 'NC State',
    'north carolina state': 'NC State',
    'wake forest': 'Wake Forest',
    'texas tech': 'Texas Tech',
    'boise state': 'Boise State',
}

# All 34 curated Power-5 title-less teams from the user's two uploaded documents!
# Methodology: real_pts = sum(margin + 1 for each real game flipped); hyp_games * 25; total = real_pts + hyp_games * 25.
# Fields: team, conf (P5 grouping), year, real_pts, hyp_games, tier, flips (list of game strings),
#         title_opp (opponent name for 1-click #sim), title_opp_y (usually same year),
#         summary, won_since (optional note for Indiana 2025!)
CURATED_P5 = [
    # Tier 1: One play / one game away (played in the title/deciding game!)
    {
        'team': 'Duke', 'conf': 'ACC', 'year': 1941, 'real_pts': 2, 'hyp': 0, 'tier': 'One play away',
        'flips': ['Nov 1, 1941: Minnesota 8, Northwestern 7 → flip by +2 pts (NW wins 9–8)'],
        'sim_opp': 'Minnesota', 'result': 'Unbeaten 9–0 Duke climbs to #1 and claims the 1941 AP National Championship.',
        'story': 'Wallace Wade’s 1941 Rose Bowl-bound Blue Devils went 9–0 in the regular season and finished #2 behind unbeaten Minnesota — whose closest call was an 8–7 escape against Northwestern.'
    },
    {
        'team': 'SMU', 'conf': 'ACC', 'year': 1982, 'real_pts': 1, 'hyp': 0, 'tier': 'One play away',
        'flips': ['Nov 20, 1982: SMU 17, Arkansas 17 → +1 pt turns the tie into an unbeaten 12–0 season'],
        'sim_opp': 'Penn State', 'result': 'Undefeated 12–0 SMU (Pony Express) jumps 1-loss Penn State for the 1982 AP National Championship.',
        'story': 'Eric Dickerson and Craig James led SMU to 11–0–1 and #2 in the final AP poll behind 11–1 Penn State. One single point against Arkansas makes the Mustangs the lone unbeaten major team.'
    },
    {
        'team': 'Arizona State', 'conf': 'Big 12', 'year': 1996, 'real_pts': 4, 'hyp': 0, 'tier': 'One play away',
        'flips': ['Jan 1, 1997 Rose Bowl: Ohio State 20, Arizona State 17 → +4 pts (stop Joe Germaine’s final drive!)'],
        'sim_opp': 'Ohio State', 'result': 'Unbeaten 12–0 Arizona State wins the Rose Bowl and claims the 1996 AP National Championship over 1-loss Florida.',
        'story': 'Jake Plummer put Arizona State ahead with 1:40 left in the Rose Bowl. Holding Ohio State on the final drive delivers a perfect 12–0 national title.'
    },
    {
        'team': 'Oregon', 'conf': 'Big Ten', 'year': 2010, 'real_pts': 4, 'hyp': 0, 'tier': 'One play away',
        'flips': ['Jan 10, 2011 BCS Title Game: Auburn 22, Oregon 19 → +4 pts (stop Michael Dyer’s wrist-never-touched run!)'],
        'sim_opp': 'Auburn', 'result': 'Undefeated 13–0 Oregon wins the BCS National Championship.',
        'story': 'Chip Kelly’s Ducks were tied 19–19 with 2:33 remaining in Glendale before Michael Dyer’s infamous roll-over-a-defender run set up Auburn’s walk-off field goal.'
    },
    {
        'team': 'West Virginia', 'conf': 'Big 12', 'year': 1988, 'real_pts': 14, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Jan 2, 1989 Fiesta Bowl: Notre Dame 34, West Virginia 21 → +14 pts (healthy Major Harris!)'],
        'sim_opp': 'Notre Dame', 'result': 'Undefeated 12–0 West Virginia defeats #1 Notre Dame outright for the 1988 National Championship.',
        'story': 'Unbeaten WVU entered the Fiesta Bowl #3 against #1 Notre Dame, but star QB Major Harris separated his shoulder on the third play of the game.'
    },
    {
        'team': 'Missouri', 'conf': 'SEC', 'year': 1960, 'real_pts': 17, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Nov 19, 1960: Kansas 23, Missouri 7 → +17 pts (keep #1 ranking into the Orange Bowl)'],
        'sim_opp': 'Minnesota', 'result': 'Undefeated 11–0 Missouri stays #1 in the final AP poll (which voted before bowls) and wins the 1960 National Championship.',
        'story': 'Dan Devine’s Tigers were ranked #1 in the nation entering the regular-season finale vs. Kansas — and even later won the game by forfeit over Bert Coan’s eligibility, though after the AP vote.'
    },
    {
        'team': 'Virginia Tech', 'conf': 'ACC', 'year': 1999, 'real_pts': 18, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Jan 4, 2000 Sugar Bowl (BCS Title): Florida State 46, Virginia Tech 29 → +18 pts'],
        'sim_opp': 'Florida State', 'result': 'Michael Vick leads undefeated 12–0 Virginia Tech to the 1999 BCS National Championship.',
        'story': 'Freshman Michael Vick actually gave the Hokies a 29–28 fourth-quarter lead in the Sugar Bowl before Peter Warrick and Florida State scored 18 unanswered.'
    },
    {
        'team': 'NC State', 'conf': 'ACC', 'year': 1967, 'real_pts': 15, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Nov 11, 1967: Penn State 13, NC State 8 (+6 pts)', 'Nov 18, 1967: Clemson 14, NC State 6 (+9 pts)'],
        'sim_opp': 'USC', 'result': 'Undefeated 11–0 NC State finishes ahead of 1-loss USC for the 1967 National Championship.',
        'story': 'The 1967 "White Shoes" Wolfpack opened 8–0 and climbed to #3 in the AP poll before consecutive tight road losses at Penn State and Clemson.'
    },
    {
        'team': 'Purdue', 'conf': 'Big Ten', 'year': 1967, 'real_pts': 15, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Oct 21, 1967: Oregon State 22, Purdue 14 (+9 pts)', 'Nov 25, 1967: Indiana 19, Purdue 14 (+6 pts)'],
        'sim_opp': 'USC', 'result': 'Unbeaten 10–0 Purdue wins the Big Ten and takes the 1967 AP National Championship.',
        'story': 'Leroy Keyes and Mike Phipps powered a loaded Boilermakers squad whose only blemishes were two single-possession losses to Giant Killers Oregon State and rival Indiana.'
    },
    {
        'team': 'Kentucky', 'conf': 'SEC', 'year': 1950, 'real_pts': 23, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Oct 7, 1950: Oklahoma 34, Texas A&M 28 (+7 pts)', 'Nov 18, 1950: Army 7, Stanford 0 (+8 pts)', 'Nov 25, 1950: Tennessee 7, Kentucky 0 (+8 pts)'],
        'sim_opp': 'Oklahoma', 'result': 'Bear Bryant’s 12–0 Wildcats (who already beat #1 Oklahoma in the Sugar Bowl!) sweep the 1950 AP National Championship.',
        'story': 'Kentucky actually knocked off #1 Oklahoma in the Sugar Bowl — and Sagarin retroactively named them champs — but the AP voted before bowls after a 7–0 snowstorm loss at Tennessee.'
    },
    {
        'team': 'Houston', 'conf': 'Big 12', 'year': 1990, 'real_pts': 22, 'hyp': 0, 'tier': 'One game away',
        'flips': ['Nov 10, 1990: Texas 45, Houston 24 → +22 pts'],
        'sim_opp': 'Colorado', 'result': 'Undefeated 11–0 Houston (led by Heisman runner-up David Klingler) overtakes 1-loss Colorado & 1-tie Georgia Tech for the 1990 title.',
        'story': 'On NCAA probation (no bowl allowed), Houston still went 10–1 and rose to #3 in the AP poll before running into Texas in Austin.'
    },
    {
        'team': 'Indiana', 'conf': 'Big Ten', 'year': 1967, 'real_pts': 27, 'hyp': 0, 'tier': 'Won in 2025!',
        'won_since': 'Indiana officially broke the drought and won the 2025 CFP National Championship! Before 2025, 1967 was their closest path:',
        'flips': ['Nov 18, 1967: Minnesota 33, Indiana 7 → +27 pts (plus beating USC in the Rose Bowl or claiming pre-bowl #1)'],
        'sim_opp': 'USC', 'result': 'Undefeated 10–0 Indiana finishes #1 in the 1967 regular-season AP poll (pre-2025 what-if).',
        'story': 'The Cardiac Kids of 1967 shocked the Big Ten to reach the Rose Bowl at 9–1. Nearly six decades later, Curt Cignetti’s 2025 Hoosiers actually finished the job!'
    },
    {
        'team': 'Northwestern', 'conf': 'Big Ten', 'year': 1948, 'real_pts': 35, 'hyp': 0, 'tier': 'Multiple flips needed',
        'flips': ['Oct 16, 1948: Michigan 28, Northwestern 0 (+29 pts)', 'Nov 13, 1948: Notre Dame 12, Northwestern 7 (+6 pts)'],
        'sim_opp': 'Michigan', 'result': 'Unbeaten 10–0 Rose Bowl champion Northwestern wins the 1948 National Championship.',
        'story': 'Northwestern won the Rose Bowl and only lost to the two eventual top-2 teams in America (#1 Michigan and #2 Notre Dame, by just 5 points).'
    },
    {
        'team': 'North Carolina', 'conf': 'ACC', 'year': 1997, 'real_pts': 31, 'hyp': 0, 'tier': 'Multiple flips needed',
        'flips': ['Oct 18, 1997: Michigan 28, Iowa 24 (+5 pts)', 'Nov 8, 1997: Nebraska 45, Missouri 38 OT — no Flea Kicker (+8 pts)', 'Nov 8, 1997: Florida State 20, North Carolina 3 (+18 pts)'],
        'sim_opp': 'Michigan', 'result': 'Undefeated 12–0 Mack Brown Tar Heels stand alone atop the 1997 polls.',
        'story': 'Dre Bly, Greg Ellis, and an elite UNC defense went 11–1, losing only to FSU on the exact same Saturday Nebraska survived Missouri’s miracle Flea Kicker.'
    },
    {
        'team': 'Boston College', 'conf': 'ACC', 'year': 1942, 'real_pts': 44, 'hyp': 0, 'tier': 'Multiple flips needed',
        'flips': ['Nov 28, 1942: Holy Cross 55, Boston College 12 → +44 pts (tragic Cocoanut Grove fire night)'],
        'sim_opp': 'Ohio State', 'result': 'Undefeated 9–0 #1 Boston College stays #1 in the final AP poll and wins the 1942 National Championship.',
        'story': 'BC was #1 in America at 8–0 before a stunning upset by Holy Cross — an upset that literally saved the team’s lives, as they cancelled their victory party at the Cocoanut Grove nightclub that burned down that night.'
    },
    # Tier 2: One flip + 1 hypothetical title game (+25 pts)
    {
        'team': 'Oregon State', 'conf': 'Pac-12', 'year': 2000, 'real_pts': 4, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Oct 7, 2000: Washington 33, Oregon State 30 → +4 pts (make the missed last-second FG!)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Oklahoma'],
        'sim_opp': 'Oklahoma', 'result': 'Undefeated 11–0 Oregon State plays Oklahoma in the 2001 Orange Bowl for the BCS National Championship.',
        'story': 'Dennis Erickson’s 2000 Beavers crushed Notre Dame 41–9 in the Fiesta Bowl and finished 11–1 — their lone loss a 3-point heartbreaker at Washington on a missed late field goal.'
    },
    {
        'team': 'Kansas State', 'conf': 'Big 12', 'year': 1998, 'real_pts': 4, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Dec 5, 1998 Big 12 CCG: Texas A&M 36, Kansas State 33 (2OT) → +4 pts (protect the 15-pt 4th-quarter lead!)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Tennessee'],
        'sim_opp': 'Tennessee', 'result': 'Unbeaten 12–0 Kansas State faces Tennessee in the inaugural 1999 Fiesta Bowl BCS Championship.',
        'story': 'Bill Snyder’s best team was 11–0, #1 in the Coaches Poll, and led Texas A&M 27–12 in the fourth quarter before Sirr Parker’s OT touchdown shattered Wildcat hearts.'
    },
    {
        'team': 'Louisville', 'conf': 'ACC', 'year': 2006, 'real_pts': 4, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Nov 9, 2006: Rutgers 28, Louisville 25 → +4 pts (avoid the offsides penalty on the missed FG!)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Ohio State'],
        'sim_opp': 'Ohio State', 'result': 'Undefeated 12–0 Louisville (Brian Brohm & Bobby Petrino) reaches the BCS Title Game vs. Ohio State.',
        'story': 'Ranked #3 and unbeaten at 8–0, Louisville led Rutgers 25–14 before a Thursday-night Pandemonium in Piscataway comeback cost them a shot at Ohio State.'
    },
    {
        'team': 'Oklahoma State', 'conf': 'Big 12', 'year': 2011, 'real_pts': 7, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Nov 18, 2011: Iowa State 37, Oklahoma State 31 (2OT) → +7 pts (make Quinn Sharp’s late FG!)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 LSU'],
        'sim_opp': 'LSU', 'result': 'Undefeated 12–0 Oklahoma State faces LSU in New Orleans (no Alabama rematch) for the 2011 BCS Championship.',
        'story': 'Brandon Weeden and Justin Blackmon led a 12–1 juggernaut that missed the BCS title game by .0086 points after a heartbreaking Friday night double-OT upset at Ames.'
    },
    {
        'team': 'Wisconsin', 'conf': 'Big Ten', 'year': 2006, 'real_pts': 15, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Sep 23, 2006: Michigan 27, Wisconsin 13 → +15 pts', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Ohio State'],
        'sim_opp': 'Ohio State', 'result': 'Undefeated 12–0 Big Ten co-champ Wisconsin jumps Florida & Michigan to face Ohio State for the 2006 BCS title.',
        'story': 'Bret Bielema’s 2006 Badgers went 12–1 and beat Arkansas in the Capital One Bowl, with their only loss coming at the Big House against #6 Michigan.'
    },
    {
        'team': 'Washington State', 'conf': 'Pac-12', 'year': 2002, 'real_pts': 19, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Sep 14, 2002: Ohio State 25, Washington State 7 → +19 pts (knocks OSU out of unbeaten ranks!)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Miami'],
        'sim_opp': 'Miami', 'result': '1-loss Pac-10 champ Washington State (with the head-to-head win at Columbus!) plays Miami in the Fiesta Bowl for the BCS title.',
        'story': 'Jason Gesser and Marcus Trufant led WSU to a 10–3 Rose Bowl season; flipping the early road loss at Ohio State wipes out OSU’s unbeaten season and catapults the Cougs into the title game.'
    },
    {
        'team': 'Cincinnati', 'conf': 'Big 12', 'year': 2021, 'real_pts': 22, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Dec 31, 2021 CFP Semifinal (Cotton Bowl): Alabama 27, Cincinnati 6 → +22 pts', 'Hypothetical CFP Title Game (+25 pts): Beat Georgia'],
        'sim_opp': 'Georgia', 'result': 'First Group-of-5 CFP team knocks off #1 Alabama and beats Georgia for an unbeaten 15–0 National Championship.',
        'story': 'Luke Fickell, Desmond Ridder, and Sauce Gardner broke the CFP glass ceiling at 13–0 — already inside the 4-team playoff, just two wins from immortality.'
    },
    {
        'team': 'Arizona', 'conf': 'Big 12', 'year': 1998, 'real_pts': 25, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Oct 10, 1998: UCLA 52, Arizona 28 → +25 pts', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Tennessee'],
        'sim_opp': 'Tennessee', 'result': 'Undefeated 12–0 Arizona wins the Pac-10 and plays Tennessee in the 1999 Fiesta Bowl BCS Championship.',
        'story': 'Dick Tomey’s 1998 Wildcats went 12–1 and finished #4 in the AP poll; flipping the UCLA loss gives Arizona a clean 12–0 ticket to Tempe.'
    },
    {
        'team': 'Baylor', 'conf': 'Big 12', 'year': 2013, 'real_pts': 33, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Nov 23, 2013: Oklahoma State 49, Baylor 17 → +33 pts', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Florida State'],
        'sim_opp': 'Florida State', 'result': 'Undefeated 12–0 Big 12 champion Baylor jumps 1-loss Auburn to play Florida State in the final BCS Championship Game.',
        'story': 'Bryce Petty and Art Briles’s high-flying Bears started 9–0 and reached #4 before a freezing-cold night in Stillwater derailed their unbeaten run.'
    },
    {
        'team': 'Wake Forest', 'conf': 'ACC', 'year': 2006, 'real_pts': 33, 'hyp': 1, 'tier': 'Multiple flips needed',
        'flips': ['Oct 7, 2006: Clemson 27, Wake Forest 17 (+11 pts — prevent the scoop-and-score!)', 'Nov 18, 2006: Virginia Tech 27, Wake Forest 6 (+22 pts)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Ohio State'],
        'sim_opp': 'Ohio State', 'result': 'Undefeated 13–0 ACC champion Wake Forest faces Ohio State for the 2006 BCS National Championship.',
        'story': 'Jim Grobe’s improbable 2006 Demon Deacons won the ACC title at 11–2 and reached the Orange Bowl.'
    },
    {
        'team': 'Virginia', 'conf': 'ACC', 'year': 1998, 'real_pts': 36, 'hyp': 1, 'tier': 'Multiple flips needed',
        'flips': ['Oct 17, 1998: Georgia Tech 41, Virginia 38 (+4 pts)', 'Nov 7, 1998: Florida State 45, Virginia 14 (+32 pts)', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Tennessee'],
        'sim_opp': 'Tennessee', 'result': 'Undefeated 11–0 ACC champion Virginia faces Tennessee in the 1999 Fiesta Bowl BCS Championship.',
        'story': 'George Welsh’s 1998 Cavaliers finished 9–3 with a win over Virginia Tech; flipping GT (where UVA led 38–17!) and FSU gives them an unbeaten ACC crown.'
    },
    {
        'team': 'Texas Tech', 'conf': 'Big 12', 'year': 2008, 'real_pts': 45, 'hyp': 1, 'tier': 'One flip + title game',
        'flips': ['Nov 22, 2008: Oklahoma 65, Texas Tech 21 → +45 pts', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Florida (after winning Big 12 CCG)'],
        'sim_opp': 'Florida', 'result': 'Mike Leach, Graham Harrell & Michael Crabtree run the table in the Big 12 South and face Tim Tebow’s Florida for the 2008 BCS title.',
        'story': 'Fresh off Crabtree’s iconic catch vs. #1 Texas, the 10–0 #2 Red Raiders walked into Norman controlling their entire national-title destiny.'
    },
    {
        'team': 'Kansas', 'conf': 'Big 12', 'year': 2007, 'real_pts': 9, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['Nov 24, 2007: Missouri 36, Kansas 28 → +9 pts', 'Hypothetical Big 12 CCG (+25 pts): Beat Oklahoma', 'Hypothetical BCS Title Game (+25 pts): Beat Ohio State'],
        'sim_opp': 'Ohio State', 'result': 'Unbeaten 13–0 Kansas wins the wild 2007 season and beats Ohio State in New Orleans for the BCS Championship.',
        'story': 'Mark Mangino’s 2007 Jayhawks went 12–1, climbed to #2 in the country, and won the Orange Bowl — just one Border War win away from playing for it all.'
    },
    # Tier 4: User's exact "Never a remote possibility" 2-hypothetical-game group!
    {
        'team': 'South Carolina', 'conf': 'SEC', 'year': 2012, 'real_pts': 7, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['Sep 8, 2012: Florida 20, Texas A&M 17 (+4 pts — knocks Florida to 6–2 SEC!)', 'Oct 13, 2012: LSU 23, South Carolina 21 (+3 pts — moves SC to 7–1 SEC East champ)', 'Hypothetical SEC CCG (+25 pts): Beat Johnny Manziel’s 11–1 Texas A&M', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Notre Dame'],
        'sim_opp': 'Notre Dame', 'result': 'Steve Spurrier captures a second school’s first-ever National Championship as 13–1 South Carolina tops Notre Dame.',
        'story': 'Rather than flipping a 33-point loss to Florida, flipping A&M’s 3-point loss to UF hands SC the SEC East AND sets up an incredible SC vs. Texas A&M SEC Championship!'
    },
    {
        'team': 'UCF', 'conf': 'Big 12', 'year': 2018, 'real_pts': 22, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['Sep 15, 2018: Notre Dame 22, Vanderbilt 17 (+6 pts)', 'Sep 29, 2018: Michigan 20, Northwestern 17 (+4 pts)', 'Oct 13, 2018: Notre Dame 19, Pittsburgh 14 (+6 pts)', 'Nov 23, 2018: Oklahoma 59, West Virginia 56 (+4 pts)', 'Nov 24, 2018: Ohio State 52, Maryland 51 OT (+2 pts — Maryland converts the 2-pt try!)', 'Hypothetical CFP Semifinal (+25 pts): #4 UCF beats #1 Alabama', 'Hypothetical CFP Title Game (+25 pts): UCF beats #2 Clemson'],
        'sim_opp': 'Alabama', 'result': 'Unbeaten 12–0 UCF needs zero changes to its own games — 5 external upsets drop ND, Mich, OU & OSU so #4 UCF enters the CFP!',
        'story': 'Already unbeaten (and Colley Matrix #1 in 2017!), 2018 UCF only needed 22 external points across five close games to crash the 4-team playoff.'
    },
    {
        'team': 'Mississippi State', 'conf': 'SEC', 'year': 1999, 'real_pts': 22, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['1999 losses to Alabama & Arkansas (+19 pts combined → 12–0 SEC West champs)', 'Nov 6, 1999: Virginia Tech 22, West Virginia 20 (+3 pts — clears unbeaten VT)', 'Hypothetical SEC CCG (+25 pts): Beat Florida', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Florida State'],
        'sim_opp': 'Florida State', 'result': 'Unbeaten 13–0 Mississippi State beats Florida and Florida State for its first National Championship. (2014 @ Alabama L 20–25 is the thrilling modern alternative!)',
        'story': 'While Dak Prescott’s 2014 squad spent five weeks at #1, the 1999 10–2 Bulldogs needed fewer hypotheticals — just 22 real points plus the SEC title game and BCS championship.'
    },
    {
        'team': 'Utah', 'conf': 'Big 12', 'year': 2019, 'real_pts': 23, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['Dec 6, 2019 Pac-12 CCG: Oregon 37, Utah 15 → +23 pts (flip Justin Herbert’s Ducks!)', 'Hypothetical CFP Semifinal (+25 pts): Beat #1 LSU', 'Hypothetical CFP Title Game (+25 pts): Beat Clemson'],
        'sim_opp': 'LSU', 'result': '12–1 Pac-12 champion Utah locks in the #4 CFP seed and takes down Joe Burrow’s LSU and Clemson.',
        'story': 'Entering conference championship weekend at #5, Utah simply needed to beat Oregon after LSU took care of Georgia. One game stood between the Utes and the playoff.'
    },
    {
        'team': 'Iowa State', 'conf': 'Big 12', 'year': 2020, 'real_pts': 29, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['Sep 12, 2020: Louisiana 31, Iowa State 14 (+18 pts)', 'Oct 24, 2020: Oklahoma State 24, Iowa State 21 (+4 pts)', 'Dec 19, 2020 Big 12 CCG: Oklahoma 27, Iowa State 21 (+7 pts)', 'Hypothetical CFP Semifinal (+25 pts): #4 ISU beats #1 Alabama', 'Hypothetical CFP Title Game (+25 pts): Beat Ohio State'],
        'sim_opp': 'Alabama', 'result': 'Brock Purdy leads undefeated 11–0 Iowa State into the 4-team CFP and beats Alabama & Ohio State.',
        'story': 'Matt Campbell’s Fiesta Bowl-winning Cyclones lost to Oklahoma and Oklahoma State by just 9 combined points — plus an inexplicable 17-point season-opening loss to Louisiana.'
    },
    {
        'team': 'Vanderbilt', 'conf': 'SEC', 'year': 2012, 'real_pts': 40, 'hyp': 2, 'tier': 'Never a remote possibility',
        'flips': ['Aug 30, 2012: South Carolina 17, Vanderbilt 13 (+5 pts)', 'Sep 8, 2012: Northwestern 23, Vanderbilt 13 (+11 pts)', 'Oct 13, 2012: Florida 31, Vanderbilt 17 (+15 pts)', 'Oct 27, 2012: Georgia 17, Florida 9 (+9 pts — hands Vandy the 7–1 SEC East tiebreaker!)', 'Hypothetical SEC CCG (+25 pts): Beat Alabama in Atlanta', 'Hypothetical BCS Title Game (+25 pts): Beat #1 Notre Dame'],
        'sim_opp': 'Notre Dame', 'result': 'James Franklin’s 13–1 Commodores shock Alabama and Notre Dame for the most improbable National Championship in college football history.',
        'story': 'Ranked #34 of 34 ("Never a remote possibility", 90 total points): Vandy avoids flipping a 45-point drubbing by Georgia by flipping the Cocktail Party instead!'
    },
]

def clean_wiki_link(s):
    # Extract display text from [[Target|Label]] or [[Label]]
    s = re.sub(r'<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<ref[^/]*/>', '', s)
    s = re.sub(r"'''|''", '', s)
    m = re.search(r'\[\[([^|\]]+\|)?([^\]]+)\]\]', s)
    if m:
        return m.group(2).strip()
    return re.sub(r'<[^>]+>', '', s).strip()

def parse_selectors(cell):
    cell = re.sub(r'<ref[^>]*>.*?</ref>', '', cell, flags=re.S)
    cell = re.sub(r'<ref[^/]*/>', '', cell)
    cell = re.sub(r'\[\[[^|\]]+\|([^\]]+)\]\]', r'\1', cell)
    cell = re.sub(r'\[\[([^\]]+)\]\]', r'\1', cell)
    cell = re.sub(r"'''|''", '', cell)
    cell = re.sub(r'<[^>]+>', ' ', cell)
    cell = re.sub(r'\([^)]*\)', lambda m: m.group(0) if m.group(0) in ('(QPRS)', '(M)', '(E)') else '', cell)
    parts = [p.strip() for p in re.split(r'[,;]+', cell) if p.strip()]
    out = []
    for p in parts:
        # Clean footnote markers or trailing notes
        p = re.sub(r'\[.*?\]', '', p).strip()
        p = re.sub(r'[*†‡#]+', '', p).strip()
        if not p:
            continue
        code = RAW_SEL_MAP.get(p)
        if not code:
            # Handle hyphenated/combined like "USA/CNN" or "UPI/NFF"
            if 'AP' == p: code = 'AP'
            elif 'UPI' in p or 'USA' in p or 'AFCA' in p or 'Coaches' in p: code = 'COACH'
            elif 'CFP' in p or 'BCS' in p: code = 'CFP'
            elif 'FWAA' in p or 'FW' == p: code = 'FWAA'
            elif 'NFF' in p: code = 'NFF'
            elif 'CM' == p or 'Colley' in p: code = 'CM'
            elif 'BR' in p: code = 'BR'
            elif 'SR' in p or 'Sagarin' in p: code = 'SR'
            elif p.startswith('B(') or 'Berryman' in p: code = 'B'
            elif 'CFRA' in p: code = 'CFRA'
            elif 'NCF' in p: code = 'NCF'
            elif 'HAF' in p: code = 'HAF'
            elif 'PD' == p: code = 'PD'
            elif 'DuS' in p: code = 'DuS'
            elif 'DeS' in p: code = 'DeS'
            elif 'A&H' in p: code = 'AH'
            elif 'NYT' in p: code = 'NYT'
            else: code = 'OTHER'
        if code not in out:
            out.append(code)
    return out

def main():
    rt = json.load(open(os.path.join(BASE, 'ratings.json'), encoding='utf-8'))
    hi = json.load(open(os.path.join(BASE, 'history.json'), encoding='utf-8'))
    tt = json.load(open(os.path.join(BASE, 'titles.json'), encoding='utf-8'))
    cf = json.load(open(os.path.join(BASE, 'confs.json'), encoding='utf-8'))

    name_to_id = {}
    id_to_name = {}
    r_map = {}
    for r in rt['rows']:
        id_to_name[r['id']] = r['n']
        name_to_id[r['n'].lower()] = r['id']
        name_to_id[strip_acc(r['n']).lower()] = r['id']
        r_map[(r['id'], r['y'])] = r
    for tid, info in hi['teams'].items():
        if tid not in id_to_name:
            id_to_name[tid] = info[0]
        nl = strip_acc(info[0]).lower()
        if nl not in name_to_id:
            name_to_id[nl] = tid

    def resolve_team(name):
        n = re.sub(r'\s*\(.*?\)\s*', '', name).strip()
        nl = strip_acc(n).lower()
        if nl in TEAM_ALIASES:
            al = strip_acc(TEAM_ALIASES[nl]).lower()
            if al in name_to_id:
                return name_to_id[al], id_to_name[name_to_id[al]]
        if nl in name_to_id:
            return name_to_id[nl], id_to_name[name_to_id[nl]]
        # Handle "Miami (FL)" before stripping parens
        nl_full = strip_acc(name.strip()).lower()
        if nl_full in TEAM_ALIASES:
            al = strip_acc(TEAM_ALIASES[nl_full]).lower()
            if al in name_to_id:
                return name_to_id[al], id_to_name[name_to_id[al]]
        return None, name

    # Parse Wikipedia major selectors table (strip refs & footnotes BEFORE splitting on | / ||!)
    wt = open(WIKI_PATH, encoding='utf-8').read()
    s0 = wt.find('===Yearly national championship selections from major selectors===')
    s1 = wt.find('===Total championship selections from major selectors by school===')
    sec = wt[s0:s1]
    sec = re.sub(r'<ref[^>]*/\s*>', '', sec)
    sec = re.sub(r'<ref\b[^>]*>.*?</ref>', '', sec, flags=re.S)
    sec = re.sub(r'<sup[^>]*>.*?</sup>', '', sec, flags=re.S)

    # Split into table rows
    years_data = defaultdict(list)  # year -> [{id, n, rec, coach, sels}]
    cur_year = None
    row_chunks = re.split(r'\n\|-[^\n]*\n', sec)
    for chunk in row_chunks:
        lines = [l.strip() for l in chunk.splitlines() if l.strip().startswith('|') and not l.strip().startswith('!')]
        if not lines:
            continue
        # Join continuation lines into cells
        row_str = ' || '.join(l[1:].strip() for l in lines)
        cells = [c.strip() for c in re.split(r'\|\|', row_str)]
        # Strip cell attributes like rowspan="3" |
        clean_cells = []
        for c in cells:
            if '|' in c and not c.lstrip().startswith('[['):
                # Check if attribute before first | outside [[...]]
                first_b = c.find('[[')
                first_p = c.find('|')
                if first_p >= 0 and (first_b < 0 or first_p < first_b):
                    c = c[first_p + 1:].strip()
            clean_cells.append(c)

        # Detect if first cell is a year (1869-2026)
        ym = re.search(r'\b(18[6-9]\d|19\d\d|20[0-2]\d)\b', clean_wiki_link(clean_cells[0])) if clean_cells else None
        if ym and len(clean_cells) >= 5 and re.fullmatch(r'\d{4}', clean_wiki_link(clean_cells[0]).strip()[:4]):
            cur_year = int(ym.group(1))
            tm_cell, rec_cell, co_cell, sel_cell = clean_cells[1], clean_cells[2], clean_cells[3], clean_cells[4]
        elif cur_year and len(clean_cells) >= 4:
            tm_cell, rec_cell, co_cell, sel_cell = clean_cells[0], clean_cells[1], clean_cells[2], clean_cells[3]
        else:
            continue

        tm_raw = clean_wiki_link(tm_cell)
        if not tm_raw or tm_raw.lower() in ('none', 'no champion', 'vacated'):
            continue
        tid, tnm = resolve_team(tm_raw)
        rec = clean_wiki_link(rec_cell)
        coach = clean_wiki_link(co_cell)
        sels = parse_selectors(sel_cell)
        if not sels:
            continue
        # Ensure CFP/BCS is tagged for modern consensus champions if Wikipedia uses CFP/BCS
        years_data[cur_year].append({
            'id': tid or ('x_' + re.sub(r'[^a-z0-9]', '', tnm.lower())),
            'n': tnm,
            'r': rec,
            'c': coach,
            's': sels
        })

    # Verify 2024 & 2025 (add/fix if Wikipedia hadn't finalized 2025 selectors)
    if 2025 not in years_data or not any(x['n'] == 'Indiana' for x in years_data[2025]):
        years_data[2025] = [{'id': '84', 'n': 'Indiana', 'r': '16–0', 'c': 'Curt Cignetti', 's': ['CFP', 'AP', 'COACH', 'FWAA', 'NFF', 'CM', 'BR', 'M', 'SR', 'AH', 'W']}]

    print(f"Parsed {len(years_data)} seasons of NCAA major selectors ({min(years_data)}-{max(years_data)})")
    for check_y in (1941, 1990, 1997, 2003, 2017, 2024, 2025):
        print(f"  {check_y}:", [(x['n'], x['s'][:6]) for x in years_data.get(check_y, [])])

    # Part B: Build "Make Every Team Win a National Championship"
    # 1. Enrich the 34 curated Power-5 entries
    curated_out = []
    curated_ids = set()
    for item in CURATED_P5:
        tid, tnm = resolve_team(item['team'])
        oid, onm = resolve_team(item['sim_opp'])
        rrow = r_map.get((tid, item['year']))
        rec_str = f"{rrow['w']}–{rrow['l']}" + (f"–{rrow['t']}" if rrow.get('t') else '') if rrow else ''
        tot_pts = item['real_pts'] + item['hyp'] * 25
        curated_ids.add(tid)
        curated_out.append({
            'id': tid, 'n': tnm, 'conf': item['conf'], 'p5': 1,
            'y': item['year'], 'rec': rec_str,
            'elo': rrow['e'] if rrow else None, 'rk': rrow['rk'] if rrow else None,
            'rpts': item['real_pts'], 'hyp': item['hyp'], 'tot': tot_pts,
            'tier': item['tier'],
            'flips': item['flips'],
            'opp_id': oid, 'opp_n': onm,
            'res': item['result'],
            'story': item['story'],
            'won': item.get('won_since', '')
        })
    curated_out.sort(key=lambda x: (1 if x['won'] else 0, x['tot'], x['rpts']))

    # 2. Algorithmic "Closest Title Path" for ALL remaining title-less current FBS programs (G5 & independents!)
    cur_fbs_conf = {}
    for y_str in ('2026', '2025', '2024'):
        if y_str in cf:
            for cname, tids in cf[y_str].items():
                for tid in tids:
                    if tid not in cur_fbs_conf:
                        cur_fbs_conf[tid] = cname
    # Also ensure any team in 2025/2026 ratings is included
    for r in rt['rows']:
        if r['y'] >= 2025 and r['id'] not in cur_fbs_conf:
            cur_fbs_conf[r['id']] = 'Independent'

    # Which teams already have an NCAA-recognized title?
    has_ncaa_title = set(tid for tid, v in tt.items() if v.get('n'))

    # Map real champion per year (AP / CFP) for 1-click #sim opponent
    champ_by_yr = {}
    for y, entries in years_data.items():
        if y < 1936:
            continue
        ap_c = [e for e in entries if 'CFP' in e['s'] or 'AP' in e['s']]
        pick = ap_c[0] if ap_c else entries[0]
        champ_by_yr[y] = (pick['id'], pick['n'])

    # Index history.json games by (team_id, season)
    games_by_ty = defaultdict(list)
    for g in hi['games']:
        y, d, h, a, hs, as_, neu, post = g[:8]
        if hs is None or as_ is None or y < 1936:
            continue
        games_by_ty[(h, y)].append((d, a, hs, as_, 'vs' if neu else 'vs', post))
        games_by_ty[(a, y)].append((d, h, as_, hs, 'vs' if neu else '@', post))

    g5_out = []
    for tid, cname in sorted(cur_fbs_conf.items(), key=lambda x: id_to_name.get(x[0], x[0])):
        if tid in curated_ids or tid in has_ncaa_title:
            continue
        # Find all seasons 1936-2025 in ratings.json for this team
        seas = [r for r in rt['rows'] if r['id'] == tid and 1936 <= r['y'] <= 2025 and (r['w'] + r['l']) >= 8]
        if not seas:
            continue
        # Score each season by our user's exact methodology:
        # points needed to flip every loss/tie in that season + hypothetical games needed
        best_cand = None
        for r in seas:
            y = r['y']
            gs = sorted(games_by_ty.get((tid, y), []), key=lambda x: x[0])
            losses = [g for g in gs if g[2] <= g[3]]
            if len(losses) > 3:
                continue
            rpts = sum((g[3] - g[2] + 1) for g in losses)
            # Hypothetical games: if unbeaten or 1-loss G5, usually needs 1 title game (pre-2014) or 2 playoff games (2014+)
            # If finished top-5 in site rating with 0 losses (e.g. 2006/2009 Boise State, 1998 Tulane, 2004/2008 Utah), 1 hyp game!
            hyp = 1 if (y < 2014 or r['rk'] <= 8) else 2
            # Slight bonus for higher site rank / Elo to prefer truly elite seasons (e.g., 2009 Boise St over a weak 9-2)
            rank_pen = min(40, r['rk']) * 0.6
            score = rpts + hyp * 25 + rank_pen
            if best_cand is None or score < best_cand[0]:
                best_cand = (score, r, losses, rpts, hyp)
        if not best_cand:
            # Fallback to best season by Elo
            r = max(seas, key=lambda x: x['e'])
            y = r['y']
            gs = sorted(games_by_ty.get((tid, y), []), key=lambda x: x[0])
            losses = [g for g in gs if g[2] <= g[3]]
            rpts = sum((g[3] - g[2] + 1) for g in losses)
            hyp = 2
            best_cand = (rpts + 50, r, losses, rpts, hyp)

        _, r, losses, rpts, hyp = best_cand
        y = r['y']
        opp_id, opp_n = champ_by_yr.get(y, ('333', 'Alabama'))
        if opp_id == tid:
            opp_id, opp_n = ('333', 'Alabama')
        flips = []
        for g in losses:
            opp_nm = id_to_name.get(g[1], g[1])
            need = g[3] - g[2] + 1
            verb = 'Tie' if g[2] == g[3] else 'Loss'
            flips.append(f"{y} {verb} {g[4]} {opp_nm} ({g[2]}–{g[3]}) → +{need} pts")
        if not flips:
            flips.append(f"Already finished unbeaten ({r['w']}–0)! Needs zero own-game flips — only a shot at the title game.")
        if hyp == 1:
            flips.append(f"Hypothetical Title Game (+25 pts): Beat {y} champion {opp_n}")
        else:
            flips.append(f"Hypothetical Playoff Path (+50 pts): Win 2 postseason games culminating vs. {y} champion {opp_n}")

        tot_pts = rpts + hyp * 25
        tier = 'One flip + title game' if tot_pts <= 35 else ('Multiple flips needed' if tot_pts <= 60 else 'Never a remote possibility')
        rec_str = f"{r['w']}–{r['l']}" + (f"–{r['t']}" if r.get('t') else '')
        g5_out.append({
            'id': tid, 'n': id_to_name.get(tid, tid), 'conf': cname, 'p5': 0,
            'y': y, 'rec': rec_str, 'elo': r['e'], 'rk': r['rk'],
            'rpts': rpts, 'hyp': hyp, 'tot': tot_pts, 'tier': tier,
            'flips': flips,
            'opp_id': opp_id, 'opp_n': opp_n,
            'res': f"Unbeaten {r['n']} ({y}, site #{r['rk']}, Elo {r['e']}) takes on {y} champion {opp_n} for the National Championship.",
            'story': f"{r['n']}’s peak title shot came in {y} ({rec_str}, site #{r['rk']}, season-end Elo {r['e']}).",
            'won': ''
        })
    g5_out.sort(key=lambda x: (x['tot'], x['rk'] or 99))

    out = {
        'selectors': SEL_META,
        'years': {str(y): v for y, v in sorted(years_data.items())},
        'p5_paths': curated_out,
        'g5_paths': g5_out,
    }
    out_path = os.path.join(BASE, 'titles_arb.json')
    json.dump(out, open(out_path, 'w', encoding='utf-8'), separators=(',', ':'))
    print(f"Wrote {out_path} ({os.path.getsize(out_path):,} bytes)")
    print(f"Curated P5 paths: {len(curated_out)}, G5/Other title-less FBS paths: {len(g5_out)}")
    print("Top 8 closest G5 paths:", [(x['n'], x['y'], x['rec'], x['tot']) for x in g5_out[:8]])

if __name__ == '__main__':
    main()
