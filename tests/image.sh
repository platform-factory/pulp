#!/usr/bin/env bash
# image.sh IMAGE   Start Pulp the way a cluster does, then check who can publish, who can read, and that a restart loses nothing.
# GitHub signs the real tokens, so a small server with a key of its own stands in for GitHub.
# The publish workflow runs this before it uploads an image. tests/check.sh runs it on your computer.
set -euo pipefail
image=$1 name=pulp-test-$$ here=$(cd "$(dirname "$0")" && pwd)
database=docker.io/library/postgres:18-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5
parts=(index files worker)
finish() { docker rm -f "$name" "${parts[@]/#/$name-}" >/dev/null 2>&1 || true; docker volume rm "$name" >/dev/null 2>&1 || true; }
trap finish EXIT
fail() { echo "FAILED: $1" >&2; for part in "${parts[@]}"; do docker logs --tail 15 "$name-$part" >&2 || true; done; exit 1; }
github='{"issuer":"https://issuer.test","keys":"http://127.0.0.1:9000/","audience":"packages-test","organization":"999","publishers":["111"]}'

# The same limits as in a cluster: one network for all parts, no writing outside the disk and /tmp, no special rights.
locked=(--read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:mode=1777 -v "$name:/data")
ours=("${locked[@]}" --user 10001:10001 --memory 512m --network "container:$name" -e "PACKAGES_GITHUB=$github" -e PACKAGES_HOST=127.0.0.1)
docker volume create "$name" >/dev/null
docker run --rm --user 0 -v "$name:/data" "$image" chmod 1777 /data
start() {
  docker run -d --name "$name" --user 70:70 "${locked[@]}" --tmpfs /var/run/postgresql:mode=1777 --memory 256m \
    -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_USER=pulp -e PGDATA=/data/database "$database" -c listen_addresses=127.0.0.1 >/dev/null
  docker run --rm "${ours[@]}" "$image" sh /config/keys.sh
  for _ in $(seq 60); do if docker exec "$name" pg_isready -q -h 127.0.0.1 -U pulp; then break; fi; sleep 1; done
  local said
  said=$(docker run --rm "${ours[@]}" "$image" sh -ec 'pulpcore-manager migrate --noinput >/dev/null && python /config/setup.py' 2>&1) || { tail -20 <<<"$said" >&2; fail "the setup step failed"; }
  grep -E '^(made|kept)' <<<"$said"
  docker run -d --name "$name-index" "${ours[@]}" "$image" pulpcore-api -b 127.0.0.1:24817 -w 1 --timeout 90 >/dev/null
  docker run -d --name "$name-files" "${ours[@]}" "$image" pulpcore-content -b 127.0.0.1:24816 -w 1 --timeout 90 >/dev/null
  docker run -d --name "$name-worker" "${ours[@]}" "$image" pulpcore-worker >/dev/null
}
check() { docker run --rm -i "${ours[@]}" "$image" python - "$1" < "$here/jobs.py" || fail "$1"; }
start; check first
docker kill "$name" "${parts[@]/#/$name-}" >/dev/null; docker rm "$name" "${parts[@]/#/$name-}" >/dev/null
start; check again
echo "ok   it signs jobs in by their token, keeps private files private, and survives a crash"
