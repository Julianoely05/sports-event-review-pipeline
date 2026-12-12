import json
import math
import re
from datetime import datetime, timezone

import pandas as pd

FIELDS = ['match_id', 'event_id', 'timestamp', 'athlete_id', 'event_type',
          'confidence', 'x', 'y', 'clock_s', 'score_a', 'score_b', 'points',
          'source_id', 'sequence']
ACTIONS = {'takedown', 'position', 'score'}
CATEGORIES = ACTIONS | {'movement', 'start', 'end'}
CLEAN_FIELDS = FIELDS + ['source_row', 'low_confidence']
REJECT_FIELDS = ['source_row', 'event_id', 'match_id', 'reason', 'raw_record']


def missing(value):
    return pd.isna(value) or str(value).strip() == ''


def number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('non-finite number')
    return result


def integer(value):
    result = number(value)
    if not result.is_integer():
        raise ValueError('expected integer')
    return int(result)


def timestamp(value):
    # require an explicit timezone; local time is ambiguous
    parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('timezone required')
    parsed = parsed.astimezone(timezone.utc)
    if not 1900 <= parsed.year <= 2100:
        raise ValueError('timestamp outside supported range')
    return parsed


def normalize(row):
    result = {}
    errors = []
    for field in FIELDS:
        value = row[field]
        if missing(value):
            if field in ('x', 'y'):
                result[field] = None
            else:
                errors.append(f'missing:{field}')
            continue
        try:
            if field == 'timestamp':
                result[field] = timestamp(value)
            elif field in ('confidence', 'x', 'y', 'clock_s'):
                result[field] = number(value)
            elif field in ('score_a', 'score_b', 'points', 'sequence'):
                result[field] = integer(value)
            else:
                result[field] = str(value).strip()
        except (ValueError, TypeError, OverflowError):
            errors.append(f'invalid:{field}')
    if errors:
        return None, errors
    if not 0 <= result['confidence'] <= 1:
        errors.append('confidence_out_of_range')
    if result['event_type'] not in CATEGORIES:
        errors.append('unknown_event_type')
    if not re.fullmatch(r'[A-Za-z0-9_-]+', result['match_id']):
        errors.append('invalid_match_id')
    if result['athlete_id'] not in ('A', 'B'):
        errors.append('unknown_athlete')
    if (result['x'] is None) != (result['y'] is None):
        errors.append('incomplete_position')
    for axis in ('x', 'y'):
        if result[axis] is not None and abs(result[axis]) > 10:
            errors.append('impossible_position')
    if min(result['score_a'], result['score_b'], result['points']) < 0:
        errors.append('negative_score')
    if max(result['score_a'], result['score_b'], result['points']) > 10000:
        errors.append('impossible_score')
    if not 1 <= result['sequence'] <= 1_000_000_000:
        errors.append('invalid_sequence')
    if result['clock_s'] > 600 or result['clock_s'] < -60:
        errors.append('impossible_clock')
    if result['event_type'] == 'score' and result['points'] <= 0:
        errors.append('missing_score_delta')
    if result['event_type'] != 'score' and result['points'] != 0:
        errors.append('unexpected_score_delta')
    return (None, errors) if errors else (result, [])


def reject(row, source_row, reason):
    raw = {k: None if missing(v) else str(v) for k, v in row.items()}
    return {'source_row': source_row, 'event_id': raw.get('event_id'),
            'match_id': raw.get('match_id'), 'reason': reason,
            'raw_record': json.dumps(raw, sort_keys=True)}


def validate(raw):
    absent = set(FIELDS) - set(raw.columns)
    if absent:
        raise ValueError(f'missing columns: {sorted(absent)}')
    valid, rejected = [], []
    for source_row, row in enumerate(raw.to_dict('records'), 1):
        record, errors = normalize(row)
        if errors:
            rejected.append(reject(row, source_row, ';'.join(errors)))
        else:
            record['source_row'] = source_row
            record['_raw_record'] = reject(row, source_row, '')['raw_record']
            valid.append(record)
    return valid, rejected
