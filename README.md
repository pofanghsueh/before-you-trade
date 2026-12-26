# Before you trade

**Checks the reason and the risk of a crypto trade before you make it.** [中文](README.zh-TW.md)

Tell Claude Code or Codex what you plan, the way you would tell a friend:

> I want to long SOL at 20x. RSI is oversold, so it should bounce.

It looks up live prices and checks both halves of that sentence. On 26 December 2026 it found (shortened):

```
THE RISK
  Liquidated if the price falls 2.6% to 58.281 (isolated margin, small position, opened now).
  Chance of touching that price: about 6% within 4 hours, about 24% within 12 hours, about 41% within 24 hours.
  Track record, Sep to Dec 2026: when it said 42% for 24 hours, it happened to 50% of longs.

THE REASON
  "RSI below 30 is oversold"
    Right now: no. It did not apply to SOL on any of the last 7 days.
    Verdict: no evidence.
    Result: afterwards, these coins did 1.7 points worse than the average coin on the same days.
```

So this position had about a 41% chance of being liquidated within a day, and SOL was not even oversold.

- **The reason.** We tested 26 sayings that traders repeat every day, on every coin of one exchange, including the ones that died. 25 had enough data. **None of them held up.**
- **The risk.** You get the chance of liquidation within 4, 12 and 24 hours, and next to it how far off that number has been.

It needs no account, no key and no wallet address. It never places an order, and it does not tell you what to buy.

## Install

| Claude Code | Codex |
|---|---|
| `/plugin marketplace add pofanghsueh/before-you-trade` | `codex plugin marketplace add pofanghsueh/before-you-trade` |
| `/plugin install before-you-trade@before-you-trade` | `codex plugin add before-you-trade@before-you-trade` |

If the terminal says `command not found: codex`, you use Codex inside the ChatGPT desktop app. On a Mac, write `/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex` instead of `codex`. If the connection is blocked, allow `api.hyperliquid.xyz`, the only address the skill uses. We tried whole conversations in Claude Code. In Codex we only tested the installation so far.

You can also use it without an agent. It needs Python 3.9 or newer and nothing else:

```
git clone https://github.com/pofanghsueh/before-you-trade
cd before-you-trade/skills/before-you-trade
python3 scripts/check.py trade SOL long 20 --because rsi_low
```

- `--liquidation 55` instead of the leverage: for a position that is already open, with cross margin or on another exchange. Use the liquidation price that your exchange shows.
- `--stop 59 --target 62`: the chance that these prices are touched within 24 hours.
- `python3 scripts/check.py sayings`: all sayings and their verdicts.

It covers all coins on Hyperliquid, and the stocks, indexes and commodities that trade there, such as `NVDA`, `SP500` and `GOLD`.

## The reason: do trading sayings work?

![Edge of every rule over other coins](skills/before-you-trade/results/chart.svg)

Most backtests look at the coins you can trade today, add up the profit of every signal, and call it a day. Tested like that, **7 of these 26 rules "work"**.

Take "it touched the lower Bollinger band". The usual test says you make 1.3% per trade, with more than 6,000 signals behind it. But on the very same days, the average coin made 1.4%. And more than a third of all signals came on just 30 days. Count every day once, and the rule ends up 1.6 points *behind* the other coins.

The fair test differs in four ways:

1. **Dead coins count.** 58 of the 235 contracts have been delisted, and they stay in.
2. **Same-day comparison.** A rule about which coin to buy has to beat the other coins on the same day.
3. **Fake rivals.** Every rule competes with 2,000 meaningless copies of itself, made by handing its signals to random other coins.
4. **A higher bar for many tries.** If you test 26 rules, one will look good by luck. The bar takes that into account.

[METHOD.md](METHOD.md) has the details, and [results.json](skills/before-you-trade/results/results.json) all numbers. A rule cannot look into the future by accident. It only gets to see today and the past, and asking for tomorrow raises an error.

### All results

*Edge* is how many percentage points the rule did better than other coins per trade, in the direction it claims. *Needed to pass* is the edge it would have taken to hold up. Where that number is large, this data can only detect very large effects, so "no evidence" says little.

