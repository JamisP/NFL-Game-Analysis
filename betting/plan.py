"""$50 betting plan (paper plan; analysis, not a guarantee). The same file works for the NFL and the NBA.

  python betting/plan.py site/data.json site/betplan.json            # grade old picks, add picks for this week / today
  python betting/plan.py site/data.json site/betplan.json --dry-run  # print the result, write nothing

NFL: $50 per week. NBA: $50 per day. The sport is read from data.json.
Same rules as the NHL plan (betting/v2/plan.py there):
- Win chance used = 50% model + 50% market (no-vig). Moneyline: model E. Spread: the chance the projected margin covers
  the line, from a normal curve with the model's historical miss (resid_sd). Spreads cover both sides: giving and taking points.
- Bet only when that chance beats the price by 3% or more, prices -200 to +200, at most one bet per game.
- NFL only: no new bet on a game while its quarterback is uncertain, meaning the schedule lists a different starter than the model
  assumed, or the injury report (availability.json next to data.json) gives the expected starter under 50% to play. The model
  can't see that news and the betting line can, so the gap is not a real edge. A later run can still add the game.
- Stake = quarter Kelly on a $500 notional bankroll, max $15 a bet, never more than the $50 allowance. Unused money is not bet.

betplan.json is both what the dashboard reads and the ledger. A pick is never changed or removed once written; a later run in the
same week or day can only add picks for games that have not started, with what is left of the allowance. Pass the live
betplan.json in every time, so the record carries over.
"""
import argparse, datetime as dt, json, math, os
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')
RULES = dict(budget=50, bankroll=500, kelly=.25, max_bet=15, min_edge=.03, min_price=-200, max_price=200, weight_model=.5)
NBA_EARLY = 17  # NBA games tomorrow that tip before 5 PM ET are planned today, because the daily refresh runs about 4:45 PM ET


def num(x):
    """Price or line as a number; ESPN sends prices as strings like '+104' and 'EVEN'."""
    if x is None or x == '' or (isinstance(x, float) and math.isnan(x)):
        return None
    if isinstance(x, str):
        x = x.strip().upper()
        if x in ('EVEN', 'EV'):
            return 100.0
        try:
            return float(x.replace('+', ''))
        except ValueError:
            return None
    return float(x)


def dec(am):
    return 1 + am / 100 if am > 0 else 1 + 100 / abs(am)


def norm_cdf(z):
    return .5 * (1 + math.erf(z / math.sqrt(2)))


def sport_of(d):
    return 'NFL' if 'weeks' in d else 'NBA'


def start_et(g):
    fmt = '%Y-%m-%d %I:%M %p' if str(g.get('time', '')).upper().endswith('M') else '%Y-%m-%d %H:%M'
    try:
        return dt.datetime.strptime(f"{g['date']} {g['time']}", fmt).replace(tzinfo=ET)
    except (ValueError, KeyError, TypeError):
        return None


def home_line(g, sport):
    """Points added to the home score: -3.5 means the home team gives 3.5. nflverse stores the opposite sign."""
    s = num(g.get('spread'))
    return None if s is None else (-s if sport == 'NFL' else s) + 0.0


def candidates(g, sport, sd, r=RULES):
    """Every bet available on one game, with its edge."""
    out = []

    def add(market, line, side_prices, model_home, assumed):
        imp = [1 / dec(p) for p in side_prices]
        mkt_home = imp[0] / (imp[0] + imp[1])
        for i, team in enumerate((g['home'], g['away'])):
            model, mkt = (model_home, mkt_home) if i == 0 else (1 - model_home, 1 - mkt_home)
            price = side_prices[i]
            est = r['weight_model'] * model + (1 - r['weight_model']) * mkt
            edge = est * dec(price) - 1
            ln = None if line is None else (line if i == 0 else -line) + 0.0
            out.append(dict(game_id=str(g['id']), date=g['date'], time=g['time'], matchup=f"{g['away']} @ {g['home']}", away=g['away'], home=g['home'],
                            team=team, market=market, line=ln, price=int(price), price_assumed=assumed, model_p=round(model, 4), market_p=round(mkt, 4),
                            est_p=round(est, 4), breakeven=round(1 / dec(price), 4), edge=round(edge, 4)))

    h, a = num(g.get('home_ml')), num(g.get('away_ml'))
    if h and a and g.get('E') is not None:
        add('Moneyline', None, (h, a), float(g['E']), False)
    line = home_line(g, sport)
    if line is not None and g.get('margin') is not None and sd:
        ho, ao = num(g.get('home_spread_odds')), num(g.get('away_spread_odds'))
        assumed = not (ho and ao)
        add('Spread', line, (-110.0, -110.0) if assumed else (ho, ao), norm_cdf((float(g['margin']) + line) / sd), assumed)
    return out


