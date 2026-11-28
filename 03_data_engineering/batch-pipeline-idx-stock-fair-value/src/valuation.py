import numpy as np
import pandas as pd
from src.config import (
    RISK_FREE_RATE,
    EQUITY_RISK_PREM,
    TERMINAL_GROWTH,
    DCF_YEARS,
    WACC_MIN,
    WACC_MAX,
    WEIGHT_DCF,
    WEIGHT_GRAHAM,
    WEIGHT_EV_EBITDA,
    MOS_MURAH,
    MOS_MAHAL,
    GRAHAM_K_DEFAULT,
    GRAHAM_CONSTANTS,
    EV_EBITDA_TARGETS,
    EV_EBITDA_DEFAULT,
    EV_SALES_TARGETS,
    EV_SALES_DEFAULT,
)


def safe_div(a, b, default=np.nan):
    try:
        if b == 0 or pd.isna(b) or np.isinf(b):
            return default
        r = a / b
        return r if not (pd.isna(r) or np.isinf(r)) else default
    except Exception:
        return default


def get_graham_constants(sector: str, industry: str) -> dict:
    key = (sector, industry)
    if key in GRAHAM_CONSTANTS:
        return GRAHAM_CONSTANTS[key]
    for (s, _), v in GRAHAM_CONSTANTS.items():
        if s == sector:
            return v
    return {"K": GRAHAM_K_DEFAULT, "target_pe": 15.0, "target_pb": 1.5}


def get_valid_methods(sector: str) -> dict:
    if sector == "Financial Services":
        return {"graham": True, "dcf": False, "ev_ebitda": False}
    if sector == "Energy":
        return {"graham": True, "dcf": False, "ev_ebitda": True}
    if sector == "Real Estate":
        return {"graham": True, "dcf": True, "ev_ebitda": False}
    return {"graham": True, "dcf": True, "ev_ebitda": True}


def calc_graham_value(eps: float, bvps: float, sector: str, industry: str):
    constants = get_graham_constants(sector, industry)
    K, target_pb = constants["K"], constants["target_pb"]
    if sector == "Financial Services":
        return (target_pb * bvps, K) if bvps > 0 else (np.nan, K)
    if pd.isna(eps) or pd.isna(bvps) or eps <= 0 or bvps <= 0:
        return np.nan, K
    return np.sqrt(K * eps * bvps), K


def calc_dcf_value(
    fcf_total_series: pd.Series,
    shares: float,
    beta: float,
    debt: float,
    cash: float,
    revenue_total: float = np.nan,
    sector: str = "",
):
    wacc = float(np.clip(RISK_FREE_RATE + beta * EQUITY_RISK_PREM, WACC_MIN, WACC_MAX))

    has_fcf = False
    clean = pd.Series(dtype=float)
    if fcf_total_series is not None and len(fcf_total_series) >= 2:
        clean = fcf_total_series.dropna()
        clean = clean[clean > 0].sort_index()
        if len(clean) >= 2:
            has_fcf = True

    if has_fcf:
        # Gunakan rentang tahun aktual antar titik FCF positif
        year_span = int(clean.index[-1] - clean.index[0])
        n = max(year_span, 1)
        cagr = float(np.clip((clean.iloc[-1] / clean.iloc[0]) ** (1 / n) - 1, -0.20, wacc * 2))
        base = clean.iloc[-1]
        pv = sum(base * (1 + cagr) ** t / (1 + wacc) ** t for t in range(1, DCF_YEARS + 1))
        tv = base * (1 + cagr) ** DCF_YEARS * (1 + TERMINAL_GROWTH) / (wacc - TERMINAL_GROWTH)
        ev = pv + tv / (1 + wacc) ** DCF_YEARS
        val = safe_div(ev - debt + cash, shares)
        return (val if not pd.isna(val) and val > 0 else np.nan), wacc, cagr

    # Fallback: EV/Sales untuk perusahaan growth / FCF negatif
    if pd.isna(revenue_total) or revenue_total <= 0 or pd.isna(shares) or shares <= 0:
        return np.nan, wacc, np.nan
    mult = EV_SALES_TARGETS.get(sector, EV_SALES_DEFAULT)
    net_debt = (debt - cash) if (not pd.isna(debt) and not pd.isna(cash)) else 0.0
    ev_val = mult * revenue_total - net_debt
    val = safe_div(ev_val, shares)
    return (val if not pd.isna(val) and val > 0 else np.nan), wacc, "EV/Sales"


def calc_ev_ebitda_value(ebitda: float, debt: float, cash: float, shares: float, sector: str):
    if pd.isna(ebitda) or ebitda <= 0 or pd.isna(shares) or shares <= 0:
        return np.nan, np.nan
    mult = EV_EBITDA_TARGETS.get(sector, EV_EBITDA_DEFAULT)
    val = safe_div(mult * ebitda - (debt - cash), shares)
    return (val if not pd.isna(val) and val > 0 else np.nan), mult


def calc_weighted_fair_value(g_val: float, d_val: float, ev_val: float) -> float:
    vals = {"graham": g_val, "dcf": d_val, "ev": ev_val}
    weights = {"graham": WEIGHT_GRAHAM, "dcf": WEIGHT_DCF, "ev": WEIGHT_EV_EBITDA}
    valid = {
        k: v for k, v in vals.items()
        if v is not None and not (isinstance(v, float) and np.isnan(v))
    }
    if not valid:
        return np.nan
    total_w = sum(weights[k] for k in valid)
    return sum(v * weights[k] / total_w for k, v in valid.items())


def get_signal(price: float, fair_value: float) -> str:
    if fair_value is None or pd.isna(fair_value) or pd.isna(price) or price <= 0:
        return "N/A"
    up = (fair_value - price) / price
    if up >= MOS_MURAH:
        return "🟢 MURAH"
    if up <= MOS_MAHAL:
        return "🔴 MAHAL"
    return "🟡 WAJAR"


def fmt_cagr(cagr_val):
    if cagr_val is None:
        return np.nan
    if isinstance(cagr_val, str):
        return cagr_val
    if pd.isna(cagr_val):
        return np.nan
    return round(cagr_val * 100, 2)