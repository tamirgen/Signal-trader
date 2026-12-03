"""The $10K budget test: our trades vs the S&P 500, the same dollars at the same time.

The paper account is bigger than the budget, so the test treats a fixed budget (rules.yaml contest.budget_usd) as the
whole account: NAV = budget + (account equity now - account equity at the start). Everything else in the account is ignored.

The S&P side ("twin") follows one rule, the way a real investor would hold an index fund:
  * every time our invested money reaches a NEW HIGH, the same extra dollars are put in the S&P at that moment;
  * selling one of our positions never sells the S&P (the index runs permanently);
  * buying again with money we got from an earlier sale adds nothing new to the S&P (those dollars are already in it).
So both sides always compare the same capital. Our profit counts realised and unrealised gains; cash from sales just sits.
Pure functions, no network.
"""
from __future__ import annotations

import json

from common import ROOT

LEDGER_PATH = ROOT / "state" / "ledger.json"


def nav(budget: float, eq_start: float, eq_now: float) -> float:
    return budget + (eq_now - eq_start)


def read_ledger(path=None) -> list[dict]:
    try:
        return json.loads((path or LEDGER_PATH).read_text()).get("flows", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def append_flow(flow: dict, path=None) -> None:
    path = path or LEDGER_PATH
    flows = read_ledger(path)
    if any(f.get("id") == flow.get("id") for f in flows):
        return
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"flows": flows + [flow]}, indent=1))


def twin(flows: list[dict], spy_now: float) -> dict:
    """Capital put in, S&P units bought with it, from the ledger (buys need spy_px; sells only change the net)."""
    net = capital = units = 0.0
    for f in flows:
        usd = float(f["usd"])
        if f["side"] == "buy":
            net += usd
            if net > capital + 1e-9:
                add = net - capital
                units += add / float(f["spy_px"])
                capital = net
        else:
            net -= usd
    return {"capital": capital, "spy_units": units, "spy_value": units * spy_now, "spy_pnl": units * spy_now - capital}


def summary(budget: float, eq_start: float, eq_now: float, flows: list[dict], spy_now: float, positions_value: float,
            curve: list[float]) -> dict:
    """The numbers the app and dashboard show. Keys active_* / passive_* / diff* match the old contest summary."""
    t = twin(flows, spy_now)
    n = nav(budget, eq_start, eq_now)
    ours_pnl = n - budget
    cap = t["capital"]
    a_ret = ours_pnl / cap if cap else 0.0
    p_ret = t["spy_pnl"] / cap if cap else 0.0
    peak, worst = (curve[0] if curve else n), 0.0
    for v in curve + [n]:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return {"budget": budget, "nav": n, "equity": n, "cash": n - positions_value, "put_to_work": positions_value, "capital": cap,
            "baseline_equity": budget, "active_pnl": ours_pnl, "active_ret": a_ret,
            "passive_value": cap + t["spy_pnl"], "passive_pnl": t["spy_pnl"], "passive_ret": p_ret,
            "diff": ours_pnl - t["spy_pnl"], "diff_ret": a_ret - p_ret,
            "avg_net_exposure": None, "matched_ret": None, "matched_pnl": None, "skill_ret": None,
            "max_drawdown": worst, "daily_vol": None}


def series(rows: list[dict]) -> list[dict]:
    """One point per logged day: profit in dollars of ours vs the S&P twin on the same capital."""
    out = []
    for r in sorted(rows, key=lambda r: r["date"]):
        if r.get("ours_pnl") in (None, "") or r.get("spy_pnl") in (None, ""):
            continue
        cap = float(r.get("capital") or 0)
        o, s = float(r["ours_pnl"]), float(r["spy_pnl"])
        out.append({"date": r["date"], "ours": o, "spy": s, "ours_pct": o / cap if cap else 0.0, "spy_pct": s / cap if cap else 0.0})
    return out
