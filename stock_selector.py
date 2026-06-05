#!/usr/bin/env python3
"""
股票选股工具
支持两种策略：刀刀选股和梦圆选股
"""

import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class Strategy(Enum):
    DAO = "dao"  # 刀刀选股策略
    MENGYUAN = "mengyuan"  # 梦圆选股策略
    VALUE = "value"  # 价值投资策略
    MULTI_FACTOR = "multi_factor"  # 多因子量化策略
    FUND_FLOW = "fund_flow"  # 资金流向策略
    SECTOR_ROTATION = "sector_rotation"  # 行业轮动策略
    NANSHEN = "nanshen"  # 楠神策略（群友推票跟随）


# 美股科技巨头 → A股供货商映射
# 用于梦圆策略：美股大涨科技股 → A股供货商
US_TECH_SUPPLIERS = {
    "AAPL": {
        "name": "苹果",
        "sina_code": "gb_aapl",
        "suppliers": [
            ("002475", "立讯精密", "消费电子", "精密组装、连接器"),
            ("002241", "歌尔股份", "消费电子", "声学器件"),
            ("300433", "蓝思科技", "消费电子", "玻璃盖板"),
            ("002938", "鹏鼎控股", "消费电子", "PCB板"),
            ("600584", "长电科技", "半导体", "封测"),
            ("002036", "联创电子", "消费电子", "摄像头模组"),
        ],
    },
    "NVDA": {
        "name": "英伟达",
        "sina_code": "gb_nvda",
        "suppliers": [
            ("603083", "剑桥科技", "通信设备", "光模块"),
            ("300308", "中际旭创", "通信设备", "800G光模块"),
            ("601138", "工业富联", "消费电子", "AI服务器代工"),
            ("002463", "沪电股份", "消费电子", "高端PCB"),
            ("688256", "寒武纪", "半导体", "AI芯片（竞合）"),
            ("600584", "长电科技", "半导体", "先进封装"),
        ],
    },
    "MSFT": {
        "name": "微软",
        "sina_code": "gb_msft",
        "suppliers": [
            ("601138", "工业富联", "消费电子", "服务器代工"),
            ("300136", "信维通信", "通信设备", "天线"),
            ("002463", "沪电股份", "消费电子", "服务器PCB"),
        ],
    },
    "TSLA": {
        "name": "特斯拉",
        "sina_code": "gb_tsla",
        "suppliers": [
            ("300750", "宁德时代", "锂电池", "动力电池"),
            ("002594", "比亚迪", "新能源车", "电池（竞合）"),
            ("601689", "拓普集团", "汽车零部件", "底盘、内饰"),
            ("002920", "德赛西威", "汽车零部件", "智能驾驶域控"),
            ("300124", "汇川技术", "电气设备", "电驱系统"),
            ("002050", "三花智控", "汽车零部件", "热管理"),
        ],
    },
    "AMD": {
        "name": "AMD",
        "sina_code": "gb_amd",
        "suppliers": [
            ("600584", "长电科技", "半导体", "封测"),
            ("002156", "通富微电", "半导体", "封测"),
            ("002185", "华天科技", "半导体", "封测"),
        ],
    },
    "AVGO": {
        "name": "博通",
        "sina_code": "gb_avgo",
        "suppliers": [
            ("300308", "中际旭创", "通信设备", "光模块"),
            ("600487", "亨通光电", "通信设备", "光纤光缆"),
            ("002281", "光迅科技", "通信设备", "光器件"),
        ],
    },
    "QCOM": {
        "name": "高通",
        "sina_code": "gb_qcom",
        "suppliers": [
            ("002600", "领益智造", "消费电子", "精密结构件"),
            ("002475", "立讯精密", "消费电子", "模组"),
        ],
    },
    "META": {
        "name": "Meta",
        "sina_code": "gb_meta",
        "suppliers": [
            ("300136", "信维通信", "通信设备", "VR/AR天线"),
            ("002241", "歌尔股份", "消费电子", "VR整机代工"),
            ("002475", "立讯精密", "消费电子", "VR/AR组件"),
        ],
    },
    "AMZN": {
        "name": "亚马逊",
        "sina_code": "gb_amzn",
        "suppliers": [
            ("601138", "工业富联", "消费电子", "服务器、云计算硬件"),
        ],
    },
    "GOOGL": {
        "name": "谷歌",
        "sina_code": "gb_googl",
        "suppliers": [
            ("601138", "工业富联", "消费电子", "服务器"),
            ("300308", "中际旭创", "通信设备", "光模块"),
        ],
    },
}


