# Results — Stages 0 and 1 only

**A repaired five-session candle pilot now exists. Full qualification remains
blocked; there are no IV, signal, trade or profitability results.**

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
4. **Tests and limits.** 29 tests pass. Five daily NSE references passed CRC and
   all pilot outputs/raw input hashes were verified. Historical lot evidence and
   a dated RBI policy-rate reference were acquired. The rate is not a term curve.
   Timestamp/availability, listing/tick/expiry master, volume-unit discrepancies,
   source permission and forward/rate mapping remain unresolved. No missing
   metadata was invented. Full Stage 1 acceptance and Stage 2 remain disabled.
5. **Next research step.** Resolve those source/metadata conventions before IV
   construction. JULY_PILOT_FINDINGS.md explains the new implementation, actual
   findings, failures, tests and reproduction. The primary 30-day bracket is not
   available in the sampled files. No pricing, strategies, execution, parameter
   search or performance evaluation was implemented.
