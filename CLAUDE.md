# GOAT Team Draft

A web app for drafting an all-time team from random team-and-era spins, then projecting how that team would do in today's NFL.

## How the game works

1. The user picks a sport. Football comes first; others may follow.
2. The user picks a roster interval, such as 5 or 10 years.
3. The app spins a random team and era, such as the San Francisco 49ers of the 1980s.
4. The user drafts one player or unit from that roster into an open position, and that slot is filled.
5. The app spins again until every position is filled.
6. The app projects the drafted team's record in today's NFL.

## Football positions

- Offense: QB, RB x2, WR x2, TE x2, offensive line (drafted as one unit)
- Defense: defensive line (drafted as one unit), ILB, OLB x2, DB x2, SS

## Basketball positions

PG, SG, SF, PF, C and a sixth man, who must have come off the bench.

## Baseball positions

C, 1B, 2B, 3B, SS, LF, CF, RF, DH, utility player, SP x3, middle reliever x2, closer.

Baseball covers the American and National Leagues from 1910 and the Negro Leagues from 1920 to 1948.

## Rules that matter

- The app supplies the rosters. Users do not type in players.
- Rate a player by the team and era they were drafted from, not by their whole career. Emmitt Smith from the Arizona Cardinals is a worse pick than Emmitt Smith from the 1990s Dallas Cowboys.
- A star icon marks players who were All-Stars, major award winners or league leaders in at least half of their seasons with that team in that era.
- Use real rosters from checkable sources. Never invent players, teams or years.

## Status

Football, basketball and baseball are playable. It is plain HTML and JavaScript with no build step and no dependencies.

- `app/index.html`: the page. `app/engine.js`: the game rules, with no page code. `app/versus.js`: links two players' pages by invite code, through the `room` that claude.ai gives an artifact. `app/football.json`, `app/basketball.json`, `app/baseball.json`: generated and git-ignored; build them before running or testing.
- `data/`: Python scripts that build those files from public sources. See `README.md`.

Commands:

- Run: `python3 -m http.server 8000 --directory app`, then open http://localhost:8000
- Test: `node --test test/*.mjs`
- Build or refresh data: `pip install pandas numpy`, then `data/fetch.sh && python3 data/build_football.py && python3 data/rate_football.py && python3 data/build_basketball.py && python3 data/build_baseball.py`

## Repository

This repository is public. Keep personal details, credentials and API keys out of files and commits.
