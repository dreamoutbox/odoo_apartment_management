#!/usr/bin/env bash
# Reads the remote .env on the VPS and displays deployment access URL and
# credentials (Odoo initial web login, Odoo master password, PostgreSQL).
#
# Usage:
#   ./scripts/subs/deploy/show-remote-credentials.sh <user> <host> <ssh-key> <remote-dir>
#   ./scripts/subs/deploy/show-remote-credentials.sh ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

source "${PROJECT_ROOT}/scripts/shared/build_ssh_opts.sh"

SSH_USER="${1:-}"
SSH_HOST="${2:-}"
SSH_KEY="${3:-}"
REMOTE_DIR="${4:-}"

if [ -z "${SSH_USER}" ] || [ -z "${SSH_HOST}" ] || [ -z "${SSH_KEY}" ] || [ -z "${REMOTE_DIR}" ]; then
    echo "Usage: $0 <user> <host> <ssh-key> <remote-dir>" >&2
    exit 1
fi

build_ssh_opts "${SSH_KEY}"

ssh "${SSH_OPTS[@]}" "${SSH_USER}@${SSH_HOST}" bash -s -- "${REMOTE_DIR}" "${SSH_HOST}" <<'EOF'
set -euo pipefail

REMOTE_DIR="$1"
SSH_HOST="$2"
ENV_FILE="${REMOTE_DIR}/.env"

if [ ! -f "${ENV_FILE}" ]; then
    echo "Error: ${ENV_FILE} not found on VPS." >&2
    exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

DOMAIN="${ODOO_DOMAIN:-:80}"
if [ "${DOMAIN}" = ":80" ] || [ "${DOMAIN}" = "localhost" ]; then
    APP_URL="http://${SSH_HOST}"
else
    APP_URL="https://${DOMAIN}"
fi

cat <<CRED
--- Deployment Credentials ---
URL                  : ${APP_URL}
Odoo Web Login       : admin
Odoo Web Password    : admin (default on fresh DB; change after first login)
Odoo Database        : ${ODOO_DB_NAME:-apartment_prod}
Odoo Master Password : ${ODOO_ADMIN_PASSWORD:-} (Database Manager only, not web login)
PostgreSQL User      : ${POSTGRES_USER:-odoo}
PostgreSQL Password  : ${POSTGRES_PASSWORD:-}
PostgreSQL DB        : ${POSTGRES_DB:-postgres}
------------------------------
CRED
EOF
