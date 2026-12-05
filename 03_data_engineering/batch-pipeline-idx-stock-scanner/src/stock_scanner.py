import argparse
import json
import os
import warnings
from datetime import datetime

import numpy as np
import pandas as pd
import pytz
import yfinance as yf
from dotenv import load_dotenv
from google.api_core.exceptions import NotFound
from google.cloud import bigquery
from google.oauth2 import service_account

from src.sectors import SECTOR_CONFIG

# Load environment variables from .env file
load_dotenv()

warnings.filterwarnings("ignore")

GCP_PROJECT_ID = os.environ.get("GCP_PROJECT_ID")
BQ_DATASET_ID = os.environ.get("BQ_DATASET_ID")
BQ_TABLE_NAME = os.environ.get("BQ_TABLE_NAME")
WIB_TZ = pytz.timezone("Asia/Jakarta")

UT_KEY_VALUE = 3.0
UT_ATR_PERIOD = 10
ST_ATR_PERIOD = 10
ST_MULTIPLIER = 3.0
ST_CHANGE_ATR = True
WT_N1 = 10
WT_N2 = 21
INTERNAL_SWING_LENGTH = 5
SWING_LENGTH = 50
OB_FILTER_ATR_PERIOD = 200
ATR_PERIOD_TP = 14
ATR_MULTIPLIER_TP = 2.0

# Filter likuiditas pra-eksekusi (nilai transaksi dalam IDR, harga IDX dalam IDR).
# Minimal harga 60.0 untuk menghindari saham papan pemantauan khusus / FCA (< Rp50).
LIQUIDITY_MIN_MEDIAN_TURNOVER_5D = 1_000_000_000.0
LIQUIDITY_MIN_PRICE = 60.0
LIQUIDITY_MAX_STALE_DAYS = 5
LIQUIDITY_LIMIT_MOVE_PCT = 0.20
LIQUIDITY_MAX_LIMIT_MOVE_DAYS_20D = 3

# Parameter risiko internal untuk pembobotan skor (tidak menambah kolom output)
MAX_SL_TOLERANCE_PCT = 10.0

BQ_SCHEMA = [
    {"name": "scan_date", "type": "DATE", "mode": "REQUIRED"},
    {"name": "created_at", "type": "TIMESTAMP", "mode": "REQUIRED"},
    {"name": "sector", "type": "STRING", "mode": "NULLABLE"},
    {"name": "ticker", "type": "STRING", "mode": "NULLABLE"},
    {"name": "supertrend_trend", "type": "STRING", "mode": "NULLABLE"},
    {"name": "wave_trend", "type": "STRING", "mode": "NULLABLE"},
    {"name": "structure_bias", "type": "STRING", "mode": "NULLABLE"},
    {"name": "price_today", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "supertrend_line", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "ut_bot_stop", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "wt1", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "wt2", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "wt_delta", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "price_zone", "type": "STRING", "mode": "NULLABLE"},
    {"name": "swing_high_type", "type": "STRING", "mode": "NULLABLE"},
    {"name": "swing_high_price", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "swing_low_type", "type": "STRING", "mode": "NULLABLE"},
    {"name": "swing_low_price", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "premium_top", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "premium_bottom", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "equilibrium", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "discount_top", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "discount_bottom", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "smc_status", "type": "STRING", "mode": "NULLABLE"},
    {"name": "wt_cross", "type": "STRING", "mode": "NULLABLE"},
    {"name": "ut_bot_signal", "type": "STRING", "mode": "NULLABLE"},
    {"name": "supertrend_cross_age", "type": "INTEGER", "mode": "NULLABLE"},
    {"name": "ut_bot_cross_age", "type": "INTEGER", "mode": "NULLABLE"},
    {"name": "wt_cross_age", "type": "INTEGER", "mode": "NULLABLE"},
    {"name": "tp1_equilibrium", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "tp2_premium", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bull_int_ob_low", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bull_int_ob_high", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bear_int_ob_low", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bear_int_ob_high", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bull_sw_ob_low", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bull_sw_ob_high", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bear_sw_ob_low", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "bear_sw_ob_high", "type": "FLOAT", "mode": "NULLABLE"},
    {"name": "score", "type": "INTEGER", "mode": "NULLABLE"},
    {"name": "action", "type": "STRING", "mode": "NULLABLE"},
    {"name": "confidence", "type": "STRING", "mode": "NULLABLE"},
]


def get_bq_client():
    """Return BigQuery client using env var or ADC."""
    creds_json = os.environ.get("GCP_SA_KEY")
    if creds_json:
        credentials = service_account.Credentials.from_service_account_info(json.loads(creds_json))
        return bigquery.Client(credentials=credentials, project=GCP_PROJECT_ID)
    return bigquery.Client(project=GCP_PROJECT_ID)


def ensure_bq_table(client, dataset_id, table_name):
    dataset_ref = client.dataset(dataset_id)
    table_ref = dataset_ref.table(table_name)
    try:
        client.get_table(table_ref)
        return
    except NotFound:
        schema = [bigquery.SchemaField(field["name"], field["type"], mode=field["mode"]) for field in BQ_SCHEMA]
        table = bigquery.Table(table_ref, schema=schema)
        client.create_table(table, exists_ok=True)
        print(f"✅ Tabel baru dibuat: {GCP_PROJECT_ID}.{dataset_id}.{table_name}")


def normalize_column_names(df_data):
    if df_data.empty:
        return df_data
    normalized = df_data.copy()
    normalized.columns = (
        normalized.columns.str.strip()
        .str.replace(" ", "_")
        .str.replace("(", "")
        .str.replace(")", "")
        .str.replace("/", "_")
        .str.replace("-", "_")
        .str.lower()
    )
    return normalized


def remove_duplicate_rows_for_date(client, df_data, dataset_id, table_name):
    if df_data.empty or "scan_date" not in df_data.columns or "ticker" not in df_data.columns:
        return df_data

    df_data = df_data.copy()
    df_data["scan_date"] = pd.to_datetime(df_data["scan_date"], errors="coerce").dt.date
    target_date = df_data["scan_date"].dropna().min()
    if pd.isna(target_date):
        return df_data

    table_id = f"{GCP_PROJECT_ID}.{dataset_id}.{table_name}"
    query = (
        f"SELECT DISTINCT scan_date, ticker FROM `{table_id}` "
        "WHERE scan_date = @scan_date"
    )
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("scan_date", "DATE", target_date)]
    )

    rows = client.query(query, job_config=job_config).result()
    existing_keys = {(row.scan_date.isoformat(), row.ticker) for row in rows}

    def is_duplicate(row):
        return (row["scan_date"].isoformat(), row["ticker"]) in existing_keys

    filtered = df_data[~df_data.apply(is_duplicate, axis=1)]
    if filtered.empty:
        print(f"ℹ️ Tidak ada row baru untuk tanggal {target_date.isoformat()} di {table_id}")
    return filtered


