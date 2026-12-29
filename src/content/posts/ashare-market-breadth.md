---
title: "盘前查到的涨跌家数，算哪一天的？"
description: "从 A 股全市场快照统计涨、跌、平，按行情时间选交易日，剔除重复记录和无效价格，再核对上涨占比的分母。"
date: "2026-12-30"
category: "量化实战"
tags: ["实时行情", "市场广度", "数据质量", "Python SDK"]
---

12 月 30 日凌晨跑复盘脚本，拿到 5,585 条 A 股快照。要是给报表填上电脑的当天日期，标题就会写成“12 月 30 日上涨 3,472 家”。可这一批快照的时间戳全部落在 **12 月 29 日**。

这类错误很难靠检查总数发现。上涨、下跌、平盘三项加起来完全正确，错的是整张表的日期。

## 先定统计范围，再算上涨占比

这里用 QuantDash 的 `CN_Stock` 标的池，每个代码最多算一次。按上海时间筛选目标日，同一天有重复记录时保留时间戳最大的一条。时间戳相同则保留输入中靠后的一条。若同一时刻的两条价格互相矛盾，正式报表应先排查数据来源。

用 `last_price` 和 `prev_close` 直接比较。两者都必须是有限正数。只要价格有效，平盘就进入分母，成交量为零也不单独剔除。这个口径回答的是“有可比报价的标的中，有多少上涨”。若要统计有成交的股票，需要另设成交量条件，并重新计算分母。

以下代码使用 Python 3.11 和 QuantDash SDK 0.1.0。前两段只用标准库，按顺序运行即可。

~~~python
from math import isfinite
from datetime import datetime
from zoneinfo import ZoneInfo

SH = ZoneInfo("Asia/Shanghai")


def breadth(rows, day):
    latest = {}
    skipped = 0
    for row in rows:
        code, ts = row.get("symbol"), row.get("timestamp")
        if not code or not isinstance(ts, int) or ts <= 0:
            skipped += 1
            continue
        if datetime.fromtimestamp(ts / 1000, SH).date() != day:
            skipped += 1
            continue
        if code not in latest or ts >= latest[code]["timestamp"]:
            latest[code] = row

    counts = dict(up=0, down=0, flat=0, invalid=0)
    for row in latest.values():
        last, prev = row.get("last_price"), row.get("prev_close")
        if not all(isinstance(x, (int, float)) and isfinite(x) and x > 0
                   for x in (last, prev)):
            counts["invalid"] += 1
            continue
        side = "up" if last > prev else "down" if last < prev else "flat"
        counts[side] += 1

    valid = counts["up"] + counts["down"] + counts["flat"]
    return {
        **counts, "valid": valid, "skipped_rows": skipped,
        "duplicates": len(rows) - skipped - len(latest),
        "up_pct": round(100 * counts["up"] / valid, 2) if valid else None,
        "latest_ms": max((r["timestamp"] for r in latest.values()), default=None),
    }
~~~

## 为什么七条输入只能算三家

下面是构造的七条记录。A 从下跌变成上涨，D 的昨收为零，E 只有前一天的数据，还有一条记录缺少代码。

~~~python
t = int(datetime(2026, 12, 29, 10, tzinfo=SH).timestamp() * 1000)
sample = [
    dict(symbol="A", timestamp=t, last_price=9, prev_close=10),
    dict(symbol="A", timestamp=t + 1000, last_price=11, prev_close=10),
    dict(symbol="B", timestamp=t, last_price=8, prev_close=10),
    dict(symbol="C", timestamp=t, last_price=10, prev_close=10),
    dict(symbol="D", timestamp=t, last_price=10, prev_close=0),
    dict(symbol="E", timestamp=t - 86400000, last_price=9, prev_close=10),
    dict(timestamp=t, last_price=10, prev_close=10),
]
day = datetime.fromtimestamp(t / 1000, SH).date()
r = breadth(sample, day)
assert (r["up"], r["down"], r["flat"]) == (1, 1, 1)
assert (r["skipped_rows"], r["duplicates"], r["invalid"]) == (2, 1, 1)
assert r["up_pct"] == 33.33
assert breadth([], day)["up_pct"] is None
~~~

如果把平盘删掉，上涨占比就从 33.33% 变成了 50%。这两个数分别使用了三家和两家作为分母。保存报表时应把涨、跌、平三项一起存下，方便以后复算。

## 用一次快照生成报表

先按 [Python SDK 快速开始](https://docs.quantdash.net/zh-Hans/sdk/python-quickstart) 设置环境变量 `QUANTDASH_API_KEY`。这一步需要 A 股按池快照权限。可先在[量研台检查权限与额度](https://quantdash-marketlab.pages.dev/?tool=access&utm_source=blog&utm_content=ashare-market-breadth)，按池请求的参数见[实时行情文档](https://docs.quantdash.net/zh-hans/api-reference/实时行情/获取实时行情.md)。

~~~python
from quantdash import QuantDash

with QuantDash() as qd:
    rows = qd.quotes.get(universes=["CN_Stock"])

stamps = [r["timestamp"] for r in rows if isinstance(r.get("timestamp"), int)
          and r["timestamp"] > 0]
if not stamps:
    raise ValueError("快照中没有可用的时间戳")
latest_time = datetime.fromtimestamp(max(stamps) / 1000, SH)
day = latest_time.date()
report = breadth(rows, day)
print("行情日期", day, "最晚时间", latest_time.time())
print("原始行数", len(rows), report)
~~~

2026 年 12 月 30 日盘前实测，返回记录中最晚的行情时间为上海时间 12 月 29 日 15:30:01。下表只概括这一次快照。再次调用时，接口会返回那时的最新数据。

| 行情日期 | 上涨 | 下跌 | 平盘 | 有效家数 | 上涨占比 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2026-12-29 | 3,472 | 1,954 | 159 | 5,585 | 62.17% |

这次过滤行数、重复行数、价格无效家数都是零。平时可以用下面的等式对账。

**原始行数 = 被过滤行数 + 重复行数 + 价格无效家数 + 上涨家数 + 下跌家数 + 平盘家数**

## 开盘后只更新了少数股票怎么办

假如只有一只股票切换到新日期，上面的自动选日也会选中新日期，其他代码会进入 `skipped_rows`。此时即使上涨占比为 100%，有效家数也可能只有一。看板上应同时展示行情日期、有效家数和被过滤行数。覆盖不足时，先标明“数据尚未齐全”。

做指定日期的收盘复盘，应把目标交易日传给 `breadth`，并在收盘后保存当时的快照。仅仅修改 `day` 只能过滤已经取到的记录，无法让最新快照接口回到历史上的某一天。
