# How every saying is judged

This file covers the sayings. How the chance of liquidation is made is in `research/fit_odds.py`.

It was written before any rule was run. Everything that changed after seeing results is listed at the bottom.

There is no outside proof of that order, so treat it as a statement by the author. What you can check yourself is that every rule goes through the same code, and that running it again gives the same numbers.

## Data

- Daily prices of every Hyperliquid perpetual, **including the ones that were delisted**, up to the cutoff date in `scripts/data.py`.
- A coin counts on a given day if it traded that day, has traded for at least 30 days, and its median daily volume over the last 30 days is at least $250,000. Rules about new listings skip the age requirement.
- A day counts if at least 10 coins count on it.
- If a coin is delisted during a trade, the trade ends at its last price.
- Funding rates come from a fixed random sample of 60 coins, up to eight 500-hour stretches each. Downloading all of it would take more than six hours at the public rate limit.

## What is measured

- The signal uses prices up to and including today's close. The trade opens at that close and is held for the number of days written next to the rule.
- **Rules about which coin to pick** are compared with the average of all coins that count on the same day, the coin itself included. If everything went up 10%, a rule that made 10% gets zero.
- **Rules about when to buy** (weekends, October, the moon) use the average of all coins and compare the rule's days with all days.
- The one rule about the size of moves compares the move with what is usual for that coin, and then with the same number for other coins that day.
- Results are averaged by day first, so a day on which 80 coins give a signal does not count 80 times.
- Effects are shown in the direction the rule claims. A positive number means the rule was right.

## Uncertainty

Trades that overlap are not independent. Time is cut into blocks of 30 days or twice the holding time, whichever is longer. The error is estimated from the differences between blocks, with a Student t distribution on the number of blocks minus one.

That formula alone is too generous. Before looking at any real result it was tried on fake rules, and 7% of them came out with p < 0.05 instead of 5%. For some rules it was 13%. So every rule also has to compete with **2,000 fake versions of itself**:

- For rules about coins, each coin's signal days are handed to another, randomly chosen coin. The fake has just as many signals on the same days, but it no longer knows anything about the coin.
- For rules about timing, the signal days are moved around inside their own block of time.

The p-value is the larger of the two: the one from the formula and the share of fakes that did at least as well. The interval is widened in the same way.

Testing many rules means some will look good by luck. The p-values are therefore corrected with Holm's method over all rules in the list.

## Verdicts

| Verdict | Condition |
|---|---|
| Not enough data | Signals in fewer than 10 blocks |
| Holds up | Corrected p < 0.05 in the claimed direction, still positive after 0.20% costs, positive in both halves of the period, and positive when the trade opens one day late |
| Hint | p < 0.05 before correction in the claimed direction, but something in the line above failed |
| Backwards | Corrected p < 0.05 in the opposite direction |
| No evidence | Everything else |

"No evidence" does not prove that a rule is useless. It means this data cannot tell it apart from luck. The interval shows how large an effect could still be hiding.

## What the author had seen before

Three rules were not blind. In earlier work on overlapping data the author had already seen that coins do badly after a +50% day, after listing, and when funding is high. The other rules had not been tested by the author on this data.

## Not covered

- Funding paid or received while holding is not included in the results.
- One exchange and about three and a half years. Other markets and periods may differ.
- A daily close is not an order book. The 0.20% cost is a guess that is too low for the smallest coins. It is not applied to the rule about the size of moves, because nothing is bought.

## Changes after the first run

The rules, the data, the test and the verdicts have not changed. The two funding rules were run last, because their data was still downloading; the results of the other 24 were already known by then. The words "all other coins" in *What is measured* were corrected, because the average includes the coin itself. Two things were added to the report:

- **The usual test**, to show how the same rules look in a careless backtest: only coins that still exist, no comparison with other coins, and every signal counted as independent. "Works" means a profit after 0.20% costs with p < 0.05.
- **Needed to pass**, the effect a rule would have needed to hold up with 25 rules on the list. Where this is large, the test is weak, and "no evidence" says little.

The tests were later merged with the liquidation odds into one project. File names in this text were updated.
