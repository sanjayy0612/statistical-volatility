# Acquire/import a real pilot

Start with 5–10 complete overlapping sessions for both NIFTY and BANKNIFTY.
Request near-ATM CE/PE across the same two monthly expiries bracketing 30 days,
matching-expiry futures, spot, dated contract master, session calendar and rates.
Quotes with sizes are preferable. One-minute candles support a proxy tier only.
Do not copy daily equity prices from the sibling project into the option tables.

## 1. Set up the local environment

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m pytest -q
```

Exact direct dependency versions are pinned in pyproject.toml. Each audit records
actual package versions. No DuckDB is needed. Without installation, use
`PYTHONPATH=src python3 -m iv_arb.cli ...` with the same arguments below.

## 2. Import documented local exports (working canonical path)

Convert vendor exports to DATA_SCHEMA.md without filling unknown facts. Write a
local JSON provenance file containing these four **nonempty** fields, replacing
all explanatory text with true statements:

```json
{
  "source": "your actual provider identifier, matching the table source column",
  "permission": "your actual research-use permission or entitlement reference",
  "timestamp_convention": "actual timestamp and availability convention, plus mapping details",
  "volume_semantics": "actual units and per-bar/cumulative treatment; not applicable for metadata"
}
```

```sh
.venv/bin/python -m iv_arb.cli import-local --table contracts --file /absolute/path/contracts.csv --provenance /absolute/path/provenance.json
.venv/bin/python -m iv_arb.cli import-local --table sessions --file /absolute/path/sessions.csv --provenance /absolute/path/provenance.json
.venv/bin/python -m iv_arb.cli import-local --table option_quotes --file /absolute/path/options.parquet --provenance /absolute/path/provenance.json
.venv/bin/python -m iv_arb.cli import-local --table future_quotes --file /absolute/path/futures.parquet --provenance /absolute/path/provenance.json
.venv/bin/python -m iv_arb.cli audit --config config/baseline.yaml --out reports/pilot_001
```

Use option_bars/future_bars for candles and import spot/rates similarly. Import
one date/contract chunk at a time. Repeating identical bytes and provenance is
idempotent. A conflicting provenance record or raw hash fails closed. Import
preserves bytes; it does not certify correctness. Run audit after importing.
Do not overlap chunk keys: audit quarantines all duplicate observations.

Audit creates accepted Parquet, rejected CSV with reasons, quality.csv,
coverage.csv, missingness.csv and manifest.json with input/config/code hashes,
Git revision and environment. Output directories cannot be overwritten. Exit 2
means blocked, 1 means command error, 0 means report generated requiring review,
never proof of research qualification. No suitable data yields empty tables,
not fake observations. Keep private raw/provider responses and generated reports
out of Git. Only non-sensitive aggregate summaries should be committed.

## 3. Optional Upstox read-only probe if already entitled

Set UPSTOX_ACCESS_TOKEN locally through your secret manager or shell. Do not paste
it into chat or code. The CLI does not load .env automatically and never prints
the token. Confirm your private research permission and eligible plan first.
Obtain the historical underlying key/expiry from the provider, not a guess.

```sh
.venv/bin/python -m iv_arb.cli fetch-upstox --kind expiries --key 'YOUR_PROVIDER_UNDERLYING_KEY' --date 2026-12-01
.venv/bin/python -m iv_arb.cli fetch-upstox --kind options --key 'YOUR_PROVIDER_UNDERLYING_KEY' --date 2026-11-24
.venv/bin/python -m iv_arb.cli fetch-upstox --kind futures --key 'YOUR_PROVIDER_UNDERLYING_KEY' --date 2026-11-24
.venv/bin/python -m iv_arb.cli fetch-upstox --kind candles --key 'EXACT_EXPIRED_INSTRUMENT_KEY_FROM_RESPONSE' --date 2026-11-20
```

Dates above show argument syntax, not verified contract expiries. For expiries,
--date is syntactically required but not sent to the endpoint. For metadata it is
an expiry date; for candles it selects exactly one historical session. Repeat
serially for each required index/contract/day. The request key supports resuming;
saved raw JSON is hash-checked before reuse. Empty success responses stay visible.
HTTP failures stop and do not log response bodies. No order endpoints exist here.

Native JSON remains in provider_raw with provider_registry records. It is NOT
silently imported. Candle response indices are timestamp/open/high/low/close/
volume/OI. Verify bar-start convention, define bar_end=bar_start+1 minute and a
conservative available_ts no earlier than close. Historical real availability
may be unknown: declare the assumption and limit later claims accordingly.
Upstox metadata alone may not provide exact historical listing timestamps or
lot-size intervals. Obtain exchange/vendor evidence; do not invent those fields.
A provider-specific automatic normalizer is deferred until a real sample can
be verified. Use the canonical import path once the mapping is documented.

Network failures: rerun the identical command in a network-enabled local terminal.
401/403: verify local token and entitlement; 429: wait for the documented rate
window before retrying. No automatic credential discovery or access bypass.

## 4. Free public candle sample now available

Six files have been downloaded, with pinned hashes in config/free_pilot_sources.json.
Run `python3 scripts/download_free_pilot.py` to verify cached files or reproduce
the free download. Run `PYTHONPATH=src python3 scripts/audit_free_pilot.py --out reports/free_review_new`
for a fresh source-specific audit. This path never promotes files to canonical
accepted research inputs. Read FREE_DATA_FINDINGS.md for license attribution,
duplicate/expiry failures and missing evidence. No broker account is needed for
these files.

## 5. Audited five-session matched-expiry derivative

See JULY_PILOT_FINDINGS.md for actual results. Preserve daily NSE F&O references
for 17–21 July 2023 under data/source_samples/nse/daily and the historical lot
circular/RBI page described there. The evidence hashes are in config/july_evidence.json.
Run `PYTHONPATH=src python3 scripts/build_july_pilot.py --out reports/july_review_new`.
The fixed config is config/july_pilot.json. This command removes exact copies
with a ledger, rejects conflicts, checks daily identities/ranges and reports
backward-only presence under explicit assumptions. It produces candidate data
only. A separate exploratory candle-close IV proxy is described in
STAGE2_PROXY_FINDINGS.md; it does not qualify the data or enable signals/trading.
