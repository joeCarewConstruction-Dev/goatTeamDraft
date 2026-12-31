import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import '../app/engine.js';
const E = globalThis.Engine.football;
const data = JSON.parse(readFileSync(new URL('../app/football.json', import.meta.url)));
const pools = { 5: E.buildPool(data, 5), 10: E.buildPool(data, 10) };
const find = (span, id, name) => pools[span].find(e => e.id === id).players.find(p => p.name === name);

test('a star marks players honored in half or more of their seasons with the team in that era', () => {
  const s = (span, id, name) => find(span, id, name).star;
  assert.ok(s(10, 'DAL1990', 'Emmitt Smith')); assert.ok(s(10, 'SF1980', 'Jerry Rice')); assert.ok(s(10, 'NYG1980', 'Lawrence Taylor')); assert.ok(s(10, 'DET1990', 'Barry Sanders'));
  assert.ok(!s(10, 'TB2020', 'Tom Brady'));      // one Pro Bowl in three seasons there
  const two = data.players.filter(p => p[0] === 'Roy Williams' && p[1] === 'DAL'); assert.deepEqual(two.map(p => [p[2][0], !!p[4]]).sort(), [['SS', true], ['WR', false]]);      // two men, one name
  const line = pools[10].find(e => e.id === 'DAL1990').units.OL; assert.ok(line.stars[line.men.indexOf('Larry Allen')]);
});

