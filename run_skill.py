#!/usr/bin/env python3
"""
股票选股技能运行入口
支持命令行和交互式使用
"""

import argparse
import sys
from datetime import datetime
from typing import List

from stock_selector import (
    StockSelector, Stock, Strategy, TradingSignal,
    format_signal, format_position_plan, format_risk_metrics,
)
from market_data import MarketDataFetcher
from institutional_strategy import (
    InstitutionalSelector, PositionManager, RiskManager,
    NanshenStrategy, EconomicCycle, CYCLE_SECTOR_MAPPING, format_cycle_analysis,
)
from stock_selector import format_nanshen_position


class StockSelectionSkill:
    """选股技能主类"""

    def __init__(self):
        self.selector = StockSelector()
        self.fetcher = MarketDataFetcher()
        self.inst_selector = InstitutionalSelector()

    def run_interactive(self):
        """交互式运行"""
        print("=" * 60)
        print("       A股选股助手 - 交互模式")
        print("=" * 60)
        print(f"       当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print("=" * 60)

        while True:
            print("\n请选择策略:")
            print("--- 散户策略 ---")
            print("1. 刀刀选股策略 - 从强势板块选龙头股")
            print("2. 梦圆选股策略 - 根据美股选A股")
            print("3. 查看当前强势板块")
            print("--- 机构策略 ---")
            print("4. 价值投资策略 - 低估值优质公司")
            print("5. 多因子量化策略 - 质量+价值+动量")
            print("6. 资金流向策略 - 跟踪主力资金")
            print("7. 行业轮动策略 - 经济周期配置")
            print("--- 社交策略 ---")
            print("8. 楠神策略 - 群友推票跟一手")
            print("--- 持仓管理 ---")
            print("9. 仓位管理 - 建仓/减仓计划")
            print("10. 组合风险分析")
            print("0. 退出")

            choice = input("\n请输入选项 (0-10): ").strip()

            if choice == "0":
                print("\n感谢使用，再见！")
                break
            elif choice == "1":
                self._run_dao_strategy()
            elif choice == "2":
                self._run_mengyuan_strategy()
            elif choice == "3":
                self._show_strong_sectors()
            elif choice == "4":
                self._run_value_strategy()
            elif choice == "5":
                self._run_multifactor_strategy()
            elif choice == "6":
                self._run_fundflow_strategy()
            elif choice == "7":
                self._run_sector_rotation()
            elif choice == "8":
                self._run_nanshen_strategy()
            elif choice == "9":
                self._run_position_manager()
            elif choice == "10":
                self._run_risk_analysis()
            else:
                print("无效选项，请重新输入")

    def _run_dao_strategy(self):
        """运行刀刀选股策略"""
        print("\n" + "=" * 60)
        print("       刀刀选股策略执行中...")
        print("=" * 60)

        # 获取强势板块
        sectors = self.fetcher.get_a_share_sectors()
        strong_sectors = [s for s in sectors if s.change_pct >= 3.0]

        if not strong_sectors:
            print("今日没有涨幅超过3%的强势板块")
            return

        print(f"\n今日强势板块 ({len(strong_sectors)}个):")
        for sector in strong_sectors:
            print(f"  - {sector.name}: +{sector.change_pct}%")

        # 获取各板块龙头股
        all_stocks = []
        for sector in strong_sectors:
            stocks = self.fetcher.get_sector_stocks(sector.name)
            all_stocks.extend(stocks)

        if not all_stocks:
            print("获取板块个股数据失败")
            return

        # 执行选股
        signals = self.selector.select_by_dao(all_stocks)

        print(f"\n刀刀选股推荐 ({len(signals)}只):")
        print("-" * 60)
        for i, signal in enumerate(signals, 1):
            print(f"\n【第{i}只】")
            print(format_signal(signal))

    def _run_mengyuan_strategy(self):
        """运行梦圆选股策略（美股大涨科技股 → A股供货商）"""
        print("\n" + "=" * 60)
        print("       梦圆选股策略执行中...")
        print("       美股大涨科技股 → A股供货商")
        print("=" * 60)

        # 获取美股科技巨头个股表现
        us_tech = self.fetcher.get_us_tech_stocks_performance()
        if not us_tech:
            print("获取美股科技股数据失败，尝试使用板块数据...")
            us_data = self.fetcher.get_us_market_data()
            if not us_data:
                print("获取美股数据失败")
                return
            print("\n美股前一交易日板块表现:")
            for name, change in us_data.items():
                status = "↑" if change > 0 else "↓"
                print(f"  {status} {name}: {change:+.2f}%")
            us_surge_stocks = {}
        else:
            print("\n美股科技巨头前一交易日表现:")
            for code, change in sorted(us_tech.items(), key=lambda x: x[1], reverse=True):
                status = "↑" if change > 0 else "↓"
                print(f"  {status} {code}: {change:+.2f}%")

            # 筛选大涨（≥2%）的科技股
            us_surge_stocks = {code: chg for code, chg in us_tech.items() if chg >= 2.0}

            if not us_surge_stocks:
                print("\n没有涨幅超过2%的美股科技巨头")
                print("回退到板块映射模式...")
                us_surge_stocks = {}
            else:
                print(f"\n大涨的美股科技股 (≥2%):")
                for code, chg in sorted(us_surge_stocks.items(), key=lambda x: x[1], reverse=True):
                    from stock_selector import US_TECH_SUPPLIERS
                    name = US_TECH_SUPPLIERS.get(code, {}).get("name", code)
                    print(f"  [大涨] {name}({code}): +{chg:.2f}%")

        # 获取供货商代码列表
        from stock_selector import US_TECH_SUPPLIERS
        supplier_map = self.selector.get_supplier_codes(us_surge_stocks)

        if supplier_map:
            # 直接获取供货商股票的实时行情
            supplier_codes = list(supplier_map.keys())
            all_stocks = []
            for code in supplier_codes:
                quote = self.fetcher.get_realtime_quote(code)
                if quote:
                    # 找到对应的板块信息
                    relations = supplier_map[code]
                    sector = relations[0]["sector"] if relations else "未知"
                    stock = Stock(
                        code=code,
                        name=quote.get("name", code),
                        price=quote.get("price", 0),
                        change_pct=quote.get("change_pct", 0),
                        volume=quote.get("volume", 0),
                        turnover_rate=0,
                        market_cap=0,
                        sector=sector,
                    )
                    all_stocks.append(stock)

            if not all_stocks:
                print("获取供货商股票数据失败")
                return

            print(f"\n已获取 {len(all_stocks)} 只A股供货商数据")
        else:
            # 回退到板块模式
            us_data = self.fetcher.get_us_market_data() if not us_tech else {}
            target_sectors = self.selector.map_us_to_a_sectors(us_data) if us_data else []
            all_stocks = []
            for sector_name in target_sectors[:3]:
                stocks = self.fetcher.get_sector_stocks(sector_name)
                all_stocks.extend(stocks)

            if not all_stocks:
                print("获取A股数据失败")
                return

        # 执行选股
        signals = self.selector.select_by_mengyuan(all_stocks, us_surge_stocks)

        print(f"\n梦圆选股推荐 ({len(signals)}只):")
        print("-" * 60)
        for i, signal in enumerate(signals, 1):
            print(f"\n【第{i}只】")
            print(format_signal(signal))

    def _show_strong_sectors(self):
        """显示当前强势板块"""
        print("\n" + "=" * 60)
        print("       当前A股强势板块")
        print("=" * 60)

        sectors = self.fetcher.get_a_share_sectors()

        print(f"\n涨幅前10板块:")
        for i, sector in enumerate(sectors[:10], 1):
            print(f"{i:2d}. {sector.name:<10} {sector.change_pct:+.2f}%")

    def _run_value_strategy(self):
        """运行价值投资策略"""
        print("\n" + "=" * 60)
        print("       价值投资策略执行中...")
        print("=" * 60)

        sectors = self.fetcher.get_a_share_sectors()
        if not sectors:
            print("获取板块数据失败")
            return

        # 获取前5个板块的个股
        all_stocks = []
        for sector in sectors[:5]:
            stocks = self.fetcher.get_sector_stocks(sector.name)
            all_stocks.extend(stocks)

        if not all_stocks:
            print("获取个股数据失败")
            return

        # 补充基本面数据
        print("正在获取基本面数据...")
        all_stocks = self.fetcher.enrich_stocks_with_fundamentals(all_stocks)

        signals = self.inst_selector.select_by_value(all_stocks)

        if not signals:
            print("未找到符合条件的价值股")
            return

        print(f"\n价值投资推荐 ({len(signals)}只):")
        print("-" * 60)
        for i, signal in enumerate(signals, 1):
            print(f"\n【第{i}只】")
            print(format_signal(signal))

    def _run_multifactor_strategy(self):
        """运行多因子量化策略"""
        print("\n" + "=" * 60)
        print("       多因子量化策略执行中...")
        print("=" * 60)

        sectors = self.fetcher.get_a_share_sectors()
        if not sectors:
            print("获取板块数据失败")
            return

        all_stocks = []
        for sector in sectors[:5]:
            stocks = self.fetcher.get_sector_stocks(sector.name)
            all_stocks.extend(stocks)

        if not all_stocks:
            print("获取个股数据失败")
            return

        print("正在获取基本面和资金流向数据...")
        all_stocks = self.fetcher.enrich_stocks_with_fundamentals(all_stocks)

        signals = self.inst_selector.select_by_multi_factor(all_stocks)

        if not signals:
            print("未找到符合条件的股票")
            return

        print(f"\n多因子量化推荐 ({len(signals)}只):")
        print("-" * 60)
        for i, signal in enumerate(signals, 1):
            print(f"\n【第{i}只】")
            print(format_signal(signal))

    def _run_fundflow_strategy(self):
        """运行资金流向策略"""
        print("\n" + "=" * 60)
        print("       资金流向策略执行中...")
        print("=" * 60)

        # 先看板块资金流向
        print("正在获取板块资金流向...")
        sector_flow = self.fetcher.get_sector_fund_flow()
        if sector_flow:
            print("\n今日板块资金净流入TOP5:")
            for i, sf in enumerate(sector_flow[:5], 1):
                net = sf["main_net"] / 1e8 if sf["main_net"] != 0 else 0
                print(f"  {i}. {sf['name']}: 主力净流入{net:.2f}亿, 涨跌幅{sf['change_pct']:.2f}%")

        # 获取个股数据
        sectors = self.fetcher.get_a_share_sectors()
        all_stocks = []
        for sector in sectors[:5]:
            stocks = self.fetcher.get_sector_stocks(sector.name)
            all_stocks.extend(stocks)

        if not all_stocks:
            print("获取个股数据失败")
            return

        print("\n正在获取资金流向数据...")
        all_stocks = self.fetcher.enrich_stocks_with_fundamentals(all_stocks)

        signals = self.inst_selector.select_by_fund_flow(all_stocks)

        if not signals:
            print("未找到资金流入明显的股票")
            return

        print(f"\n资金流向推荐 ({len(signals)}只):")
        print("-" * 60)
        for i, signal in enumerate(signals, 1):
            print(f"\n【第{i}只】")
            print(format_signal(signal))

    def _run_sector_rotation(self):
        """运行行业轮动策略"""
        print("\n" + "=" * 60)
        print("       行业轮动策略执行中...")
        print("=" * 60)

        # 让用户选择经济周期
        print("\n请选择当前经济周期阶段:")
        print("1. 复苏期 - 利率低、消费回暖")
        print("2. 繁荣期 - 企业盈利改善")
        print("3. 滞涨期 - 通胀高企、防御为主")
        print("4. 衰退期 - 经济下行、降息预期")

        cycle_map = {
            "1": EconomicCycle.RECOVERY,
            "2": EconomicCycle.EXPANSION,
            "3": EconomicCycle.SLOWDOWN,
            "4": EconomicCycle.RECESSION,
        }

        choice = input("\n请输入选项 (1-4，默认1): ").strip() or "1"
        cycle = cycle_map.get(choice, EconomicCycle.RECOVERY)

        print(format_cycle_analysis(cycle, {}))

        # 获取目标行业
        config = CYCLE_SECTOR_MAPPING[cycle]
        target_sectors = config["优先行业"]

        all_stocks = []
        sectors = self.fetcher.get_a_share_sectors()
        for sector in sectors:
            if sector.name in target_sectors:
                stocks = self.fetcher.get_sector_stocks(sector.name)
                all_stocks.extend(stocks)

        if not all_stocks:
            # 如果精确匹配不到，用所有板块数据按行业筛选
            for sector in sectors[:10]:
                stocks = self.fetcher.get_sector_stocks(sector.name)
                all_stocks.extend(stocks)

        if not all_stocks:
            print("获取个股数据失败")
            return

        signals = self.inst_selector.select_by_sector_rotation(all_stocks, cycle)

        if not signals:
            print("当前周期下未找到合适的轮动标的")
            return

        print(f"\n行业轮动推荐 ({len(signals)}只):")
        print("-" * 60)
        for i, signal in enumerate(signals, 1):
            print(f"\n【第{i}只】")
            print(format_signal(signal))

    def _run_position_manager(self):
        """运行仓位管理"""
        print("\n" + "=" * 60)
        print("       仓位管理")
        print("=" * 60)

        code = input("\n请输入股票代码 (如 600519): ").strip()
        if not code:
            print("未输入股票代码")
            return

        # 获取行情
        quote = self.fetcher.get_realtime_quote(code)
        if not quote:
            print(f"获取{code}行情失败")
            return

        total_pct = input("请输入目标总仓位 (默认30%): ").strip()
        total_pct = float(total_pct) if total_pct else 30.0

        stock = Stock(
            code=code,
            name=quote.get("name", code),
            price=quote.get("price", 0),
            change_pct=quote.get("change_pct", 0),
            volume=quote.get("volume", 0),
            turnover_rate=0,
            market_cap=0,
            sector="未知",
        )

        # 生成建仓计划
        plan = PositionManager.create_build_plan(stock, total_pct)
        print(format_position_plan(plan))

        # ATR仓位计算
        print("\n【ATR仓位计算】")
        total_capital = input("请输入总资金 (默认100万): ").strip()
        total_capital = float(total_capital) if total_capital else 1000000

        atr = input("请输入ATR值 (默认为价格的2%): ").strip()
        atr = float(atr) if atr else stock.price * 0.02

        result = PositionManager.calculate_position_by_atr(
            total_capital=total_capital,
            risk_per_trade_pct=2.0,
            atr=atr,
            price=stock.price,
        )
        print(f"\n  可买股数: {result['shares']}股")
        print(f"  仓位市值: {result['position_value']:.0f}元")
        print(f"  仓位占比: {result['position_pct']:.2f}%")
        print(f"  止损价格: {result['stop_loss']}")
        print(f"  单笔最大亏损: {result['max_loss']:.0f}元")

    def _run_risk_analysis(self):
        """运行组合风险分析"""
        print("\n" + "=" * 60)
        print("       组合风险分析")
        print("=" * 60)

        # 使用示例持仓数据
        print("\n示例持仓数据（实际使用时可从持仓系统导入）:")
        positions = [
            {"code": "300750", "name": "宁德时代", "sector": "锂电池",
             "position_pct": 20, "beta": 1.3},
            {"code": "002475", "name": "立讯精密", "sector": "消费电子",
             "position_pct": 15, "beta": 1.2},
            {"code": "600519", "name": "贵州茅台", "sector": "白酒",
             "position_pct": 12, "beta": 0.8},
            {"code": "000001", "name": "平安银行", "sector": "银行",
             "position_pct": 10, "beta": 0.6},
            {"code": "601318", "name": "中国平安", "sector": "保险",
             "position_pct": 15, "beta": 0.9},
        ]

        for p in positions:
            print(f"  {p['name']}({p['code']}): {p['sector']} {p['position_pct']}%")

        risk = RiskManager.calculate_portfolio_risk(positions)
        print(format_risk_metrics(risk))

    def _run_nanshen_strategy(self):
        """运行楠神策略"""
        print("\n" + "=" * 60)
        print("       楠神策略 - 群友推票跟一手")
        print("=" * 60)

        nanshen = NanshenStrategy(total_capital=1000000)

        while True:
            summary = nanshen.get_summary()
            print(f"\n📊 当前跟踪: {summary['active_count']}/{summary['max_track']}只")
            if summary['active_count'] > 0:
                print(f"   总投入: {summary['total_invested']:.0f}元 | 浮动盈亏: {summary['total_pnl']:.0f}元")

            print("\n操作:")
            print("1. 群友推荐 → 建底仓")
            print("2. 查看所有持仓状态")
            print("3. 模拟价格变动（检查操作）")
            print("0. 返回")

            sub = input("\n请选择: ").strip()

            if sub == "0":
                break
            elif sub == "1":
                code = input("股票代码: ").strip()
                if not code:
                    continue
                name = input("股票名称: ").strip() or code
                price = input("当前价格: ").strip()
                if not price:
                    continue
                price = float(price)
                tipper = input("群友昵称: ").strip() or "匿名"
                reason = input("推荐理由(可选): ").strip()

                result = nanshen.on_tip_received(
                    stock_code=code, stock_name=name,
                    current_price=price, tipper=tipper, reason=reason,
                )
                print(f"\n{result['message']}")

            elif sub == "2":
                positions = nanshen.get_all_status()
                if not positions:
                    print("\n暂无跟踪持仓")
                else:
                    print(f"\n{'='*50}")
                    print(f"楠神策略持仓总览")
                    print(f"{'='*50}")
                    for pos in positions:
                        print(format_nanshen_position(pos))

            elif sub == "3":
                code = input("输入股票代码: ").strip()
                price = input("输入最新价格: ").strip()
                if not code or not price:
                    continue
                result = nanshen.check_actions(code, float(price))
                print(f"\n{result['message']}")
                if result.get("position"):
                    print(format_nanshen_position(result["position"]))

    def run_single_strategy(self, strategy: str):
        """运行单个策略"""
        strategy_map = {
            "dao": self._run_dao_strategy,
            "mengyuan": self._run_mengyuan_strategy,
            "value": self._run_value_strategy,
            "multi_factor": self._run_multifactor_strategy,
            "fund_flow": self._run_fundflow_strategy,
            "sector_rotation": self._run_sector_rotation,
            "nanshen": self._run_nanshen_strategy,
            "position": self._run_position_manager,
            "risk": self._run_risk_analysis,
        }
        func = strategy_map.get(strategy)
        if func:
            func()
        else:
            print(f"未知策略: {strategy}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="A股选股技能")
    parser.add_argument(
        "strategy",
        nargs="?",
        choices=["dao", "mengyuan", "value", "multi_factor", "fund_flow",
                 "sector_rotation", "nanshen", "position", "risk"],
        help="策略: dao=刀刀, mengyuan=梦圆, value=价值投资, "
             "multi_factor=多因子, fund_flow=资金流向, "
             "sector_rotation=行业轮动, nanshen=楠神策略, "
             "position=仓位管理, risk=风险分析",
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="交互式模式",
    )

    args = parser.parse_args()

    skill = StockSelectionSkill()

    if args.interactive or (not args.strategy):
        skill.run_interactive()
    else:
        skill.run_single_strategy(args.strategy)


if __name__ == "__main__":
    main()
