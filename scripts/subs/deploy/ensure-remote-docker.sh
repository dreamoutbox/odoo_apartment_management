#!/usr/bin/env bash
# Installs Docker Engine (including Compose v2 plugin) on the VPS via
# https://get.docker.com if docker is not already installed.
#
# Usage:
#   ./scripts/subs/deploy/ensure-remote-docker.sh <user> <host> <ssh-key>
#   ./scripts/subs/deploy/ensure-remote-docker.sh ubuntu 203.0.113.10 ~/.ssh/vps_key

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

source "${PROJECT_ROOT}/scripts/shared/build_ssh_opts.sh"

SSH_USER="${1:-}"
SSH_HOST="${2:-}"
SSH_KEY="${3:-}"

if [ -z "${SSH_USER}" ] || [ -z "${SSH_HOST}" ] || [ -z "${SSH_KEY}" ]; then
    echo "Usage: $0 <user> <host> <ssh-key>" >&2
    exit 1
fi

build_ssh_opts "${SSH_KEY}"

echo "Checking Docker installation on ${SSH_USER}@${SSH_HOST}..."
ssh "${SSH_OPTS[@]}" "${SSH_USER}@${SSH_HOST}" bash -s <<'EOF'
set -euo pipefail

if command -v docker >/dev/null 2>&1; then
    echo "Docker is already installed ($(docker --version))."
    exit 0
fi

if ! command -v curl >/dev/null 2>&1; then
    echo "Error: curl is required on the VPS to install Docker." >&2
    exit 1
fi

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
    if ! command -v sudo >/dev/null 2>&1 || ! sudo -n true 2>/dev/null; then
        echo "Error: passwordless sudo is required to install Docker as non-root user '${USER}'." >&2
        exit 1
    fi
    SUDO="sudo"
fi

echo "Docker not found. Installing Docker via https://get.docker.com..."
curl -fsSL https://get.docker.com | ${SUDO} sh

if command -v systemctl >/dev/null 2>&1; then
    ${SUDO} systemctl enable --now docker
fi

if [ "$(id -u)" -ne 0 ]; then
    ${SUDO} usermod -aG docker "${USER}"
    echo "Added '${USER}' to the docker group (effective on next SSH session)."
fi

${SUDO} docker compose version
EOF
