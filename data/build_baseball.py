"""Build app/baseball.json from .cache/mlb (run data/fetch.sh first).

A player-season's value is wins above replacement (WAR) for that team, scaled to a 162-game season
and adjusted for the strength of the pitching or hitting he faced.
"""
import json, re, unicodedata
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
from stars import stars

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / '.cache/mlb'
L, K, ERA = C / 'lahman/data', C / 'R-Baseball-Experiments/data_cache', C / 'baseball-analytics/baseball_construction/data/era'
FIRST, LAST, RPW = 1910, 2026, 9.7                # RPW: runs per win
lah = lambda f: pd.read_csv(L / f'{f}.csv', encoding='utf-8-sig', low_memory=False)
norm = lambda s: re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower())
short = lambda s: re.sub(r'\s+(jr|sr|ii|iii|iv)$', '', norm(s)).replace(' ', '')

# ---------- franchises ----------
FR = dict(LAA='ANA', CAL='ANA', OAK='ATH', MIA='FLA', MON='WSN', TBR='TBD', WSA='TEX')
fr = lambda c: FR.get(c, c)
NEGRO = ['NNL', 'ECL', 'ANL', 'EWL', 'NSL', 'NN2', 'NAL']      # the seven Negro Leagues of 1920 to 1948 that count as major leagues
Tm = lah('Teams'); Tm = Tm[(Tm.yearID >= FIRST) & Tm.lgID.isin(['AL', 'NL'] + NEGRO) & Tm.R.notna()]      # not the Federal League: our game scores leave it out
Tm["t"] = Tm.franchID.map(lambda f: {'OAK': 'ATH', 'BG1': 'BG2'}.get(f, f))      # two entries for one Bacharach Giants club
# Negro Leagues box scores are still being found, so stats and season runs cover only some games. Count those games, not the ones in the standings.
WAR = pd.read_csv(C / 'neil/jeffbagwell_war_historical_2025.csv', low_memory=False); found = WAR[WAR.lg_ID.isin(NEGRO)].groupby(['team_ID', 'year_ID']).sched.max()
alias = {'ACB': 'AC', 'ACG': 'AG', 'SOX': 'BBS', 'CC2': 'CAG', 'CIC': 'CC' , 'HSS': 'HAR', 'TIC': 'TC'}; code = lambda b, y: next((c for c in (b, alias.get(b), 'IC' if b == 'CIC' else None) if (c, y) in found.index), None)
Tm['br'] = [code(b, y) if l in NEGRO else None for b, y, l in zip(Tm.teamIDBR, Tm.yearID, Tm.lgID)]; Tm = Tm[~Tm.lgID.isin(NEGRO) | Tm.br.notna()]
Tm['G'] = [found[(b, y)] if isinstance(b, str) else g for b, y, g in zip(Tm.br, Tm.yearID, Tm.G)]
# A team needs 60 such games in a five-year span. That drops clubs known from a few weeks of play.
Tm = Tm[~Tm.lgID.isin(NEGRO) | (Tm.G.groupby([Tm.t, Tm.yearID // 5]).transform('sum') >= 60)]; Ng = Tm[Tm.lgID.isin(NEGRO)].groupby(['t', 'yearID'])[['G']].sum()
TEAM = {(r.teamID, r.yearID): r.t for r in Tm.itertuples()}
names = {}
for t, d in Tm.sort_values('yearID').groupby('t'):
    n = []
    for r in d.itertuples():
        if not n or n[-1][1] != r.name: n.append([r.yearID, r.name])
    names[t] = n
names['ANA'].append([2016, 'Los Angeles Angels'])      # Lahman keeps 'of Anaheim' throughout

# ---------- games: scores, run margins and strength of schedule ----------
e = pd.read_csv(C / 'neil/mlb-elo-latest.csv', low_memory=False)
e = e[e.season.between(FIRST, LAST - 2) & e.playoff.isna() & (e.is_home == 1) & e.score1.notna()]
S = [(int(r.season), r.team1, r.team2, r.score1, r.score2) for r in e.itertuples()]
MLBAM = {108: 'ANA', 109: 'ARI', 110: 'BAL', 111: 'BOS', 112: 'CHC', 113: 'CIN', 114: 'CLE', 115: 'COL', 116: 'DET', 117: 'HOU', 118: 'KCR', 119: 'LAD', 120: 'WSN', 121: 'NYM',
         133: 'ATH', 134: 'PIT', 135: 'SDP', 136: 'SEA', 137: 'SFG', 138: 'STL', 139: 'TBD', 140: 'TEX', 141: 'TOR', 142: 'MIN', 143: 'PHI', 144: 'ATL', 145: 'CHW', 146: 'FLA', 147: 'NYY', 158: 'MIL'}
g = pd.read_csv(C / 'mlb-playoff-predictor-2026/data/gamelogs.csv'); g = g[g.season.between(LAST - 1, LAST)]
for (y, _), d in g.groupby(['season', 'game_id']):
    if len(d) == 2: a, h = d.itertuples(); S.append((y, MLBAM[a.team_id], MLBAM[h.team_id], a.h_runs, h.h_runs))
S = pd.DataFrame(S + [(y, b, a, q, p) for y, a, b, p, q in S], columns=['y', 't', 'opp', 'pf', 'pa'])
SOS = {}                                          # (team, season) -> run prevention its hitters faced, hitting its pitchers faced; runs a game
for y, d in S.groupby('y'):
    ts = sorted(set(d.t)); n = len(ts); i = d.t.map(ts.index).values; j = d.opp.map(ts.index).values; k = np.arange(len(d))
    M = np.zeros((len(d), 2 * n)); M[k, i] = 1; M[k, n + j] = -1
    z = np.linalg.solve(M.T @ M + 20 * np.eye(2 * n), M.T @ (d.pf - d.pf.mean()).values)
    for q, t in enumerate(ts): SOS[(t, y)] = (z[n:][j[i == q]].mean(), z[:n][j[i == q]].mean())
margin = (S.pf - S.pa).groupby([S.t, S.y]).mean(); games = S.groupby(['t', 'y']).size()
# The Negro Leagues, in a pool of their own. Retrosheet has nearly every league score from 1935 on. Where it does not, each league is taken as a balanced schedule, using season runs.
v = pd.read_csv(C / 'nlgames/gameinfo.csv', low_memory=False); v = v[v.gametype.str.lower().eq('regular')]; v['y'] = v.date // 10000
RS = {(r.teamIDretro, r.yearID): r.t for r in Tm[Tm.lgID.isin(NEGRO)].itertuples()}
a = pd.DataFrame([(y, t, o, p, q) for y, h, w, p, q in zip(v.y, v.visteam, v.hometeam, v.vruns, v.hruns) for t, o, p, q in ((h, w, p, q), (w, h, q, p))], columns=['y', 't', 'opp', 'pf', 'pa'])
for (y, lg), d in Tm[Tm.lgID.isin(NEGRO)].groupby(['yearID', 'lgID']):
    k = d.G / (d.G + 20); av = d.R.sum() / d.G.sum(); off, dfn = (d.R / d.G - av) * k, (av - d.RA / d.G) * k
    for q in d.index: o = d.index != q; SOS[(d.t[q], y)] = tuple(np.average(z[o], weights=d.G[o]) if o.any() else 0. for z in (dfn, off))
real = 0
for y, d in a.groupby('y'):
    ts = sorted(set(d.t)); n = len(ts); i = d.t.map(ts.index).values; j = d.opp.map(ts.index).values; k = np.arange(len(d)); M = np.zeros((len(d), 2 * n)); M[k, i] = 1; M[k, n + j] = -1
    z = np.linalg.solve(M.T @ M + 20 * np.eye(2 * n), M.T @ (d.pf - d.pf.mean()).values)
    for q, c in enumerate(ts):
        t = RS.get((c, y))
        if t and (i == q).sum() >= .7 * Ng.G[(t, y)]: SOS[(t, y)] = (z[n:][j[i == q]].mean(), z[:n][j[i == q]].mean()); real += 1
print('Negro Leagues team seasons', len(Ng), 'with their own game scores', real)
games = pd.concat([games, Ng.G]).rename_axis(['t', 'y'])
print('team seasons', len(margin), 'games', games.xs(LAST, level='y').min(), games.xs(LAST - 1, level='y').min())

# ---------- WAR ----------
# To 2024: Neil Paine's average of Baseball-Reference and FanGraphs, split by team.
N = WAR[WAR.year_ID.between(FIRST, LAST - 2) & WAR.lg_ID.isin(['AL', 'NL'] + NEGRO)]
# Negro Leagues rows: Lahman's franchises, and its games by position, which this file leaves out.
BR = {(r.br, r.yearID): r.t for r in Tm[Tm.lgID.isin(NEGRO)].itertuples()}; own = N.lg_ID.isin(NEGRO)
N.loc[own, 'franch_ID'] = [BR.get(k) for k in zip(N.team_ID[own], N.year_ID[own])]
N = N[~own | np.array([k in Ng.index for k in zip(N.franch_ID, N.year_ID)])].copy(); own = N.lg_ID.isin(NEGRO); k = N.sched[own] / [Ng.G[z] for z in zip(N.franch_ID[own], N.year_ID[own])]
for c in ('bwar162', 'bat162', 'bsr162', 'rep162', 'pwar162'): N.loc[own, c] *= k
FIELD = ['C', '1B', '2B', '3B', 'SS', 'LF', 'CF', 'RF', 'DH']
W = pd.DataFrame(dict(pid=N.key_bbref, name=N.player_name, y=N.year_ID, t=N.franch_ID, pa=N.pa, bat=N.bwar162, stick=(N.bat162 + N.bsr162 + N.rep162 - 17.5 * N.pa / 650) / RPW,
                      ip=N.innings, gp=N.g_pitch.fillna(0), gs=N.starts.fillna(0), pit=N.pwar162, **{f: N[f'gms_{f}'].fillna(0) for f in FIELD}))
W = W.groupby(['pid', 'y', 't'], as_index=False).agg({**{c: 'sum' for c in W.columns if c not in ('pid', 'y', 't', 'name')}, 'name': 'first'})

# The last two seasons: FanGraphs WAR. It gives a traded player one total, shared here by games for each team.
P25 = lah('People').set_index('playerID'); PID = {b: p for p, b in P25.bbrefID.dropna().items()}; ap = lah('Appearances'); ap = ap[ap.lgID.isin(NEGRO)]; ap['t'] = [TEAM.get(k) for k in zip(ap.teamID, ap.yearID)]
ap = ap.dropna(subset='t').groupby(['playerID', 'yearID', 't']).sum(numeric_only=True); m = np.array([k in Ng.index for k in zip(W.t, W.y)])
by = defaultdict(set); known = {k[0] for k in ap.index}; votes = defaultdict(lambda: defaultdict(int))      # men whose code differs between the two sources: match on name, team and year
nm_ = (P25.nameFirst.fillna('') + ' ' + P25.nameLast.fillna('')).map(short)
for p, y, t in ap.index: by[(nm_.get(p, ''), y, t)].add(p)
for p, x, y, t in zip(W.pid[m], W.name[m], W.y[m], W.t[m]):
    if PID.get(p, p) not in known and len(by[(short(x), y, t)]) == 1: votes[p][next(iter(by[(short(x), y, t)]))] += 1
PID.update({p: max(v, key=v.get) for p, v in votes.items()})
at = ap.reindex(pd.MultiIndex.from_arrays([[PID.get(p, p) for p in W.pid[m]], W.y[m], W.t[m]])); print('Negro Leagues player seasons', m.sum(), 'without games by position', at.G_all.isna().sum())
for f in FIELD: W.loc[m, f] = at['G_' + f.lower()].fillna(0).values
W = W[~m | (W.pa >= 40) | (W.ip >= 20)]      # a handful of games says too little
full = (P25.nameFirst.fillna('') + ' ' + P25.nameLast.fillna('')).to_dict()
FGC = lambda k, y: pd.DataFrame(json.load(open(K / f'fg/{k}_{y}.json'))['rows'])
def stem(name): p = norm(re.sub(r'\s+(Jr\.?|Sr\.?|II|III|IV)$', '', name)).split(); p = p[:1] + [x for x in p[1:] if len(x) > 1]; return (''.join(p[1:])[:5] + p[0][:2]) if len(p) > 1 else ''
def recent(y):
    if y <= 2025:
        ap = lah('Appearances'); ap = ap[ap.yearID == y].copy(); ap['t'] = [TEAM[(a, y)] for a in ap.teamID]
        pt = lah('Pitching'); pt = pt[pt.yearID == y].copy(); pt['t'] = [TEAM[(a, y)] for a in pt.teamID]
    else:
        ap = pd.read_csv(K / f'supp_Appearances_{y}.csv'); ap['t'] = ap.teamID.map(fr); pt = pd.read_csv(K / f'supp_Pitching_{y}.csv'); pt['t'] = pt.teamID.map(fr)
    ap = ap.groupby(['playerID', 't']).sum(numeric_only=True).reset_index(); pt = pt.groupby(['playerID', 't'])[['G', 'GS']].sum().reset_index()
    by = defaultdict(set)
    for r in ap.itertuples():
        by[re.sub(r'\d+$', '', r.playerID)].add(r.playerID)
        if r.playerID in full: by[short(full[r.playerID])].add(r.playerID)
    tm = ap.groupby('playerID').t.agg(set).to_dict(); gm = ap.groupby('playerID').G_all.sum().to_dict()
    def find(r):
        c = by[short(r.PlayerName)] or by[stem(r.PlayerName)]
        if not c: k = stem(r.PlayerName); c = {p for p in tm if p[:len(k) - 2] == k[:-2] and fr(r.TeamName) in tm[p]}     # last name and team
        if len(c) > 1: c = {p for p in c if fr(r.TeamName) in tm[p]} or c
        if len(c) > 1: c = {min(c, key=lambda p: abs(gm[p] - r.G))}
        return next(iter(c), None)
    rows, lost = {}, []
    b, p = FGC('bat', y), FGC('pit', y); b['id'] = [find(r) for r in b.itertuples()]; p['id'] = [find(r) for r in p.itertuples()]
    lost = list(b[b.id.isna() & (b.PA > 100)].PlayerName) + list(p[p.id.isna() & (p.IP > 20)].PlayerName)
    b0 = b; b = b.dropna(subset='id').drop_duplicates('id').set_index('id'); p = p.dropna(subset='id').drop_duplicates('id').set_index('id')
    st = sticks(y, b)
    for i, d in ap.groupby('playerID'):
        nm = b.PlayerName.get(i) or p.PlayerName.get(i)
        if not nm: continue
        hit = i in b.index and b.PA[i] > 0; q = pt[pt.playerID == i].set_index('t')
        for r in d.itertuples():
            f = r.G_all / d.G_all.sum(); gp = q.G.get(r.t, 0); fp = gp / q.G.sum() if len(q) and q.G.sum() else 0
            rows[(i, r.t)] = dict(pid=i, name=nm, y=y, t=r.t, pa=b.PA[i] * f if hit else 0, bat=b.WAR[i] * f if hit else 0, stick=st.get(i, 0) * f if hit else 0,
                                  ip=p.IP[i] * fp if i in p.index else 0, gp=gp, gs=q.GS.get(r.t, 0), pit=p.WAR[i] * fp if i in p.index else 0,
                                  **{k: getattr(r, 'G_' + k.lower()) if k[0].isalpha() else d.loc[r.Index, 'G_' + k.lower()] for k in FIELD})
    print(y, len(rows), 'player-teams; no match for', lost[:12])
    for r in b0[b0.id.isna() & (b0.PA > 100)].itertuples():      # a few regulars are missing from the 2025 appearance table: use the FanGraphs team
        if r.TeamName in FR or r.TeamName in names:
            rows[(r.PlayerName, 0)] = {**dict.fromkeys(FIELD, 0), **dict(pid=stem(r.PlayerName) + '01', name=r.PlayerName, y=y, t=fr(r.TeamName), pa=r.PA, bat=r.WAR, stick=r.WAR, ip=0, gp=0, gs=0, pit=0), **({r.position: r.G} if r.position in FIELD else {})}
    return pd.DataFrame(rows.values())
# Hitting alone, for the DH spot: runs above average from the box score, plus the replacement allowance.
def sticks(y, b):
    if y <= 2025:
        d = lah('Batting'); d = d[d.yearID == y].groupby('playerID').sum(numeric_only=True); d['PA'] = d.AB + d.BB + d.HBP + d.SF + d.SH
    else:
        d = pd.read_csv(ERA / f'fg_batting_{y}.csv'); m = {int(x): i for i, x in b.xMLBAMID.dropna().items()}; d['id'] = d.key_mlbam.map(m); d = d.dropna(subset='id').set_index('id')
    ub = d.BB - d.IBB; one = d.H - d['2B'] - d['3B'] - d.HR
    w = .69 * ub + .72 * d.HBP + .89 * one + 1.27 * d['2B'] + 1.62 * d['3B'] + 2.1 * d.HR; den = d.AB + ub + d.SF + d.HBP
    runs = (w / den - w.sum() / den.sum()) / 1.2 * d.PA
    return ((runs + 20.5 * d.PA / 650 - 17.5 * d.PA / 650) / RPW).fillna(0).to_dict()
W = pd.concat([W] + [recent(y) for y in (LAST - 1, LAST)], ignore_index=True)
assert set(W.t) == set(names), set(W.t) ^ set(names)

# ---------- box score lines and All-Stars ----------
def lines(f, cols):
    d = lah(f); d = d[d.yearID.between(FIRST, 2025) & d.lgID.isin(['AL', 'NL'] + NEGRO)].copy(); d['t'] = [TEAM.get(k) for k in zip(d.teamID, d.yearID)]; d = d.dropna(subset='t')
    return {k: list(map(int, v)) for k, v in zip(d.groupby(['playerID', 'yearID', 't']).groups, d.groupby(['playerID', 'yearID', 't'])[cols].sum().values)}
BL, PL = lines('Batting', ['AB', 'H', 'HR', 'RBI', 'SB']), lines('Pitching', ['W', 'L', 'SV', 'IPouts', 'ER', 'SO'])
key = {(i, y): 1 for i, y in zip(*[lah('AllstarFull')[c] for c in ('playerID', 'yearID')])}; s26 = pd.read_csv(K / f'supp_AllstarFull_{LAST}.csv'); key.update({(i, LAST): 1 for i in s26.playerID})
bb = {**{r.playerID: r.bbrefID for r in P25.reset_index().itertuples() if isinstance(r.bbrefID, str)}}; back = {v: k for k, v in bb.items()}; bb.update({PID[p]: p for p in votes}); back.update({p: PID[p] for p in votes})
for f, cols, out in (('batting', ['AB', 'H', 'HR', 'RBI', 'SB'], BL), ('pitching', ['W', 'L', 'SV', 'IP', 'ER', 'SO'], PL)):
    d = pd.read_csv(ERA / f'fg_{f}_{LAST}.csv').fillna(0); one = W[(W.y == LAST)].groupby('pid').filter(lambda x: len(x) == 1); who = defaultdict(list)
    for r in one.itertuples(): who[short(r.name)].append((r.pid, r.t, r.pa, r.ip))
    for r in d.to_dict('records'):                # men with one team all season; a split season has no line of its own
        c = who.get(short(r['Name']), []); c = [x for x in c if abs((x[2] - r['PA']) if f == 'batting' else (x[3] - r['IP'])) < 1.5]
        if len(c) == 1:
            v = [r[k] for k in cols]
            if f == 'pitching': v[3] = int(v[3]) * 3 + round(v[3] % 1 * 10)
            out[(c[0][0], LAST, c[0][1])] = list(map(int, v))

# ---------- values ----------
n = pd.Series([games.get((t, y), 162) for t, y in zip(W.t, W.y)]); keep = (n / (n + 30) / (162 / 192)).clip(upper=1)   # pull short seasons toward replacement
sosb = np.array([SOS[k][0] for k in zip(W.t, W.y)]); sosp = np.array([SOS[k][1] for k in zip(W.t, W.y)])
full_pa, full_ip = 6200 * n / 162, 1445 * n / 162
W['vb'] = (W.bat + sosb * 162 / RPW * W.pa / full_pa) * keep; W['vd'] = (W.stick + sosb * 162 / RPW * W.pa / full_pa) * keep
W['vp'] = (W.pit + .6 * sosp * 162 / RPW * W.ip / full_ip) * keep      # published pitching WAR already counts part of the opposition
W['n'] = n; r = n / 162
fg = W[FIELD[:8]]; of = W[['LF', 'CF', 'RF']].sum(axis=1)
W['ut'] = sum((W[c] >= 8 * r).astype(int) for c in FIELD[:5]) + (of >= 8 * r) >= 3
W['sv'] = [PL.get((back.get(p, p), y, t), PL.get((p, y, t), [0] * 6))[2] for p, y, t in zip(W.pid, W.y, W.t)]
W['sp'] = (W.gs >= 8 * r) & (W.gs >= W.gp / 2); # Relievers came out of the bullpen in at least three quarters of 20 games. Before 1970 few men did that, so half of his games and ten times in relief is enough,
# and only the relief part of his value counts, estimated at two innings an outing against eight a start.
old = W.y < 1970; rel = W.gp - W.gs; W['pen'] = np.where(old, 2 * rel / (2 * rel + 8 * W.gs).clip(lower=1), 1)
pen = ~W.sp & np.where(old, (rel >= 10 * r) & (W.gs <= W.gp / 2), (W.gp >= 20 * r) & (W.gs <= W.gp / 4))
# The closer had 15 saves, or the most on the team where no reliever got there.
lead = W.sv.where(pen).groupby([W.t, W.y]).transform('max'); W['cl'] = pen & (W.sv > 0) & ((W.sv >= 15 * r) | (W.sv == lead) & (lead < 15 * r)); W['mr'] = pen & ~W.cl
hit = W.pa >= 60 * r
W['vr'] = W.vp * W.pen
W['main'] = fg.idxmax(axis=1).where(fg.max(axis=1) >= 15 * r)

# ---------- how value turns into winning margin (runs a game) ----------
rows = {}
for k, d in W.groupby(['t', 'y']):
    h = d[d.pa > 0].sort_values('pa', ascending=False); u = d[d.ut & (d.pa >= 60)].vb; nine = h.head(9).vb.sum(); s = d[d.sp].sort_values('gs', ascending=False).vp.head(3).sum(); q = d[d.mr].sort_values('ip', ascending=False).vr.head(4).nlargest(2).sum() + d[d.cl].vr.nlargest(1).sum()      # the bullpen: two middle men and a closer
    rows[k] = dict(nine=nine, sp=s, mr=q, rest=d.vb.sum() + d.vp.sum() - nine - s - q)
X = pd.DataFrame(rows).T; X.index.names = ['t', 'y']; J = X.join((margin + pd.Series({k: sum(v) for k, v in SOS.items()}).rename_axis(['t', 'y'])).rename('m'), how='inner').dropna()      # the American and National Leagues only
Z = J - J.groupby('y').transform('mean'); M = Z[list(X)].values; fit = lambda a, b: np.linalg.solve(a.T @ a + 5 * np.eye(a.shape[1]), a.T @ b)
coef = dict(zip(X, fit(M, Z.m.values))); yr = Z.index.get_level_values('y'); pred = np.zeros(len(Z))
for i in range(5): te = yr % 5 == i; pred[te] = M[te] @ fit(M[~te], Z.m[~te])
print(f'{len(J)} team seasons, runs a game per win of value', {k: round(v, 3) for k, v in coef.items()}, 'correlation', np.corrcoef(pred, Z.m)[0, 1].round(3), 'best margin', margin.nlargest(3).round(2).to_dict())
wp = S.assign(w=S.pf > S.pa).groupby(['t', 'y']).agg(w=('w', 'mean'), m=('pf', 'mean'), a=('pa', 'mean')); print('win share per run', np.polyfit(wp.m - wp.a, wp.w, 1).round(3))

# average regulars, last three seasons
R = W[W.y > LAST - 3]; base = {}
for p in FIELD[:8]: base[p] = R[R.main == p].sort_values('pa', ascending=False).groupby(['t', 'y']).head(1).vb.mean()
base['DH'] = R[R.pa >= 60].sort_values('DH', ascending=False).groupby(['t', 'y']).head(1).vd.mean(); base['UT'] = R[R.ut].sort_values('pa', ascending=False).groupby(['t', 'y']).head(1).vb.mean()
base['SP'] = R[R.sp].sort_values('gs', ascending=False).groupby(['t', 'y']).head(3).vp.mean(); base['MR'] = R[R.mr].sort_values('ip', ascending=False).groupby(['t', 'y']).head(3).vp.mean(); base['CL'] = R[R.cl].sort_values('sv', ascending=False).groupby(['t', 'y']).head(1).vp.mean()

# ---------- rating curves, on ten-year windows ----------
def best3(v): v = sorted(v)[-3:]; return sum(v) / len(v) * (len(v) + (3 - len(v)) * .75) / 3
W['dec'] = W.y // 10; pairs = W.groupby(['t', 'dec']).ngroups
def curve(mask, col, k):
    v = sorted(W[mask].groupby(['t', 'dec', 'pid'])[col].apply(best3), reverse=True); q = lambda f: v[min(len(v) - 1, int(f * pairs * k))]
    return [[round(float(a), 2), b] for a, b in [(min(-1, v[-1]), 40), (q(1.6), 60), (q(.99), 67), (q(.6), 74), (q(.3), 82), (q(.1), 90), (q(.03), 95), (q(.004), 99)]]
fielders = curve(hit & W.main.notna(), 'vb', 8)
curves = {**{p: fielders for p in FIELD[:8]}, 'DH': curve(hit, 'vd', 3), 'UT': curve(hit & W.ut, 'vb', 1), 'SP': curve(W.sp, 'vp', 3), 'MR': curve(W.mr, 'vr', 2), 'CL': curve(W.cl, 'vr', 1)}

players = []; drafted = []; f2 = lambda x: round(float(x), 2)
for (pid, t), d in W.sort_values('y').groupby(['pid', 't'], sort=False):
    lid = back.get(pid, pid); star = lambda y: int((lid, y) in key or (pid, y) in key); line = lambda D, y: D.get((lid, y, t)) or D.get((pid, y, t))
    h, p = [], []
    for x in d.to_dict('records'):
        q = x['n'] / 162
        if x['pa'] >= 60 * q:
            at = {c: x[c] for c in FIELD[:8]}; tot = sum(at.values())
            pos = [c for c in sorted(at, key=at.get, reverse=True) if at[c] >= 20 * q or (tot and at[c] >= .3 * tot and at[c] >= 8 * q)]
            ex = {'DH': f2(x['vd'])}
            if x['ut']: ex['UT'] = f2(x['vb'])
            h.append([int(x['y']), f2(x['vb']), star(x['y']), line(BL, x['y']), pos, ex])
        role = next((k for k in ('sp', 'mr', 'cl') if x[k]), None)
        if role: v = f2(x['vp' if role == 'sp' else 'vr']); p.append([int(x['y']), v, star(x['y']), line(PL, x['y']), [], {role.upper(): v}])
    nm = d.name.iloc[-1]
    if h and max(max(z[1], z[5]['DH']) for z in h) >= .5: drafted.append((t, pid)); players.append([nm, t, None, h])
    if p and max(z[1] for z in p) >= .3: drafted.append((t, pid)); players.append([nm, t, None, p])

# ---------- stars: All-Stars, MVP and Cy Young winners, and league leaders ----------
aw = pd.concat([lah('AwardsPlayers'), pd.read_csv(K / f'supp_AwardsPlayers_{LAST}.csv')])
stand_in = (aw.awardID.eq('Baseball Magazine All-Star') & (aw.yearID.lt(1933) | aw.yearID.eq(1945))) | (aw.awardID.str.startswith('All-MLB Team') & aw.yearID.eq(2020))      # years with no All-Star Game
aw = aw[aw.awardID.isin(['Most Valuable Player', 'Cy Young Award']) | stand_in]
honored = set(key) | set(zip(aw.playerID, aw.yearID))
length = Tm[Tm.lgID.isin(NEGRO)].groupby(['yearID', 'lgID']).G.median().to_dict()
AL = set(Tm[(Tm.yearID == 2025) & (Tm.lgID == 'AL')].t); per = games.groupby('y').median()
def lead(d, cols, rate, up, enough):
    for (y, lg), x in d.groupby(['yearID', 'lgID']):
        for c in cols: honored.update((p, y) for p in x.playerID[x[c] == x[c].max()])
        q = rate(x).where(enough(x, length.get((y, lg), per[y]))); honored.update((p, y) for p in x.playerID[q == (q.max() if up else q.min())])
def league(f):
    d = lah(f); d = d[d.yearID.between(FIRST, 2025) & d.lgID.isin(['AL', 'NL'] + NEGRO)].groupby(['playerID', 'yearID', 'lgID'], as_index=False).sum(numeric_only=True); n = W[W.y == LAST].drop_duplicates('pid')
    e = pd.read_csv(ERA / f'fg_{"batting" if f == "Batting" else "pitching"}_{LAST}.csv').fillna(0); who = {short(a): (p, 'AL' if t in AL else 'NL') for a, p, t in zip(n.name, n.pid, n.t)}
    e = e[[short(x) in who for x in e.Name]]; e['playerID'] = [who[short(x)][0] for x in e.Name]; e['lgID'] = [who[short(x)][1] for x in e.Name]; e['yearID'] = LAST
    if f == 'Pitching': e['IPouts'] = [int(v) * 3 + round(v % 1 * 10) for v in e.IP]
    return pd.concat([d, e[[c for c in d if c in e]]], ignore_index=True).fillna(0)
lead(league('Batting'), ['H', 'HR', 'RBI', 'R', 'SB'], lambda x: x.H / x.AB.clip(lower=1), True, lambda x, n: x.AB + x.BB + x.HBP + x.SF + x.SH >= 3.1 * n)
P = league('Pitching'); P['SV'] = P.SV.where(P.yearID >= 1969); lead(P, ['W', 'SO', 'SV'], lambda x: x.ER / x.IPouts.clip(lower=1), False, lambda x, n: x.IPouts >= 3 * n)
STARS = stars([(r.t, r.pid, r.y) for r in W[(W.pa > 0) | (W.gp > 0)].itertuples()], honored | {(bb.get(p, p), y) for p, y in honored})
for who, k in zip(players, drafted): who.append(STARS.get(k, 0))
g26 = {t: (margin[(t, LAST)], int((S[(S.y == LAST) & (S.t == t)].pf > S[(S.y == LAST) & (S.t == t)].pa).sum())) for t in names if (t, LAST) in margin}
meta = dict(sport='Baseball', negro=sorted(set(Ng.index.get_level_values(0))), first=FIRST, last=LAST, through=str(g[g.season == LAST].date.max()), names=names,
            today={t: [round(float(m * .85), 2), w, int(games[(t, LAST)]) - w] for t, (m, w) in g26.items()}, curve=curves,
            points={**{p: round(float(coef['nine']), 4) for p in FIELD}, 'UT': round(float(coef['nine']) * .6, 4), 'SP': round(float(coef['sp']) * 3, 4), 'MR': round(float(coef['mr']) * 2, 4), 'CL': round(float(coef['mr']), 4)},
            base={k: f2(v) for k, v in base.items()}, schedule={t: [[int(y), round(float(sum(SOS[(t, y)])), 2)] for y in sorted(q for u, q in SOS if u == t)] for t in names}, fit=dict(seasons=len(J)))
row = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
out = ROOT / 'app/baseball.json'
out.write_text('{"meta":' + row(meta) + ',\n"seasons":' + row([[t, int(y)] for t, y in sorted(SOS)]) + ',\n"players":[\n' + ',\n'.join(map(row, players)) + '\n]}\n')
print(len(players), 'entries', meta['base'], meta['points'], curves['C'], curves['MR'], curves['CL'], out.stat().st_size)
