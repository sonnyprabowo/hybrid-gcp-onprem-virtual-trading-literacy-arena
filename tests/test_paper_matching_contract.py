"""Contract and structural verification tests for the Rust paper matching engine."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRATE_DIR = REPO_ROOT / "app" / "paper-matching-engine"
OPENAPI_PATH = REPO_ROOT / "contracts" / "openapi-v1.yaml"
OUTBOX_SCHEMA_PATH = REPO_ROOT / "contracts" / "replay-outbox-v1.json"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_crate_layout_and_lockfile() -> None:
    expected_files = [
        CRATE_DIR / "Cargo.toml",
        CRATE_DIR / "Cargo.lock",
        CRATE_DIR / "Dockerfile",
        CRATE_DIR / "src" / "main.rs",
        CRATE_DIR / "src" / "lib.rs",
        CRATE_DIR / "src" / "engine.rs",
        CRATE_DIR / "src" / "ledger.rs",
        CRATE_DIR / "src" / "sha256.rs",
        CRATE_DIR / "src" / "http.rs",
    ]
    for file_path in expected_files:
        assert file_path.is_file(), f"Missing required crate file: {file_path}"

    cargo_toml = _read(CRATE_DIR / "Cargo.toml")
    assert 'name = "paper-matching-engine"' in cargo_toml
    assert 'edition = "2021"' in cargo_toml
    assert "[dependencies]" in cargo_toml
    deps_section = cargo_toml.split("[dependencies]", 1)[1].split("[", 1)[0]
    dep_lines = [
        line.strip()
        for line in deps_section.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert dep_lines == [], f"Expected zero external dependencies, found: {dep_lines}"

    cargo_lock = _read(CRATE_DIR / "Cargo.lock")
    assert "version = 3" in cargo_lock
    assert 'name = "paper-matching-engine"' in cargo_lock


def test_sha256_fips_180_4_implementation() -> None:
    sha_src = _read(CRATE_DIR / "src" / "sha256.rs")
    assert "first_n_primes" in sha_src, "Expected prime-derived FIPS 180-4 SHA-256 constants"
    assert ".sqrt()" in sha_src, "Missing sqrt() derivation for H0 initial hash words"
    assert ".cbrt()" in sha_src, "Missing cbrt() derivation for K[64] round constants"
    assert "rotate_right(25)" in sha_src, "Missing SHA-256 Sigma1 compression rotation"
    assert "rotate_right(22)" in sha_src, "Missing SHA-256 Sigma0 compression rotation"

    assert (
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" in sha_src
    ), "Missing NIST empty-string SHA-256 test vector"
    assert (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" in sha_src
    ), "Missing NIST 'abc' SHA-256 test vector"


def test_matching_engine_bounds_and_idempotency() -> None:
    engine_src = _read(CRATE_DIR / "src" / "engine.rs")
    for ticker in ("VRTX-SIM", "SOLR-SIM", "ACME"):
        assert ticker in engine_src, f"Missing synthetic ticker {ticker}"

    assert "65_536" in engine_src or "65536" in engine_src
    assert "sha256" in engine_src
    assert "IdempotencyConflict" in engine_src or "409" in engine_src
    assert "PayloadTooLarge" in engine_src or "413" in engine_src
    assert "PriceTime" in engine_src or "limit_price_bp" in engine_src


def test_ledger_occ_dsar_and_outbox_contract() -> None:
    ledger_src = _read(CRATE_DIR / "src" / "ledger.rs")
    outbox_schema = json.loads(_read(OUTBOX_SCHEMA_PATH))

    assert "VersionConflict" in ledger_src or "expected_version" in ledger_src
    assert "InsufficientVirtualCash" in ledger_src or "virtual_cash_bp" in ledger_src
    assert "export_learner" in ledger_src
    assert "delete_learner" in ledger_src

    for required_field in outbox_schema["required"]:
        assert required_field in ledger_src, (
            f"Ledger outbox missing contract field: {required_field}"
        )


def test_http_routes_match_openapi_contract() -> None:
    openapi_text = _read(OPENAPI_PATH)
    http_src = _read(CRATE_DIR / "src" / "http.rs")
    main_src = _read(CRATE_DIR / "src" / "main.rs")

    required_paths = [
        "/api/v1/healthz",
        "/api/v1/readyz",
        "/api/v1/orders",
        "/api/v1/portfolios/",
        "/api/v1/me/export",
        "/api/v1/me",
    ]
    for route in required_paths:
        openapi_route = route.rstrip("/")
        assert openapi_route in openapi_text, f"OpenAPI missing {openapi_route}"
        assert route in http_src, f"HTTP router missing {route}"

    assert "TcpListener" in http_src or "TcpListener" in main_src
    assert "409" in http_src
    assert "413" in http_src
    assert "404" in http_src
    assert "Idempotency-Key" in http_src or "idempotency-key" in http_src


def test_rust_unit_tests_and_latency_benchmark_present() -> None:
    for rel in ("src/sha256.rs", "src/engine.rs", "src/ledger.rs", "src/http.rs"):
        src = _read(CRATE_DIR / rel)
        assert "#[cfg(test)]" in src, f"Missing #[cfg(test)] module in {rel}"
        assert "#[test]" in src, f"Missing #[test] cases in {rel}"

    engine_src = _read(CRATE_DIR / "src" / "engine.rs")
    assert "1_000" in engine_src or "1000" in engine_src
    assert "200" in engine_src


def test_dockerfile_multistage_non_root() -> None:
    dockerfile = _read(CRATE_DIR / "Dockerfile")
    assert re.search(r"(?m)^FROM\s+rust:", dockerfile), "Dockerfile must build from rust image"
    assert "--locked" in dockerfile, "Dockerfile must build with --locked"
    assert re.search(r"(?m)^USER\s+10001\b", dockerfile), "Dockerfile must run as USER 10001"


def test_cargo_test_locked_if_available() -> None:
    cargo_bin = shutil.which("cargo")
    if cargo_bin:
        proc = subprocess.run(
            [cargo_bin, "test", "--locked"],
            cwd=str(CRATE_DIR),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert proc.returncode == 0, (
            f"cargo test --locked failed (exit {proc.returncode}):\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    else:
        lib_src = _read(CRATE_DIR / "src" / "lib.rs")
        for mod_name in ("pub mod engine;", "pub mod http;", "pub mod ledger;", "pub mod sha256;"):
            assert mod_name in lib_src, f"src/lib.rs missing {mod_name}"
        for rs_file in sorted((CRATE_DIR / "src").glob("*.rs")):
            text = _read(rs_file)
            assert text.count("{") == text.count("}"), f"Unbalanced braces in {rs_file.name}"
