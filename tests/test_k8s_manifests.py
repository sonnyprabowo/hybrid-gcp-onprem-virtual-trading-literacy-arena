"""Kubernetes base and regional overlay manifest validation suite."""

from __future__ import annotations

import ipaddress
import json
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
K8S_BASE = REPO_ROOT / "k8s" / "base"
K8S_PRIMARY = REPO_ROOT / "k8s" / "overlays" / "gcp-primary-arena"
K8S_DR = REPO_ROOT / "k8s" / "overlays" / "gcp-dr-arena"

WORKLOAD_PORTS = {
    "paper-matching-engine": 8081,
    "tournament-leaderboard": 8082,
    "web-arena-ui": 3000,
}

REVERSE_DIODE_NET = ipaddress.ip_network("10.144.10.0/24")
ALLOWED_GCP_DATA_NETS = {
    ipaddress.ip_network("10.74.64.0/24"),
    ipaddress.ip_network("10.75.64.0/24"),
    ipaddress.ip_network("10.74.240.10/32"),
    ipaddress.ip_network("10.75.240.10/32"),
    ipaddress.ip_network("10.74.240.20/32"),
    ipaddress.ip_network("10.75.240.20/32"),
}


def _parse_cpu_millicores(value: str | int | float) -> int:
    raw = str(value).strip()
    if raw.endswith("m"):
        return int(raw[:-1])
    return int(float(raw) * 1000)


def _parse_memory_bytes(value: str | int) -> int:
    raw = str(value).strip()
    units = {
        "Ki": 1024,
        "Mi": 1024**2,
        "Gi": 1024**3,
        "Ti": 1024**4,
        "K": 1000,
        "M": 1000**2,
        "G": 1000**3,
    }
    for suffix, mult in units.items():
        if raw.endswith(suffix):
            return int(float(raw[: -len(suffix)]) * mult)
    return int(raw)


