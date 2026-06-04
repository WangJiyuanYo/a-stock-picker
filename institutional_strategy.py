#!/usr/bin/env python3
"""
机构选股策略模块
包含：价值投资、多因子量化、资金流向、行业轮动
以及：仓位管理、风险管理
"""

import math
from datetime import datetime
from enum import Enum
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field

from stock_selector import (
    Stock, Sector, TradingSignal, PositionPlan, RiskMetrics,
    GroupTipSignal, NanshenPosition,
    NANSHEN_STAGES, NANSHEN_ADD_STEPS,
    Strategy, format_signal, format_position_plan, format_risk_metrics,
    format_nanshen_position,
)


# ============================================================
# 经济周期定义
# ============================================================

class EconomicCycle(Enum):
    """经济周期阶段"""
    RECOVERY = "recovery"      # 复苏期
    EXPANSION = "expansion"    # 繁荣期
    SLOWDOWN = "slowdown"      # 滞涨期
    RECESSION = "recession"    # 衰退期


# 行业轮动映射：不同经济周期下的优先配置行业
CYCLE_SECTOR_MAPPING = {
    EconomicCycle.RECOVERY: {
        "优先行业": ["汽车", "房地产", "家电", "有色金属", "建材"],
        "逻辑": "复苏期利率低、消费回暖，可选消费和周期股率先反弹",
        "仓位建议": 70,
    },
    EconomicCycle.EXPANSION: {
        "优先行业": ["半导体", "计算机", "新能源", "军工", "机械"],
        "逻辑": "繁荣期企业盈利改善，成长股和科技股表现最佳",
        "仓位建议": 80,
    },
    EconomicCycle.SLOWDOWN: {
        "优先行业": ["白酒", "食品饮料", "医药", "公用事业", "银行"],
        "逻辑": "滞涨期防御为主，消费和高股息板块抗跌",
        "仓位建议": 50,
    },
    EconomicCycle.RECESSION: {
        "优先行业": ["银行", "保险", "电力", "高速公路", "债券类"],
        "逻辑": "衰退期降息预期，高股息和债券类资产占优",
        "仓位建议": 30,
    },
}

# 板块到行业的细分映射
SECTOR_SUB_MAPPING = {
    "科技": ["半导体", "软件开发", "人工智能", "计算机应用", "消费电子"],
    "消费": ["白酒", "家电", "食品饮料", "零售", "汽车"],
    "医药": ["创新药", "医疗器械", "生物医药", "中药", "CXO"],
    "金融": ["银行", "券商", "保险", "多元金融"],
    "新能源": ["光伏", "锂电池", "风电", "储能", "新能源车"],
    "周期": ["有色金属", "钢铁", "煤炭", "化工", "建材"],
    "防御": ["公用事业", "电力", "高速公路", "水务"],
}


# ============================================================
# 价值投资选股器
# ============================================================

class ValueSelector:
    """
    价值投资选股策略
    核心逻辑：寻找被低估的优质公司
    筛选条件：
    - PE < 行业均值 * 0.8（估值偏低）
    - PB < 3.0（市净率合理）
    - ROE > 15%（盈利能力强）
    - 股息率 > 2%（分红稳定）
    - 资产负债率 < 60%（财务健康）
    """

    @staticmethod
    def calculate_intrinsic_value(stock: Stock, growth_rate: float = 0.1) -> float:
        """
        简化的 DCF 内在价值估算
        假设未来5年按 growth_rate 增长，之后永续增长3%
        """
        if stock.pe <= 0 or stock.price <= 0:
            return 0.0

        # 当前 EPS
        eps = stock.price / stock.pe

        # 未来5年现金流
        discount_rate = 0.1  # 折现率10%
        total_pv = 0.0
        for year in range(1, 6):
            future_eps = eps * (1 + growth_rate) ** year
            pv = future_eps / (1 + discount_rate) ** year
            total_pv += pv

        # 终值
        terminal_eps = eps * (1 + growth_rate) ** 5 * (1 + 0.03)
        terminal_value = terminal_eps / (discount_rate - 0.03)
        terminal_pv = terminal_value / (1 + discount_rate) ** 5

        intrinsic = total_pv + terminal_pv
        return round(intrinsic, 2)

    @staticmethod
    def score_stock(stock: Stock) -> float:
        """
        价值投资评分（0-100）
        综合考虑估值、盈利、分红、财务健康
        """
        score = 0.0

        # PE 评分（30分）— 越低越好，但要为正
        if 0 < stock.pe <= 10:
            score += 30
        elif 10 < stock.pe <= 20:
            score += 20
        elif 20 < stock.pe <= 30:
            score += 10
        elif stock.pe > 30 or stock.pe < 0:
            score += 0

        # PB 评分（20分）
        if 0 < stock.pb <= 1.0:
            score += 20
        elif 1.0 < stock.pb <= 2.0:
            score += 15
        elif 2.0 < stock.pb <= 3.0:
            score += 10
        elif stock.pb > 3.0:
            score += 0

        # ROE 评分（25分）
        if stock.roe >= 20:
            score += 25
        elif stock.roe >= 15:
            score += 20
        elif stock.roe >= 10:
            score += 10
        elif stock.roe < 10:
            score += 0

        # 股息率评分（15分）
        if stock.dividend_yield >= 4:
            score += 15
        elif stock.dividend_yield >= 2:
            score += 10
        elif stock.dividend_yield >= 1:
            score += 5

        # 财务健康评分（10分）
        if stock.debt_ratio <= 30:
            score += 10
        elif stock.debt_ratio <= 50:
            score += 7
        elif stock.debt_ratio <= 60:
            score += 3

        return score

    @staticmethod
    def select(stocks: List[Stock], min_score: float = 60) -> List[TradingSignal]:
        """
        价值投资选股
        返回评分最高的股票，生成交易信号
        """
        candidates = []
        for stock in stocks:
            # 基础筛选
            if stock.pe <= 0 or stock.pb <= 0:
                continue
            if stock.market_cap < 50:  # 市值过小的不选
                continue

            score = ValueSelector.score_stock(stock)
            if score >= min_score:
                candidates.append((stock, score))

        # 按评分排序
        candidates.sort(key=lambda x: x[1], reverse=True)

        signals = []
        for stock, score in candidates[:10]:
            # 计算安全边际
            intrinsic = ValueSelector.calculate_intrinsic_value(stock)
            safety_margin = 0.0
            if intrinsic > 0:
                safety_margin = (intrinsic - stock.price) / stock.price * 100

            # 价值投资的止损和止盈更宽松
            stop_loss_pct = 0.12  # 12%止损（价值投资容忍更大回撤）
            take_profit_pct = 0.25  # 25%止盈

            signal = TradingSignal(
                stock=stock,
                strategy=Strategy.VALUE,
                buy_price=stock.price,
                stop_loss=round(stock.price * (1 - stop_loss_pct), 2),
                take_profit=round(stock.price * (1 + take_profit_pct), 2),
                position_pct=10,  # 价值投资初始仓位更小（10%）
                reason=(
                    f"价值投资: PE={stock.pe:.1f}, PB={stock.pb:.2f}, "
                    f"ROE={stock.roe:.1f}%, 股息率={stock.dividend_yield:.1f}%, "
                    f"评分{score:.0f}, 安全边际{safety_margin:.1f}%"
                ),
                take_profit_levels=[
                    {"trigger_pct": 10, "sell_pct": 30, "price": round(stock.price * 1.1, 2)},
                    {"trigger_pct": 20, "sell_pct": 30, "price": round(stock.price * 1.2, 2)},
                    {"trigger_pct": 30, "sell_pct": 40, "price": round(stock.price * 1.3, 2)},
                ],
                max_position=25,  # 单票最大25%
                holding_period="long",  # 长线持有
                risk_reward_ratio=round(take_profit_pct / stop_loss_pct, 2),
                confidence=min(score, 95),
            )
            signals.append(signal)

        return signals


