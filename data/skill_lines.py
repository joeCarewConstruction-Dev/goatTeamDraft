"""Collect the per-player season lines cloned by fetch.sh into one table."""
from pathlib import Path
import pandas as pd
C = Path(__file__).resolve().parent.parent / '.cache'
files = {}
for repo in ('NFL-Jim-Trivia-Data', 'nfl-jim-trivia-final'):      # the later copy wins
    for f in (C / repo / 'NFL Jim - Player Data').glob('*/*.csv'): files[f.name] = f
kinds = ('passing.csv', 'receiving_and_rushing.csv', 'rushing_and_receiving.csv')
pd.concat([pd.read_csv(f, dtype=str) for k in kinds for n, f in files.items() if n.split('__')[1] == k]).to_pickle(C / 'zb.pkl')
