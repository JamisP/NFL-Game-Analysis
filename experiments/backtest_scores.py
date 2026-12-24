"""Chronological backtest of the projected total and the projected team scores. Does not touch production or the locks.

Usage: python experiments/backtest_scores.py DATA OUT.json     (needs DATA/exp/base and DATA/exp/qb_known, see build_variants.py)
Walk-forward: each season 2018-2026 is predicted by ridge models fit on 2013..season-1, scored on the same games.
Intervals are bootstraps over weeks. Weather is what was observed at the game, so it slightly flatters a real forecast.
"""
import sys, os, re, json, warnings, numpy as np, pandas as pd
from collections import defaultdict
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
warnings.filterwarnings('ignore')
D, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(f'{HERE}/../pipeline/model.py').read()
BLOCK = SRC[SRC.index("f = f[f.season >= 2013]"):SRC.index("NAMES = {")]      # production feature definitions

def table(v):
    ns = dict(f=pd.read_parquet(f'{D}/exp/{v}/features.parquet'), np=np, pd=pd); exec(BLOCK, ns)
    return ns['f'].set_index('game_id').sort_index(), ns['SETS']['E']

f, E = table('base'); k, _ = table('qb_known')

# ---- weather from the play-by-play description, which is complete when games.csv is not ----
w = pd.concat([pd.read_parquet(f'{D}/pbp_{y}.parquet', columns=['game_id', 'weather']).groupby('game_id').weather.first() for y in range(2013, 2027)])
def num(rx, s):
    m = re.search(rx, s, re.I) if isinstance(s, str) else None
    return float(m[1]) if m else np.nan
f['w_temp'] = f.index.map(w.map(lambda s: num(r'Temp:\s*(-?\d+)', s)))
f['w_wind'] = f.index.map(w.map(lambda s: num(r'Wind:[^,]*?(\d+)\s*mph', s)))
f['w_wet'] = f.index.map(w.map(lambda s: float(bool(re.search(r'rain|snow|shower|drizzl|flurr', s, re.I))) if isinstance(s, str) else 0.0))
f['indoor'] = f.roof.isin(['dome', 'closed']).astype(float); out = 1 - f.indoor
f['cold2'] = (40 - f.w_temp.fillna(55)).clip(lower=0) / 10 * out; f['windy2'] = (f.w_wind.fillna(8) - 8).clip(0, 25) / 5 * out; f['wet2'] = f.w_wet.fillna(0) * out

# ---- pace: smoothed offensive plays per team-game, own offense and opponent defense, known before kickoff ----
tg = pd.read_parquet(f'{D}/team_games.parquet').set_index(['game_id', 'team']).plays
off, dfn = defaultdict(lambda: 63.0), defaultdict(lambda: 63.0); pace = {}
for r in f.reset_index().sort_values(['gameday', 'gametime', 'game_id']).itertuples():
    pace[r.game_id] = off[r.home] + off[r.away] + dfn[r.home] + dfn[r.away]
    for t, o in ((r.home, r.away), (r.away, r.home)):
        n = tg.get((r.game_id, t))
        if n is not None:
            off[t] += 0.08 * (n - off[t]); dfn[o] += 0.08 * (n - dfn[o])
f['pace'] = pd.Series(pace)

f['sum_pts'] = f.pf_h + f.pa_a + f.pf_a + f.pa_h
f['sum_epa'] = f.off_epa_h + f.def_epa_a + f.off_epa_a + f.def_epa_h
for s in ('sr', 'expl', 'sack_rate', 'to_rate'): f[f'sum_{s}'] = sum(f[f'{a}_{s}_{b}'] for a in ('off', 'def') for b in 'ha')
f['qb_sum'] = f.qbr_h + f.qbr_a; f['qbchg_sum'] = f.qbchg_h + f.qbchg_a
f['qbk_sum'] = k.qbr_h + k.qbr_a; f['qbkchg_sum'] = k.qbchg_h + k.qbchg_a; f['qbkdelta_sum'] = k.qbdelta_h + k.qbdelta_a
f['inj_off_sum'] = f.inj_off_h + f.inj_off_a; f['inj_def_sum'] = f.inj_def_h + f.inj_def_a
f['fav'] = f.elo_d.abs()
f = f[f.home_score.notna() & f.total_line.notna() & f.spread_line.notna()].copy()
f['tot'] = f.home_score + f.away_score; f['mar'] = f.home_score - f.away_score
PROD = ['sum_pts', 'sum_epa', 'cold', 'windy', 'indoor']
WX = ['cold2', 'windy2', 'wet2']; NEW = [c for c in PROD if c not in ('cold', 'windy')] + WX
QB = ['qb_sum', 'qbchg_sum']; QBK = ['qbk_sum', 'qbkchg_sum', 'qbkdelta_sum']
SETS = {
    'production': PROD, 'weather repaired': NEW, 'QB rating, expected QB': PROD + QB, 'QB rating, confirmed QB': PROD + QBK,
    'pace': PROD + ['pace'], 'more efficiency stats': PROD + ['sum_sr', 'sum_expl', 'sum_sack_rate', 'sum_to_rate'],
    'injuries': PROD + ['inj_off_sum', 'inj_def_sum'], 'division and mismatch': PROD + ['div', 'fav'],
    'weather + confirmed QB': NEW + QBK, 'weather + confirmed QB + pace': NEW + QBK + ['pace'],
    'everything': NEW + QBK + ['pace', 'sum_sr', 'sum_expl', 'sum_sack_rate', 'sum_to_rate', 'inj_off_sum', 'inj_def_sum', 'div', 'fav'],
}
def walk(cols, y, alpha):
    p = pd.Series(index=f.index, dtype=float)
    for s in range(2018, 2027):
        tr, te = f.season < s, f.season == s
        p[te] = make_pipeline(StandardScaler(), Ridge(alpha=alpha)).fit(f.loc[tr, cols].fillna(0), f.loc[tr, y]).predict(f.loc[te, cols].fillna(0))
    return p
