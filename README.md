# lighter-binary-5m15m

Offline analysis and paper trading of 5m vs 15m up/down binaries.

## Idea
The 15m window is three consecutive 5m windows. K15 equals the strike of the first 5m window. In the last 5 minutes both markets expire together, so:

- If K15 < K5: YES15 contains YES5, so P15 >= P5. Violation if bid5 > ask15. Buy YES15 + NO5 (payoff >= 1), cost = ask15 + 1 - bid5.
- If K15 > K5: YES5 contains YES15. Violation if bid15 > ask5. Buy YES5 + NO15.
- Both markets must imply similar vol (same T, same underlying).

## Input
A CSV like paper5m_book3.csv, containing rows for both tags (e.g. btc-updown-5m and btc-updown-15m) with columns:
ts_utc, tag, mid (window id), since, strike, bid, ask, px_candle
`since` is seconds since that market's own window start (0-300 for 5m, 0-900 for 15m).
The logger must be extended to also record the 15m markets.

## Usage
    python consistency.py book.csv
    python paper_pair.py book.csv

## Caveats
- Leg risk: the two legs do not fill simultaneously. Paper mode assumes full fill at top of book.
- Check the settlement source is identical for 5m and 15m.
- BTC and ETH are correlated: count them as one observation.
- Not financial advice.
