#!/usr/bin/env python3
"""Checks the reason and the risk of a crypto trade before you make it.

  check.py trade SOL long 20 --because rsi_low
  check.py trade SOL long --liquidation 55
  check.py saying "buy the dip"
  check.py sayings
"""
import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import pathlib
import re
import sys

import chinese
import data
import odds
import report
import rules
from judge import BACKWARDS, FAKES, HOLDS, TOO_FEW, Judge, verdicts
from live import Live, applies, in_test
from market import Market

RESULTS = pathlib.Path(__file__).resolve().parent.parent / "results"


# --- What the tests found --------------------------------------------------------

def tested():
    return json.loads((RESULTS / "results.json").read_text(encoding="utf-8"))


SMALL = set("a an and at i in is it its my of on so that the this to will".split())


def pick(text):
    """The saying someone means: its key, or words from it in English or Chinese. Every word has to fit."""
    known = {r.key: r for r in rules.RULES}
    key = re.sub(r"[\s-]+", "_", text.strip().lower())
    if key in known:
        return known[key]
    split = lambda x: re.findall(r"[a-z0-9]+(?:\.[0-9]+)?|[\u4e00-\u9fff]+", x.lower())
    words = [w for w in split(text) if w not in SMALL]
    hits = {}
    for k, r in known.items():
        english, zh = split(f"{k.replace('_', ' ')} {r.saying} {r.exact}"), " ".join(chinese.SAYINGS.get(k, ()))
        hits[k] = sum(w in zh if w > "\u4dff" else w in english for w in words)
    fit = [k for k, n in hits.items() if words and n == len(words)]
    if len(fit) == 1:
        return known[fit[0]]
    if fit:
        raise SystemExit(f"\"{text}\" could mean: {', '.join(fit)}. Pick one of these.")
    near = [k for k, n in hits.items() if n and n == max(hits.values())]
    raise SystemExit(f"\"{text}\" was not tested." + (f" Closest: {', '.join(near[:5])}." if near else "") + " All tested sayings: check.py sayings")


CARELESS = "A careless backtest skips the comparison with other coins, leaves out delisted coins and treats every signal as independent."


def saying(rule):
    """What the test found, in sentences."""
    found = tested()
    r = next(x for x in found["rules"] if x["rule"] == rule.key)
    lines = [f'"{rule.saying}" ({rule.key})',
             f"  Tested as: {rule.exact}. {'Buy and hold' if rule.side > 0 else 'Stay away'} for {rule.days} day{'s' if rule.days > 1 else ''}."]
    if r["verdict"] == TOO_FEW:
        return lines + [f"  Verdict: not enough data. There were {r['signals']} signals, but in only a few separate periods."]
    moved = r["effect"] * rule.side                       # what prices did, whatever the saying claims
    unit = "%" if rule.size else " points"
    much = f"{abs(moved) * 100:.1f}"
    word = ("bigger" if moved > 0 else "smaller") if rule.size else ("better" if moved > 0 else "worse")
    did = "the same as" if much == "0.0" else f"{much}{unit} {word} than"
    result = (f"the moves were {did} usual for these coins" if rule.size else f"the average coin did {did} on an average day" if rule.market else
              f"these coins did {did} the average coin on the same days")
    lean = "" if much == "0.0" else f" That speaks {'for' if r['effect'] > 0 else 'against'} the saying" + ("." if r["verdict"] in (HOLDS, BACKWARDS) else ", but could be luck.")
    usual = f"moves were {abs(r['usual_test']) * 100:.1f}% {'bigger' if r['usual_test'] > 0 else 'smaller'} than usual" if rule.size else f"prices moved {report.number(r['usual_test'] * rule.side, True)} on average"
    month = lambda day: f"{dt.date.fromisoformat(day):%B %Y}"
    lines += [f"  Verdict: {r['verdict'].lower()}.",
              f"  Result: afterwards, {result}.{lean}",
              f"  95% interval: {report.number(r['low'], rule.size)} to {report.number(r['high'], rule.size)}{'' if rule.size else ' points'}. Positive means the saying was right.",
              f"  Data: {r['signals']:,} signals on Hyperliquid from {month(found['first_day'])} to {month(found['last_day'])}, delisted coins included.",
              f"  A careless backtest would say it {'works' if r['usual_test_works'] else 'does not work'}: {usual} after a signal."]
    if r["needed"] > 0.10:
        lines.append(f"  Weak test: only an edge above {r['needed'] * 100:.0f}{unit} would have passed, so this says little either way.")
    return lines


def table():
    verdict = {r["rule"]: r["verdict"].lower() for r in tested()["rules"]}
    return "\n".join([f"{'key':18}{'verdict':17}saying"] + [f"{r.key:18}{verdict[r.key]:17}{r.saying} ({r.exact})" for r in rules.RULES])


