---
title: "用日线收盘价算区间最大回撤"
description: "用前复权日线收盘价，沿时间记录到当前为止的最高收盘，算出每日相对前高的回撤，再取其中最深的一次作为这段区间的最大回撤。"
date: "2026-12-16"
category: "量化实战"
tags: ["K线", "回撤", "Python SDK"]
---

最大回撤描述一段行情里从前期高点往下走得最深的一次。接口不直接返回回撤，需要用日线收盘价在本地计算。每日涨跌见 [用日线收盘价算对数收益率](/posts/daily-log-returns/)；本文看的是相对此前最高收盘价的累计下跌幅度。

## 取前复权日线

回撤比较的是同一段价格的前后高低，这里用 `adjust="forward"`，并显式传入 `count`。取回后先转成行列表，再按 `timestamp` 升序处理。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.get(
    "600519.SH",
    period="1d",
    count=250,
    adjust="forward",
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

## 每日回撤和最大回撤

按时间升序遍历收盘价：

- `peak_close` 是从第一根到当前这一根为止出现过的最高收盘价。
- 每日回撤 = 当日收盘 ÷ `peak_close` − 1。当日收盘就是新高时，回撤为 0。
- 区间最大回撤是所有每日回撤里最小的那个，结果小于或等于 0。

收盘价缺失或不大于 0 的行，每日回撤留空，也不更新 `peak_close`。

下面五根是构造的，用来看前高和回撤怎么变化，不是接口返回。

~~~python
def drawdowns(rows: list[dict]) -> list[dict]:
    """按时间升序计算每日相对此前最高收盘价的回撤。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    peak_close = None
    peak_date = None
    out = []
    for row in ordered:
        close = row.get("close")
        drawdown = None
        if close is not None and close > 0:
            if peak_close is None or close > peak_close:
                peak_close = close
                peak_date = row.get("trade_date")
            drawdown = round(close / peak_close - 1, 6)
        out.append(
            {
                "trade_date": row.get("trade_date"),
                "close": close,
                "peak_close": peak_close,
                "peak_date": peak_date,
                "drawdown": drawdown,
            }
        )
    return out


def max_drawdown(series: list[dict]) -> dict | None:
    """取每日回撤中最深的一次，并给出对应的前高日期和谷底日期。"""
    valid = [item for item in series if item["drawdown"] is not None]
    if not valid:
        return None
    worst = min(valid, key=lambda item: item["drawdown"])
    return {
        "max_drawdown": worst["drawdown"],
        "peak_date": worst["peak_date"],
        "trough_date": worst["trade_date"],
    }


sample_rows = [
    {"timestamp": 1, "trade_date": "2026-12-08", "close": 100.0},
    {"timestamp": 2, "trade_date": "2026-12-09", "close": 110.0},
    {"timestamp": 3, "trade_date": "2026-12-10", "close": 99.0},
    {"timestamp": 4, "trade_date": "2026-12-11", "close": 105.0},
    {"timestamp": 5, "trade_date": "2026-12-14", "close": 88.0},
]
sample_series = drawdowns(sample_rows)
for item in sample_series:
    print(item)
print(max_drawdown(sample_series))
~~~

构造示例里，`2026-12-09` 收盘 110 是前高。之后每日回撤依次约为 `-0.1`、`-0.045455`、`-0.2`。最大回撤是 `-0.2`，前高日期为 `2026-12-09`，谷底日期为 `2026-12-14`。

接到真实日线后：

~~~python
series = drawdowns(rows)
print(max_drawdown(series))
~~~

## 问答

问：最大回撤会随 count 改变吗？

答：会。前高只在这次取回的日线里寻找。`count` 不同，区间起点不同，前高和最大回撤都可能不同。比较结果时写明用了多少根日线。

问：能不能用不复权收盘价算？

答：不建议。不复权价格在除权日会出现跳变，可能被算成一次下跌。本文固定 `adjust="forward"`；换口径时，说明文字也要一起改。

> 日线参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例收盘价不是行情，结果也不构成投资建议。
