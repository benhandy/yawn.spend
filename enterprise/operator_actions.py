"""Fixed operator guidance shared by the runtime check and its offline viewer."""

STOP = {
    "database": "Keep traffic offline and restore the private database connection first.",
    "runtime_role": "Reapply the reviewed runtime grants before admitting traffic.",
    "row_policies": "Check forced row policies and the runtime role against this release.",
    "migrations": "Match the release and database migration history before starting services.",
    "deletion_ledger": "Reconcile the independent deletion ledger and database lineage offline.",
    "identity": "Restore the configured test issuer and verify its discovery settings.",
    "worker": "Restart one import worker and confirm that its heartbeat advances.",
    "web_live": "Inspect the loopback web process and its configured port.",
    "web_ready": "Keep traffic offline until the service reports ready.",
}
REVIEW = {
    "imports_enabled": "Check why imports were paused before resuming intake.",
    "support_ended": "Plan a supported PostgreSQL upgrade and prove the restore before deployment.",
    "support_unverified": "Verify PostgreSQL support and patch status against the vendor calendar.",
    "check_storage_before_import": "Pause intake until free space and backup capacity are confirmed.",
    "check_snapshot_and_checkpoint": "Stop writers and verify a fresh archive with its independent checkpoint.",
    "inspect_import_backlog": "Review unfinished imports over 60 seconds old before retrying.",
    "queue_probe_unavailable": "Check import queue visibility before accepting more work.",
    "counters_unavailable": "Restore access to the local counters and sample again.",
    "no_recent_samples": "Check for traffic and working counters in the last two UTC buckets.",
    "failed": "Investigate recent import failures before resubmission.",
    "purge_failed": "Reconcile failed deletions against the ledger before any recovery.",
    "server_error": "Investigate recent server errors using restricted local records.",
    "health_refusal": "Check recent readiness failures against the service restart history.",
    "slow_import": "Review import capacity and worker progress against the 15 second target.",
}


def actions(checks, identity, db, signals):
    """Prioritize root causes and never interpolate exception text or untrusted labels."""
    stops, reviews = [], []
    if not checks["database"]:
        stops.append("database")
    else:
        stops.extend(k for k in ("runtime_role", "row_policies", "migrations", "deletion_ledger")
                     if not checks[k])
        if db["support"] != "listed":
            reviews.append("support_" + db["support"])
    if identity == "fixture_unavailable":
        stops.append("identity")
    if not checks["worker"]:
        stops.append("worker")
    if not checks["web_live"]:
        stops.append("web_live")
    elif not checks["web_ready"] and not stops:
        stops.append("web_ready")
    if not checks["imports_enabled"]:
        reviews.append("imports_enabled")
    reviews.extend(key for key in signals if key in REVIEW)
    return ([dict(code=key, severity="stop", instruction=STOP[key]) for key in stops] +
            [dict(code=key, severity="review", instruction=REVIEW[key]) for key in reviews])


def storage_alerts(disk, age_limit):
    problems = []
    if disk.get("free_mib", 0) < 512:
        problems.append("check_storage_before_import")
    for key in ("archive_file_age_seconds", "checkpoint_file_age_seconds"):
        if disk.get(key) is None or not 0 <= disk[key] <= age_limit:
            problems.append("check_snapshot_and_checkpoint")
            break
    return problems
