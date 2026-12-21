"""Download the free nflverse files the NFL model needs into data/ (or $NFL_DATA).

Past seasons are downloaded once; the current season's files and the schedule are downloaded again every run.
Usage: python refresh/fetch_data.py [--season 2026]
"""
import os, sys, time, argparse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get('NFL_DATA', os.path.join(ROOT, 'data'))
R = 'https://github.com/nflverse/nflverse-data/releases/download'
GAMES = 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'
FIRST = 2012


def download(url, path, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'game-intelligence refresh'})
            with urllib.request.urlopen(req, timeout=300) as r:
                b = r.read()
            with open(path + '.part', 'wb') as f:
                f.write(b)
            os.replace(path + '.part', path)
            return True
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(3 * (i + 1))
    print('FAIL', url, err)
    return False


def files(season):
    """(url, local name, refresh every run?)"""
    out = [(GAMES, 'games.csv', True)]
    for y in range(FIRST, season + 1):
        cur = y == season
        out += [(f'{R}/pbp/play_by_play_{y}.parquet', f'pbp_{y}.parquet', cur),
                (f'{R}/injuries/injuries_{y}.parquet', f'injuries_{y}.parquet', cur),
                (f'{R}/snap_counts/snap_counts_{y}.parquet', f'snap_counts_{y}.parquet', cur)]
    out += [(f'{R}/rosters/roster_{season}.parquet', f'roster_{season}.parquet', True),
            (f'{R}/weekly_rosters/roster_weekly_{season}.parquet', f'roster_weekly_{season}.parquet', True),
            (f'{R}/depth_charts/depth_charts_{season}.parquet', f'depth_charts_{season}.parquet', True)]
    for k in ('passing', 'rushing', 'receiving'):
        out.append((f'{R}/nextgen_stats/ngs_{k}.parquet', f'ngs_{k}.parquet', True))
    return out


def fetch(season, only=None):
    os.makedirs(DATA, exist_ok=True)
    bad = []
    for url, name, refresh in files(season):
        if only and not any(name.startswith(o) for o in only):
            continue
        p = os.path.join(DATA, name)
        if refresh or not os.path.exists(p) or os.path.getsize(p) == 0:
            ok = download(url, p)
            print(('ok  ' if ok else 'FAIL'), name, flush=True)
            if not ok:
                bad.append(name)
    if bad:
        sys.exit('Could not download: ' + ', '.join(bad))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--season', type=int, default=int(os.environ.get('SEASON', 2026)))
    a = ap.parse_args()
    fetch(a.season)