def save_to_bigquery(df_data, dataset_id, table_name):
    if df_data.empty:
        print("⚠️ Tidak ada data untuk diunggah ke BigQuery.")
        return

    client = get_bq_client()
    ensure_bq_table(client, dataset_id, table_name)
    table_id = f"{GCP_PROJECT_ID}.{dataset_id}.{table_name}"

    df_data = normalize_column_names(df_data)
    schema_columns = [field["name"] for field in BQ_SCHEMA]
    existing_cols = [col for col in schema_columns if col in df_data.columns]
    df_data = df_data[existing_cols].copy()

    if "scan_date" in df_data.columns:
        df_data["scan_date"] = pd.to_datetime(df_data["scan_date"], errors="coerce").dt.date
    if "created_at" in df_data.columns:
        created = pd.to_datetime(df_data["created_at"], errors="coerce")
        if created.dt.tz is None:
            created = created.dt.tz_localize(WIB_TZ)
        else:
            created = created.dt.tz_convert(WIB_TZ)
        df_data["created_at"] = created

    df_data = remove_duplicate_rows_for_date(client, df_data, dataset_id, table_name)
    if df_data.empty:
        return

    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
        schema=[bigquery.SchemaField(field["name"], field["type"], mode=field["mode"]) for field in BQ_SCHEMA],
    )

    try:
        job = client.load_table_from_dataframe(df_data, table_id, job_config=job_config)
        job.result()
        print(f"✅ Sukses menambahkan {len(df_data)} baris data ke BigQuery: {table_id}")
    except Exception as exc:
        print(f"❌ Gagal mengunggah data ke BigQuery: {exc}")
        raise


def calc_rma_atr(df, period):
    """Wilder's RMA ATR matching Pine Script ta.atr(period)."""
    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift(1)).abs()
    lc = (df["Low"] - df["Close"].shift(1)).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def calculate_ut_bot(df, key_value=UT_KEY_VALUE, atr_period=UT_ATR_PERIOD):
    """UT Bot Alerts: ATR trailing stop + crossover Buy/Sell signals."""
    src = df["Close"].to_numpy(dtype=float)
    x_atr = calc_rma_atr(df, atr_period).to_numpy(dtype=float)
    n_loss = key_value * x_atr
    n = len(src)

    trailing_stop = np.zeros(n, dtype=float)
    pos = np.zeros(n, dtype=int)
    ut_signal = np.zeros(n, dtype=int)

    for i in range(n):
        prev_stop = trailing_stop[i - 1] if i > 0 else 0.0
        prev_src = src[i - 1] if i > 0 else src[0]

        if src[i] > prev_stop and prev_src > prev_stop:
            trailing_stop[i] = max(prev_stop, src[i] - n_loss[i])
        elif src[i] < prev_stop and prev_src < prev_stop:
            trailing_stop[i] = min(prev_stop, src[i] + n_loss[i])
        elif src[i] > prev_stop:
            trailing_stop[i] = src[i] - n_loss[i]
        else:
            trailing_stop[i] = src[i] + n_loss[i]

        if i > 0:
            if prev_src < prev_stop and src[i] > prev_stop:
                pos[i] = 1
            elif prev_src > prev_stop and src[i] < prev_stop:
                pos[i] = -1
            else:
                pos[i] = pos[i - 1]

            above = prev_src <= prev_stop and src[i] > trailing_stop[i]
            below = prev_src >= prev_stop and src[i] < trailing_stop[i]
            if src[i] > trailing_stop[i] and above:
                ut_signal[i] = 1
            elif src[i] < trailing_stop[i] and below:
                ut_signal[i] = -1

    df["UT_Stop"] = trailing_stop
    df["UT_Pos"] = pos
    df["UT_Signal"] = ut_signal
    return df


