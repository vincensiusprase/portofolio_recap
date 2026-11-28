"""Data fetcher and financial metrics calculator for IDX stocks via yfinance."""

import time
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf

from src.config import (
    BENCHMARK_TICKER,
    BETA_MAX,
    BETA_MIN,
    FX_USD_IDR_TICKER,
    LIQUIDITY_MIN_ADV_IDR,
    MIN_PRICE_IDR,
    TAX_RATE_DEFAULT,
    get_stock_type,
    get_ticker_sector_map,
    normalize_industry,
    normalize_sector,
)
from src.scoring import calc_fundamental_score, score_label
from src.valuation import (
    calc_dcf_value,
    calc_ev_ebitda_value,
    calc_ev_sales_value,
    calc_graham_value,
    calc_normalized_metric,
    calc_wacc,
    calc_weighted_fair_value,
    fmt_cagr,
    get_signal,
    get_valid_methods,
    safe_div,
)


OCF_KEYS = [
    "Total Cash From Operating Activities",
    "Operating Cash Flow",
    "Cash Flow From Continuing Operating Activities",
    "Cash Flowsfromusedin Operating Activities Direct",
]
DA_CF_KEYS = [
    "Depreciation & Amortization",
    "DepreciationAndAmortization",
    "Reconciled Depreciation",
]
DA_IS_KEYS = [
    "Reconciled Depreciation",
    "Depreciation And Amortization In Income Statement",
    "Depreciation & Amortization",
]
EBITDA_KEYS = ["Normalized EBITDA", "EBITDA"]


def _num(val, default=np.nan) -> float:
    """Convert scalar to float safely, returning default when None/NaN/Inf."""
    if val is None:
        return default
    try:
        f = float(val)
        return f if np.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def get_item_safe(df: pd.DataFrame, keywords: list[str]) -> pd.Series:
    """Return first matching row from a yfinance statement DataFrame, or NaN series."""
    if df is None or df.empty:
        return pd.Series(dtype=float)
    for k in keywords:
        if k in df.index:
            return df.loc[k]
    return pd.Series([np.nan] * len(df.columns), index=df.columns)


def get_item_ttm(series_data: pd.Series, item_type: str = "flow") -> float:
    """Compute TTM (sum of 4 latest quarters) for flow items, or latest snapshot."""
    try:
        if isinstance(series_data, (int, float, np.number)):
            return _num(series_data)
        if len(series_data) == 0 or series_data.isna().all():
            return np.nan
        if item_type == "flow":
            if series_data.iloc[:4].notna().sum() < 4:
                return np.nan
            return float(series_data.iloc[:4].sum())
        return _num(series_data.iloc[0])
    except Exception:
        return np.nan


def get_price_at_date(hist_df: pd.DataFrame, target_date, col: str = "Close") -> float:
    """Look up split-adjusted unadjusted-dividend Close price on or before target_date."""
    try:
        if hist_df is None or hist_df.empty or col not in hist_df.columns:
            return np.nan
        target_ts = pd.Timestamp(target_date).tz_localize(None)
        idx = hist_df.index.get_indexer([target_ts], method="pad")[0]
        return np.nan if idx == -1 else _num(hist_df.iloc[idx][col])
    except Exception:
        return np.nan


def calc_adv_idr(hist_df: pd.DataFrame, end_date, window_days: int = 60) -> float:
    """Calculate average daily trading value (Close * Volume) in IDR."""
    try:
        if hist_df is None or hist_df.empty or "Volume" not in hist_df.columns:
            return np.nan
        end_ts = pd.Timestamp(end_date).tz_localize(None)
        sub = hist_df[hist_df.index <= end_ts].tail(window_days)
        if sub.empty:
            return np.nan
        turnover = (sub["Close"] * sub["Volume"]).dropna()
        return float(turnover.mean()) if not turnover.empty else np.nan
    except Exception:
        return np.nan


def calc_annualized_volatility(hist_df: pd.DataFrame, end_date) -> float:
    """Calculate 1-year annualized return volatility (%) up to end_date."""
    try:
        end_ts = pd.Timestamp(end_date).tz_localize(None)
        price_col = "Adj Close" if "Adj Close" in hist_df.columns else "Close"
        window = hist_df[
            (hist_df.index <= end_ts)
            & (hist_df.index >= end_ts - pd.Timedelta(days=365))
        ][price_col]
        if len(window) <= 50:
            return np.nan
        return float(window.pct_change().std() * np.sqrt(252) * 100)
    except Exception:
        return np.nan


