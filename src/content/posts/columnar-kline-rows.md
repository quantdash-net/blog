---
title: "不转 DataFrame 时把列式 K 线收成行"
description: "klines.get 在 to_dataframe=False 时返回列式字典。先核对各列长度一致，再按索引收成行列表，便于不用 pandas 的环境处理。"
date: "2026-12-16"
category: "接口教程"
tags: ["K线", "列式数据", "Python SDK"]
---

`klines.get` 默认不转 DataFrame 时，返回的是列式字典：每个字段对应等长数组。传输更紧凑，但使用前要先收成行。需要表格时可传 `to_dataframe=True`；入库前的结构检查见 [K 线入库前可以本地做的质量检查](/posts/kline-quality-checks/)。

## 先取列式结果

显式传入周期、条数和复权。这里不传 `to_dataframe`，得到列式字典。

~~~python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
columns = qd.klines.get(
    "600519.SH",
    period="1d",
    count=3,
    adjust="none",
)
~~~

常见字段包括 `timestamp`、`open`、`high`、`low`、`close`、`volume`、`amount`。先确认它是字典，并且每个字段都是序列。

## 核对长度再收成行

所有字段的长度必须一致。不一致时不要强行 zip，应先停下检查。长度一致后，按索引 `0 .. n-1` 收成行字典列表。

下面的列式数据是构造的，用来看转换，不是接口返回。

~~~python
def rows_from_columns(columns: dict) -> list[dict]:
    """把列式 K 线收成行。各列长度必须一致。"""
    if not columns:
        return []
    fields = list(columns.keys())
    lengths = [len(columns[field]) for field in fields]
    if len(set(lengths)) != 1:
        raise ValueError(f"列长度不一致: {dict(zip(fields, lengths))}")
    n = lengths[0]
    return [{field: columns[field][i] for field in fields} for i in range(n)]


sample_columns = {
    "timestamp": [1, 2, 3],
    "open": [10.0, 10.5, 10.2],
    "high": [10.8, 10.6, 10.4],
    "low": [9.9, 10.1, 10.0],
    "close": [10.5, 10.2, 10.3],
    "volume": [100, 120, 110],
    "amount": [1050.0, 1224.0, 1133.0],
}
for row in rows_from_columns(sample_columns):
    print(row)
~~~

收成行之后，再按 `timestamp` 排序或过滤。不要假设返回一定已按时间升序；需要顺序时本地排一次。

## 问答

问：为什么不直接 to_dataframe=True？

答：可以。若运行环境没有 pandas，或想先做长度检查再入库，就用列式结果本地收行。

问：trade_date 在列式结果里一定有吗？

答：列式紧凑结果以文档字段为准。`to_dataframe=True` 时 SDK 常会补上 `trade_date` / `trade_time`。本文示例只使用列式里常见的 OHLCV 与 `timestamp`。

> 返回格式见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。示例数字不是行情。
