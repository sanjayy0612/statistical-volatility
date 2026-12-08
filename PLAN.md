# PLAN.md — Nifty & Bank Nifty Intraday Volatility Statistical Arbitrage

**Project status:** Proposed research plan; no market results or profitable strategy established.
**Assignment:** Design two intraday statistical arbitrage strategies on Nifty and Bank Nifty implied volatilities using z-score and cointegration approaches.
**Audience:** Codex, project implementer, and research reviewer.

## 1. Objective and scope

Build a reproducible Python research system that tests whether temporary relative implied-volatility (IV) deviations between NIFTY 50 (`NIFTY`) and NIFTY Bank (`BANKNIFTY`) predict subsequent intraday convergence and whether that prediction can be converted into executable, risk-controlled options trades after costs.

Implement two distinct strategies on the same data, execution engine and evaluation periods:

- **S1 — Direct IV spread mean reversion:** z-score of BANKNIFTY IV minus NIFTY IV.
- **S2 — Cointegration-based IV spread mean reversion:** z-score of the residual from a historically fitted relationship between BANKNIFTY IV and NIFTY IV, with a valid cointegration eligibility gate.

The first strategy is the simple baseline. The second tests whether estimating the relationship adds value. Neither strategy is assumed to work. If IV levels do not satisfy cointegration assumptions or no valid relationship is detected, S2 must abstain and report that result. A stationary-series regression alternative may be reported separately, not relabeled as cointegration.

This is a **separate assignment** from the Nifty 50 equity pairs project. Reuse tested utilities for statistics, provenance and reporting where appropriate, but do not assume equity price data or equity short-selling rules are suitable for index options. Do not overwrite the earlier project's results. No live trading, order placement, leverage recommendation or deployment to a broker is in scope.

### Research questions

1. Is the direct IV spread mean-reverting on an intraday horizon?
2. Does a fitted long-run relationship provide a more stable residual and better predictive performance than a direct spread?
3. Does either signal predict convergence within a tradable holding period?
4. Does a volatility-focused options portfolio realize an economic edge after execution costs, hedging, margin and risk constraints?
5. Under which conditions do the strategies fail (expiry proximity, liquidity, market shocks, time of day, relationship changes)?

Questions 1–4 are core deliverables. Question 5 is a descriptive investigation, not permission to optimize dozens of filters.

## 2. Ground rules for Codex

- Inspect the repository first. Preserve existing work. Implement the smallest useful module first and run tests at each stage.
- Use actual observations only for real-market results. Synthetic data is permitted solely for clearly labeled tests and simulations.
- Record all assumptions, data sources, input hashes, configuration, package versions, random seeds and Git revision. Never commit credentials or licensed raw market data.
- Do not infer IV from index OHLC alone. Do not substitute India VIX for BANKNIFTY IV. Do not treat a change in IV points as a rupee profit.
- Prevent future data leakage in instrument selection, quote joins, interpolation, normalization, stationarity testing, regression, execution and risk decisions.
- Do not repeatedly relax thresholds or change the model until a profitable result appears. Freeze the primary specification before inspecting its performance. Log every alternative.
- Implement explicit no-trade states. Insufficient data, invalid quotes, failed model assumptions and missing margin inputs are legitimate blockers.
- Report unsuccessful and inconclusive findings as prominently as successful ones.
- No deep learning, LLM agents, dashboards, distributed services or live execution in the MVP.

## 3. Data acquisition — first and most important milestone

### 3.1 Target dataset

Collect a small pilot of 5–10 complete sessions to verify ingestion and IV construction. Then target at least 12 consecutive months of overlapping history for both indices; 24 months is preferable if accessible and licensed. These are research targets, not promises of availability or adequate statistical power. Use raw tick or one-minute observations; derive synchronized five-minute research snapshots.

Required data:

| Data | Required fields | Purpose |
|---|---|---|
| Historical options | timestamp, instrument ID, index, expiry timestamp, strike, CE/PE, premium; bid/ask and sizes preferred | IV estimation and executable prices |
| Option candles (if quotes unavailable) | OHLC, volume, OI if available, bar start/end | Exploratory IV and execution proxy only |
| Index spot | timestamp, index, level | Sanity checks, context, spot-based fallback |
| Index futures | timestamp, instrument ID, expiry, bid/ask or OHLC | Forward estimate and delta-hedging P&L |
| Contract master | listing date, expiry, strike, type, effective lot size, tick size | Historical instrument selection and contract quantities |
| Trading calendar | session date, open/close, holidays, special sessions | Correct time-to-expiry and intraday flattening |
| Rates | timestamp/effective date, annualized INR rate, maturity, source | Discount factor; document interpolation and fallback |
| Execution costs and margins | effective date, fee schedule, margin methodology and available snapshots | Realistic net P&L and capital feasibility |

Quotes and actual contract history matter more than sheer history length. A verified short sample is preferable to a long unreliable dataset.

### 3.2 Source priority

