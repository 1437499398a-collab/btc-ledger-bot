# BTC Ledger — Strategy

Entry for the make.fun bounty "BTC Ledger: Trade 3 Assets, Keep the Most BTC".
The bot trades ETH, SOL and RAY, all priced in BTC (pBTC per whole unit).
It starts with 1 BTC and can only hold BTC or those three assets.

## How it decides

**1. Trend following, one asset at a time.**
For each asset the bot keeps the closing prices it has seen and compares two
moving averages: a fast one over the last 8 candles (2 hours) and a slow
one over the last 32 candles (8 hours).

- **Buy** when the fast average crosses clearly above the slow one (by at
  least 1.0%) and the slow average is itself rising. That means the asset
  has started outperforming BTC and the move has some persistence behind it.
- **Sell** when the fast average crosses below the slow one (by at least
  0.2%). Exits stay quick on purpose; entries are pickier than exits.

The signal is edge-triggered: it only acts on the crossing itself, not on
every candle while the trend lasts. That keeps the number of trades low.
Entries need a 1.0% gap so noise does not trigger a buy; exits only need
0.2% so the bot gets out promptly.

**2. Fees are respected.**
Every trade costs 0.3% each way, so a round trip costs 0.6%. The 0.2%
crossover gap plus a minimum hold of 6 steps (1.5 hours) after a buy and a
4-step pause after a sell exist to stop the bot from flipping back and
forth on noise and bleeding fees.

**3. A drawdown guard protects the downside.**
The bot tracks its own total equity (BTC balance + positions at latest
close). If equity falls 3% below its trailing high, it goes risk-off: it
sells every position and stops buying for 16 steps (4 hours). The guard
re-arms from the lower level, so one crash cannot keep it out of the
market forever — a fresh trend can get it back in.

**4. Position sizing.**
- A buy normally uses 50% of total holdings; if two positions are already
  open it uses 30%, so one asset can never lock up everything.
- A sell always exits the whole position in that asset.
- The bot checks its own balance before buying, so an order is never
  sized larger than the BTC it actually holds.
- If the bot has still not made a single filled trade 24 hours in, it
  makes one small 20% probe trade. The rules require at least one filled
  trade for prize eligibility, so this is insurance against a market that
  never gives a clean signal.

## What it does not do

- No leverage, no shorting — it only buys with BTC it holds.
- No future data: every decision uses only candles received so far.
- No randomness, no wall clock, no network. The same input always gives
  the same answers, so the two grading runs agree line for line.
- It never trades BTC itself (BTC is the quote currency and is never sent).

## Why this should score well

Score = final BTC × (1 − worst drawdown). The bot tries to grow BTC by
riding assets that trend up against BTC, while the drawdown guard caps the
second factor: in a crash it gets out early instead of riding positions
down. In a flat market it mostly holds, paying almost no fees.
