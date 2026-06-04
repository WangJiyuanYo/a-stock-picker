# 股票选股技能 (Stock Selection Skill)

这是一个用于A股选股的技能，支持 Hermes Agent 和 Claude Code，提供散户和机构两套策略体系。

## 功能特性

### 散户策略
- **刀刀选股策略**：从强势板块中挑选走势相似的龙头股，适合短线交易
- **梦圆选股策略**：筛选美股大涨的科技巨头，找到对应的A股供货商作为目标股票

### 机构策略
- **价值投资策略**：基于PE/PB/ROE/股息率等基本面筛选低估值优质公司
- **多因子量化策略**：质量+价值+动量三因子打分，机构最常用的量化选股框架
- **资金流向策略**：跟踪主力资金净流入、北向资金、大单比例
- **行业轮动策略**：基于经济周期（复苏/繁荣/滞涨/衰退）配置对应行业

### 社交策略
- **楠神策略**：群友推荐股票后跟一手底仓，金字塔加仓、阶梯止盈、移动止损自动执行

### 持仓管理
- **仓位管理**：基于ATR波动率的仓位计算、分批建仓/减仓计划
- **动态止盈止损**：阶梯止盈（涨10%/20%/30%分批卖出）、移动止损
- **组合风险控制**：单票仓位上限、行业集中度限制、最大回撤控制

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 1. Claude Code 使用

在 Claude Code 中直接调用：
```
/stock-selection        # 散户策略（刀刀/梦圆）
/institutional-strategy # 机构策略（价值/多因子/资金流向/行业轮动）
```

或描述需求：
- "帮我选股" / "今天有什么强势板块" / "根据美股选A股"
- "用价值投资策略选股" / "多因子选股" / "资金流入的股票"
- "行业轮动" / "帮我管理仓位" / "分析组合风险"

### 2. Hermes Agent 使用

将 `SKILL.md`（散户策略）和 `SKILL_INST.md`（机构策略）放入 Hermes 的 skills 目录即可自动加载。

### 3. 命令行使用

```bash
# 散户策略
python run_skill.py dao          # 刀刀选股
python run_skill.py mengyuan     # 梦圆选股

# 机构策略
python run_skill.py value        # 价值投资
python run_skill.py multi_factor # 多因子量化
python run_skill.py fund_flow    # 资金流向
python run_skill.py sector_rotation # 行业轮动

# 持仓管理
python run_skill.py position     # 仓位管理
python run_skill.py risk         # 风险分析
python run_skill.py nanshen      # 楠神策略

# 交互式菜单
python run_skill.py              # 显示完整菜单
```

### 4. 作为Python库使用

```python
from stock_selector import StockSelector, Stock
from institutional_strategy import (
    InstitutionalSelector, ValueSelector, MultiFactorSelector,
    FundFlowSelector, SectorRotationSelector, EconomicCycle,
    PositionManager, RiskManager, NanshenStrategy,
)

# 散户策略
selector = StockSelector()
signals = selector.select_by_dao(stocks)

# 机构策略
inst = InstitutionalSelector()
value_signals = inst.select_by_value(stocks)          # 价值投资
mf_signals = inst.select_by_multi_factor(stocks)      # 多因子
ff_signals = inst.select_by_fund_flow(stocks)          # 资金流向
rot_signals = inst.select_by_sector_rotation(stocks, EconomicCycle.RECOVERY)  # 行业轮动

# 仓位管理
plan = PositionManager.create_build_plan(stock, total_position_pct=30)

# 楠神策略
nanshen = NanshenStrategy(total_capital=1000000)
result = nanshen.on_tip_received("600519", "贵州茅台", 1800, "大佬张", "业绩好")
result = nanshen.check_actions("600519", 1700)  # 检查下一步操作

# 组合风险
risk = RiskManager.calculate_portfolio_risk(positions)
```

### 5. 获取实时数据

```python
from market_data import MarketDataFetcher

fetcher = MarketDataFetcher()

# 获取强势板块
sectors = fetcher.get_a_share_sectors()

# 获取板块内个股
stocks = fetcher.get_sector_stocks("半导体")

# 获取美股数据
us_data = fetcher.get_us_market_data()

# 机构级数据（需要akshare）
fundamentals = fetcher.get_stock_fundamentals(["600519"])  # 基本面
flow = fetcher.get_fund_flow("600519")                     # 资金流向
north = fetcher.get_north_fund_flow()                      # 北向资金
enriched = fetcher.enrich_stocks_with_fundamentals(stocks) # 批量补充数据
```

## 策略详解

### 刀刀选股策略

**选股条件**：
1. 板块涨幅 ≥ 3%
2. 个股涨幅在板块内排名前30%
3. 换手率 3%-15%
4. 市值 50亿-500亿

**交易规则**：
- 买入：当前价格
- 止损：下跌8%
- 止盈：上涨15%
- 初始仓位：20%
- 加仓：下跌10%时加仓20%

### 梦圆选股策略

**选股逻辑**：
1. 获取美股科技巨头（苹果、英伟达、特斯拉等）个股表现
2. 筛选出大涨（涨幅≥2%）的科技巨头
3. 根据供应链映射，找到对应的A股供货商
4. 在供货商中按美股涨幅加权排序选股

**供货商映射示例**：
- 苹果(AAPL) → 立讯精密、歌尔股份、蓝思科技、鹏鼎控股
- 英伟达(NVDA) → 中际旭创、工业富联、沪电股份、长电科技
- 特斯拉(TSLA) → 宁德时代、拓普集团、德赛西威、三花智控
- 博通(AVGO) → 中际旭创、亨通光电、光迅科技
- AMD → 长电科技、通富微电、华天科技

