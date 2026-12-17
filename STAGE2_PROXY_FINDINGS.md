# Stage 2 follow-up — matched-expiry candle IV proxy

**A five-session exploratory proxy produced 375 paired five-minute IV points.
Stage 1 remains unqualified; this is not the primary 30-day feature.**

## What was run

The calculation used the already-local July 17–21, 2023 candidate candle files
from the TradeMarkk public dataset, with the common July 27 expiry for both
indices. It did not download new market data. `scripts/build_july_iv_proxy.py`
reads only the hash-checked Stage 1 candidate files in `reports/july_pilot_002/`
and refuses changed input hashes or an existing output directory.

At each five-minute snapshot, the builder selects only bars available under the
declared start-time and one-second lag assumptions, with a maximum 60-second bar
age. It estimates the forward from the median same-strike call/put parity values
using candle closes, inverts selected OTM option closes with Black-76, and
interpolates variance to forward ATM. It records parity dispersion, bar gaps,
selected ATM strikes, IV solver rejections, input hashes and assumptions.

## Observed output

| Measure | NIFTY | BANKNIFTY |
|---|---:|---:|
| Five-minute checkpoints | 375 | 375 |
| IV points returned under assumptions | 375 | 375 |
| Median ATM IV proxy | 10.60% | 13.33% |
| ATM IV proxy range | 9.69–11.46% | 11.74–14.39% |

Both indices had a proxy IV at all 375 same-time checkpoints, so the output has
375 paired values. The median of the paired BANKNIFTY-minus-NIFTY proxy spread is
2.71 volatility points. This is a descriptive property of this small candle
sample under the stated assumptions, not evidence of convergence or a strategy.

## Limits

- Prices are one-minute candle closes, not synchronized bid/ask midpoints. All
  selected call/put pairs had matching one-minute bar labels (recorded maximum
  label gap: 0 seconds), but the actual last-trade times within each bar are
  unavailable and may differ.
- Bar-start labeling and availability one second after bar end are assumptions.
- The 6.50% RBI policy repo rate is a proxy, not a term-matched risk-free rate.
- The July 27 expiry time is assumed to be 15:30 IST; the historical expiry
  timestamp has not been verified.
- This is a single matched expiry with roughly 6–10 calendar days remaining. It
  does not construct the primary two-expiry 30-day IV feature.
- The uploader's declared noncommercial license and data provenance remain
  unverified. No source permission or Stage 1 qualification is claimed.
- No signals, trades, execution, costs, P&L or performance tests were run.

## Reproduction

```sh
PYTHONPATH=src python3 scripts/build_july_iv_proxy.py --out reports/july_iv_proxy_new
```

The generated folder contains `proxy_iv_features.parquet`, CSV summaries, a
paired proxy spread series, one session chart, and a manifest. The manifest
labels the output `EXPLORATORY_MATCHED_EXPIRY_CANDLE_PROXY_ONLY`, records the
input and output hashes, and keeps `stage1_qualified=false` and
`primary_30_day_feature=false`. The verified local run is
`reports/july_iv_proxy_002/` at Git revision `570b3b9`; generated folders are
local and ignored by Git.
