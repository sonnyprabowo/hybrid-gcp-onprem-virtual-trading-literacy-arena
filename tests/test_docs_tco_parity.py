"""Parity tests for README, architecture SVGs, Mermaid ADRs/Runbooks, and TCO model."""

from __future__ import annotations

import csv
import re
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

ADR_FILES = [
    REPO_ROOT / "docs/adr/ADR-001-one-way-diode-and-hybrid-ncc-havpn.md",
    REPO_ROOT / "docs/adr/ADR-002-sovereign-pii-proxy-and-ai-tutor-failover.md",
    REPO_ROOT / "docs/adr/ADR-003-polyglot-services-and-private-psc-stores.md",
]

RUNBOOK_FILES = [
    REPO_ROOT / "docs/runbooks/RB-01-ai-circuit-breaker-and-stop-button.md",
    REPO_ROOT / "docs/runbooks/RB-02-regional-failover-and-dr-promotion.md",
    REPO_ROOT / "docs/runbooks/RB-03-sandbox-finops-and-scoped-teardown.md",
]

PROOF_LINKS = [
    "docs/proof/offline-verification.md",
    "docs/proof/rea-hardening-audit.md",
    "docs/proof/a11y-and-replica-parity.md",
    "docs/proof/repo-hygiene-check.md",
    "docs/proof/manual-a11y-walkthrough.md",
    "docs/proof/live-cloud-drill.md",
]


def test_readme_concise_badges_picture_and_links() -> None:
    readme_path = REPO_ROOT / "README.md"
    assert readme_path.is_file(), "README.md must exist"
    text = readme_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    words = text.split()

    assert len(lines) <= 120, f"README.md exceeds 120 lines ({len(lines)})"
    assert len(words) <= 1400, f"README.md exceeds 1400 words ({len(words)})"

    badges = re.findall(r"!\[[^\]]*\]\((https://[^)]+)\)", text)
    assert len(badges) == 2, f"Expected exactly 2 badges, found {len(badges)}: {badges}"
    assert (
        "https://github.com/sonnyprabowo/hybrid-gcp-onprem-virtual-trading-literacy-arena/actions/workflows/ci-validate-lint.yml/badge.svg"
        in badges
    )
    assert "https://img.shields.io/badge/License-Apache_2.0-blue.svg" in badges

    assert "<picture>" in text and "</picture>" in text
    assert "docs/assets/architecture-dark.svg" in text
    assert "docs/assets/architecture-light.svg" in text

    for proof_path in PROOF_LINKS:
        assert proof_path in text, f"Missing proof link {proof_path} in README.md"
    for doc_path in [*ADR_FILES, *RUNBOOK_FILES]:
        rel = doc_path.relative_to(REPO_ROOT).as_posix()
        assert rel in text, f"Missing doc link {rel} in README.md"
    assert "docs/tco-cost-model.csv" in text
    assert "(LICENSE)" in text

    for snippet in ("$0.00/mo", "$50.00/mo", "$3,620 / mo", "600 GB/mo", "$55/mo", "$380/mo"):
        assert snippet in text, f"Missing FinOps guardrail snippet: {snippet}"


def test_architecture_svgs_exist_and_self_contained() -> None:
    for name in ("architecture-light.svg", "architecture-dark.svg"):
        svg_path = REPO_ROOT / "docs/assets" / name
        assert svg_path.is_file(), f"Missing {svg_path}"
        content = svg_path.read_text(encoding="utf-8")
        assert "<svg" in content and "</svg>" in content
        assert 'role="img"' in content
        assert "<title" in content and "<desc" in content
        assert "fonts.googleapis.com" not in content
        assert "fonts.gstatic.com" not in content


def test_adrs_and_runbooks_have_mermaid_and_cli_twins() -> None:
    for path in [*ADR_FILES, *RUNBOOK_FILES]:
        assert path.is_file(), f"Missing {path}"
        text = path.read_text(encoding="utf-8")
        assert "```mermaid" in text, f"Missing mermaid block in {path.name}"
        assert "flowchart TD" in text, f"Missing flowchart TD in {path.name}"
        assert "<picture>" not in text, f"Forbidden <picture> embed in {path.name}"

    for rb_path in RUNBOOK_FILES:
        text = rb_path.read_text(encoding="utf-8")
        assert "Single-Line Command:" in text, f"Missing Single-Line Command in {rb_path.name}"
        if "gcloud compute ssh" in text:
            assert "--zone=$(gcloud compute instances list" in text, (
                f"gcloud compute ssh in {rb_path.name} must use dynamic zone discovery"
            )


def test_tco_cost_model_matches_iac_and_budget_totals() -> None:
    csv_path = REPO_ROOT / "docs/tco-cost-model.csv"
    assert csv_path.is_file(), "docs/tco-cost-model.csv must exist"

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) >= 10
    planes = {row["plane"] for row in rows}
    assert planes == {"gcp", "ecosystem", "onprem"}

    prod_total = sum(Decimal(row["monthly_usd_prod"]) for row in rows)
    ci_total = sum(Decimal(row["monthly_usd_offline_ci"]) for row in rows)
    sandbox_total = sum(Decimal(row["monthly_usd_sandbox_cap"]) for row in rows)

    assert prod_total == Decimal("3620.00"), f"Expected 3620.00 prod TCO, got {prod_total}"
    assert ci_total == Decimal("0.00"), f"Expected 0.00 offline CI TCO, got {ci_total}"
    assert Decimal("0.00") < sandbox_total <= Decimal("50.00"), (
        f"Expected 0 < sandbox cap <= 50.00, got {sandbox_total}"
    )

    services_blob = " ".join(row["service"].lower() for row in rows)
    for expected in ("gke autopilot", "alloydb", "redis", "cloud run", "ncc", "mongodb atlas", "confluent", "grafana", "on-prem"):
        assert expected in services_blob, f"Missing IaC service family in TCO CSV: {expected}"
