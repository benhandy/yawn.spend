"""Local, verify-only recovery with no application directory or database."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from cryptography.fernet import Fernet, MultiFernet
import django
from django.conf import settings

from .profile import application_settings
from .recovery import CUSTODY, materials, private_roots, require, verify


def configure(root):
    # No socket metadata, web signing key, identity settings, or fallback ledger.
    profile = application_settings()
    profile.update(STATE=root, RECEIPT_FILE=os.environ["YAWN_RECEIPTS_FILE"],
                   DATABASES={"default": dict(ENGINE="django.db.backends.postgresql",
                                              HOST=str(root / "absent"), PORT=5432,
                                              NAME="spend", USER="reader_writer")})
    settings.configure(**profile)
    django.setup()


def write_new(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def rotate_copy(reference, original, destinations):
    """Rewrap one verified pair. The original stays intact, including its clock."""
    key, sealed, checkpoint = original
    archives, keys, controls = destinations
    require(all(not any(path.iterdir()) for path in destinations), "Empty rotation roots required")
    new = Fernet.generate_key()
    cipher = MultiFernet([Fernet(new), Fernet(key)])
    rotated = cipher.rotate(sealed), cipher.rotate(checkpoint)
    write_new(keys / "recovery.key", new)
    write_new(archives / f"{reference}.backup", rotated[0])
    write_new(controls / "current", rotated[1])


def drill(reference, rotate_to):
    from .retention import receipt_path

    excluded = [settings.STATE.resolve(), receipt_path().parent]
    sources = private_roots([os.environ[k] for k in CUSTODY], excluded)
    if not rotate_to:
        return verify(reference)
    destinations = private_roots(rotate_to, excluded + list(sources))
    original = materials(reference)
    before = verify(reference)
    require(materials(reference) == original, "Recovery inputs changed")
    rotate_copy(reference, original, destinations)
    try:
        os.environ.update(dict(zip(CUSTODY, map(str, destinations))))
        result = verify(reference)
    finally:
        os.environ.update(dict(zip(CUSTODY, map(str, sources))))
    require(materials(reference) == original and all(result[k] == before[k] for k in
            ("matched_periods", "matched_audit_events", "deletion_replay", "promoted", "monthly")), "Reconcile source and copy")
    return dict(result, rotated=True, original_restore_seconds=before["restore_seconds"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=UUID)
    parser.add_argument("--rotate-to", nargs=3, metavar=("ARCHIVES", "KEYS", "CHECKPOINTS"))
    opts = parser.parse_args()
    if os.getenv("YAWN_ENV", "local") != "local" or os.getenv("DJANGO_SETTINGS_MODULE"):
        parser.error("Local standalone verifier only")
    os.umask(0o077)
    with TemporaryDirectory() as folder:
        configure(Path(folder))
        print(json.dumps(drill(opts.reference, opts.rotate_to)))


if __name__ == "__main__":
    main()