@dataclass
class Stock:
    """股票数据结构"""
    code: str
    name: str
    price: float
    change_pct: float
    volume: float
    turnover_rate: float
    market_cap: float
    sector: str
    supplier_of: str = ""  # 美股供货商关系（如 "NVDA" 表示是英伟达供货商）
    # 机构级扩展字段（基本面）
    pe: float = 0.0  # 市盈率
    pb: float = 0.0  # 市净率
    roe: float = 0.0  # 净资产收益率 (%)
    dividend_yield: float = 0.0  # 股息率 (%)
    revenue_growth: float = 0.0  # 营收增长率 (%)
    net_profit_growth: float = 0.0  # 净利润增长率 (%)
    debt_ratio: float = 0.0  # 资产负债率 (%)
    # 资金流向
    main_fund_flow: float = 0.0  # 主力资金净流入（万元）
    north_fund_flow: float = 0.0  # 北向资金净流入（万元）
    big_order_ratio: float = 0.0  # 大单比例 (%)
    # 技术指标
    atr: float = 0.0  # ATR（平均真实波幅）
    ma5: float = 0.0  # 5日均线
    ma20: float = 0.0  # 20日均线
    ma60: float = 0.0  # 60日均线


@dataclass
class Sector:
    """板块数据结构"""
    name: str
    change_pct: float
    stocks: List[Stock]


@dataclass
class TradingSignal:
    """交易信号"""
    stock: Stock
    strategy: Strategy
    buy_price: float
    stop_loss: float
    take_profit: float
    position_pct: float
    reason: str
    # 机构级扩展字段
    take_profit_levels: List[Dict] = None  # 分阶梯止盈 [{price, sell_pct, trigger_pct}]
    max_position: float = 60.0  # 最大允许仓位 (%)
    holding_period: str = "short"  # 持有周期: short(短线)/medium(中线)/long(长线)
    risk_reward_ratio: float = 0.0  # 风险收益比
    confidence: float = 0.0  # 策略置信度 (0-100)
    # 建仓评估字段
    entry_score: float = 0.0  # 建仓评分 (0-100)
    entry_advice: str = ""  # 建仓建议: "可以建仓" / "建议观望"
    entry_reasons: List[str] = None  # 评分依据明细

    def __post_init__(self):
        if self.take_profit_levels is None:
            self.take_profit_levels = []
        if self.entry_reasons is None:
            self.entry_reasons = []


@dataclass
class PositionPlan:
    """仓位管理计划"""
    stock_code: str
    stock_name: str
    current_price: float
    # 建仓计划
    total_position_pct: float  # 目标总仓位 (%)
    build_steps: List[Dict] = None  # 分批建仓 [{price, pct, trigger}]
    # 减仓计划
    reduce_steps: List[Dict] = None  # 分批减仓 [{price, pct, trigger}]
    # 止损止盈
    stop_loss: float = 0.0
    stop_loss_type: str = "fixed"  # fixed(固定)/trailing(移动)/time(时间)
    take_profit_levels: List[Dict] = None  # 分阶梯止盈
    # 风险参数
    max_loss_pct: float = 2.0  # 单票最大亏损占总资金比例 (%)
    holding_days_limit: int = 0  # 最大持有天数，0=不限
    # 建仓状态
    current_position_pct: float = 0.0  # 当前已建仓位 (%)
    avg_cost: float = 0.0  # 持仓成本

    def __post_init__(self):
        if self.build_steps is None:
            self.build_steps = []
        if self.reduce_steps is None:
            self.reduce_steps = []
        if self.take_profit_levels is None:
            self.take_profit_levels = []


@dataclass
class RiskMetrics:
    """组合风险指标"""
    total_exposure: float = 0.0  # 总仓位 (%)
    sector_exposure: Dict[str, float] = None  # 各行业仓位占比
    max_single_position: float = 0.0  # 最大单票仓位 (%)
    portfolio_beta: float = 1.0  # 组合 beta
    correlation_matrix: Dict = None  # 持仓相关性
    max_drawdown_limit: float = 15.0  # 最大回撤限制 (%)
    current_drawdown: float = 0.0  # 当前回撤 (%)
    var_95: float = 0.0  # 95% VaR（日度）
    sharpe_ratio: float = 0.0  # 夏普比率

    def __post_init__(self):
        if self.sector_exposure is None:
            self.sector_exposure = {}
        if self.correlation_matrix is None:
            self.correlation_matrix = {}


