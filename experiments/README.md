# Experiments

Backtests for the weekly model reviews. They read the production code but never change it, the frozen coefficients or `locks/`.

```
python pipeline/build_team_games.py DATA
python experiments/build_variants.py DATA base qb_known qb_rule_delta no_status no_garbage no_fumbles ewma05 ewma12 qbk200 qbk800
python experiments/backtest.py DATA experiments/backtest_2026wk15.json
```

`qb_known` uses the QB who actually started, taken from play-by-play, so it shows what a lock made with confirmed starters would gain. It is not usable for a lock made before starters are known.

`relock.py` makes the second, near-kickoff lock with confirmed starting QBs (`locks/2026_wk16_final.csv` for week 16). It uses the frozen model E, only adds games that have not kicked off, and never changes an existing row.

`backtest_scores.py` tests changes to the projected total and team scores (weather taken from play-by-play, confirmed QB, pace and others). Run it after `build_variants.py`: `python experiments/backtest_scores.py DATA experiments/backtest_scores_2026wk15.json`.
