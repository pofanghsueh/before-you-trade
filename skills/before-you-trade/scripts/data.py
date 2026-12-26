"""Talks to Hyperliquid's public API. No account or key is needed."""
import datetime as dt
import hashlib
import json
import pathlib
import random
import time
import urllib.error
import urllib.request

URL = "https://api.hyperliquid.xyz/info"
CUTOFF = "2026-12-23"      # last full day used; the same cutoff gives the same results
FIRST = "2023-01-01"
BUDGET = 1100              # request weight per minute; the public limit is 1200
DAY = 86_400_000
FOLDER = pathlib.Path.home() / ".cache" / "before-you-trade"
# 60 coins drawn at random from those with at least 200 days of prices
SAMPLE = """
HYPE BSV LIT SEI APE ASTER YGG ORDI BABY JUP PROVE APT NTRN DOT ALGO AXS MEME MAVIA ARK ETH
AZTEC PENGU ME AR PNUT BLAST EIGEN RUNE RSR ZETA WIF POPCAT USUAL kNEIRO kFLOKI DYM ANIME PEOPLE BNB GMX
XPL BOME OX BIO POLYX HBAR PIXEL STABLE CHILLGUY BANANA PROMPT SUSHI SAGA COMP KAS ZORA PENDLE ARB WCT USTC
""".split()


def number(date):
    """'2026-01-31' -> days since 1970-01-01."""
    return (dt.date.fromisoformat(date) - dt.date(1970, 1, 1)).days


def date(n):
    return dt.date(1970, 1, 1) + dt.timedelta(n)


class Client:
    """Stays below the public rate limit. `burst` is the weight it may use before it slows down."""

    def __init__(self, burst=0):
        self.start, self.used, self.burst = time.time(), 0, burst

    def ask(self, body, weight):
        self.used += weight
        time.sleep(max(0, (self.used - self.burst) / BUDGET * 60 - (time.time() - self.start)))
        for wait in ((1, 4, None) if self.burst else (3, 12, 20, 30, None)):
            try:
                request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
                with urllib.request.urlopen(request, timeout=30) as answer:
                    return json.load(answer)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                if wait is None:
                    raise SystemExit(f"Hyperliquid did not answer: {error}")
                time.sleep(wait)


def prices(client, name, delisted, cutoff):
    raw = client.ask({"type": "candleSnapshot", "req": {"coin": name, "interval": "1d",
                      "startTime": number(FIRST) * DAY, "endTime": (number(cutoff) + 1) * DAY - 1}}, 45)
    rows = [[x["t"] // DAY, float(x["h"]), float(x["l"]), float(x["c"]), float(x["v"]) * float(x["c"])] for x in raw or []]
    return {"c": name, "x": delisted, "k": [r for r in rows if r[0] <= number(cutoff)]}


def stretches(rows, name):
    """Which 500-hour stretches of funding to download for a coin. Always the same ones."""
    first, last = rows[0][0] * 24 + 24, rows[-1][0] * 24
    slots = list(range(first, last - 500, 500))
    return sorted(random.Random(name).sample(slots, min(8, len(slots))))


def funding(client, coin):
    days = {}
    for hour in stretches(coin["k"], coin["c"]):
        for x in client.ask({"type": "fundingHistory", "coin": coin["c"], "startTime": hour * 3_600_000,
                             "endTime": (hour + 499) * 3_600_000}, 45) or []:
            days.setdefault(x["time"] // DAY, []).append(float(x["fundingRate"]))
    return {"c": coin["c"], "f": [[d, round(sum(v) / len(v) * 8760, 4)] for d, v in sorted(days.items()) if len(v) >= 20]}


def download(folder=FOLDER, cutoff=CUTOFF, only=None, say=print):
    """Download everything that is not there yet. Can be stopped and started again."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    client = Client()

    def fill(path, jobs, label):
        done = finished(path)
        have = {row["c"] for row in done}
        todo = [(name, job) for name, job in jobs if name not in have]
        with path.open("a") as out:
            for n, (name, job) in enumerate(todo, 1):
                done.append(job())
                out.write(json.dumps(done[-1], separators=(",", ":")) + "\n")
                out.flush()
                if n % 20 == 0 or n == len(todo):
                    say(f"  {label}: {n} of {len(todo)}")
        return done

    path = folder / f"prices-{cutoff}.jsonl"
    coins = [(u["name"], bool(u.get("isDelisted"))) for u in client.ask({"type": "meta"}, 20)["universe"]]
    coins = [c for c in coins if not only or c[0] in only]
    rows = fill(path, [(n, lambda n=n, x=x: prices(client, n, x, cutoff)) for n, x in coins], "prices")
    long = {r["c"]: r for r in rows if len(r["k"]) >= 200}
    sample = [n for n in SAMPLE if n in long]
    fill(folder / f"funding-{cutoff}.jsonl", [(n, lambda n=n: funding(client, long[n])) for n in sample], "funding")


def finished(path):
    """Coins that are already there. If the last download was cut off mid-line, that line is dropped."""
    if not path.exists():
        return []
    whole = path.read_text()
    lines = whole[:whole.rfind("\n") + 1]
    if lines != whole:
        path.write_text(lines)
    return [json.loads(line) for line in lines.splitlines()]


def load(folder=FOLDER, cutoff=CUTOFF):
    folder = pathlib.Path(folder)
    path = folder / f"prices-{cutoff}.jsonl"
    if not path.exists():
        raise SystemExit("The price history is not here yet. Run: python3 check.py download (about 30 minutes)")
    rows = finished(path)
    extra = folder / f"funding-{cutoff}.jsonl"
    rates = {r["c"]: r["f"] for r in finished(extra)}
    return [r for r in rows if r["k"]], rates


def fingerprint(rows):
    """Same prices, same fingerprint. Ignores the order of coins and which ones were delisted later."""
    text = json.dumps(sorted([r["c"], r["k"]] for r in rows), separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:16]
