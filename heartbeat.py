"""Two "I'm alive" phone messages on every US trading day: one just after the open, one near the close.

    python heartbeat.py

Reads state/portfolio.json (written by the snapshot earlier in the same run) and reports where the account stands.
Each slot is sent at most once per day (state/heartbeat.json remembers it), so repeat runs stay quiet. A message
that cannot be sent never fails the run. Display only: no orders, no keys beyond the notification topic.
"""
from __future__ import annotations

import datetime as dt
import json
import os

from common import REPORTS, ROOT, now_et

STATE = ROOT / "state"
PORTFOLIO = STATE / "portfolio.json"
MARKER = STATE / "heartbeat.json"


def slot_for(now: dt.datetime) -> str | None:
    """'open' from 9:30 to 12:00 ET, 'close' from 16:00 ET on (the 4:10 PM closing run), otherwise None."""
    t = now.hour * 60 + now.minute
    if 9 * 60 + 30 <= t < 12 * 60:
        return "open"
    if t >= 16 * 60:
        return "close"
    return None


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:+.2f}%"


def message(state: dict, slot: str, trades_today: int) -> tuple[str, str]:
    a, w, m = state["account"], state["window"], state.get("summary")
    equity, day_pl = a["equity"], a["equity"] - a["last_equity"]
    gross = (a["long_mv"] + abs(a["short_mv"])) / equity if equity else 0.0
    lines = [f"Account ${equity:,.0f} (today {day_pl:+,.0f}$); invested {gross:.0%} of equity, {len(state['positions'])} positions."]
    if m:
        lines.append(f"Contest: you {_pct(m['active_ret'])} vs S&P {_pct(m['passive_ret'])} ({m['diff']:+,.0f}$).")
    if w["state"] == "running":
        head = f"day {w['day']} of {w['days_total']}"
    elif w["state"] == "not_started":
        head = f"starts {w['start']}"
    else:
        head = "finished"
    if slot == "open":
        title = f"Market open - contest {head}"
        lines.append("Next: Claude reviews signals and news; you get an alert for every trade.")
    else:
        title = f"Market close - contest {head}"
        lines.append(f"Trades today: {trades_today}." if trades_today else "No trades today.")
    if state.get("halt"):
        lines.append(f"HALTED: {state['halt']}")
    return title, "\n".join(lines)


def load_marker(today: str) -> dict:
    """{"date", "slots": [...], "trades": N} for today. Starts fresh on a new day; reads the first version's format too."""
    try:
        raw = json.loads(MARKER.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        raw = {}
    if raw.get("date") == today:
        return {"date": today, "slots": list(raw.get("slots", [])), "trades": int(raw.get("trades", 0))}
    if today in raw and isinstance(raw[today], list):                 # first format: {date: [slots]}
        return {"date": today, "slots": list(raw[today]), "trades": 0}
    return {"date": today, "slots": [], "trades": 0}


def main() -> None:
    if os.environ.get("MARKET_STATUS") != "open":
        print("heartbeat: not a trading day")
        return
    today = now_et().date().isoformat()
    marker = load_marker(today)
    try:
        tickets = json.loads((REPORTS / "tickets_executed.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        tickets = []
    # Every run adds the orders it sent; a repeat run sees them as "already", so nothing is counted twice.
    marker["trades"] += sum(1 for t in tickets if t.get("status") == "sent")
    STATE.mkdir(exist_ok=True)
    MARKER.write_text(json.dumps(marker))
    slot = slot_for(now_et())
    if not slot:
        print("heartbeat: outside the open and close windows")
        return
    try:
        state = json.loads(PORTFOLIO.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        print("heartbeat: no portfolio snapshot yet")
        return
    if slot in marker["slots"]:
        print(f"heartbeat: {slot} message already sent today")
        return
    title, body = message(state, slot, marker["trades"])
    print(f"heartbeat ({slot}): {title}\n{body}")
    import notify
    if notify.send(title, body, tags="bar_chart"):
        marker["slots"].append(slot)
        MARKER.write_text(json.dumps(marker))


if __name__ == "__main__":
    main()
