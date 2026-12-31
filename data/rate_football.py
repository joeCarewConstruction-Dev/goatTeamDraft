"""Turn .cache/raw.json into app/football.json: rating curves, points per position, today's baseline.

The points come from a fit of every team season since 1970: how much a team's average margin moved
with the value it had at each position, after both are adjusted for the strength of its opponents. Run after build_football.py.
"""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / '.cache'
o = json.load(open(C / 'raw.json'))
NEED = dict(QB=1, RB=2, WR=2, TE=2, OL=1, DL=1, ILB=1, OLB=2, DB=2, SS=1)
IDX = {'OL': 2, 'DL': 4}

# value at each position, per team season
have = defaultdict(lambda: defaultdict(list))
for n, t, sl, L, _ in o['players']:
    for y, v, pb, _ in L: have[(t, y)][sl[0]].append(v)
X = {}
for u in o['units']:
    h = have[(u[0], u[1])]
    X[(u[0], u[1])] = {s: u[IDX[s]] if s in IDX else (sum(sorted(h[s])[-k:]) + 2 * max(0, k - len(h[s]))) / k for s, k in NEED.items()}
X = pd.DataFrame(X).T

# judge each season against its own era: passing counted for less in 1985 than it does now
for s in NEED:
    if s in IDX: continue
    yr = X[s].groupby(level=1).mean(); smooth = yr.rolling(5, center=True, min_periods=3).mean(); era = (yr.mean() / smooth).clip(*(.8, 1.2) if s == 'TE' else (.7, 1.45))
    X[s] *= X.index.get_level_values(1).map(era)
    for p in o['players']:
        if p[2][0] == s:
            for x in p[3]: x[1] = round(x[1] * era[x[0]], 1)

# average margin, per team season
src = (ROOT / 'data/build_football.py').read_text()
env = dict(FIRST=o['first'], LAST=o['last']); exec(src[src.index('# ---------- franchises'):src.index('# ---------- positions')], env)
g = pd.read_csv(C / 'teamgames.csv', dtype=str, usecols=['postseason', 'away_team', 'home_team', 'date', 'away_score', 'home_score'])
g = g[g.postseason == '0']; d = pd.to_datetime(g.date); g['y'] = d.dt.year - (d.dt.month < 6)
score = []                                        # (season, team, opponent, points for, points against), both sides of every game
def add(y, a, h, pa, ph): score.extend([(y, a, h, pa, ph), (y, h, a, ph, pa)])
for r in g.itertuples():
    a, h = env['BYNAME'].get((r.away_team, r.y)), env['BYNAME'].get((r.home_team, r.y))
    if a and h: add(r.y, a, h, int(r.away_score), int(r.home_score))
old = pd.read_csv(C / 'legacy_defense_games.csv'); old = old[old.season.between(o['first'], 1977)]
for _, r in old.groupby('game_id'):               # one row per side, each with the points it allowed
    if len(r) == 2:
        a, h = r.itertuples(); add(a.season, env['fran'](a.team, a.season), env['fran'](h.team, h.season), h.points_allowed, a.points_allowed)
new = pd.read_csv(C / 'games.csv', low_memory=False); new = new[(new.season > max(x[0] for x in score)) & (new.game_type == 'REG') & new.home_score.notna()]
for r in new.itertuples(): add(r.season, env['fran'](r.away_team, r.season), env['fran'](r.home_team, r.season), r.away_score, r.home_score)
score = pd.DataFrame(score, columns=['y', 't', 'opp', 'pf', 'pa'])

# strength of schedule: solve each season for every team's offense and defense at once, in points a game
# better than average, so that beating a good team counts for more. Then average the opponents faced.
SOS = {}                                          # (team, season) -> defenses its offense faced, offenses its defense faced
for y, d in score.groupby('y'):
    ts = sorted(set(d.t)); n = len(ts); i = d.t.map(ts.index).values; j = d.opp.map(ts.index).values; k = np.arange(len(d))
    M = np.zeros((len(d), 2 * n)); M[k, i] = 1; M[k, n + j] = -1
    z = np.linalg.solve(M.T @ M + 2 * np.eye(2 * n), M.T @ (d.pf - d.pf.mean()).values)       # the 2 pulls short seasons toward average
    for q, t in enumerate(ts): SOS[(t, y)] = (z[n:][j[i == q]].mean(), z[:n][j[i == q]].mean())
m = (score.pf - score.pa).groupby([score.t, score.y]).mean(); m.index.names = [None, None]
OFF = ('QB', 'RB', 'WR', 'TE', 'OL')
def model(X, target):
    J = X.join(target.rename('m'), how='inner'); J.index.names = ['t', 'y']
    Z = J.groupby('y').transform(lambda s: s - s.mean()); return J, Z.drop(columns='m'), Z.m
