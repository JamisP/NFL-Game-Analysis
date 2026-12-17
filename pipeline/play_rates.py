"""How often a player on the injury report actually played, by final game status and last practice status.
Rows with game_status 'Pending' pool all final statuses, for midweek reports that have no game status yet.

Usage: python pipeline/play_rates.py DATA [FIRST_SEASON LAST_SEASON]
Needs DATA/injuries_YYYY.parquet and DATA/snap_counts_YYYY.parquet. Writes pipeline/play_rates.csv.
A player counts as having played if he logged any offense, defense or special-teams snap that week.
Only players who appear in that team's snap counts at some point in the season are scored, so name
mismatches between the two sources do not count as missed games.
"""
import sys, os, re, pandas as pd, numpy as np
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nfldata'
Y0, Y1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (2016, 2025)
HERE = os.path.dirname(os.path.abspath(__file__))

def name_key(s):
    return re.sub(r'[^a-z]', '', re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', str(s).lower()))

def practice_code(s):
    s = str(s or '').strip()
    return 'DNP' if s.startswith('Did Not') else 'LP' if s.startswith('Limited') else 'FP' if s.startswith('Full') else 'NA'

if __name__ == '__main__':
    inj = pd.concat([pd.read_parquet(f'{D}/injuries_{y}.parquet') for y in range(Y0, Y1 + 1)])
    sn = pd.concat([pd.read_parquet(f'{D}/snap_counts_{y}.parquet') for y in range(Y0, Y1 + 1)])
    inj = inj[inj.game_type == 'REG'].copy(); sn = sn[sn.game_type == 'REG'].copy()
    inj['k'] = inj.full_name.map(name_key); sn['k'] = sn.player.map(name_key)
    sn['played'] = (sn.offense_snaps.fillna(0) + sn.defense_snaps.fillna(0) + sn.st_snaps.fillna(0)) > 0
    known = set(zip(sn.season, sn.team, sn.k)); team_weeks = set(zip(sn.season, sn.week, sn.team))
    played = sn.groupby(['season', 'week', 'team', 'k']).played.max()
    inj = inj[[(s, t, k) in known and (s, w, t) in team_weeks for s, w, t, k in zip(inj.season, inj.week, inj.team, inj.k)]]
    inj['played'] = [bool(played.get((s, w, t, k), False)) for s, w, t, k in zip(inj.season, inj.week, inj.team, inj.k)]
    inj['game_status'] = inj.report_status.fillna('None').replace({'Note': 'None'})
    inj['practice'] = inj.practice_status.map(practice_code)
    t = inj.groupby(['game_status', 'practice']).played.agg(p_play='mean', n='size').reset_index()
    t = t[t.n >= 20]
    t['p_play'] = t.p_play.round(3)
    allq = inj.groupby('game_status').played.agg(p_play='mean', n='size').reset_index().assign(practice='ANY')
    allq['p_play'] = allq.p_play.round(3)
    # 'Pending' = midweek, before the team has issued game statuses: pool every final status by practice level
    pend = inj.groupby('practice').played.agg(p_play='mean', n='size').reset_index().assign(game_status='Pending')
    pend['p_play'] = pend.p_play.round(3)
    out = pd.concat([t, allq[allq.n >= 20], pend[pend.n >= 20]])[['game_status', 'practice', 'p_play', 'n']]
    out['seasons'] = f'{Y0}-{Y1}'
    out.to_csv(f'{HERE}/play_rates.csv', index=False)
    print(out.to_string(index=False))
