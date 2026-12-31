"""Turn public NFL data into app/football.json: every team's players by season, with a value for each.

Run data/fetch.py first. See README.md for what each source supplies.
"""
import json, re, unicodedata
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
from stars import stars

ROOT = Path(__file__).resolve().parent.parent
C = ROOT / '.cache'
FIRST, LAST = 1970, 2026                        # eras on the wheel
HIST = 1960                                      # careers are followed from here, so older players scale correctly
FULL = {1982: 9, 1987: 12}                      # strike-shortened seasons
N = lambda y: FULL.get(y, 14 if y < 1978 else 16 if y < 2021 else 17)

def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b\.?', '', s)
    return re.sub(r'[^a-z]', '', s)

# ---------- franchises ----------
ALIAS = dict(GNB='GB', KAN='KC', NWE='NE', NOR='NO', SFO='SF', TAM='TB', SDG='LAC', SD='LAC', LVR='LV', LAR='LAR',
             ARZ='ARI', BLT='BAL', CLV='CLE', HST='HOU', PHO='ARI', RAM='LAR', LA='LAR', SL='LAR', RAI='LV', OAK='LV', BOS='NE')
def fran(code, y):
    if code == 'STL': return 'ARI' if y < 1988 else 'LAR'
    if code == 'BAL' and y < 1984: return 'IND'
    if code == 'HOU' and y < 1997: return 'TEN'
    return ALIAS.get(code, code)
NAMES = {
 'ARI': [(1987, 'St. Louis Cardinals'), (1993, 'Phoenix Cardinals'), (9999, 'Arizona Cardinals')],
 'IND': [(1983, 'Baltimore Colts'), (9999, 'Indianapolis Colts')],
 'TEN': [(1996, 'Houston Oilers'), (1998, 'Tennessee Oilers'), (9999, 'Tennessee Titans')],
 'LV': [(1981, 'Oakland Raiders'), (1994, 'Los Angeles Raiders'), (2019, 'Oakland Raiders'), (9999, 'Las Vegas Raiders')],
 'LAR': [(1994, 'Los Angeles Rams'), (2015, 'St. Louis Rams'), (9999, 'Los Angeles Rams')],
 'LAC': [(2016, 'San Diego Chargers'), (9999, 'Los Angeles Chargers')],
 'NE': [(1970, 'Boston Patriots'), (9999, 'New England Patriots')],
 'WAS': [(2019, 'Washington Redskins'), (2021, 'Washington Football Team'), (9999, 'Washington Commanders')],
 'ATL': 'Atlanta Falcons', 'BAL': 'Baltimore Ravens', 'BUF': 'Buffalo Bills', 'CAR': 'Carolina Panthers', 'CHI': 'Chicago Bears',
 'CIN': 'Cincinnati Bengals', 'CLE': 'Cleveland Browns', 'DAL': 'Dallas Cowboys', 'DEN': 'Denver Broncos', 'DET': 'Detroit Lions',
 'GB': 'Green Bay Packers', 'HOU': 'Houston Texans', 'JAX': 'Jacksonville Jaguars', 'KC': 'Kansas City Chiefs', 'MIA': 'Miami Dolphins',
 'MIN': 'Minnesota Vikings', 'NO': 'New Orleans Saints', 'NYG': 'New York Giants', 'NYJ': 'New York Jets',
 'PHI': 'Philadelphia Eagles', 'PIT': 'Pittsburgh Steelers', 'SEA': 'Seattle Seahawks', 'SF': 'San Francisco 49ers', 'TB': 'Tampa Bay Buccaneers'}
def tname(f, y):
    v = NAMES[f]
    return v if isinstance(v, str) else next(n for lim, n in v if y <= lim)
BYNAME = {}
for f in NAMES:
    for y in range(FIRST, LAST + 1): BYNAME[(tname(f, y), y)] = f

