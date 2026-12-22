"""One bounded child per import. No server settings, sockets or credentials."""
import json
import subprocess
import sys
from pathlib import Path
from time import monotonic

import psutil
from pilot import finance

ROOT = Path(__file__).resolve().parents[1]
MEMORY = 256 * 1024 * 1024
SECONDS = 8


def parse(raw, extension):
    if extension not in ("csv", "xlsx") or len(raw) > finance.MAX_BYTES:
        raise finance.Hold(finance.FORMAT)
    command = [sys.executable, "-IB", str(ROOT / "enterprise/parse_child.py"), extension]
    if sys.platform == "darwin":
        command = ["/usr/bin/sandbox-exec", "-D", f"PRIVATE={ROOT / 'private'}",
                   "-p", '(version 1)(allow default)(deny network*)(deny file-write*)'
                         '(deny file-read* (subpath (param "PRIVATE")))', *command]
    elif sys.platform != "linux":
        raise RuntimeError("No parser isolation available")
    deadline = monotonic() + SECONDS
    with subprocess.Popen(command, env={}, cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        try:
            process = psutil.Process(child.pid)
            while True:
                try:
                    output, _ = child.communicate(raw, timeout=0.05)
                    break
                except subprocess.TimeoutExpired:
                    raw = None  # communicate continues the original pipe write
                    if monotonic() >= deadline or process.memory_info().rss > MEMORY:
                        raise finance.Hold("The file exceeded the processing limit. Export fewer rows.")
        except psutil.NoSuchProcess:
            raise RuntimeError("Parser stopped") from None
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    if child.returncode != 0 or len(output) > 2_000_000:
        raise RuntimeError("Parser unavailable")
    try:
        result = json.loads(output)
    except ValueError:
        raise RuntimeError("Unreadable parser response") from None
    if "hold" in result:
        raise finance.Hold(result["hold"])
    return result["data"]
