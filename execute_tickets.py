"""Execute reviewed trade tickets on the Alpaca PAPER account. This is how the actively managed portfolio trades.

    python execute_tickets.py            # dry run: validate the tickets and show what would happen (no orders)
    python execute_tickets.py --paper    # send the orders to the Alpaca PAPER account

Tickets are small YAML files in tickets/, committed to the repository with their reasons BEFORE they run, so every
decision has an audit trail and passes code review of its limits. Format (see tickets/README.md):

    date: 2026-12-01                  # the decision date; a ticket is stale after the next day
    tickets:
      - id: 20261201-0935-01          # unique; the broker order id is "tkt-<id>", so a ticket can run at most once
        action: buy                   # buy | sell | short | cover
        symbol: NVDA
        usd: 15000                    # or  shares: 10  (sell/cover also accept  shares: all)
        source: signal                # signal | theme | news | discretionary
        reason: "Plain-words reason, at least 10 characters"

Every ticket must pass risk.check_order (position, exposure, short, halt and instrument limits) using the account's
current numbers. Orders reducing exposure are always allowed; orders adding exposure are refused when trading is halted.
Orders are only sent while the market is open. Paper account only: the same guards as everywhere else.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path

import yaml

import risk
from common import REPORTS, ROOT, assert_paper, connect_alpaca, fetch_order, latest_prices, load_rules, now_et

TICKETS_DIR = ROOT / "tickets"          # a dry run may point elsewhere with the TICKETS_DIR environment variable
OUT = REPORTS / "tickets_executed.json"
ACTIONS = {"buy", "sell", "short", "cover"}
SOURCES = {"signal", "theme", "news", "discretionary"}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,48}$")


# ---------- reading and validating tickets ----------
def load_tickets(directory: Path = TICKETS_DIR) -> list[dict]:
    out = []
    for path in sorted(directory.glob("*.yaml")):
        try:
            doc = yaml.safe_load(path.read_text()) or {}
        except yaml.YAMLError as exc:
            out.append({"id": f"{path.name}", "problem": f"file is not valid YAML ({type(exc).__name__})"})
            continue
        default_date = str(doc.get("date", ""))
        for t in doc.get("tickets") or []:
            t = dict(t)
            t.setdefault("date", default_date)
            t["file"] = path.name
            out.append(t)
    return out


def validate(t: dict) -> str | None:
    """Why a ticket is malformed, or None."""
    if t.get("problem"):
        return t["problem"]
    if not ID_RE.match(str(t.get("id", ""))):
        return "id must be 4-48 letters, digits, - or _"
    if t.get("action") not in ACTIONS:
        return f"action must be one of {sorted(ACTIONS)}"
    if not risk.SYMBOL_RE.match(str(t.get("symbol", ""))):
        return "symbol is not a valid ticker"
    if t.get("source") not in SOURCES:
        return f"source must be one of {sorted(SOURCES)}"
    if len(str(t.get("reason", "")).strip()) < 10:
        return "a written reason (at least 10 characters) is required"
    if t.get("action") in ("buy", "short") and len(str(t.get("sanity", "")).strip()) < 20:
        return "a price-sanity line is required when opening a position: rough valuation vs history or peers, and the worst-case drop"
    try:
        dt.date.fromisoformat(str(t.get("date")))
    except ValueError:
        return "date must be an ISO date like 2026-12-01"
    usd, shares = t.get("usd"), t.get("shares")
    if (usd is None) == (shares is None):
        return "give exactly one of usd or shares"
    if usd is not None and not (isinstance(usd, (int, float)) and usd > 0):
        return "usd must be a positive number"
    if shares is not None and shares != "all" and not (isinstance(shares, (int, float)) and shares > 0):
        return "shares must be a positive number or 'all'"
    if shares == "all" and t["action"] not in ("sell", "cover"):
        return "'all' is only for sell or cover"
    return None


def is_stale(t: dict, today: dt.date) -> bool:
    return today > dt.date.fromisoformat(str(t["date"])) + dt.timedelta(days=1)


# ---------- turning a ticket into an order ----------
def plan_order(t: dict, price: float, held_qty: float, asset: dict | None) -> tuple[dict | None, str | None]:
    """(order, problem). order: {"side": "buy"|"sell", "qty": float|None, "notional": float|None, "value": float}.
    held_qty is signed: long positive, short negative."""
    action = t["action"]
    shares, usd = t.get("shares"), t.get("usd")
    if action == "buy":
        if held_qty < 0:
            return None, "a short is open in this symbol: use 'cover' to close it"
        if usd is not None and asset and asset.get("fractionable"):
            return {"side": "buy", "qty": None, "notional": round(float(usd), 2), "value": float(usd)}, None
        qty = float(shares) if shares is not None else math.floor(float(usd) / price)
        if qty < 1 and not (asset and asset.get("fractionable")):
            return None, "less than one whole share for this amount (the stock cannot be bought in fractions)"
        return {"side": "buy", "qty": qty, "notional": None, "value": qty * price}, None
    if action == "sell":
        if held_qty <= 0:
            return None, "no long position to sell (use 'short' to open a short)"
        qty = held_qty if shares == "all" else min(held_qty, float(shares) if shares is not None else float(usd) / price)
        return {"side": "sell", "qty": round(qty, 9), "notional": None, "value": qty * price}, None
    if action == "short":
        if held_qty > 0:
            return None, "a long is open in this symbol: sell it first"
        qty = math.floor(float(shares)) if shares is not None else math.floor(float(usd) / price)
        if qty < 1:
            return None, "less than one whole share (shorts are whole shares only)"
        return {"side": "sell", "qty": float(qty), "notional": None, "value": qty * price}, None
    if held_qty >= 0:                                         # cover
        return None, "no short position to cover"
    cap = abs(held_qty)
    qty = cap if shares == "all" else min(cap, math.floor(float(shares) if shares is not None else float(usd) / price))
    if qty < 1:
        return None, "less than one whole share to cover"
    return {"side": "buy", "qty": float(qty), "notional": None, "value": qty * price}, None


def _asset_dict(a) -> dict:
    g = lambda x: getattr(x, "value", x)  # noqa: E731
    return {"asset_class": g(a.asset_class), "tradable": bool(a.tradable), "status": g(a.status), "exchange": g(a.exchange),
            "name": a.name, "shortable": bool(a.shortable), "easy_to_borrow": bool(a.easy_to_borrow), "fractionable": bool(a.fractionable)}


# ---------- the run ----------
def run(tc, rules: dict, tickets: list[dict], today: dt.date, paper: bool, state: dict | None = None,
        price_fn=None, asset_fn=None, fetch=None) -> list[dict]:
    """Returns one result per ticket. Nothing is sent unless paper=True. Injected functions are for tests."""
    import contest
    limits = risk.limits_from_rules(rules)
    fetch = fetch or fetch_order
    price_fn = price_fn or (lambda sym: latest_prices([sym], rules["data_feed"]).get(sym))
    asset_fn = asset_fn or (lambda sym: _asset_dict(tc.get_asset(sym)))
    results, pending = [], []
    for t in tickets:
        res = {k: t.get(k) for k in ("id", "action", "symbol", "usd", "shares", "source", "reason", "sanity", "date", "file")}
        problem = validate(t)
        if problem:
            results.append({**res, "status": "invalid", "note": problem})
        elif is_stale(t, today):
            results.append({**res, "status": "stale", "note": "older than one day; not executed (write a new ticket)"})
        elif fetch(tc, f"tkt-{t['id']}") is not None:
            results.append({**res, "status": "already", "note": "already sent to the broker"})
        else:
            pending.append((t, res))
    if not pending:
        return results

    market_open = True
    if tc is not None:
        try:
            market_open = bool(tc.get_clock().is_open)
        except Exception:
            market_open = False
    if not market_open and paper:                      # a dry run sends nothing, so it can show the plan at any time
        return results + [{**res, "status": "waiting", "note": "market is closed; will run at the next scheduled run"} for _, res in pending]

    state = state or contest.collect(tc, rules, today)
    equity = state["account"]["equity"]
    signed = {p["symbol"]: p["value"] for p in state["positions"]}
    qty_held = {p["symbol"]: (p["qty"] if p["side"] == "long" else -p["qty"]) for p in state["positions"]}
    halt = state.get("halt")
    sectors = risk.load_sectors()
    sent = 0
    for t, res in pending:
        sym = t["symbol"]
        if sent >= limits.max_orders_per_run:
            results.append({**res, "status": "deferred", "note": f"more than {limits.max_orders_per_run} orders in one run; the rest wait"})
            continue
        price = price_fn(sym)
        if not price:
            results.append({**res, "status": "refused", "note": "no current price available"})
            continue
        try:
            asset = asset_fn(sym)
        except Exception:
            asset = None
        order, problem = plan_order(t, float(price), qty_held.get(sym, 0.0), asset)
        if problem is None:
            problem = risk.check_order(sym, order["side"], order["value"], equity, signed, limits, float(price), asset, halt)
        if problem is None:
            problem = risk.sector_problem(sym, order["side"], order["value"], equity, signed, sectors, limits)
        if problem:
            results.append({**res, "status": "refused", "note": problem})
            continue
        entry = {**res, "status": "dry run" if not paper else "sent", "price": float(price), "side": order["side"],
                 "qty": order["qty"], "notional": order["notional"], "value": round(order["value"], 2),
                 "note": "would be sent (dry run)" if not paper else ""}
        if paper:
            from alpaca.common.exceptions import APIError
            from alpaca.trading.enums import OrderSide, TimeInForce
            from alpaca.trading.requests import MarketOrderRequest
            try:
                o = tc.submit_order(MarketOrderRequest(
                    symbol=sym, side=OrderSide.BUY if order["side"] == "buy" else OrderSide.SELL, time_in_force=TimeInForce.DAY,
                    client_order_id=f"tkt-{t['id']}", **({"qty": order["qty"]} if order["qty"] else {"notional": order["notional"]})))
                entry["note"] = f"order {o.status.value}"
            except APIError as exc:
                entry.update(status="rejected", note=f"the broker rejected it: {str(exc)[:160]}")
                results.append(entry)
                continue
        if paper:                                        # the budget test's S&P twin needs every buy and sell (sleeve.py)
            try:
                import sleeve
                spy_px = latest_prices([rules["benchmark"]["symbol"]], rules["data_feed"]).get(rules["benchmark"]["symbol"])
                sleeve.append_flow({"id": t["id"], "ts": dt.datetime.now(dt.timezone.utc).isoformat(), "symbol": sym,
                                    "side": order["side"], "usd": round(order["value"], 2), "spy_px": spy_px})
            except Exception as exc:
                print(f"ledger: could not record {t['id']} ({type(exc).__name__}); the S&P twin needs it")
        # later tickets in the same run see this one's effect
        sign = 1 if order["side"] == "buy" else -1
        signed[sym] = signed.get(sym, 0.0) + sign * order["value"]
        qty_held[sym] = qty_held.get(sym, 0.0) + sign * (order["qty"] if order["qty"] else order["value"] / float(price))
        sent += 1
        results.append(entry)
    return results


def main() -> None:
    paper = "--paper" in sys.argv[1:]
    rules = load_rules()
    tickets = load_tickets(Path(os.environ["TICKETS_DIR"]) if (not paper and os.environ.get("TICKETS_DIR")) else TICKETS_DIR)
    if not tickets:
        print("tickets: none")
        REPORTS.mkdir(exist_ok=True)
        OUT.write_text("[]")
        return
    tc = connect_alpaca(require=paper)
    if tc is None:                                     # dry run without keys: validate only
        for t in tickets:
            print(f"  {t.get('id')}: {validate(t) or 'valid'}")
        return
    if paper:
        assert_paper(tc)
    results = run(tc, rules, tickets, now_et().date(), paper)
    REPORTS.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(results, indent=1, default=str))
    for r in results:
        print(f"  {r['status'].upper():<9} {r.get('action', ''):<6} {r.get('symbol', ''):<6} {r.get('id')}  {r.get('note', '')}")


if __name__ == "__main__":
    main()
