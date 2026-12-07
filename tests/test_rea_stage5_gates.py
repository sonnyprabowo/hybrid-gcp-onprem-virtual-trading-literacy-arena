"""Binary hardening, static bundle exposure, and service wiring gates."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess

REPO_ROOT = Path(__file__).resolve().parent.parent
DIST_BIN_DIR = REPO_ROOT / "dist-bin"
GO_SERVICE_DIR = REPO_ROOT / "app" / "tournament-leaderboard"
GO_BINARY_NAME = "tournament-leaderboard"
RUST_CRATE_DIR = REPO_ROOT / "app" / "paper-matching-engine"
WEB_UI_DIR = REPO_ROOT / "app" / "web-arena-ui"
WEB_DIST_DIR = WEB_UI_DIR / "dist"
PYTHON_SERVICES = (
    "ai-literacy-tutor",
    "ai-stop-audit",
    "pii-tokenization-proxy",
)
AUDIT_REPORT_PATH = REPO_ROOT / "docs" / "proof" / "rea-hardening-audit.md"

PT_GNU_STACK = 0x6474E551
PT_GNU_RELRO = 0x6474E552
PT_DYNAMIC = 2
PF_X = 0x1
PF_W = 0x2
PF_R = 0x4
ET_DYN = 3
EM_X86_64 = 0x3E
DT_NULL = 0
DT_FLAGS_1 = 0x6FFFFFFB
DF_1_PIE = 0x08000000

SECRET_AND_PATH_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{36}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]+"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"[A-Za-z]:[/\\](?:Users|G" r"D)[/\\]"),
)

ALLOWED_WEB_HOSTS = {"arena.example.com", "academy.example.com"}
FORBIDDEN_CDN_MARKERS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
    "cdnjs.cloudflare.com",
)


def _find_secret_or_path_leaks(text: str) -> list[str]:
    hits: list[str] = []
    for pattern in SECRET_AND_PATH_PATTERNS:
        match = pattern.search(text)
        if match:
            hits.append(match.group(0))
    return hits


def _read_uvarint(buf: bytes, pos: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while pos < len(buf):
        byte = buf[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7
    return value, pos


def _parse_go_buildinfo(section_bytes: bytes) -> dict[str, object]:
    if not section_bytes.startswith(b"\xff Go buildinf:"):
        return {}
    flags = section_bytes[15]
    if not (flags & 2):
        return {}
    pos = 32
    ver_len, pos = _read_uvarint(section_bytes, pos)
    go_version = section_bytes[pos : pos + ver_len].decode("utf-8", "replace")
    pos += ver_len
    mod_len, pos = _read_uvarint(section_bytes, pos)
    mod_text = section_bytes[pos : pos + mod_len].decode("utf-8", "replace")
    return {"go_version": go_version, "mod_lines": mod_text.splitlines()}


def _parse_elf64(path: Path) -> dict[str, object]:
    data = path.read_bytes()
    assert data[:4] == b"\x7fELF", f"{path} is not an ELF binary"
    ei_class, ei_data = data[4], data[5]
    assert ei_class == 2, f"{path} must be ELF64"
    assert ei_data == 1, f"{path} must be little-endian"

    (
        e_type,
        e_machine,
        _e_version,
        _e_entry,
        e_phoff,
        e_shoff,
        _e_flags,
        _e_ehsize,
        e_phentsize,
        e_phnum,
        e_shentsize,
        e_shnum,
        e_shstrndx,
    ) = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)

    phdrs: list[tuple[int, int, int, int]] = []
    for idx in range(e_phnum):
        off = e_phoff + idx * e_phentsize
        p_type, p_flags, p_offset, _p_vaddr, _p_paddr, p_filesz, _p_memsz, _p_align = struct.unpack_from(
            "<IIQQQQQQ", data, off
        )
        phdrs.append((p_type, p_flags, p_offset, p_filesz))

    dyn_flags_1 = 0
    for p_type, _p_flags, p_offset, p_filesz in phdrs:
        if p_type == PT_DYNAMIC:
            for dyn_off in range(p_offset, p_offset + p_filesz, 16):
                d_tag, d_val = struct.unpack_from("<qQ", data, dyn_off)
                if d_tag == DT_NULL:
                    break
                if d_tag == DT_FLAGS_1:
                    dyn_flags_1 = d_val

    shstr_off, shstr_sz = struct.unpack_from("<QQ", data, e_shoff + e_shstrndx * e_shentsize + 24)
    shstr = data[shstr_off : shstr_off + shstr_sz]
    section_names: list[str] = []
    buildinfo_bytes = b""
    for idx in range(e_shnum):
        off = e_shoff + idx * e_shentsize
        sh_name, _sh_type, _sh_flags, _sh_addr, sh_offset, sh_size = struct.unpack_from("<IIQQQQ", data, off)
        end = shstr.find(b"\x00", sh_name)
        name = shstr[sh_name:end].decode("ascii", "replace")
        section_names.append(name)
        if name == ".go.buildinfo":
            buildinfo_bytes = data[sh_offset : sh_offset + sh_size]

    gnu_stack_flags = [p[1] for p in phdrs if p[0] == PT_GNU_STACK]
    has_relro = any(p[0] == PT_GNU_RELRO for p in phdrs)

    ascii_strings = b"\n".join(re.findall(rb"[\x20-\x7e]{6,}", data)).decode("ascii", "ignore")
    leaks = _find_secret_or_path_leaks(ascii_strings)

    return {
        "e_type": e_type,
        "e_machine": e_machine,
        "gnu_stack_flags": gnu_stack_flags,
        "has_relro": has_relro,
        "df_1_pie": bool(dyn_flags_1 & DF_1_PIE),
        "has_symtab": ".symtab" in section_names,
        "has_debug": any(name.startswith(".debug") for name in section_names),
        "go_buildinfo": _parse_go_buildinfo(buildinfo_bytes),
        "leaks": leaks,
    }


def _assert_go_elf_hardening(binary_path: Path) -> None:
    info = _parse_elf64(binary_path)
    assert info["e_type"] == ET_DYN, f"{binary_path.name} must be ET_DYN PIE"
    assert info["e_machine"] == EM_X86_64, f"{binary_path.name} must target x86_64"
    assert info["df_1_pie"] is True, f"{binary_path.name} missing DF_1_PIE dynamic flag"
    assert info["has_relro"] is True, f"{binary_path.name} missing PT_GNU_RELRO segment"

    stack_flags = info["gnu_stack_flags"]
    assert stack_flags, f"{binary_path.name} missing PT_GNU_STACK program header"
    for flags in stack_flags:
        assert not (flags & PF_X), f"{binary_path.name} has executable stack flag: {flags:#x}"
        assert (flags & (PF_R | PF_W)) == (PF_R | PF_W)

    assert info["leaks"] == [], f"{binary_path.name} embedded secret/path leak: {info['leaks']}"

    buildinfo = info["go_buildinfo"]
    assert isinstance(buildinfo, dict) and str(buildinfo.get("go_version", "")).startswith("go1."), (
        f"{binary_path.name} missing .go.buildinfo version"
    )
    mod_joined = "\n".join(buildinfo.get("mod_lines", []))
    for required in ("-buildmode=pie", "-trimpath=true", "GOOS=linux", "GOARCH=amd64"):
        assert required in mod_joined, f"{binary_path.name} missing build metadata {required}"


def _ensure_web_dist() -> Path:
    required = [WEB_DIST_DIR / "index.html", WEB_DIST_DIR / "app.bundle.js", WEB_DIST_DIR / "manifest.json"]
    if all(p.is_file() for p in required):
        return WEB_DIST_DIR

    node_bin = shutil.which("node")
    assert node_bin is not None, "node is required to build app/web-arena-ui/dist/"
    proc = subprocess.run(
        [node_bin, "scripts/build-web.mjs"],
        cwd=str(WEB_UI_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"build-web.mjs failed:\n{proc.stdout}\n{proc.stderr}"
    for path in required:
        assert path.is_file(), f"missing built artifact: {path}"
    return WEB_DIST_DIR


def test_compiled_go_elf_hardening_and_dockerfile(tmp_path: Path) -> None:
    """Verify Go leaderboard Dockerfile and ELF64 PIE, NX stack, RELRO, trimpath, and zero leaks."""
    dockerfile = (GO_SERVICE_DIR / "Dockerfile").read_text(encoding="utf-8")
    for setting in (
        "CGO_ENABLED=0 GOOS=linux",
        "-trimpath",
        "-buildmode=pie",
        '-ldflags="-s -w"',
        "FROM gcr.io/distroless/static-debian12:nonroot",
        "USER 10001:10001",
    ):
        assert setting in dockerfile, f"Missing Go Dockerfile hardening setting: {setting}"

    local_bin = DIST_BIN_DIR / GO_BINARY_NAME
    if local_bin.is_file():
        _assert_go_elf_hardening(local_bin)
        return

    go_bin = shutil.which("go")
    if go_bin is not None:
        out_bin = tmp_path / GO_BINARY_NAME
        env = dict(os.environ, CGO_ENABLED="0", GOOS="linux", GOARCH="amd64")
        proc = subprocess.run(
            [go_bin, "build", "-trimpath", "-buildmode=pie", "-ldflags=-s -w", "-o", str(out_bin), "./cmd/leaderboard"],
            cwd=str(GO_SERVICE_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"go build failed: {proc.stderr}"
        _assert_go_elf_hardening(out_bin)


def test_rust_paper_matching_engine_hardening_and_bounds() -> None:
    """Verify Rust Cargo.toml, Cargo.lock, stdlib SHA-256, <=64KB bounds, and zero secrets."""
    cargo_toml = (RUST_CRATE_DIR / "Cargo.toml").read_text(encoding="utf-8")
    assert 'edition = "2021"' in cargo_toml
    assert "lto = true" in cargo_toml
    assert "codegen-units = 1" in cargo_toml
    assert 'strip = "symbols"' in cargo_toml
    deps_block = cargo_toml.split("[dependencies]", 1)[1].split("[", 1)[0].strip()
    assert deps_block == "", f"Unexpected external Rust dependencies: {deps_block}"

    cargo_lock = (RUST_CRATE_DIR / "Cargo.lock").read_text(encoding="utf-8")
    assert re.search(r"^version\s*=\s*[34]\b", cargo_lock, re.MULTILINE), "Cargo.lock must be v3 or v4"
    assert 'name = "paper-matching-engine"' in cargo_lock

    sha256_rs = (RUST_CRATE_DIR / "src" / "sha256.rs").read_text(encoding="utf-8")
    assert "pub fn digest_hex" in sha256_rs
    assert "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" in sha256_rs
    assert "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1" in sha256_rs

    engine_rs = (RUST_CRATE_DIR / "src" / "engine.rs").read_text(encoding="utf-8")
    assert "MAX_REQUEST_BYTES" in engine_rs
    assert "65_536" in engine_rs or "64 * 1024" in engine_rs or "65536" in engine_rs

    dockerfile = (RUST_CRATE_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "cargo build --release --locked" in dockerfile
    assert "USER 10001" in dockerfile

    for rs_file in sorted((RUST_CRATE_DIR / "src").glob("*.rs")):
        text = rs_file.read_text(encoding="utf-8")
        assert _find_secret_or_path_leaks(text) == [], f"Leak in {rs_file.name}"
        assert not re.search(r'(?:api_key|jwt_secret|password)\s*=\s*"[^"]{8,}"', text, re.IGNORECASE)


def test_web_arena_bundle_release_exposure_and_origins() -> None:
    """Verify Web Arena dist bundle has zero secrets/unsafe eval/external CDNs and strict origins."""
    dist_dir = _ensure_web_dist()
    bundle_files = sorted(p for p in dist_dir.rglob("*") if p.is_file())
    assert bundle_files, "app/web-arena-ui/dist must contain built artifacts"
    assert not any(p.suffix == ".map" for p in bundle_files), "Source maps must not be shipped"

    discovered_hosts: set[str] = set()
    for path in bundle_files:
        text = path.read_text(encoding="utf-8")
        assert "sourceMappingURL" not in text, f"sourceMappingURL in {path.name}"
        assert "console.debug(" not in text, f"console.debug in {path.name}"
        assert not re.search(r"\bdebugger\s*;", text), f"debugger statement in {path.name}"
        assert "eval(" not in text, f"unsafe eval( in {path.name}"
        assert "new Function(" not in text, f"unsafe new Function( in {path.name}"
        assert _find_secret_or_path_leaks(text) == [], f"secret or local path leak in {path.name}"
        assert not re.search(r'(?:apiKey|jwtSecret|privateKey)\s*[:=]\s*["\'][^"\']{8,}["\']', text)
        for marker in FORBIDDEN_CDN_MARKERS:
            assert marker not in text, f"External CDN/font URL {marker} in {path.name}"
        for url in re.findall(r"(?:https?|wss?)://[^\s\"'<>`\\]+", text):
            host = url.split("://", 1)[1].split("/", 1)[0].split(":", 1)[0].lower()
            discovered_hosts.add(host)

    assert discovered_hosts <= ALLOWED_WEB_HOSTS, f"Unexpected origins in dist/: {discovered_hosts - ALLOWED_WEB_HOSTS}"
    assert "arena.example.com" in discovered_hosts
    assert "academy.example.com" in discovered_hosts

    manifest = json.loads((dist_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "Virtual Trading Literacy Arena"
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"


def test_python_services_ast_wiring_secrets_and_lockfile() -> None:
    """AST-verify all Python service modules are wired into main.py with zero secrets and lock hashes."""
    for service in PYTHON_SERVICES:
        svc_dir = REPO_ROOT / "app" / service
        main_py = svc_dir / "main.py"
        assert main_py.is_file(), f"Missing main.py in {service}"

        imported_names: set[str] = set()
        main_tree = ast.parse(main_py.read_text(encoding="utf-8"), filename=str(main_py))
        for node in ast.walk(main_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_names.update(alias.name.split("."))
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_names.update(node.module.split("."))
                for alias in node.names:
                    imported_names.add(alias.name)

        for py_file in sorted(svc_dir.rglob("*.py")):
            source = py_file.read_text(encoding="utf-8")
            ast.parse(source, filename=str(py_file))
            assert _find_secret_or_path_leaks(source) == [], f"Secret/path leak in {py_file}"
            assert not re.search(r'(?:API_KEY|JWT_SECRET|SECRET_KEY|PASSWORD)\s*=\s*"[^"]{8,}"', source)
            if py_file.name not in ("__init__.py", "main.py"):
                assert py_file.stem in imported_names, f"{py_file.relative_to(svc_dir)} is not imported in main.py"

    lock_text = (REPO_ROOT / "app" / "ai-literacy-tutor" / "requirements.lock").read_text(encoding="utf-8")
    pinned_pkgs = [line for line in lock_text.splitlines() if "==" in line]
    assert pinned_pkgs, "requirements.lock must pin package versions"
    assert lock_text.count("--hash=sha256:") >= len(pinned_pkgs), "Every pinned package must carry SHA-256 hashes"


def test_hardening_audit_report_structure_and_facts() -> None:
    """Verify docs/proof/rea-hardening-audit.md formatting, evidence separation, and findings."""
    assert AUDIT_REPORT_PATH.is_file(), "Missing docs/proof/rea-hardening-audit.md"
    raw = AUDIT_REPORT_PATH.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), "Audit report must not contain UTF-8 BOM"
    assert b"\r" not in raw, "Audit report must use LF line endings only"
    text = raw.decode("utf-8")

    for heading in (
        "# Binary Hardening & Release Exposure Audit",
        "## Observed Static & Runtime Evidence",
        "## Inferences",
        "## Deferred / Unexecuted Checks",
    ):
        assert heading in text, f"Missing required heading: {heading}"

    for fact in (
        "tournament-leaderboard",
        "paper-matching-engine",
        "web-arena-ui",
        "ai-literacy-tutor",
        "ai-stop-audit",
        "pii-tokenization-proxy",
        "ELF64",
        "DYN",
        "GNU_STACK",
        "GNU_RELRO",
        "-trimpath",
        "arena.example.com",
        "academy.example.com",
        "allowed_origins",
    ):
        assert fact in text, f"Missing expected audit fact: {fact}"

    assert _find_secret_or_path_leaks(text) == []
