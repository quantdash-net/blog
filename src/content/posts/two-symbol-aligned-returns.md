---
title: "按交易日对齐两只标的的日收益率"
description: "用 klines.batch 取两只标的的日线，按 trade_date 外连接对齐收盘价，再各自算日收益率。缺日期留空，不补价格。"
date: "2026-12-16"
category: "量化实战"
tags: ["K线", "收益率", "批量接口", "Python SDK"]
---

要对齐两只标的每天的涨跌，先把收盘价按交易日对齐，再各自算收益率。多只收盘价宽表见 [把一批日线收成按交易日对齐的收盘价表](/posts/batch-daily-close-panel/)；本文只处理两只，并继续算日收益率。

## 一次取两只日线

`klines.batch` 一次取回字典，键是代码，值是该标的的 K 线。周期、条数和复权都显式传入。收益率看连续价格，这里用 `adjust="forward"`。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
frames = qd.klines.batch(
    symbols=["600519.SH", "000001.SZ"],
    period="1d",
    count=30,
    adjust="forward",
    to_dataframe=True,
)
~~~

SDK 0.1.0 在 `to_dataframe=True` 时，批量结果仍可能是“代码 → DataFrame”的字典。下面先把两只 DataFrame 转成行列表，再交给对齐函数。

~~~python
rows_a = frames["600519.SH"].to_dict("records")
rows_b = frames["000001.SZ"].to_dict("records")
~~~

## 对齐后再算收益

对每只标的取出 `trade_date` 与 `close`，按 `trade_date` 做外连接。某一侧缺行时，该侧收盘价留空，不补价格。日收益率 = 当日收盘 ÷ 前一日收盘 − 1；没有前收或前收为 0 时留空。

下面两组共五条记录是构造的：第一组三条，第二组两条。用来看对齐和留空，不是接口返回。

~~~python
def aligned_returns(
    rows_a: list[dict],
    rows_b: list[dict],
    symbol_a: str,
    symbol_b: str,
) -> list[dict]:
    """按 trade_date 对齐两只收盘价，并计算各自日收益率。"""
    map_a = {row["trade_date"]: row.get("close") for row in rows_a if row.get("trade_date") is not None}
    map_b = {row["trade_date"]: row.get("close") for row in rows_b if row.get("trade_date") is not None}
    dates = sorted(set(map_a) | set(map_b))
    out = []
    prev_a = prev_b = None
    for d in dates:
        close_a = map_a.get(d)
        close_b = map_b.get(d)
        ret_a = ret_b = None
        if close_a is not None and prev_a:
            ret_a = round(close_a / prev_a - 1, 6)
        if close_b is not None and prev_b:
            ret_b = round(close_b / prev_b - 1, 6)
        out.append(
            {
                "trade_date": d,
                f"close_{symbol_a}": close_a,
                f"close_{symbol_b}": close_b,
                f"ret_{symbol_a}": ret_a,
                f"ret_{symbol_b}": ret_b,
            }
        )
        if close_a is not None:
            prev_a = close_a
        if close_b is not None:
            prev_b = close_b
    return out


sample_a = [
    {"trade_date": "2026-12-14", "close": 1539.8},
    {"trade_date": "2026-12-15", "close": 1525.0},
    {"trade_date": "2026-12-16", "close": 1514.02},
]
sample_b = [
    {"trade_date": "2026-12-14", "close": 11.96},
    {"trade_date": "2026-12-16", "close": 11.85},
]
for row in aligned_returns(sample_a, sample_b, "600519.SH", "000001.SZ"):
    print(row)
~~~

构造示例里，`2026-12-15` 只有第一只有收盘价，第二只留空；第二只在 `2026-12-16` 的收益率相对它自己上一根有效收盘 `11.96` 计算。

接到批量结果后，这样串起来：

~~~python
table = aligned_returns(rows_a, rows_b, "600519.SH", "000001.SZ")
~~~

## 问答

问：两只标的停牌日不一样怎么办？

答：外连接会留下只有一侧有价格的日期。缺的一侧留空，不要用另一侧的价格去填。

问：收益率是百分比吗？

答：本文结果是小数。`-0.01` 表示下跌 1%。展示成百分比时再乘 100。

> 批量日线见 [批量获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E6%89%B9%E9%87%8F%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例收盘价不是行情。
