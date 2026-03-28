# Prediction Market Data Crawling — Field Notes

> 目标读者：新接手这个项目的 AI agent 或开发者。读完此文档即可理解数据来源、爬取逻辑、已踩的坑、和当前数据状态。

---

## 一、整体架构

```
外部 API
  ├── Kalshi   → src/kalshi_backfill.py   → tracked_markets + price_history (provider='kalshi')
  └── Polymarket → src/polymarket_backfill.py → tracked_markets + price_history (provider='polymarket')

分类器
  └── src/classify_markets.py → 填充 tracked_markets.primary_topic

数据库
  └── data/markets.db (SQLite WAL 模式, ~3.5 GB)
       ├── tracked_markets     — 所有合约元数据 (~1,025,649 行)
       ├── price_history       — 历史价格 K 线 (~10,737,359 行, WITHOUT ROWID)
       ├── market_snapshots    — 实时快照 (scheduler 每 60 秒写入)
       └── kalshi_trades       — Kalshi tick 级交易 (需 API key, 目前未使用)
```

**当前数据规模（2026-03-26）：**

| 指标 | 数值 |
|------|------|
| tracked_markets 总数 | 1,025,649 |
| Kalshi 合约数 | 445,538 |
| Polymarket 合约数 | 580,111 |
| price_history 总行数 | 10,737,359 |
| Kalshi price_history | 2,935,900 (104,775 个合约有数据) |
| Polymarket price_history | 7,801,551 (183,869 个合约有数据) |
| 价格历史时间范围 | 2022-11-18 至今 |
| 数据库文件大小 | ~3.5 GB |

---

## 二、Kalshi 数据爬取

### 2.1 API 端点

```
Base URL: https://api.elections.kalshi.com/trade-api/v2
```

> ⚠️ **重要**：代码里曾经有一个错误的 base URL（`trading-api.kalshi.com`）。正确的是 `api.elections.kalshi.com`。两个都能访问，但选错了会在某些 series 下拿不到 K 线数据。

| 用途 | 端点 | 需要 API Key |
|------|------|-------------|
| 批量拉取所有合约 | `GET /markets?limit=1000&status=open\|closed&cursor=...` | 否 |
| 单合约 K 线 | `GET /series/{event_ticker}/markets/{ticker}/candlesticks` | 否 |
| 逐笔交易 | `GET /markets/{ticker}/trades` | **是** |

### 2.2 K 线接口参数

```python
params = {
    "period_interval": 1440,        # 日线，单位分钟
    "start_ts": 1577836800,         # 2020-01-01 UTC (固定，确保拿到全量历史)
    "end_ts": int(time.time()),     # 当前时间
}
```

响应字段：
- `candlesticks[].end_period_ts` — Unix 时间戳
- `candlesticks[].price.close_dollars` — 收盘价（字符串，0~1 之间的小数）
- `candlesticks[].price.mean_dollars` — 均价（fallback）
- `candlesticks[].price.previous_dollars` — 前值（最后 fallback）
- `candlesticks[].volume_fp` — 当日成交量（字符串）

> ⚠️ 价格字段是字符串，不是 float，必须手动 `float()`。

### 2.3 合约结构：event_ticker vs ticker

Kalshi 的合约是两级结构：
- **Series**：如 `KXBTCD`（系列）
- **Event**：如 `KXBTCD-26MAR2517`（某一天的事件）
- **Market/Ticker**：如 `KXBTCD-26MAR2517-T70899.99`（具体价格档位的合约）

K 线接口 URL 需要 **event_ticker**，不是 series ticker。`tracked_markets.event_ticker` 列存的就是这个。拉取 K 线时要用 `(ticker, event_ticker)` pair，不能只用 ticker。

```python
# 正确姿势
GET /series/KXBTCD-26MAR2517/markets/KXBTCD-26MAR2517-T70899.99/candlesticks
#           ^^^^^^^^^^^^^^^^^ event_ticker       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ticker
```

### 2.4 速率限制

- 未认证请求：`_DELAY = 0.35` 秒/请求（保守值）
- 遇到 429：指数退避 [1, 3, 8] 秒
- 37 万个合约约需 **35 小时**跑完一遍完整 backfill

### 2.5 运行命令

```bash
# 完整 backfill（Phase 1 scan + Phase 2 K 线）
python -m src.kalshi_backfill

# 只拉 K 线（已有合约列表，跳过 scan）
python -m src.kalshi_backfill --no-scan

# 测试（只处理前 100 个合约）
python -m src.kalshi_backfill --no-scan --max-tickers 100 --dry-run
```

### 2.6 分类方式

Kalshi 使用双重分类策略（在 `src/classify_markets.py` 的 `classify_kalshi_markets()`）：

