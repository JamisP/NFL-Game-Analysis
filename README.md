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

## Betting plan ($50 per week)
`python betting/plan.py site/data.json site/betplan.json` grades earlier picks and adds paper bets for the next unplayed week: moneylines and spreads, giving or taking points. The rules match the NHL plan: win chance = 50% model E + 50% no-vig market, 3% minimum edge, prices from -200 to +200, one bet per game, quarter Kelly on a $500 bankroll, $15 maximum, never more than $50 per week. Games with an unclear starting quarterback are held. When a feed has no spread price, -110 is assumed and marked with * on the page.

`site/betplan.json` is the ledger as well as the page's data, so always run the script on the latest copy. Picks are never changed once written. `refresh/run_daily.py` runs this step. On past games these rules lost money (-9.9% on $1,107 staked, 2025 to 2026 Week 15); the Betting plan tab shows the breakdown.