# ============================================================
# 多因子量化选股器
# ============================================================

class MultiFactorSelector:
    """
    多因子量化选股策略
    三因子模型：质量(40%) + 价值(30%) + 动量(30%)
    机构最常用的量化选股框架
    """

    # 因子权重
    FACTOR_WEIGHTS = {
        "quality": 0.40,   # 质量因子
        "value": 0.30,     # 价值因子
        "momentum": 0.30,  # 动量因子
    }

    @staticmethod
    def quality_score(stock: Stock) -> float:
        """
        质量因子评分（0-100）
        高ROE、低负债、稳定盈利增长
        """
        score = 0.0

        # ROE（40分）
        if stock.roe >= 25:
            score += 40
        elif stock.roe >= 20:
            score += 35
        elif stock.roe >= 15:
            score += 25
        elif stock.roe >= 10:
            score += 15
        else:
            score += 5

        # 净利润增长（30分）
        if stock.net_profit_growth >= 30:
            score += 30
        elif stock.net_profit_growth >= 20:
            score += 25
        elif stock.net_profit_growth >= 10:
            score += 15
        elif stock.net_profit_growth >= 0:
            score += 5

        # 资产负债率（30分，越低越好）
        if stock.debt_ratio <= 30:
            score += 30
        elif stock.debt_ratio <= 40:
            score += 22
        elif stock.debt_ratio <= 50:
            score += 15
        elif stock.debt_ratio <= 60:
            score += 8

        return score

    @staticmethod
    def value_score(stock: Stock) -> float:
        """
        价值因子评分（0-100）
        低PE、低PB、高股息率
        """
        score = 0.0

        # PE（40分）
        if 0 < stock.pe <= 8:
            score += 40
        elif 8 < stock.pe <= 15:
            score += 30
        elif 15 < stock.pe <= 25:
            score += 15
        elif stock.pe > 25:
            score += 0

        # PB（30分）
        if 0 < stock.pb <= 1.0:
            score += 30
        elif 1.0 < stock.pb <= 2.0:
            score += 20
        elif 2.0 < stock.pb <= 3.5:
            score += 10

        # 股息率（30分）
        if stock.dividend_yield >= 5:
            score += 30
        elif stock.dividend_yield >= 3:
            score += 22
        elif stock.dividend_yield >= 1.5:
            score += 12
        elif stock.dividend_yield >= 0.5:
            score += 5

        return score

    @staticmethod
    def momentum_score(stock: Stock) -> float:
        """
        动量因子评分（0-100）
        近期涨幅、资金流入、换手率活跃度
        """
        score = 0.0

        # 涨幅动量（40分）— 适度上涨优于暴涨
        if 2 <= stock.change_pct <= 8:
            score += 40
        elif 0 < stock.change_pct < 2:
            score += 20
        elif 8 < stock.change_pct <= 15:
            score += 25  # 涨太多反而扣分
        elif stock.change_pct > 15:
            score += 10

        # 主力资金流入（35分）
        if stock.main_fund_flow > 5000:  # 净流入>5000万
            score += 35
        elif stock.main_fund_flow > 2000:
            score += 25
        elif stock.main_fund_flow > 0:
            score += 12
        elif stock.main_fund_flow < -2000:
            score -= 10

        # 换手率适中（25分）
        if 3 <= stock.turnover_rate <= 10:
            score += 25
        elif 1 <= stock.turnover_rate < 3:
            score += 15
        elif 10 < stock.turnover_rate <= 15:
            score += 12

        return max(score, 0)

    @staticmethod
    def composite_score(stock: Stock) -> Dict:
        """计算综合因子得分"""
        q = MultiFactorSelector.quality_score(stock)
        v = MultiFactorSelector.value_score(stock)
        m = MultiFactorSelector.momentum_score(stock)

        total = (
            q * MultiFactorSelector.FACTOR_WEIGHTS["quality"]
            + v * MultiFactorSelector.FACTOR_WEIGHTS["value"]
            + m * MultiFactorSelector.FACTOR_WEIGHTS["momentum"]
        )

        return {
            "stock": stock,
            "total": round(total, 1),
            "quality": round(q, 1),
            "value": round(v, 1),
            "momentum": round(m, 1),
        }

    @staticmethod
    def select(stocks: List[Stock], min_score: float = 55) -> List[TradingSignal]:
        """多因子选股"""
        scored = []
        for stock in stocks:
            if stock.market_cap < 30:
                continue
            result = MultiFactorSelector.composite_score(stock)
            if result["total"] >= min_score:
                scored.append(result)

        scored.sort(key=lambda x: x["total"], reverse=True)

        signals = []
        for item in scored[:10]:
            stock = item["stock"]
            score = item["total"]

            # 根据分数调整仓位
            if score >= 80:
                position_pct = 15
            elif score >= 70:
                position_pct = 12
            else:
                position_pct = 10

            signal = TradingSignal(
                stock=stock,
                strategy=Strategy.MULTI_FACTOR,
                buy_price=stock.price,
                stop_loss=round(stock.price * 0.90, 2),  # 10%止损
                take_profit=round(stock.price * 1.20, 2),  # 20%止盈
                position_pct=position_pct,
                reason=(
                    f"多因子: 综合{score:.0f}分 "
                    f"(质量{item['quality']:.0f}/价值{item['value']:.0f}/动量{item['momentum']:.0f})"
                ),
                take_profit_levels=[
                    {"trigger_pct": 8, "sell_pct": 25, "price": round(stock.price * 1.08, 2)},
                    {"trigger_pct": 15, "sell_pct": 35, "price": round(stock.price * 1.15, 2)},
                    {"trigger_pct": 25, "sell_pct": 40, "price": round(stock.price * 1.25, 2)},
                ],
                max_position=20,
                holding_period="medium",
                risk_reward_ratio=2.0,
                confidence=min(score, 95),
            )
            signals.append(signal)

        return signals


