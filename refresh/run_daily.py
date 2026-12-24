"""One-command NFL refresh. No Claude needed.

  python refresh/run_daily.py                  # model + availability
  python refresh/run_daily.py --availability   # rosters and injury report only (Wed-Fri practice days)
  python refresh/run_daily.py --skip-download  # re-run with data already downloaded

Model refresh: download nflverse data -> build_team_games -> features -> model -> export.
Writes site/data.json and site/eval.json, and adds the upcoming week's forecasts to locks/ (never overwrites a lock).
Availability refresh: writes site/availability.json and a timestamped availability/injury_report_*.csv snapshot.
"""
import os, sys, glob, json, shutil, argparse, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_data  # noqa: E402

ROOT = fetch_data.ROOT
DATA = fetch_data.DATA
OUT = os.environ.get('NFL_OUT', os.path.join(DATA, 'out'))
PIPE = os.path.join(ROOT, 'pipeline')
SITE = os.path.join(ROOT, 'site')
LOCKS = os.path.join(ROOT, 'locks')
SNAPS = os.path.join(ROOT, 'availability')


def run(script, *args, season=None):
    env = dict(os.environ, SEASON=str(season)) if season else None
    subprocess.run([sys.executable, '-I', os.path.join(PIPE, script), *args], check=True, cwd=PIPE, env=env)


def availability(season):
    if not os.path.exists(os.path.join(PIPE, 'play_rates.csv')):
        print('play_rates.csv missing: building it once from 2016-2025 history')
        run('play_rates.py', DATA)
    run('availability.py', DATA, OUT, season=season)
    shutil.copy(os.path.join(OUT, 'availability.json'), os.path.join(SITE, 'availability.json'))
    os.makedirs(SNAPS, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, 'injury_report_*.csv')):
        dst = os.path.join(SNAPS, os.path.basename(f))
        if not os.path.exists(dst):  # snapshots are append-only
            shutil.copy(f, dst)
    print('site/availability.json updated')


def model():
    run('build_team_games.py', DATA)
    run('features.py', DATA)
    run('model.py', DATA, OUT)
    run('export.py', DATA, OUT, LOCKS)
    shutil.copy(os.path.join(OUT, 'dashboard.json'), os.path.join(SITE, 'data.json'))
    shutil.copy(os.path.join(OUT, 'eval.json'), os.path.join(SITE, 'eval.json'))
    print('site/data.json and site/eval.json updated; upcoming week locked in locks/')


def betting_plan():
    """Grade past picks and add new ones inside the $50 allowance; site/betplan.json is the page's data and the ledger."""
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'betting', 'plan.py'), os.path.join(SITE, 'data.json'), os.path.join(SITE, 'betplan.json')], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--season', type=int, default=int(os.environ.get('SEASON', 2026)))
    ap.add_argument('--availability', action='store_true', help='rosters and injury report only')
    ap.add_argument('--skip-download', action='store_true')
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if not a.skip_download:
        fetch_data.fetch(a.season)
    if not a.availability:
        model()
        betting_plan()
    availability(a.season)


if __name__ == '__main__':
    main()