<!-- table -->
| Rule | What was tested | Usual test | Edge over other coins | 95% interval | Needed to pass | Verdict |
|---|---|---|--:|---|--:|---|
| **Proverbs** | | | | | | |
| Buy the dip | Down 20% or more in one day. Held 7 days | no | 0.0 | −7.1 to +7.2 | +11.8 | No evidence |
| Winners keep winning | 30-day change in the top 10% of all coins. Held 7 days | no | 0.0 | −0.6 to +0.7 | +1.0 | No evidence |
| It's down 90%, how much lower can it go? | 90% or more below its highest close. Held 30 days | no | +1.7 | −4.4 to +7.8 | +11.4 | No evidence |
| Don't chase the pump | Up 50% or more in one day. Held 30 days | no | +3.6 | −10.2 to +17.4 | +26.0 | No evidence |
| New listings always dump | Seventh day of trading. Held 30 days | no | +6.4 | −5.0 to +17.8 | +19.6 | No evidence |
| Under a cent, so it has more room to run | One token costs less than $0.01. Held 30 days | works | +6.1 | −7.0 to +19.3 | +21.4 | No evidence |
| Nothing but blue sky above | Highest close ever, after at least 90 days of trading. Held 30 days | works | +0.5 | −10.2 to +11.2 | +21.7 | No evidence |
| **Indicators** | | | | | | |
| RSI below 30 is oversold | 14-day RSI below 30. Held 7 days | no | −1.7 | −3.8 to +0.5 | +3.5 | No evidence |
| RSI above 70 is overbought | 14-day RSI above 70. Held 7 days | no | +0.5 | −1.1 to +2.2 | +2.9 | No evidence |
| Golden cross | 50-day average crosses above the 200-day average. Held 30 days | no | −2.1 | −5.9 to +1.7 | +7.6 | No evidence |
| Death cross | 50-day average crosses below the 200-day average. Held 30 days | works | +2.3 | −0.6 to +5.1 | +5.2 | No evidence |
| MACD crossed up | MACD (12, 26, 9) crosses above its signal line. Held 7 days | no | −0.3 | −1.0 to +0.3 | +1.3 | No evidence |
| It touched the lower Bollinger band | Close below the 20-day average minus 2 standard deviations. Held 7 days | works | −1.6 | −2.8 to −0.4 | +2.0 | No evidence |
| The squeeze comes before the big move | Bollinger bands at their narrowest in 120 days. Held 7 days | works | −2.3% | −11.5% to +7.0% | +17.1% | No evidence |
| **Patterns** | | | | | | |
| Buy the breakout | Highest close in 20 days. Held 7 days | works | −0.4 | −1.6 to +0.8 | +1.9 | No evidence |
| Three green candles in a row | Three days up, each at least 1%. Held 3 days | no | −0.9 | −1.5 to −0.2 | +1.1 | No evidence |
| A hammer marks the bottom | Long lower wick after a 10% fall in 7 days. Held 3 days | no | −0.1 | −0.8 to +0.7 | +1.2 | No evidence |
| It bounces at the 0.618 Fibonacci level | After a 50% rise within 60 days, falls through 61.8% of that rise. Held 7 days | works | +0.2 | −1.5 to +1.9 | +2.7 | No evidence |
| Volume comes before price | 3 times the usual volume while the price moves less than 3%. Held 7 days | no | +0.9 | −0.8 to +2.5 | +3.0 | No evidence |
| **Other traders** | | | | | | |
| High funding means the top is near | Funding above 50% a year. Held 7 days | no | +1.8 | −4.0 to +7.5 | +12.1 | No evidence |
| Negative funding means a short squeeze is coming | Funding below -50% a year. Held 7 days | no | −2.2 | −5.3 to +0.8 | +5.4 | No evidence |
| The laggards will catch up | Bitcoin up 3% or more, this coin up less than half of that. Held 3 days | no | −0.5 | −1.1 to +0.2 | +1.1 | No evidence |
| **Timing** | | | | | | |
| Bitcoin moves first, then the altcoins | Bitcoin up 5% or more in one day. Held 3 days | no | +1.6 | −1.6 to +4.7 | +4.8 | No evidence |
| Weekends bleed | Saturdays and Sundays (UTC). Held 1 day | no | 0.0 | −0.4 to +0.3 | +0.6 | No evidence |
| Uptober | Every day of October. Held 1 day | no |  |  |  | Not enough data |
| Buy the new moon, sell the full moon | Bought at the new moon. Held 14 days | no | +1.4 | −1.9 to +4.6 | +5.4 | No evidence |
<!-- end -->