1. NSE historical F&O order/trade data (licensed/subscription): evaluate coverage, cost and whether order-book quotes can be reconstructed from the feed specification.
2. Broker or licensed vendor with expired-option and futures history. Upstox documents expired-contract and historical-candle endpoints; access may require a paid plan. Verify actual retention, granularity, timestamp conventions, request limits, contract coverage and terms with a small probe. Candle data is not historical bid/ask data.
3. User-provided local CSV/Parquet exports with documented provenance and permission. Public datasets may be explored only after checking licensing, integrity and coverage; cross-check against official sources.
4. NSE daily F&O reports can verify contract identity and daily aggregates, not reconstruct intraday quotes or IV by themselves.

Do not scrape restricted endpoints, bypass access controls, purchase subscriptions or ask for credentials to be pasted into code. Use environment variables and `.env.example`; secrets remain local. If sandbox networking fails, provide exact local commands and an import adapter. Do not fabricate substitute observations.

### 3.3 Acquisition acceptance criteria

Produce `DATA_AUDIT.md` and a coverage report listing source, actual date range, each index, option expiry and strike coverage, futures availability, quote versus candle availability, missing sessions, stale quotes, data-quality failures and licensing/access limitations. Download in resumable date/contract chunks; maintain immutable raw files and checksums.

If only IV observations exist, run signal-level research only. If only option candles exist, label all simulated fills as approximations and stress-test assumed spreads/slippage. If no matched historical intraday options data exists, stop empirical market claims and complete only the synthetic research harness.

## 4. Data model and preprocessing

Store timestamps in UTC with an explicit `Asia/Kolkata` session mapping. Use exchange-local dates for session and expiry calculations. Distinguish observation time from availability time and candle-open time from candle-close time. Use integer contract quantities, INR and index premium points, annualized IV in decimal units internally (`0.20 = 20%`), and explicit volatility percentage points in reports (`0.01 = 1 pp`).

Suggested canonical tables:

```text
contracts(instrument_id, underlying, type, strike, expiry_ts, listed_ts,
          lot_size, tick_size, effective_from, effective_to, source)
option_quotes(ts, available_ts, instrument_id, bid, ask, bid_size, ask_size,
              last, volume, oi, source, quality_flags)
option_bars(bar_start, bar_end, available_ts, instrument_id, open, high, low,
            close, volume, oi, source)
underlying_quotes(ts, available_ts, instrument_id, underlying, bid, ask, last)
sessions(session_date, open_ts, close_ts, session_type)
rates(effective_ts, maturity_days, rate, source)
iv_surface(ts, underlying, expiry_ts, strike, type, forward, tau, iv,
           delta, gamma, vega, theta, quality_flags)
iv_features(ts, nifty_iv, banknifty_iv, direct_spread, expiry_brackets,
            weights, quality_flags, available_ts)
```

Validate finite nonnegative prices and sizes, positive strikes, OHLC consistency, unique keys, crossed/zero/wide quotes, listing and expiry dates, timestamp order, correct contract master joins and volume anomalies. Interpret cumulative volume according to the source. Never delete genuine large movements simply because they are inconvenient. Preserve rejected rows and reasons.

Use backward as-of joins only, bounded by a maximum quote age. Suggested initial maximum age: 60 seconds for quotes; verify actual sampling frequency and report missingness. At five-minute grid times, use only observations available at or before the grid time. Do not forward-fill across sessions, expiry changes or long gaps. Do not fill missing IV with a later observation. Use explicit per-session calendars; do not hard-code contemporary lot sizes, weekly availability or historical closing times.

## 5. IV and Greeks engine

### 5.1 Pricing model

Use a European forward-based Black-76 formulation for index options with the forward to the **option's own expiry**, under the usual deterministic-rate/forward assumptions. Obtain that forward from a synchronized matching-expiry futures quote if available, or infer it from contemporaneous liquid call/put pairs using put-call parity. Do not substitute a mismatched futures maturity without a documented carry model.

For discount factor `D = exp(-r*T)`, forward `F`, strike `K`, annualized volatility `sigma` and time to expiry `T` in ACT/365 years:

```text
d1 = [ln(F/K) + 0.5*sigma^2*T] / (sigma*sqrt(T))
d2 = d1 - sigma*sqrt(T)
C = D*[F*N(d1) - K*N(d2)]
P = D*[K*N(-d2) - F*N(-d1)]
F_parity = K + (C-P)/D
```

`N` is the standard normal CDF. Estimate the parity forward robustly across near-ATM valid pairs and record dispersion. If neither matching futures nor reliable parity is available, a documented spot Black-Scholes-Merton model with dividend yield/carry may be a separately evaluated fallback. Never silently assume carry is zero.

Use synchronized bid/ask midpoints for feature estimation; use observed trade/candle closes only in a separate proxy-data tier. Compute the implied volatility by solving `model_price(sigma) - observed_premium = 0` with a bracketed solver (`scipy.optimize.brentq`). Check discounted intrinsic and upper bounds before inversion: call bounds `D*max(F-K,0)` and `D*F`; put bounds `D*max(K-F,0)` and `D*K`. Flag prices outside the bounds or numerically unidentifiable near intrinsic; do not clamp invalid quotes into valid IV. Record solver failures and repricing error. Use the actual exchange expiry timestamp, not integer days alone.

