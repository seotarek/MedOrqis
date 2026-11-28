#!/usr/bin/env bash
# Preview the static catalog in docs/ (what GitHub Pages serves).
# Starts on 8080 and walks up so parallel workspaces don't collide.
set -euo pipefail

cd "$(dirname "$0")/.."

port=8080
while (exec 3<>"/dev/tcp/127.0.0.1/${port}") 2>/dev/null; do
  port=$((port + 1))
done

echo "MedOrqis docs: http://localhost:${port}"
exec python3 -m http.server "${port}" --directory docs
