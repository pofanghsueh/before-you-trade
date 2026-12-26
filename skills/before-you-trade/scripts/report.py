"""Turns the results into tables, a chart and a JSON file."""
import html
import json

import chinese
import data
from judge import BACKWARDS, HINT, HOLDS, NOTHING, TOO_FEW

ORDER = [HOLDS, HINT, NOTHING, BACKWARDS, TOO_FEW]
RANGE = 20                                             # the chart runs from -20 to +20 points
COLORS = {"better": "#257de0", "worse": "#dc3c3d", "luck": "#8a8a8a"}


def number(x, size=False):
    """0.0123 -> '+1.2'. Percentage points, or percent for the rule about size."""
    text = f"{abs(x) * 100:.1f}"
    return ("0.0" if text == "0.0" else ("+" if x > 0 else "−") + text) + ("%" if size else "")


def interval(r, to="to"):
    return f"{number(r.low, r.rule.size)} {to} {number(r.high, r.rule.size)}"


def text(results):
    lines = [f"{'Rule':50}{'Usual test':>12}   {'Verdict':17}{'Edge':>7}   {'95% interval':17}{'Needed':>7}{'Signals':>9}   Beat its fakes"]
    for r in sorted(results, key=lambda r: ORDER.index(r.verdict)):
        judged = r.verdict != TOO_FEW
        lines.append(f"{r.rule.saying[:48]:50}{'works' if r.usual_works else 'no':>12}   {r.verdict:17}"
                     + (f"{number(r.effect, r.rule.size):>7}   {interval(r):17}{number(r.needed, r.rule.size):>7}" if judged else " " * 34)
                     + f"{r.signals:>9,}" + (f"   {r.beaten:,} of {r.fakes:,}" if judged else "") + (f"  ({'; '.join(r.why)})" if r.why else ""))
    return "\n".join(lines)


def groups(results):
    found = {}
    for r in results:
        found.setdefault(r.rule.group, []).append(r)
    return found


def table(results, zh=False):
    """Markdown table for the README."""
    if zh:
        lines = ["| 說法 | 測的是 | 一般測法 | 比其他幣好幾點 | 95% 區間 | 要幾點才算過關 | 判定 |", "|---|---|---|--:|---|--:|---|"]
    else:
        lines = ["| Rule | What was tested | Usual test | Edge over other coins | 95% interval | Needed to pass | Verdict |", "|---|---|---|--:|---|--:|---|"]
    for group, members in groups(results).items():
        lines.append(f"| **{chinese.GROUPS.get(group, group) if zh else group}** | | | | | | |")
        for r in members:
            saying, exact = chinese.SAYINGS.get(r.rule.key, (r.rule.saying, r.rule.exact)) if zh else (r.rule.saying, r.rule.exact)
            held = f"{exact}，抱 {r.rule.days} 天" if zh else f"{exact}. Held {r.rule.days} day{'s' if r.rule.days > 1 else ''}"
            usual = ("有效" if r.usual_works else "無效") if zh else ("works" if r.usual_works else "no")
            cells = (["", "", ""] if r.verdict == TOO_FEW else
                     [number(r.effect, r.rule.size), interval(r, "到" if zh else "to"), number(r.needed, r.rule.size)])
            verdict = chinese.VERDICTS[r.verdict] if zh else r.verdict
            lines.append("| " + " | ".join([saying, held, usual, *cells, verdict]) + " |")
    return "\n".join(lines) + "\n"


CHART = {
    "title": "How much better did each rule do than simply holding other coins?",
    "note": "Percentage points per trade, in the direction the rule claims. Line: 95% interval, before correcting for the number of rules tried.",
    "fair": "Fair test", "usual": "Usual test", "works": "works", "no": "no",
    "better": "better than other coins", "worse": "worse than other coins", "luck": "crosses zero, could be luck",
}


