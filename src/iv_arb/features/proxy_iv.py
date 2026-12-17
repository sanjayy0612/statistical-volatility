"""Exploratory matched-expiry IV from one-minute candle closes.

This is a proxy feasibility path. Candle closes are not quote midpoints, and
bar time/availability are supplied assumptions. Results must not be promoted to
the canonical IV table or used for market-performance claims.
"""

from dataclasses import asdict, dataclass
import math

import pandas as pd

from ..pricing import implied_volatility, parity_forward
from .constant_maturity import atm_total_variance


@dataclass(frozen=True)
class ProxyIVSnapshot:
    status: str
    reason: str
    as_of: str
    tau_years: float
    spot_close: float | None = None
    spot_age_seconds: float | None = None
    parity_forward: float | None = None
    parity_minus_spot: float | None = None
    parity_mad_points: float | None = None
    parity_pair_count: int = 0
    parity_pair_time_gap_max_seconds: float | None = None
    iv_atm: float | None = None
    iv_strike_lower: int | None = None
    iv_strike_upper: int | None = None
    iv_lower: float | None = None
    iv_upper: float | None = None
    atm_upper_weight: float | None = None
    iv_component_count: int = 0
    iv_inversion_rejections: int = 0

    def as_record(self):
        return asdict(self)


def proxy_iv_at_snapshot(
    option_bars,
    spot_bars,
    as_of,
    tau_years,
    rate,
    *,
    max_abs_log_moneyness=0.02,
    bar_duration='1min',
    availability_lag='1s',
    max_bar_end_age='60s',
):
    """Estimate one ATM IV from backward-only, close-price candle observations.

    The option frame needs ``timestamp, close, strike, option_type`` columns; the
    spot frame needs ``timestamp, close``. The caller selects one index and one
    expiry. No bid/ask information is inferred or manufactured.
    """
    as_of = pd.Timestamp(as_of)
    if as_of.tzinfo is None:
        raise ValueError('as_of must be timezone-aware')
    as_of = as_of.tz_convert('UTC')
    tau_years, rate = float(tau_years), float(rate)
    if not math.isfinite(tau_years) or tau_years <= 0:
        raise ValueError('tau_years must be finite and positive')
    if not math.isfinite(rate):
        raise ValueError('rate must be finite')
    if not math.isfinite(float(max_abs_log_moneyness)) or max_abs_log_moneyness <= 0:
        raise ValueError('max_abs_log_moneyness must be finite and positive')

    bar_delta = pd.Timedelta(bar_duration)
    availability_delta = pd.Timedelta(availability_lag)
    max_age = pd.Timedelta(max_bar_end_age)

    def available_rows(frame, columns):
        missing = set(columns) - set(frame.columns)
        if missing:
            raise ValueError(f'missing candle fields: {sorted(missing)}')
        rows = frame.copy()
        rows['timestamp'] = pd.to_datetime(rows.timestamp, utc=True, errors='coerce')
        rows['close'] = pd.to_numeric(rows.close, errors='coerce')
        rows = rows[rows.timestamp.notna() & rows.close.map(math.isfinite) & (rows.close > 0)].copy()
        rows['bar_end'] = rows.timestamp + bar_delta
        rows['available_ts'] = rows.bar_end + availability_delta
        rows['age_seconds'] = (as_of - rows.bar_end).dt.total_seconds()
        return rows[(rows.available_ts <= as_of) & (rows.bar_end >= as_of - max_age)]

    base = dict(as_of=as_of.isoformat(), tau_years=tau_years)
    spot = available_rows(spot_bars, ['timestamp', 'close']).sort_values('timestamp')
    options = available_rows(option_bars, ['timestamp', 'close', 'strike', 'option_type'])
    if spot.empty:
        return ProxyIVSnapshot('BLOCKED', 'missing_or_stale_spot_under_assumption', **base)
    if options.empty:
        return ProxyIVSnapshot('BLOCKED', 'missing_or_stale_options_under_assumption', **base)

    spot_row = spot.iloc[-1]
    spot_close = float(spot_row.close)
    spot_age = max(0.0, float(spot_row.age_seconds))
    options['strike'] = pd.to_numeric(options.strike, errors='coerce')
    options = options[options.strike.map(lambda value: pd.notna(value) and math.isfinite(float(value)) and value > 0)].copy()
    options['option_type'] = options.option_type.astype(str).str.upper()
    options = options[options.option_type.isin({'CE', 'PE'})]
    options = options[options.strike.map(lambda strike: abs(math.log(float(strike) / spot_close)) <= max_abs_log_moneyness)]
    options = options.sort_values('timestamp').drop_duplicates(['strike', 'option_type'], keep='last')
    if options.empty:
        return ProxyIVSnapshot('BLOCKED', 'no_near_spot_option_closes', spot_close=spot_close,
                               spot_age_seconds=spot_age, **base)

    pairs, pair_gaps = [], []
    for strike, group in options.groupby('strike'):
        calls, puts = group[group.option_type == 'CE'], group[group.option_type == 'PE']
        if calls.empty or puts.empty:
            continue
        call, put = calls.iloc[-1], puts.iloc[-1]
        pairs.append((float(strike), float(call.close), float(put.close)))
        pair_gaps.append(abs((call.timestamp - put.timestamp).total_seconds()))
    if not pairs:
        return ProxyIVSnapshot('BLOCKED', 'no_near_spot_call_put_pairs', spot_close=spot_close,
                               spot_age_seconds=spot_age, **base)

    try:
        estimate = parity_forward(pairs, tau_years, rate)
    except ValueError as exc:
        return ProxyIVSnapshot('BLOCKED', f'parity_forward_failed:{exc}', spot_close=spot_close,
                               spot_age_seconds=spot_age, parity_pair_count=len(pairs),
                               parity_pair_time_gap_max_seconds=max(pair_gaps), **base)

    forward = estimate.forward
    valid_points, rejected = [], 0
    for strike, group in options.groupby('strike'):
        strike = float(strike)
        log_moneyness = math.log(strike / forward)
        if abs(log_moneyness) > max_abs_log_moneyness:
            continue
        selected_type = 'PE' if log_moneyness < -1e-12 else 'CE' if log_moneyness > 1e-12 else None
        rows = group[group.option_type == selected_type] if selected_type else group
        vols = []
        for option in rows.itertuples():
            try:
                vols.append(implied_volatility(float(option.close), forward, strike, tau_years,
                                               rate, option.option_type))
            except ValueError:
                rejected += 1
        if vols:
            valid_points.append((strike, float(sum(vols) / len(vols))))

    if not valid_points:
        return ProxyIVSnapshot('BLOCKED', 'no_valid_near_atm_iv_quotes', spot_close=spot_close,
                               spot_age_seconds=spot_age, parity_forward=forward,
                               parity_minus_spot=forward - spot_close,
                               parity_mad_points=estimate.median_absolute_deviation,
                               parity_pair_count=estimate.pair_count,
                               parity_pair_time_gap_max_seconds=max(pair_gaps),
                               iv_inversion_rejections=rejected, **base)
    try:
        atm_variance = atm_total_variance(
            [point[0] for point in valid_points], [point[1] for point in valid_points],
            forward, tau_years, max_abs_log_moneyness=max_abs_log_moneyness)
    except ValueError as exc:
        return ProxyIVSnapshot('BLOCKED', f'atm_interpolation_failed:{exc}', spot_close=spot_close,
                               spot_age_seconds=spot_age, parity_forward=forward,
                               parity_minus_spot=forward - spot_close,
                               parity_mad_points=estimate.median_absolute_deviation,
                               parity_pair_count=estimate.pair_count,
                               parity_pair_time_gap_max_seconds=max(pair_gaps),
                               iv_component_count=len(valid_points), iv_inversion_rejections=rejected,
                               **base)

    point_map = {strike: volatility for strike, volatility in valid_points}
    ordered = sorted((math.log(strike / forward), strike, volatility)
                     for strike, volatility in valid_points
                     if abs(math.log(strike / forward)) <= max_abs_log_moneyness)
    exact = [point for point in ordered if abs(point[0]) <= 1e-12]
    if exact:
        lower = upper = exact[0]
        upper_weight = 0.0
    else:
        below = [point for point in ordered if point[0] < 0]
        above = [point for point in ordered if point[0] > 0]
        if not below or not above:
            # atm_total_variance above guarantees a bracket; this guards code drift.
            raise RuntimeError('ATM interpolation succeeded without a strike bracket')
        lower, upper = below[-1], above[0]
        upper_weight = -lower[0] / (upper[0] - lower[0])

    del point_map
    return ProxyIVSnapshot(
        status='PROXY_ONLY', reason='', spot_close=spot_close, spot_age_seconds=spot_age,
        parity_forward=forward, parity_minus_spot=forward - spot_close,
        parity_mad_points=estimate.median_absolute_deviation,
        parity_pair_count=estimate.pair_count,
        parity_pair_time_gap_max_seconds=max(pair_gaps),
        iv_atm=math.sqrt(atm_variance / tau_years),
        iv_strike_lower=int(lower[1]), iv_strike_upper=int(upper[1]),
        iv_lower=float(lower[2]), iv_upper=float(upper[2]),
        atm_upper_weight=float(upper_weight), iv_component_count=len(valid_points),
        iv_inversion_rejections=rejected, **base)
