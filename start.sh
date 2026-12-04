#!/usr/bin/env bash
set -u

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
PIDS_DIR="$ROOT_DIR/.pids"
LOGS_DIR="$ROOT_DIR/logs"
BACKEND_PID_FILE="$PIDS_DIR/backend.pid"
FRONTEND_PID_FILE="$PIDS_DIR/frontend.pid"

fail() {
  echo "Error: $1" >&2
  exit 1
}

find_python() {
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
      if "$candidate" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1; then
        echo "$candidate"
        return 0
      fi
    fi
  done
  return 1
}

is_pid_alive() {
  local pid="$1"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

read_env_var() {
  local file="$1"
  local key="$2"
  grep -E "^${key}=" "$file" | tail -n 1 | cut -d '=' -f 2- | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//'
}

port_in_use() {
  local py="$1"
  local port="$2"
  "$py" -c "import socket, sys; s = socket.socket(); s.settimeout(0.5); res = s.connect_ex(('127.0.0.1', int(sys.argv[1]))); s.close(); raise SystemExit(0 if res == 0 else 1)" "$port" >/dev/null 2>&1
}

mkdir -p "$PIDS_DIR" "$LOGS_DIR"

if [ -f "$BACKEND_PID_FILE" ]; then
  existing_backend_pid="$(cat "$BACKEND_PID_FILE" 2>/dev/null || true)"
  if is_pid_alive "$existing_backend_pid"; then
    fail "Backend is already running (PID $existing_backend_pid). Run ./stop.sh first."
  fi
  rm -f "$BACKEND_PID_FILE"
fi

if [ -f "$FRONTEND_PID_FILE" ]; then
  existing_frontend_pid="$(cat "$FRONTEND_PID_FILE" 2>/dev/null || true)"
  if is_pid_alive "$existing_frontend_pid"; then
    fail "Frontend is already running (PID $existing_frontend_pid). Run ./stop.sh first."
  fi
  rm -f "$FRONTEND_PID_FILE"
fi

PYTHON_BIN="$(find_python || true)"
[ -n "$PYTHON_BIN" ] || fail "Python 3.10+ is required but was not found on PATH."
command -v node >/dev/null 2>&1 || fail "Node.js is required but was not found on PATH."
command -v npm >/dev/null 2>&1 || fail "npm is required but was not found on PATH."

BACKEND_ENV="$BACKEND_DIR/.env"
[ -f "$BACKEND_ENV" ] || fail "Missing backend/.env. Copy backend/.env.example to backend/.env and configure it."

if [ -f "$FRONTEND_DIR/.env.local" ]; then
  FRONTEND_ENV="$FRONTEND_DIR/.env.local"
elif [ -f "$FRONTEND_DIR/.env" ]; then
  FRONTEND_ENV="$FRONTEND_DIR/.env"
else
  fail "Missing frontend/.env.local or frontend/.env. Copy frontend/.env.example and configure it."
fi

MONGODB_URI="$(read_env_var "$BACKEND_ENV" "MONGODB_URI")"
MONGODB_DB_NAME="$(read_env_var "$BACKEND_ENV" "MONGODB_DB_NAME")"
JWT_SECRET_KEY="$(read_env_var "$BACKEND_ENV" "JWT_SECRET_KEY")"
NEXT_PUBLIC_API_URL="$(read_env_var "$FRONTEND_ENV" "NEXT_PUBLIC_API_URL")"

[ -n "$MONGODB_URI" ] || fail "MONGODB_URI is not set in backend/.env."
[ -n "$MONGODB_DB_NAME" ] || fail "MONGODB_DB_NAME is not set in backend/.env."
[ -n "$JWT_SECRET_KEY" ] || fail "JWT_SECRET_KEY is not set in backend/.env."
[ "$JWT_SECRET_KEY" != "replace-with-a-long-random-secret-key" ] || fail "Update JWT_SECRET_KEY in backend/.env from the placeholder value."
[ -n "$NEXT_PUBLIC_API_URL" ] || fail "NEXT_PUBLIC_API_URL is not set in $FRONTEND_ENV."

if port_in_use "$PYTHON_BIN" 8000; then
  fail "Port 8000 is already in use."
fi
if port_in_use "$PYTHON_BIN" 3000; then
  fail "Port 3000 is already in use."
fi

if [ ! -d "$BACKEND_DIR/.venv" ]; then
  echo "Creating Python virtual environment..."
  "$PYTHON_BIN" -m venv "$BACKEND_DIR/.venv" || fail "Failed to create backend/.venv."
fi

if [ -x "$BACKEND_DIR/.venv/Scripts/python.exe" ]; then
  VENV_PYTHON="$BACKEND_DIR/.venv/Scripts/python.exe"
elif [ -x "$BACKEND_DIR/.venv/bin/python" ]; then
  VENV_PYTHON="$BACKEND_DIR/.venv/bin/python"
else
  fail "Could not locate Python inside backend/.venv."
fi

if ! "$VENV_PYTHON" -c "import fastapi, uvicorn, motor, pymongo, pytest" >/dev/null 2>&1; then
  echo "Installing backend dependencies..."
  PIP_CERT_ARG=""
  case "$(uname -s 2>/dev/null || echo Unknown)" in
    MINGW*|MSYS*|CYGWIN*)
      if [ -z "${PIP_CERT:-}" ]; then
        WIN_CA="$("$VENV_PYTHON" -c "import os, ssl, tempfile; p = os.path.join(tempfile.gettempdir(), 'appzeon_win_ca.pem'); certs = [ssl.DER_cert_to_PEM_cert(c) for s in ('ROOT', 'CA') for c, enc, _ in ssl.enum_certificates(s) if enc == 'x509_asn']; open(p, 'w', encoding='ascii').write(''.join(certs)); print(p)" 2>/dev/null || true)"
        [ -n "$WIN_CA" ] && PIP_CERT_ARG="$WIN_CA"
      fi
      ;;
  esac
  if [ -n "$PIP_CERT_ARG" ]; then
    PIP_CERT="$PIP_CERT_ARG" "$VENV_PYTHON" -m pip install -r "$BACKEND_DIR/requirements.txt" || fail "Failed to install backend requirements."
  else
    "$VENV_PYTHON" -m pip install -r "$BACKEND_DIR/requirements.txt" || fail "Failed to install backend requirements."
  fi
