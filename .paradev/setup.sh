#!/usr/bin/env bash
# MedOrqis workspace setup: dependencies + local .env.
# Idempotent: safe to run again on every workspace creation or cloud boot.
set -euo pipefail

cd "$(dirname "$0")/.."

# --- Python dependencies in a workspace-local virtualenv ---------------------
# .venv is gitignored, so each workspace gets its own isolated environment.
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -e .

# --- .env --------------------------------------------------------------------
# Secrets live only in the main checkout and are never committed. Fall back to
# the committed template so the workspace still boots without them.
if [ ! -f .env ]; then
  if [ -n "${SUPERSET_ROOT_PATH:-}" ] && [ -f "${SUPERSET_ROOT_PATH}/.env" ]; then
    cp "${SUPERSET_ROOT_PATH}/.env" .env
  elif [ -f .env.example ]; then
    cp .env.example .env
  fi
fi

echo "[medorqis] workspace ready: .venv installed, .env in place"
