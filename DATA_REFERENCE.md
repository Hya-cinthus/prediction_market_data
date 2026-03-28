# Prediction Market Data Reference

> 基于 2026-03-27 的实际数据库快照。所有数字均来自 `data/markets.db`，可通过文末的查询语句复现。

---

## 一、数据库概览

| 指标 | 数值 |
|------|------|
| DB 文件大小 | ~3.5 GB |
| tracked_markets 总行数 | 1,025,649 |
| price_history 总行数 | 10,737,359 |
| 价格历史时间跨度 | 2022-11-18 ~ 至今 |
| Kalshi 合约数 | 445,538（其中 427,090 active，96%） |
| Polymarket 合约数 | 580,111（其中 27,131 active，5%） |

**关键认知**：Kalshi 的大多数合约是**当前活跃**的，Polymarket 的大多数合约是**历史已结算**的。用途不同——Kalshi 适合做实时监控，Polymarket 适合训练和回测。

---

## 二、分类体系

### 2.1 完整类别列表（25+ 个）

| 类别 | Kalshi 合约数 | Polymarket 合约数 | 说明 |
|------|-------------|-----------------|------|
| **Crypto** | 27,142 | 208,185 | 加密货币价格、发展、监管 |
| **Politics-US** | 4,570 | 17,529 | 美国选举、法案、政策、官员 |
| **Sports-NBA** | 248,616 | 80,567 | NBA + NCAA 篮球 |
| **Sports-Soccer** | 96,189 | 54,280 | 各国足球联赛及国家队 |
| **Sports-NFL** | 6,735 | 39,258 | NFL + 美式大学橄榄球 |
| **Sports-Tennis** | 9,991 | 32,003 | ATP/WTA 巡回赛 |
| **Esports** | 542 | 51,968 | CS2/LoL/Dota2/Valorant/棋类 |
| **Entertainment** | 4,521 | 10,147 | 名人、影视、音乐、颁奖典礼 |
| **Economics** | 9,003 | 9,086 | GDP、就业、M&A、公司倒闭 |
| **Economics-Fed** | 1,140 | 721 | 美联储利率决议 |
| **Politics-International** | 1,000 | 5,633 | 他国选举、地区政治 |
| **Technology** | 589 | 13,017 | AI、科技公司、App、平台 |
| **Geopolitics** | 565 | 4,780 | 战争、国际冲突、地缘风险 |
| **Science-Climate** | 898 | 16,754 | 气候、天气、自然灾害 |
| **Sports-Baseball** | 2,067 | 8,288 | MLB |
| **Sports-Hockey** | 1,921 | 6,659 | NHL |
| **Sports-Golf** | 1,133 | 4,839 | PGA/LPGA 巡回赛 |
| **Sports-Racing** | 378 | 3,526 | F1/NASCAR/IndyCar/马术 |
| **Sports-MMA** | 1,115 | 2,139 | UFC/拳击 |
| **Gaming** | 53 | 2,098 | 电子游戏发行、里程碑 |
| **Sports-Cricket** | 34 | 2,359 | IPL/国际板球 |
| **Science** | 49 | 371 | 航天、数学、物理 |
| **Science-Health** | 218 | 851 | 医疗、疫情 |
| **Sports-Cycling** | 0 | 104 | 环法/环意 |
| **Sports-Rugby** | 3 | 115 | 橄榄球 |
| **Sports** (未细分) | 282 | 4,809 | 分类器未能细分的体育合约 |
| **未分类 (NULL)** | 33,259 | 21 | Kalshi 主要是 BTC/ETH 价格 ladder |

### 2.2 各类别在两个平台的偏重

**Kalshi 独有优势**：
- `Economics-Fed`：利率决议类，深度和精细度远超 Polymarket
- `Sports-NBA`：248k 合约，主要是 Kalshi 的 ladder 结构（Win Totals、系列赛得分差等）
- `Sports-Soccer`：96k 合约（几乎全是 active），覆盖各国联赛逐场比赛

**Polymarket 独有优势**：
- `Crypto`：208k 合约，成交量最大（106 亿美元），远超其他类别
- `Politics-US`：成交量 121 亿美元，单个合约可到 15 亿
- `Esports`：51k 合约，Kalshi 仅 542 个
- `Entertainment`：10k vs 4k，明显更多

### 2.3 Kalshi 未分类的 33k 个合约

