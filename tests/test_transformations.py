from src.transformations import transform
from src.validation import validate


def test_sort_duplicate_confidence(event, frame):
    later = {**event, 'event_id': 'e2', 'sequence': 2,
             'timestamp': '2026-01-01T01:00:01+01:00', 'confidence': .2}
    valid, _ = validate(frame(later, event, event))
    clean, rejected, conflicts = transform(valid, .6)
    assert clean.event_id.tolist() == ['e1', 'e2']
    assert clean.low_confidence.tolist() == [False, True]
    assert rejected[0]['reason'] == 'duplicate_event_id'
    assert not conflicts


def test_conflicting_id(event, frame):
    valid, _ = validate(frame(event, {**event, 'x': .5}))
    clean, rejected, conflicts = transform(valid, .6)
    assert len(clean) == 1 and len(conflicts) == 1
    assert rejected[0]['reason'] == 'conflicting_event_id'
