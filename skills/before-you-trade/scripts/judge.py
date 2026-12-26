"""The same test for every rule. The method is explained in METHOD.md."""
import math
import random
from dataclasses import dataclass, field

COST, MIN_BLOCKS, LEVEL, FAKES = 0.002, 10, 0.05, 2000
HOLDS, HINT, NOTHING, BACKWARDS, TOO_FEW = "Holds up", "Hint", "No evidence", "Backwards", "Not enough data"


@dataclass
class Result:
    rule: object
    signals: int = 0
    coins: int = 0
    days: int = 0
    blocks: int = 0
    effect: float = 0.0          # in the direction the rule claims; 0.01 means one percentage point
    low: float = 0.0
    high: float = 0.0
    p: float = 1.0
    corrected: float = 1.0
    right: float = 0.0           # how often the rule was right
    fakes: int = 0
    beaten: int = 0              # how many of its own fakes the rule beat
    halves: tuple = (0.0, 0.0)
    late: float = 0.0            # effect when the trade opens one day late
    needed: float = 0.0          # the effect it would have taken to pass with 25 rules tried
    usual: float = 0.0           # average profit per signal in the usual, careless test
    usual_works: bool = False    # what that test would have said
    verdict: str = TOO_FEW
    why: list = field(default_factory=list)


