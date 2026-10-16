#!/usr/bin/env bash
# Tandas 2 a 4 del resumen diario (cron 11:00, 12:00 y 13:00): mandan su parte
# del ranking que guardo daily_run.sh a las 10:00. Uso: daily_slot.sh <2|3|4>
set -uo pipefail

cd "$(dirname "$0")/.."
LOG="/var/log/job-search/$(date +%F).log"
REPORT="/var/lib/job-search/rank-$(date +%F).json"
# Si la corrida de las 10:00 sigue (lunes y jueves lee tambien las paginas de
# las empresas que sigo), espera hasta 50 minutos a que guarde el ranking.
for _ in $(seq 50); do
  if [ -f "$REPORT" ] || ! pgrep -f "tools/daily_run.sh" >/dev/null; then break; fi
  sleep 60
done
{
  echo "=== $(date '+%F %T') digest tanda $1"
  python3 tools/daily_digest.py --slot "$1" --report "$REPORT"
} >> "$LOG" 2>&1
