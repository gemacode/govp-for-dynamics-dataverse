from __future__ import annotations

from govp import parse_record

from govp_crm_dataverse.bundle import EvidenceBundle
from govp_crm_dataverse.proof import verify_proof

from conftest import fixed_key, proof_config, sample_event


def test_bundle_verifies_with_public_govp_api() -> None:
    bundle = EvidenceBundle.create(sample_event(), fixed_key(), proof_config())
    fields = parse_record(bundle.proof_text)
    assert fields["govp-id"] == bundle.govp_id
    assert fields["asset-id"].startswith("crm-event-")
    assert bundle.verify()


def test_tampered_asset_fails() -> None:
    bundle = EvidenceBundle.create(sample_event(), fixed_key(), proof_config())
    ok, checks = verify_proof(bundle.proof_text, bundle.event_bytes + b" ")
    assert not ok
    assert checks["asset"] is False
