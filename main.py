#!/usr/bin/env python3
"""BTC Ledger bounty bot (make.fun, slug u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).

Protocol (see STRATEGY.md for the plain-language version):
- stdin: JSON lines, one per asset per 15-min step, in order ETH, SOL, RAY.
  {"asset","t","open","high","low","close","volume"}; prices are integer
  strings in pBTC per whole unit of the asset (1 BTC = 10**12 pBTC).
- stdout: exactly one JSON object per input line, before the next line:
  {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N},
  N an integer 20..100 (percent of total holdings E = BTC balance +
  all positions valued at latest close).
- Fills happen at the open of the asset's next candle, 0.3% fee per trade.
- Fully deterministic: integer / Fraction arithmetic only, no randomness,
  no wall clock, no dict-order dependence, fixed asset order.
"""
import sys
import json
from fractions import Fraction

ASSETS = ("ETH", "SOL", "RAY")
P_BTC = 10 ** 12                      # pBTC per BTC
FEE_NUM = 997                         # keep 99.7% after the 0.3% fee
FEE_DEN = 1000

FAST_N = 8                            # fast MA length (2 h)
SLOW_N = 32                           # slow MA length (8 h)
GAP_BUY_NUM = 10                       # entries need a clear cross: >= 1.0%
GAP_SELL_NUM = 2                      # exits stay quick: <= -0.2%
GAP_DEN = 1000
RISK_DD_NUM = 3                       # 3% trailing equity drawdown -> risk-off
RISK_DD_DEN = 100
LATCH_LINES = 48                      # 16 steps x 3 assets of risk-off
MIN_HOLD_STEPS = 6                    # per-asset steps after a fill before a cross sell
BUY_COOLDOWN_STEPS = 4                # per-asset steps after a sell before re-buy
BUY_PCT = 50
BUY_PCT_CROWDED = 30                  # when 2 positions are already held
PROBE_PCT = 20                        # last-resort trade so the entry is eligible
PROBE_AFTER_STEPS = 96                # 24 h in, if still no filled trade
MIN_PCT = 20


class AssetState:
    __slots__ = ("closes", "slow_sums", "position", "pending", "n", "fill_n")

    def __init__(self):
        self.closes = []              # int pBTC closes, in arrival order
        self.slow_sums = []           # slow-MA numerator recorded each line
        self.position = Fraction(0)   # asset units held
        self.pending = None           # ("buy", spend_pBTC) or ("sell", value_pBTC)
        self.n = 0                    # lines seen for this asset
        self.fill_n = -10 ** 9        # n at the last fill for this asset


