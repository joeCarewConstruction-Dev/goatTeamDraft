"""Stars: players honored (All-Star, major award or league leader) in half or more of their seasons with a team in an era."""
from collections import defaultdict

def stars(seasons, honored):
    """seasons: (team, player id, year) for every season played. honored: set of (player id, year).
    Returns {(team, player id): [ten-year eras, five-year eras]}, each era named by its first year."""
    out = defaultdict(lambda: [[], []])
    for i, span in enumerate((10, 5)):
        n = defaultdict(lambda: [0, 0])
        for t, p, y in set(seasons):
            c = n[(t, p, int(y - y % span))]; c[0] += 1; c[1] += (p, y) in honored
        for (t, p, s), (played, good) in sorted(n.items()):
            if good * 2 >= played: out[(t, p)][i].append(s)
    return dict(out)
