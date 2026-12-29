---
title: "用周线整理一段收盘价"
description: "用 klines.get 的 period=1w 取周线，再整理 trade_date 与 close。缺行不补，不把周线收成日线。"
date: "2026-12-12"
category: "接口教程"
tags: ["K线", "周线", "Python SDK"]
---

日线之外，周期枚举里还有 `1w`（周）、`1M`（月）、`1Q`（季）、`1Y`（年）。下面只取周线，并收成日期与收盘价两列。批量多标的对齐见 [把一批日线收成按交易日对齐的收盘价表](/posts/batch-daily-close-panel/)；那篇用的是日线 `1d`。

## 显式写 period 与 count

`period="1w"` 需要日 K 线权限。`count` 是最多返回的根数，默认 100，最大 10000。不传 `adjust` 时得到前复权；要对齐不复权价格就写 `adjust="none"`。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.get(
    "600519.SH",
    period="1w",
    count=20,
    adjust="none",
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

`to_dataframe=True` 时，SDK 0.1.0 会带上 `trade_date` 与 `close`。`count=20` 只表示最多 20 根周线，实际可能更短。

## 只保留日期和收盘价

按 `timestamp` 升序，抽出 `trade_date` 与 `close`。某行缺少其中任一字段就跳过该行，不要用前一周的收盘价填上。

下面四行是构造的，用来看缺字段，不是接口返回。

~~~python
def weekly_closes(rows: list[dict]) -> list[dict]:
    """整理周线收盘价。缺 trade_date 或 close 的行跳过。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    out = []
    for row in ordered:
        trade_date = row.get("trade_date")
        close = row.get("close")
        if trade_date is None or close is None:
            continue
        out.append({"trade_date": trade_date, "close": close})
    return out


sample = [
    {"timestamp": 4, "trade_date": "2026-06-26", "close": 12},
    {"timestamp": 3, "close": 11},
    {"timestamp": 2, "trade_date": "2026-06-12"},
    {"timestamp": 1, "trade_date": "2026-06-05", "close": 10},
]
assert [x["close"] for x in weekly_closes(sample)] == [10, 12]
~~~

`1w` 是周线，`1m` 是 1 分钟线。分钟线在简介里标注为 A 股。两边按各自文档的周期传，不要混用。

## 问答

**问：周线的 trade_date 是周一还是周五？**

答：用返回里的 `trade_date`。文档没有单独规定周线日期落在周几，不要在本地改写成另一天。

**问：count=20 却只回来 12 根怎么办？**

答：按实际返回整理。不要用空值或更早的价格补成 20 根。

> 周期见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md) 与 [Python SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart)。示例日期不是行情。