# ---------- positions ----------
GROUP = {}
for g, ps in dict(QB='QB', RB='RB HB FB', WR='WR', TE='TE', OL='OL T OT G OG C LT RT LG RG', DL='DL DE DT NT DI', LB='LB ILB MLB OLB',
                  DB='DB CB S SS FS SAF').items():
    for p in ps.split(): GROUP[p] = g

# ---------- rosters ----------
rows = []
for y in range(HIST, LAST + 1):
    d = pd.read_csv(C / f'r{y}.csv', dtype=str)
    d = d[~d.status.isin(['CUT', 'DEV', 'UFA', 'RFA', 'NWT', 'RET'])]
    for r in d.itertuples():
        p = r.depth_chart_position if isinstance(r.depth_chart_position, str) else r.position
        g = GROUP.get(p) or GROUP.get(r.position)
        if not g or not isinstance(r.team, str): continue
        rows.append((norm(r.full_name), r.birth_date if isinstance(r.birth_date, str) else '', y, fran(r.team, y), p, g, r.full_name,
                     r.gsis_id if isinstance(r.gsis_id, str) else ''))
R = pd.DataFrame(rows, columns='nn bd y t p g name gid'.split())
# one id per person: name + birth date, filling blank birth dates when the name is unique
known = R[R.bd != ''].groupby('nn').bd.unique()
R['bd'] = [b or (known[n][0] if n in known.index and len(known[n]) == 1 else '') for n, b in zip(R.nn, R.bd)]
R['pid'] = R.nn + '|' + R.bd
R = R.drop_duplicates(['pid', 'y', 't'])
gid = R[R.gid != ''].groupby('pid').gid.first().to_dict()
pid_of_gid = {v: k for k, v in gid.items()}
fam = {'OL': 'OL', 'DL': 'F', 'LB': 'F', 'DB': 'DB', 'QB': 'QB', 'RB': 'RB', 'WR': 'WR', 'TE': 'TE'}
# names the roster files spell differently
NICK = {'ronnieshanklin': 'ronshanklin', 'thomashenderson': 'tomhenderson', 'lorenzowhite': 'edwhite', 'edtootalljones': 'tootalljones', 'patricksurtain': 'patsurtain', 'matthewjudon': 'mattjudon', 'bertrandberry': 'bertberry', 'shaquilleleonard': 'dariusleonard',
        'rodcoleman': 'roderickcoleman', 'jeremiahratliff': 'jayratliff', 'saucegardner': 'ahmadgardner', 'williamgay': 'billgay'}
people = {k: v for k, v in R.groupby('pid')}
first_year = R.groupby('pid').y.min().to_dict()
by_name = defaultdict(set)
for n, p in zip(R.nn, R.pid): by_name[n].add(p)

# ---------- Pro Bowls ----------
# through the 2025 season; skill players before 2023 get theirs from the season lines instead
PB = defaultdict(set); missed = []
for line in (ROOT / 'data/pro_bowls.txt').read_text().splitlines():
    nm, pos, yrs, _ = line.split('|')
    if ',' in nm: a, b = nm.split(',', 1); nm = b.strip() + ' ' + a
    g = {fam.get(GROUP.get(x.strip())) for x in pos.split(',')} - {None}
    if not g: continue
    ys = set()
    for part in re.sub(r'[†‡]', '', yrs).split(','):
        m = re.findall(r'\d{4}', part)
        if m: ys |= set(range(int(m[0]), int(m[-1]) + 1))
    ys = {y for y in ys if HIST <= y <= LAST}
    if not ys: continue
    cand = [p for p in by_name[norm(nm)] | by_name[NICK.get(norm(nm), '-')] if any(fam.get(x) in g for x in people[p].g)]
    cand = [(len(ys & set(people[p].y)), p) for p in cand]
    if cand and max(cand)[0]: PB[max(cand)[1]] |= ys
    else: missed.append(nm)
print('pro bowlers matched', len(PB), 'missed', len(missed), missed[:40])

