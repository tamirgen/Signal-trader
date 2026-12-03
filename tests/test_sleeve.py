"""The $10K budget test: NAV, and the S&P twin that only ever buys."""
import json, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common, contest, risk, sleeve  # noqa: E402

B = lambda usd, px, i="x": {"id": i, "side": "buy", "usd": usd, "spy_px": px}
S = lambda usd, i="y": {"id": i, "side": "sell", "usd": usd, "spy_px": None}


class Twin(unittest.TestCase):
    def test_start_then_buy_adds_sp500_dollars(self):
        t = sleeve.twin([B(3000, 600), B(1000, 500)], spy_now=660)
        self.assertAlmostEqual(t["capital"], 4000)
        self.assertAlmostEqual(t["spy_units"], 3000 / 600 + 1000 / 500)
        self.assertAlmostEqual(t["spy_pnl"], 7 * 660 - 4000)

    def test_selling_never_sells_the_sp500(self):
        t = sleeve.twin([B(3000, 600), S(3000)], spy_now=660)
        self.assertAlmostEqual(t["spy_units"], 5.0)           # still all there
        self.assertAlmostEqual(t["capital"], 3000)

    def test_rebuying_with_sale_money_adds_nothing_new(self):
        t = sleeve.twin([B(3000, 600), S(2000), B(2000, 700)], spy_now=660)
        self.assertAlmostEqual(t["capital"], 3000)            # those 2000 dollars were already in the S&P
        self.assertAlmostEqual(t["spy_units"], 5.0)

    def test_only_a_new_high_of_invested_money_adds(self):
        t = sleeve.twin([B(3000, 600), S(1000), B(1500, 600)], spy_now=600)   # net 3500: only 500 is new
        self.assertAlmostEqual(t["capital"], 3500)
        self.assertAlmostEqual(t["spy_units"], 3500 / 600)

    def test_empty(self):
        self.assertEqual(sleeve.twin([], 600)["capital"], 0)


class Summary(unittest.TestCase):
    def test_nav_and_diff(self):
        m = sleeve.summary(10_000, 101_000, 101_300, [B(3000, 600)], 606, 3200, [10_000, 10_300])
        self.assertAlmostEqual(m["nav"], 10_300)
        self.assertAlmostEqual(m["active_pnl"], 300)
        self.assertAlmostEqual(m["passive_pnl"], 30)          # 5 units * 6
        self.assertAlmostEqual(m["diff"], 270)
        self.assertAlmostEqual(m["cash"], 10_300 - 3200)
        self.assertAlmostEqual(m["active_ret"], 0.10)         # on the 3000 put in

    def test_series_skips_rows_without_numbers(self):
        rows = [{"date": "2026-12-04", "ours_pnl": "10", "spy_pnl": "5", "capital": "1000"}, {"date": "2026-12-05"}]
        self.assertEqual(len(sleeve.series(rows)), 1)


class Rules(unittest.TestCase):
    def test_live_rules_are_long_only_without_leverage(self):
        lim = risk.limits_from_rules(common.load_rules())
        self.assertEqual(lim.max_gross_x, 1.0)
        self.assertEqual(lim.max_net_short_pct, 0.0)
        self.assertEqual(common.load_rules()["contest"]["budget_usd"], 10000)

    def test_a_short_and_a_leveraged_buy_are_refused(self):
        lim = risk.limits_from_rules(common.load_rules())
        asset = {"asset_class": "us_equity", "tradable": True, "status": "active", "exchange": "NASDAQ", "name": "X Inc",
                 "shortable": True, "easy_to_borrow": True}
        self.assertTrue(risk.check_order("AAPL", "sell", 500, 10_000, {}, lim, 300, asset))
        self.assertTrue(risk.check_order("AAPL", "buy", 2500, 10_000, {}, lim, 300, asset))            # above 20% of $10K
        self.assertIsNone(risk.check_order("AAPL", "buy", 1500, 10_000, {}, lim, 300, asset))


class BudgetMode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        st = Path(self.tmp.name)
        for p in [mock.patch.object(contest, "STATE", st), mock.patch.object(contest, "BASELINE_PATH", st / "contest.json"),
                  mock.patch.object(contest, "LOG_PATH", st / "log.csv"), mock.patch.object(contest, "PORTFOLIO_PATH", st / "portfolio.json"),
                  mock.patch.object(contest, "FINAL_PATH", st / "final.json"), mock.patch.object(sleeve, "LEDGER_PATH", st / "ledger.json"),
                  mock.patch.object(contest, "latest_prices", lambda syms, feed: {"SPY": 600.0})]:
            p.start(); self.addCleanup(p.stop)
        self.rules = {**common.load_rules(), "contest": {"start_date": "2026-12-04", "days": 60, "budget_usd": 10_000}}

    def broker(self, equity):
        pos = SimpleNamespace(symbol="AAPL", side=SimpleNamespace(value="long"), qty="10", avg_entry_price="300", current_price="320",
                              market_value="3200", unrealized_pl="200", change_today="0.01")
        import datetime as dt
        ts = [int(dt.datetime(2026, 12, 3, 20).timestamp())]
        return SimpleNamespace(
            get_account=lambda: SimpleNamespace(equity=str(equity), last_equity="101000", cash="98000", buying_power="1", long_market_value="3200", short_market_value="0"),
            get_all_positions=lambda: [pos], get_clock=lambda: SimpleNamespace(is_open=True),
            get_portfolio_history=lambda req: SimpleNamespace(timestamp=ts, equity=[101_000.0]))

    def test_day_zero_sets_budget_and_seeds_the_sp500(self):
        D = __import__("datetime").date
        s = contest.snapshot(self.broker(101_000.0), self.rules, D(2026, 12, 4))
        self.assertAlmostEqual(s["account"]["equity"], 10_000)            # the budget is the whole account
        self.assertAlmostEqual(s["account"]["cash"], 10_000 - 3200)
        base = json.loads((self.tmp_path("contest.json")).read_text())
        self.assertEqual(base["eq_raw"], 101_000.0)
        self.assertEqual(sleeve.read_ledger()[0]["usd"], 3200)
        s2 = contest.collect(self.broker(101_150.0), self.rules, D(2026, 12, 5))
        self.assertAlmostEqual(s2["summary"]["nav"], 10_150)
        self.assertAlmostEqual(s2["summary"]["capital"], 3200)

    def test_no_fake_day_change_before_day_zero(self):
        D = __import__("datetime").date
        s = contest.collect(self.broker(101_000.0), self.rules, D(2026, 12, 3))
        self.assertEqual(s["account"]["equity"], s["account"]["last_equity"])

    def tmp_path(self, n):
        return Path(self.tmp.name) / n


if __name__ == "__main__":
    unittest.main()
