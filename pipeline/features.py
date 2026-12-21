"""Walk every game in date order and write pre-game features (only information known before kickoff)."""
import sys, math, pandas as pd, numpy as np
from collections import defaultdict, deque
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from geo import TEAM_LL, TEAM_TZ, hav, site_ll
D = sys.argv[1] if len(sys.argv) > 1 else '/tmp/nfldata'

games = pd.read_csv(f'{D}/games.csv')
games = games[games.season >= 2012].copy()
games['gameday'] = pd.to_datetime(games.gameday)
games = games.sort_values(['gameday', 'gametime', 'game_id']).reset_index(drop=True)
tg = pd.read_parquet(f'{D}/team_games.parquet').set_index(['game_id', 'team'])
qbg = pd.read_parquet(f'{D}/qb_games.parquet')
qb_by_game = {k: v for k, v in qbg.groupby('game_id')}
inj = pd.concat([pd.read_parquet(f'{D}/injuries_{y}.parquet') for y in range(2012, 2027)], ignore_index=True)
inj_out = inj[inj.report_status.isin(['Out', 'Doubtful'])]
inj_map = defaultdict(set)      # (season, week, team) -> names out
inj_ids = defaultdict(set)
for r in inj_out.itertuples():
    inj_map[(r.season, r.week, r.team)].add(r.full_name)
    inj_ids[(r.season, r.week, r.team)].add(r.gsis_id)
latest_inj_week = inj[inj.season == 2026].week.max()
snaps = pd.concat([pd.read_parquet(f'{D}/snap_counts_{y}.parquet') for y in range(2012, 2027)], ignore_index=True)
snap_by_game = {k: v for k, v in snaps.groupby('game_id')}
names = pd.concat([pd.read_parquet(f'{D}/qb_games.parquet')[['passer_player_id', 'passer_player_name']]]).drop_duplicates('passer_player_id').set_index('passer_player_id').passer_player_name.to_dict()
# full QB names from rosters where possible
try:
    ro = pd.read_parquet(f'{D}/roster_2026.parquet')
    names.update(ro.dropna(subset=['gsis_id']).set_index('gsis_id').full_name.to_dict())
except Exception:
    pass

import os
A = float(os.environ.get('EWMA_A', 0.08))  # EWMA weight per game
CARRY = float(os.environ.get('CARRY', 0.75))
FOUT = os.environ.get('FOUT', f'{D}/features.parquet')
STATS = ['epa', 'pass_epa', 'rush_epa', 'sr', 'sack_rate', 'expl', 'to_rate']
LG = {'epa': 0.0, 'pass_epa': 0.05, 'rush_epa': -0.08, 'sr': 0.43, 'sack_rate': 0.065, 'expl': 0.085, 'to_rate': 0.02}

class Team:
    def __init__(s):
        s.elo = 1500.0; s.off = dict(LG); s.dfn = dict(LG); s.pf = 22.0; s.pa = 22.0; s.tom = 0.0; s.st = 0.0
        s.proe = 0.0; s.last_date = None; s.last_qb = None; s.qb_hist = deque(maxlen=8); s.snap_hist = deque(maxlen=3)
        s.wins = 0.0; s.gp = 0.0; s.season = None; s.games_season = 0
T = defaultdict(Team)
class QB:
    def __init__(s): s.sum = 0.0; s.n = 0.0; s.cp = 0.0; s.cpn = 0.0; s.season = None
Q = defaultdict(QB)
QB_PRIOR, QB_K = -0.08, float(os.environ.get('QB_K', 400.0))
def qb_rating(pid):
    if pid is None or pid not in Q: return QB_PRIOR - 0.07, 0.0
    q = Q[pid]; return (q.sum + QB_PRIOR * QB_K) / (q.n + QB_K), q.n

def new_season(t, season):
    if t.season is not None and t.season != season:
        t.elo = 1500 + (t.elo - 1500) * 2 / 3
        for k in STATS:
            t.off[k] = LG[k] + CARRY * (t.off[k] - LG[k]); t.dfn[k] = LG[k] + CARRY * (t.dfn[k] - LG[k])
        t.pf = 22 + 0.6 * (t.pf - 22); t.pa = 22 + 0.6 * (t.pa - 22); t.tom *= 0.5; t.st *= 0.5
        t.wins *= 0.0; t.gp = 0.0; t.games_season = 0
    t.season = season

def expected_qb(team, season, week):
    t = T[team]; out = inj_ids.get((season, week, team), set())
    cand = t.last_qb
    if cand is not None and cand not in out:
        return cand, False
    counts = defaultdict(int)
    for pid, n in t.qb_hist:
        if pid not in out and pid != cand: counts[pid] += n
    if counts:
        return max(counts, key=counts.get), True
    return None, True

