"""BigQuery loader with explicit schemas, column/table descriptions, and safe sector updates."""

import os
import re
from datetime import datetime, timezone
import pandas as pd
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

from src.config import TABLE_DETAILS, TABLE_VALUATION


TABLE_DESCRIPTIONS = {
    TABLE_VALUATION: (
        "Ringkasan valuasi intrinsik dan relatif saham IDX (tahunan & TTM) menggunakan metode "
        "Graham/Justified PBV Bank, FCFF DCF, dan EV/EBITDA, dilengkapi skor fundamental, "
        "filter likuiditas, serta hasil backtest T+1 April-Desember terhadap benchmark IHSG."
    ),
    TABLE_DETAILS: (
        "Rincian komponen skor fundamental saham IDX dalam format long/ternormalisasi "
        "(1 baris per kombinasi ticker, periode, dan metrik) tanpa kolom sparse NULL antar sektor."
    ),
}

VALUATION_SCHEMA = [
    bigquery.SchemaField("ticker", "STRING", description="Kode saham IDX berakhiran .JK (contoh: BBCA.JK)."),
    bigquery.SchemaField("idx_sector", "STRING", description="Klasifikasi sektor resmi IDX-IC (11 sektor)."),
    bigquery.SchemaField("sector_yahoo", "STRING", description="Sektor internal hasil normalisasi dari metadata Yahoo Finance / IDX."),
    bigquery.SchemaField("industry_yahoo", "STRING", description="Industri hasil normalisasi dari metadata Yahoo Finance."),
    bigquery.SchemaField("stock_type", "STRING", description="Tipe model scoring & valuasi: umum, bank, atau karya."),
    bigquery.SchemaField("year", "STRING", description="Tahun buku laporan keuangan (YYYY) atau 'TTM' (Trailing Twelve Months)."),
    bigquery.SchemaField("financial_currency", "STRING", description="Mata uang pelaporan asli laporan keuangan di sumber data (mis. IDR atau USD)."),
    bigquery.SchemaField("fx_rate_used", "FLOAT", description="Kurs konversi mata uang laporan ke IDR pada tanggal laporan (1.0 jika sudah IDR)."),
    bigquery.SchemaField("price", "FLOAT", description="Harga saham penutupan (split-adjusted, non-dividend adjusted) pada tanggal laporan atau terkini (IDR)."),
    bigquery.SchemaField("adv_60d_idr", "FLOAT", description="Rata-rata nilai transaksi harian 60 hari bursa terakhir pada tanggal valuasi (IDR)."),
    bigquery.SchemaField("is_liquid", "BOOLEAN", description="Flag likuiditas (TRUE jika Price > Rp 50 dan ADV 60 hari >= Rp 500 juta)."),
    bigquery.SchemaField("beta", "FLOAT", description="Beta historis saham yang dibatasi pada rentang [0.7, 2.5]."),
    bigquery.SchemaField("cost_of_equity_pct", "FLOAT", description="Cost of Equity (Ke) berbasis CAPM Indonesia (%)."),
    bigquery.SchemaField("wacc_pct", "FLOAT", description="Weighted Average Cost of Capital (WACC) setelah pajak berdasarkan struktur modal (%)."),
    bigquery.SchemaField("graham_k", "FLOAT", description="Konstanta Graham (target_pe * target_pb) terkalibrasi sektor/industri IDX."),
    bigquery.SchemaField("bank_justified_pbv", "FLOAT", description="Target Justified PBV = (ROE - g)/(Ke - g) khusus emiten perbankan."),
    bigquery.SchemaField("graham_value", "FLOAT", description="Nilai wajar per saham dari metode Graham (atau Justified PBV untuk bank) dalam IDR."),
    bigquery.SchemaField("graham_signal", "STRING", description="Sinyal valuasi Graham terhadap Price (MURAH/WAJAR/MAHAL/N/A)."),
    bigquery.SchemaField("dcf_method", "STRING", description="Status metode DCF: 'DCF' (berbasis FCFF) atau 'N/A' jika FCFF tidak memadai."),
    bigquery.SchemaField("dcf_fcf_cagr_pct", "FLOAT", description="Tingkat pertumbuhan awal FCFF tahunan yang digunakan dalam proyeksi DCF sebelum fade (%)."),
    bigquery.SchemaField("dcf_value", "FLOAT", description="Nilai wajar per saham dari model FCFF DCF 5 tahun dengan growth fade ke terminal growth (IDR)."),
    bigquery.SchemaField("dcf_signal", "STRING", description="Sinyal valuasi DCF terhadap Price (MURAH/WAJAR/MAHAL/N/A)."),
    bigquery.SchemaField("ev_ebitda_multiple", "FLOAT", description="Target multiple EV/EBITDA terkalibrasi sektor IDX."),
    bigquery.SchemaField("ev_ebitda_value", "FLOAT", description="Nilai wajar per saham berdasarkan target EV/EBITDA (IDR)."),
    bigquery.SchemaField("ev_ebitda_signal", "STRING", description="Sinyal valuasi EV/EBITDA terhadap Price (MURAH/WAJAR/MAHAL/N/A)."),
    bigquery.SchemaField("ev_sales_multiple", "FLOAT", description="Target multiple EV/Sales sektor (hanya sebagai referensi informasi)."),
    bigquery.SchemaField("ev_sales_value", "FLOAT", description="Nilai indikatif berbasis EV/Sales (IDR, tidak masuk bobot Fair Value)."),
    bigquery.SchemaField("fair_value", "FLOAT", description="Nilai wajar gabungan tertimbang dari metode yang valid per sektor (IDR)."),
    bigquery.SchemaField("upside_pct", "FLOAT", description="Persentase potensi kenaikan harga: (Fair_Value - Price) / Price * 100 (%)."),
    bigquery.SchemaField("margin_of_safety_pct", "FLOAT", description="Margin of Safety terhadap nilai wajar: (Fair_Value - Price) / Fair_Value * 100 (%)."),
    bigquery.SchemaField("final_signal", "STRING", description="Sinyal valuasi akhir berdasarkan Fair_Value (MURAH >= +20%, MAHAL <= -10%, sisanya WAJAR)."),
    bigquery.SchemaField("funda_score", "FLOAT", description="Skor fundamental komposit berskala 0-100."),
    bigquery.SchemaField("funda_label", "STRING", description="Kategori mutu fundamental (Sangat Baik, Baik, Cukup, Kurang, Sangat Kurang)."),
    bigquery.SchemaField("bt_entry_price", "FLOAT", description="Harga entry backtest: VWAP 5 hari bursa pertama sejak 1 April T+1 (IDR, non-dividend adjusted)."),
    bigquery.SchemaField("bt_entry_date", "STRING", description="Tanggal bursa pertama periode entry backtest (YYYY-MM-DD)."),
    bigquery.SchemaField("bt_entry_adv_idr", "FLOAT", description="Rata-rata nilai transaksi harian 20 hari menjelang entry backtest (IDR)."),
    bigquery.SchemaField("bt_is_liquid", "BOOLEAN", description="Flag likuiditas saham saat periode entry backtest."),
    bigquery.SchemaField("bt_entry_upside_pct", "FLOAT", description="Upside (%) pada saat harga entry aktual April T+1 terhadap Fair_Value."),
    bigquery.SchemaField("bt_entry_signal", "STRING", description="Sinyal valuasi saat entry aktual April T+1 (bebas look-ahead bias)."),
    bigquery.SchemaField("bt_high_price", "FLOAT", description="Harga penutupan tertinggi selama periode backtest April-Desember T+1 (IDR)."),
    bigquery.SchemaField("bt_high_date", "STRING", description="Tanggal tercapainya harga tertinggi selama periode backtest (YYYY-MM-DD)."),
    bigquery.SchemaField("bt_low_price", "FLOAT", description="Harga penutupan terendah selama periode backtest April-Desember T+1 (IDR)."),
    bigquery.SchemaField("bt_low_date", "STRING", description="Tanggal tercapainya harga terendah selama periode backtest (YYYY-MM-DD)."),
    bigquery.SchemaField("bt_close_price", "FLOAT", description="Harga penutupan akhir periode backtest pada akhir Desember T+1 atau data terakhir (IDR)."),
    bigquery.SchemaField("bt_close_date", "STRING", description="Tanggal penutupan akhir periode backtest (YYYY-MM-DD)."),
    bigquery.SchemaField("bt_return_to_high_pct", "FLOAT", description="Total return (termasuk dividen/Adj Close) dari entry ke titik puncak window (%)."),
    bigquery.SchemaField("bt_return_to_close_pct", "FLOAT", description="Total return (termasuk dividen/Adj Close) dari entry hingga akhir window (%)."),
    bigquery.SchemaField("bt_max_drawdown_pct", "FLOAT", description="Penurunan maksimum peak-to-trough (Total Return) selama periode backtest (%)."),
    bigquery.SchemaField("bt_ihsg_return_pct", "FLOAT", description="Return benchmark IHSG (^JKSE) pada rentang tanggal yang sama (%)."),
    bigquery.SchemaField("bt_alpha_pct", "FLOAT", description="Excess return saham terhadap IHSG: bt_return_to_close_pct - bt_ihsg_return_pct (%)."),
    bigquery.SchemaField("bt_data_status", "STRING", description="Status kelengkapan backtest (COMPLETE, PARTIAL, FUTURE, SKIP_TTM, NO_DATA)."),
    bigquery.SchemaField("ingested_at", "TIMESTAMP", description="Waktu UTC saat data dimuat ke BigQuery."),
]

