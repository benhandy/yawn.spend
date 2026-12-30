"""Local operator checks. Never expose diagnostics or database identifiers over HTTP."""
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from . import health, ops

# Exact policy inventory. This detects drift in the controls and names, not the
# semantics of policy predicates. Cross-business tests remain mandatory.
_BUDGET = {"read_budget", "manage_budget"}
_PROTECTED = {
    "enterprise_directorywatermark": {"owner_directory"},
    "enterprise_inboxobject": {"owner_inbox"},
    "enterprise_deliverybox": {"owner_delivery"},
    "enterprise_revision": {"selected_business"},
    "enterprise_importjob": {"business_owner"},
    "enterprise_agentplan": {"read_plan", "manage_plan"},
    "enterprise_budgetwatch": _BUDGET,
    "enterprise_budgetevent": _BUDGET,
    "enterprise_usagesource": _BUDGET,
    "enterprise_costreview": _BUDGET,
    "enterprise_briefissue": _BUDGET,
    "enterprise_closeevent": _BUDGET,
    "enterprise_reviewcase": _BUDGET,
    "enterprise_caseevent": _BUDGET,
    "enterprise_caseresponse": _BUDGET | {"answer_case"},
}


def isolation():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT current_user = 'reader_writer' AND NOT
                   (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication
                    OR pg_has_role(current_user, 'workspace', 'MEMBER')
                    OR has_schema_privilege(current_user, 'public', 'CREATE'))
            FROM pg_roles WHERE rolname=current_user
        """)
        role, = cursor.fetchone()
        cursor.execute("""
            SELECT c.relname, array_agg(p.polname::text)
            FROM pg_class c JOIN pg_policy p ON p.polrelid=c.oid
            WHERE c.relnamespace='public'::regnamespace AND c.relname=ANY(%s)
              AND c.relrowsecurity AND c.relforcerowsecurity AND row_security_active(c.oid)
              AND pg_table_is_visible(c.oid)
              AND NOT pg_has_role(current_user, c.relowner, 'MEMBER')
            GROUP BY c.relname
        """, [list(_PROTECTED)])
        policies = {name: set(names) for name, names in cursor.fetchall()}
    return {"runtime_role": role, "row_policies": policies == _PROTECTED}


def schema_current():
    """Refuse an older binary if newer application migrations are already present."""
    executor = MigrationExecutor(connection)
    loader = executor.loader
    loader.check_consistent_history(connection)
    unknown = {key for key in loader.applied_migrations if key[0] == "enterprise"
               and key not in loader.disk_migrations}
    return not unknown and not executor.migration_plan(loader.graph.leaf_nodes())


def diagnose():
    checks = {}
    try:
        checks.update(isolation())
    except Exception:
        checks.update(runtime_role=False, row_policies=False)
    for name, probe in (("migrations", schema_current), ("deletion_ledger", health.ledger_available),
                        ("worker", health.worker_ready), ("imports_enabled", lambda: not ops.paused())):
        try:
            checks[name] = bool(probe())
        except Exception:
            checks[name] = False
    return checks