### 5.2 Greeks

Compute forward Delta, Gamma, Vega, calendar Theta and optionally Rho with explicit units. For a call, forward Delta is `D*N(d1)`; for a put, `D*(N(d1)-1)`. Forward Gamma is `D*phi(d1)/(F*sigma*sqrt(T))`; Vega per unit decimal volatility is `D*F*phi(d1)*sqrt(T)`. `phi` is the standard normal density. Vega per one percentage point is the latter divided by 100. Theta must state whether forward or spot is held fixed and whether units are per calendar day. Validate analytical Greeks against finite differences. Multiply by historical lot size and signed lots when reporting position risk. Use hedge ratios consistent with the price variable used for Delta; a spot Delta is not interchangeable with a forward Delta.

A model's Greeks are local sensitivities, not exact future option P&L. Use observed option prices for the actual simulation.

## 6. Construct comparable IV time series

Comparing arbitrary strikes or weekly NIFTY IV with monthly BANKNIFTY IV can manufacture a false spread. Use a common, forward-ATM, constant 30-calendar-day maturity as the primary signal. It is an ATM implied-volatility measure, **not** the India VIX methodology or a model-free variance index.

For each index at each eligible snapshot:

1. Find two common listed monthly expiry dates that bracket 30 calendar days. Require at least two calendar days remaining on the short expiry (initial research guard); both indices must have usable contracts. If the bracket is unavailable, mark the snapshot missing; no extrapolation.
2. Estimate the forward separately for each index and expiry. Choose nearby strikes bracketing forward moneyness `k=ln(K/F)=0`. Enforce a predefined maximum absolute log-moneyness of 0.02 initially; require liquid valid quotes. Prefer OTM put IV below the forward and OTM call IV above it; exact ATM may average valid call and put IVs. Check call/put agreement at comparable strikes.
3. Interpolate total variance `w=IV^2*T` between adjacent strikes in log-moneyness to obtain ATM variance for each expiry. Record chosen strikes and weights. Do not extrapolate from a distant strike.
4. Interpolate total variance between the two expiries to a 30-day target:

```text
T_star = 30/365
lambda = (T2-T_star)/(T2-T1)
w_star = lambda*w1 + (1-lambda)*w2
IV_30d = sqrt(w_star/T_star)
```

5. Pair the synchronized NIFTY and BANKNIFTY 30-day IVs. Save expiry brackets, weights, forwards, component IVs, quote ages, coverage and failures. Flag calendar-variance anomalies for audit rather than silently forcing them monotone.

If the same two dates cannot be used for both underlyings, the primary snapshot is unavailable. A simpler matched-monthly-expiry ATM model may be a predeclared secondary pilot (same expiry for both indices, no mixing of DTE cohorts; avoid contract-roll discontinuities), but its results must be distinguished from the 30-day series. Start the pilot there if the full 30-day bracket cannot be acquired; do not swap the primary model after seeing P&L.

Validate using synthetic Black-76 quotes of known IV, expiry interpolation tests, common-timestamp coverage and inspection of real IV curves. India VIX may serve only as an external NIFTY-side contextual cross-check, not a substitute for the two constructed series.

## 7. Shared research protocol and defaults

The following are proposed, predeclared initial defaults, not empirical optimums. Save them in a versioned config. Use complete sessions and identical comparable samples for the two strategies; separately report S2 eligibility and coverage.

| Parameter | Initial value |
|---|---|
| Research snapshot | 5 minutes |
| IV maturity | 30 calendar days |
| Formation lookback | Previous 20 completed trading sessions |
| Z-score normalization | Prior sessions, same five-minute time-of-day bucket |
| Minimum observations per time bucket | 15 out of the last 20 sessions |
| Entry | First threshold crossing at +2 or -2 |
| Mean exit | Cross zero or enter absolute z <= 0.25 |
| Spread stop | Adverse z reaches magnitude 3.5 in entry direction |
| Maximum holding | 60 elapsed minutes within a session |
| New entry window (normal day) | 09:30–14:00 IST, additionally respect session close minus 90 min |
| Flatten target (normal day) | 15:15 IST or 15 min before actual session close, whichever earlier |
| Re-entry | Must return within entry band before another crossing; no same-snapshot flip |
| Concurrent pair positions | 1 per strategy; independent backtests |
| Execution | First eligible observed quote after signal, within next 5 min; bar proxy uses next bar open |
| Main split | First 60% of complete sessions development; next 20% validation; last 20% untouched test |
| Training refit | Daily before trading using completed prior sessions only |
| Random seed | 20261207 |

