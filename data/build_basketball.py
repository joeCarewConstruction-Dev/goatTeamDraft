"""Build app/basketball.json from .cache/nba/bref (run data/fetch.sh first).

Seasons are named by the year they start: 1995 is 1995-96. A player-season's value is points a game
the team gained from him over a replacement player: his box plus-minus, adjusted for schedule and
pulled toward average on few minutes, times the share of the team's minutes he played.
"""
import json, subprocess
from pathlib import Path
import numpy as np, pandas as pd
from stars import stars

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / '.cache/nba/bref/Data'
FIRST, REPL = 1960, 2.0
FRAN = dict(BAL='WAS', CAP='WAS', WSB='WAS', BUF='LAC', SDC='LAC', CHA='CHO', CHH='CHO', CIN='SAC', KCK='SAC', KCO='SAC', NJN='BRK', NYN='BRK',
            NOH='NOP', NOK='NOP', NOJ='UTA', SDR='HOU', SEA='OKC', SFW='GSW', VAN='MEM',
            PHW='GSW', SYR='PHI', STL='ATL', CHP='WAS', CHZ='WAS')
POS = ['PG', 'SG', 'SF', 'PF', 'C']

def load(name):
    d = pd.read_csv(D / f'{name}.csv'); d['y'] = d.season - 1
    return d[(d.y >= FIRST) & (d.lg == 'NBA')].copy()

T = load('Team Summaries'); T = T[T.abbreviation.notna()]; T['t'] = T.abbreviation.replace(FRAN); T['n'] = T.w + T.l
LAST = int(T.y.max()); T = T.set_index(['t', 'y']); assert T.index.is_unique
A = load('Advanced').merge(load('Player Totals')[['y', 'player_id', 'team', 'pts', 'trb', 'ast']], on=['y', 'player_id', 'team'])
A = A[~A.team.str.fullmatch(r'\dTM|TOT') & (A.mp > 0)]; A['t'] = A.team.replace(FRAN)
# A few short seasons have no position: use the player's usual one, or his listed career position.
usual = A.dropna(subset='pos').groupby('player_id').pos.agg(lambda s: s.mode()[0])
listed = pd.read_csv(D / 'Player Career Info.csv').set_index('player_id').pos.str.split('-').str[0].map(dict(G='SG', F='SF', C='C'))
A['pos'] = A.pos.fillna(A.player_id.map(usual)).fillna(A.player_id.map(listed)); assert A.pos.notna().all()
star = set(zip(load('All-Star Selections').y, load('All-Star Selections').player_id))
pbp = load('Player Play By Play').set_index(['y', 'player_id', 'team'])[[f'{p.lower()}_percent' for p in POS]].fillna(0)

# Box plus-minus starts in 1973-74. Before that, estimate it from the stats that do exist.
F = lambda d: np.column_stack([d.per, d.ws_48 * 100, d.ts_percent.fillna(.45) * 100, *[(d.pos == p) * 1. for p in POS]])
k = A[A.bpm.notna() & A.y.between(1973, 1982) & (A.mp >= 500)]
w = np.linalg.lstsq(F(k), k.bpm, rcond=None)[0]
print('plus-minus estimate, correlation', np.corrcoef(F(k) @ w, k.bpm)[0, 1].round(3))
A['bpm'] = A.bpm.where(A.y >= 1973, F(A) @ w)
key = pd.MultiIndex.from_arrays([A.t, A.y]); A['n'] = T.n.reindex(key).values; A['sos'] = T.sos.reindex(key).values; assert A.n.notna().all()
# Published plus-minus already carries about two fifths of the schedule. Add the rest, shared by the five men on the floor.
A['adj'] = A.bpm + .6 * A.sos / 5
A['v'] = ((A.adj * A.mp - REPL * 300) / (A.mp + 300) + REPL) * A.mp / (48 * A.n)

