"""Deliver one finished fictional CSV to the local staging worker. Key on stdin."""
import argparse
import os
from pathlib import Path
import sys

from .publish import read_finished


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("sequence", type=int)
    args = parser.parse_args()
    try:
        from .stage_settings import setup
        setup()
        from . import inbox, retention
        retention.check()
        if args.export.suffix.lower() != ".csv" or sys.stdin.isatty():
            raise ValueError
        token = sys.stdin.buffer.read(128).decode("ascii").strip()
        queued = inbox.publish(token, read_finished(args.export), args.sequence)
    except Exception:
        # Paths, credentials, parser internals and database errors stay private.
        parser.exit(1, "Delivery refused. Check the stage, key, sequence, pending review and finished CSV.\n")
    print("Queued for validation." if queued else "Already delivered. Check the budget for its outcome.")


if __name__ == "__main__":
    main()
