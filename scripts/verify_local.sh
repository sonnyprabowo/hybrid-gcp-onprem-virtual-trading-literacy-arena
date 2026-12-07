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

resolve_python_bin() {
  local candidate
  for candidate in python3 python; do
    if command -v "${candidate}" >/dev/null 2>&1; then
      if "${candidate}" -c "import sys; sys.exit(0)" >/dev/null 2>&1; then
        printf '%s' "${candidate}"
        return 0
      fi
    fi
  done
  return 1
}

to_os_path() {
  local p="$1"
  if command -v cygpath >/dev/null 2>&1; then
    cygpath -w "${p}"
  else
    printf '%s' "${p}"
  fi
}

build_label_filter() {
  printf 'labels.env=%s AND labels.app=%s' "$1" "${APP_NAME}"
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
    printf '{"script":"verify_local","verb":"%s","env":"%s","plane":"%s","mode":"%s","confirm_live":%s,"label_filter":"%s","deletion_protection":%s,"query_ok":%s,"leftover_count":%s,"status":"%s","error_code":%s}\n' \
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
    printf 'verify_local verb=%s env=%s plane=%s mode=%s status=%s leftover_count=%s\n' \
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
  printf 'Usage: verify_local.sh [--verb preview|create|change|destroy] [--env offline|sandbox|prod] [--plane all|gcp|ecosystem|onprem] [--confirm-live] [--mock-query-fail] [--mock-leftover-count N] [--json]\n'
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

if [[ "${VERB}" == "preview" ]]; then
  STATUS="planned"
elif [[ "${VERB}" == "destroy" ]]; then
  STATUS="cleaned_offline"
else
  if [[ "${VERIFY_LOCAL_ACTIVE:-}" == "1" ]]; then
    STATUS="passed"
  else
    PYTHON_BIN="$(resolve_python_bin || true)"
    if [[ -z "${PYTHON_BIN}" ]]; then
      ERROR_CODE="ERR_PYTHON_NOT_FOUND"; STATUS="failed"; ERR_MSG="ERR_PYTHON_NOT_FOUND: python or python3 3.10+ is required"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi
    RUNNER_PATH="$(to_os_path "${REPO_ROOT}/scripts/run_test_suite.py")"
    if VERIFY_LOCAL_ACTIVE=1 "${PYTHON_BIN}" -B -X utf8 "${RUNNER_PATH}" --skip-parity --json >/dev/null 2>&1; then
      STATUS="passed"
    else
      ERROR_CODE="ERR_VERIFICATION_FAILED"; STATUS="failed"; ERR_MSG="ERR_VERIFICATION_FAILED: offline verification suite failed"
      EXIT_CODE=1; emit_lifecycle_result; exit "${EXIT_CODE}"
    fi
  fi
fi

emit_lifecycle_result
exit "${EXIT_CODE}"
