"""Declarative Dataverse-to-event normalization and minimization."""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from govp import canonical_json

from .canonical import sha256_digest
from .config import FieldMapping, TableConfig

GUID = re.compile(
    r"^[{]?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}[}]?$"
)


def normalize_record(record: dict[str, Any], table: TableConfig) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for mapping in table.fields:
        normalized[mapping.target] = _transform(record.get(mapping.source), mapping)
    return normalized


def state_hash(state: dict[str, Any]) -> str:
    return sha256_digest(canonical_json(state).encode("utf-8"))


def changed_fields(previous: dict[str, Any], current: dict[str, Any]) -> tuple[str, ...]:
    names = set(previous) | set(current)
    return tuple(sorted(name for name in names if previous.get(name) != current.get(name)))


def _transform(value: Any, mapping: FieldMapping) -> Any:
    if value is None:
        return None
    if mapping.transform == "sha256":
        return "sha256:" + hashlib.sha256(str(value).encode("utf-8")).hexdigest()
    if mapping.transform == "guid":
        text = str(value).strip("{}").lower()
        if not GUID.fullmatch(str(value)):
            raise ValueError(f"{mapping.source} is not a GUID")
        return text
    if mapping.transform == "decimal":
        try:
            decimal = Decimal(str(value))
        except InvalidOperation as error:
            raise ValueError(f"{mapping.source} is not decimal") from error
        return format(decimal, "f")
    if mapping.transform == "datetime":
        text = str(value)
        if not text.endswith("Z"):
            raise ValueError(f"{mapping.source} must be an RFC3339 UTC timestamp")
        return text
    if isinstance(value, float):
        raise ValueError(f"{mapping.source} float requires transform=decimal")
    return value
