"""Static verification tests for the hybrid GCP and on-premises Terraform stacks."""

from __future__ import annotations

from pathlib import Path
import re

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
INFRA_DIR = REPO_ROOT / "infra"

EXPECTED_FILES = {
    "gcp": [
        "versions.tf",
        "variables.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "ncc_havpn.tf",
        "psc_dns.tf",
        "gke_edge.tf",
        "alloydb_redis.tf",
        "cloudrun_ai.tf",
        "storage_bigquery_finops.tf",
        ".tflint.hcl",
        ".terraform.lock.hcl",
    ],
    "ecosystem": [
        "versions.tf",
        "variables.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "mongodb_atlas_psc.tf",
        "confluent_psc.tf",
        "grafana_lgtm.tf",
        ".terraform.lock.hcl",
    ],
    "onprem": [
        "versions.tf",
        "variables.tf",
        "outputs.tf",
        "terraform.tfvars.example",
        "frr_bgp_bfd.tf",
        "oneway_diode.tf",
        "pii_proxy_vllm.tf",
        ".terraform.lock.hcl",
    ],
}


def _read_stack(stack: str) -> str:
    stack_dir = INFRA_DIR / stack
    parts: list[str] = []
    for path in sorted(stack_dir.glob("*")):
        if path.is_file() and path.name != ".terraform.lock.hcl":
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


@pytest.mark.parametrize(
    ("stack", "filename"),
    [(stack, name) for stack, names in EXPECTED_FILES.items() for name in names],
)
def test_expected_infra_files_exist_utf8_lf(stack: str, filename: str) -> None:
    target = INFRA_DIR / stack / filename
    assert target.is_file(), f"Missing required Terraform file: {target}"
    raw = target.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM not allowed in {target}"
    assert b"\r\n" not in raw, f"CRLF line endings not allowed in {target}"
    raw.decode("utf-8")


def test_single_cloud_boundary_and_project_labels() -> None:
    disallowed_providers = [
        "aws_",
        "azurerm_",
        "oci_",
        "alicloud_",
        "cloudflare_",
        "privatelink",
        "localstack",
    ]
    for stack in EXPECTED_FILES:
        text = _read_stack(stack)
        lowered = text.lower()
        for provider_prefix in disallowed_providers:
            assert provider_prefix not in lowered, (
                f"Disallowed cloud provider reference '{provider_prefix}' found in infra/{stack}"
            )
        assert "virtual-trading-literacy-arena" in text


def test_gcp_ncc_havpn_and_psc_dns_architecture() -> None:
    gcp_text = _read_stack("gcp")
    assert "google_project_service" in gcp_text
    assert "ncc-arena-hub" in gcp_text
    assert "65210" in gcp_text
    assert "65200" in gcp_text

    for cidr in (
        "10.74.0.0/16",
        "10.74.0.0/20",
        "10.74.48.0/24",
        "10.74.64.0/24",
        "10.74.240.0/24",
        "10.75.0.0/16",
        "10.75.0.0/20",
        "10.75.48.0/24",
        "10.75.64.0/24",
        "10.75.240.0/24",
    ):
        assert cidr in gcp_text, f"Missing expected VPC/subnet CIDR {cidr}"

    assert "min_receive_interval" in gcp_text
    assert "min_transmit_interval" in gcp_text
    assert re.search(r"min_receive_interval\s*=\s*300", gcp_text)
    assert re.search(r"min_transmit_interval\s*=\s*300", gcp_text)
    assert re.search(r"multiplier\s*=\s*3", gcp_text)

    assert "enable_4_tunnel_full_mesh" in gcp_text
    for apipa in ("169.254.65.0/30", "169.254.66.0/30", "169.254.85.0/30", "169.254.86.0/30"):
        assert apipa in gcp_text, f"Missing HA VPN APIPA CIDR {apipa}"

    assert "allow_psc_global_access" in gcp_text
    for vip in ("10.74.240.10", "10.75.240.10", "10.74.240.20", "10.75.240.20"):
        assert vip in gcp_text, f"Missing PSC VIP {vip}"

    for host in (
        "arena.example.com",
        "academy.example.com",
        "arena.example.internal",
        "llm.example.internal",
        "198.51.100.13",
        "10.144.20.20",
    ):
        assert host in gcp_text, f"Missing DNS host or target {host}"


def test_gcp_gke_edge_alloydb_redis_cloudrun_storage_finops() -> None:
    gcp_text = _read_stack("gcp")

    assert "enable_autopilot" in gcp_text
    assert "EXTERNAL_MANAGED" in gcp_text
    assert re.search(r"check_interval_sec\s*=\s*5", gcp_text)
    assert re.search(r"unhealthy_threshold\s*=\s*3", gcp_text)
    assert "/api/v1/readyz" in gcp_text
    assert "enable_cdn" in gcp_text
    assert "google_compute_security_policy" in gcp_text

    assert "google_alloydb_cluster" in gcp_text
    assert "google_alloydb_instance" in gcp_text
    assert "READ_POOL" in gcp_text
    assert "deletion_protection" in gcp_text
    assert "google_redis_cluster" in gcp_text
    assert "SERVER_AUTHENTICATION" in gcp_text

    assert "google_cloud_run_v2_service" in gcp_text
    assert "ai-literacy-tutor" in gcp_text
    assert "PRIVATE_RANGES_ONLY" in gcp_text
    assert "MODEL_ARMOR" in gcp_text

    assert "google_storage_bucket" in gcp_text
    assert "94608000" in gcp_text
    assert 'public_access_prevention' in gcp_text
    assert "uniform_bucket_level_access" in gcp_text
    assert "google_bigquery_dataset" in gcp_text
    assert "google_bigquery_table" in gcp_text
    assert "google_billing_budget" in gcp_text
    assert "0.2" in gcp_text and "0.5" in gcp_text and "1.0" in gcp_text
    assert "google_iam_workload_identity_pool" in gcp_text
    assert "google_iam_workload_identity_pool_provider" in gcp_text


def test_ecosystem_private_psc_and_observability() -> None:
    eco_text = _read_stack("ecosystem")
    assert re.search(r"public_ip_access_lists\s*=\s*\[\s*\]", eco_text)
    assert re.search(r"public_ip_allowlists\s*=\s*\[\s*\]", eco_text)
    assert "0.0.0.0/0" not in eco_text
    assert "cluster_linking" in eco_text.lower()
    assert "10.74.240.10" in eco_text
    assert "10.75.240.10" in eco_text
    assert "10.74.240.20" in eco_text
    assert "10.75.240.20" in eco_text
    assert "30" in eco_text
    assert "grafana" in eco_text.lower()


def test_onprem_frr_diode_and_pii_proxy_vllm() -> None:
    onprem_text = _read_stack("onprem")
    assert "65200" in onprem_text
    assert "65210" in onprem_text
    assert "deny 0.0.0.0/0" in onprem_text
    assert "10.144.10.0/24" in onprem_text
    assert "DROP" in onprem_text
    assert "10.144.20.0/24" in onprem_text
    assert "10.144.20.20" in onprem_text
    assert "vllm" in onprem_text.lower()


@pytest.mark.parametrize("stack", ["gcp", "ecosystem", "onprem"])
def test_terraform_lockfile_has_multi_platform_hashes(stack: str) -> None:
    lockfile = INFRA_DIR / stack / ".terraform.lock.hcl"
    content = lockfile.read_text(encoding="utf-8")
    assert 'provider "registry.terraform.io/hashicorp/' in content
    assert "h1:" in content
    assert "zh:" in content
