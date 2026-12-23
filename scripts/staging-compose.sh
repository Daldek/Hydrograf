#!/usr/bin/env bash
# Compose of the green (staging) stack, on any branch of this checkout:
#   scripts/staging-compose.sh up -d --build --wait
# The project is hydrograf-staging and the env file .env.staging; HYDROGRAF_STAGING_PROJECT
# and HYDROGRAF_STAGING_ENV_FILE name others (a throwaway stack of a test), with containers, a volume
# and a network named after that project (its dashes as underscores). A project whose names would
# be those of production or of hydrograf-staging is refused.
set -euo pipefail
cd "$(dirname "$0")/.."
project="${HYDROGRAF_STAGING_PROJECT:-hydrograf-staging}"
env_file="${HYDROGRAF_STAGING_ENV_FILE:-.env.staging}"
unset HYDROGRAF_STAGING_NAME
if [[ "$project" != hydrograf-staging ]]; then
  name="${project//-/_}"
  # The prefixes of docker-compose.yml (containers hydro_*, volume hydrograf_postgres_data)
  # and of docker-compose.staging.yml (containers hydro_staging_*, volume hydrograf_staging_*)
  case "$name" in
    hydro | hydrograf | hydro_staging | hydrograf_staging)
      echo "staging project $project refused: ${name}_* names the resources of another stack" >&2
      exit 1
      ;;
  esac
  export HYDROGRAF_STAGING_NAME="$name"
fi
[[ -f "$env_file" ]] || { echo "staging env file not found: $env_file" >&2; exit 1; }
exec docker compose -p "$project" -f docker-compose.yml -f docker-compose.staging.yml --env-file "$env_file" "$@"
