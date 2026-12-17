import math

import pytest

from iv_arb.pricing.black76 import (
    black76_greeks,
    black76_price,
    implied_volatility,
    no_arbitrage_bounds,
)
from iv_arb.pricing.forwards import parity_forward


@pytest.mark.parametrize('option_type', ['call', 'put'])
def test_black76_price_round_trips_to_known_iv(option_type):
    forward, strike, tau, rate, volatility = 22_500.0, 22_500.0, 30 / 365, 0.065, 0.22
    premium = black76_price(forward, strike, tau, rate, volatility, option_type)

    recovered = implied_volatility(premium, forward, strike, tau, rate, option_type)

    assert recovered == pytest.approx(volatility, abs=1e-10)


def test_black76_prices_respect_discounted_bounds_and_zero_vol_intrinsic():
    forward, strike, tau, rate = 100.0, 90.0, 0.25, 0.05
    lower, upper = no_arbitrage_bounds(forward, strike, tau, rate, 'call')
    assert black76_price(forward, strike, tau, rate, 0.0, 'call') == pytest.approx(lower)
    premium = black76_price(forward, strike, tau, rate, 0.30, 'call')
    assert lower < premium < upper


@pytest.mark.parametrize('option_type', ['call', 'put'])
def test_iv_rejects_out_of_bounds_and_unidentifiable_prices(option_type):
    forward, strike = (105.0, 100.0) if option_type == 'call' else (95.0, 100.0)
    lower, upper = no_arbitrage_bounds(forward, strike, 30 / 365, 0.0, option_type)
    args = (forward, strike, 30 / 365, 0.0, option_type)
    with pytest.raises(ValueError, match='no-arbitrage bounds'):
        implied_volatility(upper + 1.0, *args)
    with pytest.raises(ValueError, match='unidentifiable'):
        implied_volatility(lower, *args)


def test_iv_rejects_nonpositive_tau_and_invalid_option_type():
    with pytest.raises(ValueError, match='positive tau'):
        implied_volatility(1.0, 100.0, 100.0, 0.0, 0.0, 'call')
    with pytest.raises(ValueError, match='option_type'):
        black76_price(100.0, 100.0, 0.25, 0.0, 0.2, 'straddle')


@pytest.mark.parametrize('option_type', ['call', 'put'])
def test_analytical_greeks_match_finite_differences(option_type):
    forward, strike, tau, rate, volatility = 100.0, 103.0, 0.4, 0.03, 0.27
    greeks = black76_greeks(forward, strike, tau, rate, volatility, option_type)
    h_forward = 0.01
    h_volatility = 1e-5
    h_time = 1 / 365

    p0 = black76_price(forward, strike, tau, rate, volatility, option_type)
    p_fwd_up = black76_price(forward + h_forward, strike, tau, rate, volatility, option_type)
    p_fwd_down = black76_price(forward - h_forward, strike, tau, rate, volatility, option_type)
    delta_fd = (p_fwd_up - p_fwd_down) / (2 * h_forward)
    gamma_fd = (p_fwd_up - 2 * p0 + p_fwd_down) / h_forward**2
    p_vol_up = black76_price(forward, strike, tau, rate, volatility + h_volatility, option_type)
    vega_fd = (p_vol_up - p0) / h_volatility
    theta_fd = (
        black76_price(forward, strike, tau - h_time, rate, volatility, option_type) - p0
    )

    assert greeks.forward_delta == pytest.approx(delta_fd, rel=2e-6)
    assert greeks.forward_gamma == pytest.approx(gamma_fd, rel=2e-4)
    assert greeks.vega_per_unit_volatility == pytest.approx(vega_fd, rel=2e-5)
    assert greeks.vega_per_volatility_point == pytest.approx(vega_fd / 100, rel=2e-5)
    assert greeks.theta_forward_fixed_per_calendar_day == pytest.approx(theta_fd, rel=3e-3)
    assert math.isfinite(greeks.theta_forward_fixed_per_calendar_day)


def test_parity_forward_uses_median_and_reports_dispersion():
    forward, tau, rate = 100.0, 30 / 365, 0.04
    pairs = []
    for strike in (98.0, 100.0, 102.0):
        call = black76_price(forward, strike, tau, rate, 0.25, 'call')
        put = black76_price(forward, strike, tau, rate, 0.25, 'put')
        pairs.append((strike, call, put))
    pairs.append((100.0, pairs[1][1] + 10.0, pairs[1][2]))

    estimate = parity_forward(pairs, tau, rate)

    assert estimate.forward == pytest.approx(forward)
    assert estimate.pair_count == 4
    assert estimate.median_absolute_deviation == pytest.approx(0.0, abs=1e-10)


def test_parity_forward_requires_pairs():
    with pytest.raises(ValueError, match='at least one'):
        parity_forward([], 30 / 365, 0.0)