def calculate_supertrend(df, periods=ST_ATR_PERIOD, multiplier=ST_MULTIPLIER, change_atr=ST_CHANGE_ATR):
    """Supertrend using hl2 source and Wilder RMA (or SMA) ATR."""
    src = ((df["High"] + df["Low"]) / 2.0).to_numpy(dtype=float)
    closes = df["Close"].to_numpy(dtype=float)
    atr = (calc_rma_atr(df, periods) if change_atr else calc_atr(df, periods)).to_numpy(dtype=float)
    n = len(df)

    up = np.zeros(n, dtype=float)
    dn = np.zeros(n, dtype=float)
    trend = np.ones(n, dtype=int)
    st_line = np.zeros(n, dtype=float)
    st_signal = np.zeros(n, dtype=int)

    for i in range(n):
        up_val = src[i] - multiplier * atr[i]
        dn_val = src[i] + multiplier * atr[i]

        if i > 0:
            up_prev = up[i - 1]
            dn_prev = dn[i - 1]
            up[i] = max(up_val, up_prev) if closes[i - 1] > up_prev else up_val
            dn[i] = min(dn_val, dn_prev) if closes[i - 1] < dn_prev else dn_val

            prev_trend = trend[i - 1]
            if prev_trend == -1 and closes[i] > dn_prev:
                trend[i] = 1
            elif prev_trend == 1 and closes[i] < up_prev:
                trend[i] = -1
            else:
                trend[i] = prev_trend

            if trend[i] == 1 and prev_trend == -1:
                st_signal[i] = 1
            elif trend[i] == -1 and prev_trend == 1:
                st_signal[i] = -1
        else:
            up[i] = up_val
            dn[i] = dn_val

        st_line[i] = up[i] if trend[i] == 1 else dn[i]

    df["ST_Trend"] = trend
    df["ST_Line"] = st_line
    df["ST_Signal"] = st_signal
    return df


def calculate_wavetrend(df, n1=10, n2=21):
    ap = (df["High"] + df["Low"] + df["Close"]) / 3
    esa = ap.ewm(span=n1, adjust=False).mean()
    d = (ap - esa).abs().ewm(span=n1, adjust=False).mean()
    ci = np.where(d != 0, (ap - esa) / (0.015 * d), 0)
    ci_series = pd.Series(ci, index=df.index)

    wt1 = ci_series.ewm(span=n2, adjust=False).mean()
    wt2 = wt1.rolling(window=4).mean()

    df["WT1"] = wt1
    df["WT2"] = wt2

    n = len(df)
    wt_cross_signal = np.zeros(n)
    wt1_arr = wt1.values
    wt2_arr = wt2.values

    for i in range(1, n):
        if wt1_arr[i - 1] <= wt2_arr[i - 1] and wt1_arr[i] > wt2_arr[i]:
            wt_cross_signal[i] = 1
        elif wt1_arr[i - 1] >= wt2_arr[i - 1] and wt1_arr[i] < wt2_arr[i]:
            wt_cross_signal[i] = -1

    df["WT_Cross_Signal"] = wt_cross_signal
    return df


def calc_atr(df, period):
    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift(1)).abs()
    lc = (df["Low"] - df["Close"].shift(1)).abs()
    tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    return tr.rolling(window=period, min_periods=1).mean()


def get_parsed_hl(df, atr_200):
    high_vol = (df["High"] - df["Low"]) >= (2.0 * atr_200)
    parsed_high = np.where(high_vol, df["Low"], df["High"])
    parsed_low = np.where(high_vol, df["High"], df["Low"])
    return pd.Series(parsed_high, index=df.index), pd.Series(parsed_low, index=df.index)


def calculate_leg(df, size):
    high = df["High"].to_numpy()
    low = df["Low"].to_numpy()
    leg = np.zeros(len(df), dtype=int)
    curr_leg = 0

    for i in range(size, len(df)):
        prev_high_window = high[max(0, i - size): i]
        prev_low_window = low[max(0, i - size): i]

        if len(prev_high_window) > 0 and high[i] > np.max(prev_high_window):
            curr_leg = 0
        elif len(prev_low_window) > 0 and low[i] < np.min(prev_low_window):
            curr_leg = 1

        leg[i] = curr_leg

    return pd.Series(leg, index=df.index)


def get_swing_points(df, length):
    leg = calculate_leg(df, length)
    swing_high = pd.Series(False, index=df.index)
    swing_low = pd.Series(False, index=df.index)

    for i in range(1, len(df)):
        prev_leg = leg.iloc[i - 1]
        curr_leg = leg.iloc[i]
        if prev_leg != curr_leg:
            if curr_leg == 1:
                swing_low.iloc[i] = True
            else:
                swing_high.iloc[i] = True

    return swing_high, swing_low


