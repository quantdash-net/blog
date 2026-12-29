---
title: "用日线最高最低相对前收看当日振幅"
description: "用 (最高价 − 最低价) ÷ 前一日收盘价整理每个交易日的振幅。第一根留空。这是日线本地计算，不是快照里的 amplitude 字段。"
date: "2026-12-16"
category: "量化实战"
tags: ["K线", "振幅", "Python SDK"]
---

振幅看的是当天价格走了多宽。日线有 `high` 和 `low`，前收用上一根的 `close`。下面整理每个交易日的振幅。快照扩展字段里的振幅见产品文档中的 `ext.amplitude`；那是快照字段，不是日线序列上的逐日计算。ATR 见 [用日线高低收算 14 日 ATR](/posts/daily-atr-14/)；那篇先算 True Range 再平均，本文只看单日高低相对前收。

## 取日线

显式传入周期、条数和复权。振幅依赖相邻两根的高低与收盘，复权口径要固定；这里用 `adjust="none"`。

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

## 振幅怎么算

当日振幅 = (最高价 − 最低价) ÷ 前一日收盘价。结果是小数，`0.02` 表示振幅为 2%。第一根没有前收，留空。前收为 0 或缺失时也留空。

不要把这个数叫成涨跌幅，也不要和 ATR 混用：ATR 还要和前收跳空一起取 True Range，再做窗口平均。

下面三根是构造的，用来看计算和留空，不是接口返回。

~~~python
def daily_range_pct(rows: list[dict]) -> list[dict]:
    """按时间升序，用 (high - low) / 前一根 close 算振幅。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    out = []
    prev_close = None
    for row in ordered:
        high = row.get("high")
        low = row.get("low")
        range_pct = None
        if high is not None and low is not None and prev_close:
            range_pct = round((high - low) / prev_close, 6)
        out.append(
            {
                "trade_date": row.get("trade_date"),
                "high": high,
                "low": low,
                "prev_close": prev_close,
                "range_pct": range_pct,
            }
        )
        prev_close = row.get("close")
    return out


sample_rows = [
    {"timestamp": 1, "trade_date": "2026-12-11", "high": 1520.0, "low": 1490.0, "close": 1510.0},
    {"timestamp": 2, "trade_date": "2026-12-12", "high": 1530.0, "low": 1505.0, "close": 1525.0},
    {"timestamp": 3, "trade_date": "2026-12-15", "high": 1528.0, "low": 1510.0, "close": 1512.0},
]
for row in daily_range_pct(sample_rows):
    print(row)
~~~

构造示例里，第一行没有前收，`range_pct` 为空；第二行高低差 25、前收 1510，振幅约为 `0.016556`。

## 当天几乎没波动，为什么 ATR 仍然可能很高

假设前收 100，当天最高 111、最低 109。日内高低差只有 2，振幅为 2%。若把隔夜跳升计入，真实波幅取 2、11、9 中的最大值，得到 11。前者回答日内区间有多宽，后者还考虑前收与当天区间的距离。ATR 再对多根真实波幅做平均。

## 问答

问：为什么不用当日收盘做分母？

答：也可以定义成相对当日收盘或相对开盘。本文固定用前一日收盘，和常见“相对昨收”的振幅口径一致。换分母时结果会变，文件名里要写清楚。

问：这和快照里的 amplitude 是一回事吗？

答：不是同一条数据路径。快照扩展字段是接口直接给的当日振幅；本文用日线高低和前收在本地逐日计算。

> 日线参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例价格不是行情。