# ---------- draft: career value ----------
D = pd.read_csv(C / 'draft_picks.csv')
W = {}
for r in D.itertuples():
    p = pid_of_gid.get(r.gsis_id) if isinstance(r.gsis_id, str) else None
    if not p:
        c = [q for q in by_name[norm(r.pfr_player_name)] if abs(first_year[q] - r.season) <= 1]
        p = c[0] if len(c) == 1 else None
    if p:
        if r.w_av == r.w_av: W[p] = float(r.w_av)

for y in range(HIST, 1980):
    for r in pd.read_csv(C / f'dr{y}.csv').itertuples():
        nm = re.sub(r'\s+HOF$', '', str(r.Player)); g = GROUP.get({'B': 'RB', 'FL': 'WR', 'E': 'WR', 'SE': 'WR'}.get(r.Pos, r.Pos))
        c = [q for q in by_name[norm(nm)] if abs(first_year[q] - y) <= 2]
        if len(c) > 1: c = [q for q in c if fam.get(people[q].g.mode()[0]) == fam.get(g)]
        if len(c) == 1 and r.wAV == r.wAV: W.setdefault(c[0], float(r.wAV))

# ---------- season stats ----------
ST = {}
for y in range(1999, LAST + 1):
    for r in pd.read_csv(C / f's{y}.csv').to_dict('records'):
        ST[(r['player_id'], y)] = {k: (0 if v != v else v) for k, v in r.items() if not isinstance(v, str)}
        ST[(r['player_id'], y)]['team'] = fran(r['recent_team'], y) if isinstance(r['recent_team'], str) else None

# every quarterback, back and receiver with a stat before 1999; two-team seasons are one line
LEG = defaultdict(list); RUSH = defaultdict(lambda: [0, 0])
for r in pd.read_csv(C / 'legacy_offense_seasons.csv').fillna({'team': ''}).to_dict('records'):
    y = r['season']
    if y < HIST: continue
    ts = [fran(t, y) for t in r['team'].split('/')]
    o = {k: (r[k] if isinstance(r[k], (int, float)) and r[k] == r[k] else 0) for k in ('passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds', 'receptions', 'receiving_yards', 'receiving_tds')}
    o.update(passing_interceptions=r['interceptions'] if r['interceptions'] == r['interceptions'] else 0, teams=ts)
    LEG[(norm(r['name']), y, GROUP.get(r['position']))].append(o)
    if len(ts) == 1 and r['carries'] == r['carries']: RUSH[(ts[0], y)][0] += r['carries']; RUSH[(ts[0], y)][1] += r['rushing_yards']

# skill players: per-team season lines with season value
Z = pd.read_pickle(C / 'zb.pkl')
Z = Z[~Z.team_name_abbr.fillna('').str.contains('TM|play')]
num = 'year_id games pass_att pass_cmp pass_yds pass_td pass_int rush_att rush_yds rush_td rec rec_yds rec_td av'.split()
for c in num: Z[c] = pd.to_numeric(Z[c], errors='coerce').fillna(0)
SK = {}
for r in Z.sort_values('pass_att').to_dict('records'):
    y = int(r['year_id'])
    if y < FIRST or y > 2024: continue          # that source stops partway through 2025
    k = (norm(r['player_name']), y, fran(r['team_name_abbr'], y))
    pos = GROUP.get(r['position'])
    o = SK.setdefault((k, pos), {})
    for c in num[1:]: o[c] = max(o.get(c, 0), r[c]) if c in ('games', 'av') else (r[c] or o.get(c, 0))
    if isinstance(r['awards'], str) and re.search(r'\bPB\b', r['awards']): o['pb'] = 1

SNAP = {}                                        # share of the team's offensive snaps, 2012 on
for y in range(2012, LAST + 1):
    d = pd.read_csv(C / f'n{y}.csv'); d = d[(d.game_type == 'REG') & (d.offense_pct > 0)]
    wk = d.week.nunique()
    for n, v in d.groupby('player').offense_pct.sum().items(): SNAP[(norm(n), y)] = min(1, v / wk)

