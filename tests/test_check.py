import contextlib
import inspect
import io
import json
import math
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "before-you-trade"
sys.path.insert(0, str(SKILL / "scripts"))

import check  # noqa: E402
import data  # noqa: E402
import judge  # noqa: E402
import live  # noqa: E402
import odds  # noqa: E402
import rules  # noqa: E402
from market import Coin, Market, NoHistory, Peeking, Today  # noqa: E402


def invented(coins=40, days=700, seed=3, nudge=None, jumps=True):
    """A made-up market. `nudge(history)` may add to tomorrow's return, to plant an effect."""
    dice, rows, start = random.Random(seed), [], data.number("2024-01-01")
    mood = [dice.gauss(0, 0.02) for _ in range(days)]
    for n in range(coins):
        price, closes, k = 0.001 if n == 3 else 1.0, [], []
        for i in range(0 if n < 20 else n * 5, days if n % 5 else days - 200):      # coins arrive one by one, every fifth gets delisted
            jump = dice.choice((-0.8, -0.3, 0.5)) if jumps and dice.random() < 0.01 else 0
            move = mood[i] + dice.gauss(0, 0.05) + jump + (nudge(closes) if nudge else 0)
            before, price = price, price * math.exp(move)
            closes.append(price)
            top, bottom = max(before, price), min(before, price)
            k.append([start + i, top * (1 + dice.random() * 0.03), bottom * (1 - dice.random() * 0.05), price, 1e6 * math.exp(dice.gauss(0, 1))])
        rows.append({"c": "BTC" if n == 1 else f"COIN{n}", "x": n % 5 == 0, "k": k})
    rates = {r["c"]: [[d[0], dice.gauss(0, 0.6)] for d in r["k"]] for r in rows}
    return rows, rates


ROWS, RATES = invented()
MARKET = Market(ROWS, RATES)


