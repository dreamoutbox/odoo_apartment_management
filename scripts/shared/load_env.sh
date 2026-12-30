#!/usr/bin/env bash
# Shared helper: loads .env from the given project root and exports its variables.
#
# Usage:
#   source "${SCRIPT_DIR}/shared/load_env.sh"
#   load_env "${PROJECT_ROOT}"

load_env() {
    local project_root="${1:?project_root is required}"
    local env_file="${project_root}/.env"

    if [ ! -f "${env_file}" ]; then
        echo "Error: ${env_file} not found. Copy .env.example to .env and fill in secrets." >&2
        return 1
    fi

    set -a
    # shellcheck disable=SC1090
    source "${env_file}"
    set +a
}
