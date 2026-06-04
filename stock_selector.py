#!/usr/bin/env python3
"""
股票选股工具
支持两种策略：刀刀选股和梦圆选股
"""

import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum


class Strategy(Enum):
    DAO = "dao"  # 刀刀选股策略
    MENGYUAN = "mengyuan"  # 梦圆选股策略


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
                signal = TradingSignal(
                    stock=stock,
                    strategy=Strategy.DAO,
                    buy_price=stock.price,
                    stop_loss=round(stock.price * 0.92, 2),  # 8%止损
                    take_profit=round(stock.price * 1.15, 2),  # 15%止盈
                    position_pct=20,  # 初始20%仓位
                    reason=f"板块{sector}龙头，涨幅{stock.change_pct}%，换手率{stock.turnover_rate}%",
                )
                signals.append(signal)

        return signals[:5]  # 最多推荐5只

    def select_by_mengyuan(self, stocks: List[Stock]) -> List[TradingSignal]:
        """
        梦圆选股策略
        根据美股走势选择A股板块
        """
        # 获取美股板块表现
        us_sectors = self.get_us_sectors()

        # 映射到A股板块
        target_sectors = self.map_us_to_a_sectors(us_sectors)

        # 筛选目标板块中的股票
        target_stocks = [
            s for s in stocks
            if s.sector in target_sectors
            and s.change_pct > 0
            and s.market_cap > 100
        ]

        # 按涨幅排序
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
    return f"""
股票代码: {signal.stock.code}
股票名称: {signal.stock.name}
当前价格: {signal.stock.price}
买入价格: {signal.buy_price}
止损价格: {signal.stop_loss} (下跌8%)
止盈价格: {signal.take_profit} (上涨15%)
初始仓位: {signal.position_pct}%
推荐理由: {signal.reason}
"""


def main():
    """主函数示例"""
    selector = StockSelector()

    # 示例股票数据
    sample_stocks = [
        Stock("000001", "平安银行", 12.5, 2.3, 50000000, 5.2, 200, "银行"),
        Stock("600519", "贵州茅台", 1800, 1.5, 300000, 0.8, 2200, "白酒"),
        Stock("002475", "立讯精密", 35.2, 4.8, 8000000, 8.5, 250, "消费电子"),
        Stock("300750", "宁德时代", 185, 3.2, 2000000, 6.1, 450, "锂电池"),
        Stock("688981", "中芯集成", 45.6, 6.5, 1500000, 12.3, 180, "半导体"),
        Stock("300059", "东方财富", 18.2, 2.8, 12000000, 9.5, 300, "券商"),
    ]

    print("=" * 50)
    print("刀刀选股策略推荐")
    print("=" * 50)
    dao_signals = selector.select_by_dao(sample_stocks)
    for signal in dao_signals:
        print(format_signal(signal))

    print("=" * 50)
    print("梦圆选股策略推荐")
    print("=" * 50)
    mengyuan_signals = selector.select_by_mengyuan(sample_stocks)
    for signal in mengyuan_signals:
        print(format_signal(signal))


if __name__ == "__main__":
    main()