def resolve_current_shares(
    info: dict,
    bs_q: pd.DataFrame | None,
    bs_ann: pd.DataFrame | None,
    price_now: float,
) -> float:
    """Resolve reliable current share count, avoiding corrupted Yahoo sharesOutstanding."""
    def _latest_bs_shares(df: pd.DataFrame | None) -> float:
        if df is None or df.empty:
            return np.nan
        for key in ["Ordinary Shares Number", "Share Issued"]:
            if key in df.index:
                s = df.loc[key].dropna()
                if not s.empty:
                    v = _num(s.iloc[0])
                    if not pd.isna(v) and v > 0:
                        return v
        return np.nan

    bs_q_sh = _latest_bs_shares(bs_q)
    bs_ann_sh = _latest_bs_shares(bs_ann)
    imp_sh = _num(info.get("impliedSharesOutstanding"))
    sh_out = _num(info.get("sharesOutstanding"))
    mcap = _num(info.get("marketCap"))
    mcap_sh = (
        (mcap / price_now)
        if (not pd.isna(mcap) and mcap > 0 and not pd.isna(price_now) and price_now > 0)
        else np.nan
    )

    if not pd.isna(mcap_sh) and mcap_sh > 0:
        for cand in [bs_q_sh, imp_sh, bs_ann_sh]:
            if not pd.isna(cand) and cand > 0 and 0.4 * mcap_sh <= cand <= 2.5 * mcap_sh:
                return cand
        return mcap_sh

    for cand in [imp_sh, bs_q_sh, bs_ann_sh, sh_out]:
        if not pd.isna(cand) and cand > 0:
            return cand
    return np.nan


def adjust_historical_shares(
    shares_series: pd.Series, splits: pd.Series, fallback_shares: float
) -> pd.Series:
    """Adjust historical share counts for subsequent stock splits without double-adjusting."""
    adjusted = {}
    if splits is not None and not splits.empty:
        splits_naive = splits.copy()
        if splits_naive.index.tz is not None:
            splits_naive.index = splits_naive.index.tz_localize(None)
    else:
        splits_naive = pd.Series(dtype=float)

    for col_date in shares_series.index:
        raw_sh = _num(shares_series.get(col_date, np.nan))
        if pd.isna(raw_sh) or raw_sh <= 0:
            adjusted[col_date] = fallback_shares
            continue

        if not splits_naive.empty:
            dt_naive = pd.Timestamp(col_date).tz_localize(None)
            future_splits = splits_naive[splits_naive.index > dt_naive]
            split_factor = float(future_splits.prod()) if not future_splits.empty else 1.0
            cand_split = raw_sh * split_factor
            # Balance sheet Yahoo umumnya sudah split-adjusted; hindari pengalian ganda
            if (
                split_factor != 1.0
                and not pd.isna(fallback_shares)
                and fallback_shares > 0
                and abs(np.log(raw_sh / fallback_shares)) <= abs(np.log(cand_split / fallback_shares))
            ):
                adjusted[col_date] = raw_sh
            else:
                adjusted[col_date] = cand_split
        else:
            adjusted[col_date] = raw_sh

    return pd.Series(adjusted)


def _fetch_fx_history(fx_ticker: str) -> pd.Series:
    """Download 15y daily close FX series (e.g., USDIDR=X) for currency conversion."""
    try:
        fx_hist = yf.Ticker(fx_ticker).history(period="15y", auto_adjust=False)
        if fx_hist is None or fx_hist.empty:
            return pd.Series(dtype=float)
        if fx_hist.index.tz is not None:
            fx_hist.index = fx_hist.index.tz_localize(None)
        return fx_hist["Close"].dropna().sort_index()
    except Exception:
        return pd.Series(dtype=float)


def get_fx_rate(
    fin_currency: str,
    target_date,
    fx_cache: dict[str, pd.Series],
) -> float:
    """Return FX multiplier to convert fin_currency into IDR at target_date."""
    curr = (fin_currency or "IDR").strip().upper()
    if curr in {"IDR", "IDRX", ""}:
        return 1.0

    fx_ticker = f"{curr}IDR=X" if curr != "USD" else FX_USD_IDR_TICKER
    if fx_ticker not in fx_cache:
        fx_cache[fx_ticker] = _fetch_fx_history(fx_ticker)

    series = fx_cache[fx_ticker]
    if series.empty:
        return 16000.0 if curr == "USD" else np.nan

    target_ts = pd.Timestamp(target_date).tz_localize(None)
    idx = series.index.get_indexer([target_ts], method="pad")[0]
    if idx == -1:
        return float(series.iloc[0])
    return float(series.iloc[idx])


def _fetch_benchmark_ihsg() -> pd.DataFrame:
    """Download 15y IHSG (^JKSE) history for backtest benchmark comparison."""
    try:
        ihsg = yf.Ticker(BENCHMARK_TICKER).history(period="15y", auto_adjust=False)
        if ihsg is None or ihsg.empty:
            return pd.DataFrame()
        if ihsg.index.tz is not None:
            ihsg.index = ihsg.index.tz_localize(None)
        return ihsg.sort_index()
    except Exception:
        return pd.DataFrame()


def _fetch_ticker_with_retry(ticker: str, retries: int = 2, backoff: float = 1.0) -> dict:
    """Fetch yfinance statements, info, splits, and 15y unadjusted price history."""
    last_err = None
    for attempt in range(retries + 1):
        try:
            stock = yf.Ticker(ticker)
            info = stock.info or {}
            is_ann = stock.financials
            bs_ann = stock.balance_sheet
            cf_ann = stock.cashflow
            is_q = stock.quarterly_financials
            bs_q = stock.quarterly_balance_sheet
            cf_q = stock.quarterly_cashflow
            hist = stock.history(period="15y", auto_adjust=False)
            splits = stock.splits
            return {
                "info": info,
                "is_ann": is_ann,
                "bs_ann": bs_ann,
                "cf_ann": cf_ann,
                "is_q": is_q,
                "bs_q": bs_q,
                "cf_q": cf_q,
                "hist": hist,
                "splits": splits,
            }
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(backoff * (attempt + 1))
    raise last_err