def calculate_swing_strength(df, length=SWING_LENGTH):
    highs = df["High"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)
    closes = df["Close"].to_numpy(dtype=float)

    leg = 0
    swing_high = None
    swing_low = None
    high_crossed = False
    low_crossed = False
    swing_bias = 0
    trailing_top = None
    trailing_bottom = None

    for i in range(len(df)):
        if trailing_top is not None and np.isfinite(highs[i]):
            trailing_top = max(trailing_top, highs[i])
        if trailing_bottom is not None and np.isfinite(lows[i]):
            trailing_bottom = min(trailing_bottom, lows[i])

        if i >= length:
            pivot_idx = i - length
            window_high = highs[pivot_idx + 1:i + 1]
            window_low = lows[pivot_idx + 1:i + 1]
            next_leg = leg

            if (
                np.isfinite(highs[pivot_idx])
                and np.isfinite(window_high).all()
                and highs[pivot_idx] > np.max(window_high)
            ):
                next_leg = 0
            elif (
                np.isfinite(lows[pivot_idx])
                and np.isfinite(window_low).all()
                and lows[pivot_idx] < np.min(window_low)
            ):
                next_leg = 1

            if next_leg != leg:
                leg = next_leg
                if leg == 1:
                    swing_low = lows[pivot_idx]
                    low_crossed = False
                    trailing_bottom = swing_low
                else:
                    swing_high = highs[pivot_idx]
                    high_crossed = False
                    trailing_top = swing_high

        if i == 0 or not np.isfinite(closes[i - 1]) or not np.isfinite(closes[i]):
            continue

        if swing_high is not None and not high_crossed:
            if closes[i - 1] <= swing_high and closes[i] > swing_high:
                high_crossed = True
                swing_bias = 1

        if swing_low is not None and not low_crossed:
            if closes[i - 1] >= swing_low and closes[i] < swing_low:
                low_crossed = True
                swing_bias = -1

    return {
        "swing_high_type": "Strong High" if swing_bias == -1 else "Weak High",
        "swing_high_price": trailing_top if trailing_top is not None else np.nan,
        "swing_low_type": "Strong Low" if swing_bias == 1 else "Weak Low",
        "swing_low_price": trailing_bottom if trailing_bottom is not None else np.nan,
    }


def detect_structure_and_ob(df, parsed_high, parsed_low, swing_high, swing_low):
    closes, highs, lows = df["Close"].to_numpy(), df["High"].to_numpy(), df["Low"].to_numpy()
    ph_arr, pl_arr = parsed_high.to_numpy(), parsed_low.to_numpy()
    n = len(df)

    last_sh_price, last_sh_idx = np.nan, -1
    last_sl_price, last_sl_idx = np.nan, -1
    sh_crossed, sl_crossed = False, False
    order_blocks = []

    for i in range(1, n):
        if swing_high.iloc[i]:
            last_sh_price, last_sh_idx, sh_crossed = highs[i], i, False
        if swing_low.iloc[i]:
            last_sl_price, last_sl_idx, sl_crossed = lows[i], i, False

        if not np.isnan(last_sh_price) and closes[i] > last_sh_price and not sh_crossed and last_sh_idx >= 0 and i > last_sh_idx:
            sh_crossed = True
            segment = pl_arr[last_sh_idx:i + 1]
            if segment.size > 0:
                ob_idx = last_sh_idx + int(np.argmin(segment))
                order_blocks.append({
                    "type": "Bullish",
                    "ob_high": float(ph_arr[ob_idx]),
                    "ob_low": float(pl_arr[ob_idx]),
                    "ob_idx": int(ob_idx),
                    "active": True,
                })

        if not np.isnan(last_sl_price) and closes[i] < last_sl_price and not sl_crossed and last_sl_idx >= 0 and i > last_sl_idx:
            sl_crossed = True
            segment = ph_arr[last_sl_idx:i + 1]
            if segment.size > 0:
                ob_idx = last_sl_idx + int(np.argmax(segment))
                order_blocks.append({
                    "type": "Bearish",
                    "ob_high": float(ph_arr[ob_idx]),
                    "ob_low": float(pl_arr[ob_idx]),
                    "ob_idx": int(ob_idx),
                    "active": True,
                })

    for ob in order_blocks:
        start = ob["ob_idx"] + 1
        for j in range(start, n):
            if ob["type"] == "Bullish" and lows[j] < ob["ob_low"]:
                ob["active"] = False
                break
            if ob["type"] == "Bearish" and highs[j] > ob["ob_high"]:
                ob["active"] = False
                break

    return order_blocks


def detect_fvg(df):
    closes, opens, highs, lows = (
        df["Close"].to_numpy(),
        df["Open"].to_numpy(),
        df["High"].to_numpy(),
        df["Low"].to_numpy(),
    )
    n = len(df)
    fvg_list = []

    for i in range(2, n):
        if not np.isfinite(opens[i - 1]) or abs(opens[i - 1]) < 1e-9:
            continue

        bar_delta_percent = (closes[i - 1] - opens[i - 1]) / (opens[i - 1] * 100.0)
        recent_delta = np.abs(np.diff(closes[max(0, i - 20):i + 1]))
        threshold = float(np.mean(recent_delta) / 100.0) if len(recent_delta) > 0 else 0.0

        if lows[i] > highs[i - 2] and closes[i - 1] > highs[i - 2] and bar_delta_percent > threshold:
            fvg_list.append({
                "type": "Bullish",
                "top": float(max(lows[i], highs[i - 2])),
                "bottom": float(min(lows[i], highs[i - 2])),
                "idx": i,
                "active": True,
            })
        if highs[i] < lows[i - 2] and closes[i - 1] < lows[i - 2] and -bar_delta_percent > threshold:
            fvg_list.append({
                "type": "Bearish",
                "top": float(max(highs[i], lows[i - 2])),
                "bottom": float(min(highs[i], lows[i - 2])),
                "idx": i,
                "active": True,
            })

    for fvg in fvg_list:
        start = fvg["idx"] + 1
        for j in range(start, n):
            if fvg["type"] == "Bullish" and lows[j] < fvg["bottom"]:
                fvg["active"] = False
                break
            if fvg["type"] == "Bearish" and highs[j] > fvg["top"]:
                fvg["active"] = False
                break

    return fvg_list