class NoPeeking(unittest.TestCase):
    def test_asking_about_tomorrow_fails(self):
        t = Today(MARKET.coins[0], 100, MARKET)
        for ask in (lambda: t.close(-1), lambda: t.change(1, -1), lambda: t.sma(20, -1), lambda: t.rsi(14, -1),
                    lambda: t.macd(-1), lambda: t.highest(5, -1), lambda: t.lowest(5, -1), lambda: t.record(-1),
                    lambda: t.volume(-1), lambda: t.usual_volume(5, -1), lambda: t.spread(20, -1), lambda: t.high(-1),
                    lambda: t.low(-1), lambda: t.open(-1), lambda: t.change(-1), lambda: t.sma(-5), lambda: t.rank(-3)):
            self.assertRaises(Peeking, ask)

    def test_signals_stay_the_same_when_the_future_is_removed(self):
        """Every rule must answer the same on a day, whether or not later days exist."""
        dates = MARKET.days
        for cut in (dates[len(dates) // 3], dates[2 * len(dates) // 3]):
            past = Market([{**r, "k": [k for k in r["k"] if k[0] <= cut]} for r in ROWS], RATES)
            for rule in rules.RULES:
                with self.subTest(rule=rule.key, day=str(data.date(cut))):
                    self.assertEqual([s for s in MARKET.signals(rule) if s[0] <= cut], past.signals(rule))

    def test_a_coin_that_is_too_young_gives_no_answer(self):
        self.assertRaises(NoHistory, lambda: Today(MARKET.coins[0], 5, MARKET).sma(20))


class Arithmetic(unittest.TestCase):
    def test_every_rule_fires_somewhere(self):
        for rule in rules.RULES:
            with self.subTest(rule=rule.key):
                self.assertTrue(MARKET.signals(rule))

    def test_indicators_match_the_slow_way(self):
        c, i = MARKET.coins[2], 300
        t = Today(c, i, MARKET)
        self.assertAlmostEqual(t.sma(50), sum(c.close[i - 49:i + 1]) / 50)
        self.assertAlmostEqual(t.sma(50, 3), sum(c.close[i - 52:i - 2]) / 50)
        self.assertEqual(t.highest(20, 1), max(c.close[i - 20:i]))
        self.assertEqual(t.record(1), max(c.close[:i]))
        self.assertEqual(t.open(), c.close[i - 1])
        self.assertAlmostEqual(t.change(7), c.close[i] / c.close[i - 7] - 1)

    def test_rsi_at_the_extremes(self):
        def rsi(closes):
            rows = [[20000 + i, x, x, x, 1e6] for i, x in enumerate(closes)]
            return Today(Coin("BTC", rows), len(closes) - 1, None).rsi(14)
        self.assertAlmostEqual(rsi([1 + i for i in range(40)]), 100)
        self.assertAlmostEqual(rsi([100 - i for i in range(40)]), 0)
        self.assertAlmostEqual(rsi([10, 11] * 30), 50, delta=5)

    def test_delisted_coins_leave_at_their_last_price(self):
        j = judge.Judge(MARKET)
        n = next(n for n, c in enumerate(MARKET.coins) if c.delisted)
        c = MARKET.coins[n]
        end = len(c.close) - 1
        self.assertAlmostEqual(j.outcome(n, end - 3, 30, 0, False), c.close[end] / c.close[end - 3] - 1)
        alive = next(n for n, c in enumerate(MARKET.coins) if not c.delisted)
        self.assertIsNone(j.outcome(alive, len(MARKET.coins[alive].close) - 3, 30, 0, False))

    def test_average_day_is_zero_for_a_rule_that_always_says_yes(self):
        always = rules.Rule("Always buy", "", rules.BUY, 7, lambda t: True)
        self.assertAlmostEqual(judge.Judge(MARKET).judge(always, fakes=50).effect, 0, places=9)

    def test_a_day_with_many_signals_counts_once(self):
        value, _, blocks = judge.effect({0: 0.1, 40: 0.3}, {}, 30)
        self.assertAlmostEqual(value, 0.2)
        self.assertEqual(blocks, 2)

    def test_student_t(self):
        for df, want in ((5, 2.5706), (20, 2.0860), (47, 2.0117)):
            self.assertAlmostEqual(judge.t_quantile(0.975, df), want, places=3)

    def test_new_moons(self):
        found = [d for d in (data.date(n) for n in range(data.number("2024-01-01"), data.number("2025-01-01"))) if rules.moon_age(d) < 1]
        self.assertIn(len(found), (12, 13))
        real = [data.number(x) for x in ("2024-01-11", "2024-04-08", "2024-08-04", "2024-12-01")]
        for day in real:
            self.assertLessEqual(min(abs(data.number(d.isoformat()) - day) for d in found), 1)


class TheJudge(unittest.TestCase):
    def test_finds_an_effect_that_was_planted(self):
        rows, _ = invented(jumps=False, nudge=lambda c: 0.03 if len(c) > 1 and c[-1] < 0.92 * c[-2] else 0)
        m = Market(rows)
        crash = rules.Rule("Buy the crash", "", rules.BUY, 1, lambda t: t.change(1) <= -0.08)
        avoid = rules.Rule("Avoid the crash", "", rules.AVOID, 1, lambda t: t.change(1) <= -0.08)
        good, bad = judge.verdicts([judge.Judge(m).judge(r, fakes=500) for r in (crash, avoid)])
        self.assertAlmostEqual(good.effect, 0.03, delta=0.008)
        self.assertEqual(bad.verdict, judge.BACKWARDS)
        self.assertIn(good.verdict, (judge.HOLDS, judge.HINT))
        if good.verdict == judge.HINT:                                # the planted effect lasts one day only
            self.assertEqual(good.why, ["gone if you are one day late"])

    def test_does_not_find_what_is_not_there(self):
        j = judge.Judge(MARKET)
        found = judge.verdicts([j.judge(r, fakes=400) for r in rules.RULES])
        self.assertFalse([r.rule.key for r in found if r.verdict in (judge.HOLDS, judge.BACKWARDS) and not r.rule.size])

    def test_correction_for_many_rules(self):
        def fake(p):
            return judge.Result(rules.RULES[0], blocks=30, effect=0.05, p=p, halves=(0.1, 0.1), late=0.1)
        one = judge.verdicts([fake(0.01)])[0]
        many = judge.verdicts([fake(0.01)] + [fake(0.9) for _ in range(20)])[0]
        self.assertEqual((one.verdict, many.verdict), (judge.HOLDS, judge.HINT))
        self.assertEqual(judge.verdicts([fake(0.01)], tries=21)[0].verdict, judge.HINT)

    def test_too_few_signals_are_not_judged(self):
        r = judge.verdicts([judge.Result(rules.RULES[0], blocks=9, effect=0.5, p=0.00001)])[0]
        self.assertEqual(r.verdict, judge.TOO_FEW)


class TheDownload(unittest.TestCase):
    """Runs against a pretend server, so no network is needed."""

    def test_continues_after_an_interruption(self):
        asked = []

        class Pretend:
            def ask(self, body, weight):
                asked.append(body["type"])
                if body["type"] == "meta":
                    return {"universe": [{"name": "ETH"}, {"name": "OLD", "isDelisted": True}, {"name": "TOONEW"}]}
                if body["type"] == "candleSnapshot":
                    if body["req"]["coin"] == "TOONEW":
                        return []
                    first = data.number("2025-01-01")
                    return [{"t": (first + i) * data.DAY, "h": "2", "l": "1", "c": "1.5", "v": "10"} for i in range(900)]
                return [{"time": body["startTime"] + h * 3_600_000, "fundingRate": "0.0001"} for h in range(500)]

        real, data.Client = data.Client, Pretend
        try:
            with tempfile.TemporaryDirectory() as folder:
                quiet = {"folder": folder, "say": lambda text: None}
                data.download(**quiet)
                rows, rates = data.load(folder)
                self.assertEqual([(r["c"], r["x"]) for r in rows], [("ETH", False), ("OLD", True)])
                self.assertEqual(data.date(rows[0]["k"][-1][0]).isoformat(), data.CUTOFF)      # nothing after the cutoff
                self.assertAlmostEqual(rates["ETH"][0][1], 0.876)                              # 0.01% an hour, per year
                path = pathlib.Path(folder) / f"prices-{data.CUTOFF}.jsonl"
                before = path.read_text()
                lines = before.splitlines(keepends=True)
                path.write_text(lines[0] + lines[1][:50])                                      # stopped in the middle of a line
                asked.clear()
                data.download(**quiet)
                self.assertEqual(path.read_text(), before)
                self.assertEqual(asked, ["meta", "candleSnapshot", "candleSnapshot"])          # only what was missing
        finally:
            data.Client = real


class Exchange:
    """A pretend Hyperliquid with BTC, a calm coin, a coin in free fall, a new coin and one stock."""

    def __init__(self, funding="0.00001"):
        self.now = int(time.time() * 1000)
        self.funding = funding

    def ask(self, body, weight):
        if body["type"] == "metaAndAssetCtxs":
            names = ["xyz:NVDA"] if body.get("dex") else ["BTC", "CALM", "FALL", "NEW", "TODAY", "kPEPE"]
            state = {"markPx": "100", "funding": self.funding, "dayNtlVlm": "1"}
            return [{"universe": [{"name": n, "maxLeverage": 50} for n in names] + [{"name": "GONE", "maxLeverage": 3, "isDelisted": True}]}, [state] * (len(names) + 1)]
        if body["type"] == "fundingHistory":
            return [{"fundingRate": self.funding}] * 24
        name, step = body["req"]["coin"], 3_600_000 if body["req"]["interval"] == "1h" else data.DAY
        count = 0 if name == "TODAY" else 10 if name == "NEW" else 768 if step < data.DAY else 400
        size = {"BTC": .004, "CALM": .001}.get(name, .01)
        end, out, dice = self.now // step, [], random.Random(name)
        for i in range(count + 1):                                       # the last one is not finished yet
            t = end - count + i
            price = 100 * math.exp(dice.gauss(0, size)) * (0.97 ** max(0, i - count + 25) if name == "FALL" and step == data.DAY else 1)
            out.append({"t": t * step, "T": (t + 1) * step - 1, "o": "1", "h": str(price * 1.001), "l": str(price * .999), "c": str(price), "v": "100000"})
        return out


def ask_check(*words, funding="0.00001"):
    real, check.Live = check.Live, lambda: live.Live(Exchange(funding))
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check.main(list(words))
        return out.getvalue()
    finally:
        check.Live = real


FIXED = [(4, False, 0.02, 0.29084),
         (4, False, 0.045, 0.06016),
         (4, True, 0.02, 0.39658),
         (4, True, 0.045, 0.09939),
         (12, False, 0.02, 0.51142),
         (12, False, 0.045, 0.20488),
         (12, True, 0.02, 0.60894),
         (12, True, 0.045, 0.30653),
         (24, False, 0.02, 0.70501),
         (24, False, 0.045, 0.33825),
         (24, True, 0.02, 0.82342),
         (24, True, 0.045, 0.51396)]


class TheOdds(unittest.TestCase):
    CLOSES = [100 * math.exp(0.01 * math.sin(i * 1.7) + 0.004 * math.cos(i / 9)) for i in range(800)]

    def test_liquidation_distance(self):
        self.assertAlmostEqual(odds.liquidation_distance(odds.LONG, 20, 40), (0.05 - 0.0125) / (1 - 0.0125))
        self.assertAlmostEqual(odds.liquidation_distance(odds.SHORT, 20, 40), (0.05 - 0.0125) / (1 + 0.0125))
        self.assertAlmostEqual(odds.liquidation_distance(odds.LONG, 1, 40), 1)

    def test_same_numbers_as_the_first_version(self):
        """Fixed values, checked once against a separate JavaScript version."""
        for hours, stock, distance, want in FIXED:
            self.assertAlmostEqual(odds.chance(distance, self.CLOSES, 490_000, hours, stock), want, places=9)

    def test_further_away_and_shorter_is_never_more_likely(self):
        for stock in (False, True):
            for hours in odds.HOURS:
                row = [odds.chance(d / 200, self.CLOSES, 490_000, hours, stock) for d in range(1, 60)]
                self.assertEqual(row, sorted(row, reverse=True))

    def test_longer_is_never_less_likely(self):
        raw = 0
        for seed in range(60):
            dice, price, closes = random.Random(seed), 100, []
            for _ in range(760):
                price *= math.exp(dice.gauss(0, 0.002 + 0.0005 * seed))
                closes.append(price)
            for distance in (0.01, 0.03, 0.08, 0.2):
                found = list(odds.chances(distance, closes, 490_000).values())
                self.assertEqual(found, sorted(found))
                single = [odds.chance(distance, closes, 490_000, h) for h in odds.HOURS]
                raw += single != sorted(single)
        self.assertGreater(raw, 0)                      # the separate models do contradict each other now and then

    def test_weekend_is_quiet_for_stocks(self):
        monday = data.number("2026-12-21") * 24
        self.assertEqual([odds.quiet(monday + 24 * d + 6) for d in range(7)], [False] * 5 + [True, True])

    def test_leverage_under_the_limit(self):
        best = odds.leverage_under(0.05, odds.LONG, 40, self.CLOSES, 490_000)
        p = lambda x: odds.chances(odds.liquidation_distance(odds.LONG, x, 40), self.CLOSES, 490_000)[24]
        self.assertLess(p(best), 0.05)
        self.assertGreaterEqual(p(best + 1), 0.05)

    def test_too_little_history(self):
        self.assertIsNone(odds.chance(0.05, self.CLOSES[:700], 490_000, 24))
        self.assertIsNone(odds.chances(0.05, self.CLOSES[:700], 490_000))

    def test_monday_midnight_starts_the_week(self):
        self.assertEqual(odds.hour_of_week(data.number("2026-12-21") * 24), 0)

    def test_track_record_only_near_the_same_level(self):
        self.assertAlmostEqual(odds.track_record(0.41, 24)["said"], 0.4242)
        self.assertIsNone(odds.track_record(0.004, 24))

    def test_worst_day(self):
        days = [("2025-10-09", 1, 1, 100), ("2025-10-10", 105, 60, 80), ("2025-10-11", 90, 20, 70), ("2025-10-12", 140, 70, 100), ("2025-10-13", 101, 99, 100)]
        self.assertEqual(odds.worst_day(days, odds.LONG)[0], "2025-10-10")           # the known crash, not the biggest fall
        self.assertEqual(odds.worst_day(days, odds.SHORT)[0], "2025-10-12")
        self.assertIsNone(odds.worst_day(days[:1], odds.LONG))


class TheCommand(unittest.TestCase):
    def test_answers_both_questions(self):
        text = ask_check("trade", "btc", "long", "20x", "--because", "rsi_low", "--stop", "97", "--target", "105")
        for part in ("THE RISK", "within 24 hours", "Stop at 97", "Target at 105", "THE REASON", "RSI below 30", "no evidence", "Right now"):
            self.assertIn(part, text)

    def test_says_whether_the_reason_applies_now(self):
        for words, answer, funding in (
                (("FALL", "long", "3", "rsi_low"), "yes. It applied to FALL at the last daily close", "0.00001"),
                (("CALM", "long", "3", "dip"), "no. It did not apply to CALM on any of the last 7 days", "0.00001"),
                (("CALM", "long", "3", "winners"), "not checked, because it needs the prices of all coins", "0.00001"),
                (("NEW", "long", "3", "rsi_low"), "not checked, because NEW has too little price history", "0.00001"),
                (("CALM", "short", "3", "funding_high"), "yes. Funding for CALM averaged 88% a year", "0.0001"),
                (("CALM", "short", "3", "funding_high"), "no. Funding for CALM averaged 9% a year", "0.00001")):
            with self.subTest(words=words):
                self.assertIn("Right now: " + answer, ask_check("trade", *words[:3], "--because", words[3], funding=funding))

    def test_calendar_sayings_are_about_today(self):
        """The signal is at yesterday's close, because that is when you would have to buy or sell."""
        weekend = next(r for r in rules.RULES if r.key == "weekend")
        for day, answer in (("2026-12-25", "no, the last time was 20 Dec"), ("2026-12-26", "yes, for today, 26 Dec"), ("2026-12-27", "yes, for today, 27 Dec")):
            now = live.Live(Exchange())
            now.now = data.number(day) * data.DAY + 1000
            now.days["BTC"] = [[data.number(day) - 40 + i, 1, 1, 1, 1e6] for i in range(40)]
            self.assertIn(answer, live.applies(weekend, now, "BTC"))

    def test_an_open_position(self):
        text = ask_check("trade", "BTC", "long", "--liquidation", "90")
        self.assertIn("falls 10.0% to 90 (the price you gave)", text)
        self.assertNotIn("Under 5%", text)                                       # that line is for choosing a leverage
        self.assertIn("rises 10.0% to 110", ask_check("trade", "BTC", "short", "100", "--liquidation", "110"))

    def test_points_out_mistakes(self):
        self.assertIn("allows at most 50x here, so this is for 50x", ask_check("trade", "BTC", "long", "100"))
        self.assertIn("this saying is about buying, but the trade is a short", ask_check("trade", "BTC", "short", "5", "--because", "rsi_low"))
        self.assertIn("this stop would be too late", ask_check("trade", "BTC", "long", "20", "--stop", "90"))
        self.assertIn("tested on crypto only", ask_check("trade", "nvda", "long", "5", "--because", "golden cross"))
        self.assertIn("NEW is too new or too thinly traded", ask_check("trade", "NEW", "long", "5", "--because", "breakout"))
        self.assertNotIn("too thinly traded", ask_check("trade", "CALM", "long", "5", "--because", "breakout"))
        self.assertIn("less than 30 days", ask_check("trade", "NEW", "long", "5"))
        self.assertIn("less than 30 days", ask_check("trade", "TODAY", "long", "5", "--because", "rsi_low", "--because", "winners"))
        self.assertIn("not liquidated", ask_check("trade", "BTC", "long", "1"))
        self.assertIn("One kPEPE is 1,000 PEPE", ask_check("trade", "pepe", "long", "5"))

    def test_says_which_way_prices_went(self):
        """For a saying like the death cross, being right means that prices did worse."""
        found = {r["rule"]: r for r in check.tested()["rules"]}
        for r in rules.RULES:
            text, number = "\n".join(check.saying(r)), found[r.key]
            if r.size or number["verdict"] == "Not enough data" or abs(number["effect"]) < 0.0005:
                continue
            with self.subTest(rule=r.key):
                self.assertIn(" better than " if number["effect"] * r.side > 0 else " worse than ", text)
                self.assertIn("for the saying" if number["effect"] > 0 else "against the saying", text)

    def test_refuses_what_makes_no_sense(self):
        for words in (("trade", "GONE", "long", "5"), ("trade", "NOPE", "long", "5"), ("trade", "BTC", "long", "0.5"), ("trade", "BTC", "long", "5", "--stop", "110"),
                      ("trade", "BTC", "short", "5", "--target", "110"), ("trade", "BTC", "long", "5", "--because", "my horoscope"),
                      ("trade", "BTC", "long"), ("trade", "BTC", "long", "nan"), ("trade", "BTC", "long", "--liquidation", "110"), ("trade", "BTC", "short", "--liquidation", "90")):
            with self.subTest(words=words), self.assertRaises(SystemExit):
                ask_check(*words)

    def test_finds_markets_by_common_names(self):
        market = live.Live(Exchange())
        for typed, name in (("btc", "BTC"), ("BTC-PERP", "BTC"), ("btcusdt", "BTC"), ("pepe", "kPEPE"), ("NVDA", "xyz:NVDA")):
            self.assertEqual(market.find(typed)["name"], name)

    def test_finds_sayings_by_meaning(self):
        for text, key in (("rsi_low", "rsi_low"), ("golden cross", "golden_cross"), ("buy the dip", "dip"), ("Fibonacci", "fibonacci"), ("黃金交叉", "golden_cross"), ("負費率", "funding_negative"), ("uptober", "uptober"), ("rsi 超賣", "rsi_low"), ("0.618", "fibonacci")):
            self.assertEqual(check.pick(text).key, key)

    def test_does_not_guess_a_saying(self):
        for text in ("my friend said so", "support level", "it pumped too much", "rsi", "", "elon tweeted"):
            with self.subTest(text=text), self.assertRaises(SystemExit):
                check.pick(text)

    def test_works_in_a_windows_terminal(self):
        out = subprocess.run([sys.executable, str(SKILL / "scripts" / "check.py"), "saying", "rsi_low"], capture_output=True,
                             env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("\u22123.8 to +0.5", out.stdout.decode("utf-8"))

    def test_every_saying_can_be_explained(self):
        for r in rules.RULES:
            self.assertIn("Verdict", "\n".join(check.saying(r)))


class ThePages(unittest.TestCase):
    def test_front_pages_show_the_latest_results(self):
        for page, table in (("README.md", "table.md"), ("README.zh-TW.md", "table.zh-TW.md")):
            self.assertIn((SKILL / "results" / table).read_text(encoding="utf-8"), (ROOT / page).read_text(encoding="utf-8"))

    def test_results_cover_every_rule(self):
        self.assertEqual([r["rule"] for r in check.tested()["rules"]], [r.key for r in rules.RULES])

    def test_skill_follows_the_format(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        head = dict(line.split(": ", 1) for line in text.split("---")[1].strip().splitlines())
        self.assertEqual(head["name"], SKILL.name)
        self.assertLessEqual(len(head["description"]), 1024)
        self.assertLessEqual(len(head["compatibility"]), 500)
        self.assertEqual(re.findall(r"^\| `(\w+)` \|", text, re.M), [r.key for r in rules.RULES])      # the table lists every saying

    def test_plugin_files_match(self):
        read = lambda name: json.loads((ROOT / name).read_text(encoding="utf-8"))
        claude, codex, shop = read(".claude-plugin/plugin.json"), read(".codex-plugin/plugin.json"), read(".claude-plugin/marketplace.json")
        self.assertEqual(claude["name"], shop["plugins"][0]["name"])
        self.assertEqual({k: v for k, v in codex.items() if k != "skills"}, claude)
        self.assertTrue((ROOT / codex["skills"] / claude["name"] / "SKILL.md").exists())


class TheList(unittest.TestCase):
    def test_rules_are_complete(self):
        self.assertEqual(len({r.key for r in rules.RULES}), len(rules.RULES))
        for r in rules.RULES:
            self.assertTrue(r.saying and r.exact and r.side in (rules.BUY, rules.AVOID) and r.days > 0)
            self.assertEqual(len(inspect.signature(r.when).parameters), 1)

    def test_funding_sample_is_fixed(self):
        rows = [[20000 + i, 1, 1, 1, 1] for i in range(400)]
        self.assertEqual(data.stretches(rows, "ETH"), data.stretches(rows, "ETH"))
        self.assertEqual(len(set(data.stretches(rows, "ETH"))), 8)


if __name__ == "__main__":
    unittest.main()
