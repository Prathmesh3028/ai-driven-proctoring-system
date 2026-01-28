#!/usr/bin/env sh
set -e

cd /app

PORT="${PORT:-8501}"

exec python -m streamlit run app.py \
  --server.address=0.0.0.0 \
  --server.port="${PORT}" \
  --server.headless=true \
  --browser.gatherUsageStats=false

