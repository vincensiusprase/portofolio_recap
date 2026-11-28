import os
import re
from datetime import datetime, timezone
import pandas as pd
from google.cloud import bigquery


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


def load_to_bigquery(
    df: pd.DataFrame,
    table_name: str,
    write_disposition: str = "WRITE_TRUNCATE",
) -> None:
    project_id = os.environ["GCP_PROJECT_ID"]
    dataset_id = os.environ["BQ_DATASET"]
    table_id = f"{project_id}.{dataset_id}.{table_name}"

    df_clean = sanitize_bq_columns(df)
    df_clean["ingested_at"] = datetime.now(timezone.utc)

    if "year" in df_clean.columns:
        df_clean["year"] = df_clean["year"].astype(str)

    # Pastikan kolom bertipe object yang isinya 100% NaN dikonversi ke float64
    # agar PyArrow & BigQuery autodetect tidak gagal saat load
    for col in df_clean.columns:
        if df_clean[col].isna().all():
            df_clean[col] = df_clean[col].astype("float64")

    client = bigquery.Client(project=project_id)
    job_config = bigquery.LoadJobConfig(
        write_disposition=write_disposition,
        autodetect=True,
    )

    job = client.load_table_from_dataframe(df_clean, table_id, job_config=job_config)
    job.result()
    print(
        f"✅ BigQuery '{table_id}': {len(df_clean)} baris, "
        f"{len(df_clean.columns)} kolom berhasil di-upload ({write_disposition})."
    )