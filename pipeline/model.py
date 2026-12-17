"""Train sub-models A-D + ensemble on 2013-2024, freeze, test on 2025-2026, forecast upcoming games."""
import sys, os, json, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nfldata'
os.makedirs(sys.argv[2] if len(sys.argv) > 2 else '/tmp/nfl_out', exist_ok=True)
OUT = sys.argv[2] if len(sys.argv) > 2 else '/tmp/nfl_out'

f = pd.read_parquet(os.environ.get('FIN', f'{D}/features.parquet'))
f = f[f.season >= 2013].copy()
d = lambda a, b: f[a] - f[b]
f['hfa'] = 1 - f.neutral
f['elo_d'] = d('elo_h', 'elo_a') / 100
f['ptsnet_d'] = (f.pf_h - f.pa_h) - (f.pf_a - f.pa_a)
f['tom_d'] = d('tom_h', 'tom_a'); f['wp_d'] = d('wp_h', 'wp_a')
f['off_epa_d'] = d('off_epa_h', 'off_epa_a'); f['def_epa_d'] = d('def_epa_h', 'def_epa_a')
f['sr_net_d'] = (f.off_sr_h - f.def_sr_h) - (f.off_sr_a - f.def_sr_a)
f['to_net_d'] = (f.def_to_rate_h - f.off_to_rate_h) - (f.def_to_rate_a - f.off_to_rate_a)
f['st_d'] = d('st_h', 'st_a')
f['pass_mu_d'] = (f.off_pass_epa_h + f.def_pass_epa_a) - (f.off_pass_epa_a + f.def_pass_epa_h)
f['rush_mu_d'] = (f.off_rush_epa_h + f.def_rush_epa_a) - (f.off_rush_epa_a + f.def_rush_epa_h)
f['sack_mu_d'] = (f.off_sack_rate_h + f.def_sack_rate_a) - (f.off_sack_rate_a + f.def_sack_rate_h)
f['expl_mu_d'] = (f.off_expl_h + f.def_expl_a) - (f.off_expl_a + f.def_expl_h)
f['qb_d'] = d('qbr_h', 'qbr_a')
f['rest_d'] = (f.rest_h.clip(4, 14) - f.rest_a.clip(4, 14))
f['travel_a_k'] = f.travel_a / 1000; f['tz_a_abs'] = f.tz_a.abs()
f['cold'] = (40 - f.temp.fillna(55)).clip(lower=0) / 10; f['windy'] = (f.wind.fillna(8) - 12).clip(lower=0) / 5
f['inj_off_d'] = d('inj_off_h', 'inj_off_a'); f['inj_def_d'] = d('inj_def_h', 'inj_def_a')
f['inj_ol_d'] = d('inj_ol_h', 'inj_ol_a'); f['inj_pr_d'] = d('inj_pr_h', 'inj_pr_a'); f['inj_db_d'] = d('inj_db_h', 'inj_db_a')
f['qbchg_d'] = d('qbchg_h', 'qbchg_a')
f['div'] = f.div_game.fillna(0)

SETS = {
 'A': ['hfa', 'elo_d', 'ptsnet_d', 'tom_d', 'wp_d'],
 'B': ['hfa', 'off_epa_d', 'def_epa_d', 'sr_net_d', 'to_net_d', 'st_d'],
 'C': ['hfa', 'pass_mu_d', 'rush_mu_d', 'sack_mu_d', 'expl_mu_d', 'qb_d'],
 'D': ['hfa', 'rest_d', 'travel_a_k', 'tz_a_abs', 'div', 'cold', 'windy', 'inj_off_d', 'inj_def_d', 'inj_ol_d', 'inj_pr_d', 'qbchg_d'],
}
ALL = sorted(set(sum(SETS.values(), [])), key=lambda x: sum(SETS.values(), []).index(x))
SETS['E'] = ALL
NAMES = {'A': 'A · Traditional', 'B': 'B · Efficiency (EPA)', 'C': 'C · Matchups + QB', 'D': 'D · Context', 'E': 'E · Ensemble (main)'}

done = f[f.home_score.notna()].copy()
done['y'] = (done.home_score > done.away_score).astype(float)
done['margin'] = done.home_score - done.away_score
done['total'] = done.home_score + done.away_score
dec = done[done.home_score != done.away_score]
train = dec[dec.season <= 2022]; valid = dec[dec.season.between(2023, 2024)]
full_train = dec[dec.season <= 2024]; test = dec[dec.season >= 2025]

def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def fit(cols, data, C):
    m = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000))
    m.fit(data[cols].fillna(0), data.y); return m

# choose regularisation on the 2023-24 validation seasons
best = {}
for k, cols in SETS.items():
    sc = {C: brier(fit(cols, train, C).predict_proba(valid[cols].fillna(0))[:, 1], valid.y) for C in (0.003, 0.01, 0.03, 0.1, 0.3, 1.0)}
    best[k] = min(sc, key=sc.get)