# ============================================================
# 楠神策略数据模型
# ============================================================

# 楠神持仓阶段
NANSHEN_STAGES = {
    "pending": "等待买入（涨停等原因）",
    "base": "底仓（1手）",
    "add1": "第1次加仓后（3手）",
    "add2": "第2次加仓后（6手）",
    "full": "满仓（10手）",
    "tp1": "止盈第1档已卖（剩2/3）",
    "tp2": "止盈第2档已卖（剩1/3）",
    "closed": "已清仓",
}

# 楠神加仓阶梯
NANSHEN_ADD_STEPS = [
    {"drop_pct": 5,  "lots": 2, "desc": "跌5%加2手"},
    {"drop_pct": 10, "lots": 3, "desc": "跌10%加3手"},
    {"drop_pct": 18, "lots": 4, "desc": "跌18%加4手"},
]


@dataclass
class GroupTipSignal:
    """群友推荐信号"""
    stock_code: str        # 股票代码
    stock_name: str        # 股票名称
    tip_time: datetime     # 推荐时间
    tipper: str            # 群友昵称
    reason: str = ""       # 推荐理由
    entry_price: float = 0.0  # 底仓买入价（0=尚未买入）


@dataclass
class NanshenPosition:
    """楠神策略持仓"""
    stock_code: str
    stock_name: str
    entry_price: float          # 底仓买入价
    avg_cost: float             # 当前持仓成本
    total_shares: int           # 总持仓股数
    current_stage: str          # 当前阶段（见 NANSHEN_STAGES）
    build_count: int            # 已加仓次数（0=底仓, 1-3=加仓）
    last_add_time: datetime     # 上次加仓时间
    highest_price: float        # 持仓期间最高价
    entry_time: datetime        # 建仓时间
    tipper: str                 # 推荐人
    reason: str = ""            # 推荐理由
    take_profit_sold: int = 0   # 已止盈卖出次数（0-3）
    current_price: float = 0.0  # 最新价格
    pnl_pct: float = 0.0       # 当前盈亏比例 (%)
    holding_days: int = 0       # 持有天数
    next_action: str = ""       # 下一步操作建议