Use the actual session calendar for special sessions, exclude sessions without sufficient regular-time coverage by a predeclared calendar rule, and never carry a position overnight by design. A failed forced exit is a risk/feasibility failure, not permission to invent a closing fill. No entry when remaining session time cannot accommodate execution and holding controls.

Freeze the model, normalizer, eligibility rules and strategy configuration for each trading session. Allow rolling refits using data actually available before later sessions, including prior test-session observations if this was predeclared; do not use test outcomes to alter methodology. Warm-up may use earlier data without counting it as test P&L. No open trades cross split boundaries. Log split dates and config hash before viewing test results. If the dataset has already been extensively inspected, call it exploratory and reserve genuinely later data for confirmation.

## 8. Strategy S1 — Direct IV spread z-score

### Hypothesis

Temporary deviations in the relative volatility of the two indices may converge within an intraday horizon.

Use IV decimals, with `B=IV_BANKNIFTY`, `N=IV_NIFTY`:

```text
S1(t) = B(t) - N(t)
mu1(bucket) = mean of S1 at the same time bucket in previous 20 sessions
sd1(bucket) = sample standard deviation of the same observations
z1(t) = (S1(t) - mu1(bucket)) / sd1(bucket)
```

Exclude the current session from normalization. Reject insufficient bucket counts and near-zero/nonfinite standard deviations (declare a numerical floor, initially 0.0001 IV decimal, then document sensitivity). S1 does not require formal cointegration, but test whether its spread exhibits historical mean-reversion and whether entries predict future convergence. Report stationarity diagnostics without turning them into new entry filters post hoc.

- Upward crossing of +2: short the BANKNIFTY volatility exposure, long NIFTY volatility exposure (short spread).
- Downward crossing of -2: long BANKNIFTY volatility exposure, short NIFTY volatility exposure (long spread).
- Exit according to Section 7; do not add positions to an adverse move. Use a prior valid same-session z-score to establish a crossing; do not fabricate overnight crossings. Log missed opportunities separately.

The model is based on relative IV, not on directional index forecasts. Equal rupee option quantities are not equal volatility exposure; size via Vega (Section 10).

## 9. Strategy S2 — Cointegration-based IV residual z-score

### Hypothesis

The volatility levels may share a stochastic long-run relationship; adjusting the relative spread for its fitted slope may improve convergence signals.

### 9.1 Eligibility and statistical validity

On each formation period, use synchronized five-minute IV levels, preserving actual timestamps and session boundaries. The primary conventional Engle–Granger procedure assumes both series are approximately I(1). IV often appears stationary or regime-dependent, so this is a genuine feasibility gate.

- Test both level series and within-session first differences with ADF and complementary KPSS diagnostics; use a predeclared constant specification, AIC lag selection with a documented finite maximum, and 5% significance. Report raw statistics, p-values, lags, warnings and sample size. Never interpret non-rejection of a unit root as proof of I(1).
- Address intraday seasonality and overnight discontinuities explicitly. Conventional Engle–Granger operates on a sequence of paired levels in trading-time order. Do not silently treat the overnight gap as five minutes; document the session concatenation assumption. Use only complete contiguous common-session grids for the formal test (no internal missing bars; require at least 15 complete formation sessions). Show sensitivity using one fixed time snapshot per day on a longer historical window and simulations with session gaps. Daily aggregation is diagnostic, not a substitute for the intraday signal.
- Use a calibrated synthetic experiment with trading-session structure, autocorrelation, seasonality, independent walks, genuinely cointegrated series and structural breaks. Check finite-sample false positives and detection power; do not treat textbook p-values as exact under this sampling design. Repeated daily fits are dependent, not independent discoveries.
- If both series are plausibly I(1) under the declared rule (ADF level non-rejection and difference rejection; KPSS level rejection and difference non-rejection for both, with conflicts marked inconclusive), run `statsmodels.tsa.stattools.coint(B, N, trend='c', autolag='aic', maxlag=declared_limit)` with the correct cointegration p-value distribution. Use p < 0.05 as the initial gate. If assumptions are not supported, S2 produces no trade. Record how many days fail each gate.
- If both IV levels are I(0), an OLS residual mean-reversion strategy can be useful, but label it **S2-R (stationary regression residual), exploratory**; it is not evidence of cointegration and does not replace the required S2 result. If integration orders differ or remain uncertain, abstain from claiming conventional cointegration.
- Do not import the equity project's four short-subwindow mandatory significance gate. Report coefficient stability, residual shifts and half-life descriptively. The earlier project's simulations showed low power for that gate under specific synthetic conditions, not proof that this new market has the same behaviour.

### 9.2 Fit and construct spread

Use a consistent regression orientation: BANKNIFTY on NIFTY. Estimate OLS with intercept on the formation period only:

```text
B(t) = alpha + beta*N(t) + epsilon(t)
S2(t) = B(t) - alpha - beta*N(t)
z2(t) = (S2(t) - mu2(bucket)) / sd2(bucket)
```

