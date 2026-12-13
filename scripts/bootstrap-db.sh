#!/bin/sh
set -eu
psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=apppass="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE mandarim_app LOGIN PASSWORD :'apppass' NOSUPERUSER NOCREATEDB NOCREATEROLE;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO mandarim_app;
SQL
