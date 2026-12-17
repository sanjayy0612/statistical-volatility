import pandas as pd
import pytest

from iv_arb.features.proxy_iv import proxy_iv_at_snapshot
from iv_arb.pricing import black76_price


def _synthetic_chain():
    tau, rate, forward, volatility = 30 / 365, 0.03, 100.0, 0.20
    stamp = pd.Timestamp('2023-07-01 09:23:00', tz='Asia/Kolkata').tz_convert('UTC')
    rows = []
    for strike in (99.0, 100.0, 101.0):
        for kind in ('CE', 'PE'):
            rows.append({
                'timestamp': stamp,
                'strike': strike,
                'option_type': kind,
                'close': black76_price(forward, strike, tau, rate, volatility, kind),
            })
    spot = pd.DataFrame([{'timestamp': stamp, 'close': 100.0}])
    return pd.DataFrame(rows), spot, tau, rate, volatility


def test_proxy_snapshot_recovers_synthetic_atm_iv_from_candle_closes():
    options, spot, tau, rate, volatility = _synthetic_chain()
    as_of = pd.Timestamp('2023-07-01 09:25:00', tz='Asia/Kolkata')

    result = proxy_iv_at_snapshot(options, spot, as_of, tau, rate)

    assert result.status == 'PROXY_ONLY'
    assert result.parity_forward == pytest.approx(100.0)
    assert result.parity_pair_count == 3
    assert result.iv_atm == pytest.approx(volatility, abs=1e-8)
    assert result.iv_strike_lower == 100
    assert result.iv_strike_upper == 100


def test_proxy_snapshot_does_not_use_future_bars():
    options, spot, tau, rate, _ = _synthetic_chain()
    future_stamp = pd.Timestamp('2023-07-01 09:25:00', tz='Asia/Kolkata').tz_convert('UTC')
    options = pd.concat([options, pd.DataFrame([{
        'timestamp': future_stamp, 'strike': 100.0, 'option_type': 'CE', 'close': 1e9,
    }])], ignore_index=True)
    spot = pd.concat([spot, pd.DataFrame([{'timestamp': future_stamp, 'close': 1e9}])], ignore_index=True)

    result = proxy_iv_at_snapshot(
        options, spot, pd.Timestamp('2023-07-01 09:25:00', tz='Asia/Kolkata'), tau, rate
    )

    assert result.status == 'PROXY_ONLY'
    assert result.spot_close == pytest.approx(100.0)
    assert result.parity_forward == pytest.approx(100.0)


def test_proxy_snapshot_requires_timezone_aware_decision_time():
    options, spot, tau, rate, _ = _synthetic_chain()
    with pytest.raises(ValueError, match='timezone-aware'):
        proxy_iv_at_snapshot(options, spot, pd.Timestamp('2023-07-01 09:25:00'), tau, rate)
