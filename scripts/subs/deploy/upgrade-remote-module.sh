#!/usr/bin/env bash
# Runs the apartment_management Odoo module upgrade on the VPS via upgrade-module.sh.
#
# Usage:
#   ./scripts/subs/deploy/upgrade-remote-module.sh <user> <host> <ssh-key> <remote-dir>
#   ./scripts/subs/deploy/upgrade-remote-module.sh ubuntu 203.0.113.10 ~/.ssh/vps_key odoo_apartment_management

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

echo "Upgrading apartment_management module on ${SSH_USER}@${SSH_HOST}..."
ssh "${SSH_OPTS[@]}" "${SSH_USER}@${SSH_HOST}" bash -s -- "${REMOTE_DIR}" <<'EOF'
set -euo pipefail
cd "$1"
./scripts/upgrade-module.sh
EOF
