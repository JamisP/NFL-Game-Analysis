"""Build the dashboard JSON (slate, teams, players, history, performance) and the forecast lock file."""
import sys, os, json, datetime as dt, numpy as np, pandas as pd
D, OUT, LOCKDIR = sys.argv[1], sys.argv[2], sys.argv[3]
sys.argv = [sys.argv[0], D, OUT]
f = pd.read_parquet(f'{OUT}/predictions_all.parquet')
ev = json.load(open(f'{OUT}/eval.json'))
now = dt.datetime.now(dt.timezone.utc)
stamp = now.strftime('%Y-%m-%dT%H:%MZ')
# ---- reload frozen models for per-game factor breakdown (same code path as model.py) ----
import importlib.util
spec = importlib.util.spec_from_file_location('m', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'model.py'))
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()):
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
E = m.models['E']; sc = E[0]; lr = E[-1]; cols = m.SETS['E']
GROUP = {}
for name, cs in m.FACT.items():
    for c in cs: GROUP[c] = name
SHORT = {'Quarterback (expected starter rating)': 'Quarterback', 'Injuries and availability': 'Injuries',
         'Pass rush vs pass protection (sack matchup)': 'Pass rush vs OL', 'Pass offense vs pass coverage (EPA matchup)': 'Pass matchup',
         'Offensive efficiency (EPA/play)': 'Offense EPA', 'Defensive efficiency (EPA/play allowed)': 'Defense EPA',
         'Rushing efficiency matchup': 'Run matchup', 'Explosive plays': 'Explosive plays', 'Special teams': 'Special teams',
         'Turnovers': 'Turnovers', 'Elo / results-based rating': 'Results (Elo)', 'Weather': 'Weather', 'Travel and rest': 'Travel & rest',
         'Home field': 'Home field', 'Division game': 'Division game'}

def contrib(row):
    x = (row[cols].fillna(0).values.astype(float) - sc.mean_) / sc.scale_
    c = x * lr.coef_[0]; out = {}
    for col, v in zip(cols, c): out[SHORT[GROUP[col]]] = out.get(SHORT[GROUP[col]], 0) + float(v)
    return {k: round(v, 3) for k, v in sorted(out.items(), key=lambda kv: -abs(kv[1]))}

tr = pd.read_parquet(f'{D}/team_ratings_now.parquet').set_index('team')
for k in ['off_epa', 'off_pass_epa', 'off_rush_epa', 'off_sr', 'off_expl']: tr[k + '_rk'] = tr[k].rank(ascending=False).astype(int)
for k in ['def_epa', 'def_pass_epa', 'def_rush_epa', 'def_sr', 'def_expl', 'off_sack_rate']: tr[k + '_rk'] = tr[k].rank(ascending=True).astype(int)
tr['def_sack_rate_rk'] = tr.def_sack_rate.rank(ascending=False).astype(int)
tr['st_rk'] = tr.st.rank(ascending=False).astype(int); tr['elo_rk'] = tr.elo.rank(ascending=False).astype(int)
tr['net_epa'] = tr.off_epa - tr.def_epa; tr['net_rk'] = tr.net_epa.rank(ascending=False).astype(int)
# spread prices for the betting plan (not a model input)
_gc = pd.read_csv(f'{D}/games.csv')
SO = {s: {k: int(v) for k, v in zip(_gc.game_id, _gc[f'{s}_spread_odds']) if not pd.isna(v)} for s in ('home', 'away')}
# starting QBs as the schedule file lists them; the betting plan skips games where they differ from the model's expected starter
QBN = {s: {k: v for k, v in zip(_gc.game_id, _gc[f'{s}_qb_name']) if isinstance(v, str)} for s in ('home', 'away')}
def r3(x): return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)

