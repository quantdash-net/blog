---
title: 用流通股本和总股本整理一张股本表
description: 从标的元数据的 ext 里读取流通股本和总股本。字段缺失时留空，不用 0 代替，也不把它当成换手率。
date: 2026-11-29
category: 接口教程
tags: [元数据, 股本, Python SDK]
---
研究里有时要一份股本，而不是再取一根 K 线。标的元数据的 `ext.float_shares` 是流通股本，`ext.total_shares` 是总股本。这两个字段随市场和品种变化，可能没有。上市日和最小变动价位是另外两个字段，这里不用它们过滤或改价。

## 一次取多只

`instruments.get` 传入列表时返回列表。每条必有 `symbol`、`code`、`name`、`exchange`、`region`、`type`。`ext` 可以没有。代码很多时用 `instruments.batch`，SDK 0.1.0 默认每 200 只一组。

```python
import os
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])
requested = ["600519.SH", "000001.SZ", "510300.SH"]
records = qd.instruments.get(requested)
```

返回的列表可能比请求短。短出来的代码先记下来，不要合成一条股本为 0 的记录。

## 两个数都在才算比例

下面三条是构造的，用来看缺字段，不是接口返回。文档没有把股本单位写成股或手，表里照原样保存，不乘未说明的系数。

```python
def share_row(record: dict) -> dict:
    """整理一只标的的股本。缺字段或总股本为 0 时，比例留空。"""
    ext = record.get("ext") or {}
    float_shares = ext.get("float_shares")
    total_shares = ext.get("total_shares")
    ratio = None
    if (
        isinstance(float_shares, (int, float))
        and isinstance(total_shares, (int, float))
        and total_shares > 0
    ):
        ratio = round(float_shares / total_shares, 4)
    return {
        "symbol": record["symbol"],
        "name": record.get("name"),
        "float_shares": float_shares,
        "total_shares": total_shares,
        "float_to_total": ratio,
    }


def share_table(records: list[dict], requested: list[str]) -> dict:
    found = {row["symbol"] for row in records}
    rows = [share_row(row) for row in records]
    missing = [symbol for symbol in requested if symbol not in found]
    return {"missing": missing, "rows": rows}


sample = [
    {"symbol": "A", "ext": {"float_shares": 75, "total_shares": 100}},
    {"symbol": "B", "ext": {"float_shares": 0, "total_shares": 0}},
    {"symbol": "C"},
]
table = share_table(sample, ["A", "B", "C", "D"])
assert [r["float_to_total"] for r in table["rows"]] == [0.75, None, None]
assert table["missing"] == ["D"]
```

流通股本除以总股本，只在两个数都存在、并且总股本大于 0 时计算。缺任何一个，比例留空。这个比例不是快照里的 `ext.turnover_rate`。换手率是另一列，已经是小数。

## 问答

**问：没有 float_shares 时能不能当成全流通？**

答：不能。字段缺失就留空。不要把空写成 0，也不要写成和总股本相等。

**问：这个比例是换手率吗？**

答：不是。它只是元数据里两个股本数字的比。换手率在快照的 `ext.turnover_rate`。

> 字段见 [获取标的元数据](https://docs.quantdash.net/zh-hans/api-reference/基础信息/获取标的元数据.md)。示例股本不是行情。