function draft(pool, choose) {
  const picks = {}, used = new Set();
  while (E.openTypes(picks).length) {
    const e = E.spin(pool, picks); assert.ok(e);
    const open = E.openTypes(picks), o = choose(E.optionsFor(e, open, picks)); assert.ok(o); assert.ok(!used.has(o.name), o.name); used.add(o.name);
    const slot = E.SLOTS.find(s => !picks[s.id] && o.types.includes(s.type)); assert.ok(slot);
    picks[slot.id] = o;
  }
  return picks;
}
test('the lineup has the fifteen positions asked for', () => {
  assert.deepEqual(E.SLOTS.map(s => s.id), ['QB', 'RB1', 'RB2', 'WR1', 'WR2', 'TE', 'TE2', 'OL', 'DL', 'ILB', 'OLB1', 'OLB2', 'DB1', 'DB2', 'SS']);
});
test('players are rated by the team and era they came from', () => {
  const dallas = find(10, 'DAL1990', 'Emmitt Smith'), arizona = find(10, 'ARI2000', 'Emmitt Smith');
  assert.ok(dallas.rating >= 95); assert.ok(!arizona || arizona.rating < dallas.rating - 20);
  assert.ok(find(10, 'SF1980', 'Jerry Rice').rating >= 90);
  assert.ok(pools[10].find(e => e.id === 'DAL1990').units.OL.rating >= 90);
});
test('the wheel covers every season from 1970 to 2026', () => {
  assert.equal(Math.min(...pools[10].map(e => e.first)), 1970); assert.equal(Math.max(...pools[10].map(e => e.last)), 2026);
  assert.equal(pools[10].filter(e => e.from === 1970).length, 28);
});
test('teams carry the name they used at the time', () => {
  const n = id => pools[10].find(e => e.id === id).name;
  assert.equal(n('LV1980'), 'Los Angeles Raiders'); assert.equal(n('TEN1980'), 'Houston Oilers'); assert.equal(n('LAR2000'), 'St. Louis Rams');
  assert.ok(!pools[10].some(e => e.id === 'BAL1980')); assert.ok(!pools[10].some(e => e.id === 'HOU1990'));
});
test('every team and era offers someone at nearly every position', () => {
  const thin = [];
  for (const s of [5, 10]) for (const e of pools[s]) for (const t of E.TYPES) if (!E.optionsFor(e, [t]).length) thin.push(e.id + ' ' + t);
  assert.ok(thin.length < 15, thin.join());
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
test('strength of schedule balances out and matches known seasons', () => {
  const all = Object.values(data.meta.schedule).flat(), by = {};
  for (const [y, v] of all) (by[y] ||= []).push(v);
  for (const [y, v] of Object.entries(by)) assert.ok(Math.abs(v.reduce((a, x) => a + x, 0) / v.length) < .4, y);
  assert.equal(Object.keys(by).length, data.meta.last - data.meta.first + 1);
  assert.ok(data.meta.schedule.LAR.find(x => x[0] === 1999)[1] < -3);      // the 1999 Rams had one of the softest schedules ever
});
test('respins are 30% of the positions, rounded down, and at least three', () => assert.deepEqual(['football', 'basketball', 'baseball'].map(s => globalThis.Engine[s].RESPINS), [4, 3, 4]));
test('a respin changes the team, the era or both', () => {
  for (const s of [5, 10]) {
    const e = pools[s].find(x => x.id === 'DAL1990'), eras = new Set();
    for (let i = 0; i < 200; i++) {
      const t = E.spin(E.respinTo(pools[s], e, 'team'), {}), y = E.spin(E.respinTo(pools[s], e, 'era'), {});
      eras.add(E.spin(E.respinTo(pools[s], e, 'both'), {}).from); assert.notEqual(E.spin(E.respinTo(pools[s], e, 'both'), {}).team, 'DAL');
      assert.notEqual(t.team, 'DAL'); assert.equal(t.from, 1990); assert.equal(y.team, 'DAL'); assert.notEqual(y.from, 1990);
    }
    assert.ok(eras.size >= 5);
  }
});
test('a Hall of Famer gets a bust only with the team he earned it with', () => {
  assert.ok(find(10, 'NE2000', 'Tom Brady').hof); assert.equal(find(10, 'TB2020', 'Tom Brady').hof, 0);
  assert.ok(find(10, 'DAL1990', 'Emmitt Smith').hof); assert.ok(find(10, 'SF1980', 'Jerry Rice').hof);
  const ol = pools[10].find(e => e.id === 'DAL1990').units.OL; assert.ok(ol.busts[ol.men.indexOf('Larry Allen')]);
  assert.ok(!pools[10].flatMap(e => e.players).some(p => p.hof && p.years.at(-1) > p.hof + 0 && p.hof < 2020));
});
test('a football team can come up again after it has been drafted from', () => {
  const e = pools[10].find(x => x.id === 'SF1980'), rice = e.players.find(p => p.name === 'Jerry Rice'), picks = { WR1: rice };
  assert.ok(E.spinnable(pools[10], picks).includes(e));
  assert.ok(!pools[10].some(x => E.optionsFor(x, ['WR'], picks).some(p => p.name === 'Jerry Rice')));
});
test('a drafted team is less likely to come up again, and less so as the lineup fills', () => {
  const pool = pools[10], sf = pool.find(x => x.id === 'SF1980'), man = (id, t) => pool.find(x => x.id === id).players.find(p => p.types[0] === t);
  const one = { WR1: sf.players.find(p => p.name === 'Jerry Rice') }, two = { ...one, QB: sf.players.find(p => p.name === 'Joe Montana') };
  const late = { ...one, QB: man('DAL1990', 'QB'), RB1: man('DAL1990', 'RB'), RB2: man('CHI1980', 'RB'), WR2: man('MIN1990', 'WR'), TE: man('DEN1990', 'TE') };
  assert.equal(E.odds(sf, {}), 1); assert.ok(E.odds(sf, one) < .5); assert.ok(E.odds(sf, two) < E.odds(sf, one) / 1.9); assert.ok(E.odds(sf, late) < E.odds(sf, one) * .7);
  let hits = 0; for (let i = 0; i < 40000; i++) if (E.spin(pool, one).team === 'SF') hits++;
  const eras = pool.filter(e => e.team === 'SF'), w = eras.reduce((a, e) => a + E.odds(e, one), 0), fair = w / (pool.length - eras.length + w);
  assert.ok(Math.abs(hits / 40000 - fair) < .005, `${hits / 40000} against ${fair}`);
});
