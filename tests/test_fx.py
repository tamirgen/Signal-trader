"""Tests for the euro display rate. No network."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fx  # noqa: E402

ECB_XML = """<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
<Cube><Cube time='2026-11-27'><Cube currency='USD' rate='1.1600'/><Cube currency='JPY' rate='180.1'/></Cube></Cube></gesmes:Envelope>"""
FRANK = '{"amount":1.0,"base":"USD","date":"2026-11-27","rates":{"EUR":0.8621}}'


class Rate(unittest.TestCase):
    def test_ecb_rate_is_inverted_to_euros_per_dollar(self):
        r = fx.usd_to_eur(lambda url, timeout=10: ECB_XML)
        self.assertAlmostEqual(r["per_usd"], 1 / 1.16)
        self.assertEqual((r["date"], r["source"], r["currency"]), ("2026-11-27", "ECB", "EUR"))

    def test_falls_back_to_the_second_source(self):
        def get(url, timeout=10):
            if "ecb.europa.eu" in url:
                raise OSError("down")
            return FRANK
        r = fx.usd_to_eur(get)
        self.assertAlmostEqual(r["per_usd"], 0.8621)
        self.assertIn("Frankfurter", r["source"])

    def test_returns_none_when_every_source_fails(self):
        def get(url, timeout=10):
            raise OSError("down")
        self.assertIsNone(fx.usd_to_eur(get))

    def test_garbled_or_wrong_way_rates_are_rejected(self):
        self.assertIsNone(fx.usd_to_eur(lambda url, timeout=10: "<html>not xml</html>"))
        wrong = ECB_XML.replace("1.1600", "0.0100")           # would mean 100 euros per dollar
        self.assertIsNone(fx.usd_to_eur(lambda url, timeout=10: wrong if "ecb" in url else '{"bad":1}'))


if __name__ == "__main__":
    unittest.main()