# ============================================================
# 资金流向选股器
# ============================================================

class FundFlowSelector:
    """
    资金流向选股策略
    跟踪聪明钱：主力资金净流入 + 北向资金 + 大单比例
    核心逻辑：资金流入的股票短期上涨概率大
    """

    @staticmethod
    def score_stock(stock: Stock) -> float:
        """资金流向评分（0-100）"""
        score = 0.0

        # 主力资金净流入（40分）
        if stock.main_fund_flow > 10000:  # 净流入>1亿
            score += 40
        elif stock.main_fund_flow > 5000:
            score += 32
        elif stock.main_fund_flow > 2000:
            score += 22
        elif stock.main_fund_flow > 0:
            score += 10

        # 北向资金（30分）
        if stock.north_fund_flow > 5000:
            score += 30
        elif stock.north_fund_flow > 2000:
            score += 22
        elif stock.north_fund_flow > 0:
            score += 12

        # 大单比例（30分）
        if stock.big_order_ratio > 20:
            score += 30
        elif stock.big_order_ratio > 10:
            score += 22
        elif stock.big_order_ratio > 5:
            score += 12

        return score

    @staticmethod
    def select(stocks: List[Stock], min_score: float = 50) -> List[TradingSignal]:
        """资金流向选股"""
        candidates = []
        for stock in stocks:
            if stock.market_cap < 50:
                continue
            score = FundFlowSelector.score_stock(stock)
            if score >= min_score:
                candidates.append((stock, score))

        candidates.sort(key=lambda x: x[1], reverse=True)

        signals = []
        for stock, score in candidates[:8]:
            signal = TradingSignal(
                stock=stock,
                strategy=Strategy.FUND_FLOW,
                buy_price=stock.price,
                stop_loss=round(stock.price * 0.93, 2),  # 7%止损
                take_profit=round(stock.price * 1.12, 2),  # 12%止盈
                position_pct=15,
                reason=(
                    f"资金流入: 主力{stock.main_fund_flow/10000:.1f}亿, "
                    f"北向{stock.north_fund_flow/10000:.2f}亿, "
                    f"大单比例{stock.big_order_ratio:.1f}%, 评分{score:.0f}"
                ),
                take_profit_levels=[
                    {"trigger_pct": 5, "sell_pct": 30, "price": round(stock.price * 1.05, 2)},
                    {"trigger_pct": 10, "sell_pct": 40, "price": round(stock.price * 1.10, 2)},
                    {"trigger_pct": 15, "sell_pct": 30, "price": round(stock.price * 1.15, 2)},
                ],
                max_position=20,
                holding_period="short",
                risk_reward_ratio=round(0.12 / 0.07, 2),
                confidence=min(score, 90),
            )
            signals.append(signal)

        return signals


# ============================================================
# 行业轮动选股器
# ============================================================

class SectorRotationSelector:
    """
    行业轮动选股策略
    根据经济周期阶段配置对应行业
    考虑政策周期、流动性周期、盈利周期的叠加
    """

    @staticmethod
    def determine_cycle(indicators: Dict[str, float]) -> EconomicCycle:
        """
        根据宏观指标判断经济周期
        indicators 示例:
        {
            "gdp_growth": 5.2,      # GDP增速
            "cpi": 2.1,             # CPI
            "pmi": 51.5,            # PMI
            "m2_growth": 10.5,      # M2增速
            "interest_rate": 3.85,  # 基准利率
        }
        """
        pmi = indicators.get("pmi", 50)
        cpi = indicators.get("cpi", 2)
        gdp = indicators.get("gdp_growth", 5)
        m2 = indicators.get("m2_growth", 8)

        # 简化的周期判断逻辑
        # 衰退：PMI < 49 且 GDP < 4
        if pmi < 49 and gdp < 4:
            return EconomicCycle.RECESSION
        # 滞涨：CPI >= 3 或 PMI<50 且 GDP<5
        elif cpi >= 3 or (pmi < 50 and gdp < 5):
            return EconomicCycle.SLOWDOWN
        # 繁荣：PMI >= 52 且 GDP >= 6
        elif pmi >= 52 and gdp >= 6:
            return EconomicCycle.EXPANSION
        # 复苏：PMI >= 51 且 GDP >= 5
        elif pmi >= 51 and gdp >= 5:
            return EconomicCycle.RECOVERY
        else:
            return EconomicCycle.RECOVERY

    @staticmethod
    def get_target_sectors(cycle: EconomicCycle) -> Dict:
        """获取目标周期的配置行业"""
        return CYCLE_SECTOR_MAPPING.get(cycle, CYCLE_SECTOR_MAPPING[EconomicCycle.RECOVERY])

    @staticmethod
    def select(
        stocks: List[Stock],
        cycle: EconomicCycle,
    ) -> List[TradingSignal]:
        """行业轮动选股"""
        config = CYCLE_SECTOR_MAPPING.get(cycle, CYCLE_SECTOR_MAPPING[EconomicCycle.RECOVERY])
        target_sectors = config["优先行业"]
        cycle_logic = config["逻辑"]

        # 筛选目标行业中的股票
        candidates = []
        for stock in stocks:
            if stock.sector in target_sectors and stock.change_pct > 0:
                candidates.append(stock)

        # 按涨幅和市值综合排序
        candidates.sort(
            key=lambda x: x.change_pct * 0.6 + (x.market_cap / 100) * 0.4,
            reverse=True,
        )

        signals = []
        for stock in candidates[:8]:
            # 中线持有，止盈止损更宽
            signal = TradingSignal(
                stock=stock,
                strategy=Strategy.SECTOR_ROTATION,
                buy_price=stock.price,
                stop_loss=round(stock.price * 0.90, 2),  # 10%止损
                take_profit=round(stock.price * 1.20, 2),  # 20%止盈
                position_pct=12,
                reason=(
                    f"行业轮动({cycle.value}): {stock.sector}板块, "
                    f"{cycle_logic}, 涨幅{stock.change_pct}%"
                ),
                take_profit_levels=[
                    {"trigger_pct": 8, "sell_pct": 25, "price": round(stock.price * 1.08, 2)},
                    {"trigger_pct": 15, "sell_pct": 35, "price": round(stock.price * 1.15, 2)},
                    {"trigger_pct": 25, "sell_pct": 40, "price": round(stock.price * 1.25, 2)},
                ],
                max_position=20,
                holding_period="medium",
                risk_reward_ratio=2.0,
                confidence=70,
            )
            signals.append(signal)

        return signals


