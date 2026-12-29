---
title: "用日线收盘价算对数收益率"
description: "用相邻两根前复权收盘价计算 log(今日收盘 ÷ 昨日收盘)。第一根留空；与简单收益率区分开，也不做多标的对齐。"
date: "2026-12-16"
category: "量化实战"
tags: ["K线", "收益率", "Python SDK"]
---

对数收益率便于把多日收益相加近似成区间收益。接口不直接返回收益率，需要用日线收盘价在本地计算。两只标的对齐后的简单收益率见 [按交易日对齐两只标的的日收益率](/posts/two-symbol-aligned-returns/)；本文只处理单只标的的对数收益率。

## 取前复权日线

收益率看连续价格，这里用 `adjust="forward"`。`count` 显式传入。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frame = qd.klines.get(
    "600519.SH",
    period="1d",
    count=30,
    adjust="forward",
    to_dataframe=True,
)
rows = frame.to_dict("records")
~~~

## 对数收益率怎么算

对数收益率 = `log(当日收盘 ÷ 前一日收盘)`。没有前收、前收或当日收盘不大于 0 时留空。若某行缺收盘价，下一行也留空，避免把跨两期的收益写成单期收益。若接口直接缺一整行，还须先用交易日历识别间隔。结果是自然对数，不是百分比。

简单收益率是 `当日 ÷ 前收 − 1`。两者都不是接口字段；选用哪一种要在文件名和注释里写清。

下面三根是构造的，用来看计算，不是接口返回。

~~~python
import math


def log_returns(rows: list[dict]) -> list[dict]:
    """按时间升序计算对数收益率。"""
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    out = []
    prev_close = None
    for row in ordered:
        close = row.get("close")
        log_ret = None
        if (
            close is not None
            and prev_close
            and prev_close > 0
            and close > 0
        ):
            log_ret = round(math.log(close / prev_close), 8)
        out.append(
            {
                "trade_date": row.get("trade_date"),
                "close": close,
                "log_return": log_ret,
            }
        )
        prev_close = close
    return out


sample_rows = [
    {"timestamp": 1, "trade_date": "2026-12-11", "close": 100.0},
    {"timestamp": 2, "trade_date": "2026-12-14", "close": 110.0},
    {"timestamp": 3, "trade_date": "2026-12-15", "close": 99.0},
]
gap = [{"timestamp": i, "close": c} for i, c in enumerate([100, None, 110])]
assert log_returns(gap)[2]["log_return"] is None
for row in log_returns(sample_rows):
    print(row)
~~~

构造示例里，第一行没有前收；第二行约为 `0.09531018`；第三行约为 `-0.10536052`。

## 问答

问：多日对数收益率怎么合成？

答：可以把连续若干日的 `log_return` 相加，再 `exp` 还原成价格倍率。本文只计算单日对数收益，不给出组合或回测结论。

问：为什么一定要前复权？

答：不复权序列会把除权跳变算进收益。本文固定 `forward`；若改用 `none`，文件名和口径说明要一起改。

> 日线参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例收盘价不是行情，结果也不构成投资建议。
