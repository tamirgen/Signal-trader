"""Read-only test: does Sonnet extract the same signals as Opus? Writes nothing to the repo.

For the latest already-extracted episode of a few shows, fetch the transcript again, run the extraction with SONNET,
and compare with the stored result (made by Opus): tickers found, and sentiment / stance / confidence per ticker.

    python model_compare.py [--per-source 1]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import yaml

import fetch
from extract import extract

SOURCES = ["Joseph Carlson Show", "The Compound and Friends", "Table Four", "HaShor HaZoem (The Angry Bull)", "Chip Stock Investor"]
SONNET = "claude-sonnet-5-5"


def by_ticker(mentions):
    out = {}
    for m in mentions:
        t = (m.get("ticker_stated") or "").strip().upper()
        if t:
            out.setdefault(t, m)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-source", type=int, default=1)
    n = ap.parse_args().per_source
    fetch.load_env()
    cfg = yaml.safe_load((fetch.ROOT / "sources.yaml").read_text())
    stored = json.load(open(fetch.ROOT / "signals.json"))
    totals = {"episodes": 0, "opus_tickers": 0, "sonnet_tickers": 0, "both": 0, "same_sentiment": 0, "same_stance": 0,
              "same_conf": 0, "only_opus": [], "only_sonnet": []}
    for src in cfg["sources"]:
        if src["name"] not in SOURCES or src["type"] != "podcast":
            continue
        eps = sorted((e for e in stored if e["podcast"] == src["name"] and e.get("title")), key=lambda e: e["date"])[-n:]
        if not eps:
            continue
        url = fetch.resolve_feed(src, json.load(open(fetch.ROOT / "state" / "sources.json")).get(src["name"], {}))
        items = {i["title"]: i for i in fetch.parse_feed(fetch.http_get(url))}
        for ep in eps:
            item = items.get(ep["title"])
            if not item:
                print(f"## {src['name']} / {ep['title']}: not in the feed any more, skipped")
                continue
            text, how = fetch.podcast_transcript(item, src.get("language"))
            if not text:
                print(f"## {src['name']} / {ep['title']}: no transcript ({how})")
                continue
            os.environ["SIGNAL_MODEL"] = SONNET
            new = extract(src["name"], ep["title"], ep["date"], item.get("description", ""), text)
            a, b = by_ticker(ep["mentions"]), by_ticker(new["mentions"])
            both = sorted(set(a) & set(b))
            print(f"\n## {src['name']} / {ep['title'][:70]} ({len(text):,} chars)")
            print(f"Opus {len(ep['mentions'])} mentions ({len(a)} tickers) | Sonnet {len(new['mentions'])} mentions ({len(b)} tickers)")
            print("| ticker | Opus (sentiment/stance/conf) | Sonnet |")
            print("|---|---|---|")
            for t in sorted(set(a) | set(b)):
                f = lambda m: f"{m['sentiment']}/{m['stance']}/{m['confidence']}" if m else "–"  # noqa: E731
                print(f"| {t} | {f(a.get(t))} | {f(b.get(t))} |")
            totals["episodes"] += 1
            totals["opus_tickers"] += len(a)
            totals["sonnet_tickers"] += len(b)
            totals["both"] += len(both)
            totals["same_sentiment"] += sum(a[t]["sentiment"] == b[t]["sentiment"] for t in both)
            totals["same_stance"] += sum(a[t]["stance"] == b[t]["stance"] for t in both)
            totals["same_conf"] += sum(a[t]["confidence"] == b[t]["confidence"] for t in both)
            totals["only_opus"] += sorted(set(a) - set(b))
            totals["only_sonnet"] += sorted(set(b) - set(a))
    print("\n## TOTAL")
    print(json.dumps(totals, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
