#!/usr/bin/env bash
# Ensures .env exists in the remote deploy directory.
# Uploads the provided local env file (mode 600) if given; otherwise keeps an
# existing remote .env untouched or initializes a fresh one with random passwords.
#
# Usage:
#   ./scripts/subs/deploy/ensure-remote-env.sh <user> <host> <ssh-key> <remote-dir> [local-env-file] [domain] [no-random-password]
#   ./scripts/subs/deploy/ensure-remote-env.sh ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management
#   ./scripts/subs/deploy/ensure-remote-env.sh ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management .env.prod
#   ./scripts/subs/deploy/ensure-remote-env.sh ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management "" apartment.example.com
#   ./scripts/subs/deploy/ensure-remote-env.sh ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management "" :80 true

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

source "${PROJECT_ROOT}/scripts/shared/build_ssh_opts.sh"

SSH_USER="${1:-}"
SSH_HOST="${2:-}"
SSH_KEY="${3:-}"
REMOTE_DIR="${4:-}"
LOCAL_ENV_FILE="${5:-}"
DOMAIN="${6:-:80}"
NO_RANDOM_PASSWORD="${7:-false}"

if [ -z "${SSH_USER}" ] || [ -z "${SSH_HOST}" ] || [ -z "${SSH_KEY}" ] || [ -z "${REMOTE_DIR}" ]; then
    echo "Usage: $0 <user> <host> <ssh-key> <remote-dir> [local-env-file] [domain] [no-random-password]" >&2
    exit 1
fi

build_ssh_opts "${SSH_KEY}"

if [ -n "${LOCAL_ENV_FILE}" ]; then
    if [ ! -f "${LOCAL_ENV_FILE}" ]; then
        echo "Error: Local env file '${LOCAL_ENV_FILE}' not found." >&2
        exit 1
    fi

    echo "Uploading '${LOCAL_ENV_FILE}' to ${SSH_USER}@${SSH_HOST}:${REMOTE_DIR}/.env..."
    scp "${SSH_OPTS[@]}" "${LOCAL_ENV_FILE}" "${SSH_USER}@${SSH_HOST}:${REMOTE_DIR}/.env"
    ssh "${SSH_OPTS[@]}" "${SSH_USER}@${SSH_HOST}" bash -s -- "${REMOTE_DIR}" <<'EOF'
set -euo pipefail
chmod 600 "$1/.env"
EOF
    exit 0
fi

echo "Checking or initializing remote .env in ${REMOTE_DIR}..."
ssh "${SSH_OPTS[@]}" "${SSH_USER}@${SSH_HOST}" bash -s -- "${REMOTE_DIR}" "${DOMAIN}" "${NO_RANDOM_PASSWORD}" <<'EOF'
set -euo pipefail
cd "$1"
if [ "$3" = "true" ]; then
    ./scripts/subs/deploy/init-env.sh "$2" --no-random-password
else
    ./scripts/subs/deploy/init-env.sh "$2"
fi
EOF