def calculate_premium_discount_zones(df, trailing_top=None, trailing_bottom=None):
    if trailing_top is None or (isinstance(trailing_top, float) and np.isnan(trailing_top)):
        swing = calculate_swing_strength(df)
        trailing_top = swing["swing_high_price"]
        if trailing_bottom is None or (isinstance(trailing_bottom, float) and np.isnan(trailing_bottom)):
            trailing_bottom = swing["swing_low_price"]
    if trailing_bottom is None or (isinstance(trailing_bottom, float) and np.isnan(trailing_bottom)):
        trailing_bottom = calculate_swing_strength(df)["swing_low_price"]
    if trailing_top is None or (isinstance(trailing_top, float) and np.isnan(trailing_top)) or not np.isfinite(trailing_top):
        trailing_top = float(df["High"].cummax().iloc[-1])
    else:
        trailing_top = float(trailing_top)
    if trailing_bottom is None or (isinstance(trailing_bottom, float) and np.isnan(trailing_bottom)) or not np.isfinite(trailing_bottom):
        trailing_bottom = float(df["Low"].cummin().iloc[-1])
    else:
        trailing_bottom = float(trailing_bottom)

    rng = trailing_top - trailing_bottom
    return {
        "trailing_top": trailing_top,
        "trailing_bottom": trailing_bottom,
        "premium_top": trailing_top,
        "premium_bottom": trailing_bottom + 0.95 * rng,
        "eq_top": trailing_bottom + 0.525 * rng,
        "eq_bottom": trailing_bottom + 0.475 * rng,
        "equilibrium": trailing_bottom + 0.50 * rng,
        "discount_top": trailing_bottom + 0.05 * rng,
        "discount_bottom": trailing_bottom,
    }


def get_cross_age(df, signal_col, target=1):
    """Umur (bar) sejak cross terakhir bernilai `target`. None jika belum pernah."""
    signal = df[signal_col].to_numpy()
    for age, value in enumerate(reversed(signal)):
        if value == target:
            return int(age)
    return None


def get_last_ob_range(obs, ob_type, active_only=False):
    """Range (low, high) OB terakhir bertipe tertentu; None jika tidak ada."""
    matched = [ob for ob in obs if ob.get("type") == ob_type and (ob["active"] or not active_only)]
    if not matched:
        return None, None
    last = max(matched, key=lambda ob: ob["ob_idx"])
    return round(float(last["ob_low"]), 2), round(float(last["ob_high"]), 2)


def get_price_zone(price, zones):
    if price >= zones["premium_bottom"]:
        return "🔴 Premium"
    elif price <= zones["discount_top"]:
        return "🟢 Discount"
    elif zones["eq_bottom"] <= price <= zones["eq_top"]:
        return "⚪ Equilibrium"
    elif price > zones["eq_top"]:
        return "🟠 Menuju Premium"
    return "🟡 Menuju Discount"


def passes_liquidity_filter(df, execution_time):
    """Filter pra-eksekusi: tolak saham tidak liquid. Return (lolos, alasan)."""
    if "Volume" not in df.columns:
        return False, "tanpa kolom Volume"
    if df["Close"].isna().all() or df["Volume"].isna().all():
        return False, "Close/Volume kosong"

    price_today = float(df["Close"].iloc[-1])
    if pd.isna(price_today) or price_today < LIQUIDITY_MIN_PRICE:
        return False, f"harga {price_today} < min {LIQUIDITY_MIN_PRICE}"

    turnover_5d = (df["Close"] * df["Volume"]).tail(5)
    median_turnover = float(turnover_5d.median())
    if pd.isna(median_turnover) or median_turnover < LIQUIDITY_MIN_MEDIAN_TURNOVER_5D:
        return False, f"median turnover 5d {median_turnover:,.0f} < min"

    date_col = "Date" if "Date" in df.columns else ("date" if "date" in df.columns else None)
    if date_col is None:
        return False, "tanpa kolom tanggal"
    last_bar_date = pd.to_datetime(df[date_col].iloc[-1], errors="coerce")
    if pd.isna(last_bar_date):
        return False, "tanggal terakhir invalid"
    stale_days = (execution_time.date() - last_bar_date.date()).days
    if stale_days < 0 or stale_days > LIQUIDITY_MAX_STALE_DAYS:
        return False, f"data basi {stale_days} hari"

    prev_close = df["Close"].shift(1).tail(20)
    daily_move = (df["Close"].tail(20) / prev_close - 1).abs()
    limit_days = int((daily_move >= LIQUIDITY_LIMIT_MOVE_PCT).sum())
    if limit_days > LIQUIDITY_MAX_LIMIT_MOVE_DAYS_20D:
        return False, f"{limit_days} limit-move 20d > maks"

    return True, "lolos"


