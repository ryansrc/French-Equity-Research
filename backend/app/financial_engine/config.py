"""Engine configuration: concept aliases, sector groups, scoring bands, weights.

All numbers below are calibration parameters. They are documented so they can
be tuned or challenged without touching the formula code.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# XBRL concept aliases
# ---------------------------------------------------------------------------
# Each list is tried in order; the first concept with a non-null fact wins.
# Concept names follow common ESEF/XBRL taxonomy naming; adapt to the actual
# taxonomy used by collectors without changing formula code.

REVENUE = [
    "RevenueFromContractsWithCustomerExcludingAssessedTax",
    "RevenueFromContractsWithCustomer",
    "Revenues",
    "Revenue",
    "SalesRevenueNet",
    "SalesRevenueGoodsNet",
]

COST_OF_REVENUE = [
    "CostOfRevenue",
    "CostOfGoodsSold",
    "CostOfSales",
]

OPERATING_INCOME = [
    "OperatingIncomeLoss",
    "OperatingProfit",
    "EarningsBeforeInterestAndTaxes",
]

DEPRECIATION = [
    "DepreciationDepletionAndAmortization",
    "DepreciationAndAmortization",
]

EBITDA_DIRECT = [
    "EarningsBeforeInterestTaxesDepreciationAndAmortization",
    "EBITDA",
]

NET_INCOME = [
    "NetIncomeLoss",
    "NetIncome",
    "ProfitLoss",
    "ProfitOrLossForThePeriod",
]

EPS_BASIC = ["EarningsPerShareBasic", "EarningsPerShare"]
EPS_DILUTED = ["EarningsPerShareDiluted", "EarningsPerShareDilutedAdjustable"]

SHARES_WEIGHTED_BASIC = [
    "WeightedAverageNumberOfSharesOutstandingBasic",
    "WeightedAverageNumberOfShares",
]
SHARES_WEIGHTED_DILUTED = [
    "WeightedAverageNumberOfSharesOutstandingDiluted",
]
SHARES_OUTSTANDING = ["CommonStockSharesOutstanding", "IssuedSharesOutstanding"]

TOTAL_ASSETS = ["Assets", "TotalAssets"]
TOTAL_EQUITY = ["StockholdersEquity", "TotalEquity", "Equity"]
RETAINED_EARNINGS = ["RetainedEarnings", "RetainedEarningsAccumulated"]
TOTAL_LIABILITIES = ["Liabilities", "TotalLiabilities"]
CURRENT_ASSETS = ["CurrentAssets"]
CURRENT_LIABILITIES = ["CurrentLiabilities"]
INVENTORY = ["Inventory", "InventoryNet"]
RECEIVABLES = ["AccountsReceivableNetCurrent", "TradeReceivablesCurrent", "Receivables"]
CASH = [
    "CashAndCashEquivalents",
    "CashAndCashEquivalentsAtEndOfPeriod",
]
LONG_TERM_DEBT = ["LongTermDebtNoncurrent", "LongTermBorrowingsNoncurrent"]
SHORT_TERM_DEBT = [
    "ShortTermBorrowings",
    "CurrentDebt",
    "LoansAndBorrowingsCurrent",
]
TOTAL_DEBT_DIRECT = ["DebtCurrentAndNoncurrent", "TotalDebt", "InterestBearingDebt"]

OCF = [
    "NetCashProvidedByUsedInOperatingActivities",
    "OperatingCashFlow",
    "CashFlowsFromOperatingActivities",
]
CAPEX = [
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "CapitalExpenditures",
    "PurchaseOfPropertyPlantAndEquipment",
    "PaymentsForAcquisitionOfPropertyPlantAndEquipment",
]
DIVIDENDS_PAID = ["PaymentsOfDividends", "DividendsPaid", "DividendsPaidToShareholders"]
DIVIDENDS_PER_SHARE = ["DividendsDeclaredPerShare", "DividendsPerShare"]
FFO = ["FundsFromOperations", "FFO"]
INTEREST_EXPENSE = ["InterestExpense", "InterestExpensePaid"]
INTEREST_INCOME = ["InterestIncome"]

# ---------------------------------------------------------------------------
# Sector groups
# ---------------------------------------------------------------------------

INDUSTRIAL = "industrial"
FINANCIAL = "financial"   # banks / insurers
REIT = "reit"

FINANCIAL_SECTORS = {"banks", "insurance", "financial_services", "credit_institutions"}
REIT_SECTORS = {"reit", "real_estate_investment_trust", "societe_fonciere"}


def sector_group(sector: Optional[str]) -> str:
    """Map a company.sector string to one of industrial | financial | reit."""
    if sector is None:
        return INDUSTRIAL
    key = sector.strip().lower()
    if key in FINANCIAL_SECTORS:
        return FINANCIAL
    if key in REIT_SECTORS:
        return REIT
    return INDUSTRIAL


# ---------------------------------------------------------------------------
# Scoring bands
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Band:
    """Linear sub-score band (0..100).

    lo -> 0 points, hi -> 100 points. Values outside are clamped.
    higher_better=False inverts the scale (lower multiple = better).
    """

    lo: float
    hi: float
    higher_better: bool


def band_score(value: Optional[float], band: Band) -> Optional[float]:
    """Map a value onto a 0..100 sub-score using its Band. NULL -> NULL.

    Band.lo is the 0-point value, Band.hi is the 100-point value (so for
    "lower is better" metrics, lo is the worst/highest multiple and hi is the
    best/lowest one). Values outside are clamped.
    """
    if value is None:
        return None
    lo, hi = band.lo, band.hi
    if hi == lo:
        return 100.0 if value >= hi else 0.0
    x = (value - lo) / (hi - lo)
    return max(0.0, min(100.0, x * 100.0))


# Default bands (industrial). Sector groups inherit unless overridden below.
DEFAULT_BANDS = {
    # Profitability / quality metrics (higher better), stored in percent.
    "roe": Band(0.0, 15.0, True),
    "roic": Band(0.0, 20.0, True),
    "roa": Band(0.0, 8.0, True),
    "net_margin": Band(0.0, 15.0, True),
    "ebitda_margin": Band(0.0, 25.0, True),
    "fcf_conversion": Band(0.5, 1.25, True),  # ratio: FCF / net income
    # Health metrics (mostly ratios)
    "current_ratio": Band(1.0, 3.0, True),
    "quick_ratio": Band(0.5, 1.5, True),
    "interest_coverage": Band(1.5, 8.0, True),
    # net_debt_ebitda: lower is better; net cash (negative) is best
    "net_debt_ebitda": Band(3.0, -1.0, False),
    "altman_z": Band(1.8, 3.0, True),
    # Valuation multiples: lower is better (ratios)
    "pe": Band(35.0, 8.0, False),
    "pb": Band(5.0, 1.0, False),
    "ev_ebitda": Band(20.0, 6.0, False),
    "ev_sales": Band(4.0, 1.0, False),
    # Yields: stored in percent, higher is better
    "fcf_yield": Band(0.0, 10.0, True),
    "dividend_yield": Band(0.0, 7.0, True),
}

# Sector group overrides (only entries that differ from defaults).
BAND_OVERRIDES = {
    FINANCIAL: {
        # Banks/insurers: roa replaces roic; margins calibrated lower.
        "roa": Band(0.0, 3.0, True),
        "roe": Band(0.0, 12.0, True),
        "net_margin": Band(0.0, 20.0, True),
        "ebitda_margin": Band(0.0, 30.0, True),
    },
    REIT: {
        "ffo_yield": Band(0.0, 6.0, True),
    },
}


def band_for(sector_group_name: str, metric_name: str) -> Optional[Band]:
    """Band for a metric within a sector group (defaults fallback)."""
    overrides = BAND_OVERRIDES.get(sector_group_name, {})
    if metric_name in overrides:
        return overrides[metric_name]
    return DEFAULT_BANDS.get(metric_name)


# ---------------------------------------------------------------------------
# Score weights (must sum to 100 per score type / sector group)
# ---------------------------------------------------------------------------

QUALITY_WEIGHTS = {
    INDUSTRIAL: {"roic": 30, "roe": 20, "net_margin": 15, "ebitda_margin": 15, "fcf_conversion": 20},
    FINANCIAL: {"roe": 40, "roa": 30, "net_margin": 30},
    REIT: {"roic": 30, "roe": 20, "net_margin": 15, "ebitda_margin": 15, "fcf_conversion": 20},
}

HEALTH_WEIGHTS = {
    INDUSTRIAL: {
        "current_ratio": 25,
        "quick_ratio": 15,
        "interest_coverage": 20,
        "net_debt_ebitda": 25,
        "altman_z": 15,
    },
    # Banks/insurers: balance-sheet leverage (net debt, interest coverage) is
    # not meaningful — weight moves to liquidity and the Z-score.
    FINANCIAL: {"current_ratio": 40, "quick_ratio": 30, "altman_z": 30},
    REIT: {
        "current_ratio": 25,
        "quick_ratio": 15,
        "interest_coverage": 20,
        "net_debt_ebitda": 25,
        "altman_z": 15,
    },
}

VALUATION_WEIGHTS = {
    INDUSTRIAL: {"pe": 25, "pb": 20, "ev_ebitda": 25, "ev_sales": 15, "fcf_yield": 15},
    # Banks/insurers: EV multiples are not meaningful; P/B is the primary
    # bank valuation multiple, dividend yield secondary.
    FINANCIAL: {"pe": 35, "pb": 45, "dividend_yield": 20},
    REIT: {"pe": 25, "pb": 20, "ev_ebitda": 25, "ev_sales": 15, "fcf_yield": 15},
}


def weights_for(score_type: str, sector_group_name: str) -> dict[str, int]:
    table = {"quality": QUALITY_WEIGHTS, "health": HEALTH_WEIGHTS, "valuation": VALUATION_WEIGHTS}[score_type]
    return table.get(sector_group_name, table[INDUSTRIAL])


# ---------------------------------------------------------------------------
# Engine configuration
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EngineConfig:
    projection_years: int = 5
    # DCF scenario adjustments applied to base growth / operating margin.
    dcf_bear_adjustment: tuple[float, float] = (-0.05, -0.05)   # (growth, margin)
    dcf_base_adjustment: tuple[float, float] = (0.0, 0.0)
    dcf_bull_adjustment: tuple[float, float] = (0.05, 0.05)
    # Minimum trading days required for volatility / drawdown statistics.
    min_returns_for_volatility: int = 30
    trading_days_per_year: int = 252
