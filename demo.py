"""One command, local fictional data only. See docs/demo.md."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
APP = ROOT / "yawn"
CACHE = ROOT / ".yawn-demo"
STATE = ROOT / "private/team-demo"
LOCK = APP / "enterprise/demo.lock"
VERSION = "18.7.0"
BUNDLES = {
    ("Darwin", "arm64"): ("darwin-arm64v8", "42b3812af4fd991ba3b06378590069b082a5912c77ee35b54b25800fcfc52af1"),
    ("Linux", "x86_64"): ("linux-amd64", "10a1954a80519c634b59a9c452c3a4c5ea24c409fa0a65ba28b76f36157edecc"),
}
TOUR = "For the read-only example, run python3 demo.py --tour."
MARK = "yawn.spend local demonstration v1\n"


def say(message):
    print(message, flush=True)


def owned(path):
    """Never adopt a pre-existing directory or follow a redirected root."""
    if path.resolve() != path or path.is_symlink():
        sys.exit(f"Refusing a redirected demo location: {path}")
    marker = path / ".demo"
    if not path.exists():
        return False
    if (not path.is_dir() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077
            or marker.is_symlink() or not marker.is_file() or marker.read_text() != MARK):
        sys.exit(f"Unrecognized demo directory. Left untouched: {path}")
    return True


def create(path):
    if not owned(path):
        path.parent.mkdir(mode=0o700, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            directory = Path(tmp) / "new"
            directory.mkdir(mode=0o700)
            (directory / ".demo").write_text(MARK)
            directory.rename(path)


def install_db(arch, digest):
    import tarfile

    path = CACHE / ("postgres-" + digest[:12])
    if owned(path):
        return path
    say("Downloading PostgreSQL for this checkout and checking its SHA-256…")
    name = "embedded-postgres-binaries-" + arch
    url = f"https://repo.maven.apache.org/maven2/io/zonky/test/postgres/{name}/{VERSION}/{name}-{VERSION}.jar"
    with urllib.request.urlopen(url, timeout=35) as response:
        data = response.read(80 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit("PostgreSQL download did not match the release checksum. Nothing was installed.")
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp, zipfile.ZipFile(io.BytesIO(data)) as archive:
        target = Path(tmp) / "postgres"
        create(target)
        member, = [n for n in archive.namelist() if n.endswith(".txz")]
        with archive.open(member) as src, tarfile.open(fileobj=src, mode="r|xz") as tar:
            tar.extractall(target, filter="data")
        subprocess.run([target / "bin/postgres", "--version"], stdout=subprocess.DEVNULL, check=True)
        target.rename(path)
    return path


def install_python():
    import venv

    tag = hashlib.sha256(LOCK.read_bytes() + os.fsencode(sys._base_executable)
                         + sys.version.encode()).hexdigest()[:12]
    path = CACHE / ("python-" + tag)
    python = path / "bin/python"
    if owned(path) and (path / "complete").is_file() and python.is_file():
        return python
    if path.exists():
        shutil.rmtree(path)
    say("Preparing the demo’s Python environment and checking pinned packages…")
    create(path)
    venv.create(path, with_pip=True, symlinks=True)
    subprocess.run([python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                    "install", "--quiet", "--only-binary=:all:", "--require-hashes",
                    "--no-cache-dir", "-r", LOCK], check=True)
    (path / "complete").touch()
    return python


def show(url, browser, started):
    say(f"Ready in {time.monotonic()-started:.1f}s · {url}\nFictional data only. Press Ctrl+C to stop.")
    if browser:
        import webbrowser
        try:
            opened = webbrowser.open(url)
        except (webbrowser.Error, OSError):
            opened = False
        if not opened:
            say("Open the link above in a browser on this computer.")


def tour(browser, started):
    from public.demo import contents, verify
    from public.serve import Demo, preview

    site = "https://demo.studio.test"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "home").mkdir()
        for name, data in contents(site).items():
            (root / name).write_bytes(data)
        verify(root, site)
        with preview(0, root, Demo) as server:
            show(f"http://127.0.0.1:{server.server_port}/review", browser, started)
            server.serve_forever()


def main():
    started = time.monotonic()
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--no-browser", action="store_true", help="print the local address only")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--study", action="store_true", help="isolated study checkout with prior Aster bill only")
    mode.add_argument("--tour", action="store_true", help="read-only financial review, no setup")
    mode.add_argument("--reset", action="store_true", help="erase only this demo’s data and exit")
    mode.add_argument("--clean", action="store_true", help="erase this demo’s data and runtime and exit")
    args = cli.parse_args()
    if os.getenv("YAWN_ENV", "local") != "local" or "YAWN_RUNTIME" in os.environ or "DJANGO_SETTINGS_MODULE" in os.environ:
        sys.exit("Demo disabled outside an unconfigured local shell.")
    os.chdir(APP)
    sys.path.insert(0, str(APP))
    os.umask(0o077)
    if args.tour:
        return tour(not args.no_browser, started)
    bundle = BUNDLES.get((platform.system(), platform.machine()))
    if not bundle or "t" in getattr(sys, "abiflags", "") or platform.python_implementation() != "CPython" or not (3, 11) <= sys.version_info[:2] <= (3, 14):
        sys.exit("Full demo needs CPython 3.11–3.14 on Apple silicon or x86-64 Linux. " + TOUR)
    if os.getuid() == 0:
        sys.exit("Run the demo as a regular user, without sudo.")
    import fcntl
    fd = os.open(ROOT, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("This checkout already has a demo running. Stop it with Ctrl+C first.")
    has_data = owned(STATE)
    has_cache = owned(CACHE)
    if has_data and ((STATE / "db").is_symlink() or (STATE / "db/postmaster.pid").exists()):
        sys.exit("The demo database may still be running. See docs/demo.md before restarting.")
    if args.clean or args.reset:
        if has_data:
            shutil.rmtree(STATE)
        if args.clean and has_cache:
            shutil.rmtree(CACHE)
        say("Demo cleared. Run python3 demo.py to start again.")
        return
    if has_data and (STATE / "study-mode").is_file() != args.study:
        sys.exit("Different demo mode in this checkout. Use a fresh checkout for each study arm.")
    if sys.platform == "linux":
        import ctypes
        try:
            ctypes.CDLL("libseccomp.so.2")
        except OSError:
            sys.exit("The full demo needs libseccomp.so.2 for isolated imports. " + TOUR)
    elif not Path("/usr/bin/sandbox-exec").is_file():
        sys.exit("This Mac lacks the required import sandbox. " + TOUR)
    if not hasattr(__import__("tarfile"), "data_filter"):
        sys.exit("Update Python to a current patch release for safe archive extraction. " + TOUR)
    for key in list(os.environ):
        if key.startswith(("PG", "YAWN_", "PIP_", "PYTHON", "DJANGO_")):
            del os.environ[key]
    os.environ["PIP_CONFIG_FILE"] = os.devnull
    say("yawn.spend · Local team demo")
    create(CACHE)
    python = install_python()
    db = install_db(*bundle)
    create(STATE)
    if args.study and not has_data:
        (STATE / "study-mode").touch(exist_ok=False)
    # Keep the checkout lock through exec, never in PostgreSQL or parser children.
    os.set_inheritable(fd, True)
    boot = "import sys;sys.path[:0]=sys.argv[1:3];del sys.argv[1:3];from enterprise.demo_runtime import run;run()"
    os.execv(python, [str(python), "-I", "-c", boot, str(APP), str(ROOT), str(fd), str(db),
                      str(started), str(int(not args.no_browser))])


if __name__ == "__main__":
    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        main()
    except KeyboardInterrupt:
        say("Stopped.")
    except (OSError, ImportError, subprocess.CalledProcessError, ValueError) as error:
        sys.exit(f"Setup stopped ({error}). Check your connection, Python venv and available disk space. "
                 "Retry python3 demo.py. " + TOUR)
