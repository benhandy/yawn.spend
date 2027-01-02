"""One bounded child per import. No server settings, sockets or credentials."""
import json
import subprocess
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, wait
from time import monotonic

import psutil
from pilot import finance

ROOT = Path(__file__).resolve().parents[1]
MEMORY = 256 * 1024 * 1024
SECONDS = 8


def parse(raw, extension):
    if extension not in ("csv", "xlsx") or len(raw) > finance.MAX_BYTES:
        raise finance.Hold(finance.FORMAT)
    return _child(raw, extension)


def cost(raw):
    if len(raw) > finance.MAX_BYTES:
        raise finance.Hold("Choose an export up to 1 MB.")
    return _child(raw, "cost")


def invoice(raw, extension):
    if extension not in ("pdf", "json") or len(raw) > finance.MAX_BYTES:
        raise finance.Hold("Choose one invoice JSON or text PDF up to 1 MB.")
    return _child(raw, extension)


def _child(raw, extension, *, name=None):
    command = [sys.executable, "-IB", str(ROOT / "enterprise/parse_child.py"), extension]
    if sys.platform == "darwin":
        command = ["/usr/bin/sandbox-exec", "-D", f"PRIVATE={ROOT / 'private'}",
                   "-D", f"DEMO_PRIVATE={ROOT.parent / 'private'}",
                   "-p", '(version 1)(allow default)(deny network*)(deny file-write*)'
                         '(deny file-read* (subpath (param "PRIVATE")) (subpath (param "DEMO_PRIVATE")))', *command]
    elif sys.platform != "linux":
        raise RuntimeError("No parser isolation available")
    large = extension in ("full", "delivery")
    deadline = monotonic() + (105 if extension == "delivery" else 25 if large else SECONDS)
    if large:
        raw.seek(0)
    with subprocess.Popen(command, env={"UPLOAD_LEAF": name} if name else {}, cwd=ROOT, stdin=raw if large else subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        # One continuous pipe transfer. Restarting communicate after a timeout
        # can strand a partially written CSV larger than the OS pipe buffer.
        with ThreadPoolExecutor(max_workers=1) as pool:
            transfer = pool.submit(child.communicate, None if large else raw)
            try:
                process = psutil.Process(child.pid)
                while not wait([transfer], timeout=0.05).done:
                    if monotonic() >= deadline or process.memory_info().rss > MEMORY:
                        raise finance.Hold("Processing limit exceeded. Keep the original intact and use a larger review environment.")
            except psutil.NoSuchProcess:
                pass  # The transfer thread reaped the child between samples.
            finally:
                if not transfer.done() and child.poll() is None:
                    child.kill()
            output, _ = transfer.result()
    if child.returncode != 0 or len(output) > (32_000_000 if extension == "delivery" else 10_000_000 if large else 2_000_000):
        raise RuntimeError("Parser unavailable")
    try:
        result = json.loads(output)
    except ValueError:
        raise RuntimeError("Unreadable parser response") from None
    if "repeat" in result:
        from .duplicates import Repeated
        raise Repeated(result["repeat"])
    if "hold" in result:
        raise finance.Hold(result["hold"])
    return result["data"]


def provider(raw):
    if len(raw) > finance.MAX_BYTES:
        raise finance.Hold("Choose one uncompressed provider export up to 1 MB.")
    return _child(raw, "provider")


def full(upload, *, local=False):
    from .full_bill import MAX_FILE
    if not upload or upload.size > MAX_FILE:
        raise finance.Hold("Use one original delivery up to 160 MB.")
    # The original leaf name matters for recognizing orphaned partitions.
    name = Path(str(getattr(upload, "name", "report.csv"))).name
    return _child(upload, "delivery" if local else "full", name=name)


def full_invoice(raw, provider):
    if provider not in ("Azure", "AWS") or not 0 < len(raw) <= 200_000:
        raise finance.Hold("Use one supported invoice summary up to 200 KB.")
    return _child(raw, provider.lower()+"-summary")
