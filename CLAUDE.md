# Project notes for Claude sessions

Signal Trader: a one-month-plus **paper-trading** experiment (Alpaca paper account only) that turns podcast and
world-event signals into trades and measures them against the same dollars in the S&P 500.

- **Read first:** `README.md`, `TODO.md`, `UNSURES.md`, `SECURITY.md`, `DECISIONS.md`.
- **Always apply the `critical-thinking` skill** (`.claude/skills/critical-thinking/SKILL.md`): evaluate the owner's requests and oppose them when warranted, with evidence, before acting.
- **Never** enable real-money trading or weaken a paper-only guard (`common.py`, `safety.py`) on your own.
- **Experiment freeze:** during the 60-day test, change live trading rules only for safety fixes and bugs; try new ideas in the shadow account.
- Run `python -m unittest discover -s tests` before pushing; keep the tests green (they include security-policy checks).
- Never put a key in the repo or in chat. Keep `TODO.md`, `UNSURES.md` and `DECISIONS.md` current.
- The owner is not a programmer: lead with the verdict, plain words, short.
