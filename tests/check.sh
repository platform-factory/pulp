#!/usr/bin/env bash
# check.sh   Build the image and test it.
set -euo pipefail
cd "$(dirname "$0")/.."
docker build --quiet --tag pulp:check . >/dev/null
bash tests/image.sh pulp:check