Use the same fitted coefficients to reconstruct all formation residuals and compute the historical bucket normalizer. Freeze alpha, beta and normalizers through the trading session. Require positive finite beta for this two-sided relative-volatility implementation; report nonpositive/unstable estimates as no-trade with reasons, not silently reverse orientations or clip coefficients.

Estimate residual persistence/half-life with an AR(1) regression using only valid within-session transitions, e.g. `e_t = c + phi*e_(t-1) + u_t`. For `0 < phi < 1`, half-life in minutes is `-ln(2)/ln(phi) * 5`; report other cases explicitly, not as an arbitrary positive number. Check whether the inferred reversion horizon is compatible with intraday holding. This is descriptive in the primary specification; do not optimize holding windows from test outcomes.

### 9.3 Trading rules

Use the same z-score entry, exit, stop, timing and risk rules as S1. Positive z crossing: short residual (short BANKNIFTY Vega and long beta-weighted NIFTY Vega); negative z crossing: reverse. All model estimates come from prior observations, not future data. Evaluate residual convergence against the frozen formation relationship, not a refitted line that mechanically makes a divergence disappear.

## 10. Translate IV signals into tradable options positions

### 10.1 Instruments and local risk targets

IV is not a directly traded asset. Each underlying's volatility exposure is implemented using near-ATM listed call and put options, paired at the same strike and expiry (straddle) and delta-hedged with listed index futures. Choose contracts using only information available at signal time, nearest forward-ATM strike with valid liquid quotes and the same expiry brackets as the feature. Record feature versus trade moneyness mismatch. Hold the selected contract IDs until exit; do not replace them with each subsequent ATM contract in the P&L ledger.

For a long spread, target aggregate BANKNIFTY Vega `+Q` and NIFTY Vega `-h*Q`; reverse for a short spread. Here Vega is INR per unit change in decimal volatility, `Q>0` is an experimental risk budget, and `h=1` for S1 or `h=beta` for S2. This approximates local exposure to the spread and is not necessarily common-factor neutral for every market move. It does not make total portfolio Vega zero when beta differs from one.

For the two-expiry constant-maturity construction, allocate each index's target Vega across expiries according to local sensitivities of the feature:

```text
a1 = lambda*T1*IV1/(T_star*IV_star)
a2 = (1-lambda)*T2*IV2/(T_star*IV_star)
expiry_target_vega_j = index_target_vega * aj
vega_per_straddle_lot = lot_size*(vega_call + vega_put)
ideal_signed_lots_j = expiry_target_vega_j / vega_per_straddle_lot
```

These are first-order weights at entry; the traded single strike approximates the interpolated ATM feature. Round to feasible integer lots via deterministic bounded search minimizing relative target error under capital, liquidity and exposure limits. Reject if no nonzero feasible basket or relative Vega mismatch above a configured tolerance (initial 15%). Report target and actual exposures, rounding and all skipped signals. For the matched-expiry pilot, use a single straddle per index and direct target Vega sizing. Do not claim exact replication of the synthetic IV index.

### 10.2 Delta hedging

For each underlying and relevant expiry/forward exposure, compute option portfolio forward Delta times quantities and hedge with corresponding listed futures where available. Use actual historical lot multipliers. For parity-derived forwards, a matching-expiry future is still preferred; if unavailable, any alternate hedge instrument needs a documented basis mapping and separate evaluation. Do not hedge an index by assuming fractional shares of the index are tradable.

Recalculate after each research snapshot while holding positions and rebalance when the configured absolute INR-per-index-point Delta limit is exceeded; round to whole futures lots. Report residual Delta and basis risk, and reject entry if risk cannot be brought within limits. Define risk limits, capital and margin source in config before real P&L evaluation; unset limits disable executable simulation. Do not assume unlimited capital, fractional lots or costless hedging.

### 10.3 P&L decomposition

For each option leg, locally approximate premium changes using:

```text
dV ≈ Delta*dF + 0.5*Gamma*(dF)^2 + Vega*dIV + Theta*elapsed_days
```

Use consistent Greek units and signed quantities. Track option/futures mark-to-market separately and attribute Delta, Gamma, Vega, Theta and unexplained residual. Record rounding, hedge P&L and costs. Do not use this approximation as realized P&L; use actual observed instrument fills/marks. Short straddles can incur large losses, require margin and have nonlinear risk. A converging IV signal can lose money due to realized movement, time decay, skew, basis, execution or costs.

## 11. Backtesting and execution

Build an event-driven or deterministic timestamp-ordered simulator; all strategies share the same engine. First run a signal-only analysis independent of options P&L. Then run options execution only if the corresponding data and risk inputs exist.

### Signal-only layer

Track future signed change in frozen spread (5, 15, 30 and 60 minutes, only within the same session), entry counts, convergence rate, stop rate, time to convergence, maximum adverse/favorable spread excursion, missing data and expiry/time-of-day breakdown. For horizon comparisons require actual future observations; report censored outcomes and eligible denominators. No monetary return may be inferred from this layer.

### Executable/proxy options layer

