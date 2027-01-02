"""Own exactly one demo postmaster. Parent exit closes the only pipe writer."""
import os
from pathlib import Path
import select
import signal
import subprocess
import sys


def main():
    _, lock, tools, data, socket = sys.argv
    # The guard keeps the checkout lock until PostgreSQL has exited, including
    # after a launcher crash. Neither the lock nor the pipe reaches postgres.
    os.set_inheritable(int(lock), False)
    with subprocess.Popen([Path(tools) / "postgres", "-D", data, "-k", socket, "-h", "",
                           "-p", "5432", "-c", "log_min_messages=panic",
                           "-c", "log_min_error_statement=panic"], stdin=subprocess.DEVNULL) as db:
        while db.poll() is None:
            if select.select([sys.stdin], [], [], .5)[0]:
                db.send_signal(signal.SIGINT)  # Fast shutdown, never signal a PID read from disk.
                break
        status = db.wait()
    try:
        Path(socket).rmdir()
    except OSError:
        pass  # Never sweep unknown files.
    return status


if __name__ == "__main__":
    sys.exit(main())
