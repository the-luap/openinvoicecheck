#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
docker info >/dev/null
mkdir -p private
touch private/demo.env
./ops/database-secret demo
project=oic-demo
# Keep demo credentials and volumes independent of the pilot installation.
compose_demo() {
    docker compose --env-file private/demo.env -p "$project" -f compose.yaml "$@"
}
compose_demo config --quiet
compose_demo build web
docker build -f Dockerfile.parser -t oic-parser:dev .
compose_demo up -d --wait --wait-timeout 120
printf 'Demo ready at http://127.0.0.1:%s/\n' "${OIC_PORT:-8845}"
