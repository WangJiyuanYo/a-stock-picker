#!/usr/bin/env python3
"""
机构策略单元测试
"""

import unittest
from stock_selector import Stock, TradingSignal, PositionPlan, RiskMetrics, Strategy
from institutional_strategy import (
    ValueSelector,
    MultiFactorSelector,
    FundFlowSelector,
    SectorRotationSelector,
    EconomicCycle,
    CYCLE_SECTOR_MAPPING,
    PositionManager,
    RiskManager,
    InstitutionalSelector,
    NanshenStrategy,
)


def make_stock(**kwargs):
    """创建测试用股票的辅助函数"""
    defaults = {
        "code": "600519", "name": "贵州茅台", "price": 1800.0,
        "change_pct": 1.5, "volume": 300000, "turnover_rate": 0.8,
        "market_cap": 22000, "sector": "白酒",
        "pe": 30, "pb": 10, "roe": 32, "dividend_yield": 1.8,
        "revenue_growth": 15, "net_profit_growth": 18, "debt_ratio": 20,
        "main_fund_flow": 8000, "north_fund_flow": 5000, "big_order_ratio": 15,
    }
    defaults.update(kwargs)
    return Stock(**defaults)


class TestValueSelector(unittest.TestCase):
    """价值投资选股测试"""

    def test_score_stock_high_value(self):
        """测试高价值股票评分"""
        stock = make_stock(pe=8, pb=1.0, roe=20, dividend_yield=5, debt_ratio=25)
        score = ValueSelector.score_stock(stock)
        # PE: 30, PB: 20, ROE: 25, 股息率: 15, 负债率: 10 = 100
        self.assertGreaterEqual(score, 90)

    def test_score_stock_low_value(self):
        """测试低价值股票评分"""
        stock = make_stock(pe=50, pb=8, roe=5, dividend_yield=0, debt_ratio=80)
        score = ValueSelector.score_stock(stock)
        self.assertLess(score, 30)

    def test_score_stock_medium(self):
        """测试中等价值股票"""
        stock = make_stock(pe=15, pb=2.0, roe=15, dividend_yield=2, debt_ratio=45)
        score = ValueSelector.score_stock(stock)
        self.assertGreater(score, 40)
        self.assertLess(score, 80)

    def test_intrinsic_value(self):
        """测试内在价值计算"""
        stock = make_stock(pe=20, price=100)
        intrinsic = ValueSelector.calculate_intrinsic_value(stock, growth_rate=0.1)
        self.assertGreater(intrinsic, 0)

    def test_select_filters_negative_pe(self):
        """测试过滤负PE股票"""
        stocks = [
            make_stock(code="001", pe=-5, pb=1, roe=20, dividend_yield=3),
            make_stock(code="002", pe=8, pb=1, roe=20, dividend_yield=5, debt_ratio=25),
        ]
        signals = ValueSelector.select(stocks, min_score=50)
        # 负PE的应该被过滤
        for signal in signals:
            self.assertNotEqual(signal.stock.code, "001")

    def test_select_returns_trading_signals(self):
        """测试返回正确的TradingSignal类型"""
        stock = make_stock(pe=8, pb=1.0, roe=20, dividend_yield=5, debt_ratio=25)
        signals = ValueSelector.select([stock], min_score=50)
        if signals:
            self.assertIsInstance(signals[0], TradingSignal)
            self.assertEqual(signals[0].strategy, Strategy.VALUE)
            self.assertEqual(signals[0].holding_period, "long")

    def test_select_tiered_take_profit(self):
        """测试分阶梯止盈"""
        stock = make_stock(pe=8, pb=1, roe=20, dividend_yield=5, debt_ratio=25)
        signals = ValueSelector.select([stock], min_score=50)
        if signals:
            self.assertTrue(len(signals[0].take_profit_levels) > 0)


