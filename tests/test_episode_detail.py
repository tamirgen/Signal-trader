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
