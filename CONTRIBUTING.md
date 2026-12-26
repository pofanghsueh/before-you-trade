# Adding a rule

1. Add it to `skills/before-you-trade/scripts/rules.py`, and add its key to the table in `SKILL.md`. Most rules are three lines; copy one that looks similar.
2. Use the saying the way traders say it, and write down exactly what is tested.
3. Choose the numbers before you run it. If you tried several versions, say so in the pull request and list all of them.
4. Run `python3 -m unittest` in the top folder. One test removes the future and checks that your rule still gives the same signals.
5. Run `python3 scripts/check.py run` in `skills/before-you-trade` and include the changed files.

Rules that fail are as welcome as rules that work. A pull request is not judged by its result.

A Chinese name in `scripts/chinese.py` is optional. Without one, the table shows the English text.

## What a rule can ask

`t` is one coin at today's close.

| | |
|---|---|
| `t.close(n)`, `t.open(n)`, `t.high(n)`, `t.low(n)`, `t.volume(n)` | Price or dollar volume `n` days ago, `0` is today |
| `t.change(days, ago)` | Price change, `0.10` is +10% |
| `t.sma(days, ago)`, `t.spread(days, ago)` | Average and standard deviation of closes |
| `t.highest(days, ago)`, `t.lowest(days, ago)`, `t.record(ago)` | Highest or lowest close of a period, highest close ever |
| `t.rsi(days, ago)`, `t.macd(ago)`, `t.usual_volume(days, ago)` | Indicators |
| `t.rank(days)` | Where the coin's change stands among all coins today, from 0 to 1 |
| `t.btc` | Bitcoin on the same day, with all of the above |
| `t.funding`, `t.age`, `t.date`, `t.unit_price`, `t.name` | Everything else |

Asking about tomorrow raises an error. If a coin is too young for a question, the rule gives no signal that day.
