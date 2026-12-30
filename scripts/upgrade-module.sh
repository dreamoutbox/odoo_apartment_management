#!/usr/bin/env bash
# Upgrades the apartment_management module in the target Odoo database and restarts Odoo.
#
# Usage:
#   ./scripts/upgrade-module.sh
#   ./scripts/upgrade-module.sh apartment_prod

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

source "${SCRIPT_DIR}/shared/load_env.sh"
source "${SCRIPT_DIR}/shared/require_service.sh"
load_env "${PROJECT_ROOT}"

cd "${PROJECT_ROOT}"
require_service "odoo"

DB_NAME="${1:-${ODOO_DB_NAME:-apartment_prod}}"

echo "Upgrading apartment_management in database '${DB_NAME}'..."
docker compose exec -T odoo odoo -d "${DB_NAME}" -u apartment_management --http-port=8070 --stop-after-init

echo "Restarting Odoo service..."
docker compose restart odoo
echo "Upgrade complete."
