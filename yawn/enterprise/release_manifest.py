"""Inventory committed bytes and declared package locks, without inspecting runtime state."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[2]
LOCKS = {
    "yawn/enterprise/requirements-3.13.lock": "team",
    "yawn/enterprise/runtime.lock": "loopback-server",
    "yawn/enterprise/demo.lock": "demo",
    "yawn/pilot/requirements.txt": "pilot",
    "yawn/research/requirements.txt": "research",
    "yawn/browserdesk/package-lock.json": "offline-build",
    "yawn/evaluation/identity/package-lock.json": "identity-verification",
}
EXCLUDE = {".git", ".venv", "private", ".yawn-demo", ".stage-tools", "node_modules", "reports"}


def require(value):
    if not value:
        raise ValueError("Release tree, package pins or archive differs from the expected format")


def validate_path(name):
    path = PurePosixPath(name)
    require(bool(name) and not path.is_absolute() and str(path) == name and ".." not in path.parts
            and "\\" not in name and name.isprintable() and not EXCLUDE.intersection(path.parts)
            and not path.name.startswith(".env") and path.suffix.lower() not in
            {".pem", ".key", ".log", ".db", ".sqlite", ".sqlite3", ".backup", ".p12"})


def package_inventory(path, raw):
    scope = LOCKS[path]
    if path.endswith(".json"):
        lock = json.loads(raw)
        require(lock["lockfileVersion"] == 3)
        packages = lock["packages"]
        direct = set(packages[""].get("dependencies", {})) | set(packages[""].get("devDependencies", {}))
        for location, package in sorted(packages.items()):
            if not location:
                continue
            name = location.rsplit("node_modules/", 1)[-1]
            require(location.startswith("node_modules/") and re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", name)
                    and re.fullmatch(r"[\w.+-]+", package["version"])
                    and re.fullmatch(r"sha512-[A-Za-z0-9+/=]+", package["integrity"]))
            yield dict(scope=scope, source=path, ecosystem="npm", name=name,
                       version=package["version"], integrity=package["integrity"],
                       direct=location == "node_modules/" + name and name in direct)
        return
    for line in raw.decode().replace("\\\n", " ").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        pinned, *hashes = line.split("--hash=sha256:")
        requirement, _, conditional = pinned.partition(";")
        name, sep, version = requirement.strip().partition("==")
        digests = [h.strip() for h in hashes]
        require(sep and re.fullmatch(r"[\w.-]+", name) and re.fullmatch(r"[\w.+-]+", version)
                and digests and all(re.fullmatch("[0-9a-f]{64}", h) for h in digests)
                and (not conditional or re.fullmatch(r'python_version < "[0-9.]+"', conditional.strip())))
        yield dict(scope=scope, source=path, ecosystem="pypi", name=name, version=version,
                   sha256=sorted(digests), marker=conditional.strip() or None)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def inventory():
    commit = git("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    files, components, runtime = {}, [], {}
    listing = git("ls-tree", "-rz", commit).split(b"\x00")
    # Inspect immutable Git blobs only. Never traverse or hash the working directory.
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=REPO,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        try:
            for entry in listing:
                if not entry:
                    continue
                spec, raw_name = entry.split(b"\t", 1)
                mode, kind, blob = spec.split()
                name = raw_name.decode()
                validate_path(name)
                require(kind == b"blob" and mode in (b"100644", b"100755"))
                process.stdin.write(blob + b"\n")
                process.stdin.flush()
                oid, kind, size = process.stdout.readline().split()
                require(oid == blob and kind == b"blob" and int(size) <= 128 * 2**20)
                body = process.stdout.read(int(size))
                require(len(body) == int(size) and process.stdout.read(1) == b"\n")
                files[name] = dict(sha256=sha256(body).hexdigest(), bytes=len(body), mode=mode.decode())
                if name == "yawn/enterprise/requirements.txt":
                    for row in body.decode().splitlines():
                        if row.strip() and not row.startswith("#"):
                            package, sep, version = row.partition("==")
                            require(sep and package not in runtime)
                            runtime[package.split("[")[0]] = version
                if name in LOCKS:
                    components.extend(package_inventory(name, body))
        finally:
            process.stdin.close()
        require(process.wait() == 0)
    require(set(LOCKS).difference({"yawn/evaluation/identity/package-lock.json"}) <= files.keys())
    require(runtime and runtime.items() <= {(row["name"], row["version"]) for row in components
                                            if row["scope"] == "team"})
    return dict(version=1, commit=commit, files=files, components=components,
                scope="Git HEAD and listed Python and npm locks. Host tools, browsers, images and installed state excluded.")


def verify_zip(path, manifest, prefix):
    # No archive member is extracted. Reject duplicates, unknown paths, links and extra files.
    expected = {prefix + name: info for name, info in manifest["files"].items()}
    directories = {str(parent) + "/" for name in expected for parent in PurePosixPath(name).parents}
    seen = set()
    with ZipFile(path) as archive:
        require(archive.comment == manifest["commit"].encode("ascii"))
        for entry in archive.infolist():
            name = entry.filename
            require(name == entry.orig_filename and name not in seen and not stat.S_ISLNK(entry.external_attr >> 16))
            seen.add(name)
            if entry.is_dir():
                require(name in directories and entry.file_size == 0)
                continue
            expected_file = expected.pop(name, None)
            require(expected_file and entry.file_size == expected_file["bytes"])
            mode = entry.external_attr >> 16
            require(mode == 0 or stat.S_ISREG(mode))
            require(bool(mode & 0o111) == (expected_file["mode"] == "100755"))
            require(sha256(archive.read(entry)).hexdigest() == expected_file["sha256"])
    require(not expected)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", type=Path, help="Verify a previously generated manifest against HEAD")
    cli.add_argument("--verify-zip", type=Path, help="Check a git archive ZIP against HEAD")
    cli.add_argument("--prefix", default="yawn.spend/", help="Archive prefix including final slash")
    opts = cli.parse_args()
    manifest = inventory()
    raw = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    if opts.verify_zip:
        if opts.prefix:
            validate_path(opts.prefix.removesuffix("/"))
            require(opts.prefix.endswith("/"))
        verify_zip(opts.verify_zip, manifest, opts.prefix)
    if opts.check:
        require(opts.check.read_bytes() == raw.encode())
        print(json.dumps(dict(revision=manifest["commit"], files=len(manifest["files"]),
                              scoped_pins=len(manifest["components"]), source_zip_checked=bool(opts.verify_zip))))
    else:
        sys.stdout.write(raw)


if __name__ == "__main__":
    main()
