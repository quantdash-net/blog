---
title: "用除权因子列出一段区间里的除权日"
description: "调用 klines.ex_factors，按毫秒时间戳的闭区间留下除权记录。不把因子乘到价格上。"
date: "2026-11-29"
category: "接口教程"
tags: ["除权因子", "K线", "Python SDK"]
---

前复权价格会在新的除权之后变化。要知道这段样本里有哪些除权日，用 `klines.ex_factors`。复权后的 K 线仍然向 `klines.get` 或 `klines.batch` 要，并写上 `adjust`。因子接口返回的是除权日时间戳和 `ex_factor`。文档说明它可以用来计算复权价格，没有给出和开高低收相乘的算式，所以这里只用它列出除权日。

## 区间是闭区间

`symbols` 是代码列表。`start_time` 和 `end_time` 是毫秒，两端都包含。选端点时按代码后缀对应的市场时区对齐交易日，不要用 UTC 零点代替日历日的起止。不传时间就返回这次拿到的全部记录。SDK 0.1.0 默认每 100 只一组。`to_dataframe=True` 时得到长表，列是 `symbol`、`timestamp`、`ex_factor`、`trade_date`。`trade_date` 由代码后缀对应的市场时区从毫秒换出。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
symbols = ["600519.SH", "000001.SZ"]
# 上海时区 2026-01-01 00:00:00 至 2026-11-01 23:59:59.999 的闭区间端点，是示例区间，不是某次返回。
factors = qd.klines.ex_factors(
    symbols,
    start_time=1767196800000,
    end_time=1793548799999,
)
~~~

返回值是字典。键是代码，值是 `{timestamp, ex_factor}` 的列表。某个代码不在字典里，和列表为空不是同一件事：空列表表示这次没有除权记录，缺键表示这次没有这只标的的结果。

## 用时间戳筛选

下面四条是构造的，用来看闭区间，不是某次除权因子返回。

~~~python
def ex_dates(
    factors_by_symbol: dict[str, list[dict]],
    symbol: str,
    start_ms: int | None = None,
    end_ms: int | None = None,
) -> list[dict] | None:
    """留下 timestamp 落在闭区间里的除权记录。缺这只代码时返回 None。"""
    if symbol not in factors_by_symbol:
        return None
    kept = []
    for item in factors_by_symbol[symbol]:
        ts = item["timestamp"]
        if start_ms is not None and ts < start_ms:
            continue
        if end_ms is not None and ts > end_ms:
            continue
        kept.append({"timestamp": ts, "ex_factor": item["ex_factor"]})
    kept.sort(key=lambda item: item["timestamp"])
    return kept


sample = {"A": [{"timestamp": t, "ex_factor": 1.01} for t in (400, 100, 300, 200)]}
assert [r["timestamp"] for r in ex_dates(sample, "A", 200, 300)] == [200, 300]
assert ex_dates(sample, "A", 201, 299) == []
assert ex_dates(sample, "B") is None
~~~

起点和终点上的记录会留下。区间外的丢掉。筛完仍是空列表时，表示这个区间里没有除权日，不要把它写成缺数据。

## 问答

**问：拿到 ex_factor 之后要不要乘到收盘价上？**

答：不要在本地乘。复权价格用 K 线的 `adjust` 参数获取。这里的因子只标出除权日。

**问：某只代码没有出现在字典里，是不是代表没有除权？**

答：不是。没有键，就先把它记成这次没有返回。键在、列表为空，才是这次没有除权记录。

> 字段见 [获取除权因子](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96%E9%99%A4%E6%9D%83%E5%9B%A0%E5%AD%90.md)。示例时间戳不是行情。
