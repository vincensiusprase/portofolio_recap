"""Unit tests for IDX stock fair value pipeline, scoring, backtest, and BigQuery schemas."""

import math
import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pyarrow as pa

from src.backtest import run_backtest
from src.bq_loader import (
    DETAILS_SCHEMA,
    SCHEMA_REGISTRY,
    TABLE_DESCRIPTIONS,
    VALUATION_SCHEMA,
    _align_dataframe_to_schema,
    load_to_bigquery,
    sanitize_bq_columns,
)
from src.config import (
    CYCLICAL_SECTORS,
    SCORING_CONFIG,
    TABLE_DETAILS,
    TABLE_VALUATION,
    get_stock_type,
    normalize_sector,
)
from src.fetcher import (
    _compute_period_outputs,
    adjust_historical_shares,
    fetch_all_stocks,
    get_fx_rate,
    resolve_current_shares,
)
from src.valuation import (
    calc_dcf_value,
    calc_graham_value,
    calc_normalized_metric,
    calc_wacc,
)


class TestPipeline(unittest.TestCase):
    def test_weights_sum_to_one(self):
        def applies(tipe, stype: str) -> bool:
            if tipe == "consumer":
                return False
            if isinstance(tipe, list):
                return stype in tipe
            return tipe == stype

        for stype in ["umum", "bank", "karya"]:
            total = sum(
                (c["bobot_bank"] if stype == "bank" else c["bobot_umum"])
                for c in SCORING_CONFIG
                if applies(c["tipe"], stype)
                and (c["bobot_bank"] if stype == "bank" else c["bobot_umum"]) > 0
            )
            self.assertAlmostEqual(total, 1.0, places=6, msg=f"Weight sum for {stype} is {total}")

    def test_sector_separation_and_stock_type(self):
        self.assertEqual(normalize_sector("Communication Services", "IDXINFRA"), "Communication Services")
        self.assertEqual(normalize_sector("Unknown", "IDXINFRA"), "Communication Services")
        self.assertEqual(get_stock_type("Financial Services", "Banks"), "bank")
        self.assertEqual(get_stock_type("Industrials", "Engineering & Construction"), "karya")
        self.assertEqual(get_stock_type("Communication Services", "Telecom Services"), "umum")

    def test_wacc_includes_debt_tax_shield(self):
        wacc_unlevered, ke = calc_wacc(beta=1.0, total_debt=0.0, equity_or_mktcap=1000.0)
        wacc_levered, ke2 = calc_wacc(
            beta=1.0,
            total_debt=500.0,
            equity_or_mktcap=500.0,
            interest_expense=40.0,
            tax_rate=0.22,
        )
        self.assertAlmostEqual(ke, ke2, places=6)
        self.assertAlmostEqual(wacc_unlevered, ke, places=6)
        self.assertLess(wacc_levered, wacc_unlevered)

    def test_bank_justified_pbv_differentiates_roe(self):
        high_val, _, high_jpbv = calc_graham_value(
            eps=400.0,
            bvps=2000.0,
            sector="Financial Services",
            industry="Banks",
            roe_pct=22.0,
            cost_of_equity=0.115,
        )
        low_val, _, low_jpbv = calc_graham_value(
            eps=60.0,
            bvps=2000.0,
            sector="Financial Services",
            industry="Banks",
            roe_pct=6.0,
            cost_of_equity=0.12,
        )
        self.assertGreater(high_jpbv, 2.0)
        self.assertLess(low_jpbv, 1.0)
        self.assertGreater(high_val, low_val)

    def test_dcf_fcff_fade_and_no_ev_sales_fallback(self):
        fcff_neg = pd.Series({2022: -100.0, 2023: -50.0})
        d_val_neg, _, d_cagr_neg = calc_dcf_value(
            fcff_neg, shares=1000.0, wacc=0.11, debt=100.0, cash=50.0
        )
        self.assertTrue(pd.isna(d_val_neg))
        self.assertTrue(pd.isna(d_cagr_neg))

        fcff_pos = pd.Series({2021: 100.0, 2022: 115.0, 2023: 132.0, 2024: 150.0})
        d_val, wacc_used, d_cagr = calc_dcf_value(
            fcff_pos, shares=100.0, wacc=0.11, debt=200.0, cash=50.0, minority_interest=25.0
        )
        self.assertGreater(d_val, 0)
        self.assertEqual(wacc_used, 0.11)
        self.assertGreaterEqual(d_cagr, 0.0)
        self.assertLessEqual(d_cagr, 0.20)

        # Latest period negative FCFF must invalidate DCF instead of falling back to older years
        fcff_latest_neg = pd.Series({2022: 100.0, 2023: 120.0, 2024: -50.0})
        d_val_lneg, _, d_cagr_lneg = calc_dcf_value(
            fcff_latest_neg, shares=100.0, wacc=0.11, debt=100.0, cash=50.0
        )
        self.assertTrue(pd.isna(d_val_lneg))
        self.assertTrue(pd.isna(d_cagr_lneg))

    def test_cyclical_normalization(self):
        hist = pd.Series({2021: 100.0, 2022: 500.0, 2023: 200.0, 2024: 600.0})
        norm_energy = calc_normalized_metric(hist, 600.0, "Energy")
        self.assertLess(norm_energy, 600.0)
        self.assertIn("Energy", CYCLICAL_SECTORS)
        non_cyc = calc_normalized_metric(hist, 600.0, "Technology")
        self.assertEqual(non_cyc, 600.0)

    def test_fx_conversion_and_schema_alignment(self):
        fx_cache = {
            "USDIDR=X": pd.Series(
                [15500.0, 16000.0],
                index=pd.to_datetime(["2023-12-31", "2024-12-31"]),
            )
        }
        rate_2024 = get_fx_rate("USD", pd.Timestamp("2024-12-31"), fx_cache)
        self.assertEqual(rate_2024, 16000.0)
        self.assertEqual(get_fx_rate("IDR", pd.Timestamp("2024-12-31"), fx_cache), 1.0)

        val_row, det_rows = _compute_period_outputs(
            ticker="ADRO.JK",
            idx_sector="IDXENERGY",
            sector="Energy",
            industry="Thermal Coal",
            stock_type="umum",
            year_label="2024",
            fin_currency="USD",
            fx_rate=16000.0,
            price=2500.0,
            adv_60d=15_000_000_000.0,
            beta=1.1,
            shares=30_000_000_000.0,
            rev=100_000_000_000_000.0,
            gp=40_000_000_000_000.0,
            op=35_000_000_000_000.0,
            ni=20_000_000_000_000.0,
            assets=160_000_000_000_000.0,
            eq=110_000_000_000_000.0,
            lia=50_000_000_000_000.0,
            debt=20_000_000_000_000.0,
            cash_v=30_000_000_000_000.0,
            minority_v=2_000_000_000_000.0,
            curr_a=60_000_000_000_000.0,
            curr_l=25_000_000_000_000.0,
            inv_v=5_000_000_000_000.0,
            rec_v=8_000_000_000_000.0,
            payables_v=6_000_000_000_000.0,
            int_e=1_200_000_000_000.0,
            eff_tax=0.22,
            div_v=10_000_000_000_000.0,
            ebitda=40_000_000_000_000.0,
            ocf_v=30_000_000_000_000.0,
            capex_v=5_000_000_000_000.0,
            rf_vol=28.0,
            rev_cagr=5.0,
            eps_cagr=4.0,
            fcff_series_to_yr=pd.Series({2023: 20e12, 2024: 26e12}),
            eps_series_to_yr=pd.Series({2023: 550.0, 2024: 666.7}),
            ebitda_series_to_yr=pd.Series({2023: 32e12, 2024: 40e12}),
            roe_series_to_yr=pd.Series({2023: 17.0, 2024: 18.2}),
        )

        self.assertTrue(val_row["Is_Liquid"])
        self.assertEqual(val_row["Financial_Currency"], "USD")
        self.assertGreater(len(det_rows), 0)
        self.assertEqual(
            set(det_rows[0].keys()),
            {
                "Ticker",
                "IDX_Sector",
                "Sector",
                "Industry",
                "Stock_Type",
                "Year",
                "Price",
                "Funda_Score",
                "Funda_Label",
                "Metric_Category",
                "Metric_Name",
                "Raw_Value",
                "Skor_1_to_5",
                "Bobot",
                "Kontribusi",
            },
        )

        dates = pd.date_range("2025-03-01", "2025-12-30", freq="B")
        stock_hist = pd.DataFrame(
            {
                "Close": np.linspace(2400.0, 3000.0, len(dates)),
                "Adj Close": np.linspace(2400.0, 3150.0, len(dates)),
                "Volume": np.full(len(dates), 10_000_000.0),
            },
            index=dates,
        )
        ihsg_hist = pd.DataFrame(
            {
                "Close": np.linspace(7000.0, 7350.0, len(dates)),
                "Adj Close": np.linspace(7000.0, 7350.0, len(dates)),
            },
            index=dates,
        )
        df_val = pd.DataFrame([val_row])
        df_bt = run_backtest(df_val, {"ADRO.JK": stock_hist, "__IHSG__": ihsg_hist})
        df_val_full = pd.concat([df_val, df_bt], axis=1)

        self.assertEqual(df_bt.loc[0, "BT_Data_Status"], "COMPLETE")
        self.assertTrue(bool(df_bt.loc[0, "BT_Is_Liquid"]))
        self.assertFalse(pd.isna(df_bt.loc[0, "BT_Alpha (%)"]))
        self.assertLessEqual(df_bt.loc[0, "BT_Max_Drawdown (%)"], 0.0)

        val_clean = sanitize_bq_columns(df_val_full)
        val_clean["ingested_at"] = pd.Timestamp.now("UTC")
        det_rows_with_none = list(det_rows) + [{**det_rows[0], "Metric_Name": "Missing Test", "Raw_Value": np.nan, "Skor_1_to_5": None}]
        det_clean = sanitize_bq_columns(pd.DataFrame(det_rows_with_none))
        det_clean["ingested_at"] = pd.Timestamp.now("UTC")

        val_schema_names = [f.name for f in VALUATION_SCHEMA]
        det_schema_names = [f.name for f in DETAILS_SCHEMA]

        self.assertEqual(set(val_clean.columns), set(val_schema_names))
        self.assertEqual(set(det_clean.columns), set(det_schema_names))

        for tname, schema in SCHEMA_REGISTRY.items():
            self.assertTrue(TABLE_DESCRIPTIONS[tname].strip())
            for field in schema:
                self.assertTrue(
                    field.description and field.description.strip(),
                    f"Missing desc on {tname}.{field.name}",
                )

        aligned_val = _align_dataframe_to_schema(val_clean, VALUATION_SCHEMA)
        aligned_det = _align_dataframe_to_schema(det_clean, DETAILS_SCHEMA)
        self.assertEqual(list(aligned_val.columns), val_schema_names)
        self.assertEqual(list(aligned_det.columns), det_schema_names)

        # Ensure PyArrow serialization succeeds cleanly before BigQuery load
        pa.Table.from_pandas(aligned_val, preserve_index=False)
        pa.Table.from_pandas(aligned_det, preserve_index=False)

    def test_resolve_current_shares_rejects_corrupted_shares_outstanding(self):
        # Simulates LPPF.JK / BNGA.JK where info["sharesOutstanding"] is 1000x too small
        info = {
            "sharesOutstanding": 1_395_970,
            "impliedSharesOutstanding": 2_227_279_280,
            "marketCap": 3_675_010_891_776,
        }
        bs_q = pd.DataFrame(
            {pd.Timestamp("2025-12-31"): [1_170_221_600.0, 2_258_279_280.0]},
            index=["Ordinary Shares Number", "Share Issued"],
        )
        resolved = resolve_current_shares(info, bs_q, None, price_now=1650.0)
        self.assertEqual(resolved, 1_170_221_600.0)

        # When bs_q is absent, should fall back to impliedSharesOutstanding (not corrupted shOut)
        resolved_no_bs = resolve_current_shares(info, None, None, price_now=1650.0)
        self.assertEqual(resolved_no_bs, 2_227_279_280.0)

        # Should not double-multiply already split-adjusted historical shares
        sh_ser = pd.Series(
            [37_256_798_316.0, 37_247_947_716.0],
            index=pd.to_datetime(["2024-12-31", "2022-12-31"]),
        )
        splits = pd.Series([2.0], index=pd.to_datetime(["2023-10-06"]))
        adj = adjust_historical_shares(sh_ser, splits, fallback_shares=37_283_112_916.0)
        self.assertAlmostEqual(adj.iloc[1], 37_247_947_716.0, places=0)

    def test_bq_loader_partial_sector_and_descriptions(self):
        mock_client = MagicMock()
        mock_table = SimpleNamespace(schema=DETAILS_SCHEMA, description="")
        mock_client.get_table.return_value = mock_table
        mock_client.query.return_value.result.return_value = None
        mock_client.load_table_from_dataframe.return_value.result.return_value = None

        df_det = pd.DataFrame([
            {
                "Ticker": "BBCA.JK",
                "IDX_Sector": "IDXFINANCE",
                "Sector": "Financial Services",
                "Industry": "Banks",
                "Stock_Type": "bank",
                "Year": "2024",
                "Price": 9800.0,
                "Funda_Score": 85.0,
                "Funda_Label": "Sangat Baik",
                "Metric_Category": "Profitabilitas",
                "Metric_Name": "ROE (%)",
                "Raw_Value": 21.5,
                "Skor_1_to_5": 5,
                "Bobot": 0.22,
                "Kontribusi": 22.0,
            }
        ])

        with patch.dict(os.environ, {"GCP_PROJECT_ID": "demo-proj", "BQ_DATASET": "idx_market"}):
            with patch("src.bq_loader.bigquery.Client", return_value=mock_client):
                load_to_bigquery(df_det, TABLE_DETAILS, target_sectors=["IDXFINANCE"])

        mock_client.query.assert_called_once()
        load_call = mock_client.load_table_from_dataframe.call_args
        self.assertEqual(load_call.kwargs["job_config"].write_disposition, "WRITE_APPEND")
        self.assertFalse(load_call.kwargs["job_config"].autodetect)
        mock_client.update_table.assert_called_once()
        self.assertEqual(mock_table.description, TABLE_DESCRIPTIONS[TABLE_DETAILS])

    def test_fetch_all_stocks_direct_ocf_and_is_depreciation(self):
        ann_dates = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31"])
        q_dates = pd.to_datetime(["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"])
        hist_dates = pd.date_range("2023-01-02", "2026-10-30", freq="B")

        is_ann = pd.DataFrame(
            {
                ann_dates[0]: [10e12, 4e12, 2e12, 1.5e12, 0.5e12, 0.1e12, 0.4e12, 1.9e12],
                ann_dates[1]: [9e12, 3.6e12, 1.8e12, 1.3e12, 0.45e12, 0.1e12, 0.35e12, 1.7e12],
                ann_dates[2]: [8e12, 3.2e12, 1.6e12, 1.1e12, 0.4e12, 0.1e12, 0.3e12, 1.5e12],
            },
            index=[
                "Total Revenue",
                "Gross Profit",
                "Operating Income",
                "Net Income Common Stockholders",
                "Reconciled Depreciation",
                "Interest Expense",
                "Tax Provision",
                "Pretax Income",
            ],
        )
        bs_ann = pd.DataFrame(
            {
                ann_dates[0]: [12e12, 6e12, 6e12, 2e12, 1e12, 1e9],
                ann_dates[1]: [11e12, 5.5e12, 5.5e12, 2e12, 1e12, 1e9],
                ann_dates[2]: [10e12, 5e12, 5e12, 2e12, 1e12, 1e9],
            },
            index=[
                "Total Assets",
                "Total Liabilities Net Minority Interest",
                "Stockholders Equity",
                "Total Debt",
                "Cash And Cash Equivalents",
                "Ordinary Shares Number",
            ],
        )
        cf_ann = pd.DataFrame(
            {
                ann_dates[0]: [2.2e12, -0.3e12],
                ann_dates[1]: [1.9e12, -0.3e12],
                ann_dates[2]: [1.6e12, -0.3e12],
            },
            index=[
                "Cash Flowsfromusedin Operating Activities Direct",
                "Capital Expenditure",
            ],
        )
        is_q = pd.DataFrame(
            {d: [2.6e12, 1.0e12, 0.55e12, 0.4e12, 0.15e12, 0.025e12, 0.1e12, 0.5e12] for d in q_dates},
            index=is_ann.index,
        )
        bs_q = pd.DataFrame(
            {d: [12.5e12, 6.2e12, 6.3e12, 2e12, 1.1e12, 1e9] for d in q_dates},
            index=bs_ann.index,
        )
        cf_q = pd.DataFrame(
            {d: [0.6e12, -0.075e12] for d in q_dates},
            index=cf_ann.index,
        )
        hist = pd.DataFrame(
            {
                "Close": np.full(len(hist_dates), 2500.0),
                "Adj Close": np.full(len(hist_dates), 2500.0),
                "Volume": np.full(len(hist_dates), 1_000_000.0),
            },
            index=hist_dates,
        )
        bundle = {
            "info": {
                "sector": "Consumer Cyclical",
                "industry": "Department Stores",
                "financialCurrency": "IDR",
                "marketCap": 2.5e12,
                "sharesOutstanding": 1_000_000,  # intentionally corrupted
                "impliedSharesOutstanding": 1_000_000_000,
                "beta": 1.0,
            },
            "is_ann": is_ann,
            "bs_ann": bs_ann,
            "cf_ann": cf_ann,
            "is_q": is_q,
            "bs_q": bs_q,
            "cf_q": cf_q,
            "hist": hist,
            "splits": pd.Series(dtype=float),
        }

        with patch("src.fetcher.get_ticker_sector_map", return_value={"TEST.JK": "IDXCYCLIC"}):
            with patch("src.fetcher._fetch_benchmark_ihsg", return_value=pd.DataFrame()):
                with patch("src.fetcher._fetch_ticker_with_retry", return_value=bundle):
                    vals, _, _ = fetch_all_stocks(target_sectors=["IDXCYCLIC"], sleep_sec=0)

        ttm_row = next(r for r in vals if r["Year"] == "TTM")
        self.assertEqual(ttm_row["DCF_Method"], "DCF")
        self.assertFalse(pd.isna(ttm_row["DCF_Value"]))
        self.assertGreater(ttm_row["DCF_Value"], 0)
        # EBITDA = 2.2T (OP) + 0.6T (IS D&A) = 2.8T; EV = 9 * 2.8T - 2T + 1.1T = 24.3T -> 24,300/sh
        self.assertAlmostEqual(ttm_row["EV_EBITDA_Value"], 24300.0, places=0)


if __name__ == "__main__":
    unittest.main()
