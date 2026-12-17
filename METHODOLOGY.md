# Research contract — Stage 0

PLAN.md is the primary specification and is preserved unchanged. Stage 0 and 1
data work is complete to the extent possible with the available sources. Stage 2
pricing primitives are checked synthetically, and a separate matched-expiry
candle-close proxy was built. Qualified IV construction is still blocked by
Stage 1. The initial repository had no code or data; Python
3.13.5 and the scientific packages are available locally. No previous equity
research was modified.

## Frozen intent, not a performance result

Use UTC storage and Asia/Kolkata session dates. IV is annualized decimal volatility;
prices are INR premium points, contract size comes from dated metadata. ACT/365
uses actual expiry timestamps. Missing evidence means unavailable, never zero IV.

Later pricing uses Black-76: D=exp(-rT), d1=(log(F/K)+sigma²T/2)/(sigma sqrt(T)),
d2=d1-sigma sqrt(T), C=D(F N(d1)-K N(d2)), P=D(K N(-d2)-F N(-d1)).
Forward must match the option expiry, using synchronized futures or validated
put-call parity F=K+(C-P)/D. No zero-carry assumption. Black-76 pricing, bounded
IV inversion, parity aggregation and Greeks are implemented in
`src/iv_arb/pricing/` and checked with fictional data. Sensitivities use forward
Delta/Gamma, Vega per decimal IV and per volatility point, and calendar-day Theta
with the forward held fixed.

The primary feature is common-expiry, forward-ATM, 30-day IV with interpolation
of total variance w=sigma²T, first in log moneyness and then expiry. The
interpolation functions are implemented and tested synthetically. A separate
matched-expiry candle-close proxy was also built; it is not an accepted real IV
table or the primary 30-day series. No extrapolation. S1=B-N; S2=B-alpha-beta*N,
with BANKNIFTY regressed on NIFTY using prior sessions only. Both use sample SD
and time-of-day buckets. Conventional S2 requires plausible I(1) series and valid
Engle–Granger evidence; stationary regression is not cointegration.

The baseline config records PLAN defaults. S2 maximum lag is declared as 12;
finite-sample calibration is deferred to Stage 3. No parameters have been selected
using outcomes. Quote spread >20% of midpoint is a provisional Stage 1 audit
flag, not a validated execution threshold. Genuine extreme moves are retained.

## Chronology and safeguards

After data qualification, sort complete sessions chronologically: floor(0.6*n)
development, next floor(0.2*n) validation, remaining test. Actual dates cannot be
assigned without data. A 5–10 session pilot tests the pipeline, not statistical
power. Daily fits use previous 20 completed sessions, minimum 15 observations
per bucket. Current session and future availability are excluded. No trades cross
sessions or split boundaries. The final test remains untouched until configuration
and split hashes are recorded. No performance evaluation has occurred.

Stage 1 audit computes availability-aware coverage only, with backward lookup
bounded by 60 seconds; it never produces IV, trading signals or fills. Exact
historical listing times, expiry times, lot-size intervals, calendar and source
permission must be supplied. Unknown listing dates must not be invented from the
first observed candle. Candles are explicitly proxy-tier data. Missing cost,
margin and capital inputs disable economic claims and execution.

## Implemented interface

`import-local`: preserve canonical CSV/Parquet bytes with provenance.
`audit`: validate registered chunks and write rejected rows, coverage and manifest.
`fetch-upstox`: one authenticated read-only, resumable metadata or one-day candle
chunk; retains native JSON, which is not automatically treated as canonical data.
Other proposed PLAN commands do not exist yet. Schema is in DATA_SCHEMA.md.

Stage 0 verification: full PLAN read; clean tracked baseline (PLAN was already
untracked); Python and package availability inspected. Open issue: no data export,
provider token or entitlement evidence was found in the repository/environment.
Next research question: can 5–10 overlapping sessions with dated contract metadata
and same-expiry forward inputs be obtained lawfully?

## Stage 1 data-repair decision DQ01

After diagnosing duplicates, a separate, provenance-preserving source step may
retain one observation only when every original field in a key group is equal.
Any conflicting key group is rejected completely. Removed source rows map to
the exact retained raw row, and no prices are changed. This is a data-integrity
repair, not threshold relaxation or strategy selection. The fixed July 17–21
matched-expiry feasibility window is separately versioned; coverage uses explicit
candle timing assumptions and does not qualify primary 30-day IV or execution.
No test/development split or market performance evaluation has been run.
