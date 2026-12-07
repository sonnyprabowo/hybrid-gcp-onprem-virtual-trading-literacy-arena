#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
APP_NAME="virtual-trading-literacy-arena"

VERB="preview"
PLANE="all"
ENV_NAME="offline"
CONFIRM_LIVE=false
AS_JSON=false
SHOW_HELP=false
MOCK_QUERY_FAIL=false
MOCK_LEFTOVER_COUNT="0"
RESOURCE_LABELS=""
RESOURCE_LABELS_SET=false
QUERY_OK=true
LEFTOVER_COUNT_JSON="0"
ERROR_CODE="null"
STATUS="planned"
EXIT_CODE=0
ERR_MSG=""
PARSE_ERROR=false

json_escape() {
  local s="$1"
  s="${s//\\/\\\\}"
  s="${s//\"/\\\"}"
  printf '%s' "$s"
}

build_label_filter() {
  printf 'labels.env=%s AND labels.app=%s' "$1" "${APP_NAME}"
}

validate_scoped_labels() {
  local env_name="$1"
  local labels="$2"
  local expected_env="env=${env_name}"
  local expected_app="app=${APP_NAME}"
  local has_env=false
  local has_app=false
  local token
  local old_ifs="${IFS}"
  IFS=','
  for token in ${labels}; do
    token="${token#"${token%%[![:space:]]*}"}"
    token="${token%"${token##*[![:space:]]}"}"
    if [[ "${token}" == "${expected_env}" ]]; then
      has_env=true
    elif [[ "${token}" == "${expected_app}" ]]; then
      has_app=true
    else
      IFS="${old_ifs}"
      return 1
    fi
  done
  IFS="${old_ifs}"
  [[ "${has_env}" == "true" && "${has_app}" == "true" ]]
}

emit_lifecycle_result() {
  local deletion_protection="false"
  if [[ "${ENV_NAME}" == "prod" ]]; then
    deletion_protection="true"
  fi
  local mode="offline_zero_cost"
  if [[ "${ENV_NAME}" != "offline" && "${VERB}" != "preview" ]]; then
    mode="live_wif_guarded"
  fi
  local label_filter
  label_filter="$(build_label_filter "${ENV_NAME}")"
  local err_json="null"
  if [[ "${ERROR_CODE}" != "null" ]]; then
    err_json="\"$(json_escape "${ERROR_CODE}")\""
  fi
  if [[ -n "${ERR_MSG}" ]]; then
    printf '%s\n' "${ERR_MSG}" >&2
  fi
  if [[ "${AS_JSON}" == "true" ]]; then
    printf '{"script":"teardown","verb":"%s","env":"%s","plane":"%s","mode":"%s","confirm_live":%s,"label_filter":"%s","deletion_protection":%s,"query_ok":%s,"leftover_count":%s,"status":"%s","error_code":%s}\n' \
      "$(json_escape "${VERB}")" \
      "$(json_escape "${ENV_NAME}")" \
      "$(json_escape "${PLANE}")" \
      "$(json_escape "${mode}")" \
      "${CONFIRM_LIVE}" \
      "$(json_escape "${label_filter}")" \
      "${deletion_protection}" \
      "${QUERY_OK}" \
      "${LEFTOVER_COUNT_JSON}" \
      "$(json_escape "${STATUS}")" \
      "${err_json}"
  else
    printf 'teardown verb=%s env=%s plane=%s mode=%s status=%s leftover_count=%s\n' \
      "${VERB}" "${ENV_NAME}" "${PLANE}" "${mode}" "${STATUS}" "${LEFTOVER_COUNT_JSON}"
  fi
}

for arg in "$@"; do
  if [[ "${arg}" == "--json" ]]; then
    AS_JSON=true
  fi
done

while [[ $# -gt 0 ]]; do
  case "$1" in
    --verb)
      if [[ $# -lt 2 ]]; then
        ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: --verb requires a value"; EXIT_CODE=2; PARSE_ERROR=true; break
      fi
      VERB="$2"; shift 2 ;;
    --verb=*) VERB="${1#*=}"; shift ;;
    --env)
      if [[ $# -lt 2 ]]; then
        ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: --env requires a value"; EXIT_CODE=2; PARSE_ERROR=true; break
      fi
      ENV_NAME="$2"; shift 2 ;;
    --env=*) ENV_NAME="${1#*=}"; shift ;;
    --plane)
      if [[ $# -lt 2 ]]; then
        ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: --plane requires a value"; EXIT_CODE=2; PARSE_ERROR=true; break
      fi
      PLANE="$2"; shift 2 ;;
    --plane=*) PLANE="${1#*=}"; shift ;;
    --confirm-live) CONFIRM_LIVE=true; shift ;;
    --json) AS_JSON=true; shift ;;
    --mock-query-fail) MOCK_QUERY_FAIL=true; shift ;;
    --mock-leftover-count)
      if [[ $# -lt 2 ]]; then
        ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: --mock-leftover-count requires a value"; EXIT_CODE=2; PARSE_ERROR=true; break
      fi
      MOCK_LEFTOVER_COUNT="$2"; shift 2 ;;
    --mock-leftover-count=*) MOCK_LEFTOVER_COUNT="${1#*=}"; shift ;;
    --resource-labels)
      if [[ $# -lt 2 ]]; then
        ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: --resource-labels requires a value"; EXIT_CODE=2; PARSE_ERROR=true; break
      fi
      RESOURCE_LABELS="$2"; RESOURCE_LABELS_SET=true; shift 2 ;;
    --resource-labels=*) RESOURCE_LABELS="${1#*=}"; RESOURCE_LABELS_SET=true; shift ;;
    --help|-h) SHOW_HELP=true; break ;;
    *)
      ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: unknown flag '$1'"; EXIT_CODE=2; PARSE_ERROR=true; break ;;
  esac
