"""Audited exact-copy repair and matched-expiry candle feasibility. No IV or trades."""
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from .audit import code_hash, environment
from .sample_audit import KEY, flag_sample, official_comparison
from .storage import digest


def repair_exact_copies(frame, keys):
    """Keep one copy only when every field agrees. Reject conflicting groups in full.

    Source row numbers are 1-based physical input positions, independent of index.
    No value is averaged, chosen by price, forward-filled, or otherwise corrected.
    """
    if '_source_row' in frame.columns:
        raise ValueError('Reserved column _source_row')
    missing = set(keys) - set(frame.columns)
    if missing:
        raise ValueError(f'Missing repair keys: {sorted(missing)}')
    raw = frame.reset_index(drop=True).copy()
    identities = pd.MultiIndex.from_frame(raw[keys])
    distinct = raw.drop_duplicates()
    bad_keys = pd.MultiIndex.from_frame(distinct.loc[distinct.duplicated(keys, keep=False), keys])
    conflicting = identities.isin(bad_keys)
    first_positions = pd.Series(range(1, len(raw) + 1)).groupby(
        [raw[k] for k in keys], dropna=False, sort=False).transform('min')
    ledger = pd.DataFrame({'source_row': range(1, len(raw) + 1),
                           'kept_source_row': first_positions.astype('Int64')})
    ledger['decision'] = np.where(conflicting, 'conflicting_key_rejected',
        np.where(ledger.source_row == ledger.kept_source_row, 'kept', 'identical_copy_removed'))
    ledger.loc[conflicting, 'kept_source_row'] = pd.NA
    selected = ledger.decision.eq('kept').to_numpy()
    repaired = raw.loc[selected].copy()
    repaired['_source_row'] = ledger.loc[selected, 'source_row'].to_numpy()
    rejected = raw.loc[conflicting].copy()
    rejected['_source_row'] = ledger.loc[conflicting, 'source_row'].to_numpy()
    assert not repaired.duplicated(keys).any()
    return repaired, rejected, ledger


def coverage_snapshots(options, spot, settings):
    """Backward-only, per-session presence audit under explicit candle assumptions.

    Spot distance is an input-coverage screen, not forward moneyness or an IV feature.
    Missing rows remain missing. Availability here is ASSUMED, never observed.
    """
    lag = pd.Timedelta(seconds=settings['availability_lag_seconds_assumption'])
    max_age = pd.Timedelta(seconds=settings['max_bar_end_age_seconds'])
    result = []
    for day in settings['sessions']:
        opening = pd.Timestamp(f"{day} {settings['session_clock']['open']}", tz='Asia/Kolkata').tz_convert('UTC')
        closing = pd.Timestamp(f"{day} {settings['session_clock']['close']}", tz='Asia/Kolkata').tz_convert('UTC')
        grid = pd.date_range(opening + pd.Timedelta(minutes=settings['snapshot_minutes']), closing,
                             freq=f"{settings['snapshot_minutes']}min")
        for symbol in ('NIFTY', 'BANKNIFTY'):
            opt = options[(options.symbol == symbol) & (options.trading_day == day)].copy()
            underlying = spot[(spot.symbol == symbol) & (spot.trading_day == day)].copy()
            for df in (opt, underlying):
                df['assumed_bar_end'] = df.timestamp + pd.Timedelta(minutes=1)
                df['assumed_available_ts'] = df.assumed_bar_end + lag
            for t in grid:
                row = {'session_date': day, 'symbol': symbol, 'grid_ts': t,
                       'paired_strikes': 0, 'near_spot_paired_strikes': 0,
                       'brackets_spot': False, 'spot': np.nan, 'spot_bar_end': pd.NaT,
                       'availability_basis': 'assumed_start_label_plus_1minute_plus_configured_lag'}
                known = underlying[(underlying.assumed_available_ts <= t)
                                   & (underlying.assumed_bar_end >= t-max_age)
                                   & (underlying.close > 0)].sort_values('timestamp')
                fresh = opt[(opt.assumed_available_ts <= t) & (opt.assumed_bar_end >= t-max_age)
                            & (opt.close > 0)].sort_values('timestamp')
                # Backward as-of choice per observed contract; no future/EOD volume selection.
                fresh = fresh.drop_duplicates(['expiry', 'strike', 'option_type'], keep='last')
                pairs = fresh.groupby(['expiry', 'strike']).option_type.nunique()
                strikes = pairs[pairs == 2].index.get_level_values('strike').to_numpy()
                row['paired_strikes'] = len(strikes)
                reasons = []
                if known.empty:
                    reasons.append('missing_or_stale_spot_under_assumption')
                else:
                    last = known.iloc[-1]
                    row['spot'], row['spot_bar_end'] = last.close, last.assumed_bar_end
                    nearby = strikes[np.abs(np.log(strikes/last.close)) <= settings['spot_distance_screen']]
                    row['near_spot_paired_strikes'] = len(nearby)
                    row['brackets_spot'] = bool((nearby <= last.close).any() and (nearby >= last.close).any())
                    if not row['brackets_spot']:
                        reasons.append('no_near_spot_strike_bracket')
                if not len(strikes):
                    reasons.append('missing_or_stale_ce_pe_under_assumption')
                row['presence_candidate_only'] = not reasons
                row['reason'] = ';'.join(reasons)
                result.append(row)
    return pd.DataFrame(result)


