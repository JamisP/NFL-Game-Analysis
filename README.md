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
```
pip install pandas pyarrow scikit-learn
# download nflverse files into DATA (pbp_YYYY, games.csv, injuries_YYYY, snap_counts_YYYY, ngs_*, roster_2026, stats/depth files)
python pipeline/build_team_games.py DATA
python pipeline/features.py DATA
python pipeline/model.py DATA OUT
python pipeline/export.py DATA OUT locks   # writes OUT/dashboard.json -> copy to site/data.json
```
`locks/` holds timestamped pregame forecasts. They are never edited after kickoff.