- Signal at observation availability time; execute strictly afterward. Buy at ask plus modeled slippage, sell at bid minus modeled slippage. Use bid/ask side at liquidation, conservative marks, and size/depth checks. Never fill all legs at a signal's midpoint. A quote-only dataset supports a simulated execution model, not proof of actual fills.
- Use a deterministic basket protocol with each leg's timestamp, size and max delay; if incomplete, unwind filled legs using subsequent observed quotes and charge costs. Do not assume atomic execution without evidence. Track unhedged interval and legging losses. If quote data is absent, separately label a next-bar-open proxy with explicit spread/slippage assumptions; no same-bar close fills or impossible OHLC order sequencing.
- Prevent selection from future volume/OI, contract listings or end-of-day option chains. Do not enter if current observable liquidity/risk criteria fail. Predeclare minimum quote quality and size; no fabricated fill when market is closed or a contract is stale.
- Account for cash, option premiums, futures P&L, lot sizes, margin, realized/unrealized P&L, all fees and portfolio equity per timestamp. Use dated broker/exchange statutory rates, including brokerage, exchange/clearing charges, STT, GST, stamp duty, regulatory fees and applicable settlement charges. Respect side-specific bases; verify definitions and effective dates. Separate spread crossing (embedded in fills) from additional slippage to avoid double counting.
- Margin and short-option feasibility must use historical exchange/broker margin evidence or a clearly conservative documented proxy. Do not call a proxy result executable. No use of short premium receipts as unrestricted capital. Model funding and cash constraints. If capital/margin/fee configuration is missing, report gross point/INR diagnostics or proxy results only, never realistic net return or Sharpe on fabricated capital.
- Force exit before the configured session cutoff; if data gaps or liquidity prevent exit, flag a failed exit and disclose unresolved positions/exposure, with conservative stress loss if estimable. Do not silently discard the trade or pretend a fill. No intentional overnight or expiry settlement exposure.

### Risk configuration (must be populated and justified before market execution)

Include initial capital, target Vega budget `Q`, max gross lots, max margin fraction, reserve cash, max residual Delta by underlying, max portfolio Vega and Gamma, max per-trade and daily loss, max bid/ask spread, minimum depth, max slippage, max hedge frequency, quote age, max legging delay, and forced exit policy. All values are research settings, not financial advice. Synthetic test settings may be fictional but clearly named. If a risk cap is breached, exit at next feasible quotes and disable new entries for the session if daily loss cap reached.

## 12. Experiments and evaluation

Predeclare these core experiments, in order. Preserve the same chronology, contracts, data-quality masks, execution and cost settings across strategies.

| ID | Experiment | Deliverable |
|---|---|---|
| E00 | Data and pricing pilot | Coverage, IV recovery, Greek validation, example session |
| E01 | S1 direct spread | Formation/OOS signal metrics; convergence plots |
| E02 | S2 cointegration | Integration-order evidence, eligibility, residual and signal metrics |
| E03 | Shared options backtest | Gross/net P&L, exposure, costs and feasibility for S1 and S2 (if eligible) |
| E04 | Robustness | Predeclared data/formation/cost sensitivity; failure analysis |

For S2, compare full strategy availability (including no-trade days) and a descriptive common-eligible-day comparison to S1. If there are no valid cointegrated windows, report zero trades and explain; Sharpe/win rate are undefined where appropriate. Do not force a trade or present the stationary regression alternative as S2.

Robustness after primary evaluation: a 40-session formation alternative, entry threshold 2.5 as a single sensitivity, additional slippage at 1.5x and 2x, and time-of-day/expiry-distance/high-versus-low volatility breakdown using cutoffs defined on development data. These are sensitivity checks, not a grid search; no selecting a winner using the final test. A high/low realized-volatility regime must be based only on past returns available at the decision time. Report the full experiment ledger, including alternatives that fail.

### Metrics

- Signal: valid snapshots, coverage, daily eligibility, spread mean/SD, z-score distribution, convergence probability, holding time, adverse excursion and signal count.
- Economic: gross and net INR P&L, cost breakdown, cost-to-gross ratio where meaningful, trades, win rate, average holding, turnover, maximum drawdown, net equity returns, margin utilization, delta/vega/gamma exposures, failed fills/forced exits and capacity limitations.
- Risk-adjusted: Sharpe computed from daily net equity returns, including no-trade days, with stated risk-free convention and annualization (e.g. sqrt(252) for regular trading days); undefined if variance or capital is not meaningful. Never annualize five-minute Sharpe naively. Report daily return distribution and session-block bootstrap uncertainty where sample permits; overlapping formation periods and clustered trades are dependent.
- Show signal convergence and economic P&L side by side. Profitable signal outcomes do not imply profitable portfolios. No causal, live-tradability or novelty claim without supporting evidence.

## 13. Engineering architecture

