"""Rosters, depth charts and the current injury report for all 32 teams.

Usage: python pipeline/availability.py DATA OUT
Needs in DATA: injuries_<season>.parquet, roster_weekly_<season>.parquet, depth_charts_<season>.parquet,
snap_counts_<season>.parquet, games.csv. Uses pipeline/play_rates.csv (from play_rates.py).
Writes OUT/availability.json (read by the dashboard) and OUT/injury_report_<season>_wk<NN>_<stamp>.csv,
a timestamped snapshot of every player on the report so changes through the week can be tracked.

This is a tracking layer. The frozen model E still uses only regulars listed Out or Doubtful;
the expected-snap-loss numbers here are shown beside it and are not fed into the forecasts.
"""
import sys, os, json, datetime as dt, pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from play_rates import name_key, practice_code

D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nfldata'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/tmp/nflout'
SEASON = int(os.environ.get('SEASON', 2026))
HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT, exist_ok=True)
stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

rates = pd.read_csv(f'{HERE}/play_rates.csv', keep_default_na=False)
RATE = {(r.game_status, r.practice): r.p_play for r in rates.itertuples()}
def p_play(status, practice):
    return float(RATE.get((status, practice), RATE.get((status, 'ANY'), 0.9)))

inj = pd.read_parquet(f'{D}/injuries_{SEASON}.parquet')
ros = pd.read_parquet(f'{D}/roster_weekly_{SEASON}.parquet')
dc = pd.read_parquet(f'{D}/depth_charts_{SEASON}.parquet')
sn = pd.read_parquet(f'{D}/snap_counts_{SEASON}.parquet')
games = pd.read_csv(f'{D}/games.csv')

inj_week = int(inj.week.max())
cur = inj[inj.week == inj_week].copy()
ros_week = int(ros.week.max())
dc_stamp = str(dc.dt.max())
teams = sorted(ros[ros.week == ros_week].team.unique())

# next game for each team in the injury-report week
g = games[(games.season == SEASON) & (games.week == inj_week)]
opp = {}
for r in g.itertuples():
    opp[r.home_team] = dict(opp=r.away_team, home=1, date=r.gameday, time=r.gametime, played=not pd.isna(r.home_score))
    opp[r.away_team] = dict(opp=r.home_team, home=0, date=r.gameday, time=r.gametime, played=not pd.isna(r.home_score))

# role when healthy: each player's average snap share over his last 3 games with snaps, within the team's last 6 games
sn = sn[sn.game_type == 'REG'].copy(); sn['k'] = sn.player.map(name_key)
share = {}
for t, d in sn.groupby('team'):
    wks = sorted(d.week.unique())[-6:]
    d = d[d.week.isin(wks) & ((d.offense_pct.fillna(0) + d.defense_pct.fillna(0)) > 0)].sort_values('week')
    for (pid, k), r in d.groupby(['pfr_player_id', 'k']):
        r = r.tail(3)
        v = (float(r.offense_pct.fillna(0).mean()), float(r.defense_pct.fillna(0).mean()), r.position.iloc[-1])
        share[(t, pid)] = v; share[(t, k)] = v
# injury report and depth charts use gsis ids, snap counts use PFR ids: bridge them through the roster
gsis_pfr = ros.dropna(subset=['gsis_id', 'pfr_id']).drop_duplicates('gsis_id').set_index('gsis_id').pfr_id.to_dict()

# depth chart starters (rank 1 in the latest snapshot), keyed by gsis id and by name
dcl = dc[dc.dt == dc.dt.groupby(dc.team).transform('max')]
st = dcl[dcl.pos_rank == 1]
starter_ids = set(zip(st.team, st.gsis_id.astype(str)))
starter_keys = set(zip(st.team, st.player_name.map(name_key)))
SIDE = {'3WR 1TE': 'offense', 'Base 4-3 D': 'defense', 'Base 3-4 D': 'defense', 'Special Teams': 'special'}
depth = {}
for t, d in st.groupby('team'):
    rows = []
    for r in d.sort_values(['pos_grp', 'pos_slot']).itertuples():
        rows.append(dict(side=SIDE.get(r.pos_grp, r.pos_grp), pos=r.pos_abb, name=r.player_name))
    depth[t] = rows