def build_smc_summary_row(ticker, sector_name, df, execution_time, active_obs=None, active_fvg=None, all_obs=None):
    if active_obs is None:
        active_obs = []
    if active_fvg is None:
        active_fvg = []
    if all_obs is None:
        all_obs = active_obs

    price_today = float(df["Close"].iloc[-1])
    st_trend_val = int(df["ST_Trend"].iloc[-1])
    st_line_today = float(df["ST_Line"].iloc[-1])
    ut_stop_today = float(df["UT_Stop"].iloc[-1])
    ut_signal_today = int(df["UT_Signal"].iloc[-1])
    wt1_today = float(df["WT1"].iloc[-1])
    wt2_today = float(df["WT2"].iloc[-1])
    trend = "UPTREND" if st_trend_val == 1 else "DOWNTREND"

    zones = calculate_premium_discount_zones(df)
    swing_strength = calculate_swing_strength(df)
    price_zone = get_price_zone(price_today, zones)
    is_discount = price_today <= zones["discount_top"]
    is_near_discount = (not is_discount) and (price_today < zones["eq_bottom"])

    supertrend_cross_age = get_cross_age(df, "ST_Signal", target=1)
    ut_bot_cross_age = get_cross_age(df, "UT_Signal", target=1)
    wt_cross_age = get_cross_age(df, "WT_Cross_Signal", target=1)

    tp1_equilibrium = round(float(zones["equilibrium"]), 2)
    tp2_premium = round(float(zones["premium_top"]), 2)

    int_obs = [ob for ob in all_obs if ob.get("scope") == "int"]
    sw_obs = [ob for ob in all_obs if ob.get("scope") == "sw"]
    bull_int_low, bull_int_high = get_last_ob_range(int_obs, "Bullish")
    bear_int_low, bear_int_high = get_last_ob_range(int_obs, "Bearish")
    bull_sw_low, bull_sw_high = get_last_ob_range(sw_obs, "Bullish")
    bear_sw_low, bear_sw_high = get_last_ob_range(sw_obs, "Bearish")

    bullish_ob = [ob for ob in active_obs if ob["type"] == "Bullish"]
    bearish_ob = [ob for ob in active_obs if ob["type"] == "Bearish"]
    bullish_fvg = [fvg for fvg in active_fvg if fvg["type"] == "Bullish"]
    bearish_fvg = [fvg for fvg in active_fvg if fvg["type"] == "Bearish"]

    bull_ob_active = len(bullish_ob) > 0 and any(ob["ob_low"] <= price_today <= ob["ob_high"] for ob in bullish_ob)
    bear_ob_active = len(bearish_ob) > 0 and any(ob["ob_low"] <= price_today <= ob["ob_high"] for ob in bearish_ob)
    bull_fvg_active = len(bullish_fvg) > 0 and any(fvg["bottom"] <= price_today <= fvg["top"] for fvg in bullish_fvg)
    bear_fvg_active = len(bearish_fvg) > 0 and any(fvg["bottom"] <= price_today <= fvg["top"] for fvg in bearish_fvg)

    wt_cross_today = int(df["WT_Cross_Signal"].iloc[-1])
    wt_cross_bullish = wt_cross_today == 1

    # Toleransi cross bullish WT, Supertrend, dan UT Bot Buy
    wt_cross_recent = (
        wt_cross_age is not None
        and wt_cross_age <= 2
        and wt1_today > wt2_today
    )
    wt_bullish_momentum = (
        not wt_cross_recent
        and wt_cross_age is not None
        and wt_cross_age <= 5
        and wt1_today > wt2_today
    )
    supertrend_recent = (
        supertrend_cross_age is not None
        and supertrend_cross_age <= 2
        and trend == "UPTREND"
    )
    ut_bot_recent = (
        ut_bot_cross_age is not None
        and ut_bot_cross_age <= 2
        and price_today > ut_stop_today
    )
    st_ut_confluence = (
        supertrend_recent
        and ut_bot_recent
        and abs(supertrend_cross_age - ut_bot_cross_age) <= 2
    )

    # Rasio lonjakan volume 20 hari (variabel internal untuk konfirmasi momentum)
    vol_today = float(df["Volume"].iloc[-1]) if "Volume" in df.columns else 0.0
    vol_ma20 = float(df["Volume"].tail(20).mean()) if "Volume" in df.columns else 0.0
    vol_ratio = (vol_today / vol_ma20) if vol_ma20 > 0 else 0.0

    # Kalkulasi jarak SL teknikal (variabel internal untuk menjaga batas SL <= 10%)
    matched_bull_obs = [ob for ob in bullish_ob if ob["ob_low"] <= price_today <= ob["ob_high"]]
    if matched_bull_obs:
        ob_floor = min(ob["ob_low"] for ob in matched_bull_obs)
    else:
        below_obs = [ob["ob_low"] for ob in bullish_ob if ob["ob_low"] < price_today]
        ob_floor = max(below_obs) if below_obs else zones["discount_bottom"]

    sl_price = ob_floor * 0.99  # Buffer 1% di bawah batas bawah OB
    if price_today > 0 and sl_price < price_today:
        sl_pct = ((price_today - sl_price) / price_today) * 100.0
    else:
        sl_pct = MAX_SL_TOLERANCE_PCT

    smc_status = "⚪ Outside SMC Confluence"
    if bull_ob_active:
        smc_status = "🟢 Bullish OB Active"
    elif bull_fvg_active:
        smc_status = "🟢 Bullish FVG Active"
    elif bear_ob_active:
        smc_status = "🔴 Bearish OB Active"
    elif bear_fvg_active:
        smc_status = "🔴 Bearish FVG Active"

    # --- SKOR 0-100 (long-only) ---
    # Bobot: Discount 30 (atau Menuju Discount 15) + WT Cross segar 25 (atau <=5 bar 15)
    #        + Supertrend Uptrend 20 + Bullish OB 10 + Volume Spike (>=1.5x) 10
    #        + UT Bot Buy 5 + Bonus ST & UT Buy bareng 15 - Penalti SL > 10% (-10)
    score = 0
    if is_discount:
        score += 30
    elif is_near_discount:
        score += 15

    if wt_cross_recent:
        score += 25
    elif wt_bullish_momentum:
        score += 15

    score += 20 if trend == "UPTREND" else 0
    score += 10 if bull_ob_active else 0
    score += 10 if vol_ratio >= 1.5 else 0
    score += 5 if ut_bot_recent else 0
    score += 15 if st_ut_confluence else 0
    if sl_pct > MAX_SL_TOLERANCE_PCT:
        score -= 10
    score = int(max(0, min(100, score)))

    # Gate eksekusi: (Discount / Bullish OB / Menuju Discount + Uptrend) + Konfirmasi momentum
    in_entry_area = is_discount or bull_ob_active or (is_near_discount and trend == "UPTREND")
    has_momentum = wt_cross_recent or wt_bullish_momentum or ut_bot_recent or supertrend_recent
    if in_entry_area and has_momentum:
        if score >= 80 and sl_pct <= MAX_SL_TOLERANCE_PCT:
            action = "🔥 SNIPER BUY"
        elif score >= 65:
            action = "🟢 BUY"
        elif score >= 50:
            action = "🟡 WATCH"
        else:
            action = "⏳ WAIT"
    else:
        action = "⏳ WAIT"

    # Get the last candle's trading date from the DataFrame
    last_candle_date = pd.to_datetime(df["Date"].iloc[-1]).date()

    return {
        "scan_date": last_candle_date,
        "created_at": execution_time,
        "sector": sector_name,
        "ticker": ticker,
        "supertrend_trend": trend,
        "wave_trend": "Bullish" if wt1_today > wt2_today else "Bearish",
        "structure_bias": "Bullish" if (trend == "UPTREND" and (wt1_today > wt2_today or ut_signal_today == 1)) else "Bearish" if (trend == "DOWNTREND" and (wt1_today < wt2_today or ut_signal_today == -1)) else "Neutral",
        "price_today": float(price_today),
        "supertrend_line": round(st_line_today, 2),
        "ut_bot_stop": round(ut_stop_today, 2),
        "wt1": round(wt1_today, 2),
        "wt2": round(wt2_today, 2),
        "wt_delta": round(wt1_today - wt2_today, 2),
        "price_zone": price_zone,
        **swing_strength,
        "premium_top": round(zones["premium_top"], 2),
        "premium_bottom": round(zones["premium_bottom"], 2),
        "equilibrium": round(zones["equilibrium"], 2),
        "discount_top": round(zones["discount_top"], 2),
        "discount_bottom": round(zones["discount_bottom"], 2),
        "smc_status": smc_status,
        "wt_cross": "Bullish" if wt_cross_bullish else ("Bearish" if wt_cross_today == -1 else "None"),
        "ut_bot_signal": "Buy" if ut_signal_today == 1 else ("Sell" if ut_signal_today == -1 else "None"),
        "supertrend_cross_age": supertrend_cross_age,
        "ut_bot_cross_age": ut_bot_cross_age,
        "wt_cross_age": wt_cross_age,
        "tp1_equilibrium": tp1_equilibrium,
        "tp2_premium": tp2_premium,
        "bull_int_ob_low": bull_int_low,
        "bull_int_ob_high": bull_int_high,
        "bear_int_ob_low": bear_int_low,
        "bear_int_ob_high": bear_int_high,
        "bull_sw_ob_low": bull_sw_low,
        "bull_sw_ob_high": bull_sw_high,
        "bear_sw_ob_low": bear_sw_low,
        "bear_sw_ob_high": bear_sw_high,
        "score": int(score),
        "action": action,
        "confidence": "High" if action == "🔥 SNIPER BUY" else "Medium" if action == "🟢 BUY" else "Low",
    }


