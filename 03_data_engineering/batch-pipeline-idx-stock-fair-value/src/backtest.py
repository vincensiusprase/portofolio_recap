"""Post-filing backtest engine with total-return drawdown, liquidity, and IHSG alpha."""

import numpy as np
import pandas as pd

from src.config import LIQUIDITY_MIN_ADV_IDR, MIN_PRICE_IDR
from src.valuation import get_signal, safe_div


def get_trading_day(hist_df: pd.DataFrame, target_date: pd.Timestamp):
    future = hist_df[hist_df.index >= target_date]
    if future.empty:
        return None, None
    return future.index[0], future.iloc[0]


def calc_vwap_first_week(hist_df: pd.DataFrame, start_date: pd.Timestamp, price_col: str = "Close") -> float:
    """Calculate 5-trading-day VWAP starting from start_date."""
    week = hist_df[hist_df.index >= start_date].head(5)
    if week.empty or price_col not in week.columns:
        return np.nan
    if "Volume" in week.columns and week["Volume"].sum() > 0:
        vwap = (week[price_col] * week["Volume"]).sum() / week["Volume"].sum()
    else:
        vwap = week[price_col].mean()
    return round(float(vwap), 2)


def _calc_entry_adv(hist_df: pd.DataFrame, entry_date: pd.Timestamp, lookback: int = 20) -> float:
    if "Volume" not in hist_df.columns:
        return np.nan
    sub = hist_df[hist_df.index <= entry_date].tail(lookback)
    if sub.empty:
        return np.nan
    turnover = (sub["Close"] * sub["Volume"]).dropna()
    return float(turnover.mean()) if not turnover.empty else np.nan


def _calc_ihsg_return(ihsg_df: pd.DataFrame | None, start_date: pd.Timestamp, end_date: pd.Timestamp) -> float:
    if ihsg_df is None or ihsg_df.empty:
        return np.nan
    col = "Adj Close" if "Adj Close" in ihsg_df.columns else "Close"
    sub = ihsg_df[(ihsg_df.index >= start_date) & (ihsg_df.index <= end_date)][col].dropna()
    if len(sub) < 2 or sub.iloc[0] <= 0:
        return np.nan
    return round(float((sub.iloc[-1] - sub.iloc[0]) / sub.iloc[0] * 100.0), 2)