def build_pilot(source_root: Path, source_spec: Path, settings_file: Path, official_dir: Path, out: Path):
    settings_bytes = settings_file.read_bytes()
    settings = json.loads(settings_bytes)
    spec_bytes = source_spec.read_bytes()
    spec = json.loads(spec_bytes)
    out.mkdir(parents=True, exist_ok=False)
    metadata, repairs, quality, inputs, option_frames, spot_frames = [], [], [], {}, [], []
    for entry in spec['files']:
        is_option = entry['path'].startswith('options/')
        if is_option and not entry['path'].endswith(settings['expiry'] + '.parquet'):
            continue
        p = source_root / entry['path']
        sha = digest(p.read_bytes())
        if sha != entry['sha256']:
            raise ValueError(f'Raw input checksum mismatch: {entry["path"]}')
        inputs[entry['path']] = sha
        original = pd.read_parquet(p)
        # Repair only this declared window; no market outcome is inspected.
        selected = original.trading_day.isin(settings['sessions'])
        window = original.loc[selected].copy()
        physical_rows = pd.Series(range(1, len(original)+1)).loc[selected].to_numpy()
        key = KEY if is_option else ['timestamp', 'symbol']
        repaired, conflicting, ledger = repair_exact_copies(window, key)
        # Translate window-relative provenance back to original physical file rows.
        mapped = ledger.kept_source_row.dropna().astype(int)
        ledger.loc[mapped.index, 'kept_source_row'] = physical_rows[mapped.to_numpy()-1]
        ledger['source_row'] = physical_rows
        repaired['_source_row'] = physical_rows[repaired['_source_row'].to_numpy()-1]
        conflicting['_source_row'] = physical_rows[conflicting['_source_row'].to_numpy()-1]
        ledger['input_sha256'] = sha
        # Validate original observation fields, not provenance metadata.
        checked, flags = flag_sample(repaired.drop(columns='_source_row'), is_option)
        checked['_source_row'] = repaired['_source_row']
        checked['_input_sha256'] = sha
        bad = flags.any(axis=1)
        name = entry['path'].replace('/', '_').replace('.parquet', '')
        ledger.to_parquet(out/f'{name}_repair_ledger.parquet', index=False)
        conflicting.to_parquet(out/f'{name}_conflicting.parquet', index=False)
        checked.loc[bad].to_parquet(out/f'{name}_quality_rejected.parquet', index=False)
        good = checked.loc[~bad].copy()
        good.to_parquet(out/f'{name}_candidate.parquet', index=False)
        repairs.append({'path': entry['path'], 'window_raw_rows': len(window),
                        **ledger.decision.value_counts().to_dict(), 'quality_rejected_rows': int(bad.sum()),
                        'candidate_rows': len(good)})
        quality.append({'path': entry['path'], **{c: int(flags[c].sum()) for c in flags}})
        if is_option:
            option_frames.append(good)
            for (symbol, expiry, strike, kind), rows in good.groupby(['symbol', 'expiry', 'strike', 'option_type']):
                metadata.append({'symbol': symbol, 'expiry_date': expiry, 'strike': strike, 'type': kind,
                                 'lot_size_evidenced': settings['lot_size_evidence'][symbol],
                                 'lot_source': settings['lot_size_evidence']['source'],
                                 'first_observed_in_pilot': rows.timestamp.min(),
                                 'listed_ts': None, 'tick_size': None, 'expiry_ts': None,
                                 'status': 'incomplete_observed_identity_not_historical_contract_master'})
        else:
            spot_frames.append(good)
    options = pd.concat(option_frames, ignore_index=True)
    spots = pd.concat(spot_frames, ignore_index=True)
    comparison = official_comparison(option_frames, official_dir)
    expected = set(settings['sessions'])
    found = set(comparison.trading_day)
    if found != expected:
        raise ValueError(f'Pilot official reference dates missing or unexpected: {sorted(expected ^ found)}')
    comparison['lot_size_evidenced'] = comparison.symbol.map(settings['lot_size_evidence'])
    comparison['volume_ratio_if_quantity'] = (comparison.raw_volume_sum / comparison.lot_size_evidenced
                                             / comparison.official_contracts.replace(0, np.nan))
    comparison['volume_ratio_if_contracts'] = (comparison.raw_volume_sum
                                              / comparison.official_contracts.replace(0, np.nan))
    comparison['volume_units_verified'] = False
    comparison.to_csv(out/'official_crosscheck.csv', index=False)
    volume = options[['symbol', 'trading_day', 'expiry', 'strike', 'option_type', 'timestamp',
                      'volume', '_source_row', '_input_sha256']].copy()
    volume['lot_size_evidenced'] = volume.symbol.map(settings['lot_size_evidence'])
    volume['remainder_if_quantity'] = volume.volume % volume.lot_size_evidenced
    volume[volume.remainder_if_quantity != 0].to_csv(out/'volume_unit_review.csv', index=False)
    pd.DataFrame(metadata).to_csv(out/'observed_identity_evidence.csv', index=False)
    pd.DataFrame(repairs).fillna(0).to_csv(out/'repair_summary.csv', index=False)
    pd.DataFrame(quality).to_csv(out/'quality_summary.csv', index=False)
    coverage = coverage_snapshots(options, spots, settings)
    coverage.to_csv(out/'presence_snapshots.csv', index=False)
    common = coverage.pivot(index=['session_date', 'grid_ts'], columns='symbol',
                            values='presence_candidate_only').fillna(False)
    common['both_indices_present_under_assumptions'] = common[['NIFTY', 'BANKNIFTY']].all(axis=1)
    common.to_csv(out/'common_presence.csv')
    session_summary = coverage.groupby(['session_date', 'symbol'], as_index=False).agg(
        grid_points=('grid_ts', 'size'), presence_candidates=('presence_candidate_only', 'sum'),
        near_spot_pair_count_min=('near_spot_paired_strikes', 'min'))
    session_summary.to_csv(out/'session_coverage.csv', index=False)
    for day in settings['sessions']:
        name = f"fo{pd.Timestamp(day).strftime('%d%b%Y').upper()}bhav.csv.zip"
        inputs['official/'+name] = digest((official_dir/name).read_bytes())
    evidence_spec = settings_file.parent/'july_evidence.json'
    evidence_bytes = evidence_spec.read_bytes()
    project_root = settings_file.resolve().parent.parent
    for item in json.loads(evidence_bytes):
        path = project_root/'data/source_samples'/item['path']
        sha = digest(path.read_bytes())
        if sha != item['sha256']:
            raise ValueError(f'Evidence checksum mismatch: {item["path"]}')
        inputs['evidence/'+item['path']] = sha
    (out/'configuration.json').write_bytes(settings_bytes)
    (out/'source_spec.json').write_bytes(spec_bytes)
    (out/'evidence_spec.json').write_bytes(evidence_bytes)
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    except subprocess.CalledProcessError:
        revision = 'unavailable'
    manifest = {'status': 'MATCHED_EXPIRY_PROXY_FEASIBILITY_ONLY', 'stage1_qualified': False,
                'stage2_ready': False, 'execution_enabled': False, 'qualified_pilot_sessions': 0,
                'sessions_inspected': settings['sessions'], 'expiry_date': settings['expiry'],
                'source_spec_sha256': digest(spec_bytes), 'config_sha256': digest(settings_bytes),
                'code_sha256': code_hash(), 'git_revision': revision, 'environment': environment(),
                'randomness': 'none; no stochastic research or parameter search',
                'inputs': inputs, 'source': spec['source'], 'source_license': spec['license'],
                'repair': 'exact copies removed with row provenance; conflicting groups rejected in full',
                'option_candidate_rows': len(options), 'spot_candidate_rows': len(spots),
                'official_contract_groups': len(comparison),
                'exact_identity_matches': int(comparison.official_exact_contract_found.sum()),
                'outside_daily_ranges': int(comparison.outside_official_daily_range.sum()),
                'assumption_eligible_grid_points': int(coverage.presence_candidate_only.sum()),
                'all_grid_points': len(coverage),
                'common_paired_grid_points_under_assumptions': int(common.both_indices_present_under_assumptions.sum()),
                'volume_rows_for_unit_review': int((volume.remainder_if_quantity != 0).sum()),
                'blockers': settings['qualification_requires'],
                'rate_evidence': settings['rate_evidence'],
                'no_market_performance_claims': True}
    manifest['outputs'] = {p.name: digest(p.read_bytes()) for p in sorted(out.iterdir())}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest
