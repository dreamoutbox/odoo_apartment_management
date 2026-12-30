#!/usr/bin/env bash
# Cuts a release by bumping addons/apartment_management/__manifest__.py,
# committing the version bump, tagging vX.Y.Z, and pushing to origin
# (which triggers GitHub Actions to build and publish the Docker Hub image).
#
# Usage:
#   ./scripts/release.sh patch
#   ./scripts/release.sh minor
#   ./scripts/release.sh major
#   ./scripts/release.sh 1.0.0

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RELEASE_SUBS_DIR="${SCRIPT_DIR}/subs/release"

TARGET="${1:-}"
if [ -z "${TARGET}" ]; then
    echo "Usage: ./scripts/release.sh <X.Y.Z|patch|minor|major>" >&2
    exit 1
fi

VERSION="$("${RELEASE_SUBS_DIR}/resolve-version.sh" "${TARGET}")"
TAG="v${VERSION}"

echo "Preparing release ${TAG}..."
"${RELEASE_SUBS_DIR}/verify-git-state.sh" "${TAG}"
"${RELEASE_SUBS_DIR}/bump-manifest-version.sh" "${VERSION}"
"${RELEASE_SUBS_DIR}/commit-and-push-tag.sh" "${VERSION}"