done

if [[ "${SHOW_HELP}" == "true" ]]; then
  printf 'Usage: teardown.sh [--verb preview|create|change|destroy] [--env offline|sandbox|prod] [--plane all|gcp|ecosystem|onprem] [--confirm-live] [--mock-query-fail] [--mock-leftover-count N] [--resource-labels k=v,...] [--json]\n'
  exit 0
fi

if [[ "${PARSE_ERROR}" == "true" ]]; then
  emit_lifecycle_result
  exit "${EXIT_CODE}"
fi

case "${VERB}" in
  preview|create|change|destroy) ;;
  *) ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: invalid --verb '${VERB}'"; EXIT_CODE=2; emit_lifecycle_result; exit "${EXIT_CODE}" ;;
esac

case "${ENV_NAME}" in
  offline|sandbox|prod) ;;
  *) ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: invalid --env '${ENV_NAME}'"; EXIT_CODE=2; emit_lifecycle_result; exit "${EXIT_CODE}" ;;
esac

case "${PLANE}" in
  all|gcp|ecosystem|onprem) ;;
  *) ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: invalid --plane '${PLANE}'"; EXIT_CODE=2; emit_lifecycle_result; exit "${EXIT_CODE}" ;;
esac

if [[ ! "${MOCK_LEFTOVER_COUNT}" =~ ^[0-9]+$ ]]; then
  ERROR_CODE="ERR_INVALID_ARGUMENT"; STATUS="invalid_argument"; ERR_MSG="ERR_INVALID_ARGUMENT: --mock-leftover-count must be a non-negative integer"; EXIT_CODE=2; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${VERB}" == "create" || "${VERB}" == "change" ]]; then
  ERROR_CODE="ERR_UNSUPPORTED_VERB"; STATUS="unsupported_verb"; ERR_MSG="ERR_UNSUPPORTED_VERB: teardown only supports preview and destroy"
  EXIT_CODE=2; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${VERB}" == "destroy" && "${ENV_NAME}" == "prod" ]]; then
  ERROR_CODE="ERR_PROD_DELETION_PROTECTED"; STATUS="blocked"; ERR_MSG="ERR_PROD_DELETION_PROTECTED: prod teardown destroy is blocked by deletion_protection"
  EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${RESOURCE_LABELS_SET}" == "true" ]]; then
  if ! validate_scoped_labels "${ENV_NAME}" "${RESOURCE_LABELS}"; then
    ERROR_CODE="ERR_FOREIGN_OR_UNLABELED_RESOURCE"; STATUS="blocked"
    ERR_MSG="ERR_FOREIGN_OR_UNLABELED_RESOURCE: target labels must strictly match $(build_label_filter "${ENV_NAME}")"
    EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
  fi
fi

