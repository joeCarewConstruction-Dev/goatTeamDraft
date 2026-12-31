// Game rules with no page code, so they can be tested in Node. Exposes Engine.
(function (root) {
  const SLOTS = [
    ['QB', 'QB'], ['RB1', 'RB'], ['RB2', 'RB'], ['WR1', 'WR'], ['WR2', 'WR'], ['TE', 'TE'], ['OL', 'OL'],
    ['DL', 'DL'], ['ILB', 'ILB'], ['OLB1', 'OLB'], ['OLB2', 'OLB'], ['DB1', 'DB'], ['DB2', 'DB'], ['SS', 'SS'],
  ].map(([id, type]) => ({ id, type }));
  const LABEL = { QB: 'Quarterback', RB: 'Running back', WR: 'Wide receiver', TE: 'Tight end', OL: 'Offensive line', DL: 'Defensive line', ILB: 'Inside linebacker', OLB: 'Outside linebacker', DB: 'Defensive back', SS: 'Strong safety' };
  const SHOW = { QB: 3, RB: 5, WR: 6, TE: 3, ILB: 4, OLB: 5, DB: 6, SS: 3 };
  const TYPES = Object.keys(LABEL);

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

  // Every team and era the wheel can land on, for an interval of 5 or 10 years.
  function buildPool(data, span) {
    const { meta } = data, pool = new Map();
    const start = y => y - y % span;
    const at = (t, y) => {
      const s = start(y), id = t + s;
      if (!pool.has(id)) pool.set(id, { id, team: t, from: s, seasons: new Set(), players: [], units: {} });
      return pool.get(id);
    };
    const units = new Map();
    for (const u of data.units) { const e = at(u[0], u[1]); e.seasons.add(u[1]); units.set(e.id, [...(units.get(e.id) || []), u]); }
    for (const [name, t, types, L] of data.players) {
      const by = new Map();
      for (const x of L) { const s = start(x[0]); by.set(s, [...(by.get(s) || []), x]); }
      for (const [s, xs] of by) {
        const e = pool.get(t + s); if (!e) continue;
        const v = best3(xs.map(x => x[1])), lines = xs.map(x => x[3]);
        e.players.push({
          id: `${e.id}|${name}|${types[0]}|${xs[0][0]}`, name, types, value: v, rating: rate(meta.curve[types[0]], v), years: xs.map(x => x[0]),
          bowls: xs.filter(x => x[2]).length, line: lines.every(Boolean) ? lines.reduce((a, l) => a.map((n, i) => +(n + l[i]).toFixed(1))) : null,
        });
      }
    }
    for (const e of pool.values()) {
      const us = units.get(e.id);
      for (const [type, i] of [['OL', 2], ['DL', 4]]) {
        const men = new Map();
        for (const u of us) for (const [n, v, pb] of u[i + 1]) { const m = men.get(n) || { n, v: 0, pb: 0 }; m.v += v; m.pb += pb; men.set(n, m); }
        const top = [...men.values()].sort((a, b) => b.v - a.v).slice(0, type === 'OL' ? 5 : 4), v = best3(us.map(u => u[i]));
        e.units[type] = { id: `${e.id}|${type}`, name: LABEL[type], types: [type], unit: true, men: top.map(m => m.n), value: v, rating: rate(meta.curve[type], v), years: us.map(u => u[1]), bowls: top.reduce((a, m) => a + m.pb, 0) };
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
    return [...pool.values()];
  }

  const openTypes = picks => [...new Set(SLOTS.filter(s => !picks[s.id]).map(s => s.type))];
  const optionsFor = (e, open) => [e.units.OL, e.units.DL, ...e.players].filter(p => p.types.some(t => open.includes(t)));

  // Teams and eras with someone for an open position. A team that has been drafted from is out, in every era.
  function spinnable(pool, picks) {
    const open = openTypes(picks);
    const used = new Set(Object.values(picks).map(p => p.id.slice(0, p.id.indexOf('|')).replace(/\d+$/, '')));
    return pool.filter(e => !used.has(e.team) && optionsFor(e, open).length);
  }
  // skip: the team being respun, so a respin always lands somewhere else
  function spin(pool, picks, rnd = Math.random, skip = '') {
    const from = spinnable(pool, picks).filter(e => e.team !== skip);
    return from[Math.floor(rnd() * from.length)];
  }

  function erf(x) { const t = 1 / (1 + .3275911 * Math.abs(x)); const y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - .284496736) * t + .254829592) * t * Math.exp(-x * x); return x < 0 ? -y : y; }
  const winProb = margin => .5 * (1 + erf(margin / 13.5 / Math.SQRT2));
  function seeded(s) { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => { h = Math.imul(h ^ h >>> 15, h | 1); h ^= h + Math.imul(h ^ h >>> 7, h | 61); return ((h ^ h >>> 14) >>> 0) / 4294967296; }; }

  // Points a game better or worse than an average team today, then 17 games against this season's teams.
  function project(meta, picks) {
    const parts = SLOTS.map(s => {
      const p = picks[s.id], share = SLOTS.filter(x => x.type === s.type).length;
      return { slot: s, pick: p, points: meta.points[s.type] * (p.value - meta.base[s.type]) / share };
    });
    const sum = parts.reduce((a, x) => a + x.points, 0);
    const margin = 20 * Math.tanh(sum / 20);      // no team since 1970 has averaged a margin above about 20
    const rnd = seeded(SLOTS.map(s => picks[s.id].id).join());
    const order = Object.keys(meta.today).sort().map(t => [rnd(), t]).sort((a, b) => a[0] - b[0]).slice(0, 17).map(x => x[1]);
    const games = order.map((t, i) => { const home = i % 2 === 0; return { week: i + 1, team: t, home, p: winProb(margin - meta.today[t][0] + (home ? 1.5 : -1.5)) }; });
    const wins = Math.round(games.reduce((a, g) => a + g.p, 0));
    [...games].sort((a, b) => b.p - a.p).forEach((g, i) => { g.win = i < wins; });
    return { parts, sum, margin, games, wins, losses: 17 - wins, perfect: games.reduce((a, g) => a * g.p, 1) };
  }
  root.Engine = { SLOTS, LABEL, TYPES, buildPool, openTypes, optionsFor, spinnable, spin, project, rate, winProb, nameIn };
})(typeof window === 'undefined' ? globalThis : window);
