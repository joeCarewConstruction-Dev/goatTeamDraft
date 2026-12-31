// Game rules with no page code, so they can be tested in Node. Exposes Engine.
(function (root) {
  const SPORTS = {};
  // Football: values add up to points a game; 17 games.
  SPORTS.football = {
   slots: [
    ['QB', 'QB'], ['RB1', 'RB'], ['RB2', 'RB'], ['WR1', 'WR'], ['WR2', 'WR'], ['TE', 'TE'], ['TE2', 'TE'], ['OL', 'OL'],
    ['DL', 'DL'], ['ILB', 'ILB'], ['OLB1', 'OLB'], ['OLB2', 'OLB'], ['DB1', 'DB'], ['DB2', 'DB'], ['SS', 'SS'],
   ],
   label: { QB: 'Quarterback', RB: 'Running back', WR: 'Wide receiver', TE: 'Tight end', OL: 'Offensive line', DL: 'Defensive line', ILB: 'Inside linebacker', OLB: 'Outside linebacker', DB: 'Defensive back', SS: 'Strong safety' },
   show: { QB: 3, RB: 5, WR: 6, TE: 4, ILB: 4, OLB: 5, DB: 6, SS: 3 },
   repeat: true,      // a team can come up again after it has been drafted from
   games: 17, spread: 13.5, home: 1.5, cap: 20,      // no team since 1970 has averaged a margin above about 20
  };
  // Basketball: a sixth man is someone who came off the bench, rated on those seasons alone.
  SPORTS.basketball = {
   slots: [['PG', 'PG'], ['SG', 'SG'], ['SF', 'SF'], ['PF', 'PF'], ['C', 'C'], ['6TH', '6TH']],
   label: { PG: 'Point guard', SG: 'Shooting guard', SF: 'Small forward', PF: 'Power forward', C: 'Center', '6TH': 'Sixth man' },
   show: { PG: 4, SG: 4, SF: 4, PF: 4, C: 4, '6TH': 5 },
   games: 82, spread: 12.5, home: 1.3, cap: 16,      // the best real teams average about 13
  };

  // Best three seasons. With fewer than three, the missing ones count at three quarters of the average.
  const best3 = vs => { const b = [...vs].sort((x, y) => y - x).slice(0, 3); return b.reduce((a, x) => a + x, 0) / b.length * (b.length + (3 - b.length) * .75) / 3; };
  function rate(curve, v) {
    if (v <= curve[0][0]) return curve[0][1];
    for (let i = 1; i < curve.length; i++) {
      const [x0, y0] = curve[i - 1], [x1, y1] = curve[i];
      if (v <= x1) return Math.round(y0 + (y1 - y0) * (v - x0) / (x1 - x0 || 1));
    }
    return 99;
  }
  function nameIn(names, y) { let n = names[0][1]; for (const [from, x] of names) if (from <= y) n = x; return n; }

  // Baseball: any hitter can be the DH, rated on his bat alone. A utility player covered three or more positions in a season.
  // Middle relievers are rated on seasons in the bullpen without the closer's job, and closers on seasons with it.
  SPORTS.baseball = {
   slots: [['C', 'C'], ['1B', '1B'], ['2B', '2B'], ['3B', '3B'], ['SS', 'SS'], ['LF', 'LF'], ['CF', 'CF'], ['RF', 'RF'], ['DH', 'DH'], ['UT', 'UT'],
    ['SP1', 'SP'], ['SP2', 'SP'], ['SP3', 'SP'], ['MR1', 'MR'], ['MR2', 'MR'], ['CL', 'CL']],
   label: { C: 'Catcher', '1B': 'First base', '2B': 'Second base', '3B': 'Third base', SS: 'Shortstop', LF: 'Left field', CF: 'Center field', RF: 'Right field', DH: 'Designated hitter', UT: 'Utility player', SP: 'Starting pitcher', MR: 'Middle reliever', CL: 'Closer' },
   show: { C: 3, '1B': 3, '2B': 3, '3B': 3, SS: 3, LF: 3, CF: 3, RF: 3, DH: 5, UT: 4, SP: 6, MR: 5, CL: 3 },
   repeat: true,
   games: 162, spread: 4, home: .35, cap: 2.2,       // runs a game; the best real teams average about 2
  };
  function make(sport) {
  const { label: LABEL, show: SHOW, games: GAMES, spread: SPREAD, home: HOME, cap: CAP, repeat: REPEAT } = SPORTS[sport];
  const SLOTS = SPORTS[sport].slots.map(([id, type]) => ({ id, type })), TYPES = Object.keys(LABEL);
  const RESPINS = Math.max(3, Math.floor(SLOTS.length * 3 / 10));      // three for every ten positions, and at least three

  // Every team and era the wheel can land on, for an interval of 5 or 10 years.
  function buildPool(data, span) {
    const { meta } = data, pool = new Map(), hall = (t, name) => (meta.hof && meta.hof[t] && meta.hof[t][name]) || 0;
    const start = y => y - y % span;
    // Starred: honored in half or more of his seasons with the team in this era (worked out by data/stars.py).
    const starred = (e, eras) => !!eras && eras[span === 10 ? 0 : 1].includes(e.from);
    const at = (t, y) => {
      const s = start(y), id = t + s;
      if (!pool.has(id)) pool.set(id, { id, team: t, from: s, seasons: new Set(), players: [], units: {} });
      return pool.get(id);
    };
    const units = new Map();
    for (const [t, y] of data.seasons || []) at(t, y).seasons.add(y);
    for (const u of data.units || []) { const e = at(u[0], u[1]); e.seasons.add(u[1]); units.set(e.id, [...(units.get(e.id) || []), u]); }
    for (const [name, t, types, L, eras] of data.players) {
      const by = new Map();
      for (const x of L) { const s = start(x[0]); by.set(s, [...(by.get(s) || []), x]); }
      for (const [s, xs] of by) {
        const e = pool.get(t + s); if (!e) continue;
        const add = (types, xs) => {
          const v = best3(xs.map(x => x[1])), lines = xs.map(x => x[3]);
          e.players.push({
            id: `${e.id}|${name}|${types[0]}|${xs[0][0]}`, name, types, hof: hall(t, name), star: starred(e, eras), value: v, rating: rate(meta.curve[types[0]], v), years: xs.map(x => x[0]),
            bowls: xs.filter(x => x[2]).length, line: lines.every(Boolean) ? lines.reduce((a, l) => a.map((n, i) => +(n + l[i]).toFixed(1))) : null,
          });
        };
        if (types) { add(types, xs); continue; }
        // Positions by season: keep those he played in at least a third of his seasons there, most common first.
        const n = {}; for (const x of xs) for (const p of x[4]) n[p] = (n[p] || 0) + 1;
        if (Object.keys(n).length) { const by = Object.keys(n).sort((a, b) => n[b] - n[a]), often = by.filter(p => n[p] >= xs.length / 3); add(often.length ? often : by.slice(0, 1), xs); }
        // Roles with a rating of their own. Basketball marks bench seasons with a 1; baseball gives each role its value.
        const roles = {}; for (const x of xs) for (const [r, v] of Object.entries(x[5] === 1 ? { '6TH': x[1] } : x[5] || {})) (roles[r] ||= []).push([x[0], v, x[2], x[3]]);
        for (const r in roles) add([r], roles[r]);
      }
    }
    for (const e of pool.values()) {
      const us = units.get(e.id);
      if (us) for (const [type, i] of [['OL', 2], ['DL', 4]]) {
        const men = new Map();
        for (const u of us) for (const [n, v, pb] of u[i + 1]) { const m = men.get(n) || { n, v: 0, pb: 0 }; m.v += v; m.pb += pb; men.set(n, m); }
        const top = [...men.values()].sort((a, b) => b.v - a.v).slice(0, type === 'OL' ? 5 : 4), v = best3(us.map(u => u[i]));
        e.units[type] = { id: `${e.id}|${type}`, name: LABEL[type], types: [type], unit: true, men: top.map(m => m.n), busts: top.map(m => hall(e.team, m.n)), stars: top.map(m => starred(e, data.stars[`${e.team}|${m.n}`])), value: v, rating: rate(meta.curve[type], v), years: us.map(u => u[1]), bowls: top.reduce((a, m) => a + m.pb, 0) };
      }
      const seasons = [...e.seasons].sort(), count = {};
      for (const y of seasons) { const n = nameIn(meta.names[e.team], y); count[n] = (count[n] || 0) + 1; }
      e.name = Object.entries(count).sort((a, b) => b[1] - a[1])[0][0];
      const sos = (meta.schedule[e.team] || []).filter(x => e.seasons.has(x[0])).map(x => x[1]);
      e.schedule = sos.length ? sos.reduce((a, x) => a + x, 0) / sos.length : 0;   // opponents, in points a game against average
      e.first = seasons[0]; e.last = seasons[seasons.length - 1];
      e.era = span === 10 ? `${e.from}s` : `${e.from}–${String(Math.min(e.from + 4, meta.last)).slice(2)}`;
      e.players.sort((a, b) => b.rating - a.rating || b.value - a.value);
      const kept = [], n = {};
      for (const p of e.players) { const t = p.types[0]; n[t] = (n[t] || 0) + 1; if (n[t] <= SHOW[t]) kept.push(p); }
      e.players = kept; delete e.seasons;
    }
    const all = [...pool.values()]; perfect(meta, all); return all;
  }

  const worth = (meta, type, p) => meta.points[type] * (p.value - meta.base[type]) / SLOTS.filter(x => x.type === type).length;
  const chance = (meta, margin, t, home) => winProb(margin - meta.today[t][0] + (home ? HOME : -HOME));
  // What the best possible lineup adds up to, and the margin that wins every game. That lineup is set to go undefeated.
  function perfect(meta, pool) {
    const men = pool.flatMap(e => [...Object.values(e.units), ...e.players].flatMap(p => p.types.map(t => [worth(meta, t, p), t, p, e.team]))).sort((a, b) => b[0] - a[0]);
    const left = {}, names = new Set(), teams = new Set(); let sum = 0;
    for (const s of SLOTS) left[s.type] = (left[s.type] || 0) + 1;
    for (const [v, t, p, team] of men) if (left[t] && !names.has(p.name) && (REPEAT || !teams.has(team))) { left[t]--; names.add(p.name); teams.add(team); sum += v; }
    let m = 0; const n = Object.keys(meta.today).length;
    while (Object.keys(meta.today).reduce((a, t) => a + (chance(meta, m, t, 1) + chance(meta, m, t, 0)) / 2, 0) / n * GAMES < GAMES - .3) m += CAP / 50;
    meta.perfect = { sum, margin: m };
  }

  const openTypes = picks => [...new Set(SLOTS.filter(s => !picks[s.id]).map(s => s.type))];
  // picks: leave out men already drafted, from any team or era. gone: what the other player has taken, by keyOf.
  const NONE = new Set(), keyOf = p => p.unit ? p.id : p.name;
  const optionsFor = (e, open, picks = {}, gone = NONE) => { const had = new Set(Object.values(picks).map(p => p.name)); return [...Object.values(e.units), ...e.players].filter(p => p.types.some(t => open.includes(t)) && !had.has(p.name) && !gone.has(keyOf(p))); };

  const teamOf = p => p.id.slice(0, p.id.indexOf('|')).replace(/\d+$/, '');

  // Teams and eras with someone for an open position. In basketball a team that has been drafted from is out, in every era.
  function spinnable(pool, picks, gone) {
    const open = openTypes(picks);
    const used = new Set(Object.values(picks).map(teamOf));
    return pool.filter(e => (REPEAT || !used.has(e.team)) && optionsFor(e, open, picks, gone).length);
  }
  // How likely a team and era is, against 1 for a team not drafted from yet. Each pick from a team halves its odds,
  // in every era, and they shrink again with the share of the lineup that is still open and can be filled from there.
  function odds(e, picks, gone) {
    const n = Object.values(picks).filter(p => teamOf(p) === e.team).length; if (!n) return 1;
    const can = new Set(optionsFor(e, openTypes(picks), picks, gone).flatMap(p => p.types));
    return .5 ** n * SLOTS.filter(x => !picks[x.id] && can.has(x.type)).length / SLOTS.length;
  }
  // Where a respin can land: another team in the same era, another era of the same team, or, for both, another team in any era.
  const respinTo = (pool, e, what) => pool.filter(x => what === 'era' ? x.team === e.team && x.from !== e.from : x.team !== e.team && (what === 'both' || x.from === e.from));
  function spin(pool, picks, rnd = Math.random, gone = NONE) {
    const from = spinnable(pool, picks, gone), w = from.map(e => odds(e, picks, gone));
    let x = rnd() * w.reduce((a, b) => a + b, 0);
    for (let i = 0; i < from.length; i++) if ((x -= w[i]) < 0) return from[i];
    return from[from.length - 1];
  }

  function erf(x) { const t = 1 / (1 + .3275911 * Math.abs(x)); const y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - .284496736) * t + .254829592) * t * Math.exp(-x * x); return x < 0 ? -y : y; }
  const winProb = margin => .5 * (1 + erf(margin / SPREAD / Math.SQRT2));
  function seeded(s) { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => { h = Math.imul(h ^ h >>> 15, h | 1); h ^= h + Math.imul(h ^ h >>> 7, h | 61); return ((h ^ h >>> 14) >>> 0) / 4294967296; }; }

  // Points a game better or worse than an average team today, then a season against this season's teams.
  function project(meta, picks) {
    const parts = SLOTS.map(s => {
      return { slot: s, pick: picks[s.id], points: worth(meta, s.type, picks[s.id]) };
    });
    const sum = parts.reduce((a, x) => a + x.points, 0);
    // Up to the range of real teams the margin levels off near the best of them. Past that it climbs toward a perfect season.
    const real = x => CAP * Math.tanh(x / CAP), top = meta.perfect, share = Math.max(0, Math.min(1, sum / top.sum));
    const margin = real(sum) + (top.margin - real(top.sum)) * share ** 6;
    const rnd = seeded(SLOTS.map(s => picks[s.id].id).join());
    const order = Object.keys(meta.today).sort().map(t => [rnd(), t]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
    const games = Array.from({ length: GAMES }, (_, i) => { const t = order[i % order.length], home = (i + Math.floor(i / order.length)) % 2 === 0; return { week: i + 1, team: t, home, p: chance(meta, margin, t, home) }; });
    const wins = Math.round(games.reduce((a, g) => a + g.p, 0));
    // Share the wins out by opponent: the whole part of the expected wins, then the closest calls.
    const by = order.map(t => { const own = games.filter(g => g.team === t).sort((a, b) => b.p - a.p), x = own.reduce((a, g) => a + g.p, 0); return { own, n: Math.floor(x), rest: x % 1 }; }).filter(x => x.own.length);
    let left = wins - by.reduce((a, x) => a + x.n, 0);
    for (const x of [...by].sort((a, b) => b.rest - a.rest)) { if (left > 0 && x.n < x.own.length) { x.n++; left--; } x.own.forEach((g, i) => { g.win = i < x.n; }); }
    return { parts, sum, margin, games, wins, losses: GAMES - wins, perfect: games.reduce((a, g) => a * g.p, 1) };
  }
  // Best of seven between two drafted teams. The better team has home advantage: games 1, 2, 5 and 7.
  // The same two lineups and seed always give the same series, so both players see one result.
  function series(meta, a, b, seed = '') {
    const gap = project(meta, a).margin - project(meta, b).margin, first = gap >= 0 ? 1 : -1, at = [1, 1, -1, -1, 1, -1, 1].map(x => x * first);
    const rnd = seeded([seed, ...[a, b].flatMap(p => SLOTS.map(s => p[s.id].id))].join()), games = [], won = { a: 0, b: 0 };
    for (const h of at) {
      if (won.a === 4 || won.b === 4) break;
      const m = gap + h * HOME + SPREAD * Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd()), win = m >= 0 ? 'a' : 'b';
      won[win]++; games.push({ home: h > 0 ? 'a' : 'b', win, by: Math.max(1, Math.round(Math.abs(m))) });
    }
    const odds = (i, x, y) => x === 4 ? 1 : y === 4 ? 0 : (p => p * odds(i + 1, x + 1, y) + (1 - p) * odds(i + 1, x, y + 1))(winProb(gap + at[i] * HOME));
    return { games, a: won.a, b: won.b, chance: odds(0, 0, 0) };
  }
  return { sport, RESPINS, keyOf, series, SLOTS, LABEL, TYPES, GAMES, buildPool, openTypes, optionsFor, spinnable, odds, respinTo, spin, project, rate, winProb, nameIn };
  }
  root.Engine = { football: make('football'), basketball: make('basketball'), baseball: make('baseball') };
})(typeof window === 'undefined' ? globalThis : window);
