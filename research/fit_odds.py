"""Where the chance of liquidation comes from. Fits the model and checks it on later prices.

    python3 research/fit_odds.py                 downloads hourly prices, about 5 minutes, and prints the check
    python3 research/fit_odds.py --write         also replaces the model that the skill uses

Hyperliquid only keeps the last 5,000 hours of hourly prices, so a later run uses other months and gives other numbers.
"""
import argparse
import bisect
import datetime as dt
import json
import math
import pathlib
import sys
import time

SKILL = pathlib.Path(__file__).resolve().parent.parent / "skills" / "before-you-trade"
sys.path.insert(0, str(SKILL / "scripts"))
import data  # noqa: E402
from odds import HOURS, hour_of_week  # noqa: E402

COINS = "BTC ETH SOL HYPE XRP DOGE SUI ENA kPEPE FARTCOIN LINK AVAX AAVE WLD ZEC".split()
WINDOWS = (6, 24, 168, 720)                                      # hours of past prices the model looks at
DISTANCES = (.005, .01, .02, .03, .05, .08, .12, .2, .3)
EDGES = [round(i * .15, 2) for i in range(1, 40)]                # distance divided by the expected swing
BANDS = ((.02, .06), (.06, .15), (.15, .3), (.3, .5), (.5, .8))


