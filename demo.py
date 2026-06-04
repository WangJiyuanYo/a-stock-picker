#!/usr/bin/env python3
"""
选股技能演示
展示如何使用选股器的核心功能
"""

from stock_selector import StockSelector, Stock, format_signal


def demo_dao_strategy():
    """演示刀刀选股策略"""
    print("=" * 60)
    print("       刀刀选股策略演示")
    print("=" * 60)

    selector = StockSelector()

    # 模拟半导体板块股票
    semiconductor_stocks = [
        Stock("688981", "中芯集成", 45.6, 6.5, 1500000, 12.3, 180, "半导体"),
        Stock("002371", "北方华创", 280, 5.2, 800000, 9.8, 350, "半导体"),
        Stock("603501", "韦尔股份", 120, 4.8, 1200000, 7.5, 280, "半导体"),
        Stock("688008", "澜起科技", 65, 3.2, 900000, 6.2, 200, "半导体"),
        Stock("300661", "圣邦股份", 180, 2.1, 600000, 5.8, 250, "半导体"),
    ]

    # 模拟人工智能板块股票
    ai_stocks = [
        Stock("002230", "科大讯飞", 55, 7.2, 2000000, 11.5, 300, "人工智能"),
        Stock("300496", "中科创达", 95, 5.8, 1000000, 8.2, 220, "人工智能"),
        Stock("688111", "金山办公", 320, 4.5, 500000, 6.8, 400, "人工智能"),
        Stock("603019", "中科曙光", 42, 3.8, 1500000, 9.5, 180, "人工智能"),
    ]

    all_stocks = semiconductor_stocks + ai_stocks

    print("\n输入股票池:")
    for stock in all_stocks:
        print(f"  {stock.name} ({stock.code}): {stock.change_pct:+.1f}%")

    # 执行选股
    signals = selector.select_by_dao(all_stocks)

    print(f"\n刀刀选股推荐 ({len(signals)}只):")
    print("-" * 60)
    for i, signal in enumerate(signals, 1):
        print(f"\n【第{i}只】")
        print(format_signal(signal))


def demo_mengyuan_strategy():
    """演示梦圆选股策略（美股大涨科技股 → A股供货商）"""
    print("\n" + "=" * 60)
    print("       梦圆选股策略演示")
    print("       美股大涨科技股 → A股供货商")
    print("=" * 60)

    selector = StockSelector()

    # 模拟美股科技巨头大涨数据
    us_surge_stocks = {
        "NVDA": 5.2,   # 英伟达财报超预期
        "TSLA": 3.8,   # 特斯拉新车型发布
        "AAPL": 2.5,   # 苹果新品热销
    }

    print("\n美股科技巨头前一交易日表现:")
    for code, change in sorted(us_surge_stocks.items(), key=lambda x: x[1], reverse=True):
        from stock_selector import US_TECH_SUPPLIERS
        name = US_TECH_SUPPLIERS.get(code, {}).get("name", code)
        status = "[大涨]" if change >= 3.0 else "↑"
        print(f"  {status} {name}({code}): +{change:.1f}%")

    # 展示供货关系
    supplier_map = selector.get_supplier_codes(us_surge_stocks)
    print(f"\n对应A股供货商 ({len(supplier_map)}家):")
    for code, relations in supplier_map.items():
        for r in relations:
            print(f"  {code} → {r['us_name']}({r['us_code']}) 供货: {r['supply_desc']}")

    # 模拟A股供货商数据
    a_stocks = [
        Stock("002475", "立讯精密", 35.2, 4.8, 8000000, 8.5, 250, "消费电子"),
        Stock("300308", "中际旭创", 85.5, 5.1, 1800000, 9.2, 350, "通信设备"),
        Stock("300750", "宁德时代", 185, 5.5, 2000000, 7.8, 450, "锂电池"),
        Stock("601689", "拓普集团", 68.3, 3.8, 1200000, 7.5, 280, "汽车零部件"),
        Stock("002241", "歌尔股份", 22.5, 2.6, 3000000, 6.8, 150, "消费电子"),
        Stock("600584", "长电科技", 28.8, 4.2, 2500000, 8.1, 200, "半导体"),
        Stock("600519", "贵州茅台", 1800, 0.5, 300000, 0.8, 2200, "白酒"),  # 非供货商，应被过滤
    ]

    # 执行选股
    signals = selector.select_by_mengyuan(a_stocks, us_surge_stocks)

    print(f"\n梦圆选股推荐 ({len(signals)}只):")
    print("-" * 60)
    for i, signal in enumerate(signals, 1):
        print(f"\n【第{i}只】")
        print(format_signal(signal))


def demo_position_management():
    """演示仓位管理"""
    print("\n" + "=" * 60)
    print("       仓位管理演示")
    print("=" * 60)

    selector = StockSelector()

    buy_price = 100.0
    initial_position = 20.0

    print(f"\n买入价格: {buy_price}")
    print(f"初始仓位: {initial_position}%")
    print("\n价格变动与仓位关系:")
    print("-" * 40)

    prices = [100, 98, 95, 92, 90, 88, 85]
    for price in prices:
        position = selector.calculate_position(price, buy_price, initial_position)
        drop_pct = (buy_price - price) / buy_price * 100
        print(f"  价格: {price:>6.1f}  下跌: {drop_pct:>5.1f}%  仓位: {position:>5.1f}%")


def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("       A股选股技能演示")
    print("=" * 60)

    # 演示刀刀选股策略
    demo_dao_strategy()

    # 演示梦圆选股策略
    demo_mengyuan_strategy()

    # 演示仓位管理
    demo_position_management()

    print("\n" + "=" * 60)
    print("       演示完成")
    print("=" * 60)
    print("\n提示: 使用 'python run_skill.py' 启动交互式选股助手")
    print("      使用 'python run_skill.py dao' 直接运行刀刀选股策略")
    print("      使用 'python run_skill.py mengyuan' 直接运行梦圆选股策略")


if __name__ == "__main__":
    main()
