# NIFTY / BANKNIFTY intraday IV research

**Stage 1 qualification is blocked. Stage 2 pricing components have synthetic
checks only.** See [JULY_PILOT_FINDINGS.md](JULY_PILOT_FINDINGS.md) for the
five-session candle pilot and remaining gates, and
[STAGE2_SYNTHETIC_FINDINGS.md](STAGE2_SYNTHETIC_FINDINGS.md) for implemented
pricing/feature primitives. Raw files remain separate from accepted research
inputs. No real IV series, strategy, trade simulation or market-performance
result exists. PLAN.md is the primary specification. Stage 0/1 acquisition work
is implemented; Stage 2 currently has synthetic pricing components only.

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
