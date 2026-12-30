#!/usr/bin/env bash
# Deploys the Odoo Apartment Management stack to a remote VPS over SSH.
# Installs Docker if missing, clones or pulls the repository on the VPS,
# verifies or creates .env, pulls the latest Docker Hub image and starts
# the stack, and optionally upgrades the apartment_management module.
#
# Usage:
#   ./scripts/deploy-vps.sh <user> <host> <ssh-key> [--env-file <path>] [--domain <domain>] [--no-random-password] [--upgrade] [--show-credentials] [--dir <remote-dir>]
#   ./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key
#   ./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key --no-random-password --show-credentials
#   ./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key --domain apartment.example.com --show-credentials
#   ./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key --env-file .env.prod
#   ./scripts/deploy-vps.sh ubuntu 203.0.113.10 ~/.ssh/vps_key --upgrade

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DEPLOY_SUBS_DIR="${SCRIPT_DIR}/subs/deploy"

usage() {
    echo "Usage: ./scripts/deploy-vps.sh <user> <host> <ssh-key> [--env-file <path>] [--domain <domain>] [--no-random-password] [--upgrade] [--show-credentials] [--dir <remote-dir>]" >&2
}

if [ "$#" -lt 3 ]; then
    usage
    exit 1
fi

SSH_USER="$1"
SSH_HOST="$2"
SSH_KEY="$3"
shift 3

ENV_FILE=""
DOMAIN=":80"
NO_RANDOM_PASSWORD=false
RUN_UPGRADE=false
SHOW_CREDENTIALS=false
REMOTE_DIR="odoo_apartment_management"

while [ "$#" -gt 0 ]; do
    case "$1" in
        --env-file)
            if [ "$#" -lt 2 ]; then
                echo "Error: --env-file requires a file path." >&2
                exit 1
            fi
            ENV_FILE="$2"
            shift 2
            ;;
        --domain)
            if [ "$#" -lt 2 ]; then
                echo "Error: --domain requires a domain value." >&2
                exit 1
            fi
            DOMAIN="$2"
            shift 2
            ;;
        --no-random-password)
            NO_RANDOM_PASSWORD=true
            shift
            ;;
        --upgrade)
            RUN_UPGRADE=true
            shift
            ;;
        --show-credentials)
            SHOW_CREDENTIALS=true
            shift
            ;;
        --dir)
            if [ "$#" -lt 2 ]; then
                echo "Error: --dir requires a directory path." >&2
                exit 1
            fi
            REMOTE_DIR="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage
            exit 1
            ;;
    esac
done

if [ -n "${ENV_FILE}" ] && [ ! -f "${ENV_FILE}" ]; then
    echo "Error: Local env file '${ENV_FILE}' not found." >&2
    exit 1
fi

DEFAULT_REPO_URL="https://github.com/dreamoutbox/odoo_apartment_management.git"
REPO_URL="$(git -C "${PROJECT_ROOT}" remote get-url origin 2>/dev/null || echo "${DEFAULT_REPO_URL}")"

"${DEPLOY_SUBS_DIR}/ensure-remote-docker.sh" "${SSH_USER}" "${SSH_HOST}" "${SSH_KEY}"
"${DEPLOY_SUBS_DIR}/sync-repo.sh" "${SSH_USER}" "${SSH_HOST}" "${SSH_KEY}" "${REPO_URL}" "${REMOTE_DIR}"
"${DEPLOY_SUBS_DIR}/ensure-remote-env.sh" "${SSH_USER}" "${SSH_HOST}" "${SSH_KEY}" "${REMOTE_DIR}" "${ENV_FILE}" "${DOMAIN}" "${NO_RANDOM_PASSWORD}"
"${DEPLOY_SUBS_DIR}/start-remote-stack.sh" "${SSH_USER}" "${SSH_HOST}" "${SSH_KEY}" "${REMOTE_DIR}"

if [ "${RUN_UPGRADE}" = "true" ]; then
    "${DEPLOY_SUBS_DIR}/upgrade-remote-module.sh" "${SSH_USER}" "${SSH_HOST}" "${SSH_KEY}" "${REMOTE_DIR}"
fi

if [ "${SHOW_CREDENTIALS}" = "true" ]; then
    "${DEPLOY_SUBS_DIR}/show-remote-credentials.sh" "${SSH_USER}" "${SSH_HOST}" "${SSH_KEY}" "${REMOTE_DIR}"
fi

echo "Deployment to ${SSH_USER}@${SSH_HOST} complete."
