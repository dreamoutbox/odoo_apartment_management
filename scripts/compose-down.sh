#!/usr/bin/env bash
# Stops the Docker Compose stack. Pass --clean to also remove persistent volumes.
#
# Usage:
#   ./scripts/compose-down.sh
#   ./scripts/compose-down.sh --clean

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${PROJECT_ROOT}"

if [ "${1:-}" = "--clean" ]; then
    echo "Stopping stack and removing persistent volumes..."
    docker compose down -v
    exit 0
fi

echo "Stopping stack..."
docker compose down
