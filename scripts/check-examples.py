"""Check published examples offline. Select only reviewed, self-contained blocks."""
import ast
import contextlib
import io
import re
from pathlib import Path

POSTS = Path(__file__).resolve().parents[1] / "src/content/posts"
# Zero-based Python block indices. Network examples are syntax-checked only.
SAMPLES = {
    "premarket-us-close": (0, 1),
    "sqlite-report-snapshots": (0, 1),
    "calendar-year-return": (0, 1),
    "minute-to-half-hour": (0, 1),
    "daily-amount-volume-scale": (0, 1),
    "etf-return-pair-correlation": (0, 1),
    "ashare-market-breadth": (0, 1),
    "intraday-extreme-order": (0, 1),
    **dict.fromkeys((
        "bollinger-close", "daily-atr-14", "daily-rsi", "drop-bars-before-listing",
        "five-level-spread", "kline-adjust-and-timestamps", "limit-seal-check",
        "round-to-tick-size", "volume-ratio-days",
    ), (0,)),
    **dict.fromkeys((
        "batch-daily-close-panel", "columnar-kline-rows", "daily-bar-range-pct",
        "daily-gap-vs-prev-close", "daily-log-returns", "daily-max-drawdown",
        "depth-batch-level-volume-sum", "end-time-last-n-daily", "ex-factor-dates",
        "forward-none-close-table", "group-symbols-by-type", "historical-minute-klines",
        "instrument-symbol-exchange-check", "intraday-batch-last-bars",
        "intraday-cumulative-volume", "intraday-period-5m", "intraday-vwap",
        "quote-snapshot-day-position", "quote-turnover-table", "share-capital-table",
        "weekly-close-series",
    ), (1,)),
    "intraday-session-range": (1, 2),
    "two-symbol-aligned-returns": (2,),
    "kline-quality-checks": (0, 1),
    "quote-timestamp-market-time": (0, 2),
    "sqlite-daily-bars": (0, 1, 2),
}


def check():
    if not __debug__:
        raise RuntimeError("Run without -O to enable article assertions")
    scopes, titles = {}, set()
    count = 0
    for file in sorted(POSTS.glob("*.md")):
        text = file.read_text(encoding="utf8")
        title = re.search(r"^title:\s*(.+)$", text, re.M).group(1).strip('"\' ')
        assert title not in titles, f"Duplicate title in {file.name}"
        titles.add(title)
        blocks = re.findall(r"^(~~~|```)python[ \t]*\n(.*?)^\1[ \t]*$", text, re.S | re.M)
        for index, (_, code) in enumerate(blocks):
            count += 1
            label = f"{file.name} block {index + 1}"
            tree = ast.parse(code, filename=label)
            if index not in SAMPLES.get(file.stem, ()):
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    modules = [node.module] if isinstance(node, ast.ImportFrom) else [
                        alias.name for alias in node.names
                    ]
                    assert set(modules) <= {"math", "decimal", "datetime", "zoneinfo",
                                            "sqlite3", "contextlib", "statistics"}, label
            scope = scopes.setdefault(file.stem, {})
            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(tree, label, "exec"), scope)
        for index in SAMPLES.get(file.stem, ()):
            assert index < len(blocks), f"Missing example in {file.name}"
    assert scopes.keys() == SAMPLES.keys()
    for slug, func, field, expected in [
        ("daily-gap-vs-prev-close", "gap_vs_prev_close", "gap", 0.003311),
        ("daily-bar-range-pct", "daily_range_pct", "range_pct", 0.016556),
        ("daily-log-returns", "log_returns", "log_return", 0.09531018),
    ]:
        env = scopes[slug]
        rows = env[func](env["sample_rows"])
        assert rows[0][field] is None and rows[1][field] == expected, slug
    env = scopes["daily-log-returns"]
    assert env["log_returns"](env["sample_rows"])[2]["log_return"] == -0.10536052
    env = scopes["instrument-symbol-exchange-check"]
    meta = env["check_symbols"](env["sample_instruments"], env["sample_requested"])
    assert meta["ok"] == ["600519.SH", "00700.HK"]
    assert meta["missing"] == ["AAPL.US"]
    assert meta["suffix_mismatch"][0]["symbol"] == "000001.SH"
    env = scopes["columnar-kline-rows"]
    rows = env["rows_from_columns"](env["sample_columns"])
    assert len(rows) == 3 and rows[-1]["close"] == 10.3
    env = scopes["daily-max-drawdown"]
    assert env["max_drawdown"](env["sample_series"]) == {
        "max_drawdown": -0.2, "peak_date": "2026-12-09", "trough_date": "2026-12-14",
    }
    env = scopes["intraday-cumulative-volume"]
    assert [r["cum_volume"] for r in env["cumulative_volume"](env["sample_rows"])] == [10, 35, 40]
    env = scopes["intraday-session-range"]
    assert env["returned_range"](env["sample"]) == {
        "first_open": 9, "last_close": 12, "high": 13, "low": 8, "bars": 4,
    }
    env = scopes["two-symbol-aligned-returns"]
    aligned = env["aligned_returns"](env["sample_a"], env["sample_b"], "A", "B")
    assert aligned[1]["ret_B"] is None and aligned[2]["ret_B"] == round(11.85 / 11.96 - 1, 6)
    env = scopes["quote-snapshot-day-position"]
    quotes = env["day_position"](env["sample_quotes"])
    assert [q["day_position"] for q in quotes] == [0.7, None, 0.0]
    assert quotes[0]["change_vs_prev"] == 0.05
    print(f"{len(titles)} distinct titles, {count} Python blocks parsed, "
          f"{len(scopes)} articles tested offline")


if __name__ == "__main__":
    check()
