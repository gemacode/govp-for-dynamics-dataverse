"""Versioned, provider-neutral evidence event contract."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .profile import EVENT_SCHEMA

UTC_TIMESTAMP = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z$"
)
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EventSource(StrictModel):
    platform: Literal["dataverse"] = "dataverse"
    environment_id: str = Field(min_length=1, max_length=200)
    table: str = Field(min_length=1, max_length=200)
    api_version: str = Field(pattern=r"^v[0-9]+\.[0-9]+$")
    mode: Literal["snapshot", "audited"] = "snapshot"
    poll_interval_seconds: int = Field(gt=0, le=86400)


class PreviousEvent(StrictModel):
    event_digest: str = Field(pattern=DIGEST.pattern)
    govp_id: str = Field(pattern=r"^GOVP-(?:DOC|DATA|MODEL|AGENT|PIPE|BENCH)-[0-9a-f]{12}$")


class Gap(StrictModel):
    reason: Literal["first_run", "deltatoken_expired", "manual"]
    last_known_event_digest: str | None = Field(default=None, pattern=DIGEST.pattern)


class EvidenceEvent(StrictModel):
    schema_: Literal[EVENT_SCHEMA] = Field(default=EVENT_SCHEMA, alias="schema")
    sequence: int = Field(gt=0)
    epoch: int = Field(ge=1)
    kind: Literal["observation", "transition", "deletion", "resync"]
    subject: str = Field(min_length=1, max_length=500)
    observed_at: str = Field(pattern=UTC_TIMESTAMP.pattern)
    time_source: Literal["self_asserted", "rfc3161"] = "self_asserted"
    source: EventSource
    state: dict[str, Any]
    changed: tuple[str, ...] = ()
    previous: PreviousEvent | None = None
    gap: Gap | None = None

    model_config = ConfigDict(
        extra="forbid", frozen=True, populate_by_name=True, serialize_by_alias=True
    )

    @model_validator(mode="after")
    def validate_kind_contract(self) -> "EvidenceEvent":
        if self.kind == "resync" and self.gap is None:
            raise ValueError("resync events require gap")
        if self.kind != "resync" and self.gap is not None:
            raise ValueError("gap is only valid for resync events")
        if self.kind == "transition" and self.previous is None:
            raise ValueError("transition events require previous")
        _validate_json_value(self.state)
        return self


def _validate_json_value(value: Any) -> None:
    """Reject ambiguous or non-portable state values before canonicalization."""
    if value is None or isinstance(value, (bool, str)):
        return
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > 2**53 - 1:
            raise ValueError("integers must be interoperable JSON safe integers")
        return
    if isinstance(value, float):
        raise ValueError("floating-point state is forbidden; use a decimal string")
    if isinstance(value, (list, tuple)):
        for item in value:
            _validate_json_value(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValueError("state object keys must be strings")
            _validate_json_value(item)
        return
    raise ValueError(f"unsupported state value: {type(value).__name__}")
