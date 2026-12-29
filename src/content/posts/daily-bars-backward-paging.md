---
title: "日线超过单次上限时，用 end_time 向前分段取回并拼接"
description: "单次请求最多返回 10000 根 K 线。需要更长的日线时，用 end_time 和 count 逐段向前取，按 timestamp 去重后拼接成一段连续序列。"
date: "2026-12-15"
category: "量化实战"
tags: ["K线", "时间戳", "分页", "Python SDK"]
---

`count` 是单次请求最多返回的根数，最大 10000。需要的日线比一次能拿到的更多时，可以分几段请求，再拼成一段连续的序列。下面用 `end_time` 和 `count` 从近到远逐段向前取。只取截止某日的最近 N 根，见 [用 end_time 和 count 取截止某日的最近 N 根日线](/posts/end-time-last-n-daily/)。

## 从终点开始，逐段向前

每一段都显式传入 `count`，并带上这一段的 `end_time`。第一段的 `end_time` 是你要的结束时刻；要包含上海某个日历日，就用该日 23:59:59.999，按 `Asia/Shanghai` 换算成毫秒。

拿到一段之后，记下这一段里最早一根的 `timestamp`，下一段的 `end_time` 设为这个时间戳减 1 毫秒。`end_time` 是闭区间，减 1 毫秒可以避免下一段重复返回上一段的最早一根；即使重复，拼接时也会按 `timestamp` 去重。

遇到下面任一情况就停止：

- 这一段返回为空；
- 这一段的最早一根已经不晚于你设定的起点 `start_ms`。

~~~python
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from quantdash import QuantDash

qd = QuantDash(api_key=os.environ["QUANTDASH_API_KEY"])


def shanghai_ms(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0, ms: int = 0) -> int:
    dt = datetime(year, month, day, hour, minute, second, ms * 1000, tzinfo=ZoneInfo("Asia/Shanghai"))
    return int(dt.timestamp() * 1000)


def fetch_daily_backwards(
    symbol: str,
    end_ms: int,
    start_ms: int,
    page_size: int = 1000,
    adjust: str = "none",
    max_pages: int = 20,
) -> list[dict]:
    """用 end_time + count 逐段向前取日线，按 timestamp 去重，返回 start_ms 到 end_ms 之间按时间升序的行。"""
    if not 1 <= page_size <= 10000:
        raise ValueError("page_size 必须在 1 到 10000 之间")
    collected: dict[int, dict] = {}
    cursor = end_ms
    reached_start_or_empty = False
    for _ in range(max_pages):
        frame = qd.klines.get(
            symbol,
            period="1d",
            count=page_size,
            end_time=cursor,
            adjust=adjust,
            to_dataframe=True,
        )
        rows = frame.to_dict("records")
        if not rows:
            reached_start_or_empty = True
            break
        for row in rows:
            collected[row["timestamp"]] = row
        earliest = min(row["timestamp"] for row in rows)
        if earliest <= start_ms:
            reached_start_or_empty = True
            break
        cursor = earliest - 1
    if not reached_start_or_empty:
        earliest_got = min(collected) if collected else None
        raise RuntimeError(
            f"已请求 {max_pages} 次，仍未取到起点 start_ms={start_ms}，"
            f"已取到的最早时间戳为 {earliest_got}，结果不完整。"
            "请增大 max_pages 或 page_size 后重试。"
        )
    return sorted(
        (row for ts, row in collected.items() if start_ms <= ts <= end_ms),
        key=lambda row: row["timestamp"],
    )


start_ms = shanghai_ms(2016, 1, 1)
end_ms = shanghai_ms(2026, 6, 1, 23, 59, 59, 999)
bars = fetch_daily_backwards("600519.SH", end_ms, start_ms, page_size=1000, adjust="none")
print(len(bars))
~~~

`page_size` 由你决定，只要不超过 10000。每段取多少根，就决定了要请求几次；请求次数受你方案的调用频率限制，不要把分段写得过细。`max_pages` 给循环一个上限，避免异常情况下一直请求。达到 `max_pages` 仍没有遇到空返回、也没有取到起点时，函数会抛出 `RuntimeError`，说明结果不完整，不会把不完整的结果当成完整历史返回；这时可以增大 `max_pages` 或 `page_size` 后重试。

## 拼接时注意口径

- 每一段都用同一个 `adjust`。不传 `adjust` 时接口返回前复权，函数里显式写成 `none`，各段口径保持一致。
- 去重按 `timestamp`，不按 `trade_date`。
- 返回的行数少于 `page_size`，不一定表示已经到了最早的历史，所以上面的停止条件看最早一根的时间戳和是否返回为空，同时用 `max_pages` 兜底。
- 文档没有写日 K 的 `timestamp` 落在当天哪一分钟。最后按 `start_ms <= timestamp <= end_ms` 截取；接到数据后，看首尾的 `trade_date` 是否落在你要的区间里。如果起点当天的 `trade_date` 没有出现，而返回里有更早的行，可以把 `start_ms` 往前放宽一些再请求，然后按 `trade_date` 截取你要的区间。

## 问答

**问：为什么下一段的 end_time 要用最早一根的时间戳减 1 毫秒？**

答：`end_time` 包含端点。直接用最早一根的时间戳，下一段可能再次返回这一根。减 1 毫秒可以跳过它，拼接时的去重再做一次保险。

**问：每一段可以用不同的 adjust 吗？**

答：不要。不同复权口径的价格不能直接接在一起。整段序列固定一个 `adjust`。

> 参数见 [获取 K 线数据](https://docs.quantdash.net/zh-hans/api-reference/k%E7%BA%BF%E6%95%B0%E6%8D%AE/%E8%8E%B7%E5%8F%96k%E7%BA%BF%E6%95%B0%E6%8D%AE.md)。
