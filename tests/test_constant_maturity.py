import math

import pytest

from iv_arb.features.constant_maturity import (
    atm_total_variance,
    interpolate_constant_maturity_iv,
)


def test_atm_total_variance_interpolates_in_log_moneyness():
    forward, tau = 100.0, 0.5
    strikes, vols = [98.5, 101.0], [0.20, 0.24]
    k1, k2 = math.log(strikes[0] / forward), math.log(strikes[1] / forward)
    weight = -k1 / (k2 - k1)
    expected = tau * (vols[0] ** 2 + weight * (vols[1] ** 2 - vols[0] ** 2))

    actual = atm_total_variance(strikes, vols, forward, tau)

    assert actual == pytest.approx(expected)


def test_atm_total_variance_uses_exact_atm_and_rejects_extrapolation():
    assert atm_total_variance([98.0, 100.0, 102.0], [0.20, 0.23, 0.25], 100.0, 0.5) == pytest.approx(
        0.23**2 * 0.5
    )
    with pytest.raises(ValueError, match='do not bracket'):
        atm_total_variance([100.5, 102.0], [0.20, 0.21], 100.0, 0.5)


def test_constant_maturity_interpolates_total_variance():
    short_tau, long_tau = 20 / 365, 40 / 365
    result = interpolate_constant_maturity_iv(short_tau, 0.20, long_tau, 0.30)
    target_tau = 30 / 365
    target_variance = 0.5 * (0.20**2 * short_tau) + 0.5 * (0.30**2 * long_tau)

    assert result.target_tau == pytest.approx(target_tau)
    assert result.short_weight == pytest.approx(0.5)
    assert result.long_weight == pytest.approx(0.5)
    assert result.iv == pytest.approx(math.sqrt(target_variance / target_tau))


def test_constant_maturity_preserves_flat_vol_surface():
    result = interpolate_constant_maturity_iv(20 / 365, 0.25, 45 / 365, 0.25)
    assert result.iv == pytest.approx(0.25)


def test_constant_maturity_requires_strict_expiry_bracket():
    with pytest.raises(ValueError, match='strictly bracket'):
        interpolate_constant_maturity_iv(30 / 365, 0.2, 40 / 365, 0.25)
