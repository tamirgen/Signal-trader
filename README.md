# signal-trader

Watches finance podcasts, YouTube channels and Fed press conferences for new episodes. Claude extracts the investing views from each transcript into `signals.json`, the qualifying ones become **Alpaca paper** trades, and each trade is compared with a hypothetical SPY purchase. Every day, a dashboard and a "what and why" activity report are published.

## The contest (from 2026-12-01)

**Question:** is using signals plus information from the net a financial tool worth investing with, compared with a laid-back S&P 500 investment?

- **For 60 calendar days** (Day 0 = 2026-12-01, measured at the close of Fri 2027-01-29), the paper account is managed **aggressively by Claude**: signals plus information from the net, long and short, up to 2x leverage, entering and exiting at its own judgment. The old automatic rules-based buying and the automatic 60-day exits are **off**; signals still arrive as ideas and the shadow account keeps measuring them ("signals alone").
- **Compared with** the same starting money (account equity at Day 0) left in the S&P 500, and with a second line, the **S&P scaled to how invested the portfolio was on average**. Borrowing to buy the market would beat the plain S&P in a rising market with no skill at all; the second line shows whether stock selection added anything. Max drawdown and volatility are reported next to return.
- **Every trade is a reviewed ticket** (`tickets/`), committed with a written reason before it runs, then executed by `execute_tickets.py` after the risk checks in `risk.py`: total exposure at most 2x equity, one position at most 20%, short exposure at most 50%, no new risk after a 5% loss in a day or 15% from the peak (reductions always allowed), US stocks and ordinary ETFs only, price at least $5, no leveraged/inverse funds, no S&P funds. The limits are code ceilings that `rules.yaml` can only tighten.
- **How it runs:** at 9:35 ET and 3:07 PM ET on weekdays the working session acts as portfolio manager: it takes a fresh snapshot, reads signals and news, decides (doing nothing is allowed), commits tickets, and starts the daily run, which executes them. You get a phone alert for every trade.
- **Where to watch:** the dashboard's "The contest" section and the phone app's top card (standing, chart, exposure, positions with the reason behind each).
- **Caveat:** one 60-day window on a paper account proves little, and paper trading has no slippage, borrow fees or margin interest, so aggressive results are flattered. It is evidence, not proof.

## How to follow what's happening

| I want to see… | Go to |
|---|---|
| **My actual investments** (positions, orders, balance; paper money) | https://app.alpaca.markets → switch to **Paper** (top left) → **Positions**, **Orders**, **Portfolio** |
| **Performance vs SPY, leaderboard, recent signals** | Dashboard: https://tamirgen.github.io/Signal-trader/ |
| **What happened today and why** | `activity/` folder: one file per day, https://github.com/tamirgen/Signal-trader/tree/main/activity |
| **Did the daily job run, did anything fail** | https://github.com/tamirgen/Signal-trader/actions |
| **Every signal extracted so far** | `signals.json` |

Nothing here is done by hand. Each morning GitHub runs the code in this repo (no person or AI chat is involved), and the code places the orders in your Alpaca paper account.

## Phone app

**https://tamirgen.github.io/Signal-trader/app/** is a simple brokerage-style page for your phone: a summary on top (total return, invested, value now, today's change, vs the S&P 500) and one row per position with its value and profit in dollars and percent. Tap a row for shares, average cost, last price, dates and the reason we bought. Sort by size, profit or today's move.

