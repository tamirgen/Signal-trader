import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import monitor  # noqa: E402


class EpisodeDetail(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        eps = [{"id": "e1", "summary": "A <b>summary</b>", "themes": [{"theme": "copper"}],
                "mentions": [{"asset": "Nvidia", "ticker_stated": "NVDA", "sentiment": "bullish", "confidence": "high",
                              "speaker": "S", "reasoning": "why", "quote": "שלום"}]}]
        (Path(self.tmp.name) / "signals.json").write_text(json.dumps(eps))
        p = mock.patch.object(monitor, "ROOT", Path(self.tmp.name)); p.start(); self.addCleanup(p.stop)

    def test_detail_lists_views_and_escapes_text(self):
        h = monitor.episode_detail_html("e1")
        self.assertIn("NVDA", h); self.assertIn("שלום", h); self.assertIn("copper", h)
        self.assertNotIn("<b>summary</b>", h)               # model text is escaped

    def test_unknown_episode_is_empty_and_card_still_renders(self):
        self.assertEqual(monitor.episode_detail_html("nope"), "")
        a = {"episodes": [{"id": "nope", "podcast": "P", "title": "T", "date": "d", "status": "extracted"}]}
        self.assertIn("EPISODE", monitor.activity_html(a))

    def test_card_is_expandable_when_detail_exists(self):
        a = {"episodes": [{"id": "e1", "podcast": "P", "title": "T", "date": "d", "status": "extracted", "mentions": 1}]}
        self.assertIn("<details", monitor.activity_html(a))


if __name__ == "__main__":
    unittest.main()


class Consensus(unittest.TestCase):
    def test_two_sources_agree_and_actions_are_shown(self):
        eps = [{"date": "2026-12-04", "podcast": "A", "mentions": [{"ticker_stated": "NVDA", "sentiment": "bullish", "stance": "bought"}]},
               {"date": "2026-12-03", "podcast": "B", "mentions": [{"ticker_stated": "NVDA", "sentiment": "bearish", "stance": "mention_only"},
                                                                   {"ticker_stated": "MU", "sentiment": "bullish"}]},
               {"date": "2026-10-01", "podcast": "C", "mentions": [{"ticker_stated": "MU", "sentiment": "bullish"}]}]   # too old
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "signals.json").write_text(json.dumps(eps))
            with mock.patch.object(monitor, "ROOT", Path(d)):
                h = monitor.consensus_html(today="2026-12-05")
        self.assertIn("NVDA", h); self.assertIn("A: bought", h)
        self.assertNotIn("<b>MU</b>", h)                      # only one recent source for MU
