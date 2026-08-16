from __future__ import annotations

import pytest

from govp_crm_dataverse.canonical import event_bytes, sha256_digest
from govp_crm_dataverse.models import EvidenceEvent

from conftest import sample_event


def test_event_bytes_are_deterministic() -> None:
    first = sample_event()
    second = EvidenceEvent.model_validate(first.model_dump(by_alias=True))
    assert event_bytes(first) == event_bytes(second)
    assert sha256_digest(event_bytes(first)).startswith("sha256:")


def test_floats_are_rejected() -> None:
    data = sample_event().model_dump(by_alias=True)
    data["state"]["amount"] = 1.25
    with pytest.raises(ValueError, match="floating-point"):
        EvidenceEvent.model_validate(data)
