#!/usr/bin/env bash
# Build disposable artifacts on a local engine. No registry push or host ports.
set -euo pipefail
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
mkdir "$root/src"
git archive HEAD -- infrastructure/Dockerfile '*.py' enterprise pilot public web examples LICENSE |
  tar -x -C "$root/src"
# Keep the context limited to tracked application code and public fixtures.
docker build -q --target rehearsal -f "$root/src/infrastructure/Dockerfile" --iidfile "$root/image.id" "$root/src"
image=$(cat "$root/image.id")
rm "$root/image.id"
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m "$image"
docker build --target assets -f "$root/src/infrastructure/Dockerfile" \
  --build-arg YAWN_SITE_ORIGIN=https://www.studio.test --build-arg YAWN_APP_ORIGIN=https://app.studio.test \
  --output "type=local,dest=$root/out" "$root/src"
test -f "$root/out/index.html"
test ! -e "$root/out/enterprise"
grep -q 'https://app.studio.test/login/' "$root/out/index.html"