Use Python 3.11+ (confirm local environment), `numpy`, `pandas`, `scipy`, `statsmodels`, `pyarrow`, `pytest`, `matplotlib` and optional `duckdb`. Parquet/CSV inputs must work without DuckDB. Use `uv` or an ordinary virtual environment; keep dependencies pinned in a lock/environment record. Avoid unnecessary infrastructure.

```text
nifty-iv-stat-arb/
├── PLAN.md
├── README.md
├── pyproject.toml
├── .env.example
├── config/
│   ├── baseline.yaml
│   └── synthetic.yaml
├── data/                     # ignored except schemas/examples
├── src/iv_arb/
│   ├── data/                 # providers, schema, audit, calendar, alignment
│   ├── pricing/              # Black-76, parity forward, IV solver, Greeks
│   ├── features/             # ATM, maturity interpolation, normalizers
│   ├── research/             # stationarity, cointegration, diagnostics
│   ├── strategies/           # zscore_spread.py, cointegration_spread.py
│   ├── portfolio/            # contract selection, Vega sizing, Delta hedging
│   ├── execution/            # fills, basket, costs, margin, ledger
│   ├── backtest/             # clock, risk, metrics, splits
│   ├── reports/              # tables, charts, provenance
│   └── cli.py
├── scripts/
├── tests/
├── reports/                  # generated, ignored; commit summaries only
├── DATA_SOURCES.md
├── DATA_AUDIT.md
├── METHODOLOGY.md
├── EXPERIMENTS.md
├── RESULTS.md
├── LIMITATIONS.md
└── LEARNING_GUIDE.md
```

Implement a simple CLI with documented commands, suggested interface (names may change only if documented):

```bash
python -m iv_arb.cli audit --config config/baseline.yaml
python -m iv_arb.cli build-iv --config config/baseline.yaml
python -m iv_arb.cli diagnose --config config/baseline.yaml
python -m iv_arb.cli signals --strategy s1 --config config/baseline.yaml
python -m iv_arb.cli signals --strategy s2 --config config/baseline.yaml
python -m iv_arb.cli backtest --strategy s1 --config config/baseline.yaml
python -m iv_arb.cli backtest --strategy s2 --config config/baseline.yaml
python -m iv_arb.cli report --config config/baseline.yaml
pytest -q
```

Commands above are proposed interfaces, not existing commands. Include a local acquisition guide with working commands once adapters are implemented. Make all reports reproducible from immutable input hashes. Cache keys must include input/config/code hashes; never reuse stale checkpoints by filename alone.

## 14. Required tests

- Pricing: put-call parity; known Black-76 prices and IV round-trip; no-arbitrage bounds, near-zero time, invalid/illiquid quotes; finite-difference Greeks and correct per-percentage-point Vega units.
- Features: ATM/expiry interpolation with known total variance, bracket failure, same-expiry checks, stale quotes, asynchronous joins, missing sessions and contract rolls. Ensure no accidental use of India VIX or index spot as IV.
- Statistics: stationary IV, independent I(1) walks, genuinely cointegrated I(1) series, mixed orders, structural breaks, zero spread variance, session seasonality and overnight gaps. Use repeated fixed-seed simulations to characterize power and false positives, not a single favorable seed. Verify S2 rejects unsupported assumptions.
- Leakage: alter prices after formation time and assert no change to fitted model, normalizer or earlier decisions. Alter future quotes and assert only later fills change. Check exact signal/fill ordering, historical instrument availability and split boundaries.
- Portfolio: positive/negative spread exposure signs, Vega weighting, integer-lot rounding, Delta hedge basis/units, margin and residual risk rejection.
- Execution: bid/ask sides, costs and ledger reconciliation, no same-bar fills, partial basket unwind, no missing-data fake fills, forced exit and daily loss limits, no intended overnight positions, no-trade reports.
- Integration: deterministic small synthetic end-to-end session with known prices and costs; signal-only mode must run without margin/quote data; executable mode must fail closed when required configuration is absent.

## 15. Implementation milestones and stop conditions

### Stage 0 — Repository and research contract

Inspect existing files; record decisions, dependencies, planned split, formulas, data schema and CLI. Do not build unrelated modules. Add this plan and identify access constraints.

### Stage 1 — Real data feasibility

Implement minimal import/acquisition and audit. Obtain pilot sessions covering both indices, options and forward inputs. Verify historical instrument metadata and whether bid/ask data exists. **Deliver:** data coverage table, provenance, missingness and exact acquisition/reproduction steps. If blocked, stop real-market work and clearly state required user action; proceed only with synthetic tests or explicitly scoped proxy feasibility.

### Stage 2 — IV and Greeks

Build/validate pricing and IV series. Plot one real session if data exists: NIFTY IV, BANKNIFTY IV, spread, expiry weights and missing observations. **Deliver:** audited `iv_features.parquet` and pricing tests. Do not implement trades before credible comparable IV data exists.

### Stage 3 — Two research signals

Implement S1 and S2, integration-order diagnostics, no-trade reasons, session-frozen model state, and signal-only forward evaluation. **Deliver:** signal CSV, candidate/eligibility summary, z-score charts and concise interpretation. If S2 cannot establish cointegration, document it rather than forcing qualification. S2-R is optional and separate.

