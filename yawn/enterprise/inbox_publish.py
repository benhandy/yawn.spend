"""Deliver one finished fictional CSV to the local staging worker. Key on stdin."""
import argparse
import os
from pathlib import Path
import sys
import time

from .publish import folder, read_finished


def poll(directory, token):
    from . import inbox, retention
    retention.check()
    sequence = inbox.next_sequence(token)
    if sequence is None:
        return "review"
    with folder(directory) as root:
        try:
            raw = read_finished(f"{sequence}.csv", directory=root)
        except FileNotFoundError:
            return "waiting"
    # No workspace lock during file I/O. Repeat all checks at publication.
    return "queued" if inbox.publish(token, raw, sequence) else "duplicate"


def follow(directory, token):
    from .inbox import Suspended
    from django.db import OperationalError, connections
    from django.core.exceptions import PermissionDenied
    failures = 0
    previous = None
    while True:
        try:
            status = poll(directory, token)
        except Suspended:
            failures = 0
            status = "paused"
        except PermissionDenied:
            raise
        except (OSError, OperationalError, ValueError):
            failures += 1
            if failures >= 5:
                raise
            status = "retry"
        else:
            failures = 0
        finally:
            connections.close_all()
        if status != previous or status == "queued":
            print({"queued": "Queued for validation.", "waiting": "Waiting for the next complete export.",
                   "paused": "Paused. Waiting for the owner to resume. Keep this relay running.",
                   "review": "Waiting for processing or review.", "duplicate": "Already delivered.",
                   "retry": "Check storage and the next file. Retry scheduled."}[status], flush=True)
            previous = status
        time.sleep(60 * 2 ** max(0, failures-1))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("sequence", type=int, nargs="?")
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    try:
        from .stage_settings import setup
        setup()
        from . import inbox, retention
        if sys.stdin.isatty():
            raise ValueError
        token = sys.stdin.buffer.read(128).decode("ascii").strip()
        if args.follow and args.sequence is None:
            return follow(args.export, token)
        retention.check()
        if args.follow or args.export.suffix.lower() != ".csv":
            raise ValueError
        queued = inbox.publish(token, read_finished(args.export), args.sequence)
    except Exception:
        # Paths, credentials, parser internals and database errors stay private.
        parser.exit(1, "Delivery refused. Check the stage, key, sequence, pending review and finished CSV.\n")
    print("Queued for validation." if queued else "Already delivered. Check the budget for its outcome.")


if __name__ == "__main__":
    main()
