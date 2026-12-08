"""Reproducible coverage diagnostics, not market or pricing qualification."""
import importlib.metadata
import json
import platform
import subprocess
from pathlib import Path

import pandas as pd

from .storage import digest
from .validation import SCHEMAS, validate, validate_relations


def environment():
    packages = {}
    for name in ('pandas', 'numpy', 'pyarrow', 'PyYAML', 'pytest', 'scipy', 'statsmodels', 'matplotlib'):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = 'not installed'
    return {'python': platform.python_version(), 'packages': packages}


def code_hash():
    root = Path(__file__).resolve().parents[3]
    files = (sorted((root / 'src').rglob('*.py')) + sorted((root / 'scripts').rglob('*.py'))
             + [root / 'PLAN.md', root / 'pyproject.toml'])
    return digest(b''.join(str(p.relative_to(root)).encode() + p.read_bytes() for p in files))


def run_audit(config, config_bytes, root, out):
    out.mkdir(parents=True, exist_ok=False)
    records, frames, errors = [], {}, []
    for path in sorted((root / 'registry').glob('*.json')):
        record = json.loads(path.read_text())
        table = record['table']
        raw = root / 'raw' / (record['sha256'] + record['suffix'])
        if digest(raw.read_bytes()) != record['sha256']:
            raise ValueError('Raw file checksum mismatch')
        df = pd.read_csv(raw) if raw.suffix == '.csv' else pd.read_parquet(raw)
        df['_input_sha256'] = record['sha256']
        df['_input_row'] = range(1, len(df)+1)
        if 'source' in df and not df.source.eq(record['provenance']['source']).all():
            errors.append(f'{table}: source differs from provenance')
            df['_source_mismatch'] = True
        frames.setdefault(table, []).append(df)
        records.append(record)
    tables = {}
    for table, columns in SCHEMAS.items():
        df = pd.concat(frames[table], ignore_index=True) if table in frames else pd.DataFrame(columns=columns.split())
        missing = set(columns.split()) - set(df.columns)
        if missing:
            errors.append(f'{table}: missing columns {sorted(missing)}')
            for column in missing:
                df[column] = None
        try:
            tables[table] = validate(table, df, config['max_relative_spread'])
            if '_source_mismatch' in tables[table]:
                mismatch = tables[table]._source_mismatch.fillna(False).astype(bool)
                tables[table].loc[mismatch, 'quality_reasons'] += ';source_provenance_mismatch'
        except ValueError as exc:
            errors.append(str(exc))
            df['quality_reasons'] = str(exc)
            df.to_csv(out / f'{table}_rejected.csv', index=False)
            tables[table] = validate(table, pd.DataFrame(columns=columns.split()))
    contracts = tables['contracts'].query("quality_reasons == ''")
    sessions = tables['sessions'].query("quality_reasons == ''")
    summary = []
    valid = {}
    coverage = []
    for table, df in tables.items():
        df = validate_relations(table, df, contracts, sessions)
        rejected = df[df.quality_reasons != '']
        good = df[df.quality_reasons == ''].copy()
        rejected.to_csv(out / f'{table}_rejected.csv', index=False)
        good.to_parquet(out / f'{table}_accepted.parquet', index=False)
        valid[table] = good
        summary.append({'table': table, 'rows': len(df), 'accepted': len(good), 'rejected': len(rejected)})
        if 'instrument_id' in good and table != 'contracts':
            # Relations already guarantee one valid effective interval per observation.
            for instrument, group in good.groupby('instrument_id'):
                metadata = contracts[contracts.instrument_id == instrument].iloc[0]
                timecol = 'bar_end' if table.endswith('bars') else 'ts'
                coverage.append({'table': table, 'instrument_id': instrument, 'underlying': metadata.underlying,
                                 'expiry_ts': str(metadata.expiry_ts), 'strike': metadata.strike, 'type': metadata.type,
                                 'first_ts': str(group[timecol].min()), 'last_ts': str(group[timecol].max()),
                                 'rows': len(group), 'source': ','.join(sorted(group.source.unique()))})
    pd.DataFrame(summary).to_csv(out / 'quality.csv', index=False)
    pd.DataFrame(coverage, columns=['table', 'instrument_id', 'underlying', 'expiry_ts', 'strike', 'type',
                                  'first_ts', 'last_ts', 'rows', 'source']).to_csv(out / 'coverage.csv', index=False)
    # Each contract is audited over each explicit session in its dated lifetime.
    # This deliberately exposes missing listed contracts, rather than looking only at observed ones.
    missingness = []
    for _, session in sessions.iterrows():
        grid = pd.date_range(session.open_ts + pd.Timedelta(minutes=config['snapshot_minutes']),
                             session.close_ts, freq=f"{config['snapshot_minutes']}min")
        for _, contract in contracts.iterrows():
            if not (contract.listed_ts <= session.open_ts < contract.expiry_ts
                    and contract.effective_from <= session.open_ts < contract.effective_to):
                continue
            prefix = 'future' if contract.type == 'FUT' else 'option'
            for tier in ['quotes', 'bars']:
                table = f'{prefix}_{tier}'
                rows = valid[table]
                rows = rows[rows.instrument_id == contract.instrument_id]
                tcol = 'ts' if tier == 'quotes' else 'bar_end'
                rows = rows[(rows[tcol] >= session.open_ts) & (rows[tcol] <= session.close_ts)]
                fresh = stale = absent = 0
                for t in grid:
                    known = rows[(rows.available_ts <= t) & (rows[tcol] <= t)]
                    if known.empty:
                        absent += 1
                    elif (t-known[tcol].max()).total_seconds() > config['max_quote_age_seconds']:
                        stale += 1
                    else:
                        fresh += 1
                missingness.append({'session_date': session.session_date, 'underlying': contract.underlying,
                                    'instrument_id': contract.instrument_id, 'table': table, 'expected': len(grid),
                                    'fresh': fresh, 'stale': stale, 'absent': absent})
    pd.DataFrame(missingness, columns=['session_date', 'underlying', 'instrument_id', 'table', 'expected',
                                     'fresh', 'stale', 'absent']).to_csv(out / 'missingness.csv', index=False)
    index_summary = []
    for index in ('NIFTY', 'BANKNIFTY'):
        items = [r for r in coverage if r['underlying'] == index]
        index_summary.append({'underlying': index, 'option_quote_rows': sum(r['rows'] for r in items if r['table'] == 'option_quotes'),
                              'option_bar_rows': sum(r['rows'] for r in items if r['table'] == 'option_bars'),
                              'future_rows': sum(r['rows'] for r in items if r['table'].startswith('future')),
                              'expiry_count': len({r['expiry_ts'] for r in items if r['table'].startswith('option')})})
    pd.DataFrame(index_summary).to_csv(out/'index_coverage.csv', index=False)
    missing_tables = [t for t, df in valid.items() if df.empty]
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    except subprocess.CalledProcessError:
        revision = 'unavailable'
    manifest = {'status': 'BLOCKED' if sessions.empty or contracts.empty or any(r['option_quote_rows'] + r['option_bar_rows'] == 0 for r in index_summary) else 'REVIEW_REQUIRED',
                'market_claims_allowed': False, 'pricing_qualification': 'not implemented (Stage 2)',
                'inputs': records, 'config_sha256': digest(config_bytes), 'code_sha256': code_hash(),
                'git_revision': revision, 'environment': environment(), 'seed': config['seed'],
                'errors': errors, 'missing_tables': missing_tables, 'quality': summary,
                'calendar_sessions': len(sessions),
                'pilot': 'NOT QUALIFIED: common expiry, moneyness, forward and full-session review still required'}
    manifest['outputs'] = {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest
