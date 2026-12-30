#!/usr/bin/env bash
# Verifies git preconditions before cutting a release:
# on main branch, clean working tree, up to date with origin/main, and target tag unused.
#
# Usage:
#   ./scripts/subs/release/verify-git-state.sh v1.0.0

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

TAG="${1:-}"
if [ -z "${TAG}" ]; then
    echo "Usage: $0 <tag>" >&2
    exit 1
fi

cd "${PROJECT_ROOT}"

CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "${CURRENT_BRANCH}" != "main" ]; then
    echo "Error: Releases must be created from 'main' (current branch: '${CURRENT_BRANCH}')." >&2
    exit 1
fi

if [ -n "$(git status --porcelain)" ]; then
    echo "Error: Working tree is not clean. Commit or stash changes before releasing." >&2
    exit 1
fi

if git rev-parse -q --verify "refs/tags/${TAG}" >/dev/null; then
    echo "Error: Local tag '${TAG}' already exists." >&2
    exit 1
fi

if ! git remote get-url origin >/dev/null 2>&1; then
    exit 0
fi

echo "Checking remote state on origin..."
REMOTE_REFS="$(git ls-remote origin "refs/heads/main" "refs/tags/${TAG}")"

if printf '%s\n' "${REMOTE_REFS}" | awk -v ref="refs/tags/${TAG}" '$2 == ref { found=1 } END { exit !found }'; then
    echo "Error: Remote tag '${TAG}' already exists on origin." >&2
    exit 1
fi

REMOTE_MAIN_SHA="$(printf '%s\n' "${REMOTE_REFS}" | awk '$2 == "refs/heads/main" { print $1 }')"
if [ -n "${REMOTE_MAIN_SHA}" ] && ! git merge-base --is-ancestor "${REMOTE_MAIN_SHA}" HEAD 2>/dev/null; then
    echo "Error: Local 'main' is not up to date with origin/main. Pull first." >&2
    exit 1
fi
