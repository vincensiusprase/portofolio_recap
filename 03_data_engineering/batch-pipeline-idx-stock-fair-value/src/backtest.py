import numpy as np
import pandas as pd
from src.valuation import get_signal, safe_div


def get_trading_day(hist_df: pd.DataFrame, target_date: pd.Timestamp):
    future = hist_df[hist_df.index >= target_date]
    if future.empty:
        return None, None
    return future.index[0], future.iloc[0]


def calc_vwap_first_week(hist_df: pd.DataFrame, start_date: pd.Timestamp) -> float:
    week = hist_df[hist_df.index >= start_date].head(5)
    if week.empty:
        return np.nan
    if "Volume" in week.columns and week["Volume"].sum() > 0:
        vwap = (week["Close"] * week["Volume"]).sum() / week["Volume"].sum()
    else:
        vwap = week["Close"].mean()
    return round(float(vwap), 2)


def run_backtest(df_val: pd.DataFrame, hist_cache: dict) -> pd.DataFrame:
    bt_cols = [
        "BT_Entry_Price",
        "BT_Entry_Date",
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
        "BT_Data_Status",
    ]

    results = []
    today = pd.Timestamp.today().normalize()

    for _, row in df_val.iterrows():
        rec = {c: np.nan for c in bt_cols}
        rec["BT_Data_Status"] = "N/A"
        rec["BT_Entry_Signal"] = "N/A"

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

        entry_price = calc_vwap_first_week(h, window_start)
        first_day, _ = get_trading_day(h, window_start)
        rec["BT_Entry_Price"] = entry_price
        rec["BT_Entry_Date"] = first_day.strftime("%Y-%m-%d") if first_day is not None else np.nan

        if pd.isna(entry_price) or entry_price <= 0:
            rec["BT_Data_Status"] = "NO_ENTRY"
            results.append(rec)
            continue

        # Evaluasi ulang sinyal pada harga entry aktual April T+1 (bebas look-ahead bias)
        fair_val = row.get("Fair_Value", np.nan)
        if not pd.isna(fair_val) and fair_val > 0:
            rec["BT_Entry_Upside (%)"] = round(
                safe_div(fair_val - entry_price, entry_price) * 100, 2
            )
            rec["BT_Entry_Signal"] = get_signal(entry_price, fair_val)

        high_idx = window_data["Close"].idxmax()
        high_price = float(window_data["Close"].max())
        rec["BT_High_Price"] = round(high_price, 2)
        rec["BT_High_Date"] = high_idx.strftime("%Y-%m-%d")

        low_idx = window_data["Close"].idxmin()
        low_price = float(window_data["Close"].min())
        rec["BT_Low_Price"] = round(low_price, 2)
        rec["BT_Low_Date"] = low_idx.strftime("%Y-%m-%d")

        close_price = float(window_data["Close"].iloc[-1])
        close_date = window_data.index[-1]
        rec["BT_Close_Price"] = round(close_price, 2)
        rec["BT_Close_Date"] = close_date.strftime("%Y-%m-%d")

        def pct(end: float, start: float) -> float:
            if pd.isna(start) or start == 0:
                return np.nan
            return round((end - start) / start * 100, 2)

        rec["BT_Return_to_High (%)"] = pct(high_price, entry_price)
        rec["BT_Return_to_Close (%)"] = pct(close_price, entry_price)
        rec["BT_Max_Drawdown (%)"] = min(0.0, pct(low_price, entry_price))
        rec["BT_Data_Status"] = "PARTIAL" if is_partial else "COMPLETE"

        results.append(rec)

    return pd.DataFrame(results, index=df_val.index)