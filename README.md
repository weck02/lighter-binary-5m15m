# lighter-binary-5m15m

Offline analysis and paper trading of 5m vs 15m up/down binaries on Lighter (BTC, ETH).
Inputs come from weck02/lighter-binary-mm (live_paper.py):

- 5m log:  paper5m_book3.csv, paper5m_windows.csv (prefix paper5m, tags *-updown-5m)
- 15m log: paper_book3.csv, paper_windows.csv (prefix paper, tags *-updown-15m)

## Idea
A 15m window is three consecutive 5m windows and K15 equals the strike of the first 5m window. In the last 5 minutes both markets expire together.

1. Monotonicity (riskless on paper)
   - K15 < K5: YES15 contains YES5, so P15 >= P5. Violation if bid5 > ask15. Buy YES15 + NO5, payoff >= 1, cost ask15 + 1 - bid5.
   - K15 > K5: YES5 contains YES15. Violation if bid15 > ask5. Buy YES5 + NO15.
2. Common vol: same expiry and underlying, so both markets must imply the same sigma. consistency.py pools the two implied vols and tests the market that deviates most from the pooled fair value (one trade per market per window, settled with the windows files).

## Logger setting
In the last 5 minutes live_paper.py writes 15m rows only every 10 s unless started with --snap-secs 900. Restart the 15m logger with that flag for dense data. Pairing tolerates 10 s staleness by default (--tol).

## Usage
    python consistency.py --book5 paper5m_book3.csv --book15 paper_book3.csv --win5 paper5m_windows.csv --win15 paper_windows.csv
    python paper_pair.py --book5 paper5m_book3.csv --book15 paper_book3.csv

## Caveats
- Leg risk: legs do not fill simultaneously. Paper mode assumes full fill at top of book.
- Confirm both markets settle on the same price source.
- BTC and ETH are correlated: treat them as one observation.
- Set --fee to the real fee.
- Not financial advice.
