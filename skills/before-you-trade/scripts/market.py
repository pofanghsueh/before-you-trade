"""What a rule is allowed to see: one coin, on one day, looking back."""
import bisect
import math

from data import date

MIN_AGE, MIN_VOLUME, MIN_COINS = 30, 250_000, 10


class NoHistory(LookupError):
    """The coin is too young for this question. The rule then simply gives no signal."""


class Peeking(ValueError):
    """The rule asked about the future."""


class Coin:
    """Raw history of one coin. Rules never get this, only `Today`."""

    def __init__(self, name, rows, delisted=False, funding=()):
        self.name, self.delisted = name, delisted
        self.day, self.high, self.low, self.close, self.volume = map(list, zip(*rows))
        self.at = {d: i for i, d in enumerate(self.day)}
        self.funding = dict(funding)
        self.first = next((i for i, v in enumerate(self.volume) if v > 0), len(rows))
        self.cache = {}

    def series(self, key, build):
        if key not in self.cache:
            self.cache[key] = build()
        return self.cache[key]


class Today:
    """One coin at one day's close. `close(0)` is today, `close(1)` yesterday, and so on.

    There is no way to ask about tomorrow: a negative number raises `Peeking`.
    """

    def __init__(self, coin, i, market):
        self._c, self._i, self._m = coin, i, market

    def _back(self, n, days=1):
        """Position of the first of `days` days that end `n` days ago."""
        if n < 0 or days < 1:
            raise Peeking("Rules can only look back. Use 0 for today and 1 for yesterday.")
        if n + days - 1 > self._i:
            raise NoHistory
        return self._i - n - days + 1

    # prices
    def close(self, n=0): return self._c.close[self._back(n)]
    def high(self, n=0): return self._c.high[self._back(n)]
    def low(self, n=0): return self._c.low[self._back(n)]
    def open(self, n=0): return self._c.close[self._back(n, 2)]      # trading never stops, so yesterday's close
    def volume(self, n=0): return self._c.volume[self._back(n)]       # in dollars

    def change(self, days, ago=0):
        """Price change over the last `days` days: 0.10 means +10%."""
        if days < 1:
            raise Peeking("Use at least 1 day.")
        return self.close(ago) / self.close(ago + days) - 1

    # indicators
    def sma(self, days, ago=0):
        i = self._back(ago, days) + days - 1
        s = self._c.series("sum", lambda: _running(self._c.close))
        return (s[i + 1] - s[i + 1 - days]) / days

    def spread(self, days, ago=0):
        """Standard deviation of the last `days` closes."""
        i = self._back(ago, days)
        part = self._c.close[i:i + days]
        mean = sum(part) / days
        return math.sqrt(sum((x - mean) ** 2 for x in part) / days)

    def highest(self, days, ago=0):
        """Highest close of the last `days` days."""
        i = self._back(ago, days)
        return max(self._c.close[i:i + days])

    def lowest(self, days, ago=0):
        i = self._back(ago, days)
        return min(self._c.close[i:i + days])

    def record(self, ago=0):
        """Highest close since the coin's first day."""
        return self._c.series("record", lambda: _records(self._c.close))[self._back(ago)]

    def usual_volume(self, days, ago=0):
        i = self._back(ago, days) + days - 1
        s = self._c.series("vsum", lambda: _running(self._c.volume))
        return (s[i + 1] - s[i + 1 - days]) / days

    def rsi(self, days=14, ago=0):
        i = self._back(ago, days + 1) + days
        return self._c.series(("rsi", days), lambda: _rsi(self._c.close, days))[i]

    def macd(self, ago=0):
        """MACD line minus its signal line, with the usual 12, 26 and 9 days."""
        i = self._back(ago, 36) + 35
        return self._c.series("macd", lambda: _macd(self._c.close))[i]

    # everything else
    @property
    def name(self): return self._c.name

    @property
    def unit_price(self):
        """Price of one token. Hyperliquid quotes some coins per thousand, such as kPEPE."""
        return self.close() / (1000 if self.name[0] == "k" and self.name[1:2].isupper() else 1)

    @property
    def age(self): return self._i - self._c.first + 1

    @property
    def date(self): return date(self._c.day[self._i])

    @property
    def funding(self):
        """Average funding rate today, per year. Positive means longs pay shorts."""
        try:
            return self._c.funding[self._c.day[self._i]]
        except KeyError:
            raise NoHistory from None

    @property
    def btc(self): return self._m.today("BTC", self._c.day[self._i])

    def rank(self, days):
        """Where today's `days`-day change stands among all coins: 0 is the worst, 1 the best."""
        return self._m.rank(self._c.day[self._i], days, self.change(days))


