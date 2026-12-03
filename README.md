# Cross-Era College Football Simulator

Pick any two FBS team-seasons from 2005 to 2026 (say, 2019 Alabama vs 2026 Alabama) and simulate the game 10,000 times.

The **Elo by team** tab (`#elo`) charts up to three programs game by game since 2005, with a star at each team's highest Elo and a frown at its lowest. Team logos (`logos/`, 96px PNGs from ESPN's public logo CDN) mark each line's latest point.

The **Team history** tab (`#team`) covers every game involving a top-division team since 1869: records by any span of seasons (slider), season-by-season wins and losses, maps of opponents and stadiums, every opponent's series record, and game-by-game series detail.

Open `index.html` through a local server (it loads `ratings.json`, `elo.json`, `history.json` and `states.json`):

```
python -m http.server 8000
```

## Data

Game data comes from [CollegeFootballData.com](https://collegefootballdata.com). To rebuild it you need a free API key saved in a local file (never commit it; `*.key` is git-ignored):

```
python scripts/fetch_cfbd.py cfbd.key cfbd_raw
python scripts/build_cfbd.py cfbd_raw . games_2005_2026
python scripts/ratings.py games_2005_2026 ratings.json
```

Older games often have no recorded stadium; home and away games without one are mapped to the home team's current stadium. Records count results as played on the field (vacated wins still count). Base map: U.S. Census via [us-atlas](https://github.com/topojson/us-atlas).

## How the ratings are built

- `scripts/ratings.py <games_dir> ratings.json` builds two ratings per team-season, and writes `elo.json` (every team's Elo after every game) next to it:
  - **Points rating**: per-season ridge fit of points scored and allowed, adjusted for opponent and home field, with margins capped at 38. Gives offense, defense and net ratings (points vs an average FBS team).
  - **Elo**: margin-aware Elo carried across seasons (start 1500 in 2005, 1/3 regression to the mean each offseason), converted to points using real margins from 2008 on.

The simulation draws margins from a normal distribution around the projected spread, with the residual spread of real results (~14.3 points).

## Caveat

Every rating measures a team against the rest of FBS that same season, so cross-era comparisons assume the average FBS team stayed equally good. 2026 data runs through games of November 29, 2026.
