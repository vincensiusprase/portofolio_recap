"""Valuation models (Graham / Justified PBV, FCFF DCF, EV/EBITDA, EV/Sales) for IDX stocks."""

import numpy as np
import pandas as pd

from src.config import (
    BANK_KE_MIN,
    BANK_TERMINAL_GROWTH,
    COST_OF_DEBT_DEFAULT,
    CYCLICAL_SECTORS,
    DCF_MAX_CAGR,
    DCF_MIN_CAGR,
    DCF_YEARS,
    EQUITY_RISK_PREM,
    EV_EBITDA_DEFAULT,
    EV_EBITDA_TARGETS,
    EV_SALES_DEFAULT,
    EV_SALES_TARGETS,
    GRAHAM_CONSTANTS,
    GRAHAM_K_DEFAULT,
    MOS_MAHAL,
    MOS_MURAH,
    RISK_FREE_RATE,
    TAX_RATE_DEFAULT,
    TERMINAL_GROWTH,
    WACC_MAX,
    WACC_MIN,
    WEIGHT_DCF,
    WEIGHT_EV_EBITDA,
    WEIGHT_GRAHAM,
)


def safe_div(a, b, default=np.nan):
    """Safely divide a by b, returning default on zero, NaN, or Inf."""
    try:
        if b == 0 or pd.isna(b) or np.isinf(b):
            return default
        r = a / b
        return r if not (pd.isna(r) or np.isinf(r)) else default
    except Exception:
        return default


def get_graham_constants(sector: str, industry: str) -> dict:
    """Return sector/industry-calibrated Graham constants."""
    key = (sector, industry)
    if key in GRAHAM_CONSTANTS:
        return GRAHAM_CONSTANTS[key]
    for (s, _), v in GRAHAM_CONSTANTS.items():
        if s == sector:
            return v
    return {"K": GRAHAM_K_DEFAULT, "target_pe": 12.0, "target_pb": 1.5}


def get_valid_methods(sector: str) -> dict[str, bool]:
    """Select applicable valuation methods per sector."""
    if sector == "Financial Services":
        return {"graham": True, "dcf": False, "ev_ebitda": False}
    if sector == "Energy":
        return {"graham": True, "dcf": False, "ev_ebitda": True}
    if sector == "Real Estate":
        return {"graham": True, "dcf": True, "ev_ebitda": False}
    return {"graham": True, "dcf": True, "ev_ebitda": True}


def calc_cost_of_equity(beta: float) -> float:
    """Calculate CAPM Cost of Equity (Ke) clipped to WACC bounds."""
    return float(np.clip(RISK_FREE_RATE + beta * EQUITY_RISK_PREM, WACC_MIN, WACC_MAX))


def calc_wacc(
    beta: float,
    total_debt: float,
    equity_or_mktcap: float,
    interest_expense: float = np.nan,
    tax_rate: float = np.nan,
) -> tuple[float, float]:
    """Calculate after-tax WACC and Cost of Equity (Ke) from capital structure."""
    ke = calc_cost_of_equity(beta)
    eff_tax = (
        float(np.clip(tax_rate, 0.0, 0.30))
        if not pd.isna(tax_rate) and np.isfinite(tax_rate)
        else TAX_RATE_DEFAULT
    )

    if (
        not pd.isna(interest_expense)
        and interest_expense > 0
        and not pd.isna(total_debt)
        and total_debt > 0
    ):
        kd_pre = float(np.clip(interest_expense / total_debt, 0.04, 0.18))
    else:
        kd_pre = COST_OF_DEBT_DEFAULT

    kd_after = kd_pre * (1.0 - eff_tax)

    e_val = (
        float(equity_or_mktcap)
        if not pd.isna(equity_or_mktcap) and np.isfinite(equity_or_mktcap) and equity_or_mktcap > 0
        else 0.0
    )
    d_val = (
        float(total_debt)
        if not pd.isna(total_debt) and np.isfinite(total_debt) and total_debt > 0
        else 0.0
    )
    total_cap = e_val + d_val
    wacc = (ke * (e_val / total_cap) + kd_after * (d_val / total_cap)) if total_cap > 0 else ke

    min_wacc = max(WACC_MIN, TERMINAL_GROWTH + 0.015)
    return float(np.clip(wacc, min_wacc, WACC_MAX)), ke


