# How the active book is run (owner, 2026-12-19)

The experiment: one account that is **actively managed** for 60 days (Day 0 = 2026-12-04, measured at the close of
2027-02-02), like a stockbroker working in the background, compared with the same dollars in the S&P 500. It is not a
buy-and-hold test. Positions are held as long as the thesis lives, usually days to a few weeks, and sold when it
stops working. Paper account only. Money is `$10,000`, long only, no leverage.

## The thesis (owner, 2026-12-19)
Does an **active** account, one that checks the market every day and buys and sells on the signals, beat a steady
investment in the S&P 500? Active, not aggressive: no need to trade for the sake of trading, but never sit on a
position just because the test is 60 days long. A holding that is no good is sold; a good opportunity is bought.
**The 60-day clock is not restarted**: Day 0 stays 2026-12-04, measured at the close of 2027-02-02. The seven starting
picks have no special status; they are sold when the exit bar says so. The S&P comparison is unchanged.

## The team
- **Up to 20 positions** at once (code limit `max_positions: 20`, `risk.py`).
- Aim for about **$500 each** (5% of the budget); up to **$1,000** (10%) when the evidence is strong. The code limit
  is $2,000 (20%).
- Free cash is fine to hold. Nothing is compared against idle cash, so there is no duty to be fully invested, but the
  book should be **turning over**: every manager turn looks for a buy or a sell, and a turn with no action says why.

## The entry bar (to buy)
All of these, for every buy ticket:
1. **Sources.** At least **2 independent voices** bullish within 7 days, none bearish. Shows that share a host count as
   one voice (Table Four and the Angry Bull both feature Gili Biman). `briefing.py` computes this
   (`MEETS SOURCE BAR`).
2. **Or one strong source, shown to the owner first.** A single voice that says they bought or recommends buying with high
   confidence is flagged in the turn's report (`STRONG SINGLE SOURCE`) with what they said. A strong single source can
   be bought in a **half-size starter ($250)** at the manager's discretion, and the owner is told in the same report.
3. **A live price check.** From `state/briefing.md` (run the briefing workflow first): the price, the 1-month range and
   today's move. Do not chase: avoid buying a stock that is already more than 8% up on the day unless the thesis is
   a dated catalyst; say why in the ticket.
4. **A catalyst or a reason now.** What happens, and by when, that should move the price.
5. **The `sanity` line** (valuation against its own history or peers, and the worst-case drop).
6. **Room.** Fewer than 20 positions, the size fits the free cash, and the sector has room (see Diversification below).

## Diversification (owner, 2026-12-19: imitate a real, healthy account, like the Angry Bull's team)
- **Target: about 30% per sector, as a rule of thumb, not a hard rule** (owner, 2026-12-19: hold more tech if the signals are
  really good; a 50% tech account is fine if that is what is right; do whatever makes the most profit in 60 days). The
  briefing flags a sector over 30%; the manager may exceed it and writes why in the ticket's sanity line. The only code
  limit is a 60% backstop per sector on a new buy (`risk.sector_problem`). A name missing from `sectors.yaml` is refused until
  it is added. Selling is always allowed.
- **Broad tech funds count as Technology** (QQQ, SMH, CIBR). Do not add another broad tech fund: it doubles what the account
  already owns (the Angry Bull skipped QQQ for exactly this reason).
- **Spread across themes, not just tickers**: aim for at least 5 sectors once the book is built, and for ideas that win in
  more than one world (the Angry Bull's second-order AI plays, air travel, aging population, the high-end consumer).
- **Keep cash as the risk dial**: at least 10% of the account stays in cash, 15-25% when the market is shaky (the Angry
  Bull ran 15-20%). Undeployed cash is not compared with anything, so holding some costs the test nothing.
- A name that meets the source bar but whose sector is over the guideline is a **rotation candidate** if the signal is not strong enough to simply add: sell the weakest holding in that
  sector first (exit bar, "better use of the money"), then buy.

## The exit bar (to sell)
Any of these, checked every turn on every position:
- **The thesis broke** (the reason in the buy ticket is no longer true, or the sources turned bearish).
- **Stop:** down about 8% from entry with no new reason to hold. Sell and write down what went wrong.
- **Target reached or the catalyst has passed** and the move is done. Take the profit; do not wait for more.
- **A better use of the money.** A clearly stronger candidate and no free cash: sell the weakest holding.
- **Time:** a position that has gone nowhere for about 10 trading days is rotated.
- Winners can be trimmed in part (sell half) when they are far above the plan.

## Day trades
Swing trading (hold at least one night) is the default. A real account under $25,000 may make at most **3 day
trades in any 5 trading days**, so the same limit applies here: a same-day buy and sell needs a written reason, and no
more than 3 in any 5 trading days. Reminder: this is a paper account and a day trade costs nothing here, but it would
in real life (spreads, the day-trade rule), so do not use it as a habit.

## Every turn (9:35 and 3:07 ET)
1. Snapshot, then run the briefing workflow (`briefing.yml`) and read `state/briefing.md`.
2. Walk the open positions against the exit bar. Then the candidates against the entry bar.
3. Write tickets for the trades, validate, push, start the daily workflow.
4. Report in at most 5 short lines, including: trades made, any `STRONG SINGLE SOURCE` flagged for the owner, and the standing.

## Weekly (Friday 3:07 PM)
For each of the top candidates, a ticket or a one-line reason for passing, so passes can be scored later.

## Never
Real money, bypassing `risk.py` or the paper guards, S&P funds, leveraged or inverse funds, shorts, orders by any route
but tickets.
