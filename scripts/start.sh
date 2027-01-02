#!/usr/bin/env bash
# Safe to rerun after a Codespace resumes. Never reset the database or user secrets.
set -euo pipefail
cd "$(dirname "$0")/.."
if ! docker compose version >/dev/null 2>&1; then
  echo "PixelForge needs Docker with Compose v2. Rebuild the Codespace using the repository configuration." >&2
  exit 1
fi
for attempt in {1..30}; do
  if docker info >/dev/null 2>&1; then break; fi
  if [[ $attempt == 30 ]]; then
    echo "Docker is still starting. Run bash scripts/start.sh again when Docker is ready." >&2
    exit 1
  fi
  sleep 2
done

python3 - <<'PY'
import os
from pathlib import Path
import secrets

path = Path(".env")
if not path.exists():
    settings = ("POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n"
                "JWT_SECRET=" + secrets.token_hex(48) + "\n")
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
        f.write(settings)
PY
echo "Starting PostgreSQL, the C++ engine and the web app…"
if ! docker compose up --build --wait -d app; then
  docker compose ps -a
  echo "Inspect docker compose logs --tail=60 app postgres and rerun bash scripts/start.sh." >&2
  exit 1
fi
endpoint=$(docker compose port app 8000 | head -n 1)
port=${endpoint##*:}
[[ "$port" =~ ^[0-9]+$ ]]
curl --fail --silent --show-error --retry 5 --retry-connrefused "http://127.0.0.1:$port/healthz"
printf '\nPixelForge is ready. Open http://localhost:%s or use the Ports tab.\n' "$port"
