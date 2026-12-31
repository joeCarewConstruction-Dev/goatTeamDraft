import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import '../app/engine.js';
const E = globalThis.Engine.baseball;
const data = JSON.parse(readFileSync(new URL('../app/baseball.json', import.meta.url)));
const pools = { 5: E.buildPool(data, 5), 10: E.buildPool(data, 10) };
const team = id => pools[10].find(e => e.id === id), find = (id, name, type) => team(id).players.find(p => p.name === name && (!type || p.types.includes(type)));

test('the lineup has the sixteen spots asked for', () => assert.deepEqual(E.SLOTS.map(s => s.id), ['C', '1B', '2B', '3B', 'SS', 'LF', 'CF', 'RF', 'DH', 'UT', 'SP1', 'SP2', 'SP3', 'MR1', 'MR2', 'CL']));
test('players are rated by the team, era and role they came from', () => {
  assert.ok(find('SFG2000', 'Barry Bonds', 'LF').rating >= 97); assert.ok(find('CIN1970', 'Johnny Bench', 'C').rating >= 95);
  assert.ok(find('ANA2010', 'Albert Pujols', '1B').rating < find('STL2000', 'Albert Pujols', '1B').rating - 15);
  assert.ok(find('NYY1990', 'Mariano Rivera', 'MR')); assert.ok(!find('NYY2000', 'Mariano Rivera', 'MR'));      // he closed from 1997
  assert.ok(find('NYY2000', 'Mariano Rivera', 'CL').rating >= 90); assert.ok(find('ATH1980', 'Dennis Eckersley', 'CL')); assert.ok(find('SDP1990', 'Trevor Hoffman', 'CL'));
  assert.ok(find('NYY1920', 'Babe Ruth', 'RF').rating === 99); assert.ok(find('BOS1910', 'Babe Ruth', 'SP')); assert.ok(find('MIN1910', 'Walter Johnson', 'SP').rating === 99); assert.ok(!find('MIN1910', 'Walter Johnson', 'CL'));
  assert.ok(find('TBD2010', 'Ben Zobrist', 'UT')); assert.ok(find('SEA1990', 'Edgar Martinez', 'DH').rating >= 90);
});
test('a star marks players honored in half or more of their seasons with the team in that era', () => {
  for (const [id, n] of [['NYY1920', 'Babe Ruth'], ['DET1910', 'Ty Cobb'], ['MIN1910', 'Walter Johnson'], ['ATL1990', 'Greg Maddux'], ['NYY2000', 'Mariano Rivera'], ['PIT2020', 'Paul Skenes'], ['STL1980', 'Vince Coleman']]) assert.ok(find(id, n).star, n);
  for (const [id, n] of [['ATL1990', 'Jeff Blauser'], ['NYY1920', 'Lou Gehrig']]) assert.ok(!find(id, n).star, n);
});
test('the Negro Leagues are in, on the same scale', () => {
  assert.ok(find('HG1940', 'Josh Gibson', 'C').rating >= 90); assert.ok(find('KCM1940', 'Satchel Paige', 'SP').rating >= 85); assert.ok(find('HG1930', 'Buck Leonard', '1B').star); assert.ok(find('ABC1920', 'Oscar Charleston', 'CF').rating >= 90);
  assert.equal(team('BEG1940').name, 'Baltimore Elite Giants'); assert.equal(team('SLS1920').name, 'St. Louis Stars');
  const own = new Set(data.meta.negro); assert.ok(!Object.keys(data.meta.today).some(t => own.has(t)));      // opponents are today's teams
  for (const e of pools[5].filter(e => own.has(e.team))) { assert.ok(e.first >= 1920 && e.last <= 1948); assert.ok(!e.name.includes('/')); }
  const share = f => { const p = pools[10].filter(f).flatMap(e => e.players); return p.filter(x => x.rating >= 90).length / p.length; };
  assert.ok(Math.abs(share(e => own.has(e.team)) - share(e => !own.has(e.team) && e.from >= 1920 && e.from <= 1940)) < .04);
});
test('a win of value counts about the same from a starter, a reliever or a hitter', () => {
  const each = t => data.meta.points[t] / E.SLOTS.filter(s => s.type === t).length;
  for (const t of ['SP', 'MR', 'CL']) assert.ok(each(t) / each('CF') > .8 && each(t) / each('CF') < 1.4, t);
});
test('the wheel covers 1910 to 2026, under the names of the time', () => {
  assert.equal(Math.min(...pools[10].map(e => e.first)), 1910); assert.equal(Math.max(...pools[10].map(e => e.last)), 2026);
  assert.equal(team('WSN1980').name, 'Montreal Expos'); assert.equal(team('BAL1920').name, 'St. Louis Browns'); assert.equal(team('LAD1940').name, 'Brooklyn Dodgers'); assert.equal(team('CLE1990').name, 'Cleveland Indians'); assert.equal(team('ATH1980').name, 'Oakland Athletics'); assert.equal(team('ANA2020').name, 'Los Angeles Angels');
});
test('every team and era has someone at nearly every spot', () => {
  const thin = [];
  for (const s of [5, 10]) for (const e of pools[s]) for (const t of E.TYPES) if (!E.optionsFor(e, [t]).length) thin.push(e.id + ' ' + t);
  assert.ok(thin.length < 270, thin.join());
});
test('drafts always finish, and 162 games are played', () => {
  for (const s of [5, 10]) for (let i = 0; i < 100; i++) {
    const picks = {};
    while (E.openTypes(picks).length) {
      const o = E.optionsFor(E.spin(pools[s], picks), E.openTypes(picks), picks), m = o[Math.floor(Math.random() * o.length)];
      picks[E.SLOTS.find(x => !picks[x.id] && m.types.includes(x.type)).id] = m;
    }
    const r = E.project(data.meta, picks); assert.equal(r.wins + r.losses, 162); assert.equal(r.games.filter(g => g.win).length, r.wins); assert.equal(new Set(Object.values(picks).map(p => p.name)).size, 16);
  }
});
