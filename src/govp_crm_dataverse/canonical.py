"""Deterministic event serialization using the pinned GOVP JSON profile."""

from __future__ import annotations

import hashlib

from govp import canonical_json

from .models import EvidenceEvent


def event_bytes(event: EvidenceEvent) -> bytes:
    value = event.model_dump(mode="json", by_alias=True)
    return (canonical_json(value) + "\n").encode("utf-8")


def sha256_digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def asset_id_for(event: EvidenceEvent) -> str:
    digest = sha256_digest(event_bytes(event)).removeprefix("sha256:")
    return f"crm-event-{digest[:24]}"
