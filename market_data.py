#!/usr/bin/env python3
"""
市场数据获取模块
支持数据源：akshare、新浪财经、tushare、baostock
全部国内可用，无需翻墙
"""

import pandas as pd
import requests
import re
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from stock_selector import Stock, Sector

# akshare为可选依赖，不安装也能使用新浪接口
try:
    import akshare as ak
    HAS_AKSHARE = True
except ImportError:
    HAS_AKSHARE = False
    print("提示: akshare未安装，将使用新浪财经接口。如需完整功能，请运行: pip install akshare")


class SinaFinanceAPI:
    """
    新浪财经API封装
    免费、无需注册、国内直接访问
    """

    REALTIME_URL = "http://hq.sinajs.cn/list={codes}"
    KLINE_URL = "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_{code}_{scale}_{datalen}=/CN_MarketDataService.getKLineData"

    @staticmethod
    def get_realtime_quotes(codes: List[str]) -> Dict[str, Dict]:
        """
        获取实时行情
        codes: 股票代码列表，如 ["sh600519", "sz000001"]
               sh=上海，sz=深圳
        返回: {code: {name, price, open, high, low, volume, ...}}
        """
        url = SinaFinanceAPI.REALTIME_URL.format(codes=",".join(codes))
        headers = {"Referer": "http://finance.sina.com.cn"}
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            resp.encoding = "gbk"
            results = {}

            for line in resp.text.strip().split("\n"):
                if "=" not in line:
                    continue
                var_part, data_part = line.split("=", 1)
                code = var_part.split("_")[-1].strip()
                data = data_part.strip().strip('"').rstrip(";").strip('"')

                if not data:
                    continue

                fields = data.split(",")
                if len(fields) < 32:
                    continue

                results[code] = {
                    "name": fields[0],
                    "open": float(fields[1]) if fields[1] else 0,
                    "pre_close": float(fields[2]) if fields[2] else 0,
                    "price": float(fields[3]) if fields[3] else 0,
                    "high": float(fields[4]) if fields[4] else 0,
                    "low": float(fields[5]) if fields[5] else 0,
                    "volume": float(fields[8]) if fields[8] else 0,  # 成交量（股）
                    "amount": float(fields[9]) if fields[9] else 0,  # 成交额（元）
                    "date": fields[30],
                    "time": fields[31],
                }

            return results

        except Exception as e:
            print(f"新浪实时行情获取失败: {e}")
            return {}

    @staticmethod
    def get_kline(code: str, scale: int = 240, datalen: int = 30) -> pd.DataFrame:
        """
        获取K线数据
        code: 股票代码，如 "sh600519"
        scale: K线周期，5/15/30/60/240（分钟），240=日线
        datalen: 数据条数
        """
        try:
            url = SinaFinanceAPI.KLINE_URL
            params = {
                "symbol": code,
                "scale": scale,
                "ma": "no",
                "datalen": datalen,
            }
            resp = requests.get(url, params=params, timeout=10)
            resp.encoding = "utf-8"

            # 解析JSONP响应
            json_str = resp.text.split("=(")[1].rstrip(");")
            import json
            data = json.loads(json_str)

            if not data:
                return pd.DataFrame()

            df = pd.DataFrame(data)
            df["day"] = pd.to_datetime(df["day"])
            df["open"] = df["open"].astype(float)
            df["high"] = df["high"].astype(float)
            df["low"] = df["low"].astype(float)
            df["close"] = df["close"].astype(float)
            df["volume"] = df["volume"].astype(float)

            return df

        except Exception as e:
            print(f"新浪K线获取失败: {e}")
            return pd.DataFrame()

    @staticmethod
    def code_to_sina(code: str) -> str:
        """
        转换股票代码为新浪格式
        600519 -> sh600519
        000001 -> sz000001
        """
        code = code.strip()
        if code.startswith(("6", "9")):
            return f"sh{code}"
        else:
            return f"sz{code}"