def game_obj(r):
    sd = ev['resid_sd']
    hp = (r.total + r.margin) / 2; ap = (r.total - r.margin) / 2
    o = dict(id=r.game_id, season=int(r.season), week=int(r.week), date=str(r.gameday.date()), time=r.gametime, away=r.away, home=r.home,
             E=r3(r.E), A=r3(r.A), B=r3(r.B), C=r3(r.C), D=r3(r.D), elo=r3(r.elo_p), mkt=r3(r.mkt_home), spread=r3(r.spread_line), total_line=r3(r.total_line),
             home_ml=None if pd.isna(r.home_ml) else int(r.home_ml), away_ml=None if pd.isna(r.away_ml) else int(r.away_ml),
             home_spread_odds=SO['home'].get(r.game_id), away_spread_odds=SO['away'].get(r.game_id),
             qb_listed_h=QBN['home'].get(r.game_id), qb_listed_a=QBN['away'].get(r.game_id),
             qb_differs=[t for t, x, y in ((r.away, r.qb_a, r.actual_qb_a), (r.home, r.qb_h, r.actual_qb_h)) if isinstance(y, str) and x != y],
             margin=round(float(r.margin), 1), total=round(float(r.total), 1), hp=round(float(hp), 1), ap=round(float(ap), 1),
             qb_h=r.qbname_h, qb_a=r.qbname_a, qbr_h=r3(r.qbr_h), qbr_a=r3(r.qbr_a), qbchg_h=int(r.qbchg_h), qbchg_a=int(r.qbchg_a),
             inj_h=r.inj_names_h, inj_a=r.inj_names_a, inj_off_h=r3(r.inj_off_h), inj_off_a=r3(r.inj_off_a), inj_def_h=r3(r.inj_def_h), inj_def_a=r3(r.inj_def_a),
             rest_h=None if pd.isna(r.rest_h) else int(r.rest_h), rest_a=None if pd.isna(r.rest_a) else int(r.rest_a), travel=int(r.travel_a), tz=int(r.tz_a),
             roof=r.roof, surface=r.surface if isinstance(r.surface, str) else '', stadium=r.stadium, div=int(r.div_game or 0), neutral=int(r.neutral),
             why=contrib(f.loc[r.Index]))
    if not pd.isna(r.home_score): o.update(hs=int(r.home_score), as_=int(r.away_score))
    return o

up = f[f.home_score.isna() & f.spread_line.notna()].sort_values(['gameday', 'gametime'])
slate = [game_obj(r) for r in up.itertuples()]
weeks = sorted(set((g['season'], g['week']) for g in slate))
inj_week = int(pd.read_parquet(f'{D}/injuries_2026.parquet').week.max())
hist = f[f.home_score.notna() & (f.season >= 2025)].sort_values('gameday', ascending=False)
history = [dict(id=r.game_id, season=int(r.season), week=int(r.week), date=str(r.gameday.date()), away=r.away, home=r.home,
                as_=int(r.away_score), hs=int(r.home_score), E=r3(r.E), A=r3(r.A), B=r3(r.B), C=r3(r.C), D=r3(r.D), mkt=r3(r.mkt_home),
                spread=r3(r.spread_line), margin=round(float(r.margin), 1), qb_h=r.qbname_h, qb_a=r.qbname_a) for r in hist.itertuples()]
# records by model, by season, plus last 4 weeks
def rec(df, k):
    df = df[(df.home_score != df.away_score) & df[k].notna()]
    y = (df.home_score > df.away_score); p = df[k] > 0.5; right = (p == y)
    return dict(w=int(right.sum()), l=int((~right).sum()), brier=round(float(((df[k] - y) ** 2).mean()), 4) if len(df) else None)
records = []
h26 = hist[hist.season == 2026]; lastwk = int(h26.week.max())
for k, label in [('E', 'E · Ensemble (main)'), ('A', 'A · Traditional'), ('B', 'B · Efficiency (EPA)'), ('C', 'C · Matchups + QB'), ('D', 'D · Context'), ('elo_p', 'Elo only'), ('mkt_home', 'Market (no-vig)')]:
    records.append(dict(key=k, model=label, s2026=rec(h26, k), s2025=rec(hist[hist.season == 2025], k),
                        last4=rec(h26[h26.week > lastwk - 4], k), lastwk=rec(h26[h26.week == lastwk], k)))
# teams
teams = []
for t, r in tr.iterrows():
    teams.append({k: (r3(v) if isinstance(v, (float, np.floating)) else (int(v) if isinstance(v, (np.integer,)) else v)) for k, v in r.items()} | {'team': t})
# players: QBs (season 2026 from pbp-derived qb_games + NGS season rows)
qbg = pd.read_parquet(f'{D}/qb_games.parquet'); q26 = qbg[qbg.season == 2026]
qa = q26.groupby(['passer_player_id']).apply(lambda g: pd.Series(dict(team=g.sort_values('week').posteam.iloc[-1], games=g.game_id.nunique(), db=g.db.sum(),
        epa=(g.qb_epa * g.db).sum() / g.db.sum(), cpoe=np.nanmean(g.qb_cpoe), sack=(g.qb_sack * g.db).sum() / g.db.sum(), to=(g.qb_to * g.db).sum() / g.db.sum())), include_groups=False).reset_index()
qr = pd.read_parquet(f'{D}/qb_ratings_now.parquet').set_index('qb')
names = qr.name.to_dict()
qa['name'] = qa.passer_player_id.map(names); qa['rating'] = qa.passer_player_id.map(qr.rating)
ngp = pd.read_parquet(f'{D}/ngs_passing.parquet'); ngp = ngp[(ngp.season == 2026) & (ngp.week == 0)]
qa = qa.merge(ngp[['player_gsis_id', 'avg_time_to_throw', 'aggressiveness', 'avg_intended_air_yards', 'completion_percentage_above_expectation']],
              left_on='passer_player_id', right_on='player_gsis_id', how='left')