P = {v: walk(c, 'tot', 10) for v, c in SETS.items()}; P['closing line'] = f.total_line
# does the projection add anything to the closing line? weights learned on earlier seasons only
best = P['weather + confirmed QB']; mix = pd.Series(index=f.index, dtype=float)
for s in range(2020, 2027):
    tr, te = f.season.between(2018, s - 1), f.season == s
    X = np.c_[np.ones(len(f)), f.total_line, best]; mix[te] = X[te] @ np.linalg.lstsq(X[tr], f.tot[tr], rcond=None)[0]
P['closing line + best model'] = mix

rng = np.random.default_rng(7)
def ci(d, m):
    g = d[m].groupby([f.season[m], f.week[m]]).agg(['sum', 'size']).values
    b = g[rng.integers(0, len(g), (4000, len(g)))].sum(1); b = b[:, 0] / b[:, 1]
    return [round(float(x), 3) for x in (d[m].mean(), *np.quantile(b, [.025, .975]))]
res = {}
for v, p in P.items():
    r = {}
    for nm, m in (('2018-26', f.season >= 2018), ('2025-26', f.season >= 2025)):
        m = m & p.notna(); e = f.tot - p; ref = f.tot - (f.total_line if v.startswith('closing line +') else P['production'])
        r[nm] = dict(n=int(m.sum()), mae=round(float(e[m].abs().mean()), 3), rmse=round(float((e[m] ** 2).mean() ** .5), 3), corr=round(float(np.corrcoef(p[m], f.tot[m])[0, 1]), 3),
                     sd=round(float(p[m].std()), 2), mae_change=ci(e.abs() - ref.abs(), m), mse_change=ci(e ** 2 - ref ** 2, m))
    res[v] = r
print(pd.DataFrame([dict(variant=v, **{f'{a}_{b}': r[a][b] for a in r for b in ('mae', 'rmse', 'corr', 'sd', 'mae_change', 'mse_change')}) for v, r in res.items()]).to_string(index=False))

# ---- team scores: total and margin split in two, as production does ----
mp = walk(E, 'mar', 50); kk = f.copy()
for c in ('qb_d', 'qbchg_d'): kk[c] = k[c]
kk['qbdelta_d'] = k.qbdelta_h - k.qbdelta_a
f_keep = f; f = kk; mk = walk(E + ['qbdelta_d'], 'mar', 50); f = f_keep
team = {}
for v, (t, m) in {'production': (P['production'], mp), 'new total, same margin': (best, mp), 'new total, confirmed-QB margin': (best, mk), 'closing lines': (f.total_line, f.spread_line)}.items():
    eh, ea = f.home_score - (t + m) / 2, f.away_score - (t - m) / 2; bh, ba = f.home_score - (P['production'] + mp) / 2, f.away_score - (P['production'] - mp) / 2
    team[v] = {nm: dict(mae=round(float((eh.abs() + ea.abs())[q].mean() / 2), 3), rmse=round(float(((eh ** 2 + ea ** 2)[q].mean() / 2) ** .5), 3),
                        mae_change=ci((eh.abs() + ea.abs() - bh.abs() - ba.abs()) / 2, q)) for nm, q in (('2018-26', f.season >= 2018), ('2025-26', f.season >= 2025))}
print(pd.DataFrame([dict(variant=v, **{f'{a}_{b}': r[a][b] for a in r for b in r[a]}) for v, r in team.items()]).to_string(index=False))
json.dump(dict(totals=res, team_scores=team), open(OUT, 'w'), indent=1)
m = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(f[SETS['weather + confirmed QB']].fillna(0), f.tot)
print('points per 1 SD:', dict(zip(SETS['weather + confirmed QB'], m[-1].coef_.round(2))))