def hold_reason(g, avail):
    """Why a game can't be bet right now, or None. Only NFL games carry these fields."""
    for t in g.get('qb_differs') or []:
        s = 'h' if t == g['home'] else 'a'
        return f"{t}'s starter is unclear: model assumed {g[f'qb_{s}']}, schedule lists {g.get(f'qb_listed_{s}')}"
    if avail and 'week' in g and avail.get('inj_week') == g['week']:
        for s, t in (('a', g['away']), ('h', g['home'])):
            for p in avail['players']:
                if p['team'] == t and p['pos'] == 'QB' and p['name'] == g.get(f'qb_{s}') and p['p_play'] is not None and p['p_play'] < .5:
                    return f"{p['name']} ({t}) is about {p['p_play']:.0%} to play"
    return None


def choose(cands, left, r=RULES):
    """Best bet per game that clears the bar, staked with quarter Kelly inside what is left of the allowance."""
    best = {}
    for c in cands:
        if not c.get('hold') and c['edge'] >= r['min_edge'] and r['min_price'] <= c['price'] <= r['max_price']:
            if c['game_id'] not in best or c['edge'] > best[c['game_id']]['edge']:
                best[c['game_id']] = c
    picks = sorted(best.values(), key=lambda c: -c['edge'])
    if not picks or left < 1:
        return []
    raw = [min(c['edge'] / (dec(c['price']) - 1) * r['kelly'] * r['bankroll'], r['max_bet']) for c in picks]
    scale = min(1, left / sum(raw))
    # whole dollars; leftover dollars go to the largest remainders, so the total never passes the allowance
    exact = [x * scale for x in raw]
    stakes = [math.floor(x + 1e-9) for x in exact]
    spare = min(math.floor(sum(exact) + .5), math.floor(left)) - sum(stakes)
    for i in sorted(range(len(exact)), key=lambda i: stakes[i] - exact[i])[:max(spare, 0)]:
        stakes[i] += 1
    return [dict(c, stake=s) for c, s in zip(picks, stakes) if s >= 1]


def grade(p, home_score, away_score):
    m = (home_score - away_score) * (1 if p['team'] == p['home'] else -1) + (p['line'] or 0)
    if m == 0:
        return 'push', 0.0
    return ('win', round(p['stake'] * (dec(p['price']) - 1), 2)) if m > 0 else ('loss', -float(p['stake']))


def periods(d, sport, now):
    """[(key, label, games)] to plan now: the NFL week in progress or next, or today in the NBA plus tomorrow's early games."""
    live = [(g, start_et(g)) for g in d['slate']]
    live = [(g, s) for g, s in live if s and s > now]
    if not live:
        return []
    if sport == 'NFL':
        season, week = min((g['season'], g['week']) for g, _ in live)
        return [(f'{season}-W{week:02d}', f'Week {week}', [g for g, _ in live if (g['season'], g['week']) == (season, week)])]
    today, tom = now.astimezone(ET).date(), now.astimezone(ET).date() + dt.timedelta(days=1)
    out = [(str(today), today.strftime('%a, %b ') + str(today.day), [g for g, s in live if s.date() == today]),
           (str(tom), tom.strftime('%a, %b ') + str(tom.day), [g for g, s in live if s.date() == tom and s.hour < NBA_EARLY])]
    return [p for p in out if p[2]]