ARC = [.55, .8, .95, 1, 1.05, 1.05, 1.05, 1, .95, .9, .85, .8, .75, .7]
arc = lambda i: ARC[min(i, 13)]

def stat_value(s, g):
    if g == 'DL': v = .09*s['def_tackles_solo'] + .85*s['def_sacks'] + .12*s['def_qb_hits'] + .25*s['def_tackles_for_loss'] + .6*s['def_fumbles_forced'] + .2*s['def_pass_defended']
    elif g == 'LB': v = .07*s['def_tackles_solo'] + .75*s['def_sacks'] + .1*s['def_qb_hits'] + .2*s['def_tackles_for_loss'] + .5*s['def_fumbles_forced'] + .3*s['def_pass_defended'] + 1*s['def_interceptions']
    elif g == 'DB': v = .05*s['def_tackles_solo'] + .5*s['def_sacks'] + .5*s['def_fumbles_forced'] + .25*s['def_pass_defended'] + .75*s['def_interceptions']
    elif g == 'QB': v = max(0, (s['passing_yards'] + 20*s['passing_tds'] - 45*s['passing_interceptions'] + .8*s['rushing_yards'] + 15*s['rushing_tds'])/320)
    elif g == 'TE': v = 1.5 + (s['receiving_yards'] + 12*s['receiving_tds'])/90        # blocking counts too
    else: v = (s['rushing_yards'] + s['receiving_yards'] + 12*(s['rushing_tds'] + s['receiving_tds']))/115
    return v

# ---------- a value for every player-season ----------
V = {}                                           # (pid, y, team) -> dict
season_vals = {}
for pid, d in people.items():
    if d.y.max() < FIRST: continue
    g = d[d.y >= FIRST].g.mode()[0]; f0 = first_year[pid]; nseas = people[pid].y.nunique()
    vals, src = {}, {}
    for y, dd in d.groupby('y'):
        ts = list(dd.t); nn = dd.nn.iloc[0]; per = {}
        if g in ('QB', 'RB', 'WR', 'TE'):
            for t in ts:
                o = SK.get(((nn, y, t), g)) or (SK.get(((nn, y, t), 'WR' if g == 'TE' else 'TE')) if g in ('WR', 'TE') else None)
                if o: per[t] = (min(22, o['av']), o)
        if per:
            for t, (v, o) in per.items(): V[(pid, y, t)] = dict(v=v, s=o, pb=int(o.get('pb', 0) or y in PB.get(pid, ())), fixed=1)
            continue
        s = ST.get((gid.get(pid), y))
        if y < 1999 and g in ('QB', 'RB', 'WR', 'TE'):
            c = [o for q in ((g,) if g in ('QB', 'RB') else (g, 'TE' if g == 'WR' else 'WR')) for o in LEG.get((nn, y, q), []) if set(o['teams']) & set(ts)]
            s = c[0] if c else None
            if s: ts = [t for t in ts if t in s['teams']]
        pb = y in PB.get(pid, ())
        if (y >= 1999 or g in ('QB', 'RB', 'WR', 'TE')) and g != 'OL':
            v = stat_value(s, g) * 16 / N(y) if s else 0
            if s is None and not pb:
                if g != 'TE' or y >= 1999: continue
                v = 3 * arc(y - f0) * min(1, .25 + nseas / 9) * (1 if pid in W else .7)      # blockers often have no published line
            if s and s.get('team') in ts: ts = [s['team']]
        else:
            v = 7 * arc(y - f0) * min(1, .25 + nseas / 9) * (1 if pid in W else .75)
            if y >= 2012: v *= .15 + SNAP.get((nn, y), 0)
        if pb: v = max(v * 1.35, 7 if g == 'TE' else 8.5) if (y >= 1999 or s) and g != 'OL' else max(v, 6) * 1.9
        v = min(v, 40 if pid in W else 17)        # no published career value to check against: be cautious
        for t in ts: V[(pid, y, t)] = dict(v=v / len(ts) ** .5, s=s or {}, pb=int(pb), fixed=0)
        vals[y] = v
    # scale the estimated seasons so the career adds up to the published career value
    if vals and pid in W and f0 > HIST:
        fixed = [x['v'] for k, x in ((k, V[k]) for k in [(pid, y, t) for y in d.y.unique() for t in d[d.y == y].t] if k in V) if x['fixed']]
        ws = sorted(list(vals.values()) + fixed, reverse=True)
        tot = sum(v * max(0, 1 - .05 * i) for i, v in enumerate(ws))
        c = np.clip((W[pid] + 1) / (tot + 1), .25, 1.7)
        if g in ('QB', 'RB', 'WR', 'TE'): c = np.clip(c, .6, 1.3)
        for y in vals:
            for t in d[d.y == y].t:
                if (pid, y, t) in V: V[(pid, y, t)]['v'] = min(21, V[(pid, y, t)]['v'] * c)