class TestMultiFactorSelector(unittest.TestCase):
    """多因子量化选股测试"""

    def test_quality_score_high(self):
        """测试高质量股票"""
        stock = make_stock(roe=28, net_profit_growth=35, debt_ratio=25)
        score = MultiFactorSelector.quality_score(stock)
        self.assertGreaterEqual(score, 85)

    def test_quality_score_low(self):
        """测试低质量股票"""
        stock = make_stock(roe=5, net_profit_growth=-10, debt_ratio=80)
        score = MultiFactorSelector.quality_score(stock)
        self.assertLess(score, 20)

    def test_value_score_high(self):
        """测试高价值因子"""
        stock = make_stock(pe=6, pb=0.8, dividend_yield=5)
        score = MultiFactorSelector.value_score(stock)
        self.assertGreaterEqual(score, 80)

    def test_momentum_score_balanced(self):
        """测试动量因子（适度上涨）"""
        stock = make_stock(change_pct=5, main_fund_flow=6000, turnover_rate=7)
        score = MultiFactorSelector.momentum_score(stock)
        self.assertGreater(score, 60)

    def test_momentum_score_excessive_rally(self):
        """测试动量因子（暴涨扣分）"""
        stock = make_stock(change_pct=20, main_fund_flow=6000, turnover_rate=7)
        score = MultiFactorSelector.momentum_score(stock)
        # 暴涨应该扣分
        balanced_stock = make_stock(change_pct=5, main_fund_flow=6000, turnover_rate=7)
        balanced_score = MultiFactorSelector.momentum_score(balanced_stock)
        self.assertLess(score, balanced_score)

    def test_composite_score(self):
        """测试综合评分"""
        stock = make_stock(
            pe=10, pb=1.5, roe=20, dividend_yield=3, debt_ratio=30,
            change_pct=4, main_fund_flow=8000, turnover_rate=6,
            net_profit_growth=25,
        )
        result = MultiFactorSelector.composite_score(stock)
        self.assertIn("total", result)
        self.assertIn("quality", result)
        self.assertIn("value", result)
        self.assertIn("momentum", result)
        self.assertGreater(result["total"], 50)

    def test_select_respects_min_score(self):
        """测试最低分数筛选"""
        stocks = [
            make_stock(
                code="001", pe=50, pb=10, roe=3, dividend_yield=0,
                debt_ratio=80, change_pct=0, main_fund_flow=-5000,
                net_profit_growth=-20, turnover_rate=0.5,
            ),
        ]
        signals = MultiFactorSelector.select(stocks, min_score=80)
        self.assertEqual(len(signals), 0)


class TestFundFlowSelector(unittest.TestCase):
    """资金流向选股测试"""

    def test_score_stock_strong_flow(self):
        """测试强资金流入评分"""
        stock = make_stock(main_fund_flow=15000, north_fund_flow=6000, big_order_ratio=25)
        score = FundFlowSelector.score_stock(stock)
        self.assertGreaterEqual(score, 85)

    def test_score_stock_no_flow(self):
        """测试无资金流入评分"""
        stock = make_stock(main_fund_flow=0, north_fund_flow=0, big_order_ratio=0)
        score = FundFlowSelector.score_stock(stock)
        self.assertEqual(score, 0)

    def test_score_stock_negative_flow(self):
        """测试资金流出评分为0"""
        stock = make_stock(main_fund_flow=-3000, north_fund_flow=0, big_order_ratio=0)
        score = FundFlowSelector.score_stock(stock)
        # 资金流出时各子项均为0，总分为0
        self.assertEqual(score, 0)

    def test_select_filters_small_cap(self):
        """测试过滤小市值股票"""
        stocks = [
            make_stock(code="001", market_cap=30, main_fund_flow=15000,
                       north_fund_flow=6000, big_order_ratio=25),
        ]
        signals = FundFlowSelector.select(stocks, min_score=50)
        self.assertEqual(len(signals), 0)


