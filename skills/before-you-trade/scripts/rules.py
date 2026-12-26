"""The rules. Each one gets a coin at today's close and answers: is this the moment?

To add one, copy any of them. `side` is what the saying tells you to do: BUY or AVOID.
"""
import datetime as dt
from dataclasses import dataclass
from typing import Callable

BUY, AVOID = 1, -1


@dataclass
class Rule:
    saying: str                  # the way people say it
    exact: str                   # what is tested, in words
    side: int
    days: int                    # how long the trade is held
    when: Callable
    group: str = "Your rule"
    market: bool = False         # True: about when to buy, not which coin
    size: bool = False           # True: about the size of the move, not its direction
    min_age: int = 30
    needs_funding: bool = False
    seen: bool = False           # the author had seen a similar result before

    @property
    def key(self): return self.when.__name__


RULES = []


def rule(saying, exact, side, days, **more):
    def keep(when):
        RULES.append(Rule(saying, exact, side, days, when, **more))
        return when
    return keep


# --- Proverbs ---------------------------------------------------------------

@rule("Buy the dip", "Down 20% or more in one day", BUY, 7, group="Proverbs")
def dip(t):
    return t.change(1) <= -0.20


@rule("Winners keep winning", "30-day change in the top 10% of all coins", BUY, 7, group="Proverbs")
def winners(t):
    return t.rank(30) >= 0.9


@rule("It's down 90%, how much lower can it go?", "90% or more below its highest close", BUY, 30, group="Proverbs")
def down_90(t):
    return t.close() <= 0.1 * t.record()


@rule("Don't chase the pump", "Up 50% or more in one day", AVOID, 30, group="Proverbs", seen=True)
def pump(t):
    return t.change(1) >= 0.50


@rule("New listings always dump", "Seventh day of trading", AVOID, 30, group="Proverbs", min_age=0, seen=True)
def listing(t):
    return t.age == 7


@rule("Under a cent, so it has more room to run", "One token costs less than $0.01", BUY, 30, group="Proverbs")
def cheap(t):
    return t.unit_price < 0.01


@rule("Nothing but blue sky above", "Highest close ever, after at least 90 days of trading", BUY, 30, group="Proverbs")
def blue_sky(t):
    return t.age >= 90 and t.close() > t.record(1)


# --- Chart indicators -------------------------------------------------------

@rule("RSI below 30 is oversold", "14-day RSI below 30", BUY, 7, group="Indicators")
def rsi_low(t):
    return t.rsi(14) < 30


@rule("RSI above 70 is overbought", "14-day RSI above 70", AVOID, 7, group="Indicators")
def rsi_high(t):
    return t.rsi(14) > 70


@rule("Golden cross", "50-day average crosses above the 200-day average", BUY, 30, group="Indicators")
def golden_cross(t):
    return t.sma(50) > t.sma(200) and t.sma(50, 1) <= t.sma(200, 1)


@rule("Death cross", "50-day average crosses below the 200-day average", AVOID, 30, group="Indicators")
def death_cross(t):
    return t.sma(50) < t.sma(200) and t.sma(50, 1) >= t.sma(200, 1)


@rule("MACD crossed up", "MACD (12, 26, 9) crosses above its signal line", BUY, 7, group="Indicators")
def macd_up(t):
    return t.macd() > 0 and t.macd(1) <= 0


@rule("It touched the lower Bollinger band", "Close below the 20-day average minus 2 standard deviations", BUY, 7, group="Indicators")
def bollinger(t):
    return t.close() < t.sma(20) - 2 * t.spread(20)


@rule("The squeeze comes before the big move", "Bollinger bands at their narrowest in 120 days", BUY, 7, group="Indicators", size=True)
def squeeze(t):
    now = t.spread(20) / t.sma(20)
    return t.age >= 140 and all(now <= t.spread(20, n) / t.sma(20, n) for n in range(1, 120))


# --- Chart patterns ---------------------------------------------------------

@rule("Buy the breakout", "Highest close in 20 days", BUY, 7, group="Patterns")
def breakout(t):
    return t.close() > t.highest(20, 1)


@rule("Three green candles in a row", "Three days up, each at least 1%", BUY, 3, group="Patterns")
def three_green(t):
    return all(t.change(1, n) >= 0.01 for n in range(3)) and t.change(1, 3) < 0.01


@rule("A hammer marks the bottom", "Long lower wick after a 10% fall in 7 days", BUY, 3, group="Patterns")
def hammer(t):
    body = abs(t.close() - t.open())
    top, bottom = max(t.close(), t.open()), min(t.close(), t.open())
    return t.change(7) <= -0.10 and bottom - t.low() >= 2 * body and t.high() - top <= body and bottom - t.low() >= 0.03 * t.close()


@rule("It bounces at the 0.618 Fibonacci level", "After a 50% rise within 60 days, falls through 61.8% of that rise", BUY, 7, group="Patterns")
def fibonacci(t):
    return retrace(t, 0.618)


def retrace(t, level):
    closes = [t.close(n) for n in range(60)]
    peak = max(range(60), key=closes.__getitem__)
    if peak == 0 or peak == 59:
        return False
    low, high = min(closes[peak:]), closes[peak]
    line = high - level * (high - low)
    return high >= 1.5 * low and closes[0] <= line < min(closes[1:peak + 1])


@rule("Volume comes before price", "3 times the usual volume while the price moves less than 3%", BUY, 7, group="Patterns")
def quiet_volume(t):
    return t.volume() >= 3 * t.usual_volume(20, 1) and abs(t.change(1)) < 0.03 and t.usual_volume(20, 1) > 0


# --- Other traders ----------------------------------------------------------

@rule("High funding means the top is near", "Funding above 50% a year", AVOID, 7, group="Other traders", needs_funding=True, seen=True)
def funding_high(t):
    return t.funding >= 0.50


@rule("Negative funding means a short squeeze is coming", "Funding below -50% a year", BUY, 7, group="Other traders", needs_funding=True)
def funding_negative(t):
    return t.funding <= -0.50


@rule("The laggards will catch up", "Bitcoin up 3% or more, this coin up less than half of that", BUY, 3, group="Other traders")
def laggards(t):
    return t.btc.change(1) >= 0.03 and t.change(1) < t.btc.change(1) / 2


# --- Timing -----------------------------------------------------------------

@rule("Bitcoin moves first, then the altcoins", "Bitcoin up 5% or more in one day", BUY, 3, group="Timing", market=True)
def alts_follow(t):
    return t.change(1) >= 0.05


@rule("Weekends bleed", "Saturdays and Sundays (UTC)", AVOID, 1, group="Timing", market=True)
def weekend(t):
    return t.date.weekday() in (4, 5)


@rule("Uptober", "Every day of October", BUY, 1, group="Timing", market=True)
def uptober(t):
    return (t.date + dt.timedelta(1)).month == 10


@rule("Buy the new moon, sell the full moon", "Bought at the new moon", BUY, 14, group="Timing", market=True)
def new_moon(t):
    return moon_age(t.date) < 1


def moon_age(day):
    """Days since the last new moon, at the end of the day (UTC)."""
    first = dt.datetime(2000, 1, 6, 18, 14)
    end = dt.datetime.combine(day, dt.time()) + dt.timedelta(1)
    return (end - first).total_seconds() / 86400 % 29.530588853
