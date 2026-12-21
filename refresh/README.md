# Standalone refresh

Runs the NFL refresh with plain Python on any computer (Windows, Mac, Linux) or in GitHub Actions. No Claude needed.

```
pip install -r requirements.txt
python refresh/run_daily.py                  # download data, rerun the model, lock the upcoming week, refresh availability
python refresh/run_daily.py --availability   # rosters and injury report only (Wednesday to Friday afternoons, Eastern)
python refresh/run_daily.py --skip-download  # re-run with the data already in data/
```

- `fetch_data.py` downloads the nflverse files (play-by-play, injuries and snap counts 2012 on, current rosters, depth charts, Next Gen Stats, schedule). Past seasons are downloaded once (about 320 MB); current-season files every run. Set `NFL_DATA` to keep them elsewhere.
- The model refresh runs `build_team_games.py`, `features.py`, `model.py` and `export.py`, then copies the results to `site/data.json` and `site/eval.json`. `export.py` adds the upcoming week's forecasts to `locks/<season>_wk<NN>.csv` and never changes a game already locked.
- The availability refresh writes `site/availability.json` and keeps a timestamped `availability/injury_report_*.csv` (append-only).

A full run takes about a minute after the first download. Model coefficients stay frozen; nothing here retunes them.

## One-time setup
Earlier weeks' lock files and injury-report snapshots were saved in Claude's project storage. Copy them into `locks/` and `availability/` once so the scorecard keeps its full history.

Each new season, pass `--season` (or set `SEASON`) and update the hard-coded 2026 references in `pipeline/` (season ranges in `build_team_games.py` and `features.py`, current-season filters in `export.py`).

## Running it on GitHub Actions
`.github/workflows/refresh.yml` runs the refresh on GitHub's servers on a schedule (Eastern time), commits the new data files and forecasts back to `main`, and then `pages.yml` republishes the dashboard.

Setup, once (Settings tab of this repo):
1. **Actions > General > Workflow permissions:** choose "Read and write permissions" so the workflow can commit results.
2. **Pages:** set Source to "GitHub Actions". Then under **Secrets and variables > Actions > Variables**, add `PAGES_ENABLED` = `true`. The dashboard is then live at `https://jamisp.github.io/<repo name>/` and updates after every run.
3. Copy in the one-time setup files listed above, then test with **Actions > (this workflow) > Run workflow**.
4. When the test run looks right, add the variable `REFRESH_ENABLED` = `true` to turn the schedule on, and turn off the matching Claude scheduled task so the two don't both run.

Delete `REFRESH_ENABLED` (or set it to anything else) to pause the schedule. GitHub can start scheduled runs a few minutes late at busy times.
