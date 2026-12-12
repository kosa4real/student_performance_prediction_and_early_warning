#!/usr/bin/env bash
#
# Create/start an isolated local PostgreSQL cluster for automated tests.
#
# This script does NOT require sudo and never touches the system PostgreSQL
# cluster or the application database. It creates a throw-away cluster under
# /tmp/opencode, a dedicated test role with CREATEDB, and a test database.
#
# Prerequisites:
#   - PostgreSQL server binaries installed (e.g. /usr/lib/postgresql/16/bin)
#   - TEST_DB_PASSWORD set in the environment or in the project .env file
#
# Usage:
#   scripts/setup_test_postgres.sh
#   DJANGO_SETTINGS_MODULE=student_prediction.test_settings \
#       .venv/bin/python manage.py test
#
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Load .env safely with python-dotenv (shell `source` breaks on values that
# contain `$`, backticks, etc.). Secrets are never printed.
if [ -f "$PROJECT_ROOT/.env" ]; then
  if [ ! -x "$PROJECT_ROOT/.venv/bin/python" ]; then
    echo "ERROR: .venv Python not found; needed to read .env safely." >&2
    exit 1
  fi
  eval "$("$PROJECT_ROOT/.venv/bin/python" - "$PROJECT_ROOT/.env" <<'PY'
import shlex
import sys

from dotenv import dotenv_values

for key, value in dotenv_values(sys.argv[1]).items():
    if value is not None:
        print(f"export {key}={shlex.quote(value)}")
PY
)"
fi

: "${TEST_DB_NAME:=student_prediction_test_db}"
: "${TEST_DB_USER:=student_prediction_test_user}"
: "${TEST_DB_HOST:=127.0.0.1}"
: "${TEST_DB_PORT:=55432}"
: "${TEST_PG_DATA:=/tmp/opencode/student_prediction_test_pg}"
: "${TEST_PG_SOCKET:=/tmp/opencode/student_prediction_test_sock}"

if [ -z "${TEST_DB_PASSWORD:-}" ]; then
  echo "ERROR: TEST_DB_PASSWORD is not set. Add it to .env (see .env.example)." >&2
  exit 1
fi

# Locate PostgreSQL server binaries (pg_ctl/initdb are not always on PATH).
if ! command -v initdb >/dev/null 2>&1; then
  for candidate in /usr/lib/postgresql/*/bin; do
    if [ -x "$candidate/initdb" ]; then
      export PATH="$candidate:$PATH"
      break
    fi
  done
fi

command -v initdb >/dev/null 2>&1 || {
  echo "ERROR: initdb not found. Install the PostgreSQL server package." >&2
  exit 1
}

mkdir -p "$TEST_PG_SOCKET"

if [ ! -f "$TEST_PG_DATA/PG_VERSION" ]; then
  mkdir -p "$TEST_PG_DATA"
  chmod 700 "$TEST_PG_DATA"
  initdb -D "$TEST_PG_DATA" -U postgres \
    --auth-local=trust --auth-host=scram-sha-256 \
    --encoding=UTF8 --locale=C.UTF-8 >/dev/null
  echo "Initialized isolated test cluster at $TEST_PG_DATA"
fi

# Ensure the cluster listens on the dedicated test port/socket.
if ! grep -q "^# student_prediction test settings" "$TEST_PG_DATA/postgresql.conf"; then
  cat >> "$TEST_PG_DATA/postgresql.conf" <<EOF

# student_prediction test settings
port = $TEST_DB_PORT
listen_addresses = '127.0.0.1'
unix_socket_directories = '$TEST_PG_SOCKET'
EOF
fi

if ! pg_ctl -D "$TEST_PG_DATA" status >/dev/null 2>&1; then
  pg_ctl -D "$TEST_PG_DATA" -l "$TEST_PG_DATA/server.log" -w start >/dev/null
  echo "Started isolated test cluster on port $TEST_DB_PORT"
fi

# Create the dedicated test role/database if they do not exist, and make sure
# the role password matches the value from the environment.
psql -h "$TEST_PG_SOCKET" -p "$TEST_DB_PORT" -U postgres -d postgres \
  -v role="$TEST_DB_USER" -v pw="$TEST_DB_PASSWORD" -v db="$TEST_DB_NAME" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN CREATEDB PASSWORD %L', :'role', :'pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'role')
\gexec
SELECT format('ALTER ROLE %I PASSWORD %L', :'role', :'pw')
\gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'db', :'role')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db')
\gexec
SQL

echo "Isolated test database is ready:"
echo "  host=$TEST_DB_HOST port=$TEST_DB_PORT db=$TEST_DB_NAME user=$TEST_DB_USER"
echo
echo "Run tests with:"
echo "  DJANGO_SETTINGS_MODULE=student_prediction.test_settings .venv/bin/python manage.py test"
