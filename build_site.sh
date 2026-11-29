#!/usr/bin/env bash
# Assembles the published site: dashboard at /, phone app at /app/. Used by the daily and refresh workflows
# (GitHub Pages holds one deployment, so each deployment must contain both).
set -euo pipefail
cd "$(dirname "$0")"
rm -rf site && mkdir -p site/app
cp reports/report.html site/index.html
cp app/* site/app/
if [ -f reports/app_data.json ]; then cp reports/app_data.json site/app/data.json; else echo '{"positions":[],"summary":null}' > site/app/data.json; fi
echo "site built: $(ls site site/app | tr '\n' ' ')"
