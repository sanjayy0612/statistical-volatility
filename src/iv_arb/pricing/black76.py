"""European Black-76 pricing, implied volatility and forward Greeks.

Inputs use index points for prices/forwards/strikes, years for ``tau``, a
continuously compounded annual rate, and annualized volatility as a decimal.
"""

from dataclasses import dataclass
import math

from scipy.optimize import brentq
from scipy.stats import norm


def _option_type(value):
    name = str(value).strip().upper()
    if name in {'CALL', 'CE'}:
        return 'call'
    if name in {'PUT', 'PE'}:
        return 'put'
    raise ValueError("option_type must be 'call'/'put' or 'CE'/'PE'")


def _validate_inputs(forward, strike, tau, rate, volatility=None):
    values = {'forward': forward, 'strike': strike, 'tau': tau, 'rate': rate}
    if volatility is not None:
        values['volatility'] = volatility
    for name, value in values.items():
        if not math.isfinite(float(value)):
            raise ValueError(f'{name} must be finite')
    if forward <= 0 or strike <= 0:
        raise ValueError('forward and strike must be positive')
    if tau < 0:
        raise ValueError('tau must be nonnegative')
    if volatility is not None and volatility < 0:
        raise ValueError('volatility must be nonnegative')


def no_arbitrage_bounds(forward, strike, tau, rate, option_type):
    """Return discounted intrinsic and upper price bounds for a European option."""
    _validate_inputs(forward, strike, tau, rate)
    kind = _option_type(option_type)
    discount = math.exp(-rate * tau)
    if kind == 'call':
        return discount * max(forward - strike, 0.0), discount * forward
    return discount * max(strike - forward, 0.0), discount * strike


def black76_price(forward, strike, tau, rate, volatility, option_type):
    """Price a European option with the forward-based Black-76 model."""
    _validate_inputs(forward, strike, tau, rate, volatility)
    kind = _option_type(option_type)
    discount = math.exp(-rate * tau)
    if tau == 0 or volatility == 0:
        intrinsic = max(forward - strike, 0.0) if kind == 'call' else max(strike - forward, 0.0)
        return discount * intrinsic

    sigma_root_t = volatility * math.sqrt(tau)
    d1 = (math.log(forward / strike) + 0.5 * sigma_root_t**2) / sigma_root_t
    d2 = d1 - sigma_root_t
    if kind == 'call':
        return discount * (forward * norm.cdf(d1) - strike * norm.cdf(d2))
    return discount * (strike * norm.cdf(-d2) - forward * norm.cdf(-d1))


def implied_volatility(
    premium,
    forward,
    strike,
    tau,
    rate,
    option_type,
    *,
    max_volatility=10.0,
    price_tolerance=1e-10,
):
    """Invert a premium with a bracketed solver; reject invalid or unidentifiable prices.

    The price must be strictly inside the no-arbitrage bounds. Values too close
    to either bound are rejected because they do not identify a stable finite IV.
    """
    _validate_inputs(forward, strike, tau, rate)
    kind = _option_type(option_type)
    if not math.isfinite(float(premium)) or premium <= 0:
        raise ValueError('premium must be finite and positive')
    if tau <= 0:
        raise ValueError('positive tau is required to infer implied volatility')
    if not math.isfinite(float(max_volatility)) or max_volatility <= 0:
        raise ValueError('max_volatility must be finite and positive')
    if not math.isfinite(float(price_tolerance)) or price_tolerance <= 0:
        raise ValueError('price_tolerance must be finite and positive')

    lower, upper = no_arbitrage_bounds(forward, strike, tau, rate, kind)
    tolerance = price_tolerance * max(1.0, upper)
    if premium < lower - tolerance or premium > upper + tolerance:
        raise ValueError('premium is outside Black-76 no-arbitrage bounds')
    if premium <= lower + tolerance:
        raise ValueError('premium is at or too close to discounted intrinsic; IV is unidentifiable')
    if premium >= upper - tolerance:
        raise ValueError('premium is at or too close to the upper bound; finite IV is unidentifiable')

    def residual(volatility):
        return black76_price(forward, strike, tau, rate, volatility, kind) - premium

    low = 1e-8
    high = min(0.5, max_volatility)
    while residual(high) < 0 and high < max_volatility:
        high = min(high * 2.0, max_volatility)
    if residual(high) < 0:
        raise ValueError('premium cannot be bracketed within max_volatility')
    return float(brentq(residual, low, high, xtol=1e-12, rtol=1e-12, maxiter=200))


@dataclass(frozen=True)
class Black76Greeks:
    """Per-option sensitivities; multiply by signed contracts and lot size separately."""

    forward_delta: float
    forward_gamma: float
    vega_per_unit_volatility: float
    vega_per_volatility_point: float
    theta_forward_fixed_per_calendar_day: float


def black76_greeks(forward, strike, tau, rate, volatility, option_type):
    """Return forward Delta/Gamma/Vega and calendar theta with forward held fixed.

    Vega per unit volatility is sensitivity to a 1.00 change in decimal IV.
    Vega per volatility point is sensitivity to a 0.01 IV change. Theta is the
    value change for one calendar day passing with the forward held constant.
    """
    _validate_inputs(forward, strike, tau, rate, volatility)
    kind = _option_type(option_type)
    if tau <= 0 or volatility <= 0:
        raise ValueError('positive tau and volatility are required for finite Greeks')

    root_t = math.sqrt(tau)
    sigma_root_t = volatility * root_t
    d1 = (math.log(forward / strike) + 0.5 * sigma_root_t**2) / sigma_root_t
    d2 = d1 - sigma_root_t
    discount = math.exp(-rate * tau)
    if kind == 'call':
        delta = discount * norm.cdf(d1)
        price = discount * (forward * norm.cdf(d1) - strike * norm.cdf(d2))
    else:
        delta = discount * (norm.cdf(d1) - 1.0)
        price = discount * (strike * norm.cdf(-d2) - forward * norm.cdf(-d1))
    gamma = discount * norm.pdf(d1) / (forward * sigma_root_t)
    vega = discount * forward * norm.pdf(d1) * root_t
    theta_per_year = rate * price - discount * forward * norm.pdf(d1) * volatility / (2.0 * root_t)
    return Black76Greeks(
        forward_delta=float(delta),
        forward_gamma=float(gamma),
        vega_per_unit_volatility=float(vega),
        vega_per_volatility_point=float(vega / 100.0),
        theta_forward_fixed_per_calendar_day=float(theta_per_year / 365.0),
    )