class StockSelector:
    """选股器"""

    def __init__(self):
        self.us_to_a_mapping = {
            "科技": ["半导体", "软件开发", "人工智能", "计算机应用"],
            "消费": ["白酒", "家电", "食品饮料", "零售"],
            "医药": ["创新药", "医疗器械", "生物医药", "中药"],
            "金融": ["银行", "券商", "保险", "多元金融"],
            "新能源": ["光伏", "锂电池", "风电", "储能"],
            "工业": ["机械", "军工", "航空航天"],
            "房地产": ["房地产开发", "房地产服务"],
        }

    def get_strong_sectors(self, min_change: float = 3.0) -> List[Sector]:
        """
        获取强势板块
        实际使用时需要接入数据源
        """
        # 示例数据，实际需要接入API
        sectors = [
            Sector(name="半导体", change_pct=4.5, stocks=[]),
            Sector(name="人工智能", change_pct=3.8, stocks=[]),
            Sector(name="新能源车", change_pct=3.2, stocks=[]),
            Sector(name="光伏", change_pct=2.1, stocks=[]),
            Sector(name="白酒", change_pct=-0.5, stocks=[]),
        ]

        return [s for s in sectors if s.change_pct >= min_change]

    def get_us_sectors(self) -> Dict[str, float]:
        """
        获取美股板块表现
        实际使用时需要接入Yahoo Finance等数据源
        """
        # 示例数据
        return {
            "科技": 2.5,
            "消费": 1.2,
            "医药": -0.8,
            "金融": 0.5,
            "新能源": 3.1,
            "工业": 0.3,
        }

    def map_us_to_a_sectors(self, us_sectors: Dict[str, float]) -> List[str]:
        """
        将美股板块映射到A股板块
        只返回涨幅为正的板块
        """
        a_sectors = []
        for us_sector, change in us_sectors.items():
            if change > 0 and us_sector in self.us_to_a_mapping:
                a_sectors.extend(self.us_to_a_mapping[us_sector])
        return a_sectors

    def filter_leading_stocks(
        self,
        stocks: List[Stock],
        sector_avg_change: float,
    ) -> List[Stock]:
        """
        筛选龙头股
        条件：
        1. 涨幅在板块内排名前30%
        2. 成交量放大
        3. 换手率适中（3%-15%）
        4. 市值适中（50亿-500亿）
        """
        if not stocks:
            return []

        # 按涨幅排序
        sorted_stocks = sorted(stocks, key=lambda x: x.change_pct, reverse=True)

        # 取前30%
        top_count = max(1, len(sorted_stocks) // 3)
        candidates = sorted_stocks[:top_count]

        # 应用其他筛选条件
        filtered = []
        for stock in candidates:
            if (
                3.0 <= stock.turnover_rate <= 15.0
                and 50 <= stock.market_cap <= 500
                and stock.change_pct > sector_avg_change * 0.8
            ):
                filtered.append(stock)

        return filtered

    def evaluate_entry_signal(self, stock: Stock) -> Tuple[float, str, List[str]]:
        """
        建仓可行性评估
        技术面(40分) + 基本面(30分) + 资金面(30分) = 100分
        返回: (总分, 建议, 评分依据列表)
        """
        score = 0.0
        reasons = []

        # ===== 技术面 (40分) =====
        tech_score = 0

        # 均线排列 (20分)
        if stock.ma5 > 0 and stock.ma20 > 0 and stock.ma60 > 0:
            if stock.ma5 > stock.ma20 > stock.ma60:
                tech_score += 20
                reasons.append("[+] 均线多头排列 (+20)")
            elif stock.ma5 > stock.ma20:
                tech_score += 12
                reasons.append("[+] 短期均线向上 (+12)")
            elif stock.price > stock.ma60:
                tech_score += 6
                reasons.append("[+] 股价在60日均线上方 (+6)")
            else:
                reasons.append("[-] 均线空头排列 (+0)")
        else:
            tech_score += 10  # 无均线数据给基础分
            reasons.append("[~] 均线数据缺失 (+10)")

        # ATR波动合理性 (10分) — ATR/价格在2%-6%为佳
        if stock.atr > 0 and stock.price > 0:
            atr_pct = stock.atr / stock.price * 100
            if 2.0 <= atr_pct <= 6.0:
                tech_score += 10
                reasons.append(f"[+] 波动率合理 {atr_pct:.1f}% (+10)")
            elif atr_pct < 2.0:
                tech_score += 6
                reasons.append(f"[~] 波动率偏低 {atr_pct:.1f}% (+6)")
            else:
                tech_score += 3
                reasons.append(f"[-] 波动率偏高 {atr_pct:.1f}% (+3)")
        else:
            tech_score += 5
            reasons.append("[~] ATR数据缺失 (+5)")

        # 涨幅合理性 (10分) — 2%-8%适度上涨最佳
        if 2.0 <= stock.change_pct <= 8.0:
            tech_score += 10
            reasons.append(f"[+] 涨幅适度 {stock.change_pct}% (+10)")
        elif 0 < stock.change_pct < 2.0:
            tech_score += 5
            reasons.append(f"[~] 涨幅偏小 {stock.change_pct}% (+5)")
        elif 8.0 < stock.change_pct <= 15.0:
            tech_score += 4
            reasons.append(f"[-] 涨幅偏大，追高风险 {stock.change_pct}% (+4)")
        else:
            tech_score += 0
            reasons.append(f"[-] 涨幅过大，不建议追高 {stock.change_pct}% (+0)")

        score += tech_score

        # ===== 基本面 (30分) =====
        fund_score = 0

        # PE估值 (10分)
        if stock.pe > 0:
            if stock.pe <= 15:
                fund_score += 10
                reasons.append(f"[+] PE估值合理 {stock.pe:.1f} (+10)")
            elif stock.pe <= 30:
                fund_score += 6
                reasons.append(f"[~] PE偏高 {stock.pe:.1f} (+6)")
            elif stock.pe <= 60:
                fund_score += 2
                reasons.append(f"[-] PE过高 {stock.pe:.1f} (+2)")
            else:
                reasons.append(f"[-] PE极高 {stock.pe:.1f} (+0)")
        else:
            fund_score += 3
            reasons.append("[~] PE数据缺失 (+3)")

        # PB估值 (10分)
        if stock.pb > 0:
            if stock.pb <= 2.0:
                fund_score += 10
                reasons.append(f"[+] PB估值合理 {stock.pb:.2f} (+10)")
            elif stock.pb <= 5.0:
                fund_score += 5
                reasons.append(f"[~] PB偏高 {stock.pb:.2f} (+5)")
            else:
                fund_score += 1
                reasons.append(f"[-] PB过高 {stock.pb:.2f} (+1)")
        else:
            fund_score += 3
            reasons.append("[~] PB数据缺失 (+3)")

        # ROE盈利能力 (10分)
        if stock.roe > 0:
            if stock.roe >= 15:
                fund_score += 10
                reasons.append(f"[+] ROE优秀 {stock.roe:.1f}% (+10)")
            elif stock.roe >= 10:
                fund_score += 7
                reasons.append(f"[+] ROE良好 {stock.roe:.1f}% (+7)")
            elif stock.roe >= 5:
                fund_score += 4
                reasons.append(f"[~] ROE一般 {stock.roe:.1f}% (+4)")
            else:
                fund_score += 1
                reasons.append(f"[-] ROE偏低 {stock.roe:.1f}% (+1)")
        else:
            fund_score += 3
            reasons.append("[~] ROE数据缺失 (+3)")

        score += fund_score

        # ===== 资金面 (30分) =====
        money_score = 0

        # 主力资金流向 (15分)
        if stock.main_fund_flow > 5000:
            money_score += 15
            reasons.append(f"[+] 主力资金大幅流入 {stock.main_fund_flow:.0f}万 (+15)")
        elif stock.main_fund_flow > 0:
            money_score += 10
            reasons.append(f"[+] 主力资金净流入 {stock.main_fund_flow:.0f}万 (+10)")
        elif stock.main_fund_flow > -3000:
            money_score += 4
            reasons.append(f"[~] 主力资金小幅流出 {stock.main_fund_flow:.0f}万 (+4)")
        else:
            reasons.append(f"[-] 主力资金大幅流出 {stock.main_fund_flow:.0f}万 (+0)")

        # 北向资金 (15分)
        if stock.north_fund_flow > 3000:
            money_score += 15
            reasons.append(f"[+] 北向资金大幅流入 {stock.north_fund_flow:.0f}万 (+15)")
        elif stock.north_fund_flow > 0:
            money_score += 10
            reasons.append(f"[+] 北向资金净流入 {stock.north_fund_flow:.0f}万 (+10)")
        elif stock.north_fund_flow > -2000:
            money_score += 4
            reasons.append(f"[~] 北向资金小幅流出 {stock.north_fund_flow:.0f}万 (+4)")
        else:
            reasons.append(f"[-] 北向资金大幅流出 {stock.north_fund_flow:.0f}万 (+0)")

        score += money_score

        # 建仓建议
        if score >= 60:
            advice = "可以建仓"
        else:
            advice = "建议观望"

        return score, advice, reasons

    def select_by_dao(self, stocks: List[Stock]) -> List[TradingSignal]:
        """
        刀刀选股策略
        从强势板块中挑选走势近似相似的龙头股
        """
        signals = []

        # 按板块分组
        sector_stocks = {}
        for stock in stocks:
            if stock.sector not in sector_stocks:
                sector_stocks[stock.sector] = []
            sector_stocks[stock.sector].append(stock)

        for sector, sector_stock_list in sector_stocks.items():
            if not sector_stock_list:
                continue

            # 计算板块平均涨幅
            avg_change = sum(s.change_pct for s in sector_stock_list) / len(sector_stock_list)

            # 筛选龙头股
            leaders = self.filter_leading_stocks(sector_stock_list, avg_change)

            for stock in leaders:
                # 建仓可行性评估
                entry_score, entry_advice, entry_reasons = self.evaluate_entry_signal(stock)

                signal = TradingSignal(
                    stock=stock,
                    strategy=Strategy.DAO,
                    buy_price=stock.price,
                    stop_loss=round(stock.price * 0.92, 2),  # 8%止损
                    take_profit=round(stock.price * 1.15, 2),  # 15%止盈
                    position_pct=20,  # 初始20%仓位
                    reason=f"板块{sector}龙头，涨幅{stock.change_pct}%，换手率{stock.turnover_rate}%",
                    entry_score=entry_score,
                    entry_advice=entry_advice,
                    entry_reasons=entry_reasons,
                )
                signals.append(signal)

        return signals[:5]  # 最多推荐5只

    def get_supplier_codes(self, us_surge_stocks: Dict[str, float]) -> Dict[str, List[Dict]]:
        """
        根据美股大涨科技股，获取对应的A股供货商列表
        us_surge_stocks: {美股代码: 涨幅%}，如 {"NVDA": 5.2, "TSLA": 3.8}
        返回: {A股代码: [{us_code, us_name, sector, supply_desc}]}
        """
        supplier_map = {}  # A股代码 → 供货关系列表

        for us_code, change_pct in us_surge_stocks.items():
            if change_pct < 2.0:  # 涨幅不足2%不算大涨
                continue
            if us_code not in US_TECH_SUPPLIERS:
                continue

            us_info = US_TECH_SUPPLIERS[us_code]
            for code, name, sector, desc in us_info["suppliers"]:
                if code not in supplier_map:
                    supplier_map[code] = []
                supplier_map[code].append({
                    "us_code": us_code,
                    "us_name": us_info["name"],
                    "us_change": change_pct,
                    "sector": sector,
                    "supply_desc": desc,
                })

        return supplier_map

    def select_by_mengyuan(
        self,
        stocks: List[Stock],
        us_surge_stocks: Dict[str, float] = None,
    ) -> List[TradingSignal]:
        """
        梦圆选股策略（美股大涨科技股 → A股供货商）
        us_surge_stocks: {美股代码: 涨幅%}，如 {"NVDA": 5.2, "TSLA": 3.8}
        """
        if us_surge_stocks is None:
            us_surge_stocks = {}

        # 获取大涨美股对应的A股供货商映射
        supplier_map = self.get_supplier_codes(us_surge_stocks)

        # 如果没有提供美股数据或没有匹配的供货商，回退到板块映射模式
        if not supplier_map:
            us_sectors = self.get_us_sectors()
            target_sectors = self.map_us_to_a_sectors(us_sectors)
            target_stocks = [
                s for s in stocks
                if s.sector in target_sectors
                and s.change_pct > 0
                and s.market_cap > 100
            ]
            target_stocks.sort(key=lambda x: x.change_pct, reverse=True)

            signals = []
            for stock in target_stocks[:5]:
                signal = TradingSignal(
                    stock=stock,
                    strategy=Strategy.MENGYUAN,
                    buy_price=stock.price,
                    stop_loss=round(stock.price * 0.92, 2),
                    take_profit=round(stock.price * 1.15, 2),
                    position_pct=20,
                    reason=f"美股联动板块{stock.sector}，涨幅{stock.change_pct}%",
                )
                signals.append(signal)
            return signals

        # 供货商模式：从stocks中匹配供货商
        stock_by_code = {s.code: s for s in stocks}
        matched_stocks = []

        for code, relations in supplier_map.items():
            if code in stock_by_code:
                stock = stock_by_code[code]
                # 标记供货关系
                stock.supplier_of = relations[0]["us_code"]
                matched_stocks.append((stock, relations))

        # 按美股涨幅加权排序（关联的美股涨得越多，排名越靠前）
        def sort_key(item):
            stock, relations = item
            max_us_change = max(r["us_change"] for r in relations)
            return max_us_change

        matched_stocks.sort(key=sort_key, reverse=True)

        signals = []
        for stock, relations in matched_stocks[:5]:
            # 构建供货关系描述
            us_names = []
            for r in relations:
                us_names.append(f"{r['us_name']}(+{r['us_change']:.1f}%)")
            us_desc = "、".join(us_names[:2])  # 最多显示2个美股客户

            supply_descs = list(set(r["supply_desc"] for r in relations))
            supply_desc = "、".join(supply_descs[:2])

            signal = TradingSignal(
                stock=stock,
                strategy=Strategy.MENGYUAN,
                buy_price=stock.price,
                stop_loss=round(stock.price * 0.92, 2),
                take_profit=round(stock.price * 1.15, 2),
                position_pct=20,
                reason=f"美股大涨供货商｜{us_desc}供应商，供货{supply_desc}，A股涨幅{stock.change_pct}%",
            )
            signals.append(signal)

        return signals

    def calculate_position(
        self,
        current_price: float,
        buy_price: float,
        initial_position: float,
    ) -> float:
        """
        计算仓位
        规则：下跌10%加仓20%
        """
        drop_pct = (buy_price - current_price) / buy_price * 100

        if drop_pct >= 10:
            # 已经下跌10%，应该加仓
            return initial_position + 20

        return initial_position


def format_signal(signal: TradingSignal) -> str:
    """格式化交易信号输出"""
    lines = [
        f"股票代码: {signal.stock.code}",
        f"股票名称: {signal.stock.name}",
        f"当前价格: {signal.stock.price}",
        f"买入价格: {signal.buy_price}",
        f"止损价格: {signal.stop_loss} (下跌8%)",
        f"止盈价格: {signal.take_profit} (上涨15%)",
        f"初始仓位: {signal.position_pct}%",
        f"推荐理由: {signal.reason}",
    ]

    # 建仓评估信息
    if signal.entry_score > 0:
        advice_icon = "✅" if signal.entry_advice == "可以建仓" else "⚠️"
        lines.append(f"建仓评分: {signal.entry_score:.0f}/100")
        lines.append(f"建仓建议: {advice_icon} {signal.entry_advice}")
        if signal.entry_reasons:
            lines.append("评分依据:")
            for reason in signal.entry_reasons:
                lines.append(f"  {reason}")

    # 机构级扩展信息
    if signal.take_profit_levels:
        lines.append("分阶梯止盈:")
        for level in signal.take_profit_levels:
            lines.append(
                f"  涨幅{level['trigger_pct']}%时卖出{level['sell_pct']}%"
            )
    if signal.holding_period != "short":
        period_map = {"medium": "中线(1-3个月)", "long": "长线(3个月以上)"}
        lines.append(f"建议持有: {period_map.get(signal.holding_period, signal.holding_period)}")
    if signal.risk_reward_ratio > 0:
        lines.append(f"风险收益比: {signal.risk_reward_ratio:.2f}")
    if signal.confidence > 0:
        lines.append(f"策略置信度: {signal.confidence:.0f}%")
    if signal.max_position < 60:
        lines.append(f"最大仓位: {signal.max_position}%")

    return "\n".join(lines)


def format_position_plan(plan: PositionPlan) -> str:
    """格式化仓位管理计划"""
    lines = [
        f"{'='*50}",
        f"仓位管理计划: {plan.stock_name} ({plan.stock_code})",
        f"{'='*50}",
        f"当前价格: {plan.current_price}",
        f"目标总仓位: {plan.total_position_pct}%",
        f"当前已建仓位: {plan.current_position_pct}%",
        f"持仓成本: {plan.avg_cost}",
    ]

    if plan.build_steps:
        lines.append("\n【建仓计划】")
        for i, step in enumerate(plan.build_steps, 1):
            lines.append(
                f"  第{i}批: {step['trigger']} -> 买入{step['pct']}%"
                f"  (参考价: {step['price']})"
            )

    if plan.reduce_steps:
        lines.append("\n【减仓计划】")
        for i, step in enumerate(plan.reduce_steps, 1):
            lines.append(
                f"  第{i}批: {step['trigger']} -> 卖出{step['pct']}%"
                f"  (参考价: {step['price']})"
            )

    if plan.stop_loss > 0:
        lines.append(f"\n止损价格: {plan.stop_loss} ({plan.stop_loss_type})")

    if plan.take_profit_levels:
        lines.append("\n【止盈计划】")
        for level in plan.take_profit_levels:
            lines.append(
                f"  涨幅{level['trigger_pct']}% -> 卖出{level['sell_pct']}%"
            )

    if plan.max_loss_pct > 0:
        lines.append(f"\n单票最大亏损: 总资金的{plan.max_loss_pct}%")
    if plan.holding_days_limit > 0:
        lines.append(f"最大持有天数: {plan.holding_days_limit}天")

    return "\n".join(lines)


def format_risk_metrics(risk: RiskMetrics) -> str:
    """格式化风险指标"""
    lines = [
        f"{'='*50}",
        f"组合风险分析报告",
        f"{'='*50}",
        f"总仓位: {risk.total_exposure:.1f}%",
        f"最大单票仓位: {risk.max_single_position:.1f}%",
        f"组合Beta: {risk.portfolio_beta:.2f}",
        f"当前回撤: {risk.current_drawdown:.2f}%",
        f"最大回撤限制: {risk.max_drawdown_limit:.1f}%",
        f"95%VaR(日度): {risk.var_95:.2f}%",
        f"夏普比率: {risk.sharpe_ratio:.2f}",
    ]

    if risk.sector_exposure:
        lines.append("\n【行业仓位分布】")
        for sector, pct in sorted(
            risk.sector_exposure.items(), key=lambda x: x[1], reverse=True
        ):
            bar = "█" * int(pct / 2)
            lines.append(f"  {sector:<10} {pct:5.1f}% {bar}")

    # 风险警告
    warnings = []
    if risk.total_exposure > 80:
        warnings.append("⚠️ 总仓位过高，建议控制在80%以内")
    if risk.max_single_position > 25:
        warnings.append("⚠️ 单票仓位过重，建议不超过25%")
    if risk.current_drawdown > risk.max_drawdown_limit * 0.8:
        warnings.append("⚠️ 接近最大回撤限制，考虑减仓")
    if any(pct > 30 for pct in risk.sector_exposure.values()):
        warnings.append("⚠️ 行业集中度过高，建议分散配置")

    if warnings:
        lines.append("\n【风险警告】")
        lines.extend(f"  {w}" for w in warnings)

    return "\n".join(lines)


def format_nanshen_position(pos: NanshenPosition) -> str:
    """格式化楠神策略持仓状态"""
    # 盈亏颜色标记
    pnl_icon = "📈" if pos.pnl_pct >= 0 else "📉"
    stage_desc = NANSHEN_STAGES.get(pos.current_stage, pos.current_stage)

    lines = [
        f"{'─'*45}",
        f"  {pos.stock_name} ({pos.stock_code})  {pnl_icon} {pos.pnl_pct:+.2f}%",
        f"{'─'*45}",
        f"  推荐人: {pos.tipper}",
        f"  推荐理由: {pos.reason}" if pos.reason else "",
        f"  阶段: {stage_desc}",
        f"  持仓: {pos.total_shares}股 | 成本: {pos.avg_cost:.2f} | 现价: {pos.current_price:.2f}",
        f"  底仓价: {pos.entry_price:.2f} | 最高价: {pos.highest_price:.2f}",
        f"  持有天数: {pos.holding_days}天",
        f"  ➡️ 下一步: {pos.next_action}",
    ]
    return "\n".join(l for l in lines if l)


def main():
    """主函数示例"""
    selector = StockSelector()

    # 示例股票数据（包含美股供货商）
    sample_stocks = [
        Stock("000001", "平安银行", 12.5, 2.3, 50000000, 5.2, 200, "银行"),
        Stock("600519", "贵州茅台", 1800, 1.5, 300000, 0.8, 2200, "白酒"),
        Stock("002475", "立讯精密", 35.2, 4.8, 8000000, 8.5, 250, "消费电子"),
        Stock("300750", "宁德时代", 185, 3.2, 2000000, 6.1, 450, "锂电池"),
        Stock("688981", "中芯集成", 45.6, 6.5, 1500000, 12.3, 180, "半导体"),
        Stock("300059", "东方财富", 18.2, 2.8, 12000000, 9.5, 300, "券商"),
        Stock("300308", "中际旭创", 85.5, 5.1, 1800000, 9.2, 350, "通信设备"),
        Stock("601689", "拓普集团", 68.3, 3.8, 1200000, 7.5, 280, "汽车零部件"),
        Stock("002241", "歌尔股份", 22.5, 2.6, 3000000, 6.8, 150, "消费电子"),
        Stock("600584", "长电科技", 28.8, 4.2, 2500000, 8.1, 200, "半导体"),
    ]

    print("=" * 50)
    print("刀刀选股策略推荐")
    print("=" * 50)
    dao_signals = selector.select_by_dao(sample_stocks)
    for signal in dao_signals:
        print(format_signal(signal))

    print("=" * 50)
    print("梦圆选股策略推荐（美股大涨科技股→A股供货商）")
    print("=" * 50)
    # 模拟美股科技巨头大涨
    us_surge = {"NVDA": 5.2, "TSLA": 3.8, "AAPL": 2.5}
    mengyuan_signals = selector.select_by_mengyuan(sample_stocks, us_surge)
    for signal in mengyuan_signals:
        print(format_signal(signal))


if __name__ == "__main__":
    main()
