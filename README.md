# Sports Event Review Pipeline

This is a small data pipeline for sports events, using Brazilian jiu-jitsu as an example. The idea is similar to video review in football, but the focus here is on the data rather than the video. If two reports disagree about a score, arrive in the wrong order, or have missing information, how can we prepare that data for someone to review?

The input is entirely synthetic. There is no technique recognition, video analysis or automatic refereeing. A flagged event just means someone might want to take a closer look.

## Running it

Use Python 3.11. From the project folder:

```bash
python -m pip install -r requirements.txt
python pipeline.py --output output
```

The default run generates three matches with a fixed random seed. You can also use an existing CSV with the same columns as `examples/sample_events.csv`:

```bash
python pipeline.py --input examples/sample_events.csv --output another-output
python -m pytest -q
ruff check .
```

Use a new or empty output directory for each run. If PyArrow isn't installed, add `--formats csv json`. Run `python pipeline.py --help` for the seed, match count and review thresholds. The generator needs at least 12 events per match.

## What happens to the data

```text
CSV or synthetic events
    -> validate fields (save invalid records separately)
    -> remove duplicate IDs and sort by match and time
    -> check for events worth reviewing
    -> summarize matches and check record counts
    -> save output
```

Each input row has a match ID, event ID, timestamp, athlete (A or B), event type, confidence, position (x/y), clock, scoreboard, points, source and sequence number. Timestamps must include a timezone and are converted to UTC. Both position fields may be missing; other required fields cannot be empty. Event IDs are global, while athlete IDs and sequence numbers are local to a match. The demo assumes sources agree on sequence numbering.

The rules look for positions outside the example mat, actions after the clock expires, missing sequences, inconsistent scores, possible duplicate scoring and conflicting reports. Low-confidence events remain visible but are excluded from trusted counts and score comparisons. None of the thresholds represents an official competition rule.

## Output files

| Dataset | Contents |
| --- | --- |
| `cleaned_events` | Valid events, sorted, with confidence flags |
| `rejected_records` | Invalid or repeated records and the reason they were rejected |
| `review_candidates` | Reasons, priority, timestamps and references to input rows |
| `match_summaries` | Counts and observed time spans for matches with retained events |
| `quality_report.json` | Record counts, missing values and processing time before export |

The first four tables can be exported as CSV, Parquet or JSON. CSV is easy to inspect, Parquet preserves column types for analysis, and JSON could be used by a review interface. `source_row` is the original one-based record number. Keep the input file if you want to trace a review. When one ID appears in two matches, both matches receive a review with references to the conflicting records; only the first valid record is retained.

## Example

The included CSV/JSON output was generated from `examples/sample_events.csv`:

- 96 input records, 87 kept and 9 rejected (including 3 duplicates).
- 78 review candidates covering 66 distinct input records.

A single event can generate several reviews. These are counts from synthetic data, not accuracy results. Parquet output is implemented, but the included example is CSV/JSON only because PyArrow was not available in the test environment.

## Limitations

This is an in-memory batch pipeline, not a live system. Scores are checked against adjacent reports from the same feed, not an authoritative scoreboard. The first valid report with a repeated ID is retained even if a later one is more accurate. Multiple reports with the same sequence number can be expensive to compare. A real system would need better feed synchronization, validated rules, and a way to handle late arrivals. No real matches have been evaluated.

Tests cover validation, duplicate handling, review rules and file output. GitHub Actions is configured to run them on Python 3.11.