几乎全是加密货币价格 ladder：

| Series 前缀 | 合约数 | 示例 |
|------------|-------|------|
| KXBTCD | 9,936 | "Bitcoin price on Mar 25, 2026?" |
| KXBTC | 9,936 | （KXBTCD 的关联合约） |
| KXETH | 3,980 | "Ethereum price on Mar 26, 2026?" |
| KXDOGE | 2,898 | "DOGE price on Apr 1, 2026?" |
| KXPGATOUR | 4 | （高尔夫赛事，漏掉了） |
| KXGDP | 4 | （GDP，漏掉了） |

**修复方法**：在 `classify_markets.py` 的 `_KALSHI_SERIES_RULES` 里补充：
```python
"KXBTCD": "Crypto",
"KXBTC":  "Crypto",
"KXETH":  "Crypto",
"KXDOGE": "Crypto",
```

---

## 三、成交量（Volume）量级

### 3.1 Polymarket 成交量分布

| 成交量区间 | 合约数 | 占总数 % | 合计成交量 |
|-----------|-------|---------|----------|
| > 10M 美元 | 661 | 0.1% | **247.6 亿** |
| 1M ~ 10M | 6,080 | 1.0% | 159.8 亿 |
| 100k ~ 1M | 49,322 | 8.5% | 135.7 亿 |
| 10k ~ 100k | 134,198 | 23.1% | 47.2 亿 |
| 1k ~ 10k | 141,120 | 24.3% | 5.7 亿 |
| 100 ~ 1k | 91,268 | 15.7% | 3,730 万 |
| 0 ~ 100 | 33,780 | 5.8% | 144 万 |
| 0 或 NULL | 123,682 | 21.3% | 0 |

**关键数字**：前 0.1% 的合约（661 个）贡献了总成交量的约 **42%**；前 1.1% 的合约（6,741 个）贡献了 **69%**。

**Polymarket 总累计成交量：~590 亿美元**

### 3.2 Kalshi 成交量分布

| 成交量区间 | 合约数 | 合计成交量 |
|-----------|-------|----------|
| > 1M 美元 | 171 | 4.86 亿 |
| 100k ~ 1M | 1,195 | 3.24 亿 |
| 10k ~ 100k | 4,423 | 1.42 亿 |
| 1k ~ 10k | 12,879 | 4,171 万 |
| 100 ~ 1k | 26,614 | 955 万 |
| 0 ~ 100 | 24,984 | 83 万 |
| 0 或 NULL | 381,773 | 0 |

**Kalshi 总累计成交量：约 10 亿美元**（是 Polymarket 的约 1/60）

Kalshi 的 381k 零成交量合约主要是尚未到期的 ladder 合约（多数活跃中，等待价格触及）。

### 3.3 各类别成交量（Polymarket，已结算+活跃合并）

| 类别 | 总成交量 | 平均单合约 |
|------|---------|----------|
| Crypto | **106.7 亿** | 5.1 万 |
| Politics-US | **121.4 亿** | 69.3 万 |
| Sports-NBA | **70.3 亿** | 8.7 万 |
| Politics-International | **41.7 亿** | 73.9 万 |
| Sports-Soccer | **60.0 亿** | 11.0 万 |
| Sports-NFL | **47.8 亿** | 12.2 万 |
| Geopolitics | **30.3 亿** | 63.3 万 |
| Economics-Fed | **29.5 亿** | 409 万 |
| Entertainment | **12.9 亿** | 12.7 万 |
| Technology | **21.7 亿** | 16.6 万 |
| Economics | **4.6 亿** | 5.1 万 |
| Science-Climate | **3.1 亿** | 1.9 万 |
| Sports-Hockey | **8.3 亿** | 12.4 万 |
| Sports-Tennis | **5.7 亿** | 1.8 万 |
| Sports-Baseball | **9.5 亿** | 11.5 万 |
| Esports | **11.8 亿** | 2.3 万 |

**最高单合约成交量**：
1. `Politics-US`：$15.3 亿（Trump 2024 大选）
2. `Politics-US`：$10.4 亿（Harris 2024 大选）
3. `Politics-US`：$4.0 亿（Trump 就职）
4. `Sports-NBA`：$3.8 亿（Sacramento Kings win 2025 Finals）
5. `Economics-Fed`：$2.4 亿（Fed 50bps cut）

---

## 四、价格历史数据可用性

