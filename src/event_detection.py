import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass

import pandas as pd

from src.validation import ACTIONS

REVIEW_FIELDS = ['review_id', 'match_id', 'start_timestamp', 'end_timestamp',
                 'category', 'reason', 'priority', 'min_confidence', 'source_rows',
                 'event_ids', 'status']


@dataclass(frozen=True)
class Rules:
    min_confidence: float = .6
    boundary: float = 1.0
    duplicate_window_s: float = 3.0

    def __post_init__(self):
        if not (0 <= self.min_confidence <= 1 and math.isfinite(self.boundary)
                and self.boundary > 0 and math.isfinite(self.duplicate_window_s)
                and self.duplicate_window_s >= 0):
            raise ValueError('invalid review thresholds')


def detect_reviews(events, conflicts, rules):
    reviews = []

    def flag(category, reason, priority, *records, match_id=None):
        refs = sorted({int(r['source_row']) for r in records})
        match = match_id or records[0]['match_id']
        times = [r['timestamp'] for r in records if r['match_id'] == match]
        key = json.dumps([category, match, refs])
        reviews.append(dict(review_id=hashlib.sha256(key.encode()).hexdigest()[:20],
                            match_id=match, start_timestamp=min(times), end_timestamp=max(times),
                            category=category, reason=reason, priority=priority,
                            min_confidence=min(r['confidence'] for r in records),
                            source_rows=json.dumps(refs),
                            event_ids=json.dumps(sorted({r['event_id'] for r in records})),
                            status='pending_human_review'))

    for first, other in conflicts:
        if first['match_id'] == other['match_id']:
            flag('conflicting_event_id', 'same ID has different payloads', 'high', first, other)
        else:
            # A global event ID cannot belong to two matches. Review both matches.
            for match_id in (first['match_id'], other['match_id']):
                flag('conflicting_event_id', 'same ID reported in two matches',
                     'high', first, other, match_id=match_id)

    for _, match in events.groupby('match_id', sort=False):
        previous = {}
        by_sequence = defaultdict(list)
        last_score = {}
        for row in match.to_dict('records'):
            kind = row['event_type']
            source = row['source_id']
            if row['low_confidence']:
                flag('low_confidence', 'report below confidence threshold', 'medium', row)
            if pd.isna(row['x']) or pd.isna(row['y']):
                flag('missing_position', 'position not available', 'low', row)
            elif max(abs(row['x']), abs(row['y'])) > rules.boundary:
                flag('boundary', 'reported position outside illustrative boundary', 'medium', row)
            if row['clock_s'] <= 0 and kind in ACTIONS:
                flag('expired_clock', 'action reported at or after clock expiration', 'high', row)
            if kind in ('takedown', 'position'):
                flag('upstream_action', 'upstream label requires human confirmation', 'low', row)
            for other in by_sequence[row['sequence']]:
                # sequence numbers are comparable across feeds in this demo
                fields = ('athlete_id', 'event_type', 'score_a', 'score_b', 'points')
                if any(row[k] != other[k] for k in fields):
                    flag('conflicting_reports', 'same sequence has inconsistent reports', 'high', other, row)
            by_sequence[row['sequence']].append(row)
            prev = previous.get(source)
            if prev is not None:
                step = row['sequence'] - prev['sequence']
                if step > 1:
                    flag('sequence_gap', f'{step-1} sequence numbers missing', 'medium', prev, row)
                elif step <= 0:
                    flag('sequence_order', 'sequence did not advance in event time', 'medium', prev, row)
                elif not (row['low_confidence'] or prev['low_confidence']):
                    expected = [prev['score_a'], prev['score_b']]
                    if kind == 'score':
                        expected[0 if row['athlete_id'] == 'A' else 1] += row['points']
                    if expected != [row['score_a'], row['score_b']]:
                        flag('scoreboard', 'score change differs from reported points', 'high', prev, row)
            elif row['sequence'] > 1 and source == 'feed1':
                flag('sequence_gap', 'first primary-feed sequence is not 1', 'medium', row)
            previous[source] = row
            if kind == 'score' and not row['low_confidence']:
                key = (source, row['athlete_id'], row['points'])
                earlier = last_score.get(key)
                if earlier and (row['timestamp']-earlier['timestamp']).total_seconds() <= rules.duplicate_window_s:
                    flag('possible_duplicate_score', 'similar score reports close in time', 'medium', earlier, row)
                last_score[key] = row
    result = pd.DataFrame(reviews, columns=REVIEW_FIELDS).drop_duplicates('review_id')
    for col in ('start_timestamp', 'end_timestamp'):
        result[col] = pd.to_datetime(result[col], utc=True)
    result['min_confidence'] = result['min_confidence'].astype('float64')
    for col in set(REVIEW_FIELDS) - {'start_timestamp', 'end_timestamp', 'min_confidence'}:
        result[col] = result[col].astype('string')
    return result.reset_index(drop=True)