def _compute_period_outputs(
    *,
    ticker: str,
    idx_sector: str,
    sector: str,
    industry: str,
    stock_type: str,
    year_label: str,
    fin_currency: str,
    fx_rate: float,
    price: float,
    adv_60d: float,
    beta: float,
    shares: float,
    rev: float,
    gp: float,
    op: float,
    ni: float,
    assets: float,
    eq: float,
    lia: float,
    debt: float,
    cash_v: float,
    minority_v: float,
    curr_a: float,
    curr_l: float,
    inv_v: float,
    rec_v: float,
    payables_v: float,
    int_e: float,
    eff_tax: float,
    div_v: float,
    ebitda: float,
    ocf_v: float,
    capex_v: float,
    rf_vol: float,
    rev_cagr: float,
    eps_cagr: float,
    fcff_series_to_yr: pd.Series,
    eps_series_to_yr: pd.Series,
    ebitda_series_to_yr: pd.Series,
    roe_series_to_yr: pd.Series,
) -> tuple[dict, list[dict]]:
    """Compute fundamental ratios, score, valuation models, and long detail rows."""
    eps = safe_div(ni, shares)
    bvps = safe_div(eq, shares)

    gpm = safe_div(gp, rev) * 100.0
    opm = safe_div(op, rev) * 100.0
    npm = safe_div(ni, rev) * 100.0
    roa = safe_div(ni, assets) * 100.0
    dar = safe_div(lia, assets)
    cap_ratio = safe_div(eq, assets) * 100.0

    if not pd.isna(eq) and eq > 0:
        roe = safe_div(ni, eq) * 100.0
        der = safe_div(lia, eq)
    elif not pd.isna(eq) and eq <= 0 and ((not pd.isna(lia) and lia > 0) or (not pd.isna(ni) and ni < 0)):
        roe = -999.0
        der = 999.0
    else:
        roe = np.nan
        der = np.nan

    cr = safe_div(curr_a, curr_l)
    cogs_v = (rev - gp) if (not pd.isna(rev) and not pd.isna(gp)) else rev
    inv_to = safe_div(cogs_v, inv_v) if (not pd.isna(inv_v) and inv_v > 0) else np.nan
    rec_to = safe_div(rev, rec_v) if (not pd.isna(rec_v) and rec_v > 0) else np.nan
    at = safe_div(rev, assets)
    int_cov = safe_div(op, int_e) if (not pd.isna(int_e) and int_e > 0) else np.nan
    dps = safe_div(abs(div_v), shares, 0.0) if not pd.isna(div_v) else np.nan
    div_yld = safe_div(dps, price) * 100.0 if not pd.isna(dps) else np.nan
    per = safe_div(price, eps) if (not pd.isna(eps) and eps > 0) else np.nan
    pbv = safe_div(price, bvps) if (not pd.isna(bvps) and bvps > 0) else np.nan

    fcfe_proxy = (ocf_v - abs(capex_v)) if not pd.isna(ocf_v) else np.nan
    fcf_ni = safe_div(fcfe_proxy, ni) if (not pd.isna(fcfe_proxy) and not pd.isna(ni) and ni > 0) else np.nan

    d_clean = 0.0 if pd.isna(debt) else debt
    c_clean = 0.0 if pd.isna(cash_v) else cash_v
    mi_clean = 0.0 if pd.isna(minority_v) else minority_v

    net_debt = d_clean - c_clean
    nd_ebitda = safe_div(net_debt, ebitda) if (not pd.isna(ebitda) and ebitda > 0) else np.nan

    dio = safe_div(inv_v, cogs_v) * 365.0 if (not pd.isna(inv_v) and inv_v > 0 and not pd.isna(cogs_v) and cogs_v > 0) else np.nan
    dso = safe_div(rec_v, rev) * 365.0 if (not pd.isna(rec_v) and rec_v > 0 and not pd.isna(rev) and rev > 0) else np.nan
    dpo = safe_div(payables_v, cogs_v) * 365.0 if (not pd.isna(payables_v) and payables_v > 0 and not pd.isna(cogs_v) and cogs_v > 0) else np.nan
    ccc = (dio + dso - dpo) if not any(pd.isna(x) for x in [dio, dso, dpo]) else np.nan

    mkt_cap = price * shares if (not pd.isna(price) and not pd.isna(shares) and shares > 0) else np.nan
    ev_actual = (mkt_cap + d_clean + mi_clean - c_clean) if not pd.isna(mkt_cap) else np.nan
    ev_ebitda_act = safe_div(ev_actual, ebitda) if (not pd.isna(ebitda) and ebitda > 0) else np.nan

    data_row = {
        "GPM %": gpm,
        "OPM %": opm,
        "NPM %": npm,
        "ROE %": roe,
        "ROA %": roa,
        "DER (x)": der,
        "DAR (x)": dar,
        "Capital_Ratio_Pct": cap_ratio,
        "Interest_Coverage": int_cov,
        "Risk Factor": rf_vol,
        "Asset Turnover (x)": at,
        "PER (x)": per,
        "PBV (x)": pbv,
        "Dividend Yield %": div_yld,
        "Current Ratio (x)": cr,
        "Inventory Turnover": inv_to,
        "Receivables TO": rec_to,
        "FCF_to_NI": fcf_ni,
        "NetDebt_EBITDA": nd_ebitda,
        "Revenue_CAGR3": rev_cagr,
        "EPS_CAGR3": eps_cagr,
        "CCC": ccc,
        "EV_EBITDA_score_input": ev_ebitda_act,
    }

    score, comp = calc_fundamental_score(data_row, stock_type, sector=sector)
    score_lbl = score_label(score)

    equity_basis = mkt_cap if (not pd.isna(mkt_cap) and mkt_cap > 0) else eq
    wacc, ke = calc_wacc(
        beta=beta,
        total_debt=d_clean,
        equity_or_mktcap=equity_basis,
        interest_expense=int_e,
        tax_rate=eff_tax,
    )

    eps_for_val = calc_normalized_metric(eps_series_to_yr, eps, sector)
    ebitda_for_val = calc_normalized_metric(ebitda_series_to_yr, ebitda, sector)

    valid_methods = get_valid_methods(sector)
    g_val, g_k, bank_jpbv = (
        calc_graham_value(
            eps_for_val,
            bvps,
            sector,
            industry,
            roe_pct=roe,
            cost_of_equity=ke,
            roe_history=roe_series_to_yr,
        )
        if valid_methods["graham"]
        else (np.nan, np.nan, np.nan)
    )
    d_val, d_wacc, d_cagr = (
        calc_dcf_value(
            fcff_series_to_yr,
            shares,
            wacc,
            d_clean,
            c_clean,
            minority_interest=mi_clean,
        )
        if valid_methods["dcf"]
        else (np.nan, wacc, np.nan)
    )
    ev_val, ev_mult = (
        calc_ev_ebitda_value(
            ebitda_for_val,
            d_clean,
            c_clean,
            shares,
            sector,
            minority_interest=mi_clean,
        )
        if valid_methods["ev_ebitda"]
        else (np.nan, np.nan)
    )
    evs_val, evs_mult = calc_ev_sales_value(
        rev,
        d_clean,
        c_clean,
        shares,
        sector,
        minority_interest=mi_clean,
    )

    dcf_method_label = "DCF" if not pd.isna(d_val) else "N/A"
    fair = calc_weighted_fair_value(g_val, d_val, ev_val)
    upside = safe_div(fair - price, price) * 100.0 if not pd.isna(fair) else np.nan
    mos = safe_div(fair - price, fair) * 100.0 if (not pd.isna(fair) and fair > 0) else np.nan
    is_liquid = bool(
        not pd.isna(price)
        and price > MIN_PRICE_IDR
        and not pd.isna(adv_60d)
        and adv_60d >= LIQUIDITY_MIN_ADV_IDR
    )

    val_row = {
        "Ticker": ticker,
        "IDX_Sector": idx_sector,
        "Sector (Yahoo)": sector,
        "Industry (Yahoo)": industry,
        "Stock_Type": stock_type,
        "Year": year_label,
        "Financial_Currency": fin_currency,
        "FX_Rate_Used": round(fx_rate, 2) if not pd.isna(fx_rate) else np.nan,
        "Price": round(price, 2),
        "ADV_60D_IDR": round(adv_60d, 2) if not pd.isna(adv_60d) else np.nan,
        "Is_Liquid": is_liquid,
        "Beta": round(beta, 2),
        "Cost_of_Equity (%)": round(ke * 100.0, 2),
        "WACC (%)": round(d_wacc * 100.0, 2) if not pd.isna(d_wacc) else np.nan,
        "Graham_K": round(g_k, 4) if not pd.isna(g_k) else np.nan,
        "Bank_Justified_PBV": bank_jpbv,
        "Graham_Value": round(g_val, 2) if not pd.isna(g_val) else np.nan,
        "Graham_Signal": get_signal(price, g_val),
        "DCF_Method": dcf_method_label,
        "DCF_FCF_CAGR (%)": fmt_cagr(d_cagr),
        "DCF_Value": round(d_val, 2) if not pd.isna(d_val) else np.nan,
        "DCF_Signal": get_signal(price, d_val),
        "EV_EBITDA_Multiple": round(ev_mult, 1) if not pd.isna(ev_mult) else np.nan,
        "EV_EBITDA_Value": round(ev_val, 2) if not pd.isna(ev_val) else np.nan,
        "EV_EBITDA_Signal": get_signal(price, ev_val),
        "EV_Sales_Multiple": round(evs_mult, 2) if not pd.isna(evs_mult) else np.nan,
        "EV_Sales_Value": round(evs_val, 2) if not pd.isna(evs_val) else np.nan,
        "Fair_Value": round(fair, 2) if not pd.isna(fair) else np.nan,
        "Upside (%)": round(upside, 2) if not pd.isna(upside) else np.nan,
        "Margin_of_Safety (%)": round(mos, 2) if not pd.isna(mos) else np.nan,
        "Final_Signal": get_signal(price, fair),
        "Funda_Score": round(score, 2) if not pd.isna(score) else np.nan,
        "Funda_Label": score_lbl,
    }

    detail_rows = []
    for lbl, c in comp.items():
        raw = c["raw"]
        detail_rows.append({
            "Ticker": ticker,
            "IDX_Sector": idx_sector,
            "Sector": sector,
            "Industry": industry,
            "Stock_Type": stock_type,
            "Year": year_label,
            "Price": round(price, 2),
            "Funda_Score": round(score, 2) if not pd.isna(score) else np.nan,
            "Funda_Label": score_lbl,
            "Metric_Category": c["kategori"],
            "Metric_Name": lbl,
            "Raw_Value": round(raw, 4) if raw is not None and not pd.isna(raw) else np.nan,
            "Skor_1_to_5": c["skor_1to5"],
            "Bobot": c["bobot"],
            "Kontribusi": round(c["kontribusi"], 4),
        })

    return val_row, detail_rows


