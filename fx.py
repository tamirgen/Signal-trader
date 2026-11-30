"""Euro display rate. DISPLAY ONLY: orders, position limits and the whole test stay in US dollars.

The rate is the European Central Bank's daily reference rate (published about 16:00 CET on working days), with a
second source of the same ECB data as a fallback. If neither answers, no rate is published and the app keeps the last
rate it saw (or shows US dollars).
"""
from __future__ import annotations

import json
import re
import urllib.request

ECB = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
FRANKFURTER = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR"
UA = "Mozilla/5.0 (compatible; signal-trader/1.0)"


def _get(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def parse_ecb(xml: str) -> dict:
    day = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})['\"]", xml)
    usd = re.search(r"currency=['\"]USD['\"]\s+rate=['\"]([0-9.]+)['\"]", xml)   # US dollars per 1 euro
    if not (day and usd):
        raise ValueError("unexpected ECB format")
    return {"currency": "EUR", "per_usd": 1.0 / float(usd.group(1)), "date": day.group(1), "source": "ECB"}


def parse_frankfurter(text: str) -> dict:
    d = json.loads(text)
    return {"currency": "EUR", "per_usd": float(d["rates"]["EUR"]), "date": d["date"], "source": "ECB via Frankfurter"}


def usd_to_eur(get=_get) -> dict | None:
    """{"currency", "per_usd" (euros per 1 US dollar), "date", "source"} or None if no source answers sensibly."""
    for url, parse in ((ECB, parse_ecb), (FRANKFURTER, parse_frankfurter)):
        try:
            fx = parse(get(url))
            if 0.4 < fx["per_usd"] < 2.0:          # guard against a garbled or wrong-way rate
                return fx
        except Exception:
            continue
    return None
