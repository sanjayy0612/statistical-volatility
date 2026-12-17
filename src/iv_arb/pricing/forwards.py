"""Forward estimation helpers for synchronized call/put observations."""

from dataclasses import dataclass
import math
from statistics import median


@dataclass(frozen=True)
class ForwardEstimate:
    forward: float
    median_absolute_deviation: float
    pair_count: int


def parity_forward(pairs, tau, rate):
    """Estimate a forward as the median of synchronized call/put parity forwards.

    ``pairs`` is an iterable of ``(strike, call_mid, put_mid)`` tuples. The caller
    must ensure quotes are synchronized, valid, liquid, and from the same expiry.
    Dispersion is returned for audit; no arbitrary dispersion cutoff is applied.
    """
    if not math.isfinite(float(tau)) or tau <= 0:
        raise ValueError('tau must be finite and positive')
    if not math.isfinite(float(rate)):
        raise ValueError('rate must be finite')
    values = []
    discount = math.exp(-rate * tau)
    for pair in pairs:
        if len(pair) != 3:
            raise ValueError('each parity pair must contain strike, call_mid, and put_mid')
        strike, call_mid, put_mid = map(float, pair)
        if not all(math.isfinite(value) for value in (strike, call_mid, put_mid)):
            raise ValueError('parity inputs must be finite')
        if strike <= 0 or call_mid <= 0 or put_mid <= 0:
            raise ValueError('strike and option mids must be positive')
        values.append(strike + (call_mid - put_mid) / discount)
    if not values:
        raise ValueError('at least one synchronized call/put pair is required')
    estimate = median(values)
    if estimate <= 0:
        raise ValueError('parity estimate is not a positive forward')
    mad = median(abs(value - estimate) for value in values)
    return ForwardEstimate(float(estimate), float(mad), len(values))
