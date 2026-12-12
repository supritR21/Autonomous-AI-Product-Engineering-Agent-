#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres -v platform_password="$RESOLVEAI_DB_PASSWORD" -v collectops_password="$COLLECTOPS_DB_PASSWORD" <<'SQL'
CREATE ROLE resolveai LOGIN PASSWORD :'platform_password';
CREATE ROLE collectops LOGIN PASSWORD :'collectops_password';
CREATE DATABASE resolveai OWNER resolveai;
CREATE DATABASE collectops OWNER collectops;
SQL
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname resolveai -c 'CREATE EXTENSION IF NOT EXISTS vector;'
