"""Tests for the active portfolio's risk limits. Run: python -m unittest -v"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import risk  # noqa: E402

L = risk.Limits()
EQ = 100_000.0
GOOD = {"asset_class": "us_equity", "tradable": True, "status": "active", "exchange": "NASDAQ", "name": "Apple Inc.",
        "shortable": True, "easy_to_borrow": True}


def check(symbol="AAPL", side="buy", value=10_000, positions=None, price=200.0, asset=GOOD, halt=None, equity=EQ):
    return risk.check_order(symbol, side, value, equity, positions or {}, L, price, asset, halt)


class Limits(unittest.TestCase):
    def test_rules_can_tighten_but_never_loosen(self):
        tighter = risk.limits_from_rules({"risk": {"max_gross_x": 1.5, "max_position_pct": 0.10, "halt_daily_loss_pct": 0.03}})
        self.assertEqual((tighter.max_gross_x, tighter.max_position_pct, tighter.halt_daily_loss_pct), (1.5, 0.10, 0.03))
        looser = risk.limits_from_rules({"risk": {"max_gross_x": 5, "max_position_pct": 0.9, "halt_drawdown_pct": 0.5,
                                                  "min_price": 1, "max_orders_per_run": 500, "max_net_short_pct": 3}})
        self.assertEqual(looser, risk.Limits())
        self.assertEqual(risk.limits_from_rules(None), risk.Limits())
        self.assertEqual(risk.limits_from_rules({"risk": {"max_positions": 99}}).max_positions, 20)
        self.assertEqual(risk.limits_from_rules({"risk": {"max_positions": 12}}).max_positions, 12)


SECT = {"AAPL": "Technology", "NVDA": "Technology", "JPM": "Financials", "AER": "Industrials"}
SL = risk.Limits(max_sector_pct=0.30)  # explicit; the real backstop is 0.60


class Sectors(unittest.TestCase):
    def test_a_buy_cannot_push_one_sector_over_the_cap(self):
        held = {"NVDA": 25_000.0}
        self.assertIn("Technology would be", risk.sector_problem("AAPL", "buy", 6_000, EQ, held, SECT, SL))
        self.assertIsNone(risk.sector_problem("AAPL", "buy", 5_000, EQ, held, SECT, SL))      # exactly 30%
        self.assertIsNone(risk.sector_problem("JPM", "buy", 20_000, EQ, held, SECT, SL))      # another sector has room

    def test_sells_are_always_allowed_and_unlisted_buys_are_refused(self):
        self.assertIsNone(risk.sector_problem("NVDA", "sell", 5_000, EQ, {"NVDA": 40_000.0}, SECT, SL))
        self.assertIn("no sector on file", risk.sector_problem("ZZZ", "buy", 500, EQ, {}, SECT, SL))
        self.assertIsNone(risk.sector_problem("ZZZ", "buy", 500, EQ, {}, {}, SL))             # no sector file: check is off

    def test_rules_can_tighten_the_cap_but_not_pass_sixty_percent(self):
        self.assertEqual(risk.limits_from_rules({"risk": {"max_sector_pct": 0.3}}).max_sector_pct, 0.3)
        self.assertEqual(risk.limits_from_rules({"risk": {"max_sector_pct": 0.9}}).max_sector_pct, 0.6)

    def test_the_sector_file_lists_every_name_once(self):
        m = risk.load_sectors()
        self.assertEqual(m["CIBR"], "Technology")
        self.assertEqual(m["AER"], "Industrials")
        import yaml
        raw = yaml.safe_load((Path(__file__).resolve().parents[1] / "sectors.yaml").read_text())
        names = [s for syms in raw.values() for s in syms]
        self.assertEqual(len(names), len(set(names)), "a symbol is listed under two sectors")


class Orders(unittest.TestCase):
    def test_a_normal_buy_passes(self):
        self.assertIsNone(check())

    def test_at_most_twenty_open_positions(self):
        names = [chr(65 + i) * 2 for i in range(20)]            # AA, BB, ... valid symbols
        full = {n: 1000.0 for n in names}
        self.assertIn("20 open positions", check(symbol="AAPL", value=1000, positions=full))
        self.assertIsNone(check(symbol=names[3], value=500, positions=full))          # adding to a held name is fine
        self.assertIsNone(check(symbol=names[3], side="sell", value=500, positions=full))
        self.assertIsNone(check(symbol="AAPL", value=1000, positions={**full, names[0]: 0.0}))   # a closed name does not count

    def test_position_size_limit(self):
        self.assertIn("above 20% of equity", check(value=20_000.01))
        self.assertIsNone(check(value=20_000))
        # adding to an existing position counts the whole position
        self.assertIn("above 20%", check(value=10_000, positions={"AAPL": 15_000}))

    def test_total_exposure_limit(self):
        book = {f"S{i}": 19_000.0 for i in range(10)}            # $190k gross on $100k equity
        self.assertIn("above 2.0x equity", check(value=15_000, positions=book))
        self.assertIsNone(check(value=10_000, positions=book))

    def test_short_selling_and_its_limits(self):
        self.assertIsNone(check(side="sell", value=10_000))                              # opens a short
        self.assertIn("cannot be shorted", check(side="sell", asset={**GOOD, "easy_to_borrow": False}))
        self.assertIn("cannot be shorted", check(side="sell", asset={**GOOD, "shortable": False}))
        shorts = {"A": -20_000.0, "B": -20_000.0, "C": -9_000.0}
        self.assertIn("short exposure", check(side="sell", value=3_000, positions=shorts))   # would pass 50%

    def test_reductions_are_always_allowed_even_when_halted(self):
        self.assertIsNone(check(side="sell", value=5_000, positions={"AAPL": 10_000}, halt="down 6% today"))
        self.assertIsNone(check(side="buy", value=5_000, positions={"AAPL": -10_000}, halt="down 6% today"))
        self.assertIn("halted", check(side="buy", value=5_000, halt="down 6% today"))

    def test_flipping_through_zero_counts_as_a_new_position(self):
        self.assertIn("above 20%", check(side="sell", value=45_000, positions={"AAPL": 10_000}))   # long 10k -> short 35k

    def test_instrument_rules(self):
        self.assertIn("benchmark", check(symbol="SPY"))
        self.assertIn("price", check(price=4.99))
        self.assertIn("major exchange", check(asset={**GOOD, "exchange": "OTC"}))
        self.assertIn("leveraged", check(asset={**GOOD, "name": "ProShares UltraPro QQQ"}))
        self.assertIn("leveraged", check(asset={**GOOD, "name": "Direxion Daily Semiconductor Bull 3X Shares"}))
        self.assertIn("US stocks", check(asset={**GOOD, "asset_class": "crypto"}))
        self.assertIn("not tradable", check(asset={**GOOD, "tradable": False}))
        self.assertIn("no asset information", check(asset=None))
        for bad in ("", "aapl", "TOOLONGSYMBOL", "A B"):
            self.assertIn("invalid symbol", check(symbol=bad))

    def test_bad_inputs(self):
        self.assertIn("positive", check(value=0))
        self.assertIn("positive", check(value=-5))
        self.assertIn("positive", check(equity=0))
        self.assertIn("invalid side", check(side="short"))


class Halts(unittest.TestCase):
    def test_daily_loss_and_drawdown_halts(self):
        self.assertIsNone(risk.halted_reason(98_000, 100_000, 100_000, L))
        self.assertIn("today", risk.halted_reason(94_900, 100_000, 100_000, L))
        self.assertIn("peak", risk.halted_reason(84_000, 85_000, 100_000, L))          # -16% from peak, -1% today
        self.assertIsNone(risk.halted_reason(90_000, None, None, L))                   # no history: no halt

    def test_exposure_helpers(self):
        book = {"A": 30_000.0, "B": -10_000.0}
        self.assertEqual((risk.gross(book), risk.net_short(book)), (40_000.0, 10_000.0))
        self.assertAlmostEqual(risk.net_exposure(book, 100_000), 0.2)


if __name__ == "__main__":
    unittest.main()
