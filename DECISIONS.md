# Decision log

Proposals that were evaluated critically, what was objected to, and what the owner decided. Add a line for every
non-trivial request (see `.claude/skills/critical-thinking/SKILL.md`). If the owner overrules an objection, record it here.

| Date | Proposal | Objections raised | Decision |
|---|---|---|---|
| 2026-11-29 | Extend the tool with a broad list of data sources from a PDF "Data-Source Integration Brief" (SEC, macro, short interest, options, 13F, news, alternative data; 7-factor weighting; walk-forward backtests) | (1) It describes a multi-factor quant model, not our narrative-signal test; (2) adding live sources mid-test contaminates the 60-day result; (3) our holdings are mostly mega-caps and ETFs, where insider, short-interest and 13F signals are weak or not applicable; (4) licensed/paid data conflicts with the public dashboard; (5) the factor weights have no basis and ~10 positions cannot test them; (6) the real bottlenecks are late starts, unverified extractions and tiny sample size, which this does not address | **Pending the owner's reply.** Recommended: adopt only (a) timestamps and transcript hashes, (b) random-pick and momentum baselines in the shadow account, (c) SEC EDGAR as a shadow-only fact-check/corroboration source, (d) FRED later. Decline the rest for now. |