1. **Series prefix 规则表**（优先）：`_KALSHI_SERIES_RULES` dict，200+ 条映射，如 `"KXNBA" → "Sports-NBA"`
2. **Question 关键词 fallback**：用同一套 `_classify_question()` 扫描问题文本

**当前未分类（26,758 个）：** 几乎全是加密货币价格 ladder 合约（`KXBTCD`、`KXBTC`、`KXETH`、`KXDOGE`），如 `Bitcoin price on Mar 25, 2026?` — 这类合约的问题文本里没有 "bitcoin" 等关键词，series 前缀规则也没覆盖到所有细分系列。修复方法：在 `_KALSHI_SERIES_RULES` 里补充这些系列前缀，如 `"KXBTCD" → "Crypto"`。

---

## 三、Polymarket 数据爬取

### 3.1 API 端点

Polymarket 有两套 API，用途不同：

| API | Base URL | 用途 |
|-----|----------|------|
| Gamma API | `https://gamma-api.polymarket.com` | 拉取所有合约元数据（scan） |
| CLOB API | `https://clob.polymarket.com` | 拉取价格历史 |

两套 API 都不需要 API key。

### 3.2 Gamma API：合约 scan

```python
GET https://gamma-api.polymarket.com/markets
    ?limit=500&offset=0&order=volumeNum&ascending=false
```

- 返回 JSON 数组，每页 500 条
- 按 volume 降序分页，共约 680k 个合约
- 终止条件：返回空数组，或返回数量 < PAGE_SIZE

**关键字段映射：**

| Gamma 字段 | 本地字段 | 说明 |
|-----------|---------|------|
| `id` | `market_id` | 唯一 ID |
| `question` | `question` | 问题文本 |
| `clobTokenIds` | `clob_token_id` | JSON 数组字符串，取第一个元素 |
| `conditionId` | `event_ticker` | 用作 event_ticker（同时也作为合约 URL slug） |
| `outcomePrices` | `yes_price`, `no_price` | JSON 字符串，如 `["0.82","0.18"]` |
| `volumeNum` | `volume` | 数值型；`volume` 字段可能是字符串，用 `volumeNum` 更可靠 |
| `active`, `closed` | `status` | `active=True and closed=False` → `"active"` |

> ⚠️ `outcomePrices` 是 JSON 字符串套在 JSON 里，需要两次解析：`json.loads(raw.get("outcomePrices"))`

### 3.3 CLOB API：价格历史

每个合约需要用 `clob_token_id`（即 YES outcome 的 ERC-1155 token ID）查询：

```python
# 方式 1：全量历史，日线级别
GET https://clob.polymarket.com/prices-history
    ?market={clob_token_id}&interval=max&fidelity=1440

# 方式 2：最近 1 个月，小时级别
GET https://clob.polymarket.com/prices-history
    ?market={clob_token_id}&interval=1m&fidelity=60
```

**双重拉取策略（dual-fetch）：** 两个请求都发，以小时数据为主（填近期细节），日线数据补充老历史，按时间戳去重合并。

响应格式：
```json
{"history": [{"t": 1700000000, "p": 0.82}, ...]}
```
- `t`：Unix 时间戳（秒）
- `p`：YES 价格，0~1 的 float

### 3.4 速率限制

- Gamma scan：`_DELAY = 0.25` 秒/页，每页 500 条
- CLOB history：`_CLOB_DELAY = 0.15` 秒/请求，每个合约发 2 次请求 → 0.3 秒/合约
- 147k 个合约（volume > 1k）约需 **16 小时**

### 3.5 运行命令

```bash
# 完整 backfill（scan + K 线）
python -m src.polymarket_backfill

# 只拉 K 线（vol > 1000），跳过 scan
python -m src.polymarket_backfill --no-scan --min-volume 1000

# 只 scan，不拉 K 线
python -m src.polymarket_backfill --no-candles

# 节省磁盘空间（不存 raw_json blob，约减少 1-2 GB）
python -m src.polymarket_backfill --no-raw-json

# 只处理活跃合约
python -m src.polymarket_backfill --no-scan --active-only
```

### 3.6 分类方式

所有 Polymarket 合约用 `_classify_question()` 按问题文本关键词匹配，规则定义在 `_RULES` 列表中（50+ 个类别，5000+ 条关键词）。分类率：**99.996%**（580,090/580,111）。

---

## 四、SQLite 数据库要点

### 4.1 表结构

**`tracked_markets`**（主要元数据表）：
```sql
PRIMARY KEY (provider, market_id)
-- 重要列：
-- primary_topic     — 分类标签，NULL 表示未分类
-- event_ticker      — Kalshi: event ticker; Polymarket: conditionId
-- clob_token_id     — Polymarket 专用，CLOB API 查询的 token ID
-- volume            — 历史总成交量
-- raw_json          — 原始 API 响应（大字段，约占 DB 总大小的 80%）
```

