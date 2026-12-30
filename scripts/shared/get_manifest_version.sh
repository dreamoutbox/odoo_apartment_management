#!/usr/bin/env bash
# Shared helper: prints the full Odoo version (e.g. 18.0.1.0.0) from
# addons/apartment_management/__manifest__.py.
#
# Usage:
#   source "${PROJECT_ROOT}/scripts/shared/get_manifest_version.sh"
#   CURRENT_FULL="$(get_manifest_version "${PROJECT_ROOT}")"

get_manifest_version() {
    local project_root="${1:?project_root is required}"
    local manifest_file="${project_root}/addons/apartment_management/__manifest__.py"

    if [ ! -f "${manifest_file}" ]; then
        echo "Error: ${manifest_file} not found." >&2
        return 1
    fi

    local version
    version="$(grep -oE '"version":[[:space:]]*"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+"' "${manifest_file}" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' | head -n 1)"
    if [ -z "${version}" ]; then
        echo "Error: Could not parse version from ${manifest_file}." >&2
        return 1
    fi

    echo "${version}"
}
