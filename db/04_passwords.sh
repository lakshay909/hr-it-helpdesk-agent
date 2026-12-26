#!/bin/sh
# Runs once, when the Postgres volume is first created.
set -eu
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -v app_pw="$APP_DB_PASSWORD" -v mcp_pw="$MCP_DB_PASSWORD" <<'SQL'
ALTER ROLE helpdesk_app PASSWORD :'app_pw';
ALTER ROLE helpdesk_mcp PASSWORD :'mcp_pw';
SQL
