"""Inspect unverified public candle files without promoting them to canonical data."""
import json
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

from .audit import code_hash, environment
from .storage import digest

KEY = ['timestamp', 'symbol', 'expiry', 'strike', 'option_type']


def flag_sample(frame, options=True):
    """Return independent flags; never deduplicate, repair or fill observations."""
    df = frame.copy()
    required = ['timestamp', 'symbol', 'trading_day', 'open', 'high', 'low', 'close', 'volume']
    if options:
        required += ['expiry', 'strike', 'option_type', 'open_interest']
    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(f'Missing sample columns: {sorted(missing)}')
    # Require the source to carry timezone information; never assume naive time is IST.
    if not isinstance(df.timestamp.dtype, pd.DatetimeTZDtype):
        raise ValueError('Sample timestamp must be timezone-aware')
    df['timestamp'] = df.timestamp.dt.tz_convert('UTC')
    flags = pd.DataFrame(index=df.index)
    numeric = ['open', 'high', 'low', 'close', 'volume'] + (['strike', 'open_interest'] if options else [])
    numbers = df[numeric].apply(pd.to_numeric, errors='coerce')
    flags['nonfinite_numeric'] = ~np.isfinite(numbers).all(axis=1)
    flags['negative_numeric'] = (numbers < 0).any(axis=1)
    flags['invalid_ohlc'] = (numbers.high < numbers[['open', 'close', 'low']].max(axis=1)) | (numbers.low > numbers[['open', 'close', 'high']].min(axis=1))
    local = df.timestamp.dt.tz_convert('Asia/Kolkata')
    flags['invalid_timestamp_or_date'] = df.timestamp.isna() | local.dt.strftime('%Y-%m-%d').ne(df.trading_day)
    flags['not_minute_aligned'] = (local.dt.second != 0) | (local.dt.microsecond != 0) | (local.dt.nanosecond != 0)
    flags['unsupported_symbol'] = ~df.symbol.isin(['NIFTY', 'BANKNIFTY'])
    if options:
        flags['invalid_option_type'] = ~df.option_type.isin(['CE', 'PE'])
        flags['nonpositive_strike'] = numbers.strike <= 0
        expiry = pd.to_datetime(df.expiry, format='%Y-%m-%d', errors='coerce')
        flags['invalid_expiry_or_post_expiry_day'] = expiry.isna() | (local.dt.tz_localize(None).dt.normalize() > expiry)
    key = KEY if options else ['timestamp', 'symbol']
    flags['duplicate_key'] = df.duplicated(key, keep=False)
    # Diagnostic only: bar start/end convention is not independently verified.
    # These are clock screens, NOT an inferred exchange calendar.
    minutes = local.dt.hour * 60 + local.dt.minute
    flags['outside_provisional_0915_1530_start_grid'] = (minutes < 555) | (minutes >= 930)
    reasons = pd.Series('', index=df.index, dtype=object)
    for name in flags:
        reasons.loc[flags[name]] += name + ';'
    df['sample_quality_reasons'] = reasons.str.rstrip(';')
    return df, flags


def official_comparison(option_frames, directory):
    results = []
    raw = pd.concat(option_frames, ignore_index=True)
    for path in sorted(directory.glob('*.zip')):
        with zipfile.ZipFile(path) as archive:
            if archive.testzip():
                raise ValueError('Official daily archive CRC failure')
            names = [n for n in archive.namelist() if n.endswith('.csv')]
            if len(names) != 1:
                raise ValueError('Expected one NSE daily CSV')
            official = pd.read_csv(archive.open(names[0]))
        official = official[(official.INSTRUMENT == 'OPTIDX') & official.SYMBOL.isin(['NIFTY', 'BANKNIFTY'])].copy()
        official['expiry'] = pd.to_datetime(official.EXPIRY_DT, format='%d-%b-%Y').dt.strftime('%Y-%m-%d')
        official['trading_day'] = pd.to_datetime(official.TIMESTAMP, format='%d-%b-%Y').dt.strftime('%Y-%m-%d')
        official = official.rename(columns={'SYMBOL': 'symbol', 'STRIKE_PR': 'strike', 'OPTION_TYP': 'option_type',
                                             'HIGH': 'official_high', 'LOW': 'official_low', 'CONTRACTS': 'official_contracts'})
        groupkey = ['trading_day', 'symbol', 'expiry', 'strike', 'option_type']
        day = raw[raw.trading_day.isin(official.trading_day.unique())]
        daily = day.groupby(groupkey, as_index=False).agg(raw_high=('high', 'max'), raw_low=('low', 'min'),
                                                         raw_volume_sum=('volume', 'sum'), raw_rows=('timestamp', 'size'))
        compare = daily.merge(official[groupkey + ['official_high', 'official_low', 'official_contracts']], on=groupkey, how='left', validate='one_to_one', indicator=True)
        compare['official_exact_contract_found'] = compare._merge == 'both'
        compare['outside_official_daily_range'] = compare.official_exact_contract_found & ((compare.raw_high > compare.official_high + 1e-8) | (compare.raw_low < compare.official_low - 1e-8))
        compare['official_archive'] = path.name
        # No expiry remapping or volume-unit conversion is inferred here.
        results.append(compare.drop(columns='_merge'))
    columns = ['trading_day', 'symbol', 'expiry', 'strike', 'option_type', 'raw_high', 'raw_low',
               'raw_volume_sum', 'raw_rows', 'official_high', 'official_low', 'official_contracts',
               'official_exact_contract_found', 'outside_official_daily_range', 'official_archive']
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame(columns=columns)


