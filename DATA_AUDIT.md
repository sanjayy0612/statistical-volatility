# Stage 1 data audit — 2026-12-07

**BLOCKED: no validated historical intraday options pilot is available.**

Update: six free public candle files have now been downloaded and inspected.
See [FREE_DATA_FINDINGS.md](FREE_DATA_FINDINGS.md). They remain quarantined; the
canonical accepted-input table below still has zero rows. A later controlled
matched-expiry candle pilot is documented in [JULY_PILOT_FINDINGS.md](JULY_PILOT_FINDINGS.md). The initial absence
report below describes the state before this additional source search.
Tooling is implemented and tested. Stage 1 data acceptance has NOT passed.
No IV series, stationarity results, trades, P&L, Sharpe or profitability conclusions
exist. Stage 2 and later stages were not implemented.

## Actual input coverage

| Index | Intraday options | Expiries/strikes | Futures | Bid/ask | Pilot sessions |
|---|---:|---|---|---|---:|
| NIFTY | 0 accepted rows | none | none | none | 0 |
| BANKNIFTY | 0 accepted rows | none | none | none | 0 |

Historical listing/expiry timestamps, dated lot-size/tick-size metadata,
INR rates and a session calendar with open/close times are absent from accepted
inputs. Raw public spot candles are now available but remain unqualified. Costs/margins
are absent. Missing-session and stale-quote rates are **unknown**, not 0%: there
is no intraday feed or applicable complete calendar to establish denominators.
No bid/ask observations were supplied. Public candle duplicates and clock flags
are now recorded separately by the free-sample audit.
Unavailable inputs are not evidence that a provider lacks them.

## User-requested sibling verification

Read-only inspection used `../statistical_arbitrage/data` (the actual folder name).
No data was modified or copied into canonical option tables. Sources were reviewed
in its DATA_SOURCES.md and DATA_QUALITY_AUDIT.md; the newer NSE release and the
older Yahoo panel were distinguished. These are source records, not independent
licensing confirmation.

| File | Rows | Symbols | Date range | Suitability |
|---|---:|---:|---|---|
| nifty_ohlcv.parquet | 61,376 | 50 | 2021-12-06–2026-12-04 | daily equity OHLCV; unsuitable |
| reconciled/nse_v1_20261207/official_raw.parquet | 61,626 | 50 | same range | daily equity OHLCV; unsuitable |
| reconciled/nse_v1_20261207/analysis_prices.parquet | 52,939 | 43 | same range | adjusted daily equity subset; unsuitable |
| reconciled/nse_v1_20261207/original_comparison.parquet | 61,676 | 50 | same range | equity reconciliation table; unsuitable |
| nifty_pairs.duckdb / daily_bars | 61,376 | 50 | same range | duplicate daily equity panel; unsuitable |

Inventory hashed 1,263 CSV/Parquet/ZIP/DuckDB files: 4 Parquet files, 17 CSV files,
1 database and 1,241 daily archives. All archives passed CRC verification.
642 archive headers use the legacy cash-equity bhavcopy schema. The 599 newer
archives use a shared schema that includes derivatives column names, but checking
contents found **zero populated option-type rows and zero populated expiry rows**.
All 1,905,387 rows in those newer archives identify segment CM and type STK.
Thus merely finding an `OptnTp` column would have been misleading.
The verified_sessions.csv contains dates only; no session open/close times. It
may inform later calendar cross-checking but is not an F&O session calendar.

Daily prices of NIFTY constituent stocks are not option premiums on the NIFTY
or BANKNIFTY index. IV cannot be recovered from them. Their earlier equity tests
and findings cannot establish an options relationship. The source audit records
older equity data anomalies; re-auditing equity quality is outside this task.

Reproduce file hashes, schemas, archive integrity and modern option-column checks:

```sh
python3 scripts/inspect_sibling_data.py --data ../statistical_arbitrage/data --out reports/sibling_review_new
```

Initial evidence is under reports/sibling_verification/ (private, ignored).
Database inspection used the sibling project's installed DuckDB in read-only mode:

```sh
../statistical_arbitrage/.venv/bin/python -B -c 'import duckdb; c=duckdb.connect("../statistical_arbitrage/data/nifty_pairs.duckdb",read_only=True); print(c.execute("SHOW TABLES").fetchall()); print(c.execute("DESCRIBE daily_bars").fetchall()); print(c.execute("SELECT count(*),min(date),max(date),count(distinct symbol) FROM daily_bars").fetchall())'
```

## Implemented checks and remaining limits

Imports retain immutable original bytes, SHA-256 hashes and source/permission/
timestamp/volume declarations. CSV and Parquet work without DuckDB. Audit checks
schema, finite/nonnegative values, OHLC consistency, duplicates, order, quote
spread/depth, historical contract intervals, session membership and availability.
Rejected rows remain in reports with reasons; originals remain in raw storage.
Coverage lists instruments, index, expiry, strike, type, time range and source.
Missingness counts fresh/stale/absent observations by session and contract,
using only observations available by each checkpoint and never another session.
Reports refuse overwrite and record input/config/code hashes, environment and Git.

Import declarations do not prove historical correctness or legal entitlement.
No real provider mapping has been tested. Quote persistence does not prove a
quote was actionable. One-minute candles cannot prove historical bid/ask.
Volume anomalies and metadata identity need source-specific review. Common expiry,
ATM strike brackets, reliable parity, rate interpolation and the complete 5–10
session pilot are not yet qualified. No automatic IV or trading gate is enabled.

The optional Upstox adapter implements only read-only native metadata or one-day
one-minute candle chunks, with checksum-verified resume. Its request/cache logic
has mocked tests; **no authenticated request or real retention test was run**.
Native JSON needs verified mapping plus supplemental historical metadata before
canonical import. NSE licensed feed reconstruction is unimplemented.

## Stage-end findings and next step

Stage 0: research contract, mathematical intent, defaults, chronological split
rule, schema, dependencies and implemented CLI recorded. Actual split dates
remain undefined because no eligible sessions exist. PLAN.md remains unchanged.

Stage 1: local import, audit, native read-only acquisition path and reproducible
sibling inspection implemented. Real acquisition remains blocked. Tests are
fictional unit fixtures only; see RESULTS.md for executed results. No primary
threshold was relaxed and no performance optimization was attempted.

Current next step: resolve the remaining evidence gaps in JULY_PILOT_FINDINGS.md.
The free sample now has a traceable five-session derivative and five official
daily cross-checks, but has not passed full research qualification. An existing authorized broker/vendor source remains
an optional way to fill missing historical metadata and forward evidence.
Do not send credentials. No options sample is accepted merely because it is free.
