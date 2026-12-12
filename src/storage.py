import json
from pathlib import Path


def write_outputs(tables, report, output, formats=('csv', 'parquet', 'json')):
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('output directory must be empty (avoid stale or mixed runs)')
    if 'parquet' in formats:
        try:
            import pyarrow  # noqa: F401
        except ImportError as exc:
            raise RuntimeError('Parquet needs pyarrow; install requirements or select CSV/JSON') from exc
    output.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        if 'csv' in formats:
            table.to_csv(output / f'{name}.csv', index=False)
        if 'parquet' in formats:
            table.to_parquet(output / f'{name}.parquet', engine='pyarrow', index=False)
        if 'json' in formats:
            table.to_json(output / f'{name}.json', orient='records', date_format='iso', date_unit='ns', double_precision=15)
    (output / 'quality_report.json').write_text(json.dumps(report, indent=2) + '\n')