# --- A trade ----------------------------------------------------------------------

def percent(p):
    return "under 1%" if p < 0.01 else "over 90%" if p > 0.9 else f"about {p * 100:.0f}%"


def price(x):
    return f"{x:,.0f}" if x >= 1000 else f"{x:.5g}"


def trade(args):
    because = [pick(x) for x in args.because]              # find mistakes before asking for prices
    if args.leverage is None and args.liquidation is None:
        raise SystemExit("The leverage is missing. Example: check.py trade SOL long 20")
    if args.leverage is not None and not args.leverage >= 1:
        raise SystemExit("Leverage has to be at least 1.")
    live = Live()
    m = live.find(args.market)
    side = odds.LONG if args.side in ("long", "buy") else odds.SHORT
    name, word = m["name"].split(":")[-1], "long" if side > 0 else "short"
    lines = [f"{name} {word}{f' at {args.leverage:g}x' if args.leverage else ''}, price now {price(m['price'])} on Hyperliquid"]
    if name[0] == "k" and name[1:2].isupper():
        lines.append(f"  One {name} is 1,000 {name[1:]}. All prices here are for 1,000.")
    lines += ["", "THE RISK"] + ["  " + x for x in risk(args, live, m, side, word)] + ["", "THE REASON"]
    if not because:
        lines.append("  None given. Add --because and a key from: check.py sayings")
    for rule in because:
        found = saying(rule)
        found.insert(2, f"  Right now: {applies(rule, live, m['name'])}")
        if not rule.size and rule.side != side:
            found.append(f"  Note: this saying is about {'buying' if rule.side > 0 else 'staying away'}, but the trade is a {word}.")
        if m["stock"]:
            found.append("  Note: it was tested on crypto only, not on stocks, indexes or commodities.")
        elif not rule.market and not in_test(live.daily(m["name"])):
            found.append(f"  Note: {name} is too new or too thinly traded to have counted in the test.")
        lines += ["  " + x for x in found]
    return "\n".join(lines + [""] + [CARELESS] * bool(because) + ["These are statistics about the past. They do not predict where the price will go."])


def risk(args, live, m, side, word):
    lines, now, top, leverage = [], m["price"], m["max_leverage"], args.leverage
    closes, last = live.hourly(m["name"])
    ask = lambda distance: odds.chances(distance, closes, last, m["stock"])
    if args.liquidation is not None:                       # the exchange knows best
        away, source = side * (1 - args.liquidation / now), "the price you gave"
        if args.liquidation <= 0 or away <= 0:
            raise SystemExit(f"A {word} is liquidated {'below' if side > 0 else 'above'} the price, which is {price(now)} now. {args.liquidation:g} does not fit.")
    else:
        if leverage > top:
            lines.append(f"Hyperliquid allows at most {top}x here, so this is for {top}x.")
            leverage = top
        away, source = odds.liquidation_distance(side, leverage, top), "isolated margin, small position, opened now"
    if away >= 1:
        lines.append("Without leverage a long is not liquidated. It can still lose most of its value.")
    else:
        lines.append(f"Liquidated if the price {'falls' if side > 0 else 'rises'} {away * 100:.1f}% to {price(now * (1 - side * away))} ({source}).")
        chances = ask(away)
        if chances is None:
            lines.append("Chance: unknown, because this market has less than 30 days of prices.")
        else:
            lines.append("Chance of touching that price: " + ", ".join(f"{percent(p)} within {h} hours" for h, p in chances.items()) + ".")
            if m["stock"] and odds.quiet(last):
                lines.append("Careful: most of the next 24 hours is a weekend, when this market is quiet. The chance is higher on trading days.")
            record = odds.track_record(chances[24], 24, m["stock"])
            if record:
                said, was = record["said"] * 100, record["longs" if side > 0 else "shorts"] * 100
                off = "about right" if abs(was - said) < 2 else "too low" if was > said else "too high"
                first, final = (dt.date.fromisoformat(d) for d in odds.tested(m["stock"]))
                lines.append(f"Track record, {first:%b} to {final:%b %Y}: when it said {said:.0f}% for 24 hours, it happened to {was:.0f}% of {word}s. The number was {off} for {word}s.")
            else:
                lines.append("Track record: not checked at this level. The model does not see sudden crashes coming.")
            if args.liquidation is None:
                limit = odds.leverage_under(0.05, side, top, closes, last, m["stock"])
                lines.append(f"Under 5% within 24 hours: {f'{limit}x or less' if limit else 'not even at 1x'}. This is a statistic, not advice.")
        bad = odds.worst_day([(data.date(d), high, low, close) for d, high, low, close, _ in live.daily(m["name"])], side)
        if bad:
            day, far, close = bad
            end = "liquidated" if close >= away else "probably liquidated" if far >= away else "not liquidated"
            lines.append(f"If {day:%d %b %Y} happened again: {end}. The price {'fell' if side > 0 else 'rose'} by up to {far * 100:.0f}% from the close before.")
    for label, level, toward in (("Stop", args.stop, -side), ("Target", args.target, side)):
        if level is not None:
            distance = toward * (level / now - 1)
            if level <= 0 or distance <= 0:
                raise SystemExit(f"{label} {level:g} is on the wrong side for a {word}. The price is {price(now)} now.")
            chances = ask(distance)
            lines.append(f"{label} at {price(level)}: " + (f"{percent(chances[24])} chance of being touched within 24 hours." if chances else "chance unknown.")
                         + (" The liquidation price comes first, so this stop would be too late." if label == "Stop" and distance >= away else ""))
    cost = side * m["funding"]
    if abs(cost) >= 0.01:
        lines.append(f"Funding now: you {'pay' if cost > 0 else 'receive'} {abs(cost) * 100:.0f}% a year on the position"
                     + (f", about {abs(cost) / 365 * leverage * 100:.2f}% of your margin per day." if leverage else "."))
    return lines


