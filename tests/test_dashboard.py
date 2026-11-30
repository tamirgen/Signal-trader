"""The dashboard's contest section renders for every state. Run: python -m unittest -v"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import monitor  # noqa: E402

ACCT = {"equity": 102_800.0, "cash": 90_000.0, "buying_power": 180_000.0, "long_mv": 24_000.0, "short_mv": 9_500.0}
POS = [{"symbol": "NVDA", "side": "long", "qty": 60, "avg_entry": 140.0, "last": 151.0, "value": 9_060.0, "pnl": 660.0, "day_pct": 0.01},
       {"symbol": "TSLA", "side": "short", "qty": 40, "avg_entry": 250.0, "last": 238.0, "value": -9_520.0, "pnl": 480.0, "day_pct": 0.02}]
SUMMARY = {"baseline_equity": 100_000.0, "equity": 102_800.0, "active_pnl": 2_800.0, "active_ret": 0.028, "passive_value": 101_440.0,
           "passive_pnl": 1_440.0, "passive_ret": 0.0144, "diff": 1_360.0, "diff_ret": 0.0136, "avg_net_exposure": 0.55,
           "matched_ret": 0.0079, "matched_pnl": 790.0, "skill_ret": 0.0201, "max_drawdown": -0.011, "daily_vol": 0.006}


def state(kind, halt=None):
    w = {"running": {"state": "running", "day": 12, "days_total": 60, "start": "2026-12-01", "end": "2027-01-30"},
         "not_started": {"state": "not_started", "day": 0, "days_total": 60, "start": "2026-12-01", "end": "2027-01-30"},
         "finished": {"state": "finished", "day": 60, "days_total": 60, "start": "2026-12-01", "end": "2027-01-30"}}[kind]
    series = [{"date": f"2026-12-{i + 1:02d}", "ours": 100.0 * i, "spy": 50.0 * i} for i in range(5)]
    return {"window": w, "account": ACCT, "positions": POS, "halt": halt, "summary": SUMMARY if kind != "not_started" else None, "series": series}


class ContestSection(unittest.TestCase):
    def test_no_keys(self):
        self.assertIn("needs the Alpaca keys", monitor.contest_html(None))

    def test_not_started(self):
        html = monitor.contest_html(state("not_started"))
        self.assertIn("starts on <b>2026-12-01</b>", html)
        self.assertNotIn("Active portfolio", html)

    def test_running_shows_the_three_lines_and_risk(self):
        html = monitor.contest_html(state("running"))
        for text in ("Day", "12 of 60", "Active portfolio", "S&amp;P 500, same start", "S&amp;P at our average exposure",
                     "Selection vs that line", "Worst drop so far", "gross", "<polyline"):
            self.assertIn(text, html)

    def test_finished_is_marked_final_and_halt_is_shown(self):
        self.assertIn("final", monitor.contest_html(state("finished")))
        self.assertIn("halted", monitor.contest_html(state("running", halt="down 5.2% today")))

    def test_the_whole_page_renders_with_a_contest(self):
        page = monitor.render([], [], 0, True, None, None, None, False, None, state("running"))
        self.assertIn("The contest", page)
        self.assertIn("Phone view", page)


if __name__ == "__main__":
    unittest.main()
