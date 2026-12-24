#!/usr/bin/env bash
# Compose of the green (staging) stack, on any branch of this checkout:
#   scripts/staging-compose.sh up -d --build --wait
# The project is hydrograf-staging and the env file .env.staging; HYDROGRAF_STAGING_PROJECT
# and HYDROGRAF_STAGING_ENV_FILE name others (a throwaway stack of a test), with containers, a volume
# and a network named after that project.
set -euo pipefail
cd "$(dirname "$0")/.."
project="${HYDROGRAF_STAGING_PROJECT:-hydrograf-staging}"
env_file="${HYDROGRAF_STAGING_ENV_FILE:-.env.staging}"
[[ -f "$env_file" ]] || { echo "staging env file not found: $env_file" >&2; exit 1; }
unset HYDROGRAF_STAGING_NAME
[[ "$project" == hydrograf-staging ]] || export HYDROGRAF_STAGING_NAME="${project//-/_}"
exec docker compose -p "$project" -f docker-compose.yml -f docker-compose.staging.yml --env-file "$env_file" "$@"
