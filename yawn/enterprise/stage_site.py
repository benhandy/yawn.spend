"""Static local preview in a separate output directory. No Django or database."""
import os
from pathlib import Path

from public import build, serve


if __name__ == "__main__":
    if os.getenv("YAWN_ENV", "local") != "local" or build.destinations() != ("http://127.0.0.1:8771", ""):
        raise SystemExit("Use the default local preview only")
    build.OUTPUT = Path(__file__).resolve().parents[1] / "private/stage-site"
    with serve.preview(8770, build.build(), serve.Site) as server:
        server.serve_forever()
