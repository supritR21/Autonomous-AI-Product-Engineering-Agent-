#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname collectops \
  -v reader_password="$COLLECTOPS_READONLY_DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE collectops_reader LOGIN PASSWORD %L', :'reader_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'collectops_reader') \gexec
ALTER ROLE collectops_reader PASSWORD :'reader_password';
GRANT CONNECT ON DATABASE collectops TO collectops_reader;
GRANT USAGE ON SCHEMA public TO collectops_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO collectops_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE collectops IN SCHEMA public GRANT SELECT ON TABLES TO collectops_reader;
SQL