class Judge:
    def __init__(self, market):
        self.m = market
        self.tables = {}

    def outcome(self, n, i, days, late, size):
        """Return of coin n when bought at the close of day i. None if the data ends first."""
        c = self.m.coins[n]
        start, end = i + late, i + late + days
        if end >= len(c.close):
            if c.day[-1] >= self.m.last - 1 or start >= len(c.close) - 1:
                return None
            end = len(c.close) - 1                     # delisted: out at the last price
        move = c.close[end] / c.close[start] - 1
        if not size:
            return move
        usual = c.series(("usual", days), lambda: _usual(c.close, days))[i]
        return abs(move) / usual if usual else None

    def table(self, days, late, size):
        """The average and the middle outcome of all coins per day, and every coin's distance to that average."""
        key = days, late, size
        if key not in self.tables:
            average, middle, gap = {}, {}, [{} for _ in self.m.coins]
            for d, members in self.m.members.items():
                values = sorted(v for v in (self.outcome(n, i, days, late, size) for n, i in members) if v is not None)
                if len(values) >= 10:
                    average[d] = sum(values) / len(values)
                    middle[d] = values[len(values) // 2]
            for n, c in enumerate(self.m.coins):
                for i, fine in enumerate(self.m.ok[n]):
                    if fine and c.day[i] in average:
                        value = self.outcome(n, i, days, late, size)
                        if value is not None:
                            gap[n][c.day[i]] = value - average[c.day[i]]
            self.tables[key] = average, middle, gap
        return self.tables[key]

    def daily(self, rule, signals, late=0):
        """Per day, how far the rule's coins did better than all coins."""
        average, _, gap = self.table(rule.days, late, rule.size)
        if rule.market:
            return {d: rule.side * average[d] for d, _, _ in signals if d in average}
        total, count = {}, {}
        for d, n, _ in signals:
            value = gap[n].get(d)
            if value is not None:
                total[d] = total.get(d, 0.0) + value
                count[d] = count.get(d, 0) + 1
        return {d: rule.side * v / count[d] for d, v in total.items()}

    def everything(self, rule, late=0):
        """What a rule about timing is compared with: all days."""
        return {d: rule.side * v for d, v in self.table(rule.days, late, rule.size)[0].items()} if rule.market else {}

    def right(self, rule, signals):
        """How often the coin beat the middle coin of that day, or the day beat the middle day."""
        average, middle, gap = self.table(rule.days, 0, rule.size)
        if rule.market:
            half = sorted(average.values())[len(average) // 2]
            hits = [rule.side * (average[d] - half) > 0 for d, _, _ in signals if d in average]
        else:
            hits = [rule.side * (gap[n][d] + average[d] - middle[d]) > 0 for d, n, _ in signals if d in gap[n]]
        return sum(hits) / len(hits) if hits else 0.0

    def judge(self, rule, signals=None, fakes=FAKES):
        signals = self.m.signals(rule) if signals is None else signals
        length = max(30, 2 * rule.days)
        days, everything = self.daily(rule, signals), self.everything(rule)
        value, error, blocks = effect(days, everything, length)
        r = Result(rule, len(signals), len({n for _, n, _ in signals if n >= 0}), len(days), blocks, value, right=self.right(rule, signals))
        r.usual, r.usual_works = self.careless(rule, signals)
        if blocks < 2 or not error:
            return r
        others = self.fakes(rule, signals, fakes)
        r.fakes, r.beaten = len(others), sum(abs(value) / error > x for x in others)
        reach = max([t_quantile(0.975, blocks - 1)] + others[int(0.95 * len(others)):][:1]) * error
        r.low, r.high = value - reach, value + reach
        r.needed = max([t_quantile(0.999, blocks - 1)] + others[int(0.998 * len(others)):][:1]) * error
        r.p = max(2 * (1 - t_cdf(abs(value) / error, blocks - 1)), (1 + r.fakes - r.beaten) / (1 + r.fakes))
        half = self.m.days[len(self.m.days) // 2]
        r.halves = tuple(effect({d: v for d, v in days.items() if (d >= half) == later},
                                {d: v for d, v in everything.items() if (d >= half) == later}, length)[0] for later in (False, True))
        r.late = effect(self.daily(rule, signals, 1), self.everything(rule, 1), length)[0]
        return r

    def careless(self, rule, signals):
        """The test most backtests use. Only here to show what it gets wrong.

        Only coins that still exist, no comparison with other coins, and every signal counted as independent.
        """
        if rule.market:
            average = self.table(rule.days, 0, rule.size)[0]
            values = [average[d] for d, _, _ in signals if d in average]
        else:
            values = [self.outcome(n, i, rule.days, 0, rule.size) for _, n, i in signals if not self.m.coins[n].delisted]
        values = [rule.side * (v - 1 if rule.size else v) for v in values if v is not None]
        if len(values) < 2:
            return 0.0, False
        mean = sum(values) / len(values)
        error = math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1) / len(values))
        return mean, mean > (0 if rule.size else COST) and math.erfc(mean / error / math.sqrt(2)) < LEVEL

    def fakes(self, rule, signals, count):
        """How extreme the result gets when the rule is meaningless.

        Coin rules: every coin's signal days are given to another coin.
        Timing rules: the signal days are moved around inside their own block of time.
        Returns the sorted sizes of the t values.
        """
        dice, out = random.Random(rule.key), []
        everything, length = self.everything(rule), max(30, 2 * rule.days)
        names = range(len(self.m.coins))
        known, per_coin = set(self.m.days), {}
        gap = self.table(rule.days, 0, rule.size)[2]
        for d, n, _ in signals:
            per_coin.setdefault(n, []).append(d)
        for _ in range(count):
            if rule.market:
                shift, moved = {}, set()
                for d, _, _ in signals:
                    k = d // length
                    if k not in shift:
                        shift[k] = dice.randrange(length)
                    moved.add(k * length + (d + shift[k]) % length)
                days = self.daily(rule, [(d, -1, -1) for d in moved if d in known])
            else:
                other = dice.sample(names, len(names))
                total, number = {}, {}
                for n, dates in per_coin.items():
                    own = gap[other[n]]
                    for d in dates:
                        if d in own:
                            total[d] = total.get(d, 0.0) + own[d]
                            number[d] = number.get(d, 0) + 1
                days = {d: rule.side * v / number[d] for d, v in total.items()}
            value, error, blocks = effect(days, everything, length)
            if blocks >= MIN_BLOCKS and error:
                out.append(abs(value) / error)
        return sorted(out)


def effect(days, everything, length):
    """Average of `days` minus the average of `everything`, with an error from blocks of time."""
    if not days:
        return 0.0, 0.0, 0
    mean = sum(days.values()) / len(days)
    base = sum(everything.values()) / len(everything) if everything else 0.0
    parts = {}
    for d, v in days.items():
        parts[d // length] = parts.get(d // length, 0) + (v - mean) / len(days)
    blocks = len(parts)
    for d, v in everything.items():
        parts[d // length] = parts.get(d // length, 0) - (v - base) / len(everything)
    if blocks < 2:
        return mean - base, 0.0, blocks
    return mean - base, math.sqrt(blocks / (blocks - 1) * sum(x * x for x in parts.values())), blocks


def verdicts(results, tries=None):
    """Fill in the corrected p-values and the verdicts. `tries` counts rules tested elsewhere as well."""
    tested = sorted((r for r in results if r.blocks >= MIN_BLOCKS), key=lambda r: r.p)
    total, worst = max(len(tested), tries or 0), 0.0
    for k, r in enumerate(tested):
        worst = max(worst, min(1.0, r.p * (total - k)))
        r.corrected = worst
    for r in results:
        cost = 0 if r.rule.size else COST
        checks = [(r.corrected < LEVEL, "could still be luck, given how many rules were tried"),
                  (r.effect > cost, "costs eat it"),
                  (min(r.halves) > 0, "only worked in one half of the period"),
                  (r.late > 0, "gone if you are one day late")]
        r.why = []
        if r.blocks < MIN_BLOCKS:
            r.verdict = TOO_FEW
        elif r.effect < 0 and r.corrected < LEVEL:
            r.verdict = BACKWARDS
        elif r.effect > 0 and r.p < LEVEL:
            r.why = [text for fine, text in checks if not fine]
            r.verdict = HINT if r.why else HOLDS
        else:
            r.verdict = NOTHING
    return results


def _usual(closes, days, window=120):
    """Average size of the last 120 finished moves of this length."""
    moves = [abs(closes[i] / closes[i - days] - 1) if i >= days else 0 for i in range(len(closes))]
    total, out = 0.0, []
    for i, v in enumerate(moves):
        total += v - (moves[i - window] if i >= window else 0)
        out.append(total / window if i >= window + days else None)
    return out


def t_cdf(x, df):
    """Student's t distribution, by Simpson's rule."""
    if x < 0:
        return 1 - t_cdf(-x, df)
    if x > 60:
        return 1.0
    scale = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    steps = 2000
    h = x / steps
    f = lambda u: (1 + u * u / df) ** (-(df + 1) / 2)
    total = f(0) + f(x) + sum((4 if k % 2 else 2) * f(k * h) for k in range(1, steps))
    return min(1.0, 0.5 + scale * total * h / 3)


def t_quantile(q, df):
    low, high = 0.0, 60.0
    for _ in range(50):
        middle = (low + high) / 2
        low, high = (middle, high) if t_cdf(middle, df) < q else (low, middle)
    return (low + high) / 2
