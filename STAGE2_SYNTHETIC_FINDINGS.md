# Stage 2 progress — synthetic pricing components

**The pricing and feature primitives are checked on synthetic inputs. A later
matched-expiry candle proxy is documented separately; qualified IV remains
blocked by the Stage 1 data gates.**

## Implemented

- European Black-76 call/put prices and discounted no-arbitrage bounds.
- Implied volatility inversion with `scipy.optimize.brentq`; premiums outside
  bounds, at intrinsic, or too close to a bound fail closed.
- Forward Delta, forward Gamma, Vega per decimal IV and per one volatility point,
  and calendar-day Theta with the forward held fixed.
- A median put-call-parity forward estimate with median absolute deviation and
  pair count for audit.
- ATM total-variance interpolation across log-moneyness and 30-day total-variance
  interpolation between two expiry maturities. Both reject extrapolation.

The functions consume validated inputs. They do not select contracts, certify
quote synchronization or liquidity, confirm common expiry identities across the
two indices, interpolate a rate curve, or produce a real `iv_features` dataset.
Those tasks need qualified historical metadata and data. No synthetic value is
presented as a market observation.

## Verification

The pricing module uses SciPy, which is in the `research` optional dependency
group. Install it with `python3 -m pip install -e '.[research,test]'` before
running the full Stage 2 test suite.

Tests use fictional Black-76 prices and known volatilities. They cover call/put
IV recovery, no-arbitrage and unidentifiable-price rejection, parity robustness,
finite-difference checks for the Greeks, ATM interpolation, constant-maturity
variance and missing-bracket rejection. Test totals and full-suite status are
recorded in `RESULTS.md`.

## Stage status

This completes a synthetic component check for part of Stage 2. It does not pass
the Stage 1 data qualification gate or complete Stage 2. Qualified pricing and
the canonical `iv_features.parquet` remain disabled. The later proxy table and
chart are separate, exploratory outputs in `reports/july_iv_proxy_001/`.
Strategy signals and trade evaluation remain disabled. Continue with the
unresolved evidence listed in `JULY_PILOT_FINDINGS.md` and `ACQUIRE_LOCALLY.md`
before empirical research.