for x in V.values(): x['v'] = min(x['v'], 22)

# ---------- line units, from team rushing and sack numbers ----------
def two(s):
    m = re.findall(r'\d+', str(s)); return (int(m[0]), int(m[1])) if len(m) > 1 else (0, 0)
T = defaultdict(lambda: defaultdict(float))
G = pd.read_csv(C / 'teamgames.csv', dtype=str)
G = G[G.postseason == '0']
for r in G.to_dict('records'):
    dt = pd.to_datetime(r['date'], errors='coerce')
    if pd.isna(dt): continue
    y = dt.year - (dt.month < 6)
    if not FIRST <= y <= 2023: continue
    try:
        for a, b in (('away', 'home'), ('home', 'away')):
            f, o = BYNAME[(r[f'{a}_team'], y)], None
            x = T[(f, y)]
            x['ra'] += float(r[f'{a}_rushing_plays']); x['ry'] += float(r[f'{a}_net_yards_rushing'])
            x['sa'] += two(r[f'{a}_sacked-yds_lost'])[0]; x['pa'] += two(r[f'{a}_att-comp-int'])[0]
            x['ora'] += float(r[f'{b}_rushing_plays']); x['ory'] += float(r[f'{b}_net_yards_rushing'])
            x['osa'] += two(r[f'{b}_sacked-yds_lost'])[0]; x['opa'] += two(r[f'{b}_att-comp-int'])[0]
            x['g'] += 1
    except (KeyError, ValueError): continue
for y in range(2024, LAST + 1):
    w = pd.read_csv(C / f'w{y}.csv', low_memory=False); w = w[w.season_type == 'REG']
    for (t, o), d in w.groupby(['team', 'opponent_team']):
        for f, pre in ((fran(t, y), ''), (fran(o, y), 'o')):
            x = T[(f, y)]
            for k, c in (('ra', 'carries'), ('ry', 'rushing_yards'), ('sa', 'sacks_suffered'), ('pa', 'attempts')): x[pre + k] += d[c].sum()
# before 1978: rushing from the player lines, and points scored and allowed in place of sacks
PTS = defaultdict(lambda: [0, 0]); allowed = pd.read_csv(C / 'legacy_defense_games.csv')
for r in allowed[allowed.season.between(FIRST, 1977)].itertuples():
    PTS[(fran(r.team, r.season), r.season)][1] += r.points_allowed; PTS[(fran(r.opponent, r.season), r.season)][0] += r.points_allowed
U = pd.DataFrame([dict(t=t, y=y, ypc=RUSH[(t, y)][1]/max(1, RUSH[(t, y)][0]), sr=f, oypc=-a, osr=-a) for (t, y), (f, a) in PTS.items()] + [dict(t=t, y=y, ypc=x['ry']/max(1, x['ra']), sr=-x['sa']/max(1, x['sa']+x['pa']), oypc=-x['ory']/max(1, x['ora']), osr=x['osa']/max(1, x['osa']+x['opa']))
                  for (t, y), x in T.items() if x['ra'] > 100])
