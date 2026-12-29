---
title: "并排整理不复权与前复权收盘价"
description: "同一标的、同一 count，分别用 adjust=none 与 adjust=forward 取日线，再按 trade_date 并排 close。缺日期留空，不把一种复权抄到另一种。"
date: "2026-12-12"
category: "接口教程"
tags: ["K线", "复权", "Python SDK"]
---

默认 `adjust` 是前复权（`forward`）。要看成交价口径，写 `adjust="none"`。复权参数本身见 [K 线的复权参数和毫秒时间戳](/posts/kline-adjust-and-timestamps/)。下面做一件具体的事：把两种口径的收盘价按交易日并排。

## 两次请求，参数只差 adjust

周期、条数保持一致，只改 `adjust`。`count` 默认 100，最大 10000。这里显式传入。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
common = dict(period="1d", count=20, to_dataframe=True)
none_frame = qd.klines.get("600519.SH", adjust="none", **common)
forward_frame = qd.klines.get("600519.SH", adjust="forward", **common)
none_rows = none_frame.to_dict("records")
forward_rows = forward_frame.to_dict("records")
~~~

两次返回的 `trade_date` 集合可以不同。并排时以并集为行，缺的一侧留空，不要用另一侧的收盘价填上。

## 按交易日对齐两列 close

下面六行是构造的，用来看缺日期，不是接口返回。

~~~python
def side_by_side_closes(
    none_rows: list[dict],
    forward_rows: list[dict],
) -> list[dict]:
    """按 trade_date 并排 none 与 forward 的收盘价。缺侧留空。"""
    none_map = {
        row["trade_date"]: row["close"]
        for row in none_rows
        if row.get("trade_date") is not None and "close" in row
    }
    forward_map = {
        row["trade_date"]: row["close"]
        for row in forward_rows
        if row.get("trade_date") is not None and "close" in row
    }
    dates = sorted(set(none_map) | set(forward_map))
    return [
        {
            "trade_date": trade_date,
            "close_none": none_map.get(trade_date),
            "close_forward": forward_map.get(trade_date),
        }
        for trade_date in dates
    ]


raw = [{"trade_date": d, "close": c} for d, c in
       [("2026-05-06", 10), ("2026-05-07", 12), ("2026-05-08", 11)]]
adjusted = [{"trade_date": d, "close": c} for d, c in
            [("2026-05-07", 10), ("2026-05-08", 11), ("2026-05-11", 13)]]
pairs = side_by_side_closes(raw, adjusted)
assert [(r["close_none"], r["close_forward"]) for r in pairs] == [
    (10, None), (12, 10), (11, 11), (None, 13)
]
~~~

同一天两列都有值时，数字可以不同：前复权会改写除权前的价格水平。差值复权（`forward_additive` / `backward_additive`）是另一组取值，本文不并排。

## 问答

**问：能不能只请求一次，再在本地把 none 乘成 forward？**

答：不要。复权价格用 `adjust` 参数向接口要。文档没有公布用 `ex_factor` 乘到 OHLC 的算式。

**问：某一天只有 close_none、没有 close_forward，要不要删掉这一行？**

答：保留这一行，缺的一侧留空。删行会让两种口径的交易日集合被悄悄改掉。

> 复权取值见 [Python SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart)。示例价格不是行情。