DETAILS_SCHEMA = [
    bigquery.SchemaField("ticker", "STRING", description="Kode saham IDX berakhiran .JK (contoh: BBCA.JK)."),
    bigquery.SchemaField("idx_sector", "STRING", description="Klasifikasi sektor resmi IDX-IC (11 sektor)."),
    bigquery.SchemaField("sector", "STRING", description="Sektor internal hasil normalisasi dari metadata Yahoo Finance / IDX."),
    bigquery.SchemaField("industry", "STRING", description="Industri hasil normalisasi dari metadata Yahoo Finance."),
    bigquery.SchemaField("stock_type", "STRING", description="Tipe model scoring: umum, bank, atau karya."),
    bigquery.SchemaField("year", "STRING", description="Tahun buku laporan keuangan (YYYY) atau 'TTM'."),
    bigquery.SchemaField("price", "FLOAT", description="Harga saham pada tanggal valuasi atau terkini (IDR)."),
    bigquery.SchemaField("funda_score", "FLOAT", description="Skor fundamental komposit akhir (0-100) untuk kombinasi ticker dan tahun."),
    bigquery.SchemaField("funda_label", "STRING", description="Kategori mutu fundamental (Sangat Baik s.d. Sangat Kurang)."),
    bigquery.SchemaField("metric_category", "STRING", description="Kategori rasio fundamental: Profitabilitas, Solvabilitas, Valuasi, Pertumbuhan, atau Likuiditas & Aktivitas."),
    bigquery.SchemaField("metric_name", "STRING", description="Nama metrik fundamental yang dievaluasi."),
    bigquery.SchemaField("raw_value", "FLOAT", description="Nilai rasio mentah hasil perhitungan dari laporan keuangan dan harga."),
    bigquery.SchemaField("skor_1_to_5", "INT64", description="Skor diskret metrik pada skala 1 (terburuk) hingga 5 (terbaik)."),
    bigquery.SchemaField("bobot", "FLOAT", description="Bobot metrik pada konfigurasi stock_type terkait."),
    bigquery.SchemaField("kontribusi", "FLOAT", description="Kontribusi poin metrik terhadap skor 0-100 (skor_1_to_5 * bobot * 20)."),
    bigquery.SchemaField("ingested_at", "TIMESTAMP", description="Waktu UTC saat data dimuat ke BigQuery."),
]