def update(d, old, now, r=RULES, avail=None):
    sport = sport_of(d)
    if old and old.get('sport') != sport:
        raise SystemExit(f"betplan.json is for {old.get('sport')}, data.json is {sport}")
    sd = d['eval']['resid_sd'] if sport == 'NFL' else d['resid_sd']
    picks = [dict(p) for p in (old or {}).get('picks', [])]
    # grade
    res = {(g['date'], g['away'], g['home']): g for g in d['history']} | {g['id']: g for g in d['history'] if g.get('id')}
    for p in picks:
        g = res.get(p['game_id']) or res.get((p['date'], p['away'], p['home']))
        if p['result'] == 'pending' and g:
            p['result'], p['profit'] = grade(p, g['hs'], g['as_'])
            p['score'] = f"{g['away']} {g['as_']}, {g['home']} {g['hs']}"
    # plan
    stamp = now.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    plans = {p['key']: p for p in (old or {}).get('plans', [])}
    for key, label, games in periods(d, sport, now):
        cands = [dict(c, hold=why) if why else c for g in games for why in [hold_reason(g, avail)] for c in candidates(g, sport, sd, r)]
        if not cands:
            continue  # no prices yet: say nothing instead of recording a pass
        mine = [p for p in picks if p['period'] == key]
        taken = {p['game_id'] for p in mine}
        left = r['budget'] - sum(p['stake'] for p in mine)
        new = choose([c for c in cands if c['game_id'] not in taken], left, r)
        picks += [dict(c, period=key, picked_utc=stamp, data_stamp=d['stamp'], result='pending', profit=None) for c in new]
        prev = plans.get(key, {})
        # keep the last look at each game, so games already played this week stay in the list
        seen = {c['game_id'] for c in cands}
        considered = [c for c in prev.get('considered', []) if c['game_id'] not in seen] + cands
        plans[key] = dict(key=key, label=label, first_utc=prev.get('first_utc', stamp), updated_utc=stamp, data_stamp=d['stamp'],
                          games=len({c['game_id'] for c in considered}), considered=sorted(considered, key=lambda c: -c['edge']))
    keep = sorted(plans)[-3:]  # full price lists only for recent plans; every pick is kept
    plans = [plans[k] if k in keep else {x: y for x, y in plans[k].items() if x != 'considered'} for k in sorted(plans)]
    return dict(sport=sport, unit='week' if sport == 'NFL' else 'day', rules=dict(r), updated_utc=stamp, plans=plans, picks=picks,
                **({'backtest': old['backtest']} if old and old.get('backtest') else {}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('data')
    ap.add_argument('betplan', help='read as the ledger if it exists, then rewritten')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    with open(a.data, encoding='utf-8') as f:
        d = json.load(f)
    old = None
    if os.path.exists(a.betplan):
        with open(a.betplan, encoding='utf-8') as f:
            old = json.load(f)
    avail = None
    avail_path = os.path.join(os.path.dirname(os.path.abspath(a.data)), 'availability.json')
    if os.path.exists(avail_path):
        with open(avail_path, encoding='utf-8') as f:
            avail = json.load(f)
    out = update(d, old, dt.datetime.now(dt.timezone.utc), avail=avail)
    if not a.dry_run:
        with open(a.betplan + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(out, f, separators=(',', ':'), allow_nan=False)
        os.replace(a.betplan + '.tmp', a.betplan)
    done = [p for p in out['picks'] if p['result'] != 'pending']
    print(f"{out['sport']}: {len(done)} graded, profit ${sum(p['profit'] for p in done):.2f}")
    for pl in out['plans'][-2:]:
        mine = [p for p in out['picks'] if p['period'] == pl['key']]
        print(f"{pl['label']}: ${sum(p['stake'] for p in mine)} of ${out['rules']['budget']} on {len(mine)} bets" if mine else f"{pl['label']}: pass")
        for p in mine:
            print(f"  ${p['stake']:>2} {p['team']} {p['market']}{'' if p['line'] is None else f' {p['line']:+g}'} ({p['price']:+d}) {p['matchup']} edge {p['edge']:.1%} {p['result']}")


if __name__ == '__main__':
    main()