def week_profile(markets, until=math.inf):
    """How much stocks usually move in each of the 168 hours of a week. The average is 1."""
    moves = [[] for _ in range(168)]
    for k in markets.values():
        sizes = [(k[i][0], abs(math.log(k[i][3] / k[i - 1][3]))) for i in range(1, len(k)) if k[i][0] < until]
        usual = sum(v for _, v in sizes) / len(sizes)
        for t, v in sizes:
            moves[hour_of_week(t // 3600)].append(v / usual)
    square = [(sum(v) / len(v)) ** 2 for v in moves]
    smooth = [(square[i - 1] + 2 * square[i] + square[(i + 1) % 168]) / 4 for i in range(168)]
    mean = sum(smooth) / 168
    return [round(v / mean, 4) for v in smooth]


def samples(k, hours, week=None):
    """Every 6 hours: time, past swings, the swing that followed, biggest rise and fall that followed, usual size of those hours."""
    week = week or [1] * 168
    total = [0, 0]
    for i in range(1, len(k)):
        total.append(total[-1] + math.log(k[i][3] / k[i - 1][3]) ** 2 / week[hour_of_week(k[i][0] // 3600)])
    for i in range(720, len(k) - hours, 6):
        price, after = k[i][3], k[i + 1:i + hours + 1]
        yield (k[i][0], [.5 * math.log((total[i + 1] - total[i + 1 - w]) / w + 1e-9) for w in WINDOWS],
               .5 * math.log((total[i + hours + 1] - total[i + 1]) / hours + 1e-9),
               max(r[1] for r in after) / price - 1, 1 - min(r[2] for r in after) / price,
               math.sqrt(sum(week[hour_of_week(k[i][0] // 3600 + j)] for j in range(1, hours + 1)) / hours))


def swing(model, past, usual):
    return math.exp(model["weights"][0] + sum(b * v for b, v in zip(model["weights"][1:], past))) * math.sqrt(model["hours"]) * usual


def fit(rows, hours):
    """Least squares for the swing, then a table: how often was a move of this relative size reached?"""
    size = len(WINDOWS) + 1
    a = [[0.0] * (size + 1) for _ in range(size)]
    for _, past, after, *_ in rows:
        r = [1.0] + past
        for i in range(size):
            for j in range(size):
                a[i][j] += r[i] * r[j]
            a[i][size] += r[i] * after
    for i in range(size):
        for j in range(size):
            if j != i:
                q = a[j][i] / a[i][i]
                for z in range(i, size + 1):
                    a[j][z] -= q * a[i][z]
    model = {"weights": [a[i][size] / a[i][i] for i in range(size)], "hours": hours}
    count = [[0, 0] for _ in range(len(EDGES) + 1)]
    for _, past, _, rise, fall, usual in rows:
        expected = swing(model, past, usual)
        for distance in DISTANCES:
            for reached in (rise, fall):
                cell = count[bisect.bisect(EDGES, distance / expected)]
                cell[0] += 1
                cell[1] += reached >= distance
    table = [(hit + .5) / (n + 1) for n, hit in count]
    for i in range(1, len(table)):
        table[i] = min(table[i], table[i - 1])                   # further away can't be more likely
    return {**model, "chance": table}


def check(model, rows):
    """What the model said, and how often it then happened to longs and to shorts."""
    said = [(model["chance"][bisect.bisect(EDGES, d / swing(model, past, usual))], fall >= d, rise >= d)
            for _, past, _, rise, fall, usual in rows for d in DISTANCES]
    record = []
    for low, high in BANDS:
        group = [s for s in said if low <= s[0] < high]
        if len(group) >= 30:
            p, longs, shorts = (round(sum(s[i] for s in group) / len(group), 4) for i in range(3))
            record.append({"said": p, "longs": longs, "shorts": shorts, "checks": len(group)})
    return record


def build(markets, stock):
    """Fit on the first half, check on the second half. The model that gets used is then fitted on everything."""
    day = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat()
    out, week = {}, week_profile(markets) if stock else None
    for hours in HOURS:
        times = sorted(r[0] for k in markets.values() for r in k[720:len(k) - hours])
        middle = times[len(times) // 2]
        early = week_profile(markets, middle) if stock else None
        rows = [r for k in markets.values() for r in samples(k, hours, early)]
        first, second = [r for r in rows if r[0] + hours * 3600 < middle], [r for r in rows if r[0] >= middle]
        moves = sorted(k[-1][3] / next(r[3] for r in k if r[0] >= middle) - 1 for k in markets.values())
        final = fit([r for k in markets.values() for r in samples(k, hours, week)], hours)
        out[str(hours)] = {"weights": [round(v, 5) for v in final["weights"]], "edges": EDGES, "chance": [round(v, 5) for v in final["chance"]],
                           "rows": sum(len(range(720, len(k) - hours, 6)) for k in markets.values()),
                           "trained": [day(min(r[0] for r in first)), day(max(r[0] for r in first))],
                           "tested": [day(min(r[0] for r in second)), day(max(r[0] for r in second) + hours * 3600)],
                           "markets": len(markets), "median_move": round(moves[len(moves) // 2], 3), "record": check(fit(first, hours), second)}
    return out, week


def hourly(client, name):
    now = int(time.time() * 1000)
    raw = client.ask({"type": "candleSnapshot", "req": {"coin": name, "interval": "1h", "startTime": now - 5000 * 3_600_000, "endTime": now}}, 103)
    return [[x["t"] // 1000, float(x["h"]), float(x["l"]), float(x["c"])] for x in raw if x["T"] < now]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    client = data.Client()
    crypto = {name: hourly(client, name) for name in COINS}
    meta, state = client.ask({"type": "metaAndAssetCtxs", "dex": "xyz"}, 20)
    largest = sorted(((float(c["dayNtlVlm"]), u["name"]) for u, c in zip(meta["universe"], state) if not u.get("isDelisted")), reverse=True)[:24]
    stocks = {name: k for _, name in largest for k in [hourly(client, name)] if len(k) > 1500}
    if len(stocks) < 12:
        raise SystemExit("Too few stock markets with enough history. Nothing was changed.")
    result = {"built": dt.date.today().isoformat(), "windows": list(WINDOWS)}
    result["crypto"], _ = build(crypto, False)
    result["stocks"], result["week"] = build(stocks, True)
    for kind in ("crypto", "stocks"):
        for hours, m in result[kind].items():
            print(f"{kind}, {hours} hours, checked {m['tested'][0]} to {m['tested'][1]}, median market {m['median_move']:+.0%}")
            for r in m["record"]:
                print(f"    said {r['said']:4.0%}   longs {r['longs']:4.0%}   shorts {r['shorts']:4.0%}   ({r['checks']:,} checks)")
    if args.write:
        text = json.dumps(result, separators=(",", ":"))
        for key in ("crypto", "stocks", "week"):
            text = text.replace(f'"{key}":', f'\n"{key}":')
        (SKILL / "results" / "odds.json").write_text(text + "\n")


if __name__ == "__main__":
    main()
