# Cross-Era College Football Simulator

Pick any two top-division team-seasons from 1869 to 2026 (say, 2019 Alabama vs 2026 Alabama) and simulate the game 10,000 times.

The **Elo by team** tab (`#elo`) charts up to three programs game by game since 1869, with a star at each team's highest Elo and a frown at its lowest. Team logos (`logos/`, 96px PNGs from ESPN's public logo CDN) mark each line's latest point. A ring marks each new head coach (labelled when there's room), the tooltip names the coach, and an Elo-by-coach table gives each coach's record, average and best Elo.

The **Polls** tab (`#ap`) counts how many weeks a team spent at each spot (#1 through #25) in the AP poll (since 1936) or the Coaches Poll (since 1950) over any span of seasons, and ranks every team by weeks at any spot (#1, #7, top 5, top 10 or anywhere in the poll). Every weekly AP poll and the Coaches Poll from 2001 come from CollegeFootballData (`scripts/fetch_rankings.py`); the 1950–2000 Coaches Poll comes from Wikipedia's yearly rankings articles, every week from 1975 (plus 1970 and 1972) and only the final poll before that. `scripts/build_pollweeks.py` builds `pollweeks.json`. The weekly BCS standings (1998–2013) and the Harris Interactive Poll (2005–2013) come from Wikipedia's yearly rankings articles (`scripts/fetch_bcs.py`) and show up on the Polls tab, Team history's poll card, the Season table and Head to head. Behind a "Show other polls" toggle (off by default) are the Harris Poll and final-only rankings from the same Wikipedia articles: the Litkenhous Ratings (1950–65), the Williamson System (1950), the FWAA poll (1957, 1960, 1984, 1991), the INS poll (1957), the UPI/NFF poll (1991), and the Football News and Sporting News polls (1984). The College Football Playoff committee rankings (2014–) come from CollegeFootballData and appear in the same places. The Polls tab also keeps a poll-points tally: 25 points for each week at #1, down to 1 for #25, added up per team for the AP poll, the Coaches Poll, the Harris Poll, the BCS standings and the CFP rankings.

The **Blue bloods** tab (`#bb`) places every program by its weeks ranked (across) and its weeks in the top 10, top 5 or at #1 (up) in the AP poll, the Coaches Poll or both added together, over any span from 1936 on. Switch it to Elo (seasons finishing in the Elo top 25, and in the top 10, top 5 or at #1) or Wins (wins across; win %, seasons with 1 loss or fewer, or unbeaten seasons up) to cover every season from 1869. Press play to slide a 5, 10 or 20-season window through the years, or to grow from 1936 to now a season at a time, and watch programs rise and fall. The Blue Blood Index has its own seasons (any span from 1869 on, all-time by default) and by default counts everything: national titles (25%), wins (15%), win percentage above .500 (10%), seasons in the Elo top 25 (10%) and top 5 (10%), Elo points (10%), and weeks ranked and poll points (10% each), with the polls' share scaled to the seasons that had a poll and the rest moved to the Elo parts. Sliders change how much each part counts, with presets for most wins, best win %, most titles, Elo only and polls only. On the Blue bloods tab, wins and records also count games the game data lacks: seasons a program spent outside the top division and early games against small colleges, read from each program's Wikipedia seasons list (`scripts/fetch_seasons.py`, then `scripts/build_seasons.py` writes `seasonsx.json`). They count only up to a program's last top-division season, so the Ivy League stops after 1981, and a list is used only when it agrees with our own records in at least 85% of the seasons since 1950 we both have. Vacated wins count by default, as everywhere on the site; the "Count wins the NCAA later vacated or forfeited" switch makes records follow the NCAA's official ones there: vacated wins come off, using Wikipedia's *List of vacated games in NCAA Division I FBS football*, and NCAA-ordered forfeits (Alabama's 1993 season) count as losses for the forfeiting team and wins for its opponents (`scripts/build_vacated.py` writes `vacated.json`). Switched to "Same as the chart", it scores each program for the seasons shown: NCAA-recognized national titles (25%), weeks ranked (15%), weeks in the top 5 (15%), wins (15%), weeks at #1 (10%), poll points (10%) and win percentage above .500 (10%), each measured against the leader in that part; titles, wins and records from 1869–1935 count when the seasons start in 1936. The eras chart (1869 on) has two views. Blue bloods use a long memory: every season counts, but half as much 20 seasons later. Dominance adds up only the last 10 seasons. Either can be measured by national titles and top-10 finishes in the site rating, poll points, wins, season-end Elo above 1500, or all four averaged as shares of each season's leader. A program is in when it is among the 8 best with at least 40% of the leader's score. A map places each season's programs with status at their home stadiums (`teamloc.json`, built by `scripts/build_teamloc.py` from `history.json`), greys out the former ones, counts them by Census region, and tracks their center (the average location, smoothed over 5 seasons) from 1869 to now; press play to watch it move.

The **Team history** tab (`#team`) covers every game involving a top-division team since 1869: records by any span of seasons (slider, or one tap for a coaching era such as the Kelly era), season-by-season wins and losses, AP poll history (final, preseason, high and low each season, from [College Poll Archive](https://www.collegepollarchive.com/)), points scored and allowed by season, average home attendance by season (true home games at the team's main stadium only), the biggest road draws (how much a visitor lifts the host's crowd over its other home games), maps of opponents and stadiums (colored by record or by head coach), every opponent's series record, and game-by-game series detail.

The **Coaches** tab (`#coach`) compares up to three head coaches: records, bowl and playoff results, record against AP-ranked teams, final AP finishes, their best teams by the site's rating, a chart of career wins or team rating by career or calendar year, every game their teams played against each other, and a season-by-season list. Coaches come from each season's Wikipedia article (the first-listed coach gets the whole season).

The **Season** tab (`#season`) re-ranks any season from 1869 to 2026 with the site's points rating. Change the score of any game and the whole season re-ranks at once; replay the season 2,000 times to see how often each team comes out on top. The final AP poll (from 1936), the CFP rankings (from 2014) and ESPN's FPI (from 2005) sit alongside for comparison. FPI itself can't be recomputed after an edit, so what-ifs use the site's own ratings.

The **No overtime** switch turns every game that went to overtime into a tie at the score after regulation, then re-ranks the season (and replays it with ties allowed). Overtime games are found from quarter-by-quarter scores, which the data has from 2001 (partly) and 2002 on, so it can't be shown for 1996–2000. Replays of seasons before 1996 now allow ties too, as the games did then.

At the bottom of the Season tab, **Try another era's postseason** keeps a season's real regular season (plus any scores you changed) and crowns the champion another era's way: the old bowl system with its classic tie-ins and a poll-style final ranking, a BCS #1 vs #2 title game, or a 4, 8, 12, 16 or 24-team playoff (optionally with automatic bids for the top five conference champions). Play it once, or simulate it 5,000 times for each team's title odds. Teams are ranked to pick the field like the polls: the rating minus 5 points per loss, the weighting that best matches the real final AP polls.

Open `index.html` through a local server (it loads `ratings.json`, `elo.json`, `history.json`, `seasonref.json`, `confs.json`, `coaches.json` and `states.json`):

```
python -m http.server 8000
```

## Data

Game data comes from [CollegeFootballData.com](https://collegefootballdata.com). To rebuild it you need a free API key saved in a local file (never commit it; `*.key` is git-ignored):

```
python scripts/fetch_cfbd.py cfbd.key cfbd_raw
python scripts/build_cfbd.py cfbd_raw . games_by_season
python scripts/ratings.py games_by_season ratings.json 1869
python scripts/fetch_ref.py cfbd.key cfbd_raw/teams.json seasonref.json
python scripts/fetch_wiki.py history.json cfbd_raw/teams.json wiki_raw
python scripts/build_wiki.py . wiki_raw/pages.jsonl census   # 2023 Census Gazetteer place file
```

National titles show as trophies on every tab: gold for champions on the NCAA's FBS list ([ncaa.com/history/football/fbs](https://www.ncaa.com/history/football/fbs)), bronze for titles a school claims that the NCAA list leaves out (the "Claims by school" table of Wikipedia's *College football national championships in NCAA Division I FBS*). `scripts/build_titles.py` builds `titles.json`.

Each season's Wikipedia team article ("1990 Notre Dame Fighting Irish football team") adds what CollegeFootballData lacks: the stadium and city of older games, attendance, both teams' AP ranks going into each game, and the head coach. Scores always come from CollegeFootballData; Wikipedia games are matched to them by date and score. Games with no stadium in either source are mapped to the home team's current stadium. Wikipedia text is CC BY-SA. Records count results as played on the field (vacated wins still count). Base map: U.S. Census via [us-atlas](https://github.com/topojson/us-atlas).

## How the ratings are built

- `scripts/ratings.py <games_dir> ratings.json` builds two ratings per team-season, and writes `elo.json` (every team's Elo after every game) next to it:
  - **Points rating**: per-season ridge fit of points scored and allowed, adjusted for opponent and home field, with margins capped at 38. Gives offense, defense and net ratings (points vs an average FBS team).
  - **Elo**: margin-aware Elo carried across seasons (each team starts at 1500 when it first appears, 1/3 regression to the mean each offseason), converted to points using real margins since 1950.

The simulation draws margins from a normal distribution around the projected spread, with the residual spread of real results since 1950 (~13.9 points).

## Caveat

Every rating measures a team against the rest of the top division that same season, so cross-era comparisons assume the average FBS team stayed equally good. The further apart two eras are, the shakier that gets. 2026 data runs through games of November 29, 2026.
