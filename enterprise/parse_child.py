"""Isolated executable. Only read the input pipe after installing all limits."""
import ctypes
import errno
import json
import os
from pathlib import Path
import resource
import sys


def deny_network():
    # No inherited endpoints (Popen close_fds), no new sockets.
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ctypes.c_void_p
    ctx = ctypes.c_void_p(lib.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError
    try:
        for name in (b"socket", b"socketpair", b"io_uring_setup", b"execve", b"execveat",
                     b"clone"):
            number = lib.seccomp_syscall_resolve_name(name)
            if number < 0 or lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, number, 0):
                raise RuntimeError
        if lib.seccomp_load(ctx):
            raise RuntimeError
    finally:
        lib.seccomp_release(ctx)


def main():
    large = sys.argv[1] in ("full", "delivery")
    local = sys.argv[1] == "delivery"
    resource.setrlimit(resource.RLIMIT_CPU, (45, 46) if local else (18, 19) if large else (4, 5))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2,) * 2)
        deny_network()
    elif sys.platform != "darwin":
        raise RuntimeError
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from pilot import finance
    raw = None if large else sys.stdin.buffer.read(finance.MAX_BYTES + 1)
    try:
        if large:
            from enterprise.full_bill import stream
            try:
                data = stream(sys.stdin.buffer, os.environ.pop("UPLOAD_LEAF", "report.csv"), local=local)
            except ValueError as exc:
                raise finance.Hold(str(exc)) from None
        elif sys.argv[1] in ("aws-summary", "azure-summary"):
            from hashlib import sha256
            from enterprise.delivery import invoice_bytes
            from enterprise.invoice_math import read
            from enterprise.provider_cost import parse
            try:
                response = invoice_bytes(raw)
                if sys.argv[1] == "aws-summary":
                    data = read(response)
                else:
                    result = parse(response)
                    if "doc" not in result:
                        raise ValueError("Choose an Azure Invoices Get response.")
                    data = result["doc"]
                if response is not raw:
                    data["gzip_digest"] = sha256(raw).hexdigest()
            except ValueError as exc:
                raise finance.Hold(str(exc)) from None
        elif sys.argv[1] == "csv":
            from enterprise.service_statement import read
            data = read(raw)
        elif sys.argv[1] in ("cost", "pdf", "json", "provider"):
            from enterprise.native_cost import project
            from enterprise.invoice_math import read
            from enterprise.invoice_pdf import locate
            from enterprise.provider_cost import parse
            try:
                data = {"provider": parse, "cost": project, "json": read, "pdf": locate}[sys.argv[1]](raw)
            except ValueError as exc:
                raise finance.Hold(str(exc)) from None
        else:
            data = finance.parse(raw, sys.argv[1])
        print(json.dumps({"data": data}))
    except finance.Hold as error:
        if "Duplicate charge." in str(error):
            from enterprise import duplicates
            try:
                case = duplicates.inspect(raw, sys.argv[1])
            except (ValueError, IndexError):
                case = None
            if case:
                print(json.dumps({"repeat": case}))
                return
            print(json.dumps({"hold": "Duplicate charge. Check every posting against the ledger. "
                              "For larger groups use the original export with a matching printed Total. "
                              "Keep the hold if any reference is missing."}))
            return
        print(json.dumps({"hold": str(error)}))


if __name__ == "__main__":
    main()
