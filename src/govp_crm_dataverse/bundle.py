"""Logical evidence bundle: immutable event bytes plus its GOVP-1 proof."""

from __future__ import annotations

from dataclasses import dataclass

from .canonical import event_bytes, sha256_digest
from .models import EvidenceEvent
from .proof import GovpProofConfig, LocalKey, create_proof, verify_proof


@dataclass(frozen=True)
class EvidenceBundle:
    event: EvidenceEvent
    event_bytes: bytes
    event_digest: str
    govp_id: str
    proof_text: str

    @classmethod
    def create(
        cls, event: EvidenceEvent, key: LocalKey, config: GovpProofConfig
    ) -> "EvidenceBundle":
        exact_bytes = event_bytes(event)
        govp_id, proof_text = create_proof(event, key, config)
        ok, _ = verify_proof(proof_text, exact_bytes)
        if not ok:
            raise ValueError("newly created GOVP proof did not verify")
        return cls(event, exact_bytes, sha256_digest(exact_bytes), govp_id, proof_text)

    def verify(self) -> bool:
        if self.event_bytes != event_bytes(self.event):
            return False
        if self.event_digest != sha256_digest(self.event_bytes):
            return False
        ok, _ = verify_proof(self.proof_text, self.event_bytes)
        return ok
