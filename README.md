# NFL Game Intelligence

NFL game prediction model and dashboard, the football counterpart of [NHL-Daily-Game-Analysis](https://github.com/JamisP/NHL-Daily-Game-Analysis). It uses only free data from [nflverse](https://github.com/nflverse/nflverse-data/releases).

## Models
- **A: Traditional.** Elo, points form, turnover margin and win percentage.
- **B: Efficiency.** Opponent-adjusted EPA per play, success rate, turnover rate and special teams.
- **C: Matchups + QB.** Pass offense vs pass defense, pass rush vs protection (sack rate), explosive plays, and the expected starting QB's rating.
- **D: Context.** Rest, travel, time zones, weather, injury load and QB changes.
- **E: Ensemble (main).** Uses every input above.

The coefficients were fit on 2013–2024 and then frozen. The 2025–26 holdout (491 games) gives Brier 0.218 for E against 0.210 for the no-vig closing market.

## Run
The simplest way is the standalone refresh: `python refresh/run_daily.py` (see [refresh/README.md](refresh/README.md)). The individual steps:
```
pip install pandas pyarrow scikit-learn
# download nflverse files into DATA (pbp_YYYY, games.csv, injuries_YYYY, snap_counts_YYYY, ngs_*, roster_2026, stats/depth files)
python pipeline/build_team_games.py DATA
python pipeline/features.py DATA
python pipeline/model.py DATA OUT
python pipeline/export.py DATA OUT locks   # writes OUT/dashboard.json -> copy to site/data.json
```
## Dashboard (Beta layout, Dec 2026)
`site/index.html` is the Beta layout of the dashboard:
- **Today:** each game's win chance with the three things pushing the model hardest, a scorecard of forecasts locked before kickoff against the betting market, quarterback scenarios (what happens if a listed QB sits), and a test of which factors really help.
- **Game page** (`#game-<id>`): a one-paragraph verdict and the top 3 reasons, the other side's case, then the detailed tabs.
- **How the model works** (`#how-<tab>`): every accuracy, method and data tab from v1.0.

It is built from the files in `site/beta/` (`python3 site/beta/build.py`) and still reads `site/data.json` and `site/availability.json`, so a data refresh only needs to replace those files.

## Rosters and injury reports
```
python pipeline/play_rates.py DATA            # once a season: how often listed players play, by status + practice (2016-2025)
python pipeline/injury_backtest.py DATA       # optional: does injury load add anything beyond the market?
python pipeline/availability.py DATA OUT      # each refresh: OUT/availability.json -> copy to site/availability.json
```
`availability.py` needs `injuries_2026`, `roster_weekly_2026`, `depth_charts_2026` and `snap_counts_2026` from nflverse plus `games.csv`. It builds, for all 32 teams: active / reserve-IR / practice-squad counts, roster moves since each team's previous week, depth-chart starters, and every player on the current injury report with practice participation, game status, usual snap share, next man up and a chance to play taken from 2016-2025 history. It also writes a timestamped `injury_report_<season>_wk<NN>_<time>.csv` so the report can be followed through the week. Refresh it on practice-report days (Wednesday to Friday afternoons, Eastern). Model E is unchanged: it still counts only regulars listed Out or Doubtful.

`locks/` holds timestamped pregame forecasts. They are never edited after kickoff.

### Second, near-kickoff lock
Each week has two locks. `locks/<season>_wk<NN>.csv` is made on Tuesday by `export.py`. `locks/<season>_wk<NN>_final.csv` is made about 80 minutes before each kickoff window (Thursday, Saturday, Sunday 1 PM, Sunday 4 PM, Sunday night, Monday) with the confirmed starting QBs:
```
python refresh/fetch_data.py --season 2026     # fresh data (or NFL_DATA=... for another folder)
python pipeline/build_team_games.py DATA       # relock.py reads its output
python experiments/relock.py DATA locks/2026_wk17_final.csv starters.json
```
`starters.json` maps each game in the window to its starters' gsis ids and where they were confirmed: `{"2026_17_X_Y": {"home": "00-...", "away": "00-...", "source": "..."}}`. Take the ids from `roster_weekly_<season>.parquet` and confirm them against the final injury report and news; the QB names in `games.csv` are often stale. The script uses the frozen model E, adds only games that have not kicked off, and never changes a row already written. The final file has a `qb_source` column in place of `injury_report_week`; join the two locks on `game_id`.
