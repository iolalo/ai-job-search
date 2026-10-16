#!/usr/bin/env bash
# Corrida diaria (cron): scrape sin modelo -> ranking con Codex -> resumen por Telegram.
# Log en /var/log/job-search/AAAA-MM-DD.log. Si falla el ranking, igual avisa por Telegram.
set -uo pipefail

cd "$(dirname "$0")/.."
export PATH="/usr/local/bin:/root/.bun/bin:$PATH"
LOG_DIR=/var/log/job-search
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/$(date +%F).log"
RANK_OUT=$(mktemp)
trap 'rm -f "$RANK_OUT"' EXIT

{
  echo "=== $(date '+%F %T') scrape"
  python3 tools/daily_scrape.py || echo "scrape fallo (exit $?)"

  echo "=== $(date '+%F %T') rank"
  if python3 tools/daily_rank.py --limit 15 > "$RANK_OUT"; then
    cat "$RANK_OUT"
    echo "=== $(date '+%F %T') digest"
    python3 tools/daily_digest.py --top 10 < "$RANK_OUT"
    echo "=== $(date '+%F %T') empresas que sigo -> Hub"
    python3 tools/push_followed.py || echo "push_followed fallo (exit $?)"
  else
    echo "rank fallo (exit $?)"
    echo '{"error": "ranking"}' | python3 tools/daily_digest.py || true
  fi
  echo "=== $(date '+%F %T') fin"
} >> "$LOG" 2>&1