print('C', best)
models = {k: fit(cols, full_train, best[k]) for k, cols in SETS.items()}   # frozen: trained through 2024
# margin + total regressions for projected scores
mcols = ALL
marg = make_pipeline(StandardScaler(), Ridge(alpha=50)).fit(full_train[mcols].fillna(0), full_train.margin)
f['sum_pts'] = f.pf_h + f.pa_a + f.pf_a + f.pa_h
f['sum_epa'] = f.off_epa_h + f.def_epa_a + f.off_epa_a + f.def_epa_h
f['indoor'] = f.roof.isin(['dome', 'closed']).astype(float)
tcols = ['sum_pts', 'sum_epa', 'cold', 'windy', 'indoor']
done = f[f.home_score.notna()].copy(); done['total'] = done.home_score + done.away_score
tot = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(done[done.season <= 2024][tcols].fillna(0), done[done.season <= 2024].total)
resid_sd = float(np.std(full_train.margin - marg.predict(full_train[mcols].fillna(0))))

def predict(df):
    out = pd.DataFrame(index=df.index)
    for k, cols in SETS.items():
        out[k] = models[k].predict_proba(df[cols].fillna(0))[:, 1]
    out['margin'] = marg.predict(df[mcols].fillna(0))
    out['total'] = tot.predict(df[tcols].fillna(0))
    return out
P = predict(f)
f = f.join(P)
f['elo_p'] = 1 / (1 + 10 ** (-(f.elo_h + 48 * f.hfa - f.elo_a) / 400))

# ---------------- evaluation on frozen holdout ----------------
ev = f[f.home_score.notna() & (f.home_score != f.away_score) & (f.season >= 2025)].copy()
ev['y'] = (ev.home_score > ev.away_score).astype(float)
evm = ev[ev.mkt_home.notna()]
rng = np.random.default_rng(7)
def boot_gap(p, q, y, n=2000):
    a = (p - y) ** 2 - (q - y) ** 2; idx = rng.integers(0, len(a), (n, len(a)))
    s = a.values[idx].mean(1); return float(a.mean()), float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))
rows = []
for k in ['A', 'B', 'C', 'D', 'E', 'elo_p', 'mkt_home']:
    p = evm[k]; y = evm.y
    g = boot_gap(p, evm.mkt_home, y) if k != 'mkt_home' else (0, 0, 0)
    pick = (p > 0.5).astype(float)
    agree = ((p > 0.5) == (evm.mkt_home > 0.5))
    dis = evm[~agree]
    rows.append(dict(model=NAMES.get(k, 'Elo only' if k == 'elo_p' else 'Market (no-vig closing moneyline)'), key=k, n=len(evm),
                     wins=int((pick == y).sum()), losses=int((pick != y).sum()), acc=float((pick == y).mean()), brier=brier(p, y), logloss=ll(p, y),
                     gap=g[0], gap_lo=g[1], gap_hi=g[2], disagree=int(len(dis)),
                     disagree_model_right=int(((dis[k] > 0.5) == (dis.y == 1)).sum()) if k != 'mkt_home' else None))
holdout = pd.DataFrame(rows)
print(holdout.round(4).to_string())
# per-season breakdown
seas = []
for s, g in ev.groupby('season'):
    for k in ['A', 'B', 'C', 'D', 'E', 'mkt_home']:
        gg = g[g.mkt_home.notna()]
        seas.append(dict(season=int(s), key=k, n=len(gg), acc=float(((gg[k] > .5) == (gg.y == 1)).mean()), brier=brier(gg[k], gg.y)))
seas = pd.DataFrame(seas)
# training-era validation (2023-24) scores with frozen-before-2023 fit, for reference
valrows = []
for k, cols in SETS.items():
    m = fit(cols, train, best[k]); p = m.predict_proba(valid[cols].fillna(0))[:, 1]
    valrows.append(dict(key=k, n=len(valid), brier=brier(p, valid.y), acc=float(((p > .5) == (valid.y == 1)).mean())))
vm = valid[valid.mkt_home.notna()]
valrows.append(dict(key='mkt_home', n=len(vm), brier=brier(vm.mkt_home, vm.y), acc=float(((vm.mkt_home > .5) == (vm.y == 1)).mean())))
# calibration for E
cal = []
fav = np.where(evm.E >= .5, evm.E, 1 - evm.E); won = np.where(evm.E >= .5, evm.y, 1 - evm.y)
for lo, hi in [(.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .8), (.8, 1.01)]:
    m = (fav >= lo) & (fav < hi)
    if m.sum(): cal.append(dict(bin=f'{int(lo*100)}-{min(int(hi*100),100)}%', n=int(m.sum()), pred=float(fav[m].mean()), actual=float(won[m].mean())))
