#!/usr/bin/env bash
# Starts the local development stack (PostgreSQL 18 + Odoo 18 with bind-mounted
# ./addons and hot reload on http://127.0.0.1:8069, without Caddy).
#
# Usage:
#   ./scripts/compose-dev-up.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

source "${SCRIPT_DIR}/shared/load_env.sh"
load_env "${PROJECT_ROOT}"

cd "${PROJECT_ROOT}"

echo "Starting local development stack (db, odoo)..."
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build

echo "Odoo dev server is starting at http://127.0.0.1:8069"
echo "Follow logs with: docker compose logs -f odoo"
