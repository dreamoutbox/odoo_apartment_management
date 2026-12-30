#!/usr/bin/env bash
# Builds the production multi-stage Docker image for Odoo Apartment Management.
#
# Usage:
#   ./scripts/build-image.sh
#   ./scripts/build-image.sh docker.io/dreamoutbox/odoo_apartment_management:1.0.0

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

IMAGE_TAG="${1:-docker.io/dreamoutbox/odoo_apartment_management:latest}"

cd "${PROJECT_ROOT}"

echo "Building production image '${IMAGE_TAG}'..."
docker build --target production -t "${IMAGE_TAG}" .
echo "Built '${IMAGE_TAG}' successfully."