def calc_normalized_metric(series_up_to_yr: pd.Series, current_val: float, sector: str) -> float:
    """Smooth earnings/EBITDA for cyclical sectors using a 50/50 current and median blend."""
    if sector not in CYCLICAL_SECTORS or series_up_to_yr is None or series_up_to_yr.empty:
        return current_val
    valid = series_up_to_yr.dropna()
    valid = valid[np.isfinite(valid)]
    if len(valid) < 2:
        return current_val
    med = float(valid.median())
    if pd.isna(current_val):
        return med
    return 0.5 * float(current_val) + 0.5 * med


def calc_graham_value(
    eps: float,
    bvps: float,
    sector: str,
    industry: str,
    roe_pct: float = np.nan,
    cost_of_equity: float = np.nan,
    roe_history: pd.Series | None = None,
) -> tuple[float, float, float]:
    """Calculate Graham intrinsic value, or Justified PBV value for Banks.

    Returns (intrinsic_value, graham_k, bank_justified_pbv).
    """
    constants = get_graham_constants(sector, industry)
    K, target_pb = constants["K"], constants["target_pb"]

    if sector == "Financial Services":
        if pd.isna(bvps) or bvps <= 0:
            return np.nan, K, np.nan

        if industry == "Banks" or not pd.isna(roe_pct):
            roe_norm = np.nan
            if roe_history is not None and not roe_history.empty:
                valid_roe = roe_history.dropna()
                valid_roe = valid_roe[(valid_roe > -100) & (valid_roe < 100)]
                if len(valid_roe) >= 2:
                    roe_norm = float(valid_roe.median()) / 100.0
            if pd.isna(roe_norm) and not pd.isna(roe_pct) and -100 < roe_pct < 100:
                roe_norm = float(roe_pct) / 100.0

            if not pd.isna(roe_norm):
                ke = (
                    float(cost_of_equity)
                    if not pd.isna(cost_of_equity) and np.isfinite(cost_of_equity)
                    else (RISK_FREE_RATE + EQUITY_RISK_PREM)
                )
                ke = max(ke, BANK_KE_MIN)
                g = BANK_TERMINAL_GROWTH
                if ke > g + 0.01:
                    if roe_norm > g:
                        justified_pb = (roe_norm - g) / (ke - g)
                    elif roe_norm > 0:
                        justified_pb = roe_norm / ke
                    else:
                        justified_pb = 0.30
                    justified_pb = float(np.clip(justified_pb, 0.30, 4.50))
                    return justified_pb * bvps, K, round(justified_pb, 2)

        return target_pb * bvps, K, np.nan

    if pd.isna(eps) or pd.isna(bvps) or eps <= 0 or bvps <= 0:
        return np.nan, K, np.nan
    return float(np.sqrt(K * eps * bvps)), K, np.nan


def calc_dcf_value(
    fcff_total_series: pd.Series,
    shares: float,
    wacc: float,
    debt: float,
    cash: float,
    minority_interest: float = 0.0,
) -> tuple[float, float, float]:
    """Calculate 5-year FCFF DCF fair value per share with linear growth fade.

    Does not fall back to EV/Sales so DCF_Value remains strictly cash-flow based.
    """
    if pd.isna(shares) or shares <= 0 or pd.isna(wacc) or wacc <= TERMINAL_GROWTH + 0.005:
        return np.nan, wacc, np.nan

    if fcff_total_series is None or len(fcff_total_series) < 2:
        return np.nan, wacc, np.nan

    non_na = fcff_total_series.dropna().sort_index()
    if len(non_na) < 2 or non_na.iloc[-1] <= 0:
        return np.nan, wacc, np.nan

    clean = non_na[non_na > 0]
    if len(clean) < 2:
        return np.nan, wacc, np.nan

    if len(clean) >= 3:
        yoy_rates = []
        vals = clean.values
        yrs = clean.index
        for i in range(1, len(vals)):
            span = max(int(yrs[i] - yrs[i - 1]), 1)
            yoy_rates.append((vals[i] / vals[i - 1]) ** (1.0 / span) - 1.0)
        raw_cagr = float(np.median(yoy_rates))
    else:
        year_span = max(int(clean.index[-1] - clean.index[0]), 1)
        raw_cagr = float((clean.iloc[-1] / clean.iloc[0]) ** (1.0 / year_span) - 1.0)

    cagr = float(np.clip(raw_cagr, DCF_MIN_CAGR, DCF_MAX_CAGR))
    cf = float(clean.iloc[-1])

    pv = 0.0
    for t in range(1, DCF_YEARS + 1):
        fade = (t - 1) / max(DCF_YEARS - 1, 1)
        g_t = cagr * (1.0 - fade) + TERMINAL_GROWTH * fade
        cf *= 1.0 + g_t
        pv += cf / ((1.0 + wacc) ** t)

    tv = cf * (1.0 + TERMINAL_GROWTH) / (wacc - TERMINAL_GROWTH)
    ev = pv + tv / ((1.0 + wacc) ** DCF_YEARS)

    d_val = 0.0 if pd.isna(debt) else float(debt)
    c_val = 0.0 if pd.isna(cash) else float(cash)
    mi_val = 0.0 if pd.isna(minority_interest) else float(minority_interest)

    val = safe_div(ev - d_val - mi_val + c_val, shares)
    return (val if not pd.isna(val) and val > 0 else np.nan), wacc, cagr


