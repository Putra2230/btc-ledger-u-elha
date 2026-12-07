#!/usr/bin/env python3
"""BTC Ledger bot: dual-horizon momentum on BTC-quoted closes.

Strategy (see STRATEGY.md): per asset (ETH, SOL, RAY quoted in BTC) enter
long when the 1-hour momentum (4 candles) and the 8-hour momentum
(32 candles) agree upward above noise thresholds. Size 40% of total
holdings, 60% when both signals are strong. Exit fully on momentum
reversal or a trailing stop from the peak since entry. Two-candle
re-entry cooldown after an exit. Total exposure capped near 80% of
holdings with a BTC cash buffer. No new entries in the final ~6 hours.
Warm-up 32 candles before the first trade.

The bot keeps its own exact-integer ledger mirroring the grader engine
(pBTC balances, quantities in 1e-12 units, 0.3% fee, fills at the next
candle open) so sizing decisions use the same total holdings the engine
sees. Deterministic: no randomness, no time, no network.
"""

import json
import sys

SCALE = 10 ** 12
ASSETS = ("ETH", "SOL", "RAY")
FEE_NUM = 9970
FEE_DEN = 10000

# Tuned parameters (practice window 1-4 Dec 2026, see STRATEGY.md).
# Grid search over ~700 combinations found: the 1h-reversal exit only
# churns (fees eat the edge), so exits run on the trailing stop alone;
# a wide 5% trail rides trends through 15-minute noise, and 30% sizing
# with a 90% cap lets all three assets enter together.
P = {
    "warmup": 32,          # candles before the first trade
    "mom4_enter": 0.002,   # 1h momentum threshold to enter
    "mom32_enter": 0.005,  # 8h momentum threshold to enter
    "mom4_strong": 0.006,  # 1h momentum threshold for the 40% size
    "mom32_strong": 0.015,  # 8h momentum threshold for the 40% size
    "trail": 0.05,         # trailing stop from peak since entry
    "exit_mom4": None,     # 1h-reversal exit (None = off; tested, churns)
    "exit_mom32": None,    # 8h-reversal exit (None = off; tested, churns)
    "size": 30,            # percent of total holdings, normal entry
    "size_strong": 40,     # percent of total holdings, strong entry
    "max_exposure": 90,    # percent of total holdings, all positions
    "cooldown": 8,         # candles of no re-entry after an exit
    "no_entry_last": 24,   # candles at the end with no new entries
    "total_steps": 288,    # candles in the window
}


class Bot:
    def __init__(self, params=None):
        self.p = dict(P)
        if params:
            self.p.update(params)
        self.balance = SCALE  # pBTC
        self.pos = {a: 0 for a in ASSETS}  # qty in 1e-12 units
        self.pending = {}  # asset -> ("buy", spend) | ("sell", qty)
        self.latest_close = {}  # asset -> close in pBTC
        self.closes = {a: [] for a in ASSETS}
        self.first_t = None
        self.peak = {}       # asset -> peak close since entry
        self.last_exit_step = {}  # asset -> step index of last exit

    def step_of(self, t):
        if self.first_t is None:
            self.first_t = t
        return (t - self.first_t) // 900000

    def _apply_fill(self, asset, open_px, step):
        """Apply a pending order for this asset at this candle's open."""
        order = self.pending.pop(asset, None)
        if order is None:
            return
        kind, val = order
        if kind == "buy":
            spend = val
            qty = (spend * FEE_NUM // FEE_DEN) * SCALE // open_px
            if qty > 0:
                self.balance -= spend
                self.pos[asset] += qty
                self.peak[asset] = open_px
        else:  # sell
            qty = val
            if qty > 0 and self.pos[asset] > 0:
                take = qty if qty < self.pos[asset] else self.pos[asset]
                proceeds = (take * open_px // SCALE) * FEE_NUM // FEE_DEN
                self.balance += proceeds
                self.pos[asset] -= take
                if self.pos[asset] == 0:
                    self.peak.pop(asset, None)
                    self.last_exit_step[asset] = step

    def _total_holdings(self):
        total = self.balance
        for a in ASSETS:
            if self.pos[a] and a in self.latest_close:
                total += self.pos[a] * self.latest_close[a] // SCALE
        return total

    def _exposure_pct(self, total):
        if total <= 0:
            return 0
        held = 0
        for a in ASSETS:
            if self.pos[a] and a in self.latest_close:
                held += self.pos[a] * self.latest_close[a] // SCALE
        return held * 100 // total

    def decide(self, asset, t, open_px, close_px):
        step = self.step_of(t)
        self._apply_fill(asset, open_px, step)
        self.latest_close[asset] = close_px
        self.closes[asset].append(close_px)
        p = self.p

        if step < p["warmup"]:
            return {"action": "hold"}

        hist = self.closes[asset]
        if len(hist) < 33:
            return {"action": "hold"}

        mom4 = close_px / hist[-5] - 1.0
        mom32 = close_px / hist[-33] - 1.0

        # --- exit logic for an open position ---
        if self.pos[asset] > 0:
            if close_px > self.peak.get(asset, close_px):
                self.peak[asset] = close_px
            peak = self.peak.get(asset, close_px)
            if close_px < peak * (1.0 - p["trail"]):
                return self._sell_all(asset)
            if p.get("exit_mom4") is not None and mom4 < p["exit_mom4"]:
                return self._sell_all(asset)
            if p.get("exit_mom32") is not None and mom32 < p["exit_mom32"]:
                return self._sell_all(asset)
            return {"action": "hold"}

        # --- entry logic (flat) ---
        if step >= p["total_steps"] - p["no_entry_last"]:
            return {"action": "hold"}
        last_exit = self.last_exit_step.get(asset)
        if last_exit is not None and step - last_exit < p["cooldown"]:
            return {"action": "hold"}
        if asset in self.pending:
            return {"action": "hold"}
        if not (mom4 > p["mom4_enter"] and mom32 > p["mom32_enter"]):
            return {"action": "hold"}

        strong = mom4 > p["mom4_strong"] and mom32 > p["mom32_strong"]
        size = p["size_strong"] if strong else p["size"]
        total = self._total_holdings()
        if self._exposure_pct(total) + size > p["max_exposure"]:
            return {"action": "hold"}
        spend = total * size // 100
        reserved = sum(v for k, v in self.pending.values() if k == "buy")
        if spend > (self.balance - reserved) * 98 // 100:
            return {"action": "hold"}
        self.pending[asset] = ("buy", spend)
        return {"action": "buy", "pct": size}

    def _sell_all(self, asset):
        total = self._total_holdings()
        close_px = self.latest_close[asset]
        amount = (total * 100 // 100) * SCALE // close_px
        qty = amount if amount < self.pos[asset] else self.pos[asset]
        if qty <= 0:
            return {"action": "hold"}
        self.pending[asset] = ("sell", qty)
        return {"action": "sell", "pct": 100}


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            asset = msg["asset"]
            t = int(msg["t"])
            open_px = int(msg["open"])
            close_px = int(msg["close"])
        except (KeyError, TypeError, ValueError):
            out.write(json.dumps({"action": "hold"}) + "\n")
            out.flush()
            continue
        decision = bot.decide(asset, t, open_px, close_px)
        out.write(json.dumps(decision) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
