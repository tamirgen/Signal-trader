# Security

Status: **paper trading only.** Nothing in this repository can place a real-money order, and that stays true until the
owner explicitly decides otherwise. This document lists what protects us now, what the owner must do by hand,
and the checklist that must be completed *before* any real money is involved.
Last updated 2026-11-29.

## 1. Stop everything (emergency, about 30 seconds)

1. GitHub repo, Settings, Secrets and variables, Actions, **Variables**: delete `LIVE_PAPER` (or set it to anything but `true`). Runs then place no orders.
2. Actions tab, choose **daily** / **refresh**, menu (three dots), **Disable workflow**.
3. Alpaca (paper view): cancel open orders, or "Close all positions".
4. If a key might have leaked: regenerate the Alpaca key and update the GitHub secret; delete the leaked key at its provider.
5. The two interim scheduled starts (9:35 ET, 3:07 PM ET) can be paused in the Claude app under Scheduled tasks, or ask Claude to disable them. If you set up the external scheduler, pause its jobs there too.

## 2. What protects the system now (built, tested)

| Control | Where | Tested by |
|---|---|---|
| **Paper only.** Refuses to start unless the broker URL is exactly Alpaca's paper address; checks the account is a paper account (`PA...`) before any order. | `common.py` | `tests/test_safety.py` |
| **Hard order limits in code** (not in editable settings): max $1,000 per order, $4,000 new buys per run, $12,000 total open; never a benchmark fund; symbol must look like a ticker. | `safety.py`, used by `trade.place()` | `tests/test_safety_limits.py` |
| **Sizing rules**: $500 per ticker, $1,000 only with 2+ sources inside 7 days; theme book capped at $3,000 and 2 positions per theme. | `trade.py`, `rules.yaml` | `tests/test_sizing.py`, `tests/test_themes.py` |
| **Idempotent orders**: fixed `client_order_id`, checked at the broker just before sending, so a repeat run cannot buy twice. | `trade.py`, `common.py` | `tests/test_sizing.py` |
| **Secrets only in GitHub Actions secrets**, never in files; `.env` is git-ignored; secret scan across all history is clean; a test fails if a key-like string is committed. | repo | `tests/test_security_policy.py` |
| **Third-party GitHub Actions pinned to exact commits**; dependencies pinned to exact versions; weekly update/vulnerability pull requests (Dependabot). | `.github/` | `tests/test_security_policy.py` |
| **Least privilege**: workflows are read-only by default; only the jobs that must commit have write access; no workflow runs on pull requests or forks. | `.github/workflows/` | `tests/test_security_policy.py` |
| **No script injection**: workflow inputs go through environment variables, never pasted into shell commands. | `cancel_order.yml` | `tests/test_security_policy.py` |
| **AI output is constrained**: strict schema; theme picks only from `universe.yaml`; ticker format and broker tradability checked; spend and size caps above. | `extract.py`, `themes.py`, `trade.py` | `tests/test_themes.py` |
| **Audit trail**: every run appends what it did and why to `activity/`; manual actions (like a cancellation) are recorded too; full git history. | `activity.py`, `cancel_orders.py` | `tests/test_activity.py` |
| **Read-only phone app and dashboard**: they only read a published JSON file; no keys reach a browser. | `app/`, `app_data.py` | `tests/test_app_data.py` |

### The contest's trading path (added 2026-11-30)

Claude now trades the paper account at its own judgment, long and short, with leverage. Controls: every order comes from a **reviewed ticket** committed to the repository (so anyone who can push to the repo can place paper trades: keep the GitHub account protected with two-factor login); every ticket passes `risk.py` (code ceilings the rules file cannot loosen); the paper-only guards are unchanged; a halt stops new risk after a 5% daily or 15% peak loss; all of it is covered by tests. The ticket executor is the only discretionary path. **None of this is approved for real money**: the live checklist below still applies in full, and leverage and shorting would need their own review.

## 3. What the owner must do (accounts and authentication)

These are settings on websites; Claude cannot do them for you. Do them in this order.

