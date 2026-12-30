#!/usr/bin/env bash
# Start the app with demo data (:8010) and with an empty database (:8011), then check
# both in a headless browser. Screenshots end up in e2e/screenshots.
#
#   ./e2e.sh          test, then remove the stack
#   ./e2e.sh --keep   test, but leave the stack running to look around
set -euo pipefail
cd "$(dirname "$0")"

compose() { docker compose -f docker-compose.e2e.yml "$@"; }

if [[ "${1:-}" != "--keep" ]]; then
  trap 'compose down --volumes' EXIT
fi

mkdir -p e2e/screenshots
# Recreate, so that every run starts with fresh data
compose down --volumes
compose build --quiet seed browser
compose up --detach --wait app app-empty
compose run --rm --user "$(id -u):$(id -g)" browser
