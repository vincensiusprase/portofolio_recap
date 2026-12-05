# IDX Stock Scanner

Batch scanner saham IDX. Data harga diambil dari Yahoo Finance, dianalisis dengan indikator UT Bot Alerts, Supertrend, WaveTrend, SMC, dan ATR, lalu hasilnya ditambahkan ke BigQuery.

## Jalankan lokal

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Isi `.env` dengan `GCP_PROJECT_ID`, `BQ_DATASET_ID`, dan `BQ_TABLE_NAME`. Autentikasi lokal dapat memakai ADC melalui `gcloud auth application-default login` atau `GCP_SA_KEY`.

Contoh scan lima ticker dari satu sektor tanpa upload:

```powershell
python main.py --sector IDXENERGY --limit 5 --dry-run
```

Scan satu sektor dan upload ke BigQuery:

```powershell
python main.py --sector IDXENERGY --limit 5
```

Hilangkan `--limit` untuk memindai semua ticker di sektor itu. Gunakan `--sector ALL` untuk seluruh sektor. Upload adalah perilaku default; `--dry-run` mencegah upload. Tambahkan `--only-buy` untuk hanya menampilkan/mengunggah kandidat `BUY` dan `SNIPER BUY`.

## Migrasi skema BigQuery

Bila `BQ_SCHEMA` di `src/stock_scanner.py` berubah dan tabel BigQuery sudah terlanjur dibuat, jalankan migrasi untuk menyelaraskan kolom tanpa menghapus data:

```powershell
python -m scripts.migrate_bq_schema --dry-run   # tampilkan DDL saja
python -m scripts.migrate_bq_schema             # eksekusi migrasi
python -m scripts.migrate_bq_schema --skip-drop # hanya tambah kolom baru
```

Skrip menambahkan kolom baru (`IF NOT EXISTS`) dan menghapus kolom lama (`IF EXISTS`), serta melaporkan kolom yang sudah sesuai.

## GitHub Actions

Workflow `.github/workflows/stock-scan.yml` dapat dijalankan manual dari tab **Actions** atau otomatis setiap hari kerja pukul 17:00 WIB. Run manual secara default memakai dry-run; jadwal otomatis melakukan upload.

Atur repository variables berikut di **Settings > Secrets and variables > Actions > Variables**:

- `GCP_PROJECT_ID`
- `BQ_DATASET_ID`
- `BQ_TABLE_NAME`

Tambahkan repository secret `GCP_SA_KEY` berisi JSON service account. Service account perlu izin BigQuery Job User dan BigQuery Data Editor. Jangan commit `.env` atau file kredensial.

Saat menjalankan workflow manual, pilih sektor, batas ticker per sektor, dan apakah upload BigQuery dilewati.

## BigQuery

The pipeline uses `WRITE_APPEND` and checks duplicates by `scan_date` and `ticker` before loading. Table columns are defined by the schema in `src/stock_scanner.py`.

## Perhitungan & Logika Screener

Seluruh perhitungan teknikal dan penilaian sinyal didefinisikan di `src/stock_scanner.py` menggunakan data OHLCV harian 1 tahun (`period="1y"`, `interval="1d"`, `auto_adjust=True`) dari Yahoo Finance.

### 1. Filter Likuiditas Pra-Eksekusi
Sebelum dihitung indikatornya, saham harus lolos seluruh syarat berikut (`passes_liquidity_filter`):
- **Harga minimum**: `Close` terakhir $\ge \text{Rp}60$ (`LIQUIDITY_MIN_PRICE = 60.0`) untuk menghindari saham papan pemantauan khusus / FCA.
- **Nilai transaksi**: median `Close * Volume` 5 hari terakhir $\ge \text{Rp}1.000.000.000$ (`LIQUIDITY_MIN_MEDIAN_TURNOVER_5D`).
- **Keterkinian data**: selisih tanggal bar terakhir terhadap tanggal eksekusi $\le 5$ hari kalender (`LIQUIDITY_MAX_STALE_DAYS = 5`).
- **Limit-move**: jumlah hari dengan perubahan harga harian $|\text{Close}_t / \text{Close}_{t-1} - 1| \ge 20\%$ dalam 20 hari terakhir maksimal 3 hari (`LIQUIDITY_MAX_LIMIT_MOVE_DAYS_20D = 3`).

### 2. UT Bot Alerts
Parameter default: `UT_KEY_VALUE = 3.0`, `UT_ATR_PERIOD = 10` (`calculate_ut_bot`):
- Menghitung ATR Wilder (`calc_rma_atr(df, 10)`) dan jarak trailing stop $\text{nLoss} = a \times \text{xATR}$.
- Menghitung `xATRTrailingStop` (`UT_Stop`) yang mengikuti `Close` secara dinamis ke atas saat harga di atas stop sebelumnya, dan ke bawah saat harga di bawah stop sebelumnya.
- Sinyal crossover `UT_Signal`: `1` (`Buy`) saat `Close` memotong ke atas `UT_Stop` dan `Close > UT_Stop`; `-1` (`Sell`) saat `Close` memotong ke bawah `UT_Stop` dan `Close < UT_Stop`. `ut_bot_cross_age` mencatat jumlah bar sejak sinyal `Buy` terakhir, dan dianggap segar (`ut_bot_recent`) jika `ut_bot_cross_age <= 2` serta `Close > UT_Stop`.