# the next man up: rank 2 in the same depth-chart slot where the player is rank 1
backup = {}
rank2 = {(r.team, r.pos_grp, r.pos_slot): r.player_name for r in dcl[dcl.pos_rank == 2].itertuples()}
for r in st.itertuples():
    b = rank2.get((r.team, r.pos_grp, r.pos_slot), '')
    backup.setdefault((r.team, str(r.gsis_id)), b); backup.setdefault((r.team, name_key(r.player_name)), b)

# roster counts and moves vs the previous week
STATUS = {'ACT': 'active', 'RES': 'reserve/IR', 'DEV': 'practice squad'}
rw = ros[ros.week == ros_week].copy()
# previous roster = each team's most recent earlier week (teams on a bye have no row that week)
prev_wk = ros[ros.week < ros_week].groupby('team').week.max()
rp = ros[ros.week == ros.team.map(prev_wk)].copy()
for d in (rw, rp): d['k'] = d.full_name.map(name_key)
def moves(t):
    a = rw[rw.team == t].set_index('k'); b = rp[rp.team == t].set_index('k')
    out = []
    for k, r in a.iterrows():
        prev = b.status.get(k) if k in b.index else None
        if isinstance(prev, pd.Series): prev = prev.iloc[0]
        if r.status == 'RES' and prev in ('ACT', None) and prev != 'RES':
            out.append(dict(name=r.full_name, pos=r.position, move='to reserve/IR' if prev == 'ACT' else 'added to reserve/IR'))
        elif r.status == 'ACT' and prev == 'RES':
            out.append(dict(name=r.full_name, pos=r.position, move='activated from reserve/IR'))
        elif r.status == 'ACT' and prev == 'DEV':
            out.append(dict(name=r.full_name, pos=r.position, move='promoted from practice squad'))
        elif r.status == 'ACT' and prev is None:
            out.append(dict(name=r.full_name, pos=r.position, move='signed / acquired'))
    for k, r in b.iterrows():
        if r.status == 'ACT' and (k not in a.index or a.status.get(k) in ('CUT', 'RET', 'TRD', 'EXE')):
            now = a.status.get(k) if k in a.index else None
            if isinstance(now, pd.Series): now = now.iloc[0]
            out.append(dict(name=r.full_name, pos=r.position, move={'TRD': 'traded', 'RET': 'retired', 'CUT': 'released'}.get(now, 'off active roster')))
        elif r.status == 'ACT' and k in a.index and a.status.get(k) == 'DEV':
            out.append(dict(name=r.full_name, pos=r.position, move='moved to practice squad'))
    return out

