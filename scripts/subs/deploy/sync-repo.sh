#!/usr/bin/env bash
# Verifies git and Docker Compose v2 on the VPS and clones or fast-forward pulls
# the repository on the main branch.
#
# Usage:
#   ./scripts/subs/deploy/sync-repo.sh <user> <host> <ssh-key> <repo-url> <remote-dir>
#   ./scripts/subs/deploy/sync-repo.sh ubuntu 203.0.113.10 ~/.ssh/vps_key https://github.com/dreamoutbox/odoo_apartment_management.git odoo_apartment_management

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

source "${PROJECT_ROOT}/scripts/shared/build_ssh_opts.sh"

SSH_USER="${1:-}"
SSH_HOST="${2:-}"
SSH_KEY="${3:-}"
REPO_URL="${4:-}"
REMOTE_DIR="${5:-}"

if [ -z "${SSH_USER}" ] || [ -z "${SSH_HOST}" ] || [ -z "${SSH_KEY}" ] || [ -z "${REPO_URL}" ] || [ -z "${REMOTE_DIR}" ]; then
    echo "Usage: $0 <user> <host> <ssh-key> <repo-url> <remote-dir>" >&2
    exit 1
fi

build_ssh_opts "${SSH_KEY}"

echo "Syncing repository on ${SSH_USER}@${SSH_HOST}:${REMOTE_DIR}..."
ssh "${SSH_OPTS[@]}" "${SSH_USER}@${SSH_HOST}" bash -s -- "${REPO_URL}" "${REMOTE_DIR}" <<'EOF'
set -euo pipefail

REPO_URL="$1"
REMOTE_DIR="$2"

if ! command -v git >/dev/null 2>&1; then
    echo "Error: git is not installed on the VPS." >&2
    exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
    echo "Error: Docker Compose v2 is not available on the VPS (or user lacks Docker permissions)." >&2
    exit 1
fi

if [ -d "${REMOTE_DIR}/.git" ]; then
    echo "Updating existing repository in ${REMOTE_DIR}..."
    git -C "${REMOTE_DIR}" fetch origin main --quiet
    git -C "${REMOTE_DIR}" checkout main --quiet
    git -C "${REMOTE_DIR}" pull --ff-only origin main
else
    echo "Cloning ${REPO_URL} into ${REMOTE_DIR}..."
    git clone --branch main --single-branch "${REPO_URL}" "${REMOTE_DIR}"
fi
EOF
