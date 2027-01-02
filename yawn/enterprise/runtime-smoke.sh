#!/usr/bin/env bash
# After local.sh setup, with the locked WSGI wheel installed.
set -euo pipefail
python -m enterprise.runtime check
python -m unittest -v enterprise.runtime_verification
