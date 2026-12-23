#!/usr/bin/env bash
# Run from repository root. Dedicated cluster with no TCP listener.
set -eu
umask 077
state=private/enterprise
mkdir -p "$state/mail"
if [ ! -f "$state/socket" ]; then
  mktemp -d /tmp/yawn.XXXXXXXX > "$state/socket"
fi
socket=$(cat "$state/socket")
if [ ! -d "$socket" ]; then
  mkdir -m 700 "$socket"
fi
test "$(find "$socket" -maxdepth 0 -user "$(id -un)" -perm 0700 -type d)" = "$socket"
export PGHOST="$socket" PGPORT=5432
if [ ! -d "$state/db" ]; then
  initdb -D "$state/db" -E UTF8 --locale=C -A trust > "$state/init.log"
fi
if ! pg_ctl -D "$state/db" status >/dev/null; then
  pg_ctl -D "$state/db" -l "$PWD/$state/postgres.log" -o "-k $socket -h '' -p 5432 -c log_min_error_statement=panic -c log_min_messages=panic" start
fi
if ! psql -d postgres -Atc "select rolname from pg_roles where rolname='workspace'" | grep -qx workspace; then
  createuser -D -R -S workspace
  createuser -d -R -S evaluator
  createdb -O workspace spend
fi
if ! psql -d postgres -Atc "select rolname from pg_roles where rolname='reader_writer'" | grep -qx reader_writer; then
  createuser -D -R -S reader_writer
fi
# On PostgreSQL 14 the database owner need not own the public schema.
# Preserve DDL for migrations after revoking the cluster-wide default.
psql -v ON_ERROR_STOP=1 -d spend <<'SQL'
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO workspace;
SQL
prior_root=$(psql -d spend -At -v ON_ERROR_STOP=1 -c "SELECT to_regclass('public.enterprise_recovery_root')")
python -m enterprise migrate --noinput
psql -v ON_ERROR_STOP=1 -d spend <<'SQL'
GRANT USAGE ON SCHEMA public TO reader_writer;
GRANT SELECT ON enterprise_recovery_root, django_migrations TO reader_writer;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO reader_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON auth_user, django_session, enterprise_workspace,
  enterprise_membership, enterprise_invitation, enterprise_revision, enterprise_importjob,
  enterprise_agentplan TO reader_writer;
GRANT SELECT, INSERT, DELETE ON enterprise_admission TO reader_writer;
GRANT SELECT, INSERT ON enterprise_audit TO reader_writer;
SQL
if [ -z "$prior_root" ]; then
  DJANGO_SETTINGS_MODULE=enterprise.settings python -c 'import django; django.setup(); from enterprise import retention; retention.initialize()'
fi
if [ "${1:-}" != setup ]; then
  python -m enterprise worker &
  worker=$!
  trap 'kill "$worker" 2>/dev/null || true' EXIT
  python -m enterprise
fi
