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

stocks = [
    Stock("601318", "中国平安", 50.5, 1.8, 15000000, 3.2, 9000, "保险",
          pe=8, pb=1.1, roe=16, dividend_yield=4.5, debt_ratio=85),
]
signals = ValueSelector.select(stocks, min_score=60)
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
signals = MultiFactorSelector.select(stocks, min_score=55)
```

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

---

## 策略四：行业轮动选股

### 经济周期与行业配置
| 周期 | 优先行业 | 建议仓位 |
|------|----------|----------|
| 复苏期 | 汽车、房地产、家电、有色、建材 | 70% |
| 繁荣期 | 半导体、计算机、新能源、军工、机械 | 80% |
| 滞涨期 | 白酒、食品饮料、医药、公用事业、银行 | 50% |
| 衰退期 | 银行、保险、电力、高速公路 | 30% |

### 使用方法
```python
from institutional_strategy import SectorRotationSelector, EconomicCycle
signals = SectorRotationSelector.select(stocks, cycle=EconomicCycle.RECOVERY)
```

---

## 持仓管理

### ATR仓位计算
```python
from institutional_strategy import PositionManager
result = PositionManager.calculate_position_by_atr(
    total_capital=1000000, risk_per_trade_pct=2,
    atr=3.5, price=35.2, atr_multiplier=2.0,
)
```

### 分批建仓计划
- 第1批：价格下跌2%时，建目标仓位的50%
- 第2批：价格下跌5%时，建目标仓位的30%
- 第3批：价格下跌10%时，建目标仓位的20%

### 分阶梯止盈
- 涨10%卖出30%
- 涨20%卖出30%
- 涨30%卖出40%

---

## 组合风险管理

### 约束条件
| 维度 | 限制 |
|------|------|
| 单票仓位 | ≤ 25% |
| 单行业仓位 | ≤ 35% |
| 总仓位 | ≤ 80% |
| 最大回撤 | ≤ 15% |

### 使用方法
```python
from institutional_strategy import RiskManager
risk = RiskManager.calculate_portfolio_risk(positions)
result = RiskManager.suggest_rebalance(risk, new_signal)
```

---

## 获取数据

```python
from market_data import MarketDataFetcher
fetcher = MarketDataFetcher()

# 基本面数据
fundamentals = fetcher.get_stock_fundamentals(["600519"])

# 资金流向
flow = fetcher.get_fund_flow("600519")

# 北向资金
north = fetcher.get_north_fund_flow()

# 批量补充数据
enriched = fetcher.enrich_stocks_with_fundamentals(stocks)
```

## 注意事项

- akshare 的数据源偶尔会变更，建议做好异常处理
- 资金流向数据有频率限制，批量获取时控制节奏
- 基本面数据建议缓存1小时，资金流向缓存10分钟
- 本 skill 仅为选股辅助，不构成投资建议
