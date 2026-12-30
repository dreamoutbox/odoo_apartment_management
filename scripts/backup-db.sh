#!/usr/bin/env bash
# Backs up the PostgreSQL database and Odoo filestore into ./backups/<timestamp>/.
#
# Usage:
#   ./scripts/backup-db.sh
#   ./scripts/backup-db.sh apartment_prod

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

source "${SCRIPT_DIR}/shared/load_env.sh"
source "${SCRIPT_DIR}/shared/require_service.sh"
load_env "${PROJECT_ROOT}"

cd "${PROJECT_ROOT}"
require_service "db"
require_service "odoo"

DB_NAME="${1:-${ODOO_DB_NAME:-apartment_prod}}"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="${PROJECT_ROOT}/backups/${DB_NAME}-${TIMESTAMP}"

mkdir -p "${BACKUP_DIR}"

echo "Dumping PostgreSQL database '${DB_NAME}'..."
docker compose exec -T db pg_dump -U "${POSTGRES_USER:-odoo}" -Fc "${DB_NAME}" > "${BACKUP_DIR}/${DB_NAME}.dump"

echo "Archiving Odoo filestore for '${DB_NAME}'..."
docker compose exec -T odoo tar -czf - -C /var/lib/odoo/filestore "${DB_NAME}" > "${BACKUP_DIR}/filestore.tar.gz"

echo "Backup saved to ${BACKUP_DIR}"