SCHEMA_REGISTRY = {
    TABLE_VALUATION: VALUATION_SCHEMA,
    TABLE_DETAILS: DETAILS_SCHEMA,
}


def sanitize_bq_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Konversi nama kolom ke format snake_case yang valid di BigQuery."""
    clean_cols = []
    for col in df.columns:
        c = col.replace("%", "pct").replace("|", "_")
        c = re.sub(r"[^a-zA-Z0-9_]", "_", c)
        c = re.sub(r"_+", "_", c).strip("_").lower()
        if c and c[0].isdigit():
            c = f"col_{c}"
        clean_cols.append(c)
    df = df.copy()
    df.columns = clean_cols
    return df


def _align_dataframe_to_schema(df: pd.DataFrame, schema: list[bigquery.SchemaField]) -> pd.DataFrame:
    """Ensure column order and dtypes match the explicit BigQuery schema."""
    df = df.copy()
    ordered_cols = [field.name for field in schema]
    for field in schema:
        if field.name not in df.columns:
            df[field.name] = pd.NA
    df = df[ordered_cols]

    for field in schema:
        name = field.name
        if field.field_type == "STRING":
            df[name] = df[name].where(df[name].notna(), None)
            df[name] = df[name].apply(lambda x: str(x) if x is not None else None)
        elif field.field_type == "FLOAT":
            df[name] = pd.to_numeric(df[name], errors="coerce").astype("float64")
        elif field.field_type == "INT64":
            df[name] = pd.to_numeric(df[name], errors="coerce").astype("Int64")
        elif field.field_type == "BOOLEAN":
            df[name] = df[name].astype("boolean")

    return df


def _apply_table_metadata(
    client: bigquery.Client,
    table_id: str,
    table_name: str,
    schema: list[bigquery.SchemaField],
) -> None:
    """Persist table description and column descriptions on BigQuery metadata."""
    table = client.get_table(table_id)
    table.description = TABLE_DESCRIPTIONS.get(table_name, "")
    table.schema = schema
    client.update_table(table, ["description", "schema"])


def load_to_bigquery(
    df: pd.DataFrame,
    table_name: str,
    write_disposition: str = "WRITE_TRUNCATE",
    target_sectors: list[str] | None = None,
) -> None:
    """Upload DataFrame to BigQuery with explicit schema, descriptions, and safe sector scoping."""
    project_id = os.environ["GCP_PROJECT_ID"]
    dataset_id = os.environ["BQ_DATASET"]
    table_id = f"{project_id}.{dataset_id}.{table_name}"

    schema = SCHEMA_REGISTRY.get(table_name)
    if schema is None:
        raise ValueError(f"Skema BigQuery belum terdaftar untuk tabel '{table_name}'.")

    df_clean = sanitize_bq_columns(df)
    df_clean["ingested_at"] = datetime.now(timezone.utc)
    df_clean = _align_dataframe_to_schema(df_clean, schema)

    client = bigquery.Client(project=project_id)

    effective_disposition = write_disposition
    if target_sectors:
        try:
            existing_table = client.get_table(table_id)
            existing_cols = [f.name for f in existing_table.schema]
            expected_cols = [f.name for f in schema]
            if existing_cols == expected_cols:
                del_query = f"DELETE FROM `{table_id}` WHERE idx_sector IN UNNEST(@sectors)"
                del_cfg = bigquery.QueryJobConfig(
                    query_parameters=[
                        bigquery.ArrayQueryParameter("sectors", "STRING", target_sectors)
                    ]
                )
                client.query(del_query, job_config=del_cfg).result()
                effective_disposition = "WRITE_APPEND"
                print(
                    f"🧹 Menghapus baris lama sektor {target_sectors} di '{table_id}' sebelum append."
                )
            else:
                raise RuntimeError(
                    f"Skema tabel '{table_id}' di BigQuery berbeda dengan skema baru "
                    "(mis. migrasi dari wide ke normalized). Jalankan full run (TARGET_SECTORS=ALL) "
                    "terlebih dahulu agar tabel diperbarui tanpa kehilangan data sektor lain."
                )
        except NotFound:
            effective_disposition = "WRITE_TRUNCATE"

    job_config = bigquery.LoadJobConfig(
        write_disposition=effective_disposition,
        schema=schema,
        autodetect=False,
    )

    job = client.load_table_from_dataframe(df_clean, table_id, job_config=job_config)
    job.result()
    _apply_table_metadata(client, table_id, table_name, schema)

    print(
        f"✅ BigQuery '{table_id}': {len(df_clean)} baris, "
        f"{len(df_clean.columns)} kolom berhasil di-upload ({effective_disposition}) beserta deskripsi."
    )