def run_backtest(df_val: pd.DataFrame, hist_cache: dict) -> pd.DataFrame:
    """Evaluate T+1 April-to-December backtest performance for each annual valuation row."""
    bt_cols = [
        "BT_Entry_Price",
        "BT_Entry_Date",
        "BT_Entry_ADV_IDR",
        "BT_Is_Liquid",
        "BT_Entry_Upside (%)",
        "BT_Entry_Signal",
        "BT_High_Price",
        "BT_High_Date",
        "BT_Low_Price",
        "BT_Low_Date",
        "BT_Close_Price",
        "BT_Close_Date",
        "BT_Return_to_High (%)",
        "BT_Return_to_Close (%)",
        "BT_Max_Drawdown (%)",
        "BT_IHSG_Return (%)",
        "BT_Alpha (%)",
        "BT_Data_Status",
    ]

    ihsg_df = hist_cache.get("__IHSG__")
    results = []
    today = pd.Timestamp.today().normalize()

    for _, row in df_val.iterrows():
        rec = {c: np.nan for c in bt_cols}
        rec["BT_Data_Status"] = "N/A"
        rec["BT_Entry_Signal"] = "N/A"
        rec["BT_Is_Liquid"] = False

        year = str(row["Year"])
        if year == "TTM":
            rec["BT_Data_Status"] = "SKIP_TTM"
            results.append(rec)
            continue

        try:
            yr = int(year)
        except Exception:
            results.append(rec)
            continue

        window_start = pd.Timestamp(yr + 1, 4, 1)
        window_end = pd.Timestamp(yr + 1, 12, 31)

        if window_start > today:
            rec["BT_Data_Status"] = "FUTURE"
            results.append(rec)
            continue

        h = hist_cache.get(row["Ticker"])
        if h is None or h.empty:
            rec["BT_Data_Status"] = "NO_DATA"
            results.append(rec)
            continue

        window_data = h[(h.index >= window_start) & (h.index <= window_end)]
        if window_data.empty:
            rec["BT_Data_Status"] = "NO_WINDOW_DATA"
            results.append(rec)
            continue

        is_partial = window_end > today

        # Harga nominal (Close tanpa dividend-adjust) untuk entry vs Fair_Value agar apples-to-apples
        entry_price = calc_vwap_first_week(h, window_start, price_col="Close")
        first_day, _ = get_trading_day(h, window_start)
        rec["BT_Entry_Price"] = entry_price
        rec["BT_Entry_Date"] = first_day.strftime("%Y-%m-%d") if first_day is not None else np.nan

        if pd.isna(entry_price) or entry_price <= 0 or first_day is None:
            rec["BT_Data_Status"] = "NO_ENTRY"
            results.append(rec)
            continue

        entry_adv = _calc_entry_adv(h, first_day)
        rec["BT_Entry_ADV_IDR"] = round(entry_adv, 2) if not pd.isna(entry_adv) else np.nan
        rec["BT_Is_Liquid"] = bool(
            entry_price > MIN_PRICE_IDR
            and not pd.isna(entry_adv)
            and entry_adv >= LIQUIDITY_MIN_ADV_IDR
        )

        # Evaluasi ulang sinyal pada harga entry aktual April T+1 (bebas look-ahead bias)
        fair_val = row.get("Fair_Value", np.nan)
        if not pd.isna(fair_val) and fair_val > 0:
            rec["BT_Entry_Upside (%)"] = round(
                safe_div(fair_val - entry_price, entry_price) * 100.0, 2
            )
            rec["BT_Entry_Signal"] = get_signal(entry_price, fair_val)

        # Total Return (Adj Close) untuk mengukur performa & peak-to-trough max drawdown
        tr_col = "Adj Close" if "Adj Close" in window_data.columns else "Close"
        adj_entry = calc_vwap_first_week(h, window_start, price_col=tr_col)
        if pd.isna(adj_entry) or adj_entry <= 0:
            adj_entry = entry_price

        high_idx = window_data[tr_col].idxmax()
        high_price_nom = round(float(window_data.loc[high_idx, "Close"]), 2)
        high_tr = float(window_data[tr_col].max())
        rec["BT_High_Price"] = high_price_nom
        rec["BT_High_Date"] = high_idx.strftime("%Y-%m-%d")

        low_idx = window_data[tr_col].idxmin()
        low_price_nom = round(float(window_data.loc[low_idx, "Close"]), 2)
        rec["BT_Low_Price"] = low_price_nom
        rec["BT_Low_Date"] = low_idx.strftime("%Y-%m-%d")

        close_date = window_data.index[-1]
        close_price_nom = round(float(window_data["Close"].iloc[-1]), 2)
        close_tr = float(window_data[tr_col].iloc[-1])
        rec["BT_Close_Price"] = close_price_nom
        rec["BT_Close_Date"] = close_date.strftime("%Y-%m-%d")

        def pct(end: float, start: float) -> float:
            if pd.isna(start) or start == 0:
                return np.nan
            return round((end - start) / start * 100.0, 2)

        ret_high = pct(high_tr, adj_entry)
        ret_close = pct(close_tr, adj_entry)
        rec["BT_Return_to_High (%)"] = ret_high
        rec["BT_Return_to_Close (%)"] = ret_close

        # Peak-to-trough max drawdown sepanjang window
        tr_series = pd.concat([pd.Series([adj_entry]), window_data[tr_col].reset_index(drop=True)])
        drawdown_series = (tr_series / tr_series.cummax() - 1.0) * 100.0
        rec["BT_Max_Drawdown (%)"] = round(float(drawdown_series.min()), 2)

        ihsg_ret = _calc_ihsg_return(ihsg_df, first_day, close_date)
        rec["BT_IHSG_Return (%)"] = ihsg_ret
        if not pd.isna(ret_close) and not pd.isna(ihsg_ret):
            rec["BT_Alpha (%)"] = round(ret_close - ihsg_ret, 2)

        rec["BT_Data_Status"] = "PARTIAL" if is_partial else "COMPLETE"
        results.append(rec)

    return pd.DataFrame(results, index=df_val.index)
