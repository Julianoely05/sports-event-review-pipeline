import argparse
import logging
from time import perf_counter

import pandas as pd

from src.event_detection import Rules, detect_reviews
from src.ingestion import ingest
from src.quality_report import quality_report
from src.storage import write_outputs
from src.transformations import summarize, transform
from src.validation import REJECT_FIELDS, validate


def run_pipeline(output, input_csv=None, matches=3, events_per_match=30, seed=7,
                 rules=None, formats=('csv', 'parquet', 'json')):
    rules = rules or Rules()
    start = perf_counter()
    raw = ingest(input_csv, matches, events_per_match, seed)
    valid, rejected = validate(raw)
    events, duplicates, conflicts = transform(valid, rules.min_confidence)
    rejected = pd.DataFrame(rejected + duplicates, columns=REJECT_FIELDS)
    rejected['source_row'] = rejected['source_row'].astype('int64')
    for col in REJECT_FIELDS[1:]:
        rejected[col] = rejected[col].astype('string')
    reviews = detect_reviews(events, conflicts, rules)
    summaries = summarize(events, reviews)
    report = quality_report(raw, events, rejected, reviews, perf_counter()-start)
    tables = dict(cleaned_events=events, review_candidates=reviews,
                  rejected_records=rejected, match_summaries=summaries)
    write_outputs(tables, report, output, formats)
    logging.info('ingested %s, kept %s, rejected %s, reviews %s',
                 len(raw), len(events), len(rejected), len(reviews))
    return report


def main():
    parser = argparse.ArgumentParser(description='Sports event review pipeline')
    parser.add_argument('--input', help='CSV file; omit for synthetic input')
    parser.add_argument('--output', default='output')
    parser.add_argument('--matches', type=int, default=3)
    parser.add_argument('--events-per-match', type=int, default=30)
    parser.add_argument('--seed', type=int, default=7)
    parser.add_argument('--min-confidence', type=float, default=.6)
    parser.add_argument('--boundary', type=float, default=1.)
    parser.add_argument('--duplicate-window', type=float, default=3.)
    parser.add_argument('--formats', nargs='+', choices=['csv', 'parquet', 'json'],
                        default=['csv', 'parquet', 'json'])
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    try:
        rules = Rules(args.min_confidence, args.boundary, args.duplicate_window)
        run_pipeline(args.output, args.input, args.matches, args.events_per_match,
                     args.seed, rules, args.formats)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f'pipeline failed: {exc}\n')


if __name__ == '__main__':
    main()
