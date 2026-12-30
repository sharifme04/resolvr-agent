#!/usr/bin/env bash
# Regenerates the web app's API types from the backend's routes.
set -euo pipefail
cd "$(dirname "$0")/.."

(cd backend && uv run python -m resolvr.api.export_openapi ../web/src/lib/api/openapi.json)
(cd web && pnpm api:types)
