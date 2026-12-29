---
title: "用快照的今开、最高、最低和最新价看当日位置"
description: "从 quotes 快照读取 open、high、low、last_price 和 prev_close，计算最新价在当日高低区间中的位置，以及相对昨收的涨跌幅。"
date: "2026-12-15"
category: "接口教程"
tags: ["实时行情", "快照", "Python SDK"]
---

盘中想知道一只标的现在处在今天已经走出的价格区间的什么位置，可以直接看快照。我们的实时行情快照里有 `open`（开盘价）、`high`（最高价）、`low`（最低价）、`last_price`（最新价）和 `prev_close`（昨收价），这五个字段都是必填的。下面用它们算出两个数：最新价在当日高低区间中的位置，以及相对昨收的涨跌幅。

## 按代码取快照

自选列表用 `symbols` 传给 `quotes.get`。`symbols` 和 `universes` 在一次调用里二选一，这里用 `symbols`。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
quotes = qd.quotes.get(symbols=["600519.SH", "000001.SZ"])
~~~

这里不传 `to_dataframe`，返回的是字典列表。快照大约每 3 秒刷新一次，这是快照的更新间隔。盘中再取一次，`high`、`low` 和 `last_price` 都可能已经变化。

## 两个数怎么算

当日位置 =（最新价 − 最低价）÷（最高价 − 最低价）。结果在 0 到 1 之间：接近 0 表示最新价靠近当日最低，接近 1 表示靠近当日最高。最高价等于最低价时，分母为 0，这一项留空。

相对昨收的涨跌幅 = 最新价 ÷ 昨收价 − 1。昨收价为 0 或缺失时留空。也可以读取扩展字段里的 `change_pct`，它同样是小数。

下面三行是构造的，用来看计算和留空，不是某次快照。

~~~python
def day_position(quotes: list[dict]) -> list[dict]:
    """用快照的 high、low、last_price、prev_close 计算当日位置和相对昨收涨跌幅。"""
    rows = []
    for q in quotes:
        high, low = q.get("high"), q.get("low")
        last, prev = q.get("last_price"), q.get("prev_close")
        position = None
        if None not in (high, low, last) and high > low:
            position = round((last - low) / (high - low), 4)
        change = None
        if last is not None and prev:
            change = round(last / prev - 1, 6)
        rows.append(
            {
                "symbol": q.get("symbol"),
                "open": q.get("open"),
                "high": high,
                "low": low,
                "last_price": last,
                "prev_close": prev,
                "day_position": position,
                "change_vs_prev": change,
            }
        )
    return rows


sample_quotes = [
    {"symbol": "600519.SH", "open": 10.0, "high": 10.8, "low": 9.8, "last_price": 10.5, "prev_close": 10.0},
    {"symbol": "000001.SZ", "open": 11.0, "high": 11.0, "low": 11.0, "last_price": 11.0, "prev_close": 10.9},
    {"symbol": "510300.SH", "open": 4.0, "high": 4.1, "low": 3.9, "last_price": 3.9, "prev_close": 4.0},
]
for row in day_position(sample_quotes):
    print(row)
~~~

构造示例里，`600519.SH` 的当日位置是（10.5 − 9.8）÷（10.8 − 9.8）= 0.7，相对昨收涨跌幅是 0.05。`000001.SZ` 的最高价等于最低价，当日位置留空。`510300.SH` 的最新价等于最低价，当日位置是 0。

`change_vs_prev` 和 `change_pct` 一样是小数，0.05 表示 5%。展示成百分比时再乘 100。

快照里的 `high` 和 `low` 是取快照那一刻为止的当日最高和最低，盘中还会变。收盘后的日 K 高低价请用 `klines.get(period="1d")`。

## 问答

**问：最高价等于最低价时，当日位置能写成 0.5 吗？**

答：不建议。这时区间没有宽度，位置没有定义，留空更清楚。

**问：快照的 open、high、low 和日 K 的 open、high、low 一样吗？**

答：两者来自不同接口。快照反映取快照时的当日状态，盘中会随行情更新；日 K 用 `klines.get(period="1d")` 获取。

> 字段见 [获取实时行情](https://docs.quantdash.net/zh-hans/api-reference/%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85/%E8%8E%B7%E5%8F%96%E5%AE%9E%E6%97%B6%E8%A1%8C%E6%83%85.md)。快照刷新间隔见 [常见问题](https://docs.quantdash.net/zh-Hans/faq)。示例快照不是行情，也不构成投资建议。