### 4.1 Polymarket：按成交量区间的历史覆盖率

| 成交量区间 | 合约数 | 有历史数据 | 覆盖率 | 平均行数/合约 |
|-----------|-------|----------|-------|------------|
| > 10M | 661 | 659 | **99.7%** | ~296 行 |
| 1M ~ 10M | 6,080 | 6,045 | **99.4%** | ~109 行 |
| 100k ~ 1M | 49,322 | 48,092 | **97.5%** | ~45 行 |
| 10k ~ 100k | 134,198 | 125,766 | **93.7%** | ~27 行 |
| 1k ~ 10k | 141,120 | 3,290 | **2.3%** | ~9 行 |
| < 1k 或 NULL | 248,730 | 18 | **~0%** | ~0 行 |

**结论**：$10k 以上的合约历史数据基本完整；$1k~10k 区间目前仅 2.3% 有数据（backfill 正在进行中，完成后预计提升到 ~90%）。$1k 以下的合约不拉取历史数据（量太小，API 配额有限）。

### 4.2 Kalshi：按成交量区间的历史覆盖率

| 成交量区间 | 合约数 | 有历史数据 | 覆盖率 | 平均行数/合约 |
|-----------|-------|----------|-------|------------|
| > 1M | 171 | 171 | **100%** | ~857 行 |
| 100k ~ 1M | 1,195 | 1,195 | **100%** | ~296 行 |
| 10k ~ 100k | 4,423 | 4,423 | **100%** | ~116 行 |
| 1k ~ 10k | 12,879 | 12,877 | **100%** | ~57 行 |
| 100 ~ 1k | 26,614 | 26,610 | **100%** | ~20 行 |
| 0 ~ 100 | 24,984 | 24,984 | **100%** | ~12 行 |
| 0 或 NULL | 381,773 | 41,016 | **10.7%** | ~1 行 |

**结论**：Kalshi 历史数据**近乎完整**（有任何成交量的合约全部覆盖）。零成交量的 ladder 合约中约 10.7% 也有数据（是上线当天的快照），其余是等待价格触及的未来档位。

### 4.3 价格历史的时间粒度

两个平台的 K 线都是**日线（1440 分钟）**。

- Polymarket：通过 `interval=max&fidelity=1440`（全量日线）+ `interval=1m&fidelity=60`（近 1 个月小时线）双重拉取
- Kalshi：通过 `period_interval=1440` 拉取从 2020-01-01 至今

**实际最大深度**（Polymarket 日线）：
- 最深的合约约 **1,119 行**（~3 年日线数据）
- 大额 NBA/NHL/Soccer 赛季合约通常有 **280~1,050 行**
- 典型美国大选合约：**800~900 行**（从上线到结算约 2~2.5 年）
- 典型足球单场比赛：**2~14 行**（赛前几天上线）

**Kalshi 实际最大深度**（以系列计）：
- `KXBTCD`（BTC 价格 ladder）：18,440 个 ticker，共 325,533 行（但都是近期数据，从 2026-03-21 开始）
- `KXPGATOUR`（PGA 高尔夫）：300 个 ticker，227,863 行（从 2024-02-05，最深约 660 行/ticker）
- `KXFED`（联储利率）：120 个 ticker，137,281 行（从 2025-08-07，平均约 1,100 行/ticker）
- `KXCPI`（CPI 通胀）：81 个 ticker，88,179 行（平均约 1,100 行/ticker）
- `KXNBAMVP`（NBA MVP）：72 个 ticker，86,937 行（平均约 1,200 行/ticker）

**Kalshi 的 K 线为什么比 Polymarket 深？**
Kalshi 的同一个 series（如 KXFED）在同一事件下有多个 ladder 合约（每个对应一个价位），这些合约的生命周期长（几个月），所以单个合约的日线数最多。

---

## 五、价格分布（Odds 分布）

### 5.1 总体分布

两个平台的价格都**极度向低端（< 5%）偏斜**，这是 prediction market 的结构性特征：大多数合约是 multi-outcome 的一个 leg，单个选项概率本身就低。

