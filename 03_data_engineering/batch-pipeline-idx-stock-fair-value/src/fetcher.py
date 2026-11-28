import time
from datetime import datetime
import numpy as np
import pandas as pd
import yfinance as yf

from src.config import (
    EV_SALES_TARGETS,
    EV_SALES_DEFAULT,
    normalize_sector,
    normalize_industry,
    get_stock_type,
    get_ticker_sector_map,
)
from src.valuation import (
    safe_div,
    get_valid_methods,
    calc_graham_value,
    calc_dcf_value,
    calc_ev_ebitda_value,
    calc_weighted_fair_value,
    get_signal,
    fmt_cagr,
)
from src.scoring import calc_fundamental_score, score_label


def get_item_safe(df: pd.DataFrame, keywords: list) -> pd.Series:
    for k in keywords:
        if k in df.index:
            return df.loc[k]
    return pd.Series([np.nan] * len(df.columns), index=df.columns)


def get_item_ttm(series_data: pd.Series, item_type: str = "flow") -> float:
    try:
        if isinstance(series_data, (int, float, np.number)):
            return float(series_data)
        if len(series_data) == 0 or series_data.isna().all():
            return np.nan
        if item_type == "flow":
            if series_data.iloc[:4].notna().sum() < 4:
                return np.nan
            return float(series_data.iloc[:4].sum())
        return float(series_data.iloc[0])
    except Exception:
        return np.nan


def get_price_at_date(hist_df: pd.DataFrame, target_date) -> float:
    try:
        target_ts = pd.Timestamp(target_date).tz_localize(None)
        idx = hist_df.index.get_indexer([target_ts], method="pad")[0]
        return np.nan if idx == -1 else float(hist_df.iloc[idx]["Close"])
    except Exception:
        return np.nan


def calc_annualized_volatility(hist_df: pd.DataFrame, end_date) -> float:
    try:
        end_ts = pd.Timestamp(end_date).tz_localize(None)
        window = hist_df[
            (hist_df.index <= end_ts)
            & (hist_df.index >= end_ts - pd.Timedelta(days=365))
        ]["Close"]
        if len(window) <= 50:
            return np.nan
        return float(window.pct_change().std() * np.sqrt(252) * 100)
    except Exception:
        return np.nan


def adjust_historical_shares(
    shares_series: pd.Series, splits: pd.Series, fallback_shares: float
) -> pd.Series:
    adjusted = {}
    if splits is not None and not splits.empty:
        splits_naive = splits.copy()
        if splits_naive.index.tz is not None:
            splits_naive.index = splits_naive.index.tz_localize(None)
    else:
        splits_naive = pd.Series(dtype=float)

    for col_date in shares_series.index:
        raw_sh = shares_series.get(col_date, np.nan)
        if pd.isna(raw_sh) or raw_sh <= 0:
            adjusted[col_date] = fallback_shares
            continue

        if not splits_naive.empty:
            dt_naive = pd.Timestamp(col_date).tz_localize(None)
            future_splits = splits_naive[splits_naive.index > dt_naive]
            split_factor = float(future_splits.prod()) if not future_splits.empty else 1.0
            adjusted[col_date] = raw_sh * split_factor
        else:
            adjusted[col_date] = raw_sh

    return pd.Series(adjusted)


