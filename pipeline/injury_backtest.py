"""Does injury load add anything the betting market has not already priced in?

Usage: python pipeline/injury_backtest.py DATA [FIRST LAST]   (needs play_rates.csv first)
For each regular-season game it sums, per team, the snap share of non-QB players on the final injury report
(share = average of the player's previous 3 games with snaps that season), two ways:
  od  : regulars listed Out or Doubtful count in full (what model E uses today)
  exp : every listed player counts by share x (1 - historical chance he plays, given status and practice)
Then it tests the home-minus-away difference (a) alone, (b) on top of the no-vig moneyline, (c) against the spread.
Writes pipeline/injury_backtest.json.
"""
import sys, os, json, pandas as pd, numpy as np
import statsmodels.api as sm
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from play_rates import name_key, practice_code
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nfldata'
Y0, Y1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (2016, 2025)
HERE = os.path.dirname(os.path.abspath(__file__))
rates = pd.read_csv(f'{HERE}/play_rates.csv', keep_default_na=False); RATE = {(r.game_status, r.practice): r.p_play for r in rates.itertuples()}

inj = pd.concat([pd.read_parquet(f'{D}/injuries_{y}.parquet') for y in range(Y0, Y1 + 1)])
sn = pd.concat([pd.read_parquet(f'{D}/snap_counts_{y}.parquet') for y in range(Y0, Y1 + 1)])
inj = inj[(inj.game_type == 'REG') & (inj.position != 'QB')].copy(); sn = sn[sn.game_type == 'REG'].copy()
inj['k'] = inj.full_name.map(name_key); sn['k'] = sn.player.map(name_key)
sn['sh'] = sn.offense_pct.fillna(0) + sn.defense_pct.fillna(0)
hist = {key: d[['week', 'sh']].values for key, d in sn[sn.sh > 0].sort_values('week').groupby(['season', 'team', 'k'])}
def prior(s, t, k, w):
    a = hist.get((s, t, k))
    if a is None: return 0.0
    a = a[a[:, 0] < w][-3:]
    return float(a[:, 1].mean()) if len(a) else 0.0
rows = []
for r in inj.itertuples():
    sh = prior(r.season, r.team, r.k, r.week)
    gs = r.report_status if isinstance(r.report_status, str) and r.report_status != 'Note' else 'None'
    pp = RATE.get((gs, practice_code(r.practice_status)), RATE.get((gs, 'ANY'), 0.9))
    rows.append((r.season, r.week, r.team, sh if (gs in ('Out', 'Doubtful') and sh >= .5) else 0.0, sh * (1 - pp)))
x = pd.DataFrame(rows, columns=['season', 'week', 'team', 'od', 'exp']).groupby(['season', 'week', 'team']).sum()

gm = pd.read_csv(f'{D}/games.csv')
gm = gm[gm.season.between(Y0, Y1) & (gm.game_type == 'REG') & gm.home_moneyline.notna() & gm.result.notna() & (gm.result != 0)].copy()
mp = lambda ml: np.where(ml < 0, -ml / (-ml + 100), 100 / (ml + 100))
ph, pa = mp(gm.home_moneyline), mp(gm.away_moneyline); gm['mkt'] = ph / (ph + pa)
y = (gm.result > 0).astype(int); lm = np.log(gm.mkt / (1 - gm.mkt)); ats = gm.result - gm.spread_line
res = dict(seasons=f'{Y0}-{Y1}', games=int(len(gm)), tests=[])
for c, label in [('od', 'Out/Doubtful regulars (model E today)'), ('exp', 'Expected snaps lost (all statuses x play rates)')]:
    dd = np.array([x[c].get((s, w, h), 0) - x[c].get((s, w, a), 0) for s, w, h, a in zip(gm.season, gm.week, gm.home_team, gm.away_team)])
    alone = sm.Logit(y, sm.add_constant(pd.DataFrame({c: dd}, index=gm.index))).fit(disp=0)
    withm = sm.Logit(y, sm.add_constant(pd.DataFrame({'mkt': lm, c: dd}, index=gm.index))).fit(disp=0)
    a2 = sm.OLS(ats, sm.add_constant(pd.DataFrame({c: dd}, index=gm.index))).fit()
    res['tests'].append(dict(key=c, label=label, mean_team_load=round(float(x[c].mean()), 2),
                             alone_coef=round(float(alone.params[c]), 3), alone_p=round(float(alone.pvalues[c]), 4),
                             with_market_coef=round(float(withm.params[c]), 3), with_market_p=round(float(withm.pvalues[c]), 3),
                             ats_pts=round(float(a2.params[c]), 2), ats_p=round(float(a2.pvalues[c]), 3)))
json.dump(res, open(f'{HERE}/injury_backtest.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