# --- For people who want to test rules --------------------------------------------

def run(args):
    rows, rates = data.load(args.data)
    judge, results = Judge(Market(rows, rates)), []
    for rule in rules.RULES:
        print(f"  {rule.saying}", file=sys.stderr, flush=True)
        results.append(judge.judge(rule, fakes=args.fakes))
    verdicts(results)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report.write(out, results, judge.m, data.fingerprint(rows))
    return f"{report.text(results)}\n\nWritten to {out}/"


def own(args):
    """Judge the rules in someone's own file, and remember how many were tried."""
    path, known = pathlib.Path(args.file), len(rules.RULES)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
    mine = rules.RULES[known:]
    if not mine:
        raise SystemExit(f"No rule found in {path}. See examples/my_rule.py.")
    rows, rates = data.load(args.data)
    judge = Judge(Market(rows, rates))
    results, notebook = [], pathlib.Path(args.data) / "tries.json"
    tries = set(json.loads(notebook.read_text())) if notebook.exists() else set()
    for rule in mine:
        signals = judge.m.signals(rule)
        results.append(judge.judge(rule, signals, args.fakes))
        # the same signals with the same holding time are the same try, however the code is written
        tries.add(hashlib.sha256(json.dumps([signals, rule.days, rule.market, rule.size]).encode()).hexdigest()[:16])
    notebook.write_text(json.dumps(sorted(tries)))
    verdicts(results, len(tries))
    return (f"{report.text(results)}\n\nYou have tried {len(tries)} different rule{'s' if len(tries) != 1 else ''} on this data. "
            "The bar goes up with every one, because if you try enough rules, one will look good by luck.")


def main(words=None):
    parser = argparse.ArgumentParser(prog="check.py", description="Checks the reason and the risk of a crypto trade before you make it.")
    todo = parser.add_subparsers(dest="command", required=True)
    t = todo.add_parser("trade", help="chance of liquidation, and whether the reason holds up")
    t.add_argument("market", help="for example BTC, SOL, NVDA or GOLD")
    t.add_argument("side", choices=("long", "short", "buy", "sell"))
    t.add_argument("leverage", nargs="?", type=lambda x: float(x.lower().rstrip("x")), help="for example 20")
    t.add_argument("--because", action="append", default=[], metavar="SAYING", help="the reason for the trade, can be used more than once")
    t.add_argument("--liquidation", type=float, metavar="PRICE", help="the liquidation price your exchange shows, for a position that is already open")
    t.add_argument("--stop", type=float, metavar="PRICE")
    t.add_argument("--target", type=float, metavar="PRICE")
    todo.add_parser("saying", help="what the test found about one saying").add_argument("text", nargs="+")
    todo.add_parser("sayings", help="all tested sayings")
    for name, text in (("download", "get the price history, about 30 minutes, can be interrupted"), ("test", "judge the rules in your own file"), ("run", "judge all sayings again")):
        p = todo.add_parser(name, help=text)
        p.add_argument("--data", default=data.FOLDER, help="folder with the price history")
        p.add_argument("--fakes", type=int, default=FAKES, help="fake versions per rule")
        if name == "test":
            p.add_argument("file")
        if name == "run":
            p.add_argument("--out", default=RESULTS)
    args = parser.parse_args(words)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")            # Windows would stop at the first minus sign
    if args.command == "download":
        data.download(args.data)
        print("Done. Fingerprint:", data.fingerprint(data.load(args.data)[0]))
    else:
        print({"trade": trade, "saying": lambda a: "\n".join([*saying(pick(" ".join(a.text))), "", CARELESS]), "sayings": lambda a: table(), "test": own, "run": run}[args.command](args))


if __name__ == "__main__":
    main()
