# Results — Stage 1 qualification and Stage 2 proxy progress

**A five-session matched-expiry candle proxy exists, and Stage 2 pricing primitives
pass synthetic checks. Full data qualification remains blocked; there are no
qualified IV, signal, trade or profitability results.**

1. **Stage 0 complete.** Full PLAN.md was read and preserved. Research contract,
   baseline settings, chronological split rule, schema, dependencies and CLI scope
   were recorded. Python is 3.13.5. No parameters were selected from performance.
2. **Real free data acquired.** Six source files contain 1,803,035 option rows and
   972,911 spot rows. Published file hashes match. Source, revision and declared
   noncommercial license are recorded. Source provenance remains unverified.
   The sibling daily-equity data was inspected and remains unchanged/unsuitable.
3. **Matched-expiry pilot built.** For 17–21 July 2023 and the common 27 July expiry,
   134,725 identical copies were removed with a source-row ledger. No conflicting
   groups occurred. The derivative retains 357,087 candidate option rows and 3,750
   spot rows. All removed copies and retained values were independently matched
   back to immutable raw input. All 1,688 observed contract/day groups matched
   exact NSE identities and stayed within official daily ranges. Both indices
   have near-spot CE/PE presence at 375 common five-minute checkpoints under
   explicit bar-label/availability assumptions, not proven IV/execution coverage.
4. **Stage 2 synthetic components.** Black-76 calls/puts, price bounds, bounded
   IV inversion, median parity forwards, forward Greeks, ATM variance interpolation
   and 30-day variance interpolation are implemented and checked on fictional
   inputs.
5. **Stage 2 proxy pilot.** The existing five-session July candidate candles were
   used for a separate matched-expiry proxy. It returned 375 IV estimates per
   index and 375 paired five-minute snapshots. It uses one-minute closes, assumed
   bar availability, a policy-rate proxy and an assumed expiry timestamp. It is
   not Stage 1 qualification or the primary 30-day feature; see
   STAGE2_PROXY_FINDINGS.md.
6. **Tests and limits.** 47 tests pass, including finite-difference Greek checks,
   synthetic IV recovery and proxy-path leakage checks. Five daily NSE references passed CRC and
   all pilot outputs/raw input hashes were verified. Historical lot evidence and
   a dated RBI policy-rate reference were acquired. The rate is not a term curve.
   Timestamp/availability, listing/tick/expiry master, volume-unit discrepancies,
   source permission and forward/rate mapping remain unresolved. No missing
   metadata was invented. Qualified Stage 2 construction remains blocked.
7. **Next research step.** Resolve those source/metadata conventions before real
   IV construction. JULY_PILOT_FINDINGS.md explains the data findings and
   reproduction. STAGE2_SYNTHETIC_FINDINGS.md describes the new code and limits.
   The primary 30-day bracket is not available in the sampled files. No strategy,
   execution, parameter search or performance evaluation was implemented.
