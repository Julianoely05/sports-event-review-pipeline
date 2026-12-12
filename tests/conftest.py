import pandas as pd
import pytest

from src.validation import FIELDS


@pytest.fixture
def event():
    return dict(match_id='M001', event_id='e1', timestamp='2026-01-01T00:00:00Z',
                athlete_id='A', event_type='movement', confidence=.9, x=0., y=0.,
                clock_s=300, score_a=0, score_b=0, points=0, source_id='feed1', sequence=1)


@pytest.fixture
def frame():
    return lambda *rows: pd.DataFrame(rows, columns=FIELDS)
