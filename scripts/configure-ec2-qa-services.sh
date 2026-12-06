#!/usr/bin/env bash
set -euo pipefail

REPO="${HOME}/GESTIONASV_ERP"
BACKEND="${REPO}/backend"
DTE_DIR="${REPO}/dte-service"
ENV_FILE="${REPO}/.env"
PUBLIC_ORIGIN="https://3-145-211-61.sslip.io"

cd "$REPO"
test -f "$ENV_FILE"
test -x "$BACKEND/.venv/bin/python"
command -v pm2 >/dev/null
command -v node >/dev/null

if ! command -v docker >/dev/null 2>&1; then
  sudo dnf install -y docker
fi
sudo systemctl enable --now docker
sudo docker info >/dev/null

# Generate missing secrets on EC2, preserve existing credentials, and enable
# only the services this one-time QA setup is about to start.
python3 - "$ENV_FILE" "$PUBLIC_ORIGIN" <<'PY'
from pathlib import Path
import re
import secrets
import sys

path = Path(sys.argv[1])
origin = sys.argv[2]
lines = path.read_text(encoding="utf-8").splitlines()
current = {}
for line in lines:
    match = re.match(r"^([A-Z0-9_]+)=(.*)$", line)
    if match:
        current[match.group(1)] = match.group(2).strip().strip("\"'")

def existing_or_new(name, make):
    value = current.get(name, "")
    return value if value else make()

redis_password = existing_or_new("REDIS_PASSWORD", lambda: secrets.token_hex(32))
access_key = existing_or_new("OBJECT_STORAGE_ACCESS_KEY", lambda: "rfs" + secrets.token_hex(8))
secret_key = existing_or_new("OBJECT_STORAGE_SECRET_KEY", lambda: secrets.token_hex(20))
dte_key = existing_or_new("DTE_SERVICE_API_KEY", lambda: secrets.token_urlsafe(36))
cashier_password = existing_or_new("SEED_POS_CASHIER_PASSWORD", lambda: secrets.token_urlsafe(32))
supervisor_password = existing_or_new("SEED_POS_SUPERVISOR_PASSWORD", lambda: secrets.token_urlsafe(32))
supervisor_pin = existing_or_new("SEED_POS_SUPERVISOR_PIN", lambda: f"{secrets.randbelow(1_000_000):06d}")
existing_dte_keys = [key.strip() for key in current.get("MS_API_KEYS", "").split(",") if key.strip()]
if dte_key not in existing_dte_keys:
    existing_dte_keys.append(dte_key)

updates = {
    "REDIS_PASSWORD": redis_password,
    "REDIS_ENABLED": "true",
    "REDIS_URL": f"redis://:{redis_password}@127.0.0.1:6379/0",
    "OBJECT_STORAGE_ACCESS_KEY": access_key,
    "OBJECT_STORAGE_SECRET_KEY": secret_key,
    "OBJECT_STORAGE_ENABLED": "true",
    "OBJECT_STORAGE_INTERNAL_ENDPOINT": "http://127.0.0.1:9000",
    "OBJECT_STORAGE_PUBLIC_ENDPOINT": origin,
    "OBJECT_STORAGE_REGION": "us-east-1",
    "OBJECT_STORAGE_BUCKET": "erp-documents",
    "OBJECT_STORAGE_CORS_ORIGINS": f"{origin},http://3.145.211.61:3002",
    "DTE_SERVICE_API_KEY": dte_key,
    "DTE_SERVICE_URL": "http://127.0.0.1:3101",
    "DTE_MODE": "simulated",
    "DTE_SIMULATION_ACKNOWLEDGED": "true",
    "DTE_ALLOWED_DOCUMENT_TYPES": "01,03,04,05,06",
    "SEED_POS_CASHIER_PASSWORD": cashier_password,
    "SEED_POS_SUPERVISOR_PASSWORD": supervisor_password,
    "SEED_POS_SUPERVISOR_PIN": supervisor_pin,
    "CLAMAV_HOST": "127.0.0.1",
    "CLAMAV_PORT": "3310",
    "MS_API_KEYS": ",".join(existing_dte_keys),
    "MS_API_KEY_SCOPES": ";".join(
        ["issue,read,invalidate,contingency,simulate,issuers"] * len(existing_dte_keys)
    ),
}

written = set()
result = []
for line in lines:
    match = re.match(r"^([A-Z0-9_]+)=", line)
    name = match.group(1) if match else None
    if name not in updates:
        result.append(line)
    elif name not in written:
        result.append(f"{name}={updates[name]}")
        written.add(name)
for name, value in updates.items():
    if name not in written:
        result.append(f"{name}={value}")
path.write_text("\n".join(result) + "\n", encoding="utf-8")
path.chmod(0o600)
print("QA environment variables configured; secret values were not displayed.")
PY

ln -sf "$ENV_FILE" "$BACKEND/.env"
ln -sf ../.env "$DTE_DIR/.env"

