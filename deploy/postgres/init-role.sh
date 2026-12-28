#!/bin/sh
set -eu

psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set=runtime_user="$TRUEPACK_RUNTIME_DB_USER" --set=db_name="$POSTGRES_DB" <<'SQL'
\getenv role_password TRUEPACK_RUNTIME_DB_PASSWORD
CREATE ROLE :"runtime_user" LOGIN PASSWORD :'role_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
ALTER DATABASE :"db_name" OWNER TO :"runtime_user";
REVOKE CONNECT ON DATABASE :"db_name" FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
