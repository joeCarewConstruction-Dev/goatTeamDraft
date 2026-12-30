"""Turn .cache/raw.json into app/football.json: rating curves, points per position, today's baseline.

The points come from a fit of every team season since 1980: how much a team's average margin moved
with the value it had at each position. Run after build_football.py.
"""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / '.cache'
o = json.load(open(C / 'raw.json'))
NEED = dict(QB=1, RB=2, WR=2, TE=1, OL=1, DL=1, ILB=1, OLB=2, DB=2, SS=1)
IDX = {'OL': 2, 'DL': 4}

# value at each position, per team season
have = defaultdict(lambda: defaultdict(list))
for n, t, sl, L in o['players']:
    for y, v, pb, _ in L: have[(t, y)][sl[0]].append(v)
X = {}
for u in o['units']:
    h = have[(u[0], u[1])]
    X[(u[0], u[1])] = {s: u[IDX[s]] if s in IDX else (sum(sorted(h[s])[-k:]) + 2 * max(0, k - len(h[s]))) / k for s, k in NEED.items()}
X = pd.DataFrame(X).T

# judge each season against its own era: passing counted for less in 1985 than it does now
for s in NEED:
    if s in IDX: continue
    yr = X[s].groupby(level=1).mean(); smooth = yr.rolling(5, center=True, min_periods=3).mean(); era = (yr.mean() / smooth).clip(.8, 1.25)
    X[s] *= X.index.get_level_values(1).map(era)
    for p in o['players']:
        if p[2][0] == s:
            for x in p[3]: x[1] = round(x[1] * era[x[0]], 1)

# average margin, per team season
src = (ROOT / 'data/build_football.py').read_text()
env = dict(LAST=o['last']); exec(src[src.index('# ---------- franchises'):src.index('# ---------- positions')], env)
g = pd.read_csv(C / 'teamgames.csv', dtype=str, usecols=['postseason', 'away_team', 'home_team', 'date', 'away_score', 'home_score'])
g = g[g.postseason == '0']; d = pd.to_datetime(g.date); g['y'] = d.dt.year - (d.dt.month < 6)
m = defaultdict(list)
for r in g.itertuples():
    a, h = env['BYNAME'].get((r.away_team, r.y)), env['BYNAME'].get((r.home_team, r.y))
    if a and h:
        k = int(r.home_score) - int(r.away_score); m[(h, r.y)].append(k); m[(a, r.y)].append(-k)
J = X.join(pd.Series({k: np.mean(v) for k, v in m.items()}, name='m'), how='inner'); J.index.names = ['t', 'y']
Zc = J.groupby('y').transform(lambda s: s - s.mean()); A, b = Zc.drop(columns='m'), Zc.m
fit = lambda A, b: np.linalg.solve(A.T @ A + 200 * np.eye(A.shape[1]), A.T @ b)
coef = fit(A, b)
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
for n, t, sl, L in o['players']:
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
out = dict(sport='Football', first=o['first'], last=o['last'], through=o['through'], names=o['names'], today=o['today'], curve=curve,
           points={s: round(float(c), 3) for s, c in zip(A.columns, coef)}, base={s: round(float(v), 2) for s, v in base.items()},
           fit=dict(seasons=len(J), r=round(float(r), 2), miss=round(float(err), 1)))
row = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
(ROOT / 'app/football.json').write_text('{"meta":' + row(out) + ',\n"players":[\n' + ',\n'.join(map(row, o['players'])) + '\n],\n"units":[\n' + ',\n'.join(map(row, o['units'])) + '\n]}\n')
print(out['points'], out['base'], curve['WR'], curve['OL'], (ROOT / 'app/football.json').stat().st_size)