def calc_ev_ebitda_value(
    ebitda: float,
    debt: float,
    cash: float,
    shares: float,
    sector: str,
    minority_interest: float = 0.0,
) -> tuple[float, float]:
    """Calculate EV/EBITDA relative fair value per share."""
    if pd.isna(ebitda) or ebitda <= 0 or pd.isna(shares) or shares <= 0:
        return np.nan, np.nan
    mult = EV_EBITDA_TARGETS.get(sector, EV_EBITDA_DEFAULT)
    d_val = 0.0 if pd.isna(debt) else float(debt)
    c_val = 0.0 if pd.isna(cash) else float(cash)
    mi_val = 0.0 if pd.isna(minority_interest) else float(minority_interest)
    val = safe_div(mult * ebitda - d_val - mi_val + c_val, shares)
    return (val if not pd.isna(val) and val > 0 else np.nan), mult


def calc_ev_sales_value(
    revenue_total: float,
    debt: float,
    cash: float,
    shares: float,
    sector: str,
    minority_interest: float = 0.0,
) -> tuple[float, float]:
    """Calculate informational EV/Sales fair value per share (not blended into Fair_Value)."""
    if pd.isna(revenue_total) or revenue_total <= 0 or pd.isna(shares) or shares <= 0:
        return np.nan, np.nan
    mult = EV_SALES_TARGETS.get(sector, EV_SALES_DEFAULT)
    d_val = 0.0 if pd.isna(debt) else float(debt)
    c_val = 0.0 if pd.isna(cash) else float(cash)
    mi_val = 0.0 if pd.isna(minority_interest) else float(minority_interest)
    val = safe_div(mult * revenue_total - d_val - mi_val + c_val, shares)
    return (val if not pd.isna(val) and val > 0 else np.nan), mult


def calc_weighted_fair_value(g_val: float, d_val: float, ev_val: float) -> float:
    """Blend valid valuation methods using normalized weights."""
    vals = {"graham": g_val, "dcf": d_val, "ev": ev_val}
    weights = {"graham": WEIGHT_GRAHAM, "dcf": WEIGHT_DCF, "ev": WEIGHT_EV_EBITDA}
    valid = {
        k: v
        for k, v in vals.items()
        if v is not None and not (isinstance(v, float) and np.isnan(v)) and v > 0
    }
    if not valid:
        return np.nan
    total_w = sum(weights[k] for k in valid)
    return sum(v * weights[k] / total_w for k, v in valid.items())


def get_signal(price: float, fair_value: float) -> str:
    """Classify price vs fair value into MURAH, WAJAR, or MAHAL."""
    if fair_value is None or pd.isna(fair_value) or pd.isna(price) or price <= 0:
        return "N/A"
    up = (fair_value - price) / price
    if up >= MOS_MURAH:
        return "🟢 MURAH"
    if up <= MOS_MAHAL:
        return "🔴 MAHAL"
    return "🟡 WAJAR"


def fmt_cagr(cagr_val):
    if cagr_val is None or isinstance(cagr_val, str) or pd.isna(cagr_val):
        return np.nan
    return round(float(cagr_val) * 100, 2)
