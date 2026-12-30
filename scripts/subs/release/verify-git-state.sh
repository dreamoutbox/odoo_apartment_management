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

if git remote get-url origin >/dev/null 2>&1; then
    if git ls-remote --exit-code --tags origin "refs/tags/${TAG}" >/dev/null 2>&1; then
        echo "Error: Remote tag '${TAG}' already exists on origin." >&2
        exit 1
    fi

    if git ls-remote --exit-code --heads origin main >/dev/null 2>&1; then
        git fetch origin main --quiet
        BEHIND_COUNT="$(git rev-list --count HEAD..origin/main)"
        if [ "${BEHIND_COUNT}" -gt 0 ]; then
            echo "Error: Local 'main' is ${BEHIND_COUNT} commit(s) behind origin/main. Pull first." >&2
            exit 1
        fi
    fi
fi
