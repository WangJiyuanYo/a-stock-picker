#!/usr/bin/env python3
"""
新浪财经API测试
"""

from market_data import SinaFinanceAPI, MarketDataFetcher


def test_sina_realtime():
    """测试新浪实时行情"""
    print("=" * 50)
    print("测试新浪财经实时行情接口")
    print("=" * 50)

    # 测试股票代码转换
    test_codes = ["600519", "000001", "300750", "688981"]
    print("\n股票代码转换:")
    for code in test_codes:
        sina_code = SinaFinanceAPI.code_to_sina(code)
        print(f"  {code} -> {sina_code}")

    # 测试实时行情获取
    print("\n获取实时行情:")
    quotes = SinaFinanceAPI.get_realtime_quotes(
        ["sh600519", "sz000001", "sz300750"]
    )

    for code, data in quotes.items():
        if data:
            change = data["price"] - data["pre_close"]
            change_pct = change / data["pre_close"] * 100 if data["pre_close"] else 0
            print(f"\n  {data['name']} ({code}):")
            print(f"    现价: {data['price']:.2f}")
            print(f"    涨跌: {change:+.2f} ({change_pct:+.2f}%)")
            print(f"    开盘: {data['open']:.2f}")
            print(f"    最高: {data['high']:.2f}")
            print(f"    最低: {data['low']:.2f}")
            print(f"    成交量: {data['volume']/10000:.0f}万手")


def test_sina_kline():
    """测试新浪K线数据"""
    print("\n" + "=" * 50)
    print("测试新浪财经K线接口")
    print("=" * 50)

    print("\n获取贵州茅台(600519)最近10日K线:")
    df = SinaFinanceAPI.get_kline("sh600519", scale=240, datalen=10)

    if not df.empty:
        print(df[["day", "open", "high", "low", "close", "volume"]].to_string(index=False))
    else:
        print("获取K线数据失败")


def test_fetcher_sina():
    """测试MarketDataFetcher的新浪接口"""
    print("\n" + "=" * 50)
    print("测试MarketDataFetcher新浪接口")
    print("=" * 50)

    fetcher = MarketDataFetcher()

    # 测试新浪实时行情
    print("\n通过MarketDataFetcher获取实时行情:")
    quotes = fetcher.get_realtime_by_sina(["600519", "000001"])

    for code, data in quotes.items():
        if data:
            print(f"  {data['name']}: {data['price']:.2f}")

    # 测试新浪K线
    print("\n通过MarketDataFetcher获取K线:")
    df = fetcher.get_kline_by_sina("600519", days=5)

    if not df.empty:
        print(df[["日期", "开盘", "收盘", "最高", "最低"]].to_string(index=False))


if __name__ == "__main__":
    test_sina_realtime()
    test_sina_kline()
    test_fetcher_sina()
