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
    printf '{"script":"deploy","verb":"%s","env":"%s","plane":"%s","mode":"%s","confirm_live":%s,"label_filter":"%s","deletion_protection":%s,"query_ok":%s,"leftover_count":%s,"status":"%s","error_code":%s}\n' \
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
    printf 'deploy verb=%s env=%s plane=%s mode=%s status=%s leftover_count=%s\n' \
      "${VERB}" "${ENV_NAME}" "${PLANE}" "${mode}" "${STATUS}" "${LEFTOVER_COUNT_JSON}"
  fi
}

select_stacks() {
  case "${PLANE}" in
    all) printf '%s\n' "infra/gcp" "infra/ecosystem" "infra/onprem" ;;
    gcp) printf '%s\n' "infra/gcp" ;;
    ecosystem) printf '%s\n' "infra/ecosystem" ;;
    onprem) printf '%s\n' "infra/onprem" ;;
  esac
}

run_offline_preview_checks() {
  local stack
  if command -v terraform >/dev/null 2>&1; then
    while IFS= read -r stack; do
      if [[ -d "${REPO_ROOT}/${stack}" ]]; then
        terraform -chdir="${REPO_ROOT}/${stack}" fmt -check -recursive >/dev/null || {
          ERROR_CODE="ERR_OFFLINE_PREVIEW_FAILED"; STATUS="failed"
          ERR_MSG="ERR_OFFLINE_PREVIEW_FAILED: terraform fmt -check failed for ${stack}"
          EXIT_CODE=1; return 1
        }
        if [[ -d "${REPO_ROOT}/${stack}/.terraform" ]]; then
          terraform -chdir="${REPO_ROOT}/${stack}" validate >/dev/null || {
            ERROR_CODE="ERR_OFFLINE_PREVIEW_FAILED"; STATUS="failed"
            ERR_MSG="ERR_OFFLINE_PREVIEW_FAILED: terraform validate failed for ${stack}"
            EXIT_CODE=1; return 1
          }
        fi
      fi
    done < <(select_stacks)
  fi
  if [[ "${PLANE}" == "all" || "${PLANE}" == "gcp" ]] && command -v kubectl >/dev/null 2>&1; then
    local overlay
    for overlay in "k8s/base" "k8s/overlays/gcp-primary-arena" "k8s/overlays/gcp-dr-arena"; do
      if [[ -d "${REPO_ROOT}/${overlay}" ]]; then
        kubectl kustomize "${REPO_ROOT}/${overlay}" >/dev/null || {
          ERROR_CODE="ERR_OFFLINE_PREVIEW_FAILED"; STATUS="failed"
          ERR_MSG="ERR_OFFLINE_PREVIEW_FAILED: kubectl kustomize failed for ${overlay}"
          EXIT_CODE=1; return 1
        }
      fi
    done
  fi
  return 0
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
  printf 'Usage: deploy.sh [--verb preview|create|change|destroy] [--env offline|sandbox|prod] [--plane all|gcp|ecosystem|onprem] [--confirm-live] [--mock-query-fail] [--mock-leftover-count N] [--resource-labels k=v,...] [--json]\n'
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

if [[ "${ENV_NAME}" == "prod" && "${VERB}" == "destroy" ]]; then
  ERROR_CODE="ERR_PROD_DELETION_PROTECTED"; STATUS="blocked"; ERR_MSG="ERR_PROD_DELETION_PROTECTED: prod destroy is blocked by deletion_protection"
  EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
fi

if [[ "${VERB}" == "destroy" && "${RESOURCE_LABELS_SET}" == "true" ]]; then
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

if [[ "${ENV_NAME}" != "offline" && "${VERB}" != "preview" ]]; then
  if [[ "${CONFIRM_LIVE}" != "true" || "${ENABLE_WIF_DEPLOY:-}" != "true" ]]; then
    ERROR_CODE="ERR_LIVE_GUARD_REQUIRED"; STATUS="blocked"
    ERR_MSG="ERR_LIVE_GUARD_REQUIRED: live ${VERB} in ${ENV_NAME} requires --confirm-live, ENABLE_WIF_DEPLOY=true, and ENABLE_LIVE_INFRA=1"
    EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
  fi
  if ! command -v terraform >/dev/null 2>&1; then
    ERROR_CODE="ERR_LIVE_TOOLCHAIN_MISSING"; STATUS="blocked"; ERR_MSG="ERR_LIVE_TOOLCHAIN_MISSING: live ${VERB} requires terraform on PATH"
    EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
  fi

  while IFS= read -r stack; do
    if [[ ! -d "${REPO_ROOT}/${stack}/.terraform" ]]; then
      terraform -chdir="${REPO_ROOT}/${stack}" init -input=false >/dev/null || {
        ERROR_CODE="ERR_LIVE_EXECUTION_FAILED"; STATUS="failed"; ERR_MSG="ERR_LIVE_EXECUTION_FAILED: terraform init failed for ${stack}"
        EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
      }
    fi
    if [[ "${VERB}" == "destroy" ]]; then
      terraform -chdir="${REPO_ROOT}/${stack}" destroy -auto-approve -input=false -var="environment=${ENV_NAME}" >/dev/null || {
        ERROR_CODE="ERR_LIVE_EXECUTION_FAILED"; STATUS="failed"; ERR_MSG="ERR_LIVE_EXECUTION_FAILED: terraform destroy failed for ${stack}"
        EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
      }
    else
      terraform -chdir="${REPO_ROOT}/${stack}" apply -auto-approve -input=false -var="environment=${ENV_NAME}" >/dev/null || {
        ERROR_CODE="ERR_LIVE_EXECUTION_FAILED"; STATUS="failed"; ERR_MSG="ERR_LIVE_EXECUTION_FAILED: terraform apply failed for ${stack}"
        EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
      }
    fi
  done < <(select_stacks)

  if [[ "${VERB}" != "destroy" && ( "${PLANE}" == "all" || "${PLANE}" == "gcp" ) ]] && command -v kubectl >/dev/null 2>&1; then
    kubectl apply -k "${REPO_ROOT}/k8s/overlays/gcp-primary-arena" >/dev/null || {
      ERROR_CODE="ERR_LIVE_EXECUTION_FAILED"; STATUS="failed"; ERR_MSG="ERR_LIVE_EXECUTION_FAILED: kubectl apply failed for gcp-primary-arena"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    }
  fi

  if [[ "${VERB}" == "destroy" ]]; then
    STATUS="destroyed_live"
  else
    STATUS="applied_live"
  fi
elif [[ "${VERB}" == "preview" ]]; then
  if ! run_offline_preview_checks; then
    emit_lifecycle_result
    exit "${EXIT_CODE}"
  fi
  STATUS="planned"
elif [[ "${VERB}" == "destroy" ]]; then
  STATUS="destroyed_offline"
else
  STATUS="simulated_offline"
fi

emit_lifecycle_result
exit "${EXIT_CODE}"