### 3. Supertrend
Parameter default: `ST_ATR_PERIOD = 10`, `ST_MULTIPLIER = 3.0`, `ST_CHANGE_ATR = True` (`calculate_supertrend`):
- Sumber harga menggunakan `hl2` $= (\text{High} + \text{Low}) / 2$ dan ATR Wilder (`calc_rma_atr(df, 10)`).
- Menghitung batas bawah `up` $= \text{hl2} - \text{Multiplier} \times \text{ATR}$ (tertahan naik jika `Close[i-1] > up[i-1]`) dan batas atas `dn` $= \text{hl2} + \text{Multiplier} \times \text{ATR}$ (tertahan turun jika `Close[i-1] < dn[i-1]`).
- `ST_Trend` bernilai `1` (`UPTREND`) saat `Close > dn[i-1]` dari kondisi downtrend, dan `-1` (`DOWNTREND`) saat `Close < up[i-1]` dari kondisi uptrend. `supertrend_line` mengikuti `up` saat uptrend dan `dn` saat downtrend. `supertrend_cross_age` mencatat jumlah bar sejak sinyal `Buy` Supertrend terakhir.

### 4. WaveTrend Oscillator
Parameter default: `WT_N1 = 10`, `WT_N2 = 21` (`calculate_wavetrend`):
- Harga tipikal: $\text{ap} = (\text{High} + \text{Low} + \text{Close}) / 3$.
- $\text{esa} = \text{EMA}(\text{ap}, n_1)$ dan $d = \text{EMA}(|\text{ap} - \text{esa}|, n_1)$.
- $\text{ci} = (\text{ap} - \text{esa}) / (0.015 \cdot d)$.
- `WT1` = $\text{EMA}(\text{ci}, n_2)$ dan `WT2` = $\text{SMA}(\text{WT1}, 4)$.
- **WaveTrend**: `Bullish` jika `WT1 > WT2`, selain itu `Bearish`.
- **WT Cross**: `WT_Cross_Signal = 1` saat `WT1` memotong ke atas `WT2` (`-1` saat memotong ke bawah). Cross dianggap segar (`wt_cross_recent`) jika `wt_cross_age <= 2` dan `WT1 > WT2`.

### 5. Smart Money Concepts (SMC)
Mengacu pada logika LuxAlgo SMC (`src/SMC_OB_FVG.pine`) dengan `SWING_LENGTH = 50`, `INTERNAL_SWING_LENGTH = 5`, dan `OB_FILTER_ATR_PERIOD = 200`:
- **High-Volatility Candle Parsing** (`get_parsed_hl`): jika $(\text{High} - \text{Low}) \ge 2.0 \times \text{ATR}(200)$, nilai `parsed_high` dan `parsed_low` ditukar agar lonjakan volatilitas ekstrem tidak mendistorsi Order Block.
- **Swing Strength & Trailing Extremes** (`calculate_swing_strength`):
  - Mendeteksi perubahan leg pivot pada window `SWING_LENGTH = 50`, serta melacak `trailing_top` dan `trailing_bottom` (nilai tertinggi/terendah sejak swing terakhir).
  - `swing_bias` bernilai `1` saat `Close` menembus ke atas `swing_high`, dan `-1` saat `Close` menembus ke bawah `swing_low`.
  - Menghasilkan label `Strong High` (`swing_bias == -1`) / `Weak High` dan `Strong Low` (`swing_bias == 1`) / `Weak Low`.
- **Premium, Equilibrium & Discount Zones** (`calculate_premium_discount_zones`):
  Dengan $\text{range} = \text{trailing\_top} - \text{trailing\_bottom}$:
  - **Premium** (5% teratas): $\text{trailing\_bottom} + 0.95 \times \text{range}$ s.d. $\text{trailing\_top}$
  - **Equilibrium**: $\text{trailing\_bottom} + 0.475 \times \text{range}$ s.d. $\text{trailing\_bottom} + 0.525 \times \text{range}$ (titik tengah $0.50 \times \text{range}$)
  - **Discount** (5% terbawah): $\text{trailing\_bottom}$ s.d. $\text{trailing\_bottom} + 0.05 \times \text{range}$
  - Posisi harga (`price_zone`) dikelompokkan ke `🔴 Premium`, `🟢 Discount`, `⚪ Equilibrium`, `🟠 Menuju Premium`, atau `🟡 Menuju Discount`.
