"""Cancel OPEN (not yet filled) buy orders for one symbol on the Alpaca PAPER account.

    python cancel_orders.py --symbol SPY             # dry run: list what would be cancelled
    python cancel_orders.py --symbol SPY --confirm   # cancel them and record it in activity/

Only unfilled orders can be cancelled; a filled position is never touched (selling is exits.py's job).
"""
from __future__ import annotations

import argparse
import datetime as dt
import re

from common import ET, ROOT, assert_paper, connect_alpaca
from activity import append_report

OPEN = {"new", "accepted", "pending_new", "accepted_for_bidding", "partially_filled", "held"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--confirm", action="store_true", help="actually cancel (default: dry run)")
    args = ap.parse_args()
    symbol = args.symbol.strip().upper()
    if not re.fullmatch(r"[A-Z]{1,5}(\.[A-Z]{1,2})?", symbol):      # the value arrives from a workflow input
        raise SystemExit(f"Not a valid ticker: {args.symbol!r}")

    tc = connect_alpaca(require=True)
    assert_paper(tc)
    from alpaca.trading.enums import QueryOrderStatus
    from alpaca.trading.requests import GetOrdersRequest
    orders = tc.get_orders(filter=GetOrdersRequest(status=QueryOrderStatus.OPEN, symbols=[symbol], limit=100))
    todo = [o for o in orders if o.side.value == "buy" and o.status.value in OPEN]
    if not todo:
        print(f"No open buy orders for {symbol}.")
        return
    lines = []
    for o in todo:
        what = f"{o.side.value} {symbol} notional {o.notional or '-'} qty {o.qty or '-'} status {o.status.value} id {o.client_order_id}"
        if args.confirm:
            tc.cancel_order_by_id(o.id)
            what = "CANCELLED: " + what
        else:
            what = "would cancel: " + what
        lines.append(what)
        print(what)
    if args.confirm:
        now = dt.datetime.now(ET)
        note = (f"# Manual action {now:%Y-%m-%d %H:%M} ET\n\nCancelled {len(todo)} open buy order(s) for {symbol} at the owner's request "
                f"(S&P 500 funds are never traded, to keep the benchmark clean):\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")
        (ROOT / "activity").mkdir(exist_ok=True)
        append_report(ROOT / "activity" / f"{now:%Y-%m-%d}.md", note)
    else:
        print("Dry run: nothing cancelled. Re-run with --confirm to cancel.")


if __name__ == "__main__":
    main()
