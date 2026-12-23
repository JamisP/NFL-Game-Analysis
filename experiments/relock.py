"""Second, near-kickoff lock with confirmed starting QBs. Uses the frozen model E and never edits an existing row.

Usage: python experiments/relock.py DATA OUT_CSV STARTERS.json
STARTERS.json: {"2026_16_HOU_PHI": {"home": "<gsis id>", "away": "<gsis id>", "source": "<where confirmed>"}, ...}
DATA: freshly downloaded nflverse files (refresh/fetch_data.py) after pipeline/build_team_games.py.
Only games listed in STARTERS.json that have not kicked off and are not in OUT_CSV yet are added.
The QB-change flag is set when the starter differs from the team's last starter, as in the 2018-26 backtest.
"""
import sys, os, json, datetime as dt, subprocess, tempfile, zoneinfo, pandas as pd
D, OUTCSV, SFILE = map(os.path.abspath, sys.argv[1:4])
PIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline')
ST = json.load(open(SFILE)); tmp = tempfile.mkdtemp()
def sub(s, a, b):
    assert s.count(a) == 1, a
    return s.replace(a, b)
src = open(f'{PIPE}/features.py').read()
src = sub(src, '    rh, nh = qb_rating(qh)', '''    if g.game_id in ST:
        qh, qa = ST[g.game_id]['home'], ST[g.game_id]['away']; qh_chg, qa_chg = qh != T[h].last_qb, qa != T[a].last_qb
    rh, nh = qb_rating(qh)''')
src = sub(src, 'rows = []\n', f'import json as _j; ST = _j.load(open({SFILE!r}))\nrows = []\n')
open(f'{tmp}/feat.py', 'w').write(src)
env = dict(os.environ, PYTHONPATH=PIPE, FOUT=f'{tmp}/features.parquet', FIN=f'{tmp}/features.parquet', PYTHONWARNINGS='ignore')
for cmd in ([f'{tmp}/feat.py', D], [f'{PIPE}/model.py', D, tmp]):
    subprocess.run([sys.executable, *cmd], check=True, env=env, stdout=subprocess.DEVNULL)
f = pd.read_parquet(f'{tmp}/predictions_all.parquet'); f = f[f.game_id.isin(ST)]
now = dt.datetime.now(dt.timezone.utc); et = zoneinfo.ZoneInfo('America/New_York')
old = pd.read_csv(OUTCSV) if os.path.exists(OUTCSV) else pd.DataFrame(columns=['game_id'])
rows = []
for r in f.itertuples():
    ko = dt.datetime.fromisoformat(f'{r.gameday.date()} {r.gametime}').replace(tzinfo=et)
    if r.game_id in set(old.game_id) or now >= ko or not pd.isna(r.home_score):
        print('skipped (already locked or kicked off):', r.game_id); continue
    rows.append(dict(game_id=r.game_id, kickoff_et=f'{r.gameday.date()} {r.gametime}', away=r.away, home=r.home, **{f'{k}_home': round(getattr(r, k), 4) for k in 'EABCD'},
                     proj_margin_home=round(r.margin, 1), proj_total=round(r.total, 1), qb_home=r.qbname_h, qb_away=r.qbname_a,
                     market_home_novig=round(r.mkt_home, 4), spread_line=r.spread_line, forecast_timestamp_utc=now.strftime('%Y-%m-%dT%H:%MZ'),
                     model_version='NFL v1.0 E (frozen 2013-2024 coefficients), confirmed QBs', qb_source=ST[r.game_id].get('source', '')))
if rows: pd.concat([old, pd.DataFrame(rows)] if len(old) else [pd.DataFrame(rows)]).to_csv(OUTCSV, index=False)
print(f'added {len(rows)} games to {OUTCSV}')
