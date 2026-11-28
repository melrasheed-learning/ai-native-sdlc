#!/usr/bin/env bash
# Blue/green releases on Azure Container Apps (multiple-revision mode), used by deploy.yml and rollback.yml.
#   stage   <image> <version>   new revision at 0% traffic, labelled "candidate" (smoke-test it on its own URL)
#   promote <revision> <prev>   production traffic to the new revision; the old one keeps the "previous" label
#   rollback                    traffic back to the "previous" revision (the pre-approved runbook)
#   smoke   <url> [version]     deterministic checks against a base URL
# Rollback is the most rehearsed path: it is the same traffic switch as promote, in reverse.
set -euo pipefail

APP="${CONTAINER_APP_NAME:?CONTAINER_APP_NAME is required}"
RG="${AZURE_RESOURCE_GROUP:?AZURE_RESOURCE_GROUP is required}"
DOMAIN="${ACA_ENV_DOMAIN:-}"
OUT="${GITHUB_OUTPUT:-/dev/null}"

az_() { az "$@" --only-show-errors; }
traffic() { az_ containerapp ingress traffic show -n "$APP" -g "$RG" -o json; }

production_revision() {
  local t ready
  t=$(traffic)
  ready=$(jq -r '[.[] | select(.weight == 100 and .revisionName != null)][0].revisionName // empty' <<<"$t")
  if [ -z "$ready" ]; then
    ready=$(az_ containerapp show -n "$APP" -g "$RG" --query properties.latestReadyRevisionName -o tsv)
  fi
  echo "$ready"
}

revision_version() {
  az_ containerapp revision show -n "$APP" -g "$RG" --revision "$1" -o json \
    | jq -r '[.properties.template.containers[0].env[]? | select(.name == "APP_VERSION") | .value][0] // empty'
}

pin_traffic() {
  if traffic | jq -e 'any(.[]; .latestRevision == true and .weight > 0)' >/dev/null; then
    local ready
    ready=$(az_ containerapp show -n "$APP" -g "$RG" --query properties.latestReadyRevisionName -o tsv)
    echo "Pinning production traffic to $ready (it was following the latest revision)."
    az_ containerapp ingress traffic set -n "$APP" -g "$RG" --revision-weight latest=0 "$ready=100" -o none
  fi
}

wait_ready() {
  local rev="$1" state
  for _ in $(seq 1 60); do
    state=$(az_ containerapp revision show -n "$APP" -g "$RG" --revision "$rev" -o json \
      | jq -r '"\(.properties.provisioningState) \(.properties.runningState) \(.properties.healthState)"')
    echo "  $rev: $state"
    case "$state" in
      *Failed*|*Degraded*) echo "::error::Revision $rev failed: $state"; return 1 ;;
      Provisioned\ Running*\ Healthy|Provisioned\ Running*\ None) return 0 ;;
    esac
    sleep 10
  done
  echo "::error::Timed out waiting for $rev"
  return 1
}

cmd_stage() {
  local image="$1" version="$2"
  local suffix="rel-${GITHUB_RUN_NUMBER:-0}-${GITHUB_RUN_ATTEMPT:-1}-${version:0:7}"
  local rev="$APP--$suffix" prod prev_version
  pin_traffic
  prod=$(production_revision)
  prev_version=$(revision_version "$prod" || true)
  echo "Production is $prod (version ${prev_version:-unknown}). Staging $rev at 0% traffic."
  az_ containerapp update -n "$APP" -g "$RG" --image "$image" --revision-suffix "$suffix" \
    --set-env-vars "APP_VERSION=$version" -o none
  wait_ready "$rev"
  az_ containerapp revision label add -n "$APP" -g "$RG" --label candidate --revision "$rev" --yes -o none
  {
    echo "revision=$rev"
    echo "production=$prod"
    echo "previous_version=$prev_version"
    echo "url=https://$APP---candidate.$DOMAIN"
  } >>"$OUT"
}

