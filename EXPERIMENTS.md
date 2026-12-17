# Experiment ledger

| ID | Status | Evidence |
|---|---|---|
| Stage 0 | complete | METHODOLOGY.md, baseline config, DATA_SCHEMA.md |
| Stage 1 sibling feasibility | unsuitable inputs | DATA_AUDIT.md; daily equities only |
| Stage 1 empty-input audit | expected BLOCKED | reports/stage1_final/manifest.json |
| Stage 1 ingestion tests | fictional unit tests | tests/test_data.py |
| Stage 1 free acquisition | six public candle files downloaded; qualification pending | FREE_DATA_FINDINGS.md |
| Stage 1 source audit | duplicated keys and expiry/bracket issues | reports/free_pilot_001/ |
| DQ01 exact-copy repair | proven identical copies removed reversibly; conflicts rejected | JULY_PILOT_FINDINGS.md |
| July five-session feasibility | 1,688 daily identity/range groups matched; proxy-only | reports/july_pilot_002/ |
| Stage 2 pricing primitives | synthetic component checks implemented | STAGE2_SYNTHETIC_FINDINGS.md; `tests/test_pricing.py` |
| Stage 2 IV features | synthetic variance interpolation checks implemented | STAGE2_SYNTHETIC_FINDINGS.md; `tests/test_constant_maturity.py` |
| Stage 2 matched-expiry proxy | 750 per-index estimates and 375 paired snapshots; unqualified candle proxy | STAGE2_PROXY_FINDINGS.md; reports/july_iv_proxy_001/ |
| E00 real pricing pilot | blocked/not started | no qualified matched intraday options inputs |
| E01–E04 | not started | require qualified data and completed prior stages |

No performance-based alternatives, tuned parameters or market experiments exist.
