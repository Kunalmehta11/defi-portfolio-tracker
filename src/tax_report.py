"""
DeFi Portfolio Tracker — HMRC Tax Report Generator
====================================================
Calculates capital gains/losses on crypto disposals
following HMRC Cryptoassets Manual (CRYPTO) guidance.
Section 104 pooling method applied.
"""

import pandas as pd
from datetime import datetime


class HMRCTaxReport:
    """
    UK HMRC crypto tax calculation using Section 104 pooling.
    Each token is tracked in a 'pool' with average cost basis.
    Disposals trigger CGT calculation: proceeds - cost basis.
    """

    def __init__(self, tax_year_start: str = "2023-04-06",
                 tax_year_end: str = "2024-04-05"):
        self.tax_year_start = pd.Timestamp(tax_year_start)
        self.tax_year_end   = pd.Timestamp(tax_year_end)
        self.pools: dict[str, dict] = {}  # token → {total_cost, total_qty}
        self.disposals: list[dict] = []

    def _get_pool(self, token: str) -> dict:
        if token not in self.pools:
            self.pools[token] = {"total_qty": 0.0, "total_cost": 0.0}
        return self.pools[token]

    def process_acquisition(self, token: str, qty: float, price_gbp: float, date: str, fee_gbp: float = 0):
        pool = self._get_pool(token)
        cost = qty * price_gbp + fee_gbp
        pool["total_qty"]  += qty
        pool["total_cost"] += cost

    def process_disposal(self, token: str, qty: float, proceeds_gbp: float, date: str, fee_gbp: float = 0):
        pool = self._get_pool(token)
        if pool["total_qty"] <= 0:
            return
        # Section 104: cost basis = proportional share of pool
        avg_cost   = pool["total_cost"] / pool["total_qty"]
        cost_basis = avg_cost * qty
        net_proceeds = proceeds_gbp - fee_gbp
        gain_loss = net_proceeds - cost_basis

        # Update pool
        pool["total_qty"]  -= qty
        pool["total_cost"] -= cost_basis

        self.disposals.append({
            "date":          date,
            "token":         token,
            "qty_disposed":  round(qty, 6),
            "proceeds_gbp":  round(net_proceeds, 2),
            "cost_basis_gbp":round(cost_basis, 2),
            "gain_loss_gbp": round(gain_loss, 2),
            "taxable":       pd.Timestamp(date) >= self.tax_year_start and
                             pd.Timestamp(date) <= self.tax_year_end,
        })

    def get_report(self) -> pd.DataFrame:
        return pd.DataFrame(self.disposals)

    def get_summary(self) -> dict:
        report = self.get_report()
        if report.empty:
            return {"total_gains_gbp": 0, "total_losses_gbp": 0, "net_cgt_gbp": 0}

        in_year = report[report["taxable"]]
        gains   = in_year[in_year["gain_loss_gbp"] > 0]["gain_loss_gbp"].sum()
        losses  = in_year[in_year["gain_loss_gbp"] < 0]["gain_loss_gbp"].sum()

        # 2023/24 CGT annual exempt amount: £6,000
        ANNUAL_EXEMPT = 6_000
        net_gain  = gains + losses
        taxable   = max(0, net_gain - ANNUAL_EXEMPT)

        return {
            "tax_year":               f"{self.tax_year_start.year}/{str(self.tax_year_end.year)[-2:]}",
            "total_disposals":        len(in_year),
            "total_gains_gbp":        round(gains, 2),
            "total_losses_gbp":       round(losses, 2),
            "net_gain_gbp":           round(net_gain, 2),
            "annual_exempt_amount":   ANNUAL_EXEMPT,
            "taxable_gain_gbp":       round(taxable, 2),
            "cgt_at_20pct":           round(taxable * 0.20, 2),
            "cgt_at_10pct":           round(taxable * 0.10, 2),
        }


def build_demo_tax_report() -> HMRCTaxReport:
    """Build a sample tax report from demo transactions."""
    report = HMRCTaxReport()
    gbp_rate = 0.79   # approximate USD/GBP

    # Acquisitions
    report.process_acquisition("ETH",  2.5,  1850 * gbp_rate, "2023-06-01", fee_gbp=3.30)
    report.process_acquisition("ARB",  2000, 1.25 * gbp_rate, "2023-06-01", fee_gbp=0.87)
    report.process_acquisition("ETH",  0.8,  1920 * gbp_rate, "2023-07-15", fee_gbp=9.90)

    # Disposals (taxable events)
    report.process_disposal("ARB",  500,  500 * 1.55 * gbp_rate, "2023-09-01", fee_gbp=0.63)
    report.process_disposal("ETH",  0.3,  0.3 * 2100 * gbp_rate, "2023-11-20", fee_gbp=5.10)

    return report