1. **GitHub**: turn on two-factor authentication, preferably a passkey or authenticator app (profile menu, Settings, Password and authentication). Everything here runs from this account. Then, in the repo, Settings, Code security: turn on **Dependabot alerts**, **secret scanning** and **push protection**.
2. **Alpaca**: enable two-factor login. Keep paper and live keys strictly separate; never reuse a key. Regenerate the paper key if it was ever shown on a screen others can see.
3. **Anthropic Console**: two-factor on the account; keep the monthly spend limit you set; the key lives only in GitHub.
4. **Deepgram**: two-factor if offered; set a usage alert.
5. **Email account** that can reset all of the above: two-factor and a strong unique password. It is the weakest link for every other account.
6. Never paste a key into a chat, issue, email or file. If one is exposed, regenerate it immediately.

## 4. Known gaps today (accepted for a paper test)

- **The dashboard and phone app are public.** Anyone with the link can see (paper) positions and our reasons for each trade. There is no login. Acceptable for paper money; **not acceptable for real money**.
- **Automatic commits go straight to `main`** (signals, state, activity), so `main` cannot yet require reviews. Fix: write bot commits to a separate data branch.
- **Who can start the workflows:** the Claude working session (it can run any workflow, including placing paper orders) and, once set up, an external scheduler holding a token limited to this repo's Actions. Fine for paper. For real money, only the scheduler's narrow token (or GitHub's own scheduler) should be able to start a live run, and live runs must still need the owner's approval.
- **LLM prompt injection**: transcripts are untrusted text that influences trades. The limits above cap the damage; stock-call tickers are not restricted to an approved list.
- Quotes and speaker names from the AI are not verified against the transcript yet (TODO #7).
- Alerts: a failed run and every placed order now send a phone message, but nothing alerts if a run is **skipped entirely** (no run at all). Notifications use a public service with a secret topic name: anyone who learns the name could read or fake alerts. Acceptable for paper money; for real money use an authenticated channel.

## 5. Before any real-money trading: required checklist

Not built, deliberately. Do not start until every box can be ticked.

**Decision and process**
- [ ] The owner has written go/no-go criteria (UNSURES #12) and the paper results meet them.
- [ ] Account eligibility, tax and account-type questions answered by Alpaca and a tax professional (UNSURES #11).
- [ ] An independent security and code review of the live path (not by the author), with findings fixed.
- [ ] Start with an amount whose total loss would be acceptable, and increase only after weeks of clean operation.

**Authentication and access**
- [ ] Two-factor on every account in section 3; hardware key or passkey on GitHub and the broker.
- [ ] Dashboard and app behind a login (private repository with a paid plan, or an access-control service in front). No public positions.
- [ ] Live broker keys stored **only** in a GitHub Environment named `live` that requires the owner's explicit approval for every run, separate from the paper keys; keys with no withdrawal or transfer ability.
- [ ] Branch protection on `main` (pull request and review required; bot commits moved to another branch); signed commits.
- [ ] Scheduled triggers use a dedicated credential limited to starting one workflow, or GitHub's own scheduler on a paid runner.

**Pre-trade and run-time controls**
- [ ] Live limits written in code and sized for the real amount (per order, per day, total, and a maximum daily loss that halts buying).
- [ ] One-click kill switch that also cancels open orders; tested.
- [ ] Daily reconciliation of our records against the broker's positions and cash; a mismatch stops trading and alerts the owner.
- [ ] Alerts to the owner's phone for every order, every failure and every skipped run.
- [ ] Orders placed with price protection (limit orders with a maximum slippage), not blind market orders.
- [ ] Human confirmation required above a small threshold, at least for the first weeks.

**Safeguards that must remain**
- [ ] The paper guards stay in place for the paper path, and the live path is a separate, explicitly named code path that can only run in the approved `live` environment. It is never enabled by editing a rules file or a variable alone.
- [ ] Every AI-influenced input is validated against an approved list of tradable symbols.
- [ ] Incident procedure rehearsed (section 1), including revoking keys.
