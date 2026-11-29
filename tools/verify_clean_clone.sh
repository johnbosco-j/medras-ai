#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || "$1" != https://github.com/*/*.git ]]; then
  printf 'Usage: %s https://github.com/OWNER/REPO.git [EXPECTED_COMMIT]\n' "$0" >&2
  exit 2
fi

repo_url=$1
expected_commit=${2:-}
work_dir=$(mktemp -d "${TMPDIR:-/tmp}/medras-clean.XXXXXXXX")
checkout="$work_dir/app"
project="medras-clean-$(basename "$work_dir" | tr '[:upper:]' '[:lower:]' | cut -d. -f2)"
compose_ready=false

compose() {
  env -i PATH="$PATH" HOME="$HOME" \
    MEDRAS_BACKEND_PORT="$backend_port" MEDRAS_FRONTEND_PORT="$frontend_port" \
    TRUSTED_WEB_ORIGINS="http://localhost:$frontend_port" \
    SECRET_KEY=medras-development-only-change-before-use \
    SPEECH_PROVIDER=none LLM_PROVIDER=none \
    docker compose --env-file /dev/null --project-name "$project" "$@"
}

cleanup() {
  local status=$?
  if [[ "$compose_ready" == true ]]; then
    if (( status != 0 )); then
      compose ps --all >&2 || true
    fi
    compose down --volumes --remove-orphans >/dev/null || true
  fi
  rm -rf -- "$work_dir"
}
trap cleanup EXIT

env -i PATH="$PATH" HOME="$work_dir" GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 \
  git -c credential.helper= clone --quiet "$repo_url" "$checkout"
cd "$checkout"
if [[ -n "$expected_commit" ]]; then
  git checkout --quiet --detach "$expected_commit"
fi
revision=$(git rev-parse HEAD)
printf 'Anonymous clone verified at %s\n' "$revision"
test ! -e .env
python3 tools/audit_release_index.py

read -r backend_port frontend_port < <(python3 - <<'PY'
import socket

with socket.socket() as backend, socket.socket() as frontend:
    backend.bind(("127.0.0.1", 0))
    frontend.bind(("127.0.0.1", 0))
    print(backend.getsockname()[1], frontend.getsockname()[1])
PY
)
compose_ready=true
compose up --build --detach --wait --wait-timeout 300

frontend="http://localhost:$frontend_port"
curl -fsS "http://localhost:$backend_port/health" > "$work_dir/backend.json"
curl -fsS "$frontend/api/proxy/health" > "$work_dir/proxy.json"
curl -fsS -o /dev/null "$frontend/"
curl -fsS -o /dev/null "$frontend/app"

python3 - "$work_dir/backend.json" "$work_dir/proxy.json" <<'PY'
import json
import sys

for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as fd:
        health = json.load(fd)
    assert health["status"] == "ok", health
    assert health["database"] == "connected", health
PY

python3 tools/verify_release_runtime.py "$frontend"
cookies="$work_dir/synthetic-session.cookies"
curl -fsS -c "$cookies" -H 'Content-Type: application/json' -d '{}' \
  "$frontend/api/proxy/auth/session" > /dev/null
curl -fsS -b "$cookies" -H 'Content-Type: application/json' -d '{}' \
  "$frontend/api/proxy/demo/load-fixtures" > /dev/null
curl -fsS -b "$cookies" "$frontend/api/proxy/documents" > "$work_dir/documents-before.json"
compose restart backend
compose up --detach --wait --wait-timeout 120
curl -fsS -b "$cookies" "$frontend/api/proxy/documents" > "$work_dir/documents-after.json"
python3 - "$work_dir/documents-before.json" "$work_dir/documents-after.json" <<'PY'
import json
import sys

before, after = (json.load(open(path, encoding="utf-8")) for path in sys.argv[1:])
assert before and {row["document_id"] for row in before} == {row["document_id"] for row in after}
PY
printf 'Authenticated synthetic documents persisted across the isolated backend restart.\n'
printf 'Keyless Docker verified at %s with healthy backend, frontend, and proxy.\n' "$revision"