def summarize_sector_results(df_sector_results):
    if df_sector_results.empty:
        return pd.DataFrame(columns=["sector", "stocks_scanned", "avg_score", "buy_count", "watch_count", "wait_count", "leader_ticker", "leader_score"])

    summary = df_sector_results.groupby("sector", as_index=False).agg(
        stocks_scanned=("ticker", "count"),
        avg_score=("score", "mean"),
        buy_count=("action", lambda s: int(s.isin(["🔥 SNIPER BUY", "🟢 BUY"]).sum())),
        watch_count=("action", lambda s: int((s == "🟡 WATCH").sum())),
        wait_count=("action", lambda s: int((s == "⏳ WAIT").sum())),
    )

    leader = df_sector_results.sort_values("score", ascending=False).drop_duplicates("sector")
    leader = leader[["sector", "ticker", "score"]].rename(columns={"ticker": "leader_ticker", "score": "leader_score"})
    summary = summary.merge(leader, on="sector", how="left")
    summary["avg_score"] = summary["avg_score"].round(2)
    return summary.sort_values("avg_score", ascending=False)


def summarize_swing_strength(df_results):
    labels = ["Strong High", "Weak High", "Strong Low", "Weak Low"]
    counts = pd.concat(
        [df_results["swing_high_type"], df_results["swing_low_type"]],
        ignore_index=True,
    ).value_counts()
    return pd.DataFrame({"level_type": labels, "count": [int(counts.get(label, 0)) for label in labels]})


