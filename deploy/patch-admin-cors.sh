#!/usr/bin/env bash
# Allow https://admin.lamborghinichile.cl in FastAPI CORS (prod).
# Run on the API server as root.
set -euo pipefail

APP_DIR="${APP_DIR:-/var/www/api.lamborghinichile.cl/public_html}"
CONFIG="$APP_DIR/app/core/config.py"

if [[ ! -f "$CONFIG" ]]; then
  echo "Missing $CONFIG" >&2
  exit 1
fi

python3 - <<'PY'
from pathlib import Path
path = Path("/var/www/api.lamborghinichile.cl/public_html/app/core/config.py")
text = path.read_text(encoding="utf-8")
needle = '"https://admin.lamborghinichile.cl"'
if needle in text:
    print("CORS origin already present in config.py")
else:
    old = '"https://lamborghini-admin.web.app",'
    if old not in text:
        raise SystemExit("Could not locate lamborghini-admin.web.app entry in config.py")
    text = text.replace(
        old,
        '"https://lamborghini-admin.web.app",\n        "https://admin.lamborghinichile.cl",',
        1,
    )
    path.write_text(text, encoding="utf-8")
    print("Added https://admin.lamborghinichile.cl to cors_origins")
PY

# If production overrides CORS via .env, append the custom admin host.
ENV_FILE="$APP_DIR/.env"
if [[ -f "$ENV_FILE" ]] && grep -q '^CORS_ORIGINS=' "$ENV_FILE"; then
  if grep -q 'admin.lamborghinichile.cl' "$ENV_FILE"; then
    echo "CORS_ORIGINS already includes admin.lamborghinichile.cl"
  else
    echo "WARNING: CORS_ORIGINS is set in .env — update it to include https://admin.lamborghinichile.cl" >&2
  fi
fi

systemctl restart lb
systemctl is-active lb
echo "Done. Test: login at https://admin.lamborghinichile.cl/login"