if [[ "${MOCK_QUERY_FAIL}" == "true" ]]; then
  QUERY_OK=false; LEFTOVER_COUNT_JSON="null"; ERROR_CODE="ERR_RESOURCE_QUERY_FAILED"; STATUS="failed"
  ERR_MSG="ERR_RESOURCE_QUERY_FAILED: resource-listing query failed for filter $(build_label_filter "${ENV_NAME}")"
  EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${MOCK_LEFTOVER_COUNT}" -gt 0 ]]; then
  QUERY_OK=true; LEFTOVER_COUNT_JSON="${MOCK_LEFTOVER_COUNT}"; ERROR_CODE="ERR_LEFTOVER_RESOURCES"; STATUS="failed"
  ERR_MSG="ERR_LEFTOVER_RESOURCES: ${MOCK_LEFTOVER_COUNT} leftover resource(s) remain matching $(build_label_filter "${ENV_NAME}")"
  EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${CONFIRM_LIVE}" == "true" && "${ENABLE_LIVE_INFRA:-}" != "1" ]]; then
  ERROR_CODE="ERR_LIVE_INFRA_DISABLED"; STATUS="blocked"; ERR_MSG="ERR_LIVE_INFRA_DISABLED: --confirm-live requires ENABLE_LIVE_INFRA=1"
  EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${VERB}" == "destroy" ]]; then
  if [[ "${ENV_NAME}" == "sandbox" ]]; then
    if [[ "${CONFIRM_LIVE}" != "true" || "${ENABLE_WIF_DEPLOY:-}" != "true" ]]; then
      ERROR_CODE="ERR_LIVE_GUARD_REQUIRED"; STATUS="blocked"
      ERR_MSG="ERR_LIVE_GUARD_REQUIRED: live destroy in sandbox requires --confirm-live, ENABLE_WIF_DEPLOY=true, and ENABLE_LIVE_INFRA=1"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi
    if ! command -v terraform >/dev/null 2>&1; then
      ERROR_CODE="ERR_LIVE_TOOLCHAIN_MISSING"; STATUS="blocked"; ERR_MSG="ERR_LIVE_TOOLCHAIN_MISSING: live destroy requires terraform on PATH"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi

    stacks=()
    case "${PLANE}" in
      all) stacks=("infra/gcp" "infra/ecosystem" "infra/onprem") ;;
      gcp) stacks=("infra/gcp") ;;
      ecosystem) stacks=("infra/ecosystem") ;;
      onprem) stacks=("infra/onprem") ;;
    esac

    for stack in "${stacks[@]}"; do
      if [[ ! -d "${REPO_ROOT}/${stack}/.terraform" ]]; then
        terraform -chdir="${REPO_ROOT}/${stack}" init -input=false >/dev/null || {
          ERROR_CODE="ERR_LIVE_EXECUTION_FAILED"; STATUS="failed"; ERR_MSG="ERR_LIVE_EXECUTION_FAILED: terraform init failed for ${stack}"
          EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
        }
      fi
      terraform -chdir="${REPO_ROOT}/${stack}" destroy -auto-approve -input=false -var="environment=${ENV_NAME}" >/dev/null || {
        ERROR_CODE="ERR_LIVE_EXECUTION_FAILED"; STATUS="failed"; ERR_MSG="ERR_LIVE_EXECUTION_FAILED: terraform destroy failed for ${stack}"
        EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
      }
    done

    if ! command -v gcloud >/dev/null 2>&1; then
      QUERY_OK=false; LEFTOVER_COUNT_JSON="null"; ERROR_CODE="ERR_RESOURCE_QUERY_FAILED"; STATUS="failed"
      ERR_MSG="ERR_RESOURCE_QUERY_FAILED: gcloud CLI required to verify zero orphans"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi

    filter_expr="$(build_label_filter "${ENV_NAME}")"
    project_id="${GCP_PROJECT_ID:-${TF_VAR_project_id:-}}"
    gcloud_args=(asset search-all-resources --query="${filter_expr}" --format="value(name)")
    if [[ -n "${project_id}" ]]; then
      gcloud_args+=(--scope="projects/${project_id}")
    fi
    if ! asset_out="$(gcloud "${gcloud_args[@]}" 2>/dev/null)"; then
      QUERY_OK=false; LEFTOVER_COUNT_JSON="null"; ERROR_CODE="ERR_RESOURCE_QUERY_FAILED"; STATUS="failed"
      ERR_MSG="ERR_RESOURCE_QUERY_FAILED: live gcloud resource query failed for ${filter_expr}"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi
    remaining=0
    if [[ -n "${asset_out}" ]]; then
      remaining="$(printf '%s\n' "${asset_out}" | grep -c . || true)"
    fi
    if [[ "${remaining}" -gt 0 ]]; then
      QUERY_OK=true; LEFTOVER_COUNT_JSON="${remaining}"; ERROR_CODE="ERR_LEFTOVER_RESOURCES"; STATUS="failed"
      ERR_MSG="ERR_LEFTOVER_RESOURCES: ${remaining} live leftover resource(s) remain matching ${filter_expr}"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi

    STATUS="destroyed_live"
  else
    STATUS="destroyed_offline"
  fi
else
  STATUS="planned"
fi

emit_lifecycle_result
exit "${EXIT_CODE}"
