#!/usr/bin/env bash
# Open the running demo to a phone over HTTPS (camera and GPS need HTTPS).
# Start the demo first (scripts/run_local.sh), then open <printed URL>/scan on the phone.
set -euo pipefail
command -v cloudflared >/dev/null || { echo "Install cloudflared: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"; exit 1; }
cloudflared tunnel --no-autoupdate --url http://localhost:5173