class TestSectorRotationSelector(unittest.TestCase):
    """行业轮动选股测试"""

    def test_determine_cycle_recovery(self):
        """测试判断复苏期"""
        indicators = {"pmi": 51.5, "gdp_growth": 5.5, "cpi": 2.0, "m2_growth": 10}
        cycle = SectorRotationSelector.determine_cycle(indicators)
        self.assertEqual(cycle, EconomicCycle.RECOVERY)

    def test_determine_cycle_expansion(self):
        """测试判断繁荣期"""
        indicators = {"pmi": 53, "gdp_growth": 7, "cpi": 2.5, "m2_growth": 12}
        cycle = SectorRotationSelector.determine_cycle(indicators)
        self.assertEqual(cycle, EconomicCycle.EXPANSION)

    def test_determine_cycle_recession(self):
        """测试判断衰退期"""
        indicators = {"pmi": 48, "gdp_growth": 3, "cpi": 1.5, "m2_growth": 6}
        cycle = SectorRotationSelector.determine_cycle(indicators)
        self.assertEqual(cycle, EconomicCycle.RECESSION)

    def test_get_target_sectors(self):
        """测试获取目标行业"""
        config = SectorRotationSelector.get_target_sectors(EconomicCycle.RECOVERY)
        self.assertIn("优先行业", config)
        self.assertIn("汽车", config["优先行业"])

    def test_select_filters_by_sector(self):
        """测试按行业筛选"""
        stocks = [
            make_stock(code="001", sector="汽车", change_pct=3),
            make_stock(code="002", sector="白酒", change_pct=3),
        ]
        signals = SectorRotationSelector.select(stocks, EconomicCycle.RECOVERY)
        # 复苏期优先汽车，白酒不在列表中
        for signal in signals:
            self.assertIn(signal.stock.sector, CYCLE_SECTOR_MAPPING[EconomicCycle.RECOVERY]["优先行业"])

    def test_all_cycles_have_sectors(self):
        """测试所有周期都有对应行业"""
        for cycle in EconomicCycle:
            config = CYCLE_SECTOR_MAPPING[cycle]
            self.assertTrue(len(config["优先行业"]) > 0)


class TestPositionManager(unittest.TestCase):
    """仓位管理器测试"""

    def test_atr_position_calculation(self):
        """测试ATR仓位计算"""
        result = PositionManager.calculate_position_by_atr(
            total_capital=1000000,
            risk_per_trade_pct=2,
            atr=3.5,
            price=35.0,
        )
        self.assertGreater(result["shares"], 0)
        self.assertGreater(result["position_value"], 0)
        self.assertLess(result["position_pct"], 100)
        self.assertGreater(result["stop_loss"], 0)

    def test_atr_position_zero_atr(self):
        """测试ATR为0的情况"""
        result = PositionManager.calculate_position_by_atr(
            total_capital=1000000, risk_per_trade_pct=2, atr=0, price=35,
        )
        self.assertEqual(result["shares"], 0)

    def test_atr_position_round_to_100(self):
        """测试股数取整到100"""
        result = PositionManager.calculate_position_by_atr(
            total_capital=1000000, risk_per_trade_pct=2, atr=3.5, price=35,
        )
        self.assertEqual(result["shares"] % 100, 0)

    def test_build_plan_structure(self):
        """测试建仓计划结构"""
        stock = make_stock(price=100)
        plan = PositionManager.create_build_plan(stock, total_position_pct=30)
        self.assertIsInstance(plan, PositionPlan)
        self.assertEqual(plan.stock_code, "600519")
        self.assertEqual(plan.total_position_pct, 30)
        self.assertTrue(len(plan.build_steps) > 0)
        self.assertTrue(len(plan.reduce_steps) > 0)
        self.assertGreater(plan.stop_loss, 0)

    def test_build_plan_steps_descending(self):
        """测试建仓计划价格递减"""
        stock = make_stock(price=100)
        plan = PositionManager.create_build_plan(stock, 30, steps=3)
        for i in range(len(plan.build_steps) - 1):
            self.assertGreater(
                plan.build_steps[i]["price"],
                plan.build_steps[i + 1]["price"],
            )

    def test_reduce_plan_large_profit(self):
        """测试大幅盈利减仓计划"""
        stock = make_stock(price=120)
        plan = PositionManager.calculate_reduce_plan(stock, 30, 100)
        self.assertTrue(len(plan.reduce_steps) > 0)

    def test_reduce_plan_stop_loss(self):
        """测试亏损止损减仓计划"""
        stock = make_stock(price=85)
        plan = PositionManager.calculate_reduce_plan(stock, 30, 100)
        # 亏损超过8%，应该触发止损
        self.assertTrue(len(plan.reduce_steps) > 0)