qa = qa[qa.db >= 60].sort_values('rating', ascending=False)
qbs = [dict(name=r.name, team=r.team, games=int(r.games), db=int(r.db), rating=r3(r.rating), epa=r3(r.epa), cpoe=r3(r.cpoe), sack=r3(r.sack), to=r3(r.to),
            ttt=r3(r.avg_time_to_throw), aggr=r3(r.aggressiveness), iay=r3(r.avg_intended_air_yards)) for r in qa.itertuples()]
ngr = pd.read_parquet(f'{D}/ngs_rushing.parquet'); ngr = ngr[(ngr.season == 2026) & (ngr.week == 0)]
rbs = [dict(name=r.player_display_name, team=r.team_abbr, att=int(r.rush_attempts), yds=int(r.rush_yards), ypc=r3(r.rush_yards / max(r.rush_attempts, 1)),
            ryoe=r3(r.rush_yards_over_expected_per_att), box8=r3(r.percent_attempts_gte_eight_defenders), eff=r3(r.efficiency))
       for r in ngr.sort_values('rush_yards_over_expected_per_att', ascending=False).itertuples() if r.rush_attempts >= 60]
ngc = pd.read_parquet(f'{D}/ngs_receiving.parquet'); ngc = ngc[(ngc.season == 2026) & (ngc.week == 0)]
wrs = [dict(name=r.player_display_name, team=r.team_abbr, pos=r.player_position, tgt=int(r.targets), rec=int(r.receptions), yds=int(r.yards),
            sep=r3(r.avg_separation), cush=r3(r.avg_cushion), yacoe=r3(r.avg_yac_above_expectation), share=r3(r.percent_share_of_intended_air_yards))
       for r in ngc.sort_values('yards', ascending=False).itertuples() if r.targets >= 30]
# weekly accuracy series 2026 (E vs market)
wk = []
for w, g in h26.groupby('week'):
    g = g[g.home_score != g.away_score]; y = g.home_score > g.away_score
    wk.append(dict(week=int(w), n=len(g), E=int(((g.E > .5) == y).sum()), mkt=int(((g.mkt_home > .5) == y).sum()),
                   bE=round(float(((g.E - y) ** 2).mean()), 4), bM=round(float(((g.mkt_home - y) ** 2).mean()), 4)))
pbp_through = str(pd.read_parquet(f'{D}/pbp_2026.parquet', columns=['game_date']).game_date.max())
data = dict(stamp=stamp, version='NFL v1.0', pbp_through=pbp_through, inj_week=inj_week, weeks=[list(w) for w in weeks], slate=slate, history=history,
            records=records, teams=teams, qbs=qbs, rbs=rbs, wrs=wrs, weekly=wk, eval=ev, lastwk=lastwk,
            qb_rule_acc=float(((f.qb_h == f.actual_qb_h).mean() + (f.qb_a == f.actual_qb_a).mean()) / 2) if True else None)
# QB rule accuracy on completed games only
c = f[f.home_score.notna()]
data['qb_rule_acc'] = round(float(((c.qb_h == c.actual_qb_h).mean() + (c.qb_a == c.actual_qb_a).mean()) / 2), 3)
import re
txt = json.dumps(data, default=lambda o: None if o is None else (float(o) if isinstance(o, (np.floating,)) else str(o)), separators=(',', ':'))
txt = re.sub(r'(?<=[:,\[])(NaN|-?Infinity)(?=[,\]}])', 'null', txt)
open(f'{OUT}/dashboard.json', 'w').write(txt)
# ---- lock file for the upcoming week: only games not yet kicked off; never overwrite an existing lock ----
os.makedirs(LOCKDIR, exist_ok=True)
for (s, w) in weeks[:1]:
    path = f'{LOCKDIR}/{s}_wk{w:02d}.csv'
    rows = [g for g in slate if g['season'] == s and g['week'] == w]
    lk = pd.DataFrame([dict(game_id=g['id'], kickoff_et=f"{g['date']} {g['time']}", away=g['away'], home=g['home'], E_home=g['E'], A_home=g['A'], B_home=g['B'],
                            C_home=g['C'], D_home=g['D'], proj_margin_home=g['margin'], proj_total=g['total'], qb_home=g['qb_h'], qb_away=g['qb_a'],
                            market_home_novig=g['mkt'], spread_line=g['spread'], forecast_timestamp_utc=stamp, model_version='NFL v1.0 E (frozen 2013-2024 coefficients)',
                            injury_report_week=inj_week) for g in rows])
    if os.path.exists(path):
        old = pd.read_csv(path); new = lk[~lk.game_id.isin(old.game_id)]
        if len(new): pd.concat([old, new]).to_csv(path, index=False)
    else:
        lk.to_csv(path, index=False)
print(len(slate), weeks, len(history), len(qbs), len(rbs), len(wrs), stamp)
