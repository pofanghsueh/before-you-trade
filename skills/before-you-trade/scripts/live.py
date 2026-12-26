"""What is happening right now: prices, candles, and whether a saying applies to a coin today."""
import time

import data
from market import MIN_AGE, Coin, Market, NoHistory, Today, liquid

HOUR = 3_600_000


class Live:
    def __init__(self, client=None):
        self.client = client or data.Client(burst=600)
        self.now = int(time.time() * 1000)
        self.markets, self.days = {}, {}
        for dex in ("", "xyz"):                        # crypto first, then stocks, indexes and commodities
            try:
                meta, state = self.client.ask({"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})}, 20)
            except SystemExit:
                if dex:
                    continue                           # crypto still works without the stock markets
                raise
            for u, c in zip(meta["universe"], state):
                if not u.get("isDelisted") and float(c.get("markPx") or 0) > 0:
                    self.markets[u["name"]] = {"name": u["name"], "stock": bool(dex), "price": float(c["markPx"]),
                                               "max_leverage": int(u["maxLeverage"]), "funding": float(c.get("funding") or 0) * 8760}

    def find(self, name):
        wanted = name.strip().lower()
        for ending in ("-perp", "/usdc", "/usdt", "/usd", "-usd", "usdt", "usdc"):
            wanted = wanted[:-len(ending)] if wanted.endswith(ending) and len(wanted) > len(ending) else wanted
        for guess in (wanted, "k" + wanted, "xyz:" + wanted):
            for market in self.markets:
                if market.lower() == guess:
                    return self.markets[market]
        close = sorted(m.split(":")[-1] for m in self.markets if wanted in m.lower())[:8]
        raise SystemExit(f"{name} is not traded on Hyperliquid." + (f" Did you mean: {', '.join(close)}?" if close else ""))

    def candles(self, name, interval, start):
        """Finished candles only."""
        weight = 35 if interval == "1h" else 50
        raw = self.client.ask({"type": "candleSnapshot", "req": {"coin": name, "interval": interval, "startTime": start, "endTime": self.now}}, weight)
        return [x for x in raw or [] if x["T"] < self.now]

    def hourly(self, name):
        """Closes, and the start of the last candle in hours since 1970."""
        k = self.candles(name, "1h", self.now - 32 * data.DAY)
        return [float(x["c"]) for x in k], k[-1]["t"] // HOUR if k else 0

    def daily(self, name):
        if name not in self.days:
            k = self.candles(name, "1d", data.number(data.FIRST) * data.DAY)
            self.days[name] = [[x["t"] // data.DAY, float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"]) * float(x["c"])] for x in k]
        return self.days[name]

    def funding(self, name):
        """Average of the last 24 hours, per year. The test also used daily averages."""
        raw = self.client.ask({"type": "fundingHistory", "coin": name, "startTime": self.now - data.DAY, "endTime": self.now}, 25) or []
        return sum(float(x["fundingRate"]) for x in raw) / len(raw) * 8760 if raw else None


def applies(rule, live, name):
    """Does the saying apply to this market right now? Returns the answer as a sentence."""
    label = name.split(":")[-1]
    if rule.key == "winners":
        return "not checked, because it needs the prices of all coins."
    if rule.needs_funding:
        rate = live.funding(name)
        if rate is None:
            return "not checked, because there is no funding history."
        return f"{'yes' if rule.when(_Funding(rate)) else 'no'}. Funding for {label} averaged {rate * 100:.0f}% a year over the last 24 hours."
    ago = last_signal(rule, name, live.daily(name), live.daily("BTC"))
    if ago is False:
        return f"not checked, because {label} has too little price history."
    today = live.now // data.DAY
    if rule.market and rule.key != "alts_follow":          # calendar sayings are about the day after the signal
        return f"yes, for today, {data.date(today):%d %b} (UTC)." if ago == 0 else "no, not for today." if ago is None else f"no, the last time was {data.date(today - ago):%d %b}."
    who = "Bitcoin" if rule.market else label
    if ago is None:
        return f"no. It did not apply to {who} on any of the last 7 days."
    when = f"{data.date(today - 1 - ago):%d %b}"
    return f"yes. It applied to {who} at the last daily close, {when} (UTC)." if ago == 0 else f"no. It last applied to {who} on {when}."


def last_signal(rule, name, daily, btc, back=7):
    """How many days ago the saying last applied, at most a week back. 0 is the last finished day.

    None means not in the past week. False means there is not enough history to tell.
    """
    if not btc or not (daily or rule.market):
        return False
    rows = [{"c": "BTC", "x": False, "k": btc}]
    if name != "BTC" and not rule.market:
        rows.append({"c": name, "x": False, "k": daily})
    market = Market(rows)
    coin = market.by_name["BTC" if rule.market else name]
    for ago in range(min(back, len(coin.close))):
        try:
            if rule.when(Today(coin, len(coin.close) - 1 - ago, market)):
                return ago
        except NoHistory:
            if ago == 0:
                return False
    return None


def in_test(daily):
    """Would this coin have counted in the test? It needed 30 days of trading and enough volume."""
    if not daily:
        return False
    coin = Coin("", daily)
    return len(daily) - coin.first >= MIN_AGE and liquid(coin)[-1]


class _Funding:
    """The funding sayings only look at one number."""

    def __init__(self, value):
        self.funding = value
