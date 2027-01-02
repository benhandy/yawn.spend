"""Reconcile separately held supplier files, control register and optional owner export.

No network, database, file extraction, or claim of supplier authentication.
See docs/billing/supplier-cycle.md for the independent custody assumptions.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import stat
import tempfile

from . import delivery_files, full_history, parser
from .full_bill import MAX_FILE
from .invoice_math import invalid_number, unique


class Hold(ValueError):
    """Only these fixed messages may reach the terminal."""


def require(ok, message):
    if not ok:
        raise Hold(message)


def loads(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=invalid_number, parse_float=invalid_number)


def canonical(value):
    # JSON type as well as value matters. In Python True == 1.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


@contextmanager
def regular(path, cap, *, parent=None):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags, dir_fd=parent), "rb") as f:
        item = os.fstat(f.fileno())
        require(stat.S_ISREG(item.st_mode) and 0 < item.st_size <= cap,
                "Check file type and size. Supply ordinary nonempty files within the documented limits.")
        yield f, item.st_size
        latest = os.fstat(f.fileno())
        require((latest.st_size, latest.st_mtime_ns, latest.st_ctime_ns) ==
                (item.st_size, item.st_mtime_ns, item.st_ctime_ns),
                "A source changed during inspection. Retry with stable copies.")


def sources(folder):
    """Take a single bounded snapshot and pass exactly those bytes to the parser."""
    with tempfile.TemporaryFile() as transfer:
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            with os.scandir(fd) as listing:
                names = []
                for item in listing:
                    require(len(names) < delivery_files.MAX_PARTS + 2 and item.is_file(follow_symlinks=False),
                            "Use a dedicated folder with only the original cost files and invoice.")
                    names.append(delivery_files.safe(item.name))
            require(len(names) >= 2, "Include a complete cost export and the corresponding invoice.")
            # Hash the copied bytes, independent of input order or browser framing.
            sizes = {k: os.stat(k, dir_fd=fd, follow_symlinks=False).st_size for k in sorted(names)}
            header = canonical(list(sizes.items())) + b"\n"
            size = len(delivery_files.MAGIC) + len(header) + sum(sizes.values())
            require(len(header) <= 32_000 and size <= MAX_FILE, "The complete selection must fit within 160 MB.")
            transfer.write(delivery_files.MAGIC + header)
            files = {}
            for name, n in sizes.items():
                with regular(name, MAX_FILE, parent=fd) as (stream, length):
                    require(n == length, "A source changed before inspection.")
                    digest = sha256()
                    while n:
                        block = stream.read(min(65536, n))
                        require(block, "A source changed during inspection.")
                        n -= len(block)
                        digest.update(block)
                        transfer.write(block)
                    files[name] = {"bytes": length, "sha256": digest.hexdigest()}
            require(set(os.listdir(fd)) == set(names), "The selection changed during inspection.")
        finally:
            os.close(fd)
        transfer.flush()
        transfer.size = size
        try:
            report = parser.full(transfer, local=True)
        except ValueError:
            raise Hold("Cost or invoice evidence held. Inspect the same files in the local monthly preview.") from None
    require("control" in report, "Include the corresponding supported invoice API response.")
    require(report["end"] < str(datetime.now(timezone.utc).date()), "Wait for the invoice month to end.")
    invoice = report.pop("control")
    pages = report.pop("pages")
    # A legacy CUR without an issuer cannot identify the correct issuing entity.
    require(report["provider"] != "AWS" or report["seller"] == invoice["issuer"],
            "This check requires an AWS invoicing entity on each charge.")
    return report, invoice, pages, files


def observed(report, invoice, files):
    scope = {k: report[k] for k in ("provider", "payer", "profile", "ref", "start", "end", "count")}
    scope.update(issuer=invoice["issuer"], currency="USD", run=(report["manifest"] or {}).get("run"))
    usd = {k: report[k] for k in ("total", "ai", "other", "unknown")}
    usd.update(before_tax=invoice["before"], tax=invoice["tax"], gross=invoice["total"])
    return dict(scope=scope, usd=usd, files=files)


def draft(observation):
    return {"schema": "yawn.supplier-controls.v1", "expected": observation,
            "source": "unreviewed", "provenance_sha256": None,
            "checks": {"delivery_inventory": False, "billing_scope": False, "query_filters": False,
                       "invoice_authority": False, "accounting_basis": False, "independent_totals": False}}


def register_check(observation, register, provenance, pin):
    with regular(register, 256_000) as (stream, size):
        data = stream.read(size + 1)
    require(len(data) == size and sha256(data).hexdigest() == pin,
            "Register pin differs. Confirm the separate control copy.")
    control = loads(data)
    require(control["source"] in ("synthetic", "public-example", "supplier-claimed"),
            "Record the source class and complete an independent review first.")
    expected = draft(observation)
    expected["source"] = control["source"]
    expected["checks"] = dict.fromkeys(expected["checks"], True)
    with regular(provenance, 16_000_000) as (stream, size):
        support = stream.read(size + 1)
    require(len(support) == size, "The provenance record changed.")
    expected["provenance_sha256"] = sha256(support).hexdigest()
    require(expected["provenance_sha256"] not in {v["sha256"] for v in observation["files"].values()},
            "Supply the separate delivery and scope evidence.")
    require(canonical(control) == canonical(expected),
            "Register differs. Check every file, source, control amount, scope and review decision.")
    return dict(sha256=pin, source=control["source"], provenance_sha256=expected["provenance_sha256"])


def series(root, pin):
    """No cross-company netting, no partial output and no skipping an absent month."""
    require(root.is_dir() and not root.is_symlink(), "Choose a regular control folder.")
    with regular(root/"pins.json", 8000) as (stream, size):
        raw = stream.read(size + 1)
    require(len(raw) == size and sha256(raw).hexdigest() == pin,
            "Confirm the independent SHA-256 for the control list.")
    pins = loads(raw)
    require(isinstance(pins, dict) and len(pins) in (12, 24) and
            set(os.listdir(root)) == set(pins) | {"pins.json"},
            "Use one complete year per provider in a dedicated folder.")
    lanes = {}
    receipts = []
    seen = set()
    for name, control in sorted(pins.items()):
        match = re.fullmatch(r"(Azure|AWS)-([0-9]{4})-(0[1-9]|1[0-2])", name)
        require(match, "Use the provider and invoice month for each folder.")
        folder = root/name
        require(not folder.is_symlink() and folder.is_dir() and
                set(os.listdir(folder)) == {"originals", "register.json", "provenance.json"},
                "Use the original folder, control register and provenance for each month.")
        # The directory structure and each approved register have separate pins.
        args = argparse.Namespace(action="check", originals=folder/"originals", register=folder/"register.json",
                                  provenance=folder/"provenance.json", pin=control, records=None)
        try:
            receipt, _ = run(args)
        except Hold as exc:
            raise Hold(f"{name} · {exc}") from None
        require(f'{receipt["provider"]}-{receipt["month"]}' == name, "The register month or provider differs.")
        lane = lanes.setdefault(match[1], [])
        month = int(match[2])*12 + int(match[3])
        require(not lane or (lane[-1][0]+1 == month and lane[-1][1] == receipt["scope_sha256"]),
                f"{name} · Missing month or changed billing scope. Keep provider accounts separate.")
        key = receipt["invoice_identity_sha256"]
        require(key not in seen, f"{name} · Repeated invoice reference. Check all included months.")
        seen.add(key)
        lane.append((month, receipt["scope_sha256"]))
        receipts.append(receipt)
    require(all(len(lane) == 12 for lane in lanes.values()), "Provide 12 consecutive months per provider.")
    return dict(schema="yawn.supplier-year.v1", control_sha256=pin, supplier_assurance="unverified",
                observations=receipts), 3 if any(item["residual_usd"] != "0" for item in receipts) else 0


def run(args):
    if args.action == "series":
        return series(args.root, args.pin)
    report, invoice, pages, files = sources(args.originals)
    expected = observed(report, invoice, files)
    if args.action == "draft":
        return draft(expected), 0
    register = register_check(expected, args.register, args.provenance, args.pin) if args.register else None
    archive = None
    if args.records:
        from .custody_archive import verify
        archive = verify(args.records, args.workspace, args.review, report, invoice, pages)
    gap = full_history.compare_invoice(report, invoice)
    scope = canonical([report["provider"], report["payer"], report["profile"], invoice["issuer"],
                       report["version"], register and register["source"]])
    answer = dict(scope_sha256=sha256(scope).hexdigest(), schema="yawn.supplier-check.v1",
                  invoice_identity_sha256=sha256(scope + canonical(invoice["ref"])).hexdigest(),
                  provider=report["provider"], month=report["start"][:7],
                  rows=report["count"], amounts_usd=expected["usd"], residual_usd=gap,
                  files=len(files), observation_sha256=sha256(canonical(expected)).hexdigest(),
                  register=register, retained_review=archive, supplier_assurance="unverified",
                  arithmetic="agrees" if gap == "0" else "unexplained_difference")
    return answer, 3 if gap != "0" else 0 if register else 4


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="action", required=True)
    modes.add_parser("draft", help="Print a sensitive, unreviewed register template.").add_argument(
        "originals", type=Path)
    year = modes.add_parser("series", help="Compare twelve consecutive monthly registers per provider.")
    year.add_argument("root", type=Path)
    year.add_argument("--pin", required=True, help="Separately held SHA-256 of pins.json.")
    check = modes.add_parser("check", help="Compare cost, invoice and optional outside controls.")
    check.add_argument("originals", type=Path)
    check.add_argument("--register", type=Path, help="Independently reviewed control JSON.")
    check.add_argument("--provenance", type=Path, help="Separate delivery and scope record.")
    check.add_argument("--pin", help="Separately held SHA-256 of the approved register.")
    check.add_argument("--records", type=Path, help="Local owner export ZIP.")
    check.add_argument("--workspace", type=int)
    check.add_argument("--review", type=int)
    args = cli.parse_args(argv)
    if args.action == "check":
        for group in ((args.register, args.provenance, args.pin), (args.records, args.workspace, args.review)):
            if not (all(v is None for v in group) or all(group)):
                cli.error("Supply all three register arguments or all three archive arguments together.")
    try:
        answer, status = run(args)
    except Hold as exc:
        answer, status = {"hold": str(exc)}, 2
    except (ArithmeticError, OSError, RuntimeError, TypeError, ValueError, KeyError, IndexError, AttributeError):
        answer, status = {"hold": "Check input files, format, parser availability and local resource limits."}, 2
    print(json.dumps(answer, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    from .custody import main as command
    raise SystemExit(command())
