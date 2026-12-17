"""Aggregate nflverse play-by-play into one row per team per game (offense + defense)."""
import sys, pandas as pd, numpy as np
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nfldata'
cols = ['game_id','season','week','season_type','game_date','home_team','away_team','posteam','defteam',
        'play_type','pass','rush','qb_dropback','epa','success','sack','qb_hit','interception','fumble_lost',
        'cpoe','air_yards','yards_gained','passer_player_id','passer_player_name','special_teams_play',
        'penalty','wp','down','yardline_100','qb_scramble','xpass','pass_oe','two_point_attempt']
frames = []
for y in range(2012, 2027):
    p = pd.read_parquet(f'{D}/pbp_{y}.parquet', columns=[c for c in cols if c])
    frames.append(p)
p = pd.concat(frames, ignore_index=True)
p = p[p.posteam.notna() & p.epa.notna()]
# scrimmage plays only
sc = p[(p['pass'] == 1) | (p['rush'] == 1)].copy()
sc['explosive'] = np.where(sc['pass'] == 1, sc.yards_gained >= 20, sc.yards_gained >= 10).astype(float)
sc['to'] = sc.interception.fillna(0) + sc.fumble_lost.fillna(0)
sc['rz'] = (sc.yardline_100 <= 20).astype(float)
sc['third'] = (sc.down == 3).astype(float)
sc['neutral'] = sc.wp.between(0.2, 0.8).astype(float)

def agg(g):
    pa = g[g['pass'] == 1]; ru = g[g['rush'] == 1]; th = g[g.third == 1]; rz = g[g.rz == 1]
    return pd.Series({
        'plays': len(g), 'epa': g.epa.mean(), 'sr': g.success.mean(),
        'pass_epa': pa.epa.mean(), 'rush_epa': ru.epa.mean(), 'pass_sr': pa.success.mean(), 'rush_sr': ru.success.mean(),
        'dropbacks': len(pa), 'sack_rate': pa.sack.mean(), 'hit_rate': pa.qb_hit.mean(),
        'expl': g.explosive.mean(), 'to_rate': g.to.mean(), 'turnovers': g.to.sum(),
        'third_sr': th.success.mean() if len(th) else np.nan, 'rz_epa': rz.epa.mean() if len(rz) else np.nan,
        'cpoe': pa.cpoe.mean(), 'proe': g.loc[g.neutral == 1, 'pass_oe'].mean(),
    })
tg = sc.groupby(['game_id', 'posteam', 'defteam']).apply(agg, include_groups=False).reset_index()
# special teams: EPA on kicks/punts per game for posteam (kicking/receiving)
st = p[p.special_teams_play == 1].groupby(['game_id', 'posteam']).epa.sum().rename('st_epa').reset_index()
tg = tg.merge(st, on=['game_id', 'posteam'], how='left')
# starting QB per team-game = passer with most dropbacks
qb = sc[sc.passer_player_id.notna()].groupby(['game_id', 'posteam', 'passer_player_id', 'passer_player_name']).size().rename('n').reset_index()
qb = qb.sort_values('n').groupby(['game_id', 'posteam']).tail(1)
# per-QB per-game efficiency (all his dropbacks)
qbg = sc[(sc.qb_dropback == 1) & sc.passer_player_id.notna()].groupby(['game_id', 'season', 'week', 'posteam', 'passer_player_id', 'passer_player_name']).agg(
    db=('epa', 'size'), qb_epa=('epa', 'mean'), qb_cpoe=('cpoe', 'mean'), qb_sack=('sack', 'mean'), qb_to=('to', 'mean')).reset_index()
tg = tg.merge(qb[['game_id', 'posteam', 'passer_player_id', 'passer_player_name']], on=['game_id', 'posteam'], how='left')
tg.rename(columns={'posteam': 'team', 'defteam': 'opp'}).to_parquet(f'{D}/team_games.parquet')
qbg.to_parquet(f'{D}/qb_games.parquet')
print(tg.shape, qbg.shape)
