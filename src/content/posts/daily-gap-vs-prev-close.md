---
title: "用日线开盘价相对前收看跳空"
description: "用当日开盘价除以前一日收盘价减 1，整理每个交易日的跳空幅度。第一根和缺前收的行留空，不把跳空叫成涨跌幅。"
date: "2026-12-16"
category: "量化实战"
tags: ["K线", "跳空", "Python SDK"]
---

跳空看的是今天开盘相对昨天收盘偏了多少。日线里有 `open` 和 `close`，前一日收盘要从上一根的 `close` 取。下面整理每个交易日的跳空幅度。快照里的今开和昨收见 [用快照的今开、最高、最低和最新价看当日位置](/posts/quote-snapshot-day-position/)；那篇用的是快照，不是日线序列。

## 取日线

显式传入周期、条数和复权。跳空看的是相邻两根的开盘与收盘关系，复权口径要固定；这里用 `adjust="none"`，对齐不复权价格。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.get(
    "600519.SH",
    period="1d",
    count=30,
    adjust="none",
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

`count` 是最多返回的根数，默认 100，最大 10000，这里显式传入。

## 跳空怎么算

跳空幅度 = 当日开盘价 ÷ 前一日收盘价 − 1。结果是小数，`0.01` 表示高开 1%。第一根没有前收，留空。前收为 0 或缺失时也留空。

不要把这个数叫成涨跌幅。涨跌幅通常看收盘相对前收；这里只看开盘相对前收。

下面四根是构造的，用来看计算和留空，不是接口返回。

~~~python
def gap_vs_prev_close(rows: list[dict]) -> list[dict]:
    """按时间升序，用 open / 前一根 close - 1 算跳空。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    out = []
    prev_close = None
    for row in ordered:
        open_px = row.get("open")
        gap = None
        if open_px is not None and prev_close:
            gap = round(open_px / prev_close - 1, 6)
        out.append(
            {
                "trade_date": row.get("trade_date"),
                "open": open_px,
                "prev_close": prev_close,
                "gap": gap,
            }
        )
        prev_close = row.get("close")
    return out


sample_rows = [
    {"timestamp": 1, "trade_date": "2026-12-11", "open": 1500.0, "close": 1510.0},
    {"timestamp": 2, "trade_date": "2026-12-12", "open": 1515.0, "close": 1520.0},
    {"timestamp": 3, "trade_date": "2026-12-15", "open": 1510.0, "close": 1505.0},
    {"timestamp": 4, "trade_date": "2026-12-16", "open": 1505.0, "close": 1512.0},
]
for row in gap_vs_prev_close(sample_rows):
    print(row)
~~~

构造示例里，第一行没有前收，`gap` 为空；第二行开盘 1515、前收 1510，跳空约为 `0.003311`。

## 高开后回落，两个数怎么读

假设昨收 100，今开 105，今收 98。开盘相对昨收高 5%，收盘相对昨收却跌了 2%。研究开盘缺口用前一个数，研究持有到收盘的变化用后一个数。即使当天最低价跌破昨收，开盘相对昨收的差也不会被改写。若要判断全天有没有留下价格缺口，还需要对比相邻两天的高低价区间。

## 问答

问：停牌后重新开盘，这样算对吗？

答：公式仍然用相邻两根返回的日线。若中间缺少交易日，前收是上一根有数据的收盘价，不是日历上的“昨天”。

问：能不能用快照的 open 和 prev_close？

答：可以看当天这一次开盘相对昨收，但那是快照的两个字段，不是日线序列上的逐日跳空。本文只处理日线。

> 日线参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例价格不是行情。