def _render_kustomize(target_dir: Path) -> list[dict[str, Any]]:
    assert target_dir.is_dir(), f"Missing kustomize directory: {target_dir}"
    proc = subprocess.run(
        ["kubectl", "kustomize", str(target_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"kubectl kustomize failed for {target_dir}: {proc.stderr}"
    docs = [doc for doc in yaml.safe_load_all(proc.stdout) if doc]
    assert docs, f"No resources rendered for {target_dir}"
    return docs


def _by_kind_name(docs: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (doc["kind"], doc["metadata"]["name"]): doc
        for doc in docs
        if "kind" in doc and "metadata" in doc
    }


def _env_map(container: dict[str, Any]) -> dict[str, str]:
    return {item["name"]: str(item.get("value", "")) for item in container.get("env", [])}


@pytest.mark.parametrize(
    "overlay_dir",
    [K8S_BASE, K8S_PRIMARY, K8S_DR],
    ids=["base", "gcp-primary-arena", "gcp-dr-arena"],
)
def test_kustomize_build_succeeds(overlay_dir: Path) -> None:
    docs = _render_kustomize(overlay_dir)
    resources = _by_kind_name(docs)
    assert ("Namespace", "virtual-trading-arena") in resources
    for name in WORKLOAD_PORTS:
        assert ("Deployment", name) in resources
        assert ("Service", name) in resources
        assert ("ServiceAccount", name) in resources
        assert ("HorizontalPodAutoscaler", name) in resources
        assert ("PodDisruptionBudget", name) in resources


@pytest.mark.parametrize("overlay_dir", [K8S_BASE, K8S_PRIMARY, K8S_DR])
def test_workload_security_probes_resources_and_digests(overlay_dir: Path) -> None:
    docs = _render_kustomize(overlay_dir)
    resources = _by_kind_name(docs)
    seen_digests: set[str] = set()

    for name, expected_port in WORKLOAD_PORTS.items():
        sa = resources[("ServiceAccount", name)]
        assert sa.get("automountServiceAccountToken") is False

        dep = resources[("Deployment", name)]
        pod_spec = dep["spec"]["template"]["spec"]
        assert pod_spec["serviceAccountName"] == name
        assert pod_spec.get("automountServiceAccountToken") is False

        pod_sc = pod_spec.get("securityContext", {})
        assert pod_sc.get("runAsNonRoot") is True
        assert pod_sc.get("runAsUser") == 10001
        assert pod_sc.get("seccompProfile", {}).get("type") == "RuntimeDefault"

        volumes = {v["name"]: v for v in pod_spec.get("volumes", [])}
        assert "tmp" in volumes and "emptyDir" in volumes["tmp"]

        containers = pod_spec.get("containers", [])
        assert len(containers) == 1
        c = containers[0]

        image = c["image"]
        match = re.search(r"@sha256:([0-9a-f]{64})$", image)
        assert match is not None, f"Image must be pinned by @sha256 digest: {image}"
        digest = match.group(1)
        assert len(set(digest)) > 6, f"Digest looks synthetic/repeated: {digest}"
        assert not digest.startswith("0123456789abcdef"), f"Sequential digest disallowed: {digest}"
        seen_digests.add(digest)

        ports = c.get("ports", [])
        assert any(p["containerPort"] == expected_port and p.get("protocol") == "TCP" for p in ports)

        csc = c.get("securityContext", {})
        assert csc.get("runAsNonRoot") is True
        assert csc.get("runAsUser") == 10001
        assert csc.get("allowPrivilegeEscalation") is False
        assert csc.get("readOnlyRootFilesystem") is True
        assert csc.get("capabilities", {}).get("drop") == ["ALL"]
        assert csc.get("seccompProfile", {}).get("type") == "RuntimeDefault"

        mounts = {m["mountPath"]: m for m in c.get("volumeMounts", [])}
        assert "/tmp" in mounts

        res = c.get("resources", {})
        req = res.get("requests", {})
        lim = res.get("limits", {})
        assert _parse_memory_bytes(req["memory"]) <= _parse_memory_bytes(lim["memory"])
        assert _parse_cpu_millicores(req["cpu"]) <= _parse_cpu_millicores(lim["cpu"])

        probe = c.get("readinessProbe", {})
        assert probe.get("httpGet", {}).get("path") == "/api/v1/readyz"
        assert probe.get("periodSeconds") == 5
        assert probe.get("failureThreshold") == 3
        assert probe.get("timeoutSeconds") == 2

    assert len(seen_digests) == len(WORKLOAD_PORTS)


@pytest.mark.parametrize("overlay_dir", [K8S_BASE, K8S_PRIMARY, K8S_DR])
def test_services_zonal_neg_hpa_and_pdb(overlay_dir: Path) -> None:
    docs = _render_kustomize(overlay_dir)
    resources = _by_kind_name(docs)

    for name, expected_port in WORKLOAD_PORTS.items():
        svc = resources[("Service", name)]
        neg_raw = svc["metadata"].get("annotations", {}).get("cloud.google.com/neg")
        assert neg_raw is not None
        assert json.loads(neg_raw) == {"ingress": True}
        ports = svc["spec"]["ports"]
        assert ports
        for port in ports:
            assert port.get("protocol") == "TCP"
        assert any(p["targetPort"] == expected_port for p in ports)

        hpa = resources[("HorizontalPodAutoscaler", name)]
        assert hpa["apiVersion"] == "autoscaling/v2"
        assert hpa["spec"]["scaleTargetRef"]["name"] == name
        assert hpa["spec"]["minReplicas"] >= 2

        pdb = resources[("PodDisruptionBudget", name)]
        assert pdb["apiVersion"] == "policy/v1"
        assert pdb["spec"].get("minAvailable") == 1


@pytest.mark.parametrize("overlay_dir", [K8S_BASE, K8S_PRIMARY, K8S_DR])
def test_network_policies_and_diode_block(overlay_dir: Path) -> None:
    docs = _render_kustomize(overlay_dir)
    resources = _by_kind_name(docs)

    deny = resources[("NetworkPolicy", "default-deny-all")]
    assert deny["spec"].get("podSelector") == {}
    assert set(deny["spec"].get("policyTypes", [])) == {"Ingress", "Egress"}
    assert "ingress" not in deny["spec"]
    assert "egress" not in deny["spec"]

    egress_pol = resources[("NetworkPolicy", "allow-gcp-private-data-egress")]
    blocked_anno = egress_pol["metadata"].get("annotations", {}).get(
        "security.virtual-trading-arena.io/blocked-egress-cidrs", ""
    )
    assert "10.144.10.0/24" in blocked_anno

    for rule in egress_pol["spec"].get("egress", []):
        for peer in rule.get("to", []):
            if "ipBlock" in peer:
                net = ipaddress.ip_network(peer["ipBlock"]["cidr"])
                assert net != ipaddress.ip_network("0.0.0.0/0")
                assert not net.overlaps(REVERSE_DIODE_NET)
                assert net in ALLOWED_GCP_DATA_NETS


def test_regional_overlays_isolation() -> None:
    expected = {
        K8S_PRIMARY: {
            "region": "us-central1",
            "atlas": "10.74.240.10:27017",
            "confluent": "10.74.240.20:9092",
            "alloydb": "10.74.64.10",
            "redis": "10.74.64.20",
            "allowed_prefix": "10.74.",
            "forbidden_prefix": "10.75.",
        },
        K8S_DR: {
            "region": "us-east4",
            "atlas": "10.75.240.10:27017",
            "confluent": "10.75.240.20:9092",
            "alloydb": "10.75.64.10",
            "redis": "10.75.64.20",
            "allowed_prefix": "10.75.",
            "forbidden_prefix": "10.74.",
        },
    }

    for overlay_dir, cfg in expected.items():
        docs = _render_kustomize(overlay_dir)
        resources = _by_kind_name(docs)
        for name in WORKLOAD_PORTS:
            dep = resources[("Deployment", name)]
            env = _env_map(dep["spec"]["template"]["spec"]["containers"][0])
            assert env.get("APP_REGION") == cfg["region"]
            assert env.get("ATLAS_PSC_ENDPOINT") == cfg["atlas"]
            assert env.get("CONFLUENT_PSC_ENDPOINT") == cfg["confluent"]
            assert env.get("ALLOYDB_HOST") == cfg["alloydb"]
            assert env.get("REDIS_HOST") == cfg["redis"]
            assert env.get("PEER_REGION_READINESS_ISOLATED") == "true"

        egress_pol = resources[("NetworkPolicy", "allow-gcp-private-data-egress")]
        cidrs = [
            peer["ipBlock"]["cidr"]
            for rule in egress_pol["spec"].get("egress", [])
            for peer in rule.get("to", [])
            if "ipBlock" in peer
        ]
        assert cidrs
        assert all(c.startswith(cfg["allowed_prefix"]) for c in cidrs)
        assert all(not c.startswith(cfg["forbidden_prefix"]) for c in cidrs)


def test_manifest_encoding_utf8_lf() -> None:
    files = list((REPO_ROOT / "k8s").rglob("*.yaml"))
    assert files, "Expected Kubernetes YAML files under k8s/"
    for path in files:
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {path}"
        assert b"\r\n" not in raw, f"CRLF found in {path}"
        raw.decode("utf-8")
