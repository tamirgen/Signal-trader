"""Tests for phone notifications. No network: the HTTP call is faked. Run: python -m unittest -v"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import activity  # noqa: E402
import notify  # noqa: E402

notify.RETRY_WAIT = 0       # no waiting between retries in tests

TOPIC = "abcdefgh12345678WXYZ"


class Send(unittest.TestCase):
    def test_without_a_topic_nothing_is_sent(self):
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": ""}), mock.patch("urllib.request.urlopen") as op:
            self.assertFalse(notify.send("t", "m"))
            op.assert_not_called()

    def test_a_short_or_odd_topic_is_refused(self):
        for bad in ("short", "has spaces in it and is long enough", "../../etc/passwd-and-more-chars"):
            with mock.patch.dict(os.environ, {"NTFY_TOPIC": bad}), mock.patch("urllib.request.urlopen") as op:
                self.assertFalse(notify.send("t", "m"), bad)
                op.assert_not_called()

    def test_the_reason_for_refusing_a_topic_is_clear_and_does_not_leak_it(self):
        import io
        from contextlib import redirect_stdout
        cases = {"abc123": "too short", "x" * 70: "too long", "has a space in it, 16+ chars": "not a letter",
                 "ntfy.sh/my.private.topic.name": "not a letter"}
        for topic, expect in cases.items():
            buf = io.StringIO()
            with mock.patch.dict(os.environ, {"NTFY_TOPIC": topic}), redirect_stdout(buf):
                self.assertFalse(notify.send("t", "m"))
            self.assertIn(expect, buf.getvalue(), topic)
            self.assertNotIn(topic, buf.getvalue())

    def test_builds_the_request_and_never_raises(self):
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": TOPIC}, clear=False), mock.patch("urllib.request.urlopen") as op:
            self.assertTrue(notify.send("Hello \u20ac", "body \u20ac", priority="high", tags="warning"))
            req = op.call_args[0][0]
            self.assertEqual(req.full_url, f"https://ntfy.sh/{TOPIC}")
            self.assertEqual(req.get_header("Priority"), "high")
            self.assertEqual(req.get_header("Title"), "Hello ?")            # headers stay plain ASCII
            self.assertEqual(req.data, "body \u20ac".encode("utf-8"))
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": TOPIC}), mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
            self.assertFalse(notify.send("t", "m"))                          # a network problem is swallowed

    def test_only_https_servers_are_used(self):
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": TOPIC, "NTFY_SERVER": "http://example.com"}), \
                mock.patch("urllib.request.urlopen") as op:
            self.assertFalse(notify.send("t", "m"))
            op.assert_not_called()

    def test_the_topic_is_never_printed(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": TOPIC}), mock.patch("urllib.request.urlopen", side_effect=OSError(TOPIC)), redirect_stdout(buf):
            notify.send("t", "m")
        self.assertNotIn(TOPIC, buf.getvalue())


class ServerCheck(unittest.TestCase):
    def fake(self, body):
        resp = mock.MagicMock()
        resp.__enter__.return_value.read.return_value = body.encode()
        return resp

    def test_message_id_is_read_and_found_on_the_server(self):
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": TOPIC}):
            with mock.patch("urllib.request.urlopen", return_value=self.fake('{"id":"abc123","event":"message"}')):
                notify.send("t", "m")
            self.assertEqual(notify.LAST_ID, "abc123")
            lines = '{"id":"zzz","event":"message"}\n{"id":"abc123","event":"message"}\n'
            with mock.patch("urllib.request.urlopen", return_value=self.fake(lines)):
                self.assertTrue(notify.server_has_message("abc123"))
            with mock.patch("urllib.request.urlopen", return_value=self.fake('{"id":"zzz"}\n')), mock.patch("time.sleep"):
                self.assertFalse(notify.server_has_message("abc123"))
            with mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
                self.assertIsNone(notify.server_has_message("abc123"))

    def test_a_message_saved_a_moment_late_is_still_found(self):
        late = [self.fake('{"id":"zzz"}\n'), self.fake('{"id":"zzz"}\n{"id":"abc123"}\n')]
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": TOPIC}), mock.patch("urllib.request.urlopen", side_effect=late), \
                mock.patch("time.sleep") as slept:
            self.assertTrue(notify.server_has_message("abc123"))
            self.assertEqual(slept.call_count, 1)

    def test_no_check_without_an_id_or_a_valid_topic(self):
        self.assertIsNone(notify.server_has_message(None))
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": "short"}):
            self.assertIsNone(notify.server_has_message("abc"))


def buy(sym, note="submitted, status accepted", book="speaker"):
    return {"symbol": sym, "notional": "500", "note": note, "book": book}


class WhatIsWorthABuzz(unittest.TestCase):
    def test_nothing_placed_means_no_alert(self):
        self.assertIsNone(activity.notification({"buys": [], "exits": []}))

    def test_a_dry_run_sends_nothing(self):
        self.assertIsNone(activity.notification({"buys": [buy("NVDA", note="tradability unchecked (no keys)")], "exits": [
            {"action": "SELL (dry run)", "symbol": "AAPL", "qty": 1}]}))

    def test_placed_buys_and_sells_are_summarised(self):
        title, msg = activity.notification({"buys": [buy("NVDA"), buy("CIBR", book="theme")],
                                            "exits": [{"action": "SELL", "symbol": "AAPL", "qty": 2.5}]})
        self.assertEqual(title, "Signal Trader: 2 buy orders and 1 sell order placed")
        self.assertIn("BUY NVDA $500", msg)
        self.assertIn("BUY CIBR $500 (theme)", msg)
        self.assertIn("SELL AAPL 2.5000 shares", msg)
        self.assertIn("Paper account", msg)

    def test_claudes_tickets_trigger_an_alert_only_when_sent(self):
        sent = {"status": "sent", "action": "short", "symbol": "TSLA", "value": 12000, "reason": "Margins are falling and the stock is priced for perfection"}
        refused = {"status": "refused", "action": "buy", "symbol": "NVDA", "value": 50000, "reason": "Too big"}
        title, msg = activity.notification({"buys": [], "exits": [], "tickets": [sent, refused]})
        self.assertEqual(title, "Signal Trader: 1 Claude trade placed")
        self.assertIn("SHORT TSLA $12,000", msg)
        self.assertNotIn("NVDA", msg)
        self.assertIsNone(activity.notification({"buys": [], "exits": [], "tickets": [refused]}))

    def test_long_lists_are_cut(self):
        _, msg = activity.notification({"buys": [buy(f"T{i}") for i in range(11)], "exits": []})
        self.assertIn("+3 more", msg)


if __name__ == "__main__":
    unittest.main()


class Retry(unittest.TestCase):
    def test_a_temporary_failure_is_retried(self):
        import io
        import urllib.error
        from unittest import mock
        calls = []

        class R:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s, n=0): return b'{"id":"abc"}'

        def fake(req, timeout=0):
            calls.append(1)
            if len(calls) < 3:
                raise urllib.error.HTTPError("https://x", 429, "too many", {}, io.BytesIO(b""))
            return R()
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": "a_valid_topic_name_1234"}), mock.patch("urllib.request.urlopen", fake):
            self.assertTrue(notify.send("t", "m"))
        self.assertEqual(len(calls), 3)

    def test_gives_up_after_three_tries(self):
        from unittest import mock
        with mock.patch.dict(os.environ, {"NTFY_TOPIC": "a_valid_topic_name_1234"}), \
             mock.patch("urllib.request.urlopen", side_effect=OSError("down")) as m:
            self.assertFalse(notify.send("t", "m"))
        self.assertEqual(m.call_count, 3)