def _build_year_indexed_series(series: pd.Series, fx_by_date: dict | None = None) -> pd.Series:
    """Convert DatetimeIndex statement series into sorted integer-year Series (in IDR)."""
    if series is None or series.empty:
        return pd.Series(dtype=float)
    out = {}
    for dt, val in series.items():
        v = _num(val)
        if pd.isna(v):
            continue
        fx = fx_by_date.get(dt, 1.0) if fx_by_date else 1.0
        if pd.isna(fx):
            continue
        out[dt.year] = v * fx
    if not out:
        return pd.Series(dtype=float)
    return pd.Series(out).sort_index()


def fetch_all_stocks(target_sectors: list[str] | None = None, sleep_sec: float = 0.25):
    """Fetch financial statements & prices for target IDX sectors and compute valuations."""
    ticker_sector_map = get_ticker_sector_map(target_sectors)
    total_tickers = len(ticker_sector_map)
    print(f"\n🚀 Memproses {total_tickers} saham lintas sektor IDX...\n")

    fx_cache: dict[str, pd.Series] = {}
    ihsg_hist = _fetch_benchmark_ihsg()
    if ihsg_hist.empty:
        print("⚠️ Gagal mengambil data benchmark IHSG (^JKSE); Alpha backtest akan N/A.")

    all_valuation: list[dict] = []
    all_details: list[dict] = []
    hist_cache: dict[str, pd.DataFrame] = {}
    if not ihsg_hist.empty:
        hist_cache["__IHSG__"] = ihsg_hist
    skipped_count = 0

    for idx, (ticker, idx_sector) in enumerate(ticker_sector_map.items(), start=1):
        print(f"[{idx}/{total_tickers}] 🔹 {ticker} ({idx_sector})...", end=" ")
        try:
            bundle = _fetch_ticker_with_retry(ticker)
            info = bundle["info"]
            is_ann = bundle["is_ann"]
            bs_ann = bundle["bs_ann"]
            cf_ann = bundle["cf_ann"]
            is_q = bundle["is_q"]
            bs_q = bundle["bs_q"]
            cf_q = bundle["cf_q"]
            hist = bundle["hist"]
            splits = bundle["splits"]

            if is_ann is None or is_ann.empty:
                print("❌ Tidak ada data laporan keuangan.")
                skipped_count += 1
                time.sleep(sleep_sec)
                continue

            if hist is None or hist.empty:
                print("❌ Tidak ada history harga.")
                skipped_count += 1
                time.sleep(sleep_sec)
                continue

            if hist.index.tz is not None:
                hist.index = hist.index.tz_localize(None)
            hist = hist.sort_index()
            hist_cache[ticker] = hist

            raw_sector = info.get("sector", "Unknown")
            raw_indust = info.get("industry", "Unknown")
            sector = normalize_sector(raw_sector, idx_sector=idx_sector)
            industry = normalize_industry(raw_indust)
            stock_type = get_stock_type(sector, industry)

            fin_currency = (info.get("financialCurrency") or info.get("currency") or "IDR").strip().upper()
            beta_raw = _num(info.get("beta"), 1.0)
            beta = float(np.clip(beta_raw, BETA_MIN, BETA_MAX))
            price_now = _num(hist.iloc[-1]["Close"])
            shares_now = resolve_current_shares(info, bs_q, bs_ann, price_now)

            def ann(k): return get_item_safe(is_ann, k)
            def bsa(k): return get_item_safe(bs_ann, k)
            def cfa(k): return get_item_safe(cf_ann, k)

            net_income_a = ann(["Net Income Common Stockholders", "Net Income", "NetIncome"])
            revenue_a = ann(["Total Revenue", "TotalRevenue", "Operating Revenue"])
            op_income_a = ann(["Operating Income", "OperatingIncome", "EBIT"])
            gross_p_a = ann(["Gross Profit", "GrossProfit"])
            int_exp_a = ann(["Interest Expense", "InterestExpense"]).abs()
            tax_prov_a = ann(["Tax Provision", "TaxProvision", "Income Tax Expense"])
            pretax_a = ann(["Pretax Income", "PretaxIncome"])

            da_a = cfa(DA_CF_KEYS).combine_first(ann(DA_IS_KEYS))
            ebitda_stmt_a = ann(EBITDA_KEYS)
            ocf_a = cfa(OCF_KEYS)
            capex_a = cfa(["Capital Expenditure", "Capital Expenditures"])
            div_a = cfa(["Cash Dividends Paid", "CashDividendsPaid"]).abs()

            equity_a = bsa([
                "Stockholders Equity",
                "StockholdersEquity",
                "Common Stock Equity",
                "Total Equity Gross Minority Interest",
            ])
            minority_a = bsa(["Minority Interest", "MinorityInterest"])
            debt_a = bsa([
                "Total Debt",
                "Long Term Debt And Capital Lease Obligation",
                "Long Term Debt",
            ])
            cash_a = bsa([
                "Cash And Cash Equivalents",
                "Cash Cash Equivalents And Short Term Investments",
            ])
            curr_ass_a = bsa(["Current Assets", "CurrentAssets"])
            curr_lia_a = bsa(["Current Liabilities", "CurrentLiabilities"])
            inv_a = bsa(["Inventory"])
            rec_a = bsa(["Accounts Receivable", "Net Receivables", "Receivables"])
            pay_a = bsa(["Accounts Payable", "AccountsPayable", "Payables"])
            tot_ass_a = bsa(["Total Assets", "TotalAssets"])
            tot_lia_a = bsa(["Total Liabilities Net Minority Interest", "Total Liabilities"])
            shares_raw_a = bsa(["Ordinary Shares Number", "Share Issued"])
            shares_a = adjust_historical_shares(shares_raw_a, splits, shares_now)

            fx_by_date = {
                col_date: get_fx_rate(fin_currency, col_date, fx_cache)
                for col_date in list(is_ann.columns)
            }

            rev_idr_yr = _build_year_indexed_series(revenue_a, fx_by_date)
            ni_idr_yr = _build_year_indexed_series(net_income_a, fx_by_date)
            eq_idr_yr = _build_year_indexed_series(equity_a, fx_by_date)
            sh_yr = _build_year_indexed_series(shares_a, None)

            eps_idr_yr = (ni_idr_yr / sh_yr).replace([np.inf, -np.inf], np.nan).dropna()
            roe_yr = ((ni_idr_yr / eq_idr_yr.where(eq_idr_yr > 0)) * 100.0).replace([np.inf, -np.inf], np.nan).dropna()

            ebitda_raw = (
                (op_income_a + da_a)
                .where(op_income_a.notna() & da_a.notna())
                .combine_first(ebitda_stmt_a)
                .combine_first(op_income_a)
            )
            ebitda_idr_yr = _build_year_indexed_series(ebitda_raw, fx_by_date)

            fcff_by_yr: dict[int, float] = {}
            eff_tax_by_date: dict = {}
            for col_date in list(is_ann.columns):
                fx = fx_by_date.get(col_date, 1.0)
                tax_v = _num(tax_prov_a.get(col_date, np.nan))
                pre_v = _num(pretax_a.get(col_date, np.nan))
                if not pd.isna(tax_v) and not pd.isna(pre_v) and pre_v > 0 and tax_v >= 0:
                    eff_t = float(np.clip(tax_v / pre_v, 0.0, 0.30))
                else:
                    eff_t = TAX_RATE_DEFAULT
                eff_tax_by_date[col_date] = eff_t

                ocf_raw = _num(ocf_a.get(col_date, np.nan))
                cpx_raw = _num(capex_a.get(col_date, np.nan), 0.0)
                int_raw = _num(int_exp_a.get(col_date, np.nan), 0.0)
                if not pd.isna(ocf_raw) and not pd.isna(fx):
                    fcff_val = (ocf_raw - abs(cpx_raw) + abs(int_raw) * (1.0 - eff_t)) * fx
                    fcff_by_yr[col_date.year] = fcff_val
            fcff_idr_yr = pd.Series(fcff_by_yr).sort_index() if fcff_by_yr else pd.Series(dtype=float)

            # ── LOOP TAHUNAN ─────────────────────────────────────────
            for col_date in list(is_ann.columns):
                yr = col_date.year
                try:
                    price = get_price_at_date(hist, col_date, col="Close")
                    if pd.isna(price) or price <= 0:
                        continue

                    sh = _num(shares_a.get(col_date, shares_now), shares_now)
                    if pd.isna(sh) or sh <= 0:
                        continue

                    fx = fx_by_date.get(col_date, 1.0)
                    if pd.isna(fx) or fx <= 0:
                        continue

                    def m(s, default=np.nan):
                        v = _num(s.get(col_date, np.nan), default)
                        return v * fx if not pd.isna(v) else np.nan

                    rev = m(revenue_a)
                    gp = m(gross_p_a)
                    op = m(op_income_a)
                    ni = m(net_income_a)
                    assets = m(tot_ass_a)
                    eq = m(equity_a)
                    lia = m(tot_lia_a)
                    debt = m(debt_a, 0.0)
                    cash_v = m(cash_a, 0.0)
                    minority_v = m(minority_a, 0.0)
                    curr_a = m(curr_ass_a)
                    curr_l = m(curr_lia_a)
                    inv_v = m(inv_a)
                    rec_v = m(rec_a)
                    payables_v = m(pay_a)
                    int_e = m(int_exp_a)
                    div_v = m(div_a)
                    ebitda = m(ebitda_raw)
                    ocf_v = m(ocf_a)
                    capex_v = m(capex_a, 0.0)

                    rf_yr = calc_annualized_volatility(hist, col_date)
                    adv_60d = calc_adv_idr(hist, col_date, window_days=60)

                    rev_base = _num(rev_idr_yr.get(yr - 3, np.nan))
                    rev_cagr = (
                        (safe_div(rev, rev_base) ** (1.0 / 3.0) - 1.0) * 100.0
                        if not pd.isna(rev) and rev > 0 and not pd.isna(rev_base) and rev_base > 0
                        else np.nan
                    )
                    eps_cur = safe_div(ni, sh)
                    eps_base = _num(eps_idr_yr.get(yr - 3, np.nan))
                    eps_cagr = (
                        (safe_div(eps_cur, eps_base) ** (1.0 / 3.0) - 1.0) * 100.0
                        if not pd.isna(eps_cur) and eps_cur > 0 and not pd.isna(eps_base) and eps_base > 0
                        else np.nan
                    )

                    val_row, det_rows = _compute_period_outputs(
                        ticker=ticker,
                        idx_sector=idx_sector,
                        sector=sector,
                        industry=industry,
                        stock_type=stock_type,
                        year_label=str(yr),
                        fin_currency=fin_currency,
                        fx_rate=fx,
                        price=price,
                        adv_60d=adv_60d,
                        beta=beta,
                        shares=sh,
                        rev=rev,
                        gp=gp,
                        op=op,
                        ni=ni,
                        assets=assets,
                        eq=eq,
                        lia=lia,
                        debt=debt,
                        cash_v=cash_v,
                        minority_v=minority_v,
                        curr_a=curr_a,
                        curr_l=curr_l,
                        inv_v=inv_v,
                        rec_v=rec_v,
                        payables_v=payables_v,
                        int_e=int_e,
                        eff_tax=eff_tax_by_date.get(col_date, TAX_RATE_DEFAULT),
                        div_v=div_v,
                        ebitda=ebitda,
                        ocf_v=ocf_v,
                        capex_v=capex_v,
                        rf_vol=rf_yr,
                        rev_cagr=rev_cagr,
                        eps_cagr=eps_cagr,
                        fcff_series_to_yr=fcff_idr_yr[fcff_idr_yr.index <= yr],
                        eps_series_to_yr=eps_idr_yr[eps_idr_yr.index <= yr],
                        ebitda_series_to_yr=ebitda_idr_yr[ebitda_idr_yr.index <= yr],
                        roe_series_to_yr=roe_yr[roe_yr.index <= yr],
                    )
                    all_valuation.append(val_row)
                    all_details.extend(det_rows)
                except Exception as e_inner:
                    print(f"[skip {yr}: {e_inner}]", end=" ")

            # ── LOOP TTM ─────────────────────────────────────────────
            if is_q is not None and bs_q is not None and not is_q.empty and not bs_q.empty:
                try:
                    def qttm(k, t="flow"): return get_item_ttm(get_item_safe(is_q, k), t)
                    def bttm(k): return get_item_ttm(get_item_safe(bs_q, k), "snapshot")
                    def cfttm(k, t="flow"): return get_item_ttm(get_item_safe(cf_q, k), t)

                    latest_dt = hist.index[-1]
                    fx_t = get_fx_rate(fin_currency, latest_dt, fx_cache)
                    rev_t_raw = qttm(["Total Revenue", "TotalRevenue", "Operating Revenue"])

                    if (
                        not pd.isna(rev_t_raw)
                        and rev_t_raw > 0
                        and not pd.isna(shares_now)
                        and shares_now > 0
                        and not pd.isna(fx_t)
                        and fx_t > 0
                    ):
                        def mt(val, default=np.nan):
                            v = _num(val, default)
                            return v * fx_t if not pd.isna(v) else np.nan

                        price_t = _num(hist.iloc[-1]["Close"])
                        if not pd.isna(price_t) and price_t > 0:
                            rev_t = rev_t_raw * fx_t
                            ni_t = mt(qttm(["Net Income Common Stockholders", "Net Income", "NetIncome"]))
                            gp_t = mt(qttm(["Gross Profit", "GrossProfit"]))
                            op_t = mt(qttm(["Operating Income", "OperatingIncome", "EBIT"]))
                            int_t = abs(mt(qttm(["Interest Expense", "InterestExpense"]))) if not pd.isna(qttm(["Interest Expense", "InterestExpense"])) else np.nan
                            tax_t = mt(qttm(["Tax Provision", "TaxProvision", "Income Tax Expense"]))
                            pre_t = mt(qttm(["Pretax Income", "PretaxIncome"]))

                            eff_tax_t = (
                                float(np.clip(tax_t / pre_t, 0.0, 0.30))
                                if not pd.isna(tax_t) and not pd.isna(pre_t) and pre_t > 0 and tax_t >= 0
                                else TAX_RATE_DEFAULT
                            )

                            ocf_t = mt(cfttm(OCF_KEYS))
                            capx_t = mt(cfttm(["Capital Expenditure", "Capital Expenditures"]), 0.0)
                            da_t_raw = cfttm(DA_CF_KEYS)
                            if pd.isna(da_t_raw):
                                da_t_raw = qttm(DA_IS_KEYS)
                            da_t = mt(da_t_raw)
                            div_t = mt(cfttm(["Cash Dividends Paid", "CashDividendsPaid"]))

                            eq_t = mt(bttm(["Stockholders Equity", "StockholdersEquity", "Common Stock Equity", "Total Equity Gross Minority Interest"]))
                            minority_t = mt(bttm(["Minority Interest", "MinorityInterest"]), 0.0)
                            debt_t = mt(bttm(["Total Debt", "Long Term Debt And Capital Lease Obligation", "Long Term Debt"]), 0.0)
                            cash_t = mt(bttm(["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]), 0.0)
                            ca_t = mt(bttm(["Current Assets", "CurrentAssets"]))
                            cl_t = mt(bttm(["Current Liabilities", "CurrentLiabilities"]))
                            inv_t = mt(bttm(["Inventory"]))
                            rec_t = mt(bttm(["Accounts Receivable", "Net Receivables", "Receivables"]))
                            pay_t = mt(bttm(["Accounts Payable", "AccountsPayable", "Payables"]))
                            ass_t = mt(bttm(["Total Assets", "TotalAssets"]))
                            lia_t = mt(bttm(["Total Liabilities Net Minority Interest", "Total Liabilities"]))

                            if not pd.isna(op_t) and not pd.isna(da_t):
                                ebitda_t = op_t + da_t
                            else:
                                ebitda_stmt_t = mt(qttm(EBITDA_KEYS))
                                ebitda_t = ebitda_stmt_t if not pd.isna(ebitda_stmt_t) else op_t
                            rf_ttm = calc_annualized_volatility(hist, latest_dt)
                            adv_60d_t = calc_adv_idr(hist, latest_dt, window_days=60)

                            cur_yr = datetime.now().year
                            rev_3ago = _num(rev_idr_yr.get(cur_yr - 3, rev_idr_yr.get(cur_yr - 4, np.nan)))
                            rev_cagr_t = (
                                (safe_div(rev_t, rev_3ago) ** (1.0 / 3.0) - 1.0) * 100.0
                                if rev_t > 0 and not pd.isna(rev_3ago) and rev_3ago > 0
                                else np.nan
                            )
                            eps_t_cur = safe_div(ni_t, shares_now)
                            eps_3ago = _num(eps_idr_yr.get(cur_yr - 3, eps_idr_yr.get(cur_yr - 4, np.nan)))
                            eps_cagr_t = (
                                (safe_div(eps_t_cur, eps_3ago) ** (1.0 / 3.0) - 1.0) * 100.0
                                if not pd.isna(eps_t_cur) and eps_t_cur > 0 and not pd.isna(eps_3ago) and eps_3ago > 0
                                else np.nan
                            )

                            fcff_t_val = (
                                ocf_t - abs(capx_t) + (0.0 if pd.isna(int_t) else int_t) * (1.0 - eff_tax_t)
                                if not pd.isna(ocf_t)
                                else np.nan
                            )
                            fcff_all_t = fcff_idr_yr.copy()
                            if not pd.isna(fcff_t_val):
                                fcff_all_t[cur_yr] = fcff_t_val

                            eps_all_t = eps_idr_yr.copy()
                            if not pd.isna(eps_t_cur):
                                eps_all_t[cur_yr] = eps_t_cur

                            ebitda_all_t = ebitda_idr_yr.copy()
                            if not pd.isna(ebitda_t):
                                ebitda_all_t[cur_yr] = ebitda_t

                            roe_t_cur = safe_div(ni_t, eq_t) * 100.0 if (not pd.isna(eq_t) and eq_t > 0) else np.nan
                            roe_all_t = roe_yr.copy()
                            if not pd.isna(roe_t_cur):
                                roe_all_t[cur_yr] = roe_t_cur

                            val_row_t, det_rows_t = _compute_period_outputs(
                                ticker=ticker,
                                idx_sector=idx_sector,
                                sector=sector,
                                industry=industry,
                                stock_type=stock_type,
                                year_label="TTM",
                                fin_currency=fin_currency,
                                fx_rate=fx_t,
                                price=price_t,
                                adv_60d=adv_60d_t,
                                beta=beta,
                                shares=shares_now,
                                rev=rev_t,
                                gp=gp_t,
                                op=op_t,
                                ni=ni_t,
                                assets=ass_t,
                                eq=eq_t,
                                lia=lia_t,
                                debt=debt_t,
                                cash_v=cash_t,
                                minority_v=minority_t,
                                curr_a=ca_t,
                                curr_l=cl_t,
                                inv_v=inv_t,
                                rec_v=rec_t,
                                payables_v=pay_t,
                                int_e=int_t,
                                eff_tax=eff_tax_t,
                                div_v=div_t,
                                ebitda=ebitda_t,
                                ocf_v=ocf_t,
                                capex_v=capx_t,
                                rf_vol=rf_ttm,
                                rev_cagr=rev_cagr_t,
                                eps_cagr=eps_cagr_t,
                                fcff_series_to_yr=fcff_all_t,
                                eps_series_to_yr=eps_all_t,
                                ebitda_series_to_yr=ebitda_all_t,
                                roe_series_to_yr=roe_all_t,
                            )
                            all_valuation.append(val_row_t)
                            all_details.extend(det_rows_t)
                except Exception as e_ttm:
                    print(f"[TTM err: {e_ttm}]", end=" ")

            print("✅")
            time.sleep(sleep_sec)

        except Exception as e:
            print(f"❌ Error: {e}")
            skipped_count += 1
            time.sleep(sleep_sec)

    emiten_ok = len([k for k in hist_cache if k != "__IHSG__"])
    print(f"\n📌 Ringkasan Fetch: {emiten_ok} emiten sukses, {skipped_count} dilewati.")
    return all_valuation, all_details, hist_cache