# Who came off the bench: fewer than half his games started. Starts are complete from 1981-82;
# before that, anyone outside his team's top five in minutes a game.
real = A.g >= .25 * A.n
A['rank'] = (A.mp / A.g).where(real).groupby([A.t, A.y]).rank(ascending=False, method='first')
A['bench'] = np.where(A.y >= 1981, A.gs.fillna(0) < A.g / 2, A['rank'] > 5) & real
# Two well-known cases that minutes get wrong: John Havlicek was Boston's sixth man until 1969, and Bob Cousy and Bill Sharman started.
A.loc[(A.player_id == 'havlijo01') & (A.y < 1969), 'bench'] = True
A.loc[A.player_id.isin(['cousybo01', 'sharmbi01']), 'bench'] = False

# Where a man can be drafted: his position that season, any other he played for 15% of his minutes or more (tracked from
# 1996-97), and crossovers. The guard spots are interchangeable. Players listed as forward-center can take either big spot,
# and players listed as guard-forward can take either wing.
both = pd.read_csv(D / 'Player Career Info.csv').set_index('player_id').pos.fillna('')
def spots(r):
    p = [r.pos]; q = (r.y, r.player_id, r.team)
    if q in pbp.index:
        s = pbp.loc[q].values; p += [POS[i] for i in np.argsort(-s) if s[i] >= 15]
    c = set(both.get(r.player_id, '').split('-'))
    for pair, ok in ((('PG', 'SG'), True), (('PF', 'C'), {'F', 'C'} <= c), (('SG', 'SF'), {'G', 'F'} <= c)):
        if ok and r.pos in pair: p += pair
    return list(dict.fromkeys(p))

# ---------- how value turns into winning margin ----------
def lineup(d):
    d = d.sort_values('mp', ascending=False); b = d[d.bench]
    five, sixth = d[~d.bench].v.head(5).sum(), b.v.max() if len(b) else 0
    return pd.Series(dict(five=five, sixth=sixth, rest=d.v.sum() - five - sixth))      # rest: so the sixth man is not credited for a deep bench
X = A.groupby(['t', 'y'])[['mp', 'v', 'bench']].apply(lineup); J = X.join(T[['srs', 'n']]).dropna(); J = J[J.n >= 50]
Z = J - J.groupby('y').transform('mean'); M = Z[['five', 'sixth', 'rest']].values
fit = lambda m, b: np.linalg.solve(m.T @ m + 5 * np.eye(3), m.T @ b)
coef = fit(M, Z.srs.values); yr = Z.index.get_level_values('y'); pred = np.zeros(len(Z))
for i in range(5): te = yr % 5 == i; pred[te] = M[te] @ fit(M[~te], Z.srs[~te])
r = np.corrcoef(pred, Z.srs)[0, 1]; miss = np.sqrt(np.mean((pred - Z.srs) ** 2))
print(f'{len(J)} team seasons, points per value {coef.round(2)}, held-out correlation {r:.2f}, typical miss {miss:.1f}; best margin {T.srs[T.n >= 50].max()}')

# an average starter at each position, and an average sixth man, over the last three full seasons
full = max(y for y in range(FIRST, LAST + 1) if T.xs(y, level='y').n.max() >= 60); R = A[A.y.between(full - 2, full)]
S = R[~R.bench].sort_values('mp', ascending=False).groupby(['t', 'y']).head(5)
base = {**S.groupby('pos').v.mean().round(2).to_dict(), '6TH': round(float(X.sixth[X.index.get_level_values('y').isin(range(full - 2, full + 1))].mean()), 2)}

# ---------- rating curves, on ten-year windows ----------
def best3(v): v = sorted(v)[-3:]; return sum(v) / len(v) * (len(v) + (3 - len(v)) * .75) / 3
A['dec'] = A.y // 10; pairs = A.groupby(['t', 'dec']).ngroups
def curve(vs, k):
    v = sorted(vs, reverse=True); q = lambda f: v[min(len(v) - 1, int(f * pairs * k))]
    return [[round(float(a), 2), b] for a, b in [(min(0, v[-1]), 40), (q(1.5), 60), (q(.99), 67), (q(.6), 74), (q(.3), 82), (q(.1), 90), (q(.03), 95), (q(.004), 99)]]