**`price_history`**（K 线数据）：
```sql
PRIMARY KEY (provider, market_id, ts)
WITHOUT ROWID  -- 关键！clustered BTree，范围扫描快
-- ts: Unix epoch 秒（INTEGER，不是 ISO 字符串）
-- yes_price: 0~1 的 float
-- volume: Kalshi 有值，Polymarket 为 NULL（CLOB API 不返回 volume）
```

> ⚠️ `WITHOUT ROWID` 表不支持 `rowid`/`oid` 查询，注意不要用 `SELECT rowid`。

### 4.2 SQLite 时间戳陷阱

`price_history.ts` 是 **Unix epoch 整数**，`market_snapshots.timestamp` 是 **ISO 字符串**。

```sql
-- price_history：用 datetime() 转换
SELECT datetime(ts, 'unixepoch') FROM price_history

-- 时间比较陷阱：datetime('now') 返回 "2026-03-26 10:00:00"（空格分隔）
-- 但 ISO 字符串是 "2026-03-26T10:00:00Z"（T 分隔）
-- 正确写法：
WHERE timestamp < strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
-- 不要用：WHERE timestamp < datetime('now')  -- 这会导致比较失败！
```

### 4.3 并发写入与 database is locked

SQLite WAL 模式允许一写多读，但同时有 **两个进程写入同一个 DB** 仍会报 `database is locked`。

**已踩坑：** 同时运行 `kalshi_backfill` 和 `polymarket_backfill` 时，polymarket 进程报 `sqlite3.OperationalError: database is locked` 崩溃，已写入的数据因事务回滚而丢失。

**正确做法：** 两个 backfill **串行运行**，不要同时执行。

```bash
# 等 kalshi 跑完后再启动 polymarket
python -m src.kalshi_backfill --no-scan && python -m src.polymarket_backfill --no-scan
```

### 4.4 Upsert 逻辑

`bulk_upsert_kalshi_markets()` 使用 `INSERT ... ON CONFLICT DO UPDATE`，遇到已存在的 `(provider, market_id)` 时更新除 `primary_topic`、`canonical_question`、`similarity_group` 以外的所有字段。

> ⚠️ `primary_topic` **不在** upsert 更新列表里，因此已分类的合约不会被 scan 覆盖掉分类。这是有意的设计。

`bulk_insert_price_history()` 使用 `INSERT OR IGNORE`，天然幂等——重复运行不会产生重复数据。

---

## 五、分类器（src/classify_markets.py）

### 5.1 核心逻辑

```python
def _classify_question(question: str) -> Optional[str]:
    q = " ".join(_ascii_normalize(question).lower().split())
    for category, keywords in _RULES:
        for kw in keywords:
            if _ascii_normalize(kw).lower() in q:  # 注意：kw 也要 normalize！
                return category
    return None
```

**重要**：`_RULES` 是有序列表，**第一个匹配的类别获胜**（first-match-wins）。类别顺序影响结果，例如 Crypto 排在 Sports 之前，所以 "Will BTC hit $100k?" 会被归入 Crypto 而不是 Sports。

### 5.2 _ascii_normalize() 的工作原理

```python
def _ascii_normalize(text):
    text = text.replace('\u2018', "'")  # 左单引号 → '
    text = text.replace('\u2019', "'")  # 右单引号 → '
    text = text.replace('\u201c', '"')  # 左双引号 → "
    text = text.replace('\u201d', '"')  # 右双引号 → "
    text = text.replace('\u2014', '-')  # em dash → -
    text = text.replace('\u2013', '-')  # en dash → -
    text = text.replace('\u0131', 'i')  # 土耳其 ı → i（KXFD 不会 decompose，必须手动处理）
    text = text.replace('\u0130', 'I')  # 土耳其 İ → I
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
```

**已踩坑 1（关键词未 normalize）：** 最初 `_classify_question()` 只 normalize 了问题文本 `q`，没有 normalize 关键词 `kw`。导致含有重音符号的关键词（如 `"timothée chalamet"`、`"ángela aguilar"`）永远匹配失败。修复方法：对 `kw` 也调用 `_ascii_normalize(kw).lower()`。

**已踩坑 2（土耳其字符）：** 土耳其语的无点 i `ı`（U+0131）经过 NFKD + `encode('ascii','ignore')` 后直接被丢弃（变成空字符串），而不是映射为 `i`。导致 `"Kasımpaşa"` normalize 成 `"kasmpasa"` 而非 `"kasimpasa"`，关键词 `"kasimpasa"` 匹配失败。修复方法：在 NFKD 之前手动替换 `\u0131 → i`。

