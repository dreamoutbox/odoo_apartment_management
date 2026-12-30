#!/usr/bin/env bash
# Renders Odoo configuration from /etc/odoo/odoo.conf.template using environment
# variables, ensures configured modules are activated on first boot, and hands
# off to the official Odoo entrypoint.
#
# Usage:
#   Used automatically as the container ENTRYPOINT.
#   Can also be tested inside the container:
#     /usr/local/bin/odoo-entrypoint.sh odoo --version

set -euo pipefail

TEMPLATE_PATH="${ODOO_CONF_TEMPLATE:-/etc/odoo/odoo.conf.template}"
TARGET_PATH="${ODOO_RC:-/tmp/odoo.conf}"

if [ -z "${POSTGRES_PASSWORD:-}" ]; then
    echo "Error: POSTGRES_PASSWORD is required." >&2
    exit 1
fi

if [ -z "${ODOO_ADMIN_PASSWORD:-}" ]; then
    echo "Error: ODOO_ADMIN_PASSWORD is required." >&2
    exit 1
fi

export POSTGRES_HOST="${POSTGRES_HOST:-db}"
export POSTGRES_PORT="${POSTGRES_PORT:-5432}"
export POSTGRES_USER="${POSTGRES_USER:-odoo}"
export POSTGRES_PASSWORD
export ODOO_ADMIN_PASSWORD
export ODOO_DB_NAME="${ODOO_DB_NAME:-apartment_prod}"
export ODOO_DB_FILTER="${ODOO_DB_FILTER:-^${ODOO_DB_NAME}$}"
export ODOO_LIST_DB="${ODOO_LIST_DB:-False}"
export ODOO_PROXY_MODE="${ODOO_PROXY_MODE:-True}"
export ODOO_LOG_LEVEL="${ODOO_LOG_LEVEL:-info}"
export ODOO_WORKERS="${ODOO_WORKERS:-2}"
export ODOO_MAX_CRON_THREADS="${ODOO_MAX_CRON_THREADS:-1}"
export ODOO_LIMIT_MEMORY_SOFT="${ODOO_LIMIT_MEMORY_SOFT:-671088640}"
export ODOO_LIMIT_MEMORY_HARD="${ODOO_LIMIT_MEMORY_HARD:-1073741824}"
export ODOO_LIMIT_TIME_CPU="${ODOO_LIMIT_TIME_CPU:-60}"
export ODOO_LIMIT_TIME_REAL="${ODOO_LIMIT_TIME_REAL:-120}"
export ODOO_AUTO_INIT="${ODOO_AUTO_INIT:-True}"
export ODOO_AUTO_INSTALL_MODULES="${ODOO_AUTO_INSTALL_MODULES:-apartment_management,payment_stripe}"
export ODOO_WITHOUT_DEMO="${ODOO_WITHOUT_DEMO:-all}"

# Keep official /entrypoint.sh wait-for-psql.py aligned with POSTGRES_* variables.
export HOST="${POSTGRES_HOST}"
export PORT="${POSTGRES_PORT}"
export USER="${POSTGRES_USER}"
export PASSWORD="${POSTGRES_PASSWORD}"

SUBST_VARS='${POSTGRES_HOST} ${POSTGRES_PORT} ${POSTGRES_USER} ${POSTGRES_PASSWORD} ${ODOO_ADMIN_PASSWORD} ${ODOO_DB_FILTER} ${ODOO_LIST_DB} ${ODOO_PROXY_MODE} ${ODOO_LOG_LEVEL} ${ODOO_WORKERS} ${ODOO_MAX_CRON_THREADS} ${ODOO_LIMIT_MEMORY_SOFT} ${ODOO_LIMIT_MEMORY_HARD} ${ODOO_LIMIT_TIME_CPU} ${ODOO_LIMIT_TIME_REAL}'

envsubst "${SUBST_VARS}" < "${TEMPLATE_PATH}" > "${TARGET_PATH}"
chmod 600 "${TARGET_PATH}"

should_run_auto_init() {
    if [ "${ODOO_AUTO_INIT}" != "True" ] && [ "${ODOO_AUTO_INIT}" != "true" ]; then
        return 1
    fi

    local first_arg="${1:-}"
    if [ "${first_arg}" != "odoo" ] && [[ "${first_arg}" != -* ]]; then
        return 1
    fi

    for arg in "$@"; do
        case "${arg}" in
            scaffold|--version|--help|-h|--stop-after-init|--test-tags|--test-tags=*|-i|--init|-i=*|--init=*|-u|--update|-u=*|--update=*)
                return 1
                ;;
        esac
    done

    return 0
}

if should_run_auto_init "$@"; then
    /usr/local/bin/ensure-odoo-modules.sh
fi

exec /entrypoint.sh "$@"
