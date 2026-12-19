"""briefing.py: who agrees (independent voices) and the price metrics. No network."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import briefing  # noqa: E402

GROUPS = [["Table Four", "HaShor HaZoem (The Angry Bull)"]]
TODAY = dt.date(2026, 12, 18)


def ep(podcast, date, ticker, sentiment="bullish", stance="recommends_buy", confidence="medium"):
    return {"podcast": podcast, "date": date, "mentions": [{"ticker_stated": ticker, "sentiment": sentiment, "stance": stance,
                                                            "confidence": confidence, "reasoning": "because", "speaker": "x"}]}


class Voices(unittest.TestCase):
    def test_shared_host_counts_once(self):
        views = briefing.collect_views([ep("Table Four", "2026-12-17", "GOOGL"), ep("HaShor HaZoem (The Angry Bull)", "2026-12-16", "GOOGL")],
                                       TODAY, 7, GROUPS)
        self.assertEqual(list(views["GOOGL"]), ["Table Four + HaShor HaZoem (The Angry Bull)"])
        self.assertFalse(briefing.judge(views["GOOGL"], 2)["meets_bar"])

    def test_two_independent_voices_meet_the_bar(self):
        views = briefing.collect_views([ep("Micha Stocks", "2026-12-17", "MU"), ep("Chip Stock Investor", "2026-12-18", "MU")], TODAY, 7, GROUPS)
        self.assertTrue(briefing.judge(views["MU"], 2)["meets_bar"])

    def test_a_bearish_voice_blocks_the_bar_and_marks_it_contested(self):
        views = briefing.collect_views([ep("Micha Stocks", "2026-12-17", "MU"), ep("Chip Stock Investor", "2026-12-18", "MU"),
                                        ep("All-In", "2026-12-18", "MU", sentiment="bearish")], TODAY, 7, GROUPS)
        j = briefing.judge(views["MU"], 2)
        self.assertFalse(j["meets_bar"])
        self.assertTrue(j["contested"])

    def test_old_views_and_benchmark_funds_are_ignored(self):
        views = briefing.collect_views([ep("Micha Stocks", "2026-11-01", "MU"), ep("Micha Stocks", "2026-12-17", "SPY")], TODAY, 7, GROUPS)
        self.assertEqual(views, {})

    def test_a_single_strong_source_is_flagged_for_the_owner(self):
        views = briefing.collect_views([ep("Micha Stocks", "2026-12-17", "MU", stance="bought", confidence="high")], TODAY, 7, GROUPS)
        j = briefing.judge(views["MU"], 2)
        self.assertTrue(j["strong_single"])
        self.assertFalse(j["meets_bar"])

    def test_newest_view_per_voice_wins(self):
        views = briefing.collect_views([ep("Micha Stocks", "2026-12-12", "MU"), ep("Micha Stocks", "2026-12-17", "MU", sentiment="bearish")],
                                       TODAY, 7, GROUPS)
        self.assertEqual(views["MU"]["Micha Stocks"]["sentiment"], "bearish")


def bars(closes):
    d = dt.date(2026, 11, 1)
    return [{"date": (d + dt.timedelta(days=i)).isoformat(), "o": c, "h": c * 1.01, "l": c * 0.99, "c": c, "v": 1000.0}
            for i, c in enumerate(closes)]


class Metrics(unittest.TestCase):
    def test_changes_and_range(self):
        series = [100.0] * 30 + [110.0]
        m = briefing.metrics(bars(series), 121.0, "2026-12-18")
        self.assertEqual(m["last"], 121.0)
        self.assertAlmostEqual(m["day_pct"], 10.0, places=1)       # against the previous close (110 newest is a different day)
        self.assertEqual(m["d5_pct"], 21.0)
        self.assertEqual(m["m1_pct"], 21.0)
        self.assertGreater(m["range_pos"], 0.9)

    def test_weekend_quote_equal_to_last_close_compares_with_the_bar_before(self):
        m = briefing.metrics(bars([100.0] * 25 + [105.0, 110.0]), 110.0, "2026-12-19")
        self.assertAlmostEqual(m["day_pct"], 4.8, places=1)

    def test_too_little_history_gives_none(self):
        self.assertIsNone(briefing.metrics(bars([100.0]), 100.0))


class Build(unittest.TestCase):
    def test_candidates_sorted_with_bar_meeters_first_and_held_marked(self):
        eps = [ep("Micha Stocks", "2026-12-17", "MU"), ep("Chip Stock Investor", "2026-12-18", "MU"), ep("Micha Stocks", "2026-12-17", "NVDA")]
        port = {"positions": [{"symbol": "NVDA", "avg_entry": 190.0, "value": 600.0, "pnl": -10.0}]}
        b = briefing.build(eps, port, {"MU": bars([100.0] * 30), "NVDA": bars([100.0] * 30)}, {"MU": 100.0, "NVDA": 100.0}, {},
                           {"entry": {"min_independent_voices": 2, "window_days": 7}}, TODAY)
        self.assertEqual([c["symbol"] for c in b["candidates"]], ["MU", "NVDA"])
        self.assertTrue(b["candidates"][0]["meets_bar"])
        self.assertTrue(b["candidates"][1]["held"])
        md = briefing.to_markdown(b)
        self.assertIn("MEETS SOURCE BAR", md)
        self.assertIn("Open positions", md)


if __name__ == "__main__":
    unittest.main()