- **Order Blocks (OB)** (`detect_structure_and_ob`):
  - Dihitung untuk skala **Internal** (`length = 5`) dan **Swing** (`length = 50`).
  - Saat `Close` menembus swing high, candle dengan `parsed_low` terendah di antara swing high dan breakout menjadi **Bullish OB** (tidak aktif/mitigasi jika `Low < ob_low`).
  - Saat `Close` menembus swing low, candle dengan `parsed_high` tertinggi di antara swing low dan breakout menjadi **Bearish OB** (tidak aktif/mitigasi jika `High > ob_high`).
- **Fair Value Gaps (FVG)** (`detect_fvg`):
  - **Bullish FVG**: `Low[i] > High[i-2]`, `Close[i-1] > High[i-2]`, dan persentase delta body candle tengah melebihi threshold rata-rata 20 bar (mitigasi jika `Low < bottom`).
  - **Bearish FVG**: `High[i] < Low[i-2]`, `Close[i-1] < Low[i-2]`, dan delta negatif melebihi threshold (mitigasi jika `High > top`).

### 6. Volume Spike, Target Profit (TP), dan Stop Loss (SL)
- **Rasio Volume**: `vol_ratio = Volume_hari_ini / rata_rata_Volume_20_hari` (dianggap spike jika $\ge 1.5\times$).
- **Target Profit**: `tp1_equilibrium = equilibrium` dan `tp2_premium = premium_top` (`trailing_top`).
- **Stop Loss Teknikal**: `sl_price = ob_floor * 0.99` (buffer 1% di bawah batas bawah Bullish OB aktif yang menaungi harga, atau Bullish OB aktif terdekat di bawah harga, atau `discount_bottom` jika tidak ada). Jarak risiko: $\text{sl\_pct} = ((\text{price\_today} - \text{sl\_price}) / \text{price\_today}) \times 100\%$, dengan batas toleransi `MAX_SL_TOLERANCE_PCT = 10.0%`.

### 7. Sistem Skor (0–100) & Sinyal (`action`)
Skor long-only dihitung dari penjumlahan bobot berikut (dibatasi `0`–`100`):

| Komponen | Kondisi | Poin |
| --- | --- | --- |
| Zona Discount | `price_today <= discount_top` (atau `Menuju Discount` di bawah `eq_bottom`: `+15`) | `+30` / `+15` |
| WT Cross Bullish | `wt_cross_age <= 2` dan `WT1 > WT2` (atau `wt_cross_age <= 5` dan `WT1 > WT2`: `+15`) | `+25` / `+15` |
| Supertrend Uptrend | `ST_Trend == 1` (`UPTREND`) | `+20` |
| Bullish OB Active | Harga berada di dalam Bullish OB aktif | `+10` |
| Volume Spike | `vol_ratio >= 1.5` | `+10` |
| UT Bot Buy | `ut_bot_cross_age <= 2` dan `Close > UT_Stop` | `+5` |
| Konfluensi ST & UT Bot Buy | Sinyal Buy Supertrend & UT Bot muncul bersamaan ($\le 2$ bar) | `+15` |
| Penalti Risiko SL | `sl_pct > 10.0%` | `-10` |

**Gate Eksekusi & Klasifikasi `action`**:
- Syarat masuk kandidat aktif:
  - **Area entry**: `is_discount` **OR** `bull_ob_active` **OR** (`is_near_discount` **AND** `UPTREND`)
  - **Konfirmasi momentum**: `wt_cross_recent` (`<= 2` bar) **OR** `wt_bullish_momentum` (`<= 5` bar) **OR** `ut_bot_recent` **OR** `supertrend_recent`
- Jika memenuhi gate:
  - `score >= 80` dan `sl_pct <= 10.0%` → `🔥 SNIPER BUY`
  - `score >= 65` → `🟢 BUY`
  - `score >= 50` → `🟡 WATCH`
  - selainnya → `⏳ WAIT`
- Jika tidak memenuhi gate → `⏳ WAIT`
- Tingkat `confidence` diselaraskan dengan `action` dan risiko SL: `High` (`🔥 SNIPER BUY`, `score >= 80` & `sl_pct <= 10%`), `Medium` (`🟢 BUY`, lolos *gate* & `score >= 65`), `Low` (`🟡 WATCH` atau `⏳ WAIT`).

## Architecture

```mermaid
flowchart LR
    A[IDX ticker universe] --> B[Yahoo Finance]
    B --> C[Technical indicators]
    C --> D[BUY / SNIPER BUY filter]
    D --> E[BigQuery]
```

## Repository Structure

```text
├── main.py                     # Scanner entry point
├── src/stock_scanner.py        # Indicators and BigQuery schema
├── scripts/                    # BigQuery utilities and migrations
├── .github/workflows/          # Scheduled and manual scans
├── .env.example                # Local configuration template
└── README.md                   # Project documentation
```
