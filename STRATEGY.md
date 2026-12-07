# BTC Ledger — Strategy

Bot for "BTC Ledger: Trade 3 Assets, Keep the Most BTC"
(`u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`).

## Idea

Ride the trend, don't fight the noise. The three assets (ETH, SOL, RAY)
are quoted in BTC on 15-minute candles. The bot enters long when the
short and long momentum agree the asset is rising against BTC, then holds
through ordinary 15-minute noise with a wide trailing stop. It exits only
when the price falls 5% from its peak since entry. No shorting, no
leverage, no predictions beyond momentum.

## Signals (per asset, on BTC-quoted closes)

- `mom4` = close / close 4 candles ago − 1 (1-hour momentum)
- `mom32` = close / close 32 candles ago − 1 (8-hour momentum)
- Enter when `mom4 > 0.2%` **and** `mom32 > 0.5%`.
- Warm-up: no trades in the first 32 candles (a full 8-hour window is
  needed before the first signal is meaningful).

## Sizing

- Normal entry: 30% of total holdings.
- Strong entry (both momenta strong: `mom4 > 0.6%` and `mom32 > 1.5%`):
  40% of total holdings.
- Total exposure capped at 90% of holdings, so a BTC cash buffer always
  remains. One position per asset at a time; no pyramiding.
- A buy is only placed when the spend fits the BTC balance after
  reserving the spend of buys already waiting to fill (with a 2% safety
  margin), so the engine never rejects it for insufficient balance.

## Exits

- Trailing stop: sell the whole position when the close falls 5% below
  the highest close since entry.
- No exit on short-momentum reversal: grid testing showed a 1-hour
  reversal exit only churns — the bot re-entered higher and paid the
  0.3% fee both ways. The same held for an 8-hour reversal exit. Both
  are implemented as switches (`exit_mom4`, `exit_mom32`) and left off.
- Re-entry cooldown: 8 candles after an exit before the same asset can
  be bought again.
- No new entries in the final 24 candles (~6 hours): orders decided on
  the last step never fill, and late entries cannot be managed.

## Ledger

The bot keeps its own exact-integer ledger mirroring the engine: BTC in
pBTC, quantities in 10^-12 units, 0.3% fee, fills at the next candle's
open, in decision order. A pending buy's BTC still counts in total
holdings until it fills, exactly as the engine counts it. This keeps
sizing decisions on the same total holdings the grader sees.

## Tuning (practice window 1–4 Dec 2026, 288 steps)

Offline backtester replicating the engine's integer math; ~700 parameter
combinations grid-searched. Chosen parameters:

| parameter | value |
|---|---|
| mom4 / mom32 entry | 0.2% / 0.5% |
| strong thresholds | 0.6% / 1.5% |
| trailing stop | 5% |
| size / strong size | 30% / 40% |
| max exposure | 90% |
| cooldown | 8 candles |
| no-entry tail | 24 candles |

Practice result: **final 1.0797 BTC, score 1.0555, worst drawdown 2.24%,
3 trades, 0 rejected** (deterministic across runs). Entries: RAY step 46,
SOL step 67, ETH step 128 — all held to the end of the window.

Split-half stability (fresh capital each half, history preloaded):

- First half (1–2 Dec, flat market: ETH +0.06%, SOL −0.88%, RAY +0.39%):
  score 0.9879 — about the best any tested variant did there, and on par
  with the best buy-and-hold in that chop.
- Second half (3–4 Dec, rally: ETH +9.4%, SOL +8.1%, RAY +8.6%):
  score 1.0447.

For reference, buy-and-hold from step 32 scores 1.0635 (ETH) / 1.0381
(SOL) / 1.0628 (RAY) on the full practice window — the bot gives up a
little of the rally in exchange for a bounded loss if the final window
turns down: the worst case is the 5% trailing stop on at most 90%
exposure, roughly a 4–5% equity drawdown before it is out.

## Risks

- The final window (11–14 Dec) is unseen. If it trends down, the bot
  enters on counter-trend bounces and exits on the trailing stop.
- Momentum signals are computed on closes but fills happen at the next
  candle's open, so every entry carries one candle of slippage.
- Only three assets exist; a single-asset shock moves the score.
