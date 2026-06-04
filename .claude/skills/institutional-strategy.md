---
name: institutional-strategy
description: A股机构级选股与持仓管理策略，包含价值投资、多因子量化、资金流向、行业轮动四大选股策略，以及基于ATR的仓位管理、分阶梯止盈、组合风险控制
---

# A股机构选股与持仓管理

## 使用场景

当用户需要以下操作时加载此 skill：
- 机构选股、基金选股、量化选股
- 价值投资、基本面选股、低估值选股
- 多因子选股、因子模型、量化策略
- 资金流向、主力资金、北向资金、聪明钱
- 行业轮动、经济周期、板块配置
- 仓位管理、建仓计划、分批建仓
- 减仓策略、止盈止损、阶梯止盈
- 风险管理、组合风险、最大回撤、行业集中度
- ATR仓位计算、海龟交易法则

## 环境准备

安装依赖：
```bash
pip install requests pandas numpy
```

可选依赖（获取机构级数据）：
```bash
pip install akshare
```

## 策略一：价值投资选股

### 核心逻辑
寻找被低估的优质公司，以低于内在价值的价格买入。

### 筛选条件
- **PE < 行业均值 × 0.8**（估值偏低）
- **PB < 3.0**（市净率合理）
- **ROE > 15%**（盈利能力强）
- **股息率 > 2%**（分红稳定）
- **资产负债率 < 60%**（财务健康）
- **市值 > 50亿**（流动性保障）

### 评分体系（满分100）
| 指标 | 权重 | 评分规则 |
|------|------|----------|
| PE | 30分 | ≤10满分，10-20得20分，20-30得10分 |
| PB | 20分 | ≤1满分，1-2得15分，2-3得10分 |
| ROE | 25分 | ≥20满分，15-20得20分，10-15得10分 |
| 股息率 | 15分 | ≥4%满分，2-4%得10分，1-2%得5分 |
| 负债率 | 10分 | ≤30%满分，30-50%得7分，50-60%得3分 |

### 使用方法
```python
from stock_selector import Stock
from institutional_strategy import ValueSelector

# 创建带基本面数据的股票
stocks = [
    Stock("601318", "中国平安", 50.5, 1.8, 15000000, 3.2, 9000, "保险",
          pe=8, pb=1.1, roe=16, dividend_yield=4.5, debt_ratio=85),
    # ...更多股票
]

signals = ValueSelector.select(stocks, min_score=60)
```

### 输出示例
```
股票代码: 601318
股票名称: 中国平安
买入价格: 50.5
止损价格: 44.44 (下跌12%)
止盈价格: 63.12 (上涨25%)
初始仓位: 10%
分阶梯止盈:
  涨幅10%时卖出30%
  涨幅20%时卖出30%
  涨幅30%时卖出40%
建议持有: 长线(3个月以上)
风险收益比: 2.08
策略置信度: 80%
最大仓位: 25%
```

---

## 策略二：多因子量化选股

### 核心逻辑
机构最常用的量化选股框架，综合质量、价值、动量三个因子打分。

### 因子权重
| 因子 | 权重 | 子指标 |
|------|------|--------|
| 质量因子 | 40% | ROE(40分) + 净利润增长(30分) + 资产负债率(30分) |
| 价值因子 | 30% | PE(40分) + PB(30分) + 股息率(30分) |
| 动量因子 | 30% | 涨幅动量(40分) + 主力资金(35分) + 换手率(25分) |

### 使用方法
```python
from institutional_strategy import MultiFactorSelector

# 股票需要包含基本面和资金流向字段
signals = MultiFactorSelector.select(stocks, min_score=55)
```

### 仓位规则
- 综合评分 ≥ 80：初始仓位 15%
- 综合评分 70-80：初始仓位 12%
- 综合评分 55-70：初始仓位 10%
- 止损 10%，止盈 20%，最大仓位 20%

---

## 策略三：资金流向选股

### 核心逻辑
跟踪聪明钱——主力资金净流入、北向资金、大单比例。

### 评分体系（满分100）
| 指标 | 权重 | 评分规则 |
|------|------|----------|
| 主力资金净流入 | 40分 | >1亿满分，5000万-1亿得32分 |
| 北向资金净流入 | 30分 | >5000万满分，2000-5000万得22分 |
| 大单比例 | 30分 | >20%满分，10-20%得22分 |

### 使用方法
```python
from institutional_strategy import FundFlowSelector

signals = FundFlowSelector.select(stocks, min_score=50)
```

### 止损止盈
- 止损 7%（资金流向策略偏短线，止损更紧）
- 止盈 12%
- 分阶梯：涨5%减30%，涨10%减40%，涨15%减30%

---

## 策略四：行业轮动选股

### 核心逻辑
根据经济周期阶段配置对应行业，顺势而为。

### 经济周期与行业配置
| 周期 | 优先行业 | 配置逻辑 | 建议仓位 |
|------|----------|----------|----------|
| 复苏期 | 汽车、房地产、家电、有色、建材 | 利率低、消费回暖 | 70% |
| 繁荣期 | 半导体、计算机、新能源、军工、机械 | 企业盈利改善 | 80% |
| 滞涨期 | 白酒、食品饮料、医药、公用事业、银行 | 防御为主 | 50% |
| 衰退期 | 银行、保险、电力、高速公路 | 降息预期 | 30% |