def analyze_sector(sector_name, ticker_list, execution_time=None):
    if execution_time is None:
        execution_time = datetime.now(WIB_TZ)
    results = []
    print(f"\n🚀 Scanning Sektor: {sector_name} | Total: {len(ticker_list)} emiten")

    for ticker in ticker_list:
        try:
            df = yf.download(ticker, period="1y", interval="1d", progress=False, auto_adjust=True, threads=False)

            if isinstance(df.columns, pd.MultiIndex):
                df.columns = [str(c[0]).capitalize() for c in df.columns]
            else:
                df.columns = [str(c).capitalize() for c in df.columns]

            if df.empty or "Close" not in df.columns:
                continue

            df = df.dropna(subset=["Open", "High", "Low", "Close"])
            if len(df) < 100:
                continue

            df.reset_index(inplace=True)

            liquid, liquid_reason = passes_liquidity_filter(df, execution_time)
            if not liquid:
                continue

            df["ATR_14"] = calc_atr(df, ATR_PERIOD_TP)
            df = calculate_ut_bot(df, key_value=UT_KEY_VALUE, atr_period=UT_ATR_PERIOD)
            df = calculate_supertrend(df, periods=ST_ATR_PERIOD, multiplier=ST_MULTIPLIER, change_atr=ST_CHANGE_ATR)
            df = calculate_wavetrend(df, n1=WT_N1, n2=WT_N2)

            atr_200 = calc_atr(df, OB_FILTER_ATR_PERIOD)
            parsed_high, parsed_low = get_parsed_hl(df, atr_200)
            sh_int, sl_int = get_swing_points(df, INTERNAL_SWING_LENGTH)
            sh_sw, sl_sw = get_swing_points(df, SWING_LENGTH)
            obs_int = detect_structure_and_ob(df, parsed_high, parsed_low, sh_int, sl_int)
            obs_sw = detect_structure_and_ob(df, parsed_high, parsed_low, sh_sw, sl_sw)
            for ob in obs_int:
                ob["scope"] = "int"
            for ob in obs_sw:
                ob["scope"] = "sw"
            all_obs = obs_int + obs_sw
            active_obs = [o for o in all_obs if o["active"]]
            active_fvg = [f for f in detect_fvg(df) if f["active"]]

            row = build_smc_summary_row(ticker, sector_name, df, execution_time, active_obs=active_obs, active_fvg=active_fvg, all_obs=all_obs)
            results.append(row)

        except Exception as exc:
            print(f" -> ❌ Error pada {ticker}: {exc}")

    return pd.DataFrame(results)


def positive_int(value):
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("limit harus lebih besar dari 0")
    return parsed


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Scan saham IDX dan simpan hasil ke BigQuery.")
    parser.add_argument(
        "--sector",
        default="ALL",
        type=str.upper,
        choices=["ALL", *SECTOR_CONFIG.keys()],
        help="sektor yang dipindai (default: ALL)",
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
        help="jumlah maksimum ticker per sektor",
    )
    parser.add_argument(
        "--only-buy",
        action="store_true",
        help="hanya tampilkan/unggah kandidat Buy & Sniper Buy",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="hitung dan tampilkan hasil tanpa upload ke BigQuery",
    )
    return parser.parse_args(argv)


def resolve_sector_selection(selected_sector="ALL", limit=None):
    sectors = (
        SECTOR_CONFIG.items()
        if selected_sector == "ALL"
        else [(selected_sector, SECTOR_CONFIG[selected_sector])]
    )
    return {
        sector: tickers[:limit] if limit is not None else tickers
        for sector, tickers in sectors
    }


def main(argv=None):
    args = parse_args(argv)
    target_sectors = resolve_sector_selection(args.sector, args.limit)
    print("🤖 MEMULAI MARKET SCANNER (GITHUB ACTIONS / CLI)")
    all_results = []
    execution_time = datetime.now(WIB_TZ)

    for sector, tickers in target_sectors.items():
        df_sector = analyze_sector(sector, tickers, execution_time=execution_time)
        if not df_sector.empty:
            all_results.append(df_sector)

    if all_results:
        df_final = pd.concat(all_results, ignore_index=True)
        if args.only_buy:
            df_final = df_final[df_final["action"].isin(["🔥 SNIPER BUY", "🟢 BUY"])].reset_index(drop=True)
            print(f"\n🎯 Filter --only-buy aktif: {len(df_final)} kandidat BUY")
        if df_final.empty:
            print("⚠️ Tidak ada kandidat BUY yang lolos filter.")
            print("🏁 PROSES SCANNING & INGESTION SELESAI 🏁")
            return 0
        sector_summary = summarize_sector_results(df_final)
        print("\n📊 SECTOR SUMMARY")
        print(sector_summary.to_string(index=False))
        print("\n📍 STRONG/WEAK HIGH-LOW SUMMARY")
        print(summarize_swing_strength(df_final).to_string(index=False))
        print("\n📈 STOCK SIGNALS")
        print(df_final.sort_values("score", ascending=False).to_string(index=False))
        if args.dry_run:
            print("🧪 Dry run: hasil tidak diunggah ke BigQuery.")
        else:
            missing_config = [
                name
                for name, value in (
                    ("GCP_PROJECT_ID", GCP_PROJECT_ID),
                    ("BQ_DATASET_ID", BQ_DATASET_ID),
                    ("BQ_TABLE_NAME", BQ_TABLE_NAME),
                )
                if not value
            ]
            if missing_config:
                raise RuntimeError(
                    "Konfigurasi BigQuery belum lengkap: " + ", ".join(missing_config)
                )
            save_to_bigquery(df_final, BQ_DATASET_ID, BQ_TABLE_NAME)
    else:
        print("⚠️ Tidak ada data hasil pemindaian yang valid.")

    print("🏁 PROSES SCANNING & INGESTION SELESAI 🏁")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())