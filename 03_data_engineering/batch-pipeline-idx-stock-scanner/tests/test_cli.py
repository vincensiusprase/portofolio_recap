import unittest
from unittest.mock import patch

from src import stock_scanner


class ScannerCliTests(unittest.TestCase):
    def test_calculate_swing_strength_tracks_bias_and_trailing_levels(self):
        import pandas as pd

        bars = pd.DataFrame(
            {
                "High": [10, 11, 10, 9, 15, 13, 12, 16, 14],
                "Low": [8, 5, 7, 8, 9, 10, 11, 14, 3],
                "Close": [9, 8, 9, 8.5, 14, 12, 11.5, 16, 4],
            }
        )

        bullish = stock_scanner.calculate_swing_strength(bars.iloc[:8], length=2)
        bearish = stock_scanner.calculate_swing_strength(bars, length=2)

        self.assertEqual(bullish["swing_high_type"], "Weak High")
        self.assertEqual(bullish["swing_low_type"], "Strong Low")
        self.assertEqual(bullish["swing_high_price"], 16)
        self.assertEqual(bullish["swing_low_price"], 10)
        self.assertEqual(bearish["swing_high_type"], "Strong High")
        self.assertEqual(bearish["swing_low_type"], "Weak Low")
        self.assertEqual(bearish["swing_high_price"], 16)
        self.assertEqual(bearish["swing_low_price"], 3)

    def test_calculate_premium_discount_zones_matches_smc_5pct_bounds(self):
        import pandas as pd

        bars = pd.DataFrame({"High": [100.0, 216.0], "Low": [63.0, 70.0], "Close": [80.0, 82.0]})
        zones = stock_scanner.calculate_premium_discount_zones(
            bars, trailing_top=216.0, trailing_bottom=63.0
        )

        self.assertAlmostEqual(zones["discount_bottom"], 63.0)
        self.assertAlmostEqual(zones["discount_top"], 70.65)
        self.assertAlmostEqual(zones["equilibrium"], 139.5)
        self.assertAlmostEqual(zones["premium_bottom"], 208.35)
        self.assertAlmostEqual(zones["premium_top"], 216.0)

    def test_calculate_ut_bot_and_supertrend_detect_trend_and_signals(self):
        import pandas as pd

        bars = pd.DataFrame(
            {
                "Open": [100, 99, 98, 97, 96, 95, 96, 98, 102, 106, 110, 114, 118, 122],
                "High": [101, 100, 99, 98, 97, 96, 98, 100, 104, 108, 112, 116, 120, 124],
                "Low": [99, 98, 97, 96, 95, 94, 95, 97, 100, 104, 108, 112, 116, 120],
                "Close": [100, 99, 98, 97, 96, 95, 97, 99, 103, 107, 111, 115, 119, 123],
            }
        )

        ut_df = stock_scanner.calculate_ut_bot(bars.copy(), key_value=1.0, atr_period=3)
        st_df = stock_scanner.calculate_supertrend(ut_df, periods=3, multiplier=2.0)

        self.assertIn("UT_Stop", st_df.columns)
        self.assertIn("UT_Signal", st_df.columns)
        self.assertEqual(int(st_df["ST_Trend"].iloc[-1]), 1)
        self.assertTrue((st_df["UT_Signal"] == 1).any())
        self.assertGreater(float(st_df["Close"].iloc[-1]), float(st_df["UT_Stop"].iloc[-1]))

    def test_build_smc_summary_row_includes_supertrend_age_and_st_ut_confluence_bonus(self):
        from datetime import datetime
        import pandas as pd
        import pytz

        dates = pd.date_range("2026-11-01", periods=10, freq="D")
        base = pd.DataFrame(
            {
                "Date": dates,
                "Open": [100.0] * 10,
                "High": [105.0] * 10,
                "Low": [95.0] * 10,
                "Close": [100.0] * 10,
                "Volume": [1_000_000.0] * 10,
                "ST_Trend": [1] * 10,
                "ST_Line": [95.0] * 10,
                "ST_Signal": [0] * 10,
                "UT_Stop": [96.0] * 10,
                "UT_Signal": [0] * 10,
                "WT1": [-10.0] * 10,
                "WT2": [-15.0] * 10,
                "WT_Cross_Signal": [0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
            }
        )
        base.loc[9, "UT_Signal"] = 1

        no_st_cross = base.copy()
        with_st_cross = base.copy()
        with_st_cross.loc[9, "ST_Signal"] = 1

        tz = pytz.timezone("Asia/Jakarta")
        exec_time = tz.localize(datetime(2026, 11, 10, 17, 0))

        row_without = stock_scanner.build_smc_summary_row("TEST.JK", "IDXTEST", no_st_cross, exec_time)
        row_with = stock_scanner.build_smc_summary_row("TEST.JK", "IDXTEST", with_st_cross, exec_time)

        self.assertIsNone(row_without["supertrend_cross_age"])
        self.assertEqual(row_with["supertrend_cross_age"], 0)
        self.assertEqual(row_with["ut_bot_cross_age"], 0)
        self.assertEqual(row_with["score"] - row_without["score"], 15)

    def test_near_discount_with_bullish_ob_and_wt_momentum_reaches_watch(self):
        from datetime import datetime
        import pandas as pd
        import pytz

        dates = pd.date_range("2026-11-01", periods=10, freq="D")
        df = pd.DataFrame(
            {
                "Date": dates,
                "Open": [100.0] * 10,
                "High": [200.0] + [130.0] * 9,
                "Low": [80.0] * 10,
                "Close": [110.0] * 10,
                "Volume": [1_000_000.0] * 10,
                "ST_Trend": [-1] * 10,
                "ST_Line": [130.0] * 10,
                "ST_Signal": [0] * 10,
                "UT_Stop": [120.0] * 10,
                "UT_Signal": [0] * 10,
                "WT1": [-10.0] * 10,
                "WT2": [-15.0] * 10,
                "WT_Cross_Signal": [0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
            }
        )
        obs = [{"type": "Bullish", "ob_low": 105.0, "ob_high": 115.0, "ob_idx": 5, "active": True, "scope": "int"}]
        tz = pytz.timezone("Asia/Jakarta")
        exec_time = tz.localize(datetime(2026, 11, 10, 17, 0))

        with patch("src.stock_scanner.calculate_swing_strength", return_value={
            "swing_high_type": "Strong High",
            "swing_high_price": 200.0,
            "swing_low_type": "Weak Low",
            "swing_low_price": 80.0,
        }):
            row = stock_scanner.build_smc_summary_row("TEST.JK", "IDXTEST", df, exec_time, active_obs=obs, all_obs=obs)

        # Near discount (+15) + WT <= 5 bars (+15) + Bullish OB (+10) = 40 -> WAIT;
        # verify partial points are awarded instead of 0
        self.assertEqual(row["score"], 40)
        self.assertEqual(row["price_zone"], "🟡 Menuju Discount")
        self.assertEqual(row["action"], "⏳ WAIT")
        self.assertEqual(row["confidence"], "Low")

    def test_confidence_aligns_with_action_and_risk(self):
        from datetime import datetime
        import pandas as pd
        import pytz

        dates = pd.date_range("2026-11-01", periods=10, freq="D")
        df = pd.DataFrame(
            {
                "Date": dates,
                "Open": [100.0] * 10,
                "High": [200.0] + [110.0] * 9,
                "Low": [80.0] * 10,
                "Close": [82.0] * 10,
                "Volume": [1_000_000.0] * 9 + [2_000_000.0],
                "ST_Trend": [1] * 10,
                "ST_Line": [78.0] * 10,
                "ST_Signal": [0] * 9 + [1],
                "UT_Stop": [79.0] * 10,
                "UT_Signal": [0] * 9 + [1],
                "WT1": [-10.0] * 10,
                "WT2": [-15.0] * 10,
                "WT_Cross_Signal": [0] * 9 + [1],
            }
        )
        tz = pytz.timezone("Asia/Jakarta")
        exec_time = tz.localize(datetime(2026, 11, 10, 17, 0))

        with patch("src.stock_scanner.calculate_swing_strength", return_value={
            "swing_high_type": "Strong High",
            "swing_high_price": 200.0,
            "swing_low_type": "Weak Low",
            "swing_low_price": 80.0,
        }):
            sniper_row = stock_scanner.build_smc_summary_row("TEST.JK", "IDXTEST", df, exec_time)

        self.assertEqual(sniper_row["action"], "🔥 SNIPER BUY")
        self.assertEqual(sniper_row["confidence"], "High")

    def test_summarize_swing_strength_counts_both_levels(self):
        import pandas as pd

        results = pd.DataFrame(
            {
                "swing_high_type": ["Strong High", "Weak High"],
                "swing_low_type": ["Weak Low", "Strong Low"],
            }
        )

        summary = stock_scanner.summarize_swing_strength(results)

        self.assertEqual(summary["count"].tolist(), [1, 1, 1, 1])

    def test_parse_args_accepts_sector_limit_and_dry_run(self):
        args = stock_scanner.parse_args(
            ["--sector", "IDXENERGY", "--limit", "5", "--dry-run"]
        )

        self.assertEqual(args.sector, "IDXENERGY")
        self.assertEqual(args.limit, 5)
        self.assertTrue(args.dry_run)

    def test_resolve_sector_selection_limits_tickers(self):
        selected = stock_scanner.resolve_sector_selection("IDXENERGY", 2)

        self.assertEqual(
            selected,
            {"IDXENERGY": stock_scanner.SECTOR_CONFIG["IDXENERGY"][:2]},
        )

    @patch("src.stock_scanner.save_to_bigquery")
    @patch("src.stock_scanner.analyze_sector")
    def test_dry_run_scans_selected_sector_without_upload(self, analyze_sector, save):
        import pandas as pd

        analyze_sector.return_value = pd.DataFrame(
            [{
                "sector": "IDXENERGY",
                "ticker": "TEST.JK",
                "score": 10,
                "action": "WAIT",
                "swing_high_type": "Weak High",
                "swing_low_type": "Weak Low",
            }]
        )

        result = stock_scanner.main(
            ["--sector", "IDXENERGY", "--limit", "1", "--dry-run"]
        )

        self.assertEqual(result, 0)
        analyze_sector.assert_called_once()
        self.assertEqual(analyze_sector.call_args.args[:2], (
            "IDXENERGY", stock_scanner.SECTOR_CONFIG["IDXENERGY"][:1]
        ))
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main()