get_env() {
  python3 - "$ENV_FILE" "$1" <<'PY'
from pathlib import Path
import sys
name = sys.argv[2]
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    if line.startswith(name + "="):
        print(line.split("=", 1)[1].strip().strip("\"'"))
PY
}

REDIS_PASSWORD="$(get_env REDIS_PASSWORD)"
RUSTFS_ACCESS_KEY="$(get_env OBJECT_STORAGE_ACCESS_KEY)"
RUSTFS_SECRET_KEY="$(get_env OBJECT_STORAGE_SECRET_KEY)"
DTE_API_KEY="$(get_env DTE_SERVICE_API_KEY)"
export REDIS_ENABLED=true REDIS_URL="$(get_env REDIS_URL)"
export OBJECT_STORAGE_ENABLED=true
export OBJECT_STORAGE_INTERNAL_ENDPOINT=http://127.0.0.1:9000
export OBJECT_STORAGE_PUBLIC_ENDPOINT="$PUBLIC_ORIGIN"
export OBJECT_STORAGE_ACCESS_KEY="$RUSTFS_ACCESS_KEY" OBJECT_STORAGE_SECRET_KEY="$RUSTFS_SECRET_KEY"
export OBJECT_STORAGE_REGION=us-east-1 OBJECT_STORAGE_BUCKET=erp-documents
export DTE_SERVICE_URL=http://127.0.0.1:3101 DTE_SERVICE_API_KEY="$DTE_API_KEY"

mkdir -p "$HOME/erp-redis-data" "$HOME/erp-rustfs-data" "$HOME/erp-rustfs-logs" "$HOME/erp-clamav-data" "$DTE_DIR/data"
sudo chown -R 10001:10001 "$HOME/erp-rustfs-data" "$HOME/erp-rustfs-logs"

# The EC2 root volume is small; reclaim disposable build cache before pulling
# the antivirus image. This does not stop or remove running containers.
sudo docker builder prune --all --force >/dev/null
sudo docker image prune --all --force >/dev/null

if ! sudo docker ps -a --format '{{.Names}}' | grep -Fxq erp-redis; then
  sudo docker run -d --name erp-redis --restart unless-stopped \
    -p 127.0.0.1:6379:6379 -v "$HOME/erp-redis-data:/data" \
    --env "REDIS_PASSWORD=$REDIS_PASSWORD" redis:7.4.5-alpine \
    sh -ec 'exec redis-server --appendonly yes --requirepass "$REDIS_PASSWORD"' >/dev/null
else
  sudo docker start erp-redis >/dev/null || true
fi

if ! sudo docker ps -a --format '{{.Names}}' | grep -Fxq erp-rustfs; then
  sudo docker run -d --name erp-rustfs --restart unless-stopped --user 10001:10001 \
    -p 127.0.0.1:9000:9000 -p 127.0.0.1:9001:9001 \
    -v "$HOME/erp-rustfs-data:/data" -v "$HOME/erp-rustfs-logs:/logs" \
    -e RUSTFS_ADDRESS=:9000 -e RUSTFS_CONSOLE_ADDRESS=:9001 \
    -e RUSTFS_CONSOLE_ENABLE=true -e RUSTFS_ACCESS_KEY="$RUSTFS_ACCESS_KEY" \
    -e RUSTFS_SECRET_KEY="$RUSTFS_SECRET_KEY" \
    -e RUSTFS_OBS_LOGGER_LEVEL=error -e RUSTFS_OBS_LOG_DIRECTORY=/logs \
    rustfs/rustfs:1.0.0-rc.4 /data >/dev/null
else
  sudo docker start erp-rustfs >/dev/null || true
fi

if ! sudo docker ps -a --format '{{.Names}}' | grep -Fxq erp-clamav; then
  sudo docker run -d --name erp-clamav --restart unless-stopped \
    -p 127.0.0.1:3310:3310 -v "$HOME/erp-clamav-data:/var/lib/clamav" \
    --env CLAMD_CONF_StreamMaxLength=110M --env CLAMD_CONF_MaxFileSize=110M \
    --env CLAMD_CONF_MaxScanSize=300M --env FRESHCLAM_CHECKS=4 \
    clamav/clamav:stable >/dev/null
else
  sudo docker start erp-clamav >/dev/null || true
fi

for attempt in $(seq 1 30); do
  if curl -fsS --max-time 2 http://127.0.0.1:9000/health >/dev/null; then break; fi
  if [ "$attempt" -eq 30 ]; then echo 'RustFS did not become healthy.' >&2; exit 1; fi
  sleep 2
done
for attempt in $(seq 1 30); do
  if sudo docker exec erp-redis redis-cli --no-auth-warning -a "$REDIS_PASSWORD" ping 2>/dev/null | grep -q PONG; then break; fi
  if [ "$attempt" -eq 30 ]; then echo 'Redis did not become healthy.' >&2; exit 1; fi
  sleep 2
