# Stage 1 follow-up — five-session July candle pilot

**A reproducible candle-feasibility sample now exists. Full research qualification
remains blocked. No pricing, IV signals or trades were implemented.**

## What was implemented

The fixed sample is 17–21 July 2023, using the same 27 July expiry for both indices.
It is the secondary matched-expiry pilot allowed by PLAN.md, not the primary
30-day series. Dates and cleaning rules are recorded in config/july_pilot.json.
No strategy outcome or parameter optimization was used to select this sample.

A source repair step now removes a copy only when every original field is equal.
If any field differs for the same observation key, every row with that key is
rejected. The repair ledger maps each source row to the exact retained original
row. It never averages prices, chooses a favorable value, changes a timestamp,
fills a gap or modifies the immutable raw files. The earlier whole-file quarantine
and its reports are preserved as the original diagnosis.

The pilot builder then checks schema/clock quality, compares observed contracts
with daily official NSE reports, and measures backward-only call/put/spot presence.
Source files, configuration, scripts, code, environment, evidence and output hashes
are recorded. Historical evidence is kept separate from unknown metadata.

## Actual repair and comparison results

| Input | Rows in five-session window | Identical copies removed | Clock-screen exclusions | Candidate rows |
|---|---:|---:|---:|---:|
| NIFTY options | 301,275 | 133,723 | 182 | 167,370 |
| BANKNIFTY options | 190,928 | 1,002 | 209 | 189,717 |
| NIFTY spot | 1,890 | 0 | 15 | 1,875 |
| BANKNIFTY spot | 1,890 | 0 | 15 | 1,875 |

No conflicting observation groups were found in this window. Candidate option
rows total 357,087. All 134,725 removed copies were independently compared with
their retained raw rows and matched in every original field. All retained
candidate fields also match the referenced raw observations; only the timestamp
representation changes to UTC. All six original download hashes remain unchanged.

Official daily NSE reports were downloaded for all five dates. Across the pilot,
1,688 observed contract/day groups matched exact symbol, expiry, strike and CE/PE
identity. None had a sampled daily high above or low below the official range.
That supports these daily identities and price ranges. It does not independently
prove every one-minute value, intraday listing time, trade execution or completeness.

## Coverage under explicit assumptions

The presence audit assumes source timestamps label one-minute bar starts, and
assumes each bar is available one second after its end. These are modeling
assumptions, not observed dissemination times. The audit uses only earlier,
same-session observations whose assumed bar end is at most 60 seconds old.
The distance screen is within 2% log distance from spot, not forward-ATM validation.

| Session | NIFTY presence checkpoints | BANKNIFTY presence checkpoints |
|---|---:|---:|
| 2023-07-17 | 75/75 | 75/75 |
| 2023-07-18 | 75/75 | 75/75 |
| 2023-07-19 | 75/75 | 75/75 |
| 2023-07-20 | 75/75 | 75/75 |
| 2023-07-21 | 75/75 | 75/75 |

Both indices have same-strike CE/PE pairs bracketing spot at all 375 common
five-minute audit checkpoints under those assumptions. At least nine paired
near-spot strikes exist at each individual-index checkpoint. This is input
presence, not 375 valid IV points or proof that prices could be traded.
A provisional historical regular-hours screen excludes observations outside
09:15–15:29 start times. The five session dates are verified by daily reports;
intraday halts and exact bar conventions remain unverified.

## Additional evidence and unresolved failures

1. **Historical lot sizes obtained.** [NSE FAOP56233](https://archives.nseindia.com/content/circulars/FAOP56233.pdf)
   specifies NIFTY 50 and BANKNIFTY 15 for the July 2023 monthly contracts.
   These facts do not supply instrument listing timestamps, tick sizes or a full
   point-in-time contract master. Unknown fields remain null in the observed
   identity evidence table; first observed time is not relabeled as listing time.
2. **A dated rate reference obtained.** The [RBI announcement of 8 June 2023](https://www.rbi.org.in/scripts/FS_PressRelease.aspx?prid=55814)
   records a 6.50% policy repo rate. This is only a possible documented proxy.
   It is not a term-matched risk-free curve and has not been used for pricing.
3. **Volume needs source verification.** If volume denotes units of the underlying
   lot quantity, 1,685 candidate option rows are not multiples of the evidenced
   lot size. Under that same hypothesis, daily summed volume divided by official
   contracts times lot size ranges from 0.8833 to 1.8197, with median 1.0000178.
   The near-one median does not resolve the discrepancies. No unit conversion,
   subtraction, scaling or liquidity qualification is applied. Review rows and
   both possible unit ratios are retained in the report.
4. **Research gates stay closed.** Provider provenance/permission, exact historical
   master, expiry/session timestamps, observed availability and term-rate/forward
   mapping remain incomplete. Matching futures and bid/ask data are absent.
   Put-call parity forward estimation is Stage 2 work and remains untested. The
   sampled source cannot provide the primary two-expiry 30-day bracket. The
   manifests explicitly report stage1_qualified=false and stage2_ready=false.

## Verification and reproducibility

29 tests pass. New tests cover reversible exact-copy removal, rejection of
conflicting values or metadata, unchanged original data, no cross-session fill,
bar availability ordering, and independence from future spot changes. The full
real-file pilot completed. Output checksums, raw checksums and source-row
correspondence were verified independently after the run.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q
PYTHONPATH=src python3 scripts/build_july_pilot.py --out reports/july_review_new
```

The current complete report is reports/july_pilot_002/. It includes candidate
Parquet files, repair ledgers, rejected rows, official_crosscheck.csv,
volume_unit_review.csv, session_coverage.csv, common_presence.csv, incomplete
observed_identity_evidence.csv, copied configs and a hashed run manifest.
Independent verification is recorded in reports/july_pilot_verification_002.json.

On a fresh checkout, first follow FREE_DATA_FINDINGS.md to obtain the six pinned
public files. Acquire all five daily references with the public archive naming
pattern for 17–21 July, preserve FAOP56233.pdf and the cited RBI HTML, and verify
them against the report/evidence hashes. These data remain local and ignored.
The build refuses to overwrite an existing output directory or silently accept
changed input/evidence hashes.

## Stage-end explanation

The duplicate problem is resolved in a separate, traceable derivative dataset.
Five common sessions have encouraging price-presence and daily-range evidence.
That is progress on data feasibility, not evidence that IV converges or a trading
strategy profits. Calendar/metadata, source timestamp conventions, volume units,
source permission and forward/rate mapping still block full acceptance. The next
research step is resolving those inputs; Stage 2 and trading remain disabled.
