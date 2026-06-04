#!/usr/bin/env python3
"""
选股器单元测试
"""

import unittest
from stock_selector import StockSelector, Stock, Strategy, TradingSignal, format_signal


class TestStockSelector(unittest.TestCase):
    """选股器测试类"""

    def setUp(self):
        self.selector = StockSelector()

        # 创建测试股票数据
        self.test_stocks = [
            Stock("000001", "平安银行", 12.5, 2.3, 50000000, 5.2, 200, "银行"),
            Stock("600519", "贵州茅台", 1800, 1.5, 300000, 0.8, 2200, "白酒"),
            Stock("002475", "立讯精密", 35.2, 4.8, 8000000, 8.5, 250, "消费电子"),
            Stock("300750", "宁德时代", 185, 3.2, 2000000, 6.1, 450, "锂电池"),
            Stock("688981", "中芯集成", 45.6, 6.5, 1500000, 12.3, 180, "半导体"),
            Stock("300059", "东方财富", 18.2, 2.8, 12000000, 9.5, 300, "券商"),
            Stock("002594", "比亚迪", 250, 3.8, 1800000, 7.2, 350, "新能源车"),
            Stock("601318", "中国平安", 48.5, 1.2, 8000000, 4.5, 500, "保险"),
            Stock("000858", "五粮液", 165, 2.1, 1200000, 3.8, 280, "白酒"),
            Stock("603259", "药明康德", 85, 5.2, 900000, 8.8, 220, "医药"),
        ]

    def test_filter_leading_stocks(self):
        """测试龙头股筛选"""
        # 平均涨幅3%
        leaders = self.selector.filter_leading_stocks(self.test_stocks, 3.0)

        # 应该筛选出涨幅较高的股票
        self.assertTrue(len(leaders) > 0)
        for stock in leaders:
            # 换手率应在3%-15%之间
            self.assertTrue(3.0 <= stock.turnover_rate <= 15.0)
            # 市值应在50-500亿之间
            self.assertTrue(50 <= stock.market_cap <= 500)

    def test_select_by_dao(self):
        """测试刀刀选股策略"""
        signals = self.selector.select_by_dao(self.test_stocks)

        # 应该有推荐信号
        self.assertTrue(len(signals) > 0)
        self.assertTrue(len(signals) <= 5)  # 最多5只

        for signal in signals:
            self.assertEqual(signal.strategy, Strategy.DAO)
            # 验证止损价（下跌8%）
            expected_stop_loss = round(signal.buy_price * 0.92, 2)
            self.assertAlmostEqual(signal.stop_loss, expected_stop_loss, places=2)
            # 验证止盈价（上涨15%）
            expected_take_profit = round(signal.buy_price * 1.15, 2)
            self.assertAlmostEqual(signal.take_profit, expected_take_profit, places=2)
            # 验证初始仓位20%
            self.assertEqual(signal.position_pct, 20)

    def test_select_by_mengyuan_with_us_surge(self):
        """测试梦圆选股策略（美股大涨科技股 → A股供货商）"""
        # 模拟美股科技巨头大涨
        us_surge = {"NVDA": 5.2, "TSLA": 3.8, "AAPL": 2.5}

        # 供货商股票池
        supplier_stocks = [
            Stock("002475", "立讯精密", 35.2, 4.8, 8000000, 8.5, 250, "消费电子"),
            Stock("300308", "中际旭创", 85.5, 5.1, 1800000, 9.2, 350, "通信设备"),
            Stock("300750", "宁德时代", 185, 5.5, 2000000, 7.8, 450, "锂电池"),
            Stock("601689", "拓普集团", 68.3, 3.8, 1200000, 7.5, 280, "汽车零部件"),
            Stock("600519", "贵州茅台", 1800, 0.5, 300000, 0.8, 2200, "白酒"),
        ]

        signals = self.selector.select_by_mengyuan(supplier_stocks, us_surge)

        # 应该有推荐信号
        self.assertTrue(len(signals) > 0)
        self.assertTrue(len(signals) <= 5)

        for signal in signals:
            self.assertEqual(signal.strategy, Strategy.MENGYUAN)
            # 验证止损止盈
            expected_stop_loss = round(signal.buy_price * 0.92, 2)
            self.assertAlmostEqual(signal.stop_loss, expected_stop_loss, places=2)
            # 验证reason包含供货商信息
            self.assertIn("供货", signal.reason)

        # 贵州茅台不是任何美股科技巨头的供货商，不应出现
        signal_codes = [s.stock.code for s in signals]
        self.assertNotIn("600519", signal_codes)

    def test_select_by_mengyuan_fallback(self):
        """测试梦圆选股策略回退到板块映射模式"""
        # 没有美股大涨数据时，应回退到板块映射
        signals = self.selector.select_by_mengyuan(self.test_stocks)

        # 应该有推荐信号（回退模式）
        self.assertTrue(len(signals) > 0)
        self.assertTrue(len(signals) <= 5)

        for signal in signals:
            self.assertEqual(signal.strategy, Strategy.MENGYUAN)

    def test_get_supplier_codes(self):
        """测试供货商映射"""
        us_surge = {"NVDA": 5.2, "TSLA": 3.8, "AAPL": 2.5}
        supplier_map = self.selector.get_supplier_codes(us_surge)

        # 应该有供货商
        self.assertTrue(len(supplier_map) > 0)

        # 立讯精密是苹果和英伟达的供货商
        self.assertIn("002475", supplier_map)
        # 宁德时代是特斯拉的供货商
        self.assertIn("300750", supplier_map)

        # 涨幅不足2%的不应出现
        us_surge_low = {"NVDA": 1.0}
        supplier_map_low = self.selector.get_supplier_codes(us_surge_low)
        self.assertEqual(len(supplier_map_low), 0)

    def test_calculate_position(self):
        """测试仓位计算"""
        # 未下跌，保持初始仓位
        position = self.selector.calculate_position(100, 100, 20)
        self.assertEqual(position, 20)

        # 下跌5%，保持初始仓位
        position = self.selector.calculate_position(95, 100, 20)
        self.assertEqual(position, 20)

        # 下跌10%，应加仓20%
        position = self.selector.calculate_position(90, 100, 20)
        self.assertEqual(position, 40)

        # 下跌15%，应加仓20%
        position = self.selector.calculate_position(85, 100, 20)
        self.assertEqual(position, 40)

    def test_us_to_a_mapping(self):
        """测试美股到A股的板块映射"""
        # 测试映射关系
        self.assertIn("半导体", self.selector.us_to_a_mapping["科技"])
        self.assertIn("白酒", self.selector.us_to_a_mapping["消费"])
        self.assertIn("创新药", self.selector.us_to_a_mapping["医药"])
        self.assertIn("银行", self.selector.us_to_a_mapping["金融"])
        self.assertIn("光伏", self.selector.us_to_a_mapping["新能源"])

    def test_map_us_to_a_sectors(self):
        """测试美股板块映射"""
        us_sectors = {
            "科技": 2.5,
            "消费": 1.2,
            "医药": -0.8,  # 下跌，不应映射
            "金融": 0.5,
        }

        a_sectors = self.selector.map_us_to_a_sectors(us_sectors)

        # 应该包含科技和消费的映射
        self.assertIn("半导体", a_sectors)
        self.assertIn("白酒", a_sectors)
        self.assertIn("银行", a_sectors)

        # 不应包含医药（因为下跌）
        self.assertNotIn("创新药", a_sectors)


class TestTradingSignal(unittest.TestCase):
    """交易信号测试类"""

    def test_format_signal(self):
        """测试信号格式化"""
        stock = Stock("688981", "中芯集成", 45.6, 6.5, 1500000, 12.3, 180, "半导体")
        signal = TradingSignal(
            stock=stock,
            strategy=Strategy.DAO,
            buy_price=45.6,
            stop_loss=41.95,
            take_profit=52.44,
            position_pct=20,
            reason="半导体龙头，涨幅6.5%",
        )

        formatted = format_signal(signal)

        self.assertIn("688981", formatted)
        self.assertIn("中芯集成", formatted)
        self.assertIn("45.6", formatted)
        self.assertIn("41.95", formatted)
        self.assertIn("52.44", formatted)


if __name__ == "__main__":
    unittest.main()
