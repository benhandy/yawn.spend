"""Run from yawn/. Only an isolated archive is allowed to start or reset."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import time
from urllib.request import urlopen


@contextmanager
def launch(root, env, *args, crash=False, logs=None):
    log = (logs or root) / "launcher.log"
    start = time.monotonic()
    with log.open("w") as output:
        child = sp.Popen([sys.executable, "demo.py", "--no-browser", *args], env=env,
                         cwd=root, stdout=output, stderr=sp.STDOUT)
    try:
        while child.poll() is None and time.monotonic() - start < 240:
            match = re.search(r"http://127\.0\.0\.1:\d+/(demo/|review)", log.read_text())
            if match:
                url = match[0]
                with urlopen(url, timeout=10) as page:
                    assert page.status == 200
                    assert b"Aster Studio" in page.read()
                print(f"{url} rendered in {time.monotonic()-start:.2f}s", flush=True)
                yield url
                break
            time.sleep(.1)
        else:
            raise RuntimeError(log.read_text()[-1800:])
    finally:
        if crash:
            child.kill()
        else:
            child.terminate()
        child.wait(timeout=40)
    expected = -9 if crash else 1 if sys.platform == "win32" else 0  # TerminateProcess on Windows
    assert child.returncode == expected, log.read_text()[-600:]
    if "--tour" in args:
        return
    pid = root / "private/team-demo/db/postmaster.pid"
    for _ in range(100):
        if not pid.exists():
            break
        time.sleep(.1)
    assert not pid.exists()


def exercise(root):
    # No external PostgreSQL tools, virtual environment, Docker or package cache.
    home = root / "home"
    home.mkdir()
    env = dict(HOME=str(home), PATH=str(home), LANG="en_US.UTF-8")
    offline = dict(env, https_proxy="http://127.0.0.1:1", http_proxy="http://127.0.0.1:1")
    def run(*args, config=env, fails=False):
        result = sp.run([sys.executable, "demo.py", "--no-browser", *args], env=config,
                        cwd=root, capture_output=True, text=True, timeout=20)
        assert (result.returncode != 0) == fails, result.stdout + result.stderr
        return result.stderr

    state = root / "private/team-demo"
    cache = root / ".yawn-demo"
    sentinel = root / "private/enterprise/existing"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text("untouched")
    state.symlink_to(sentinel.parent)
    assert "redirected" in run("--clean", fails=True)
    state.unlink()
    state.mkdir()
    assert "Unrecognized" in run("--reset", fails=True)
    state.rmdir()
    assert "disabled" in run(config=dict(env, YAWN_ENV="hosted"), fails=True)
    with launch(root, offline, "--tour"):
        assert not cache.exists()
    with launch(root, env, crash=True) as url:
        assert "already" in run("--reset", fails=True)
        assert "already" in run(fails=True)
        sp.run(["node", "enterprise/demo_check.cjs", url, *sys.argv[1:]], check=True, timeout=140)
        sp.run(["node", "enterprise/budget_check.cjs", url, *sys.argv[1:]], check=True, timeout=90)
        sp.run(["node", "enterprise/validation_check.cjs", url], check=True, timeout=90)
    time.sleep(.5)  # Guard releases the lock after PostgreSQL fully exits.
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/demo_check.cjs", url, *sys.argv[1:]],
               env=dict(os.environ, CHECK_RESTART="1"), check=True, timeout=50)
        sp.run(["node", "enterprise/budget_check.cjs", url, *sys.argv[1:]],
               env=dict(os.environ, CHECK_RESTART="1"), check=True, timeout=50)
        sp.run(["node", "enterprise/validation_check.cjs", url],
               env=dict(os.environ, CEDAR_RESTART="delete"), check=True, timeout=50)
    run("--reset")
    assert not state.exists() and cache.exists()
    with launch(root, offline) as url:
        assert (state / "initialized").exists()
        sp.run(["node", "enterprise/close_check.cjs", url], check=True, timeout=90)
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/close_check.cjs", url],
               env=dict(os.environ, CLOSE_RESTART="1"), check=True, timeout=60)
    run("--reset")
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/close_check.cjs", url],
               env=dict(os.environ, NATIVE_COST="1"), check=True, timeout=90)
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/close_check.cjs", url],
               env=dict(os.environ, NATIVE_COST="1", CLOSE_RESTART="1"), check=True, timeout=60)
    run("--reset")
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/invoice_check.cjs", url], check=True, timeout=90)
        sp.run(["node", "enterprise/full_check.cjs", url], check=True, timeout=90)
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/invoice_check.cjs", url],
               env=dict(os.environ, INVOICE_MODE="reader"), check=True, timeout=60)
        sp.run(["node", "enterprise/full_check.cjs", url],
               env=dict(os.environ, FULL_RESTART="1"), check=True, timeout=60)
        with tempfile.TemporaryDirectory() as delivery:
            sp.run([sys.executable, "-m", "evaluation.files97.examples", delivery], check=True)
            sp.run(["node", "enterprise/month_check.cjs", url],
                   env=dict(os.environ, DELIVERY=delivery), check=True, timeout=120)
    assert "Different demo mode" in run("--study", fails=True)
    run("--reset")
    with launch(root, offline) as url:
        sp.run(["node", "enterprise/daily_check.cjs", url], check=True, timeout=90)
        sp.run(["node", str(Path("enterprise/orbit_check.cjs").resolve()), url], cwd=root, check=True,
               env=dict(os.environ, YAWN_DISPOSABLE=str(root.resolve())), timeout=90)
    run("--reset")
    with tempfile.TemporaryDirectory() as temp, launch(root, offline) as url:
        corpus, results = Path(temp) / "corpus", Path(temp) / "results"
        sp.run([sys.executable, "-m", "evaluation.month_end.fixtures", str(corpus)], check=True)
        sp.run(["node", "enterprise/month_end.cjs", url, str(corpus), str(results)],
               check=True, timeout=180)
        sp.run([sys.executable, "-m", "evaluation.month_end.verify", str(corpus), str(results)], check=True)
    run("--reset")
    with launch(root, offline, "--study") as url:
        sp.run(["node", "research/prepare.cjs", url], check=True, timeout=60)
    assert "Different demo mode" in run(fails=True)
    run("--clean")
    assert not state.exists() and not cache.exists() and sentinel.read_text() == "untouched"
    print("Passed · isolation, tour, concurrency, cold start, offline restart, reset and cleanup")


if __name__ == "__main__":
    if sys.argv[1:] == ["--tour-only"]:
        import platform
        print(platform.system(), platform.machine(), sys.version.split()[0])
        with tempfile.TemporaryDirectory() as directory:
            with launch(Path.cwd().parent, os.environ, "--tour", logs=Path(directory)) as url:
                with urlopen(url.replace("/review", "/aster-return.txt"), timeout=10) as brief:
                    assert b"-21000.00" in brief.read()
                with urlopen(url.replace("/review", "/mobile.mp4"), timeout=10) as film:
                    assert b"ftyp" in film.read(24)
        sys.exit()
    with tempfile.TemporaryDirectory(prefix="yawn demo ") as directory:
        with sp.Popen(["git", "-C", "..", "archive", "HEAD"], stdout=sp.PIPE) as git:
            sp.run(["tar", "-xf", "-", "-C", directory], stdin=git.stdout, check=True)
            assert git.wait() == 0
        exercise(Path(directory))
