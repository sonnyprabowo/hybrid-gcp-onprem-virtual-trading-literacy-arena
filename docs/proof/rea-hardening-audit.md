# Binary Hardening & Release Exposure Audit

Static binary hardening, build-metadata verification, Python service wiring, and client bundle release-exposure audit for the Hybrid GCP + On-Premises Virtual Trading & AI Financial-Literacy Arena.

Tooling note: `npx -y rea-agents@latest` was not invoked in this offline audit pass to avoid network-resolution timeouts. All ELF64 binary inspections, JavaScript bundle exposure scans, and Python AST service-wiring checks reported below were executed directly with GNU `readelf` 2.46, Go `go1.27.4`, Node.js, and deterministic Python verification suites (`tests/test_rea_stage5_gates.py`).

## Observed Static & Runtime Evidence

### 1. Compiled Go Service Binary (`dist-bin/tournament-leaderboard`)

Built from `app/tournament-leaderboard/` (`CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -buildmode=pie -ldflags="-s -w" -o ../../dist-bin/tournament-leaderboard ./cmd/leaderboard`) into the gitignored `dist-bin/` directory and inspected directly with GNU `readelf -h -l -d` and Python ELF64 parsing:

| Artifact | Size (bytes) | SHA-256 | ELF Format & PIE | Stack Protection (`GNU_STACK`) | Relocation (`GNU_RELRO`) | Symbols & Debug | Build Metadata (`.go.buildinfo`) | Embedded Secret / Path Hits |
|---|---:|---|---|---|---|---|---|---|
| `dist-bin/tournament-leaderboard` | `7,369,004` | `2210d1818780b7fe1318cfe61bd531b508f05e19b3e46e2341a9abf402bf2829` | `ELF64` little-endian `AMD x86-64`, `DYN` (`FLAGS_1: PIE`) | `RW` (non-executable NX) | Present (`R`, `0x9dfa0` bytes) | `.symtab` & `.debug_*` stripped (`-ldflags="-s -w"`) | `go1.27.4`, `-buildmode=pie`, `-trimpath=true`, `GOOS=linux`, `GOARCH=amd64` | `0` |

Static Dockerfile inspection (`app/tournament-leaderboard/Dockerfile`) confirms the production container build reproduces the same `-trimpath`, `-buildmode=pie`, and `-ldflags="-s -w"` flags and runs as non-root `USER 10001:10001` on `gcr.io/distroless/static-debian12:nonroot`.

### 2. Rust Matching Engine Crate (`app/paper-matching-engine/`)

Static source and manifest inspection of `app/paper-matching-engine/` confirms:

- **Zero External Crate Surface**: `Cargo.toml` (`edition = "2021"`) declares an empty `[dependencies]` section, and `Cargo.lock` (`version = 3`) pins only `paper-matching-engine` (`1.0.0`), eliminating third-party crate supply-chain exposure.
- **Release Optimization & Stripping**: `Cargo.toml` sets `[profile.release]` with `lto = true`, `codegen-units = 1`, and `strip = "symbols"`, and `Dockerfile` executes `cargo build --release --locked` before copying the binary to a non-root `USER 10001` Debian bookworm runtime image.
- **Pure Stdlib FIPS 180-4 SHA-256**: `src/sha256.rs` implements SHA-256 (`digest_hex`) using Rust stdlib primitives only, validated against NIST empty, single-block, and multi-block vectors.
- **Bounded Request Parsing & Credential Hygiene**: `src/engine.rs` and `src/http.rs` enforce `MAX_REQUEST_BYTES` (`<= 64 KB` / `65_536` bytes), and all `.rs` sources contain zero hardcoded credentials or local workstation paths.

### 3. Web Arena UI Static Bundle (`app/web-arena-ui/dist/`)

Built freshly via `node app/web-arena-ui/scripts/build-web.mjs` and audited across every emitted file in `app/web-arena-ui/dist/`:

| Artifact | Size (bytes) | SHA-256 | Exposure & Origin Check Result |
|---|---:|---|---|
| `app.bundle.js` | `49,244` | `25945678f664ef03364e39536ce8d6af11a444c888ac6552060ec1579ae121e8` | Zero API keys/PEM/JWT secrets, zero `eval(` / `new Function(`, zero `sourceMappingURL`, zero `console.debug` / `debugger` |
| `index.html` | `6,931` | `2091b34f2bac8ffc304978479cf8d1f57134a32b090eeeee90b90c58bd59d59a` | Valid `<html lang="en">`, relative `./manifest.json` & `./app.bundle.js`, zero external CDN or font URLs |
| `manifest.json` | `355` | `8877f876e53b33cdcc8ae948e6da15a529b6f8c02772d368619195c8ac8865ee` | Valid JSON (`Virtual Trading Literacy Arena`, `display: "standalone"`, `start_url: "/"`) |