### Stage 4 — Options portfolio and execution

Implement actual contract selection, Vega sizing, futures Delta hedges, costs, margin feasibility and ledger. Use synthetic integration tests first. **Deliver:** trade/leg/hedge logs, exposures, gross/net P&L or accurately labeled proxy, failed-fill records and risk summary. If real execution inputs are missing, explicitly limit the claim.

### Stage 5 — Evaluation and research report

Run chronological development and validation; freeze config; evaluate held-out data once. Compare S1 and S2, analyze failure cases, conduct predefined sensitivities and record limitations. **Deliver:** reproducible figures, comparison table, research report and explanation guide. Do not optimize or introduce complex alternatives before the baseline results are established.

## 16. Final deliverables and explanation for the mentor

Required artifacts:

- Reproducible research code with passing tests and documented commands.
- Data source/quality report, including whether genuine intraday bid/ask quotes and historical contract metadata were available.
- Both mathematical strategy definitions, including reasons and frequency for S2 abstention.
- IV charts, spread/residual and z-score charts, trade markers, cumulative gross/net P&L (only when available), drawdown, costs and Greek exposure plots.
- Machine-readable `signals.csv`, `model_fits.csv`, `eligibility.csv`, `trades.csv`, `fills.csv`, `daily_pnl.csv`, `risk_events.csv`, `comparison.csv` and a run manifest, as applicable. Missing outputs must be explained, not filled with fabricated numbers.
- `RESULTS.md` clearly separating observed facts, statistical evidence, simulated economic results, unresolved issues and proposed follow-up.
- `LEARNING_GUIDE.md` explaining in simple language: options/strike/premium, IV inversion, why same maturity and moneyness matter, Delta/Gamma/Theta/Vega, long/short straddles, z-score, stationarity, cointegration, why Vega sizing is different from the statistical beta, execution costs and why spread reversion is not guaranteed profit. Include one fictional numerical example and one actual worked trade only if available.

The final mentor presentation must answer: What did we test? Why these two models? What data did we use? How did we calculate IV? How did the signals become trades? What actually happened after costs? Why might it fail? A negative or inconclusive result is acceptable if supported by sound methodology. Do not claim a unique contribution without a literature comparison and evidence.

## 17. References and verification starting points

Use primary documentation for data access, contract rules and costs. Source access and coverage may change; verify the applicable historical date rather than hard-coding today's contract rules.

- NSE historical data subscription (including F&O order/trade data): https://betanseapi.nseindia.com/static/market-data/eod-historical-data-subscription
- NSE derivatives contract specifications: https://www.nseindia.in/static/products-services/equity-derivatives-contract-specifications
- NSE NIFTY F&O: https://betanseapi.nseindia.com/static/products-services/equity-derivatives-nifty50
- NSE BANKNIFTY F&O: https://betanseapi.nseindia.com/static/products-services/equity-derivatives-banknifty
- NSE India VIX description (NIFTY-based 30-day market volatility index; not the ATM IV proxy specified here): https://www.nseindia.com/static/products-services/indices-indiavix-index
- NSE trading timings and changes: https://betanseapi.nseindia.com/static/market-data/market-timings and https://betanseapi.nseindia.com/static/market-data/closing-auction-session
- Upstox expired instruments: https://upstox.com/developer/api-documentation/expired-instruments/ ; historical candles: https://upstox.com/developer/api-documentation/get-expired-historical-candle-data/
- Statsmodels Engle–Granger test documentation: https://www.statsmodels.org/stable/generated/statsmodels.tsa.stattools.coint.html
- Black, F. (1976), *The Pricing of Commodity Contracts*, Journal of Financial Economics — forward/futures option pricing foundation.
- Engle, R. F. and Granger, C. W. J. (1987), *Co-integration and Error Correction: Representation, Estimation, and Testing*, Econometrica — cointegration foundation.
- Brunetti & De Luca (2023), *Pre-selection in cointegration-based pairs trading*: https://link.springer.com/article/10.1007/s10260-023-00702-4 — background on methodology; equity-pair findings are not evidence for intraday index IV profitability.

These are starting references, not an exhaustive literature review or confirmed data entitlements. Add a focused review of relative implied-volatility trading, index options, IV term structure and intraday volatility seasonality before claiming novelty. Record the exact source and effective date for all costs, margin rules and exchange specifications used in the simulator.

## 18. Immediate instruction to Codex

Start with Stage 0 and Stage 1 only. Inspect the repository, implement the minimal ingestion schema and a local acquisition/import path, probe a small sample if authorized data access exists, and produce a factual coverage report. Run tests and explain the blocker if data is inaccessible. Do not invent data, commit secrets, purchase access or jump to strategy optimization. Once data feasibility is established, implement Stage 2 and then follow the milestones in order. At the end of each stage, summarize actual observations, failed checks, design decisions, changed files, test results and the next research question in plain language.