class TestRiskManager(unittest.TestCase):
    """风险管理器测试"""

    def test_check_single_position_ok(self):
        """测试单票仓位合规"""
        ok, msg = RiskManager.check_single_position(20)
        self.assertTrue(ok)

    def test_check_single_position_exceeded(self):
        """测试单票仓位超标"""
        ok, msg = RiskManager.check_single_position(30)
        self.assertFalse(ok)
        self.assertIn("超过限制", msg)

    def test_check_sector_exposure_ok(self):
        """测试行业集中度合规"""
        ok, warnings = RiskManager.check_sector_exposure({"银行": 20, "白酒": 15})
        self.assertTrue(ok)

    def test_check_sector_exposure_exceeded(self):
        """测试行业集中度超标"""
        ok, warnings = RiskManager.check_sector_exposure({"银行": 40})
        self.assertFalse(ok)
        self.assertTrue(len(warnings) > 0)

    def test_check_total_exposure_ok(self):
        """测试总仓位合规"""
        ok, msg = RiskManager.check_total_exposure(70)
        self.assertTrue(ok)

    def test_check_total_exposure_exceeded(self):
        """测试总仓位超标"""
        ok, msg = RiskManager.check_total_exposure(85)
        self.assertFalse(ok)

    def test_calculate_portfolio_risk(self):
        """测试组合风险计算"""
        positions = [
            {"code": "001", "name": "A", "sector": "银行",
             "position_pct": 20, "beta": 0.8},
            {"code": "002", "name": "B", "sector": "白酒",
             "position_pct": 15, "beta": 1.2},
        ]
        risk = RiskManager.calculate_portfolio_risk(positions)
        self.assertIsInstance(risk, RiskMetrics)
        self.assertEqual(risk.total_exposure, 35)
        self.assertEqual(risk.max_single_position, 20)
        self.assertIn("银行", risk.sector_exposure)
        self.assertIn("白酒", risk.sector_exposure)

    def test_suggest_rebalance_allows_normal(self):
        """测试正常新建仓位建议"""
        risk = RiskMetrics(total_exposure=50, max_single_position=15)
        signal = TradingSignal(
            stock=make_stock(sector="银行"),
            strategy=Strategy.VALUE,
            buy_price=100, stop_loss=90, take_profit=120,
            position_pct=10, reason="test",
        )
        result = RiskManager.suggest_rebalance(risk, signal)
        self.assertTrue(result["can_open"])

    def test_suggest_rebalance_blocks_overexposure(self):
        """测试超仓位时的建议"""
        risk = RiskMetrics(
            total_exposure=78,
            sector_exposure={"白酒": 30},
            max_single_position=20,
        )
        signal = TradingSignal(
            stock=make_stock(sector="白酒"),
            strategy=Strategy.VALUE,
            buy_price=100, stop_loss=90, take_profit=120,
            position_pct=10, reason="test",
        )
        result = RiskManager.suggest_rebalance(risk, signal)
        # 总仓位78+10=88>80，白酒行业30+10=40>35
        self.assertFalse(result["can_open"])
        self.assertTrue(len(result["suggestions"]) > 0)


