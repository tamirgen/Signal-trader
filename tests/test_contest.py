"""Tests for the contest scorekeeper. No network: the broker is faked. Run: python -m unittest -v"""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import common  # noqa: E402
import contest  # noqa: E402

D = dt.date.fromisoformat
RULES = {**common.load_rules(), "contest": {"start_date": "2026-12-01", "days": 60}, "risk": {}}   # the old $100K contest settings, independent of the live rules


class Pure(unittest.TestCase):
    def test_window_is_sixty_calendar_days(self):
        start, end = contest.window(RULES)
        self.assertEqual((start, end), (D("2026-12-01"), D("2027-01-30")))

    def test_day_info(self):
        s, e = contest.window(RULES)
        self.assertEqual(contest.day_info(D("2026-11-30"), s, e)["state"], "not_started")
        self.assertEqual(contest.day_info(D("2026-12-01"), s, e)["day"], 0)
        i = contest.day_info(D("2026-12-31"), s, e)
        self.assertEqual((i["state"], i["day"], i["days_left"]), ("running", 30, 30))
        self.assertEqual(contest.day_info(D("2027-01-30"), s, e)["state"], "running")
        self.assertEqual(contest.day_info(D("2027-01-31"), s, e)["state"], "finished")

    def test_drawdown_and_volatility(self):
        self.assertAlmostEqual(contest.max_drawdown([100, 110, 99, 105]), 99 / 110 - 1)
        self.assertEqual(contest.max_drawdown([100, 101, 102]), 0.0)
        self.assertIsNone(contest.max_drawdown([]))
        self.assertIsNone(contest.daily_vol([100, 101]))
        self.assertGreater(contest.daily_vol([100, 102, 99, 103]), 0)

    def test_average_net_exposure_counts_shorts_against_longs(self):
        rows = [{"equity": "100000", "long_mv": "150000", "short_mv": "30000"},      # +1.2
                {"equity": "100000", "long_mv": "20000", "short_mv": "0"}]            # +0.2
        self.assertAlmostEqual(contest.avg_net_exposure(rows), 0.7)
        self.assertIsNone(contest.avg_net_exposure([]))

    def test_summary_separates_skill_from_being_invested(self):
        base = {"equity": 100_000.0, "spy": 600.0}
        # S&P +10%. The active book made +12% while on average only 50% invested: more than the matched +5%.
        rows = [{"equity": "100000", "long_mv": "50000", "short_mv": "0"}]
        s = contest.summarize(base, 112_000.0, 660.0, [100_000, 90_000, 112_000], rows)
        self.assertAlmostEqual(s["active_ret"], 0.12)
        self.assertAlmostEqual(s["passive_ret"], 0.10)
        self.assertAlmostEqual(s["diff"], 2_000.0)
        self.assertAlmostEqual(s["matched_ret"], 0.05)
        self.assertAlmostEqual(s["skill_ret"], 0.07)
        self.assertAlmostEqual(s["max_drawdown"], -0.10)
        # Pure leverage: 2x invested, S&P +10%, active +20%: beats the S&P but adds nothing over the matched line.
        lev = contest.summarize(base, 120_000.0, 660.0, [100_000, 120_000], [{"equity": "100000", "long_mv": "200000", "short_mv": "0"}])
        self.assertGreater(lev["diff"], 0)
        self.assertAlmostEqual(lev["skill_ret"], 0.0)

    def test_chart_series_starts_at_zero_and_tracks_both_lines(self):
        base = {"date": "2026-12-01", "equity": 100_000.0, "spy": 600.0}
        rows = [{"date": "2026-12-01", "equity": "100000", "long_mv": "0", "short_mv": "0", "spy": "600"},
                {"date": "2026-12-02", "equity": "101000", "long_mv": "0", "short_mv": "0", "spy": "606"},
                {"date": "2026-12-03", "equity": "99000", "long_mv": "0", "short_mv": "0", "spy": "612"}]
        pts = contest.series(rows, base)
        self.assertEqual([p["date"] for p in pts], ["2026-12-01", "2026-12-02", "2026-12-03"])
        self.assertEqual(pts[0]["ours"], 0.0)
        self.assertAlmostEqual(pts[1]["ours_pct"], 0.01)
        self.assertAlmostEqual(pts[1]["spy"], 1_000.0)                 # S&P +1% on $100,000
        self.assertAlmostEqual(pts[2]["ours"], -1_000.0)

    def test_log_keeps_one_row_per_day(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "log.csv"
            r = lambda day, eq: {"date": day, "equity": eq, "long_mv": "0", "short_mv": "0", "spy": "600"}  # noqa: E731
            contest.upsert_log(r("2026-12-02", "100100"), p)
            contest.upsert_log(r("2026-12-01", "100000"), p)
            contest.upsert_log(r("2026-12-02", "100250"), p)                  # later the same day replaces the earlier row
            rows = contest.read_log(p)
            self.assertEqual([x["date"] for x in rows], ["2026-12-01", "2026-12-02"])
            self.assertEqual(rows[1]["equity"], "100250")


def fake_broker(equity=100_000.0, open_=True):
    ts = [int(dt.datetime(2026, 12, 1, 21, tzinfo=dt.timezone.utc).timestamp()), int(dt.datetime(2026, 12, 2, 21, tzinfo=dt.timezone.utc).timestamp())]
    pos = SimpleNamespace(symbol="AAPL", side=SimpleNamespace(value="long"), qty="2", avg_entry_price="100", current_price="101",
                          market_value="202", unrealized_pl="2", change_today="0.01")
    short = SimpleNamespace(symbol="TSLA", side=SimpleNamespace(value="short"), qty="-3", avg_entry_price="50", current_price="48",
                            market_value="-144", unrealized_pl="6", change_today="-0.02")
    return SimpleNamespace(
        get_account=lambda: SimpleNamespace(equity=str(equity), last_equity="100000", cash="97000", buying_power="190000",
                                            long_market_value="202", short_market_value="-144"),
        get_all_positions=lambda: [pos, short],
        get_portfolio_history=lambda req: SimpleNamespace(timestamp=ts, equity=[100_000.0, equity]),
        get_clock=lambda: SimpleNamespace(is_open=open_))


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        st = Path(self.tmp.name)
        patches = [mock.patch.object(contest, "STATE", st), mock.patch.object(contest, "BASELINE_PATH", st / "contest.json"),
                   mock.patch.object(contest, "LOG_PATH", st / "log.csv"), mock.patch.object(contest, "PORTFOLIO_PATH", st / "portfolio.json"),
                   mock.patch.object(contest, "FINAL_PATH", st / "final.json"),
                   mock.patch.object(contest, "latest_prices", lambda syms, feed: {"SPY": 600.0})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.st = st

    def test_positions_include_shorts_with_negative_value(self):
        s = contest.collect(fake_broker(), RULES, D("2026-11-30"))
        self.assertEqual({p["symbol"]: p["side"] for p in s["positions"]}, {"AAPL": "long", "TSLA": "short"})
        self.assertAlmostEqual(next(p for p in s["positions"] if p["symbol"] == "TSLA")["value"], -144.0)
        self.assertEqual(s["window"]["state"], "not_started")
        self.assertIsNone(s["baseline"])

    def test_nothing_is_recorded_before_day_zero(self):
        contest.snapshot(fake_broker(), RULES, D("2026-11-30"))
        self.assertFalse((self.st / "contest.json").exists())
        self.assertTrue((self.st / "portfolio.json").exists())

    def test_day_zero_is_recorded_once_and_only_while_the_market_is_open(self):
        contest.snapshot(fake_broker(open_=False), RULES, D("2026-12-01"))
        self.assertFalse((self.st / "contest.json").exists())                       # market closed: not a valid Day 0 price
        contest.snapshot(fake_broker(equity=100_000.0), RULES, D("2026-12-01"))
        base = json.loads((self.st / "contest.json").read_text())
        self.assertEqual((base["equity"], base["spy"]), (100_000.0, 600.0))
        contest.snapshot(fake_broker(equity=105_000.0), RULES, D("2026-12-02"))
        self.assertEqual(json.loads((self.st / "contest.json").read_text())["equity"], 100_000.0)   # never overwritten
        self.assertEqual(len(contest.read_log(self.st / "log.csv")), 2)

    def test_summary_appears_after_day_zero(self):
        contest.snapshot(fake_broker(), RULES, D("2026-12-01"))
        s = contest.snapshot(fake_broker(equity=101_000.0), RULES, D("2026-12-02"))
        self.assertAlmostEqual(s["summary"]["active_ret"], 0.01)
        self.assertEqual(s["window"]["day"], 1)

    def test_result_is_frozen_after_the_window_ends(self):
        contest.snapshot(fake_broker(), RULES, D("2026-12-01"))
        contest.snapshot(fake_broker(equity=110_000.0), RULES, D("2027-02-01"))
        final = json.loads((self.st / "final.json").read_text())
        self.assertTrue(final["final"])
        contest.snapshot(fake_broker(equity=50_000.0), RULES, D("2027-02-02"))
        self.assertAlmostEqual(json.loads((self.st / "final.json").read_text())["summary"]["active_ret"], 0.10)   # not rewritten


if __name__ == "__main__":
    unittest.main()
