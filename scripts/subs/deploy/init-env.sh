#!/usr/bin/env bash
# Creates .env from .env.example with mode 600 if .env does not already exist.
# Generates random 48-char hex passwords by default; pass --no-random-password
# to keep static passwords from .env.example (e.g. for demo deployments).
# Existing .env files are never overwritten.
#
# Usage:
#   ./scripts/subs/deploy/init-env.sh
#   ./scripts/subs/deploy/init-env.sh apartment.example.com
#   ./scripts/subs/deploy/init-env.sh --no-random-password
#   ./scripts/subs/deploy/init-env.sh apartment.example.com --no-random-password

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/.env"
EXAMPLE_FILE="${PROJECT_ROOT}/.env.example"

DOMAIN=":80"
RANDOM_PASSWORD=true

for arg in "$@"; do
    case "${arg}" in
        --no-random-password)
            RANDOM_PASSWORD=false
            ;;
        -*)
            echo "Unknown option: ${arg}" >&2
            echo "Usage: $0 [domain] [--no-random-password]" >&2
            exit 1
            ;;
        *)
            DOMAIN="${arg}"
            ;;
    esac
done

if [ -f "${ENV_FILE}" ]; then
    echo "Existing .env found; leaving it unchanged."
    exit 0
fi

if [ ! -f "${EXAMPLE_FILE}" ]; then
    echo "Error: ${EXAMPLE_FILE} not found." >&2
    exit 1
fi

TMP_FILE="$(mktemp)"
trap 'rm -f "${TMP_FILE}"' EXIT

if [ "${RANDOM_PASSWORD}" = "true" ]; then
    POSTGRES_PASS="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
    ODOO_ADMIN_PASS="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"

    sed -E \
        -e "s|^ODOO_DOMAIN=.*|ODOO_DOMAIN=${DOMAIN}|" \
        -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${POSTGRES_PASS}|" \
        -e "s|^ODOO_ADMIN_PASSWORD=.*|ODOO_ADMIN_PASSWORD=${ODOO_ADMIN_PASS}|" \
        "${EXAMPLE_FILE}" > "${TMP_FILE}"
else
    sed -E \
        -e "s|^ODOO_DOMAIN=.*|ODOO_DOMAIN=${DOMAIN}|" \
        "${EXAMPLE_FILE}" > "${TMP_FILE}"
fi

chmod 600 "${TMP_FILE}"
mv "${TMP_FILE}" "${ENV_FILE}"

if [ "${RANDOM_PASSWORD}" = "true" ]; then
    echo "Created fresh .env with generated passwords (ODOO_DOMAIN=${DOMAIN})."
else
    echo "Created fresh .env with static passwords from .env.example (ODOO_DOMAIN=${DOMAIN})."
fi