- **Install it:** iPhone: open the link in Safari, tap Share, then **Add to Home Screen**. Android: open it in Chrome, tap the menu (three dots), then **Install app** / **Add to Home screen**. It then opens full-screen like an app.
- **Freshness:** `.github/workflows/refresh.yml` publishes new prices about every 15 minutes while the market is open (best-effort; GitHub's scheduler can be late, see Schedule). The **Refresh button only re-reads the latest published snapshot**; it cannot fetch live prices itself, and it confirms every tap: the button spins, then turns green ("✓ Refreshed" with newer prices, "✓ Up to date" when there is nothing newer) or red if the server can't be reached. The status line shows when the prices are from and when it last checked. It is not a live tick-by-tick feed.
- **Euros:** amounts are shown in euros by default, converted at the European Central Bank's daily rate (shown in the app with its date). A button at the bottom switches to US dollars. This is display only: the account, orders, the $500 / $1,000 limits and the whole test stay in US dollars, and percentages are unaffected. Converting at today's rate means profit in euros ignores how the exchange rate moved since each purchase.
- **Read-only and paper only:** it shows the paper account and cannot place orders. Your Alpaca keys never reach the phone: the page only reads a JSON file that the workflow publishes.
- **Public link:** like the dashboard, anyone with the address can see these (paper) positions. Make the repo private if you don't want that (GitHub Pages on private repos needs a paid plan).

## Daily pipeline (`run_daily.sh`, run by GitHub Actions every morning)

1. `fetch.py`: checks each source in `sources.yaml` and the `inbox/` folder for new episodes, gets the transcript, has Claude extract the signals, and appends them to `signals.json`.
2. `ingest.py`: loads `signals.json` into SQLite and applies the rules.
3. On US trading days, `trade.py` places entries and `exits.py` closes positions whose horizon has ended.
4. `activity.py`: writes the daily report (`activity/YYYY-MM-DD.md`, plus the run's summary page on GitHub).
5. `monitor.py`: builds the dashboard (`reports/report.html`), which is published to GitHub Pages.

The job commits new signals, feed state and the activity log back to the repo, so `signals.json` and `activity/` are the full history.

## Position sizing and double-down (`sizing:` in `rules.yaml`)

- **At most $500 in any single stock or ETF.**
- **Exception: with 2 or more independent sources backing the same ticker (3 is better), we double down to $1,000**, which is the ceiling. A source is a distinct show or event (repeat episodes of one show count once), all within 7 days of each other. When a second source backs a ticker we already hold, the system buys only the difference.
- Every order's size, the sources behind it, and what was already held are written into the daily report.

## Paper account only

This project only ever trades Alpaca's **paper account** (simulated money). It cannot trade a real account:
- The code refuses to start unless `ALPACA_BASE_URL` is exactly `https://paper-api.alpaca.markets`, and the workflow hard-codes that URL.
- Before any order it checks that the account number starts with `PA` (Alpaca's paper accounts) and aborts otherwise.
- Real-account keys are rejected by Alpaca's paper server anyway. Tests in `tests/test_safety.py` cover both checks.

## Test plan (superseded by the contest above)

*This is the earlier rules-based test, kept for the record.*

The system runs unattended for about one month (from 2026-11-27) as a test of the tool: how its stock calls, theme ideas and double-down rule perform against the S&P 500.

- **The result that matters (set by the owner, 2026-11-29):** what each position has made **after its 60 trading days**, in dollars and percent, compared with the same dollars simply invested in the S&P 500 on the same day. The dashboard's "Finished positions" section and the phone app's "60-day result" card show exactly that. The first six positions (bought 2026-11-27) finish about 2027-02-25; later buys finish later, so the result arrives in batches.
- **Every position is held 60 trading days**, whatever horizon the speaker gave (`horizons:` in `rules.yaml`), so the whole portfolio is one clean test. Most positions will still be open after a month, so month-end results are unrealized, measured from each entry.
- **Benchmark: the same dollars in the S&P 500.** For every entry, the same dollars are hypothetically put into SPY at the same fill time and sold when we sell. Six $500 buys on one day are compared with $3,000 of SPY bought that day. The dashboard shows both in dollars, the difference, and a line chart of cumulative profit and loss.

## Theme logic: from world events to stocks

Besides trading stocks a speaker names, the system turns world events (war, oil, rates, AI build-out, supply chains) into stock ideas.

1. `themes.py` has Claude read each episode's summary, themes and views. For every market-relevant event it picks the matching theme from `universe.yaml` and the ETFs/stocks in it that should benefit, with a cause-and-effect chain and what would prove it wrong. Claude can only choose from the lists in `universe.yaml`; anything else is discarded.
2. `ingest.py` turns the tailwind picks of medium or high strength into a separate **theme book**, measured apart from the stock-pick book. `trade.py` limits it: at most 2 positions per theme, at most $3,000 open in total, no ideas from episodes older than 7 days. Orders are placed automatically (`thematic.mode: paper`) and each is recorded in the daily report. Set `mode: shadow` to stop placing them.
3. **Shadow account** (`shadow.py`): every theme idea, of any strength and age and regardless of the limits, is tracked as a hypothetical $500 purchase (entry at the next open after the episode, exit at its horizon) against SPY. The dashboard shows its hit rate and alpha overall, by idea strength, and for ideas that were vs were not actually traded, so you can see whether the idea logic and the limits add value. Prices come from Alpaca's daily bars (free IEX feed).

## Sources (`sources.yaml`)

| Type | How new episodes are found | Transcript |
|---|---|---|
| `youtube` | the channel's video feed | YouTube captions |
| `podcast` | the show's RSS feed, found automatically in Apple Podcasts | the feed's own transcript, or Deepgram speech-to-text on the audio |
| `fomc` | federalreserve.gov press conference list | the Fed's transcript PDF |
| `inbox/` | any `.txt` / `.pdf` you upload there (earnings calls, filings, letters) | the file itself |

Only episodes from the last `lookback_days` are considered, at most `max_episodes_per_source` per source per day. Videos with short transcripts (clips) are skipped. Spotify has no public transcript API, so it can't be used as a source.

## Secrets and settings (step-by-step instructions: [SETUP.md](SETUP.md))

| Name | Kind | Needed for |
|---|---|---|
| `ALPACA_KEY`, `ALPACA_SECRET` | secret | trading and the dashboard (paper keys) |
| `ANTHROPIC_API_KEY` | secret | extracting signals from transcripts (Claude) |
| `DEEPGRAM_API_KEY` | secret, optional | podcasts whose feed has no transcript |
| `YOUTUBE_PROXY_URL` | secret, optional | if YouTube blocks GitHub's servers (`http://user:pass@host:port`) |
| `LIVE_PAPER` | variable | `true` = place paper orders; anything else = dry run |

**Dashboard:** enable once in Settings → Pages → Source: **GitHub Actions**. It is then published at `https://<owner>.github.io/<repo>/`. The repo is public, so the dashboard is too: it shows paper positions and P&L, never keys.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env    # add your Alpaca PAPER key and secret; .env is gitignored
```

Credentials are read only from environment variables or `.env`, and are never printed. The scripts refuse to run unless `ALPACA_BASE_URL` is `https://paper-api.alpaca.markets`. Before any order, they also check that the account is a paper account (account number starts with `PA`).

## Run

```bash
python fetch.py            # new episodes -> transcripts -> Claude -> signals.json (--dry-run: find only)
python ingest.py           # signals.json -> signal_trader.db (episodes, signals, orders, benchmarks)
python trade.py            # DRY RUN (default): planned orders + skipped signals, also in reports/*.csv
python trade.py --paper    # place the entry orders on Alpaca paper
python exits.py            # DRY RUN: positions past their horizon
python exits.py --paper    # sell them
python activity.py         # today's what-and-why report -> activity/YYYY-MM-DD.md
python monitor.py          # sync fills/positions -> reports/report.html, signals.csv, leaderboard.csv
./run_daily.sh [--paper]   # all of the above, only on US trading days
python -m unittest discover -s tests -v
```

## Rules (`rules.yaml`)

- **Eligible:** `ticker_stated` is set and is a real symbol, sentiment is `bullish`, confidence is `medium` or `high`. Every other mention is stored with status `skipped` and the reason (bearish, no stated ticker, low confidence and so on).
- **Excluded episodes:** podcasts starting with "Table Four" dated 2026-11-20. Their metadata needs fixing, so their mentions are logged as skipped. To lift this, remove the entry under `episode_exclusions`.
- **One position per ticker per episode:** when one episode mentions the same ticker more than once, only the mention with the highest confidence is traded.
- **Tickers:** normalized to Alpaca format (`brk-b`, `BRK/B` → `BRK.B`). A ticker is skipped if Alpaca says it isn't tradable or doesn't support dollar-amount orders.
- **Entry:** a $1,000 notional market order (DAY) for the next market open after the episode date. A signal processed after that open is entered at the next session, and the dry run shows how many days late it is.
- **Exit:** sold 60 trading days after the entry fill for every position (the three horizon buckets in `rules.yaml` are all set to 60 for the one-month test; the original values were 20 / 60 / 180).
- **Benchmark:** the same dollars as each entry, hypothetically put into SPY at the entry fill time and sold at the exit fill time. It is recorded in the `benchmarks` table and never ordered.
- **Idempotent:** entry orders use `client_order_id = episode_id-TICKER`, exits use `…-exit`. Every order is looked up on Alpaca before it is submitted.

## Report

`reports/report.html` is a single page:
- summary tiles
- a leaderboard of hit rate (share of signals with a positive return), average return, average alpha versus SPY, and P&L, by speaker, source and podcast
- a positions table

The same data is in `signals.csv` and `leaderboard.csv`.

## Schedule

How the daily run is started, in order of reliability:

1. **Precise starts (interim).** Two scheduled messages into the Claude working session (weekdays **9:35 ET**, just after the open so entries fill the same morning, and **3:07 PM ET**, a catch-up so an episode published during the day can still be traded before the 4 PM close) make it run `gh workflow run daily.yml`, which starts within seconds. This only works while that session exists. *Tried and failed:* separate unattended Claude sessions, which have no access to this repo.
2. **Durable precise start (recommended, needs the owner, about 15 minutes):** a free external scheduler calls GitHub's API at the same two times with a narrowly scoped token. Steps in [`SETUP.md`](SETUP.md).
3. **GitHub's own cron (fallback).** `daily.yml` has two cron entries (12:17 and 13:07 UTC). GitHub's scheduler is best-effort and has been observed starting runs **7 to 9 hours late**. Running more than once a day is safe: orders have fixed ids, state is saved, and each run's report is appended to the day's file.
4. `refresh.yml` refreshes prices on the dashboard and phone app about every 15 minutes during market hours (read-only).

An episode published after the close cannot be filled until the next open with market orders; same-day fills after the close would need extended-hours orders (see UNSURES.md #3).

Each run: runs the tests, runs `run_daily.sh`, saves new signals and the activity log to the repo, publishes the dashboard and app, and uploads `reports/` as a build artifact. The runner keeps no database: order state is rebuilt from Alpaca using the client_order_ids, and benchmark prices are re-derived from market data.

## Phone notifications

A push message (via the free ntfy service) arrives when orders are placed or a daily run fails; setup in [`SETUP.md`](SETUP.md) section 6. Without the `NTFY_TOPIC` secret nothing is sent.

## Working documents

- [`TODO.md`](TODO.md): what is next, what is blocked on the owner, what must happen before any real money.
- [`UNSURES.md`](UNSURES.md): open questions and how we could answer them.
- [`SECURITY.md`](SECURITY.md): emergency stop, current protections, what the owner must set up (two-factor login etc.), known gaps, and the checklist for real-money trading.
