# BTC Ledger — Test Report

Bot: `main.py` (Python 3.13 target, tested on local Python 3.12.3).
Simulator: `simulate.py` — feeds synthetic candles to `main.py` over
stdin/stdout, applies the documented fill/scoring rules, and checks the
formal requirements. All figures below are from that local simulator, not
from the real grading replay.

## Scenario results (seeds 11/22/33/44, 288 steps × 3 assets = 864 lines each)

| scenario | orders | rejected | filled trades | final BTC | worst drawdown | score | deterministic | verdict |
|---|---:|---:|---:|---:|---:|---:|:---:|:---:|
| up-trend | 11 | 0 | 11 | 1.0697 | 2.69% | 1.0409 | YES | PASS |
| down-trend | 5 | 0 | 5 | 0.9853 | 1.68% | 0.9687 | YES | PASS |
| choppy / sideways | 20 | 0 | 20 | 0.9668 | 6.39% | 0.9051 | YES | PASS |
| crash then recovery | 8 | 0 | 8 | 1.0840 | 2.75% | 1.0542 | YES | PASS |

PASS means: every line answered with valid JSON (`hold` / `buy` / `sell`,
pct an integer 20–100), at least one filled trade, and byte-identical
decisions across two separate runs of the same candles.

## Robustness check (multi-seed, 8 seeds × 4 scenarios = 32 runs)

Same parameters, different random candles:

| scenario | mean score | worst score |
|---|---:|---:|
| up-trend | 1.0970 | 1.0009 |
| down-trend | 0.9553 | 0.9152 |
| choppy / sideways | 0.8981 | 0.8616 |
| crash then recovery | 1.0400 | 0.9792 |
| **overall** | **0.9976** | **0.8616** |

Every run had at least 2 filled trades (so prize eligibility is not
dependent on one lucky signal).

## Edge cases (hand-fed to main.py)

- Malformed line (`not json at all`) → `{"action": "hold"}`, no crash.
- Unknown asset (`DOGE`) → hold.
- Zero prices (`open`/`close` = `"0"`) → hold, no division by zero.
- Empty stdin → clean exit 0.
- All edge inputs answered with exactly one JSON object per line.

## Tuning notes

Three parameter sets were compared on the same scenarios; the shipped one
(fast MA 8, slow MA 32, buy gap 1.0%, sell gap 0.2%, min hold 6 steps)
had the best mean score across seeds. A faster set (6/24, buy gap 0.5%)
caught uptrends slightly better but churned badly in choppy markets
(mean choppy score 0.83, worst 0.76). A slower, more cautious set
(8/48) barely traded at all and gave up the upside. The shipped set is
the middle ground.

## What could NOT be verified here

- **The real replay window.** The simulator uses synthetic candles; the
  actual 2026-12-11T12:15Z → 2026-12-14T12:00Z prices are unknown, so
  the real score will differ. The strategy was checked for robustness
  across regimes, not fitted to one price path.
- **Grader internals.** The simulator assumes: E (total holdings) is
  evaluated at order time; a buy's spend is reserved at order time and
  deducted then; a sell names pBTC worth of the asset and fills at the
  next open; equity is recorded after every line. If the grader evaluates
  E or deducts funds at fill time instead, sizing and the equity curve
  could differ slightly. The bot sizes conservatively (it never orders
  more than its own tracked balance), so a mismatch can only shrink an
  order, never cause an invalid one.
- **Submission path.** No account, keypair, API key, kit, CLI, or GitHub
  interaction was used or tested — local build and test only, per the
  task constraints. The entry still needs: a public GitHub repo with
  `main.py` + `LICENSE`, a transcript bundle, and submission through
  make.fun.
- **Runtime budget.** The bot answers each line in well under a
  millisecond locally (864 lines run in under a second per scenario
  including process start); the 300 s sandbox budget is not a concern.
