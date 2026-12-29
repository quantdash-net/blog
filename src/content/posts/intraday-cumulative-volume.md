---
title: "用当日分时累加成交量"
description: "取当日 1 分钟分时片段，按时间升序把 volume 累加成 cum_volume。缺成交量的行不累加；不要把片段累计量说成全天总量。"
date: "2026-12-16"
category: "量化实战"
tags: ["分时", "成交量", "Python SDK"]
---

看盘中成交是否在加快，常用分时成交量的累计值。下面用 `klines.intraday` 取当日 1 分钟片段，再按时间累加 `volume`。分时 VWAP 见 [用当日分时算一段 VWAP](/posts/intraday-vwap/)；那段还要价量加权。开高低收片段见 [把拿到的当日分时收成一段区间](/posts/intraday-session-range/)。本文只做成交量累计。

## 取当日 1 分钟分时

显式传入 `period="1m"` 和 `count`。返回属于当天的片段，不是已经走完的全天，也不是跨日历史分钟线。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.intraday(
    "600519.SH",
    period="1m",
    count=20,
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

`count=20` 只表示最多 20 根。开盘不久时实际可能更短；临近收盘再取，末尾会更新。

## 按时间累加

先按 `timestamp` 升序。遇到 `volume` 为数字就累加；为 `None` 时该行的累计值留空，且不把 `None` 当成 0。`volume` 为 0 时累计值保持不变，这是有效成交为 0，不是缺失。

下面三根是构造的，用来看累加，不是接口返回。

~~~python
def cumulative_volume(rows: list[dict]) -> list[dict]:
    """按时间升序累加 volume。缺失不累加。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    total = 0
    out = []
    for row in ordered:
        vol = row.get("volume")
        if vol is None:
            cum = None
        else:
            total += vol
            cum = total
        out.append(
            {
                "trade_time": row.get("trade_time"),
                "volume": vol,
                "cum_volume": cum,
            }
        )
    return out


sample_rows = [
    {"timestamp": 1, "trade_time": "2026-12-16 14:58:00", "volume": 10},
    {"timestamp": 2, "trade_time": "2026-12-16 14:59:00", "volume": 25},
    {"timestamp": 3, "trade_time": "2026-12-16 15:00:00", "volume": 5},
]
for row in cumulative_volume(sample_rows):
    print(row)
~~~

构造示例的累计依次是 10、35、40。不要把片段最后一根的 `cum_volume` 说成全天成交量；它只覆盖这次返回的片段。

## 问答

问：能不能改成 5 分钟分时再累加？

答：可以，把 `period` 改成 `5m`。周期变粗后，每一跳的 `volume` 是该 5 分钟内的成交，累计含义随之变化。

问：中间有 volume 为 0 的分钟怎么办？

答：按 0 累加，累计值不变。只有字段缺失时才留空，不要把 0 和缺失混成同一种处理。

> 参数见 [获取日内分时数据](https://docs.quantdash.net/zh-hans/api-reference/%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6/%E8%8E%B7%E5%8F%96%E6%97%A5%E5%86%85%E5%88%86%E6%97%B6%E6%95%B0%E6%8D%AE.md)。示例成交量不是行情。