| YES 价格区间 | Polymarket 占比 | Kalshi 占比 |
|------------|---------------|-----------|
| < 2% | **28.3%** | **33.0%** |
| 2% ~ 5% | 10.5% | 15.2% |
| 5% ~ 10% | 9.5% | 10.4% |
| 10% ~ 20% | 10.1% | 9.4% |
| 20% ~ 35% | 9.8% | 7.6% |
| 35% ~ 50% | 10.2% | 4.5% |
| 50% ~ 65% | 11.4% | 3.5% |
| 65% ~ 80% | 3.8% | 3.9% |
| 80% ~ 90% | 2.3% | 2.9% |
| 90% ~ 95% | 1.8% | 2.1% |
| 95% ~ 98% | 1.0% | 1.6% |
| > 98% | 1.2% | **5.8%** |

### 5.2 各类别平均价格

| 类别 | Polymarket avg | Kalshi avg | 解释 |
|------|--------------|-----------|------|
| Sports-Golf | 0.09 | 0.02 | ladder 合约，单个选手概率低 |
| Sports-Racing | 0.13 | 0.10 | 同上 |
| Economics-Fed | 0.23 | **0.53** | Kalshi Fed 合约通常是 binary（会/不会降息） |
| Entertainment | 0.22 | 0.30 | 相对 binary（这部电影会赢吗） |
| Sports-Rugby | 0.50 | - | 主要是 binary 对决 |
| Science-Health | 0.34 | 0.24 | 混合 |
| Sports-Cricket | 0.40 | 0.46 | 大多 binary 对决 |

**关键认知**：
- Kalshi 的 `> 98%` 占比（5.8%）远高于 Polymarket（1.2%），因为 Kalshi 的 ladder 合约在价格远离 strike 后会收敛到接近 0 或 1
- Polymarket 的 50~65% 区间有 11.4%，说明有相当多的竞争性二元对决合约（选举、球队 head-to-head）

---

## 六、合约流动性

### 6.1 流动性层级（Polymarket）

基于成交量，可以把合约分为四档：

| 档位 | 成交量 | 合约数 | 特征 |
|------|-------|-------|------|
| **顶级** | > 10M | 661 | 大选、重要 Fed 决议；价格高频更新，spread 极小；日线平均 296 个数据点 |
| **高流动性** | 1M ~ 10M | 6,080 | 重要体育赛事、地缘政治、科技里程碑；日线 100+ 点 |
| **中流动性** | 100k ~ 1M | 49,322 | 常规赛季合约、中型政治事件；日线 45 点 |
| **低流动性** | 10k ~ 100k | 134,198 | 个人 prop bet、小国选举；日线 27 点 |
| **微流动性** | 1k ~ 10k | 141,120 | 大量 backfill 未完成；价格历史稀疏 |
| **无实际意义** | < 1k | ~250k | 不拉历史，仅有元数据 |

### 6.2 流动性层级（Kalshi）

| 档位 | 成交量 | 合约数 | 特征 |
|------|-------|-------|------|
| **顶级** | > 1M | 171 | 联储决议、大选系列；日线平均 857 点 |
| **高流动性** | 100k ~ 1M | 1,195 | PGA 高球巡回、NBA 季后赛；日线 296 点 |
| **中流动性** | 10k ~ 100k | 4,423 | 常规赛季 ladder；日线 116 点 |
| **低流动性** | 1k ~ 10k | 12,879 | 大量活跃 ladder 合约 |
| **零成交量 active** | ~0 | 381,773 | 等待价格触及的 ladder legs，技术上 active 但无交易 |

### 6.3 高流动性类别（活跃合约，当前成交量排名）

| 排名 | 类别 | 平台 | 活跃合约数 | 活跃合约成交量 |
|-----|------|------|----------|-------------|
| 1 | Politics-US | Polymarket | 2,476 | 17.9 亿 |
| 2 | Sports-Soccer | Polymarket | 5,881 | 6.1 亿 |
| 3 | Sports-NBA | Polymarket | 2,477 | 4.7 亿 |
| 4 | Geopolitics | Polymarket | 824 | 4.6 亿 |
| 5 | Crypto | Polymarket | 4,122 | 2.6 亿 |
| 6 | Politics-International | Polymarket | 1,353 | 2.3 亿 |
| 7 | Sports-NBA | Kalshi | 241,510 | 2.97 亿 |
| 8 | Politics-US | Kalshi | 4,327 | 2.21 亿 |
| 9 | Economics | Polymarket | 1,300 | 1.1 亿 |
| 10 | Sports-Golf | Kalshi | 1,133 | 9,588 万 |

---

## 七、两个平台的根本差异

