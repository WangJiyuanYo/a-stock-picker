#!/usr/bin/env python3
"""
股票选股技能运行入口
支持命令行和交互式使用
"""

import argparse
import sys
from datetime import datetime
from typing import List

from stock_selector import StockSelector, Stock, Strategy, TradingSignal, format_signal
from market_data import MarketDataFetcher


class StockSelectionSkill:
    """选股技能主类"""

    def __init__(self):
        self.selector = StockSelector()
        self.fetcher = MarketDataFetcher()

    def run_interactive(self):
        """交互式运行"""
        print("=" * 60)
        print("       A股选股助手 - 交互模式")
        print("=" * 60)
        print(f"       当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print("=" * 60)

        while True:
            print("\n请选择选股策略:")
            print("1. 刀刀选股策略 - 从强势板块选龙头股")
            print("2. 梦圆选股策略 - 根据美股选A股")
            print("3. 查看当前强势板块")
            print("0. 退出")

            choice = input("\n请输入选项 (0-3): ").strip()

            if choice == "0":
                print("\n感谢使用，再见！")
                break
            elif choice == "1":
                self._run_dao_strategy()
            elif choice == "2":
                self._run_mengyuan_strategy()
            elif choice == "3":
                self._show_strong_sectors()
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
        """运行梦圆选股策略"""
        print("\n" + "=" * 60)
        print("       梦圆选股策略执行中...")
        print("=" * 60)

        # 获取美股数据
        us_data = self.fetcher.get_us_market_data()
        if not us_data:
            print("获取美股数据失败")
            return

        print("\n美股前一交易日表现:")
        for name, change in us_data.items():
            status = "↑" if change > 0 else "↓"
            print(f"  {status} {name}: {change:+.2f}%")

        # 映射到A股板块
        target_sectors = self.selector.map_us_to_a_sectors(us_data)
        print(f"\n对应的A股板块: {', '.join(target_sectors)}")

        # 获取A股数据
        all_stocks = []
        for sector_name in target_sectors[:3]:  # 只取前3个板块
            stocks = self.fetcher.get_sector_stocks(sector_name)
            all_stocks.extend(stocks)

        if not all_stocks:
            print("获取A股数据失败")
            return

        # 执行选股
        signals = self.selector.select_by_mengyuan(all_stocks)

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

    def run_single_strategy(self, strategy: str):
        """运行单个策略"""
        if strategy == "dao":
            self._run_dao_strategy()
        elif strategy == "mengyuan":
            self._run_mengyuan_strategy()
        else:
            print(f"未知策略: {strategy}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="A股选股技能")
    parser.add_argument(
        "strategy",
        nargs="?",
        choices=["dao", "mengyuan"],
        help="选股策略 (dao=刀刀选股, mengyuan=梦圆选股)",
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
