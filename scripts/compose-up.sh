#!/usr/bin/env bash
# Starts the production VPS stack (PostgreSQL 18, Odoo 18, Caddy).
# Pulls images by default; pass --build to build the Odoo image locally instead.
#
# Usage:
#   ./scripts/compose-up.sh
#   ./scripts/compose-up.sh --build

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

BUILD_LOCAL=false
for arg in "$@"; do
    case "${arg}" in
        --build)
            BUILD_LOCAL=true
            ;;
        *)
            echo "Unknown option: ${arg}" >&2
            echo "Usage: ./scripts/compose-up.sh [--build]" >&2
            exit 1
            ;;
    esac
done

source "${SCRIPT_DIR}/shared/load_env.sh"
load_env "${PROJECT_ROOT}"

cd "${PROJECT_ROOT}"

if [ "${BUILD_LOCAL}" = "true" ]; then
    "${SCRIPT_DIR}/build-image.sh"
else
    echo "Pulling latest images..."
    docker compose pull
fi

echo "Starting production stack (db, odoo, caddy)..."
docker compose up -d

echo "Stack started for domain: ${ODOO_DOMAIN:-localhost}"
echo "Follow logs with: docker compose logs -f odoo caddy"
