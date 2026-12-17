# NIFTY / BANKNIFTY intraday IV research

**Stage 1 qualification is blocked. Stage 2 has synthetic checks and an
exploratory candle-close IV proxy.** See [JULY_PILOT_FINDINGS.md](JULY_PILOT_FINDINGS.md)
for the five-session data pilot, [STAGE2_SYNTHETIC_FINDINGS.md](STAGE2_SYNTHETIC_FINDINGS.md)
for pricing tests, and [STAGE2_PROXY_FINDINGS.md](STAGE2_PROXY_FINDINGS.md) for
the proxy IV calculation and limits. Raw files remain separate from accepted
research inputs. No qualified IV series, strategy, trade simulation or
market-performance result exists.

1. Read [DATA_AUDIT.md](DATA_AUDIT.md) for actual data findings and blockers.
2. Follow [ACQUIRE_LOCALLY.md](ACQUIRE_LOCALLY.md) to import licensed historical inputs.
3. Use [DATA_SCHEMA.md](DATA_SCHEMA.md) for canonical CSV/Parquet columns.

Research contract: [METHODOLOGY.md](METHODOLOGY.md). Sources/terms:
[DATA_SOURCES.md](DATA_SOURCES.md). Tests use explicitly fictional fixtures only.

```sh
PYTHONPATH=src python3 -m iv_arb.cli audit --config config/baseline.yaml --out reports/new_audit
python3 -m pytest -q
```

An empty audit exits 2 (blocked) intentionally. Use a new output directory on each
run. It records hashes, quality failures, coverage and missingness; it does not
qualify pricing or execution. Later PLAN CLI commands are intentionally absent.
