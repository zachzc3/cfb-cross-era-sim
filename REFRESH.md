# Refreshing the college football sim

`scripts/refresh.py` does the work for the current season: results, crowds, polls, playoff rankings, FPI, ratings, Elo and everything built from them. It reads ESPN's public API, so it needs no CollegeFootballData key. It runs from a fresh clone, needs Python 3 and `numpy`, and takes about a minute.

Only these files may change: `history.json`, `pollweeks.json`, `polls.json`, `seasonref.json`, `ratings.json`, `elo.json`, `gprob.json`, `sos.json`, `bowls.json`, `playoff.json`, `rivalries.json`, `schedules.json`, `stadiums.json`, `coaching_trees.json`, the `DATA_V` value in `index.html` and the "data runs through" date in `README.md`.

## 1. Start clean

`git status --short`, then `git pull --ff-only` on `main`. If tracked files have uncommitted changes, stop and report.

## 2. Run it

```
python3 -I scripts/refresh.py
```

Read the last line:

- **`UPDATED`**: go on to step 3.
- **`NOTHING NEW`**: stop and report that. Make no commit.
- **`STOPPED, nothing changed`**: report the message exactly. Don't edit the data by hand or loosen a check to get past it.
- **`SEASON OVER`** (above the last line): publish any update, then report that the weekly schedule can stop, and list the season-end steps under "Not covered".

An update with no new games is normal: ESPN's FPI moves between games.

## 3. Check before committing

- `git diff --stat` lists only the files named above.
- The report says "Records match ESPN's". Any team it lists as an exception must have played in the last three days. (ESPN's team pages leave bowls out of the record, so don't compare with those.)
- Each new game's stadium in the report looks right. Mention any "Corrected" result, "Poll changed" line, or unknown stadium.
- Serve the folder (`python3 -m http.server`) and open it in a real browser at 375 px and at desktop width: the start page, `#elo`, `#ap`, `#bowls`, `#rivalries`, `#conferences`, `#stadiums`. No console errors and no new sideways scrolling (`#rivalries` already scrolls 39 px on phones). A missing `/projects.js` is expected locally; it belongs to the main site. If no browser is available, say the check was not done.

If a check fails, run `git checkout -- .` and report instead of publishing.

## 4. Publish

Stage the changed files by name, commit as "Weekly data refresh: games through <Month D, YYYY>", and push to `main`. If the push is refused, stop and report the exact error. Never force-push, and don't leave the update on another branch without saying so.

Then fetch https://zachzc3.github.io/cfb-cross-era-sim/ every 15 seconds, for up to 5 minutes, until it shows the new `DATA_V`.

## 5. Report

A few plain lines: how many games were added, corrections, poll changes, the date the data runs through, what was checked, whether anything was pushed, whether the live page was confirmed, and anything skipped.

## Not covered

Done by hand, as before: TV audiences, recruiting, the draft, awards and the Heisman, the fan map, coaching changes and `coachtree.json`.

After the season's last game: add the champion to `titles.json`, then rerun `build_playoff.py`, `build_coaching_trees.py` and `build_coachtree.py`. Starting a new season is also by hand (its conferences in `confs.json`, its first games, and the last year in `ratings.py` and `build_playoff.py`).