Allowed external origins discovered in `app/web-arena-ui/dist/` are restricted exclusively to `https://arena.example.com` and `https://academy.example.com`. No `.map` files are emitted.

### 4. Python Services (`ai-literacy-tutor`, `ai-stop-audit`, `pii-tokenization-proxy`)

Python AST inspection (`ast.parse`) across all three services confirms:

- **Complete Module Wiring**: Every supporting `.py` module in each service (`adapter.py`, `circuit_breaker.py`, `prompt_guard.py`, `safety/model_armor.py` in `app/ai-literacy-tutor/`; `controller.py`, `worm_audit.py` in `app/ai-stop-audit/`; `server.py`, `tokenizer.py` in `app/pii-tokenization-proxy/`) is explicitly imported and wired into that service's `main.py`.
- **Credential & PII Hygiene**: Static AST and pattern scans detect zero hardcoded API keys, private keys, or workstation paths. `app/pii-tokenization-proxy/tokenizer.py` redacts outbound institutional student identifiers prior to cloud egress and scrubs logs, while `app/ai-stop-audit/worm_audit.py` rejects raw PII payloads via `PiiViolationError`.
- **Hash-Pinned Dependencies**: `app/ai-literacy-tutor/requirements.lock` pins every runtime dependency (`fastapi`, `uvicorn`, `pydantic`, `httpx`) with explicit `--hash=sha256:` digests; `app/ai-stop-audit/requirements.txt` pins exact versions (`jsonschema==4.26.0`, `python-dateutil==2.9.0.post0`); `app/pii-tokenization-proxy/requirements.txt` uses pure Python standard library with zero external runtime packages.

## Inferences

- Because `dist-bin/tournament-leaderboard` was compiled with identical `-trimpath -buildmode=pie -ldflags="-s -w"` flags and `CGO_ENABLED=0` as `app/tournament-leaderboard/Dockerfile`, the container-built Go binary in CI will exhibit equivalent `ELF64` `DYN` (`PIE`), `GNU_STACK` (`RW`), `GNU_RELRO`, stripped symbol table, and zero-leak properties.
- Because `app/web-arena-ui/dist/` embeds `https://arena.example.com` and `https://academy.example.com` alongside relative `/api/v1/*` routes, any live browser `AgentEnv` runtime capture against a served local instance must declare `allowed_origins` including both the served page origin and `https://arena.example.com` / `https://academy.example.com` so API calls are not dropped by origin scoping.

## Deferred / Unexecuted Checks

1. **Native `rustc` ELF64 Compilation & Inspection (`app/paper-matching-engine/`)**: Compiling `paper-matching-engine` with `cargo build --release --locked` on `ubuntu-latest` CI and running GNU `readelf` against the resulting Linux ELF64 executable (`PIE`, `RELRO`, stripped symbols) was not executed on this Windows host and remains deferred to the Linux CI runner.
2. **Live Browser `AgentEnv` Capture (`app/web-arena-ui/`)**: Executing live headless Chromium Playwright flows against the served arena UI and recording runtime network traces (`allowed_origins` covering the served origin, `https://arena.example.com`, and `https://academy.example.com`) remains deferred to Playwright CI execution.

## Verification Matrix

| Target | Verification Scope | Status | Summary of Observed Evidence |
|---|---|---|---|
| `dist-bin/tournament-leaderboard` | ELF64 PIE, NX, RELRO, trimpath, secrets | `PASS` | `ELF64`, `DYN`, `FLAGS_1: PIE`, `GNU_STACK` `RW`, `GNU_RELRO`, stripped, `go1.27.4 -buildmode=pie -trimpath=true`, `0` secret/path hits |
| `app/paper-matching-engine/` | Crate lock, stdlib SHA-256, bounds, secrets | `PASS (Static)` | `Cargo.lock` v3, zero external deps, FIPS 180-4 SHA-256, `<= 64 KB` bound, `0` hardcoded credentials |
| `app/web-arena-ui/dist/` | Bundle exposure, origins, manifest, CSP | `PASS` | `0` secrets, `0` `eval(`/source maps/external CDNs, origins restricted to `arena.example.com` & `academy.example.com` |
| `app/{ai-literacy-tutor,ai-stop-audit,pii-tokenization-proxy}/` | AST wiring, PII/secret hygiene, lock hashes | `PASS` | All sibling modules wired into `main.py`, `0` hardcoded secrets/raw PII logs, `--hash=sha256:` lockfile verified |
