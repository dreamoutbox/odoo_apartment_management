#!/usr/bin/env bash
# Ensures the configured Odoo database exists and that all modules listed in
# ODOO_AUTO_INSTALL_MODULES are activated before the main Odoo server starts.
# Safe to run on every container boot: skips activation when already installed.
#
# Usage:
#   Invoked automatically by /usr/local/bin/odoo-entrypoint.sh on container startup.
#   Can also be run manually inside the container:
#     /usr/local/bin/ensure-odoo-modules.sh

set -euo pipefail

DB_NAME="${ODOO_DB_NAME:-apartment_prod}"
AUTO_INSTALL_MODULES="${ODOO_AUTO_INSTALL_MODULES:-apartment_management,payment_stripe}"
WITHOUT_DEMO="${ODOO_WITHOUT_DEMO:-all}"
PSQL_TIMEOUT="${ODOO_PSQL_TIMEOUT:-60}"
INIT_HTTP_PORT="${ODOO_INIT_HTTP_PORT:-8070}"

if [ -z "${DB_NAME}" ] || [ -z "${AUTO_INSTALL_MODULES}" ]; then
    exit 0
fi

wait-for-psql.py \
    --db_host "${POSTGRES_HOST}" \
    --db_port "${POSTGRES_PORT}" \
    --db_user "${POSTGRES_USER}" \
    --db_password "${POSTGRES_PASSWORD}" \
    --timeout "${PSQL_TIMEOUT}"

set +e
MISSING_MODULES="$(/usr/local/bin/check-odoo-modules.py)"
CHECK_STATUS=$?
set -e

if [ "${CHECK_STATUS}" -eq 0 ]; then
    echo "Odoo modules (${AUTO_INSTALL_MODULES}) are already active in '${DB_NAME}'."
    exit 0
fi

if [ "${CHECK_STATUS}" -ne 10 ] && [ "${CHECK_STATUS}" -ne 11 ]; then
    echo "Error: failed to check Odoo module installation state (exit ${CHECK_STATUS})." >&2
    exit "${CHECK_STATUS}"
fi

echo "Activating Odoo modules (${MISSING_MODULES}) in database '${DB_NAME}'..."

INIT_ARGS=(
    -c "${ODOO_RC}"
    -d "${DB_NAME}"
    -i "${MISSING_MODULES}"
    --workers=0
    --http-port="${INIT_HTTP_PORT}"
    --stop-after-init
)

if [ -n "${WITHOUT_DEMO}" ]; then
    INIT_ARGS+=(--without-demo="${WITHOUT_DEMO}")
fi

odoo "${INIT_ARGS[@]}"
echo "Activation complete for '${DB_NAME}'."
