# Trade tickets

This is how the actively managed portfolio (the contest, see `DECISIONS.md`) trades. A decision becomes a small YAML
file here, committed **before** it runs, with a written reason. `execute_tickets.py` then validates every ticket against
the risk limits and sends the orders to the Alpaca **paper** account only. Nothing else places discretionary orders.

```yaml
# tickets/2026-12-01-0935.yaml
date: 2026-12-01                # the decision date; a ticket is stale after the next day
tickets:
  - id: 20261201-0935-01        # unique forever; the broker order id is "tkt-<id>", so a ticket runs at most once
    action: buy                 # buy | sell | short | cover
    symbol: NVDA
    usd: 15000                  # or  shares: 10  (sell and cover also accept  shares: all)
    source: signal              # signal | theme | news | discretionary
    reason: "Plain-words reason: what we expect and what would prove it wrong."
    sanity: "Price sanity (required for buy/short): rough valuation vs its own history or peers, and the worst-case drop, in one or two sentences."
```

Current test (2026-12-03): a $10K budget, long only (`buy` and `sell` only; shorts are refused), no leverage, at most $2,000 per position, at most 20 open positions, and same-day round trips only with a written reason (at most 3 in any 5 trading days; see `STRATEGY.md`). The rules below are the code ceilings; rules.yaml tightens them.

Rules enforced in code (`risk.py`, ceilings that the rules file can only tighten):
total exposure at most 2x equity; one position at most 20% of equity; short exposure at most 50% of equity;
no new risk after a 5% loss in a day or a 15% fall from the peak (reducing is always allowed); US stocks and ordinary ETFs
only on major exchanges, price at least $5, no leveraged or inverse funds, no S&P 500 funds; shorts need a borrowable stock
and whole shares; at most 12 orders per run; orders only while the market is open.
