import json

from src.event_detection import Rules, detect_reviews
from src.transformations import transform
from src.validation import validate


def test_review_rules(event, frame):
    second = {**event, 'event_id': 'e2', 'sequence': 2,
              'timestamp': '2026-01-01T00:00:01Z', 'event_type': 'score',
              'points': 2, 'score_a': 4, 'clock_s': -1, 'x': 1.2}
    third = {**second, 'event_id': 'e3', 'sequence': 3, 'score_a': 6,
             'timestamp': '2026-01-01T00:00:02Z'}
    valid, _ = validate(frame(event, second, third))
    clean, _, conflicts = transform(valid, .6)
    reviews = detect_reviews(clean, conflicts, Rules())
    assert {'boundary', 'expired_clock', 'scoreboard', 'possible_duplicate_score'} <= set(reviews.category)
    assert reviews.review_id.is_unique
    assert json.loads(reviews.loc[reviews.category == 'scoreboard', 'source_rows'].iloc[0]) == [1, 2]
    assert set(reviews.status) == {'pending_human_review'}


def test_gap_and_low_confidence(event, frame):
    other = {**event, 'event_id': 'e2', 'sequence': 4, 'confidence': .1,
             'timestamp': '2026-01-01T00:00:01Z', 'score_a': 99}
    valid, _ = validate(frame(event, other))
    clean, _, conflicts = transform(valid, .6)
    reviews = detect_reviews(clean, conflicts, Rules())
    assert {'sequence_gap', 'low_confidence'} <= set(reviews.category)
    assert 'scoreboard' not in set(reviews.category)


def test_conflicting_reports(event, frame):
    other = {**event, 'event_id': 'e2', 'source_id': 'feed2', 'score_a': 1}
    collision = {**event, 'event_type': 'position'}
    valid, _ = validate(frame(event, other, collision))
    clean, _, conflicts = transform(valid, .6)
    reviews = detect_reviews(clean, conflicts, Rules())
    assert {'conflicting_reports', 'conflicting_event_id'} <= set(reviews.category)
    row = reviews[reviews.category == 'conflicting_event_id'].iloc[0]
    assert json.loads(row.source_rows) == [1, 3]


def test_event_id_collision_across_matches(event, frame):
    other = {**event, 'match_id': 'M002', 'timestamp': '2026-01-02T00:00:00Z'}
    valid, _ = validate(frame(event, other))
    clean, rejected, conflicts = transform(valid, .6)
    reviews = detect_reviews(clean, conflicts, Rules())
    collision = reviews[reviews.category == 'conflicting_event_id']
    assert len(clean) == len(rejected) == 1
    assert set(collision.match_id) == {'M001', 'M002'}
    assert collision.review_id.is_unique
    for row in collision.itertuples():
        assert json.loads(row.source_rows) == [1, 2]
        assert row.start_timestamp == row.end_timestamp
    assert collision.set_index('match_id').loc['M002', 'start_timestamp'].day == 2
