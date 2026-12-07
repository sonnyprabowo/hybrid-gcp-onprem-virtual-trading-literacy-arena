"""Verification tests for the Go tournament-leaderboard service."""

from __future__ import annotations

import json
import os
import platform
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SERVICE_DIR = REPO_ROOT / "app" / "tournament-leaderboard"
EXPECTED_FILES = [
    "go.mod",
    "go.sum",
    "Dockerfile",
    "cmd/leaderboard/main.go",
    "internal/ranking/engine.go",
    "internal/ranking/engine_test.go",
    "internal/server/http.go",
    "internal/server/http_test.go",
]


def _to_wsl_path(path: Path) -> str:
    resolved = path.resolve()
    drive = resolved.drive.rstrip(":").lower()
    tail = resolved.as_posix().split(":", 1)[1]
    return f"/mnt/{drive}{tail}"


def _run_go(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    go_bin = shutil.which("go")
    if go_bin:
        return subprocess.run(
            [go_bin, *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    if platform.system() == "Windows" and shutil.which("wsl"):
        wsl_cwd = _to_wsl_path(cwd)
        cmd = " ".join(["/usr/local/go/bin/go", *args])
        return subprocess.run(
            ["wsl", "bash", "-lc", f"cd '{wsl_cwd}' && {cmd}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    pytest.fail("Go toolchain not found on PATH or via WSL /usr/local/go/bin/go")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict | bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict]:
    data: bytes | None = None
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    if isinstance(payload, dict):
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    elif isinstance(payload, bytes):
        data = payload
        req_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=3.0) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        return exc.code, json.loads(body) if body else {}


def test_leaderboard_files_and_stdlib_only() -> None:
    for rel in EXPECTED_FILES:
        target = SERVICE_DIR / rel
        assert target.is_file(), f"Missing leaderboard artifact: {target}"

    go_mod = (SERVICE_DIR / "go.mod").read_text(encoding="utf-8")
    assert "go 1.23" in go_mod
    assert "require " not in go_mod, "Service must use pure Go stdlib with zero third-party deps"

    go_sum = (SERVICE_DIR / "go.sum").read_text(encoding="utf-8").strip()
    assert go_sum == "", "go.sum must remain empty for offline stdlib builds"

    dockerfile = (SERVICE_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "10001" in dockerfile
    assert "8082" in dockerfile


def test_go_vet_and_unit_tests_pass_offline() -> None:
    vet = _run_go(["vet", "./..."], SERVICE_DIR)
    assert vet.returncode == 0, f"go vet failed:\n{vet.stdout}\n{vet.stderr}"

    test = _run_go(["test", "-mod=readonly", "-count=1", "-v", "./..."], SERVICE_DIR)
    assert test.returncode == 0, f"go test failed:\n{test.stdout}\n{test.stderr}"


def test_leaderboard_http_end_to_end() -> None:
    dist_dir = REPO_ROOT / "dist-bin"
    dist_dir.mkdir(parents=True, exist_ok=True)
    go_bin = shutil.which("go")
    if go_bin:
        binary_name = "tournament-leaderboard-test.exe" if platform.system() == "Windows" else "tournament-leaderboard-test"
        bin_path = dist_dir / binary_name
        build = _run_go(["build", "-trimpath", "-o", str(bin_path), "./cmd/leaderboard"], SERVICE_DIR)
        assert build.returncode == 0, f"go build failed:\n{build.stdout}\n{build.stderr}"
    elif platform.system() == "Windows" and shutil.which("wsl"):
        binary_name = "tournament-leaderboard-test.exe"
        bin_path = dist_dir / binary_name
        wsl_service = _to_wsl_path(SERVICE_DIR)
        wsl_bin = _to_wsl_path(bin_path)
        build = subprocess.run(
            ["wsl", "bash", "-lc", f"cd '{wsl_service}' && GOOS=windows /usr/local/go/bin/go build -trimpath -o '{wsl_bin}' ./cmd/leaderboard"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert build.returncode == 0, f"wsl go build failed:\n{build.stdout}\n{build.stderr}"
    else:
        pytest.fail("Go toolchain unavailable")

    launch_cmd = [str(bin_path)]
    port = _free_port()
    env = os.environ.copy()
    env["LEADERBOARD_ADDR"] = f"127.0.0.1:{port}"
    env["APP_REGION"] = "us-central1"
    env["LEADERBOARD_MODE"] = "offline"
    env["ATLAS_PSC_ENDPOINT"] = "10.74.240.10:27017"
    env["CONFLUENT_PSC_ENDPOINT"] = "10.74.240.20:9092"

    proc = subprocess.Popen(
        launch_cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        ready = False
        for _ in range(40):
            try:
                status, body = _http_json(f"{base_url}/api/v1/healthz")
                if status == 200 and body.get("status") == "ok":
                    ready = True
                    break
            except Exception:
                time.sleep(0.1)
        assert ready, "Leaderboard HTTP server did not become healthy in time"

        st, body = _http_json(f"{base_url}/api/v1/readyz")
        assert st == 200
        assert body["status"] == "ready"
        assert body["region"] == "us-central1"
        assert body["degraded"] is False

        # Outbox ingestion and idempotent deduplication
        ev1 = {
            "schema_version": "v1",
            "topic": "arena.outbox.orders.v1",
            "cohort": "cohort-2026-fall",
            "seq_id": 101,
            "offset": 500,
            "partition": 0,
            "idempotency_key": "ord-idem-0001",
            "event_type": "PAPER_ORDER_FILLED",
            "arena": "VRTX-SIM",
            "ticker": "VRTX-SIM",
            "payload": {
                "learner_token": "tok_learner_b",
                "qty": 10,
                "fill_price_bp": 10000,
                "pnl_delta_bp": 250,
                "version": 1,
            },
            "emitted_utc": "2026-12-07T10:00:00Z",
        }
        ev2 = {
            "schema_version": "v1",
            "topic": "arena.outbox.orders.v1",
            "cohort": "cohort-2026-fall",
            "seq_id": 102,
            "offset": 501,
            "partition": 0,
            "idempotency_key": "ord-idem-0002",
            "event_type": "PAPER_ORDER_FILLED",
            "arena": "VRTX-SIM",
            "ticker": "SOLR-SIM",
            "payload": {
                "learner_token": "tok_learner_a",
                "qty": 15,
                "fill_price_bp": 5400,
                "pnl_delta_bp": 250,
                "version": 1,
            },
            "emitted_utc": "2026-12-07T10:00:01Z",
        }
        st1, _ = _http_json(f"{base_url}/api/v1/internal/outbox", method="POST", payload=ev1)
        assert st1 == 200
        # Replay duplicate idempotency key must not double-apply PnL
        st1_dup, _ = _http_json(f"{base_url}/api/v1/internal/outbox", method="POST", payload=ev1)
        assert st1_dup == 200
        st2, _ = _http_json(f"{base_url}/api/v1/internal/outbox", method="POST", payload=ev2)
        assert st2 == 200

        # Deterministic tie-breaker: equal pnl_bp (250) -> earlier updated_unix_ns (tok_learner_b) ranks #1
        st_lb, lb = _http_json(f"{base_url}/api/v1/leaderboards/cohort-2026-fall?limit=10")
        assert st_lb == 200
        assert lb["cohort"] == "cohort-2026-fall"
        assert lb["stale"] is False
        assert lb["stale_as_of"] is None
        assert [e["opaque_learner_token"] for e in lb["entries"]] == ["tok_learner_b", "tok_learner_a"]
        assert [e["rank"] for e in lb["entries"]] == [1, 2]

        # Pagination bounds enforcement (limit > 100 or <= 0 -> 400)
        st_bad, err_bad = _http_json(f"{base_url}/api/v1/leaderboards/cohort-2026-fall?limit=101")
        assert st_bad == 400
        assert err_bad["code"] == "INVALID_LIMIT"
        st_zero, _ = _http_json(f"{base_url}/api/v1/leaderboards/cohort-2026-fall?limit=0")
        assert st_zero == 400

        # Body > 64 KB rejected with 413
        oversized = b'{"x":"' + (b"a" * 65600) + b'"}'
        st_413, _ = _http_json(f"{base_url}/api/v1/internal/outbox", method="POST", payload=oversized)
        assert st_413 == 413

        # DSAR hard-delete removes learner from all cohorts
        st_del, del_body = _http_json(
            f"{base_url}/api/v1/me",
            method="DELETE",
            headers={"X-Learner-Token": "tok_learner_b"},
        )
        assert st_del == 200
        assert del_body["subject_token"] == "tok_learner_b"
        assert del_body["deleted"] is True

        st_lb_after, lb_after = _http_json(f"{base_url}/api/v1/leaderboards/cohort-2026-fall?limit=10")
        assert st_lb_after == 200
        assert [e["opaque_learner_token"] for e in lb_after["entries"]] == ["tok_learner_a"]

        # Subsequent delete for absent learner returns 404
        st_del_404, _ = _http_json(
            f"{base_url}/api/v1/me",
            method="DELETE",
            headers={"X-Learner-Token": "tok_learner_b"},
        )
        assert st_del_404 == 404
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
        if bin_path.exists():
            bin_path.unlink()
