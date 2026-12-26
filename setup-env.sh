#!/bin/sh
# Creates .env and fills any empty local password with a random one. Safe to run again.
set -eu
umask 077
cd "$(dirname "$0")"
[ -f .env ] || cat .env.example > .env
for name in POSTGRES_PASSWORD APP_DB_PASSWORD MCP_DB_PASSWORD MCP_SERVICE_TOKEN; do
  value=$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
  sed "s/^$name=\$/$name=$value/" .env > .env.tmp
  mv .env.tmp .env
done
echo "Wrote .env with random local passwords. Now add one LLM key."
