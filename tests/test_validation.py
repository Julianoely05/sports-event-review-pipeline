import pytest

from src.validation import validate


def test_valid(event, frame):
    valid, rejected = validate(frame(event))
    assert len(valid) == 1 and not rejected
    assert valid[0]['timestamp'].utcoffset().total_seconds() == 0


@pytest.mark.parametrize('field,value,reason', [
    ('timestamp', 'bad', 'invalid:timestamp'), ('confidence', 1.1, 'confidence_out_of_range'),
    ('confidence', None, 'missing:confidence'), ('event_type', 'unknown', 'unknown_event_type'),
    ('score_a', -1, 'negative_score'), ('athlete_id', 'C', 'unknown_athlete'),
    ('x', 20, 'impossible_position'), ('x', None, 'incomplete_position'),
    ('sequence', 1.5, 'invalid:sequence'), ('timestamp', '2026-01-01T00:00:00', 'invalid:timestamp'),
])
def test_invalid(event, frame, field, value, reason):
    valid, rejected = validate(frame({**event, field: value}))
    assert not valid and reason in rejected[0]['reason']
    assert rejected[0]['source_row'] == 1


def test_optional_position(event, frame):
    valid, rejected = validate(frame({**event, 'x': None, 'y': None}))
    assert not rejected and valid[0]['x'] is None


def test_missing_schema(event, frame):
    with pytest.raises(ValueError, match='missing columns'):
        validate(frame(event).drop(columns='match_id'))