def fetch_all_stocks(target_sectors: list[str] | None = None, sleep_sec: float = 0.25):
    ticker_sector_map = get_ticker_sector_map(target_sectors)
    total_tickers = len(ticker_sector_map)
    print(f"\n🚀 Memproses {total_tickers} saham lintas sektor IDX...\n")

    all_valuation = []
    all_details = []
    hist_cache = {}
    skipped_count = 0

    for idx, (ticker, idx_sector) in enumerate(ticker_sector_map.items(), start=1):
        print(f"[{idx}/{total_tickers}] 🔹 {ticker} ({idx_sector})...", end=" ")
        try:
            stock = yf.Ticker(ticker)
            info = stock.info or {}
            raw_sector = info.get("sector", "Unknown")
            raw_indust = info.get("industry", "Unknown")

            sector = normalize_sector(raw_sector, idx_sector=idx_sector)
            industry = normalize_industry(raw_indust)

            beta_raw = info.get("beta", 1.0) or 1.0
            beta = float(np.clip(beta_raw, 0.3, 3.0))
            stock_type = get_stock_type(sector, industry)

            is_ann = stock.financials
            bs_ann = stock.balance_sheet
            cf_ann = stock.cashflow
            is_q = stock.quarterly_financials
            bs_q = stock.quarterly_balance_sheet
            cf_q = stock.quarterly_cashflow

            if is_ann is None or is_ann.empty:
                print("❌ Tidak ada data laporan keuangan.")
                skipped_count += 1
                time.sleep(sleep_sec)
                continue

            hist = stock.history(period="15y")
            if hist is None or hist.empty:
                print("❌ Tidak ada history harga.")
                skipped_count += 1
                time.sleep(sleep_sec)
                continue

            if hist.index.tz is not None:
                hist.index = hist.index.tz_localize(None)
            hist = hist.sort_index()
            hist_cache[ticker] = hist

            shares_now = info.get(
                "sharesOutstanding", info.get("impliedSharesOutstanding", np.nan)
            )
            splits = stock.splits

            def ann(k): return get_item_safe(is_ann, k)
            def bsa(k): return get_item_safe(bs_ann, k)
            def cfa(k): return get_item_safe(cf_ann, k)

            net_income_a = ann(["Net Income", "NetIncome", "Net Income Common Stockholders"])
            revenue_a = ann(["Total Revenue", "TotalRevenue", "Operating Revenue"])
            op_income_a = ann(["Operating Income", "OperatingIncome", "EBIT"])
            gross_p_a = ann(["Gross Profit", "GrossProfit"])
            int_exp_a = ann(["Interest Expense", "InterestExpense"]).abs()
            da_a = cfa([
                "Depreciation & Amortization",
                "DepreciationAndAmortization",
                "Reconciled Depreciation",
            ])
            ocf_a = cfa([
                "Total Cash From Operating Activities",
                "Operating Cash Flow",
                "Cash Flow From Continuing Operating Activities",
            ])
            capex_a = cfa(["Capital Expenditure", "Capital Expenditures"]).fillna(0)
            equity_a = bsa([
                "Stockholders Equity",
                "StockholdersEquity",
                "Total Equity Gross Minority Interest",
            ])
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
            shares_raw_a = bsa(["Share Issued", "Ordinary Shares Number", "Common Stock"])
            shares_a = adjust_historical_shares(shares_raw_a, splits, shares_now)
            div_a = cfa(["Cash Dividends Paid", "CashDividendsPaid"]).abs()

            fcf_a = ocf_a + capex_a
            fcf_a.index = [d.year for d in fcf_a.index]
            fcf_a = fcf_a.sort_index()

            ebitda_a = op_income_a + da_a.fillna(0)
            valid_methods = get_valid_methods(sector)

            # ── LOOP TAHUNAN ─────────────────────────────────────────
            for col_date in list(is_ann.columns):
                yr = col_date.year
                try:
                    price = get_price_at_date(hist, col_date)
                    if pd.isna(price) or price <= 0:
                        continue

                    sh = shares_a.get(col_date, shares_now) or shares_now
                    rev = revenue_a.get(col_date, np.nan) or 0
                    gp = gross_p_a.get(col_date, np.nan) or 0
                    op = op_income_a.get(col_date, np.nan) or 0
                    ni = net_income_a.get(col_date, np.nan) or 0
                    assets = tot_ass_a.get(col_date, np.nan) or 0
                    eq = equity_a.get(col_date, np.nan) or 0
                    lia = tot_lia_a.get(col_date, np.nan) or 0
                    debt = debt_a.get(col_date, np.nan) or 0
                    cash_v = cash_a.get(col_date, np.nan) or 0
                    curr_a = curr_ass_a.get(col_date, np.nan) or 0
                    curr_l = curr_lia_a.get(col_date, np.nan) or 0
                    inv_v = inv_a.get(col_date, np.nan) or 0
                    rec_v = rec_a.get(col_date, np.nan) or 0
                    payables_v = pay_a.get(col_date, np.nan) or 0
                    int_e = int_exp_a.get(col_date, np.nan) or 0
                    div_v = div_a.get(col_date, np.nan) or 0
                    ebitda = ebitda_a.get(col_date, np.nan) or 0

                    eps = safe_div(ni, sh, 0)
                    bvps = safe_div(eq, sh, 0)

                    gpm = safe_div(gp, rev, 0) * 100
                    opm = safe_div(op, rev, 0) * 100
                    npm = safe_div(ni, rev, 0) * 100
                    roa = safe_div(ni, assets, 0) * 100
                    dar = safe_div(lia, assets, 0)

                    if eq > 0:
                        roe = safe_div(ni, eq, np.nan) * 100
                        der = safe_div(lia, eq, np.nan)
                    elif eq <= 0 and (lia > 0 or ni < 0):
                        roe = -999.0
                        der = 999.0
                    else:
                        roe = np.nan
                        der = np.nan

                    cr = safe_div(curr_a, curr_l, np.nan)
                    cogs_v = (rev - gp) if gp else rev
                    inv_to = safe_div(cogs_v, inv_v, np.nan) if inv_v else np.nan
                    rec_to = safe_div(rev, rec_v, np.nan) if rec_v else np.nan
                    at = safe_div(rev, assets, 0)
                    int_cov = safe_div(op, int_e, np.nan) if int_e else np.nan
                    dps = safe_div(div_v, sh, 0)
                    div_yld = safe_div(dps, price, 0) * 100
                    per = safe_div(price, eps, np.nan) if eps > 0 else np.nan
                    pbv = safe_div(price, bvps, np.nan) if bvps > 0 else np.nan
                    rf_yr = calc_annualized_volatility(hist, col_date)

                    ocf_v = ocf_a.get(col_date, np.nan) or 0
                    cpx_v = capex_a.get(col_date, 0) or 0
                    fcf_v = ocf_v + cpx_v
                    fcf_ni = safe_div(fcf_v, ni, np.nan) if ni and ni > 0 else np.nan

                    net_debt = debt - cash_v
                    nd_ebitda = (
                        safe_div(net_debt, ebitda, np.nan)
                        if ebitda and ebitda > 0
                        else np.nan
                    )

                    rev_series = revenue_a.dropna()
                    rev_series.index = [d.year for d in rev_series.index]
                    rev_series = rev_series[rev_series > 0].sort_index()
                    rev_base = rev_series.get(yr - 3, np.nan)
                    rev_cagr = (
                        (safe_div(rev, rev_base) ** (1 / 3) - 1) * 100
                        if rev > 0 and not pd.isna(rev_base) and rev_base > 0
                        else np.nan
                    )

                    ni_series = net_income_a.dropna()
                    ni_series.index = [d.year for d in ni_series.index]
                    sh_series = shares_a.dropna()
                    sh_series.index = [d.year for d in sh_series.index]
                    eps_base_ni = ni_series.get(yr - 3, np.nan)
                    eps_base_sh = sh_series.get(yr - 3, shares_now)
                    eps_base = safe_div(eps_base_ni, eps_base_sh, np.nan)
                    eps_cagr = (
                        (safe_div(eps, eps_base) ** (1 / 3) - 1) * 100
                        if eps > 0 and not pd.isna(eps_base) and eps_base > 0
                        else np.nan
                    )

                    dio = safe_div(inv_v, cogs_v, np.nan) * 365 if inv_v and cogs_v else np.nan
                    dso = safe_div(rec_v, rev, np.nan) * 365 if rec_v and rev else np.nan
                    dpo = safe_div(payables_v, cogs_v, np.nan) * 365 if payables_v and cogs_v else np.nan
                    ccc = (
                        (dio + dso - dpo)
                        if not any(pd.isna(x) for x in [dio, dso, dpo])
                        else np.nan
                    )

                    mkt_cap = price * sh if price and sh else np.nan
                    ev_actual = (mkt_cap + debt - cash_v) if not pd.isna(mkt_cap) else np.nan
                    ev_ebitda_act = (
                        safe_div(ev_actual, ebitda, np.nan)
                        if ebitda and ebitda > 0
                        else np.nan
                    )

                    data_row = {
                        "GPM %": gpm,
                        "OPM %": opm,
                        "NPM %": npm,
                        "ROE %": roe,
                        "ROA %": roa,
                        "DER (x)": der,
                        "DAR (x)": dar,
                        "Interest_Coverage": int_cov,
                        "Risk Factor": rf_yr,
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

                    fcf_to_yr = fcf_a[fcf_a.index <= yr]
                    g_val, g_k = (
                        calc_graham_value(eps, bvps, sector, industry)
                        if valid_methods["graham"]
                        else (np.nan, np.nan)
                    )
                    d_val, d_wacc, d_cagr = (
                        calc_dcf_value(
                            fcf_to_yr, sh, beta, debt, cash_v, revenue_total=rev, sector=sector
                        )
                        if valid_methods["dcf"]
                        else (np.nan, np.nan, np.nan)
                    )
                    ev_val, ev_mult = (
                        calc_ev_ebitda_value(ebitda, debt, cash_v, sh, sector)
                        if valid_methods["ev_ebitda"]
                        else (np.nan, np.nan)
                    )

                    dcf_method_label = "EV/Sales" if isinstance(d_cagr, str) else "DCF"
                    fair = calc_weighted_fair_value(g_val, d_val, ev_val)
                    upside = safe_div(fair - price, price) * 100 if not pd.isna(fair) else np.nan
                    mos = (
                        safe_div(fair - price, fair) * 100
                        if not pd.isna(fair) and fair > 0
                        else np.nan
                    )

                    all_valuation.append({
                        "Ticker": ticker,
                        "IDX_Sector": idx_sector,
                        "Sector (Yahoo)": sector,
                        "Industry (Yahoo)": industry,
                        "Stock_Type": stock_type,
                        "Year": str(yr),
                        "Price": round(price, 2),
                        "Beta": round(beta, 2),
                        "WACC (%)": round(d_wacc * 100, 2) if not pd.isna(d_wacc) else np.nan,
                        "Graham_K": round(g_k, 4) if not pd.isna(g_k) else np.nan,
                        "Graham_Value": round(g_val, 2) if not pd.isna(g_val) else np.nan,
                        "Graham_Signal": get_signal(price, g_val),
                        "DCF_Method": dcf_method_label,
                        "DCF_FCF_CAGR (%)": fmt_cagr(d_cagr) if dcf_method_label == "DCF" else np.nan,
                        "EV_Sales_Multiple": (
                            EV_SALES_TARGETS.get(sector, EV_SALES_DEFAULT)
                            if dcf_method_label == "EV/Sales"
                            else np.nan
                        ),
                        "DCF_Value": round(d_val, 2) if not pd.isna(d_val) else np.nan,
                        "DCF_Signal": get_signal(price, d_val),
                        "EV_EBITDA_Multiple": round(ev_mult, 1) if not pd.isna(ev_mult) else np.nan,
                        "EV_EBITDA_Value": round(ev_val, 2) if not pd.isna(ev_val) else np.nan,
                        "EV_EBITDA_Signal": get_signal(price, ev_val),
                        "Fair_Value": round(fair, 2) if not pd.isna(fair) else np.nan,
                        "Upside_Pct (%)": round(upside, 2) if not pd.isna(upside) else np.nan,
                        "Margin_of_Safety (%)": round(mos, 2) if not pd.isna(mos) else np.nan,
                        "Final_Signal": get_signal(price, fair),
                        "Funda_Score": round(score, 2) if not pd.isna(score) else np.nan,
                        "Funda_Label": score_label(score),
                    })

                    detail_base = {
                        "Ticker": ticker,
                        "IDX_Sector": idx_sector,
                        "Sector": sector,
                        "Industry": industry,
                        "Stock_Type": stock_type,
                        "Year": str(yr),
                        "Price": round(price, 2),
                        "Funda_Score": round(score, 2) if not pd.isna(score) else np.nan,
                        "Funda_Label": score_label(score),
                    }
                    for lbl, c in comp.items():
                        raw = c["raw"]
                        detail_base[f"{lbl} | Raw"] = round(raw, 4) if not pd.isna(raw) else np.nan
                        detail_base[f"{lbl} | Skor(1-5)"] = c["skor_1to5"]
                        detail_base[f"{lbl} | Bobot"] = c["bobot"]
                        detail_base[f"{lbl} | Kontribusi"] = round(c["kontribusi"], 4)
                    all_details.append(detail_base)

                except Exception as e_inner:
                    print(f"[skip {yr}: {e_inner}]", end=" ")

            # ── LOOP TTM ─────────────────────────────────────────────
            if is_q is not None and bs_q is not None and not is_q.empty and not bs_q.empty:
                try:
                    def qttm(k, t="flow"): return get_item_ttm(get_item_safe(is_q, k), t)
                    def bttm(k): return get_item_ttm(get_item_safe(bs_q, k), "snapshot")
                    def cfttm(k, t="flow"): return get_item_ttm(get_item_safe(cf_q, k), t)

                    ni_t = qttm(["Net Income", "NetIncome"])
                    rev_t = qttm(["Total Revenue", "TotalRevenue"])
                    gp_t = qttm(["Gross Profit"]) or 0
                    op_t = qttm(["Operating Income", "EBIT"]) or 0
                    ocf_t = cfttm(["Total Cash From Operating Activities", "Operating Cash Flow"])
                    capx_t = cfttm(["Capital Expenditure", "Capital Expenditures"]) or 0
                    da_t = cfttm([
                        "Depreciation & Amortization",
                        "DepreciationAndAmortization",
                        "Reconciled Depreciation",
                    ]) or 0
                    div_t = cfttm(["Cash Dividends Paid", "CashDividendsPaid"]) or 0
                    int_t = abs(qttm(["Interest Expense", "InterestExpense"]) or 0)

                    if not pd.isna(rev_t) and rev_t > 0:
                        eq_t = bttm(["Stockholders Equity", "StockholdersEquity"]) or 0
                        debt_t = bttm(["Total Debt", "Long Term Debt And Capital Lease Obligation"]) or 0
                        cash_t = bttm([
                            "Cash And Cash Equivalents",
                            "Cash Cash Equivalents And Short Term Investments",
                        ]) or 0
                        ca_t = bttm(["Current Assets", "CurrentAssets"]) or 0
                        cl_t = bttm(["Current Liabilities", "CurrentLiabilities"]) or 0
                        inv_t = bttm(["Inventory"]) or 0
                        rec_t = bttm(["Accounts Receivable", "Net Receivables"]) or 0
                        pay_t = bttm(["Accounts Payable", "AccountsPayable", "Payables"]) or 0
                        ass_t = bttm(["Total Assets", "TotalAssets"]) or 0
                        lia_t = bttm(["Total Liabilities Net Minority Interest", "Total Liabilities"]) or 0

                        sh_t = shares_now or 1
                        price_t = float(hist.iloc[-1]["Close"])
                        rf_ttm = calc_annualized_volatility(hist, hist.index[-1])

                        ni_t_val = ni_t if not pd.isna(ni_t) else 0
                        eps_t = safe_div(ni_t_val, sh_t, 0)
                        bvps_t = safe_div(eq_t, sh_t, 0)
                        dps_t = safe_div(abs(div_t), sh_t, 0)
                        ebitda_t = op_t + da_t
                        cogs_t = (rev_t - gp_t) if gp_t else rev_t

                        gpm_t = safe_div(gp_t, rev_t, 0) * 100
                        opm_t = safe_div(op_t, rev_t, 0) * 100
                        npm_t = safe_div(ni_t_val, rev_t, 0) * 100
                        roa_t = safe_div(ni_t_val, ass_t, 0) * 100
                        dar_t = safe_div(lia_t, ass_t, 0)

                        if eq_t > 0:
                            roe_t = safe_div(ni_t_val, eq_t, np.nan) * 100
                            der_t = safe_div(lia_t, eq_t, np.nan)
                        elif eq_t <= 0 and (lia_t > 0 or ni_t_val < 0):
                            roe_t = -999.0
                            der_t = 999.0
                        else:
                            roe_t = np.nan
                            der_t = np.nan

                        cr_t = safe_div(ca_t, cl_t, np.nan)
                        inv_to_t = safe_div(cogs_t, inv_t, np.nan) if inv_t else np.nan
                        rec_to_t = safe_div(rev_t, rec_t, np.nan) if rec_t else np.nan
                        at_t = safe_div(rev_t, ass_t, 0)
                        intcov_t = safe_div(op_t, int_t, np.nan) if int_t else np.nan
                        dyld_t = safe_div(dps_t, price_t, 0) * 100
                        per_t = safe_div(price_t, eps_t, np.nan) if eps_t > 0 else np.nan
                        pbv_t = safe_div(price_t, bvps_t, np.nan) if bvps_t > 0 else np.nan

                        fcf_ttm_v = (ocf_t + capx_t) if not pd.isna(ocf_t) else np.nan
                        fcf_ni_t = (
                            safe_div(fcf_ttm_v, ni_t_val, np.nan)
                            if not pd.isna(fcf_ttm_v) and ni_t_val > 0
                            else np.nan
                        )

                        net_debt_t = debt_t - cash_t
                        nd_ebitda_t = (
                            safe_div(net_debt_t, ebitda_t, np.nan)
                            if ebitda_t and ebitda_t > 0
                            else np.nan
                        )

                        rev_series_t = revenue_a.dropna()
                        rev_series_t.index = [d.year for d in rev_series_t.index]
                        rev_series_t = rev_series_t[rev_series_t > 0].sort_index()
                        cur_yr = datetime.now().year
                        rev_3ago = rev_series_t.get(cur_yr - 3, rev_series_t.get(cur_yr - 4, np.nan))
                        rev_cagr_t = (
                            (safe_div(rev_t, rev_3ago) ** (1 / 3) - 1) * 100
                            if rev_t > 0 and not pd.isna(rev_3ago) and rev_3ago > 0
                            else np.nan
                        )

                        ni_ser_t = net_income_a.dropna()
                        ni_ser_t.index = [d.year for d in ni_ser_t.index]
                        sh_ser_t = shares_a.dropna()
                        sh_ser_t.index = [d.year for d in sh_ser_t.index]
                        eps_3ago_ni = ni_ser_t.get(cur_yr - 3, ni_ser_t.get(cur_yr - 4, np.nan))
                        eps_3ago_sh = sh_ser_t.get(cur_yr - 3, sh_ser_t.get(cur_yr - 4, sh_t))
                        eps_3ago = safe_div(eps_3ago_ni, eps_3ago_sh, np.nan)
                        eps_cagr_t = (
                            (safe_div(eps_t, eps_3ago) ** (1 / 3) - 1) * 100
                            if eps_t > 0 and not pd.isna(eps_3ago) and eps_3ago > 0
                            else np.nan
                        )

                        dio_t = safe_div(inv_t, cogs_t, np.nan) * 365 if inv_t and cogs_t else np.nan
                        dso_t = safe_div(rec_t, rev_t, np.nan) * 365 if rec_t and rev_t else np.nan
                        dpo_t = safe_div(pay_t, cogs_t, np.nan) * 365 if pay_t and cogs_t else np.nan
                        ccc_t = (
                            (dio_t + dso_t - dpo_t)
                            if not any(pd.isna(x) for x in [dio_t, dso_t, dpo_t])
                            else np.nan
                        )

                        mkt_cap_t = price_t * sh_t if price_t and sh_t else np.nan
                        ev_actual_t = (mkt_cap_t + debt_t - cash_t) if not pd.isna(mkt_cap_t) else np.nan
                        ev_ebitda_t_s = (
                            safe_div(ev_actual_t, ebitda_t, np.nan)
                            if ebitda_t and ebitda_t > 0
                            else np.nan
                        )

                        data_row_t = {
                            "GPM %": gpm_t,
                            "OPM %": opm_t,
                            "NPM %": npm_t,
                            "ROE %": roe_t,
                            "ROA %": roa_t,
                            "DER (x)": der_t,
                            "DAR (x)": dar_t,
                            "Interest_Coverage": intcov_t,
                            "Risk Factor": rf_ttm,
                            "Asset Turnover (x)": at_t,
                            "PER (x)": per_t,
                            "PBV (x)": pbv_t,
                            "Dividend Yield %": dyld_t,
                            "Current Ratio (x)": cr_t,
                            "Inventory Turnover": inv_to_t,
                            "Receivables TO": rec_to_t,
                            "FCF_to_NI": fcf_ni_t,
                            "NetDebt_EBITDA": nd_ebitda_t,
                            "Revenue_CAGR3": rev_cagr_t,
                            "EPS_CAGR3": eps_cagr_t,
                            "CCC": ccc_t,
                            "EV_EBITDA_score_input": ev_ebitda_t_s,
                        }

                        score_t, comp_t = calc_fundamental_score(
                            data_row_t, stock_type, sector=sector
                        )

                        fcf_all_t = fcf_a.copy()
                        if not pd.isna(fcf_ttm_v) and fcf_ttm_v > 0:
                            fcf_all_t[cur_yr] = fcf_ttm_v

                        g_val_t, g_k_t = (
                            calc_graham_value(eps_t, bvps_t, sector, industry)
                            if valid_methods["graham"]
                            else (np.nan, np.nan)
                        )
                        d_val_t, d_w_t, d_c_t = (
                            calc_dcf_value(
                                fcf_all_t, sh_t, beta, debt_t, cash_t,
                                revenue_total=rev_t, sector=sector,
                            )
                            if valid_methods["dcf"]
                            else (np.nan, np.nan, np.nan)
                        )
                        ev_val_t, ev_m_t = (
                            calc_ev_ebitda_value(ebitda_t, debt_t, cash_t, sh_t, sector)
                            if valid_methods["ev_ebitda"]
                            else (np.nan, np.nan)
                        )

                        fair_t = calc_weighted_fair_value(g_val_t, d_val_t, ev_val_t)
                        up_t = (
                            safe_div(fair_t - price_t, price_t) * 100
                            if not pd.isna(fair_t)
                            else np.nan
                        )
                        mos_t = (
                            safe_div(fair_t - price_t, fair_t) * 100
                            if not pd.isna(fair_t) and fair_t > 0
                            else np.nan
                        )
                        dcf_method_label_t = "EV/Sales" if isinstance(d_c_t, str) else "DCF"

                        all_valuation.append({
                            "Ticker": ticker,
                            "IDX_Sector": idx_sector,
                            "Sector (Yahoo)": sector,
                            "Industry (Yahoo)": industry,
                            "Stock_Type": stock_type,
                            "Year": "TTM",
                            "Price": round(price_t, 2),
                            "Beta": round(beta, 2),
                            "WACC (%)": round(d_w_t * 100, 2) if not pd.isna(d_w_t) else np.nan,
                            "Graham_K": round(g_k_t, 4) if not pd.isna(g_k_t) else np.nan,
                            "Graham_Value": round(g_val_t, 2) if not pd.isna(g_val_t) else np.nan,
                            "Graham_Signal": get_signal(price_t, g_val_t),
                            "DCF_Method": dcf_method_label_t,
                            "DCF_FCF_CAGR (%)": (
                                fmt_cagr(d_c_t) if dcf_method_label_t == "DCF" else np.nan
                            ),
                            "EV_Sales_Multiple": (
                                EV_SALES_TARGETS.get(sector, EV_SALES_DEFAULT)
                                if dcf_method_label_t == "EV/Sales"
                                else np.nan
                            ),
                            "DCF_Value": round(d_val_t, 2) if not pd.isna(d_val_t) else np.nan,
                            "DCF_Signal": get_signal(price_t, d_val_t),
                            "EV_EBITDA_Multiple": round(ev_m_t, 1) if not pd.isna(ev_m_t) else np.nan,
                            "EV_EBITDA_Value": round(ev_val_t, 2) if not pd.isna(ev_val_t) else np.nan,
                            "EV_EBITDA_Signal": get_signal(price_t, ev_val_t),
                            "Fair_Value": round(fair_t, 2) if not pd.isna(fair_t) else np.nan,
                            "Upside_Pct (%)": round(up_t, 2) if not pd.isna(up_t) else np.nan,
                            "Margin_of_Safety (%)": round(mos_t, 2) if not pd.isna(mos_t) else np.nan,
                            "Final_Signal": get_signal(price_t, fair_t),
                            "Funda_Score": round(score_t, 2) if not pd.isna(score_t) else np.nan,
                            "Funda_Label": score_label(score_t),
                        })

                        detail_ttm = {
                            "Ticker": ticker,
                            "IDX_Sector": idx_sector,
                            "Sector": sector,
                            "Industry": industry,
                            "Stock_Type": stock_type,
                            "Year": "TTM",
                            "Price": round(price_t, 2),
                            "Funda_Score": round(score_t, 2) if not pd.isna(score_t) else np.nan,
                            "Funda_Label": score_label(score_t),
                        }
                        for lbl, c in comp_t.items():
                            raw = c["raw"]
                            detail_ttm[f"{lbl} | Raw"] = round(raw, 4) if not pd.isna(raw) else np.nan
                            detail_ttm[f"{lbl} | Skor(1-5)"] = c["skor_1to5"]
                            detail_ttm[f"{lbl} | Bobot"] = c["bobot"]
                            detail_ttm[f"{lbl} | Kontribusi"] = round(c["kontribusi"], 4)
                        all_details.append(detail_ttm)

                except Exception as e_ttm:
                    print(f"[TTM err: {e_ttm}]", end=" ")

            print("✅")
            time.sleep(sleep_sec)

        except Exception as e:
            print(f"❌ Error: {e}")
            skipped_count += 1
            time.sleep(sleep_sec)

    print(f"\n📌 Ringkasan Fetch: {len(hist_cache)} emiten sukses, {skipped_count} dilewati.")
    return all_valuation, all_details, hist_cache