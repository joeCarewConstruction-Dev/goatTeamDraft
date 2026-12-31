# GOAT Team Draft

Pick football, basketball or baseball, spin a random team and era, draft one player (or a whole football line) from it, and repeat until every position is filled: 15 in football, five starters and a sixth man in basketball, or eight fielders, a DH, a utility player, three starters, two middle relievers and a closer in baseball. A football or baseball team can come up again, at odds that halve with each pick from it and shrink with the open positions it can still fill; a basketball team you have drafted from cannot, in any era. A draft has a few respins, each of which can change the team, the era or both. The app then projects your team's record in today's NFL, NBA or MLB.

## Run it

```
python3 -m http.server 8000 --directory app
```

Build the roster files first (see below), then open http://localhost:8000. Run the tests with `node --test test/*.mjs`.

## Where the rosters come from

| Data | Source |
| --- | --- |
| Rosters from 1970 on, defensive and recent stats, snap counts, draft results, scores | [nflverse](https://github.com/nflverse/nflverse-data), CC BY 4.0 |
| Team rushing and sacks, 1978 to 2023 | [ColeBallard/nfl-data](https://github.com/ColeBallard/nfl-data), MIT |
| Season lines for quarterbacks, backs, receivers and tight ends | Pro Football Reference, by way of [ZaBrisket/NFL-Jim-Trivia-Data](https://github.com/ZaBrisket/NFL-Jim-Trivia-Data) and [nfl-jim-trivia-final](https://github.com/ZaBrisket/nfl-jim-trivia-final), which state no license |
| Draft results and career values, 1960 to 1979 | Pro Football Reference, by way of [brucegav/nfl-eaep-analysis](https://github.com/brucegav/nfl-eaep-analysis), which states no license |
| Older season lines, and team scores from 1970 to 1977 | [Jonathan94110/fantasy-decade-top-100-](https://github.com/Jonathan94110/fantasy-decade-top-100-), which states no license |
| Pro Bowls (`data/pro_bowls.txt`) | [Wikipedia](https://en.wikipedia.org/wiki/Lists_of_Pro_Bowl_players), CC BY-SA 4.0 |
| Hall of Fame (`data/hall_of_fame.txt`) | [Wikipedia](https://en.wikipedia.org/wiki/List_of_Pro_Football_Hall_of_Fame_inductees), CC BY-SA 4.0; main teams worked out from seasons and Pro Bowls |
| AP award winners, and sack and interception leaders through 1998 (`data/nfl_honors.txt`) | Wikipedia ([MVP](https://en.wikipedia.org/wiki/AP_NFL_Most_Valuable_Player), [offense](https://en.wikipedia.org/wiki/AP_NFL_Offensive_Player_of_the_Year), [defense](https://en.wikipedia.org/wiki/AP_NFL_Defensive_Player_of_the_Year), [sacks](https://en.wikipedia.org/wiki/List_of_NFL_annual_sacks_leaders), [interceptions](https://en.wikipedia.org/wiki/List_of_NFL_annual_interceptions_leaders)), CC BY-SA 4.0 |
| Baseball value, through 2024 | [Neil-Paine-1/MLB-WAR-data-historical](https://github.com/Neil-Paine-1/MLB-WAR-data-historical), MIT |
| Baseball value and appearances for 2025 and 2026 | FanGraphs and others, by way of [keownb/R-Baseball-Experiments](https://github.com/keownb/R-Baseball-Experiments), MIT for the code |
| Baseball stats and rosters through 2025 | [SABR Lahman Baseball Database](https://sabr.org/lahman-database/), CC BY-SA 3.0, from [cbwinslow/lahman-database-csv](https://github.com/cbwinslow/lahman-database-csv) |
| Negro Leagues game scores, 1935 to 1948 | Retrosheet, by way of [lcbogie/NgLgNov2025](https://github.com/lcbogie/NgLgNov2025). The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at www.retrosheet.org. |
| Baseball box scores and game scores for 2026 | [SebastianAbarca/baseball-analytics](https://github.com/SebastianAbarca/baseball-analytics), which states no license, and [JarvisLee511/mlb-playoff-predictor-2026](https://github.com/JarvisLee511/mlb-playoff-predictor-2026), MIT |
| All basketball data | Basketball Reference, by way of [sumitrodatta/bball-reference-datasets](https://github.com/sumitrodatta/bball-reference-datasets), which states no license |

`app/football.json`, `app/basketball.json` and `app/baseball.json` are built from these. They are not stored in this public repository, because several of the sources state no license. Build them before the first run, and again to refresh:

```
pip install pandas numpy
data/fetch.sh
python3 data/build_football.py
python3 data/rate_football.py
python3 data/build_basketball.py
python3 data/build_baseball.py
```

For a new season, change `LAST` in `data/build_football.py` and `data/fetch.sh`, and add the new Pro Bowl names and the AP award winners.

## Stars

A star marks a player who was an All-Star (or Pro Bowler), won a major award or led the league in a main statistic in at least half of the seasons he played for that team in that era. Each data script lists what counts for its sport, and `data/stars.py` does the counting. Football and basketball leave out the season in progress. The East-West Game and the other Negro Leagues all-star games count too. Where there was no All-Star Game, another yearly team stands in: Baseball Magazine's for 1910 to 1932 and 1945, All-MLB for 2020, and All-NBA for 1998-99.

## How football ratings work

- A rating uses a player's best three seasons with that team in that era. Fewer than three seasons counts for a bit less.
- Most skill players have a published season value. Defenders and linemen do not, so theirs is estimated from career value, Pro Bowls and, from 1999 on, season stats.
- Offensive and defensive lines are rated as units from yards per carry, sack rate and the players on them. Before 1978 there are no team sack totals, so points scored and allowed stand in.
- Ratings are adjusted for strength of schedule. Each season's scores are solved for every team's offense and defense at once; offensive players are then moved by the defenses they faced, and defenders by the offenses they faced.
- The record uses a fit of 1,701 team seasons: how much strength at each position moved a team's average margin. On held-out seasons it correlates 0.87 with the real margin and misses by about 3 points a game. The defender and career values partly reflect team success, so treat the projection as a game, not a forecast.

## How basketball ratings work

- A season's value is box plus-minus, adjusted for strength of schedule, times the share of the team's minutes played. Seasons before 1973-74 have no published plus-minus, so it is estimated. Seasons are named by the year they start.
- A sixth man must have started fewer than half of his games in a season, and is rated on those seasons only. Before 1981-82 there are no complete records of starts, so anyone outside the team's top five in minutes a game counts, apart from three Celtics set by hand in the script.
- The record adds up each pick against an average starter today, with less and less credit for stacking stars, over 82 games. Box plus-minus is itself built from team results, so its fit to real team seasons is close by design and is not a test of the projection.
- Guards can play either guard spot. Players listed as forward-center or guard-forward can take either of theirs.

## How baseball ratings work

- A season's value is wins above replacement for that team, per 162 games, adjusted for the pitching or hitting faced. Any hitter can be the DH, rated on his bat alone.
- A utility player covered three or more positions in a season. A middle reliever pitched in relief with fewer than 15 saves, and a closer had 15 or more, or the most on his team if nobody reached 15. All are rated on those seasons only.
- Baseball runs from 1910. Before 1970, a reliever is someone with ten or more relief games who relieved in at least half of his games, and only the relief part of his value counts, at an estimated two innings an outing against eight a start.
- The Negro Leagues are covered from 1920 to 1948, the seasons that count as major leagues. Box scores are still being found, so a season is scaled up from the games on record and pulled toward average, more so when there are few. A club needs 60 such games in a five-year span. Values are relative to each player's own league, and the leagues are treated as equals, because no league games connect them. Schedule strength uses game scores where at least 70% of a team's games have one (mostly 1935 on), and season runs otherwise.
- The projection's weights are fitted on American and National League seasons only. The Federal League is not covered.

## Respins

A draft allows three respins for every ten positions, rounded down, and at least three: four in football, three in basketball and four in baseball. To change that, edit `RESPINS` in `app/engine.js`. In a two-player draft each player has that many. A respin can change the team and keep the era, change the era and keep the team, or spin both again, which lands on another team from any era. Each one takes one from the same total. A respin is final: the old spin cannot be taken back.

## Perfect records

In every sport the projected margin levels off near the best real teams. Close to the best lineup the game allows it climbs again, and that lineup is set to go undefeated: 17-0, 82-0 or 162-0.

## Drafting against a friend

- One player presses Invite a player and gets a link to send, with a five-character code in it. The other opens it and presses Join, or types the code in by hand. The address in the link is `HOME` in `app/index.html`; change it if you host your own copy. Both draft from the same teams and eras, and a player one of them takes is gone for the other. They take turns, one spin and one pick at a time. The first pick is drawn at random and there is no time limit.
- Each sees the other's spins, picks and lineup live. When both teams are full, each gets its season record and the two play a best-of-7 series. The better team has home advantage, and both screens show the same result.
- This uses the live room that claude.ai gives an artifact's page (`app/versus.js`), so it works only there: both players signed in, with the game shared with the second player. Nothing is stored on a server. Each browser keeps its own copy, and both pages need to be open for picks to pass between them. Run locally, the game is for one player.