fi

if ! (cd "$BACKEND_DIR" && "$VENV_PYTHON" -c "from pymongo import MongoClient; from app.core.config import get_settings; s = get_settings(); MongoClient(s.mongodb_uri, serverSelectionTimeoutMS=3000).admin.command('ping')" >/dev/null 2>&1); then
  fail "MongoDB is not reachable at MONGODB_URI. Start MongoDB and try again."
fi

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "Installing frontend dependencies..."
  (cd "$FRONTEND_DIR" && npm ci) || fail "Failed to install frontend dependencies."
fi

echo "Seeding database if empty..."
(cd "$BACKEND_DIR" && "$VENV_PYTHON" seed.py) || fail "Database seed script failed."

echo "Building frontend..."
(cd "$FRONTEND_DIR" && npm run build) || fail "Frontend production build failed."

echo "Starting backend on http://localhost:8000..."
(
  cd "$BACKEND_DIR" || exit 1
  exec "$VENV_PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
) > "$LOGS_DIR/backend.log" 2>&1 < /dev/null &
BACKEND_PID=$!
echo "$BACKEND_PID" > "$BACKEND_PID_FILE"

echo "Starting frontend on http://localhost:3000..."
(
  cd "$FRONTEND_DIR" || exit 1
  exec node "$FRONTEND_DIR/node_modules/next/dist/bin/next" start -H 127.0.0.1 -p 3000
) > "$LOGS_DIR/frontend.log" 2>&1 < /dev/null &
FRONTEND_PID=$!
echo "$FRONTEND_PID" > "$FRONTEND_PID_FILE"

echo "Waiting for services to become ready..."
DEADLINE=$(( $(date +%s) + 90 ))
BACKEND_OK=0
FRONTEND_OK=0

while [ "$(date +%s)" -lt "$DEADLINE" ]; do
  if [ "$BACKEND_OK" -eq 0 ]; then
    if "$VENV_PYTHON" -c "import json, urllib.request; data = json.loads(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()); raise SystemExit(0 if data.get('status') == 'ok' else 1)" >/dev/null 2>&1; then
      BACKEND_OK=1
    fi
  fi

  if [ "$FRONTEND_OK" -eq 0 ]; then
    if "$VENV_PYTHON" -c "import urllib.request; resp = urllib.request.urlopen('http://127.0.0.1:3000/login', timeout=2); raise SystemExit(0 if resp.status == 200 else 1)" >/dev/null 2>&1; then
      FRONTEND_OK=1
    fi
  fi

  if [ "$BACKEND_OK" -eq 1 ] && [ "$FRONTEND_OK" -eq 1 ]; then
    break
  fi
  sleep 1
done

if [ "$BACKEND_OK" -ne 1 ] || [ "$FRONTEND_OK" -ne 1 ]; then
  echo "Services failed to become healthy within 90 seconds." >&2
  if [ "$BACKEND_OK" -ne 1 ] && [ -f "$LOGS_DIR/backend.log" ]; then
    echo "--- Last lines of logs/backend.log ---" >&2
    tail -n 25 "$LOGS_DIR/backend.log" >&2 || true
  fi
  if [ "$FRONTEND_OK" -ne 1 ] && [ -f "$LOGS_DIR/frontend.log" ]; then
    echo "--- Last lines of logs/frontend.log ---" >&2
    tail -n 25 "$LOGS_DIR/frontend.log" >&2 || true
  fi
  "$ROOT_DIR/stop.sh" >/dev/null 2>&1 || true
  exit 1
fi

ADMIN_EMAIL="$(read_env_var "$BACKEND_ENV" "DEFAULT_ADMIN_EMAIL")"
ADMIN_PASSWORD="$(read_env_var "$BACKEND_ENV" "DEFAULT_ADMIN_PASSWORD")"
PM_EMAIL="$(read_env_var "$BACKEND_ENV" "DEFAULT_PM_EMAIL")"
PM_PASSWORD="$(read_env_var "$BACKEND_ENV" "DEFAULT_PM_PASSWORD")"
DEV_EMAIL="$(read_env_var "$BACKEND_ENV" "DEFAULT_DEV_EMAIL")"
DEV_PASSWORD="$(read_env_var "$BACKEND_ENV" "DEFAULT_DEV_PASSWORD")"

echo ""
echo "Appzeon is running."
echo "  Frontend: http://localhost:3000"
echo "  Backend:  http://localhost:8000"
echo "  Swagger:  http://localhost:8000/docs"
echo ""
echo "Demo accounts:"
echo "  Admin:           ${ADMIN_EMAIL:-admin@appzeon.com} / ${ADMIN_PASSWORD:-Admin@12345}"
echo "  Project Manager: ${PM_EMAIL:-pm@appzeon.com} / ${PM_PASSWORD:-Manager@12345}"
echo "  Developer:       ${DEV_EMAIL:-dev@appzeon.com} / ${DEV_PASSWORD:-Developer@12345}"
echo ""
echo "Logs: $LOGS_DIR"
echo "Stop with: ./stop.sh"
