#!/usr/bin/env bash
set -euo pipefail
# macOS owner utility: the admin interface is transported only through SSH.
if ! curl --noproxy '*' --fail --silent --max-time 2 http://127.0.0.1:3400/api/heartbeat >/dev/null; then
  /usr/bin/ssh -fN -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -L 127.0.0.1:3400:127.0.0.1:3001 tencent-web
fi
destination=http://127.0.0.1:3400/
here="$(cd "$(dirname "$0")" && pwd)"
for file in "$here/analytics-admin-access.json" "$here/../../../releases/analytics-admin-access.json"; do
  if [[ -f "$file" ]]; then
    destination="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("board_url","http://127.0.0.1:3400/"))' < "$file")"
    break
  fi
done
open "$destination"
