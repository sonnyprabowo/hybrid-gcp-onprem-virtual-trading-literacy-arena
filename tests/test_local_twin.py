"""Offline verification tests for the $0.00 local verification twin."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import threading
import urllib.error
import urllib.request

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCAL_COMPANION = REPO_ROOT / "local-companion"
MOCK_VLLM_SERVER_PATH = LOCAL_COMPANION / "mock-vllm" / "server.py"

OWNED_FILES = [
    LOCAL_COMPANION / "docker-compose.yml",
    LOCAL_COMPANION / "kind-cluster.yaml",
    LOCAL_COMPANION / "frr" / "frr.conf",
    LOCAL_COMPANION / "frr" / "daemons",
    LOCAL_COMPANION / "lgtm" / "prometheus.yml",
    LOCAL_COMPANION / "lgtm" / "loki-config.yaml",
    LOCAL_COMPANION / "lgtm" / "tempo-config.yaml",
    LOCAL_COMPANION / "mock-vllm" / "server.py",
    LOCAL_COMPANION / "mock-vllm" / "Dockerfile",
]

DIGEST_RE = re.compile(r"@sha256:([0-9a-f]{64})$")


def _load_compose() -> dict:
    raw = (LOCAL_COMPANION / "docker-compose.yml").read_text(encoding="utf-8")
    return yaml.safe_load(raw)


def _load_mock_vllm_module():
    spec = importlib.util.spec_from_file_location("mock_vllm_server", MOCK_VLLM_SERVER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["mock_vllm_server"] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("path", OWNED_FILES, ids=lambda p: p.relative_to(REPO_ROOT).as_posix())
def test_local_twin_files_exist_utf8_no_bom_lf(path: Path) -> None:
    assert path.is_file(), f"Missing local twin file: {path}"
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM forbidden in {path}"
    assert b"\r\n" not in raw, f"CRLF forbidden in {path}"
    raw.decode("utf-8")


def test_compose_services_digests_and_no_http_server_fakes() -> None:
    raw = (LOCAL_COMPANION / "docker-compose.yml").read_text(encoding="utf-8")
    assert "http.server" not in raw, "python -m http.server fakes are forbidden"
    compose = _load_compose()
    services = compose.get("services", {})
    assert isinstance(services, dict)

    expected_image_prefixes = {
        "frr": "quay.io/frrouting/frr:",
        "redpanda": "docker.redpanda.com/redpandadata/redpanda:",
        "mongodb": "mongo:",
        "postgres": "postgres:",
        "redis": "redis:",
        "prometheus": "prom/prometheus:",
        "loki": "grafana/loki:",
        "tempo": "grafana/tempo:",
        "grafana": "grafana/grafana:",
    }
    for svc_name, prefix in expected_image_prefixes.items():
        assert svc_name in services, f"Missing compose service: {svc_name}"
        image = str(services[svc_name].get("image", ""))
        assert image.startswith(prefix), f"{svc_name} image {image} must start with {prefix}"
        m = DIGEST_RE.search(image)
        assert m is not None, f"{svc_name} image must include @sha256:64-hex digest: {image}"
        digest = m.group(1)
        assert len(set(digest)) >= 8, f"Suspicious repeated digest on {svc_name}: {digest}"
        assert "0123456789abcdef" not in digest, f"Sequential digest forbidden on {svc_name}"

    expected_builds = {
        "mock-vllm": "./mock-vllm",
        "ai-literacy-tutor": "../app/ai-literacy-tutor",
        "paper-matching-engine": "../app/paper-matching-engine",
        "tournament-leaderboard": "../app/tournament-leaderboard",
        "pii-tokenization-proxy": "../app/pii-tokenization-proxy",
    }
    for svc_name, ctx in expected_builds.items():
        assert svc_name in services, f"Missing build compose service: {svc_name}"
        build_cfg = services[svc_name].get("build")
        actual_ctx = build_cfg.get("context") if isinstance(build_cfg, dict) else build_cfg
        assert actual_ctx == ctx, f"{svc_name} build context {actual_ctx!r} != {ctx!r}"


def test_compose_prometheus_nonroot_tmpfs_and_curl_free_healthchecks() -> None:
    compose = _load_compose()
    services = compose["services"]
    prom = services["prometheus"]
    assert str(prom.get("user")) == "65534:65534"
    tmpfs_list = prom.get("tmpfs", [])
    assert "/prometheus:uid=65534,gid=65534,mode=0755" in tmpfs_list
    prom_cmd = " ".join(str(x) for x in prom.get("command", []))
    assert "--storage.tsdb.retention.time=30d" in prom_cmd

    for svc_name, svc_cfg in services.items():
        hc = svc_cfg.get("healthcheck")
        if hc:
            hc_text = json.dumps(hc).lower()
            assert "curl" not in hc_text, f"curl forbidden in {svc_name} healthcheck"
            assert "wget" not in hc_text, f"wget forbidden in {svc_name} healthcheck"
            assert "http.server" not in hc_text

    dockerfile_text = (LOCAL_COMPANION / "mock-vllm" / "Dockerfile").read_text(encoding="utf-8").lower()
    assert "curl" not in dockerfile_text
    assert "wget" not in dockerfile_text


def test_kind_cluster_multinode_primary_dr_mirror() -> None:
    kind_cfg = yaml.safe_load((LOCAL_COMPANION / "kind-cluster.yaml").read_text(encoding="utf-8"))
    assert kind_cfg["kind"] == "Cluster"
    nodes = kind_cfg["nodes"]
    roles = [n["role"] for n in nodes]
    assert roles.count("control-plane") == 1
    assert roles.count("worker") >= 2
    labels = [n.get("labels", {}) for n in nodes if n["role"] == "worker"]
    regions = {lbl.get("topology.kubernetes.io/region") for lbl in labels}
    assert {"us-central1", "us-east4"}.issubset(regions)


def test_frr_bgp_bfd_and_default_route_deny() -> None:
    frr_conf = (LOCAL_COMPANION / "frr" / "frr.conf").read_text(encoding="utf-8")
    daemons = (LOCAL_COMPANION / "frr" / "daemons").read_text(encoding="utf-8")

    assert "bgpd=yes" in daemons
    assert "bfdd=yes" in daemons
    assert "router bgp 65200" in frr_conf
    assert "remote-as 65210" in frr_conf
    assert "detect-multiplier 3" in frr_conf
    assert "receive-interval 300" in frr_conf
    assert "transmit-interval 300" in frr_conf
    assert "169.254.65.1" in frr_conf
    assert "169.254.66.1" in frr_conf
    assert "10.144.0.0/16" in frr_conf
    assert "10.74.48.0/24" in frr_conf
    assert "10.75.48.0/24" in frr_conf
    assert re.search(r"ip prefix-list \S+ seq \d+ deny 0\.0\.0\.0/0", frr_conf)


def test_lgtm_30d_ttl_and_zero_raw_pii_labels() -> None:
    prom_cfg = yaml.safe_load((LOCAL_COMPANION / "lgtm" / "prometheus.yml").read_text(encoding="utf-8"))
    loki_cfg = yaml.safe_load((LOCAL_COMPANION / "lgtm" / "loki-config.yaml").read_text(encoding="utf-8"))
    tempo_cfg = yaml.safe_load((LOCAL_COMPANION / "lgtm" / "tempo-config.yaml").read_text(encoding="utf-8"))

    assert loki_cfg["limits_config"]["retention_period"] == "720h"
    assert loki_cfg["compactor"]["retention_enabled"] is True
    assert tempo_cfg["compactor"]["compaction"]["block_retention"] == "720h"

    prom_text = json.dumps(prom_cfg)
    assert "labeldrop" in prom_text
    assert "student_name" in prom_text
    assert len(prom_cfg.get("scrape_configs", [])) >= 3


def test_mock_vllm_live_http_endpoints_and_bounds() -> None:
    mod = _load_mock_vllm_module()
    server = mod.create_server(host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    try:
        with opener.open(f"{base_url}/health", timeout=3) as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["status"] == "ok"

        req = urllib.request.Request(
            f"{base_url}/v1/chat/completions",
            data=json.dumps({
                "model": "sovereign-literacy-tutor",
                "messages": [{"role": "user", "content": "Explain limit buy orders on VRTX-SIM"}],
                "max_tokens": 9999,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=3) as resp:
            assert resp.status == 200
            body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            assert "Article 50" in content
            assert "Not Investment Advice" in content
            assert body["usage"]["completion_tokens"] <= 400
            assert len(content.split()) <= 400

        bad_req = urllib.request.Request(
            f"{base_url}/v1/chat/completions",
            data=b"{not-valid-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            opener.open(bad_req, timeout=3)
        assert exc_info.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
