#!/usr/bin/env bash
# Shared helper: verifies that a given Docker Compose service is currently running.
#
# Usage:
#   source "${SCRIPT_DIR}/shared/require_service.sh"
#   require_service "odoo"

require_service() {
    local service_name="${1:?service_name is required}"

    if ! docker compose ps --status running --services | grep -qx "${service_name}"; then
        echo "Error: '${service_name}' service is not running. Start the stack first with ./scripts/compose-up.sh" >&2
        return 1
    fi
}
