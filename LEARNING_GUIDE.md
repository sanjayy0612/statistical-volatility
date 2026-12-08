# Understand the current stage

1. A stock price tells us what one company's shares cost. The sibling project
   has daily stock prices. This is useful for its equity research.
2. An option premium is the price of a contract with a particular strike, expiry
   and call/put type. Our new project needs these prices during each session for
   both index option markets, plus inputs for the forward price.
3. Implied volatility (IV) is the volatility value that makes an option pricing
   model match an observed premium. We have not calculated it. A daily stock bar
   does not contain the option premium needed for this calculation.
4. An audit checks what data exists, when it was knowable and what is invalid.
   Passing fictional software tests does not mean real data is available or good.
5. Free option and spot candles are now downloaded, but duplicates and missing
   metadata prevent accepting them yet. A separate five-session July sample now
   has logged duplicate-copy removal and official daily price-range checks.
   Input presence under assumptions is not the same as validated IV. Only after that can we
   build and validate IV. Trading and profitability questions come later.

Later-stage teaching topics from PLAN.md are deferred until those stages are
implemented. No fictional trade is being used to replace a real result.