class TestInstitutionalSelector(unittest.TestCase):
    """机构选股器统一入口测试"""

    def test_select_by_value(self):
        """测试价值投资选股入口"""
        selector = InstitutionalSelector()
        stock = make_stock(pe=8, pb=1, roe=20, dividend_yield=5, debt_ratio=25)
        signals = selector.select_by_value([stock])
        self.assertIsInstance(signals, list)

    def test_select_by_multi_factor(self):
        """测试多因子选股入口"""
        selector = InstitutionalSelector()
        stock = make_stock(
            pe=10, pb=1.5, roe=20, dividend_yield=3, debt_ratio=30,
            change_pct=4, main_fund_flow=8000, turnover_rate=6,
            net_profit_growth=25,
        )
        signals = selector.select_by_multi_factor([stock])
        self.assertIsInstance(signals, list)

    def test_select_by_fund_flow(self):
        """测试资金流向选股入口"""
        selector = InstitutionalSelector()
        stock = make_stock(main_fund_flow=15000, north_fund_flow=6000, big_order_ratio=25)
        signals = selector.select_by_fund_flow([stock])
        self.assertIsInstance(signals, list)

    def test_select_by_sector_rotation(self):
        """测试行业轮动选股入口"""
        selector = InstitutionalSelector()
        stock = make_stock(sector="汽车", change_pct=3)
        signals = selector.select_by_sector_rotation([stock], EconomicCycle.RECOVERY)
        self.assertIsInstance(signals, list)

    def test_create_position_plan(self):
        """测试仓位管理计划"""
        selector = InstitutionalSelector()
        stock = make_stock(price=100)
        plan = selector.create_position_plan(stock, 30)
        self.assertIsInstance(plan, PositionPlan)

    def test_analyze_portfolio_risk(self):
        """测试组合风险分析"""
        selector = InstitutionalSelector()
        positions = [
            {"code": "001", "name": "A", "sector": "银行",
             "position_pct": 20, "beta": 0.8},
        ]
        risk = selector.analyze_portfolio_risk(positions)
        self.assertIsInstance(risk, RiskMetrics)


