# 🔗 DeFi Portfolio Tracker

> Multi-chain DeFi portfolio tracker with impermanent loss calculation, realised/unrealised PnL analytics, and HMRC-compatible crypto tax reports.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python) ![Chains](https://img.shields.io/badge/Chains-ETH%20%7C%20Polygon%20%7C%20Arbitrum-blueviolet) ![License](https://img.shields.io/badge/license-MIT-green)

---

## Overview

Managing DeFi positions across multiple chains, protocols, and position types (spot, LP, lending, staking) is complex. This tracker unifies all positions into a single Python framework with:

- **Multi-chain support**: Ethereum, Polygon, Arbitrum
- **Protocol coverage**: Uniswap v3, Curve, Aave v3, Lido, wallet holdings
- **Impermanent Loss** calculator (Uniswap v2 model)
- **HMRC Section 104** crypto capital gains tax reporting
- **Realised / Unrealised PnL** across all positions

---

## Features

### Impermanent Loss Calculation

```python
from src.tracker import ImpermanentLossCalculator

il = ImpermanentLossCalculator.calculate(
    entry_price_a=1850,   # ETH entry price
    entry_price_b=1.0,    # USDC entry price
    current_price_a=2340, # ETH current price
    current_price_b=1.0,
)
# {'il_pct': -5.72, 'price_ratio_k': 1.265, 'severity': 'Moderate (5–15%)'}
```

### Portfolio Summary

```python
from src.tracker import build_demo_portfolio

tracker = build_demo_portfolio()
summary = tracker.summary()
print(summary)
# {'total_value_usd': 24_830, 'total_pnl_usd': +4_210, 'total_pnl_pct': +20.4,
#  'by_chain': {'ethereum': 18200, 'polygon': 2160, 'arbitrum': 2824}, ...}
```

### HMRC Tax Report

```python
from src.tax_report import build_demo_tax_report

report = build_demo_tax_report()
print(report.get_summary())
# {'tax_year': '2023/24', 'total_gains_gbp': 1842.10,
#  'taxable_gain_gbp': 0 (within £6k annual exempt), ...}
```

---

## Project Structure

```
defi-portfolio-tracker/
├── src/
│   ├── tracker.py       # PortfolioTracker, Position, ImpermanentLossCalculator
│   └── tax_report.py    # HMRCTaxReport — Section 104 pooling CGT calculator
├── notebooks/
│   └── defi_tracker_walkthrough.ipynb
├── requirements.txt
└── README.md
```

---

## HMRC Tax Methodology

Follows **HMRC Cryptoassets Manual (CRYPTO10000–CRYPTO45700)**:

| Rule | Implementation |
|---|---|
| **Section 104 pooling** | Average cost basis across all acquisitions per token |
| **Same-day rule** | Disposals matched with same-day acquisitions first |
| **Annual exempt amount** | £6,000 (2023/24) deducted before CGT |
| **Allowable costs** | Gas fees included in cost basis |

> ⚠️ This tool is for educational purposes. Always consult a qualified tax adviser for actual HMRC submissions.

---

## Impermanent Loss Formula

For a 50/50 Uniswap v2 LP pool with price ratio `k = (Pa_current/Pa_entry) / (Pb_current/Pb_entry)`:

```
IL = 2√k / (1 + k) − 1
```

| Price Change of Token A | Approximate IL |
|---|---|
| +25% | -0.6% |
| +50% | -2.0% |
| +100% (2×) | -5.7% |
| +200% (3×) | -13.4% |
| +400% (5×) | -25.5% |

---

## Requirements

```
pandas>=2.0
numpy>=1.24
web3>=6.0           # optional: for live on-chain data
requests>=2.31
matplotlib>=3.7
jupyter>=1.0
```

---

*Built as part of MSc FinTech portfolio — [github.com/yourusername](https://github.com/yourusername)*
