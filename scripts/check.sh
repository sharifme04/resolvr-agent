#!/usr/bin/env bash
# The quality gate. Run it before every commit; CI runs the same parts.
#   scripts/check.sh            everything, the parts side by side
#   scripts/check.sh rules      file and function size, theme tokens
#   scripts/check.sh backend    format, lint, types, layers, tests (needs the database)
#   scripts/check.sh web        format, lint, types, tests, build
#   scripts/check.sh contract   the web's API types match the backend
#   scripts/check.sh browser    the main flows in a real browser (needs the web part's build)
set -euo pipefail
cd "$(dirname "$0")/.."

rules() {
  python3 scripts/check_sizes.py
  # Colours live in the theme only (guidelines §9).
  if grep -rnE '#[0-9a-fA-F]{3,8}\b|\b(rgb|hsl|oklch)a?\(' web/src --include='*.css' --include='*.tsx' \
    | grep -v '^web/src/theme/'; then
    echo "✗ literal colour outside web/src/theme/"
    return 1
  fi
}

backend() {
  cd backend
  uv run ruff format --check
  uv run ruff check
  uv run lint-imports
  uv run pyright
  uv run pytest -q
}

web() {
  cd web
  pnpm format:check
  pnpm types
  pnpm lint
  pnpm test
  # The address of the backend is fixed at build time; this one belongs to the browser tests.
  RESOLVR_API_ORIGIN=http://127.0.0.1:8100 pnpm build
}

browser() {
  (cd backend && uv run alembic upgrade head)
  cd web
  pnpm test:browser
}

contract() {
  local fresh
  fresh=$(mktemp -d)
  (cd backend && uv run python -m resolvr.api.export_openapi "$fresh/openapi.json")
  (cd web && pnpm exec openapi-typescript "$fresh/openapi.json" -o "$fresh/schema.d.ts" >/dev/null)
  if ! diff -q "$fresh/openapi.json" web/src/lib/api/openapi.json ||
    ! diff -q "$fresh/schema.d.ts" web/src/lib/api/schema.d.ts; then
    echo "✗ API types are out of date: run scripts/generate_api_types.sh"
    return 1
  fi
}

# Each part runs in its own process, and its output is shown when all are done.
everything() {
  local logs failed=0 part
  logs=$(mktemp -d)
  for part in rules backend web contract; do
    (if scripts/check.sh "$part" >"$logs/$part" 2>&1; then echo ok; else echo failed; fi >"$logs/$part.result") &
  done
  wait
  # After the others: it runs what the web part has built.
  (if scripts/check.sh browser >"$logs/browser" 2>&1; then echo ok; else echo failed; fi >"$logs/browser.result")
  for part in rules backend web contract browser; do
    if [[ $(<"$logs/$part.result") == ok ]]; then
      echo "✓ $part"
    else
      failed=1
      echo "✗ $part"
      cat "$logs/$part"
    fi
  done
  return "$failed"
}

case "${1:-all}" in
  all) everything ;;
  rules | backend | web | contract | browser) "$1" ;;
  *)
    echo "usage: scripts/check.sh [rules|backend|web|contract|browser]" >&2
    exit 2
    ;;
esac