class Bot:
    def __init__(self):
        self.balance = P_BTC          # int pBTC, unreserved BTC balance
        self.reserved = 0             # int pBTC committed to pending buys
        self.latest = {}              # asset -> int latest close
        self.state = {a: AssetState() for a in ASSETS}
        self.peak = Fraction(P_BTC)   # all-time equity peak (score drawdown)
        self.dd_ref = Fraction(P_BTC)  # trailing reference for the risk guard
        self.latch = 0                # lines left in risk-off mode
        self.line_no = 0
        self.fills = 0                # filled trades applied in our ledger
        self.probe_done = False

    # -- ledger ---------------------------------------------------------
    def equity(self):
        """Total holdings E in pBTC (Fraction): balance + reserved + positions."""
        eq = Fraction(self.balance + self.reserved)
        for a in ASSETS:
            if a in self.latest:
                eq += self.state[a].position * self.latest[a]
        return eq

    def apply_fill(self, asset, open_px):
        """Apply this asset's pending order at the current candle's open."""
        st = self.state[asset]
        if st.pending is None or open_px <= 0:
            return
        kind, amount = st.pending
        if kind == "buy":
            spend = amount
            st.position += Fraction(spend * FEE_NUM, FEE_DEN * open_px)
            self.reserved -= spend
        else:  # sell: value is pBTC worth of the asset at fill price
            units = min(st.position, Fraction(amount, open_px))
            proceeds = units * open_px * FEE_NUM / FEE_DEN
            self.balance += int(proceeds)  # floor to whole pBTC
            st.position -= units
        st.pending = None
        st.fill_n = st.n
        self.fills += 1

    # -- sizing ---------------------------------------------------------
    def affordable_pct(self, pct):
        """Shrink a buy pct so the spend fits the unreserved balance.

        Returns a usable pct (20..100) or None when even 20% is unaffordable.
        """
        e = self.equity()
        if e <= 0:
            return None
        spend = int(e * pct // 100)
        if 0 < spend <= self.balance:
            return pct
        pct2 = int(Fraction(self.balance * 100, 1) / e)  # floor
        if pct2 >= MIN_PCT and int(e * pct2 // 100) > 0:
            return pct2
        return None

    # -- signals --------------------------------------------------------
    def signal(self, asset, st):
        """MA-crossover signal for this asset.

        Returns ("buy", pct), ("sell", 100) or None. Edge-triggered by the
        crossover plus a 0.2% gap, so the bot does not churn while a trend
        merely persists.
        """
        if len(st.closes) < SLOW_N:
            return None
        closes = st.closes
        fast_sum = sum(closes[-FAST_N:])
        slow_sum = sum(closes[-SLOW_N:])
        st.slow_sums.append(slow_sum)
        # (fast - slow) / slow == (4*fast_sum - slow_sum) / slow_sum
        num = 4 * fast_sum - slow_sum
        if st.position > 0:
            # Bearish cross -> exit, but only after the minimum hold.
            if num * GAP_DEN <= -GAP_SELL_NUM * slow_sum:
                if st.n - st.fill_n >= MIN_HOLD_STEPS:
                    return ("sell", 100)
            return None
        # Flat: bullish cross + slow MA rising -> enter.
        if num * GAP_DEN >= GAP_BUY_NUM * slow_sum:
            if len(st.slow_sums) >= 7 and slow_sum > st.slow_sums[-7]:
                if st.n - st.fill_n < BUY_COOLDOWN_STEPS:
                    return None
                held = sum(1 for a in ASSETS if self.state[a].position > 0)
                pct = BUY_PCT_CROWDED if held >= 2 else BUY_PCT
                return ("buy", pct)
        return None

    # -- main decision --------------------------------------------------
    def decide(self, line):
        self.line_no += 1
        asset = line.get("asset")
        if asset not in self.state:
            return {"action": "hold"}
        try:
            close = int(line["close"])
            open_px = int(line["open"])
        except (KeyError, TypeError, ValueError):
            return {"action": "hold"}
        if close <= 0 or open_px <= 0:
            return {"action": "hold"}

        st = self.state[asset]
        st.n += 1
        st.closes.append(close)
        self.latest[asset] = close

        # A pending order for this asset fills at this candle's open.
        self.apply_fill(asset, open_px)

        # Trailing equity drawdown guard (3% below the trailing reference).
        eq = self.equity()
        if eq > self.peak:
            self.peak = eq
        if eq > self.dd_ref:
            self.dd_ref = eq
        if self.latch <= 0 and eq < self.dd_ref * Fraction(100 - RISK_DD_NUM, 100):
            self.latch = LATCH_LINES
            self.dd_ref = eq

        order = None
        if self.latch > 0:
            # Risk-off: exit every position, buy nothing.
            if st.position > 0:
                order = ("sell", 100)
        else:
            order = self.signal(asset, st)
            if order is None and not self.probe_done and self.fills == 0 \
                    and st.n >= PROBE_AFTER_STEPS:
                # Last resort: one small trade so the entry stays
                # prize-eligible even in a market with no clear signal.
                order = ("buy", PROBE_PCT)
                self.probe_done = True

        action = {"action": "hold"}
        if order is not None:
            kind, pct = order
            if kind == "buy":
                pct = self.affordable_pct(pct)
                if pct is not None:
                    spend = int(self.equity() * pct // 100)
                    self.balance -= spend
                    self.reserved += spend
                    st.pending = ("buy", spend)
                    action = {"action": "buy", "pct": pct}
            else:  # sell the whole position (pct is % of E; 100 covers it)
                value = int(self.equity() * pct // 100)
                st.pending = ("sell", value)
                action = {"action": "sell", "pct": pct}

        if self.latch > 0:
            self.latch -= 1
        return action


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            line = json.loads(raw)
        except ValueError:
            line = {}
        if not isinstance(line, dict):
            line = {}
        out.write(json.dumps(bot.decide(line)) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
