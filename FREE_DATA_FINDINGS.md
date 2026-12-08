# Free data acquisition — 7 December 2026

**Download succeeded. Research qualification has not passed.**

Follow-up: [JULY_PILOT_FINDINGS.md](JULY_PILOT_FINDINGS.md) records a five-session
matched-expiry derivative with logged exact-copy repair and five official daily
cross-checks. The original whole-file findings below remain preserved.

## Source and permission review

Downloaded six public files from [TradeMarkk's dataset](https://huggingface.co/datasets/thetrademarkk/india-index-options-1m)
at revision `0f4800e43e6f96cec0794369d78eb4d3c4211ef5`.
The uploader declares CC-BY-NC-4.0 and educational use; attribution is TradeMarkk /
`thetrademarkk`. [License terms](https://creativecommons.org/licenses/by-nc/4.0/).
Upstream collection method and authority to license the market observations are
not documented in the inspected card, so those remain unverified. Keep files
local for this noncommercial feasibility review; do not claim independently
confirmed provenance or redistribute the raw data.

The files contain candle prices, not executable bid/ask observations. The source
card warns of partial strike coverage. The six files total 32,650,220 bytes.
All match the SHA-256 values in the public repository's LFS metadata. A matching
hash proves download integrity, not price accuracy.

## Downloaded option coverage

| Index | Final expiry label | Rows | Observed dates | Observed days | Strikes |
|---|---|---:|---|---:|---:|
| NIFTY | 2023-06-28 | 513,731 | 2023-06-19–2023-06-28 | 8 | 102 |
| BANKNIFTY | 2023-06-28 | 317,117 | 2023-05-02–2023-06-28 | 42 | 111 |
| NIFTY | 2023-07-27 | 593,855 | 2023-07-17–2023-07-27 | 9 | 103 |
| BANKNIFTY | 2023-07-27 | 378,332 | 2023-06-27–2023-07-27 | 22 | 101 |

Both CE and PE are present. Spot files add 486,050 NIFTY rows and 486,861
BANKNIFTY rows. Their respective ranges are 2021-05-24–2026-07-02 and
2021-05-27–2026-07-02. Broad date ranges do not mean all sessions/minutes exist.
No futures, rate history, exact listing timestamps, dated lot-size intervals or
source availability timestamps came with these six files.

## Actual failures found

1. **Duplicate option keys.** Excess repeated observations are 243,033 for NIFTY
   June, 262,701 for NIFTY July and 2,483 for BANKNIFTY July. In these files, those
   excess rows are identical across every column, but every row sharing a duplicate
   key is still flagged. Raw files are unchanged; no silent deduplication occurred.
2. **Primary maturity bracket unavailable in this sample.** The two NIFTY expiry
   files have no overlapping observed dates. Therefore these four options files
   cannot supply simultaneous two-expiry 30-day IV. This is a finding about the
   downloaded subset, not proof that the full archive has no suitable brackets.
3. **Expiry identity changes through time.** The official 19 June 2023 daily F&O
   file lists June expiry as 29 June; the public file labels all rows 28 June.
   [NSE Clearing circular CMPT57291, dated 27 June](https://archives.nseindia.com/content/circulars/CMPT57291.pdf)
   documents the later change from 29 June to 28 June. The public data appears
   normalized to final expiry. Do not retrospectively use that final date as
   information available on 19 June. No automatic remapping or expiry-time
   fabrication has been applied.
4. **Time and units need verification.** The source's timezone is explicit, but
   bar-start versus bar-end convention, dissemination delay and volume units need
   independent evidence. The spot data includes observations outside a provisional
   09:15–15:29 start-time grid. That clock screen is not an authoritative calendar;
   flagged rows are retained for review, not declared fake merely from their time.

## Independent reference files acquired

Official NSE archives for 19 June and 17 July 2023 were downloaded and CRC-checked
for descriptive daily contract/range comparisons. They do not replace intraday
quotes or prove availability of each minute. Daily OHLC ranges are compared only
on exact symbol/expiry/strike/type identities. June identity failures are retained
rather than hidden by a guessed expiry correction. Volume sums are recorded but
not interpreted as matching exchange contracts without verified units. Closing
candle prices are not assumed equal to exchange daily close conventions.

## Completed audit results

The source-specific audit inspected 2,775,946 rows: 1,803,035 option rows and
972,911 spot rows. It flagged 1,048,048 rows, predominantly rows sharing duplicate
keys. No nonfinite/negative numeric values or OHLC consistency failures were
found by these checks. This does not establish source authenticity or complete
session coverage. The clock flags use a provisional screen, not an exchange calendar.

The two official daily comparisons cover 635 observed contract/day groups.
All 314 June groups lack an exact contemporaneous expiry match. All 321 July
groups match exact symbol/expiry/strike/type identity, and none has a sampled
high above or low below the official daily range. This is limited supporting
evidence for those July groups, not validation of every minute or all file history.

For 19–23 June, BANKNIFTY has unflagged same-strike CE/PE pairs at 375 minute
timestamps each day. NIFTY has 160, 216, 189, 225 and 276 respectively after all
rows with duplicate keys and clock flags are excluded. These are pairs at ANY
strike, not validated forward-ATM points. They cannot be called five complete
comparable IV sessions. No future observation was filled into a missing minute.

23 unit tests passed, covering the existing import audit and new public-sample
checks. The full real-file audit completed successfully and all generated output
hashes were verified. Files, daily/strike coverage, exact official comparisons,
flagged original rows and manifest are under reports/free_pilot_001/. The companion
run_context.json records Git revision, source/script/test hashes and test command.
The canonical accepted-input dataset remains empty; no public sample is promoted.

## Reproduce the download and audit

```sh
python3 scripts/download_free_pilot.py
PYTHONPATH=src python3 scripts/audit_free_pilot.py --out reports/free_pilot_new
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q
```

The download command reads pinned URLs and hashes in config/free_pilot_sources.json,
checks existing chunks and refuses checksum mismatches. Interrupted chunks remain
as partial files; downloads can resume. Network access is required on a new machine.
Install dependencies as documented in ACQUIRE_LOCALLY.md. Use a fresh report
output directory; existing reports are never overwritten.

The official reference downloads used these public endpoints:

```sh
mkdir -p data/source_samples/nse/daily
curl --fail --location 'https://archives.nseindia.com/content/historical/DERIVATIVES/2023/JUN/fo19JUN2023bhav.csv.zip' --output data/source_samples/nse/daily/fo19JUN2023bhav.csv.zip
curl --fail --location 'https://archives.nseindia.com/content/historical/DERIVATIVES/2023/JUL/fo17JUL2023bhav.csv.zip' --output data/source_samples/nse/daily/fo17JUL2023bhav.csv.zip
curl --fail --location 'https://archives.nseindia.com/content/circulars/CMPT57291.pdf' --output data/source_samples/nse/CMPT57291.pdf
```

The existing immutable files are already local; do not overwrite them. These
commands document how to reproduce them in a fresh checkout. Audit manifests
record exact input hashes. Generated reports and raw licensed/candidate files
remain ignored by Git.

## Other free routes actually checked

- NSE's public order/trade sample failed DNS in the sandbox; approved external
  download then failed HTTP/2, and an HTTP/1.1 retry timed out with no bytes.
  The separate trade-only sample also timed out. Public daily archives succeeded.
- Cloud Trader Pro advertises educational CSVs for both indices, but both linked
  Drive files returned NOT_FOUND to the connected Drive account. They may be
  private, deleted or require approval; public download was not established.
  No access request, message, account creation or payment was sent.
- `rissin/nse-options-intraday` explicitly identifies Upstox intraday data, while
  the provider's inspected policy prohibits redistribution. It was not downloaded
  or used as a workaround. The TradeMarkk source has different, incomplete source
  documentation; its own upstream permission is still unresolved, not assumed.

Next data question: can one common-expiry sample pass identity, duplicate,
calendar, timestamp and forward-input review? The matched-expiry pilot remains
separate from the primary 30-day series. Pricing and strategies remain out of scope.
