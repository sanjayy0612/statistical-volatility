"""ATM total-variance and constant-maturity interpolation.

These functions consume already validated IV observations. Quote selection,
expiry identity, synchronization, liquidity checks and common-expiry matching
remain responsibilities of the upstream data builder.
"""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ConstantMaturityIV:
    iv: float
    target_tau: float
    short_weight: float
    long_weight: float
    short_total_variance: float
    long_total_variance: float


def atm_total_variance(strikes, implied_vols, forward, tau, *, max_abs_log_moneyness=0.02):
    """Interpolate ``IV² * tau`` to forward ATM in log-moneyness.

    The strike observations must already represent the predeclared option-side
    selection (OTM put below forward and OTM call above forward, where possible).
    Exact ATM uses its observed IV. Extrapolation is rejected.
    """
    if len(strikes) != len(implied_vols) or len(strikes) == 0:
        raise ValueError('strikes and implied_vols must have equal nonzero lengths')
    values = [float(forward), float(tau), float(max_abs_log_moneyness)]
    if not all(math.isfinite(value) for value in values):
        raise ValueError('forward, tau, and moneyness limit must be finite')
    if forward <= 0 or tau <= 0 or max_abs_log_moneyness <= 0:
        raise ValueError('forward, tau, and moneyness limit must be positive')

    points = []
    seen_strikes = set()
    for strike, volatility in zip(strikes, implied_vols):
        strike, volatility = float(strike), float(volatility)
        if not math.isfinite(strike) or not math.isfinite(volatility):
            raise ValueError('strike and implied volatility must be finite')
        if strike <= 0 or volatility <= 0:
            raise ValueError('strike and implied volatility must be positive')
        if strike in seen_strikes:
            raise ValueError('duplicate strike observations are not allowed')
        seen_strikes.add(strike)
        log_moneyness = math.log(strike / forward)
        if abs(log_moneyness) <= max_abs_log_moneyness:
            points.append((log_moneyness, volatility**2 * tau))

    points.sort()
    exact = [variance for moneyness, variance in points if abs(moneyness) <= 1e-12]
    if exact:
        return exact[0]
    below = [(moneyness, variance) for moneyness, variance in points if moneyness < 0]
    above = [(moneyness, variance) for moneyness, variance in points if moneyness > 0]
    if not below or not above:
        raise ValueError('valid strikes do not bracket forward ATM; extrapolation is not allowed')
    k1, w1 = below[-1]
    k2, w2 = above[0]
    weight = (0.0 - k1) / (k2 - k1)
    return float(w1 + weight * (w2 - w1))


def interpolate_constant_maturity_iv(
    tau_short,
    iv_short,
    tau_long,
    iv_long,
    *,
    target_days=30.0,
    day_count=365.0,
):
    """Interpolate ATM total variance between two expiries bracketing a target.

    The short and long expiries must be the same actual expiry dates for both
    indices when this function is used to construct a paired spread. This
    function checks the maturity bracket, while the caller checks date identity.
    """
    values = [tau_short, iv_short, tau_long, iv_long, target_days, day_count]
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError('maturities and IVs must be finite')
    if tau_short <= 0 or tau_long <= 0 or iv_short <= 0 or iv_long <= 0:
        raise ValueError('maturities and IVs must be positive')
    if tau_short >= tau_long:
        raise ValueError('short expiry must precede long expiry')
    if target_days <= 0 or day_count <= 0:
        raise ValueError('target_days and day_count must be positive')
    target_tau = target_days / day_count
    if not tau_short < target_tau < tau_long:
        raise ValueError('the two expiries must strictly bracket the target; extrapolation is not allowed')

    short_variance = iv_short**2 * tau_short
    long_variance = iv_long**2 * tau_long
    long_weight = (target_tau - tau_short) / (tau_long - tau_short)
    short_weight = 1.0 - long_weight
    target_variance = short_weight * short_variance + long_weight * long_variance
    if target_variance <= 0:
        raise ValueError('interpolated total variance must be positive')
    return ConstantMaturityIV(
        iv=math.sqrt(target_variance / target_tau),
        target_tau=target_tau,
        short_weight=short_weight,
        long_weight=long_weight,
        short_total_variance=short_variance,
        long_total_variance=long_variance,
    )
