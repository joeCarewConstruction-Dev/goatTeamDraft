#!/usr/bin/env bash
# Download the public source files into .cache/. About 1.3 GB in all.
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p .cache/mlb/nlgames; cd .cache
LAST=2026
NFL=https://github.com/nflverse/nflverse-data/releases/download
LIST=$(mktemp); get() { printf 'url = "%s"\noutput = "%s"\n' "$1" "$2" >> "$LIST"; }
for y in $(seq 1960 $LAST); do get "$NFL/rosters/roster_$y.csv" "r$y.csv"; done
for y in $(seq 1999 $LAST); do get "$NFL/stats_player/stats_player_reg_$y.csv" "s$y.csv"; done
for y in $(seq 2012 $LAST); do get "$NFL/snap_counts/snap_counts_$y.csv" "n$y.csv"; done
for y in $(seq 2024 $LAST); do get "$NFL/stats_player/stats_player_week_$y.csv" "w$y.csv"; done
get "$NFL/draft_picks/draft_picks.csv" draft_picks.csv
get https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv games.csv
get https://raw.githubusercontent.com/ColeBallard/nfl-data/main/historical-game-stats.csv teamgames.csv
# the 1970s: draft results with career values, and season lines
for y in $(seq 1960 1979); do get "https://raw.githubusercontent.com/brucegav/nfl-eaep-analysis/main/data/draft/draft_$y.csv" "dr$y.csv"; done
for f in legacy_offense_seasons legacy_defense_games; do get "https://raw.githubusercontent.com/Jonathan94110/fantasy-decade-top-100-/main/sources/$f.csv" "$f.csv"; done
get https://raw.githubusercontent.com/lcbogie/NgLgNov2025/main/gameinfo.csv mlb/nlgames/gameinfo.csv      # Negro Leagues game scores
curl -fsSL --retry 3 --parallel --parallel-max 8 -K "$LIST"; rm "$LIST"
# season lines for quarterbacks, backs and receivers
for r in NFL-Jim-Trivia-Data nfl-jim-trivia-final; do
  [ -d "$r" ] || git clone -q --depth 1 "https://github.com/ZaBrisket/$r"
done
[ -d nba/bref ] || git clone -q --depth 1 https://github.com/sumitrodatta/bball-reference-datasets nba/bref      # basketball
for r in Neil-Paine-1/MLB-WAR-data-historical:neil cbwinslow/lahman-database-csv:lahman keownb/R-Baseball-Experiments:R-Baseball-Experiments \
  SebastianAbarca/baseball-analytics:baseball-analytics JarvisLee511/mlb-playoff-predictor-2026:mlb-playoff-predictor-2026; do      # baseball
  [ -d "mlb/${r#*:}" ] || git clone -q --depth 1 "https://github.com/${r%%:*}" "mlb/${r#*:}"
done
cd ..; python3 data/skill_lines.py