**已踩坑 3（带引号的片名）：** `'The Equalizer 3' gross` 中的右单引号 `'`（U+2019）normalize 后变成 `'`，导致关键词 `"the equalizer 3 gross"` 无法匹配（因为 `"3"` 和 `"gross"` 之间有一个 `'`）。解决方案：关键词只取片名本身 `"the equalizer 3"`，不带 `gross`。

### 5.3 关键词匹配是纯子字符串

`kw in q` 是 Python 的 `in` 操作符，**不是正则表达式**。`.*` 等正则元字符是字面量。

```python
# 正确：子字符串匹配
"bitcoin" in "will bitcoin hit $100k?"  # → True

# 注意：带空格的关键词可能匹配到意想不到的位置
" ai " in "will the ai model..."  # → True（注意两侧空格，避免匹配 "said"）
```

### 5.4 运行分类器

```python
from src.classify_markets import classify_polymarket_markets, classify_kalshi_markets

# 只处理 primary_topic IS NULL 的合约
result = classify_polymarket_markets()
# → {'classified': 1084, 'skipped': 357, 'by_category': {...}}

result = classify_kalshi_markets()
```

---

## 六、后台 job 管理

### 6.1 uvicorn（主 API server）

```bash
uvicorn src.app:app --host 0.0.0.0 --port 8001
# 内置 scheduler：每 60s 快照, 每 15min 发现新合约, 每 5min Kalshi 排名快照
```

### 6.2 backfill 后台运行

```bash
mkdir -p logs

# Kalshi K 线（约 35 小时）
nohup python -m src.kalshi_backfill --no-scan > logs/kalshi_candles.log 2>&1 &
echo "PID: $!"

# Polymarket K 线（约 16 小时，vol > 1k）
# 注意：必须等 kalshi 跑完后再启动，避免 DB lock
nohup python -m src.polymarket_backfill --no-scan --min-volume 1000 > logs/polymarket_candles.log 2>&1 &
echo "PID: $!"
```

### 6.3 确认 job 状态

```bash
# 查进程是否在跑
ps aux | grep -E "kalshi_backfill|polymarket_backfill" | grep -v grep

# 看实时日志
tail -f logs/kalshi_candles.log
tail -f logs/polymarket_candles.log
```

---

## 七、各 API 的已知限制与陷阱总结

| 问题 | 平台 | 详情 |
|------|------|------|
| Kalshi trades API 需要 API key | Kalshi | `GET /markets/{ticker}/trades` 无 key 返回 404 |
| 正确 base URL | Kalshi | 必须用 `api.elections.kalshi.com`，不是 `trading-api.kalshi.com` |
| K 线需要 event_ticker，不是 series | Kalshi | URL 路径 `/series/{event_ticker}/markets/{ticker}/candlesticks` |
| 价格字段是字符串 | Kalshi | `price.close_dollars` 是 `"0.82"` 而非 `0.82` |
| outcomePrices 双重 JSON | Polymarket | 先 `json.loads()` 整个字段，再取 `[0]` |
| volumeNum vs volume | Polymarket | `volumeNum` 更可靠（数值型），`volume` 有时是字符串 |
| CLOB history 无 volume | Polymarket | `/prices-history` 只返回 `{t, p}`，没有 volume |
| 两个 backfill 不能同时跑 | SQLite | WAL 模式仍然限制单写，并发写入报 `database is locked` |
| WITHOUT ROWID 不支持 rowid 查询 | SQLite | `price_history` 表不能 `SELECT rowid` |
| ISO 时间戳 T vs 空格 | SQLite | `datetime('now')` 返回空格分隔，ISO 字符串用 T 分隔，直接比较会出错 |
| 关键词也需要 normalize | 分类器 | 最初只 normalize 问题文本，含重音符号的关键词全部失效 |
| 土耳其字母 ı 被丢弃 | 分类器 | NFKD+ASCII 会把 ı 直接删掉而不是转成 i |

---

## 八、下一步可做的事

1. **修复 Kalshi Crypto 分类**：给 `_KALSHI_SERIES_RULES` 加 `"KXBTCD" → "Crypto"`, `"KXBTC" → "Crypto"`, `"KXETH" → "Crypto"`, `"KXDOGE" → "Crypto"` 等条目，可将 Kalshi 分类率从 97.4% → ~99.9%

2. **继续 Polymarket backfill**（正在进行）：当前 PID 1188424，约 16 小时跑完剩余 147k 个合约的历史 K 线

3. **定期增量 scan**：Kalshi 和 Polymarket 每天都有新合约上线，需要定期重跑 Phase 1（scan only，不拉 K 线）来发现新合约

4. **优化 DB 大小**：`raw_json` 列存了所有原始 API 响应，约占 DB 总大小的 80%。如不需要原始数据，运行时加 `--no-raw-json` 可节省 1-2 GB