done
for attempt in $(seq 1 180); do
  if timeout 2 bash -c ':</dev/tcp/127.0.0.1/3310' 2>/dev/null; then break; fi
  if [ "$attempt" -eq 180 ]; then echo 'ClamAV did not become ready on port 3310.' >&2; sudo docker logs --tail 30 erp-clamav; exit 1; fi
  sleep 5
done

cd "$DTE_DIR"
npm ci --omit=dev --no-audit --no-fund
mkdir -p "$DTE_DIR/data"
export PORT=3101 DTE_MODE=simulated DTE_SIMULATION_ACKNOWLEDGED=true
export DTE_ALLOWED_DOCUMENT_TYPES=01,03,04,05,06
export DTE_SIMULATION_SQLITE_PATH="$DTE_DIR/data/dte-simulation.db"
export MS_API_KEYS="$DTE_API_KEY"
export MS_API_KEY_SCOPES=issue,read,invalidate,contingency,simulate,issuers
if pm2 describe erp-dte-service >/dev/null 2>&1; then
  pm2 restart erp-dte-service --update-env >/dev/null
else
  pm2 start "$DTE_DIR/src/server.js" --name erp-dte-service --cwd "$DTE_DIR" >/dev/null
fi

# Publish the path-style S3 bucket through the existing HTTPS Caddy host.
python3 - "$PUBLIC_ORIGIN" <<'PY'
import json
import urllib.request

bucket = "erp-documents"
admin = "http://127.0.0.1:2019"
with urllib.request.urlopen(admin + "/config/", timeout=8) as response:
    config = json.load(response)
servers = config.get("apps", {}).get("http", {}).get("servers", {})
route = {
    "@id": "erp-rustfs-documents",
    "match": [{"path": [f"/{bucket}/*"]}],
    "handle": [{"handler": "reverse_proxy", "upstreams": [{"dial": "127.0.0.1:9000"}]}],
    "terminal": True,
}
https_servers = [server for server in servers.values() if any(":443" in listener for listener in server.get("listen", []))]
if not https_servers:
    raise SystemExit("Caddy admin API is available, but no HTTPS server was found.")
for server in https_servers:
    routes = server.setdefault("routes", [])
    routes[:] = [item for item in routes if item.get("@id") != route["@id"]]
    routes.insert(0, route)
request = urllib.request.Request(
    admin + "/load", data=json.dumps(config).encode(),
    headers={"Content-Type": "application/json"}, method="POST",
)
with urllib.request.urlopen(request, timeout=15) as response:
    if response.status not in (200, 202):
        raise SystemExit(f"Caddy rejected storage route (HTTP {response.status}).")
print("Caddy HTTPS route configured for signed object URLs.")
PY

# The admin API route above is ephemeral. Persist the same route in Caddyfile so
# signed PDF/object URLs keep working after Caddy or EC2 restarts.
CADDYFILE_TMP="$(mktemp)"
sudo cat /etc/caddy/Caddyfile > "$CADDYFILE_TMP"
python3 - "$CADDYFILE_TMP" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
config = path.read_text(encoding="utf-8")
if "handle /erp-documents/*" not in config:
    config = config.replace(
        "\thandle /api/* {",
        "\thandle /erp-documents/* {\n"
        "\t\treverse_proxy 127.0.0.1:9000\n"
        "\t}\n\n"
        "\thandle /api/* {",
    )
path.write_text(config, encoding="utf-8")
PY
sudo install -o root -g root -m 644 "$CADDYFILE_TMP" /etc/caddy/Caddyfile
rm -f "$CADDYFILE_TMP"
sudo caddy fmt --overwrite /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy

cd "$BACKEND"
source .venv/bin/activate
python -m app.infrastructure.storage_bootstrap
pm2 restart erp-backend --update-env >/dev/null
if pm2 describe erp-dte-worker >/dev/null 2>&1; then
  pm2 restart erp-dte-worker --update-env >/dev/null
else
  pm2 start "$BACKEND/.venv/bin/arq" --name erp-dte-worker --cwd "$BACKEND" \
    --interpreter none -- app.infrastructure.dte_worker.WorkerSettings >/dev/null
fi
pm2 save >/dev/null

for attempt in $(seq 1 30); do
  if curl -fsS --max-time 3 http://127.0.0.1:3101/api/health >/dev/null; then break; fi
  if [ "$attempt" -eq 30 ]; then echo 'DTE service did not become healthy.' >&2; exit 1; fi
  sleep 2
done
for attempt in $(seq 1 30); do
  if curl -fsS --max-time 3 http://127.0.0.1:8000/health/ready >/dev/null; then break; fi
  if [ "$attempt" -eq 30 ]; then echo 'ERP backend did not become healthy after restart.' >&2; exit 1; fi
  sleep 2
done
curl -fsS --max-time 10 http://127.0.0.1:8000/health/ready
echo 'Redis, RustFS, simulated DTE, worker and signed-document proxy are configured.'
