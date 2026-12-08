"""Read-only inventory. Writes only to the caller-selected output directory."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import pandas as pd
import pyarrow.parquet as pq

p = argparse.ArgumentParser()
p.add_argument('--data', type=Path, required=True)
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=False)
records = []
for path in sorted(a.data.rglob('*')):
    if path.suffix not in ('.csv', '.parquet', '.duckdb', '.zip'):
        continue
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            sha.update(block)
    item = {'path': str(path.relative_to(a.data)), 'sha256': sha.hexdigest()}
    if path.suffix == '.parquet':
        f = pq.ParquetFile(path)
        item.update(rows=f.metadata.num_rows, columns=f.schema_arrow.names)
        df = pd.read_parquet(path)
        if 'date' in df:
            item.update(first_date=str(df.date.min()), last_date=str(df.date.max()))
        if 'symbol' in df:
            item['symbols'] = int(df.symbol.nunique())
    elif path.suffix == '.csv':
        item['columns'] = pd.read_csv(path, nrows=0).columns.tolist()
    elif path.suffix == '.zip':
        with zipfile.ZipFile(path) as z:
            item['members'] = z.namelist()
            # Verify archive CRC and inspect every CSV header, no extraction.
            item['bad_crc_member'] = z.testzip()
            item['headers'] = {n: pd.read_csv(z.open(n), nrows=0).columns.tolist()
                               for n in z.namelist() if n.lower().endswith('.csv')}
            item['modern_derivatives_check'] = {}
            for name, columns in item['headers'].items():
                if 'OptnTp' in columns:
                    df = pd.read_csv(z.open(name), usecols=['OptnTp', 'XpryDt', 'Sgmt', 'FinInstrmTp'])
                    item['modern_derivatives_check'][name] = {
                        'populated_option_type_rows': int(df.OptnTp.notna().sum()),
                        'populated_expiry_rows': int(df.XpryDt.notna().sum()),
                        'segments': {str(k): int(v) for k,v in df.Sgmt.value_counts().items()},
                        'instrument_types': {str(k): int(v) for k,v in df.FinInstrmTp.value_counts().items()}}
    else:
        item['inspection'] = 'Schema separately inspected read-only with sibling environment DuckDB'
    records.append(item)
(a.out/'inventory.json').write_text(json.dumps(records, indent=2, sort_keys=True))
print(json.dumps({'files':len(records), 'parquet_files':sum('rows' in x for x in records),
                  'archives':sum('members' in x for x in records),
                  'archive_crc_failures':sum(x.get('bad_crc_member') is not None for x in records)}, indent=2))
