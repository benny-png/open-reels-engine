#!/usr/bin/env bash
set -uo pipefail

WORK_DIR="${WORK_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
QUEUE_FILE="$WORK_DIR/queue/scripts_pack_20.json"
MIN_PENDING="${MIN_PENDING:-6}"
REFILL_COUNT="${REFILL_COUNT:-5}"
DOCKER_IMAGE="${DOCKER_IMAGE:-speedy-reels-worker:latest}"
AGY_BIN="${AGY_BIN:-$HOME/.local/bin/agy}"
LOCK_FILE="${LOCK_FILE:-/tmp/reels_agy_refill.lock}"
LOG_FILE="$WORK_DIR/logs/agy_refill.log"

mkdir -p "$WORK_DIR/logs"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] agy refill already running, skipping" >> "$LOG_FILE"
  exit 0
fi

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" >> "$LOG_FILE"; }

PENDING=$(python3 - "$QUEUE_FILE" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
if not p.exists():
    print(0)
else:
    data = json.loads(p.read_text())
    print(sum(1 for x in data if x.get("status", "pending") == "pending"))
PY
)
log "Queue check: pending=$PENDING (min=$MIN_PENDING)"
if [ "${PENDING:-0}" -ge "$MIN_PENDING" ]; then
  exit 0
fi

if [ ! -x "$AGY_BIN" ]; then
  AGY_BIN="$(command -v agy || true)"
fi
if [ -z "$AGY_BIN" ] || [ ! -x "$AGY_BIN" ]; then
  log "SKIP: agy CLI not installed yet."
  exit 0
fi

if ! "$AGY_BIN" login --status >/dev/null 2>&1; then
  log "SKIP: agy not signed in yet. Run $WORK_DIR/connect_phone.sh once."
  exit 0
fi

# Quota check: pause cleanly when 5h or weekly limit hits 0% and retry automatically next cron tick
USAGE_OUT="$("$AGY_BIN" usage 2>&1 || true)"
if echo "$USAGE_OUT" | grep -E "Gemini Models.*(Five Hour Limit|Weekly Limit).*[[:space:]]0%" >/dev/null; then
  log "PAUSED: Gemini quota at 0%. Will retry automatically after reset. Usage: $(echo "$USAGE_OUT" | tr '\n' ' ' | head -c 260)"
  exit 0
fi

log "Refreshing trend scout..."
docker run --rm --network host \
  -v "$WORK_DIR:/work" \
  "$DOCKER_IMAGE" \
  python3 /work/scout_trends.py --limit 8 --shorts \
  >> "$LOG_FILE" 2>&1 || true

BACKUP="$(mktemp)"
cp "$QUEUE_FILE" "$BACKUP"

PROMPT="Read memory/trends.tsv and queue/scripts_pack_20.json in the current directory. Append exactly $REFILL_COUNT brand-new trending script entries (status='pending', unique IDs prefixed with 'trend_auto_$(date -u +%Y%m%d)_', title <= 90 chars) inspired by the hottest topics across sci-fi/Marvel/DC/Rick & Morty, streamers like IShowSpeed, AI brainrot/monkeys, or breaking tech/AI. Mix vox_editorial, chat_drama, and versus_debate formats so they render with zero missing clip downloads, matching the exact JSON schema of existing entries of those formats. Do NOT modify or delete existing entries. Verify queue/scripts_pack_20.json parses as valid JSON before finishing."

log "Calling agy to append $REFILL_COUNT fresh scripts..."
cd "$WORK_DIR" || exit 1
if "$AGY_BIN" -p "$PROMPT" --dangerously-skip-permissions --print-timeout 600s >> "$LOG_FILE" 2>&1; then
  if python3 -c "import json; d=json.load(open('$QUEUE_FILE')); assert isinstance(d, list) and len(d) > 0; ids=[x['id'] for x in d]; assert len(ids)==len(set(ids))" 2>>"$LOG_FILE"; then
    NEW_PENDING=$(python3 -c "import json; print(sum(1 for x in json.load(open('$QUEUE_FILE')) if x.get('status','pending')=='pending'))")
    log "REFILL OK: pending $PENDING -> $NEW_PENDING"
    rm -f "$BACKUP"
    docker run --rm --network host \
      --env-file "$WORK_DIR/.env" \
      -v "$WORK_DIR:/work" \
      "$DOCKER_IMAGE" \
      python3 /work/notify_email.py \
        --level info \
        --subject "[Reels Factory] Antigravity Refilled Queue ($NEW_PENDING Pending)" \
        --body "Auto-refill completed at $(date -u +%Y-%m-%dT%H:%M:%SZ). Pending scripts: $PENDING -> $NEW_PENDING." \
        >> "$LOG_FILE" 2>&1 || true
    exit 0
  else
    log "ERROR: queue JSON validation failed after agy run; restoring backup"
    mv "$BACKUP" "$QUEUE_FILE"
    exit 1
  fi
else
  RC=$?
  log "ERROR: agy exited rc=$RC; restoring backup if needed"
  if ! python3 -c "import json; json.load(open('$QUEUE_FILE'))" >/dev/null 2>&1; then
    mv "$BACKUP" "$QUEUE_FILE"
  else
    rm -f "$BACKUP"
  fi
  exit $RC
fi