# ATS + paper bets
ats = ev[ev.spread_line.notna()].copy()
ats['cover_margin'] = ats.home_score - ats.away_score - ats.spread_line
ats = ats[ats.cover_margin != 0]
ats['edge_pts'] = ats.margin - ats.spread_line
def ats_rec(th):
    s = ats[ats.edge_pts.abs() >= th]; right = ((s.edge_pts > 0) == (s.cover_margin > 0))
    return dict(threshold=th, n=int(len(s)), w=int(right.sum()), l=int((~right).sum()), pct=float(right.mean()) if len(s) else None)
ats_tbl = [ats_rec(t) for t in (0, 1.5, 3, 4.5)]
def payout(ml): return ml / 100 if ml > 0 else 100 / -ml
bets = []
for r in evm.itertuples():
    for side, p, q, ml, won_ in (('home', r.E, r.mkt_home, r.home_ml, r.y == 1), ('away', 1 - r.E, 1 - r.mkt_home, r.away_ml, r.y == 0)):
        if p - q >= 0.03 and not pd.isna(ml):
            bets.append(dict(game_id=r.game_id, side=side, edge=p - q, profit=payout(ml) if won_ else -1.0, won=bool(won_)))
bets = pd.DataFrame(bets)
bet_sum = dict(n=int(len(bets)), w=int(bets.won.sum()), l=int((~bets.won).sum()), profit=float(bets.profit.sum())) if len(bets) else {}
print('ATS', ats_tbl); print('bets', bet_sum)

# ---------------- factor test: what does each input add? (drop-one on holdout, plus single-factor) ----------------
FACT = {
 'Quarterback (expected starter rating)': ['qb_d', 'qbchg_d'],
 'Injuries and availability': ['inj_off_d', 'inj_def_d', 'inj_ol_d', 'inj_pr_d'],
 'Pass rush vs pass protection (sack matchup)': ['sack_mu_d'],
 'Pass offense vs pass coverage (EPA matchup)': ['pass_mu_d'],
 'Offensive efficiency (EPA/play)': ['off_epa_d', 'sr_net_d'],
 'Defensive efficiency (EPA/play allowed)': ['def_epa_d'],
 'Rushing efficiency matchup': ['rush_mu_d'],
 'Explosive plays': ['expl_mu_d'],
 'Special teams': ['st_d'],
 'Turnovers': ['tom_d', 'to_net_d'],
 'Elo / results-based rating': ['elo_d', 'ptsnet_d', 'wp_d'],
 'Weather': ['cold', 'windy'],
 'Travel and rest': ['rest_d', 'travel_a_k', 'tz_a_abs'],
 'Home field': ['hfa'],
 'Division game': ['div'],
}
PRIOR = {'Quarterback (expected starter rating)': 10, 'Injuries and availability': 10, 'Pass rush vs pass protection (sack matchup)': 9.5,
         'Pass offense vs pass coverage (EPA matchup)': 9, 'Offensive efficiency (EPA/play)': 9, 'Defensive efficiency (EPA/play allowed)': 9,
         'Rushing efficiency matchup': 7.5, 'Special teams': 7, 'Weather': 6.5, 'Travel and rest': 6, 'Turnovers': None,
         'Elo / results-based rating': None, 'Explosive plays': None, 'Home field': None, 'Division game': None}
ht = dec[dec.season >= 2025]
base_b = brier(models['E'].predict_proba(ht[ALL].fillna(0))[:, 1], ht.y)
base_cols = ['home']
fac = []
for name, cols in FACT.items():
    rest = [c for c in ALL if c not in cols]
    m = fit(rest, full_train, best['E']); b_drop = brier(m.predict_proba(ht[rest].fillna(0))[:, 1], ht.y)
    one = list(dict.fromkeys(['hfa'] + cols)); m1 = fit(one, full_train, 1.0); b_one = brier(m1.predict_proba(ht[one].fillna(0))[:, 1], ht.y)
    m0 = fit(['hfa'], full_train, 1.0); b0 = brier(m0.predict_proba(ht[['hfa']].fillna(0))[:, 1], ht.y)
    coefs = dict(zip(ALL, models['E'][-1].coef_[0]))
    fac.append(dict(factor=name, features=', '.join(cols), prior=PRIOR.get(name), alone_gain=b0 - b_one, drop_cost=b_drop - base_b,
                    coef=float(sum(abs(coefs[c]) for c in cols if c in coefs))))
fac = pd.DataFrame(fac).sort_values('alone_gain', ascending=False)
print(fac.round(4).to_string())

f.to_parquet(f'{OUT}/predictions_all.parquet')
json.dump(dict(holdout=holdout.to_dict('records'), seasons=seas.to_dict('records'), valid=valrows, calib=cal, ats=ats_tbl, bets=bet_sum,
               factors=fac.to_dict('records'), C=best, resid_sd=resid_sd, n_train=int(len(full_train)),
               coefs={k: dict(zip(SETS[k], map(float, models[k][-1].coef_[0]))) for k in SETS}),
          open(f'{OUT}/eval.json', 'w'), default=float, indent=1)
