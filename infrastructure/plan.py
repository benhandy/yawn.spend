"""Compile a non-serving release bundle. Stdout is safe to inspect, no cloud client."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

DIGEST = re.compile(r"sha256:[a-f0-9]{64}")


def assets(folder):
    from public.build import ALLOW

    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Provide an independent static build")
    files = {}
    for item in sorted(folder.rglob("*")):
        name = item.relative_to(folder).as_posix()
        if item.is_symlink() or name not in ALLOW | {"home"}:
            raise ValueError("Unexpected public asset")
        if item.is_file():
            files[name] = sha256(item.read_bytes()).hexdigest()
    if set(files) != ALLOW:
        raise ValueError("Incomplete public build")
    return files


def roles(target):
    if target not in {"staging", "production"}:
        raise ValueError("Explicit target required")
    prefix = "spend_" + target
    return {"web": prefix + "_runtime", "worker": prefix + "_runtime", "migration": prefix + "_migrate"}


def plan(target, private_digest, files):
    principals = roles(target)
    if not DIGEST.fullmatch(private_digest):
        raise ValueError("Immutable image digest required")
    stage = target == "staging"
    prefix = "spend_" + target
    services = {}
    for component in ("web", "worker", "migration"):
        ddl = component == "migration"
        services[component] = dict(
            image=private_digest, replicas=1 if stage or component != "web" else 2,
            execution="one-shot" if ddl else "supervised", role=principals[component],
            ingress="private gateway only" if component == "web" else "none",
            mounts=["database_ca", "migration_password"] if ddl else
                   ["database_ca", "runtime_password", "signing_key", "import_key", "receipt_service"],
            memory_mib=1024, cpu=1, stop_seconds=45, privileged=False, writable_root=False)
    return dict(target=target, enabled=False, release_version=1, secret_namespace=prefix,
                public_assets=files, services=services,
                database=dict(network="private", sslmode="verify-full", standby=not stage,
                              session_pooling=True, runtime_ddl=False, forced_rls=True),
                jobs=dict(scheduler="worker", lease="postgres-session", heartbeat_seconds=30),
                identity=dict(registration="closed", require_mfa=True, protocol="oidc-code-pkce"),
                checks=dict(live="/health/live/", ready="/health/ready/", access="internal"),
                notifications="disabled", storage=dict(queue="postgresql", object_limit_bytes=65536,
                    expiry_hours=48, custody=["archive", "key", "checkpoint", "deletion_ledger"]),
                blockers=["regional network and gateway", "managed issuer and revocation",
                          "independent ledger service", "custody and restored data exercise",
                          "hosted settings and process entrypoint", "ingress and egress review", "owner approval"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", choices=("staging", "production"))
    cli.add_argument("image_digest")
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    print(json.dumps(plan(args.target, args.image_digest, assets(args.directory)), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