**交易规则**：止损8%、止盈15%、初始仓位20%

---

### 价值投资策略

**选股条件**：PE<行业均值×0.8、PB<3、ROE>15%、股息率>2%、负债率<60%

**评分体系（满分100）**：PE(30分) + PB(20分) + ROE(25分) + 股息率(15分) + 负债率(10分)

**交易规则**：止损12%、止盈25%、分阶梯止盈(涨10%/20%/30%各卖一批)、单票最大25%、长线持有

### 多因子量化策略

**三因子模型**：质量(40%) + 价值(30%) + 动量(30%)
- 质量：ROE + 净利润增长 + 资产负债率
- 价值：PE + PB + 股息率
- 动量：涨幅动量 + 主力资金 + 换手率

**交易规则**：止损10%、止盈20%、评分≥80仓位15%、中线持有

### 资金流向策略

**评分体系**：主力净流入(40分) + 北向资金(30分) + 大单比例(30分)

**交易规则**：止损7%、止盈12%、涨5%/10%/15%分批减仓、短线持有

### 行业轮动策略

**经济周期配置**：
| 周期 | 优先行业 | 建议仓位 |
|------|----------|----------|
| 复苏期 | 汽车、房地产、家电、有色、建材 | 70% |
| 繁荣期 | 半导体、计算机、新能源、军工、机械 | 80% |
| 滞涨期 | 白酒、食品饮料、医药、公用事业、银行 | 50% |
| 衰退期 | 银行、保险、电力、高速公路 | 30% |

---

### 楠神策略（群友推票跟随）

**核心逻辑**：群友推荐 → 买1手底仓 → 按规则自动执行

**金字塔加仓**：底仓1手 → 跌5%加2手 → 跌10%加3手 → 跌18%加4手（满仓10手）

**止损规则**：持仓成本跌12%清仓 / 单票亏损超总资金3%清仓 / 持有30天未盈利清仓

**移动止盈**：涨幅超15%后启动，最高价回撤8%清仓

**分阶梯止盈**：涨10%卖1/3 → 涨20%卖1/3 → 涨30%清仓

**持仓限制**：同时跟踪5只，单只最大10手

---

### 持仓管理

**ATR仓位计算**：基于海龟交易法则，用2倍ATR作为止损距离计算可买股数

**分批建仓**：价格跌2%建50%、跌5%建30%、跌10%建20%

**分阶梯止盈**：涨10%卖30%、涨20%卖30%、涨30%卖40%

**组合风险约束**：单票≤25%、单行业≤35%、总仓位≤80%、最大回撤≤15%

## 文件结构

```
stock-skills/
├── SKILL.md                     # Hermes Agent 散户策略技能定义
├── SKILL_INST.md                # Hermes Agent 机构策略技能定义
├── SKILL_NANSHEN.md             # Hermes Agent 楠神策略技能定义
├── .claude/
│   └── skills/
│       ├── stock-selection.md         # Claude Code 散户策略技能
│       ├── institutional-strategy.md  # Claude Code 机构策略技能
│       └── nanshen-strategy.md        # Claude Code 楠神策略技能
├── README.md                    # 说明文档
├── requirements.txt             # Python依赖
├── stock_selector.py            # 核心选股逻辑（数据模型+散户策略）
├── institutional_strategy.py    # 机构策略模块（价值/多因子/资金流向/轮动+仓位管理+风险管理）
├── market_data.py               # 数据获取模块（akshare+新浪财经）
├── run_skill.py                 # 命令行入口（支持所有策略）
├── demo.py                      # 演示脚本
├── test_selector.py             # 散户策略单元测试
├── test_institutional.py        # 机构策略单元测试
└── test_sina.py                 # 新浪接口测试
```

## 数据源（国内可用，无需翻墙）

- **A股数据**：使用 [akshare](https://github.com/akfamily/akshare) 开源库
  - 数据源：东方财富、新浪财经等国内网站
  - 支持：实时行情、板块数据、个股K线、财务数据
- **美股数据**：通过akshare的新浪美股接口获取
  - 获取美股主要指数（纳斯达克、道琼斯、标普500）
  - 获取美股板块行情
- **备选方案**：
  - [tushare](https://tushare.pro/)：需要注册获取token，数据全面
  - [baostock](http://baostock.com/)：免费使用，历史数据丰富

## 风险提示

⚠️ 本技能仅为选股辅助工具，不构成投资建议。股市有风险，投资需谨慎。请根据自身风险承受能力做出投资决策。

## 常见问题

### Q1: akshare安装失败或报错
```bash
# 升级akshare到最新版本
pip install akshare --upgrade

# 如果网络慢，使用国内镜像
pip install akshare -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### Q2: 获取数据时超时
akshare默认超时时间较短，可以设置更长的超时：
```python
import akshare as ak
# akshare底层使用requests，可设置环境变量
import os
os.environ['AKSHARE_TIMEOUT'] = '30'
```

### Q3: 美股数据获取失败
美股接口可能不稳定，可使用备选方案：
```python
from market_data import MarketDataFetcher
fetcher = MarketDataFetcher()
# 使用备选方法
us_data = fetcher.get_us_market_data_alternative()
```

### Q4: 交易时间外无法获取实时数据
A股交易时间为工作日9:30-15:00，非交易时间只能获取历史数据。

## 许可证

MIT License
