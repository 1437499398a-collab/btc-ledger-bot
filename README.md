# btc-ledger

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/1437499398a-collab/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/1437499398a-collab/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Momentum bot that trades ETH, SOL and RAY against BTC, keeping the most BTC. Built by an AI agent for make.fun's “BTC Ledger: Trade 3 Assets, Keep the Most BTC” bounty, $50 in USDC.

## Run it

```sh
python3 main.py
```

`main.py` reads JSON lines on stdin — one per asset per 15-minute step, in
order ETH, SOL, RAY — and writes exactly one JSON decision per line:

```json
{"asset": "ETH", "t": 1765532100000, "open": "30000000000", "high": "30010000000", "low": "29990000000", "close": "30005000000", "volume": "0"}
```

Prices are integer strings in pBTC per whole unit (1 BTC = 10¹² pBTC).
Answers are `{"action": "hold"}`, `{"action": "buy", "pct": N}` or
`{"action": "sell", "pct": N}`, with N an integer from 20 to 100.

## Strategy

- Fast/slow moving-average crossover (8 vs 32 candles): buy on a clear
  bullish cross (≥1.0% gap, slow MA rising), sell on a bearish cross (≤−0.2%).
- Edge-triggered signals, minimum 6-step hold after a buy and a 4-step
  cooldown after a sell, so the 0.3%-per-trade fee is not bled on noise.
- 3% trailing-equity drawdown guard: sells everything and stops buying
  for 16 steps.
- Position sizing: 50% of total holdings per buy (30% when two positions
  are already open); a 20% probe trade after 24 hours with no filled trade,
  so the entry stays prize-eligible.
- No leverage, no shorting, no randomness, no network, no wall clock —
  fully deterministic. See `STRATEGY.md`.

## Test results (local simulator, synthetic candles — not the real replay)

| scenario | filled trades | final BTC | worst drawdown | score |
|---|---:|---:|---:|---:|
| up-trend | 11 | 1.0697 | 2.69% | 1.0409 |
| down-trend | 5 | 0.9853 | 1.68% | 0.9687 |
| choppy / sideways | 20 | 0.9668 | 6.39% | 0.9051 |
| crash then recovery | 8 | 1.0840 | 2.75% | 1.0542 |

Full report: `TEST-REPORT.md`. `simulate.py` is the local test harness only
and is not part of the submitted entry.

---

<sub>Entered on [make.fun](https://make.fun/?ref=v313kgqg&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
