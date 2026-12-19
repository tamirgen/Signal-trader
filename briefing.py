"""Live briefing for the manager turns: who is saying what, and where the price is right now.

Read-only: it fetches market data and news from Alpaca (no orders, no account changes) and reads signals.json and
state/portfolio.json. Writes state/briefing.json and state/briefing.md, which the 9:35 and 3:07 manager turns read
before deciding. It never places an order and never decides anything; it only collects the evidence for the entry bar
in STRATEGY.md.

Usage: python briefing.py            (needs ALPACA_KEY / ALPACA_SECRET, e.g. from the briefing workflow)
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import yaml

import risk

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"
NEVER = {"SPY", "VOO", "IVV", "SPLG"}
CONTEXT = ["SPY", "QQQ"]                       # market context rows, not candidates
STRONG_STANCES = {"bought", "recommends_buy"}


# ---------------------------------------------------------------- who is saying what

def voice_of(podcast: str, groups: list[list[str]]) -> str:
    """Shows that share a host count as one voice (e.g. Table Four and the Angry Bull both feature Gili Biman)."""
    for g in groups:
        if podcast in g:
            return " + ".join(g)
    return podcast


def collect_views(eps: list[dict], today: dt.date, days: int, groups: list[list[str]]) -> dict[str, dict[str, dict]]:
    """ticker -> voice -> newest view in the window (one view per voice, not per mention)."""
    cutoff = (today - dt.timedelta(days=days)).isoformat()
    out: dict[str, dict[str, dict]] = {}
    for ep in sorted((e for e in eps if isinstance(e, dict) and str(e.get("date", "")) >= cutoff), key=lambda e: e["date"]):
        for m in ep.get("mentions") or []:
            t = (m.get("ticker_stated") or "").strip().upper()
            if not t or t in NEVER or m.get("sentiment") not in ("bullish", "bearish"):
                continue
            out.setdefault(t, {})[voice_of(ep.get("podcast", "?"), groups)] = {
                "sentiment": m["sentiment"], "stance": m.get("stance") or "", "confidence": m.get("confidence") or "",
                "date": ep["date"], "show": ep.get("podcast", "?"), "speaker": m.get("speaker", ""),
                "target": m.get("target_price") or "", "why": (m.get("reasoning") or "")[:240],
            }
    return out


def judge(views: dict[str, dict], min_voices: int) -> dict:
    """Does a ticker meet the entry bar on sources alone? Also flags a single strong source for the owner to look at."""
    bull = {v: x for v, x in views.items() if x["sentiment"] == "bullish"}
    bear = sorted(v for v, x in views.items() if x["sentiment"] == "bearish")
    strong = sorted(v for v, x in bull.items() if x["stance"] in STRONG_STANCES and x["confidence"] == "high")
    return {
        "bullish_voices": sorted(bull), "bearish_voices": bear,
        "meets_bar": len(bull) >= min_voices and not bear,
        "contested": bool(bull) and bool(bear),
        "strong_single": len(bull) == 1 and bool(strong),
        "strong_voices": strong,
    }


# ---------------------------------------------------------------- where the price is

def metrics(bars: list[dict], last: float | None, today: str = "") -> dict | None:
    """bars: oldest first, each {date, o, h, l, c, v}. last: latest trade price (falls back to the last close)."""
    if len(bars) < 2:
        return None
    px = float(last) if last else bars[-1]["c"]
    # Day change is against the previous close: when the newest bar is today's (or the quote just equals it, as on a
    # weekend), the previous close is the bar before it; before the open the newest bar is itself the previous close.
    same_bar = bars[-1]["date"] == today or abs(px - bars[-1]["c"]) <= 1e-4 * bars[-1]["c"]
    prev = bars[-2]["c"] if same_bar else bars[-1]["c"]
    closes = [b["c"] for b in bars]
    month = bars[-21:]
    hi, lo = max(b["h"] for b in month), min(b["l"] for b in month)
    base20 = [b["v"] for b in bars[-21:-1]]
    pct = lambda a, b: round((a / b - 1) * 100, 1) if b else None   # noqa: E731
    return {
        "last": round(px, 2), "day_pct": pct(px, prev),
        "d5_pct": pct(px, closes[-6]) if len(closes) >= 6 else None,
        "m1_pct": pct(px, closes[-22]) if len(closes) >= 22 else None,
        "hi_1m": round(hi, 2), "lo_1m": round(lo, 2), "off_high_pct": pct(px, hi),
        "range_pos": round((px - lo) / (hi - lo), 2) if hi > lo else None,
        "vol_ratio": round(bars[-1]["v"] / (sum(base20) / len(base20)), 1) if base20 and sum(base20) else None,
    }


def fetch_bars(symbols: list[str], feed: str, days: int = 70) -> dict[str, list[dict]]:
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    from common import data_client
    end = dt.datetime.now(dt.timezone.utc)
    out: dict[str, list[dict]] = {}
    syms = sorted(set(symbols))
    for i in range(0, len(syms), 50):
        req = StockBarsRequest(symbol_or_symbols=syms[i:i + 50], timeframe=TimeFrame.Day, start=end - dt.timedelta(days=days),
                               feed=DataFeed(feed))
        for sym, bars in data_client().get_stock_bars(req).data.items():
            out[sym] = [{"date": b.timestamp.date().isoformat(), "o": float(b.open), "h": float(b.high), "l": float(b.low),
                         "c": float(b.close), "v": float(b.volume)} for b in bars]
    return out


def fetch_news(symbols: list[str], per_symbol: int = 3, days: int = 4) -> dict[str, list[dict]]:
    """Recent headlines per symbol. Best effort: a news failure must never stop the briefing."""
    out: dict[str, list[dict]] = {}
    try:
        from alpaca.data.historical.news import NewsClient
        from alpaca.data.requests import NewsRequest
        from common import _env
        client = NewsClient(_env("ALPACA_KEY"), _env("ALPACA_SECRET"))
        start = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
        syms = sorted(set(symbols))
        for i in range(0, len(syms), 20):
            res = client.get_news(NewsRequest(symbols=",".join(syms[i:i + 20]), start=start, limit=50))
            for n in res.data.get("news", []):
                for s in n.symbols or []:
                    if s in syms and len(out.setdefault(s, [])) < per_symbol:
                        out[s].append({"when": n.created_at.strftime("%b %d"), "headline": n.headline, "source": n.source})
    except Exception as e:                       # noqa: BLE001
        out["_error"] = [{"when": "", "headline": f"news unavailable: {type(e).__name__}", "source": ""}]
    return out


# ---------------------------------------------------------------- put it together

def build(eps: list[dict], portfolio: dict | None, bars: dict, last: dict, news: dict, rules: dict, today: dt.date) -> dict:
    ti = today.isoformat()
    entry = (rules or {}).get("entry") or {}
    groups = entry.get("shared_voices") or []
    min_voices = int(entry.get("min_independent_voices", 2))
    views = collect_views(eps, today, int(entry.get("window_days", 7)), groups)
    held = {p["symbol"]: p for p in (portfolio or {}).get("positions") or []}
    sectors = risk.load_sectors()
    nav = float(((portfolio or {}).get("account") or {}).get("equity") or 0)
    cap = float((((rules or {}).get("risk") or {}).get("sector_guideline_pct")) or 0.30)
    expo = risk.sector_exposure({p["symbol"]: float(p.get("value") or 0) for p in held.values()}, sectors)
    sector_rows = {s: {"usd": round(v), "pct": round(v / nav * 100, 1) if nav else None} for s, v in sorted(expo.items(), key=lambda kv: -kv[1])}
    cands = []
    for t, v in views.items():
        j = judge(v, min_voices)
        if not j["bullish_voices"] and t not in held:
            continue
        sec = sectors.get(t, "Unknown")
        room = round(cap * nav - expo.get(sec, 0.0)) if nav else None
        cands.append({"symbol": t, **j, "sector": sec, "sector_room_usd": room, "views": v, "held": t in held, "price": metrics(bars.get(t, []), last.get(t), ti),
                      "news": news.get(t, [])})
    cands.sort(key=lambda c: (not c["meets_bar"], not c["strong_single"], -len(c["bullish_voices"]), c["symbol"]))
    positions = []
    for t, p in sorted(held.items()):
        positions.append({"symbol": t, "sector": sectors.get(t, "Unknown"), "avg_entry": p.get("avg_entry"), "value": p.get("value"), "pnl": p.get("pnl"),
                          "price": metrics(bars.get(t, []), last.get(t), ti), "news": news.get(t, []),
                          "voices": sorted(views.get(t, {}))})
    context = {t: metrics(bars.get(t, []), last.get(t), ti) for t in CONTEXT}
    return {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "today": today.isoformat(),
            "min_voices": min_voices, "sector_cap_pct": round(cap * 100), "sectors": sector_rows, "context": context, "positions": positions, "candidates": cands,
            "news_error": (news.get("_error") or [{}])[0].get("headline", "")}


def _px(m: dict | None) -> str:
    if not m:
        return "no price data"
    f = lambda v, s="%": "–" if v is None else f"{v:+.1f}{s}"   # noqa: E731
    return (f"${m['last']:,.2f} (day {f(m['day_pct'])}, 5d {f(m['d5_pct'])}, 1m {f(m['m1_pct'])}; "
            f"1m range ${m['lo_1m']:,.2f}-${m['hi_1m']:,.2f}, {f(m['off_high_pct'])} from the high"
            + (f", volume {m['vol_ratio']}x normal" if m.get("vol_ratio") else "") + ")")


def to_markdown(b: dict) -> str:
    L = [f"# Briefing {b['generated']} (live data, read-only)", ""]
    L.append("**Market:** " + "; ".join(f"{t} {_px(m)}" for t, m in b["context"].items()))
    if b.get("news_error"):
        L.append(f"\n_{b['news_error']}_")
    L += ["", f"## Sector exposure (guideline {b['sector_cap_pct']}% per sector, soft: exceed it for strong signals; hard backstop 60%)"]
    L += [f"- {s}: ${x['usd']:,} ({x['pct']}%)" for s, x in b["sectors"].items()] or ["- none"]
    L += ["", "## Open positions"]
    for p in b["positions"]:
        pnl = f", P/L ${p['pnl']:+,.0f}" if p.get("pnl") is not None else ""
        L.append(f"- **{p['symbol']}** entry ${p['avg_entry']}{pnl}: {_px(p['price'])}"
                 + (f" · voices: {', '.join(p['voices'])}" if p["voices"] else ""))
        for n in p["news"]:
            L.append(f"  - news {n['when']}: {n['headline']} ({n['source']})")
    L += ["", f"## Candidates (entry bar on sources: {b['min_voices']}+ independent bullish voices, none bearish)"]
    for c in b["candidates"]:
        if c["held"]:
            continue
        tag = "MEETS SOURCE BAR" if c["meets_bar"] else "STRONG SINGLE SOURCE, FLAG TO OWNER" if c["strong_single"] \
            else "contested" if c["contested"] else "one voice"
        if c["sector_room_usd"] is not None and c["sector_room_usd"] < 250:
            tag += f"; {c['sector']} is over the {b['sector_cap_pct']}% guideline (soft: fine if the signal is strong, say why)"
        L.append(f"- **{c['symbol']}** ({c['sector']}) [{tag}] bullish: {', '.join(c['bullish_voices']) or '–'}"
                 + (f" · bearish: {', '.join(c['bearish_voices'])}" if c["bearish_voices"] else ""))
        L.append(f"  - {_px(c['price'])}")
        for v, x in c["views"].items():
            L.append(f"  - {v} ({x['date']}, {x['sentiment']}, {x['confidence']}, {x['stance'] or 'n/a'}"
                     + (f", target {x['target']}" if x["target"] else "") + f"): {x['why']}")
        for n in c["news"]:
            L.append(f"  - news {n['when']}: {n['headline']} ({n['source']})")
    L += ["", "Prices are from the free IEX feed, so volume is a fraction of the whole market. Use it for direction, not for exact size."]
    return "\n".join(L) + "\n"


def main() -> None:
    import common
    rules = yaml.safe_load((ROOT / "rules.yaml").read_text())
    eps = json.loads((ROOT / "signals.json").read_text())
    try:
        portfolio = json.loads((STATE / "portfolio.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        portfolio = None
    today = dt.datetime.now(common.ET).date()
    entry = rules.get("entry") or {}
    views = collect_views(eps, today, int(entry.get("window_days", 7)), entry.get("shared_voices") or [])
    symbols = set(views) | {p["symbol"] for p in (portfolio or {}).get("positions") or []} | set(CONTEXT)
    symbols = sorted(s for s in symbols if s)
    feed = rules.get("data_feed", "iex")
    bars = fetch_bars(symbols, feed)
    try:
        last = common.latest_prices(symbols, feed)
    except Exception:                            # noqa: BLE001  (a missing quote falls back to the last close)
        last = {}
    b = build(eps, portfolio, bars, last, fetch_news(symbols), rules, today)
    STATE.mkdir(exist_ok=True)
    (STATE / "briefing.json").write_text(json.dumps(b, indent=1))
    (STATE / "briefing.md").write_text(to_markdown(b))
    print(f"briefing written: {len(b['candidates'])} candidates, {len(b['positions'])} positions")


if __name__ == "__main__":
    main()
