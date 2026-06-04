# 股票选股技能 (Stock Selection Skill)

这是一个用于A股选股的 Hermes Agent 技能，支持两种选股策略。

## 功能特性

- **刀刀选股策略**：从强势板块中挑选走势相似的龙头股，适合短线交易
- **梦圆选股策略**：根据美股前一交易日表现，在A股对应板块中选股
- **仓位管理**：自动计算加仓点位和止损止盈价格
- **实时数据**：使用新浪财经接口，国内无需翻墙

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 1. 作为 Hermes Agent 技能使用

将 `SKILL.md` 文件放入 Hermes 的 skills 目录即可自动加载。

当用户提到"选股"、"推荐股票"、"强势板块"等关键词时，Hermes 会自动加载此 skill。

### 2. 作为Python脚本使用

```python
from stock_selector import StockSelector

selector = StockSelector()

# 获取股票列表后调用策略
signals = selector.select_by_dao(stocks)
for signal in signals:
    print(f"{signal.stock.name}: 买入价{signal.buy_price}, 止损{signal.stop_loss}")
```

### 3. 获取实时数据

```python
from market_data import MarketDataFetcher

fetcher = MarketDataFetcher()

# 获取强势板块
sectors = fetcher.get_a_share_sectors()

# 获取板块内个股
stocks = fetcher.get_sector_stocks("半导体")

# 获取美股数据
us_data = fetcher.get_us_market_data()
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
1. 获取美股前一交易日板块表现
2. 映射到A股对应板块
3. 在对应板块中筛选强势股

**板块映射**：
- 美股科技 → A股半导体、软件、人工智能
- 美股消费 → A股白酒、家电、食品饮料
- 美股医药 → A股创新药、医疗器械
- 美股金融 → A股银行、券商、保险
- 美股新能源 → A股光伏、锂电、风电

## 文件结构

```
stock-skills/
├── SKILL.md            # Hermes Agent 技能定义（核心文件）
├── README.md           # 说明文档
├── requirements.txt    # Python依赖
├── stock_selector.py   # 核心选股逻辑
├── market_data.py      # 数据获取模块（新浪财经接口）
├── run_skill.py        # 命令行入口
├── demo.py             # 演示脚本
├── test_selector.py    # 单元测试
└── test_sina.py        # 新浪接口测试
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
