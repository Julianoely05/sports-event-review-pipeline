from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from src.validation import FIELDS


def generate_events(matches=3, events_per_match=30, seed=7):
    if matches < 0 or events_per_match < 12:
        raise ValueError('matches must be nonnegative; need at least 12 events per match')
    rng = np.random.default_rng(seed)
    rows = []
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for m in range(matches):
        match = f'M{m + 1:03}'
        score = {'A': 0, 'B': 0}
        for i in range(events_per_match):
            athlete = 'A' if i % 2 == 0 else 'B'
            kind = str(rng.choice(['movement', 'takedown', 'position']))
            points = 0
            if i in (3, 4, 9):
                kind, points = 'score', 2
                if i == 4:
                    athlete = 'B'  # same athlete as previous score
                score[athlete] += points
            elif i == 0:
                kind = 'start'
            elif i == events_per_match - 1:
                kind = 'end'
            elapsed = i * 2
            row = dict(match_id=match, event_id=f'{match}-{i + 1}',
                       timestamp=(base + timedelta(minutes=15*m, seconds=elapsed)).isoformat(),
                       athlete_id=athlete, event_type=kind,
                       confidence=round(float(rng.uniform(.75, .99)), 3),
                       x=round(float(rng.uniform(-.8, .8)), 3),
                       y=round(float(rng.uniform(-.8, .8)), 3),
                       clock_s=max(0, 300-elapsed), score_a=score['A'],
                       score_b=score['B'], points=points, source_id='feed1', sequence=i+1)
            if i == 2:
                row['x'] = 1.15
            if i == 5:
                row.update(event_type='takedown', confidence=.25)
            if i == 6:
                row['timestamp'] = 'not-a-date'
            if i == 7:
                row.update(x=None, y=None)
            if i == 8:
                row['score_a'] += 5
            if i == 10:
                row.update(event_type='position', clock_s=-1)
            if i == 11 and i != events_per_match - 1:
                continue  # simulate a dropped sequence
            rows.append(row)
            if i == 3:
                rows.append(row.copy())
            if i == 8:
                other = row.copy()
                other.update(event_id=f'{match}-other', source_id='feed2', score_a=0)
                rows.append(other)
            if i == 1:
                bad = row.copy()
                bad.update(event_id=f'{match}-missing', confidence=None)
                rows.append(bad)
    if rows:
        rows = [rows[i] for i in rng.permutation(len(rows))]
    return pd.DataFrame(rows, columns=FIELDS)