class TestNanshenStrategy(unittest.TestCase):
    """楠神策略测试"""

    def test_on_tip_received_success(self):
        """测试群友推荐建底仓"""
        nanshen = NanshenStrategy(total_capital=1000000)
        result = nanshen.on_tip_received("600519", "贵州茅台", 1800, "大佬张", "业绩好")
        self.assertTrue(result["success"])
        self.assertIn("600519", nanshen.positions)
        self.assertEqual(nanshen.positions["600519"].total_shares, 100)
        self.assertEqual(nanshen.positions["600519"].current_stage, "base")

    def test_on_tip_received_duplicate(self):
        """测试重复推荐不建仓"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 1800, "大佬张")
        result = nanshen.on_tip_received("600519", "贵州茅台", 1800, "大佬李")
        self.assertFalse(result["success"])
        self.assertIn("已在跟踪", result["message"])

    def test_on_tip_received_max_track(self):
        """测试跟踪数量上限"""
        nanshen = NanshenStrategy(total_capital=1000000)
        for i in range(5):
            nanshen.on_tip_received(f"00000{i}", f"股票{i}", 10, "群友")
        result = nanshen.on_tip_received("000006", "新股", 10, "群友")
        self.assertFalse(result["success"])
        self.assertIn("已满", result["message"])

    def test_on_tip_received_limit_up(self):
        """测试涨停标记待买入"""
        nanshen = NanshenStrategy(total_capital=1000000)
        result = nanshen.on_tip_received("600519", "贵州茅台", 1800, "大佬张", is_limit_up=True)
        self.assertFalse(result["success"])
        self.assertIn("待买入", result["message"])
        self.assertEqual(nanshen.positions["600519"].current_stage, "pending")

    def test_check_actions_add_position_at_minus_5(self):
        """测试跌5%触发第1次加仓"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        # 模拟2天后跌5%
        pos = nanshen.positions["600519"]
        from datetime import datetime, timedelta
        pos.last_add_time = datetime.now() - timedelta(days=3)
        result = nanshen.check_actions("600519", 95.0)
        self.assertEqual(result["action"], "add_position")
        self.assertEqual(pos.total_shares, 300)  # 1手+2手
        self.assertEqual(pos.build_count, 1)

    def test_check_actions_stop_loss_at_minus_12(self):
        """测试跌12%触发止损"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        result = nanshen.check_actions("600519", 87.0)  # 跌13%
        self.assertEqual(result["action"], "stop_loss")
        self.assertEqual(nanshen.positions["600519"].current_stage, "closed")

    def test_check_actions_take_profit_at_plus_10(self):
        """测试涨10%触发第1档止盈"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        result = nanshen.check_actions("600519", 110.0)
        # 100股 * 1/3 = 33股, 取整100, 卖出>=总持仓, 触发清仓
        self.assertEqual(result["action"], "take_profit")
        self.assertEqual(nanshen.positions["600519"].current_stage, "closed")

    def test_check_actions_take_profit_full_at_plus_30(self):
        """测试涨30%触发清仓止盈"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        result = nanshen.check_actions("600519", 130.0)
        self.assertEqual(result["action"], "take_profit")
        self.assertEqual(nanshen.positions["600519"].current_stage, "closed")

    def test_check_actions_hold(self):
        """测试小幅波动保持持有"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        result = nanshen.check_actions("600519", 102.0)
        self.assertEqual(result["action"], "hold")

    def test_trailing_stop(self):
        """测试移动止损"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 80, "大佬张")
        pos = nanshen.positions["600519"]
        # 模拟加仓到6手
        pos.total_shares = 600
        pos.avg_cost = 80
        pos.build_count = 2
        pos.current_stage = "add2"
        pos.take_profit_sold = 3  # 跳过止盈检查
        pos.highest_price = 120  # 最高价120
        # 当前109, avg_cost=80 → pnl=36.25% (>15%激活移动止损)
        # 最高120, 回撤8%=110.4, 109<110.4 → 触发
        result = nanshen.check_actions("600519", 109.0)
        self.assertEqual(result["action"], "trailing_stop")

    def test_get_all_status(self):
        """测试获取所有持仓状态"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        nanshen.on_tip_received("000001", "平安银行", 10, "群友A")
        positions = nanshen.get_all_status()
        self.assertEqual(len(positions), 2)

    def test_get_summary(self):
        """测试策略总览"""
        nanshen = NanshenStrategy(total_capital=1000000)
        nanshen.on_tip_received("600519", "贵州茅台", 100, "大佬张")
        summary = nanshen.get_summary()
        self.assertEqual(summary["active_count"], 1)
        self.assertEqual(summary["max_track"], 5)

    def test_format_nanshen_position(self):
        """测试楠神持仓格式化"""
        from stock_selector import format_nanshen_position, NanshenPosition
        from datetime import datetime
        pos = NanshenPosition(
            stock_code="600519", stock_name="贵州茅台",
            entry_price=100, avg_cost=100, total_shares=100,
            current_stage="base", build_count=0,
            last_add_time=datetime.now(), highest_price=100,
            entry_time=datetime.now(), tipper="大佬张",
            current_price=105, pnl_pct=5.0, holding_days=3,
            next_action="持有观察",
        )
        output = format_nanshen_position(pos)
        self.assertIn("贵州茅台", output)
        self.assertIn("大佬张", output)
        self.assertIn("+5.00%", output)


class TestFormatFunctions(unittest.TestCase):
    """格式化函数测试"""

    def test_format_signal_with_extended_fields(self):
        """测试扩展字段的格式化输出"""
        stock = make_stock(pe=8, pb=1, roe=20)
        signal = TradingSignal(
            stock=stock,
            strategy=Strategy.VALUE,
            buy_price=100, stop_loss=88, take_profit=125,
            position_pct=10, reason="test",
            take_profit_levels=[
                {"trigger_pct": 10, "sell_pct": 30, "price": 110},
            ],
            holding_period="long",
            risk_reward_ratio=2.0,
            confidence=80,
            max_position=25,
        )
        from stock_selector import format_signal
        output = format_signal(signal)
        self.assertIn("分阶梯止盈", output)
        self.assertIn("长线", output)
        self.assertIn("风险收益比", output)


if __name__ == "__main__":
    unittest.main()
