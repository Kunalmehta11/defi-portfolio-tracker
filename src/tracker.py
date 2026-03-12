"""
DeFi Portfolio Tracker — Core Engine
======================================
Tracks multi-chain DeFi positions, calculates impermanent loss,
realised/unrealised PnL, and generates HMRC-compatible tax reports.
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class Token:
    symbol: str
    address: str
    chain: str           # "ethereum" | "polygon" | "arbitrum"
    decimals: int = 18


@dataclass
class Position:
    """Represents a DeFi position — wallet holding, LP, or staking."""
    position_id: str
    protocol: str        # "wallet" | "aave" | "uniswap_v3" | "curve" | "lido"
    chain: str
    tokens: list[str]
    amounts: list[float]
    entry_prices: list[float]
    entry_date: datetime
    position_type: str   # "spot" | "lp" | "lending" | "staking"
    metadata: dict = field(default_factory=dict)


@dataclass
class PriceSnapshot:
    timestamp: datetime
    prices: dict[str, float]   # symbol → USD price


class ImpermanentLossCalculator:
    """
    Uniswap v2-style IL calculation.
    IL = 2√k/(1+k) − 1  where k = current_price / entry_price ratio
    """

    @staticmethod
    def calculate(entry_price_a: float, entry_price_b: float,
                  current_price_a: float, current_price_b: float) -> dict:
        if entry_price_a == 0 or entry_price_b == 0:
            return {"il_pct": 0, "il_description": "N/A — zero entry price"}

        # Price ratio relative to entry
        k = (current_price_a / entry_price_a) / (current_price_b / entry_price_b)

        # Hodl value (if you just held the tokens)
        # LP value relative to hodl
        lp_relative = 2 * np.sqrt(k) / (1 + k)
        il_pct = (lp_relative - 1) * 100  # negative = loss vs hodl

        severity = (
            "Minimal (<1%)"   if abs(il_pct) < 1 else
            "Low (1–5%)"      if abs(il_pct) < 5 else
            "Moderate (5–15%)" if abs(il_pct) < 15 else
            "Severe (>15%)"
        )

        return {
            "il_pct":        round(il_pct, 4),
            "price_ratio_k": round(k, 4),
            "lp_vs_hodl":    round(lp_relative, 6),
            "severity":      severity,
        }


class PortfolioTracker:
    def __init__(self, wallet_address: str = "0xYourWallet"):
        self.wallet_address = wallet_address
        self.positions: list[Position] = []
        self.price_history: list[PriceSnapshot] = []
        self.transactions: list[dict] = []

    def add_position(self, position: Position):
        self.positions.append(position)

    def add_price_snapshot(self, snapshot: PriceSnapshot):
        self.price_history.append(snapshot)

    def add_transaction(self, txn: dict):
        """Record a buy/sell/swap/LP-add/LP-remove transaction."""
        self.transactions.append(txn)

    def get_current_prices(self) -> dict[str, float]:
        if not self.price_history:
            return {}
        return max(self.price_history, key=lambda s: s.timestamp).prices

    def get_portfolio_value(self, current_prices: Optional[dict] = None) -> pd.DataFrame:
        prices = current_prices or self.get_current_prices()
        rows = []
        for pos in self.positions:
            for token, amount, entry_price in zip(pos.tokens, pos.amounts, pos.entry_prices):
                current_price = prices.get(token, entry_price)
                value_now   = amount * current_price
                value_entry = amount * entry_price
                pnl_usd  = value_now - value_entry
                pnl_pct  = (pnl_usd / value_entry * 100) if value_entry else 0
                rows.append({
                    "position_id":   pos.position_id,
                    "protocol":      pos.protocol,
                    "chain":         pos.chain,
                    "token":         token,
                    "amount":        round(amount, 6),
                    "entry_price":   entry_price,
                    "current_price": current_price,
                    "value_usd":     round(value_now, 2),
                    "pnl_usd":       round(pnl_usd, 2),
                    "pnl_pct":       round(pnl_pct, 2),
                    "position_type": pos.position_type,
                })
        return pd.DataFrame(rows)

    def get_lp_positions_with_il(self, current_prices: Optional[dict] = None) -> pd.DataFrame:
        prices = current_prices or self.get_current_prices()
        lp_rows = []
        for pos in self.positions:
            if pos.position_type != "lp" or len(pos.tokens) < 2:
                continue
            ta, tb = pos.tokens[0], pos.tokens[1]
            il = ImpermanentLossCalculator.calculate(
                entry_price_a=pos.entry_prices[0],
                entry_price_b=pos.entry_prices[1],
                current_price_a=prices.get(ta, pos.entry_prices[0]),
                current_price_b=prices.get(tb, pos.entry_prices[1]),
            )
            lp_rows.append({
                "position_id": pos.position_id,
                "protocol":    pos.protocol,
                "pair":        f"{ta}/{tb}",
                "chain":       pos.chain,
                **il,
            })
        return pd.DataFrame(lp_rows)

    def summary(self, current_prices: Optional[dict] = None) -> dict:
        pf = self.get_portfolio_value(current_prices)
        if pf.empty:
            return {}
        return {
            "total_value_usd":    round(pf["value_usd"].sum(), 2),
            "total_pnl_usd":      round(pf["pnl_usd"].sum(), 2),
            "total_pnl_pct":      round(pf["pnl_usd"].sum() / (pf["value_usd"] - pf["pnl_usd"]).sum() * 100, 2),
            "n_positions":        len(self.positions),
            "chains":             pf["chain"].unique().tolist(),
            "top_position":       pf.sort_values("value_usd", ascending=False).iloc[0]["token"],
            "by_chain":           pf.groupby("chain")["value_usd"].sum().round(2).to_dict(),
            "by_protocol":        pf.groupby("protocol")["value_usd"].sum().round(2).to_dict(),
        }


def build_demo_portfolio() -> PortfolioTracker:
    """Creates a realistic demo portfolio for notebook demonstration."""
    tracker = PortfolioTracker("0xDemoWallet123")

    entry_date = datetime(2023, 6, 1)

    positions = [
        Position("pos_001", "wallet",     "ethereum", ["ETH"],          [2.5],           [1_850],         entry_date, "spot"),
        Position("pos_002", "wallet",     "ethereum", ["USDC"],         [5_000],         [1.0],           entry_date, "spot"),
        Position("pos_003", "aave_v3",    "polygon",  ["WMATIC"],       [3_000],         [0.85],          entry_date, "lending",  {"apy": 0.042}),
        Position("pos_004", "uniswap_v3", "ethereum", ["ETH", "USDC"],  [0.8,  1_600],   [1_850, 1.0],    entry_date, "lp",       {"fee_tier": "0.05%"}),
        Position("pos_005", "curve",      "ethereum", ["stETH","ETH"],  [1.2,  1.2],     [1_820, 1_850],  entry_date, "lp",       {"pool": "stETH/ETH"}),
        Position("pos_006", "lido",       "ethereum", ["stETH"],        [0.5],           [1_820],         entry_date, "staking",  {"apy": 0.039}),
        Position("pos_007", "wallet",     "arbitrum", ["ARB"],          [2_000],         [1.25],          entry_date, "spot"),
    ]

    for p in positions:
        tracker.add_position(p)

    # Simulate price evolution — snapshot at entry and "now"
    entry_prices = {"ETH": 1_850, "USDC": 1.0, "WMATIC": 0.85, "stETH": 1_820,
                    "ARB": 1.25, "WBTC": 28_500, "AAVE": 65}

    current_prices = {"ETH": 2_340, "USDC": 1.0, "WMATIC": 0.72, "stETH": 2_310,
                      "ARB": 1.68, "WBTC": 42_000, "AAVE": 94}

    tracker.add_price_snapshot(PriceSnapshot(entry_date, entry_prices))
    tracker.add_price_snapshot(PriceSnapshot(datetime(2023, 12, 1), current_prices))

    # Sample transactions for PnL / tax tracking
    txns = [
        {"date": "2023-06-01", "type": "buy",     "token": "ETH",   "amount": 2.5,   "price_usd": 1850, "fee_usd": 4.20},
        {"date": "2023-06-01", "type": "buy",     "token": "ARB",   "amount": 2000,  "price_usd": 1.25, "fee_usd": 1.10},
        {"date": "2023-07-15", "type": "lp_add",  "token": "ETH",   "amount": 0.8,   "price_usd": 1920, "fee_usd": 12.50},
        {"date": "2023-09-01", "type": "sell",    "token": "ARB",   "amount": 500,   "price_usd": 1.55, "fee_usd": 0.80},
        {"date": "2023-10-01", "type": "stake",   "token": "stETH", "amount": 0.5,   "price_usd": 1870, "fee_usd": 8.00},
    ]
    for t in txns:
        tracker.add_transaction(t)

    return tracker
