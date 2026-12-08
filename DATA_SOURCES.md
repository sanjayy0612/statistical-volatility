# Data access review — 2026-12-07

Initial inspection found no intraday options dataset or configured provider token.
A subsequent free-source search acquired public candle samples; see
[FREE_DATA_FINDINGS.md](FREE_DATA_FINDINGS.md) for attribution, permission limits
and actual validation outcomes. They are not yet qualified research inputs.
The user-authorized sibling-folder review is recorded in DATA_AUDIT.md.
No subscription was purchased, no restricted endpoint scraped, and no orders sent.

1. **Preferred: licensed NSE F&O order/trade history.** The [official historical
   subscription page](https://www.nseindia.in/static/market-data/eod-historical-data-subscription)
   offers F&O history, technical specifications and sample archives. The linked
   [specification v1.19](https://nsearchives.nseindia.com/web/mediaattachment/2026-09/NSE_Hist_Order_Trade_Data_1.19_20260902144045.pdf)
   includes derivatives order IDs, event times and buy/sell fields. This supports
   evaluating reconstruction, not asserting that a usable order book exists.
   Feed completeness, event sequencing, opening book, trade matching and recovery
   need a licensed sample and independent validation. Cost/retention and research
   permission are unconfirmed. No entitlement was supplied. Sample files were
   not imported as an authorized research pilot.
2. **Conditional: Upstox expired candles.** [Expired option contracts](https://upstox.com/developer/api-documentation/get-expired-option-contracts/)
   and [expired futures](https://upstox.com/developer/api-documentation/get-expired-future-contracts/)
   expose metadata. [Expired candles](https://upstox.com/developer/api-documentation/get-expired-historical-candle-data/)
   document one-minute OHLC, volume and OI; timestamps denote candle start. They
   do not document historical bid/ask in this response. Plus access is required.
   Exact retention, complete strikes, missing sessions and historical metadata
   effective intervals remain unverified without an authenticated probe. Generic
   historical retention claims must not be assumed to cover every expired contract.
3. **Local exports.** Import canonical CSV/Parquet with explicit provenance and
   permission. An adapter cannot manufacture exact listing dates, session times
   or historical lot-size changes. Keep source documentation alongside the input.

[Upstox usage policy](https://upstox.com/developer/api-documentation/api-usage-policy/)
permits private local research/storage, prohibits redistribution. These documented
terms are not evidence of the user's entitlement. [Rate limits](https://upstox.com/developer/api-documentation/rate-limiting/)
were checked; the implementation issues one request per invocation and stops on
429, without automatic retries. Bulk orchestration/throttling is not implemented.
Documentation lists inconsistent interval choices across sections; use one-minute
for the pilot and verify actual responses. All access facts checked on the date
above; no authenticated market endpoint was called.

Source preference remains quotes with historical metadata, then explicitly labeled
candle proxies. Daily equity or daily F&O reports cannot replace intraday inputs.

## July pilot evidence update

Five daily NSE F&O archives for 17–21 July 2023 are now local and CRC-checked.
The historical lot-size circular FAOP56233 and RBI announcement of 8 June 2023
are preserved with hashes in config/july_evidence.json. The latter is rate
evidence only, not a term curve. JULY_PILOT_FINDINGS.md separates verified facts
from proxy assumptions and unresolved source metadata. No messages were sent
to providers, no subscriptions purchased, and no broker credentials requested.