main = curve(A.groupby(['t', 'dec', 'player_id']).v.apply(lambda s: best3(s)), 5); six = curve(A[A.bench].groupby(['t', 'dec', 'player_id']).v.apply(lambda s: best3(s)), 1)

players = []; drafted = []
for (pid, t), d in A.sort_values('y').groupby(['player_id', 't'], sort=False):
    if d.v.max() < .15: continue
    row = lambda r: [r.y, round(r.v, 2), int((r.y, pid) in star), [int(r.g), int(r.pts), int(r.trb), int(r.ast)], spots(r), int(r.bench)]
    drafted.append((t, pid)); players.append([d.player.iloc[-1], t, None, [row(r) for r in d.itertuples()]])

# ---------- stars: All-Stars, most valuable and defensive players of the year, and league leaders ----------
won = pd.read_csv(D / 'Player Award Shares.csv'); won = won[won.winner.astype(str).str.upper().eq('TRUE') & won.award.isin(['nba mvp', 'nba dpoy'])]
honored = star | set(zip(won.season - 1, won.player_id))
nba = pd.read_csv(D / 'End of Season Teams.csv'); nba = nba[(nba.season == 1999) & (nba.type == 'All-NBA')]; honored |= set(zip(nba.season - 1, nba.player_id))      # no All-Star Game that season
tot = load('Player Totals'); tot = tot.sort_values('g').groupby(['y', 'player_id']).tail(1)      # a traded player's combined line has the most games
for y, d in tot[tot.y < LAST].groupby('y'):
    n = T.xs(y, level='y').n.max() / 82
    for c, least in (('pts', 1400), ('trb', 800), ('ast', 400), ('stl', 125), ('blk', 100)):
        if d[c].isna().all(): continue
        # season totals decided it until 1968-69, then averages, for men with enough games or a big enough total
        q = d[c] if y < 1969 else (d[c] / d.g).where((d.g >= .7 * 82 * n) | (d[c] >= least * n))
        honored |= {(y, p) for p in d.player_id[q == q.max()]}
STARS = stars([(r.t, r.player_id, r.y) for r in A[A.y < LAST].itertuples()], {(p, y) for y, p in honored})
for who, k in zip(players, drafted): who.append(STARS.get(k, 0))
names = {}
for t, d in T.reset_index().sort_values('y').groupby('t'):
    n = []
    for z in d.itertuples():
        if not n or n[-1][1] != z.team: n.append([z.y, z.team])
    names[t] = n
now = T.xs(LAST, level='y')
meta = dict(sport='Basketball', first=FIRST, last=LAST, through='', names=names,
            today={t: [round(z.srs * z.n / (z.n + 12), 1), int(z.w), int(z.l)] for t, z in now.iterrows()},
            curve={**{p: main for p in POS}, '6TH': six}, points={**{p: round(float(coef[0]), 3) for p in POS}, '6TH': round(float(coef[1]), 3)}, base=base,
            schedule={t: [[int(y), round(float(s), 1)] for y, s in d.droplevel('t').sos.sort_index().items()] for t, d in T.groupby(level='t')},
            fit=dict(seasons=len(J), r=round(float(r), 2), miss=round(float(miss), 1)))
# the data is as fresh as the copy it came from, not as today
meta['through'] = subprocess.check_output(['git', '-C', str(D), 'log', '-1', '--format=%cs'], text=True).strip()
row = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
out = ROOT / 'app/basketball.json'
seasons = [[t, int(y)] for t, y in sorted(T.index)]
out.write_text('{"meta":' + row(meta) + ',\n"seasons":' + row(seasons) + ',\n"players":[\n' + ',\n'.join(map(row, players)) + '\n]}\n')
print(len(players), 'players,', len(seasons), 'team seasons', base, main, six, out.stat().st_size)
