import pandas as pd

from src.validation import CLEAN_FIELDS, FIELDS, reject


def transform(valid, min_confidence):
    seen = {}
    kept, rejected, conflicts = [], [], []
    for row in valid:
        event_id = row['event_id']
        if event_id in seen:
            first = seen[event_id]
            same = all(first[k] == row[k] for k in FIELDS)
            reason = 'duplicate_event_id' if same else 'conflicting_event_id'
            item = reject(row, row['source_row'], reason)
            item['raw_record'] = row['_raw_record']
            rejected.append(item)
            if not same:
                conflicts.append((first, row))
            continue
        seen[event_id] = row
        kept.append({**row, 'low_confidence': row['confidence'] < min_confidence})
    frame = pd.DataFrame(kept, columns=CLEAN_FIELDS)
    for col in ('match_id', 'event_id', 'athlete_id', 'event_type', 'source_id'):
        frame[col] = frame[col].astype('string')
    frame['timestamp'] = pd.to_datetime(frame['timestamp'], utc=True)
    for col in ('confidence', 'x', 'y', 'clock_s'):
        frame[col] = frame[col].astype('float64')
    for col in ('score_a', 'score_b', 'points', 'sequence', 'source_row'):
        frame[col] = frame[col].astype('int64')
    frame['low_confidence'] = frame['low_confidence'].astype(bool)
    frame = frame.sort_values(['match_id', 'timestamp', 'source_row']).reset_index(drop=True)
    return frame, rejected, conflicts


def summarize(events, reviews):
    columns = ['match_id', 'events', 'trusted_events', 'low_confidence_events',
               'duration_s', 'review_candidates', 'score_reports', 'takedown_reports',
               'position_reports']
    rows = []
    review_counts = reviews['match_id'].value_counts()
    for match, group in events.groupby('match_id'):
        trusted = group[~group['low_confidence']]
        counts = trusted['event_type'].value_counts()
        rows.append(dict(match_id=match, events=len(group), trusted_events=len(trusted),
                         low_confidence_events=len(group)-len(trusted),
                         duration_s=(group.timestamp.max()-group.timestamp.min()).total_seconds(),
                         review_candidates=int(review_counts.get(match, 0)),
                         score_reports=int(counts.get('score', 0)),
                         takedown_reports=int(counts.get('takedown', 0)),
                         position_reports=int(counts.get('position', 0))))
    summary = pd.DataFrame(rows, columns=columns)
    types = {col: 'int64' for col in columns if col not in ('match_id', 'duration_s')}
    types.update(match_id='string', duration_s='float64')
    return summary.astype(types)
