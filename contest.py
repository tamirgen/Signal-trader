"""The contest scorekeeper: an actively managed portfolio vs the S&P 500, same starting money, 60 calendar days.

Three lines are compared, all from the same starting equity (the account's equity at the Day 0 snapshot):
  * ACTIVE      the real paper account, managed by Claude (long and short, up to 2x leverage).
  * PASSIVE     the same money left in the S&P 500 (SPY) from Day 0: the "laid-back" investor the owner asked about.
  * MATCHED     the S&P scaled to the active book's AVERAGE net market exposure. This answers a fair question the plain
                comparison cannot: did stock selection add anything, or did the active book just ride (or avoid) the market
                by being more (or less) invested than 100%? Borrowing to buy the market would "beat" the S&P in a rising market
                with no skill at all; the matched line exposes that.
Risk is reported next to return: maximum drawdown and daily volatility.

    python contest.py snapshot     # records Day 0 once, logs today's row, writes state/portfolio.json (paper account only)
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import statistics
import sys
from dataclasses import asdict

from common import ET, ROOT, assert_paper, connect_alpaca, is_trading_day, latest_prices, load_rules, now_et
import risk
import sleeve

STATE = ROOT / "state"
BASELINE_PATH = STATE / "contest.json"
LOG_PATH = STATE / "contest_log.csv"
PORTFOLIO_PATH = STATE / "portfolio.json"
FINAL_PATH = STATE / "contest_final.json"
LOG_FIELDS = ["date", "equity", "long_mv", "short_mv", "spy", "ours_pnl", "spy_pnl", "capital"]


# ---------- pure helpers ----------
def window(rules: dict) -> tuple[dt.date, dt.date]:
    c = rules["contest"]
    start = dt.date.fromisoformat(str(c["start_date"]))
    return start, start + dt.timedelta(days=int(c["days"]))


def day_info(today: dt.date, start: dt.date, end: dt.date) -> dict:
    total = (end - start).days
    if today < start:
        return {"state": "not_started", "day": 0, "days_total": total, "days_left": total, "start": start.isoformat(), "end": end.isoformat()}
    if today <= end:
        return {"state": "running", "day": (today - start).days, "days_total": total, "days_left": (end - today).days,
                "start": start.isoformat(), "end": end.isoformat()}
    return {"state": "finished", "day": total, "days_total": total, "days_left": 0, "start": start.isoformat(), "end": end.isoformat()}


def max_drawdown(values: list[float]) -> float | None:
    """Worst peak-to-trough fall as a negative fraction (0.0 if it never fell)."""
    if not values:
        return None
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def daily_vol(values: list[float]) -> float | None:
    """Standard deviation of day-to-day returns (not annualised)."""
    rets = [b / a - 1 for a, b in zip(values, values[1:]) if a]
    return statistics.stdev(rets) if len(rets) >= 2 else None


def avg_net_exposure(rows: list[dict]) -> float | None:
    """Average of (long value - short value) / equity over the logged days."""
    xs = [(float(r["long_mv"]) - float(r["short_mv"])) / float(r["equity"]) for r in rows if float(r.get("equity") or 0) > 0]
    return sum(xs) / len(xs) if xs else None


def read_log(path=None) -> list[dict]:
    path = path or LOG_PATH                    # resolved at call time (so tests and tools can redirect it)
    try:
        with open(path, newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def upsert_log(row: dict, path=None) -> None:
    """One row per date; a later snapshot the same day replaces the earlier one."""
    path = path or LOG_PATH
    rows = {r["date"]: r for r in read_log(path)}
    rows[row["date"]] = {k: row.get(k, "") for k in LOG_FIELDS}
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        w.writeheader()
        for d in sorted(rows):
            w.writerow({k: rows[d].get(k, "") for k in LOG_FIELDS})


def summarize(baseline: dict, equity_now: float, spy_now: float, curve: list[float], log_rows: list[dict]) -> dict:
    base, spy0 = float(baseline["equity"]), float(baseline["spy"])
    active_ret = equity_now / base - 1
    spy_ret = spy_now / spy0 - 1
    k = avg_net_exposure(log_rows)
    matched_ret = None if k is None else k * spy_ret
    return {
        "baseline_equity": base, "equity": equity_now,
        "active_pnl": equity_now - base, "active_ret": active_ret,
        "passive_value": base * (1 + spy_ret), "passive_pnl": base * spy_ret, "passive_ret": spy_ret,
        "diff": (equity_now - base) - base * spy_ret, "diff_ret": active_ret - spy_ret,
        "avg_net_exposure": k, "matched_ret": matched_ret,
        "matched_pnl": None if matched_ret is None else base * matched_ret,
        "skill_ret": None if matched_ret is None else active_ret - matched_ret,
        "max_drawdown": max_drawdown(curve), "daily_vol": daily_vol(curve),
    }


def series(rows: list[dict], baseline: dict) -> list[dict]:
    """One point per logged trading day: how far the active portfolio and the S&P (same starting money) are from Day 0."""
    base, spy0 = float(baseline["equity"]), float(baseline["spy"])
    out = [{"date": baseline["date"], "ours": 0.0, "spy": 0.0, "ours_pct": 0.0, "spy_pct": 0.0}]
    for r in sorted(rows, key=lambda r: r["date"]):
        if r["date"] <= baseline["date"]:
            continue
        o, s = float(r["equity"]) / base - 1, float(r["spy"]) / spy0 - 1
        out.append({"date": r["date"], "ours": base * o, "spy": base * s, "ours_pct": o, "spy_pct": s})
    return out


# ---------- broker side ----------
def _position(p) -> dict:
    side = p.side.value if hasattr(p.side, "value") else str(p.side)
    value = abs(float(p.market_value)) * (1 if side == "long" else -1)
    day = getattr(p, "change_today", None)
    return {"symbol": p.symbol, "side": side, "qty": abs(float(p.qty)), "avg_entry": float(p.avg_entry_price),
            "last": float(p.current_price), "value": value, "pnl": float(p.unrealized_pl),
            "day_pct": float(day) if day not in (None, "") else None}


def read_baseline() -> dict | None:
    try:
        return json.loads(BASELINE_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _history(tc) -> tuple[list[dt.date], list[float]]:
    from alpaca.trading.requests import GetPortfolioHistoryRequest
    h = tc.get_portfolio_history(GetPortfolioHistoryRequest(period="2M", timeframe="1D"))
    pts = [(dt.datetime.fromtimestamp(t, ET).date(), float(e)) for t, e in zip(h.timestamp or [], h.equity or []) if e is not None]
    return [d for d, _ in pts], [e for _, e in pts]


def collect(tc, rules: dict, today: dt.date | None = None) -> dict:
    """Everything about the account right now, plus the contest summary if Day 0 has been recorded. Read-only."""
    today = today or now_et().date()
    limits = risk.limits_from_rules(rules)
    acct = tc.get_account()
    equity, last_equity = float(acct.equity), float(acct.last_equity)
    positions = [_position(p) for p in tc.get_all_positions()]
    budget = (rules.get("contest") or {}).get("budget_usd")          # budget mode: a fixed budget is treated as the whole account
    spy_symbol = rules["benchmark"]["symbol"]
    spy = latest_prices([spy_symbol], rules["data_feed"]).get(spy_symbol)
    dates, curve_all = _history(tc)
    base0 = read_baseline()
    raw_equity = equity
    if budget:
        eq0 = float(base0["eq_raw"]) if base0 and base0.get("eq_raw") else equity
        budget = float(budget)
        equity, last_equity = sleeve.nav(budget, eq0, equity), sleeve.nav(budget, eq0, last_equity)
        if not base0:                                  # before Day 0 there is no "yesterday" for the new test
            last_equity = equity
        curve_all = [sleeve.nav(budget, eq0, e) for e in curve_all]
    start, end = window(rules)
    info = day_info(today, start, end)
    curve = [e for d, e in zip(dates, curve_all) if start <= d <= end] or []
    peak = max(curve_all + [equity]) if curve_all else equity
    try:
        market_open = bool(tc.get_clock().is_open)
    except Exception:
        market_open = None
    pos_value = sum(p["value"] for p in positions)
    out = {
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "market_open": market_open, "today": today.isoformat(),
        "account": ({"equity": equity, "last_equity": last_equity, "cash": equity - pos_value, "buying_power": max(0.0, equity - pos_value),
                     "long_mv": float(acct.long_market_value), "short_mv": abs(float(acct.short_market_value)),
                     "budget": budget, "raw_equity": raw_equity}
                    if budget else
                    {"equity": equity, "last_equity": last_equity, "cash": float(acct.cash), "buying_power": float(acct.buying_power),
                     "long_mv": float(acct.long_market_value), "short_mv": abs(float(acct.short_market_value))}),
        "positions": sorted(positions, key=lambda p: -abs(p["value"])),
        "halt": risk.halted_reason(equity, last_equity, peak, limits), "limits": asdict(limits),
        "spy": spy, "window": info, "baseline": read_baseline(), "summary": None,
    }
    in_win = [r for r in read_log() if start.isoformat() <= r["date"] <= end.isoformat()]
    if budget:
        out["series"] = sleeve.series(in_win) if out["baseline"] else []
        if out["baseline"] and spy:
            out["summary"] = sleeve.summary(budget, eq0, raw_equity, sleeve.read_ledger(), spy, pos_value,
                                            curve + ([equity] if not curve or curve[-1] != equity else []))
        return out
    if out["baseline"]:
        out["series"] = series([r for r in read_log() if start.isoformat() <= r["date"] <= end.isoformat()], out["baseline"])
    if out["baseline"] and spy:
        out["summary"] = summarize(out["baseline"], equity, spy, curve + ([equity] if not curve or curve[-1] != equity else []),
                                   [r for r in read_log() if start.isoformat() <= r["date"] <= end.isoformat()])
    return out


def snapshot(tc, rules: dict, today: dt.date | None = None) -> dict:
    """Record Day 0 (once), today's log row, and state/portfolio.json. Writes only inside state/."""
    today = today or now_et().date()
    state = collect(tc, rules, today)
    start, end = window(rules)
    STATE.mkdir(exist_ok=True)
    if state["baseline"] is None and today >= start and today <= end and state["market_open"] and state["spy"]:
        base = {"date": today.isoformat(), "taken_at": state["updated_at"], "equity": state["account"]["equity"],
                "spy": state["spy"], "note": "Day 0: equity of the paper account and the S&P 500 (SPY) price at the first run after the open."}
        if state["account"].get("budget"):
            pv = sum(p["value"] for p in state["positions"])
            base.update(eq_raw=state["account"]["raw_equity"], budget=state["account"]["budget"], start_positions_value=pv,
                        note="Day 0 of the budget test: the positions held now count as bought now, and the same dollars go into the S&P.")
            sleeve.append_flow({"id": "start", "ts": state["updated_at"], "symbol": "(start)", "side": "buy", "usd": pv, "spy_px": state["spy"]})
        BASELINE_PATH.write_text(json.dumps(base, indent=1))
        print(f"contest: Day 0 recorded: equity ${base['equity']:,.2f}, SPY {base['spy']:.2f}")
        state = collect(tc, rules, today)
    if state["baseline"] and start <= today <= end and state["spy"] and is_trading_day(today):
        a = state["account"]
        row = {"date": today.isoformat(), "equity": f"{a['equity']:.2f}", "long_mv": f"{a['long_mv']:.2f}",
               "short_mv": f"{a['short_mv']:.2f}", "spy": f"{state['spy']:.2f}"}
        if state.get("summary") and a.get("budget"):
            m = state["summary"]
            row.update(ours_pnl=f"{m['active_pnl']:.2f}", spy_pnl=f"{m['passive_pnl']:.2f}", capital=f"{m['capital']:.2f}")
        upsert_log(row)
        state = collect(tc, rules, today)
    if state["baseline"] and today > end and not FINAL_PATH.exists():
        FINAL_PATH.write_text(json.dumps({"final": True, "measured_at": state["updated_at"], "window": state["window"],
                                          "summary": state["summary"], "note": "Frozen on the first run after the window ended."}, indent=1))
        print("contest: window ended; final result frozen in state/contest_final.json")
    PORTFOLIO_PATH.write_text(json.dumps(state, indent=1))
    return state


def main() -> None:
    if sys.argv[1:] != ["snapshot"]:
        print(__doc__)
        return
    rules = load_rules()
    tc = connect_alpaca(require=True)
    assert_paper(tc)
    s = snapshot(tc, rules)
    w = s["window"]
    print(f"contest: {w['state']} (day {w['day']} of {w['days_total']}); equity ${s['account']['equity']:,.2f}; "
          f"{len(s['positions'])} positions; halt: {s['halt'] or 'no'}")
    if s["summary"]:
        m = s["summary"]
        print(f"contest: active {m['active_ret']:+.2%} vs S&P {m['passive_ret']:+.2%} (difference ${m['diff']:+,.2f}); "
              f"matched S&P {('%+.2f%%' % (m['matched_ret'] * 100)) if m['matched_ret'] is not None else 'n/a'}")


if __name__ == "__main__":
    main()