**How to read this**

- **None of the 25 rules that could be judged held up**, and none got as far as a hint.
- **Two leaned the wrong way.** Coins below the lower Bollinger band and coins with three green candles in a row did slightly worse than the rest. With this many rules tested, both could still be luck.
- **Being right often is not the same as making money.** After a +50% day and after a new listing, coins did worse than the typical coin about two times out of three (65% and 68%). But the few that kept rising went so far that the average shows nothing reliable.
- **Some rules are hard to test.** For 20% dips, pumps, new listings, all-time highs, coins under a cent, coins that lost 90% and high funding, only an edge of more than 11 points would have passed.
- **Uptober cannot be judged.** The data contains four Octobers.

## The risk: how good are the odds?

The model looks at the price swings of the last 30 days. It was fitted on one half of the data and checked on the other half, 2026-09-26 to 2026-12-24, on 15 coins:

| It said | Longs | Shorts |
|--:|--:|--:|
| 3% | 6% | 2% |
| 9% | 12% | 7% |
| 22% | 26% | 19% |
| 42% | 50% | 37% |
| 65% | 71% | 60% |

Longs were liquidated more often than it said, and shorts less often. The median coin fell 45% in those three months. The model does not know where the market is going. It also does not see sudden crashes coming, so every check adds what would have happened on 10 October 2025, the worst day on record for 94% of the coins that traded then.

[research/fit_odds.py](research/fit_odds.py) shows how it is made. Run it to check the model on current prices, which takes about 5 minutes.

## Test your own rule

```bash
cd skills/before-you-trade
python3 scripts/check.py download
python3 scripts/check.py test examples/my_rule.py
```

A rule is a few lines:

```python
from rules import BUY, rule

@rule("Buy after five red days", "Five falling days in a row", BUY, 7)
def five_red(t):
    return all(t.change(1, n) < 0 for n in range(5))
```

On this data the usual test says this rule works. The fair test puts it 0.6 points behind the other coins.

The tool remembers how many different rules you have tried and raises the bar each time. `examples/fibonacci.py` uses this to ask whether 0.618 is any better than 0.55 or 0.68. It is not. The usual test says all five levels it tries work, and the fair test puts all of them within 0.7 points of zero.

The download takes about 30 minutes because it stays below the public rate limit. You can stop it and start again later. `python3 scripts/check.py run` then repeats all tests in about 20 seconds and should give the same numbers, because the data ends on a fixed date. The price data behind this page has the fingerprint `a29c11f10b624239`.

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to add a rule. Rules that fail are as welcome as rules that work.

## What this does not show

- One exchange, from April 2023 to December 2026. The sayings were tested on crypto only.
- "No evidence" is not proof that a saying is useless. It may work in a version, a combination or a market that is not tested here.
- Funding payments are not included in the test of the sayings, and the assumed cost of 0.20% per trade is too low for the smallest coins.
- The liquidation price is for isolated margin on Hyperliquid. Other exchanges and cross margin differ.
- A low chance of liquidation is not safety, and nothing here says where a price will go.

## Similar projects

- Liquidation odds: [Halley](https://github.com/grov442-cyber/halley), [Touch Odds](https://github.com/AbrahamPaulJ/touch-odds) and [LiqShield](https://github.com/Liqshield/liqshield-mcp).
- Tests of sayings and strategies: [mara-ai-lab](https://github.com/maraai-dev/mara-ai-lab) and [crypto-sharpe-zoo](https://github.com/oladri-renuka/crypto-sharpe-zoo).

## License

MIT. Prices come from Hyperliquid's public API and are not included here. This project is not affiliated with Hyperliquid, Anthropic or OpenAI. These are statistics about the past, not financial advice.
