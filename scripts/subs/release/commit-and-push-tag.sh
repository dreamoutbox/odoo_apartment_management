#!/usr/bin/env bash
# Commits manifest version change (if modified), creates an annotated vX.Y.Z tag,
# and pushes main and the tag to origin to trigger Docker Hub CI.
#
# Usage:
#   ./scripts/subs/release/commit-and-push-tag.sh 1.0.1

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
MANIFEST_REL="addons/apartment_management/__manifest__.py"

VERSION="${1:-}"
if [ -z "${VERSION}" ]; then
    echo "Usage: $0 <X.Y.Z>" >&2
    exit 1
fi

TAG="v${VERSION}"

cd "${PROJECT_ROOT}"

if ! git diff --quiet -- "${MANIFEST_REL}"; then
    git add "${MANIFEST_REL}"
    git commit -m "chore(release): bump version to ${TAG}"
fi

git tag -a "${TAG}" -m "Release ${TAG}"

echo "Pushing main and tag '${TAG}' to origin..."
git push origin main "${TAG}"
echo "Released ${TAG}. Monitor Docker Hub publish workflow on GitHub Actions."
