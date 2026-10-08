#!/usr/bin/env sh
# End-to-end tests against an isolated Cronobit stack (project "cronobit-e2e", port 8091) so
# your own data is never touched.
#   ./scripts/e2e.sh          start the stack, build the e2e extension and run the tests
#   ./scripts/e2e.sh up       only start the stack
#   ./scripts/e2e.sh down     stop it and delete its data
# Extra arguments go to Playwright, e.g. ./scripts/e2e.sh run --project web --headed
set -eu
cd "$(dirname "$0")/.."

PNPM="${PNPM:-corepack pnpm}"
compose() {
  docker compose -p cronobit-e2e --env-file e2e/stack.env "$@"
}

command="${1:-run}"
[ $# -gt 0 ] && shift

case "$command" in
  up)
    compose up -d --build --wait db api worker web caddy
    ;;
  down)
    compose down -v
    ;;
  run)
    compose up -d --build --wait db api worker web caddy
    $PNPM --filter @cronobit/extension build:e2e
    $PNPM --filter @cronobit/e2e exec playwright test "$@"
    ;;
  *)
    echo "Uso: $0 [run|up|down] [argumentos de Playwright]" >&2
    exit 1
    ;;
esac
