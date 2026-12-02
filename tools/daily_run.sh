#!/usr/bin/env bash
# Corrida diaria (cron 10:00): scrape sin modelo -> ranking con Codex -> primera
# tanda del resumen por Telegram. El ranking queda en $RANK_DIR para las tandas
# de 11, 12 y 13 (tools/daily_slot.sh).
# Log en /var/log/job-search/AAAA-MM-DD.log. Si falla el ranking, igual avisa por Telegram.
set -uo pipefail

cd "$(dirname "$0")/.."
export PATH="/usr/local/bin:/root/.bun/bin:$PATH"
LOG_DIR=/var/log/job-search
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/$(date +%F).log"
RANK_DIR=/var/lib/job-search
mkdir -p "$RANK_DIR"
RANK_OUT="$RANK_DIR/rank-$(date +%F).json"
find "$RANK_DIR" -name 'rank-*.json' -mtime +14 -delete

{
  echo "=== $(date '+%F %T') scrape"
  python3 tools/daily_scrape.py || echo "scrape fallo (exit $?)"

  echo "=== $(date '+%F %T') rank"
  if python3 tools/daily_rank.py --limit 15 > "$RANK_OUT.tmp"; then
    mv "$RANK_OUT.tmp" "$RANK_OUT"
    cat "$RANK_OUT"
    echo "=== $(date '+%F %T') digest tanda 1"
    python3 tools/daily_digest.py --slot 1 --report "$RANK_OUT"
    echo "=== $(date '+%F %T') empresas que sigo -> Hub"
    python3 tools/push_followed.py || echo "push_followed fallo (exit $?)"
    echo "=== $(date '+%F %T') avisos -> Hub"
    python3 tools/push_recommendations.py || echo "push_recommendations fallo (exit $?)"
  else
    echo "rank fallo (exit $?)"
    rm -f "$RANK_OUT.tmp"
    echo '{"error": "ranking"}' | python3 tools/daily_digest.py --slot 1 || true
  fi
  echo "=== $(date '+%F %T') fin"
} >> "$LOG" 2>&1
