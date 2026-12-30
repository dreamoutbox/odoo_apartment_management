#!/usr/bin/env bash
# Updates the addon version in addons/apartment_management/__manifest__.py,
# preserving the Odoo series prefix (e.g. 18.0.X.Y.Z).
#
# Usage:
#   ./scripts/subs/release/bump-manifest-version.sh 1.0.1

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
MANIFEST_FILE="${PROJECT_ROOT}/addons/apartment_management/__manifest__.py"

source "${PROJECT_ROOT}/scripts/shared/get_manifest_version.sh"

NEW_VERSION="${1:-}"
if [[ ! "${NEW_VERSION}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "Error: Expected version in X.Y.Z format, got '${NEW_VERSION}'." >&2
    exit 1
fi

CURRENT_FULL="$(get_manifest_version "${PROJECT_ROOT}")"

IFS='.' read -r ODOO_MAJOR ODOO_MINOR _major _minor _patch <<< "${CURRENT_FULL}"
TARGET_FULL="${ODOO_MAJOR}.${ODOO_MINOR}.${NEW_VERSION}"

if [ "${CURRENT_FULL}" = "${TARGET_FULL}" ]; then
    echo "Manifest version is already ${TARGET_FULL}."
    exit 0
fi

TMP_FILE="$(mktemp)"
trap 'rm -f "${TMP_FILE}"' EXIT

sed -E "s|(\"version\":[[:space:]]*\")${CURRENT_FULL}(\")|\1${TARGET_FULL}\2|" "${MANIFEST_FILE}" > "${TMP_FILE}"
mv "${TMP_FILE}" "${MANIFEST_FILE}"

UPDATED_FULL="$(get_manifest_version "${PROJECT_ROOT}")"
if [ "${UPDATED_FULL}" != "${TARGET_FULL}" ]; then
    echo "Error: Failed to update version in ${MANIFEST_FILE} to ${TARGET_FULL}." >&2
    exit 1
fi

echo "Updated ${MANIFEST_FILE}: ${CURRENT_FULL} -> ${TARGET_FULL}"