print('team seasons', len(U), U.groupby('y').size().loc[lambda s: s < 28].to_dict())
people_by_ty = defaultdict(list)
nm_of = {p: d.name.iloc[-1] for p, d in people.items()}
grp = {p: d[d.y >= FIRST].g.mode()[0] for p, d in people.items() if (d.y >= FIRST).any()}
for (p, y, t), x in V.items(): people_by_ty[(t, y)].append((x['v'], p))
U['ol'] = [sum(sorted((v for v, p in people_by_ty[(t, y)] if grp[p] == 'OL'), reverse=True)[:5]) for t, y in zip(U.t, U.y)]
U['dl'] = [sum(sorted((v for v, p in people_by_ty[(t, y)] if grp[p] == 'DL'), reverse=True)[:4]) for t, y in zip(U.t, U.y)]
for c in 'ypc sr oypc osr ol dl'.split(): U['z' + c] = U.groupby('y')[c].transform(lambda s: (s - s.mean()) / s.std())
U['OL'] = 10 + 2.2 * (.35*U.zypc + .3*U.zsr + .55*U.zol)
U['DL'] = 10 + 2.2 * (.35*U.zoypc + .3*U.zosr + .55*U.zdl)
unit = {(r.t, r.y): r for r in U.itertuples()}

# ---------- slots each player can fill ----------
SLOT = {}
for p, d in people.items():
    d = d[d.y >= FIRST]
    if d.empty: continue
    g = grp[p]; ps = d.p.value_counts()
    if g == 'LB':
        i = ps.reindex(['ILB', 'MLB']).fillna(0).sum(); o = ps.get('OLB', 0)
        SLOT[p] = ['ILB'] if i > 2 * o and i else ['OLB'] if o > 2 * i and o else ['OLB', 'ILB'] if o >= i else ['ILB', 'OLB']
    elif g == 'DB':
        s = ps.reindex(['S', 'SS', 'FS', 'SAF']).fillna(0).sum(); c = ps.get('CB', 0)
        SLOT[p] = ['SS', 'DB'] if s > c else ['DB'] if c else ['DB', 'SS']
    elif g not in ('OL', 'DL'): SLOT[p] = [g]
# listed as DE/DT but a stand-up rusher is still a lineman here: he comes with the line

# ---------- output ----------
def line(s, g):
    a = lambda *k: next((int(round(s[x])) for x in k if x in s), 0)
    if not s: return None
    if g == 'QB': return [a('pass_yds', 'passing_yards'), a('pass_td', 'passing_tds'), a('pass_int', 'passing_interceptions')]
    if g == 'RB': return [a('rush_yds', 'rushing_yards'), a('rush_td', 'rushing_tds'), a('rec_yds', 'receiving_yards')]
    if g in ('WR', 'TE'): return [a('rec', 'receptions'), a('rec_yds', 'receiving_yards'), a('rec_td', 'receiving_tds')]
    return [a('def_tackles_solo'), round(float(s.get('def_sacks', 0)), 1), a('def_interceptions')]
drafted = []; out = {'players': [], 'units': [], 'first': FIRST, 'last': LAST}
agg = defaultdict(list)
for (p, y, t), x in V.items():
    if y >= FIRST and p in SLOT and (x['v'] >= 1 or x['pb']): agg[(p, t)].append((y, x))
for (p, t), L in agg.items():
    L.sort(key=lambda z: z[0])
    if max(x['v'] for _, x in L) < (1.5 if grp[p] == 'TE' else 3): continue
    drafted.append((p, t)); out['players'].append([nm_of[p], t, SLOT[p], [[y, round(float(x['v']), 1), x['pb'], line(x['s'], grp[p])] for y, x in L]])
