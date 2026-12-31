# Hosting two-player drafts on your own site

On claude.ai, two-player drafts use the live `room` that claude.ai gives an artifact's page. Anywhere else, that room does not exist. This guide explains how to supply your own, so that two people can draft against each other on any site.

You need three things:

1. A small WebSocket relay on your server.
2. A browser script that offers the relay to the game as `window.claude.use('room')`.
3. A few text changes in `app/index.html`.

`app/versus.js` and `app/engine.js` need no changes.

## How a pick travels

1. The game calls `window.claude.use('room')`, then `join('goat-<code>')`.
2. Your room script opens a WebSocket to the relay for that code.
3. After each change, the game calls `presence(...)` with that page's whole draft, and the script sends it to the relay.
4. The relay keeps the latest draft for each connection and sends everyone in the room the other connections' drafts.
5. The script passes those to the game through `onPeers`.

The relay never interprets a draft. The two pages work out turn order, the coin toss, taken players and the series result, and each checks incoming picks against its own rosters.

## The room script

Load it before `engine.js` and `versus.js`. It must provide this interface:

| Call | What it does |
|---|---|
| `window.claude.use('room')` | Resolves to `{ join }`. Resolve any other name to `null` |
| `join(name)` | `name` is `goat-` plus the 5-character code in lower case. Resolves to the joined room once connected, and rejects if refused |
| `room.presence(obj)` | Sends this page's draft, replacing its last one. Returns a promise |
| `room.onPeers(changed, lost)` | Calls `changed({ peers })` with the current list and after every change. Calls `lost()` if the connection has ended for good |
| `room.leave()` | Closes the connection. Returns a promise |

Each peer is `{ kind: 'viewer', presence, updatedAt }`. `presence` is the object that peer sent, and `updatedAt` is a number that grows with each update. Leave the page's own connection out of the list, and leave out anyone who has not sent a draft yet.

The script should also:

- Hold the latest peer list until the game calls `onPeers`, since a message can arrive first.
- Reconnect after a drop, waiting longer after each failed try, and resend the latest draft once connected.
- Try again when the page becomes visible or the network returns, because phones close connections when they sleep.
- Treat a connection as lost when the server's regular pings stop arriving.
- Keep a reason the page can show when a join is refused.

## The relay

One possible message format:

| Direction | Message |
|---|---|
| Page to relay | `{"presence": {...}}` |
| Relay to page | `{"type": "peers", "peers": [{"presence": {...}, "updatedAt": 1}]}` |
| Relay to page | `{"type": "ping"}`, at a regular interval |

A room exists while someone is connected to it. The relay can hold everything in memory and needs no database: each browser saves its own copy of the draft and sends it again when it reconnects.

Build these in from the start:

- **Sign-in.** Decide who may join, and check it on the server before accepting a connection. Browsers cannot add an authorization header to a WebSocket, so a common approach is to exchange the login for a short-lived, single-use ticket over HTTPS and connect with that.
- **Origin check.** Accept connections only from your own site's origin.
- **Code check.** Accept only the format that `newCode()` in `app/versus.js` makes: 5 characters from its alphabet, which has no I, L, O, 0 or 1. The game sends the code in lower case.
- **Limits.** Cap message size, message rate, join attempts, and connections per room, per user and in total. A finished baseball draft, the longest, is about 1,000 characters of JSON. Allow more than two connections in a room so that a reconnecting player is not shut out by their own old connection.
- **Recheck.** Close long-lived connections now and then so that the page reconnects and its login is checked again.
- **Logs.** Keep tickets and invite codes out of server and proxy logs, including WebSocket connection logs.
- **One shared set of rooms.** If you run more than one server process, put the rooms in a shared store. Otherwise two players can land on different processes and never meet.
- **Trust.** The pages enforce the rules of the game, which suits a friendly match. If results matter, for example for prizes or rankings, check turns and picks on the server too.

Serve the relay over `wss://` in production.

## Changes to `app/index.html`

| Where | Change |
|---|---|
| Before `<script src="engine.js"></script>` | Load your room script, and any settings it needs, such as the relay's address |
| `const HOME = '…';` | Your game's address. Invite links are built from it |
| "The link opens only for people the game is shared with…" | Say what a friend needs in order to join on your site |
| `const NOROOM = '…';` and the two places that show it | Say why joining failed, or send a signed-out player to sign in |
| `rejoin()` | Show a message if the connection fails after a refresh. As written, it keeps waiting without one |

Apply these with a script rather than by hand, so that you can repeat them when the game is updated. Have the script stop if any text it replaces does not appear exactly as often as expected.

## Invites and sign-in

An invite link is the game's address followed by `#join-CODE-Name`. The host's browser makes the code, so the server does not issue or register codes.

If joining needs an account, a signed-out friend loses the part after `#` unless you save it. Keep it in `sessionStorage` before sending them to sign in, check that it matches the link format when they return, then put it back and delete the saved copy. Return only to the game's own address, never to an address taken from the link.

## What players see

| Event | What happens |
|---|---|
| Refresh | The draft reloads from `localStorage` and rejoins with the same code and player ID |
| The other player leaves | Their picks are kept. You can play your turn, then you wait |
| Both players leave | The room disappears, and comes back when either returns with their saved draft |
| The host's page is closed before the friend joins | The friend is told that no open draft has that code |
| A third person joins | They are told the draft already has two players, as long as the host is connected |

Both pages must be open for picks to pass between them. One browser profile holds one draft, so use a private window to test both sides yourself.

## Updating the game

- Update the page, both scripts and all the roster files together, built from the same data. Players on different versions can reject each other's picks.
- Have browsers check for new copies on each visit, for example with `Cache-Control: no-cache` on the game's files.
- If you change the relay's messages, release the server before the page.
- Check your room script and relay again if the room name, code format, invite link format or draft size changes.
- Some roster sources state no license, so the built roster files are not in this repository. Check the sources in the README before you publish them.

## What to test

- A full draft in each sport between two browsers, ending in the same series result on both screens.
- A refresh and a dropped connection in the middle of a draft.
- A signed-out friend opening an invite link.
- A third person trying to join.
- The relay refusing bad logins, bad codes, oversized messages and too many messages, and keeping rooms apart.
