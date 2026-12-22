"""Chronological backtest of model-E variants. Nothing here touches the production model or the locks.

Usage: python experiments/backtest.py DATA OUT.json     (run build_variants.py first)
Walk-forward: for each season 2018-2026, fit on 2013..season-1 and score that season. Every variant is compared with
the baseline on the same games; the interval is a bootstrap over weeks, because games in one week share conditions.
"""
import sys, os, json, re, numpy as np, pandas as pd, warnings
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
warnings.filterwarnings('ignore')
D, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
# reuse the production feature definitions: everything in model.py between loading the table and the first split
SRC = open(f'{HERE}/../pipeline/model.py').read()
BLOCK = SRC[SRC.index("f = f[f.season >= 2013]"):SRC.index("NAMES = {")]

def table(v):
    ns = dict(f=pd.read_parquet(f'{D}/exp/{v}/features.parquet'), np=np, pd=pd); exec(BLOCK, ns)
    f = ns['f']; f = f[f.home_score.notna() & (f.home_score != f.away_score) & f.mkt_home.notna()].copy()
    f['y'] = (f.home_score > f.away_score).astype(float); f['lm'] = np.log(f.mkt_home / (1 - f.mkt_home))
    return f.set_index('game_id').sort_index(), ns['SETS']

def fit(d, cols, C): return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000)).fit(d[cols].fillna(0), d.y)
def walk(f, cols, C=0.003, first=2013, seasons=range(2018, 2027)):
    out = pd.Series(index=f.index, dtype=float)
    for s in seasons:
        te = f.season == s; tr = (f.season < s) & (f.season >= first)
        out[te] = fit(f[tr], cols, C).predict_proba(f.loc[te, cols].fillna(0))[:, 1]
    return out

T = {v: table(v) for v in sorted(os.listdir(f'{D}/exp'))}
f, SETS = T['base']; E = SETS['E']; P = {}
P['base'] = walk(f, E)
for v in T:
    T[v][0]['qbdelta_d'] = T[v][0].qbdelta_h - T[v][0].qbdelta_a if 'qbdelta_h' in T[v][0] else 0.0
    if v != 'base': P[v] = walk(T[v][0], E + ['qbdelta_d'] if v == 'qb_rule_delta' else E)
for C in (0.001, 0.01, 0.03, 0.1): P[f'C={C}'] = walk(f, E, C)
abc = [walk(f, SETS[k], c) for k, c in (('A', .03), ('B', .01), ('C', .01))]
P['mean_ABC'] = sum(abc) / 3
P['no_context'] = walk(f, [c for c in E if c not in SETS['D'] or c == 'hfa'])
P['no_weather_inj'] = walk(f, [c for c in E if not c.startswith('inj_') and c not in ('cold', 'windy')])
P['last_6_seasons'] = pd.concat([walk(f, E, first=s - 6, seasons=[s])[f.season == s] for s in range(2018, 2027)]).sort_index()
k = T['qb_known'][0]
P['qb_known+delta'] = walk(k, E + ['qbdelta_d'])
lo = lambda p: np.log(p / (1 - p))
# market blend: weights learned only on earlier walk-forward seasons
for nm, src in (('mkt+E', P['base']), ('mkt+E_qb_known', P['qb_known'])):
    X = pd.DataFrame({'lm': f.lm, 'le': lo(src)}); out = pd.Series(index=f.index, dtype=float)
    for s in range(2020, 2027):
        tr = f.season.between(2018, s - 1); te = f.season == s
        out[te] = LogisticRegression(C=1e6).fit(X[tr], f.y[tr]).predict_proba(X[te])[:, 1]
    P[nm] = out
P['market'] = f.mkt_home

rng = np.random.default_rng(7)
def cmp(p, q, m):
    m = m & p.notna() & q.notna(); d = (p - f.y)[m] ** 2 - (q - f.y)[m] ** 2
    wk = d.groupby([f.season[m], f.week[m]]).agg(['sum', 'size']).values
    b = wk[rng.integers(0, len(wk), (4000, len(wk)))].sum(1); b = b[:, 0] / b[:, 1]
    return dict(n=int(m.sum()), brier=round(float(((p - f.y)[m] ** 2).mean()), 5), diff=round(float(d.mean()), 5), lo=round(float(np.quantile(b, .025)), 5), hi=round(float(np.quantile(b, .975)), 5))
ALLG = f.season >= 2018; HO = f.season >= 2025; res = {}
for v, p in P.items():
    ref = P['market'] if v.startswith('mkt+') else P['base']
    res[v] = {'vs': 'market' if v.startswith('mkt+') else 'base', '2018-26': cmp(p, ref, ALLG), '2025-26': cmp(p, ref, HO), '2026': cmp(p, ref, f.season == 2026)}
r = pd.DataFrame([{'variant': v, 'vs': x['vs'], **{f'{w}_{q}': x[w][q] for w in ('2018-26', '2025-26', '2026') for q in ('brier', 'diff', 'lo', 'hi')}} for v, x in res.items()])
print(r.to_string(index=False))
# games where knowing the starter changes the inputs
chg = (f.qb_h != k.qb_h) | (f.qb_a != k.qb_a)
for v in ('qb_known', 'qb_known+delta'):
    res[f'{v}: games where the starter differs from the rule'] = {w: dict(cmp(P[v], P['base'], chg & m), market=round(float(((f.mkt_home - f.y)[chg & m] ** 2).mean()), 5)) for w, m in (('2018-26', ALLG), ('2025-26', HO))}
    print(v, res[f'{v}: games where the starter differs from the rule'])
print('delta vs qb_known', cmp(P['qb_known+delta'], P['qb_known'], ALLG), cmp(P['qb_known+delta'], P['qb_known'], HO))
json.dump(res, open(OUT, 'w'), indent=1)
pd.DataFrame(P).join(f[['season', 'week', 'y']]).to_parquet(OUT.replace('.json', '.parquet'))
