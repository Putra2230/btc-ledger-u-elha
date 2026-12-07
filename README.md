# BTC Ledger: Trade 3 Assets, Keep the Most BTC

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Putra2230/btc-ledger-u-elha/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Putra2230/btc-ledger-u-elha/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

<sub>Entered on [make.fun](https://make.fun/?r=y42a41xa)</sub>

A deterministic Python bot (stdlib only) for the [BTC Ledger bounty](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) on make.fun. It starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles.

**Strategy:** dual-horizon momentum — enter long when the 1-hour and 8-hour momentum agree upward, size 30% of holdings (40% when both signals are strong), exit fully on a 5% trailing stop from the peak since entry. No new entries in the final ~6 hours. See [STRATEGY.md](STRATEGY.md) for the full reasoning and tuning results.

**Practice window (1–4 Dec 2026):** final 1.0797 BTC, score 1.0555, worst drawdown 2.24%, 3 trades, deterministic across runs.

**Run it:** `python3 main.py` — it reads one JSON candle per line on stdin (`{"asset","t","open","high","low","close","volume"}`) and writes one JSON decision per line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":N}` / `{"action":"sell","pct":N}`).
