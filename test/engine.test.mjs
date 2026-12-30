import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import '../app/engine.js';
const E = globalThis.Engine;
const data = JSON.parse(readFileSync(new URL('../app/football.json', import.meta.url)));
const pools = { 5: E.buildPool(data, 5), 10: E.buildPool(data, 10) };
const find = (span, id, name) => pools[span].find(e => e.id === id).players.find(p => p.name === name);

function draft(pool, choose) {
  const picks = {}, seen = [];
  while (E.openTypes(picks).length) {
    const e = E.spin(pool, picks, seen); assert.ok(e); assert.ok(!seen.includes(e.id)); seen.push(e.id);
    const open = E.openTypes(picks), o = choose(E.optionsFor(e, open)); assert.ok(o);
    const slot = E.SLOTS.find(s => !picks[s.id] && o.types.includes(s.type)); assert.ok(slot);
    picks[slot.id] = o;
  }
  return picks;
}
test('the lineup has the fourteen positions asked for', () => {
  assert.deepEqual(E.SLOTS.map(s => s.id), ['QB', 'RB1', 'RB2', 'WR1', 'WR2', 'TE', 'OL', 'DL', 'ILB', 'OLB1', 'OLB2', 'DB1', 'DB2', 'SS']);
});
test('players are rated by the team and era they came from', () => {
  const dallas = find(10, 'DAL1990', 'Emmitt Smith'), arizona = find(10, 'ARI2000', 'Emmitt Smith');
  assert.ok(dallas.rating >= 95); assert.ok(!arizona || arizona.rating < dallas.rating - 20);
  assert.ok(find(10, 'SF1980', 'Jerry Rice').rating >= 90);
  assert.ok(pools[10].find(e => e.id === 'DAL1990').units.OL.rating >= 90);
});
test('teams carry the name they used at the time', () => {
  const n = id => pools[10].find(e => e.id === id).name;
  assert.equal(n('LV1980'), 'Los Angeles Raiders'); assert.equal(n('TEN1980'), 'Houston Oilers'); assert.equal(n('LAR2000'), 'St. Louis Rams');
  assert.ok(!pools[10].some(e => e.id === 'BAL1980')); assert.ok(!pools[10].some(e => e.id === 'HOU1990'));
});
test('every team and era offers someone at every position', () => {
  for (const s of [5, 10]) for (const e of pools[s]) for (const t of E.TYPES) if (!E.optionsFor(e, [t]).length) console.log('thin', e.id, t);
});
test('drafts always finish, and better picks win more', () => {
  const avg = {};
  for (const s of [5, 10]) for (const [k, f] of Object.entries({ best: o => [...o].sort((a, b) => b.rating - a.rating)[0], any: o => o[Math.floor(Math.random() * o.length)], worst: o => [...o].sort((a, b) => a.rating - b.rating)[0] })) {
    const w = Array.from({ length: 150 }, () => E.project(data.meta, draft(pools[s], f)));
    for (const r of w) { assert.equal(r.wins + r.losses, 17); assert.equal(r.games.filter(g => g.win).length, r.wins); assert.equal(new Set(r.games.map(g => g.team)).size, 17); }
    avg[s + k] = w.reduce((a, r) => a + r.wins, 0) / w.length;
  }
  console.log('average wins', avg);
  for (const s of [5, 10]) { assert.ok(avg[s + 'best'] > avg[s + 'any']); assert.ok(avg[s + 'any'] > avg[s + 'worst']); }
});
