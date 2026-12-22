"""Build alternative feature tables for backtests without touching the production pipeline.

Usage: python experiments/build_variants.py DATA VARIANT [VARIANT ...]
Runs pipeline/build_team_games.py and pipeline/features.py with small source edits and writes
DATA/exp/<variant>/features.parquet. DATA must already hold the production team_games.parquet / qb_games.parquet.

  base         production features, unchanged
  qb_known     the real starter replaces the expected-QB rule (what a lock made ~90 minutes before kickoff would know)
               also stores qbdelta: his rating minus the ratings of the QBs who produced the team's last 8 games
  qb_rule_delta  qbdelta computed for the QB the production rule expects (no lineup news needed)
  no_status    Out/Doubtful statuses blanked (what a lock made before Friday's report sees for Sunday games)
  no_garbage   team efficiency from plays with win probability 5-95% only
  no_fumbles   team efficiency ignores plays with a lost fumble
  ewma05/ewma12, qbk200/qbk800   slower/faster team form, less/more shrinkage of QB ratings
"""
import sys, os, subprocess
D, names = os.path.abspath(sys.argv[1]), sys.argv[2:]
HERE = os.path.dirname(os.path.abspath(__file__)); PIPE = os.path.join(HERE, '..', 'pipeline')
ENV = {'ewma05': {'EWMA_A': '0.05'}, 'ewma12': {'EWMA_A': '0.12'}, 'qbk200': {'QB_K': '200'}, 'qbk800': {'QB_K': '800'}}

def sub(src, old, new):
    assert src.count(old) == 1, f'expected one match for: {old}'
    return src.replace(old, new)

STARTERS = '''
_p = pd.concat([pd.read_parquet(f'{D}/pbp_{y}.parquet', columns=['game_id', 'play_id', 'posteam', 'qb_dropback', 'passer_player_id']) for y in range(2012, 2027)])
_p = _p[(_p.qb_dropback == 1) & _p.passer_player_id.notna()].sort_values(['game_id', 'play_id'])
_n = _p.groupby(['game_id', 'posteam', 'passer_player_id']).play_id.transform('size')
STARTER = _p[_n >= 3].groupby(['game_id', 'posteam']).passer_player_id.first().to_dict()   # 3+ dropbacks skips trick plays
'''
DELTA = '''
def qb_delta(team, pid):
    h = T[team].qb_hist; n = sum(x[1] for x in h)
    return qb_rating(pid)[0] - sum(qb_rating(x[0])[0] * x[1] for x in h) / n if n else 0.0
'''

def run(v):
    d = f'{D}/exp/{v}'; os.makedirs(d, exist_ok=True)
    for fn in os.listdir(D):
        dst = f'{d}/{fn}'
        if fn.endswith(('.parquet', '.csv')) and not fn.endswith('_now.parquet') and fn != 'features.parquet' and not os.path.lexists(dst):
            os.symlink(f'{D}/{fn}', dst)
    env = dict(os.environ, PYTHONPATH=PIPE, FOUT=f'{d}/features.parquet', **ENV.get(v, {}))
    if v in ('no_garbage', 'no_fumbles'):
        src = open(f'{PIPE}/build_team_games.py').read()
        keep = 'g.wp.between(0.05, 0.95)' if v == 'no_garbage' else 'g.fumble_lost.fillna(0) == 0'
        # turnovers and special teams still use every play; only the per-play efficiency rates are filtered
        src = sub(src, "    pa = g[g['pass'] == 1]", f"    full = g; g = g[{keep}] if ({keep}).sum() >= 15 else g\n    pa = g[g['pass'] == 1]")
        src = sub(src, "'to_rate': g.to.mean(), 'turnovers': g.to.sum()", "'to_rate': full.to.mean(), 'turnovers': full.to.sum()")
        for fn in ('team_games.parquet', 'qb_games.parquet'):
            os.unlink(f'{d}/{fn}')
        open(f'{d}/build.py', 'w').write(src); subprocess.run([sys.executable, f'{d}/build.py', d], check=True, env=env)
    src = open(f'{PIPE}/features.py').read()
    if v == 'qb_known':
        src = sub(src, 'rows = []\n', STARTERS + DELTA + 'rows = []\n')
        src = sub(src, '    rh, nh = qb_rating(qh)', '''    if (g.game_id, h) in STARTER: qh = STARTER[(g.game_id, h)]; qh_chg = qh != T[h].last_qb
    if (g.game_id, a) in STARTER: qa = STARTER[(g.game_id, a)]; qa_chg = qa != T[a].last_qb
    dl_h, dl_a = qb_delta(h, qh), qb_delta(a, qa)
    rh, nh = qb_rating(qh)''')
        src = sub(src, "qbchg_h=int(qh_chg)", "qbdelta_h=dl_h, qbdelta_a=dl_a, qbchg_h=int(qh_chg)")
    if v == 'qb_rule_delta':
        src = sub(src, 'rows = []\n', DELTA + 'rows = []\n')
        src = sub(src, "qbchg_h=int(qh_chg)", "qbdelta_h=qb_delta(h, qh), qbdelta_a=qb_delta(a, qa), qbchg_h=int(qh_chg)")
    if v == 'no_status':
        src = sub(src, "inj_out = inj[inj.report_status.isin(['Out', 'Doubtful'])]", "inj_out = inj.iloc[:0]")
    open(f'{d}/features_variant.py', 'w').write(src)
    subprocess.run([sys.executable, f'{d}/features_variant.py', d], check=True, env=env, stdout=subprocess.DEVNULL)
    print('built', v)

for v in names: run(v)
