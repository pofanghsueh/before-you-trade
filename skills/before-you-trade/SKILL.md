---
name: before-you-trade
description: Checks a crypto or perpetual futures trade before it is made. Gives the chance of liquidation within 4, 12 and 24 hours at a given leverage, and says whether the reason for the trade (RSI oversold, golden cross, buy the dip, breakout, Fibonacci, funding, new listings and more) held up when tested on every Hyperliquid coin. Use when someone plans, holds or sizes a long or short, asks how much leverage is too much, asks about liquidation risk, or gives a trading saying as a reason. Also for 做多, 做空, 槓桿, 合約, 爆倉, 抄底.
license: MIT
compatibility: Needs Python 3.9 or newer and internet access to api.hyperliquid.xyz
---

# Before you trade

A trade has a reason and a risk. This skill checks both with one command. It never places orders and never needs an account, a key or a wallet address.

## Check a trade

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" trade SOL long 20 --because rsi_low
```

If `${CLAUDE_SKILL_DIR}` was not filled in, use the folder this file is in. On Windows the command may be `python` instead of `python3`. If the network is blocked, ask the user to allow `api.hyperliquid.xyz`.

- **Market**: crypto such as `BTC` or `PEPE`, and also stocks, indexes and commodities that trade on Hyperliquid, such as `NVDA`, `SP500` or `GOLD`.
- **Side**: `long` or `short`.
- **Leverage**: a number. If the user did not give one, ask. Do not guess.
- `--liquidation PRICE`: for a position that is **already open**, with cross margin, or on another exchange. Ask for the liquidation price that the exchange shows. The leverage can then be left out. Without this option the numbers are for a position opened now.
- `--because KEY`: the reason, from the table below. Repeat it for several reasons. Leave it out if the user gave no reason or if nothing in the table fits.
- `--stop PRICE` and `--target PRICE`: the chance that these prices are touched within 24 hours.

For a question about a saying without a trade, use `check.py saying KEY`. `check.py sayings` lists all verdicts.

## Which key fits the reason

| Key | The saying |
|---|---|
| `dip` | Buy the dip (down 20% or more in one day) |
| `winners` | Winners keep winning (30-day change in the top 10% of all coins) |
| `down_90` | It's down 90%, how much lower can it go? (90% or more below its highest close) |
| `pump` | Don't chase the pump (up 50% or more in one day) |
| `listing` | New listings always dump (seventh day of trading) |
| `cheap` | Under a cent, so it has more room to run (one token costs less than $0.01) |
| `blue_sky` | Nothing but blue sky above (highest close ever, after at least 90 days of trading) |
| `rsi_low` | RSI below 30 is oversold (14-day RSI below 30) |
| `rsi_high` | RSI above 70 is overbought (14-day RSI above 70) |
| `golden_cross` | Golden cross (50-day average crosses above the 200-day average) |
| `death_cross` | Death cross (50-day average crosses below the 200-day average) |
| `macd_up` | MACD crossed up (MACD (12, 26, 9) crosses above its signal line) |
| `bollinger` | It touched the lower Bollinger band (close below the 20-day average minus 2 standard deviations) |
| `squeeze` | The squeeze comes before the big move (Bollinger bands at their narrowest in 120 days) |
| `breakout` | Buy the breakout (highest close in 20 days) |
| `three_green` | Three green candles in a row (three days up, each at least 1%) |
| `hammer` | A hammer marks the bottom (long lower wick after a 10% fall in 7 days) |
| `fibonacci` | It bounces at the 0.618 Fibonacci level (after a 50% rise within 60 days, falls through 61.8% of that rise) |
| `quiet_volume` | Volume comes before price (3 times the usual volume while the price moves less than 3%) |
| `funding_high` | High funding means the top is near (funding above 50% a year) |
| `funding_negative` | Negative funding means a short squeeze is coming (funding below -50% a year) |
| `laggards` | The laggards will catch up (Bitcoin up 3% or more, this coin up less than half of that) |
| `alts_follow` | Bitcoin moves first, then the altcoins (Bitcoin up 5% or more in one day) |
| `weekend` | Weekends bleed (Saturdays and Sundays (UTC)) |
| `uptober` | Uptober (every day of October) |
| `new_moon` | Buy the new moon, sell the full moon (bought at the new moon) |

Match the meaning, not the words: "it's oversold" is `rsi_low`, "everyone is long, it has to drop" is `funding_high`. If nothing fits, say that this reason was not tested. If the user's version differs from the tested one, say what was tested. An RSI of 40 is not `rsi_low`.

## How to answer

Answer in the user's language, in a few sentences, in this order:

1. **The risk**: how far the price has to move, and the chance within 24 hours. Add the track record line. It says whether the number was too low or too high for this side in the months that were checked.
2. **The reason**: whether the saying held up, and whether it applies right now. If it does not apply right now, say that first. People often misremember the chart.
3. **What this leaves open**, only if it matters here: a weak test, a stock instead of a coin, a quiet weekend, a reason that was not tested.

Keep to what the numbers say:

- "No evidence" means the data can't tell the saying apart from luck. It does not mean the saying is proven wrong.
- A low chance is not safety. The model does not see sudden crashes coming, so mention the crash line when the chance looks small.
- Do not tell the user to make or skip the trade, and do not call any leverage safe. The "under 5%" line is a statistic. Holding for longer raises the chance.
- The calculated liquidation price is for Hyperliquid with isolated margin. On other exchanges and with cross margin it differs.
- "That speaks for the saying, but could be luck" is not support for the trade.
- Do not explain why a saying failed or why a backtest looked good, beyond what the output says. The test shows what happened, not why. So leave out guesses such as "that was just the whole market falling".
- If the command fails, say so. Do not estimate the numbers yourself.

## Test a new rule

When the user wants to know whether their own rule works, write it like `examples/my_rule.py` and run:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" test my_rule.py
```

This needs the price history. If it is missing, ask before running `check.py download`, because that takes about 30 minutes. Fix the numbers in the rule before running it. The tool counts how many versions were tried and raises the bar each time, so do not search for a version that passes.