class MarketDataFetcher:
    """市场数据获取器（国内可用）"""

    def __init__(self, data_source: str = "akshare"):
        """
        初始化数据获取器
        data_source: 数据源选择，支持 akshare/tushare/baostock
        """
        self._cache = {}
        self._cache_time = {}
        self.data_source = data_source

    def _is_cache_valid(self, key: str, seconds: int = 300) -> bool:
        """检查缓存是否有效（默认5分钟）"""
        if key not in self._cache_time:
            return False
        elapsed = (datetime.now() - self._cache_time[key]).total_seconds()
        return elapsed < seconds

    def get_a_share_sectors(self) -> List[Sector]:
        """
        获取A股板块数据
        返回涨幅靠前的板块
        """
        if not HAS_AKSHARE:
            print("获取板块数据需要安装akshare: pip install akshare")
            return []

        cache_key = "a_sectors"
        if self._is_cache_valid(cache_key):
            return self._cache[cache_key]

        try:
            # 获取板块行情数据（东方财富源，国内直接访问）
            df = ak.stock_board_industry_name_em()

            sectors = []
            for _, row in df.head(20).iterrows():
                sector = Sector(
                    name=row["板块名称"],
                    change_pct=row["涨跌幅"],
                    stocks=[],
                )
                sectors.append(sector)

            self._cache[cache_key] = sectors
            self._cache_time[cache_key] = datetime.now()
            return sectors

        except Exception as e:
            print(f"获取板块数据失败: {e}")
            return []

    def get_sector_stocks(self, sector_name: str) -> List[Stock]:
        """
        获取板块内个股数据
        """
        if not HAS_AKSHARE:
            print("获取板块成分股需要安装akshare: pip install akshare")
            return []

        cache_key = f"sector_{sector_name}"
        if self._is_cache_valid(cache_key):
            return self._cache[cache_key]

        try:
            # 获取板块成分股
            df = ak.stock_board_industry_cons_em(symbol=sector_name)

            stocks = []
            for _, row in df.iterrows():
                stock = Stock(
                    code=row["代码"],
                    name=row["名称"],
                    price=row["最新价"],
                    change_pct=row["涨跌幅"],
                    volume=row["成交量"],
                    turnover_rate=row["换手率"],
                    market_cap=row["总市值"] / 1e8,  # 转换为亿
                    sector=sector_name,
                )
                stocks.append(stock)

            self._cache[cache_key] = stocks
            self._cache_time[cache_key] = datetime.now()
            return stocks

        except Exception as e:
            print(f"获取{sector_name}板块个股失败: {e}")
            return []

    def get_us_market_data(self) -> Dict[str, float]:
        """
        获取美股市场数据（通过国内源）
        使用新浪美股接口，国内可直接访问
        """
        cache_key = "us_market"
        if self._is_cache_valid(cache_key):
            return self._cache[cache_key]

        us_sectors = {}

        # 方式1：直接调用新浪接口（无需akshare）
        try:
            # 纳斯达克指数
            url = "http://hq.sinajs.cn/list=gb_$ixic"
            headers = {"Referer": "http://finance.sina.com.cn"}
            resp = requests.get(url, headers=headers, timeout=10)
            resp.encoding = "gbk"
            match = re.search(r'"([^"]+)"', resp.text)
            if match:
                fields = match.group(1).split(",")
                if len(fields) > 8:
                    price = float(fields[1])
                    pre_close = float(fields[27]) if len(fields) > 27 else price
                    if pre_close > 0:
                        us_sectors["科技"] = round((price - pre_close) / pre_close * 100, 2)
        except Exception as e:
            print(f"获取纳斯达克数据失败: {e}")

        # 道琼斯指数
        try:
            url = "http://hq.sinajs.cn/list=gb_$dji"
            resp = requests.get(url, headers=headers, timeout=10)
            resp.encoding = "gbk"
            match = re.search(r'"([^"]+)"', resp.text)
            if match:
                fields = match.group(1).split(",")
                if len(fields) > 8:
                    price = float(fields[1])
                    pre_close = float(fields[27]) if len(fields) > 27 else price
                    if pre_close > 0:
                        us_sectors["工业"] = round((price - pre_close) / pre_close * 100, 2)
        except Exception as e:
            print(f"获取道琼斯数据失败: {e}")

        # 标普500指数
        try:
            url = "http://hq.sinajs.cn/list=gb_$inx"
            resp = requests.get(url, headers=headers, timeout=10)
            resp.encoding = "gbk"
            match = re.search(r'"([^"]+)"', resp.text)
            if match:
                fields = match.group(1).split(",")
                if len(fields) > 8:
                    price = float(fields[1])
                    pre_close = float(fields[27]) if len(fields) > 27 else price
                    if pre_close > 0:
                        us_sectors["金融"] = round((price - pre_close) / pre_close * 100, 2)
        except Exception as e:
            print(f"获取标普500数据失败: {e}")

        self._cache[cache_key] = us_sectors
        self._cache_time[cache_key] = datetime.now()
        return us_sectors

    def get_us_tech_stocks_performance(self) -> Dict[str, float]:
        """
        获取美股科技巨头个股表现
        用于梦圆策略：筛选大涨的美股科技股 → 找A股供货商
        返回: {股票代码: 涨跌幅%}，如 {"NVDA": 5.2, "AAPL": 2.1}
        """
        cache_key = "us_tech_stocks"
        if self._is_cache_valid(cache_key):
            return self._cache[cache_key]

        # 主要科技巨头及其新浪代码
        tech_stocks = {
            "AAPL": "gb_aapl",
            "NVDA": "gb_nvda",
            "MSFT": "gb_msft",
            "TSLA": "gb_tsla",
            "AMD": "gb_amd",
            "AVGO": "gb_avgo",
            "QCOM": "gb_qcom",
            "META": "gb_meta",
            "AMZN": "gb_amzn",
            "GOOGL": "gb_googl",
        }

        headers = {"Referer": "http://finance.sina.com.cn"}
        results = {}

        for code, sina_code in tech_stocks.items():
            try:
                url = f"http://hq.sinajs.cn/list={sina_code}"
                resp = requests.get(url, headers=headers, timeout=10)
                resp.encoding = "gbk"
                match = re.search(r'"([^"]+)"', resp.text)
                if match:
                    fields = match.group(1).split(",")
                    if len(fields) > 27:
                        price = float(fields[1])
                        pre_close = float(fields[27])
                        if pre_close > 0:
                            change_pct = round((price - pre_close) / pre_close * 100, 2)
                            results[code] = change_pct
            except Exception as e:
                print(f"获取{code}({sina_code})数据失败: {e}")

        self._cache[cache_key] = results
        self._cache_time[cache_key] = datetime.now()
        return results

    def get_us_market_data_alternative(self) -> Dict[str, float]:
        """
        备选方案：通过国内财经网站获取美股板块数据
        如果akshare的美股接口不稳定，可使用此方法
        """
        if not HAS_AKSHARE:
            print("获取美股板块数据需要安装akshare: pip install akshare")
            return {}

        try:
            # 使用akshare获取美股板块行情
            df = ak.stock_us_sector_spot_em()

            sector_mapping = {
                "信息技术": "科技",
                "可选消费": "消费",
                "医疗保健": "医药",
                "金融": "金融",
                "工业": "工业",
                "能源": "能源",
            }

            us_sectors = {}
            for _, row in df.iterrows():
                for cn_name, en_name in sector_mapping.items():
                    if cn_name in row["板块名称"]:
                        us_sectors[en_name] = row["涨跌幅"]
                        break

            return us_sectors

        except Exception as e:
            print(f"获取美股板块数据失败: {e}")
            return {}

    def get_stock_kline(self, code: str, days: int = 30) -> pd.DataFrame:
        """
        获取股票K线数据
        用于走势相似性分析
        优先使用akshare，未安装时使用新浪接口
        """
        # 优先使用新浪接口（更快、无需akshare）
        return self.get_kline_by_sina(code, days)

    def get_realtime_quote(self, code: str) -> Optional[Dict]:
        """
        获取实时行情
        优先使用新浪接口
        """
        # 使用新浪接口
        quotes = self.get_realtime_by_sina([code])
        sina_code = SinaFinanceAPI.code_to_sina(code)

        if sina_code in quotes and quotes[sina_code]:
            data = quotes[sina_code]
            pre_close = data.get("pre_close", 0)
            price = data.get("price", 0)
            change_pct = ((price - pre_close) / pre_close * 100) if pre_close > 0 else 0

            return {
                "code": code,
                "name": data.get("name", ""),
                "price": price,
                "change_pct": round(change_pct, 2),
                "volume": data.get("volume", 0),
                "turnover_rate": 0,  # 新浪接口不直接提供
                "market_cap": 0,     # 新浪接口不直接提供
            }

        return None

    # ============ 新浪财经直接接口 ============

    def get_realtime_by_sina(self, codes: List[str]) -> Dict[str, Dict]:
        """
        使用新浪财经API获取实时行情（无需akshare）
        codes: ["600519", "000001", ...]
        """
        sina_codes = [SinaFinanceAPI.code_to_sina(c) for c in codes]
        return SinaFinanceAPI.get_realtime_quotes(sina_codes)

    def get_kline_by_sina(self, code: str, days: int = 30) -> pd.DataFrame:
        """
        使用新浪财经API获取日K线（无需akshare）
        """
        sina_code = SinaFinanceAPI.code_to_sina(code)
        df = SinaFinanceAPI.get_kline(sina_code, scale=240, datalen=days)

        if not df.empty:
            # 统一列名，与akshare保持一致
            df = df.rename(columns={
                "day": "日期",
                "open": "开盘",
                "high": "最高",
                "low": "最低",
                "close": "收盘",
                "volume": "成交量",
            })

        return df

    # ============ 机构级数据接口 ============

    def get_stock_fundamentals(self, codes: List[str]) -> Dict[str, Dict]:
        """
        获取个股基本面数据
        返回: {code: {pe, pb, roe, dividend_yield, revenue_growth, ...}}
        使用 akshare 的个股指标接口
        """
        if not HAS_AKSHARE:
            print("获取基本面数据需要安装akshare: pip install akshare")
            return {}

        cache_key = f"fundamentals_{'_'.join(sorted(codes[:5]))}"
        if self._is_cache_valid(cache_key, seconds=3600):  # 缓存1小时
            return self._cache[cache_key]

        results = {}
        for code in codes:
            try:
                # 使用akshare获取个股基本面指标（乐咕乐股源）
                df = ak.stock_a_indicator_lg(symbol=code)
                if df.empty:
                    continue

                latest = df.iloc[-1]
                results[code] = {
                    "pe": float(latest.get("pe", 0)),
                    "pe_ttm": float(latest.get("pe_ttm", 0)),
                    "pb": float(latest.get("pb", 0)),
                    "ps": float(latest.get("ps", 0)),
                    "dv_ratio": float(latest.get("dv_ratio", 0)),  # 股息率
                    "total_mv": float(latest.get("total_mv", 0)),  # 总市值(万元)
                }
            except Exception as e:
                # 备选方案：使用东方财富个股页面
                try:
                    df2 = ak.stock_individual_info_em(symbol=code)
                    if not df2.empty:
                        info = dict(zip(df2["item"], df2["value"]))
                        results[code] = {
                            "pe": float(info.get("市盈率(动态)", 0) or 0),
                            "pe_ttm": float(info.get("市盈率(TTM)", 0) or 0),
                            "pb": float(info.get("市净率", 0) or 0),
                            "ps": 0,
                            "dv_ratio": float(info.get("股息率", 0) or 0),
                            "total_mv": float(info.get("总市值", 0) or 0) / 1e4,
                        }
                except Exception as e2:
                    print(f"获取{code}基本面数据失败: {e2}")

        self._cache[cache_key] = results
        self._cache_time[cache_key] = datetime.now()
        return results

    def get_fund_flow(self, code: str) -> Optional[Dict]:
        """
        获取个股资金流向数据
        返回: {main_net, big_order_pct, ...}
        使用 akshare 的资金流向接口
        """
        if not HAS_AKSHARE:
            print("获取资金流向需要安装akshare: pip install akshare")
            return None

        cache_key = f"fund_flow_{code}"
        if self._is_cache_valid(cache_key, seconds=600):  # 缓存10分钟
            return self._cache[cache_key]

        try:
            # 获取个股资金流向（东方财富源）
            df = ak.stock_individual_fund_flow(stock=code, market="sh" if code.startswith("6") else "sz")
            if df.empty:
                return None

            latest = df.iloc[-1]
            result = {
                "main_net": float(latest.get("主力净流入-净额", 0) or 0),  # 主力净流入
                "main_pct": float(latest.get("主力净流入-净占比", 0) or 0),  # 主力净占比
                "big_order_net": float(latest.get("超大单净流入-净额", 0) or 0),
                "big_order_pct": float(latest.get("超大单净流入-净占比", 0) or 0),
                "date": str(latest.get("日期", "")),
            }

            self._cache[cache_key] = result
            self._cache_time[cache_key] = datetime.now()
            return result

        except Exception as e:
            print(f"获取{code}资金流向失败: {e}")
            return None

    def get_sector_fund_flow(self) -> List[Dict]:
        """
        获取板块资金流向数据
        返回: [{name, main_net, change_pct, ...}]
        """
        if not HAS_AKSHARE:
            print("获取板块资金流向需要安装akshare: pip install akshare")
            return []

        cache_key = "sector_fund_flow"
        if self._is_cache_valid(cache_key, seconds=600):
            return self._cache[cache_key]

        try:
            df = ak.stock_sector_fund_flow_rank(indicator="今日", sector_type="行业资金流")
            if df.empty:
                return []

            results = []
            for _, row in df.iterrows():
                results.append({
                    "name": row.get("名称", ""),
                    "change_pct": float(row.get("今日涨跌幅", 0) or 0),
                    "main_net": float(row.get("今日主力净流入-净额", 0) or 0),
                    "main_pct": float(row.get("今日主力净流入-净占比", 0) or 0),
                })

            self._cache[cache_key] = results
            self._cache_time[cache_key] = datetime.now()
            return results

        except Exception as e:
            print(f"获取板块资金流向失败: {e}")
            return []

    def get_north_fund_flow(self) -> Optional[Dict]:
        """
        获取北向资金（沪股通+深股通）净流入数据
        返回: {total, sh_net, sz_net, date}
        """
        if not HAS_AKSHARE:
            print("获取北向资金需要安装akshare: pip install akshare")
            return None

        cache_key = "north_fund"
        if self._is_cache_valid(cache_key, seconds=600):
            return self._cache[cache_key]

        try:
            # 获取北向资金历史数据
            df = ak.stock_hsgt_north_net_flow_in_em(symbol="北上")
            if df.empty:
                return None

            latest = df.iloc[-1]
            result = {
                "total": float(latest.get("当日净流入", 0) or 0),
                "date": str(latest.get("日期", "")),
            }

            self._cache[cache_key] = result
            self._cache_time[cache_key] = datetime.now()
            return result

        except Exception as e:
            print(f"获取北向资金数据失败: {e}")
            return None

    def get_stock_detail(self, code: str) -> Optional[Dict]:
        """
        获取单只股票的完整数据（行情+基本面+资金流向）
        返回合并后的数据字典
        """
        result = {"code": code}

        # 实时行情
        quote = self.get_realtime_quote(code)
        if quote:
            result.update(quote)

        # 基本面
        fundamentals = self.get_stock_fundamentals([code])
        if code in fundamentals:
            result.update(fundamentals[code])

        # 资金流向
        fund_flow = self.get_fund_flow(code)
        if fund_flow:
            result["main_fund_flow"] = fund_flow.get("main_net", 0)
            result["big_order_ratio"] = fund_flow.get("big_order_pct", 0)

        return result if len(result) > 1 else None

    def enrich_stocks_with_fundamentals(self, stocks: List) -> List:
        """
        为股票列表补充基本面和资金流向数据
        修改 Stock 对象的扩展字段
        """
        if not HAS_AKSHARE:
            return stocks

        codes = [s.code for s in stocks]

        # 批量获取基本面
        fundamentals = self.get_stock_fundamentals(codes)

        # 逐个获取资金流向（有频率限制，只取前20只）
        for stock in stocks[:20]:
            fund_data = fundamentals.get(stock.code, {})
            if fund_data:
                stock.pe = fund_data.get("pe_ttm", fund_data.get("pe", stock.pe))
                stock.pb = fund_data.get("pb", stock.pb)
                stock.dividend_yield = fund_data.get("dv_ratio", stock.dividend_yield)
                if fund_data.get("total_mv", 0) > 0:
                    stock.market_cap = fund_data["total_mv"] / 1e4  # 万元转亿

            # 资金流向
            flow = self.get_fund_flow(stock.code)
            if flow:
                stock.main_fund_flow = flow.get("main_net", 0) / 1e4  # 转万元
                stock.big_order_ratio = flow.get("big_order_pct", 0)

        return stocks


