#!/usr/bin/env bash
set -euo pipefail

AGY_BIN="${AGY_BIN:-$HOME/.local/bin/agy}"
NODE_NAME="${AGY_NODE_NAME:-reels-vps}"

if [ ! -x "$AGY_BIN" ]; then
  echo "agy not found at $AGY_BIN — install with: curl -fsSL https://antigravity.google/cli/install.sh | bash"
  exit 1
fi

if ! "$AGY_BIN" login --status >/dev/null 2>&1; then
  echo "=== Step 1/2: Sign in to Antigravity (one-time) ==="
  "$AGY_BIN" login --no-browser
fi

echo "=== Step 2/2: Start persistent Remote Control daemon ($NODE_NAME) ==="
"$AGY_BIN" remote-control start --name "$NODE_NAME"
"$AGY_BIN" remote-control status

cat <<EOF

Connected! How to prompt & monitor from your phone:
  1. Web (any phone/tablet browser): https://antigravity.google.com
     Sign in with the same Google account, then pick "$NODE_NAME" from the device switcher.
  2. Native Mobile App: install Google Antigravity Mobile (Android/iOS) and select "$NODE_NAME".
  (Optional persistence across SSH logout/reboot if not yet enabled by root):
     sudo loginctl enable-linger "$USER"
EOF