def audit_public_sample(root: Path, specification: Path, official_dir: Path, out: Path):
    spec_bytes = specification.read_bytes()
    spec = json.loads(spec_bytes)
    out.mkdir(parents=True, exist_ok=False)
    files, daily, coverage, option_frames, inputs = [], [], [], [], {}
    for entry in spec['files']:
        path = root / entry['path']
        sha = digest(path.read_bytes())
        if sha != entry['sha256']:
            raise ValueError(f'Checksum mismatch: {entry["path"]}')
        inputs[entry['path']] = sha
        original = pd.read_parquet(path)
        options = entry['path'].startswith('options/')
        df, flags = flag_sample(original, options)
        name = entry['path'].replace('/', '_').replace('.parquet', '')
        bad = flags.any(axis=1)
        # Store flagged ORIGINAL rows, original time representation and stable row numbers.
        rejected = original.loc[bad].copy()
        rejected.insert(0, 'source_row', rejected.index + 1)
        rejected['sample_quality_reasons'] = df.loc[bad, 'sample_quality_reasons']
        rejected.to_parquet(out / f'{name}_flagged.parquet', index=False)
        key = KEY if options else ['timestamp', 'symbol']
        files.append({'path': entry['path'], 'rows': len(df), 'first_ts': str(df.timestamp.min()),
                      'last_ts': str(df.timestamp.max()), 'observed_days': df.trading_day.nunique(),
                      'flagged_rows': int(bad.sum()), 'duplicate_excess': int(df.duplicated(key).sum()),
                      'exact_duplicate_excess': int(original.duplicated().sum()),
                      **{column: int(flags[column].sum()) for column in flags}})
        for day, group in df.groupby('trading_day'):
            candidate = group[group.sample_quality_reasons == '']
            row = {'path': entry['path'], 'symbol': group.symbol.iloc[0], 'trading_day': day,
                   'rows': len(group), 'distinct_observed_minutes': group.timestamp.nunique(),
                   'unflagged_rows': len(candidate), 'unflagged_minutes': candidate.timestamp.nunique(),
                   'first_ts': str(group.timestamp.min()), 'last_ts': str(group.timestamp.max()),
                   'exact_ce_pe_pair_minutes': 0}
            if options:
                pair = candidate.groupby(['timestamp', 'strike']).option_type.nunique()
                row['exact_ce_pe_pair_minutes'] = pair[pair == 2].index.get_level_values('timestamp').nunique()
            daily.append(row)
        if options:
            option_frames.append(df)
            for key, group in df.groupby(['symbol', 'expiry', 'strike', 'option_type']):
                coverage.append(dict(zip(['symbol', 'expiry', 'strike', 'option_type'], key),
                    rows=len(group), first_ts=str(group.timestamp.min()), last_ts=str(group.timestamp.max()),
                    flagged_rows=int((group.sample_quality_reasons != '').sum())))
    quality = pd.DataFrame(files)
    daycoverage = pd.DataFrame(daily)
    quality.to_csv(out / 'files.csv', index=False)
    daycoverage.to_csv(out / 'daily_coverage.csv', index=False)
    pd.DataFrame(coverage).to_csv(out / 'strike_coverage.csv', index=False)
    comparison = official_comparison(option_frames, official_dir)
    comparison.to_csv(out / 'official_crosscheck.csv', index=False)
    for p in sorted(official_dir.glob('*.zip')):
        inputs['official/' + p.name] = digest(p.read_bytes())
    # Raw overlap is a descriptive audit, not a validated common research grid.
    paired_days = daycoverage[daycoverage.path.str.startswith('options/')].pivot(index=['trading_day'], columns='path', values='distinct_observed_minutes').fillna(0)
    paired_days.to_csv(out / 'expiry_overlap.csv')
    manifest = {'status': 'QUARANTINED_CANDLE_SAMPLE', 'qualified_pilot_sessions': 0,
                'market_claims_allowed': False, 'source_spec_sha256': digest(spec_bytes),
                'inputs': inputs, 'source': spec['source'], 'revision': spec['revision'],
                'license': spec['license'], 'environment': environment(), 'code_sha256': code_hash(),
                'option_rows': sum(len(x) for x in option_frames),
                'total_rows': int(quality.rows.sum()), 'flagged_rows': int(quality.flagged_rows.sum()),
                'official_contract_groups': len(comparison),
                'official_exact_contract_matches': int(comparison.official_exact_contract_found.sum()),
                'official_outside_range_groups': int(comparison.outside_official_daily_range.sum()),
                'limits': ['upstream provenance unverified', 'availability and bar convention unverified',
                           'contract master/rates/calendar missing', 'no bid/ask or futures',
                           'duplicate keys quarantined; no automatic repair',
                           'June expiry label must be reconciled to dated circular; no remapping applied']}
    manifest['outputs'] = {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest
