# Open questions: things we are not sure about

Each item says why it matters and how we could find out. Move an item to "Resolved" with the answer once known.
Last updated 2026-11-29.

| # | Question | Why it matters | How to find out |
|---|---|---|---|
| 1 | **Why does GitHub's scheduler start our runs 7 to 9 hours late?** | Orders go in after the close and fill the next morning. | We can't see inside GitHub. GitHub documents scheduled runs as best-effort and delayed under load; our cron lines and workflow are correct. We now start runs ourselves at exact times (interim, see TODO 1b); Monday shows whether the fallback cron still runs late (and `refresh.yml`'s 15-minute cron, never observed yet). |
| 3 | Can Alpaca fill our kind of order outside regular hours (pre-market, after-hours, overnight)? Are dollar-amount (fractional) orders allowed there, or only whole-share limit orders? | It would allow same-day fills of episodes published after the close. | Read Alpaca's current docs and test with one tiny paper order. Likely cost: wider spreads, thin trading, more complexity. |
| 4 | Is "two different shows" really two independent sources? | Two shows can repeat the same news; double-down would then reward one story. | Review the double-downs that actually happen; consider counting by underlying event or by speaker. |
| 5 | Does the "strength" rating mean anything? | We filter and size on it. So far high-strength ideas did worse than low. | Shadow account, weekly; needs many more ideas. |
| 6 | Is 60 trading days the right holding period, and is a one-month test long enough to learn anything? | Almost nothing will be sold within the month; results are unrealized. | Real answer arrives ~2027-02-25. We could add a second, shorter-horizon shadow account to learn faster. |
| 7 | What exactly is wrong with the Table Four 2026-11-20 episodes? | Their signals are being ignored. | Owner to say; then we correct or lift the exclusion. |
| 8 | How much does using IEX prices (one exchange) instead of the full market distort the benchmark twin and shadow results? | The S&P comparison is the main scorecard. | Compare a few fills with the consolidated price; consider a paid SIP feed. |
| 9 | What happens to a held position through a stock split, dividend, halt or delisting during the 60 days? | Sells use the broker's position size, but we've never exercised this. | Tests with fake corporate actions; watch the first real ones. |
| 10 | Are Claude's extractions reproducible and accurate (speaker names, "named ticker", quotes)? | Every trade rests on them. | Quote check (TODO #7); re-run the same transcript twice and compare; spot-check against the audio. |
| 11 | **Real-money questions:** is a live Alpaca account available for the owner's residency; which tax forms and rules apply (e.g. non-US-person forms, dividend withholding, wash sales, short-term gains); are there account-size rules (e.g. the US pattern-day-trader rule for margin accounts under $25,000)? | Decides whether, and how, real trading is even possible. | Ask Alpaca and a tax professional. Nothing in the code assumes any answer. |
| 12 | **What result would make us willing to use real money?** The owner's success measure is set: profit after each position's 60 trading days vs the same dollars in the S&P 500. Still open: *how much* better, over *how many* positions, and what loss is tolerable. | A written bar stops any outcome being rationalized. A handful of positions is a very small sample. | Owner to set the numbers before the first results arrive (~2027-02-25); we will say plainly how much a small sample can prove. |
| 13 | Should the public dashboard and app stay public during the paper test? | Positions are visible to anyone with the link (paper money only). | Owner decision; mandatory change before real money (see SECURITY.md). |
| 14 | If a transcript makes Claude refuse, or Claude is overloaded, does the daily run degrade gracefully? | A bad day should not block trading or reports. | Error paths are coded and unit-tested, but not seen live. |
| 15 | Is it legitimate to publish transcript-derived summaries and short quotes of podcasts in a public repo and dashboard? | Terms of use and copyright of the shows and the transcription service; any licensed data would be worse. | Check each show's and provider's terms; if in doubt keep transcripts and quotes private and publish only our own analysis and numbers. |
| 16 | Does paper trading flatter aggressive tactics (shorting, leverage)? | Paper fills have no slippage, borrow fees, margin interest or short squeezes, so an aggressive result is overstated. | Treat any aggressive outperformance as an upper bound; compare risk (drawdown, volatility), not only return. |

## Resolved

- **#2 Can separate, unattended Claude-scheduled sessions start our workflow? No.** Tested twice on 2026-11-29: a fresh session has no GitHub access to this repo (HTTP 403) and the tool that attaches it is not available there. Replaced by messages into the working session (interim) and, durably, an external scheduler (SETUP.md section 5).
