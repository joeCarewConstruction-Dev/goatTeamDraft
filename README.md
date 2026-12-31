# GOAT Team Draft

Spin a random NFL team and era, draft one player or line from it, and repeat until 14 positions are filled. Once you draft from a team, that team is out of later spins in every era. You can respin twice in a draft. The app then projects your team's record in today's NFL.

## Run it

```
python3 -m http.server 8000 --directory app
```

Build the roster file first (see below), then open http://localhost:8000. Run the tests with `node --test test/*.mjs`.

## Where the rosters come from

| Data | Source |
| --- | --- |
| Rosters from 1970 on, defensive and recent stats, snap counts, draft results, scores | [nflverse](https://github.com/nflverse/nflverse-data), CC BY 4.0 |
| Team rushing and sacks, 1978 to 2023 | [ColeBallard/nfl-data](https://github.com/ColeBallard/nfl-data), MIT |
| Season lines for quarterbacks, backs, receivers and tight ends | Pro Football Reference, by way of [ZaBrisket/NFL-Jim-Trivia-Data](https://github.com/ZaBrisket/NFL-Jim-Trivia-Data) and [nfl-jim-trivia-final](https://github.com/ZaBrisket/nfl-jim-trivia-final), which state no license |
| Draft results and career values, 1960 to 1979 | Pro Football Reference, by way of [brucegav/nfl-eaep-analysis](https://github.com/brucegav/nfl-eaep-analysis), which states no license |
| Older season lines, and team scores from 1970 to 1977 | [Jonathan94110/fantasy-decade-top-100-](https://github.com/Jonathan94110/fantasy-decade-top-100-), which states no license |
| Pro Bowls (`data/pro_bowls.txt`) | [Wikipedia](https://en.wikipedia.org/wiki/Lists_of_Pro_Bowl_players), CC BY-SA 4.0 |

`app/football.json` is built from these. It is not stored in this public repository, because three of the sources state no license. Build it before the first run, and again to refresh:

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
- Offensive and defensive lines are rated as units from yards per carry, sack rate and the players on them. Before 1978 there are no team sack totals, so points scored and allowed stand in.
- Ratings are adjusted for strength of schedule. Each season's scores are solved for every team's offense and defense at once; offensive players are then moved by the defenses they faced, and defenders by the offenses they faced.
- The record uses a fit of 1,701 team seasons: how much strength at each position moved a team's average margin. On held-out seasons it correlates 0.87 with the real margin and misses by about 3 points a game. The defender and career values partly reflect team success, so treat the projection as a game, not a forecast.
