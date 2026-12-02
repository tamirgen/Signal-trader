"""Data for the mobile app (app/index.html): a compact snapshot of what we hold and how it is doing.

Written to reports/app_data.json by monitor.py and published as app/data.json. Positions are grouped by ticker
(a top-up is part of the same position), like a brokerage app shows them.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import yaml

from common import add_trading_days
from portfolio import summary as portfolio_summary


def _lot_day_base(lot: dict, prev_close: float | None, today: str) -> float | None:
    """Price today's change is measured from: the previous close, or our entry price if we bought today."""
    return lot["entry_px"] if lot["entry_date"] >= today else prev_close


def load_about() -> dict:
    """Short plain-words descriptions of each holding (about.yaml). Display only."""
    f = Path(__file__).with_name("about.yaml")
    return (yaml.safe_load(f.read_text()) or {}) if f.exists() else {}


def contest_view(state: dict, reasons: dict | None = None, about: dict | None = None) -> dict:
    """What the phone app shows for the contest: standing, exposure, and the broker's real positions (long and short)."""
    reasons = reasons or {}
    about = load_about() if about is None else about
    positions = []
    for p in state["positions"]:
        invested = abs(p["avg_entry"] * p["qty"])
        r = reasons.get(p["symbol"], {})
        short = p["side"] == "short"
        day = p.get("day_pct")
        positions.append({"ticker": p["symbol"], "side": p["side"], "qty": p["qty"], "avg_cost": p["avg_entry"], "last": p["last"],
                          "value": abs(p["value"]), "pnl": p["pnl"], "pnl_pct": p["pnl"] / invested if invested else None,
                          "day_pct": (-day if short else day) if day is not None else None,
                          "source": r.get("source"), "why": (r.get("reason") or "")[:400],
                          "about": (about.get(p["symbol"]) or {}).get("text"), "kind": (about.get(p["symbol"]) or {}).get("kind")})
    a = state["account"]
    gross = sum(abs(p["value"]) for p in state["positions"])
    net = sum(p["value"] for p in state["positions"])
    eq = a["equity"] or 1.0
    return {"window": state["window"], "baseline": state["baseline"], "summary": state.get("summary"), "halt": state.get("halt"),
            "series": state.get("series") or [], "today": state.get("today"),
            "account": {"equity": a["equity"], "cash": a["cash"], "buying_power": a["buying_power"],
                        "gross_x": gross / eq, "net_pct": net / eq, "short_pct": a["short_mv"] / eq},
            "positions": positions}


def build(rows: list[dict], quotes: dict, today: str, updated_at: str, market_open: bool | None,
          names: dict | None = None, spy_symbol: str = "SPY", fx: dict | None = None,
          contest_state: dict | None = None, reasons: dict | None = None) -> dict:
    """rows: monitor.build_rows output. quotes: {symbol: {"last": float, "prev": float | None}}."""
    names = names or {}
    held, closed = {}, []
    for r in rows:
        if "entry_px" not in r or "mark_px" not in r or not r.get("mark_px"):
            continue
        lot = {k: r.get(k) for k in ("entry_px", "qty", "mark_px", "entry_date", "exit_date", "hold_days",
                                     "spy_entry_px", "spy_qty", "spy_mark_px", "reasoning", "podcast", "book", "theme")}
        if r["status"] == "closed":
            closed.append({"ticker": r["ticker"], "name": names.get(r["ticker"], ""), "entry_date": r["entry_date"],
                           "exit_date": r.get("exit_date"), "pnl": r["pnl"], "pnl_pct": r["ret"]})
            continue
        held.setdefault(r["ticker"], []).append(lot)

    positions = []
    for sym, lots in held.items():
        q = quotes.get(sym) or {}
        last = q.get("last") or lots[-1]["mark_px"]
        qty = sum(l["qty"] for l in lots)
        cost = sum(l["qty"] * l["entry_px"] for l in lots)
        bases = [(_lot_day_base(l, q.get("prev"), today), l["qty"]) for l in lots]
        day_pnl = sum(qn * (last - b) for b, qn in bases if b)
        day_base_value = sum(qn * b for b, qn in bases if b)
        spy_cost = sum((l["spy_qty"] or 0) * (l["spy_entry_px"] or 0) for l in lots)
        spy_val = sum((l["spy_qty"] or 0) * (l["spy_mark_px"] or 0) for l in lots)
        first = min(l["entry_date"] for l in lots)
        why = lots[0].get("reasoning") or ""
        positions.append({
            "ticker": sym, "name": names.get(sym, ""), "qty": qty, "avg_cost": cost / qty, "last": last,
            "value": qty * last, "invested": cost, "pnl": qty * last - cost, "pnl_pct": qty * last / cost - 1,
            "day_pnl": day_pnl, "day_pct": (day_pnl / day_base_value) if day_base_value else None,
            "spy_pct": (spy_val / spy_cost - 1) if spy_cost else None,
            "alpha_pct": ((qty * last / cost - 1) - (spy_val / spy_cost - 1)) if spy_cost else None,
            "entry_date": first, "planned_exit": add_trading_days(dt.date.fromisoformat(first), lots[0]["hold_days"]).isoformat(),
            "sources": sorted({l["podcast"] for l in lots if l["podcast"]}),
            "kind": "Theme idea" if lots[0]["book"] == "theme" else "Stock call",
            "theme": (lots[0].get("theme") or "").replace("_", " "), "why": why[:400],
            "lots": len(lots)})
    positions.sort(key=lambda p: -p["value"])

    summ = portfolio_summary([r for r in rows if r.get("status") == "open"])
    done = portfolio_summary([r for r in rows if r.get("status") == "closed"])
    next_exit = min((p["planned_exit"] for p in positions), default=None)
    out = {"updated_at": updated_at, "market_open": market_open, "positions": positions, "closed": closed,
           "summary": None, "next_exit": next_exit, "fx": fx,
           "contest": contest_view(contest_state, reasons) if contest_state else None,   # fx: display-only euro rate; every amount here is in USD
           "finished": None if not done else {
               "positions": done["positions"], "pnl": done["pnl"], "pnl_pct": done["ret"], "spy_pnl": done["spy_pnl"],
               "spy_pct": done["spy_ret"], "diff": done["diff"], "diff_pct": done["excess_ret"],
               "beat_spy": sum(1 for r in rows if r.get("status") == "closed" and r.get("ret") is not None
                               and r.get("spy_mark_px") and r.get("spy_entry_px")
                               and r["ret"] > r["spy_mark_px"] / r["spy_entry_px"] - 1)}}
    if summ and positions:
        day = sum(p["day_pnl"] for p in positions)
        base = sum(p["value"] - p["day_pnl"] for p in positions)
        out["summary"] = {
            "invested": summ["invested"], "value": summ["value"], "pnl": summ["pnl"], "pnl_pct": summ["ret"],
            "day_pnl": day, "day_pct": day / base if base else None,
            "spy_pnl": summ["spy_pnl"], "spy_pct": summ["spy_ret"], "diff": summ["diff"],
            "diff_pct": summ["excess_ret"], "positions": len(positions)}
    return out
