#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
docker info >/dev/null
mkdir -p private
if [ ! -f private/demo.env ]; then
    password=$(openssl rand -hex 32)
    printf 'OIC_DB_PASSWORD=%s\n' "$password" > private/demo.env
fi
project=oic-demo
# Keep demo credentials and volumes independent of the pilot installation.
compose_demo() {
    docker compose --env-file private/demo.env -p "$project" -f compose.yaml "$@"
}
compose_demo config --quiet
compose_demo build web
docker build -f Dockerfile.parser -t oic-parser:dev .
compose_demo up -d --wait --wait-timeout 120
printf 'Demo geöffnet unter http://127.0.0.1:%s/\n' "${OIC_PORT:-8845}"