def key_players(team):
    t = T[team]; agg = defaultdict(lambda: [0.0, 0.0, None])
    for g in t.snap_hist:
        for r in g:
            a = agg[r[0]]; a[0] += r[1]; a[1] += r[2]; a[2] = r[3]
    n = max(len(t.snap_hist), 1)
    return {nm: (o / n, d / n, pos) for nm, (o, d, pos) in agg.items()}

OL = {'T', 'G', 'C', 'OL', 'OT', 'OG'}; PR = {'DE', 'DT', 'NT', 'OLB', 'DL', 'EDGE'}; DB = {'CB', 'S', 'FS', 'SS', 'DB'}; SK = {'WR', 'TE', 'RB', 'FB'}
def injury_load(team, season, week):
    out = inj_map.get((season, week, team), set())
    kp = key_players(team); r = dict(inj_off=0.0, inj_def=0.0, inj_ol=0.0, inj_pr=0.0, inj_db=0.0, inj_sk=0.0, inj_names=[])
    for nm in out:
        if nm not in kp: continue
        o, d, pos = kp[nm]
        if pos == 'QB': continue
        if o >= 0.5: r['inj_off'] += o; r['inj_names'].append(f'{nm} ({pos})')
        if d >= 0.5: r['inj_def'] += d; r['inj_names'].append(f'{nm} ({pos})')
        if pos in OL and o >= 0.5: r['inj_ol'] += o
        if pos in SK and o >= 0.5: r['inj_sk'] += o
        if pos in PR and d >= 0.5: r['inj_pr'] += d
        if pos in DB and d >= 0.5: r['inj_db'] += d
    return r

def ml_prob(ml):
    if pd.isna(ml): return np.nan
    return -ml / (-ml + 100) if ml < 0 else 100 / (ml + 100)

