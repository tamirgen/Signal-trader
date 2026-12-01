#!/usr/bin/env bash
# Daily pipeline. Every day: fetch new episodes -> signals.json, and record the contest snapshot.
# On US trading days also: execute the reviewed trade tickets (the actively managed portfolio), then record the
# signals as shadow ideas. Then the activity report and the dashboard.
# Pass --paper to place orders; without it, tickets are validated and shown but nothing is sent.
set -euo pipefail
cd "$(dirname "$0")"
rm -f reports/planned_orders.csv reports/exits.csv reports/fetch_log.json reports/tickets_executed.json

python fetch.py
python themes.py || echo "theme step failed; continuing"
python ingest.py

rc=0
python common.py --is-trading-day || rc=$?
if [ "$rc" -eq 0 ]; then
  export MARKET_STATUS=open
  python contest.py snapshot || echo "contest snapshot failed; continuing"      # Day 0 is recorded before any ticket trades
  python execute_tickets.py "$@"
  python trade.py "$@"
  python exits.py "$@"
  python contest.py snapshot || echo "contest snapshot failed; continuing"
elif [ "$rc" -eq 3 ]; then
  export MARKET_STATUS=closed
  echo "Market closed today; no trading."
else
  echo "Trading-day check failed (exit $rc); see the error above." >&2
  exit "$rc"
fi

python activity.py
python heartbeat.py || echo "heartbeat failed; continuing"
python monitor.py
