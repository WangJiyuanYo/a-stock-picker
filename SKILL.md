---
name: stock-selection
description: A股选股技能，支持刀刀选股（强势板块龙头）和梦圆选股（美股联动）两种策略，数据源使用新浪财经接口，国内无需翻墙
---

# A股选股助手

## 使用场景

当用户需要以下操作时加载此 skill：
- 选股、推荐股票、挑选股票
- 查看强势板块、板块涨幅
- 根据美股走势选A股
- 短线选股、龙头股筛选
- 仓位管理、止损止盈计算

## 环境准备

安装依赖：
```bash
pip install requests pandas numpy
```

可选依赖（获取板块数据）：
```bash
pip install akshare
```

## 具体步骤

### 1. 获取强势板块（刀刀选股）

使用 akshare 获取板块涨幅：
```python
import akshare as ak
df = ak.stock_board_industry_name_em()
# 筛选涨幅 >= 3% 的板块
strong_sectors = df[df["涨跌幅"] >= 3.0]
```

### 2. 获取美股科技巨头数据（梦圆选股）

使用新浪财经接口获取美股科技巨头个股行情：
```python
import requests
# 获取英伟达、苹果、特斯拉等科技巨头
stocks = {"NVDA": "gb_nvda", "AAPL": "gb_aapl", "TSLA": "gb_tsla"}
for code, sina in stocks.items():
    url = f"http://hq.sinajs.cn/list={sina}"
    resp = requests.get(url, headers={"Referer": "http://finance.sina.com.cn"}, timeout=10)
    # 解析涨跌幅：(price - pre_close) / pre_close * 100
```

筛选大涨（≥2%）的科技巨头，然后根据供货商映射找A股对应标的：
- 苹果 → 立讯精密、歌尔股份、蓝思科技
- 英伟达 → 中际旭创、工业富联、沪电股份
- 特斯拉 → 宁德时代、拓普集团、德赛西威
- 博通 → 中际旭创、亨通光电

### 3. 获取个股实时行情

使用新浪财经接口（免费、无需注册）：
```python
# 代码转换：600519 -> sh600519, 000001 -> sz000001
url = "http://hq.sinajs.cn/list=sh600519,sz000001"
resp = requests.get(url, headers={"Referer": "http://finance.sina.com.cn"})
```

### 4. 获取K线数据

```python
url = "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_data=/CN_MarketDataService.getKLineData"
params = {"symbol": "sh600519", "scale": 240, "ma": "no", "datalen": 30}
```

### 5. 筛选龙头股条件

- 涨幅在板块内排名前 30%
- 换手率 3%-15%
- 市值 50亿-500亿

### 6. 输出交易信号

```
股票代码: 688981
股票名称: 中芯集成
买入价格: 45.60
止损价格: 41.95 (下跌8%)
止盈价格: 52.44 (上涨15%)
初始仓位: 20%
推荐理由: 半导体板块龙头，涨幅6.5%
```

## 交易规则

| 项目 | 规则 |
|------|------|
| 初始仓位 | 总资金的 20% |
| 加仓条件 | 下跌 10% 时加仓 20% |
| 最大仓位 | 单只股票不超过 60% |
| 止损 | 买入价下跌 8% |
| 止盈 | 上涨 15%，到达后移动止盈 |

## 注意事项

- 新浪财经接口通过 `hq.sinajs.cn` 访问，需要设置 Referer 头
- 非交易时间（工作日 9:30-15:00 之外）只能获取收盘价
- akshare 的板块数据接口依赖东方财富，偶尔会变更，建议做好异常处理
- 美股数据有延迟，约 15 分钟更新一次
- 本 skill 仅为选股辅助，不构成投资建议
