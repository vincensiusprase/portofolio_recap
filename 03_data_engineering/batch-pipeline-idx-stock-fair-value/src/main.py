"""Entrypoint for the IDX Stock Fair Value & Fundamental Scoring batch pipeline."""

import os
import numpy as np
import pandas as pd
from dotenv import load_dotenv

from src.backtest import run_backtest
from src.bq_loader import load_to_bigquery
from src.config import TABLE_DETAILS, TABLE_VALUATION, verify_weights
from src.fetcher import fetch_all_stocks


def sort_and_clean(df: pd.DataFrame, sort_cols: list[str] | None = None) -> pd.DataFrame:
    """Sort rows consistently by sector, ticker, year descending and replace +/-inf with NaN."""
    if df.empty:
        return df
    df = df.copy()
    df["_sy"] = df["Year"].apply(lambda x: 9999 if str(x) == "TTM" else int(x))
    order_cols = sort_cols or ["IDX_Sector", "Ticker", "_sy"]
    ascending = [True] * (len(order_cols) - 1) + [False]
    if "_sy" in order_cols:
        ascending = [False if c == "_sy" else True for c in order_cols]
    df = df.sort_values(order_cols, ascending=ascending).drop(columns=["_sy"])
    df = df.replace([np.inf, -np.inf], np.nan)
    return df.reset_index(drop=True)


def parse_target_sectors() -> list[str] | None:
    raw = os.getenv("TARGET_SECTORS", "").strip()
    if not raw or raw.upper() == "ALL":
        return None
    return [s.strip().upper() for s in raw.split(",") if s.strip()]


def main() -> None:
    load_dotenv()

    print("🔍 Verifikasi bobot scoring...")
    verify_weights()

    target_sectors = parse_target_sectors()
    if target_sectors:
        print(f"🎯 Filter sektor aktif: {target_sectors}")
    else:
        print("🌐 Mode penuh: memproses seluruh 11 sektor IDX.")

    all_valuation, all_details, hist_cache = fetch_all_stocks(target_sectors=target_sectors)

    if not all_valuation:
        raise RuntimeError("❌ Tidak ada data valuasi yang berhasil diproses.")

    df_val = sort_and_clean(pd.DataFrame(all_valuation), sort_cols=["IDX_Sector", "Ticker", "_sy"])
    df_det = sort_and_clean(
        pd.DataFrame(all_details),
        sort_cols=["IDX_Sector", "Ticker", "_sy", "Metric_Category", "Metric_Name"],
    )

    print("\n📈 Menjalankan backtest dari history cache...")
    df_bt = run_backtest(df_val, hist_cache)
    df_val = pd.concat([df_val, df_bt], axis=1)

    status_counts = df_bt["BT_Data_Status"].value_counts().to_dict()
    print(f"   Backtest status: {status_counts}")

    print("\n📤 Uploading ke BigQuery...")
    load_to_bigquery(
        df_val,
        TABLE_VALUATION,
        write_disposition="WRITE_TRUNCATE",
        target_sectors=target_sectors,
    )
    load_to_bigquery(
        df_det,
        TABLE_DETAILS,
        write_disposition="WRITE_TRUNCATE",
        target_sectors=target_sectors,
    )

    print(
        f"\n🎉 PIPELINE SELESAI! ({df_val['Ticker'].nunique()} saham | "
        f"{len(df_val)} baris valuasi | {len(df_det)} baris detail)"
    )


if __name__ == "__main__":
    main()
