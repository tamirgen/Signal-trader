"""Read-only: print what the Alpaca PAPER account can do (money, margin, shorting). Places no orders.

    python account_info.py

The account number is never printed. Run it from GitHub (workflow "account-info") because the keys live there.
"""
from __future__ import annotations

from common import assert_paper, connect_alpaca


def main() -> None:
    tc = connect_alpaca(require=True)
    assert_paper(tc)                                   # refuses anything that is not a paper account
    a = tc.get_account()
    rows = [
        ("paper account", "yes (checked)"),
        ("status", a.status.value if hasattr(a.status, "value") else a.status),
        ("equity", f"${float(a.equity):,.2f}"),
        ("cash", f"${float(a.cash):,.2f}"),
        ("buying power", f"${float(a.buying_power):,.2f}"),
        ("margin multiplier", a.multiplier),
        ("shorting enabled", a.shorting_enabled),
        ("long market value", f"${float(a.long_market_value):,.2f}"),
        ("short market value", f"${float(a.short_market_value):,.2f}"),
        ("pattern day trader flag", a.pattern_day_trader),
        ("day trades in last 5 days", a.daytrade_count),
        ("trading blocked", a.trading_blocked),
        ("account blocked", a.account_blocked),
    ]
    for k, v in rows:
        print(f"  {k:<26} {v}")
    positions = tc.get_all_positions()
    print(f"  open positions             {len(positions)}")
    for p in positions:
        print(f"    {p.symbol:<7} {p.side.value:<5} qty {float(p.qty):>10.4f}  value ${float(p.market_value):>10,.2f}")


if __name__ == "__main__":
    main()