cmd_promote() {
  local new="$1" prev="${2:-}"
  if [ -n "$prev" ] && [ "$prev" != "$new" ]; then
    az_ containerapp revision label add -n "$APP" -g "$RG" --label previous --revision "$prev" --yes -o none
    az_ containerapp ingress traffic set -n "$APP" -g "$RG" --revision-weight "$new=100" "$prev=0" -o none
  else
    az_ containerapp ingress traffic set -n "$APP" -g "$RG" --revision-weight "$new=100" -o none
  fi
  [ "$(production_revision)" = "$new" ] || { echo "::error::Traffic did not move to $new"; return 1; }
  # Keep only the live and previous revisions running (each active revision costs a replica).
  az_ containerapp revision list -n "$APP" -g "$RG" --query "[?properties.active].name" -o tsv | while read -r rev; do
    if [ -n "$rev" ] && [ "$rev" != "$new" ] && [ "$rev" != "$prev" ]; then
      echo "Deactivating $rev"
      az_ containerapp revision deactivate -n "$APP" -g "$RG" --revision "$rev" -o none || true
    fi
  done
  echo "url=https://$APP.$DOMAIN" >>"$OUT"
}

cmd_rollback() {
  local prev current
  prev=$(traffic | jq -r '[.[] | select(.label == "previous")][0].revisionName // empty')
  current=$(production_revision)
  if [ -z "$prev" ]; then echo "::error::No revision is labelled 'previous'; nothing to roll back to."; return 1; fi
  if [ "$prev" = "$current" ]; then echo "::notice::$prev already serves production."; return 0; fi
  echo "Rolling back: $current -> $prev"
  az_ containerapp revision activate -n "$APP" -g "$RG" --revision "$prev" -o none || true
  wait_ready "$prev"
  az_ containerapp ingress traffic set -n "$APP" -g "$RG" --revision-weight "$prev=100" "$current=0" -o none
  az_ containerapp revision label add -n "$APP" -g "$RG" --label rolled-back --revision "$current" --yes -o none
  az_ containerapp revision label remove -n "$APP" -g "$RG" --label previous -o none
  {
    echo "restored=$prev"
    echo "restored_version=$(revision_version "$prev")"
    echo "rolled_back=$current"
    echo "url=https://$APP.$DOMAIN"
  } >>"$OUT"
}

cmd_smoke() {
  local base="${1%/}" expected="${2:-}" attempt
  for attempt in $(seq 1 18); do
    if smoke_once "$base" "$expected"; then echo "Smoke tests passed against $base"; return 0; fi
    echo "  attempt $attempt failed; retrying in 10s"
    sleep 10
  done
  echo "::error::Smoke tests failed against $base"
  return 1
}

smoke_once() {
  local base="$1" expected="$2" code body
  code=$(curl -s -o /dev/null -w '%{http_code}' "$base/healthz") && [ "$code" = 200 ] || { echo "  /healthz -> $code"; return 1; }
  if [ -n "$expected" ]; then
    body=$(curl -s "$base/version")
    [ "$(jq -r .version <<<"$body" 2>/dev/null)" = "$expected" ] || { echo "  /version -> $body (want $expected)"; return 1; }
  fi
  body=$(curl -s "$base/api/claims/C-1001/status")
  [ "$(jq -r .claimId <<<"$body" 2>/dev/null)" = "C-1001" ] || { echo "  known claim -> $body"; return 1; }
  code=$(curl -s -o /dev/null -w '%{http_code}' "$base/api/claims/C-9999/status") && [ "$code" = 404 ] || { echo "  unknown claim -> $code"; return 1; }
  code=$(curl -s -o /dev/null -w '%{http_code}' "$base/api/claims/not-a-claim/status") && [ "$code" = 400 ] || { echo "  malformed -> $code"; return 1; }
  curl -s "$base/" | grep -q "Track your claim" || { echo "  page missing"; return 1; }
}

command="${1:-}"
shift || true
case "$command" in
  stage) cmd_stage "$@" ;;
  promote) cmd_promote "$@" ;;
  rollback) cmd_rollback ;;
  smoke) cmd_smoke "$@" ;;
  *) echo "usage: $0 stage|promote|rollback|smoke ..." >&2; exit 2 ;;
esac
