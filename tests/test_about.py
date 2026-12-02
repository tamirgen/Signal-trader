import unittest, yaml
from pathlib import Path
import app_data

class AboutTest(unittest.TestCase):
    def test_every_ticket_ticker_has_a_description(self):
        about = app_data.load_about()
        for f in Path("tickets").glob("*.yaml"):
            doc = yaml.safe_load(f.read_text()) or {}
            for t in doc.get("tickets", []):
                self.assertIn(t["symbol"], about, f"{t['symbol']} needs an entry in about.yaml")

    def test_entries_have_kind_and_text(self):
        for k, v in app_data.load_about().items():
            self.assertTrue(v.get("kind") and v.get("text"), k)

    def test_contest_view_carries_about(self):
        st = {"positions": [{"symbol": "MU", "side": "long", "qty": 1, "avg_entry": 1.0, "last": 1.0, "value": 1.0, "pnl": 0.0}],
              "account": {"equity": 1.0, "cash": 0, "buying_power": 0, "short_mv": 0}, "window": {}, "baseline": {}}
        p = app_data.contest_view(st)["positions"][0]
        self.assertIn("Micron", p["about"]); self.assertEqual(p["kind"], "Company")
