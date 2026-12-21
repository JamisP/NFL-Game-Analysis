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
