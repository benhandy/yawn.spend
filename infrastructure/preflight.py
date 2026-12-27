"""Review proposed per-process settings offline. Never start services or emit input values."""
import argparse
import json
from pathlib import Path
import sys

from cryptography.fernet import Fernet

from enterprise import hosted
from .plan import roles


DATABASE = {"YAWN_ENV", "YAWN_DB_HOST", "YAWN_DB_NAME", "YAWN_DB_CA_FILE"}
MIGRATION = DATABASE | {"YAWN_DB_USER", "YAWN_DB_PASSWORD_FILE"}
RUNTIME = MIGRATION | {"YAWN_APP_ORIGIN", "YAWN_SECRET_KEY_FILE", "YAWN_IMPORT_KEY_FILE"}
FIELDS = {
    "site": {"YAWN_SITE_PROFILE", "YAWN_SITE_ORIGIN", "YAWN_APP_ORIGIN"},
    "web": RUNTIME,
    "worker": RUNTIME,
    "migration": MIGRATION,
}


def unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate setting")
    return values


def read(path):
    groups = json.loads(hosted.read_mount(path.absolute(), private=False), object_pairs_hook=unique)
    if not isinstance(groups, dict) or groups.keys() != FIELDS.keys():
        raise ValueError("Expected one profile per process")
    for name, keys in FIELDS.items():
        profile = groups[name]
        if (not isinstance(profile, dict) or profile.keys() != keys
                or not all(isinstance(item, str) and item for item in profile.values())):
            raise ValueError("Unexpected process settings")
    return groups


def boundaries(target, groups):
    site, web, migration = groups["site"], groups["web"], groups["migration"]
    if web != groups["worker"] or site["YAWN_APP_ORIGIN"] != web["YAWN_APP_ORIGIN"]:
        raise ValueError("Mismatched runtime or sign-in destination")
    if any(web[name] != migration[name] for name in DATABASE):
        raise ValueError("Mismatched database or trust settings")
    if any(groups[name]["YAWN_DB_USER"] != role for name, role in roles(target).items()):
        raise ValueError("Incorrect database role for target")


def credentials(groups):
    # Inspect the proposed plaintext only in this offline operator process.
    # Never hand migration credentials to Django or share them with a runtime.
    web = groups["web"].copy()
    ingestion = hosted.mounted_secret(web, "YAWN_IMPORT_KEY_FILE")
    Fernet(ingestion)
    del web["YAWN_IMPORT_KEY_FILE"]
    options = hosted.profile(web | groups["site"])
    migration = hosted.mounted_secret(groups["migration"], "YAWN_DB_PASSWORD_FILE")
    runtime = options["DATABASES"]["default"]["PASSWORD"]
    if len({migration, runtime, ingestion, options["SECRET_KEY"]}) != 4:
        raise ValueError("Reused credential")
    return options


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("staging", "production"))
    parser.add_argument("settings", type=Path)
    args = parser.parse_args()
    report = dict(target=args.target, hosting_enabled=False)
    try:
        check = "process_fields"
        groups = read(args.settings)
        check = "roles_and_destinations"
        boundaries(args.target, groups)
        check = "credentials_and_trust"
        options = credentials(groups)
        check = "django_deployment"
        warnings = hosted.deployment_checks(options)
    except Exception:
        # Even file, JSON and framework errors can disclose operator inputs.
        print(json.dumps(report | dict(event="configuration_refused", check=check)))
        return 1
    print(json.dumps(report | dict(event="offline_configuration_checked", warnings=warnings)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