last = lambda n: n
for (t, y), r in sorted(unit.items()):
    rec = [t, y]
    for g in ('OL', 'DL'):
        top = sorted(((v, p) for v, p in people_by_ty[(t, y)] if grp[p] == g), reverse=True)[:5 if g == 'OL' else 4]
        rec += [round(float(getattr(r, g)), 2), [[nm_of[p], round(float(v), 1), V[(p, y, t)]['pb']] for v, p in top]]
    out['units'].append(rec)
out['names'] = {f: [[y, tname(f, y)] for y in range(FIRST, LAST + 1) if y == FIRST or tname(f, y) != tname(f, y - 1)] for f in NAMES}

# ---------- stars: Pro Bowlers, AP award winners and league leaders, through last season ----------
honored = {(p, y) for p, ys in PB.items() for y in ys} | {(p, y) for (p, y, t), x in V.items() if x['pb']}; lost = []
at = defaultdict(set)
for r in R.itertuples(): at[(r.nn, r.y)].add((r.pid, r.t))
CITY = {'NY Giants': 'New York Giants', 'LA Rams': 'Los Angeles Rams'}
def club(s, y): s = CITY.get(s, s); return next((fran_ for (nm, yy), fran_ in BYNAME.items() if yy == y and nm.startswith(s)), None)
for ln in (ROOT / 'data/nfl_honors.txt').read_text().splitlines():
    kind, y, nm, team = ln.split('|'); y = int(y); c = at[(norm(nm), y)] or at[(NICK.get(norm(nm)), y)]; f = club(team, y)
    if len({p for p, _ in c}) > 1: c = {(p, t) for p, t in c if t == f}
    if len({p for p, _ in c}) == 1: honored.add((next(iter(c))[0], y))
    else: lost.append(ln)
OFF = ('passing_yards', 'passing_tds', 'rushing_yards', 'rushing_tds', 'receptions', 'receiving_yards', 'receiving_tds')
for y in range(FIRST, LAST):
    if y < 1999: L = [(k[0], o['teams'], o) for k, v in LEG.items() if k[1] == y for o in v]
    else: L = [(i, None, s) for (i, yy), s in ST.items() if yy == y]
    for c in OFF + (() if y < 1999 else ('def_sacks', 'def_interceptions')):
        top = max(o.get(c, 0) for _, _, o in L)
        for i, ts, o in L:
            if o.get(c, 0) < top: continue
            ps = {pid_of_gid[i]} if ts is None and i in pid_of_gid else {p for p, t in at[(i, y)] if t in ts} if ts else set()
            if len(ps) == 1: honored.add((next(iter(ps)), y))
            else: lost.append(f'{c}|{y}|{i}')
print('honors not matched', lost)
STARS = stars([(r.t, r.pid, r.y) for r in R[R.y.between(FIRST, LAST - 1)].itertuples()], honored)
for who, (p, t) in zip(out['players'], drafted): who.append(STARS.get((t, p), 0))
out['stars'] = {f'{t}|{nm_of[p]}': v for (t, p), v in sorted(STARS.items()) if grp.get(p) in ('OL', 'DL')}      # for the men in each line

# this season's opponents: average margin, shrunk toward even
g = pd.read_csv(C / 'games.csv', low_memory=False); g = g[(g.season == LAST) & (g.game_type == 'REG') & g.home_score.notna()]
m = defaultdict(list)
for r in g.itertuples():
    m[fran(r.home_team, LAST)].append(r.home_score - r.away_score); m[fran(r.away_team, LAST)].append(r.away_score - r.home_score)
out['today'] = {t: [round(sum(v) / (len(v) + 4), 1), sum(x > 0 for x in v), sum(x < 0 for x in v), sum(x == 0 for x in v)] for t, v in m.items()}
out['through'] = str(g.gameday.max())
json.dump(out, open(C / 'raw.json', 'w'))
V2 = {k: x for k, x in V.items()}
pd.to_pickle((V2, SLOT, grp, nm_of, U), C / 'vals.pkl')
print(len(out['players']), len(out['units']), out['through'], (C / 'raw.json').stat().st_size)