class Market:
    def __init__(self, rows, funding=None):
        funding = funding or {}
        self.coins = [Coin(r["c"], r["k"], r["x"], funding.get(r["c"], ())) for r in rows]
        self.by_name = {c.name: c for c in self.coins}
        self.last = max(c.day[-1] for c in self.coins)
        self._ranks = {}
        self.ok, self.members = [], {}
        for n, c in enumerate(self.coins):
            flags = liquid(c)
            self.ok.append(flags)
            for i, fine in enumerate(flags):
                if fine and i - c.first + 1 >= MIN_AGE:
                    self.members.setdefault(c.day[i], []).append((n, i))
        self.members = {d: m for d, m in sorted(self.members.items()) if len(m) >= MIN_COINS}
        self.days = list(self.members)

    def today(self, name, day):
        coin = self.by_name.get(name)
        if coin is None or day not in coin.at:
            raise NoHistory
        return Today(coin, coin.at[day], self)

    def rank(self, day, days, value):
        if (day, days) not in self._ranks:
            moves = [c.close[i] / c.close[i - days] - 1 for c, i in ((self.coins[n], i) for n, i in self.members.get(day, ())) if i >= days]
            self._ranks[day, days] = sorted(moves)
        moves = self._ranks[day, days]
        if len(moves) < MIN_COINS:
            raise NoHistory
        return bisect.bisect_left(moves, value) / len(moves)

    def signals(self, rule):
        """All (day, coin, position) on which the rule says yes."""
        found = []
        if rule.market:
            btc = self.by_name["BTC"]
            return [(d, -1, -1) for d in self.days if d in btc.at and _yes(rule, Today(btc, btc.at[d], self))]
        for n, c in enumerate(self.coins):
            if rule.needs_funding and not c.funding:
                continue
            for i, fine in enumerate(self.ok[n]):
                if fine and c.day[i] in self.members and i - c.first + 1 >= rule.min_age and _yes(rule, Today(c, i, self)):
                    found.append((c.day[i], n, i))
        return sorted(found)


def _yes(rule, today):
    try:
        return bool(rule.when(today))
    except NoHistory:
        return False


def liquid(c):
    window, flags = [], []
    for i, v in enumerate(c.volume):
        if i >= c.first:
            bisect.insort(window, v)
            if i - c.first >= 30:
                del window[bisect.bisect_left(window, c.volume[i - 30])]
        half = len(window) // 2
        middle = 0 if not window else window[half] if len(window) % 2 else (window[half - 1] + window[half]) / 2
        flags.append(v > 0 and c.close[i] > 0 and middle >= MIN_VOLUME)
    return flags


def _running(values):
    out = [0.0]
    for v in values:
        out.append(out[-1] + v)
    return out


def _records(values):
    out, top = [], 0
    for v in values:
        top = max(top, v)
        out.append(top)
    return out


def _rsi(closes, days):
    out, up, down = [None] * len(closes), 0.0, 0.0
    for i in range(1, len(closes)):
        move = closes[i] - closes[i - 1]
        weight = 1 / min(i, days)                      # plain average at first, Wilder's smoothing after that
        up += (max(move, 0) - up) * weight
        down += (max(-move, 0) - down) * weight
        out[i] = 50.0 if up + down == 0 else 100 * up / (up + down)
    return out


def _macd(closes):
    fast = slow = closes[0]
    signal, out = 0.0, []
    for x in closes:
        fast += (x - fast) * 2 / 13
        slow += (x - slow) * 2 / 27
        signal += (fast - slow - signal) * 2 / 10
        out.append(fast - slow - signal)
    return out
