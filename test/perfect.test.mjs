import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import '../app/engine.js';

for (const [sport, games, once] of [['football', 17, false], ['basketball', 82, true], ['baseball', 162, false]]) for (const span of [5, 10]) test(`the best ${sport} lineup from ${span}-year rosters goes ${games}-0, and a weaker one does not`, () => {
  const E = globalThis.Engine[sport], data = JSON.parse(readFileSync(new URL(`../app/${sport}.json`, import.meta.url))), { meta } = data;
  const pool = E.buildPool(data, span), names = new Set(), teams = new Set(), best = {}, fair = {}, n = t => E.SLOTS.filter(s => s.type === t).length;
  const men = pool.flatMap(e => [...Object.values(e.units), ...e.players].flatMap(p => p.types.map(t => ({ p, t, team: e.team, v: meta.points[t] * (p.value - meta.base[t]) / n(t) })))).sort((a, b) => b.v - a.v);
  for (const m of men) { const s = E.SLOTS.find(x => x.type === m.t && !best[x.id]); if (s && !names.has(m.p.name) && !(once && teams.has(m.team))) { best[s.id] = m.p; names.add(m.p.name); teams.add(m.team); } }
  assert.equal(E.project(meta, best).wins, games);
  for (const s of E.SLOTS) fair[s.id] = men.filter(m => m.t === s.type)[Math.floor(pool.length * .5)].p;
  const w = E.project(meta, fair).wins; assert.ok(w < games && w > games / 3, String(w));
});
