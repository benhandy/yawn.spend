#!/usr/bin/env bash
# Build disposable artifacts on a local engine. No registry push or host ports.
set -euo pipefail
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
mkdir "$root/src"
git archive HEAD -- infrastructure/Dockerfile infrastructure/operator.example '*.py' enterprise pilot public web examples |
  tar -x -C "$root/src"
git show HEAD:LICENSE > "$root/src/LICENSE"
# Keep the context limited to tracked application code and public fixtures.
docker build -q --target rehearsal -f "$root/src/infrastructure/Dockerfile" --iidfile "$root/image.id" "$root/src"
image=$(cat "$root/image.id")
rm "$root/image.id"
YAWN_CHECK_IMAGE="$image" docker compose -f infrastructure/locked.compose.yaml config --quiet
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,size=16m \
  --pids-limit=64 --memory=512m --cpus=1 --cap-drop ALL --security-opt no-new-privileges=true \
  "$image" python -m unittest enterprise.runtime_verification.Configuration infrastructure.test_plan
docker build --target assets -f "$root/src/infrastructure/Dockerfile" \
  --build-arg YAWN_SITE_ORIGIN=https://www.studio.test --build-arg YAWN_APP_ORIGIN=https://app.studio.test \
  --output "type=local,dest=$root/out" "$root/src"
test -f "$root/out/index.html"
test ! -e "$root/out/enterprise"
grep -q 'https://app.studio.test/login/' "$root/out/index.html"
for target in staging production; do
  python -m infrastructure.plan "$target" "$image" "$root/out" > "$root/$target.json"
  sha256sum "$root/$target.json"
done
