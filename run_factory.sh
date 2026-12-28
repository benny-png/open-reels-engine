#!/usr/bin/env bash
set -uo pipefail

WORK_DIR="${WORK_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
DOCKER_IMAGE="${DOCKER_IMAGE:-speedy-reels-worker:latest}"
LOCK_FILE="${LOCK_FILE:-/tmp/reels_factory.lock}"

mkdir -p "$WORK_DIR/logs"
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] factory already running, skipping" >> "$WORK_DIR/logs/factory.log"
  exit 0
fi

echo "=== FACTORY TICK $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$WORK_DIR/logs/factory.log"
docker run --rm \
  --network host \
  --shm-size=1g \
  --security-opt seccomp=unconfined \
  --env-file "$WORK_DIR/.env" \
  -v "$WORK_DIR:/work" \
  "$DOCKER_IMAGE" \
  python3 /work/factory_daemon.py --max-jobs 1 \
  >> "$WORK_DIR/logs/factory.log" 2>&1
RC=$?
echo "=== FACTORY EXIT rc=$RC $(date -u +%Y-%m-%dT%H:%M:%SZ) ===" >> "$WORK_DIR/logs/factory.log"
exit $RC
