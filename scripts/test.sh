#!/usr/bin/env bash
# Runs the automated Odoo test suite for apartment_management.
#
# Usage:
#   ./scripts/test.sh
#   ./scripts/test.sh apartment_dev

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

source "${SCRIPT_DIR}/shared/load_env.sh"
source "${SCRIPT_DIR}/shared/require_service.sh"
load_env "${PROJECT_ROOT}"

cd "${PROJECT_ROOT}"
require_service "odoo"

DB_NAME="${1:-${ODOO_DB_NAME:-apartment_prod}}"

echo "Running /apartment_management test suite on '${DB_NAME}'..."
docker compose exec -T odoo odoo -d "${DB_NAME}" --test-tags /apartment_management --http-port=8070 --stop-after-init
