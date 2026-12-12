import pandas as pd

from src.synthetic_data import generate_events


def ingest(input_csv=None, matches=3, events_per_match=30, seed=7):
    if input_csv is not None:
        # Read IDs as strings so leading zeroes survive ingestion.
        return pd.read_csv(input_csv, dtype=str, keep_default_na=False)
    return generate_events(matches, events_per_match, seed)
