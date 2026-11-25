#!/bin/sh
# Images gate (spec 002 AC-13, design §6.1): build the runtime targets of the api and web
# images, so a Dockerfile or production-build failure fails CI. Runs from any working directory
# and exits non-zero on the first failing build. POSIX sh, because the Images stage runs in
# `docker:<version>-cli` (Alpine, no bash). Nothing is pushed: that is CD, out of spec 002.
#
# IMAGE_TAG defaults to a fixed `ci`, so repeat builds replace the tag instead of piling up
# images. Concurrent builds overwrite it (last writer wins), so nothing may run `:ci` images:
# this stage only proves the images build. E2E (T7) builds its own stack through compose.
# Untagged layers are left to `docker image prune` (the CI runbook, spec 002 T10).
set -eu

repo_root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "${repo_root}"

image_tag="${IMAGE_TAG:-ci}"

build_runtime() {
    name="$1"
    context="$2"
    echo
    echo "==> [build-images] ${name}: docker build --target runtime -t ${name}:${image_tag} ${context}"
    docker build --target runtime -t "${name}:${image_tag}" "${context}"
}

build_runtime senus-api backend
build_runtime senus-web frontend

echo
echo "==> [build-images] all images built"
