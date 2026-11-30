"""Tests for the mobile app's data. No network."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app_data  # noqa: E402


def row(ticker, entry_px, qty, mark, entry_date="2026-11-27", status="open", book="speaker", spy=(600.0, 612.0)):
    return {"ticker": ticker, "status": status, "entry_px": entry_px, "qty": qty, "mark_px": mark,
            "entry_date": entry_date, "exit_date": None, "hold_days": 60, "book": book, "theme": None,
            "podcast": "All-In", "reasoning": "because", "ret": mark / entry_px - 1, "pnl": qty * (mark - entry_px),
            "spy_entry_px": spy[0], "spy_qty": qty * entry_px / spy[0], "spy_mark_px": spy[1]}


class Build(unittest.TestCase):
    def test_summary_and_position_math(self):
        rows = [row("AAPL", 100, 5, 110), row("NVDA", 200, 2.5, 190)]
        d = app_data.build(rows, {"AAPL": {"last": 110, "prev": 104}, "NVDA": {"last": 190, "prev": 195}},
                           "2026-11-30", "t", True, {"AAPL": "Apple Inc."})
        s = d["summary"]
        self.assertAlmostEqual(s["invested"], 1000)
        self.assertAlmostEqual(s["value"], 550 + 475)
        self.assertAlmostEqual(s["pnl"], 25)
        self.assertAlmostEqual(s["spy_pct"], 0.02)
        self.assertAlmostEqual(s["diff"], 25 - 20)
        aapl = next(p for p in d["positions"] if p["ticker"] == "AAPL")
        self.assertEqual(aapl["name"], "Apple Inc.")
        self.assertAlmostEqual(aapl["day_pnl"], 5 * (110 - 104))      # vs previous close
        self.assertEqual([p["ticker"] for p in d["positions"]], ["AAPL", "NVDA"])   # biggest first

    def test_bought_today_measures_the_day_from_the_entry_price(self):
        d = app_data.build([row("AAPL", 100, 5, 103, entry_date="2026-11-30")], {"AAPL": {"last": 103, "prev": 99}},
                           "2026-11-30", "t", True)
        self.assertAlmostEqual(d["positions"][0]["day_pnl"], 5 * 3)

    def test_top_ups_are_one_position_with_average_cost(self):
        rows = [row("NVDA", 100, 5, 120), row("NVDA", 120, 5, 120, entry_date="2026-12-02")]
        d = app_data.build(rows, {"NVDA": {"last": 120, "prev": 119}}, "2026-12-03", "t", False)
        [p] = d["positions"]
        self.assertEqual(p["lots"], 2)
        self.assertAlmostEqual(p["qty"], 10)
        self.assertAlmostEqual(p["avg_cost"], 110)

    def test_closed_lots_are_listed_separately(self):
        rows = [row("AAPL", 100, 5, 110, status="closed"), row("QQQ", 100, 5, 101)]
        d = app_data.build(rows, {"QQQ": {"last": 101, "prev": 100}}, "2026-12-03", "t", False)
        self.assertEqual([c["ticker"] for c in d["closed"]], ["AAPL"])
        self.assertEqual([p["ticker"] for p in d["positions"]], ["QQQ"])

    def test_finished_positions_are_compared_with_the_same_dollars_in_the_sp500(self):
        rows = [row("AAPL", 100, 5, 120, status="closed", spy=(600.0, 612.0)),      # +20% vs S&P +2%
                row("NVDA", 100, 5, 90, status="closed", spy=(600.0, 612.0)),       # -10% vs S&P +2%
                row("QQQ", 100, 5, 101)]
        d = app_data.build(rows, {"QQQ": {"last": 101, "prev": 100}}, "2027-03-01", "t", False)
        f = d["finished"]
        self.assertEqual(f["positions"], 2)
        self.assertAlmostEqual(f["pnl"], 5 * 20 + 5 * -10)
        self.assertAlmostEqual(f["spy_pnl"], 1000 * 0.02)
        self.assertAlmostEqual(f["diff"], 50 - 20)
        self.assertEqual(f["beat_spy"], 1)
        self.assertEqual(d["next_exit"], d["positions"][0]["planned_exit"])      # only QQQ is still running

    def test_no_finished_summary_until_a_position_finishes(self):
        d = app_data.build([row("QQQ", 100, 5, 101)], {"QQQ": {"last": 101, "prev": 100}}, "2026-12-01", "t", True)
        self.assertIsNone(d["finished"])
        self.assertTrue(d["next_exit"])

    def test_display_rate_is_carried_and_amounts_stay_in_dollars(self):
        fx = {"currency": "EUR", "per_usd": 0.86, "date": "2026-11-27", "source": "ECB"}
        d = app_data.build([row("AAPL", 100, 5, 110)], {"AAPL": {"last": 110, "prev": 104}}, "2026-11-30", "t", True, fx=fx)
        self.assertEqual(d["fx"], fx)
        self.assertAlmostEqual(d["summary"]["value"], 550)              # still US dollars; the app converts for display
        self.assertIsNone(app_data.build([], {}, "2026-11-30", "t", True)["fx"])

    def test_contest_view_shows_longs_and_shorts_with_their_reasons(self):
        state = {"window": {"state": "running", "day": 3, "days_total": 60}, "baseline": {"equity": 100000, "spy": 600}, "summary": {"active_ret": 0.01},
                 "halt": None, "series": [{"date": "2026-12-01", "ours": 0, "spy": 0}],
                 "account": {"equity": 100_000.0, "cash": 80_000.0, "buying_power": 150_000.0, "long_mv": 30_000.0, "short_mv": 10_000.0},
                 "positions": [
                     {"symbol": "NVDA", "side": "long", "qty": 10, "avg_entry": 100.0, "last": 110.0, "value": 1100.0, "pnl": 100.0, "day_pct": 0.02},
                     {"symbol": "TSLA", "side": "short", "qty": 5, "avg_entry": 200.0, "last": 190.0, "value": -950.0, "pnl": 50.0, "day_pct": -0.03}]}
        v = app_data.contest_view(state, {"TSLA": {"reason": "Margins are falling", "source": "discretionary"}})
        nv, ts = v["positions"]
        self.assertEqual((nv["side"], nv["value"], round(nv["pnl_pct"], 3)), ("long", 1100.0, 0.1))
        self.assertEqual((ts["side"], ts["value"], round(ts["pnl_pct"], 3)), ("short", 950.0, 0.05))   # profit on the short: +$50 on $1,000
        self.assertAlmostEqual(ts["day_pct"], 0.03)                                                   # price fell 3%, the short gained 3%
        self.assertEqual((ts["why"], ts["source"]), ("Margins are falling", "discretionary"))
        self.assertAlmostEqual(v["account"]["gross_x"], 2050 / 100_000)
        self.assertAlmostEqual(v["account"]["net_pct"], 150 / 100_000)
        d = app_data.build([], {}, "2026-12-02", "t", True, contest_state=state)
        self.assertEqual(d["contest"]["window"]["day"], 3)
        self.assertIsNone(app_data.build([], {}, "2026-12-02", "t", True)["contest"])

    def test_nothing_held_yet(self):
        d = app_data.build([{"ticker": "AAPL", "status": "not placed"}], {}, "2026-11-27", "t", True)
        self.assertEqual((d["positions"], d["summary"]), ([], None))


if __name__ == "__main__":
    unittest.main()