| 维度 | Kalshi | Polymarket |
|------|--------|-----------|
| **合约结构** | Ladder（多档位，同一事件多个二元合约）| Binary 单合约为主 |
| **体量定价** | 美分计价（$0.01 ~ $1.00 = 0% ~ 100%）| 同上 |
| **活跃/历史比** | 96% 活跃，4% 历史 | 5% 活跃，95% 历史 |
| **主力类别** | Sports-NBA, Sports-Soccer（合约数），Economics-Fed（深度）| Crypto, Politics-US（成交量） |
| **单合约规模** | 小（中位数约 $0）；头部约 $5M | 大（中位数约 $0）；头部约 $1.5B |
| **价格历史起点** | 约 2024-11（大多数 Kalshi 系列从此开始） | 2022-11（Polymarket 最早数据） |
| **零成交量合约** | 极多（381k，86%）— 等待价格触及的 ladder legs | 相对少（123k，21%）— 上了但无人交易 |
| **分类难度** | 用 series prefix 可以高精度分类 | 需要大量关键词规则，但最终 99.996% 覆盖 |

---

## 八、常用查询

```sql
-- 各类别成交量汇总
SELECT primary_topic, provider,
       COUNT(*) as markets,
       SUM(COALESCE(volume,0)) as total_vol
FROM tracked_markets
GROUP BY primary_topic, provider
ORDER BY total_vol DESC;

-- 某类别有历史数据的活跃合约
SELECT t.market_id, t.question, t.volume,
       COUNT(ph.ts) as history_rows
FROM tracked_markets t
JOIN price_history ph ON ph.provider=t.provider AND ph.market_id=t.market_id
WHERE t.primary_topic='Politics-US' AND t.provider='polymarket' AND t.status='active'
GROUP BY t.market_id
ORDER BY t.volume DESC;

-- 某合约的价格历史
SELECT datetime(ts,'unixepoch') as date, yes_price, volume
FROM price_history
WHERE provider='polymarket' AND market_id='...'
ORDER BY ts;

-- 高流动性 Polymarket 合约（vol>100k），历史数据完整
SELECT market_id, question, volume, primary_topic
FROM tracked_markets
WHERE provider='polymarket' AND volume > 100000
AND EXISTS (SELECT 1 FROM price_history p WHERE p.provider='polymarket' AND p.market_id=tracked_markets.market_id)
ORDER BY volume DESC;

-- Kalshi 某 series 的所有 tickers
SELECT market_id, question, volume, yes_price, status
FROM tracked_markets
WHERE provider='kalshi' AND market_id LIKE 'KXFED%'
ORDER BY volume DESC;
```

---

## 九、数据局限性与注意事项

1. **Polymarket `volume` 单位**：`volume` 字段是合约份数（each = $0.01 ~ $1.00），近似等于美元成交量。实际美元成交量 = `volume × 平均成交价`，但这个数据没有直接存储。

2. **Kalshi `volume` 单位**：`volume` 的单位是美分（cents），即 $1 成交量 = 100 volume。使用时注意与 Polymarket 的换算差异——实际上两者单位不同，不能直接比较。（根据 API 响应分析，Kalshi 的 volume 可能是直接的 USD 值，需实际验证。）

3. **price_history 的 `volume` 列**：Polymarket 的 K 线接口（`/prices-history`）**不返回** volume，该列全为 NULL；Kalshi 的 K 线接口返回 `volume_fp`，已存入。

4. **Kalshi 历史数据起点**：大多数 Kalshi 系列的 K 线数据从 2024-11 ~ 2025-06 开始（合约上线时），更早的历史不可通过 API 获取。联储系列从 2025-08，PGA 从 2024-02。

5. **Polymarket 小时线的覆盖**：`interval=1m&fidelity=60` 只返回最近 1 个月的数据，已合并进 price_history，但比日线多的那些小时点仅存在于最近 30 天内，不是全部历史都有小时线。

6. **已结算合约的 yes_price**：Polymarket 已结算合约的最后一条 price_history 行通常是 `0.0` 或 `1.0`（结算价）。在做时序分析时要注意排除这最后一个点，否则会看到价格突变。

7. **同一合约多个 token**：Polymarket 的部分合约有多个 outcome（如"谁会赢：A、B、C、D"），每个 outcome 对应一个 `clob_token_id`。目前只存储第一个 token（YES outcome），其他 token 的历史未拉取。
