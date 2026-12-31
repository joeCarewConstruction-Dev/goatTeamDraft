// Two people, one draft: finds the other player by code and keeps each side's draft in front of the other.
// Each page only ever sends its own draft, so nothing can be overwritten. Uses the room that claude.ai gives an artifact's page.
(function (root) {
  const LETTERS = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';      // no I, L, O, 0 or 1
  const pick = n => Array.from(crypto.getRandomValues(new Uint32Array(n)), x => LETTERS[x % LETTERS.length]).join('');
  const clean = s => String(s).toUpperCase().replace(/[^A-Z0-9]/g, '');

  // room: the lobby. me: { code, pid, seat: 'host' | 'guest', rival }. state(): this side's draft. on: { them, online, full, lost }.
  async function open(room, me, state, on) {
    const r = await room.join('goat-' + me.code.toLowerCase()); let last = '', here = null, shut = false;
    const send = () => { if (!shut) r.presence({ goat: { ...state(), pid: me.pid, seat: me.seat, rival: me.rival || '' } }).catch(() => {}); };
    r.onPeers(({ peers }) => {
      const all = peers.filter(p => p.kind === 'viewer' && p.presence.goat && typeof p.presence.goat === 'object' && typeof p.presence.goat.pid === 'string' && p.presence.goat.pid !== me.pid)
        .sort((a, b) => b.updatedAt - a.updatedAt).map(p => p.presence.goat);
      if (me.seat === 'guest' && !me.rival) {
        const host = all.find(x => x.seat === 'host'); if (!host) return;
        if (host.rival === me.pid) me.rival = host.pid; else if (host.rival) on.full();
      } else if (!me.rival) { const guest = all.find(x => x.seat === 'guest' && !x.rival); if (guest) { me.rival = guest.pid; send(); } }
      if (!me.rival) return;
      const them = all.find(x => x.pid === me.rival), text = them ? JSON.stringify(them) : '';
      if (them && text !== last) { last = text; on.them(JSON.parse(text)); }
      if (!!them !== here) { here = !!them; on.online(here); }
    }, () => { if (!shut) on.lost(); });
    send();
    return { send, close() { shut = true; r.leave().catch(() => {}); } };
  }
  root.Versus = { open, clean, newCode: () => pick(5), newId: () => pick(12) };
})(typeof window === 'undefined' ? globalThis : window);
