import json

import pandas as pd
import pytest

from pipeline import run_pipeline
from src.synthetic_data import generate_events


def test_deterministic():
    pd.testing.assert_frame_equal(generate_events(seed=11), generate_events(seed=11))
    assert not generate_events(seed=11).equals(generate_events(seed=12))


def test_pipeline(tmp_path):
    raw = generate_events(seed=7)
    raw.to_csv(tmp_path / 'input.csv', index=False)
    out = tmp_path / 'output'
    report = run_pipeline(out, input_csv=tmp_path / 'input.csv', formats=('csv', 'json'))
    assert report['ingested_records'] == report['valid_records'] + report['rejected_records']
    assert report['reconciled'] and report['duplicate_records'] == 3
    assert report['missing_values'] > 0
    kept = pd.read_csv(out / 'cleaned_events.csv')
    rejected = pd.read_csv(out / 'rejected_records.csv')
    assert set(kept.source_row).isdisjoint(rejected.source_row)
    assert set(kept.source_row) | set(rejected.source_row) == set(range(1, len(raw)+1))
    assert len(json.loads((out / 'review_candidates.json').read_text())) == report['review_candidates']
    assert {'conflicting_reports', 'upstream_action'} <= set(pd.read_csv(out / 'review_candidates.csv').category)
    with pytest.raises(ValueError, match='empty'):
        run_pipeline(out, formats=('csv',))


def test_empty(tmp_path):
    report = run_pipeline(tmp_path / 'empty', matches=0, formats=('csv', 'json'))
    assert report['ingested_records'] == report['valid_records'] == report['rejected_records'] == 0
    assert report['reconciled']


def test_parquet(tmp_path):
    pytest.importorskip('pyarrow')
    out = tmp_path / 'parquet'
    run_pipeline(out, formats=('csv', 'parquet', 'json'))
    parquet = pd.read_parquet(out / 'cleaned_events.parquet')
    csv = pd.read_csv(out / 'cleaned_events.csv')
    assert len(parquet) == len(csv) and parquet.event_id.tolist() == csv.event_id.tolist()
    assert str(parquet.timestamp.dtype).endswith('UTC]')


def test_all_rejected(tmp_path, event, frame):
    raw = frame({**event, 'timestamp': 'invalid'})
    raw.to_csv(tmp_path / 'bad.csv', index=False)
    report = run_pipeline(tmp_path / 'out', input_csv=tmp_path / 'bad.csv', formats=('csv', 'json'))
    assert report['valid_records'] == 0 and report['rejected_records'] == 1
    assert report['reconciled']
