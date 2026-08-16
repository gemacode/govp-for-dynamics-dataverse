from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from govp_crm_dataverse.models import EventSource, EvidenceEvent
from govp_crm_dataverse.proof import GovpProofConfig, LocalKey


def fixed_key() -> LocalKey:
    return LocalKey(Ed25519PrivateKey.from_private_bytes(bytes(range(32))))


def proof_config() -> GovpProofConfig:
    return GovpProofConfig(
        canonical_base_url="https://evidence.example/.well-known/govp",
        publisher="GOVP CRM Test Issuer",
    )


def sample_event(sequence: int = 1) -> EvidenceEvent:
    return EvidenceEvent(
        sequence=sequence,
        epoch=1,
        kind="observation",
        subject="dataverse:00000000-0000-0000-0000-000000000001:opportunity:00000000-0000-0000-0000-000000000002",
        observed_at="2026-08-15T10:00:00Z",
        source=EventSource(
            environment_id="00000000-0000-0000-0000-000000000001",
            table="opportunity",
            api_version="v9.2",
            poll_interval_seconds=300,
        ),
        state={"amount": "125000.00", "name_sha256": "abc", "stage": "open"},
    )
