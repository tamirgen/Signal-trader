"""Episodes record when they were published and retrieved, plus a transcript fingerprint. Run: python -m unittest -v"""
import datetime as dt
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fetch  # noqa: E402


class Provenance(unittest.TestCase):
    def test_fields(self):
        item = {"published": dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-5)))}
        p = fetch.provenance(item, "hello transcript")
        self.assertEqual(p["published_at"], "2026-12-01T14:00:00+00:00")
        self.assertEqual(p["transcript_sha256"], hashlib.sha256(b"hello transcript").hexdigest())
        self.assertTrue(p["retrieved_at"].endswith("+00:00"))
        self.assertNotIn("hello transcript", json.dumps(p))          # the text itself is never kept

    def test_missing_publish_date(self):
        self.assertIsNone(fetch.provenance({"published": None}, "x")["published_at"])

    def test_ingest_stores_them_and_old_episodes_still_load(self):
        import common
        import ingest
        with tempfile.TemporaryDirectory() as d:
            os.environ["SIGNAL_DB"] = str(Path(d) / "t.db")
            try:
                eps = [{"id": "a-2026-12-01-0001", "podcast": "A", "date": "2026-12-01", "title": "t", "mentions": [],
                        "published_at": "2026-12-01T14:00:00+00:00", "retrieved_at": "2026-12-01T15:00:00+00:00", "transcript_sha256": "ab" * 32},
                       {"id": "b-2026-11-01-0002", "podcast": "B", "date": "2026-11-01", "title": "old", "mentions": []}]
                f = Path(d) / "s.json"
                f.write_text(json.dumps(eps))
                ingest.ingest(f, common.load_rules())
                ingest.ingest(f, common.load_rules())                 # re-ingest is safe
                rows = {r[0]: r[1:] for r in common.db().execute("SELECT id, published_at, retrieved_at, transcript_sha256 FROM episodes")}
                self.assertEqual(rows["a-2026-12-01-0001"][0], "2026-12-01T14:00:00+00:00")
                self.assertEqual(rows["b-2026-11-01-0002"], (None, None, None))
            finally:
                os.environ.pop("SIGNAL_DB", None)


if __name__ == "__main__":
    unittest.main()
