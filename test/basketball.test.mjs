import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import '../app/engine.js';
const E = globalThis.Engine.basketball;
const data = JSON.parse(readFileSync(new URL('../app/basketball.json', import.meta.url)));
const pools = { 5: E.buildPool(data, 5), 10: E.buildPool(data, 10) };
const team = id => pools[10].find(e => e.id === id), find = (id, name, type) => team(id).players.find(p => p.name === name && (!type || p.types.includes(type)));

test('a star marks players honored in half or more of their seasons with the team in that era', () => {
  for (const [id, n] of [['CHI1990', 'Michael Jordan'], ['LAL1980', 'Magic Johnson'], ['CHI1990', 'Dennis Rodman'], ['GSW1960', 'Wilt Chamberlain'], ['UTA1980', 'Mark Eaton']]) assert.ok(find(id, n).star, n);
  for (const [id, n] of [['CHI1990', 'Steve Kerr'], ['NYK1990', 'Allan Houston'], ['WAS1980', 'Manute Bol']]) assert.ok(!find(id, n).star, n);
});

function draft(pool, choose) {
  const picks = {}, used = new Set();
  while (E.openTypes(picks).length) {
    const e = E.spin(pool, picks); assert.ok(e); assert.ok(!used.has(e.team)); used.add(e.team);
    const o = choose(E.optionsFor(e, E.openTypes(picks))), slot = E.SLOTS.find(s => !picks[s.id] && o.types.includes(s.type)); assert.ok(slot);
    picks[slot.id] = o;
  }
  return picks;
}
test('the lineup is five starters and a sixth man', () => assert.deepEqual(E.SLOTS.map(s => s.id), ['PG', 'SG', 'SF', 'PF', 'C', '6TH']));
test('players are rated by the team and era they came from', () => {
  assert.ok(find('CHI1990', 'Michael Jordan').rating >= 97); assert.ok(find('WAS2000', 'Michael Jordan').rating < 85);
  assert.ok(find('LAL1980', 'Magic Johnson').types.includes('PG')); assert.ok(find('BOS1980', 'Larry Bird').rating >= 95);
});
test('sixth men came off the bench', () => {
  assert.ok(find('SAS2000', 'Manu Ginóbili', '6TH')); assert.ok(find('BOS1980', 'Kevin McHale', '6TH'));
  assert.ok(!find('CHI1990', 'Michael Jordan', '6TH')); assert.ok(find('BOS1960', 'John Havlicek', '6TH')); assert.ok(!find('BOS1960', 'Bob Cousy', '6TH')); assert.ok(!find('LAL1980', 'Magic Johnson', '6TH'));
});
test('the wheel covers 1960 to 2026, under the names of the time', () => {
  assert.equal(Math.min(...pools[10].map(e => e.first)), 1960); assert.equal(Math.max(...pools[10].map(e => e.last)), 2026);
  assert.equal(team('PHI1960').name, 'Philadelphia 76ers'); assert.ok(find('BOS1960', 'Bill Russell').rating >= 85); assert.ok(find('LAL1960', 'Jerry West')); assert.equal(team('ATL1960').name, 'St. Louis Hawks');
  assert.equal(team('OKC1990').name, 'Seattle SuperSonics'); assert.equal(team('BRK1990').name, 'New Jersey Nets'); assert.equal(team('CHO1990').name, 'Charlotte Hornets');
});
test('every team and era has someone at nearly every position', () => {
  const thin = [];
  for (const s of [5, 10]) for (const e of pools[s]) for (const t of E.TYPES) if (!E.optionsFor(e, [t]).length) thin.push(e.id + ' ' + t);
  assert.ok(thin.length < 15, thin.join());
});
test('drafts always finish, 82 games are played, and better picks win more', () => {
  const avg = {};
  for (const s of [5, 10]) for (const [k, f] of Object.entries({ best: o => [...o].sort((a, b) => b.rating - a.rating)[0], any: o => o[Math.floor(Math.random() * o.length)], worst: o => [...o].sort((a, b) => a.rating - b.rating)[0] })) {
    const w = Array.from({ length: 300 }, () => E.project(data.meta, draft(pools[s], f)));
    for (const r of w) { assert.equal(r.wins + r.losses, 82); assert.equal(r.games.length, 82); assert.equal(r.games.filter(g => g.win).length, r.wins); assert.equal(new Set(r.games.map(g => g.team)).size, 30); }
    avg[s + k] = w.reduce((a, r) => a + r.wins, 0) / w.length;
  }
  console.log('average wins', avg);
  for (const s of [5, 10]) { assert.ok(avg[s + 'best'] > avg[s + 'any'] + 5); assert.ok(avg[s + 'any'] > avg[s + 'worst'] + 5); }
});
test('strength of schedule is there for every season', () => assert.equal(new Set(Object.values(data.meta.schedule).flat().map(x => x[0])).size, 67));
test('positions cross over', () => {
  for (const [id, name, a, b] of [['SAS2000', 'Tim Duncan', 'PF', 'C'], ['MIN2000', 'Kevin Garnett', 'PF', 'C'], ['LAL1980', 'Magic Johnson', 'PG', 'SG'], ['CHI1990', 'Michael Jordan', 'SG', 'PG']]) {
    const t = find(id, name).types; assert.ok(t.includes(a) && t.includes(b), name + ' ' + t);
  }
  assert.deepEqual(find('LAL2000', "Shaquille O'Neal").types, ['C']);
});