# ============================================================
# 仓位管理器
# ============================================================

class PositionManager:
    """
    仓位管理器
    基于ATR波动率计算仓位，支持分批建仓/减仓
    """

    @staticmethod
    def calculate_position_by_atr(
        total_capital: float,
        risk_per_trade_pct: float,
        atr: float,
        price: float,
        atr_multiplier: float = 2.0,
    ) -> Dict:
        """
        基于ATR的仓位计算（海龟交易法则）
        total_capital: 总资金
        risk_per_trade_pct: 单笔交易风险占比（如2%）
        atr: ATR值
        price: 当前价格
        atr_multiplier: ATR止损倍数（通常2倍ATR）
        """
        if atr <= 0 or price <= 0:
            return {"shares": 0, "position_value": 0, "position_pct": 0, "stop_loss": 0}

        # 单笔最大亏损金额
        max_loss = total_capital * risk_per_trade_pct / 100

        # 止损距离 = ATR * 倍数
        stop_distance = atr * atr_multiplier

        # 可买股数
        shares = int(max_loss / stop_distance)
        shares = (shares // 100) * 100  # A股100股整数倍

        # 仓位市值
        position_value = shares * price

        # 仓位占比
        position_pct = round(position_value / total_capital * 100, 2)

        # 止损价
        stop_loss = round(price - stop_distance, 2)

        return {
            "shares": shares,
            "position_value": round(position_value, 2),
            "position_pct": position_pct,
            "stop_loss": stop_loss,
            "stop_distance": round(stop_distance, 2),
            "max_loss": round(max_loss, 2),
        }

    @staticmethod
    def create_build_plan(
        stock: Stock,
        total_position_pct: float,
        steps: int = 3,
        current_position_pct: float = 0.0,
    ) -> PositionPlan:
        """
        创建分批建仓计划
        默认3批建仓：第1批50%，第2批30%，第3批20%
        每批间隔下跌3%
        """
        step_pcts = [50, 30, 20]  # 每批占比
        step_triggers = [-2, -5, -10]  # 相对于当前价的触发跌幅(%)

        build_steps = []
        remaining = total_position_pct - current_position_pct

        for i in range(min(steps, len(step_pcts))):
            batch_pct = round(remaining * step_pcts[i] / 100, 1)
            trigger_price = round(stock.price * (1 + step_triggers[i] / 100), 2)
            build_steps.append({
                "price": trigger_price,
                "pct": batch_pct,
                "trigger": f"价格跌至{trigger_price}时",
            })

        # 减仓计划：阶梯止盈
        reduce_steps = [
            {"price": round(stock.price * 1.10, 2), "pct": 30, "trigger": "涨幅10%时"},
            {"price": round(stock.price * 1.20, 2), "pct": 30, "trigger": "涨幅20%时"},
            {"price": round(stock.price * 1.30, 2), "pct": 40, "trigger": "涨幅30%时"},
        ]

        plan = PositionPlan(
            stock_code=stock.code,
            stock_name=stock.name,
            current_price=stock.price,
            total_position_pct=total_position_pct,
            build_steps=build_steps,
            reduce_steps=reduce_steps,
            stop_loss=round(stock.price * 0.92, 2),
            stop_loss_type="trailing",
            take_profit_levels=[
                {"trigger_pct": 10, "sell_pct": 30},
                {"trigger_pct": 20, "sell_pct": 30},
                {"trigger_pct": 30, "sell_pct": 40},
            ],
            max_loss_pct=2.0,
            holding_days_limit=0,
            current_position_pct=current_position_pct,
            avg_cost=stock.price,
        )

        return plan

    @staticmethod
    def calculate_reduce_plan(
        stock: Stock,
        current_position_pct: float,
        avg_cost: float,
        reason: str = "止盈减仓",
    ) -> PositionPlan:
        """
        计算减仓计划
        根据盈利/亏损状态调整减仓节奏
        """
        profit_pct = (stock.price - avg_cost) / avg_cost * 100 if avg_cost > 0 else 0

        if profit_pct >= 20:
            # 大幅盈利：快速减仓
            reduce_steps = [
                {"price": stock.price, "pct": 40, "trigger": f"当前盈利{profit_pct:.1f}%，立即减仓"},
                {"price": round(stock.price * 1.05, 2), "pct": 30, "trigger": "再涨5%继续减"},
                {"price": round(stock.price * 1.10, 2), "pct": 30, "trigger": "再涨10%清仓"},
            ]
        elif profit_pct >= 10:
            # 中等盈利：分批减仓
            reduce_steps = [
                {"price": round(stock.price * 1.05, 2), "pct": 30, "trigger": "涨5%减仓"},
                {"price": round(stock.price * 1.10, 2), "pct": 40, "trigger": "涨10%减仓"},
                {"price": round(stock.price * 1.15, 2), "pct": 30, "trigger": "涨15%清仓"},
            ]
        elif profit_pct < -8:
            # 亏损较大：止损
            reduce_steps = [
                {"price": stock.price, "pct": 100, "trigger": f"亏损{profit_pct:.1f}%，止损离场"},
            ]
        else:
            # 小幅盈亏：持有观察
            reduce_steps = [
                {"price": round(avg_cost * 1.15, 2), "pct": 50, "trigger": "盈利15%减半仓"},
                {"price": round(avg_cost * 0.92, 2), "pct": 100, "trigger": "亏损8%止损"},
            ]

        plan = PositionPlan(
            stock_code=stock.code,
            stock_name=stock.name,
            current_price=stock.price,
            total_position_pct=current_position_pct,
            reduce_steps=reduce_steps,
            stop_loss=round(avg_cost * 0.92, 2) if avg_cost > 0 else round(stock.price * 0.92, 2),
            current_position_pct=current_position_pct,
            avg_cost=avg_cost,
        )

        return plan


# ============================================================
# 风险管理器
# ============================================================

class RiskManager:
    """
    组合风险管理器
    控制：单票仓位、行业集中度、总仓位、最大回撤
    """

    # 限制参数
    MAX_SINGLE_POSITION = 25.0   # 单票最大仓位 (%)
    MAX_SECTOR_EXPOSURE = 35.0   # 单行业最大仓位 (%)
    MAX_TOTAL_EXPOSURE = 80.0    # 总仓位上限 (%)
    MAX_DRAWDOWN_LIMIT = 15.0    # 最大回撤限制 (%)
    MAX_CORRELATION = 0.7        # 持仓间最大相关性

    @staticmethod
    def check_single_position(position_pct: float) -> Tuple[bool, str]:
        """检查单票仓位是否合规"""
        if position_pct > RiskManager.MAX_SINGLE_POSITION:
            return False, f"单票仓位{position_pct}%超过限制{RiskManager.MAX_SINGLE_POSITION}%"
        return True, "合规"

    @staticmethod
    def check_sector_exposure(
        sector_exposure: Dict[str, float],
    ) -> Tuple[bool, List[str]]:
        """检查行业集中度"""
        warnings = []
        for sector, pct in sector_exposure.items():
            if pct > RiskManager.MAX_SECTOR_EXPOSURE:
                warnings.append(
                    f"行业{sector}仓位{pct:.1f}%超过限制{RiskManager.MAX_SECTOR_EXPOSURE}%"
                )
        return len(warnings) == 0, warnings

    @staticmethod
    def check_total_exposure(total_pct: float) -> Tuple[bool, str]:
        """检查总仓位"""
        if total_pct > RiskManager.MAX_TOTAL_EXPOSURE:
            return False, f"总仓位{total_pct:.1f}%超过限制{RiskManager.MAX_TOTAL_EXPOSURE}%"
        return True, "合规"

    @staticmethod
    def calculate_portfolio_risk(
        positions: List[Dict],
    ) -> RiskMetrics:
        """
        计算组合风险指标
        positions: [{"code", "name", "sector", "position_pct", "beta", "price"}]
        """
        total_exposure = sum(p["position_pct"] for p in positions)
        sector_exposure = {}
        max_single = 0.0

        for p in positions:
            sector = p.get("sector", "未知")
            sector_exposure[sector] = sector_exposure.get(sector, 0) + p["position_pct"]
            max_single = max(max_single, p["position_pct"])

        # 简化的组合beta（加权平均）
        portfolio_beta = 1.0
        if total_exposure > 0:
            portfolio_beta = sum(
                p.get("beta", 1.0) * p["position_pct"]
                for p in positions
            ) / total_exposure

        # 简化的VaR估算（组合波动率 * 1.65）
        portfolio_volatility = 2.0  # 假设日度波动率2%
        var_95 = portfolio_volatility * 1.65 * (total_exposure / 100)

        risk = RiskMetrics(
            total_exposure=round(total_exposure, 1),
            sector_exposure={k: round(v, 1) for k, v in sector_exposure.items()},
            max_single_position=round(max_single, 1),
            portfolio_beta=round(portfolio_beta, 2),
            max_drawdown_limit=RiskManager.MAX_DRAWDOWN_LIMIT,
            current_drawdown=0.0,
            var_95=round(var_95, 2),
            sharpe_ratio=0.0,
        )

        return risk

    @staticmethod
    def suggest_rebalance(
        risk: RiskMetrics,
        new_signal: TradingSignal,
    ) -> Dict:
        """
        根据风险约束给出调仓建议
        返回是否允许新建仓位，以及建议的仓位调整
        """
        suggestions = []

        # 检查总仓位
        new_total = risk.total_exposure + new_signal.position_pct
        if new_total > RiskManager.MAX_TOTAL_EXPOSURE:
            excess = new_total - RiskManager.MAX_TOTAL_EXPOSURE
            suggestions.append(
                f"总仓位将达{new_total:.1f}%，建议先减仓{excess:.1f}%"
            )

        # 检查行业集中度
        stock_sector = new_signal.stock.sector
        current_sector = risk.sector_exposure.get(stock_sector, 0)
        new_sector = current_sector + new_signal.position_pct
        if new_sector > RiskManager.MAX_SECTOR_EXPOSURE:
            suggestions.append(
                f"{stock_sector}行业仓位将达{new_sector:.1f}%，"
                f"建议降至{RiskManager.MAX_SECTOR_EXPOSURE}%以内"
            )

        # 检查单票仓位
        if new_signal.position_pct > RiskManager.MAX_SINGLE_POSITION:
            suggestions.append(
                f"单票仓位{new_signal.position_pct}%过大，"
                f"建议不超过{RiskManager.MAX_SINGLE_POSITION}%"
            )

        can_open = len(suggestions) == 0

        return {
            "can_open": can_open,
            "suggestions": suggestions,
            "adjusted_position": min(
                new_signal.position_pct,
                RiskManager.MAX_SINGLE_POSITION,
                RiskManager.MAX_TOTAL_EXPOSURE - risk.total_exposure,
            ),
        }


# ============================================================
# 楠神策略（群友推票跟随）
# ============================================================

class NanshenStrategy:
    """
    楠神策略：群友推荐股票 → 建1手底仓 → 按规则执行后续操作

    核心规则：
    1. 群友推荐时立即买入1手（100股）底仓
    2. 金字塔加仓：跌5%加2手，跌10%加3手，跌18%加4手（满仓10手）
    3. 止损：持仓成本跌12%清仓 / 单票亏损超总资金3%清仓 / 持有30天未盈利清仓
    4. 止盈：涨10%卖1/3，涨20%卖1/3，涨30%清仓
    5. 移动止盈：涨幅超15%后，止损线上移到最高价下方8%
    6. 同时跟踪上限5只，同行业不超过2只
    """

    MAX_TRACK = 5           # 同时跟踪上限
    MAX_PER_STOCK = 10      # 单只最大手数（1000股）
    STOP_LOSS_PCT = 12      # 主止损百分比
    TIME_STOP_DAYS = 30     # 时间止损天数
    MAX_LOSS_OF_TOTAL = 3   # 单票最大亏损占总资金比例 (%)
    MIN_ADD_INTERVAL = 2    # 加仓最小间隔（交易日）
    TRAILING_ACTIVATE = 15  # 移动止盈启动涨幅 (%)
    TRAILING_DISTANCE = 8   # 移动止盈回撤距离 (%)

    # 止盈阶梯
    TAKE_PROFIT_STEPS = [
        {"trigger_pct": 10, "sell_ratio": 1/3, "desc": "涨10%卖出1/3"},
        {"trigger_pct": 20, "sell_ratio": 1/3, "desc": "涨20%卖出1/3"},
        {"trigger_pct": 30, "sell_ratio": 1.0, "desc": "涨30%清仓"},
    ]

    def __init__(self, total_capital: float = 1000000):
        """
        total_capital: 总资金（用于计算仓位限制）
        """
        self.total_capital = total_capital
        self.positions: Dict[str, NanshenPosition] = {}  # code -> position
        self.signals: List[GroupTipSignal] = []  # 历史信号记录

    def on_tip_received(
        self,
        stock_code: str,
        stock_name: str,
        current_price: float,
        tipper: str,
        reason: str = "",
        is_limit_up: bool = False,
    ) -> Dict:
        """
        群友推荐股票时调用
        返回: {"success": bool, "message": str, "position": NanshenPosition or None}
        """
        # 记录信号
        signal = GroupTipSignal(
            stock_code=stock_code,
            stock_name=stock_name,
            tip_time=datetime.now(),
            tipper=tipper,
            reason=reason,
            entry_price=current_price if not is_limit_up else 0,
        )
        self.signals.append(signal)

        # 检查是否已在跟踪
        if stock_code in self.positions:
            return {
                "success": False,
                "message": f"❌ {stock_name}({stock_code}) 已在跟踪列表中，不重复建仓",
                "position": self.positions[stock_code],
            }

        # 检查跟踪数量上限
        active_count = sum(
            1 for p in self.positions.values()
            if p.current_stage not in ("closed",)
        )
        if active_count >= self.MAX_TRACK:
            return {
                "success": False,
                "message": f"❌ 跟踪列表已满（{self.MAX_TRACK}只），请先清理再建新仓",
                "position": None,
            }

        # 检查是否涨停
        if is_limit_up:
            pending = NanshenPosition(
                stock_code=stock_code,
                stock_name=stock_name,
                entry_price=0,
                avg_cost=0,
                total_shares=0,
                current_stage="pending",
                build_count=0,
                last_add_time=datetime.now(),
                highest_price=current_price,
                entry_time=datetime.now(),
                tipper=tipper,
                reason=reason,
            )
            self.positions[stock_code] = pending
            return {
                "success": False,
                "message": f"⚠️ {stock_name} 涨停中，标记为待买入，明日开盘建底仓",
                "position": pending,
            }

        # 建底仓：买入1手（100股）
        position = NanshenPosition(
            stock_code=stock_code,
            stock_name=stock_name,
            entry_price=current_price,
            avg_cost=current_price,
            total_shares=100,
            current_stage="base",
            build_count=0,
            last_add_time=datetime.now(),
            highest_price=current_price,
            entry_time=datetime.now(),
            tipper=tipper,
            reason=reason,
            current_price=current_price,
        )
        self.positions[stock_code] = position

        return {
            "success": True,
            "message": (
                f"✅ 建底仓成功！{stock_name}({stock_code})\n"
                f"   买入1手(100股) @ {current_price}\n"
                f"   成本: {current_price} | 投入: {current_price * 100:.0f}元"
            ),
            "position": position,
        }

    def check_actions(self, stock_code: str, current_price: float) -> Dict:
        """
        检查某只股票的下一步操作
        返回: {"action": str, "message": str, "details": dict}
        """
        if stock_code not in self.positions:
            return {"action": "none", "message": "该股票不在跟踪列表中"}

        pos = self.positions[stock_code]
        pos.current_price = current_price

        # 更新最高价
        if current_price > pos.highest_price:
            pos.highest_price = current_price

        # 计算持有天数
        pos.holding_days = (datetime.now() - pos.entry_time).days

        # 计算盈亏
        if pos.avg_cost > 0:
            pos.pnl_pct = round((current_price - pos.avg_cost) / pos.avg_cost * 100, 2)
        else:
            pos.pnl_pct = 0

        # 待买入状态
        if pos.current_stage == "pending":
            pos.next_action = "明日开盘买入1手底仓"
            return {"action": "wait_buy", "message": "等待买入", "position": pos}

        # 已清仓
        if pos.current_stage == "closed":
            pos.next_action = "已清仓，无需操作"
            return {"action": "closed", "message": "已清仓", "position": pos}

        # === 检查止损 ===
        stop_result = self._check_stop_loss(pos, current_price)
        if stop_result:
            return stop_result

        # === 检查止盈 ===
        tp_result = self._check_take_profit(pos, current_price)
        if tp_result:
            return tp_result

        # === 检查加仓 ===
        add_result = self._check_add_position(pos, current_price)
        if add_result:
            return add_result

        # 无操作，更新下一步建议
        self._update_next_action(pos, current_price)
        return {"action": "hold", "message": "持有观察", "position": pos}

    def _check_stop_loss(self, pos: NanshenPosition, current_price: float) -> Optional[Dict]:
        """检查止损条件"""
        # 1. 主止损：持仓成本跌12%
        if pos.avg_cost > 0 and current_price < pos.avg_cost * (1 - self.STOP_LOSS_PCT / 100):
            loss_pct = round((current_price - pos.avg_cost) / pos.avg_cost * 100, 2)
            self._close_position(pos, current_price, "止损")
            return {
                "action": "stop_loss",
                "message": f"🛑 触发止损！{pos.stock_name} 亏损{loss_pct}%，全部清仓",
                "position": pos,
            }

        # 2. 时间止损：持有30天未盈利
        if pos.holding_days >= self.TIME_STOP_DAYS and pos.pnl_pct <= 0:
            self._close_position(pos, current_price, "时间止损")
            return {
                "action": "time_stop",
                "message": f"⏰ 时间止损！{pos.stock_name} 持有{pos.holding_days}天未盈利，清仓",
                "position": pos,
            }

        # 3. 单票亏损超总资金3%
        loss_amount = pos.total_shares * (pos.avg_cost - current_price)
        max_loss_amount = self.total_capital * self.MAX_LOSS_OF_TOTAL / 100
        if loss_amount > max_loss_amount:
            self._close_position(pos, current_price, "金额止损")
            return {
                "action": "amount_stop",
                "message": (
                    f"🛑 金额止损！{pos.stock_name} 亏损{loss_amount:.0f}元，"
                    f"超过总资金{self.MAX_LOSS_OF_TOTAL}%限制，清仓"
                ),
                "position": pos,
            }

        # 4. 移动止损（涨幅超15%后启动）
        if pos.pnl_pct >= self.TRAILING_ACTIVATE:
            trailing_stop = pos.highest_price * (1 - self.TRAILING_DISTANCE / 100)
            if current_price < trailing_stop:
                self._close_position(pos, current_price, "移动止损")
                return {
                    "action": "trailing_stop",
                    "message": (
                        f"📉 移动止损！{pos.stock_name} 从最高{pos.highest_price}"
                        f"回撤至{current_price}，触发移动止损清仓"
                    ),
                    "position": pos,
                }

        return None

    def _check_take_profit(self, pos: NanshenPosition, current_price: float) -> Optional[Dict]:
        """检查止盈条件"""
        if pos.avg_cost <= 0:
            return None

        pnl_pct = (current_price - pos.avg_cost) / pos.avg_cost * 100

        for i, step in enumerate(self.TAKE_PROFIT_STEPS):
            if i < pos.take_profit_sold:
                continue  # 已执行过该档止盈

            if pnl_pct >= step["trigger_pct"]:
                sell_ratio = step["sell_ratio"]
                sell_shares = int(pos.total_shares * sell_ratio)
                sell_shares = max(100, (sell_shares // 100) * 100)  # 至少卖1手，100整数倍

                if sell_shares >= pos.total_shares:
                    # 清仓
                    self._close_position(pos, current_price, "止盈")
                    return {
                        "action": "take_profit",
                        "message": (
                            f"🎯 止盈清仓！{pos.stock_name} 盈利{pnl_pct:.1f}%，"
                            f"卖出{pos.total_shares}股 @ {current_price}"
                        ),
                        "position": pos,
                    }
                else:
                    # 部分卖出
                    pos.total_shares -= sell_shares
                    pos.take_profit_sold = i + 1
                    if pos.take_profit_sold >= 2:
                        pos.current_stage = f"tp{pos.take_profit_sold}"
                    profit = (current_price - pos.avg_cost) * sell_shares
                    return {
                        "action": "take_profit_partial",
                        "message": (
                            f"🎯 止盈第{i+1}档！{pos.stock_name} 盈利{pnl_pct:.1f}%，"
                            f"卖出{sell_shares}股 @ {current_price}，"
                            f"获利{profit:.0f}元，剩余{pos.total_shares}股"
                        ),
                        "position": pos,
                    }

        return None

    def _check_add_position(self, pos: NanshenPosition, current_price: float) -> Optional[Dict]:
        """检查加仓条件"""
        if pos.build_count >= len(NANSHEN_ADD_STEPS):
            return None  # 已满仓

        if pos.entry_price <= 0:
            return None

        # 检查加仓间隔
        days_since_last = (datetime.now() - pos.last_add_time).days
        if days_since_last < self.MIN_ADD_INTERVAL:
            return None

        # 检查是否触发加仓
        drop_pct = (pos.entry_price - current_price) / pos.entry_price * 100
        step = NANSHEN_ADD_STEPS[pos.build_count]

        if drop_pct >= step["drop_pct"]:
            add_lots = step["lots"]
            add_shares = add_lots * 100

            # 检查是否超过单只上限
            new_total = pos.total_shares + add_shares
            if new_total > self.MAX_PER_STOCK * 100:
                add_shares = self.MAX_PER_STOCK * 100 - pos.total_shares
                if add_shares <= 0:
                    return None

            # 更新持仓
            total_cost = pos.avg_cost * pos.total_shares + current_price * add_shares
            pos.total_shares += add_shares
            pos.avg_cost = round(total_cost / pos.total_shares, 2)
            pos.build_count += 1
            pos.last_add_time = datetime.now()

            # 更新阶段
            stage_map = {1: "add1", 2: "add2", 3: "full"}
            pos.current_stage = stage_map.get(pos.build_count, "full")

            return {
                "action": "add_position",
                "message": (
                    f"➕ 加仓第{pos.build_count}次！{pos.stock_name}\n"
                    f"   买入{add_lots}手({add_shares}股) @ {current_price}\n"
                    f"   新成本: {pos.avg_cost} | 总持仓: {pos.total_shares}股\n"
                    f"   触发条件: {step['desc']}"
                ),
                "position": pos,
            }

        return None

    def _close_position(self, pos: NanshenPosition, price: float, reason: str):
        """清仓"""
        profit = (price - pos.avg_cost) * pos.total_shares if pos.avg_cost > 0 else 0
        pos.current_stage = "closed"
        pos.pnl_pct = round((price - pos.avg_cost) / pos.avg_cost * 100, 2) if pos.avg_cost > 0 else 0
        pos.next_action = f"已清仓({reason})，盈亏: {profit:.0f}元"

    def _update_next_action(self, pos: NanshenPosition, current_price: float):
        """更新下一步操作建议"""
        if pos.avg_cost <= 0:
            pos.next_action = "等待建仓"
            return

        # 距离下次加仓
        if pos.build_count < len(NANSHEN_ADD_STEPS):
            next_step = NANSHEN_ADD_STEPS[pos.build_count]
            target_price = pos.entry_price * (1 - next_step["drop_pct"] / 100)
            distance_pct = (current_price - target_price) / current_price * 100
            pos.next_action = (
                f"距下次加仓还差{distance_pct:.1f}%（跌至{target_price:.2f}加{next_step['lots']}手）"
            )
        else:
            # 已满仓，关注止盈
            pnl = pos.pnl_pct
            if pnl < 10:
                pos.next_action = f"满仓持有，距止盈第1档还差{10 - pnl:.1f}%"
            else:
                pos.next_action = "已满仓，关注止盈信号"

    def get_all_status(self) -> List[NanshenPosition]:
        """获取所有持仓状态"""
        result = []
        for pos in self.positions.values():
            if pos.current_price > 0 and pos.avg_cost > 0:
                pos.pnl_pct = round(
                    (pos.current_price - pos.avg_cost) / pos.avg_cost * 100, 2
                )
            pos.holding_days = (datetime.now() - pos.entry_time).days
            self._update_next_action(pos, pos.current_price)
            result.append(pos)
        return result

    def get_summary(self) -> Dict:
        """获取楠神策略总览"""
        active = [p for p in self.positions.values() if p.current_stage != "closed"]
        closed = [p for p in self.positions.values() if p.current_stage == "closed"]

        total_invested = sum(p.total_shares * p.avg_cost for p in active)
        total_pnl = sum(
            p.total_shares * (p.current_price - p.avg_cost)
            for p in active if p.avg_cost > 0
        )

        return {
            "active_count": len(active),
            "closed_count": len(closed),
            "max_track": self.MAX_TRACK,
            "total_invested": round(total_invested, 2),
            "total_pnl": round(total_pnl, 2),
            "positions": active,
        }


# ============================================================
# 综合机构选股器（入口）
# ============================================================

class InstitutionalSelector:
    """
    机构选股器统一入口
    整合所有机构策略，提供统一接口
    """

    def __init__(self):
        self.value_selector = ValueSelector()
        self.multi_factor_selector = MultiFactorSelector()
        self.fund_flow_selector = FundFlowSelector()
        self.rotation_selector = SectorRotationSelector()
        self.position_manager = PositionManager()
        self.risk_manager = RiskManager()

    def select_by_value(self, stocks: List[Stock]) -> List[TradingSignal]:
        """价值投资选股"""
        return ValueSelector.select(stocks)

    def select_by_multi_factor(self, stocks: List[Stock]) -> List[TradingSignal]:
        """多因子量化选股"""
        return MultiFactorSelector.select(stocks)

    def select_by_fund_flow(self, stocks: List[Stock]) -> List[TradingSignal]:
        """资金流向选股"""
        return FundFlowSelector.select(stocks)

    def select_by_sector_rotation(
        self, stocks: List[Stock], cycle: EconomicCycle = EconomicCycle.RECOVERY,
    ) -> List[TradingSignal]:
        """行业轮动选股"""
        return SectorRotationSelector.select(stocks, cycle)

    def create_position_plan(
        self, stock: Stock, total_pct: float = 30,
    ) -> PositionPlan:
        """创建仓位管理计划"""
        return PositionManager.create_build_plan(stock, total_pct)

    def analyze_portfolio_risk(
        self, positions: List[Dict],
    ) -> RiskMetrics:
        """分析组合风险"""
        return RiskManager.calculate_portfolio_risk(positions)


# ============================================================
# 格式化输出
# ============================================================

def format_cycle_analysis(cycle: EconomicCycle, indicators: Dict[str, float]) -> str:
    """格式化经济周期分析"""
    config = CYCLE_SECTOR_MAPPING[cycle]
    lines = [
        f"{'='*50}",
        f"经济周期分析",
        f"{'='*50}",
        f"当前周期: {cycle.value}",
        f"配置逻辑: {config['逻辑']}",
        f"建议仓位: {config['仓位建议']}%",
        f"\n优先配置行业:",
    ]
    for sector in config["优先行业"]:
        lines.append(f"  - {sector}")

    if indicators:
        lines.append(f"\n宏观指标:")
        for k, v in indicators.items():
            lines.append(f"  {k}: {v}")

    return "\n".join(lines)


# 使用示例
def main():
    """示例运行"""
    # 创建带基本面数据的示例股票
    sample_stocks = [
        Stock(
            "600519", "贵州茅台", 1800, 1.5, 300000, 0.8, 22000, "白酒",
            pe=30, pb=10, roe=32, dividend_yield=1.8,
            revenue_growth=15, net_profit_growth=18, debt_ratio=20,
            main_fund_flow=8000, north_fund_flow=5000, big_order_ratio=15,
        ),
        Stock(
            "000001", "平安银行", 12.5, 2.3, 50000000, 5.2, 2000, "银行",
            pe=5, pb=0.6, roe=12, dividend_yield=5.2,
            revenue_growth=8, net_profit_growth=10, debt_ratio=92,
            main_fund_flow=3000, north_fund_flow=2000, big_order_ratio=12,
        ),
        Stock(
            "002475", "立讯精密", 35.2, 4.8, 8000000, 8.5, 2500, "消费电子",
            pe=25, pb=4.5, roe=18, dividend_yield=0.8,
            revenue_growth=25, net_profit_growth=30, debt_ratio=45,
            main_fund_flow=12000, north_fund_flow=3000, big_order_ratio=22,
        ),
        Stock(
            "300750", "宁德时代", 185, 3.2, 2000000, 6.1, 4500, "锂电池",
            pe=22, pb=5.0, roe=22, dividend_yield=0.5,
            revenue_growth=35, net_profit_growth=40, debt_ratio=55,
            main_fund_flow=15000, north_fund_flow=8000, big_order_ratio=25,
        ),
        Stock(
            "601318", "中国平安", 50.5, 1.8, 15000000, 3.2, 9000, "保险",
            pe=8, pb=1.1, roe=16, dividend_yield=4.5,
            revenue_growth=6, net_profit_growth=12, debt_ratio=85,
            main_fund_flow=6000, north_fund_flow=4000, big_order_ratio=18,
        ),
    ]

    selector = InstitutionalSelector()

    # 价值投资
    print("\n" + "=" * 60)
    print("【价值投资策略】")
    print("=" * 60)
    value_signals = selector.select_by_value(sample_stocks)
    for signal in value_signals:
        print(format_signal(signal))

    # 多因子
    print("\n" + "=" * 60)
    print("【多因子量化策略】")
    print("=" * 60)
    mf_signals = selector.select_by_multi_factor(sample_stocks)
    for signal in mf_signals:
        print(format_signal(signal))

    # 资金流向
    print("\n" + "=" * 60)
    print("【资金流向策略】")
    print("=" * 60)
    ff_signals = selector.select_by_fund_flow(sample_stocks)
    for signal in ff_signals:
        print(format_signal(signal))

    # 行业轮动
    print("\n" + "=" * 60)
    print("【行业轮动策略】")
    print("=" * 60)
    cycle = EconomicCycle.RECOVERY
    rot_signals = selector.select_by_sector_rotation(sample_stocks, cycle)
    for signal in rot_signals:
        print(format_signal(signal))

    # 仓位管理
    print("\n" + "=" * 60)
    print("【仓位管理计划】")
    print("=" * 60)
    plan = selector.create_position_plan(sample_stocks[2], 30)
    print(format_position_plan(plan))

    # 风险分析
    print("\n" + "=" * 60)
    print("【组合风险分析】")
    print("=" * 60)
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
    risk = selector.analyze_portfolio_risk(positions)
    print(format_risk_metrics(risk))


if __name__ == "__main__":
    main()
