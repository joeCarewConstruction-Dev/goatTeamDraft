import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import '../app/engine.js';
import '../app/versus.js';
const { Engine, Versus } = globalThis;

for (const sport of ['football', 'basketball', 'baseball']) test(`${sport}: two players share one pool, then play a best of seven`, () => {
  const E = Engine[sport], data = JSON.parse(readFileSync(new URL(`../app/${sport}.json`, import.meta.url))), pool = E.buildPool(data, 10);
  let strong = 0, n = 0;
  for (let k = 0; k < 12; k++) {
    const sides = [{}, {}], taken = i => new Set(Object.values(sides[i]).map(E.keyOf));
    while (E.openTypes(sides[1]).length) for (const i of [0, 1]) {
      const p = sides[i], gone = taken(1 - i), open = E.openTypes(p), o = E.optionsFor(E.spin(pool, p, Math.random, '', gone), open, p, gone); assert.ok(o.length);
      const m = i ? o[Math.floor(Math.random() * o.length)] : o.sort((a, b) => b.rating - a.rating)[0]; assert.ok(!gone.has(E.keyOf(m)));
      p[E.SLOTS.find(s => !p[s.id] && m.types.includes(s.type)).id] = m;
    }
    const [a, b] = sides, s = E.series(data.meta, a, b, 'CODE1');
    assert.deepEqual(s, E.series(data.meta, a, b, 'CODE1')); assert.equal(Math.max(s.a, s.b), 4); assert.ok(Math.min(s.a, s.b) < 4); assert.equal(s.games.length, s.a + s.b);
    assert.equal(s.games.filter(g => g.win === 'a').length, s.a); assert.equal(s.games.at(-1).win, s.a === 4 ? 'a' : 'b');
    let w = 0; for (let j = 0; j < 400; j++) w += E.series(data.meta, a, b, 'x' + j).a === 4; assert.ok(Math.abs(w / 400 - s.chance) < .1, `${w / 400} against ${s.chance}`);
    strong += s.chance; n++;
  }
  assert.ok(strong / n > .6, 'picking the best player should win most series');
});

test('a code brings two pages together and turns a third away', async () => {
  const pages = [], tell = () => pages.forEach(p => p.on({ peers: pages.map(q => ({ kind: 'viewer', presence: q.presence, updatedAt: 1 })) }));
  const lobby = () => ({ join: async () => { const p = { presence: {} }; return { onPeers: f => { p.on = f; pages.push(p); }, presence: async x => { Object.assign(p.presence, JSON.parse(JSON.stringify(x))); tell(); }, leave: async () => {} }; } });
  const join = async (pid, seat) => { const got = { me: { code: 'ABCDE', pid, seat, rival: '' } }; got.link = await Versus.open(lobby(), got.me, () => ({ mark: pid }), { them: t => { got.them = t.mark; }, online: () => {}, full: () => { got.full = true; }, lost: () => {} }); return got; };
  const a = await join('A', 'host'), b = await join('B', 'guest'), c = await join('C', 'guest');
  assert.equal(a.them, 'B'); assert.equal(b.them, 'A'); assert.equal(c.them, undefined); assert.ok(c.full);
  assert.match(Versus.newCode(), /^[A-Z2-9]{5}$/); assert.equal(Versus.clean(' ab-c d2 '), 'ABCD2');
});

test('an invite link carries the code and the name', () => {
  const link = Versus.linkTo('https://example.com/game', 'K7QFP', 'Mary Ann O.'); assert.equal(link, 'https://example.com/game#join-k7qfp-Mary-Ann-O');
  assert.deepEqual(Versus.fromLink(new URL(link).hash), { code: 'K7QFP', name: 'Mary Ann O' }); assert.deepEqual(Versus.fromLink('#join-k7qfp'), { code: 'K7QFP', name: '' });
  for (const bad of ['', '#', '#join-', '#join-abc', '#join-k7qfp-<b>', '#other']) assert.equal(Versus.fromLink(bad), null);
});

test('the first pick is a coin toss both pages agree on, and turns alternate', () => {
  let a = 0; for (let i = 0; i < 2000; i++) { const x = Versus.newId(), y = Versus.newId(), c = Versus.newCode(), f = Versus.first(c, x, y); assert.equal(f, Versus.first(c, y, x)); assert.ok(f === x || f === y); a += f === x; }
  assert.ok(a > 850 && a < 1150, String(a));
  const n = { a: 0, b: 0 }; let order = '';
  for (let i = 0; i < 6; i++) { const t = Versus.myTurn(n.a, n.b, true); assert.notEqual(t, Versus.myTurn(n.b, n.a, false)); n[t ? 'a' : 'b']++; order += t ? 'a' : 'b'; }
  assert.equal(order, 'ababab');
});
