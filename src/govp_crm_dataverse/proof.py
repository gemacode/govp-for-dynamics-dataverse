"""GOVP-1 proof construction and verification."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from govp import parse_record, serialize_record, sign_record, verify

from .canonical import asset_id_for, event_bytes
from .models import EvidenceEvent
from .profile import ASSET_TYPE, PROFILE


@dataclass(frozen=True)
class GovpProofConfig:
    canonical_base_url: str
    publisher: str

    def proof_url(self, govp_id: str) -> str:
        return f"{self.canonical_base_url.rstrip('/')}/records/{govp_id}.govp"

    def evidence_url(self, asset_id: str) -> str:
        return f"{self.canonical_base_url.rstrip('/')}/events/{asset_id}.json"


class LocalKey:
    """Development-only Ed25519 key stored as an unencrypted PKCS8 PEM."""

    def __init__(self, private_key: Ed25519PrivateKey):
        self.private_key = private_key

    @classmethod
    def generate(cls, path: Path) -> "LocalKey":
        path.parent.mkdir(parents=True, exist_ok=True)
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        path.write_bytes(pem)
        os.chmod(path, 0o600)
        return cls(key)

    @classmethod
    def load(cls, path: Path) -> "LocalKey":
        mode = path.stat().st_mode & 0o777
        if mode & 0o077:
            raise PermissionError(f"private key permissions must be 0600, got {mode:04o}")
        key = serialization.load_pem_private_key(path.read_bytes(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise TypeError("private key must be Ed25519")
        return cls(key)


def create_proof(
    event: EvidenceEvent, key: LocalKey, config: GovpProofConfig
) -> tuple[str, str]:
    asset = event_bytes(event)
    asset_id = asset_id_for(event)
    unsigned = {
        "version": "GOVP-1",
        "canonical": config.proof_url("pending"),
        "publisher": config.publisher,
        "asset-type": ASSET_TYPE,
        "asset-id": asset_id,
        "asset-sha256": hashlib.sha256(asset).hexdigest(),
        "evidence": config.evidence_url(asset_id),
        "profile": PROFILE,
    }
    provisional = sign_record(unsigned, key.private_key)
    govp_id = provisional["govp-id"]
    unsigned["canonical"] = config.proof_url(govp_id)
    signed = sign_record(unsigned, key.private_key)
    return govp_id, serialize_record(signed)


def verify_proof(proof_text: str, asset: bytes) -> tuple[bool, dict[str, bool | None]]:
    result = verify(parse_record(proof_text), asset_bytes=asset)
    return result.ok, result.checks
