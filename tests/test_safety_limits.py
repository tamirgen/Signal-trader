"""Hard order limits (safety.py) and their use in trade.place(). Run: python -m unittest -v"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import safety  # noqa: E402
import trade  # noqa: E402


class CheckBuy(unittest.TestCase):
    def test_normal_orders_pass(self):
        for amount in (50, 500, 1000):
            self.assertIsNone(safety.check_buy("NVDA", amount, 0, 0))
        self.assertIsNone(safety.check_buy("BRK.B", 500, 0, 0))

    def test_single_order_limit(self):
        self.assertIn("outside", safety.check_buy("NVDA", 1000.01, 0, 0))
        self.assertIn("outside", safety.check_buy("NVDA", 0.5, 0, 0))
        self.assertIn("outside", safety.check_buy("NVDA", -500, 0, 0))

    def test_per_run_and_gross_limits(self):
        self.assertIn("per-run", safety.check_buy("NVDA", 500, 3600, 0))
        self.assertIn("limit", safety.check_buy("NVDA", 500, 0, 11600))
        self.assertIsNone(safety.check_buy("NVDA", 500, 3500, 8000))

    def test_benchmark_funds_and_bad_symbols_are_refused(self):
        for sym in ("SPY", "VOO", "IVV", "SPLG"):
            self.assertIn("benchmark", safety.check_buy(sym, 500, 0, 0))
        for sym in ("", "nvda", "TOOLONGSYMBOL", "AA PL", "AAPL; rm -rf", None):
            self.assertIn("invalid symbol", safety.check_buy(sym, 500, 0, 0))

    def test_limits_are_at_least_as_strict_as_the_rules(self):
        import common
        sz = common.load_rules()["sizing"]
        self.assertGreaterEqual(safety.MAX_ORDER_USD, sz["per_position_cap_usd"])
        self.assertLessEqual(safety.MAX_ORDER_USD, 2 * sz["per_position_cap_usd"])
        self.assertEqual(safety.NEVER_TRADE, set(common.load_rules()["benchmark"]["never_trade"]))


class PlaceUsesTheLimits(unittest.TestCase):
    def row(self, sym, notional, i=1):
        return {"action": "BUY", "symbol": sym, "notional": notional, "client_order_id": f"c{i}", "mention_id": f"m{i}", "note": ""}

    def run_place(self, rows, open_amounts=()):
        submitted = []
        tc = mock.Mock()
        tc.submit_order.side_effect = lambda req: submitted.append(req.symbol) or SimpleNamespace(status=SimpleNamespace(value="accepted"))
        with mock.patch.object(trade, "fetch_order", return_value=None), mock.patch.object(trade, "save_order"), \
             mock.patch.object(trade, "open_lots", return_value=[{"amt": a} for a in open_amounts]):
            trade.place(mock.Mock(), tc, rows)
        return submitted

    def test_oversized_and_benchmark_orders_are_never_sent(self):
        rows = [self.row("NVDA", 5000, 1), self.row("SPY", 500, 2), self.row("AAPL", 500, 3)]
        sent = self.run_place(rows)
        self.assertEqual(sent, ["AAPL"])
        self.assertEqual([r["action"] for r in rows], ["BLOCKED", "BLOCKED", "BUY"])

    def test_per_run_limit_stops_a_runaway_plan(self):
        rows = [self.row(s, 1000, i) for i, s in enumerate("AAAA BBBB CCCC DDDD EEEE FFFF".split())]
        sent = self.run_place(rows)
        self.assertEqual(len(sent), 4)                        # $4,000 per run, the rest are blocked
        self.assertEqual([r["action"] for r in rows].count("BLOCKED"), 2)


if __name__ == "__main__":
    unittest.main()
