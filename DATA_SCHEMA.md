# Stage 1 canonical import schema

CSV and Parquet are supported. Column names below are required; additional columns
are retained. Raw files are never modified. Do not invent missing metadata.
All timestamps require explicit UTC or numeric UTC offset and normalize to UTC.
`available_ts` is when an observation could first be used, not retrieval time.

| Table | Required columns |
|---|---|
| contracts | instrument_id, underlying, type, strike, expiry_ts, listed_ts, lot_size, tick_size, effective_from, effective_to, source |
| sessions | session_date, open_ts, close_ts, session_type, source |
| option_quotes / future_quotes | ts, available_ts, instrument_id, bid, ask, bid_size, ask_size, last, source |
| option_bars / future_bars | bar_start, bar_end, available_ts, instrument_id, open, high, low, close, volume, source |
| spot | ts, available_ts, underlying, last, source |
| rates | effective_ts, maturity_days, rate, source |

`underlying` is NIFTY or BANKNIFTY, `type` is CE, PE or FUT. FUT strike is 0.
Expiry and listing must be exact historical timestamps; effective intervals are
[from,to). Lot size is a positive integer; tick size is in premium points.
Vendor tick-size units require explicit conversion, never assume paise or points.
Contract identity and expiry must not be inferred from a current instrument list.
`session_date` is YYYY-MM-DD in Asia/Kolkata. Open/close use historical source
records including special sessions; no weekday-generated calendar is accepted.
Rates are annualized decimals, maturity in calendar days; negative rates are
allowed if finite. Prices/sizes/volume/OI must be finite and nonnegative.
Optional `oi` is validated if supplied. Bars must span exactly one minute.
Optional cumulative volume must be converted to per-bar volume in a documented
source mapping before canonical bar import. Quote volume anomalies and source
volume units need manual review; no automatic outlier deletion is implemented.

Keys: contract ID + effective_from; session_date; rate effective_ts + maturity;
spot underlying + ts; quote instrument_id + ts; bar instrument_id + bar_start.
Duplicate keys (including across chunks) are rejected, never arbitrarily deduped.
Ordering is checked within each original input chunk, not hash-file order.
Observations must match a valid historical contract interval and explicit session.
Available time must not precede observation/bar close. Bid/ask crossed, zero,
zero-depth and provisional >20% relative spreads are quarantined. Real large
price movements are not deleted merely for being large.

Coverage audit uses each supplied session and active contract with five-minute
checkpoints after open through close. Only known observations in that same session
are considered. Missingness reports fresh (age <=60 sec), stale, and absent separately.
This measures data presence, not IV quality. It does not validate ATM brackets,
put-call parity, monthly expiry status, rate interpolation or primary 30-day
feasibility; those need further review/Stage 2. Historical metadata and licensing
are source assertions, not independently proven by passing schema checks.

A separate source-repair step may remove byte/value-identical copies only when
all original fields agree, retaining an original-row mapping and immutable raw
input. Conflicting duplicate-key groups are rejected in full. This documented
repair produces candidate proxy data, not automatically accepted canonical input.
See JULY_PILOT_FINDINGS.md. Canonical import/audit duplicate checks remain strict.