OL = {'T', 'G', 'C', 'OL', 'OT', 'OG'}
team_rows, players = [], []
for t in teams:
    d = cur[cur.team == t]
    finals = d.report_status.notna().any()
    plist = []
    for r in d.itertuples():
        k = name_key(r.full_name)
        o, df_, spos = share.get((t, gsis_pfr.get(r.gsis_id)), share.get((t, k), (0.0, 0.0, None)))
        gs = r.report_status if isinstance(r.report_status, str) else ('None' if finals else 'Pending')
        if gs == 'Note': gs = 'None'
        pr = practice_code(r.practice_status)
        pp = p_play(gs, pr)
        why = ' '.join(str(x) for x in (r.report_primary_injury, r.practice_primary_injury) if isinstance(x, str))
        if gs in ('None', 'Pending') and 'not injury related' in why.lower():
            pp = max(pp, 0.95)   # veteran rest days and personal matters: not an injury, nearly always plays
        starter = (t, str(r.gsis_id)) in starter_ids or (t, k) in starter_keys
        pos = r.position
        rec = dict(team=t, name=r.full_name, pos=pos, starter=bool(starter), off_share=round(o, 3), def_share=round(df_, 3),
                   practice=pr, status=gs if gs not in ('None', 'Pending') else '', injury=r.report_primary_injury if isinstance(r.report_primary_injury, str) else (r.practice_primary_injury if isinstance(r.practice_primary_injury, str) else ''),
                   p_play=round(pp, 2), exp_off_loss=round(o * (1 - pp), 3), exp_def_loss=round(df_ * (1 - pp), 3),
                   backup=backup.get((t, str(r.gsis_id)), backup.get((t, k), '')))
        plist.append(rec)
    plist.sort(key=lambda x: -(x['exp_off_loss'] + x['exp_def_loss'] + (0.5 if x['pos'] == 'QB' else 0) * (1 - x['p_play'])))
    players += plist
    nonqb = [p for p in plist if p['pos'] != 'QB']
    qbs = [p for p in plist if p['pos'] == 'QB']
    a = rw[rw.team == t]
    gm = opp.get(t, {})
    team_rows.append(dict(
        team=t, opp=gm.get('opp'), home=gm.get('home'), date=gm.get('date'), time=gm.get('time'), played=gm.get('played', False),
        report=len(d) > 0, finals=bool(finals),
        active=int((a.status == 'ACT').sum()), ir=int((a.status == 'RES').sum()), ps=int((a.status == 'DEV').sum()),
        listed=len(plist), starters_listed=sum(p['starter'] for p in plist),
        out=sum(p['status'] in ('Out', 'Doubtful') for p in plist), q=sum(p['status'] == 'Questionable' for p in plist),
        dnp=sum(p['practice'] == 'DNP' for p in plist),
        exp_off=round(sum(p['exp_off_loss'] for p in nonqb), 2), exp_def=round(sum(p['exp_def_loss'] for p in nonqb), 2),
        exp_ol=round(sum(p['exp_off_loss'] for p in nonqb if p['pos'] in OL), 2),
        od_off=round(sum(p['off_share'] for p in nonqb if p['status'] in ('Out', 'Doubtful') and p['off_share'] >= .5), 2),
        od_def=round(sum(p['def_share'] for p in nonqb if p['status'] in ('Out', 'Doubtful') and p['def_share'] >= .5), 2),
        qb=[dict(name=p['name'], practice=p['practice'], status=p['status'], p_play=p['p_play'], starter=p['starter'], backup=p['backup']) for p in qbs],
        moves_since=int(prev_wk.get(t, 0)), moves=moves(t), depth=depth.get(t, [])))

data = dict(stamp=stamp, season=SEASON, inj_week=inj_week, roster_week=ros_week, depth_chart_snapshot=dc_stamp,
            teams_reported=int(cur.team.nunique()), rates=rates.to_dict('records'), teams=team_rows, players=players,
            backtest=json.load(open(f'{HERE}/injury_backtest.json')) if os.path.exists(f'{HERE}/injury_backtest.json') else None)
txt = json.dumps(data, default=lambda o: None if o is None or (isinstance(o, float) and np.isnan(o)) else (float(o) if isinstance(o, np.floating) else int(o) if isinstance(o, np.integer) else bool(o) if isinstance(o, np.bool_) else str(o)), separators=(',', ':'))
import re
txt = re.sub(r'(?<=[:,\[])(NaN|-?Infinity)(?=[,\]}])', 'null', txt)
open(f'{OUT}/availability.json', 'w').write(txt)
snap = pd.DataFrame(players)
snap.insert(0, 'pulled_utc', stamp); snap.insert(1, 'week', inj_week)
fn = f"{OUT}/injury_report_{SEASON}_wk{inj_week:02d}_{stamp[:16].replace(' ', 'T').replace(':', '')}.csv"
snap.to_csv(fn, index=False)
print(f'week {inj_week}: {len(players)} players on report, {data["teams_reported"]} teams reported, roster week {ros_week}, depth {dc_stamp} -> {fn}')
