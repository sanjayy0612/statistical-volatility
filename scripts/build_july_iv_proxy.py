"""Build an exploratory matched-expiry IV proxy from the five-session candle pilot.

This command deliberately does not qualify data or enable strategy research.
"""

import argparse
import json
from pathlib import Path
import subprocess

import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from iv_arb.data.audit import code_hash, environment
from iv_arb.data.storage import digest
from iv_arb.features.proxy_iv import proxy_iv_at_snapshot


def _sha(path):
    return digest(path.read_bytes())


def build_proxy(pilot_dir, pilot_config_path, proxy_config_path, out):
    pilot_dir = Path(pilot_dir)
    pilot_config_path = Path(pilot_config_path)
    proxy_config_path = Path(proxy_config_path)
    out = Path(out)
    pilot_manifest_path = pilot_dir / 'manifest.json'
    pilot_manifest = json.loads(pilot_manifest_path.read_text())
    pilot_config = json.loads(pilot_config_path.read_text())
    config = json.loads(proxy_config_path.read_text())
    if pilot_manifest.get('stage1_qualified') is not False:
        raise ValueError('expected the explicitly unqualified Stage 1 pilot manifest')
    if config['input_pilot'].rstrip('/') != str(pilot_dir).rstrip('/'):
        raise ValueError('proxy config input_pilot does not match pilot_dir')
    if config['expiry'] != pilot_config['expiry']:
        raise ValueError('proxy expiry does not match Stage 1 pilot expiry')
    if config['rate_decimal'] != pilot_config['rate_evidence']['rate_decimal']:
        raise ValueError('proxy rate differs from the documented candidate rate')

    inputs = {}
    frames = {}
    for symbol in ('NIFTY', 'BANKNIFTY'):
        for kind in ('options', 'index'):
            filename = (f'{kind}_{symbol}_{config["expiry"]}_candidate.parquet'
                        if kind == 'options' else f'index_{symbol}_candidate.parquet')
            path = pilot_dir / filename
            expected = pilot_manifest['outputs'].get(filename)
            actual = _sha(path)
            if expected != actual:
                raise ValueError(f'candidate input hash mismatch: {filename}')
            inputs[filename] = actual
            frames[(kind, symbol)] = pd.read_parquet(path)

    if out.exists():
        raise FileExistsError(f'Output directory already exists: {out}')
    out.mkdir(parents=True)

    expiry_ts = pd.Timestamp(
        f'{config["expiry"]} {config["expiry_time_assumption_local"]}',
        tz=config['expiry_timezone'],
    ).tz_convert('UTC')
    bar_lag = pd.Timedelta(seconds=config['availability_lag_seconds_assumption'])
    max_age = pd.Timedelta(seconds=config['max_bar_end_age_seconds'])
    rows = []
    for symbol in ('NIFTY', 'BANKNIFTY'):
        options = frames[('options', symbol)]
        spot = frames[('index', symbol)]
        for day in pilot_config['sessions']:
            opening = pd.Timestamp(
                f'{day} {pilot_config["session_clock"]["open"]}', tz='Asia/Kolkata'
            ).tz_convert('UTC')
            closing = pd.Timestamp(
                f'{day} {pilot_config["session_clock"]["close"]}', tz='Asia/Kolkata'
            ).tz_convert('UTC')
            grid = pd.date_range(opening + pd.Timedelta(minutes=pilot_config['snapshot_minutes']),
                                 closing, freq=f'{pilot_config["snapshot_minutes"]}min')
            session_options = options[options.trading_day == day]
            session_spot = spot[spot.trading_day == day]
            for as_of in grid:
                tau = (expiry_ts - as_of).total_seconds() / (365 * 24 * 60 * 60)
                result = proxy_iv_at_snapshot(
                    session_options, session_spot, as_of, tau,
                    config['rate_decimal'],
                    max_abs_log_moneyness=config['max_abs_log_moneyness'],
                    availability_lag=bar_lag,
                    max_bar_end_age=max_age,
                )
                record = result.as_record()
                record.update({'symbol': symbol, 'trading_day': day, 'expiry': config['expiry']})
                rows.append(record)

    features = pd.DataFrame(rows)
    features['grid_ts_ist'] = pd.to_datetime(features.as_of, utc=True).dt.tz_convert('Asia/Kolkata')
    features.to_parquet(out / 'proxy_iv_features.parquet', index=False)
    features.to_csv(out / 'proxy_iv_features.csv', index=False)
    failures = features[features.status != 'PROXY_ONLY'].copy()
    failures.to_csv(out / 'proxy_iv_failures.csv', index=False)

    coverage = features.groupby(['trading_day', 'symbol'], as_index=False).agg(
        checkpoints=('status', 'size'), valid_iv_points=('iv_atm', 'count'),
        parity_points=('parity_forward', 'count'),
        median_parity_pair_count=('parity_pair_count', 'median'),
        median_parity_mad_points=('parity_mad_points', 'median'),
        median_iv=('iv_atm', 'median'), min_iv=('iv_atm', 'min'), max_iv=('iv_atm', 'max'),
    )
    coverage['iv_coverage_fraction'] = coverage.valid_iv_points / coverage.checkpoints
    coverage.to_csv(out / 'coverage_by_session.csv', index=False)

    paired = features[features.status == 'PROXY_ONLY'].pivot(
        index=['trading_day', 'as_of'], columns='symbol', values='iv_atm'
    ).reset_index()
    for symbol in ('NIFTY', 'BANKNIFTY'):
        if symbol not in paired:
            paired[symbol] = pd.NA
    paired['proxy_direct_spread'] = paired.BANKNIFTY - paired.NIFTY
    paired.to_csv(out / 'paired_proxy_iv.csv', index=False)

    selected_day = pilot_config['sessions'][0]
    chart_rows = paired[paired.trading_day == selected_day].copy()
    chart_rows['time_ist'] = pd.to_datetime(chart_rows.as_of, utc=True).dt.tz_convert('Asia/Kolkata')
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True, constrained_layout=True)
    axes[0].plot(chart_rows.time_ist, chart_rows.NIFTY * 100, label='NIFTY proxy IV')
    axes[0].plot(chart_rows.time_ist, chart_rows.BANKNIFTY * 100, label='BANKNIFTY proxy IV')
    axes[0].set_ylabel('Annualized IV (%)')
    axes[0].legend(loc='best')
    axes[0].grid(alpha=0.25)
    axes[1].plot(chart_rows.time_ist, chart_rows.proxy_direct_spread * 100, color='tab:purple')
    axes[1].axhline(0, color='black', linewidth=0.8)
    axes[1].set_ylabel('BANKNIFTY − NIFTY (pp)')
    axes[1].set_xlabel('Time (Asia/Kolkata)')
    axes[1].grid(alpha=0.25)
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter('%H:%M', tz=chart_rows.time_ist.dt.tz))
    fig.suptitle(f'{selected_day}: matched-expiry candle-close IV proxy\n'
                 'Exploratory only; 27 Jul expiry, unverified time/rate/price assumptions')
    fig.savefig(out / 'matched_expiry_iv_proxy.png', dpi=140)
    plt.close(fig)

    config_bytes = proxy_config_path.read_bytes()
    pilot_config_bytes = pilot_config_path.read_bytes()
    try:
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    except subprocess.CalledProcessError:
        revision = 'unavailable'
    paired_count = int(paired[['NIFTY', 'BANKNIFTY']].dropna().shape[0])
    manifest = {
        'status': 'EXPLORATORY_MATCHED_EXPIRY_CANDLE_PROXY_ONLY',
        'stage1_qualified': False,
        'primary_30_day_feature': False,
        'source_permission_verified': False,
        'execution_enabled': False,
        'market_performance_claims': False,
        'synthetic_inputs_used': False,
        'assumptions': config,
        'sessions': pilot_config['sessions'],
        'paired_proxy_iv_points': paired_count,
        'rows_by_status': features.status.value_counts(dropna=False).to_dict(),
        'input_hashes': inputs,
        'source_spec_sha256': pilot_manifest['source_spec_sha256'],
        'stage1_pilot_manifest_sha256': _sha(pilot_manifest_path),
        'proxy_config_sha256': digest(config_bytes),
        'stage1_config_sha256': digest(pilot_config_bytes),
        'code_sha256': code_hash(),
        'git_revision': revision,
        'environment': environment(),
        'no_execution_or_signal_evaluation': True,
    }
    outputs = {path.name: _sha(path) for path in sorted(out.iterdir())}
    manifest['outputs'] = outputs
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True))
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', type=Path, default=Path('reports/july_pilot_002'))
    parser.add_argument('--pilot-config', type=Path, default=Path('config/july_pilot.json'))
    parser.add_argument('--config', type=Path, default=Path('config/july_iv_proxy.json'))
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(build_proxy(args.pilot, args.pilot_config, args.config, args.out), indent=2))


if __name__ == '__main__':
    main()