def calculate_similarity(df1: pd.DataFrame, df2: pd.DataFrame) -> float:
    """
    计算两只股票走势相似度
    使用归一化后的欧氏距离
    """
    if df1.empty or df2.empty:
        return 0.0

    try:
        # 取最近20个交易日
        min_len = min(len(df1), len(df2), 20)
        prices1 = df1["收盘"].tail(min_len).values
        prices2 = df2["收盘"].tail(min_len).values

        # 归一化
        norm1 = (prices1 - prices1.min()) / (prices1.max() - prices1.min() + 1e-10)
        norm2 = (prices2 - prices2.min()) / (prices2.max() - prices2.min() + 1e-10)

        # 计算欧氏距离
        distance = ((norm1 - norm2) ** 2).mean() ** 0.5

        # 转换为相似度（0-1）
        similarity = 1 / (1 + distance)
        return round(similarity, 4)

    except Exception as e:
        print(f"计算相似度失败: {e}")
        return 0.0


# 使用示例
if __name__ == "__main__":
    fetcher = MarketDataFetcher()

    # 获取强势板块
    print("获取A股板块数据...")
    sectors = fetcher.get_a_share_sectors()
    for sector in sectors[:5]:
        print(f"{sector.name}: {sector.change_pct}%")

    # 获取美股数据（国内源）
    print("\n获取美股数据...")
    us_data = fetcher.get_us_market_data()
    for name, change in us_data.items():
        print(f"{name}: {change}%")