def chart(results, zh=False):
    """All judged rules in one picture. The rule about size has another unit and is left out."""
    shown = groups([r for r in results if r.verdict != TOO_FEW and not r.rule.size])
    left, right, wide, row = 370, 690, 960, 25
    say = chinese.CHART if zh else CHART
    x = lambda v: left + (max(-RANGE, min(RANGE, v * 100)) + RANGE) / (2 * RANGE) * (right - left)
    top, y, body = 118, 118, []
    for group, members in shown.items():
        y += 12
        body.append(f'<text x="24" y="{y + 17}" class="b">{html.escape(chinese.GROUPS.get(group, group) if zh else group)}</text>')
        y += row
        for r in members:
            kind = "better" if r.low > 0 else "worse" if r.high < 0 else "luck"
            m, c = y + row / 2, COLORS[kind]
            name = chinese.SAYINGS.get(r.rule.key, (r.rule.saying,))[0] if zh else r.rule.saying
            body.append(f'<text x="24" y="{m + 4.5}">{html.escape(name)}</text>'
                        f'<line x1="{x(r.low):.1f}" x2="{x(r.high):.1f}" y1="{m}" y2="{m}" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
                        f'<circle cx="{x(r.effect):.1f}" cy="{m}" r="5" fill="{c}" stroke="#fff" stroke-width="1.5"/>'
                        f'<text x="{right + 24}" y="{m + 4.5}" class="n">{number(r.effect)}  ({interval(r, "到" if zh else "to")})</text>'
                        + (f'<text x="{wide - 90}" y="{m + 4.5}" class="b">{say["works"]}</text>' if r.usual_works else f'<text x="{wide - 90}" y="{m + 4.5}" class="s">{say["no"]}</text>'))
            y += row
    grid = "".join(f'<line x1="{x(v / 100)}" x2="{x(v / 100)}" y1="{top}" y2="{y + 6}" stroke="{"#777" if v == 0 else "#e6e6e6"}"/>'
                   f'<text x="{x(v / 100)}" y="{y + 24}" class="s" text-anchor="middle">{"+" if v > 0 else "−" if v < 0 else ""}{abs(v)}</text>'
                   for v in range(-RANGE, RANGE + 1, 10))
    key, at = [], 24
    for kind, width in (("better", 180), ("worse", 176), ("luck", 0)):
        key.append(f'<circle cx="{at + 5}" cy="78" r="5" fill="{COLORS[kind]}"/><text x="{at + 16}" y="82" class="s">{say[kind]}</text>')
        at += width
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {y + 44}" width="{wide}" height="{y + 44}" role="img" aria-label="{say["title"]}">'
            '<style>text{font:14px system-ui,-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;fill:#191919}.b{font-weight:600}.t{font-size:19px;font-weight:600}'
            '.s{font-size:13px;fill:#666}.n{font-size:13px;fill:#444;font-variant-numeric:tabular-nums}</style>'
            f'<rect width="{wide}" height="{y + 44}" fill="#fff"/><text x="24" y="34" class="t">{say["title"]}</text>'
            f'<text x="24" y="56" class="s">{say["note"]}</text>'
            + f'<text x="{right + 24}" y="112" class="s">{say["fair"]}</text><text x="{wide - 90}" y="112" class="s">{say["usual"]}</text>'
            + "".join(key) + grid + "".join(body) + "</svg>\n")


def write(out, results, market, fingerprint):
    rows = [{"rule": r.rule.key, "saying": r.rule.saying, "exact": r.rule.exact, "group": r.rule.group,
             "side": "buy" if r.rule.side > 0 else "avoid", "days_held": r.rule.days, "verdict": r.verdict, "failed": r.why,
             "effect": round(r.effect, 5), "low": round(r.low, 5), "high": round(r.high, 5), "needed": round(r.needed, 5), "p": round(r.p, 5),
             "p_corrected": round(r.corrected, 5), "right": round(r.right, 4), "signals": r.signals, "coins": r.coins, "days": r.days,
             "blocks": r.blocks, "fakes": r.fakes, "fakes_beaten": r.beaten, "first_half": round(r.halves[0], 5),
             "second_half": round(r.halves[1], 5), "one_day_late": round(r.late, 5), "usual_test": round(r.usual, 5),
             "usual_test_works": r.usual_works, "seen_before": r.rule.seen} for r in results]
    head = {"cutoff": data.CUTOFF, "fingerprint": fingerprint, "first_day": str(data.date(market.days[0])),
            "last_day": str(data.date(market.days[-1])), "coins": len(market.coins), "delisted": sum(c.delisted for c in market.coins)}
    for name, content in (("results.json", json.dumps({**head, "rules": rows}, indent=1, ensure_ascii=False) + "\n"), ("chart.svg", chart(results)), ("chart.zh-TW.svg", chart(results, zh=True)),
                          ("table.md", table(results)), ("table.zh-TW.md", table(results, zh=True))):
        (out / name).write_text(content, encoding="utf-8")
    for name in ("README.md", "README.zh-TW.md"):       # keep the tables on the front pages up to date
        page = out.parents[2] / name
        if page.exists() and "<!-- table -->" in page.read_text(encoding="utf-8"):
            before, rest = page.read_text(encoding="utf-8").split("<!-- table -->")
            after = rest.split("<!-- end -->")[1]
            page.write_text(f"{before}<!-- table -->\n{table(results, zh='zh' in name)}<!-- end -->{after}", encoding="utf-8")