rows = []
for g in games.itertuples():
    h, a = g.home_team, g.away_team
    for tm in (h, a): new_season(T[tm], g.season)
    th, ta = T[h], T[a]
    neutral = g.location == 'Neutral'
    site = site_ll(h, g.stadium, neutral) or TEAM_LL[h]
    travel_a = hav(TEAM_LL[a], site); travel_h = hav(TEAM_LL[h], site)
    tz_a = TEAM_TZ[a] - TEAM_TZ[h] if not neutral else 0
    week = g.week
    qh, qh_chg = expected_qb(h, g.season, week); qa, qa_chg = expected_qb(a, g.season, week)
    rh, nh = qb_rating(qh); ra, na = qb_rating(qa)
    ih = injury_load(h, g.season, week); ia = injury_load(a, g.season, week)
    pm, pmh = ml_prob(g.away_moneyline), ml_prob(g.home_moneyline)
    mkt = pmh / (pm + pmh) if not (np.isnan(pm) or np.isnan(pmh)) else np.nan
    roof = str(g.roof) if isinstance(g.roof, str) else ''
    indoor = roof in ('dome', 'closed')
    temp = 70.0 if indoor else (g.temp if not pd.isna(g.temp) else np.nan)
    wind = 0.0 if indoor else (g.wind if not pd.isna(g.wind) else np.nan)
    row = dict(game_id=g.game_id, season=g.season, week=week, game_type=g.game_type, gameday=g.gameday, gametime=g.gametime,
               home=h, away=a, home_score=g.home_score, away_score=g.away_score, spread_line=g.spread_line, total_line=g.total_line,
               home_ml=g.home_moneyline, away_ml=g.away_moneyline, mkt_home=mkt, div_game=g.div_game, neutral=int(neutral), roof=roof,
               surface=g.surface, stadium=g.stadium, temp=temp, wind=wind,
               elo_h=th.elo, elo_a=ta.elo, pf_h=th.pf, pa_h=th.pa, pf_a=ta.pf, pa_a=ta.pa, tom_h=th.tom, tom_a=ta.tom,
               st_h=th.st, st_a=ta.st, wp_h=(th.wins + 2) / (th.gp + 4), wp_a=(ta.wins + 2) / (ta.gp + 4),
               rest_h=g.home_rest, rest_a=g.away_rest, travel_a=travel_a, travel_h=travel_h, tz_a=tz_a,
               qb_h=qh, qb_a=qa, qbname_h=names.get(qh, '—'), qbname_a=names.get(qa, '—'), qbr_h=rh, qbr_a=ra, qbn_h=nh, qbn_a=na,
               qbchg_h=int(qh_chg), qbchg_a=int(qa_chg), actual_qb_h=g.home_qb_id, actual_qb_a=g.away_qb_id,
               games_h=th.games_season, games_a=ta.games_season)
    for k in STATS:
        row[f'off_{k}_h'] = th.off[k]; row[f'def_{k}_h'] = th.dfn[k]; row[f'off_{k}_a'] = ta.off[k]; row[f'def_{k}_a'] = ta.dfn[k]
    for k, v in ih.items(): row[f'{k}_h'] = v
    for k, v in ia.items(): row[f'{k}_a'] = v
    rows.append(row)
    # ---------- update state with result ----------
    if pd.isna(g.home_score):
        continue
    hs, as_ = g.home_score, g.away_score
    hfa = 0 if neutral else 48
    exp_h = 1 / (1 + 10 ** (-(th.elo + hfa - ta.elo) / 400))
    res = 1.0 if hs > as_ else 0.0 if hs < as_ else 0.5
    mov = abs(hs - as_); diff = (th.elo + hfa - ta.elo) * (1 if res == 1 else -1 if res == 0 else 0)
    mult = math.log(mov + 1) * 2.2 / (diff * 0.001 + 2.2)
    delta = 20 * mult * (res - exp_h)
    th.elo += delta; ta.elo -= delta
    # efficiency (opponent adjusted)
    mean_off = {k: np.mean([T[x].off[k] for x in T]) for k in STATS}; mean_def = {k: np.mean([T[x].dfn[k] for x in T]) for k in STATS}
    for tm, op, pts_f, pts_a in ((h, a, hs, as_), (a, h, as_, hs)):
        t, o = T[tm], T[op]
        try:
            ro_ = tg.loc[(g.game_id, tm)]; rd_ = tg.loc[(g.game_id, op)]
        except KeyError:
            ro_ = rd_ = None
        if ro_ is not None:
            for k in STATS:
                if not pd.isna(ro_[k]):
                    t.off[k] += A * ((ro_[k] - (o.dfn[k] - mean_def[k])) - t.off[k])
                if not pd.isna(rd_[k]):
                    t.dfn[k] += A * ((rd_[k] - (o.off[k] - mean_off[k])) - t.dfn[k])
            t.tom += A * ((rd_.turnovers - ro_.turnovers) - t.tom)
            t.st += A * (((ro_.st_epa if not pd.isna(ro_.st_epa) else 0) - (rd_.st_epa if not pd.isna(rd_.st_epa) else 0)) - t.st)
            if not pd.isna(ro_.passer_player_id):
                t.last_qb = ro_.passer_player_id
        t.pf += A * (pts_f - t.pf); t.pa += A * (pts_a - t.pa)
        t.wins += 1.0 if pts_f > pts_a else 0.5 if pts_f == pts_a else 0.0; t.gp += 1; t.games_season += 1
        t.last_date = g.gameday
    qg = qb_by_game.get(g.game_id)
    if qg is not None:
        for r in qg.itertuples():
            q = Q[r.passer_player_id]
            if q.season != g.season and q.season is not None:
                q.sum *= 0.75; q.n *= 0.75
            q.season = g.season
            q.sum += r.qb_epa * r.db; q.n += r.db
            T[r.posteam].qb_hist.append((r.passer_player_id, r.db))
    sg = snap_by_game.get(g.game_id)
    if sg is not None:
        for tm in (h, a):
            s = sg[sg.team == tm]
            T[tm].snap_hist.append([(r.player, r.offense_pct or 0, r.defense_pct or 0, r.position) for r in s.itertuples()])

df = pd.DataFrame(rows)
df['inj_names_h'] = df.inj_names_h.apply(lambda x: '; '.join(x)); df['inj_names_a'] = df.inj_names_a.apply(lambda x: '; '.join(x))
df.to_parquet(FOUT)
# current team ratings snapshot
snap = []
for tm, t in T.items():
    if tm not in TEAM_LL or tm in ('OAK', 'SD', 'STL'): continue
    r = dict(team=tm, elo=t.elo, pf=t.pf, pa=t.pa, tom=t.tom, st=t.st, last_qb=t.last_qb, last_qb_name=names.get(t.last_qb, '—'),
             qb_rating=qb_rating(t.last_qb)[0], wins=t.wins, gp=t.gp)
    for k in STATS: r[f'off_{k}'] = t.off[k]; r[f'def_{k}'] = t.dfn[k]
    snap.append(r)
pd.DataFrame(snap).to_parquet(f'{D}/team_ratings_now.parquet')
qbs = pd.DataFrame([dict(qb=k, name=names.get(k, k), rating=qb_rating(k)[0], n=v.n, season=v.season) for k, v in Q.items()])
qbs.to_parquet(f'{D}/qb_ratings_now.parquet')
print(df.shape, 'latest injury week', latest_inj_week)
