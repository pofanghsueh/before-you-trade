"""How likely is it that a price gets touched within the next 4, 12 or 24 hours?

The model turns the price swings of the last 30 days into an expected swing, and then looks up how often
moves of that relative size happened before. research/fit_odds.py shows where the numbers come from.
"""
import bisect
import json
import math
import pathlib

MODEL = json.loads((pathlib.Path(__file__).parent.parent / "results" / "odds.json").read_text())
HOURS = (4, 12, 24)
LONG, SHORT = 1, -1
CRASH = "2025-10-10"                                  # the worst day most coins have seen


def liquidation_distance(side, leverage, max_leverage):
    """How far the price can go against you. Isolated margin, maintenance margin is half of the initial margin at the highest leverage."""
    keep = 1 / (2 * max_leverage)
    return max(0.0, (1 / leverage - keep) / (1 - keep * side))


def hour_of_week(hour):
    """Hours since 1970 -> hour of the week. Monday 00:00 UTC is 0."""
    return (hour + 72) % 168


def swing(closes, last, hours, stock=False):
    """Expected swing over the next hours. `closes` are finished hourly closes, `last` is the start of the last one in hours since 1970."""
    longest = max(MODEL["windows"])
    if len(closes) <= longest:
        return None
    # stocks hardly move while the exchange is closed, so their swings are compared with what is usual at that hour
    usual = (lambda n: MODEL["week"][hour_of_week(last + n)]) if stock else (lambda n: 1)
    count = len(closes)
    squares = [math.log(closes[i] / closes[i - 1]) ** 2 / usual(i - count + 1) for i in range(count - longest, count)]
    first, *weights = MODEL["stocks" if stock else "crypto"][str(hours)]["weights"]
    level = first + sum(w * 0.5 * math.log(sum(squares[-n:]) / n + 1e-9) for w, n in zip(weights, MODEL["windows"]))
    return math.exp(level) * math.sqrt(sum(usual(n) for n in range(1, hours + 1)))


def chance(distance, closes, last, hours, stock=False):
    """Chance that the price moves `distance` in one direction within the next hours. None without 30 days of prices."""
    expected = swing(closes, last, hours, stock)
    if expected is None:
        return None
    m = MODEL["stocks" if stock else "crypto"][str(hours)]
    return m["chance"][bisect.bisect_right(m["edges"], distance / expected)]


def chances(distance, closes, last, stock=False):
    """The chance for every period. What can happen within 4 hours can also happen within 12, so it never goes down."""
    found, most = {}, 0
    for hours in HOURS:
        p = chance(distance, closes, last, hours, stock)
        if p is None:
            return None
        found[hours] = most = max(most, p)
    return found


def leverage_under(limit, side, max_leverage, closes, last, stock=False):
    """Highest whole leverage that keeps the chance of liquidation within 24 hours under the limit. 0 if even 1x does not."""
    best = 0
    for leverage in range(1, max_leverage + 1):
        p = chances(liquidation_distance(side, leverage, max_leverage), closes, last, stock)
        if p is None or p[24] >= limit:
            break
        best = leverage
    return best


def track_record(p, hours, stock=False):
    """What happened when the model said about this much: said, longs, shorts. None if it said so too rarely."""
    rows = MODEL["stocks" if stock else "crypto"][str(hours)]["record"]
    near = min(rows, key=lambda r: abs(math.log(r["said"] / max(p, 1e-6))))
    return near if 0.6 <= p / near["said"] <= 1.6 else None


def quiet(last):
    """Do the next 24 hours fall mostly on a weekend, when stocks hardly move?"""
    return sum(MODEL["week"][hour_of_week(last + n)] for n in range(1, 25)) / 24 < 0.5


def tested(stock=False):
    """First and last day of the prices that the track record comes from."""
    return MODEL["stocks" if stock else "crypto"]["24"]["tested"]


def worst_day(days, side):
    """The day that would have hurt most: 10 October 2025 for longs if the coin traded then, otherwise the worst on record.

    `days` are (date, high, low, close). Returns date, move at the most extreme trade, move at the close.
    """
    moves = [(d, 1 - low / before if side == LONG else high / before - 1, side * (1 - close / before))
             for (_, _, _, before), (d, high, low, close) in zip(days, days[1:]) if before > 0]
    if side == SHORT:
        moves = moves[2:]                              # the first days after a listing are not typical
    if not moves:
        return None
    known = [m for m in moves if str(m[0]) == CRASH] if side == LONG else []
    return known[0] if known else max(moves, key=lambda m: m[1])
