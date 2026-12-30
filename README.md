# GOAT Team Draft

Spin a random NFL team and era, draft one player or line from it, and repeat until 14 positions are filled. The app then projects your team's record in today's NFL.

## Run it

```
python3 -m http.server 8000 --directory app
```

Build the roster file first (see below), then open http://localhost:8000. Run the tests with `node --test test/*.mjs`.

## Where the rosters come from

| Data | Source |
| --- | --- |
| Rosters 1980 on, defensive and recent stats, snap counts, draft results, scores | [nflverse](https://github.com/nflverse/nflverse-data), CC BY 4.0 |
| Team rushing and sacks, 1980 to 2023 | [ColeBallard/nfl-data](https://github.com/ColeBallard/nfl-data), MIT |
| Season lines for quarterbacks, backs, receivers and tight ends | Pro Football Reference, by way of [ZaBrisket/NFL-Jim-Trivia-Data](https://github.com/ZaBrisket/NFL-Jim-Trivia-Data) and [nfl-jim-trivia-final](https://github.com/ZaBrisket/nfl-jim-trivia-final), which state no license |
| Pro Bowls (`data/pro_bowls.txt`) | [Wikipedia](https://en.wikipedia.org/wiki/Lists_of_Pro_Bowl_players), CC BY-SA 4.0 |

`app/football.json` is built from these. It is not stored in this public repository, because the season-line source states no license. Build it before the first run, and again to refresh:

```
pip install pandas numpy
data/fetch.sh
python3 data/build_football.py
python3 data/rate_football.py
```

For a new season, change `LAST` in `data/build_football.py` and `data/fetch.sh`, and add the new Pro Bowl names.

## How ratings work

- A rating uses a player's best three seasons with that team in that era. Fewer than three seasons counts for a bit less.
- Most skill players have a published season value. Defenders and linemen do not, so theirs is estimated from career value, Pro Bowls and, from 1999 on, season stats.
- Offensive and defensive lines are rated as units from yards per carry, sack rate and the players on them.
- The record uses a fit of 1,337 team seasons: how much strength at each position moved a team's average margin. On held-out seasons it correlates 0.87 with the real margin and misses by about 3 points a game. The defender and career values partly reflect team success, so treat the projection as a game, not a forecast.
