#!/usr/bin/env bash
set -uo pipefail

WORK_DIR="${WORK_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
QUEUE_FILE="$WORK_DIR/memory/mcp_jobs_queue.json"
RESULTS_DIR="$WORK_DIR/memory/job_results"
LOG_FILE="$WORK_DIR/logs/mcp_jobs.log"
DOCKER_IMAGE="${DOCKER_IMAGE:-open-reels-worker:latest}"
AGY_BIN="${AGY_BIN:-$HOME/.local/bin/agy}"
LOCK_FILE="${LOCK_FILE:-/tmp/reels_mcp_jobs.lock}"

mkdir -p "$WORK_DIR/logs" "$RESULTS_DIR"
[ -f "$QUEUE_FILE" ] || exit 0

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  exit 0
fi

JOB_JSON="$(python3 - "$QUEUE_FILE" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
jobs = json.loads(p.read_text()) if p.exists() else []
for j in jobs:
    if j.get("status") == "queued":
        print(json.dumps(j))
        break
PY
)"
[ -n "$JOB_JSON" ] || exit 0

JOB_ID="$(echo "$JOB_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["job_id"])')"
ACTION="$(echo "$JOB_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["action"])')"
PROMPT="$(echo "$JOB_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("prompt",""))')"

update_job() {
  local st="$1"
  local msg_file="$2"
  python3 - "$QUEUE_FILE" "$RESULTS_DIR/$JOB_ID.json" "$JOB_ID" "$st" "$msg_file" <<'PY'
import json, sys
from datetime import datetime, timezone
from pathlib import Path

qp, rp, jid, st, mf = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], Path(sys.argv[5])
out = mf.read_text(encoding="utf-8", errors="replace")[-3500:] if mf.exists() else ""
now = datetime.now(timezone.utc).isoformat()
jobs = json.loads(qp.read_text()) if qp.exists() else []
rec = {"job_id": jid, "status": st, "updated_at": now, "output": out}
for j in jobs:
    if j.get("job_id") == jid:
        j["status"] = st
        j["updated_at"] = now
        rec = {**j, "output": out}
        break
tmp = qp.with_suffix(".json.tmp")
tmp.write_text(json.dumps(jobs, indent=2) + "\n")
tmp.replace(qp)
rtmp = rp.with_suffix(".json.tmp")
rtmp.write_text(json.dumps(rec, indent=2) + "\n")
rtmp.replace(rp)
PY
}

OUT_TMP="$(mktemp)"
trap 'rm -f "$OUT_TMP"' EXIT
echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] START $JOB_ID action=$ACTION" >> "$LOG_FILE"
update_job "running" "$OUT_TMP"

RC=0
case "$ACTION" in
  render_now)
    "$WORK_DIR/run_factory.sh" > "$OUT_TMP" 2>&1 || RC=$?
    tail -n 30 "$WORK_DIR/logs/factory.log" >> "$OUT_TMP" 2>&1 || true
    ;;
  scout_now)
    docker run --rm --network host \
      -v "$WORK_DIR:/work" \
      "$DOCKER_IMAGE" \
      python3 /work/scout_trends.py --limit 8 --shorts > "$OUT_TMP" 2>&1 || RC=$?
    ;;
  agy_prompt)
    if [ ! -x "$AGY_BIN" ] || ! "$AGY_BIN" login --status >/dev/null 2>&1; then
      echo "agy not signed in on server yet — run: ssh user@host ~/open-reels-engine/connect_phone.sh" > "$OUT_TMP"
      RC=2
    else
      cd "$WORK_DIR" && "$AGY_BIN" -p "$PROMPT" --dangerously-skip-permissions --print-timeout 600s > "$OUT_TMP" 2>&1 || RC=$?
    fi
    ;;
  *)
    echo "Unknown action: $ACTION" > "$OUT_TMP"
    RC=1
    ;;
esac

if [ "$RC" -eq 0 ]; then
  update_job "done" "$OUT_TMP"
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] DONE $JOB_ID" >> "$LOG_FILE"
else
  update_job "error" "$OUT_TMP"
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] ERROR $JOB_ID rc=$RC" >> "$LOG_FILE"
fi
cat "$OUT_TMP" >> "$LOG_FILE"
