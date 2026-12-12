import json
from collections import Counter


def quality_report(raw, events, rejected, reviews, elapsed):
    reasons = Counter(rejected['reason'])
    duplicates = reasons['duplicate_event_id'] + reasons['conflicting_event_id']
    reconciled = len(raw) == len(events) + len(rejected)
    ids_unique = events.event_id.is_unique
    partition = set(events.source_row) | set(rejected.source_row)
    disjoint = set(events.source_row).isdisjoint(rejected.source_row)
    if not reconciled or not ids_unique or not disjoint or partition != set(range(1, len(raw)+1)):
        raise RuntimeError('record reconciliation failed')
    missing = raw.isna() | raw.apply(lambda col: col.map(
        lambda value: isinstance(value, str) and not value.strip()))
    flagged_rows = {row for refs in reviews.source_rows for row in json.loads(refs)}
    return dict(ingested_records=len(raw), valid_records=len(events),
                rejected_records=len(rejected), duplicate_records=duplicates,
                exact_duplicates=reasons['duplicate_event_id'],
                conflicting_ids=reasons['conflicting_event_id'],
                review_candidates=len(reviews),
                flagged_events=len(flagged_rows), missing_values=int(missing.sum().sum()),
                low_confidence_records=int(events.low_confidence.sum()),
                processing_seconds=round(elapsed, 6), reconciled=reconciled,
                rejection_reasons=dict(reasons))
