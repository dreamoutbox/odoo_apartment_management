#!/usr/bin/env bash
# Resolves a release version from an explicit semver (X.Y.Z) or bump keyword (patch|minor|major)
# based on addons/apartment_management/__manifest__.py, printing X.Y.Z to stdout.
#
# Usage:
#   ./scripts/subs/release/resolve-version.sh patch
#   ./scripts/subs/release/resolve-version.sh minor
#   ./scripts/subs/release/resolve-version.sh major
#   ./scripts/subs/release/resolve-version.sh 1.2.3

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

source "${PROJECT_ROOT}/scripts/shared/get_manifest_version.sh"

INPUT="${1:-}"
if [ -z "${INPUT}" ]; then
    echo "Usage: $0 <X.Y.Z|patch|minor|major>" >&2
    exit 1
fi

INPUT="${INPUT#v}"

if [[ "${INPUT}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "${INPUT}"
    exit 0
fi

CURRENT_FULL="$(get_manifest_version "${PROJECT_ROOT}")"

IFS='.' read -r _odoo_major _odoo_minor MAJOR MINOR PATCH <<< "${CURRENT_FULL}"

case "${INPUT}" in
    patch)
        echo "${MAJOR}.${MINOR}.$((PATCH + 1))"
        ;;
    minor)
        echo "${MAJOR}.$((MINOR + 1)).0"
        ;;
    major)
        echo "$((MAJOR + 1)).0.0"
        ;;
    *)
        echo "Error: Invalid version or bump type '${INPUT}'. Expected X.Y.Z, patch, minor, or major." >&2
        exit 1
        ;;
esac
