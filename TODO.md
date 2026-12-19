# To-do list

Living list. Keep it short and current: move finished items to "Done", add the date. Owner = who has to act.
Last updated 2026-12-03.

## Next up ($10K budget test: 2026-12-04 to 2027-02-02; the $100K contest ended 2026-12-03, see DECISIONS.md)

| # | Item | Owner | Notes |
|---|---|---|---|
| 0 | Verify Day 0 on 2026-12-04: baseline recorded, ledger seeded with the seven picks, app shows the new $10K card | Claude | Needs the phone-app preview approved (branch app-v11-budget). |
| 0b | Before real money: sizing rules for a real $10K account (PDT limit under $25K, no shorts, fees) | Owner + Claude | Decided for the test: long only, 20% cap, no day trades. |

| # | Item | Owner | Notes |
|---|---|---|---|
| 2 | Open the phone app on a real phone and confirm it looks right and installs. Close and reopen it once after the update so the new buttons load | Owner | https://tamirgen.github.io/Signal-trader/app/ |
| 2b | Confirm the outside 15-minute refresh job (cron-job.org) keeps arriving each trading day; its token expires 2027-03-01 | Claude | Set up 2026-12-01; test run returned 204. |
| 3 | Review `universe.yaml` (19 themes, ~113 tickers): remove anything you don't want to own | Owner | Drafted by Claude, never reviewed by a human. |
| 6 | Alert when **no run happened** by 10:00 ET (a missed run is silent today; failures and placed orders already send a phone message once ntfy is set up) | Claude | Needs an outside check; see SETUP.md section 5. |
| 7 | Verify extracted quotes against the transcript and flag ones that don't appear | Claude | Quotes are currently model output, unchecked. |
| 8 | More tests for the paths never run live: exits, partial fills, rejected orders, daylight-saving change | Claude | Exits first happen ~2027-02-25. |
| 9 | Weekly check of the shadow account: does the "strength" rating predict anything? | Claude | High-strength ideas did worse than low so far. |
| 10 | `activity/latest.json` appears after the next daily run; confirm the dashboard "Today" panel shows | Claude | Known gap until then. |

| 11 | Add the heartbeat messages' first live check (open 9:35 ET and close 4:10 PM ET on 2026-12-01) | Claude | Built 2026-12-01. |
| 12 | Active book (2026-12-19): run `briefing.yml` before each manager turn, trade by the entry and exit bars in `STRATEGY.md`, flag any STRONG SINGLE SOURCE to the owner. Score the weekly pass-log on Fridays | Claude | Replaces "wait for a perfect idea". |

## Before any real-money trading (hard blockers; full list in SECURITY.md)

Nothing here is built or enabled. The system is paper-only by design and stays that way until the owner decides otherwise.

- [ ] Written go/no-go numbers on top of the owner's success measure (60-day profit vs the S&P 500): how much better, over how many positions, what loss is tolerable? (UNSURES #12)
- [ ] Make the dashboard and phone app private (login required). Today they are public.
- [ ] Separate live credentials in a protected GitHub Environment that needs the owner's approval for every run.
- [ ] Live trading path written, reviewed by an independent reviewer, and tested on paper first.
- [ ] Alerts, a one-click kill switch, a daily reconciliation of our records against the broker, and limits sized for the real amount.
- [ ] Tax, residency and account-type questions answered (UNSURES #11).
- [ ] Move automatic data commits off the `main` branch so `main` can require reviews.

## Proposed, waiting for the owner's OK (measurement only, not data sources; see DECISIONS.md)

Neither changes live trading during the 60-day test.

| # | Item | Why |
|---|---|---|
| P2 | Add random-pick and momentum baselines to the shadow account | Shows whether the signals beat simply picking from the same list. |

## The contest (running from 2026-12-01)

- **Day 0 = Tue 2026-12-01**: the snapshot at the first run after the open records the starting equity and the S&P price. Before that, nothing is traded by hand.
- Claude manages the portfolio at 9:35 ET and 3:07 PM ET through tickets (see README, "The contest"). Watch it on the dashboard and the phone app; every trade sends a phone alert.
- Owner: nothing required. You can tighten the limits in `rules.yaml` (`risk:`) at any time, or stop trading by deleting the `LIVE_PAPER` variable.

## Milestones

- **Contest checkpoints:** day 14 (2026-12-15), midpoint (2026-12-31), final result **2027-02-01** (window ends at the close Fri 2027-01-29). Reminders are scheduled.

## Later / ideas

- After the first 60-day results (~2027-02-25), only if a specific weakness calls for it: SEC filings as a fact-check, FRED for macro claims. The rest of the data-source brief was declined (DECISIONS.md).

- Fairer benchmark (adjust for risk, e.g. beta, or sector-matched), not just the S&P 500.
- News headlines as a second source of world events, not only podcasts.
- Extended-hours (pre-market / after-hours) orders for same-day fills of after-close signals (UNSURES #3).
- Stop-loss or "thesis broken" exit rules; drawdown circuit breaker.
- Full dependency lock with hashes; SIP data feed instead of IEX.
- Weekly written summary of the test.

## Done

- 2026-12-01: Outside backup for the daily run on cron-job.org (9:45, 15:45, 16:45 ET weekdays); test run succeeded.
- 2026-12-01: Episodes now record published_at, retrieved_at and a transcript hash (P1, approved by the owner). New episodes only; older ones stay blank.
- 2026-12-01: App v8: period dropdown (today, month, 30 and 60 days, all time) with four simple cards and the chart.
- 2026-12-01: App v7: clearer top card (profit since start first, then the S&P verdict, plain wording, a "What is this contest?" explainer). Positions list unchanged.
- 2026-12-01: App v6: the market badge says pre-market, after hours, or when it next opens (in your time).
- 2026-12-01: Two-step login on GitHub, Alpaca, cron-job.org and the email account; Anthropic spend limit advised. Outside 15-minute refresh job created on cron-job.org (token scoped to Actions on this repo). Daily heartbeat messages at the open and close, with a 4:10 PM closing run.
- 2026-11-29: S&P 500 funds (SPY, VOO, IVV, SPLG) can never be traded by either book; SPY removed from the theme universe; the queued SPY order was cancelled and recorded.
- 2026-11-29: Interim precise starts (9:35 ET and 3:07 PM ET weekdays) via the Claude working session, GitHub's cron kept as a fallback. Separate unattended Claude sessions were tried and do not work (no repo access).
- 2026-11-29: Security hardening round 1: hard order limits in code, pinned GitHub Actions and dependencies, least-privilege workflow permissions, weekly update checks, security policy tests.
- 2026-11-30: Contest built (risk limits, scorekeeper, ticket executor, dashboard and app view, manager triggers). Automatic buying and exits switched off.
- 2026-11-30: Phone notifications working (ntfy): an alert when orders are placed and when a daily run fails; confirmed on the owner's phone.
- 2026-11-30: Phone app: real Refresh and Full dashboard buttons moved to the top, with a status line showing price age and the result of each refresh.
- 2026-11-29: Phone web app with 15-minute price refresh; "60-day result" scorecard (finished positions vs the same dollars in the S&P 500) on the dashboard and the app.
- 2026-11-27: First paper orders placed (six $500 positions).
- 2026-11-26: Core pipeline, tests, dashboard, theme logic, shadow account, dollar-matched S&P benchmark.