### 使用方法
```python
from institutional_strategy import SectorRotationSelector, EconomicCycle

# 手动指定经济周期
signals = SectorRotationSelector.select(stocks, cycle=EconomicCycle.RECOVERY)

# 或通过宏观指标自动判断
from institutional_strategy import SectorRotationSelector
cycle = SectorRotationSelector.determine_cycle({
    "gdp_growth": 5.2,
    "cpi": 2.1,
    "pmi": 51.5,
    "m2_growth": 10.5,
    "interest_rate": 3.85,
})
```

---

## 持仓管理：仓位计算与建仓计划

### ATR仓位计算（海龟交易法则）
```python
from institutional_strategy import PositionManager

result = PositionManager.calculate_position_by_atr(
    total_capital=1000000,      # 总资金100万
    risk_per_trade_pct=2,       # 单笔风险2%
    atr=3.5,                    # ATR值
    price=35.2,                 # 当前价格
    atr_multiplier=2.0,         # 2倍ATR止损
)
# 返回: 可买股数、仓位市值、止损价
```

### 分批建仓计划
```python
from institutional_strategy import PositionManager

plan = PositionManager.create_build_plan(
    stock=stock,                # 股票对象
    total_position_pct=30,      # 目标总仓位30%
    steps=3,                    # 分3批建仓
)
```

建仓节奏：
| 批次 | 触发条件 | 仓位占比 |
|------|----------|----------|
| 第1批 | 价格下跌2%时 | 目标的50% |
| 第2批 | 价格下跌5%时 | 目标的30% |
| 第3批 | 价格下跌10%时 | 目标的20% |

### 减仓计划
根据盈利状态自动调整减仓节奏：
- 盈利 ≥ 20%：快速减仓（当前减40%，再涨5%减30%，再涨10%清仓）
- 盈利 10-20%：分批减仓（涨5%减30%，涨10%减40%，涨15%清仓）
- 亏损 > 8%：立即止损
- 小幅盈亏：持有观察

---

## 持仓管理：动态止盈止损

### 分阶梯止盈（推荐）
| 涨幅 | 卖出比例 | 说明 |
|------|----------|------|
| +10% | 30% | 锁定部分利润 |
| +20% | 30% | 继续减仓 |
| +30% | 40% | 清仓 |

### 移动止损
- 初始止损：买入价下跌 8-12%
- 每创新高后：止损上移至最高价的 8% 下方
- 永远不向下移动止损

### 时间止损
- 持有超过 N 天（可配置）仍未盈利：减仓或清仓
- 避免资金长期被套

---

## 组合风险管理

### 约束条件
| 维度 | 限制 | 说明 |
|------|------|------|
| 单票仓位 | ≤ 25% | 避免过度集中 |
| 单行业仓位 | ≤ 35% | 行业分散 |
| 总仓位 | ≤ 80% | 保留现金缓冲 |
| 最大回撤 | ≤ 15% | 超过需减仓 |
| 持仓相关性 | ≤ 0.7 | 避免同涨同跌 |

### 使用方法
```python
from institutional_strategy import RiskManager

# 分析组合风险
positions = [
    {"code": "300750", "name": "宁德时代", "sector": "锂电池",
     "position_pct": 20, "beta": 1.3},
    {"code": "600519", "name": "贵州茅台", "sector": "白酒",
     "position_pct": 12, "beta": 0.8},
]
risk = RiskManager.calculate_portfolio_risk(positions)

# 新建仓位前检查合规性
result = RiskManager.suggest_rebalance(risk, new_signal)
if result["can_open"]:
    # 允许建仓
    adjusted_pct = result["adjusted_position"]
```

### 风险报告输出
```
==================================================
组合风险分析报告
==================================================
总仓位: 72.0%
最大单票仓位: 20.0%
组合Beta: 1.02
当前回撤: 0.00%
最大回撤限制: 15.0%

行业仓位分布
  锂电池     20.0% ██████████
  消费电子   15.0% ███████
  白酒       12.0% ██████
  银行       10.0% █████
```

---

## 获取实时数据

### 基本面数据（akshare）
```python
from market_data import MarketDataFetcher

fetcher = MarketDataFetcher()

# 获取个股基本面（PE/PB/ROE/股息率）
fundamentals = fetcher.get_stock_fundamentals(["600519", "000001"])

# 获取资金流向
flow = fetcher.get_fund_flow("600519")

# 获取北向资金
north = fetcher.get_north_fund_flow()

# 获取板块资金流向
sector_flow = fetcher.get_sector_fund_flow()

# 一站式获取完整数据
detail = fetcher.get_stock_detail("600519")

# 批量补充股票基本面数据
from stock_selector import Stock
stocks = [Stock("600519", "茅台", 1800, 1.5, 300000, 0.8, 22000, "白酒")]
enriched = fetcher.enrich_stocks_with_fundamentals(stocks)
```

## 注意事项

- akshare 的个股指标接口 `stock_a_indicator_lg` 数据源为乐咕乐股，偶尔会变更
- 资金流向数据有频率限制，批量获取时建议控制节奏
- 北向资金数据在交易日盘中实时更新，收盘后有最终数据
- 基本面数据建议缓存1小时，资金流向缓存10分钟
- 机构策略需要基本面数据支撑，建议先用 `enrich_stocks_with_fundamentals` 补充数据
- 本 skill 仅为选股辅助，不构成投资建议
