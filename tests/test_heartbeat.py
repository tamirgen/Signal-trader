"""Heartbeat slots and wording. Run: python -m unittest -v"""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import heartbeat  # noqa: E402

ET = ZoneInfo("America/New_York")
ACCT = {"equity": 100_500.0, "last_equity": 100_000.0, "cash": 50_000.0, "buying_power": 1.0, "long_mv": 60_000.0, "short_mv": -10_000.0}
SUM = {"active_ret": 0.005, "passive_ret": 0.002, "diff": 300.0}


def st(state="running", halt=None, summary=SUM):
    return {"account": ACCT, "positions": [1, 2, 3], "halt": halt, "summary": summary,
            "window": {"state": state, "day": 3, "days_total": 60, "start": "2026-12-01"}}


class Slots(unittest.TestCase):
    def test_windows(self):
        at = lambda h, m: dt.datetime(2026, 12, 1, h, m, tzinfo=ET)  # noqa: E731
        self.assertIsNone(heartbeat.slot_for(at(1, 59)))
        self.assertIsNone(heartbeat.slot_for(at(9, 29)))
        self.assertEqual(heartbeat.slot_for(at(9, 35)), "open")
        self.assertIsNone(heartbeat.slot_for(at(12, 0)))
        self.assertIsNone(heartbeat.slot_for(at(15, 7)))
        self.assertEqual(heartbeat.slot_for(at(16, 10)), "close")
        self.assertEqual(heartbeat.slot_for(at(18, 0)), "close")


class Wording(unittest.TestCase):
    def test_open(self):
        title, body = heartbeat.message(st(), "open", 0)
        self.assertIn("Market open", title)
        self.assertIn("day 3 of 60", title)
        self.assertIn("+0.50%", body)
        self.assertIn("invested 70%", body)

    def test_close_counts_trades(self):
        self.assertIn("Trades today: 2", heartbeat.message(st(), "close", 2)[1])
        self.assertIn("No trades today", heartbeat.message(st(), "close", 0)[1])

    def test_before_start_halt_and_missing_summary(self):
        title, body = heartbeat.message(st("not_started", halt="down 5.2% today", summary=None), "open", 0)
        self.assertIn("starts 2026-12-01", title)
        self.assertIn("HALTED", body)
        self.assertNotIn("Contest:", body)


if __name__ == "__main__":
    unittest.main()


class Marker(unittest.TestCase):
    def test_new_day_and_old_format(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            old = heartbeat.MARKER
            heartbeat.MARKER = Path(d) / "hb.json"
            try:
                self.assertEqual(heartbeat.load_marker("2026-12-02"), {"date": "2026-12-02", "slots": [], "trades": 0})
                heartbeat.MARKER.write_text(json.dumps({"2026-12-01": ["open", "close"]}))
                self.assertEqual(heartbeat.load_marker("2026-12-01")["slots"], ["open", "close"])
                self.assertEqual(heartbeat.load_marker("2026-12-02")["slots"], [])        # a new day starts fresh
                heartbeat.MARKER.write_text(json.dumps({"date": "2026-12-02", "slots": ["open"], "trades": 6}))
                self.assertEqual(heartbeat.load_marker("2026-12-02")["trades"], 6)
            finally:
                heartbeat.MARKER = old
