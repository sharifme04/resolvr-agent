#!/usr/bin/env bash
# Runs once, when the production database is first created. The same roles as in
# create_databases.sql, with passwords from the environment.
set -euo pipefail
psql --set=ON_ERROR_STOP=1 --username=postgres \
  --set=owner_password="$OWNER_PASSWORD" --set=app_password="$APP_PASSWORD" <<'SQL'
CREATE ROLE resolvr_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE resolvr_app LOGIN PASSWORD :'app_password';
CREATE DATABASE resolvr OWNER resolvr_owner;
\connect resolvr
CREATE EXTENSION vector;
SQL