fit = lambda A, b: np.linalg.solve(A.T @ A + 200 * np.eye(A.shape[1]), A.T @ b)
# An offense that faced defenses two points better than average was worth two points more than its numbers say.
# Spread that over its players in proportion to their value, and do the same for the defense.
J, A, b = model(X, m); worth = pd.Series(fit(A, b), X.columns) * X.mean(); side = {s: worth[[q for q in NEED if (q in OFF) == (s in OFF)]].sum() for s in NEED}
def tough(t, y, s): return 1 + SOS.get((t, y), (0, 0))[s not in OFF] / side[s]
for s in NEED: X[s] *= [tough(t, y, s) for t, y in X.index]
for n, t, sl, L, _ in o['players']:
    for x in L: x[1] = round(x[1] * tough(t, x[0], sl[0]), 1)
for u in o['units']:
    for s, i in IDX.items(): u[i] = round(u[i] * tough(u[0], u[1], s), 2)
m = m + pd.Series({k: sum(v) for k, v in SOS.items()})
J, A, b = model(X, m); coef = fit(A, b)
yr = A.index.get_level_values('y'); pred = np.zeros(len(b))
for k in range(5):                                # held-out seasons, to check the fit honestly
    te = yr % 5 == k; pred[te] = A[te] @ fit(A[~te], b[~te])
r = np.corrcoef(pred, b)[0, 1]; err = np.sqrt(np.mean((pred - b) ** 2))
print(f'{len(J)} team seasons, held-out correlation {r:.2f}, typical miss {err:.1f} points a game')
base = X[X.index.get_level_values(1) >= o['last'] - 2].mean()

# rating curves: a player's value in a ten-year window -> 40 to 99
# best three seasons; with fewer than three, the missing ones count at three quarters of the average
def best3(vs): vs = sorted(vs)[-3:]; m = sum(vs) / len(vs); return m * (len(vs) + (3 - len(vs)) * .75) / 3
raw = defaultdict(list); pairs = set()
for n, t, sl, L, _ in o['players']:
    w = defaultdict(list)
    for y, v, *_ in L: w[y // 10].append(v)
    for k, vs in w.items(): raw[sl[0]].append(best3(vs))
w = defaultdict(list)
for u in o['units']:
    pairs.add((u[0], u[1] // 10))
    for s, i in IDX.items(): w[(u[0], u[1] // 10, s)].append(u[i])
for (t, k, s), vs in w.items(): raw[s].append(best3(vs))
curve = {}
for s, k in NEED.items():
    v = sorted(raw[s], reverse=True); n = len(pairs) * k; q = lambda f: v[min(len(v) - 1, int(f * n))]
    pts = [(q(0), 99), (q(.03), 95), (q(.1), 90), (q(.3), 82), (q(.6), 74), (q(.99), 65 if k * len(pairs) < len(v) else 58)]
    if s not in IDX: pts.append((0, 40))
    curve[s] = [[round(float(a), 2), b] for a, b in pts][::-1]
sched = defaultdict(list)
for (t, y), v in sorted(SOS.items()): sched[t].append([int(y), round(float(sum(v)), 1)])
hof = defaultdict(dict)                          # team -> player -> Hall of Fame class
for l in (ROOT / 'data/hall_of_fame.txt').read_text().splitlines():
    if l and l[0] != '#':
        n, y, ts = l.split('|')
        for t in ts.split(','): hof[t][n] = int(y)
out = dict(sport='Football', first=o['first'], last=o['last'], through=o['through'], names=o['names'], today=o['today'], curve=curve, schedule=sched, hof=hof,
           points={s: round(float(c), 3) for s, c in zip(A.columns, coef)}, base={s: round(float(v), 2) for s, v in base.items()},
           fit=dict(seasons=len(J), r=round(float(r), 2), miss=round(float(err), 1)))
row = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
(ROOT / 'app/football.json').write_text('{"meta":' + row(out) + ',\n"stars":' + row(o['stars']) + ',\n"players":[\n' + ',\n'.join(map(row, o['players'])) + '\n],\n"units":[\n' + ',\n'.join(map(row, o['units'])) + '\n]}\n')
print(out['points'], out['base'], curve['WR'], curve['OL'], (ROOT / 'app/football.json').stat().st_size)
x = pd.Series({k: sum(v) for k, v in SOS.items()}); print('schedule range', x.min().round(1), x.max().round(1), 'side', side['QB'].round(1), side['DL'].round(1))
